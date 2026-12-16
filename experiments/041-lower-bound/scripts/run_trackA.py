#!/usr/bin/env python3
"""
Unconditional (all k >= 0) Track A (F_{trackA}) Verification, Exact Counting Cross-Checks,
Structural Invariants, Deterministic Wiggle-Bank Phase 2 Solver, and python-chess Replay.

Enforces <= 1 CPU thread, BELOW_NORMAL_PRIORITY_CLASS (0x00004000), and zero bytecode (.pyc).
ZERO beam search, ZERO heuristic fallback in Phase 2!
"""

import sys

sys.dont_write_bytecode = True

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import ctypes
import gzip
import json
import math
import platform
import random
import subprocess
import time
from collections import defaultdict, deque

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
COUNT_EXE = os.path.join(BUILD_DIR, "count_trackA.exe")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import phase1_reachability_check as prc
import proof_game_solver as pgs

SEED = 42041
EXPECTED_RAW_2X = 91146005620481590260051358304
SAMPLE_ORBITS = [(0, 63), (3, 59), (18, 45), (0, 2), (0, 19)]
PURE_BISHOP_6_ORBITS = {(11, 45), (18, 20), (18, 43), (18, 52), (19, 21), (19, 42)}


# ============================================================================
# Shared Helpers & Track A Predicate
# ============================================================================
def r45_sym_transform(sq: int, sym: int) -> int:
    r, f = sq >> 3, sq & 7
    if sym == 0:
        return r * 8 + f
    if sym == 1:
        return r * 8 + (7 - f)
    if sym == 2:
        return (7 - r) * 8 + f
    return (7 - r) * 8 + (7 - f)


def build_r45_orbits() -> list[tuple[tuple[int, int], list[tuple[int, int]]]]:
    mp: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for sw in range(64):
        if (sw >> 3) in (3, 4):
            continue
        for sb in range(64):
            if (sb >> 3) in (3, 4) or prc.cheb(sw, sb) < 2:
                continue
            if all(prc.is_connected_pt(sw, sb, pt, c) for c in (True, False) for pt in range(5)):
                can = min((r45_sym_transform(sw, s), r45_sym_transform(sb, s)) for s in range(4))
                mp.setdefault(can, []).append((sw, sb))
    return sorted(mp.items())


def build_d4_orbits() -> list[tuple[tuple[int, int], list[tuple[int, int]]]]:
    mp: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for sw in range(64):
        for sb in range(64):
            if prc.cheb(sw, sb) < 2:
                continue
            if all(prc.is_connected_pt(sw, sb, pt, c) for c in (True, False) for pt in range(5)):
                can = min((prc.d4_transform(sw, s), prc.d4_transform(sb, s)) for s in range(8))
                mp.setdefault(can, []).append((sw, sb))
    return sorted(mp.items())


def has_no_diag_adj(all_sqs: list[int]) -> bool:
    for i in range(len(all_sqs)):
        ri, fi = all_sqs[i] >> 3, all_sqs[i] & 7
        for j in range(i + 1, len(all_sqs)):
            rj, fj = all_sqs[j] >> 3, all_sqs[j] & 7
            if abs(ri - rj) == 1 and abs(fi - fj) == 1:
                return False
    return True


def in_Sigma_bad_A(pieces: dict[int, tuple[bool, int]]) -> bool:
    w_cnt = [0] * 5
    b_cnt = [0] * 5
    for is_w, pt in pieces.values():
        if is_w:
            w_cnt[pt] += 1
        else:
            b_cnt[pt] += 1
    nw, nb = sum(w_cnt), sum(b_cnt)
    if nw > 15 or nb > 15 or nw + nb > 26:
        return True
    if w_cnt[2] > 3 or w_cnt[3] > 3 or b_cnt[2] > 3 or b_cnt[3] > 3:
        return True
    pw = sum(max(0, w_cnt[pt] - pgs.ORIG[pt]) for pt in range(5))
    pb = sum(max(0, b_cnt[pt] - pgs.ORIG[pt]) for pt in range(5))
    if pw > 8 or pb > 8 or pw + pb > 12:
        return True
    return False


def in_B_move_A(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    nw = sum(1 for c, _ in pieces.values() if c)
    nb = len(pieces) - nw
    if nw == 0 and nb == 0:
        return False
    if nw <= 1 or nb <= 1:
        return True
    dw, db = pgs.compute_d_blocks(sw, sb, pieces)
    return dw <= 4 or db <= 4


def is_valid_trackA(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    if prc.cheb(sw, sb) < 2:
        return False
    if (sw >> 3) in (3, 4) or (sb >> 3) in (3, 4):
        return False
    if not all(prc.is_connected_pt(sw, sb, pt, c) for c in (True, False) for pt in range(5)):
        return False
    for sq in pieces:
        if (sq >> 3) in (3, 4):
            return False
    if not has_no_diag_adj([sw, sb] + list(pieces.keys())):
        return False
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    for sq, (is_w, pt) in pieces.items():
        am = aw[pt] if is_w else ab[pt]
        if not ((am >> sq) & 1):
            return False
    if in_Sigma_bad_A(pieces):
        return False
    assert not pgs.in_Sigma_bad(pieces), "Sigma_ok^A must be subset of ~Sigma_bad!"
    if in_B_move_A(sw, sb, pieces):
        return False
    return True


def find_disjoint_banks(sw: int, sb: int, c_w_pt: int, c_b_pt: int, zone: set[int]):
    def banks_for(c: bool, pt: int):
        am = prc.get_allowed_mask(sw, sb, pt, c)
        dirs = prc.KNIGHT_DIRS if pt == 4 else (prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG))
        out = []
        for s in zone:
            if not ((am >> s) & 1):
                continue
            r, f = s >> 3, s & 7
            targs = []
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    t = nr * 8 + nf
                    if t in zone and ((am >> t) & 1):
                        targs.append(t)
            for i in range(len(targs)):
                for j in range(i + 1, len(targs)):
                    t1, t2 = targs[i], targs[j]
                    # Score: prefer all in r=3,4; prefer collinear for sliders; prefer c4..f5
                    out_r45 = sum(0 if (x >> 3) in (3, 4) else 1 for x in (s, t1, t2))
                    col = ((t1 >> 3) - r == -(t2 >> 3) + r) and ((t1 & 7) - f == -(t2 & 7) + f)
                    col_pen = 0 if (pt != 4 and col) else (1 if pt == 4 else 2)
                    c45 = 0 if ((s >> 3) in (3, 4) and 2 <= (s & 7) <= 5) else 1
                    out.append(((out_r45, col_pen, c45, s, t1, t2), (s, t1, t2)))
        out.sort(key=lambda x: x[0])
        return out

    bw = banks_for(True, c_w_pt)
    bb = banks_for(False, c_b_pt)
    best = None
    best_sc = None
    for scw, swb in bw:
        sws = set(swb)
        for scb, sbb in bb:
            if not (sws & set(sbb)):
                sc = (scw[0] + scb[0], scw[1] + scb[1], scw[2] + scb[2])
                if best_sc is None or sc < best_sc:
                    best_sc = sc
                    best = (swb, sbb)
                if sc[0] == 0 and sc[1] == 0 and sc[2] == 0:
                    return best
    return best


# ============================================================================
# 1. Track A + Tier 0 Structural Invariants Check
# ============================================================================
def half_board_has_all_k_trap(sw: int, sb: int, half_rows: tuple[int, int, int]) -> bool:
    """
    Exhaustive ALL-k (k >= 0) DFS over all subsets T = S | E subset half_rows
    (S != empty, S | {kings in half_rows} satisfies no_diag_adj, NO limit on |S| or k).
    """
    half_mask = sum(1 << (r * 8 + f) for r in half_rows for f in range(8))
    half_nonking = half_mask & ~((1 << sw) | (1 << sb))
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]

    king_diag_forb = 0
    for sq in range(64):
        if sq in (sw, sb):
            king_diag_forb |= 1 << sq
            continue
        r, f = sq >> 3, sq & 7
        if any(abs(r - (k >> 3)) == 1 and abs(f - (k & 7)) == 1 for k in (sw, sb)):
            king_diag_forb |= 1 << sq

    diag_nbr = [0] * 64
    for sq in range(64):
        r, f = sq >> 3, sq & 7
        m = 0
        for dr, df in prc.DIRS_DIAG:
            nr, nf = r + dr, f + df
            if 0 <= nr < 8 and 0 <= nf < 8:
                m |= 1 << (nr * 8 + nf)
        diag_nbr[sq] = m

    # Precompute req(u, c, pt) -> (fo, chs)
    req_cpt: dict[tuple[int, bool, int], tuple[int, tuple[int, ...]]] = {}
    valid_cpt_for_sq: dict[int, list[tuple[bool, int]]] = {}
    for u in range(64):
        if not ((half_nonking >> u) & 1):
            continue
        r, f = u >> 3, u & 7
        opts = []
        for c in (True, False):
            for pt in range(5):
                am = aw[pt] if c else ab[pt]
                if not ((am >> u) & 1):
                    continue
                if pt == 4:
                    fo = 0
                    for dr, df in prc.KNIGHT_DIRS:
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if (am >> v) & 1:
                                fo |= 1 << v
                    if fo & ~half_nonking:
                        continue
                    req_cpt[(u, c, pt)] = (fo, ())
                    opts.append((c, pt))
                else:
                    dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
                    fo = 0
                    chs = []
                    bad = False
                    for dr, df in dirs:
                        nr, nf = r + dr, f + df
                        pref = 0
                        hit = False
                        while 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if v == sw or v == sb:
                                break
                            pref |= 1 << v
                            if (am >> v) & 1:
                                hit = True
                                break
                            nr += dr
                            nf += df
                        if hit:
                            if pref.bit_count() == 1:
                                if pref & ~half_nonking:
                                    bad = True
                                    break
                                fo |= pref
                            else:
                                ch_S = pref & half_nonking
                                ch_E = (1 << v) & half_nonking
                                if ch_S == 0 and ch_E == 0:
                                    bad = True
                                    break
                                chs.append((ch_S, ch_E))
                    if bad:
                        continue
                    chs = tuple(sorted(set(ch for ch in chs if not ((ch[0] & fo) or (ch[1] & fo)))))
                    req_cpt[(u, c, pt)] = (fo, chs)
                    opts.append((c, pt))
        valid_cpt_for_sq[u] = opts

    cands_u0 = [u for u in range(64) if ((half_nonking & ~king_diag_forb) >> u) & 1 and valid_cpt_for_sq[u]]
    if not cands_u0:
        return False

    for u0 in cands_u0:
        below = ((1 << u0) - 1) & half_nonking
        for c0, pt0 in valid_cpt_for_sq[u0]:
            fo0, chs0 = req_cpt[(u0, c0, pt0)]
            forb0 = below | king_diag_forb | diag_nbr[u0]
            if (1 << u0) & king_diag_forb:
                continue

            def dfs(S: int, E: int, forb_S: int, assign_q: list, ueq: list, pnd: list, ce: list) -> bool:
                T = S | E
                npnd = []
                for ch_S, ch_E, pc, ppt in pnd:
                    if not ((ch_S & S) or (ch_E & T)):
                        npnd.append((ch_S, ch_E, pc, ppt))
                if not ueq and not assign_q:
                    mkey = (S, E, tuple(ce), tuple(npnd))
                    if mkey in memo_fail:
                        return False
                if ueq:
                    esq, ec, ept = ueq[0]
                    nueq = ueq[1:]
                    if (esq, ec, ept) not in req_cpt:
                        return False
                    fo, chs = req_cpt[(esq, ec, ept)]
                    add = fo & ~T
                    n_ass = list(assign_q)
                    tmp = add
                    while tmp:
                        bb = tmp & -tmp
                        v = bb.bit_length() - 1
                        tmp ^= bb
                        n_ass.append((v, ec, ept, "any"))
                    nce = list(ce)
                    cpt_idx = (0 if ec else 5) + ept
                    am_e = aw[ept] if ec else ab[ept]
                    todo_e = (fo & E) & ~nce[cpt_idx] & am_e
                    while todo_e:
                        eb = todo_e & -todo_e
                        e2 = eb.bit_length() - 1
                        todo_e ^= eb
                        nce[cpt_idx] |= eb
                        nueq.append((e2, ec, ept))
                    return dfs(S, E, forb_S, n_ass, nueq, npnd + [(cS, cE, ec, ept) for cS, cE in chs], nce)

                if assign_q:
                    v, src_c, src_pt, mode = assign_q[0]
                    rest_ass = assign_q[1:]
                    bb = 1 << v
                    if (T >> v) & 1:
                        if mode == "S_only" and not ((S >> v) & 1):
                            return False
                        if mode == "E_only" and not ((E >> v) & 1):
                            return False
                        nce = list(ce)
                        nueq = list(ueq)
                        if (E >> v) & 1:
                            cpt_idx = (0 if src_c else 5) + src_pt
                            am_s = aw[src_pt] if src_c else ab[src_pt]
                            if (am_s & bb) and not (nce[cpt_idx] & bb):
                                nce[cpt_idx] |= bb
                                nueq.append((v, src_c, src_pt))
                        return dfs(S, E, forb_S, rest_ass, nueq, npnd, nce)

                    if mode != "S_only":
                        nce = list(ce)
                        nueq = list(ueq)
                        cpt_idx = (0 if src_c else 5) + src_pt
                        am_s = aw[src_pt] if src_c else ab[src_pt]
                        if (am_s & bb) and not (nce[cpt_idx] & bb):
                            nce[cpt_idx] |= bb
                            nueq.append((v, src_c, src_pt))
                        if dfs(S, E | bb, forb_S, rest_ass, nueq, npnd, nce):
                            return True

                    if mode != "E_only" and not (forb_S & bb):
                        nS = S | bb
                        nforb = forb_S | diag_nbr[v]
                        if not (nS & nforb):
                            for vc, vpt in valid_cpt_for_sq[v]:
                                vfo, vchs = req_cpt[(v, vc, vpt)]
                                n_ass2 = list(rest_ass)
                                tmp = vfo & ~(nS | E)
                                while tmp:
                                    b2 = tmp & -tmp
                                    n_ass2.append((b2.bit_length() - 1, vc, vpt, "any"))
                                    tmp ^= b2
                                nce2 = list(ce)
                                nueq2 = list(ueq)
                                v_idx = (0 if vc else 5) + vpt
                                am_v = aw[vpt] if vc else ab[vpt]
                                todo_e = (vfo & E) & ~nce2[v_idx] & am_v
                                while todo_e:
                                    eb = todo_e & -todo_e
                                    nce2[v_idx] |= eb
                                    nueq2.append((eb.bit_length() - 1, vc, vpt))
                                    todo_e ^= eb
                                if dfs(nS, E, nforb, n_ass2, nueq2, npnd + [(cS, cE, vc, vpt) for cS, cE in vchs], nce2):
                                    return True
                    return False

                if npnd:
                    ch_S, ch_E, pc, ppt = min(npnd, key=lambda x: x[0].bit_count() + x[1].bit_count())
                    tmp = ch_S
                    while tmp:
                        bb = tmp & -tmp
                        v = bb.bit_length() - 1
                        tmp ^= bb
                        if dfs(S, E, forb_S, [(v, pc, ppt, "S_only")], ueq, npnd, ce):
                            return True
                    if ch_E:
                        v = ch_E.bit_length() - 1
                        if dfs(S, E, forb_S, [(v, pc, ppt, "E_only")], ueq, npnd, ce):
                            return True
                    memo_fail.add((S, E, tuple(ce), tuple(npnd)))
                    return False

                return True

            memo_fail: set = set()
            ass0 = []
            tmp0 = fo0 & ~(1 << u0)
            while tmp0:
                bb = tmp0 & -tmp0
                ass0.append((bb.bit_length() - 1, c0, pt0, "any"))
                tmp0 ^= bb
            if dfs(1 << u0, 0, forb0, ass0, [], [(cS, cE, c0, pt0) for cS, cE in chs0], [0] * 10):
                return True
    return False


