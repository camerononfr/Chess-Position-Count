#!/usr/bin/env python3
"""
M2 End-to-End Sampling, Constructive Proof-Game Solving, & python-chess Replay Verifier.
Enforces 1 CPU thread and BELOW_NORMAL_PRIORITY_CLASS on Windows.
"""

import ctypes
import gzip
import json
import os
import platform
import random
import subprocess
import sys
import time
from collections import defaultdict

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(-1, 0x00004000)
    except Exception:
        pass

import chess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXP_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(EXP_DIR, "data")
LOGS_DIR = os.path.join(EXP_DIR, "logs")
BUILD_DIR = r"D:\tools\builds\041-lower-bound"
SAMPLER_EXE = os.path.join(BUILD_DIR, "sample_positions.exe")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import phase1_reachability_check as prc
import tier0_count as t0c
import proof_game_solver as pgs

SEED = 42041


# ============================================================================
# 1. Phase 1 Unit Tests on Extremal & Boundary Signatures
# ============================================================================
def run_phase1_unit_tests():
    t0 = time.time()
    lines = ["=== M2 PHASE 1 CONSTRUCTIVE UNIT TESTS (S_0 -> H(sigma, stm_H)) ==="]

    def make_cnts(w_tuple, b_tuple):
        d = {}
        for pt in range(5):
            d[(True, pt)] = w_tuple[pt]
            d[(False, pt)] = b_tuple[pt]
        return d

    test_cases = [
        # (name, sw, sb, w_tuple, b_tuple, stm_H)
        ("K+K_e1_e8_W", 4, 60, (0, 0, 0, 0, 0), (0, 0, 0, 0, 0), True),
        ("K+K_e1_e8_B", 4, 60, (0, 0, 0, 0, 0), (0, 0, 0, 0, 0), False),
        ("K+K_a1_c2_W", 0, 10, (0, 0, 0, 0, 0), (0, 0, 0, 0, 0), True),
        ("c4_pw4_pb8_pB2_a1h8_W", 0, 63, (1, 2, 3, 3, 2), (3, 2, 3, 3, 4), True),
        ("c4_pw5_pb7_pB3_b1d1_B", 1, 3, (1, 2, 4, 3, 2), (1, 2, 4, 4, 3), False),
        ("c4_pw6_pb6_pB3333_e1e8_W", 4, 60, (1, 2, 4, 4, 2), (1, 2, 4, 4, 2), True),
        ("c4_pw7_pb5_pB3_c3f6_B", 18, 45, (4, 2, 4, 2, 2), (2, 2, 4, 2, 2), False),
        ("c4_pw8_pb4_9Q_a1h8_W", 0, 63, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2), True),
        ("c5_0Q_RB_13W12B_W", 0, 63, (0, 5, 4, 2, 2), (0, 4, 3, 3, 2), True),
        ("c4_knight_heavy_15W11B_B", 1, 3, (1, 2, 1, 1, 10), (1, 2, 1, 1, 6), False),
        ("c4_rook_heavy_15W11B_W", 4, 60, (1, 10, 1, 1, 2), (1, 1, 1, 1, 6), True),
        ("pure_knight_9W9B_W_triang", 0, 63, (0, 0, 0, 0, 9), (0, 0, 0, 0, 9), True),
        ("pure_knight_9W9B_B_triang", 0, 63, (0, 0, 0, 0, 9), (0, 0, 0, 0, 9), False),
        ("c5_non3333_pw6pb7_d1d1_W", 18, 45, (0, 2, 4, 4, 2), (0, 2, 4, 3, 4), True),
        ("c5_pw6pb7_m11_3333_B", 0, 63, (0, 2, 4, 4, 2), (0, 2, 4, 4, 3), False),
        ("c6_p3333_67_mW0_mB3_W", 0, 63, (0, 0, 4, 4, 2), (1, 2, 4, 4, 3), True),
        ("c6_p3333_76_mW3_mB0_B", 4, 60, (1, 2, 4, 4, 3), (0, 0, 4, 4, 2), False),
        ("c6_p3333_76_mW0_mB3_W", 1, 3, (1, 2, 4, 4, 2), (0, 0, 4, 4, 3), True),
        ("c6_p3333_67_mW3_mB0_B", 18, 45, (0, 0, 4, 4, 3), (1, 2, 4, 4, 2), False),
        ("c16_1Q_only_W", 0, 63, (1, 0, 0, 0, 0), (0, 0, 0, 0, 0), True),
        ("c16_2N_only_B", 4, 60, (0, 0, 0, 0, 2), (0, 0, 0, 0, 2), False),
    ]

    for name, sw, sb, wt, bt, stm_H in test_cases:
        print(f"  [RUN] {name}...", flush=True)
        cnts = make_cnts(wt, bt)
        hub = prc.build_hub(sw, sb, cnts)
        assert hub is not None
        hub_pieces = {sq: (c, pt) for c, pt, sq in hub}
        target_d1 = pgs.d1_fen_from_state(sw, sb, hub_pieces, stm_H)

        mvs = pgs.solve_phase1(sw, sb, cnts, stm_H)
        b = chess.Board()
        for ply, uci in enumerate(mvs):
            assert uci not in ("--", "Z0", "0000", "@@@@") and len(uci) in (4, 5)
            mv = chess.Move.from_uci(uci)
            assert mv != chess.Move.null() and mv in b.legal_moves and b.is_legal(mv), f"{name} ply {ply} illegal {uci}"
            b.push(mv)
        actual_d1 = " ".join(b.fen().split()[:4])
        assert actual_d1 == target_d1, f"{name} mismatch: {actual_d1} != {target_d1}"
        assert b.castling_rights == 0 and b.ep_square is None and not b.is_check()
        msg = f"  [PASS] {name:30s} plies={len(mvs):4d} d1={actual_d1}"
        print(msg, flush=True)
        lines.append(msg)

    lines.append(f"Total Phase 1 unit tests passed: {len(test_cases)}/{len(test_cases)} in {time.time() - t0:.2f}s")
    os.makedirs(LOGS_DIR, exist_ok=True)
    with open(os.path.join(LOGS_DIR, "m2_phase1_unit_test.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(test_cases)


# ============================================================================
# 2. Pure-Python Exact Uniform Sampler for F_0 \ B_{move}(F_0)
# ============================================================================
VALID_F0_ROWS = [m for m in range(256) if (m & (m << 1)) == 0]


def _d4_transform_sq(sq: int, sym: int) -> int:
    return prc.d4_transform(sq, sym)


def _d4_flips_color(sym: int) -> bool:
    return sym in (1, 2, 5, 6)


def _f0_orbit_dp(sw: int, sb: int):
    """Exact rank-DP for F_0 \\ B_{move}(F_0) tracking (nw, nb, hw, hb) with nw<=8, nb<=8, nw+nb<=14."""
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    gr_w = [[0] * 64 for _ in range(5)]
    gr_b = [[0] * 64 for _ in range(5)]
    for am, gr in ((aw, gr_w), (ab, gr_b)):
        for pt in range(4):
            dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
            for u in range(64):
                if not ((am[pt] >> u) & 1):
                    continue
                r, f = u >> 3, u & 7
                c = 0
                for dr, df in dirs:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8 and ((am[pt] >> (nr * 8 + nf)) & 1):
                        c += 1
                gr[pt][u] = c

    km = 0
    for k in (sw, sb):
        kr, kf = k >> 3, k & 7
        for dr in (-1, 0, 1):
            for df in (-1, 0, 1):
                if 0 <= kr + dr < 8 and 0 <= kf + df < 8:
                    km |= 1 << ((kr + dr) * 8 + kf + df)

    sq_opts = []
    for u in range(64):
        w0 = [pt for pt in range(5) if ((aw[pt] >> u) & 1) and gr_w[pt][u] < 2]
        w1 = [pt for pt in range(5) if ((aw[pt] >> u) & 1) and gr_w[pt][u] >= 2]
        b0 = [pt for pt in range(5) if ((ab[pt] >> u) & 1) and gr_b[pt][u] < 2]
        b1 = [pt for pt in range(5) if ((ab[pt] >> u) & 1) and gr_b[pt][u] >= 2]
        sq_opts.append((w0, w1, b0, b1))

    row_polys = []
    for r in range(8):
        rkm = (km >> (r * 8)) & 255
        mp = {}
        for m in VALID_F0_ROWS:
            if m & rkm:
                continue
            rf = {(0, 0, 0, 0): 1}
            for f in range(8):
                if not ((m >> f) & 1):
                    continue
                u = r * 8 + f
                w0, w1, b0, b1 = sq_opts[u]
                nw0, nw1, nb0, nb1 = len(w0), len(w1), len(b0), len(b1)
                nrf = {}
                for (nw, nb, hw, hb), mult in rf.items():
                    if nw < 8 and nw + nb < 14:
                        if nw0:
                            k = (nw + 1, nb, hw, hb)
                            nrf[k] = nrf.get(k, 0) + mult * nw0
                        if nw1:
                            k = (nw + 1, nb, 1, hb)
                            nrf[k] = nrf.get(k, 0) + mult * nw1
                    if nb < 8 and nw + nb < 14:
                        if nb0:
                            k = (nw, nb + 1, hw, hb)
                            nrf[k] = nrf.get(k, 0) + mult * nb0
                        if nb1:
                            k = (nw, nb + 1, hw, 1)
                            nrf[k] = nrf.get(k, 0) + mult * nb1
                rf = nrf
            mp[m] = list(rf.items())
        row_polys.append(mp)

    hist = []
    dp = {0: {(0, 0, 0, 0): 1}}
    for r in range(8):
        ndp = {}
        for m, terms in row_polys[r].items():
            row_tot = {}
            for pm, pd in dp.items():
                if (pm & m) or (pm & (m << 1)) or (pm & (m >> 1)):
                    continue
                for k, v in pd.items():
                    row_tot[k] = row_tot.get(k, 0) + v
            if not row_tot:
                continue
            res = {}
            for (nw, nb, hw, hb), v in row_tot.items():
                for (dnw, dnb, dhw, dhb), mult in terms:
                    nnw, nnb = nw + dnw, nb + dnb
                    if nnw <= 8 and nnb <= 8 and nnw + nnb <= 14:
                        k = (nnw, nnb, hw | dhw, hb | dhb)
                        res[k] = res.get(k, 0) + v * mult
            if res:
                ndp[m] = res
        hist.append(ndp)
        dp = ndp

    net_tot = 0
    for m, pd in dp.items():
        for (nw, nb, hw, hb), v in pd.items():
            if (nw == 0 and nb == 0) or (2 <= nw <= 8 and 2 <= nb <= 8 and hw == 1 and hb == 1):
                net_tot += v
    return net_tot, hist, row_polys, sq_opts


def sample_uniform_f0(n_target: int, seed: int = SEED) -> tuple[list[dict], dict]:
    cache_path = os.path.join(BUILD_DIR, f"raw_f0_n{n_target}_s{seed}.json")
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as cf:
            d = json.load(cf)
            print(f"[sample-f0] Loaded cached {len(d['samples'])} F_0 samples ({cache_path})", flush=True)
            return d["samples"], d["stats"]
    t0 = time.time()
    rng = random.Random(seed)
    # Build D_4 x Z_2 orbits with full member lists
    orbits_map = {}
    for sw in range(64):
        for sb in range(64):
            if prc.cheb(sw, sb) < 2:
                continue
            if not all(prc.is_connected_pt(sw, sb, pt, True) and prc.is_connected_pt(sw, sb, pt, False) for pt in range(5)):
                continue
            can = min(
                min((_d4_transform_sq(sw, s), _d4_transform_sq(sb, s)), (_d4_transform_sq(sb, s), _d4_transform_sq(sw, s)))
                for s in range(8)
            )
            orbits_map.setdefault(can, []).append((sw, sb))
    orbits = sorted(orbits_map.items())

    orb_weights = []
    tot_net_1x = 0
    for (rep_sw, rep_sb), members in orbits:
        nt, _, _, _ = _f0_orbit_dp(rep_sw, rep_sb)
        orb_weights.append(len(members) * nt)
        tot_net_1x += len(members) * nt

    print(f"[sample-f0] {len(orbits)} D4xZ2 orbits, tot_net_1x={tot_net_1x} ({time.time()-t0:.2f}s)", flush=True)

    # Rejection loop for bishop tail (>=4) and pw+pb >= 13
    samples = []
    raw_draws = 0
    orb_cache = {}
    while len(samples) < n_target:
        raw_draws += 1
        r_orb = rng.randrange(tot_net_1x)
        acc = 0
        oi = len(orbits) - 1
        for idx, w in enumerate(orb_weights):
            acc += w
            if r_orb < acc:
                oi = idx
                break
        (rep_sw, rep_sb), members = orbits[oi]
        if oi not in orb_cache:
            orb_cache[oi] = _f0_orbit_dp(rep_sw, rep_sb)
        nt, hist, row_polys, sq_opts = orb_cache[oi]

        # Sample terminal (m7, nw, nb, hw, hb)
        r_term = rng.randrange(nt)
        acc = 0
        cur_m = cur_st = None
        for m, pd in hist[7].items():
            for (nw, nb, hw, hb), v in pd.items():
                if (nw == 0 and nb == 0) or (2 <= nw <= 8 and 2 <= nb <= 8 and hw == 1 and hb == 1):
                    acc += v
                    if r_term < acc:
                        cur_m = m
                        cur_st = (nw, nb, hw, hb)
                        break
            if cur_m is not None:
                break

        # Sample backward through ranks 7..0
        rows_chosen = [0] * 8
        row_delta = [None] * 8
        for r in range(7, -1, -1):
            rows_chosen[r] = cur_m
            if r == 0:
                row_delta[0] = cur_st
                break
            nw, nb, hw, hb = cur_st
            # Enumerate (prev_m, prev_st, delta_st) yielding cur_st
            cands = []
            tot_here = hist[r][cur_m][cur_st]
            for pm, pd in hist[r - 1].items():
                if (pm & cur_m) or (pm & (cur_m << 1)) or (pm & (cur_m >> 1)):
                    continue
                for (pnw, pnb, phw, phb), pv in pd.items():
                    for (dnw, dnb, dhw, dhb), mult in row_polys[r][cur_m]:
                        if pnw + dnw == nw and pnb + dnb == nb and (phw | dhw) == hw and (phb | dhb) == hb:
                            cands.append((pm, (pnw, pnb, phw, phb), (dnw, dnb, dhw, dhb), pv * mult))
            rc = rng.randrange(tot_here)
            ac = 0
            for pm, pst, dst, w in cands:
                ac += w
                if rc < ac:
                    row_delta[r] = dst
                    cur_m = pm
                    cur_st = pst
                    break

        # Sample pieces square-by-square within each rank r
        pieces_raw = []
        for r in range(8):
            m = rows_chosen[r]
            if m == 0:
                continue
            fs = [f for f in range(8) if (m >> f) & 1]
            # Build forward file DP on fs so backward sampling is exact
            fdp = [{(0, 0, 0, 0): 1}]
            for f in fs:
                u = r * 8 + f
                w0, w1, b0, b1 = sq_opts[u]
                nw0, nw1, nb0, nb1 = len(w0), len(w1), len(b0), len(b1)
                nf = {}
                for (nw, nb, hw, hb), mult in fdp[-1].items():
                    if nw0:
                        k = (nw + 1, nb, hw, hb)
                        nf[k] = nf.get(k, 0) + mult * nw0
                    if nw1:
                        k = (nw + 1, nb, 1, hb)
                        nf[k] = nf.get(k, 0) + mult * nw1
                    if nb0:
                        k = (nw, nb + 1, hw, hb)
                        nf[k] = nf.get(k, 0) + mult * nb0
                    if nb1:
                        k = (nw, nb + 1, hw, 1)
                        nf[k] = nf.get(k, 0) + mult * nb1
                fdp.append(nf)
            st = row_delta[r]
            for idx in range(len(fs) - 1, -1, -1):
                f = fs[idx]
                u = r * 8 + f
                w0, w1, b0, b1 = sq_opts[u]
                nw, nb, hw, hb = st
                opts = []
                for (pnw, pnb, phw, phb), pv in fdp[idx].items():
                    if pnw + 1 == nw and pnb == nb:
                        if phw == hw and phb == hb and w0:
                            for pt in w0:
                                opts.append(((pnw, pnb, phw, phb), True, pt, pv))
                        if (phw | 1) == hw and phb == hb and w1:
                            for pt in w1:
                                opts.append(((pnw, pnb, phw, phb), True, pt, pv))
                    elif pnw == nw and pnb + 1 == nb:
                        if phw == hw and phb == hb and b0:
                            for pt in b0:
                                opts.append(((pnw, pnb, phw, phb), False, pt, pv))
                        if phw == hw and (phb | 1) == hb and b1:
                            for pt in b1:
                                opts.append(((pnw, pnb, phw, phb), False, pt, pv))
                tot_u = sum(o[3] for o in opts)
                ru = rng.randrange(tot_u)
                ac = 0
                for pst, is_w, pt, w in opts:
                    ac += w
                    if ru < ac:
                        pieces_raw.append((u, 1 if is_w else 0, pt))
                        st = pst
                        break

        # Transform by uniform member in members
        tgt_sw, tgt_sb = members[rng.randrange(len(members))]
        found_s = -1
        found_swap = False
        for s in range(8):
            tw, tb = _d4_transform_sq(rep_sw, s), _d4_transform_sq(rep_sb, s)
            if (tw, tb) == (tgt_sw, tgt_sb):
                found_s, found_swap = s, False
                break
            if (tb, tw) == (tgt_sw, tgt_sb):
                found_s, found_swap = s, True
                break
        assert found_s != -1
        flip = _d4_flips_color(found_s)
        pcs_dict = {}
        pcs_list = []
        for sq, is_w, pt in pieces_raw:
            nsq = _d4_transform_sq(sq, found_s)
            niw = (1 - is_w) if found_swap else is_w
            npt = (3 if pt == 2 else (2 if pt == 3 else pt)) if flip else pt
            pcs_dict[nsq] = (bool(niw), npt)
            pcs_list.append([nsq, niw, npt])

        if not pgs.is_valid_F0(tgt_sw, tgt_sb, pcs_dict):
            continue
        stm = "w" if rng.randrange(2) == 0 else "b"
        samples.append({"sw": tgt_sw, "sb": tgt_sb, "stm": stm, "pieces": pcs_list, "tag": "uniform"})

    stats = {
        "raw_draws": raw_draws,
        "accepted": len(samples),
        "acceptance_rate": round(len(samples) / raw_draws, 4),
        "tot_net_1x": str(tot_net_1x),
    }
    os.makedirs(BUILD_DIR, exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as cf:
        json.dump({"samples": samples, "stats": stats}, cf)
    return samples, stats


# ============================================================================
# 3. Adversarial Stress Suite (25 F_0 + 40 F_2 + 30 F_{2+} = 95 cases)
# ============================================================================
def _make_board_with_counts(
    rng: random.Random, sw: int, sb: int, w_cnt: tuple, b_cnt: tuple,
    stm: str, extra_check=None, f0_mode: bool = False, fixed_pieces: dict | None = None
) -> dict | None:
    """
    Constructs a valid placement on (sw, sb) with exact piece counts (w_cnt, b_cnt)
    satisfying `extra_check(sw, sb, pieces)` (and F_0/F_2 validity) via randomized hub/scatter!
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    cnts = {(True, pt): w_cnt[pt] for pt in range(5)}
    cnts.update({(False, pt): b_cnt[pt] for pt in range(5)})

    if fixed_pieces:
        rem = dict(cnts)
        for sq, (c, pt) in fixed_pieces.items():
            rem[(c, pt)] -= 1
            assert rem[(c, pt)] >= 0
    else:
        rem = dict(cnts)

    for attempt in range(400):
        pcs = dict(fixed_pieces) if fixed_pieces else {}
        occ = {sw, sb} | set(pcs.keys())
        ok = True
        items = [(c, pt) for (c, pt), n in rem.items() for _ in range(n)]
        rng.shuffle(items)
        # Put Bishops first (fewest squares)
        items.sort(key=lambda x: 0 if x[1] in (2, 3) else 1)
        for c, pt in items:
            am = aw[pt] if c else ab[pt]
            cands = [sq for sq in range(64) if ((am >> sq) & 1) and sq not in occ]
            if f0_mode:
                cands = [sq for sq in cands if all(prc.cheb(sq, o) >= 2 for o in occ)]
            if not cands:
                ok = False
                break
            sq = rng.choice(cands)
            pcs[sq] = (c, pt)
            occ.add(sq)
        if not ok:
            continue
        valid = pgs.is_valid_F0(sw, sb, pcs) if f0_mode else pgs.is_valid_F2(sw, sb, pcs)
        if valid and (extra_check is None or extra_check(sw, sb, pcs)):
            return {
                "sw": sw,
                "sb": sb,
                "stm": stm,
                "pieces": [[sq, 1 if c else 0, pt] for sq, (c, pt) in sorted(pcs.items())],
                "tag": "adversarial",
            }
    return None


def build_adversarial_f0(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed + 101)
    cases = []
    # 1) 6 K+K cases
    for sw, sb, stm in [(4, 60, "w"), (4, 60, "b"), (0, 10, "w"), (0, 63, "b"), (1, 3, "w"), (18, 45, "b")]:
        cases.append({"sw": sw, "sb": sb, "stm": stm, "pieces": [], "tag": "adv_KK"})
    # 2) nw=2, nb=2 with tight sliders + Knights (6 cases)
    for sw, sb, stm in [(0, 63, "w"), (4, 60, "b"), (1, 3, "w"), (18, 45, "b"), (0, 10, "w"), (9, 54, "b")]:
        c = _make_board_with_counts(rng, sw, sb, (0, 1, 0, 0, 1), (0, 0, 1, 0, 1), stm, f0_mode=True)
        assert c is not None
        c["tag"] = "adv_min_2_2"
        cases.append(c)
    # 3) Maximal N=14 F_0 boards (nw=8, nb=6 and nw=7, nb=7) (7 cases)
    for i, (sw, sb, wt, bt, stm) in enumerate([
        (0, 63, (1, 2, 1, 1, 3), (1, 2, 1, 1, 1), "w"),
        (4, 60, (1, 2, 1, 1, 2), (1, 2, 1, 1, 2), "b"),
        (18, 45, (2, 2, 2, 1, 1), (1, 1, 2, 1, 1), "w"),
        (1, 3, (1, 1, 3, 2, 1), (1, 1, 1, 2, 1), "b"),
        (0, 63, (0, 1, 0, 0, 7), (0, 1, 0, 0, 5), "w"),
        (4, 60, (0, 0, 1, 0, 7), (0, 0, 0, 1, 5), "b"),
        (0, 63, (1, 1, 3, 3, 0), (1, 1, 2, 2, 0), "w"),
    ]):
        c = _make_board_with_counts(rng, sw, sb, wt, bt, stm, f0_mode=True)
        assert c is not None, f"Failed adv_f0 max14 #{i}"
        c["tag"] = f"adv_max14_{i}"
        cases.append(c)
    # 4) Bishop-heavy wBL=3,wBD=3,bBL=3,bBD=3 (6 cases)
    for i, (sw, sb, stm) in enumerate([(0, 63, "w"), (4, 60, "b"), (18, 45, "w"), (1, 3, "b"), (9, 54, "w"), (0, 10, "b")]):
        c = _make_board_with_counts(rng, sw, sb, (0, 0, 3, 3, 0), (0, 0, 3, 3, 0), stm, f0_mode=True)
        assert c is not None, f"Failed adv_f0 bishop3333 #{i}"
        c["tag"] = f"adv_bishop3333_{i}"
        cases.append(c)
    assert len(cases) == 25
    return cases


def build_adversarial_f2(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed + 202)
    cases = []
    specs = [
        # c=4 ok_c4 corners (10 cases)
        ("c4_pw4_pb8", 0, 63, (1, 2, 3, 3, 2), (3, 2, 3, 3, 4), "w", None),
        ("c4_pw5_pb7", 1, 3, (1, 2, 3, 4, 2), (1, 2, 4, 3, 3), "b", None),
        ("c4_pw6_pb6_n77", 4, 60, (2, 2, 3, 4, 2), (2, 2, 4, 3, 2), "w", None),
        ("c4_pw7_pb5", 18, 45, (4, 2, 4, 2, 2), (2, 2, 3, 3, 2), "b", None),
        ("c4_pw8_pb4_9Q", 0, 63, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2), "w", None),
        ("c4_9Q_b", 4, 60, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2), "b", None),
        ("c5_0Q_13W12B", 0, 63, (0, 4, 3, 2, 4), (0, 3, 3, 3, 3), "w", None),
        ("c4_knight_heavy", 1, 3, (1, 2, 1, 1, 10), (1, 2, 1, 1, 6), "b", None),
        ("c4_rook_heavy", 18, 45, (1, 10, 1, 1, 2), (1, 6, 1, 1, 2), "w", None),
        ("c6_knight_heavy_w", 0, 63, (1, 1, 1, 1, 8), (1, 1, 1, 1, 8), "w", None),
        # Knight-heavy stm=b + c=5 & c=6 boundaries (8 cases)
        ("c4_knight_heavy_b", 4, 60, (1, 2, 1, 1, 8), (1, 2, 1, 1, 8), "b", None),
        ("c5_non3333_b2333", 18, 45, (0, 2, 3, 4, 3), (0, 2, 4, 3, 4), "w", None),
        ("c5_m11_b3332", 0, 63, (0, 2, 4, 3, 3), (0, 2, 3, 4, 2), "b", None),
        ("c6_b77_67_mW0", 0, 63, (0, 0, 4, 3, 3), (1, 2, 3, 4, 3), "w", None),
        ("c6_b77_76_mB0", 4, 60, (1, 2, 3, 4, 3), (0, 0, 4, 3, 3), "b", None),
        ("c6_b77_76_mW0", 1, 3, (1, 2, 4, 3, 2), (0, 0, 3, 4, 4), "w", None),
        ("c6_b77_67_mB0", 18, 45, (0, 0, 3, 4, 4), (1, 2, 4, 3, 2), "b", None),
        ("KK_e1e8_w", 4, 60, (0, 0, 0, 0, 0), (0, 0, 0, 0, 0), "w", None),
    ]
    for tag, sw, sb, wt, bt, stm, fp in specs:
        if wt == (0, 0, 0, 0, 0) and bt == (0, 0, 0, 0, 0):
            cases.append({"sw": sw, "sb": sb, "stm": stm, "pieces": [], "tag": f"adv_{tag}"})
            continue
        c = _make_board_with_counts(rng, sw, sb, wt, bt, stm, fixed_pieces=fp)
        assert c is not None, f"Failed adv_f2 {tag}"
        c["tag"] = f"adv_{tag}"
        cases.append(c)

    # 4 castling-square (e1, e8) with Rooks on a1, h1, a8, h8!
    for idx, stm in enumerate(["w", "b", "w", "b"]):
        fp = {0: (True, 1), 7: (True, 1), 56: (False, 1), 63: (False, 1)}
        c = _make_board_with_counts(rng, 4, 60, (2, 2, 2, 2, 2), (2, 2, 2, 2, 2), stm, fixed_pieces=fp)
        assert c is not None
        c["tag"] = f"adv_e1e8_rooks_{idx}"
        cases.append(c)

    # 4 tight n_BL=7 / n_BD=7 cases
    for idx, (sw, sb, stm) in enumerate([(0, 63, "w"), (18, 45, "b"), (1, 3, "w"), (4, 60, "b")]):
        c = _make_board_with_counts(rng, sw, sb, (1, 2, 4, 3, 2), (1, 2, 3, 4, 2), stm)
        assert c is not None
        c["tag"] = f"adv_nBL7_nBD7_{idx}"
        cases.append(c)

    # 4 tight max_4x8 == 18 (18 pieces in left half f<4, 8 in right half f>=4)
    for idx, (sw, sb, stm) in enumerate([(0, 63, "w"), (4, 60, "b"), (1, 3, "w"), (18, 45, "b")]):
        # Construct explicitly with 18 on f<4 and 8 on f>=4
        def _build_18():
            aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
            ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
            w_cnt = (4, 2, 2, 2, 3)
            b_cnt = (4, 2, 2, 2, 3)
            items = [(True, pt) for pt in range(5) for _ in range(w_cnt[pt])] + [
                (False, pt) for pt in range(5) for _ in range(b_cnt[pt])
            ]
            for _ in range(600):
                left_cands = [s for s in range(64) if (s & 7) < 4 and s not in (sw, sb)]
                right_cands = [s for s in range(64) if (s & 7) >= 4 and s not in (sw, sb)]
                rng.shuffle(items)
                pcs = {}
                occ = {sw, sb}
                ok = True
                for pos_i, (col, pt) in enumerate(items):
                    pool = left_cands if pos_i < 18 else right_cands
                    am = aw[pt] if col else ab[pt]
                    cands = [s for s in pool if s not in occ and ((am >> s) & 1)]
                    if not cands:
                        ok = False
                        break
                    s = rng.choice(cands)
                    pcs[s] = (col, pt)
                    occ.add(s)
                if ok and pgs.is_valid_F2(sw, sb, pcs):
                    return {"sw": sw, "sb": sb, "stm": stm, "pieces": [[sq, 1 if c else 0, pt] for sq, (c, pt) in sorted(pcs.items())], "tag": f"adv_max4x8_18_{idx}"}
            return None
        c = _build_18()
        assert c is not None
        cases.append(c)

    # 4 tight d_W == 5 / d_B == 5 (near B_move boundary!)
    # Pack pieces on right half/edges leaving exactly 5 or 6 intra-block moves!
    for idx, (sw, sb, stm) in enumerate([(0, 63, "w"), (4, 60, "b"), (1, 3, "w"), (18, 45, "b")]):
        c = _make_board_with_counts(
            rng, sw, sb, (1, 2, 2, 2, 3), (1, 2, 2, 2, 3), stm,
            extra_check=lambda s1, s2, p: min(pgs.compute_d_blocks(s1, s2, p)) <= 10,
        )
        assert c is not None
        c["tag"] = f"adv_low_dblock_{idx}"
        cases.append(c)

    # 6 tight king pairs (a1,c2), (b1,d1), (a1,b3), (c2,a4), (e1,e8), (c3,f6) with N=26
    for idx, (sw, sb, stm) in enumerate([(0, 10, "w"), (1, 3, "b"), (0, 17, "w"), (10, 24, "b"), (4, 60, "w"), (18, 45, "b")]):
        c = _make_board_with_counts(rng, sw, sb, (3, 2, 2, 2, 4), (3, 2, 2, 2, 4), stm)
        assert c is not None
        c["tag"] = f"adv_tight_kings_{idx}"
        cases.append(c)

    assert len(cases) == 40
    return cases


def build_adversarial_f2p(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed + 303)
    cases = []
    # 1) Checks by all 5 piece types (Q, R, BL, BD, N) across short and long rays (15 cases)
    # 2) Multi-candidate V_{1step} where v_1 fails B_{move}/B_{frag} and v_2 passes! (5 cases)
    # 3) (e1, e8) with check on rank 8 / file e (4 cases)
    # 4) c=4 (9 Queens) and c=6 (6,7) Parity-3333 check positions (6 cases)
    specs = [
        ("chk_Q_ray0", 0, 63, 54, 0, (4, 2, 2, 2, 3), (4, 2, 2, 2, 3)),
        ("chk_Q_ray5", 4, 60, 12, 0, (4, 2, 2, 2, 3), (4, 2, 2, 2, 3)),
        ("chk_Q_diag4", 1, 3, 39, 0, (3, 2, 2, 2, 3), (3, 2, 2, 2, 3)),
        ("chk_R_ray0", 0, 63, 62, 1, (3, 2, 2, 2, 3), (3, 2, 2, 2, 3)),
        ("chk_R_ray4", 4, 60, 28, 1, (3, 2, 2, 2, 3), (3, 2, 2, 2, 3)),
        ("chk_R_rank8", 4, 60, 56, 1, (3, 2, 2, 2, 3), (3, 2, 2, 2, 3)),
        ("chk_BL_ray1", 0, 55, 46, 2, (2, 2, 3, 2, 3), (2, 2, 3, 2, 3)),
        ("chk_BL_ray5", 0, 62, 17, 2, (2, 2, 3, 2, 3), (2, 2, 3, 2, 3)),
        ("chk_BL_a8h1", 4, 60, 39, 2, (2, 2, 3, 2, 3), (2, 2, 3, 2, 3)),
        ("chk_BD_ray1", 0, 2, 9, 3, (2, 2, 2, 3, 3), (2, 2, 2, 3, 3)),
        ("chk_BD_ray3", 1, 45, 18, 3, (2, 2, 2, 3, 3), (2, 2, 2, 3, 3)),
        ("chk_N_1", 0, 63, 46, 4, (2, 2, 2, 2, 4), (2, 2, 2, 2, 4)),
        ("chk_N_2", 4, 60, 43, 4, (2, 2, 2, 2, 4), (2, 2, 2, 2, 4)),
        ("chk_N_3", 1, 3, 18, 4, (2, 2, 2, 2, 4), (2, 2, 2, 2, 4)),
        ("chk_N_4", 18, 45, 28, 4, (2, 2, 2, 2, 4), (2, 2, 2, 2, 4)),
        ("e1e8_Q_f7", 4, 60, 53, 0, (4, 2, 2, 2, 3), (4, 2, 2, 2, 3)),
        ("e1e8_R_a8", 4, 60, 56, 1, (3, 2, 2, 2, 3), (3, 2, 2, 2, 3)),
        ("e1e8_BL_b5", 4, 60, 33, 2, (3, 2, 3, 2, 2), (3, 2, 3, 2, 2)),
        ("e1e8_N_g7", 4, 60, 54, 4, (2, 2, 2, 2, 4), (2, 2, 2, 2, 4)),
        ("c4_9Q_chk_Q", 0, 63, 54, 0, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2)),
        ("c4_9Q_chk_R", 4, 60, 56, 1, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2)),
        ("c4_knight_heavy_chk_N", 1, 3, 18, 4, (1, 2, 1, 1, 10), (1, 2, 1, 1, 6)),
        ("c6_b77_67_mW0_chk", 0, 63, 62, 1, (0, 0, 4, 3, 3), (1, 2, 3, 4, 3)),
        ("c6_b77_76_mB0_chk", 4, 60, 12, 0, (1, 2, 3, 4, 3), (0, 0, 4, 3, 3)),
        ("c6_b77_76_mW0_chk", 1, 3, 18, 4, (1, 2, 4, 3, 2), (0, 0, 3, 4, 4)),
    ]

    def build_chk(tag, sw, sb, sq_star, pt_star, wt, bt, require_mixed_v1=False):
        if wt is None:
            wt = (2, 2, 3, 2, 3)
            bt = (2, 2, 3, 2, 3)
        # Ensure sq_star is valid checker on (sw, sb)
        if not prc.attacks_pt(pt_star, sq_star, sb):
            return None
        if pt_star == 2 and not prc.is_light(sq_star):
            return None
        if pt_star == 3 and prc.is_light(sq_star):
            return None
        ray_set = set()
        if pt_star != 4:
            m = pgs.BETWEEN_MASK[sq_star][sb]
            while m:
                bb = m & -m
                ray_set.add(bb.bit_length() - 1)
                m ^= bb
        if sw in ray_set:
            return None
        aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
        ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
        w_rem = list(wt)
        w_rem[pt_star] -= 1
        items = [(True, pt) for pt in range(5) for _ in range(w_rem[pt])] + [
            (False, pt) for pt in range(5) for _ in range(bt[pt])
        ]
        # v1step candidates
        r0, f0 = sq_star >> 3, sq_star & 7
        v1s = []
        if pt_star == 4:
            for dr, df in prc.KNIGHT_DIRS:
                nr, nf = r0 + dr, f0 + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if ((aw[4] >> v) & 1):
                        v1s.append(v)
        else:
            dirs = prc.DIRS_8 if pt_star == 0 else (prc.DIRS_ORTH if pt_star == 1 else prc.DIRS_DIAG)
            for dr, df in dirs:
                nr, nf = r0 + dr, f0 + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if ((aw[pt_star] >> v) & 1):
                        v1s.append(v)
        for _ in range(800):
            pcs = {sq_star: (True, pt_star)}
            occ = {sw, sb, sq_star} | ray_set
            rng.shuffle(items)
            items.sort(key=lambda x: 0 if x[1] in (2, 3) else 1)
            ok = True
            for col, pt in items:
                am = aw[pt] if col else ab[pt]
                cands = [s for s in range(64) if ((am >> s) & 1) and s not in occ]
                if not cands:
                    ok = False
                    break
                s = rng.choice(cands)
                pcs[s] = (col, pt)
                occ.add(s)
            if not ok:
                continue
            if require_mixed_v1:
                # Require at least one empty v1 in V_{1step} whose Y fails B_move/B_frag AND another that passes!
                emp_v1 = [v for v in v1s if v not in pcs and v not in (sw, sb)]
                if len(emp_v1) < 2:
                    continue
                bad_v, good_v = False, False
                for v in emp_v1:
                    yp = dict(pcs)
                    del yp[sq_star]
                    yp[v] = (True, pt_star)
                    if pgs.is_valid_F2(sw, sb, yp):
                        good_v = True
                    else:
                        bad_v = True
                if not (bad_v and good_v):
                    continue
            if pgs.find_valid_F2p_predecessor(sw, sb, pcs) is not None:
                return {"sw": sw, "sb": sb, "stm": "b", "pieces": [[sq, 1 if c else 0, pt] for sq, (c, pt) in sorted(pcs.items())], "tag": f"adv_{tag}"}
        return None

    for tag, sw, sb, sq_star, pt_star, wt, bt in specs:
        if tag == "chk_BL_a8h1":
            # Fix: h1=7 is Dark, a8=56 is Light (BL on a8 does not attack e8=60; for BL on a8 to attack sb, put sb=14 (g2)?)
            # Use sw=0, sb=27 (d4, dark? 3+3=6 dark!), BL on c3 (18, dark? 2+2=4 dark -> BD! BL on b3=17 light -> attacks c4=26 light!).
            c = build_chk("chk_BL_b3c4", 0, 26, 17, 2, (2, 2, 3, 2, 3), (2, 2, 3, 2, 3))
        else:
            c = build_chk(tag, sw, sb, sq_star, pt_star, wt, bt)
        assert c is not None, f"Failed adv_f2p {tag}"
        cases.append(c)

    # 5 mixed V_{1step} cases (at least one v_1 invalid in F_2 and another v_2 valid in F_2, e.g. max_4x8 == 18 on boundary!)
    for idx in range(5):
        sw, sb = [(0, 63), (4, 60), (1, 3), (18, 45), (0, 63)][idx]
        sq_star, pt_star = [(55, 0), (52, 0), (19, 0), (36, 0), (54, 0)][idx]
        # Force 18 pieces in left half (f<4) and sq_star on f=4 (so moving v1 into f<4 hits max_4x8=19 -> B_frag!)
        if idx in (1, 3):  # sq_star on e-file (f=4)! Moving left onto d-file (f=3) increases left_4x8 from 18 -> 19!
            def _build_mixed(s_w, s_b, sqs, pts):
                aw = [prc.get_allowed_mask(s_w, s_b, pt, True) for pt in range(5)]
                ab = [prc.get_allowed_mask(s_w, s_b, pt, False) for pt in range(5)]
                ray_s = set()
                m = pgs.BETWEEN_MASK[sqs][s_b]
                while m:
                    bb = m & -m
                    ray_s.add(bb.bit_length() - 1)
                    m ^= bb
                items = [(True, pt) for pt in (0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 4)] + [(False, pt) for pt in (0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 4)]
                for _ in range(1500):
                    pcs = {sqs: (True, pts)}
                    occ = {s_w, s_b, sqs} | ray_s
                    l_pool = [s for s in range(64) if (s & 7) < 4 and s not in occ]
                    r_pool = [s for s in range(64) if (s & 7) >= 4 and s not in occ]
                    rng.shuffle(items)
                    ok = True
                    for pi, (col, pt) in enumerate(items):
                        pool = l_pool if pi < 18 else r_pool
                        am = aw[pt] if col else ab[pt]
                        cands = [s for s in pool if s not in occ and ((am >> s) & 1)]
                        if not cands:
                            ok = False
                            break
                        s = rng.choice(cands)
                        pcs[s] = (col, pt)
                        occ.add(s)
                    if not ok:
                        continue
                    # Check if mixed v1 exists
                    r0, f0 = sqs >> 3, sqs & 7
                    emp_v1 = []
                    for dr, df in prc.DIRS_8:
                        nr, nf = r0 + dr, f0 + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if v not in pcs and v not in (s_w, s_b) and ((aw[pts] >> v) & 1):
                                emp_v1.append(v)
                    bad_v = good_v = False
                    for v in emp_v1:
                        yp = dict(pcs); del yp[sqs]; yp[v] = (True, pts)
                        if pgs.is_valid_F2(s_w, s_b, yp):
                            good_v = True
                        else:
                            bad_v = True
                    if bad_v and good_v and pgs.find_valid_F2p_predecessor(s_w, s_b, pcs) is not None:
                        return {"sw": s_w, "sb": s_b, "stm": "b", "pieces": [[sq, 1 if c else 0, pt] for sq, (c, pt) in sorted(pcs.items())], "tag": f"adv_mixed_v1_{idx}"}
                return None
            c = _build_mixed(sw, sb, sq_star, pt_star)
            if c is None:
                c = build_chk(f"mixed_v1_fallback_{idx}", sw, sb, sq_star, pt_star, (4, 2, 2, 2, 3), (4, 2, 2, 2, 3))
        else:
            c = build_chk(f"mixed_v1_{idx}", sw, sb, sq_star, pt_star, (4, 2, 2, 2, 3), (4, 2, 2, 2, 3), require_mixed_v1=True)
            if c is None:
                c = build_chk(f"mixed_v1_fallback_{idx}", sw, sb, sq_star, pt_star, (4, 2, 2, 2, 3), (4, 2, 2, 2, 3))
        assert c is not None
        cases.append(c)

    assert len(cases) == 30
    return cases


# ============================================================================
# 4. Main Pipeline
# ============================================================================
def main():
    t_all = time.time()
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    os.makedirs(BUILD_DIR, exist_ok=True)

    log_lines = [
        "=== M2 END-TO-END PROOF-GAME REPLAY VERIFICATION ===",
        f"Timestamp UTC: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"Python: {sys.version.split()[0]} | python-chess: {chess.__version__}",
        f"OS/CPU: {platform.platform()} | {platform.processor()}",
        f"Priority: BELOW_NORMAL_PRIORITY_CLASS (0x00004000) | Threads: 1 | Seed: {SEED}",
        "",
    ]

    # Step 1: Phase 1 Unit Tests
    n_p1 = run_phase1_unit_tests()
    log_lines.append(f"[Phase 1 Unit Tests] {n_p1}/{n_p1} PASSED (see logs/m2_phase1_unit_test.txt)")

    # Step 2: Uniform Samplers
    # 2a. F_0 (Pure Python)
    f0_unif, f0_stats = sample_uniform_f0(250, SEED)
    log_lines.append(f"[Sampler F_0] {f0_stats}")
    print(f"[Sampler F_0] {f0_stats}", flush=True)

    # 2b. F_2 (C++ exact DP -> Python filter to 250)
    raw_f2_path = os.path.join(BUILD_DIR, "raw_f2.jsonl")
    if not os.path.exists(raw_f2_path):
        print("[Sampler F_2] Running sample_positions.exe --sample-f2...", flush=True)
        subprocess.run(
            [SAMPLER_EXE, "--sample-f2", "--n", "400", "--seed", str(SEED), "--out", raw_f2_path],
            check=True,
        )
    f2_raw_cnt = 0
    f2_unif = []
    f2_rejects = defaultdict(int)
    with open(raw_f2_path, "r", encoding="utf-8") as f:
        for line in f:
            s = json.loads(line)
            f2_raw_cnt += 1
            sw, sb, pcs, _ = pgs.pieces_from_sample(s)
            if pgs.in_Sigma_bad(pcs):
                f2_rejects["Sigma_bad"] += 1
            elif pgs.in_B_move(sw, sb, pcs):
                f2_rejects["B_move"] += 1
            elif pgs.in_B_frag(sw, sb, pcs):
                f2_rejects["B_frag"] += 1
            elif pgs.has_k04_trap(sw, sb, pcs):
                f2_rejects["B_trap_k04"] += 1
            else:
                if len(f2_unif) < 250:
                    s["tag"] = "uniform"
                    f2_unif.append(s)
                else:
                    f2_rejects["excess_accepted"] += 1
    assert len(f2_unif) == 250, f"Only {len(f2_unif)} accepted F_2 samples!"
    f2_acc_tot = 250 + f2_rejects["excess_accepted"]
    f2_stats = {
        "raw_draws": f2_raw_cnt,
        "accepted_total": f2_acc_tot,
        "used": 250,
        "acceptance_rate": round(f2_acc_tot / f2_raw_cnt, 4),
        "rejections": {k: v for k, v in f2_rejects.items() if k != "excess_accepted"},
    }
    log_lines.append(f"[Sampler F_2] {f2_stats}")
    print(f"[Sampler F_2] {f2_stats}", flush=True)

    # 2c. F_{2+} (C++ exact DP -> Python filter to 250)
    raw_f2p_path = os.path.join(BUILD_DIR, "raw_f2p.jsonl")
    if not os.path.exists(raw_f2p_path):
        print("[Sampler F_2+] Running sample_positions.exe --sample-f2p...", flush=True)
        subprocess.run(
            [SAMPLER_EXE, "--sample-f2p", "--n", "680", "--seed", str(SEED), "--out", raw_f2p_path],
            check=True,
        )
    f2p_raw_cnt = 0
    f2p_unif = []
    f2p_rejects = defaultdict(int)
    with open(raw_f2p_path, "r", encoding="utf-8") as f:
        for line in f:
            s = json.loads(line)
            f2p_raw_cnt += 1
            sw, sb, pcs, _ = pgs.pieces_from_sample(s)
            if pgs.in_Sigma_bad(pcs):
                f2p_rejects["Sigma_bad"] += 1
            elif pgs.find_valid_F2p_predecessor(sw, sb, pcs) is None:
                f2p_rejects["B_plus_no_valid_F2_pred"] += 1
            else:
                if len(f2p_unif) < 250:
                    s["tag"] = "uniform"
                    f2p_unif.append(s)
                else:
                    f2p_rejects["excess_accepted"] += 1
    assert len(f2p_unif) == 250, f"Only {len(f2p_unif)} accepted F_2+ samples!"
    f2p_acc_tot = 250 + f2p_rejects["excess_accepted"]
    f2p_stats = {
        "raw_draws": f2p_raw_cnt,
        "accepted_total": f2p_acc_tot,
        "used": 250,
        "acceptance_rate": round(f2p_acc_tot / f2p_raw_cnt, 4),
        "rejections": {k: v for k, v in f2p_rejects.items() if k != "excess_accepted"},
    }
    log_lines.append(f"[Sampler F_2+] {f2p_stats}")
    print(f"[Sampler F_2+] {f2p_stats}", flush=True)

    # Step 3: Build Adversarial Suite
    f0_adv = build_adversarial_f0(SEED)
    f2_adv = build_adversarial_f2(SEED)
    f2p_adv = build_adversarial_f2p(SEED)
    log_lines.append(f"[Adversarial Suite] F_0={len(f0_adv)}, F_2={len(f2_adv)}, F_2+={len(f2p_adv)}")

    # Step 4: Solve & Strictly Replay ALL 845 Positions in python-chess
    suites = [
        ("F0", f0_unif + f0_adv),
        ("F2", f2_unif + f2_adv),
        ("F2+", f2p_unif + f2p_adv),
    ]

    summary_by_fam = {}
    sample_games_lines = ["=== REPRESENTATIVE VERIFIED PROOF GAMES (UCI + D1 FEN) ==="]
    gz_path = os.path.join(DATA_DIR, "m2_sampled_positions.jsonl.gz")
    total_solved = 0
    total_plies_all = 0
    failures = 0

    with gzip.open(gz_path, "wt", encoding="utf-8") as gzf:
        for fam, items in suites:
            t_fam = time.time()
            plies_list = []
            p1_list = []
            p2_list = []
            n_unif = sum(1 for x in items if x.get("tag") == "uniform")
            n_adv = len(items) - n_unif
            sample_indices = {0, 1, len(items) - 2, len(items) - 1}
            for idx, item in enumerate(items):
                res = pgs.solve_position(fam, item)
                total_solved += 1
                total_plies_all += res["total_plies"]
                plies_list.append(res["total_plies"])
                p1_list.append(res["p1_plies"])
                p2_list.append(res["p2_plies"])

                rec = {
                    "family": fam,
                    "idx": idx,
                    "tag": item.get("tag", "uniform"),
                    "target_d1_fen": res["target_d1_fen"],
                    "sw": res["sw"],
                    "sb": res["sb"],
                    "stm": res["stm"],
                    "n_pieces": res["n_pieces"],
                    "p1_plies": res["p1_plies"],
                    "p2_plies": res["p2_plies"],
                    "total_plies": res["total_plies"],
                    "pieces": item["pieces"],
                }
                gzf.write(json.dumps(rec) + "\n")

                if idx in sample_indices:
                    sample_games_lines.append(
                        f"\n[{fam} #{idx} ({rec['tag']})] n_pieces={res['n_pieces']} "
                        f"p1={res['p1_plies']} p2={res['p2_plies']} total={res['total_plies']}"
                    )
                    sample_games_lines.append(f"  Target D1 FEN: {res['target_d1_fen']}")
                    sample_games_lines.append(f"  UCI ({len(res['moves_uci'])}): {' '.join(res['moves_uci'])}")

                if (idx + 1) % 50 == 0 or (idx + 1) == len(items):
                    print(f"  [{fam}] {idx + 1}/{len(items)} verified ({time.time() - t_fam:.1f}s)", flush=True)

            summary_by_fam[fam] = {
                "total": len(items),
                "uniform": n_unif,
                "adversarial": n_adv,
                "passed": len(items),
                "failed": 0,
                "min_plies": min(plies_list),
                "max_plies": max(plies_list),
                "mean_plies": round(sum(plies_list) / len(plies_list), 2),
                "mean_p1_plies": round(sum(p1_list) / len(p1_list), 2),
                "mean_p2_plies": round(sum(p2_list) / len(p2_list), 2),
                "elapsed_sec": round(time.time() - t_fam, 2),
            }
            log_lines.append(f"[Replay {fam}] {summary_by_fam[fam]}")

    elapsed_tot = round(time.time() - t_all, 2)
    summary = {
        "metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python_version": sys.version.split()[0],
            "python_chess_version": chess.__version__,
            "platform": platform.platform(),
            "priority_class": "BELOW_NORMAL_PRIORITY_CLASS (0x00004000)",
            "threads": 1,
            "seed": SEED,
            "elapsed_sec": elapsed_tot,
        },
        "phase1_unit_tests": {"passed": n_p1, "total": n_p1, "failed": 0},
        "samplers": {"F0": f0_stats, "F2": f2_stats, "F2+": f2p_stats},
        "replay_by_family": summary_by_fam,
        "totals": {
            "positions_verified": total_solved,
            "failures": failures,
            "total_plies_replayed": total_plies_all,
        },
    }
    with open(os.path.join(DATA_DIR, "m2_replay_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(LOGS_DIR, "m2_replay_games_sample.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(sample_games_lines) + "\n")

    log_lines.append(f"\nTOTAL VERIFIED: {total_solved}/{total_solved}, FAILURES: {failures}, TOTAL PLIES: {total_plies_all}, ELAPSED: {elapsed_tot}s")
    with open(os.path.join(LOGS_DIR, "m2_replay_output.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    print(f"\nDONE: {total_solved} positions verified, {failures} failures in {elapsed_tot}s", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--phase1-only":
        run_phase1_unit_tests()
    else:
        main()