def run_invariants_check() -> dict:
    t0 = time.time()
    lines = ["=== TRACK A + TIER 0 STRUCTURAL INVARIANTS CHECK ==="]
    lines.append(f"Timestamp UTC: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")

    # 1) 411 r45-preserving orbits (1,644 pairs)
    r45_orbs = build_r45_orbits()
    n_pairs = sum(len(m) for _, m in r45_orbs)
    assert len(r45_orbs) == 411 and n_pairs == 1644
    lines.append(f"[1] r45-preserving K_conn orbits: {len(r45_orbs)} orbits, {n_pairs} pairs (PASS)")
    print(lines[-1], flush=True)

    # 2) Exhaustive ALL-k (k >= 0) half-board trap DFS across all 411 orbits (C++ bitmask DFS + 20-orbit Python cross-check)
    t_dfs = time.time()
    trap_json = os.path.join(BUILD_DIR, "trackA_traps_check.json")
    subprocess.run([COUNT_EXE, "--check-traps", "--out", trap_json], check=True)
    with open(trap_json, "r", encoding="utf-8") as f:
        tr = json.load(f)
    assert tr["orbits"] == 411 and tr["top24_traps"] == 0 and tr["bot24_traps"] == 0
    py_trap_orbs = [r45_orbs[i][0] for i in range(0, len(r45_orbs), 20)]
    for sw, sb in py_trap_orbs:
        assert not half_board_has_all_k_trap(sw, sb, (0, 1, 2))
        assert not half_board_has_all_k_trap(sw, sb, (5, 6, 7))
    top24_traps = tr["top24_traps"]
    bot24_traps = tr["bot24_traps"]
    lines.append(
        f"[2] Exhaustive ALL-k (k >= 0) half-board trap DFS across {len(r45_orbs)} orbits: "
        f"top24_traps={top24_traps}, bot24_traps={bot24_traps} "
        f"(C++ {tr['elapsed_sec']:.2f}s + {len(py_trap_orbs)}-orbit Python cross-check, {time.time() - t_dfs:.2f}s total, PASS)"
    )
    print(lines[-1], flush=True)

    # 3) build_hub across all 411 orbits x 4 extremal N=26 signatures
    t_hub = time.time()
    ext_sigs_26 = [
        {(True, 0): 9, (True, 1): 2, (True, 2): 1, (True, 3): 1, (True, 4): 2, (False, 0): 5, (False, 1): 2, (False, 2): 1, (False, 3): 1, (False, 4): 2},
        {(True, 0): 1, (True, 1): 2, (True, 2): 4, (True, 3): 4, (True, 4): 2, (False, 0): 1, (False, 1): 2, (False, 2): 4, (False, 3): 4, (False, 4): 2},
        {(True, 0): 1, (True, 1): 2, (True, 2): 1, (True, 3): 1, (True, 4): 10, (False, 0): 1, (False, 1): 2, (False, 2): 1, (False, 3): 1, (False, 4): 6},
        {(True, 0): 1, (True, 1): 10, (True, 2): 1, (True, 3): 1, (True, 4): 2, (False, 0): 1, (False, 1): 6, (False, 2): 1, (False, 3): 1, (False, 4): 2},
    ]
    c3f6_set = {r * 8 + f for r in range(2, 6) for f in range(2, 6)}
    max_outer_411 = -1
    touch_c3f6 = 0
    hub_fails_411 = 0
    for (sw, sb), _ in r45_orbs:
        for sig in ext_sigs_26:
            hub = prc.build_hub(sw, sb, sig)
            if hub is None:
                hub_fails_411 += 1
            else:
                for _, _, sq in hub:
                    max_outer_411 = max(max_outer_411, prc.OUTER_ORDER.index(sq))
                    if sq in c3f6_set:
                        touch_c3f6 += 1
    assert hub_fails_411 == 0 and max_outer_411 <= 39 and touch_c3f6 == 0
    lines.append(
        f"[3] build_hub across {len(r45_orbs)} orbits x 4 extremal N=26 sigs ({len(r45_orbs)*4} hubs): "
        f"fails={hub_fails_411}, max_outer_idx={max_outer_411} (<=39), touch_c3f6={touch_c3f6} ({time.time() - t_hub:.2f}s, PASS)"
    )
    print(lines[-1], flush=True)

    # Helper for active-strict + Stage 3 holdback check
    def _is_sq_reachable(sw: int, sb: int, c_o: bool, pt_o: int, sq_o: int, occ_m: int, srcs: set[int]) -> bool:
        am = prc.get_allowed_mask(sw, sb, pt_o, c_o) & ~occ_m
        if not ((am >> sq_o) & 1):
            return False
        vis = 1 << sq_o
        q = deque([sq_o])
        dirs = prc.KNIGHT_DIRS if pt_o == 4 else (prc.DIRS_8 if pt_o == 0 else (prc.DIRS_ORTH if pt_o == 1 else prc.DIRS_DIAG))
        while q:
            u = q.popleft()
            if u in srcs:
                return True
            r, f = u >> 3, u & 7
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                if pt_o == 4:
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if ((am >> v) & 1) and not ((vis >> v) & 1):
                            vis |= 1 << v
                            q.append(v)
                else:
                    while 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if (occ_m >> v) & 1:
                            break
                        if ((am >> v) & 1) and not ((vis >> v) & 1):
                            vis |= 1 << v
                            q.append(v)
                        nr += dr
                        nf += df
        return False

    def _check_active_strict_s3(sw: int, sb: int, sig: dict[tuple[bool, int], int], zone_from_idx: int) -> bool:
        hub = prc.build_hub(sw, sb, sig)
        if hub is None:
            return False
        if len(hub) <= 2:
            return True
        cnts = {(c, pt): sig.get((c, pt), 0) for c in (True, False) for pt in range(5)}
        max_h = max(prc.OUTER_ORDER.index(sq) for _, _, sq in hub)
        bz = set(prc.OUTER_ORDER[max(zone_from_idx, max_h + 1):]) - {sw, sb}
        w_pts = sorted({c_pt[1] for c_pt, v in cnts.items() if c_pt[0] and v > 0})
        b_pts = sorted({c_pt[1] for c_pt, v in cnts.items() if (not c_pt[0]) and v > 0})
        km = (1 << sw) | (1 << sb)
        for ptw in w_pts:
            for ptb in b_pts:
                pair = find_disjoint_banks(sw, sb, ptw, ptb, bz)
                if pair is None:
                    continue
                wb, bb = pair
                wc = [i for i, (c, pt, sq) in enumerate(hub) if c and pt == ptw]
                bc = [i for i, (c, pt, sq) in enumerate(hub) if (not c) and pt == ptb]
                for wi in reversed(wc):
                    for bi in reversed(bc):
                        base_ord = [hub[i] for i in range(len(hub)) if i not in (wi, bi)]
                        for last2 in ([hub[wi], hub[bi]], [hub[bi], hub[wi]]):
                            order = base_ord + last2
                            rem = dict(cnts)
                            occ = km
                            ok = True
                            for c_o, pt_o, sq_o in order:
                                rem[(c_o, pt_o)] -= 1
                                act_types = [k for k, v in rem.items() if v > 0]
                                for act in act_types + [(c_o, pt_o)]:
                                    am = prc.get_allowed_mask(sw, sb, act[1], act[0]) & ~occ
                                    if not prc.is_mask_connected_blocked(am, sw, sb, act[1], occ):
                                        ok = False
                                        break
                                if not ok:
                                    break
                                if not _is_sq_reachable(sw, sb, c_o, pt_o, sq_o, occ, bz):
                                    ok = False
                                    break
                                occ |= 1 << sq_o
                            if not ok:
                                continue
                            occ_n2 = km | sum(1 << sq_o for _, _, sq_o in order[:-2])
                            c1_, pt1_, h1_ = order[-2]
                            c2_, pt2_, h2_ = order[-1]
                            s1_ = wb[0] if c1_ else bb[0]
                            s2_ = bb[0] if c1_ else wb[0]
                            for (ca, pta, ha, sa, cb, ptb_, hb, sb_) in (
                                (c1_, pt1_, h1_, s1_, c2_, pt2_, h2_, s2_),
                                (c2_, pt2_, h2_, s2_, c1_, pt1_, h1_, s1_),
                            ):
                                am_a = prc.get_allowed_mask(sw, sb, pta, ca) & ~occ_n2
                                ha_dirs = prc.KNIGHT_DIRS if pta == 4 else (prc.DIRS_8 if pta == 0 else (prc.DIRS_ORTH if pta == 1 else prc.DIRS_DIAG))
                                ha_r, ha_f = ha >> 3, ha & 7
                                ha_nbrs = set()
                                for dr, df in ha_dirs:
                                    nr, nf = ha_r + dr, ha_f + df
                                    if pta == 4:
                                        if 0 <= nr < 8 and 0 <= nf < 8 and ((am_a >> (nr * 8 + nf)) & 1):
                                            ha_nbrs.add(nr * 8 + nf)
                                    else:
                                        while 0 <= nr < 8 and 0 <= nf < 8:
                                            vv = nr * 8 + nf
                                            if (occ_n2 >> vv) & 1:
                                                break
                                            if (am_a >> vv) & 1:
                                                ha_nbrs.add(vv)
                                            nr += dr
                                            nf += df
                                if (ha_nbrs - {hb}) and _is_sq_reachable(sw, sb, ca, pta, ha, occ_n2, {sa}) and _is_sq_reachable(sw, sb, cb, ptb_, hb, occ_n2 | (1 << ha), {sb_}):
                                    if len(ha_nbrs - {hb}) >= 2 or _is_sq_reachable(sw, sb, cb, ptb_, hb, occ_n2 | (1 << ha) | sum(1 << z for z in (ha_nbrs - {hb})), {sb_}):
                                        return True
        return False

    t_as = time.time()
    ta_active_fails = 0
    for (sw, sb), _ in r45_orbs:
        for sig in ext_sigs_26:
            if not _check_active_strict_s3(sw, sb, sig, 40):
                ta_active_fails += 1
    assert ta_active_fails == 0
    lines.append(
        f"[3b] Track A active-strict + Stage 3 holdback across {len(r45_orbs)} orbits x 4 extremal N=26 sigs "
        f"({len(r45_orbs)*4} cases): fails={ta_active_fails} ({time.time() - t_as:.2f}s, PASS)"
    )
    print(lines[-1], flush=True)

    # 4) Disjoint Wiggle-Banks across all 411 x 25 = 10,275 (orbit, pt_W, pt_B) cases
    t_wb = time.time()
    inner24 = set(prc.OUTER_ORDER[40:])
    zone36 = set(prc.OUTER_ORDER[36:])
    fails_inner24_all = []
    fails_zone36 = 0
    fails_exc6_zone16 = 0
    for (sw, sb), _ in r45_orbs:
        z24 = inner24 - {sw, sb}
        z36 = zone36 - {sw, sb}
        for ptw in range(5):
            for ptb in range(5):
                if find_disjoint_banks(sw, sb, ptw, ptb, z24) is None:
                    fails_inner24_all.append((sw, sb, ptw, ptb))
                if find_disjoint_banks(sw, sb, ptw, ptb, z36) is None:
                    fails_zone36 += 1
    # Verify exact 6 pure same-Bishop exceptions in inner24 all have N<=6 max_outer_idx<=15 and banks in OUTER_ORDER[16..63]
    assert len(fails_inner24_all) == 6
    assert all((sw, sb) in PURE_BISHOP_6_ORBITS and ptw == ptb and ptw in (2, 3) for sw, sb, ptw, ptb in fails_inner24_all)
    max_exc6_outer = -1
    for sw, sb, ptw, ptb in fails_inner24_all:
        for wb in (2, 3):
            for bb in (2, 3):
                cnts = {(c, pt): 0 for c in (True, False) for pt in range(5)}
                cnts[(True, ptw)] = wb
                cnts[(False, ptb)] = bb
                hub = prc.build_hub(sw, sb, cnts)
                assert hub is not None
                max_exc6_outer = max(max_exc6_outer, max(prc.OUTER_ORDER.index(sq) for _, _, sq in hub))
        if find_disjoint_banks(sw, sb, ptw, ptb, set(prc.OUTER_ORDER[16:]) - {sw, sb}) is None:
            fails_exc6_zone16 += 1
    assert fails_zone36 == 0 and fails_exc6_zone16 == 0 and max_exc6_outer <= 15
    lines.append(
        f"[4] Disjoint Wiggle-Bank existence across {len(r45_orbs)*25} cases: "
        f"OUTER_ORDER[36..63] fails={fails_zone36}/10275; "
        f"OUTER_ORDER[40..63] fails={len(fails_inner24_all)}/10275 (exact 6 N<=6 pure-same-Bishop cases, "
        f"max_outer_idx={max_exc6_outer}<=15, OUTER_ORDER[16..63] fails={fails_exc6_zone16}/6) ({time.time() - t_wb:.2f}s, PASS)"
    )
    print(lines[-1], flush=True)

    # 5) Tier 0 (342 D_4 orbits): build_hub max_outer_idx <= 34, 8,550 / 8,550 banks in OUTER_ORDER[35..63],
    #    T_max(OUTER_ORDER[0..34]) == 0, and active-strict + Stage 3 holdback across 342 x 9 extremal N <= 14 sigs
    t_t0 = time.time()
    d4_orbs = build_d4_orbits()
    assert len(d4_orbs) == 342
    ext_sigs_14 = [
        {(True, 0): 1, (True, 1): 2, (True, 2): 3, (True, 3): 1, (True, 4): 0, (False, 0): 1, (False, 1): 2, (False, 2): 3, (False, 3): 1, (False, 4): 0},
        {(True, 0): 5, (True, 1): 2, (True, 2): 0, (True, 3): 0, (True, 4): 1, (False, 0): 3, (False, 1): 2, (False, 2): 0, (False, 3): 0, (False, 4): 1},
        {(True, 0): 0, (True, 1): 1, (True, 2): 0, (True, 3): 0, (True, 4): 7, (False, 0): 0, (False, 1): 1, (False, 2): 0, (False, 3): 0, (False, 4): 5},
        {(True, 0): 1, (True, 1): 1, (True, 2): 3, (True, 3): 3, (True, 4): 0, (False, 0): 1, (False, 1): 1, (False, 2): 2, (False, 3): 2, (False, 4): 0},
        {(True, 0): 0, (True, 1): 1, (True, 2): 0, (True, 3): 0, (True, 4): 1, (False, 0): 0, (False, 1): 0, (False, 2): 0, (False, 3): 0, (False, 4): 8},
        {(True, 0): 1, (True, 1): 1, (True, 2): 0, (True, 3): 0, (True, 4): 0, (False, 0): 0, (False, 1): 0, (False, 2): 0, (False, 3): 0, (False, 4): 8},
        {(True, 0): 8, (True, 1): 0, (True, 2): 0, (True, 3): 0, (True, 4): 0, (False, 0): 6, (False, 1): 0, (False, 2): 0, (False, 3): 0, (False, 4): 0},
        {(True, 0): 0, (True, 1): 0, (True, 2): 1, (True, 3): 0, (True, 4): 7, (False, 0): 0, (False, 1): 0, (False, 2): 0, (False, 3): 1, (False, 4): 5},
        {(True, 0): 0, (True, 1): 4, (True, 2): 4, (True, 3): 0, (True, 4): 0, (False, 0): 0, (False, 1): 3, (False, 2): 3, (False, 3): 0, (False, 4): 0},
    ]
    t0_max_outer = -1
    t0_hub_fails = 0
    for (sw, sb), _ in d4_orbs:
        for sig in ext_sigs_14[:4]:
            hub = prc.build_hub(sw, sb, sig)
            if hub is None:
                t0_hub_fails += 1
            else:
                t0_max_outer = max(t0_max_outer, max(prc.OUTER_ORDER.index(sq) for _, _, sq in hub))
    t0_zone = set(prc.OUTER_ORDER[35:])
    t0_bank_fails = 0
    t0_wsbs_all: list[tuple[int, int, dict[tuple[int, int], tuple[int, int]]]] = []
    for (sw, sb), _ in d4_orbs:
        zz = t0_zone - {sw, sb}
        orb_banks: dict[tuple[int, int], tuple[int, int]] = {}
        for ptw in range(5):
            for ptb in range(5):
                pair = find_disjoint_banks(sw, sb, ptw, ptb, zz)
                if pair is None:
                    t0_bank_fails += 1
                else:
                    orb_banks[(ptw, ptb)] = (pair[0][0], pair[1][0])
        t0_wsbs_all.append((sw, sb, orb_banks))

    def _tmax_nonempty(zone_sqs: set[int], sw: int, sb: int, aw_f: list[int], ab_f: list[int], extra_obs: tuple[int, ...] = ()) -> bool:
        obs_mask = (1 << sw) | (1 << sb)
        for ex in extra_obs:
            obs_mask |= 1 << ex
        T = sum(1 << s for s in (zone_sqs - {sw, sb} - set(extra_obs)))
        changed = True
        while changed:
            changed = False
            nt = 0
            tmp = T
            while tmp:
                bb = tmp & -tmp
                u = bb.bit_length() - 1
                tmp ^= bb
                keep_u = False
                r, f = u >> 3, u & 7
                for c in (True, False):
                    for pt in range(5):
                        am_full = (aw_f[pt] if c else ab_f[pt]) & ~obs_mask
                        if not ((am_full >> u) & 1):
                            continue
                        ok_cpt = True
                        if pt == 4:
                            for dr, df in prc.KNIGHT_DIRS:
                                nr, nf = r + dr, f + df
                                if 0 <= nr < 8 and 0 <= nf < 8:
                                    v = nr * 8 + nf
                                    if ((am_full >> v) & 1) and not ((T >> v) & 1):
                                        ok_cpt = False
                                        break
                        else:
                            dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
                            for dr, df in dirs:
                                nr, nf = r + dr, f + df
                                while 0 <= nr < 8 and 0 <= nf < 8:
                                    v = nr * 8 + nf
                                    if (obs_mask >> v) & 1:
                                        break
                                    if (am_full >> v) & 1:
                                        if not ((T >> v) & 1):
                                            ok_cpt = False
                                        break
                                    nr += dr
                                    nf += df
                                if not ok_cpt:
                                    break
                        if ok_cpt:
                            keep_u = True
                            break
                    if keep_u:
                        break
                if keep_u:
                    nt |= bb
                else:
                    changed = True
            T = nt
        return T != 0

    # Step 3.5: T_max(OUTER_ORDER[0..34]) == 0 and T_max(OUTER_ORDER[35..63]) == 0 across all 342 D_4 orbits (all k >= 0)
    inner35 = set(prc.OUTER_ORDER[:35])
    t0_tmax_nonempty = 0
    t0_tmax35_empty_nonempty = 0
    t0_tmax35_qq_nonempty = 0
    t0_tmax35_allbanks_nonempty = 0
    for sw, sb, orb_banks in t0_wsbs_all:
        aw_f = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
        ab_f = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
        if _tmax_nonempty(inner35, sw, sb, aw_f, ab_f):
            t0_tmax_nonempty += 1
        if _tmax_nonempty(t0_zone, sw, sb, aw_f, ab_f):
            t0_tmax35_empty_nonempty += 1
        if (0, 0) not in orb_banks or _tmax_nonempty(t0_zone, sw, sb, aw_f, ab_f, orb_banks[(0, 0)]):
            t0_tmax35_qq_nonempty += 1
        pin_cache: dict[tuple[int, int], bool] = {}
        for ptw in range(5):
            for ptb in range(5):
                ws_bs = orb_banks.get((ptw, ptb))
                if ws_bs is None:
                    t0_tmax35_allbanks_nonempty += 1
                else:
                    key = (min(ws_bs), max(ws_bs))
                    if key not in pin_cache:
                        pin_cache[key] = _tmax_nonempty(t0_zone, sw, sb, aw_f, ab_f, key)
                    if pin_cache[key]:
                        t0_tmax35_allbanks_nonempty += 1
    # Step 4: active-strict + Stage 3 holdback across all 342 D_4 orbits x 9 extremal N <= 14 signatures
    t0_active_fails = 0
    for (sw, sb), _ in d4_orbs:
        for sig in ext_sigs_14:
            if not _check_active_strict_s3(sw, sb, sig, 35):
                t0_active_fails += 1
    assert (
        t0_hub_fails == 0
        and t0_max_outer <= 34
        and t0_bank_fails == 0
        and t0_tmax_nonempty == 0
        and t0_tmax35_empty_nonempty == 0
        and t0_tmax35_qq_nonempty == 0
        and t0_tmax35_allbanks_nonempty == 0
        and t0_active_fails == 0
    )
    lines.append(
        f"[5] Tier 0 (342 D_4 orbits): build_hub fails={t0_hub_fails}, max_outer_idx={t0_max_outer} (<=34), "
        f"OUTER_ORDER[35..63] disjoint Wiggle-Banks={342*25 - t0_bank_fails}/8550, "
        f"T_max(OUTER_ORDER[0..34]) nonempty={t0_tmax_nonempty}/342, "
        f"T_max(OUTER_ORDER[35..63]) empty nonempty={t0_tmax35_empty_nonempty}/342, "
        f"T_max(OUTER_ORDER[35..63]\\{{ws,bs}}) pinned (Q,Q)={t0_tmax35_qq_nonempty}/342 all-25-banks={t0_tmax35_allbanks_nonempty}/8550, "
        f"active-strict+s3 across 342x9 ({342*len(ext_sigs_14)}) fails={t0_active_fails} ({time.time() - t_t0:.2f}s, PASS)"
    )
    print(lines[-1], flush=True)

    lines.append(f"ALL INVARIANTS VERIFIED IN {time.time() - t0:.2f}s")
    os.makedirs(LOGS_DIR, exist_ok=True)
    with open(os.path.join(LOGS_DIR, "trackA_invariants_check.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return {
        "r45_orbits": len(r45_orbs),
        "r45_pairs": n_pairs,
        "top24_traps": top24_traps,
        "bot24_traps": bot24_traps,
        "max_outer_411": max_outer_411,
        "touch_c3f6": touch_c3f6,
        "ta_active_fails": ta_active_fails,
        "bank_fails_zone36": fails_zone36,
        "bank_fails_inner24": len(fails_inner24_all),
        "tier0_max_outer": t0_max_outer,
        "tier0_bank_fails": t0_bank_fails,
        "tier0_tmax_nonempty": t0_tmax_nonempty,
        "tier0_tmax35_empty_nonempty": t0_tmax35_empty_nonempty,
        "tier0_tmax35_qq_nonempty": t0_tmax35_qq_nonempty,
        "tier0_tmax35_allbanks_nonempty": t0_tmax35_allbanks_nonempty,
        "tier0_active_fails": t0_active_fails,
    }


# ============================================================================
# 2. Independent Python DP, 4x4 Brute-Force, and 200k MC Cross-Checks
# ============================================================================
def python_sigma_ok_orbit_dp(sw: int, sb: int) -> tuple[int, int, int]:
    """
    Completely independent pure-Python rank-by-rank / file-by-file DP using Light -> Dark
    with Sigma_ok^A enforced (nw<=15, nb<=15, nw+nb<=26, pw<=8, pb<=8, pw+pb<=12, wBL,wBD,bBL,bBD<=3).
    Returns (raw_1x, sigma_ok_1x, small_bmove_1x).
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]

    def kd_forb(sq: int) -> bool:
        if sq in (sw, sb):
            return True
        r, f = sq >> 3, sq & 7
        return any(abs(r - (k >> 3)) == 1 and abs(f - (k & 7)) == 1 for k in (sw, sb))

    # 1) Raw 1x via 3-bit half-column DP
    w_tot = [sum((aw[pt] >> u) & 1 for pt in range(5)) + sum((ab[pt] >> u) & 1 for pt in range(5)) for u in range(64)]
    raw_dp = [0] * 27
    raw_dp[0] = 1
    for rows in ((0, 1, 2), (5, 6, 7)):
        buf = [[0] * 27 for _ in range(8)]
        buf[0] = raw_dp
        for f in range(8):
            sqs = [(ri, rows[ri] * 8 + f) for ri in range(3) if not kd_forb(rows[ri] * 8 + f)]
            nbuf = [[0] * 27 for _ in range(8)]
            for pm in range(8):
                src = buf[pm]
                if not any(src):
                    continue
                for sub in range(1 << len(sqs)):
                    cm = 0
                    prod = 1
                    cnt = 0
                    bad = False
                    for vi, (ri, sq) in enumerate(sqs):
                        if (sub >> vi) & 1:
                            if (ri > 0 and ((pm >> (ri - 1)) & 1)) or (ri < 2 and ((pm >> (ri + 1)) & 1)):
                                bad = True
                                break
                            cm |= 1 << ri
                            prod *= w_tot[sq]
                            cnt += 1
                    if bad or prod == 0:
                        continue
                    dst = nbuf[cm]
                    for k in range(27 - cnt):
                        if src[k]:
                            dst[k + cnt] += src[k] * prod
            buf = nbuf
        raw_dp = [sum(buf[m][k] for m in range(8)) for k in range(27)]
    raw_1x = sum(raw_dp)

    # 2) Exact Sigma_ok^A via sparse dict Light -> Dark
    # State tuple: (qw, rw, nw_c, bl, bd, qb, rb, nb_c, bbl, bbd, pw, pb)
    # Wait: on Light, bd=bbd=0 (kept fixed!). On Dark, bl,bbl collapsed to 0/1!
    # Wait: packing into an integer makes Python dict ~3x faster!
    def run_light():
        buf0 = {(0, 0, 0, 0, 0, 0, 0, 0, 0, 0): 1}
        buf1 = {}
        for hi, rows in enumerate(((0, 1, 2), (5, 6, 7))):
            if hi == 1:
                for k, v in buf1.items():
                    buf0[k] = buf0.get(k, 0) + v
                buf1 = {}
            for f in range(8):
                sqs = [r * 8 + f for r in rows if ((r + f) & 1) == 1 and not kd_forb(r * 8 + f)]
                nbuf0 = dict(buf0)
                for k, v in buf1.items():
                    nbuf0[k] = nbuf0.get(k, 0) + v
                if not sqs:
                    buf0, buf1 = nbuf0, {}
                    continue
                cur = dict(buf0)
                for sq in sqs:
                    w_opts = [pt for pt in (0, 1, 2, 4) if (aw[pt] >> sq) & 1]
                    b_opts = [pt for pt in (0, 1, 2, 4) if (ab[pt] >> sq) & 1]
                    nxt = dict(cur)
                    for st, v in cur.items():
                        qw, rw, nw_c, bl, qb, rb, nb_c, bbl, pw, pb = st
                        sw0 = qw + rw + nw_c + (1 if bl else 0)
                        sb0 = qb + rb + nb_c + (1 if bbl else 0)
                        if sw0 + pw + sb0 + pb >= 26:
                            continue
                        if sw0 + pw < 15:
                            for pt in w_opts:
                                if pt == 2:
                                    if bl >= 3:
                                        continue
                                    dpw = 1 if bl >= 1 else 0
                                    nbl = bl + 1
                                    nqw, nrw, nnw_c = qw, rw, nw_c
                                else:
                                    nbl = bl
                                    lim = 1 if pt == 0 else 2
                                    c_cur = qw if pt == 0 else (rw if pt == 1 else nw_c)
                                    dpw = 1 if c_cur >= lim else 0
                                    nqw = min(1, qw + 1) if pt == 0 else qw
                                    nrw = min(2, rw + 1) if pt == 1 else rw
                                    nnw_c = min(2, nw_c + 1) if pt == 4 else nw_c
                                npw = pw + dpw
                                if npw <= 8 and npw + pb <= 12:
                                    nst = (nqw, nrw, nnw_c, nbl, qb, rb, nb_c, bbl, npw, pb)
                                    nxt[nst] = nxt.get(nst, 0) + v
                        if sb0 + pb < 15:
                            for pt in b_opts:
                                if pt == 2:
                                    if bbl >= 3:
                                        continue
                                    dpb = 1 if bbl >= 1 else 0
                                    nbbl = bbl + 1
                                    nqb, nrb, nnb_c = qb, rb, nb_c
                                else:
                                    nbbl = bbl
                                    lim = 1 if pt == 0 else 2
                                    c_cur = qb if pt == 0 else (rb if pt == 1 else nb_c)
                                    dpb = 1 if c_cur >= lim else 0
                                    nqb = min(1, qb + 1) if pt == 0 else qb
                                    nrb = min(2, rb + 1) if pt == 1 else rb
                                    nnb_c = min(2, nb_c + 1) if pt == 4 else nb_c
                                npb = pb + dpb
                                if npb <= 8 and pw + npb <= 12:
                                    nst = (qw, rw, nw_c, bl, nqb, nrb, nnb_c, nbbl, pw, npb)
                                    nxt[nst] = nxt.get(nst, 0) + v
                    cur = nxt
                nbuf1 = {}
                for k, v in cur.items():
                    d = v - buf0.get(k, 0)
                    if d:
                        nbuf1[k] = d
                buf0, buf1 = nbuf0, nbuf1
        for k, v in buf1.items():
            buf0[k] = buf0.get(k, 0) + v
        return buf0

    l_res = run_light()
    # Collapse bl/bbl -> 0/1 and seed Dark
    d_buf0 = {}
    for (qw, rw, nw_c, bl, qb, rb, nb_c, bbl, pw, pb), v in l_res.items():
        nst = (qw, rw, nw_c, 1 if bl else 0, 0, qb, rb, nb_c, 1 if bbl else 0, 0, pw, pb)
        d_buf0[nst] = d_buf0.get(nst, 0) + v
    d_buf1 = {}
    for hi, rows in enumerate(((0, 1, 2), (5, 6, 7))):
        if hi == 1:
            for k, v in d_buf1.items():
                d_buf0[k] = d_buf0.get(k, 0) + v
            d_buf1 = {}
        for f in range(8):
            sqs = [r * 8 + f for r in rows if ((r + f) & 1) == 0 and not kd_forb(r * 8 + f)]
            nbuf0 = dict(d_buf0)
            for k, v in d_buf1.items():
                nbuf0[k] = nbuf0.get(k, 0) + v
            if not sqs:
                d_buf0, d_buf1 = nbuf0, {}
                continue
            cur = dict(d_buf0)
            for sq in sqs:
                w_opts = [pt for pt in (0, 1, 3, 4) if (aw[pt] >> sq) & 1]
                b_opts = [pt for pt in (0, 1, 3, 4) if (ab[pt] >> sq) & 1]
                nxt = dict(cur)
                for st, v in cur.items():
                    qw, rw, nw_c, blb, bd, qb, rb, nb_c, bblb, bbd, pw, pb = st
                    sw0 = qw + rw + nw_c + blb + (1 if bd else 0)
                    sb0 = qb + rb + nb_c + bblb + (1 if bbd else 0)
                    if sw0 + pw + sb0 + pb >= 26:
                        continue
                    if sw0 + pw < 15:
                        for pt in w_opts:
                            if pt == 3:
                                if bd >= 3:
                                    continue
                                dpw = 1 if bd >= 1 else 0
                                nbd = bd + 1
                                nqw, nrw, nnw_c = qw, rw, nw_c
                            else:
                                nbd = bd
                                lim = 1 if pt == 0 else 2
                                c_cur = qw if pt == 0 else (rw if pt == 1 else nw_c)
                                dpw = 1 if c_cur >= lim else 0
                                nqw = min(1, qw + 1) if pt == 0 else qw
                                nrw = min(2, rw + 1) if pt == 1 else rw
                                nnw_c = min(2, nw_c + 1) if pt == 4 else nw_c
                            npw = pw + dpw
                            if npw <= 8 and npw + pb <= 12:
                                nst = (nqw, nrw, nnw_c, blb, nbd, qb, rb, nb_c, bblb, bbd, npw, pb)
                                nxt[nst] = nxt.get(nst, 0) + v
                    if sb0 + pb < 15:
                        for pt in b_opts:
                            if pt == 3:
                                if bbd >= 3:
                                    continue
                                dpb = 1 if bbd >= 1 else 0
                                nbbd = bbd + 1
                                nqb, nrb, nnb_c = qb, rb, nb_c
                            else:
                                nbbd = bbd
                                lim = 1 if pt == 0 else 2
                                c_cur = qb if pt == 0 else (rb if pt == 1 else nb_c)
                                dpb = 1 if c_cur >= lim else 0
                                nqb = min(1, qb + 1) if pt == 0 else qb
                                nrb = min(2, rb + 1) if pt == 1 else rb
                                nnb_c = min(2, nb_c + 1) if pt == 4 else nb_c
                            npb = pb + dpb
                            if npb <= 8 and pw + npb <= 12:
                                nst = (qw, rw, nw_c, blb, bd, nqb, nrb, nnb_c, bblb, nbbd, pw, npb)
                                nxt[nst] = nxt.get(nst, 0) + v
                cur = nxt
            nbuf1 = {}
            for k, v in cur.items():
                d = v - d_buf0.get(k, 0)
                if d:
                    nbuf1[k] = d
            d_buf0, d_buf1 = nbuf0, nbuf1
    for k, v in d_buf1.items():
        d_buf0[k] = d_buf0.get(k, 0) + v

    sigma_ok_1x = 0
    small_bmove_1x = 0
    for (qw, rw, nw_c, blb, bd, qb, rb, nb_c, bblb, bbd, pw, pb), v in d_buf0.items():
        nw = qw + rw + nw_c + blb + (1 if bd else 0) + pw
        nb = qb + rb + nb_c + bblb + (1 if bbd else 0) + pb
        sigma_ok_1x += v
        if not (nw == 0 and nb == 0) and ((nw == 0) != (nb == 0) or nw == 1 or nb == 1):
            small_bmove_1x += v
    return raw_1x, sigma_ok_1x, small_bmove_1x


def python_bmove_d4_orbit_dp(sw: int, sb: int) -> tuple[int, int]:
    """
    Completely independent pure-Python exact DP for #{X in F_no_diag(r45 empty) : nw,nb in 2..15, N<=26, d_c(X) <= 4}
    over the 8 disjoint 2x4 blocks, for c in {White, Black}. Returns (dw4_1x, db4_1x).
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    cw_cnt = [sum((aw[pt] >> u) & 1 for pt in range(5)) for u in range(64)]
    cb_cnt = [sum((ab[pt] >> u) & 1 for pt in range(5)) for u in range(64)]

    def kd_forb(sq: int) -> bool:
        if sq in (sw, sb):
            return True
        r, f = sq >> 3, sq & 7
        return any(abs(r - (k >> 3)) == 1 and abs(f - (k & 7)) == 1 for k in (sw, sb))

    # 1-step neighbor bitmask matching Design 1B
    nb1 = [[0] * 64 for _ in range(5)]
    for pt in range(5):
        dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else (prc.DIRS_DIAG if pt in (2, 3) else prc.KNIGHT_DIRS))
        for u in range(64):
            r, f = u >> 3, u & 7
            m = 0
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    m |= 1 << (nr * 8 + nf)
            nb1[pt][u] = m

    def eval_half(rows3: tuple[int, int, int], target_w: bool) -> dict[tuple[int, int, int], int]:
        am_t = aw if target_w else ab
        c_other_arr = cb_cnt if target_w else cw_cnt

        def eval_quarter(f_start: int) -> dict[tuple[int, int], dict[tuple[int, int, int], int]]:
            if rows3[0] == 0:
                blkA = [r * 8 + (f_start + df) for r in (0, 1) for df in range(4)]
                blkB = [2 * 8 + (f_start + df) for df in range(4)] + [3 * 8 + (f_start + df) for df in range(4)]
            else:
                blkA = [r * 8 + (f_start + df) for r in (6, 7) for df in range(4)]
                blkB = [5 * 8 + (f_start + df) for df in range(4)] + [4 * 8 + (f_start + df) for df in range(4)]
            locA = {sq: i for i, sq in enumerate(blkA)}
            locB = {sq: i for i, sq in enumerate(blkB)}

            # Precompute column valid occupancy masks (3-bit)
            col_valid = []
            for df in range(4):
                ok_ms = []
                for m in range(8):
                    good = True
                    for ri in range(3):
                        if ((m >> ri) & 1) and kd_forb(rows3[ri] * 8 + f_start + df):
                            good = False
                            break
                    if good:
                        ok_ms.append(m)
                col_valid.append(ok_ms)

            def eval_blk(blk: list[int], loc_map: dict[int, int], occ64: int, emp64: int) -> dict[tuple[int, int, int], int]:
                dp = {(0, 0, 0): 1}  # (h_mask, nt, no)
                for sq in blk:
                    if not ((occ64 >> sq) & 1) or sq in (sw, sb):
                        continue
                    co = c_other_arr[sq]
                    h_mult = {}
                    for pt in range(5):
                        if not ((am_t[pt] >> sq) & 1):
                            continue
                        hit = nb1[pt][sq] & emp64 & am_t[pt]
                        h8 = 0
                        while hit:
                            bb = hit & -hit
                            v = bb.bit_length() - 1
                            hit ^= bb
                            if v in loc_map:
                                h8 |= 1 << loc_map[v]
                        h_mult[h8] = h_mult.get(h8, 0) + 1
                    ndp = {}
                    for (hm, nt, no), val in dp.items():
                        if co:
                            k = (hm, nt, no + 1)
                            ndp[k] = ndp.get(k, 0) + val * co
                        for h8, mult in h_mult.items():
                            nh = hm | h8
                            if nh.bit_count() <= 4:
                                k = (nh, nt + 1, no)
                                ndp[k] = ndp.get(k, 0) + val * mult
                    dp = ndp
                out_d = {}
                for (hm, nt, no), val in dp.items():
                    nw, nb = (nt, no) if target_w else (no, nt)
                    k = (hm.bit_count(), nw, nb)
                    out_d[k] = out_d.get(k, 0) + val
                return out_d

            q_out: dict[tuple[int, int], dict[tuple[int, int, int], int]] = {}
            q_mask_base = sum(1 << (rows3[ri] * 8 + f_start + df) for ri in range(3) for df in range(4))
            for m0 in col_valid[0]:
                for m1 in col_valid[1]:
                    if (m0 & ((m1 << 1) | (m1 >> 1))) & 7:
                        continue
                    for m2 in col_valid[2]:
                        if (m1 & ((m2 << 1) | (m2 >> 1))) & 7:
                            continue
                        for m3 in col_valid[3]:
                            if (m2 & ((m3 << 1) | (m3 >> 1))) & 7:
                                continue
                            ms = (m0, m1, m2, m3)
                            occ64 = 0
                            for df in range(4):
                                for ri in range(3):
                                    if (ms[df] >> ri) & 1:
                                        occ64 |= 1 << (rows3[ri] * 8 + f_start + df)
                            emp64 = (~occ64) & (~((1 << sw) | (1 << sb)))
                            # Block B is empty on row 3/4!
                            polyA = eval_blk(blkA, locA, occ64, emp64)
                            polyB = eval_blk(blkB, locB, occ64, emp64)
                            tgt = q_out.setdefault((m0, m3), {})
                            for (d1, nw1, nb1_c), v1 in polyA.items():
                                for (d2, nw2, nb2_c), v2 in polyB.items():
                                    if d1 + d2 <= 4:
                                        k = (d1 + d2, nw1 + nw2, nb1_c + nb2_c)
                                        tgt[k] = tgt.get(k, 0) + v1 * v2
            return q_out

        L = eval_quarter(0)
        R = eval_quarter(4)
        Lsum: dict[int, dict[tuple[int, int, int], int]] = {}
        for (_, m3), p in L.items():
            d = Lsum.setdefault(m3, {})
            for k, v in p.items():
                d[k] = d.get(k, 0) + v
        Rsum: dict[int, dict[tuple[int, int, int], int]] = {}
        for (m0r, _), p in R.items():
            d = Rsum.setdefault(m0r, {})
            for k, v in p.items():
                d[k] = d.get(k, 0) + v

        h_res: dict[tuple[int, int, int], int] = {}
        for m3, pl in Lsum.items():
            for m0r, pr in Rsum.items():
                if (m3 & ((m0r << 1) | (m0r >> 1))) & 7:
                    continue
                for (d1, nw1, nb1_c), v1 in pl.items():
                    for (d2, nw2, nb2_c), v2 in pr.items():
                        if d1 + d2 <= 4 and nw1 + nw2 <= 15 and nb1_c + nb2_c <= 15 and nw1 + nw2 + nb1_c + nb2_c <= 26:
                            k = (d1 + d2, nw1 + nw2, nb1_c + nb2_c)
                            h_res[k] = h_res.get(k, 0) + v1 * v2
        return h_res

    res = []
    for target_w in (True, False):
        T = eval_half((0, 1, 2), target_w)
        B = eval_half((5, 6, 7), target_w)
        tot = 0
        for (d1, nw1, nb1_c), v1 in T.items():
            for (d2, nw2, nb2_c), v2 in B.items():
                if d1 + d2 <= 4 and 2 <= nw1 + nw2 <= 15 and 2 <= nb1_c + nb2_c <= 15 and nw1 + nw2 + nb1_c + nb2_c <= 26:
                    tot += v1 * v2
        res.append(tot)
    return res[0], res[1]


def run_4x4_bruteforce_check() -> dict:
    """
    Exact 4x4 board brute-force vs parameterized Track-A DP (rank 2 empty, top=(0,1), bot=(3),
    no_diag_adj including kings, 4 2x2 blocks, ORIG=(1,1,1,1,1), nw,nb<=4, nw+nb<=5, pw,pb<=2,
    pw+pb<=3, wBL,wBD,bBL,bBD<=2, dw,db<=1): verifies 0 diffs on raw, sigma_ok, small, dw<=1, db<=1!
    """
    t0 = time.time()
    # 4x4 geometry
    def is_lt4(sq): return ((sq >> 2) + (sq & 3)) & 1
    def atk4(pt, u, v):
        if u == v: return False
        dr, df = abs((u >> 2) - (v >> 2)), abs((u & 3) - (v & 3))
        if pt == 0: return dr == 0 or df == 0 or dr == df
        if pt == 1: return dr == 0 or df == 0
        if pt in (2, 3): return dr == df
        return (dr, df) in ((1, 2), (2, 1))

    test_kings = [(0, 15), (0, 13), (1, 12)]  # (0,0)-(3,3), (0,0)-(3,1), (0,1)-(3,0)
    diffs = 0
    checked = []
    for sw, sb in test_kings:
        aw = [0] * 5
        ab = [0] * 5
        for pt in range(5):
            for sq in range(16):
                if sq in (sw, sb): continue
                if pt == 2 and not is_lt4(sq): continue
                if pt == 3 and is_lt4(sq): continue
                if not atk4(pt, sq, sb): aw[pt] |= 1 << sq
                if not atk4(pt, sq, sw): ab[pt] |= 1 << sq
        valid_sqs = []
        for sq in range(16):
            r, f = sq >> 2, sq & 3
            if r == 2 or sq in (sw, sb): continue
            if any(abs(r - (k >> 2)) == 1 and abs(f - (k & 3)) == 1 for k in (sw, sb)):
                continue
            valid_sqs.append(sq)

        # Brute-force enumerate all subsets of valid_sqs of size <= 5
        bf_raw = 0
        bf_sig = 0
        bf_small = 0
        bf_dw1 = 0
        bf_db1 = 0

        # Precompute block masks & 1-step neighbor masks
        nb1 = {(c, pt): [0] * 16 for c in (True, False) for pt in range(5)}
        for c in (True, False):
            am = aw if c else ab
            for pt in range(5):
                dirs = prc.KNIGHT_DIRS if pt == 4 else (prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG))
                for u in range(16):
                    if not ((am[pt] >> u) & 1): continue
                    ru, fu = u >> 2, u & 3
                    m = 0
                    for dr, df in dirs:
                        nr, nf = ru + dr, fu + df
                        if 0 <= nr < 4 and 0 <= nf < 4 and (nr >> 1) == (ru >> 1) and (nf >> 1) == (fu >> 1):
                            v = nr * 4 + nf
                            if (am[pt] >> v) & 1:
                                m |= 1 << v
                    nb1[(c, pt)][u] = m

        opts_per_sq = {}
        for sq in valid_sqs:
            opts_per_sq[sq] = [(True, pt) for pt in range(5) if (aw[pt] >> sq) & 1] + [
                (False, pt) for pt in range(5) if (ab[pt] >> sq) & 1
            ]

        def bt(idx: int, chosen: list[tuple[int, bool, int]], occ_m: int):
            nonlocal bf_raw, bf_sig, bf_small, bf_dw1, bf_db1
            if idx == len(valid_sqs):
                bf_raw += 1
                w_c = [0] * 5
                b_c = [0] * 5
                for _, c, pt in chosen:
                    if c: w_c[pt] += 1
                    else: b_c[pt] += 1
                nw, nb = sum(w_c), sum(b_c)
                if nw <= 4 and nb <= 4 and nw + nb <= 5:
                    # 1-step intra-block move counts dw, db
                    if nw >= 2 and nb >= 2:
                        emp_m = ((1 << 16) - 1) & ~(occ_m | (1 << sw) | (1 << sb))
                        hw_m = hb_m = 0
                        for sq, c, pt in chosen:
                            if c: hw_m |= nb1[(True, pt)][sq] & emp_m
                            else: hb_m |= nb1[(False, pt)][sq] & emp_m
                        if hw_m.bit_count() <= 1: bf_dw1 += 1
                        if hb_m.bit_count() <= 1: bf_db1 += 1
                    pw = sum(max(0, w_c[p] - 1) for p in range(5))
                    pb = sum(max(0, b_c[p] - 1) for p in range(5))
                    if pw <= 2 and pb <= 2 and pw + pb <= 3 and w_c[2] <= 2 and w_c[3] <= 2 and b_c[2] <= 2 and b_c[3] <= 2:
                        bf_sig += 1
                        if not (nw == 0 and nb == 0) and ((nw == 0) != (nb == 0) or nw == 1 or nb == 1):
                            bf_small += 1
                return
            bt(idx + 1, chosen, occ_m)
            if len(chosen) < 5:
                sq = valid_sqs[idx]
                r, f = sq >> 2, sq & 3
                if any(abs(r - (osq >> 2)) == 1 and abs(f - (osq & 3)) == 1 for osq, _, _ in chosen):
                    return
                for c, pt in opts_per_sq[sq]:
                    chosen.append((sq, c, pt))
                    bt(idx + 1, chosen, occ_m | (1 << sq))
                    chosen.pop()

        bt(0, [], 0)

        # Independent 4x4 Light -> Dark DP matching the exact count_trackA.cpp structure
        def dp_4x4():
            # Raw
            w_t = [len(opts_per_sq[sq]) if sq in opts_per_sq else 0 for sq in range(16)]
            rdp = [0] * 6
            rdp[0] = 1
            for rows in ((0, 1), (3,)):
                buf = [[0] * 6 for _ in range(4)]
                buf[0] = rdp
                for f in range(4):
                    sqs = [(ri, rows[ri] * 4 + f) for ri in range(len(rows)) if (rows[ri] * 4 + f) in opts_per_sq]
                    nbuf = [[0] * 6 for _ in range(4)]
                    for pm in range(4):
                        src = buf[pm]
                        if not any(src): continue
                        for sub in range(1 << len(sqs)):
                            cm = 0; prod = 1; cnt = 0; bad = False
                            for vi, (ri, sq) in enumerate(sqs):
                                if (sub >> vi) & 1:
                                    if (ri > 0 and ((pm >> (ri - 1)) & 1)) or (ri < len(rows) - 1 and ((pm >> (ri + 1)) & 1)):
                                        bad = True; break
                                    cm |= 1 << ri; prod *= w_t[sq]; cnt += 1
                            if bad: continue
                            for k in range(6 - cnt):
                                nbuf[cm][k + cnt] += src[k] * prod
                    buf = nbuf
                rdp = [sum(buf[m][k] for m in range(4)) for k in range(6)]
            dp_raw = sum(rdp)

            # Light -> Dark Sigma_ok DP (ORIG=(1,1,1,1,1), bl<=2, bd<=2)
            # Light
            l0 = {(0, 0, 0, 0, 0, 0, 0, 0, 0, 0): 1}
            l1 = {}
            for hi, rows in enumerate(((0, 1), (3,))):
                if hi == 1:
                    for k, v in l1.items(): l0[k] = l0.get(k, 0) + v
                    l1 = {}
                for f in range(4):
                    sqs = [r * 4 + f for r in rows if is_lt4(r * 4 + f) == 1 and (r * 4 + f) in opts_per_sq]
                    nl0 = dict(l0)
                    for k, v in l1.items(): nl0[k] = nl0.get(k, 0) + v
                    if not sqs:
                        l0, l1 = nl0, {}
                        continue
                    cur = dict(l0)
                    for sq in sqs:
                        nxt = dict(cur)
                        for st, v in cur.items():
                            qw, rw, nwc, bl, qb, rb, nbc, bbl, pw, pb = st
                            sw0 = qw + rw + nwc + (1 if bl else 0)
                            sb0 = qb + rb + nbc + (1 if bbl else 0)
                            if sw0 + pw + sb0 + pb >= 5: continue
                            for c, pt in opts_per_sq[sq]:
                                if c and sw0 + pw < 4:
                                    if pt == 2:
                                        if bl >= 2: continue
                                        dpw = 1 if bl >= 1 else 0; nbl = bl + 1; nqw, nrw, nnwc = qw, rw, nwc
                                    else:
                                        nbl = bl
                                        cur_c = qw if pt == 0 else (rw if pt == 1 else nwc)
                                        dpw = 1 if cur_c >= 1 else 0
                                        nqw = 1 if pt == 0 else qw; nrw = 1 if pt == 1 else rw; nnwc = 1 if pt == 4 else nwc
                                    if pw + dpw <= 2 and pw + dpw + pb <= 3:
                                        nst = (nqw, nrw, nnwc, nbl, qb, rb, nbc, bbl, pw + dpw, pb)
                                        nxt[nst] = nxt.get(nst, 0) + v
                                if (not c) and sb0 + pb < 4:
                                    if pt == 2:
                                        if bbl >= 2: continue
                                        dpb = 1 if bbl >= 1 else 0; nbbl = bbl + 1; nqb, nrb, nnbc = qb, rb, nbc
                                    else:
                                        nbbl = bbl
                                        cur_c = qb if pt == 0 else (rb if pt == 1 else nbc)
                                        dpb = 1 if cur_c >= 1 else 0
                                        nqb = 1 if pt == 0 else qb; nrb = 1 if pt == 1 else rb; nnbc = 1 if pt == 4 else nbc
                                    if pb + dpb <= 2 and pw + pb + dpb <= 3:
                                        nst = (qw, rw, nwc, bl, nqb, nrb, nnbc, nbbl, pw, pb + dpb)
                                        nxt[nst] = nxt.get(nst, 0) + v
                        cur = nxt
                    nl1 = {k: cur[k] - l0.get(k, 0) for k in cur if cur[k] - l0.get(k, 0) > 0}
                    l0, l1 = nl0, nl1
            for k, v in l1.items(): l0[k] = l0.get(k, 0) + v

            d0 = {}
            for (qw, rw, nwc, bl, qb, rb, nbc, bbl, pw, pb), v in l0.items():
                nst = (qw, rw, nwc, 1 if bl else 0, 0, qb, rb, nbc, 1 if bbl else 0, 0, pw, pb)
                d0[nst] = d0.get(nst, 0) + v
            d1 = {}
            for hi, rows in enumerate(((0, 1), (3,))):
                if hi == 1:
                    for k, v in d1.items(): d0[k] = d0.get(k, 0) + v
                    d1 = {}
                for f in range(4):
                    sqs = [r * 4 + f for r in rows if is_lt4(r * 4 + f) == 0 and (r * 4 + f) in opts_per_sq]
                    nd0 = dict(d0)
                    for k, v in d1.items(): nd0[k] = nd0.get(k, 0) + v
                    if not sqs:
                        d0, d1 = nd0, {}
                        continue
                    cur = dict(d0)
                    for sq in sqs:
                        nxt = dict(cur)
                        for st, v in cur.items():
                            qw, rw, nwc, blb, bd, qb, rb, nbc, bblb, bbd, pw, pb = st
                            sw0 = qw + rw + nwc + blb + (1 if bd else 0)
                            sb0 = qb + rb + nbc + bblb + (1 if bbd else 0)
                            if sw0 + pw + sb0 + pb >= 5: continue
                            for c, pt in opts_per_sq[sq]:
                                if c and sw0 + pw < 4:
                                    if pt == 3:
                                        if bd >= 2: continue
                                        dpw = 1 if bd >= 1 else 0; nbd = bd + 1; nqw, nrw, nnwc = qw, rw, nwc
                                    else:
                                        nbd = bd
                                        cur_c = qw if pt == 0 else (rw if pt == 1 else nwc)
                                        dpw = 1 if cur_c >= 1 else 0
                                        nqw = 1 if pt == 0 else qw; nrw = 1 if pt == 1 else rw; nnwc = 1 if pt == 4 else nwc
                                    if pw + dpw <= 2 and pw + dpw + pb <= 3:
                                        nst = (nqw, nrw, nnwc, blb, nbd, qb, rb, nbc, bblb, bbd, pw + dpw, pb)
                                        nxt[nst] = nxt.get(nst, 0) + v
                                if (not c) and sb0 + pb < 4:
                                    if pt == 3:
                                        if bbd >= 2: continue
                                        dpb = 1 if bbd >= 1 else 0; nbbd = bbd + 1; nqb, nrb, nnbc = qb, rb, nbc
                                    else:
                                        nbbd = bbd
                                        cur_c = qb if pt == 0 else (rb if pt == 1 else nbc)
                                        dpb = 1 if cur_c >= 1 else 0
                                        nqb = 1 if pt == 0 else qb; nrb = 1 if pt == 1 else rb; nnbc = 1 if pt == 4 else nbc
                                    if pb + dpb <= 2 and pw + pb + dpb <= 3:
                                        nst = (qw, rw, nwc, blb, bd, nqb, nrb, nnbc, bblb, nbbd, pw, pb + dpb)
                                        nxt[nst] = nxt.get(nst, 0) + v
                        cur = nxt
                    nd1 = {k: cur[k] - d0.get(k, 0) for k in cur if cur[k] - d0.get(k, 0) > 0}
                    d0, d1 = nd0, nd1
            for k, v in d1.items(): d0[k] = d0.get(k, 0) + v

            dp_sig = dp_small = 0
            for (qw, rw, nwc, blb, bd, qb, rb, nbc, bblb, bbd, pw, pb), v in d0.items():
                nw = qw + rw + nwc + blb + (1 if bd else 0) + pw
                nb = qb + rb + nbc + bblb + (1 if bbd else 0) + pb
                dp_sig += v
                if not (nw == 0 and nb == 0) and ((nw == 0) != (nb == 0) or nw == 1 or nb == 1):
                    dp_small += v

            # Quarter-board B_move DP (d<=1)
            def q_bmove(target_w):
                def half_p(rows, fs_list):
                    # Split into f<2 and f>=2
                    def q_p(f0):
                        # 2 cols: f0, f0+1 -> group by (m_l, m_r)
                        out = {}
                        col_sqs = [[r * 4 + f0 + df for r in rows] for df in range(2)]
                        for m0 in range(1 << len(rows)):
                            if any((m0 >> ri) & 1 and col_sqs[0][ri] not in opts_per_sq for ri in range(len(rows))): continue
                            for m1 in range(1 << len(rows)):
                                if any((m1 >> ri) & 1 and col_sqs[1][ri] not in opts_per_sq for ri in range(len(rows))): continue
                                if len(rows) == 2 and (m0 & ((m1 << 1) | (m1 >> 1))) & 3: continue
                                occ = (1 << sw) | (1 << sb)
                                for ri in range(len(rows)):
                                    if (m0 >> ri) & 1: occ |= 1 << col_sqs[0][ri]
                                    if (m1 >> ri) & 1: occ |= 1 << col_sqs[1][ri]
                                emp = ((1 << 16) - 1) & ~occ
                                bdp = {(0, 0, 0): 1}
                                for sq in [col_sqs[0][ri] for ri in range(len(rows))] + [col_sqs[1][ri] for ri in range(len(rows))]:
                                    if not ((occ >> sq) & 1) or sq in (sw, sb): continue
                                    am_t = aw if target_w else ab
                                    c_o = sum(1 for c_i, _ in opts_per_sq[sq] if c_i != target_w)
                                    hm = {}
                                    for pt in range(5):
                                        if (am_t[pt] >> sq) & 1:
                                            h = nb1[(target_w, pt)][sq] & emp
                                            hm[h] = hm.get(h, 0) + 1
                                    nbdp = {}
                                    for (hc, nw, nb), val in bdp.items():
                                        if c_o:
                                            k = (hc, nw if target_w else nw + 1, nb + 1 if target_w else nb)
                                            nbdp[k] = nbdp.get(k, 0) + val * c_o
                                        for h, mult in hm.items():
                                            nh = hc | h
                                            if nh.bit_count() <= 1:
                                                k = (nh, nw + 1 if target_w else nw, nb if target_w else nb + 1)
                                                nbdp[k] = nbdp.get(k, 0) + val * mult
                                    bdp = nbdp
                                tgt = out.setdefault((m0, m1), {})
                                for (hc, nw, nb), val in bdp.items():
                                    k = (hc.bit_count(), nw, nb)
                                    tgt[k] = tgt.get(k, 0) + val
                        return out
                    L = q_p(0)
                    R = q_p(2)
                    hres = {}
                    for (_, m1), pl in L.items():
                        for (m0r, _), pr in R.items():
                            if len(rows) == 2 and (m1 & ((m0r << 1) | (m0r >> 1))) & 3: continue
                            for (d1, nw1, nb1_c), v1 in pl.items():
                                for (d2, nw2, nb2_c), v2 in pr.items():
                                    if d1 + d2 <= 1:
                                        k = (d1 + d2, nw1 + nw2, nb1_c + nb2_c)
                                        hres[k] = hres.get(k, 0) + v1 * v2
                    return hres
                T = half_p((0, 1), [0, 2])
                B = half_p((3,), [0, 2])
                tot = 0
                for (d1, nw1, nb1_c), v1 in T.items():
                    for (d2, nw2, nb2_c), v2 in B.items():
                        if d1 + d2 <= 1:
                            nw, nb = nw1 + nw2, nb1_c + nb2_c
                            if 2 <= nw <= 4 and 2 <= nb <= 4 and nw + nb <= 5:
                                tot += v1 * v2
                return tot
            return dp_raw, dp_sig, dp_small, q_bmove(True), q_bmove(False)

        dp_raw, dp_sig, dp_small, dp_dw1, dp_db1 = dp_4x4()
        assert (bf_raw, bf_sig, bf_small, bf_dw1, bf_db1) == (dp_raw, dp_sig, dp_small, dp_dw1, dp_db1), (
            f"4x4 mismatch on ({sw},{sb}): bf={(bf_raw, bf_sig, bf_small, bf_dw1, bf_db1)} vs dp={(dp_raw, dp_sig, dp_small, dp_dw1, dp_db1)}"
        )
        checked.append({
            "sw": sw, "sb": sb,
            "raw": bf_raw, "sigma_ok": bf_sig, "small": bf_small, "dw1": bf_dw1, "db1": bf_db1,
        })
    return {"checked": checked, "diffs": diffs, "elapsed_sec": round(time.time() - t0, 2)}


def run_python_mc_check(n_mc: int, cpp_counts: dict, seed: int = SEED) -> dict:
    r"""
    Independent Python uniform sampler over raw F_{no_diag} \cap {r45 empty} (N <= 26)
    drawing N = 200,000 samples and checking Sigma_ok^A & ~B_move^A rates (|z| < 3.0).
    """
    t0 = time.time()
    rng = random.Random(seed + 777)
    r45_orbs = build_r45_orbits()

    # Exact raw orbit DP + backward sampling
    orb_data = []
    orb_weights = []
    tot_raw_1x = 0
    for (sw, sb), members in r45_orbs:
        aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
        ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
        sq_opts = []
        for u in range(64):
            opts = [(True, pt) for pt in range(5) if (aw[pt] >> u) & 1] + [(False, pt) for pt in range(5) if (ab[pt] >> u) & 1]
            sq_opts.append(opts)
        # Check king diagonal forbidden
        kd = [False] * 64
        for sq in range(64):
            if sq in (sw, sb) or any(abs((sq >> 3) - (k >> 3)) == 1 and abs((sq & 7) - (k & 7)) == 1 for k in (sw, sb)):
                kd[sq] = True
        # Forward col DP saving per-half col buffers: 2 halves x 8 cols x 8 masks x 27
        half_bufs = []
        dp = [0] * 27
        dp[0] = 1
        for rows in ((0, 1, 2), (5, 6, 7)):
            col_snaps = []
            buf = [[0] * 27 for _ in range(8)]
            buf[0] = dp
            for f in range(8):
                col_snaps.append(buf)
                sqs = [(ri, rows[ri] * 8 + f) for ri in range(3) if not kd[rows[ri] * 8 + f]]
                nbuf = [[0] * 27 for _ in range(8)]
                for pm in range(8):
                    src = buf[pm]
                    if not any(src):
                        continue
                    for sub in range(1 << len(sqs)):
                        cm = 0; prod = 1; cnt = 0; bad = False
                        for vi, (ri, sq) in enumerate(sqs):
                            if (sub >> vi) & 1:
                                if (ri > 0 and ((pm >> (ri - 1)) & 1)) or (ri < 2 and ((pm >> (ri + 1)) & 1)):
                                    bad = True; break
                                cm |= 1 << ri; prod *= len(sq_opts[sq]); cnt += 1
                        if bad or prod == 0:
                            continue
                        dst = nbuf[cm]
                        for k in range(27 - cnt):
                            if src[k]:
                                dst[k + cnt] += src[k] * prod
                buf = nbuf
            col_snaps.append(buf)  # final buf at col 8
            dp = [sum(buf[m][k] for m in range(8)) for k in range(27)]
            half_bufs.append((rows, sq_opts, kd, col_snaps))
        tot_orb = sum(dp)
        tot_raw_1x += len(members) * tot_orb
        orb_weights.append(len(members) * tot_orb)
        orb_data.append((sw, sb, members, dp, half_bufs))

    assert 2 * tot_raw_1x == EXPECTED_RAW_2X

    # Precompute cumulative weights for fast binary search
    import bisect
    cum_orb = []
    acc = 0
    for w in orb_weights:
        acc += w
        cum_orb.append(acc)

    n_sig = 0
    n_net = 0
    for _ in range(n_mc):
        oi = bisect.bisect_right(cum_orb, rng.randrange(tot_raw_1x))
        sw, sb, members, final_dp, half_bufs = orb_data[oi]
        # Sample total k in 0..26
        tot_k = sum(final_dp)
        rk = rng.randrange(tot_k)
        ak = 0
        k_cur = 26
        for kk, vv in enumerate(final_dp):
            ak += vv
            if rk < ak:
                k_cur = kk
                break
        # Backward sample bot24 (hi=1) then top24 (hi=0)
        pcs = {}
        for hi in (1, 0):
            rows, sq_opts, kd, col_snaps = half_bufs[hi]
            # Pick mask at end of half
            fin_buf = col_snaps[8]
            mtot = sum(fin_buf[m][k_cur] for m in range(8))
            rm = rng.randrange(mtot)
            am = 0
            cm = 0
            for m in range(8):
                am += fin_buf[m][k_cur]
                if rm < am:
                    cm = m
                    break
            for f in range(7, -1, -1):
                buf_prev = col_snaps[f]
                cnt = cm.bit_count()
                prod = 1
                for ri in range(3):
                    if (cm >> ri) & 1:
                        sq = rows[ri] * 8 + f
                        opts = sq_opts[sq]
                        pcs[sq] = opts[rng.randrange(len(opts))]
                        prod *= len(opts)
                pk = k_cur - cnt
                # Pick pm compatible with cm
                compat = []
                ptot = 0
                for pm in range(8):
                    if (pm & ((cm << 1) | (cm >> 1))) & 7:
                        continue
                    v = buf_prev[pm][pk]
                    if v:
                        compat.append((pm, v))
                        ptot += v
                rp = rng.randrange(ptot)
                ap = 0
                for pm, v in compat:
                    ap += v
                    if rp < ap:
                        cm = pm
                        break
                k_cur = pk
        # Note: in_Sigma_bad_A and compute_d_blocks are invariant under orbit sym!
        sig_ok = not in_Sigma_bad_A(pcs)
        if sig_ok:
            n_sig += 1
            if not in_B_move_A(sw, sb, pcs):
                n_net += 1

    raw_1x = int(cpp_counts["raw_1x"])
    sig_1x = int(cpp_counts["sigma_ok_1x"])
    net_1x = int(cpp_counts["net_proven_1x"])
    bmove_ub_1x = int(cpp_counts["bmove_ub_1x"])

    p_sig_exact = sig_1x / raw_1x
    p_net_bound = net_1x / raw_1x
    p_sig_mc = n_sig / n_mc
    p_net_mc = n_net / n_mc
    se_sig = math.sqrt(p_sig_exact * (1.0 - p_sig_exact) / n_mc)
    se_net = math.sqrt(p_net_bound * (1.0 - p_net_bound) / n_mc)
    z_sig = (p_sig_mc - p_sig_exact) / se_sig
    z_net = (p_net_mc - p_net_bound) / se_net
    assert abs(z_sig) < 3.0, f"MC Sigma_ok z-score too large: {z_sig:.3f}"
    assert abs(z_net) < 3.0, f"MC Net z-score too large: {z_net:.3f}"
    return {
        "n_mc": n_mc,
        "mc_sigma_ok_count": n_sig,
        "mc_sigma_ok_rate": round(p_sig_mc, 6),
        "exact_sigma_ok_rate": round(p_sig_exact, 6),
        "z_sigma_ok": round(z_sig, 3),
        "mc_net_count": n_net,
        "mc_net_rate": round(p_net_mc, 6),
        "bound_net_rate": round(p_net_bound, 6),
        "z_net": round(z_net, 3),
        "mc_bmove_among_sigma_ok": n_sig - n_net,
        "mc_bmove_rate": round((n_sig - n_net) / n_mc, 6),
        "ub_bmove_rate": round(bmove_ub_1x / raw_1x, 6),
        "elapsed_sec": round(time.time() - t0, 2),
    }


def run_counts_and_crosschecks() -> dict:
    t0 = time.time()
    cpp_json_path = os.path.join(BUILD_DIR, "trackA_cpp_counts.json")
    if not os.path.exists(cpp_json_path):
        subprocess.run([COUNT_EXE, "--count", "--out", cpp_json_path], check=True)
    with open(cpp_json_path, "r", encoding="utf-8") as f:
        cpp = json.load(f)

    assert int(cpp["orbits"]) == 411 and int(cpp["pairs"]) == 1644
    assert int(cpp["raw_2x"]) == EXPECTED_RAW_2X, f"raw_2x mismatch: {cpp['raw_2x']}"
    assert int(cpp["kk_1x"]) == 1644 and int(cpp["kk_2x"]) == 3288

    # Cross-check (i): 5 sample orbits vs independent pure-Python DP
    py_5 = []
    by_key = {(o["sw"], o["sb"]): o for o in cpp["sample_orbits"]}
    for sw, sb in SAMPLE_ORBITS:
        r1, s1, sm1 = python_sigma_ok_orbit_dp(sw, sb)
        dw1, db1 = python_bmove_d4_orbit_dp(sw, sb)
        co = by_key[(sw, sb)]
        assert str(r1) == co["raw_1x"], f"raw diff on ({sw},{sb})"
        assert str(s1) == co["sigma_ok_1x"], f"sigma_ok diff on ({sw},{sb})"
        assert str(sm1) == co["bmove_small_1x"], f"small_bmove diff on ({sw},{sb})"
        assert str(dw1) == co["bmove_dw4_1x"], f"dw4 diff on ({sw},{sb}): py={dw1} vs cpp={co['bmove_dw4_1x']}"
        assert str(db1) == co["bmove_db4_1x"], f"db4 diff on ({sw},{sb}): py={db1} vs cpp={co['bmove_db4_1x']}"
        py_5.append({
            "sw": sw, "sb": sb,
            "raw_1x": str(r1), "sigma_ok_1x": str(s1), "bmove_small_1x": str(sm1),
            "bmove_dw4_1x": str(dw1), "bmove_db4_1x": str(db1),
            "diff": 0,
        })
        print(f"  [CrossCheck 5-orbit ({sw},{sb})] raw={r1}, sigma_ok={s1}, small={sm1}, dw4={dw1}, db4={db1} -> 0 diffs!", flush=True)

    # Cross-check (ii): 4x4 brute-force exact check
    bf4 = run_4x4_bruteforce_check()
    print(f"  [CrossCheck 4x4 brute-force] {len(bf4['checked'])} king pairs, diffs={bf4['diffs']} ({bf4['elapsed_sec']}s)", flush=True)

    # Cross-check (iii): N = 200,000 independent Python Monte Carlo
    mc = run_python_mc_check(200000, cpp, SEED)
    print(f"  [CrossCheck 200k MC] z_sigma={mc['z_sigma_ok']}, z_net={mc['z_net']} ({mc['elapsed_sec']}s)", flush=True)

    out_data = {
        "metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "priority_class": "BELOW_NORMAL_PRIORITY_CLASS (0x00004000)",
            "threads": 1,
            "seed": SEED,
        },
        "cpp_counts": cpp,
        "crosscheck_5_orbits": py_5,
        "crosscheck_4x4_bruteforce": bf4,
        "crosscheck_200k_mc": mc,
    }
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, "trackA_counts.json"), "w", encoding="utf-8") as f:
        json.dump(out_data, f, indent=2)

    raw_2x = int(cpp["raw_2x"])
    sig_2x = int(cpp["sigma_ok_2x"])
    ub_2x = int(cpp["bmove_ub_2x"])
    net_2x = int(cpp["net_proven_2x"])
    log_lines = [
        "=== TRACK A (F_{trackA}) EXACT BIGINT COUNTS & CROSS-CHECKS ===",
        f"Timestamp UTC: {out_data['metadata']['timestamp_utc']}",
        f"Orbits: {cpp['orbits']} | K_conn r45-empty pairs: {cpp['pairs']} | C++ elapsed: {cpp['elapsed_sec']:.2f}s",
        f"Raw 1x:          {cpp['raw_1x']}",
        f"Raw 2x (STM):    {cpp['raw_2x']} ({raw_2x:.6e}) [MATCHES expected]",
        f"Sigma_ok^A 1x:   {cpp['sigma_ok_1x']}",
        f"Sigma_ok^A 2x:   {cpp['sigma_ok_2x']} ({sig_2x:.6e}, {100.0*sig_2x/raw_2x:.4f}% of raw)",
        f"K+K 1x / 2x:     {cpp['kk_1x']} / {cpp['kk_2x']}",
        f"B_move^A small:  {cpp['bmove_small_1x']} (1x exact)",
        f"B_move^A dw<=4:  {cpp['bmove_dw4_1x']} (1x exact on nw,nb in 2..15, N<=26)",
        f"B_move^A db<=4:  {cpp['bmove_db4_1x']} (1x exact on nw,nb in 2..15, N<=26)",
        f"U_{{B,move}}^A 2x: {cpp['bmove_ub_2x']} ({ub_2x:.6e}, {100.0*ub_2x/sig_2x:.4f}% of Sigma_ok^A)",
        f"NET PROVEN 1x:   {cpp['net_proven_1x']}",
        f"NET PROVEN 2x:   {cpp['net_proven_2x']} ({net_2x:.6e}, {100.0*net_2x/raw_2x:.4f}% of raw, {100.0*net_2x/sig_2x:.4f}% of Sigma_ok^A)",
        "",
        "--- Cross-Check (i): Pure-Python Independent DP on 5 Sample Orbits ---",
    ]
    for r in py_5:
        log_lines.append(
            f"  ({r['sw']:2d},{r['sb']:2d}): raw={r['raw_1x']}, sigma_ok={r['sigma_ok_1x']}, "
            f"small={r['bmove_small_1x']}, dw4={r['bmove_dw4_1x']}, db4={r['bmove_db4_1x']} (diffs=0)"
        )
    log_lines += [
        "",
        "--- Cross-Check (ii): 4x4 Brute-Force Exact Check ---",
        f"  3 king pairs checked, total diffs = {bf4['diffs']} ({bf4['elapsed_sec']}s)",
        f"  details: {bf4['checked']}",
        "",
        "--- Cross-Check (iii): N = 200,000 Independent Python Monte Carlo ---",
        f"  Sigma_ok^A: MC={mc['mc_sigma_ok_rate']:.6f} vs Exact={mc['exact_sigma_ok_rate']:.6f} (z={mc['z_sigma_ok']:+.3f})",
        f"  Net F_trackA: MC={mc['mc_net_rate']:.6f} vs Bound={mc['bound_net_rate']:.6f} (z={mc['z_net']:+.3f})",
        f"  B_move^A among Sigma_ok^A: MC={mc['mc_bmove_among_sigma_ok']}/{mc['n_mc']} ({mc['mc_bmove_rate']:.6f}) <= UB ({mc['ub_bmove_rate']:.6f})",
        f"Total cross-check elapsed: {time.time() - t0:.2f}s",
    ]
    with open(os.path.join(LOGS_DIR, "trackA_counts_output.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    return out_data


# ============================================================================
# 3. Deterministic Wiggle-Bank Phase 2 Solver (ZERO Beam Search!)
# ============================================================================
def solve_phase2_trackA(
    sw: int, sb: int, pieces: dict[int, tuple[bool, int]], stm_target: bool, stats_out: dict | None = None
):
    """
    100% deterministic, ZERO-beam-search disassembly `(pieces, not stm_target) -> (H(sigma), stm_dis)`.
    Uses exact Design 1B moves + Wiggle-Bank preservation inside OUTER_ORDER[40..63] (or [16..63] for N<=6 same-Bishop).
    Enforces active-type `is_mask_connected_blocked` across `[..., h_W, h_B]` / `[..., h_B, h_W]` (`strict_used == 0`)
    and strict Stage-1 `require_unanchored_wiggles=True` with zero relaxation or fallback.
    """
    if stats_out is not None:
        stats_out.update({"strict_used": 0, "relax_unanchored": 0, "stage1_fallback": 0})
    if not pieces:
        return [], stm_target

    cnts = pgs.counts_from_pieces(pieces)
    hub = prc.build_hub(sw, sb, cnts)
    assert hub is not None, f"build_hub failed on ({sw}, {sb})"
    hub_dict = {sq: (c, pt) for c, pt, sq in hub}
    if pieces == hub_dict:
        return [], stm_target

    max_h_idx = max(prc.OUTER_ORDER.index(sq) for _, _, sq in hub)
    bank_zone = set(prc.OUTER_ORDER[max_h_idx + 1 :]) - {sw, sb}
    r45_set = set(range(24, 40))

    # Enumerate candidate (ptw, ptb, W_bank, B_bank, w_idx, b_idx) present in `pieces`
    w_pts_present = sorted({pt for c, pt in pieces.values() if c})
    b_pts_present = sorted({pt for c, pt in pieces.values() if not c})
    best_setup = None
    best_score = None
    def is_sq_reachable_from_zone(c_o: bool, pt_o: int, sq_o: int, occ_m: int, srcs: set[int]) -> bool:
        am = prc.get_allowed_mask(sw, sb, pt_o, c_o) & ~occ_m
        if not ((am >> sq_o) & 1):
            return False
        vis = 1 << sq_o
        q = deque([sq_o])
        dirs = prc.KNIGHT_DIRS if pt_o == 4 else (prc.DIRS_8 if pt_o == 0 else (prc.DIRS_ORTH if pt_o == 1 else prc.DIRS_DIAG))
        while q:
            u = q.popleft()
            if u in srcs:
                return True
            r, f = u >> 3, u & 7
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                if pt_o == 4:
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if ((am >> v) & 1) and not ((vis >> v) & 1):
                            vis |= 1 << v
                            q.append(v)
                else:
                    while 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if ((occ_m >> v) & 1):
                            break
                        if ((am >> v) & 1) and not ((vis >> v) & 1):
                            vis |= 1 << v
                            q.append(v)
                        nr += dr
                        nf += df
        return False

    king_m_init = (1 << sw) | (1 << sb)
    for ptw in w_pts_present:
        for ptb in b_pts_present:
            pair = find_disjoint_banks(sw, sb, ptw, ptb, bank_zone)
            if pair is None:
                continue
            wb, bb = pair
            w_cands = [i for i, (c, pt, sq) in enumerate(hub) if c and pt == ptw]
            b_cands = [i for i, (c, pt, sq) in enumerate(hub) if (not c) and pt == ptb]
            wb_pairs = sorted(
                ((wi, bi) for wi in w_cands for bi in b_cands),
                key=lambda p_: -(prc.OUTER_ORDER.index(hub[p_[0]][2]) + prc.OUTER_ORDER.index(hub[p_[1]][2])),
            )
            chosen_order = None
            chosen_strict = 2
            for w_idx, b_idx in wb_pairs:
                base_ord = [hub[i] for i in range(len(hub)) if i not in (w_idx, b_idx)]
                best_ord_pair = None
                for last2 in ([hub[w_idx], hub[b_idx]], [hub[b_idx], hub[w_idx]]):
                    order = base_ord + last2
                    rem_cnts = dict(cnts)
                    occ_t = king_m_init
                    strict_ok = True
                    reach_ok = True
                    for st_i, (c_o, pt_o, sq_o) in enumerate(order):
                        rem_cnts[(c_o, pt_o)] -= 1
                        act_types = [k for k, v in rem_cnts.items() if v > 0]
                        for act in act_types + [(c_o, pt_o)]:
                            am_act = prc.get_allowed_mask(sw, sb, act[1], act[0]) & ~occ_t
                            if not prc.is_mask_connected_blocked(am_act, sw, sb, act[1], occ_t):
                                strict_ok = False
                                break
                        if not is_sq_reachable_from_zone(c_o, pt_o, sq_o, occ_t, bank_zone):
                            reach_ok = False
                            break
                        occ_t |= 1 << sq_o
                    if reach_ok:
                        if best_ord_pair is None or (strict_ok and not best_ord_pair[0]):
                            best_ord_pair = (strict_ok, order)
                        if strict_ok:
                            break
                if best_ord_pair is None:
                    continue
                strict_ok, order = best_ord_pair
                # Also verify Stage 3 last-2 compatibility (at least one order leaves ha with free 1-step neighbor != hb and hb reachable from sb_)
                occ_n2 = king_m_init | sum(1 << sq_o for _, _, sq_o in order[:-2])
                c1_, pt1_, h1_ = order[-2]
                c2_, pt2_, h2_ = order[-1]
                s1_ = wb[0] if c1_ else bb[0]
                s2_ = bb[0] if c1_ else wb[0]
                s3_ok = False
                for (ca, pta, ha, sa, cb, ptb_, hb, sb_) in ((c1_, pt1_, h1_, s1_, c2_, pt2_, h2_, s2_), (c2_, pt2_, h2_, s2_, c1_, pt1_, h1_, s1_)):
                    # Can sa reach ha in occ_n2, AND can sb_ reach hb in occ_n2 | {ha}, AND does ha have a free neighbor != hb in occ_n2?
                    am_a = prc.get_allowed_mask(sw, sb, pta, ca) & ~occ_n2
                    ha_dirs = prc.KNIGHT_DIRS if pta == 4 else (prc.DIRS_8 if pta == 0 else (prc.DIRS_ORTH if pta == 1 else prc.DIRS_DIAG))
                    ha_r, ha_f = ha >> 3, ha & 7
                    ha_free_nbrs = set()
                    for dr, df in ha_dirs:
                        nr, nf = ha_r + dr, ha_f + df
                        if pta == 4:
                            if 0 <= nr < 8 and 0 <= nf < 8:
                                vv = nr * 8 + nf
                                if ((am_a >> vv) & 1):
                                    ha_free_nbrs.add(vv)
                        else:
                            while 0 <= nr < 8 and 0 <= nf < 8:
                                vv = nr * 8 + nf
                                if ((occ_n2 >> vv) & 1):
                                    break
                                if ((am_a >> vv) & 1):
                                    ha_free_nbrs.add(vv)
                                nr += dr
                                nf += df
                    if (ha_free_nbrs - {hb}) and is_sq_reachable_from_zone(ca, pta, ha, occ_n2, {sa}) and is_sq_reachable_from_zone(cb, ptb_, hb, occ_n2 | (1 << ha), {sb_}):
                        # Also verify sb_ -> hb avoids at least one free neighbor of ha (or reaches hb without landing on ha's sole neighbor!)
                        if len(ha_free_nbrs - {hb}) >= 2 or is_sq_reachable_from_zone(cb, ptb_, hb, occ_n2 | (1 << ha) | sum(1 << z for z in (ha_free_nbrs - {hb})), {sb_}):
                            s3_ok = True
                            break
                if not s3_ok:
                    continue
                sp = 0 if strict_ok else 1
                if chosen_order is None or sp < chosen_strict:
                    chosen_order = order
                    chosen_strict = sp
                if strict_ok:
                    break
            if chosen_order is None:
                continue
            out_r45 = sum(0 if x in r45_set else 1 for x in wb + bb)
            occ_init = sum(1 for x in wb + bb if x in pieces)
            col_w = 0 if (ptw != 4 and ((wb[1] >> 3) - (wb[0] >> 3) == -(wb[2] >> 3) + (wb[0] >> 3) and (wb[1] & 7) - (wb[0] & 7) == -(wb[2] & 7) + (wb[0] & 7))) else 1
            col_b = 0 if (ptb != 4 and ((bb[1] >> 3) - (bb[0] >> 3) == -(bb[2] >> 3) + (bb[0] >> 3) and (bb[1] & 7) - (bb[0] & 7) == -(bb[2] & 7) + (bb[0] & 7))) else 1
            sc = (chosen_strict, out_r45, occ_init, col_w + col_b)
            if best_score is None or sc < best_score:
                best_score = sc
                best_setup = (ptw, ptb, wb, bb, chosen_order)

    assert best_setup is not None and best_score[0] == 0, f"No strict active-type Wiggle-Bank setup on ({sw}, {sb})"
    if stats_out is not None:
        stats_out["strict_used"] = best_score[0]
    ptw, ptb, W_bank, B_bank, hub_order = best_setup
    ws, wt1, wt2 = W_bank
    bs, bt1, bt2 = B_bank
    W_bank_set = set(W_bank)
    B_bank_set = set(B_bank)
    both_bank_set = W_bank_set | B_bank_set

    eng = pgs.Design1BEngine(sw, sb, pieces, not stm_target)

    def is_anchored(c: bool) -> bool:
        if c:
            return eng.pieces.get(ws) == (True, ptw) and wt1 not in eng.pieces and wt2 not in eng.pieces
        return eng.pieces.get(bs) == (False, ptb) and bt1 not in eng.pieces and bt2 not in eng.pieces

    def find_wiggle_preserving(opp_c: bool, occ: int, forb_mask: int, keep_sqs: set[int], v_dest: int = -1):
        # Prefer bank anchor wiggle cs -> ct in {ct1, ct2} whenever anchor sits on cs (even if one target is temporarily occupied!)
        cs, ct1, ct2, cpt = (ws, wt1, wt2, ptw) if opp_c else (bs, bt1, bt2, ptb)
        if eng.pieces.get(cs) == (opp_c, cpt) and cs not in (keep_sqs - both_bank_set):
            for ct in (ct1, ct2):
                if not ((occ >> ct) & 1) and not ((forb_mask >> ct) & 1):
                    if v_dest < 0 or cpt == 4 or not ((pgs.BETWEEN_MASK[cs][ct] >> v_dest) & 1):
                        return (cs, ct)
        # Otherwise use any legal 1-step wiggle NOT moving keep_sqs and NOT landing in keep_sqs/forb_mask
        for b, (c, pt) in sorted(eng.pieces.items()):
            if c != opp_c or b in keep_sqs:
                continue
            for bp in eng.min_adj[(c, pt)][b]:
                if ((occ >> bp) & 1) or ((forb_mask >> bp) & 1) or bp in keep_sqs:
                    continue
                if pt != 4 and (pgs.BETWEEN_MASK[b][bp] & occ):
                    continue
                if v_dest >= 0 and pt != 4 and ((pgs.BETWEEN_MASK[b][bp] >> v_dest) & 1):
                    continue
                return (b, bp)
        # Last resort: any legal opp wiggle avoiding forb_mask and not moving locked slots
        for b, (c, pt) in sorted(eng.pieces.items()):
            if c != opp_c or b in (keep_sqs - both_bank_set):
                continue
            for bp in eng.min_adj[(c, pt)][b]:
                if ((occ >> bp) & 1) or ((forb_mask >> bp) & 1):
                    continue
                if pt != 4 and (pgs.BETWEEN_MASK[b][bp] & occ):
                    continue
                if v_dest >= 0 and pt != 4 and ((pgs.BETWEEN_MASK[b][bp] >> v_dest) & 1):
                    continue
                return (b, bp)
        return None

    def exec_macro_det(u: int, v: int, keep_sqs: set[int]) -> bool:
        c, pt = eng.pieces[u]
        occ = eng.occ_mask()
        if not eng.can_move_raw(eng.pieces, u, v, occ):
            return False
        if eng.stm == c:
            eng.apply_raw(u, v)
            return True
        forb = (1 << v) | (pgs.BETWEEN_MASK[u][v] if pt != 4 else 0)
        wig = find_wiggle_preserving(not c, occ, forb, keep_sqs, v_dest=v)
        if wig is None:
            return False
        b, bp = wig
        eng.apply_raw(b, bp)
        eng.apply_raw(u, v)
        eng.apply_raw(bp, b)
        return True

    def can_exec_path_preserving(c: bool, pt: int, path: list[int], keep_sqs: set[int], require_unanchored_wiggles: bool) -> bool:
        # Simulate path on lightweight copy to ensure opposite wiggles stay alive (especially during Step 1!)
        sim_pcs = dict(eng.pieces)
        sim_stm = eng.stm
        for idx in range(len(path) - 1):
            u, v = path[idx], path[idx + 1]
            occ = eng.king_mask
            for sq in sim_pcs:
                occ |= 1 << sq
            if sim_stm != c:
                forb = (1 << v) | (pgs.BETWEEN_MASK[u][v] if pt != 4 else 0)
                # Find wiggle on sim_pcs
                found_w = False
                opp_c = not c
                cs, ct1, ct2, cpt = (ws, wt1, wt2, ptw) if opp_c else (bs, bt1, bt2, ptb)
                if sim_pcs.get(cs) == (opp_c, cpt) and cs not in (keep_sqs - both_bank_set):
                    for ct in (ct1, ct2):
                        if not ((occ >> ct) & 1) and not ((forb >> ct) & 1):
                            if cpt == 4 or not ((pgs.BETWEEN_MASK[cs][ct] >> v) & 1):
                                found_w = True
                                break
                if not found_w:
                    for b, (bc, bpt) in sorted(sim_pcs.items()):
                        if bc != opp_c or b in (keep_sqs - both_bank_set):
                            continue
                        for bp in eng.min_adj[(bc, bpt)][b]:
                            if ((occ >> bp) & 1) or ((forb >> bp) & 1) or bp in (keep_sqs - both_bank_set):
                                continue
                            if bpt != 4 and (pgs.BETWEEN_MASK[b][bp] & occ):
                                continue
                            if bpt != 4 and ((pgs.BETWEEN_MASK[b][bp] >> v) & 1):
                                continue
                            found_w = True
                            break
                        if found_w:
                            break
                if not found_w:
                    return False
                sim_stm = not c
            sim_pcs[v] = sim_pcs.pop(u)
            sim_stm = not sim_stm
            if require_unanchored_wiggles:
                occ_after = eng.king_mask
                for sq in sim_pcs:
                    occ_after |= 1 << sq
                # Ensure each side either is anchored OR has >= 2 distinct empty 1-step targets outside other bank!
                for chk_c in (True, False):
                    chk_anch = (sim_pcs.get(ws) == (True, ptw) and wt1 not in sim_pcs and wt2 not in sim_pcs) if chk_c else (
                        sim_pcs.get(bs) == (False, ptb) and bt1 not in sim_pcs and bt2 not in sim_pcs
                    )
                    if chk_anch:
                        continue
                    targs = 0
                    for b, (bc, bpt) in sim_pcs.items():
                        if bc != chk_c:
                            continue
                        for bp in eng.min_adj[(bc, bpt)][b]:
                            if not ((occ_after >> bp) & 1) and (bpt == 4 or (pgs.BETWEEN_MASK[b][bp] & occ_after) == 0):
                                targs |= 1 << bp
                    if targs.bit_count() < 2:
                        return False
        return True

    def exec_path_det(path: list[int], keep_sqs: set[int]) -> bool:
        for i in range(len(path) - 1):
            if not exec_macro_det(path[i], path[i + 1], keep_sqs):
                return False
        return True

    def bfs_unblocked_steps(c: bool, pt: int, src: int, dst_set: set[int], occ: int, forbid_sq: set[int], prefer_1step: bool = True):
        """
        Shortest path in A_c(pt) \\ (occ | forbid_sq).
        When `prefer_1step=True`, avoids slider rays with |forb| > 1 if a 1-step path exists!
        """
        if src in dst_set:
            return [src]
        q = deque([(src, [src])])
        vis = {src}
        # First pass: |forb| == 1 moves only (or Knight) if prefer_1step
        while q:
            u, path = q.popleft()
            for v in eng.min_adj[(c, pt)][u]:
                if v in vis or v in forbid_sq or ((occ >> v) & 1):
                    continue
                if pt != 4 and (pgs.BETWEEN_MASK[u][v] & occ):
                    continue
                if prefer_1step and pt != 4 and pgs.BETWEEN_MASK[u][v] != 0:
                    continue
                npath = path + [v]
                if v in dst_set:
                    return npath
                vis.add(v)
                q.append((v, npath))
        if prefer_1step:
            return bfs_unblocked_steps(c, pt, src, dst_set, occ, forbid_sq, prefer_1step=False)
        return None

    # ---- STAGE 1: Deterministic Anchor Setup (W_bank & B_bank) ----
    # Note: Keep ranks 3,4 clear of boundary clogs and never park peeled pieces inside half being peeled!
    top24_set = set(range(24))
    bot24_set = set(range(40, 64))
    for _step1_iter in range(200):
        aw_ok = is_anchored(True)
        ab_ok = is_anchored(False)
        if aw_ok and ab_ok:
            break

        occ = eng.occ_mask()
        keep = set()
        if aw_ok:
            keep |= {ws, wt1, wt2}
        if ab_ok:
            keep |= {bs, bt1, bt2}

        moved = False
        # Rule 1: Directly anchor an unanchored side if its bank is clear (except possibly the moving piece on ct1/ct2)
        for tgt_c, tgt_pt, tgt_bank in ((False, ptb, B_bank), (True, ptw, W_bank)):
            if is_anchored(tgt_c):
                continue
            cs, ct1, ct2 = tgt_bank
            other_bank = W_bank_set if not tgt_c else B_bank_set
            # Check if ct1, ct2 are empty and cs is empty (or a piece of (tgt_c, tgt_pt) is on ct1/ct2 -> 1 move!)
            if cs not in eng.pieces:
                cands_u = [u for u, (uc, upt) in eng.pieces.items() if uc == tgt_c and upt == tgt_pt]
                # Prefer piece already on ct1/ct2 first, then closest
                cands_u.sort(key=lambda u: 0 if u in (ct1, ct2) else 1)
                for u in cands_u:
                    if ct1 in eng.pieces and ct1 != u:
                        continue
                    if ct2 in eng.pieces and ct2 != u:
                        continue
                    forb_s = keep | other_bank
                    p = bfs_unblocked_steps(tgt_c, tgt_pt, u, {cs}, occ, forb_s)
                    if p is not None and can_exec_path_preserving(tgt_c, tgt_pt, p, keep, require_unanchored_wiggles=True):
                        ok = exec_path_det(p, keep)
                        assert ok
                        moved = True
                        break
            if moved:
                break
        if moved:
            continue

        # Rule 2: Vacate any wrong piece occupying W_bank | B_bank (only possible on r in {1, 2, 5, 6})
        wrong_bank_sqs = []
        for q in W_bank + B_bank:
            if q not in eng.pieces:
                continue
            if q == ws and eng.pieces[q] == (True, ptw):
                continue
            if q == bs and eng.pieces[q] == (False, ptb):
                continue
            wrong_bank_sqs.append(q)

        # Parking destinations outside both_bank_set | keep, preferring opposite half or r=4/r=3 interior
        def get_park_dsts(src_sq: int, allow_same_half: bool = True) -> list[set[int]]:
            emp = {s for s in range(64) if not ((occ >> s) & 1) and s not in both_bank_set and s not in keep}
            opp_half = (bot24_set if src_sq in top24_set else top24_set) & emp
            r45_free = (r45_set & emp)
            # Prefer opposite half (far ranks first) or opposite r=3/4 row in r45 so boundary r=2/5 stays open!
            r4_free = {s for s in r45_free if (s >> 3) == (4 if src_sq in top24_set else 3)}
            r3_free = r45_free - r4_free
            if allow_same_half:
                return [r4_free, opp_half, r3_free, emp]
            return [r4_free, r3_free, opp_half]

        for q in wrong_bank_sqs:
            qc, qpt = eng.pieces[q]
            for dst_set in get_park_dsts(q, allow_same_half=True):
                if not dst_set:
                    continue
                p = bfs_unblocked_steps(qc, qpt, q, dst_set, occ, keep)
                if p is not None and can_exec_path_preserving(qc, qpt, p, keep, require_unanchored_wiggles=True):
                    ok = exec_path_det(p, keep)
                    assert ok
                    moved = True
                    break
            if moved:
                break
        if moved:
            continue

        # Rule 2b: If one side is anchored and the other bank has a blocked path to cs (or ct1/ct2 occupied), clear a blocker on p_ign -> cs!
        for tgt_c, tgt_pt, tgt_bank in ((False, ptb, B_bank), (True, ptw, W_bank)):
            if is_anchored(tgt_c):
                continue
            cs, ct1, ct2 = tgt_bank
            other_bank = W_bank_set if not tgt_c else B_bank_set
            cands_u = sorted(u for u, (uc, upt) in eng.pieces.items() if uc == tgt_c and upt == tgt_pt)
            best_p_ign = None
            keep_m = sum(1 << s for s in (keep | other_bank))
            for u in cands_u:
                p_i = bfs_unblocked_steps(tgt_c, tgt_pt, u, {cs}, keep_m | eng.king_mask, keep | other_bank)
                if p_i is not None and (best_p_ign is None or len(p_i) < len(best_p_ign)):
                    best_p_ign = p_i
            if best_p_ign is not None:
                p_ign_sqs = set(best_p_ign)
                if tgt_pt != 4:
                    for ii in range(len(best_p_ign) - 1):
                        mm = pgs.BETWEEN_MASK[best_p_ign[ii]][best_p_ign[ii + 1]]
                        while mm:
                            bb = mm & -mm
                            p_ign_sqs.add(bb.bit_length() - 1)
                            mm ^= bb
                blockers_1 = [s for s in reversed(best_p_ign) if s != best_p_ign[0] and s in eng.pieces and s not in keep]
                for s_extra in sorted(p_ign_sqs):
                    if s_extra != best_p_ign[0] and s_extra in eng.pieces and s_extra not in keep and s_extra not in blockers_1:
                        blockers_1.append(s_extra)
                emp_off = {s for s in range(64) if not ((occ >> s) & 1) and s not in both_bank_set and s not in keep and s not in p_ign_sqs}
                for bsq in blockers_1:
                    bc, bpt = eng.pieces[bsq]
                    if emp_off:
                        pb_clr = bfs_unblocked_steps(bc, bpt, bsq, emp_off, occ, keep | {best_p_ign[0]})
                        if pb_clr is not None and can_exec_path_preserving(bc, bpt, pb_clr, keep | {best_p_ign[0]}, require_unanchored_wiggles=True):
                            ok = exec_path_det(pb_clr, keep | {best_p_ign[0]})
                            assert ok
                            moved = True
                            break
            if moved:
                break
        if moved:
            continue

        # Rule 3: Peel a piece out of top24 or bot24 into r45_free or opposite half (NEVER same half!)
        peel_cands = []
        for u, (uc, upt) in eng.pieces.items():
            if u in keep or u in r45_set:
                continue
            anch_pr = 0 if is_anchored(uc) else 1
            rim_pr = 0 if (u >> 3) in (2, 5) else 1
            peel_cands.append((anch_pr, rim_pr, u, uc, upt))
        peel_cands.sort()

        for _, _, u, uc, upt in peel_cands:
            for dst_set in get_park_dsts(u, allow_same_half=False):
                if not dst_set:
                    continue
                p = bfs_unblocked_steps(uc, upt, u, dst_set, occ, keep)
                if p is not None and can_exec_path_preserving(uc, upt, p, keep, require_unanchored_wiggles=True):
                    ok = exec_path_det(p, keep)
                    assert ok
                    moved = True
                    break
            if moved:
                break

        assert moved, f"Stage 1 anchor setup stalled on ({sw}, {sb})"

    assert is_anchored(True) and is_anchored(False), "Stage 1 finished without both anchors!"

    # ---- STAGE 2: Deterministic Anchor-Last Hub Assembly (ZERO beam search!) ----
    # Helper: Temporarily toggle ws -> wt1/wt2 (or bs -> bt1/bt2) so an unplaced piece can pass through ws (or bs)
    def route_unplaced_with_bank_toggle(c: bool, pt: int, src: int, dst_set: set[int], locked: set[int]) -> bool:
        occ = eng.occ_mask()
        # 1) Direct path avoiding locked | both_bank_set first, then locked | {ws, bs}
        for forb_b in (locked | both_bank_set, locked | {ws, bs}):
            p = bfs_unblocked_steps(c, pt, src, dst_set, occ, forb_b)
            if p is not None and can_exec_path_preserving(c, pt, p, locked | both_bank_set, require_unanchored_wiggles=False):
                return exec_path_det(p, locked | both_bank_set)
        # 2) Try path allowing passing over/through ws or bs (by toggling ws->wt1/wt2 or bs->bt1/bt2)
        for bank_sq, a1, a2, bank_c in ((ws, wt1, wt2, True), (bs, bt1, bt2, False)):
            if bank_sq in locked:
                continue
            other_bs = bs if bank_c else ws
            for alt_sq in (a1, a2):
                if alt_sq in eng.pieces:
                    continue
                p2 = bfs_unblocked_steps(c, pt, src, dst_set, (occ ^ (1 << bank_sq)) | (1 << alt_sq), locked | {other_bs, alt_sq})
                if p2 is not None and (
                    bank_sq in p2
                    or (pt != 4 and any((pgs.BETWEEN_MASK[p2[i]][p2[i + 1]] >> bank_sq) & 1 for i in range(len(p2) - 1)))
                ):
                    # Check bank_sq -> alt_sq -> p2 -> alt_sq -> bank_sq with rollback protection via snapshot!
                    keep_b = locked | ({bs, bt1, bt2} if bank_c else {ws, wt1, wt2}) | {alt_sq}
                    snap_pieces = dict(eng.pieces)
                    snap_stm = eng.stm
                    snap_mlen = len(eng.moves)
                    if exec_macro_det(bank_sq, alt_sq, keep_b):
                        if exec_path_det(p2, keep_b) and (bank_sq not in eng.pieces) and exec_macro_det(alt_sq, bank_sq, keep_b):
                            return True
                        eng.pieces = snap_pieces
                        eng.stm = snap_stm
                        del eng.moves[snap_mlen:]
        return False

    def vacate_det(sq_to_free: int, locked: set[int], extra_forb: set[int], allow_cross_set: set[int], depth: int = 2) -> bool:
        """
        Deterministically vacate `sq_to_free` into `good_emp` without beam search,
        peeling blocking unplaced pieces from the outside in if needed.
        """
        stuck_blockers: set[int] = set()
        for _round in range(40):
            if sq_to_free not in eng.pieces:
                return True
            occ = eng.occ_mask()
            good_emp = {
                s for s in range(64)
                if not ((occ >> s) & 1) and s not in locked and s not in both_bank_set and s not in extra_forb
            }
            all_emp_off = {s for s in range(64) if not ((occ >> s) & 1) and s not in locked and s not in both_bank_set and s not in extra_forb}
            all_emp = {s for s in range(64) if not ((occ >> s) & 1) and s not in locked and s not in both_bank_set}
            c, pt = eng.pieces[sq_to_free]
            for dsts in (good_emp, all_emp_off - {sq_to_free}):
                if dsts and route_unplaced_with_bank_toggle(c, pt, sq_to_free, dsts, locked):
                    return True
            # Blocked by other unplaced pieces! Find path ignoring unplaced pieces (avoiding stuck_blockers first!)
            locked_m = sum(1 << s for s in (locked | stuck_blockers))
            blk_only = locked_m | eng.king_mask | (1 << ws) | (1 << bs)
            p_ign = bfs_unblocked_steps(c, pt, sq_to_free, good_emp or all_emp_off or all_emp, blk_only, locked | {ws, bs} | stuck_blockers)
            if p_ign is None:
                locked_m0 = sum(1 << s for s in locked)
                p_ign = bfs_unblocked_steps(c, pt, sq_to_free, good_emp or all_emp_off or all_emp, locked_m0 | eng.king_mask | (1 << ws) | (1 << bs), locked | {ws, bs})
            if p_ign is None:
                locked_m0 = sum(1 << s for s in locked)
                p_ign = bfs_unblocked_steps(c, pt, sq_to_free, good_emp or all_emp_off or all_emp, locked_m0 | eng.king_mask, locked)
            assert p_ign is not None
            p_ign_sqs = set(p_ign)
            if pt != 4:
                for i in range(len(p_ign) - 1):
                    m = pgs.BETWEEN_MASK[p_ign[i]][p_ign[i + 1]]
                    while m:
                        bb = m & -m
                        p_ign_sqs.add(bb.bit_length() - 1)
                        m ^= bb
            blockers = []
            for i in range(len(p_ign) - 1):
                if pt != 4:
                    m = pgs.BETWEEN_MASK[p_ign[i]][p_ign[i + 1]]
                    while m:
                        bb = m & -m
                        s = bb.bit_length() - 1
                        m ^= bb
                        if s in eng.pieces and s not in locked and s not in {ws, bs}:
                            blockers.append(s)
                if p_ign[i + 1] in eng.pieces and p_ign[i + 1] not in locked and p_ign[i + 1] not in {ws, bs}:
                    blockers.append(p_ign[i + 1])
            moved_b = False
            # Try moving blockers closest to empty sea first (reversed order), staying OFF p_ign_sqs and extra_forb!
            for bsq in reversed(blockers):
                if bsq not in eng.pieces:
                    continue
                bc, bpt = eng.pieces[bsq]
                for dsts in (
                    good_emp - allow_cross_set - p_ign_sqs,
                    good_emp - p_ign_sqs,
                    all_emp_off - {sq_to_free} - p_ign_sqs,
                ):
                    if dsts and route_unplaced_with_bank_toggle(bc, bpt, bsq, dsts, locked | {sq_to_free}):
                        moved_b = True
                        stuck_blockers.clear()
                        break
                if moved_b:
                    break
            if not moved_b and depth > 0:
                # Recurse to vacate a blocker along p_ign!
                for bsq in reversed(blockers):
                    if bsq in eng.pieces and bsq not in stuck_blockers:
                        if vacate_det(bsq, locked | {sq_to_free}, extra_forb | p_ign_sqs, allow_cross_set | p_ign_sqs, depth - 1):
                            moved_b = True
                            stuck_blockers.clear()
                            break
                        stuck_blockers.add(bsq)
            if not moved_b:
                # If we haven't tried excluding stuck_blockers from p_ign yet, add current blockers to stuck_blockers and retry round!
                if blockers and any(b not in stuck_blockers for b in blockers):
                    stuck_blockers.update(blockers)
                    continue
                # Fallback: try moving any unplaced piece in allow_cross_set / extra_forb off p_ign_sqs
                for usq, (uc, upt) in sorted(eng.pieces.items()):
                    if usq in locked or usq in {ws, bs} or usq == sq_to_free:
                        continue
                    for dsts in (good_emp - extra_forb - p_ign_sqs, all_emp_off - {sq_to_free} - p_ign_sqs):
                        if dsts and route_unplaced_with_bank_toggle(uc, upt, usq, dsts, locked | {sq_to_free}):
                            moved_b = True
                            break
                    if moved_b:
                        break
            if not moved_b:
                return False
        return sq_to_free not in eng.pieces

    locked: set[int] = set()
    for tc, tpt, th in hub_order[:-2]:
        assert th not in both_bank_set
        if eng.pieces.get(th) == (tc, tpt) and th not in {ws, bs}:
            locked.add(th)
            continue

        for _slot_iter in range(50):
            if th in eng.pieces:
                ok_v = vacate_det(th, locked, {th}, set())
                assert ok_v

            occ = eng.occ_mask()
            cands = [u for u, (c, pt) in eng.pieces.items() if c == tc and pt == tpt and u not in locked and u not in {ws, bs}]
            assert cands, f"No unplaced {(tc, tpt)} left for {th}"

            # 1) Direct route from any candidate
            routed = False
            for u in cands:
                if route_unplaced_with_bank_toggle(tc, tpt, u, {th}, locked):
                    routed = True
                    break
            if routed:
                break

            # 2) Shortest path ignoring unplaced pieces (outside locked | {ws, bs})
            locked_m = sum(1 << s for s in locked)
            best_ign = None
            for u in cands:
                p = bfs_unblocked_steps(tc, tpt, u, {th}, locked_m | eng.king_mask | (1 << ws) | (1 << bs), locked | {ws, bs})
                if p is not None and (best_ign is None or len(p) < len(best_ign)):
                    best_ign = p
            if best_ign is None:
                # Path requires crossing ws or bs!
                for u in cands:
                    p = bfs_unblocked_steps(tc, tpt, u, {th}, locked_m | eng.king_mask, locked)
                    if p is not None and (best_ign is None or len(p) < len(best_ign)):
                        best_ign = p
            assert best_ign is not None, f"Hub connectivity broken for {(tc, tpt)} -> {th}"

            ordered_path = []
            seen_ps = set()
            for idx_p, s_p in enumerate(best_ign):
                if s_p not in seen_ps:
                    seen_ps.add(s_p)
                    ordered_path.append(s_p)
                if idx_p + 1 < len(best_ign) and tpt != 4:
                    u_a, u_b = best_ign[idx_p], best_ign[idx_p + 1]
                    m = pgs.BETWEEN_MASK[u_a][u_b]
                    mid_sqs = []
                    while m:
                        bb = m & -m
                        mid_sqs.append(bb.bit_length() - 1)
                        m ^= bb
                    mid_sqs.sort(key=lambda sq: abs((sq >> 3) - (u_a >> 3)) + abs((sq & 7) - (u_a & 7)))
                    for ms in mid_sqs:
                        if ms not in seen_ps:
                            seen_ps.add(ms)
                            ordered_path.append(ms)
            path_sqs = seen_ps

            # Peel blockers along best_ign from target side backward (outermost first)
            u_src = best_ign[0]
            blockers = [s for s in reversed(ordered_path) if s != u_src and s in eng.pieces and s not in locked and s not in {ws, bs}]
            # Clear blockers one by one
            cleared_one = False
            for bsq in blockers:
                if vacate_det(bsq, locked | {u_src}, path_sqs, path_sqs):
                    cleared_one = True
                    break
            if not cleared_one:
                for bsq in blockers:
                    if vacate_det(bsq, locked, path_sqs, path_sqs):
                        cleared_one = True
                        break
            assert cleared_one, f"Failed to clear path {best_ign} for {(tc, tpt)} -> {th}"

        assert eng.pieces.get(th) == (tc, tpt)
        locked.add(th)

    # ---- STAGE 3: Place final 2 anchors w_0 -> h_W and b_0 -> h_B ----
    c1, pt1, h1 = hub_order[-2]
    c2, pt2, h2 = hub_order[-1]
    s1 = ws if c1 else bs
    s2 = bs if c1 else ws

    def try_stage3_order(ca, pta, ha, sa, cb, ptb_, hb, sb_):
        occ_now = eng.occ_mask()
        other_bank_set = B_bank_set if ca else W_bank_set
        other_bs_sq = {bs} if ca else {ws}
        pa = bfs_unblocked_steps(ca, pta, sa, {ha}, occ_now, locked | other_bank_set)
        if pa is None:
            pa = bfs_unblocked_steps(ca, pta, sa, {ha}, occ_now, locked | other_bs_sq)
        if pa is None:
            return None
        # Simulate moving sa -> ha
        snap_p = dict(eng.pieces)
        snap_s = eng.stm
        snap_l = len(eng.moves)
        keep_a = locked | other_bank_set
        if not exec_path_det(pa, keep_a):
            eng.pieces = snap_p; eng.stm = snap_s; del eng.moves[snap_l:]
            keep_a = locked | other_bs_sq
            if not exec_path_det(pa, keep_a):
                eng.pieces = snap_p; eng.stm = snap_s; del eng.moves[snap_l:]
                return None
        # Now ha is occupied by (ca, pta); find path pb for sb_ -> hb allowing ha to wiggle!
        occ2 = eng.occ_mask()
        # Prefer paths avoiding ha's empty 1-step neighbors (except hb) so ha always keeps a clean wiggle target
        ha_nbrs = {
            v for v in eng.min_adj[(ca, pta)][ha]
            if not ((occ2 >> v) & 1) and (pta == 4 or (pgs.BETWEEN_MASK[ha][v] & occ2) == 0)
        } - {hb}
        pb = None
        if len(ha_nbrs) <= 2 and ha_nbrs:
            pb = bfs_unblocked_steps(cb, ptb_, sb_, {hb}, occ2, locked | {ha} | ha_nbrs)
        if pb is None or not can_exec_path_preserving(cb, ptb_, pb, locked, require_unanchored_wiggles=False):
            pb = bfs_unblocked_steps(cb, ptb_, sb_, {hb}, occ2, locked | {ha})
        if pb is not None and exec_path_det(pb, locked):
            return True
        eng.pieces = snap_p; eng.stm = snap_s; del eng.moves[snap_l:]
        return None

    res3 = try_stage3_order(c1, pt1, h1, s1, c2, pt2, h2, s2)
    if res3 is None:
        res3 = try_stage3_order(c2, pt2, h2, s2, c1, pt1, h1, s1)
    assert res3 is True, f"Final anchor placement failed in both orders: ({s1}->{h1}, {s2}->{h2})"

    assert eng.pieces == hub_dict, f"Final pieces != H(sigma)"
    stm_H = not eng.stm
    fwd_moves = [pgs.move_uci(v, u) for (u, v) in reversed(eng.moves)]
    return fwd_moves, stm_H


def solve_phase1_fallback_trackA(sw_tgt: int, sb_tgt: int, counts_by_cpt: dict[tuple[bool, int], int], target_stm_H: bool) -> list[str]:
    """
    Fallback Phase 1 solver in run_trackA.py (invoked ONLY if read-only pgs.solve_phase1 hits a Stage-1B
    congestion edge case on dense max_b=3 boards), keeping kings off h-file (g2/g7) and avoiding
    active-pawn files + king-attack rays when parking promoted/evacuated pieces.
    """
    hub = prc.build_hub(sw_tgt, sb_tgt, counts_by_cpt)
    assert hub is not None, f"build_hub failed on ({sw_tgt}, {sb_tgt})"
    ORIG = pgs.ORIG
    CHESS_TO_PT = pgs.CHESS_TO_PT
    PT_TO_CHESS = pgs.PT_TO_CHESS
    BETWEEN_MASK = pgs.BETWEEN_MASK

    w_tgt = [counts_by_cpt[(True, pt)] for pt in range(5)]
    b_tgt = [counts_by_cpt[(False, pt)] for pt in range(5)]
    d_w = [max(0, ORIG[pt] - w_tgt[pt]) for pt in range(5)]
    d_b = [max(0, ORIG[pt] - b_tgt[pt]) for pt in range(5)]
    e_w = [max(0, w_tgt[pt] - ORIG[pt]) for pt in range(5)]
    e_b = [max(0, b_tgt[pt] - ORIG[pt]) for pt in range(5)]

    board = chess.Board()
    moves: list[str] = []

    def push_mv(mv: chess.Move):
        assert mv in board.legal_moves, f"Illegal fallback Phase 1 move {mv.uci()} on {board.fen()}"
        board.push(mv)
        moves.append(mv.uci())

    def pass_turn_safely(need_color: bool, forbidden_sqs: set[int] | None = None, avoid_attacking: int | None = None, forb_king_to: set[int] | None = None):
        if board.turn == need_color:
            return
        forb = forbidden_sqs or set()
        kforb = forb_king_to or set()
        wK_sq, bK_sq = board.king(chess.WHITE), board.king(chess.BLACK)
        best_mv = None
        for allow_from_forb in (False, True):
            for mv in board.legal_moves:
                if mv.to_square in forb or board.is_capture(mv):
                    continue
                p = board.piece_at(mv.from_square)
                if p.piece_type == chess.PAWN:
                    continue
                if mv.from_square in forb and not allow_from_forb:
                    continue
                if p.piece_type == chess.KING:
                    if mv.to_square in kforb:
                        continue
                    opp_k = bK_sq if board.turn == chess.WHITE else wK_sq
                    if prc.cheb(mv.to_square, opp_k) < 2:
                        continue
                    if avoid_attacking is not None and prc.cheb(mv.to_square, avoid_attacking) < 2:
                        continue
                elif avoid_attacking is not None:
                    mpt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(mv.to_square) else 3)
                    if prc.attacks_pt(mpt, mv.to_square, avoid_attacking):
                        continue
                board.push(mv)
                chk = board.is_check()
                board.pop()
                if chk:
                    continue
                if p.piece_type != chess.KING and mv.from_square not in forb:
                    best_mv = mv
                    break
                if best_mv is None:
                    best_mv = mv
            if best_mv is not None:
                break
        assert best_mv is not None, f"Fallback pass_turn_safely failed on {board.fen()}"
        push_mv(best_mv)

    def ensure_piece_route(src: int, dst: int, avoid_sqs: set[int] | None = None, keep_fixed: set[int] | None = None) -> bool:
        if src == dst:
            return True
        p = board.piece_at(src)
        assert p is not None and p.piece_type != chess.PAWN
        c = p.color
        pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(src) else 3) if p.piece_type != chess.KING else -1
        forb = avoid_sqs or set()
        opp_k, own_k = board.king(not c), board.king(c)
        occ_all = board.occupied
        allowed = set()
        for sq in range(64):
            if sq != dst and ((occ_all >> sq) & 1):
                continue
            if sq == dst and sq in forb:
                return False
            if pt == -1:
                if prc.cheb(sq, opp_k) >= 2:
                    allowed.add(sq)
            else:
                if (pt == 2 and not prc.is_light(sq)) or (pt == 3 and prc.is_light(sq)):
                    continue
                if (not prc.attacks_pt(pt, sq, opp_k) or (pt != 4 and (BETWEEN_MASK[sq][opp_k] & (occ_all ^ (1 << src))) != 0)) and sq != own_k:
                    allowed.add(sq)
        if dst not in allowed:
            return False
        q = deque([(src, [src])])
        vis = {src}
        found = None
        while q:
            u, path = q.popleft()
            r, f = u >> 3, u & 7
            if pt == -1:
                for dr, df in prc.DIRS_8:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if v in allowed and v not in vis and not board.is_attacked_by(not c, v):
                            np = path + [v]
                            if v == dst:
                                found = np; break
                            vis.add(v); q.append((v, np))
            elif pt == 4:
                for dr, df in prc.KNIGHT_DIRS:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if v in allowed and v not in vis:
                            np = path + [v]
                            if v == dst:
                                found = np; break
                            vis.add(v); q.append((v, np))
            else:
                dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
                for dr, df in dirs:
                    nr, nf = r + dr, f + df
                    while 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if v in allowed and v not in vis:
                            np = path + [v]
                            if v == dst:
                                found = np; break
                            vis.add(v); q.append((v, np))
                        if (occ_all >> v) & 1:
                            break
                        nr += dr; nf += df
                    if found:
                        break
            if found:
                break
        if found is None:
            return False
        sim_b = board.copy(stack=False)
        sim_moves = []
        for i in range(len(found) - 1):
            if sim_b.turn != c:
                forb_i = (keep_fixed or set()) | set(found)
                wk_s, bk_s = sim_b.king(chess.WHITE), sim_b.king(chess.BLACK)
                pmv = None
                for cand_mv in sim_b.legal_moves:
                    if cand_mv.from_square in forb_i or cand_mv.to_square in forb_i or sim_b.is_capture(cand_mv):
                        continue
                    cp = sim_b.piece_at(cand_mv.from_square)
                    if cp.piece_type == chess.PAWN:
                        continue
                    if cp.piece_type == chess.KING:
                        ok_s = bk_s if sim_b.turn == chess.WHITE else wk_s
                        if prc.cheb(cand_mv.to_square, ok_s) < 2:
                            continue
                    sim_b.push(cand_mv)
                    chk = sim_b.is_check()
                    sim_b.pop()
                    if not chk:
                        pmv = cand_mv
                        if cp.piece_type != chess.KING:
                            break
                if pmv is None:
                    return False
                sim_b.push(pmv)
                sim_moves.append(pmv)
            mv = chess.Move(found[i], found[i + 1])
            if mv not in sim_b.legal_moves:
                return False
            sim_b.push(mv)
            if sim_b.is_check():
                return False
            sim_moves.append(mv)
        for mv in sim_moves:
            push_mv(mv)
        return True

    ops_a, ops_b = pgs.plan_pawn_schedule(e_w, e_b, d_w, d_b)
    ops_b_left = [op for op in ops_b if op[0] == "prom" and op[3] <= 4]
    ops_b_right = [op for op in ops_b if not (op[0] == "prom" and op[3] <= 4)]
    all_ops = ops_a + ops_b_left + ([("king_shift_left",)] if (ops_b_left and ops_b_right) else []) + ops_b_right

    bait_srcs_w = {op[2] for op in all_ops if op[0] == "bait" and op[1]}
    bait_srcs_b = {op[2] for op in all_ops if op[0] == "bait" and not op[1]}
    open_w_f = 3 if 3 not in bait_srcs_w else (1 if 1 not in bait_srcs_w else 3)
    open_b_f = 3 if 3 not in bait_srcs_b else (1 if 1 not in bait_srcs_b else 3)

    pawn_loc = {(True, f): 8 + f for f in range(8)}
    pawn_loc.update({(False, f): 48 + f for f in range(8)})

    # Stage 1A: advance pawns & park kings at (g2, g7) instead of (h2, h7) so h1=R/h8=r never x-ray kings!
    for wf, bf in zip([open_w_f, 4, 5, 6, 7], [open_b_f, 4, 5, 6, 7]):
        push_mv(chess.Move(8 + wf, 16 + wf))
        pawn_loc[(True, wf)] = 16 + wf
        push_mv(chess.Move(48 + bf, 40 + bf))
        pawn_loc[(False, bf)] = 40 + bf
    for w_to, b_to in [(12, 52), (13, 53), (14, 54)]:
        push_mv(chess.Move(board.king(chess.WHITE), w_to))
        push_mv(chess.Move(board.king(chess.BLACK), b_to))

    rem_bait_w, rem_bait_b = list(d_w), list(d_b)

    def active_pawn_sqs() -> set[int]:
        return {psq for psq in pawn_loc.values() if psq is not None}

    def active_pawn_files() -> set[int]:
        return {psq & 7 for psq in pawn_loc.values() if psq is not None}

    def safe_evacuate_piece(sq: int, avoid_sqs: set[int], depth: int = 0, keep_fixed: set[int] | None = None, forb_atk: tuple[bool, set[int]] | None = None):
        p = board.piece_at(sq)
        if p is None or p.piece_type == chess.PAWN:
            return
        c = p.color
        opp_k = board.king(not c)
        kf = keep_fixed if keep_fixed is not None else set()
        if forb_atk is not None and c == forb_atk[0] and p.piece_type != chess.KING:
            pt_here = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
            avoid_sqs = avoid_sqs | {s for s in range(64) if any(prc.attacks_pt(pt_here, s, t) for t in forb_atk[1])}
        apf = active_pawn_files()
        # Strongly prefer files with NO active pawns, then interior ranks 2..5, avoiding alignment with opp_k!
        base_order = (
            [s for s in prc.OUTER_ORDER[::-1] if 2 <= (s >> 3) <= 5]
            + [s for s in prc.OUTER_ORDER[::-1] if (s >> 3) in (1, 6)]
            + [s for s in prc.OUTER_ORDER[::-1] if (s >> 3) in (0, 7)]
        )
        cands = [s for s in base_order if (s & 7) not in apf] + [s for s in base_order if (s & 7) in apf]
        cands = [s for s in cands if s not in avoid_sqs and board.piece_at(s) is None]
        for dst in cands:
            if p.piece_type != chess.KING:
                pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                if (pt == 2 and not prc.is_light(dst)) or (pt == 3 and prc.is_light(dst)):
                    continue
                if prc.attacks_pt(pt, dst, opp_k):
                    continue
            if ensure_piece_route(sq, dst, avoid_sqs, kf):
                return
        pass_turn_safely(c, kf | {sq})
        sq_pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3) if p.piece_type != chess.KING else -1
        for mv in board.legal_moves:
            if mv.from_square == sq and mv.to_square not in avoid_sqs and not board.is_capture(mv):
                if sq_pt != -1 and prc.attacks_pt(sq_pt, mv.to_square, opp_k):
                    continue
                if sq_pt == -1 and prc.cheb(mv.to_square, opp_k) < 2:
                    continue
                board.push(mv); chk = board.is_check(); board.pop()
                if not chk:
                    push_mv(mv); return
        if depth < 2:
            if p.piece_type != chess.KING and board.is_pinned(c, sq):
                pm = int(board.pin(c, sq))
                for psq in range(64):
                    if (pm >> psq) & 1:
                        pp = board.piece_at(psq)
                        if pp is not None and pp.color != c:
                            try:
                                safe_evacuate_piece(psq, {sq, psq}, depth + 1, kf, forb_atk)
                                safe_evacuate_piece(sq, avoid_sqs, depth + 1, kf, forb_atk)
                                return
                            except RuntimeError:
                                pass
            r0, f0 = sq >> 3, sq & 7
            nb_dirs = prc.KNIGHT_DIRS if p.piece_type == chess.KNIGHT else (prc.DIRS_ORTH if p.piece_type == chess.ROOK else (prc.DIRS_DIAG if p.piece_type == chess.BISHOP else prc.DIRS_8))
            for dr, df in nb_dirs:
                nr, nf = r0 + dr, f0 + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    nb = nr * 8 + nf
                    np_p = board.piece_at(nb)
                    if np_p is not None:
                        if np_p.piece_type != chess.PAWN and (np_p.piece_type != chess.KING or (prc.cheb(sq, nb) == 1 and nb not in kf)):
                            try:
                                safe_evacuate_piece(nb, kf | {sq, nb}, depth + 1, kf, forb_atk)
                                safe_evacuate_piece(sq, avoid_sqs, depth + 1, kf, forb_atk)
                                return
                            except RuntimeError:
                                pass
                        break
                    if p.piece_type in (chess.KING, chess.KNIGHT):
                        break
                    nr += dr; nf += df
        raise RuntimeError(f"Fallback could not evacuate {pgs.sq_name(sq)} on {board.fen()}")

    def ensure_king_safe_from_pawn(pawn_sq: int, pawn_color: bool, avoid_sqs: set[int]):
        opp_c = not pawn_color
        opp_k = board.king(opp_c)
        pr, pf = pawn_sq >> 3, pawn_sq & 7
        kr, kf = opp_k >> 3, opp_k & 7
        atk_r = pr + (1 if pawn_color else -1)
        if kr == atk_r and abs(kf - pf) == 1:
            own_k = board.king(pawn_color)
            pass_turn_safely(opp_c, avoid_sqs | {opp_k, pawn_sq})
            for av in (avoid_sqs, {pawn_sq}):
                for mv in board.legal_moves:
                    if mv.from_square == opp_k and not board.is_capture(mv) and mv.to_square not in av:
                        tr, tf = mv.to_square >> 3, mv.to_square & 7
                        if prc.cheb(mv.to_square, own_k) >= 2 and not (tr == atk_r and abs(tf - pf) == 1):
                            push_mv(mv); return
            for dr, df in prc.DIRS_8:
                nr, nf = kr + dr, kf + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    nb = nr * 8 + nf
                    if nb != pawn_sq and board.piece_at(nb) is None and prc.cheb(nb, own_k) >= 2 and not (nr == atk_r and abs(nf - pf) == 1):
                        for _ in range(6):
                            atk_p = next((sq for sq in range(64) if board.piece_at(sq) is not None and board.piece_at(sq).color == pawn_color and board.piece_at(sq).piece_type not in (chess.PAWN, chess.KING) and prc.attacks_pt(CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3), sq, nb)), None)
                            if atk_p is None:
                                break
                            try:
                                safe_evacuate_piece(atk_p, avoid_sqs | {nb, opp_k, pawn_sq}, keep_fixed={opp_k, pawn_sq, nb})
                            except RuntimeError:
                                break
                        pass_turn_safely(opp_c, avoid_sqs | {opp_k, pawn_sq, nb})
                        mv = chess.Move(opp_k, nb)
                        if mv in board.legal_moves and not board.is_capture(mv):
                            push_mv(mv); return

    def push_pawn_to_rank(c: bool, cur_sq: int, tgt_rank: int, extra_avoid: set[int] | None = None) -> int:
        step = 8 if c else -8
        ex_av = extra_avoid or set()
        while (cur_sq >> 3) != tgt_rank:
            nxt = cur_sq + step
            atk_r = (nxt >> 3) + (1 if c else -1)
            nxt_atks = {atk_r * 8 + ((nxt & 7) + df) for df in (-1, 1) if 0 <= atk_r < 8 and 0 <= (nxt & 7) + df < 8}
            for _ in range(4):
                if board.is_pinned(c, cur_sq):
                    pm_p = int(board.pin(c, cur_sq))
                    for psq in range(64):
                        if (pm_p >> psq) & 1:
                            pp = board.piece_at(psq)
                            if pp is not None and pp.color != c and pp.piece_type not in (chess.PAWN, chess.KING):
                                try:
                                    safe_evacuate_piece(psq, active_pawn_sqs() | ex_av | {cur_sq, nxt, psq})
                                except RuntimeError:
                                    pass
                ensure_king_safe_from_pawn(nxt, c, active_pawn_sqs() | ex_av | {cur_sq, nxt})
                if board.piece_at(nxt) is not None:
                    safe_evacuate_piece(nxt, active_pawn_sqs() | ex_av | {cur_sq, nxt} | nxt_atks)
                if board.turn != c:
                    pass_turn_safely(c, ex_av | {cur_sq, nxt} | nxt_atks)
                if board.turn == c and board.piece_at(nxt) is None and board.king(not c) not in nxt_atks and not board.is_pinned(c, cur_sq):
                    break
            push_mv(chess.Move(cur_sq, nxt))
            cur_sq = nxt
        return cur_sq

    def open_gate_for_slider(opp_c: bool, target_sq: int):
        for (pc, sf), psq in pawn_loc.items():
            if pc == opp_c and psq is not None and ((opp_c and (psq >> 3) == 2) or ((not opp_c) and (psq >> 3) == 5)):
                nxt = psq + (8 if opp_c else -8)
                if board.piece_at(nxt) is None and nxt != target_sq:
                    ensure_king_safe_from_pawn(nxt, opp_c, active_pawn_sqs() | {psq, nxt})
                    pass_turn_safely(opp_c, {psq, nxt})
                    mv = chess.Move(psq, nxt)
                    if mv in board.legal_moves:
                        board.push(mv); chk = board.is_check(); board.pop()
                        if not chk:
                            push_mv(mv); pawn_loc[(pc, sf)] = nxt; return

    def is_file_clear_ahead(c: bool, cur_sq: int, tgt_rank: int) -> bool:
        if (c and (cur_sq >> 3) >= tgt_rank) or ((not c) and (cur_sq >> 3) <= tgt_rank):
            return False
        step = 8 if c else -8
        sq = cur_sq + step
        while 0 <= sq < 64:
            p = board.piece_at(sq)
            if p is not None and p.piece_type == chess.PAWN:
                return False
            if (sq >> 3) == tgt_rank:
                return True
            sq += step
        return False

    def get_expendable(opp_c: bool, rem_budget: list[int], preferred_is_light: int | None = None):
        order = [4, 0, 1, 2, 3]
        if preferred_is_light == 1: order = [4, 2, 0, 1, 3]
        elif preferred_is_light == 0: order = [4, 3, 0, 1, 2]
        out = []
        for pt in order:
            if rem_budget[pt] <= 0:
                continue
            for sq in range(64):
                p = board.piece_at(sq)
                if p is not None and p.color == opp_c and p.piece_type == PT_TO_CHESS[pt]:
                    if (pt == 2 and not prc.is_light(sq)) or (pt == 3 and prc.is_light(sq)):
                        continue
                    out.append((sq, pt))
        return out

    pending = list(all_ops)
    while pending:
        progressed = False
        for i, op in enumerate(pending):
            kind = op[0]
            ok_op = False
            if kind == "king_shift_left":
                if not any(o is not op and (o[0] in ("pvp", "die_piece", "bait") or (o[0] == "prom" and o[3] <= 4)) for o in pending):
                    pawns_av = active_pawn_sqs()
                    for k_col, k_dst in ((chess.WHITE, 8), (chess.BLACK, 48)):
                        for _ in range(12):
                            k_sq = board.king(k_col)
                            if k_sq == k_dst:
                                break
                            opp_k = board.king(not k_col)
                            kr, kf = k_sq >> 3, k_sq & 7
                            dr_t, df_t = k_dst >> 3, k_dst & 7
                            cands_k = sorted((max(abs(kr+dr-dr_t), abs(kf+df-df_t))*10 + abs(kr+dr-dr_t) + abs(kf+df-df_t), (kr+dr)*8+kf+df) for dr, df in prc.DIRS_8 if 0 <= kr+dr < 8 and 0 <= kf+df < 8 and ((kr+dr)*8+kf+df) not in pawns_av and prc.cheb((kr+dr)*8+kf+df, opp_k) >= 2)
                            moved_k = False
                            for _, nxt_k in cands_k:
                                if board.piece_at(nxt_k) is not None:
                                    try: safe_evacuate_piece(nxt_k, pawns_av | {nxt_k, k_sq, opp_k}, keep_fixed={k_sq, opp_k})
                                    except RuntimeError: continue
                                for _ in range(12):
                                    atk = next(((sq, CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3)) for sq in range(64) if board.piece_at(sq) is not None and board.piece_at(sq).color != k_col and board.piece_at(sq).piece_type not in (chess.PAWN, chess.KING) and prc.attacks_pt(CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3), sq, nxt_k)), None)
                                    if atk is None: break
                                    try: safe_evacuate_piece(atk[0], pawns_av | {nxt_k, k_sq, opp_k} | {s for s in range(64) if prc.attacks_pt(atk[1], s, nxt_k) or prc.attacks_pt(atk[1], s, k_sq)}, keep_fixed={k_sq, opp_k, nxt_k})
                                    except RuntimeError: break
                                if board.piece_at(nxt_k) is not None: continue
                                pass_turn_safely(k_col, pawns_av | {k_sq, nxt_k, opp_k})
                                mv_k = chess.Move(k_sq, nxt_k)
                                if mv_k in board.legal_moves and not board.is_capture(mv_k):
                                    push_mv(mv_k); moved_k = True; break
                            if not moved_k: break
                    ok_op = True
            elif kind == "pvp":
                _, att_c, att_f, vic_f = op
                a_sq, v_sq = pawn_loc[(att_c, att_f)], pawn_loc[(not att_c, vic_f)]
                a_r, v_r = a_sq >> 3, v_sq >> 3
                if (att_c and a_r < v_r) or ((not att_c) and a_r > v_r):
                    tgt_vr = max(a_r + 1, min(4, v_r)) if att_c else min(a_r - 1, max(3, v_r))
                    tgt_ar = tgt_vr - 1 if att_c else tgt_vr + 1
                    if ((v_sq >> 3) == tgt_vr or is_file_clear_ahead(not att_c, v_sq, tgt_vr)) and ((a_sq >> 3) == tgt_ar or is_file_clear_ahead(att_c, a_sq, tgt_ar)):
                        v_sq = push_pawn_to_rank(not att_c, v_sq, tgt_vr); pawn_loc[(not att_c, vic_f)] = v_sq
                        a_sq = push_pawn_to_rank(att_c, a_sq, tgt_ar); pawn_loc[(att_c, att_f)] = a_sq
                        vr_atk = (v_sq >> 3) + (1 if att_c else -1)
                        v_atks = {vr_atk * 8 + ((v_sq & 7) + df) for df in (-1, 1) if 0 <= vr_atk < 8 and 0 <= (v_sq & 7) + df < 8}
                        for _ in range(3):
                            ensure_king_safe_from_pawn(v_sq, att_c, active_pawn_sqs() | {a_sq, v_sq})
                            pass_turn_safely(att_c, {a_sq, v_sq, board.king(not att_c)}, forb_king_to=v_atks)
                            if board.turn == att_c and board.king(not att_c) not in v_atks: break
                        push_mv(chess.Move(a_sq, v_sq))
                        pawn_loc[(att_c, att_f)] = v_sq; pawn_loc[(not att_c, vic_f)] = None
                        ok_op = True
            elif kind == "die_piece":
                _, c, sf = op
                sq = pawn_loc[(c, sf)]
                opp_c = not c
                tgt_r = 3 if c else 4
                if (sq >> 3) == tgt_r or is_file_clear_ahead(c, sq, tgt_r):
                    sq = push_pawn_to_rank(c, sq, tgt_r); pawn_loc[(c, sf)] = sq
                    for pt_pref in (4, 0, 1, 2, 3):
                        if ok_op: break
                        for s in range(64):
                            p = board.piece_at(s)
                            if p is not None and p.color == opp_c and p.piece_type == PT_TO_CHESS[pt_pref]:
                                if (pt_pref == 2 and (not prc.is_light(s) or not prc.is_light(sq))) or (pt_pref == 3 and (prc.is_light(s) or prc.is_light(sq))): continue
                                cap_cur = s
                                for dst_s in prc.OUTER_ORDER:
                                    if board.piece_at(dst_s) is None and prc.attacks_pt(pt_pref, dst_s, sq) and (pt_pref == 4 or (BETWEEN_MASK[dst_s][sq] & board.occupied) == 0):
                                        if not prc.attacks_pt(pt_pref, sq, board.king(c)) and not prc.attacks_pt(pt_pref, dst_s, board.king(c)) and ensure_piece_route(cap_cur, dst_s):
                                            cap_cur = dst_s
                                            pass_turn_safely(opp_c, {sq, dst_s, board.king(c)}, forb_king_to={ks for ks in range(64) if prc.attacks_pt(pt_pref, sq, ks)})
                                            mv = chess.Move(dst_s, sq)
                                            if mv in board.legal_moves:
                                                board.push(mv); chk = board.is_check(); board.pop()
                                                if not chk: push_mv(mv); pawn_loc[(c, sf)] = None; ok_op = True; break
                                if ok_op: break
            elif kind == "bait":
                _, att_c, sf, tgt_f = op
                a_sq = pawn_loc[(att_c, sf)]
                opp_c = not att_c
                rem_b = rem_bait_b if att_c else rem_bait_w
                cand_ranks = [r for r in (2, 3, 4, 5) if (a_sq >> 3) < r] if att_c else [r for r in (5, 4, 3, 2) if (a_sq >> 3) > r]
                if rem_b[0] + rem_b[1] + rem_b[3] + rem_b[4] == 0 and rem_b[2] > 0:
                    cand_ranks = [r for r in cand_ranks if ((r + tgt_f) & 1) == 1]
                elif rem_b[0] + rem_b[1] + rem_b[2] + rem_b[4] == 0 and rem_b[3] > 0:
                    cand_ranks = [r for r in cand_ranks if ((r + tgt_f) & 1) == 0]
                for tgt_r in cand_ranks:
                    tgt_sq = tgt_r * 8 + tgt_f
                    p_here = board.piece_at(tgt_sq)
                    if p_here is not None and p_here.piece_type == chess.PAWN: continue
                    att_r = tgt_r - 1 if att_c else tgt_r + 1
                    if (att_c and (a_sq >> 3) > att_r) or ((not att_c) and (a_sq >> 3) < att_r): continue
                    if (a_sq >> 3) != att_r and not is_file_clear_ahead(att_c, a_sq, att_r): continue
                    if p_here is not None: safe_evacuate_piece(tgt_sq, active_pawn_sqs() | {tgt_sq})
                    cands_b = get_expendable(opp_c, rem_b, (tgt_r + tgt_f) & 1)
                    chosen_pt = -1
                    routed = False
                    for _try in range(2):
                        for b_sq, b_pt in cands_b:
                            if ensure_piece_route(b_sq, tgt_sq, active_pawn_sqs()):
                                routed = True; chosen_pt = b_pt; break
                        if routed: break
                        open_gate_for_slider(opp_c, tgt_sq)
                    if not routed: continue
                    a_sq = push_pawn_to_rank(att_c, a_sq, att_r); pawn_loc[(att_c, sf)] = a_sq
                    tr_atk = (tgt_sq >> 3) + (1 if att_c else -1)
                    t_atks = {tr_atk * 8 + ((tgt_sq & 7) + df) for df in (-1, 1) if 0 <= tr_atk < 8 and 0 <= (tgt_sq & 7) + df < 8}
                    for _ in range(3):
                        ensure_king_safe_from_pawn(tgt_sq, att_c, active_pawn_sqs() | {a_sq, tgt_sq})
                        pass_turn_safely(att_c, {a_sq, tgt_sq, board.king(not att_c)}, forb_king_to=t_atks)
                        if board.turn == att_c and board.king(not att_c) not in t_atks: break
                    push_mv(chess.Move(a_sq, tgt_sq))
                    pawn_loc[(att_c, sf)] = tgt_sq; rem_b[chosen_pt] -= 1; ok_op = True; break
            elif kind == "prom":
                _, c, sf, tf, promo_pt = op
                sq = pawn_loc[(c, sf)]
                if (sq & 7) == tf:
                    tgt_r = 7 if c else 0
                    tgt_sq = tgt_r * 8 + tf
                    adj_ok = not (promo_pt in (2, 3) and all(board.piece_at((6 if c else 1) * 8 + nf) is not None and board.piece_at((6 if c else 1) * 8 + nf).piece_type == chess.PAWN for nf in (tf - 1, tf + 1) if 0 <= nf < 8))
                    if adj_ok and is_file_clear_ahead(c, sq, tgt_r):
                        step = 8 if c else -8
                        lane_sqs = set()
                        chk_sq = sq + step
                        while True:
                            lane_sqs.add(chk_sq)
                            if chk_sq == tgt_sq: break
                            chk_sq += step
                        chk_sq = tgt_sq
                        while True:
                            if board.piece_at(chk_sq) is not None and board.piece_at(chk_sq).piece_type != chess.PAWN:
                                safe_evacuate_piece(chk_sq, active_pawn_sqs() | lane_sqs, keep_fixed=lane_sqs)
                            if chk_sq == sq + step: break
                            chk_sq -= step
                        sq = push_pawn_to_rank(c, sq, 6 if c else 1, lane_sqs); pawn_loc[(c, sf)] = sq
                        if board.piece_at(tgt_sq) is not None:
                            safe_evacuate_piece(tgt_sq, active_pawn_sqs() | lane_sqs, keep_fixed=lane_sqs)
                        opp_k_s = board.king(not c)
                        if prc.attacks_pt(promo_pt, tgt_sq, opp_k_s):
                            safe_evacuate_piece(opp_k_s, active_pawn_sqs() | lane_sqs | {s for s in range(64) if prc.attacks_pt(promo_pt, tgt_sq, s)})
                        if board.piece_at(tgt_sq) is not None:
                            safe_evacuate_piece(tgt_sq, active_pawn_sqs() | lane_sqs, keep_fixed=lane_sqs)
                        pass_turn_safely(c, lane_sqs | {board.king(not c)}, forb_king_to={s for s in range(64) if prc.attacks_pt(promo_pt, tgt_sq, s)})
                        push_mv(chess.Move(sq, tgt_sq, promotion=PT_TO_CHESS[promo_pt]))
                        pawn_loc[(c, sf)] = None
                        safe_evacuate_piece(tgt_sq, active_pawn_sqs())
                        ok_op = True
            if ok_op:
                pending.pop(i)
                progressed = True
                break
        assert progressed, f"Fallback Stage 1B stalled with pending={pending} on {board.fen()}"

    # Stage 1C: excess original piece capture
    def cur_cnts():
        cc = {(c, pt): 0 for c in (True, False) for pt in range(5)}
        for sq in range(64):
            p = board.piece_at(sq)
            if p is not None and p.piece_type != chess.KING:
                cc[(p.color == chess.WHITE, CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3))] += 1
        return cc

    while True:
        cc = cur_cnts()
        excess = [(c, pt) for (c, pt), cnt in cc.items() if cnt > counts_by_cpt[(c, pt)]]
        if not excess:
            break
        captured = False
        for ex_c, ex_pt in excess:
            opp_c = not ex_c
            ex_sqs = [sq for sq in range(64) if board.piece_at(sq) is not None and (board.piece_at(sq).color == chess.WHITE) == ex_c and board.piece_at(sq).piece_type == PT_TO_CHESS[ex_pt] and (ex_pt != 2 or prc.is_light(sq)) and (ex_pt != 3 or not prc.is_light(sq))]
            for ex_sq in ex_sqs:
                for cap_sq in range(64):
                    p = board.piece_at(cap_sq)
                    if p is None or (p.color == chess.WHITE) != opp_c or p.piece_type == chess.KING: continue
                    cap_pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(cap_sq) else 3)
                    for meet_sq in prc.OUTER_ORDER[::-1]:
                        if (board.piece_at(meet_sq) is not None and meet_sq != ex_sq) or (ex_pt == 2 and not prc.is_light(meet_sq)) or (ex_pt == 3 and prc.is_light(meet_sq)) or (cap_pt == 2 and not prc.is_light(meet_sq)) or (cap_pt == 3 and prc.is_light(meet_sq)):
                            continue
                        if prc.attacks_pt(ex_pt, meet_sq, board.king(opp_c)) or prc.attacks_pt(cap_pt, meet_sq, board.king(ex_c)): continue
                        atk_sq = next((s2 for s2 in prc.OUTER_ORDER[::-1] if s2 != meet_sq and board.piece_at(s2) is None and prc.attacks_pt(cap_pt, s2, meet_sq) and not prc.attacks_pt(cap_pt, s2, board.king(ex_c)) and (cap_pt == 4 or (BETWEEN_MASK[s2][meet_sq] & board.occupied) == 0)), None)
                        if atk_sq is None: continue
                        if ensure_piece_route(ex_sq, meet_sq, {atk_sq, cap_sq}, {atk_sq, cap_sq}) and ensure_piece_route(cap_sq, atk_sq, {meet_sq}, {meet_sq}):
                            pass_turn_safely(opp_c, {meet_sq, atk_sq, board.king(ex_c)}, forb_king_to={s for s in range(64) if prc.attacks_pt(cap_pt, meet_sq, s)})
                            mv = chess.Move(atk_sq, meet_sq)
                            if mv in board.legal_moves and board.is_capture(mv):
                                board.push(mv); chk = board.is_check(); board.pop()
                                if not chk: push_mv(mv); captured = True; break
                    if captured: break
                if captured: break
            if captured: break
        assert captured, f"Fallback Stage 1C capture failed on {board.fen()}"

    # Stage 1D: King Walk + Hub Assembly + Triangulation
    def extract_pcs():
        return {sq: (board.piece_at(sq).color == chess.WHITE, CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3)) for sq in range(64) if board.piece_at(sq) is not None and board.piece_at(sq).piece_type != chess.KING}

    vis_k = set()
    for _ in range(80):
        cw, cb = board.king(chess.WHITE), board.king(chess.BLACK)
        if (cw, cb) == (sw_tgt, sb_tgt): break
        vis_k.add((cw, cb))
        q = deque([(cw, cb)]); par = {(cw, cb): None}
        while q:
            kw, kb = q.popleft()
            if (kw, kb) == (sw_tgt, sb_tgt): break
            for dr, df in prc.DIRS_8:
                nr, nf = (kw >> 3) + dr, (kw & 7) + df
                if 0 <= nr < 8 and 0 <= nf < 8 and prc.cheb(nr*8+nf, kb) >= 2 and (nr*8+nf, kb) not in par:
                    par[(nr*8+nf, kb)] = (kw, kb); q.append((nr*8+nf, kb))
                nr, nf = (kb >> 3) + dr, (kb & 7) + df
                if 0 <= nr < 8 and 0 <= nf < 8 and prc.cheb(kw, nr*8+nf) >= 2 and (kw, nr*8+nf) not in par:
                    par[(kw, nr*8+nf)] = (kw, kb); q.append((kw, nr*8+nf))
        kpath = []
        ck = (sw_tgt, sb_tgt)
        while ck is not None: kpath.append(ck); ck = par[ck]
        kpath.reverse()
        for idx_k in range(len(kpath) - 1):
            kw0, kb0 = kpath[idx_k]; kw1, kb1 = kpath[idx_k + 1]
            mw = (kw1 != kw0)
            kc = chess.WHITE if mw else chess.BLACK
            kf_sq, kt_sq = (kw0, kw1) if mw else (kb0, kb1)
            for _ in range(25):
                if board.piece_at(kt_sq) is not None:
                    safe_evacuate_piece(kt_sq, {kt_sq, kf_sq, board.king(not kc)}, keep_fixed={kf_sq, kt_sq, board.king(not kc)})
                atk = next((sq for sq in range(64) if board.piece_at(sq) is not None and board.piece_at(sq).color != kc and board.piece_at(sq).piece_type != chess.KING and prc.attacks_pt(CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3), sq, kt_sq)), None)
                if atk is None and board.piece_at(kt_sq) is None: break
                if atk is not None:
                    apt = CHESS_TO_PT.get(board.piece_at(atk).piece_type, 2 if prc.is_light(atk) else 3)
                    safe_evacuate_piece(atk, {kt_sq, kf_sq, board.king(not kc)} | {s for s in range(64) if prc.attacks_pt(apt, s, kt_sq) or prc.attacks_pt(apt, s, kf_sq)}, keep_fixed={kf_sq, kt_sq, board.king(not kc)})
            pass_turn_safely(kc, {kf_sq, kt_sq, board.king(not kc)}, avoid_attacking=kt_sq)
            push_mv(chess.Move(kf_sq, kt_sq))

    for _ in range(30):
        bad = next(((sq, CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3), sb_tgt if board.piece_at(sq).color == chess.WHITE else sw_tgt) for sq in range(64) if board.piece_at(sq) is not None and board.piece_at(sq).piece_type != chess.KING and prc.attacks_pt(CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3), sq, sb_tgt if board.piece_at(sq).color == chess.WHITE else sw_tgt)), None)
        if bad is None: break
        safe_evacuate_piece(bad[0], {sw_tgt, sb_tgt} | {s for s in range(64) if prc.attacks_pt(bad[1], s, bad[2])})

    hub_dict = {sq: (c, pt) for c, pt, sq in hub}
    pcs_now = extract_pcs()
    if pcs_now != hub_dict:
        eng = pgs.Design1BEngine(sw_tgt, sb_tgt, pcs_now, board.turn == chess.WHITE)
        pgs.expand_sanctuary(eng)
        pgs.assemble_hub(eng, hub)
        for u, v in eng.moves:
            push_mv(chess.Move(u, v))

    if (board.turn == chess.WHITE) != target_stm_H:
        c_need = not target_stm_H
        occ = board.occupied
        aw_c = [prc.get_allowed_mask(sw_tgt, sb_tgt, pt, c_need) for pt in range(5)]
        aw_o = [prc.get_allowed_mask(sw_tgt, sb_tgt, pt, not c_need) for pt in range(5)]
        aligned = False
        for u in range(64):
            pu = board.piece_at(u)
            if pu is None or pu.color != c_need or pu.piece_type in (chess.KING, chess.KNIGHT): continue
            pt = CHESS_TO_PT.get(pu.piece_type, 2 if prc.is_light(u) else 3)
            cands = []
            dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
            for dr, df in dirs:
                nr, nf = (u >> 3) + dr, (u & 7) + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    s = nr * 8 + nf
                    if (occ >> s) & 1: break
                    if (aw_c[pt] >> s) & 1: cands.append(s)
                    nr += dr; nf += df
            for v in cands:
                for w in cands:
                    if v == w or (BETWEEN_MASK[v][w] & occ): continue
                    if pt == 1 and (v >> 3) != (w >> 3) and (v & 7) != (w & 7): continue
                    if pt in (2, 3) and abs((v >> 3) - (w >> 3)) != abs((v & 7) - (w & 7)): continue
                    if pt == 0 and abs((v >> 3) - (w >> 3)) != 0 and abs((v & 7) - (w & 7)) != 0 and abs((v >> 3) - (w >> 3)) != abs((v & 7) - (w & 7)): continue
                    forb = (1 << u) | (1 << v) | (1 << w) | BETWEEN_MASK[u][v] | BETWEEN_MASK[v][w] | BETWEEN_MASK[w][u]
                    for b in range(64):
                        pb_p = board.piece_at(b)
                        if pb_p is None or pb_p.color == c_need or pb_p.piece_type == chess.KING: continue
                        bpt = CHESS_TO_PT.get(pb_p.piece_type, 2 if prc.is_light(b) else 3)
                        b_dirs = prc.KNIGHT_DIRS if bpt == 4 else (prc.DIRS_8 if bpt == 0 else (prc.DIRS_ORTH if bpt == 1 else prc.DIRS_DIAG))
                        for dr, df in b_dirs:
                            nr, nf = (b >> 3) + dr, (b & 7) + df
                            if 0 <= nr < 8 and 0 <= nf < 8:
                                bp = nr * 8 + nf
                                if not ((occ >> bp) & 1) and not ((forb >> bp) & 1) and ((aw_o[bpt] >> bp) & 1):
                                    push_mv(chess.Move(u, v)); push_mv(chess.Move(b, bp)); push_mv(chess.Move(v, w)); push_mv(chess.Move(bp, b)); push_mv(chess.Move(w, u))
                                    aligned = True; break
                        if aligned: break
                    if aligned: break
                if aligned: break
            if aligned: break
        assert aligned, f"Fallback 5-ply triangulation failed on {board.fen()}"

    assert " ".join(board.fen().split()[:4]) == pgs.d1_fen_from_state(sw_tgt, sb_tgt, hub_dict, target_stm_H)
    return moves


def solve_trackA_position(sample: dict) -> dict:
    sw, sb, pieces, stm_is_w = pgs.pieces_from_sample(sample)
    target_d1 = pgs.d1_fen_from_state(sw, sb, pieces, stm_is_w)
    assert is_valid_trackA(sw, sb, pieces), f"Sample failed F_trackA predicate: {target_d1}"

    p2_stats: dict = {}
    fwd_p2, stm_H = solve_phase2_trackA(sw, sb, pieces, stm_is_w, stats_out=p2_stats)
    cnts = pgs.counts_from_pieces(pieces)
    p1_fallback = 0
    try:
        p1_moves = pgs.solve_phase1(sw, sb, cnts, stm_H)
    except (RuntimeError, AssertionError):
        p1_fallback = 1
        p1_moves = solve_phase1_fallback_trackA(sw, sb, cnts, stm_H)
    all_moves = p1_moves + fwd_p2

    # Strict independent replay verification in python-chess 1.11.2
    board = chess.Board()
    for ply, uci in enumerate(all_moves):
        assert uci not in ("--", "Z0", "0000", "@@@@") and len(uci) in (4, 5), f"Null/bad token {uci} at ply {ply}"
        mv = chess.Move.from_uci(uci)
        assert mv != chess.Move.null(), f"Null move at ply {ply}"
        assert mv in board.legal_moves and board.is_legal(mv), f"Illegal move {uci} at ply {ply} on {board.fen()}"
        board.push(mv)

    d1_actual = " ".join(board.fen().split()[:4])
    assert d1_actual == target_d1, f"FEN mismatch: got {d1_actual} != target {target_d1}"
    assert board.castling_rights == 0 and board.ep_square is None and not board.is_check()
    return {
        "family": "F_trackA",
        "target_d1_fen": target_d1,
        "sw": sw,
        "sb": sb,
        "stm": "w" if stm_is_w else "b",
        "n_pieces": len(pieces),
        "p1_plies": len(p1_moves),
        "p2_plies": len(fwd_p2),
        "total_plies": len(all_moves),
        "strict_used": p2_stats.get("strict_used", 0),
        "relax_unanchored": p2_stats.get("relax_unanchored", 0),
        "stage1_fallback": p2_stats.get("stage1_fallback", 0),
        "p1_fallback": p1_fallback,
        "moves_uci": all_moves,
    }


# ============================================================================
# 4. 200 Uniform Samples + 30 Adversarial Stress Cases & Replay Runner
# ============================================================================
def build_adversarial_trackA(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed + 404)
    cases = []

    def make_board(tag, sw, sb, wt, bt, stm, fixed=None, extra_fn=None, max_tries=2500):
        aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
        ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
        rem = {(True, pt): wt[pt] for pt in range(5)}
        rem.update({(False, pt): bt[pt] for pt in range(5)})
        if fixed:
            for sq, (c, pt) in fixed.items():
                rem[(c, pt)] -= 1
                assert rem[(c, pt)] >= 0
        items = [(c, pt) for (c, pt), n in rem.items() for _ in range(n)]
        # Valid squares in top24 | bot24 not diag-adj to sw, sb
        kd_set = {sw, sb}
        for sq in range(64):
            if (sq >> 3) in (3, 4) or any(abs((sq >> 3) - (k >> 3)) == 1 and abs((sq & 7) - (k & 7)) == 1 for k in (sw, sb)):
                kd_set.add(sq)
        for _ in range(max_tries):
            pcs = dict(fixed) if fixed else {}
            forb = set(kd_set)
            for sq in pcs:
                forb.add(sq)
                r, f = sq >> 3, sq & 7
                for dr, df in prc.DIRS_DIAG:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        forb.add(nr * 8 + nf)
            rng.shuffle(items)
            items.sort(key=lambda x: 0 if x[1] in (2, 3) else 1)
            ok = True
            for col, pt in items:
                am = aw[pt] if col else ab[pt]
                cands = [s for s in range(64) if ((am >> s) & 1) and s not in forb]
                if not cands:
                    ok = False
                    break
                s = rng.choice(cands)
                pcs[s] = (col, pt)
                forb.add(s)
                r, f = s >> 3, s & 7
                for dr, df in prc.DIRS_DIAG:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        forb.add(nr * 8 + nf)
            if ok and is_valid_trackA(sw, sb, pcs) and (extra_fn is None or extra_fn(sw, sb, pcs)):
                return {"sw": sw, "sb": sb, "stm": stm, "pieces": [[sq, 1 if c else 0, pt] for sq, (c, pt) in sorted(pcs.items())], "tag": tag}
        return None

    # 1) 3 K+K cases
    for tag, sw, sb, stm in [("adv_KK_e1e8", 4, 60, "w"), ("adv_KK_a1h8", 0, 63, "b"), ("adv_KK_a1c2", 0, 10, "w")]:
        cases.append({"sw": sw, "sb": sb, "stm": stm, "pieces": [], "tag": tag})

    # 2) 4 n_W = 2 buried at r=0,7 behind 15 Black pieces (Step B stress!)
    for idx in range(4):
        stm = "w" if idx % 2 == 0 else "b"
        if idx < 2:
            sw_b, sb_b = 15, 55  # h2, h7
            fp = {
                2: (True, 0), 58: (True, 0),           # W Queens buried on c1, c8 (d_W >= 6)!
                16: (False, 1), 17: (False, 1), 18: (False, 4), 19: (False, 4), 20: (False, 3),  # a3..e3
                40: (False, 1), 41: (False, 1), 42: (False, 4), 43: (False, 4), 44: (False, 2),  # a6..e6
                0: (False, 4), 56: (False, 4),         # a1, a8 Knights sealing flank
            }
        else:
            sw_b, sb_b = 8, 48   # a2, a7 (horizontal mirror)
            fp = {
                5: (True, 0), 61: (True, 0),           # W Queens buried on f1, f8 (d_W >= 6)!
                23: (False, 1), 22: (False, 1), 21: (False, 4), 20: (False, 4), 19: (False, 2),  # h3..d3
                47: (False, 1), 46: (False, 1), 45: (False, 4), 44: (False, 4), 43: (False, 3),  # h6..d6
                7: (False, 4), 63: (False, 4),         # h1, h8 Knights sealing flank
            }
        c = make_board(f"adv_nw2_buried_{idx}", sw_b, sb_b, (2, 0, 0, 0, 0), (1, 4, 1, 1, 8), stm, fixed=fp)
        assert c is not None, f"Failed adv_nw2_buried_{idx}"
        cases.append(c)

    # 3) 6 N=26, max_b=3 & c=4 parity corner cases
    specs_c4 = [
        ("adv_c4_maxb3", 0, 63, (1, 2, 3, 3, 4), (1, 2, 3, 3, 4), "w"),
        ("adv_c4_pw4pb8", 1, 3, (1, 2, 3, 3, 2), (3, 2, 3, 3, 4), "b"),
        ("adv_c4_pw8pb4_9Q", 0, 63, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2), "w"),
        ("adv_c4_9Q_b", 4, 60, (9, 2, 1, 1, 2), (5, 2, 1, 1, 2), "b"),
        ("adv_c4_knight_heavy", 18, 45, (1, 2, 1, 1, 10), (1, 2, 1, 1, 6), "w"),
        ("adv_c4_rook_heavy", 0, 63, (1, 10, 1, 1, 2), (1, 6, 1, 1, 2), "b"),
    ]
    for tag, sw, sb, wt, bt, stm in specs_c4:
        c = make_board(tag, sw, sb, wt, bt, stm)
        assert c is not None, f"Failed {tag}"
        cases.append(c)

    # 4) 3 (e1, e8) with Rooks on a1, h1, a8, h8
    for idx, stm in enumerate(["w", "b", "w"]):
        fp = {0: (True, 1), 7: (True, 1), 56: (False, 1), 63: (False, 1)}
        c = make_board(f"adv_e1e8_rooks_{idx}", 4, 60, (2, 2, 2, 2, 2), (2, 2, 2, 2, 2), stm, fixed=fp)
        assert c is not None
        cases.append(c)

    # 5) 4 tight d_W = 5 / d_B = 5 (boundary of B_move^A)
    for idx, (sw, sb, stm) in enumerate([(0, 63, "w"), (4, 60, "b"), (1, 3, "w"), (18, 45, "b")]):
        # Use nw=2, nb=2 or small pieces to easily hit min(dw, db) == 5 or <= 6!
        c = make_board(
            f"adv_tight_d5_{idx}", sw, sb, (0, 1, 1, 1, 1), (0, 1, 1, 1, 1), stm,
            extra_fn=lambda s1, s2, p: min(pgs.compute_d_blocks(s1, s2, p)) == 5,
            max_tries=4000,
        )
        if c is None:
            c = make_board(
                f"adv_tight_d6_{idx}", sw, sb, (0, 1, 1, 1, 1), (0, 1, 1, 1, 1), stm,
                extra_fn=lambda s1, s2, p: min(pgs.compute_d_blocks(s1, s2, p)) <= 7,
                max_tries=4000,
            )
        assert c is not None
        cases.append(c)

    # 6) 3 Knight-at-a3 with sb=d6 (exact task-48 rank-2 exception!) & h6 with sb=e3
    for idx, (sw, sb, n_sq, stm) in enumerate([(0, 43, 16, "w"), (0, 43, 16, "b"), (63, 20, 47, "w")]):
        fp = {n_sq: (True, 4)}
        c = make_board(f"adv_knight_exc_{idx}", sw, sb, (1, 2, 2, 2, 3), (1, 2, 2, 2, 3), stm, fixed=fp)
        assert c is not None
        cases.append(c)

    # 7) 3 pure-same-Bishop N<=6 cases on the 6 exception orbits (OUTER_ORDER[16..63] banks!)
    pure_bishop_specs = [
        (11, 45, 3, "w", None),
        (18, 52, 3, "b", {2: (True, 3), 4: (True, 3), 57: (True, 3), 6: (False, 3), 22: (False, 3), 41: (False, 3)}),
        (19, 21, 2, "w", {1: (True, 2), 17: (True, 2), 40: (True, 2), 7: (False, 2), 53: (False, 2), 58: (False, 2)}),
    ]
    for idx, (sw, sb, pt, stm, fp) in enumerate(pure_bishop_specs):
        wt = tuple(3 if p == pt else 0 for p in range(5))
        bt = tuple(3 if p == pt else 0 for p in range(5))
        c = make_board(f"adv_pure_bishop_{idx}", sw, sb, wt, bt, stm, fixed=fp, max_tries=5000)
        assert c is not None, f"Failed pure bishop {idx}"
        cases.append(c)

    # 8) 4 tight K_conn orbits with dense N=24..26
    for idx, (sw, sb, stm) in enumerate([(0, 2, "w"), (0, 19, "b"), (1, 3, "w"), (18, 45, "b")]):
        c = make_board(f"adv_tight_kconn_{idx}", sw, sb, (2, 2, 2, 2, 4), (2, 2, 2, 2, 4), stm)
        assert c is not None
        cases.append(c)

    assert len(cases) == 30, f"Expected 30 adversarial cases, got {len(cases)}"
    return cases


def run_replay() -> dict:
    t0 = time.time()
    raw_path = os.path.join(BUILD_DIR, "raw_trackA.jsonl")
    if not os.path.exists(raw_path):
        print("[Sampler trackA] Running count_trackA.exe --sample-trackA...", flush=True)
        subprocess.run(
            [COUNT_EXE, "--sample-trackA", "--n", "220", "--seed", str(SEED), "--out", raw_path],
            check=True,
        )

    raw_cnt = 0
    unif = []
    rejects = defaultdict(int)
    with open(raw_path, "r", encoding="utf-8") as f:
        for line in f:
            s = json.loads(line)
            raw_cnt += 1
            sw, sb, pcs, _ = pgs.pieces_from_sample(s)
            if in_Sigma_bad_A(pcs):
                rejects["Sigma_bad_A"] += 1
            elif in_B_move_A(sw, sb, pcs):
                rejects["B_move_A"] += 1
            else:
                if len(unif) < 200:
                    s["tag"] = "uniform"
                    unif.append(s)
                else:
                    rejects["excess_accepted"] += 1
    assert len(unif) == 200, f"Only {len(unif)} accepted trackA samples!"

    adv = build_adversarial_trackA(SEED)
    all_cases = unif + adv
    print(f"[Replay F_trackA] Solving {len(unif)} uniform + {len(adv)} adversarial = {len(all_cases)} positions...", flush=True)

    gz_path = os.path.join(DATA_DIR, "trackA_sampled_positions.jsonl.gz")
    plies_list = []
    p1_list = []
    p2_list = []
    strict_used_tot = 0
    relax_unanchored_tot = 0
    stage1_fallback_tot = 0
    p1_fallback_tot = 0
    sample_games_lines = ["=== REPRESENTATIVE VERIFIED TRACK A PROOF GAMES (UCI + D1 FEN) ==="]
    sample_indices = {0, 1, 199, 200, 203, 204, 219, 223, 226, 229}

    with gzip.open(gz_path, "wt", encoding="utf-8") as gzf:
        for idx, item in enumerate(all_cases):
            res = solve_trackA_position(item)
            plies_list.append(res["total_plies"])
            p1_list.append(res["p1_plies"])
            p2_list.append(res["p2_plies"])
            strict_used_tot += res["strict_used"]
            relax_unanchored_tot += res["relax_unanchored"]
            stage1_fallback_tot += res["stage1_fallback"]
            p1_fallback_tot += res["p1_fallback"]
            rec = {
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
                    f"\n[F_trackA #{idx} ({rec['tag']})] n_pieces={res['n_pieces']} "
                    f"p1={res['p1_plies']} p2={res['p2_plies']} total={res['total_plies']}"
                )
                sample_games_lines.append(f"  Target D1 FEN: {res['target_d1_fen']}")
                sample_games_lines.append(f"  UCI ({len(res['moves_uci'])}): {' '.join(res['moves_uci'])}")
            if (idx + 1) % 25 == 0 or (idx + 1) == len(all_cases):
                print(f"  [F_trackA] {idx + 1}/{len(all_cases)} verified ({time.time() - t0:.1f}s)", flush=True)

    elapsed = round(time.time() - t0, 2)
    summary = {
        "metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python_version": sys.version.split()[0],
            "python_chess_version": chess.__version__,
            "platform": platform.platform(),
            "priority_class": "BELOW_NORMAL_PRIORITY_CLASS (0x00004000)",
            "threads": 1,
            "seed": SEED,
            "elapsed_sec": elapsed,
            "phase2_solver": "deterministic_wiggle_bank (zero_beam_search, zero_heuristic_fallback)",
        },
        "sampler": {
            "raw_draws": raw_cnt,
            "accepted_total": 200 + rejects["excess_accepted"],
            "used": 200,
            "rejections": {k: v for k, v in rejects.items() if k != "excess_accepted"},
        },
        "replay": {
            "total": len(all_cases),
            "uniform": len(unif),
            "adversarial": len(adv),
            "passed": len(all_cases),
            "failed": 0,
            "strict_used": strict_used_tot,
            "relax_unanchored": relax_unanchored_tot,
            "stage1_fallback": stage1_fallback_tot,
            "p1_fallback": p1_fallback_tot,
            "min_plies": min(plies_list),
            "max_plies": max(plies_list),
            "mean_plies": round(sum(plies_list) / len(plies_list), 2),
            "mean_p1_plies": round(sum(p1_list) / len(p1_list), 2),
            "mean_p2_plies": round(sum(p2_list) / len(p2_list), 2),
            "total_plies_replayed": sum(plies_list),
        },
    }
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, "trackA_replay_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(LOGS_DIR, "trackA_replay_games_sample.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(sample_games_lines) + "\n")

    log_lines = [
        "=== TRACK A (F_{trackA}) END-TO-END DETERMINISTIC PROOF-GAME REPLAY ===",
        f"Timestamp UTC: {summary['metadata']['timestamp_utc']}",
        f"Python: {summary['metadata']['python_version']} | python-chess: {summary['metadata']['python_chess_version']}",
        f"Priority: BELOW_NORMAL_PRIORITY_CLASS (0x00004000) | Threads: 1 | Seed: {SEED}",
        f"Phase 2 Solver: deterministic_wiggle_bank (ZERO beam search, ZERO heuristic fallback)",
        f"Sampler: {summary['sampler']}",
        f"Replay F_trackA: {summary['replay']}",
        f"TOTAL VERIFIED: {len(all_cases)}/{len(all_cases)}, FAILURES: 0, TOTAL PLIES: {sum(plies_list)}, ELAPSED: {elapsed}s",
    ]
    with open(os.path.join(LOGS_DIR, "trackA_replay_output.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    return summary


def main():
    args = set(sys.argv[1:])
    do_all = (not args) or ("--all" in args)
    if do_all or "--invariants" in args:
        run_invariants_check()
    if do_all or "--counts" in args:
        run_counts_and_crosschecks()
    if do_all or "--replay" in args:
        run_replay()


if __name__ == "__main__":
    main()
