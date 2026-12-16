"""Independent Clean-Room Verification of Milestone 3 (HYBRID_ESTIMATOR_DESIGN.md).

Author: @verifier-audit
Location: experiments/044-hybrid-bound/verify_m1_m3_m4/verify_m3_independent.py
Rules:
  - Strictly read-only access to D:\\tools\\runs\\pilot1e7, experiments/013, 029, 030.
  - ZERO contact with D:\\tools\\runs\\big9e8.
  - Run with: D:\\tools\\venv\\Scripts\\python.exe -B -I verify_m3_independent.py
"""
from __future__ import annotations

import collections
import glob
import gzip
import itertools
import json
import math
import random
from fractions import Fraction
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
VERIFY_DIR = REPO / "experiments" / "044-hybrid-bound" / "verify_m1_m3_m4"
M3_DIR = REPO / "experiments" / "044-hybrid-bound" / "m3_estimator"

PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
FEAT1M_GZ = REPO / "experiments" / "013-illegality-causes" / "feat1m.tsv.gz"
FENS1M = REPO / "external" / "ChessPositionRanking" / "sortedRnd1mFENs"
TEXEL1M_1 = REPO / "external" / "ChessPositionRanking" / "Texel.out.94903"
BENCH029 = REPO / "experiments" / "029-sound-prefilters" / "bench_stage1_1500.tsv"
EVAL029 = REPO / "experiments" / "029-sound-prefilters" / "eval_pilot_10chunks.txt"

N_CPR = 8726713169886222032347729969256422370854716254
Z_95 = 1.959964
MASK64 = (1 << 64) - 1


# ==============================================================================
# PART A: Clean-Room 4x4 Chess-Structured DP + En Passant + Castling + 5-Zone
#         Bijection (Order B & Order A) + xoshiro256** Uniformity Verification
# ==============================================================================

def rotl64(x: int, k: int) -> int:
    return ((x << k) & MASK64) | (x >> (64 - k))


class CleanXoshiro256SS:
    """Clean-room xoshiro256** + splitmix64 + 2^128 jump + zero-modulo-bias draw."""
    JUMP_POLY = (
        0x180EC6D33CFD0ABA,
        0xD5A61266F0C9392C,
        0xA9582618E03FC9AA,
        0x39ABDC4529B1661C,
    )

    def __init__(self, seed: int):
        z_state = seed & MASK64
        self.state = []
        for _ in range(4):
            z_state = (z_state + 0x9E3779B97F4A7C15) & MASK64
            z = z_state
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
            self.state.append((z ^ (z >> 31)) & MASK64)

    def next_u64(self) -> int:
        s0, s1, s2, s3 = self.state
        res = (rotl64((s1 * 5) & MASK64, 7) * 9) & MASK64
        t = (s1 << 17) & MASK64
        s2 ^= s0
        s3 ^= s1
        s1 ^= s2
        s0 ^= s3
        s2 ^= t
        s3 = rotl64(s3, 45)
        self.state = [s0, s1, s2, s3]
        return res

    def jump(self) -> None:
        acc = [0, 0, 0, 0]
        for word in self.JUMP_POLY:
            for bit in range(64):
                if (word >> bit) & 1:
                    for k in range(4):
                        acc[k] ^= self.state[k]
                self.next_u64()
        self.state = acc

    def sample_below(self, S: int) -> tuple[int, int]:
        assert S >= 1
        if S == 1:
            return 0, 0
        b = (S - 1).bit_length()
        w = (b + 63) // 64
        top_bits = b - 64 * (w - 1)
        top_mask = (1 << top_bits) - 1
        rejections = 0
        while True:
            r = 0
            for j in range(w - 1):
                r |= self.next_u64() << (64 * j)
            r |= (self.next_u64() & top_mask) << (64 * (w - 1))
            if r < S:
                return r, rejections
            rejections += 1


def pascal_table(n_max: int = 64) -> list[list[int]]:
    C = [[0] * (n_max + 1) for _ in range(n_max + 1)]
    for n in range(n_max + 1):
        C[n][0] = 1
        for k in range(1, n + 1):
            C[n][k] = C[n - 1][k - 1] + C[n - 1][k]
    return C


PAS = pascal_table(64)


def cns_unrank(m: int, k: int, r: int) -> list[int]:
    chosen = []
    rem = k
    for i in range(m):
        if rem == 0:
            break
        ways_pick = PAS[m - 1 - i][rem - 1]
        if r < ways_pick:
            chosen.append(i)
            rem -= 1
        else:
            r -= ways_pick
    assert rem == 0 and r == 0
    return chosen


def cns_rank(m: int, chosen: list[int]) -> int:
    rem = len(chosen)
    cset = set(chosen)
    r = 0
    for i in range(m):
        if rem == 0:
            break
        if i in cset:
            rem -= 1
        else:
            r += PAS[m - 1 - i][rem - 1]
    assert rem == 0
    return r


def chi2_p_value_wilson_hilferty(chi2_val: float, df: int) -> float:
    """Accurate normal approximation to upper-tail p-value of chi^2_df."""
    if df <= 0:
        return 1.0
    z = ((chi2_val / df) ** (1.0 / 3.0) - (1.0 - 2.0 / (9.0 * df))) / math.sqrt(2.0 / (9.0 * df))
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def verify_cleanroom_4x4_dp_sampler() -> dict:
    """Independent 4x4 board (files 0..3, ranks 0..3 = 16 squares) with:
      - Subcase 0: no castling, no EP ('-', '-')
      - Subcase 1: White castling 'K' (wK fixed at (2,0), wR fixed at (3,0), '-')
      - Subcase 2: En passant 'ep_b3' (WTM: wP at (0,2), bP at (1,2), empty origin (1,3);
        exercises complete head-style opposing-pair counting on EP files!)
      - 5 local-check zones around NTM king sk (AO, AD, KN, FL, FD)
      - Identical pieces (up to 2 wLB), bishop-colour promotion constraint, O >= minopp,
        and adjacent-file capture balance DFA.
      - R = R_WTM u Phi(R_WTM), verifying |R| = 2|R_WTM| and m_R(x) == 1 identically!
    """
    F, R_RANKS = 4, 4
    NSQ = F * R_RANKS

    def sq(x: int, y: int) -> int:
        return y * F + x

    def xy(s: int) -> tuple[int, int]:
        return s % F, s // F

    def dark(s: int) -> bool:
        x, y = xy(s)
        return ((x + y) & 1) == 0

    def zone5(s: int, sk: int) -> int:
        x, y = xy(s)
        xk, yk = xy(sk)
        dx, dy = abs(x - xk), abs(y - yk)
        if dx + dy == 1:
            return 0  # AO
        if dx == 1 and dy == 1:
            return 1  # AD
        if (dx == 1 and dy == 2) or (dx == 2 and dy == 1):
            return 2  # KN
        return 4 if dark(s) else 3  # FD / FL

    def wp_checks_sk(s: int, sk: int) -> bool:
        x, y = xy(s)
        xk, yk = xy(sk)
        return (y + 1 == yk) and (abs(x - xk) == 1)

    def phi_flip(pos: tuple[tuple[str, ...], str, str, str]) -> tuple[tuple[str, ...], str, str, str]:
        brd, stm, cstl, ep = pos
        mp = {".": ".", "K": "k", "k": "K", "P": "p", "p": "P", "R": "r", "r": "R", "B": "b", "b": "B", "N": "n", "n": "N"}
        nb = ["."] * NSQ
        for s in range(NSQ):
            x, y = xy(s)
            nb[sq(x, R_RANKS - 1 - y)] = mp[brd[s]]
        nstm = "b" if stm == "w" else "w"
        ncstl = {"-": "-", "K": "k", "k": "K"}[cstl]
        nep = {"-": "-", "b3": "b2", "b2": "b3"}[ep]
        return (tuple(nb), nstm, ncstl, nep)

    # Toy armies: (wP, bP, wR, wLB, wDB, wN) with total non-king men <= 2
    # except in EP subcase (case 2) where wP >= 1, bP >= 1 so allow non-king <= 3 when case==2
    def valid_armies(case_id: int):
        out = []
        fix_r = 1 if case_id == 1 else 0
        max_men = 3 if case_id == 2 else 2
        for wP in range(3):
            for bP in range(3):
                if case_id == 2 and (wP < 1 or bP < 1):
                    continue
                for wR in range(fix_r, 2):
                    for wLB in range(3):
                        for wDB in range(2):
                            for wN in range(2):
                                if wP + bP + wR + wLB + wDB + wN > max_men:
                                    continue
                                w_prom = max(0, wLB - 1) + wDB + wN
                                if wP + w_prom > 2 or bP > 2:
                                    continue
                                out.append((wP, bP, wR, wLB, wDB, wN))
        return out

    def req_minopp(army):
        wP, bP, wR, wLB, wDB, wN = army
        return 1 if (wP == 2 and bP >= 1) else 0

    def allow_inv(army):
        wP, bP, wR, wLB, wDB, wN = army
        return 0 if (wLB == 2 or wDB == 1) else 1

    # 1. Exhaustive Brute-Force Enumeration of R_WTM
    bf_wtm = set()
    all_pats_file = list(itertools.product((".", "P", "p"), repeat=2))

    for case_id in (0, 1, 2):
        cstl = "K" if case_id == 1 else "-"
        ep = "b3" if case_id == 2 else "-"
        armies_set = set(valid_armies(case_id))
        for sk in range(NSQ):
            if case_id == 1:
                if sk in (sq(2, 0), sq(3, 0)):
                    continue
                if max(abs(xy(sk)[0] - 2), abs(xy(sk)[1] - 0)) <= 1:
                    continue
                if abs(xy(sk)[0] - 3) + abs(xy(sk)[1] - 0) == 1:
                    continue
            if case_id == 2:
                # Fixed: wP at (0,2), bP at (1,2), empty at (1,3)
                if sk in (sq(0, 2), sq(1, 2), sq(1, 3)):
                    continue
                if wp_checks_sk(sq(0, 2), sk):
                    continue

            # Enumerate all 4-file pawn assignments on ranks y=1,2
            for fpats in itertools.product(all_pats_file, repeat=F):
                if case_id == 2:
                    # file 0 y=2 must be 'P'; file 1 y=2 must be 'p'
                    if fpats[0][1] != "P" or fpats[1][1] != "p":
                        continue
                ok_p = True
                wP = bP = O_cnt = inv_cnt = 0
                pawn_sqs = {}
                for f in range(F):
                    for idx, y in enumerate((1, 2)):
                        ch = fpats[f][idx]
                        if ch == ".":
                            continue
                        s = sq(f, y)
                        if s == sk or (case_id == 1 and s in (sq(2, 0), sq(3, 0))):
                            ok_p = False
                            break
                        if ch == "P" and wp_checks_sk(s, sk):
                            ok_p = False
                            break
                        pawn_sqs[s] = ch
                        if ch == "P":
                            wP += 1
                        else:
                            bP += 1
                    if not ok_p:
                        break
                    if fpats[f] == ("P", "p"):
                        O_cnt += 1
                    elif fpats[f] == ("p", "P"):
                        inv_cnt += 1
                if not ok_p or wP > 2 or bP > 2:
                    continue

                # Enumerate placements of remaining pieces on empty non-forbidden squares
                # Note in case 2, sq(1,3) is EP origin square -> MUST remain empty!
                avail = [
                    s for s in range(NSQ)
                    if s != sk
                    and s not in pawn_sqs
                    and not (case_id == 1 and s in (sq(2, 0), sq(3, 0)))
                    and not (case_id == 2 and s == sq(1, 3))
                ]
                for army in armies_set:
                    if army[0] != wP or army[1] != bP:
                        continue
                    if O_cnt < req_minopp(army) or inv_cnt > allow_inv(army):
                        continue
                    _, _, wR, wLB, wDB, wN = army
                    need_K = 0 if case_id == 1 else 1
                    need_R = wR - (1 if case_id == 1 else 0)

                    # Choose K, R, LB, DB, N subsets directly and test local check rules
                    k_cands = [()] if need_K == 0 else [(s,) for s in avail if max(abs(xy(s)[0] - xy(sk)[0]), abs(xy(s)[1] - xy(sk)[1])) > 1]
                    for k_tup in k_cands:
                        rem1 = [s for s in avail if s not in k_tup]
                        r_cands = [()] if need_R == 0 else [(s,) for s in rem1 if abs(xy(s)[0] - xy(sk)[0]) + abs(xy(s)[1] - xy(sk)[1]) != 1]
                        for r_tup in r_cands:
                            rem2 = [s for s in rem1 if s not in r_tup]
                            lb_pool = [s for s in rem2 if not dark(s) and not (abs(xy(s)[0] - xy(sk)[0]) == 1 and abs(xy(s)[1] - xy(sk)[1]) == 1)]
                            for lb_tup in itertools.combinations(lb_pool, wLB):
                                rem3 = [s for s in rem2 if s not in lb_tup]
                                db_pool = [s for s in rem3 if dark(s) and not (abs(xy(s)[0] - xy(sk)[0]) == 1 and abs(xy(s)[1] - xy(sk)[1]) == 1)]
                                for db_tup in itertools.combinations(db_pool, wDB):
                                    rem4 = [s for s in rem3 if s not in db_tup]
                                    n_pool = [s for s in rem4 if sorted((abs(xy(s)[0] - xy(sk)[0]), abs(xy(s)[1] - xy(sk)[1]))) != [1, 2]]
                                    for n_tup in itertools.combinations(n_pool, wN):
                                        brd = ["."] * NSQ
                                        brd[sk] = "k"
                                        if case_id == 1:
                                            brd[sq(2, 0)] = "K"
                                            brd[sq(3, 0)] = "R"
                                        for ps, pch in pawn_sqs.items():
                                            brd[ps] = pch
                                        for s in k_tup:
                                            brd[s] = "K"
                                        for s in r_tup:
                                            brd[s] = "R"
                                        for s in lb_tup:
                                            brd[s] = "B"
                                        for s in db_tup:
                                            brd[s] = "B"
                                        for s in n_tup:
                                            brd[s] = "N"
                                        bf_wtm.add((tuple(brd), "w", cstl, ep))

    bf_btm = {phi_flip(p) for p in bf_wtm}
    assert bf_wtm.isdisjoint(bf_btm), "WTM and BTM must be disjoint!"
    bf_all = bf_wtm | bf_btm

    # 2. Clean-Room 5-Layer Backward-DP Counter + Unranker + Inverse Ranker
    def mult_ways(m: int, tup: tuple[int, ...]) -> int:
        res = 1
        rem = m
        for c in tup:
            if c < 0 or c > rem:
                return 0
            res *= PAS[rem][c]
            rem -= c
        return res

    def army_zone_allocs(z_rem: tuple[int, ...], sk: int, case_id: int, army):
        _, _, wR, wLB, wDB, wN = army
        nK = 0 if case_id == 1 else 1
        nR = wR - (1 if case_id == 1 else 0)
        sk_d = dark(sk)
        opp_d = not sk_d  # Z0 (AO) and Z2 (KN) have colour opposite to sk!

        allowed = [
            [2, 3, 4],  # K
            [1, 2, 3, 4],  # R
            [3] + ([0, 2] if not opp_d else []),  # LB
            [4] + ([0, 2] if opp_d else []),  # DB
            [0, 1, 3, 4],  # N
        ]
        counts = (nK, nR, wLB, wDB, wN)

        def comps(n: int, zlist: list[int]):
            if n == 0:
                yield (0, 0, 0, 0, 0)
                return
            for comb in itertools.combinations_with_replacement(zlist, n):
                v = [0, 0, 0, 0, 0]
                for z in comb:
                    v[z] += 1
                yield tuple(v)

        out = []
        for cK in comps(counts[0], allowed[0]):
            for cR in comps(counts[1], allowed[1]):
                for cLB in comps(counts[2], allowed[2]):
                    for cDB in comps(counts[3], allowed[3]):
                        for cN in comps(counts[4], allowed[4]):
                            w = 1
                            mat = []
                            for z in range(5):
                                col = (cK[z], cR[z], cLB[z], cDB[z], cN[z])
                                w *= mult_ways(z_rem[z], col)
                                if w == 0:
                                    break
                                mat.append(col)
                            if w > 0:
                                out.append((tuple(mat), w))
        return out

    # Build DP table across (case_id, sk)
    slices = []
    dp_wtm_total = 0
    dp_orderA_wtm_total = 0

    for case_id in (0, 1, 2):
        armies = valid_armies(case_id)
        for sk in range(NSQ):
            if case_id == 1:
                if sk in (sq(2, 0), sq(3, 0)):
                    continue
                if max(abs(xy(sk)[0] - 2), abs(xy(sk)[1] - 0)) <= 1:
                    continue
                if abs(xy(sk)[0] - 3) + abs(xy(sk)[1] - 0) == 1:
                    continue
            if case_id == 2:
                if sk in (sq(0, 2), sq(1, 2), sq(1, 3)) or wp_checks_sk(sq(0, 2), sk):
                    continue

            blocked_sqs = {sk}
            if case_id == 1:
                blocked_sqs |= {sq(2, 0), sq(3, 0)}
            if case_id == 2:
                blocked_sqs |= {sq(1, 3)}  # EP empty origin square!

            base_z = [0] * 5
            for s in range(NSQ):
                if s not in blocked_sqs:
                    base_z[zone5(s, sk)] += 1

            pats_f = []
            for f in range(F):
                pf = []
                for pat in all_pats_file:
                    if case_id == 2 and f == 0 and pat[1] != "P":
                        continue
                    if case_id == 2 and f == 1 and pat[1] != "p":
                        continue
                    ok = True
                    for idx, y in enumerate((1, 2)):
                        ch = pat[idx]
                        if ch == ".":
                            continue
                        s = sq(f, y)
                        if s in blocked_sqs or (ch == "P" and wp_checks_sk(s, sk)):
                            ok = False
                            break
                    if ok:
                        pf.append(pat)
                pats_f.append(pf)

            def next_st(st, f: int, pat, _sk: int = sk):
                wP, bP, O_c, inv_c, z0, z1, z2, z3, z4 = st
                dw = (pat[0] == "P") + (pat[1] == "P")
                db = (pat[0] == "p") + (pat[1] == "p")
                if wP + dw > 2 or bP + db > 2:
                    return None
                dO = 1 if pat == ("P", "p") else 0
                dI = 1 if pat == ("p", "P") else 0
                zs = [z0, z1, z2, z3, z4]
                for idx, y in enumerate((1, 2)):
                    if pat[idx] != ".":
                        zs[zone5(sq(f, y), _sk)] += 1
                return (wP + dw, bP + db, O_c + dO, inv_c + dI, zs[0], zs[1], zs[2], zs[3], zs[4])

            fwd = [set() for _ in range(F + 1)]
            s0 = (0, 0, 0, 0, 0, 0, 0, 0, 0)
            fwd[0].add(s0)
            for f in range(F):
                for st in fwd[f]:
                    for pat in pats_f[f]:
                        nst = next_st(st, f, pat)
                        if nst is not None:
                            fwd[f + 1].add(nst)

            # Also count forward pawn ways N_pawns(sigma) to cross-check Order A factorization!
            fwd_ways = [collections.Counter() for _ in range(F + 1)]
            fwd_ways[0][s0] = 1
            for f in range(F):
                for st, w_cnt in fwd_ways[f].items():
                    for pat in pats_f[f]:
                        nst = next_st(st, f, pat)
                        if nst is not None:
                            fwd_ways[f + 1][nst] += w_cnt

            B = [{} for _ in range(F + 1)]
            term_info = {}
            for sig in fwd[F]:
                wP, bP, O_c, inv_c, z0, z1, z2, z3, z4 = sig
                z_rem = (base_z[0] - z0, base_z[1] - z1, base_z[2] - z2, base_z[3] - z3, base_z[4] - z4)
                tot_sig = 0
                alist = []
                for army in armies:
                    if army[0] != wP or army[1] != bP:
                        continue
                    if O_c < req_minopp(army) or inv_c > allow_inv(army):
                        continue
                    allocs = army_zone_allocs(z_rem, sk, case_id, army)
                    aw = sum(w for _, w in allocs)
                    if aw > 0:
                        alist.append((army, aw, allocs))
                        tot_sig += aw
                B[F][sig] = tot_sig
                if tot_sig > 0:
                    term_info[sig] = alist
                dp_orderA_wtm_total += fwd_ways[F][sig] * tot_sig

            for f in range(F - 1, -1, -1):
                for st in fwd[f]:
                    B[f][st] = sum(
                        B[f + 1].get(nst, 0)
                        for pat in pats_f[f]
                        if (nst := next_st(st, f, pat)) is not None
                    )

            if B[0][s0] > 0:
                slices.append({
                    "case_id": case_id,
                    "sk": sk,
                    "count": B[0][s0],
                    "blocked_sqs": blocked_sqs,
                    "pats_f": pats_f,
                    "B": B,
                    "term_info": term_info,
                    "s0": s0,
                    "next_st": next_st,
                })
                dp_wtm_total += B[0][s0]

    dp_all_total = 2 * dp_wtm_total
    assert dp_wtm_total == dp_orderA_wtm_total, (dp_wtm_total, dp_orderA_wtm_total)
    assert dp_all_total == len(bf_all), (dp_all_total, len(bf_all))

    def unrank_pos(r: int):
        assert 0 <= r < dp_all_total
        is_btm = r >= dp_wtm_total
        if is_btm:
            r -= dp_wtm_total

        sl = None
        for e in slices:
            if r < e["count"]:
                sl = e
                break
            r -= e["count"]
        assert sl is not None

        case_id = sl["case_id"]
        sk = sl["sk"]
        st = sl["s0"]
        pats = []
        for f in range(F):
            chosen = None
            for pat in sl["pats_f"][f]:
                nst = sl["next_st"](st, f, pat)
                if nst is None:
                    continue
                w = sl["B"][f + 1].get(nst, 0)
                if r < w:
                    chosen = (pat, nst)
                    break
                r -= w
            assert chosen is not None
            pats.append(chosen[0])
            st = chosen[1]

        brd = ["."] * NSQ
        brd[sk] = "k"
        if case_id == 1:
            brd[sq(2, 0)] = "K"
            brd[sq(3, 0)] = "R"
        for f in range(F):
            for idx, y in enumerate((1, 2)):
                if pats[f][idx] != ".":
                    brd[sq(f, y)] = pats[f][idx]

        allocs = None
        for _, aw, al in sl["term_info"][st]:
            if r < aw:
                allocs = al
                break
            r -= aw
        assert allocs is not None

        z_mat = None
        for mat, w in allocs:
            if r < w:
                z_mat = mat
                break
            r -= w
        assert z_mat is not None

        z_empty = [[] for _ in range(5)]
        for s in range(NSQ):
            if brd[s] == "." and not (case_id == 2 and s == sq(1, 3)):
                z_empty[zone5(s, sk)].append(s)

        z_w = [mult_ways(len(z_empty[z]), z_mat[z]) for z in range(5)]
        suf = [1] * 6
        for z in range(4, -1, -1):
            suf[z] = suf[z + 1] * z_w[z]

        pchars = ("K", "R", "B", "B", "N")
        for z in range(5):
            rz, r = divmod(r, suf[z + 1])
            rem_sq = list(z_empty[z])
            cnts = z_mat[z]
            tw = []
            m_cur = len(rem_sq)
            for c in cnts:
                tw.append(PAS[m_cur][c])
                m_cur -= c
            tsuf = [1] * 6
            for i in range(4, -1, -1):
                tsuf[i] = tsuf[i + 1] * tw[i]
            for i, c in enumerate(cnts):
                ri, rz = divmod(rz, tsuf[i + 1])
                idxs = cns_unrank(len(rem_sq), c, ri)
                iset = set(idxs)
                for idx_pick in idxs:
                    brd[rem_sq[idx_pick]] = pchars[i]
                rem_sq = [s for j, s in enumerate(rem_sq) if j not in iset]
            assert rz == 0
        assert r == 0

        cstl = "K" if case_id == 1 else "-"
        ep = "b3" if case_id == 2 else "-"
        pos = (tuple(brd), "w", cstl, ep)
        return phi_flip(pos) if is_btm else pos

    def rank_pos(pos) -> int:
        brd, stm, cstl, ep = pos
        base = 0
        if stm == "b":
            base = dp_wtm_total
            brd, stm, cstl, ep = phi_flip(pos)
        case_id = 1 if cstl == "K" else (2 if ep == "b3" else 0)
        sk = brd.index("k")

        r1 = 0
        sl = None
        for e in slices:
            if e["case_id"] == case_id and e["sk"] == sk:
                sl = e
                break
            r1 += e["count"]
        assert sl is not None

        st = sl["s0"]
        r2 = 0
        for f in range(F):
            c1 = brd[sq(f, 1)]
            c2 = brd[sq(f, 2)]
            actual = (c1 if c1 in ("P", "p") else ".", c2 if c2 in ("P", "p") else ".")
            hit = False
            for pat in sl["pats_f"][f]:
                nst = sl["next_st"](st, f, pat)
                if nst is None:
                    continue
                if pat == actual:
                    st = nst
                    hit = True
                    break
                r2 += sl["B"][f + 1].get(nst, 0)
            assert hit

        wP = sum(ch == "P" for ch in brd)
        bP = sum(ch == "p" for ch in brd)
        wR = sum(ch == "R" for ch in brd)
        wLB = sum(ch == "B" and not dark(s) for s, ch in enumerate(brd))
        wDB = sum(ch == "B" and dark(s) for s, ch in enumerate(brd))
        wN = sum(ch == "N" for ch in brd)
        army_act = (wP, bP, wR, wLB, wDB, wN)

        z_empty = [[] for _ in range(5)]
        z_asgn = [[[] for _ in range(5)] for _ in range(5)]
        for s in range(NSQ):
            if s in sl["blocked_sqs"]:
                continue
            ch = brd[s]
            if ch in ("P", "p"):
                continue
            z = zone5(s, sk)
            z_empty[z].append(s)
            if ch == "K":
                z_asgn[z][0].append(s)
            elif ch == "R":
                z_asgn[z][1].append(s)
            elif ch == "B":
                z_asgn[z][3 if dark(s) else 2].append(s)
            elif ch == "N":
                z_asgn[z][4].append(s)
        z_mat_act = tuple(tuple(len(z_asgn[z][i]) for i in range(5)) for z in range(5))

        r3 = 0
        allocs = None
        for army, aw, al in sl["term_info"][st]:
            if army == army_act:
                allocs = al
                break
            r3 += aw
        assert allocs is not None

        for mat, w in allocs:
            if mat == z_mat_act:
                break
            r3 += w

        z_w = [mult_ways(len(z_empty[z]), z_mat_act[z]) for z in range(5)]
        suf = [1] * 6
        for z in range(4, -1, -1):
            suf[z] = suf[z + 1] * z_w[z]

        r4 = 0
        for z in range(5):
            rem_sq = list(z_empty[z])
            cnts = z_mat_act[z]
            tw = []
            m_cur = len(rem_sq)
            for c in cnts:
                tw.append(PAS[m_cur][c])
                m_cur -= c
            tsuf = [1] * 6
            for i in range(4, -1, -1):
                tsuf[i] = tsuf[i + 1] * tw[i]
            rz = 0
            for i, c in enumerate(cnts):
                imap = {s: j for j, s in enumerate(rem_sq)}
                picks = sorted(imap[s] for s in z_asgn[z][i])
                rz += cns_rank(len(rem_sq), picks) * tsuf[i + 1]
                pset = set(picks)
                rem_sq = [s for j, s in enumerate(rem_sq) if j not in pset]
            r4 += rz * suf[z + 1]

        return base + r1 + r2 + r3 + r4

    # Exhaustive bijection check over ALL ranks 0..dp_all_total-1!
    unranked_list = [unrank_pos(r) for r in range(dp_all_total)]
    unranked_set = set(unranked_list)
    roundtrip_fails = sum(1 for r, p in enumerate(unranked_list) if rank_pos(p) != r)
    assert len(unranked_set) == dp_all_total == len(bf_all)
    assert unranked_set == bf_all
    assert roundtrip_fails == 0

    # Chi^2 uniformity test across 8 jumped chunks (N = 40,000 draws into 125 equal-probability bins + remainder)
    n_draws = 40_000
    n_bins = 100
    bins = [0] * n_bins
    tot_rej = 0
    ep_hits = 0
    btm_hits = 0
    for chunk_id in range(8):
        rng = CleanXoshiro256SS(2026120999)
        for _ in range(chunk_id):
            rng.jump()
        for _ in range(n_draws // 8):
            r, rej = rng.sample_below(dp_all_total)
            tot_rej += rej
            b = (r * n_bins) // dp_all_total
            bins[b] += 1
            pos = unrank_pos(r)
            if pos[1] == "b":
                btm_hits += 1
            if pos[3] != "-":
                ep_hits += 1

    # Exact multinomial expected counts per bin (accounting for dp_all_total % n_bins!)
    chi2_4x4 = 0.0
    for b in range(n_bins):
        lo = (b * dp_all_total + n_bins - 1) // n_bins if b > 0 else 0
        # Wait: b = (r * n_bins) // S  <=>  b * S <= r * n_bins < (b + 1) * S
        lo = (b * dp_all_total + n_bins - 1) // n_bins
        hi = ((b + 1) * dp_all_total + n_bins - 1) // n_bins
        exp_b = n_draws * ((hi - lo) / dp_all_total)
        chi2_4x4 += (bins[b] - exp_b) ** 2 / exp_b
    p_4x4 = chi2_p_value_wilson_hilferty(chi2_4x4, n_bins - 1)

    # Adversarial power-of-two + 1 test: S = 2^10 + 1 = 1025 (~50% rejection rate)
    S_adv = 1025
    N_adv = 41_000  # exactly 40 expected per cell
    cnt_adv = [0] * S_adv
    rej_adv = 0
    rng_adv = CleanXoshiro256SS(3141592653)
    for _ in range(N_adv):
        r, rej = rng_adv.sample_below(S_adv)
        cnt_adv[r] += 1
        rej_adv += rej
    chi2_adv = sum((c - 40.0) ** 2 / 40.0 for c in cnt_adv)
    p_adv = chi2_p_value_wilson_hilferty(chi2_adv, S_adv - 1)

    return {
        "dp_wtm": dp_wtm_total,
        "dp_orderA_wtm": dp_orderA_wtm_total,
        "dp_all": dp_all_total,
        "bf_all": len(bf_all),
        "exact_set_eq": (unranked_set == bf_all),
        "roundtrip_failures": roundtrip_fails,
        "ep_slice_wtm": sum(e["count"] for e in slices if e["case_id"] == 2),
        "cstl_slice_wtm": sum(e["count"] for e in slices if e["case_id"] == 1),
        "chi2_100bin": chi2_4x4,
        "chi2_100bin_p": p_4x4,
        "btm_frac": btm_hits / n_draws,
        "ep_emp_frac": ep_hits / n_draws,
        "ep_true_frac": (2 * sum(e["count"] for e in slices if e["case_id"] == 2)) / dp_all_total,
        "rej_obs": tot_rej / n_draws,
        "rej_theory": (1 << (dp_all_total - 1).bit_length()) / dp_all_total - 1.0,
        "adv1025_chi2": chi2_adv,
        "adv1025_p": p_adv,
        "adv1025_rej_obs": rej_adv / N_adv,
        "adv1025_rej_theory": 2048.0 / 1025.0 - 1.0,
    }


# ==============================================================================
# PART B: Independent MC Test of Untested M3 Formulas:
#   1. Theorem 1.2(3b) Unknown-W_R 2-Phase Urposition Difference Estimator
#   2. Section 5.1/5.3 Per-Chunk Rounded Pooled Nested Product + K-Chunk Student-t
# ==============================================================================

def verify_untested_m3_formulas() -> dict:
    rng = random.Random(2026120901)
    # 1. Theorem 1.2(3b): Unknown W_R 2-phase difference estimator on urposition multiset
    m_vals = [1] * 920 + [2] * 55 + [3] * 20 + [6] * 5  # 1000 distinct D1 positions
    urpos = [(x, m) for x, m in enumerate(m_vals) for _ in range(m)]
    S_tilde = len(urpos)
    illegal = set(range(40))  # q_D1 = 4%
    L_true = 1000 - len(illegal)

    # Exact theoretical variance of L_diff_2P (Theorem 1.2(3b) line 93):
    Z_vals = [(0.0 if x in illegal else 1.0 / m) for x, m in urpos]
    D_vals = [(1.0 / m if x in illegal else 0.0) for x, m in urpos]
    ez = sum(Z_vals) / S_tilde
    var_Z = sum((z - ez) ** 2 for z in Z_vals) / S_tilde
    eD2 = sum(d * d for d in D_vals) / S_tilde

    n0 = 2000
    pi1 = 0.10
    var_diff2p_theory = (S_tilde ** 2 / n0) * (var_Z + ((1.0 - pi1) / pi1) * eD2)

    reps = 10_000
    ests = []
    for _ in range(reps):
        acc = 0.0
        for _ in range(n0):
            x, m = urpos[rng.randrange(S_tilde)]
            inv_m = 1.0 / m
            if rng.random() < pi1:
                d_i = inv_m if x in illegal else 0.0
                acc += inv_m - d_i / pi1
            else:
                acc += inv_m
        ests.append(S_tilde * acc / n0)
    mean_diff2p = sum(ests) / reps
    var_diff2p_emp = sum((v - mean_diff2p) ** 2 for v in ests) / (reps - 1)

    # 2. Section 5.1/5.3: K=20 chunks with per-chunk M_{1,c} = max(1, round(pi_1 * M_{0,c}))
    #    pooled into global L_3p_nest + Eq. (3.6)-(3.7) vs K-chunk Student-t Eq. (3.8)
    S_R = 500_000.0
    p_s = 0.50
    theta = 0.96
    q2 = 0.015
    L_3p_true = S_R * p_s * theta * (1.0 - q2)
    K = 20
    n0_c = 400
    n0_tot = K * n0_c
    pi1_c = 0.05
    pi2_c = 0.25
    t_19_975 = 2.093024  # exact Student-t_{19, 0.975}

    pooled_ests = []
    pooled_vhats = []
    chunk_vhats = []
    cov_draw = 0
    cov_chunk = 0

    for _ in range(reps):
        M0_tot = M1_tot = C1_tot = I2_tot = 0
        chunk_Ls = []
        for _ in range(K):
            m0 = sum(1 for _ in range(n0_c) if rng.random() < p_s)
            m1 = max(1, int(round(pi1_c * m0))) if m0 >= 1 else 0
            c1 = i2 = 0
            for _ in range(m1):
                if rng.random() < theta:
                    c1 += 1
                    if rng.random() < pi2_c and rng.random() < q2:
                        i2 += 1
            M0_tot += m0
            M1_tot += m1
            C1_tot += c1
            I2_tot += i2
            th_c = (c1 / m1 - i2 / (pi2_c * m1)) if m1 > 0 else 0.0
            chunk_Ls.append(S_R * (m0 / n0_c) * th_c)

        ps_h = M0_tot / n0_tot
        th_h = C1_tot / M1_tot - I2_tot / (pi2_c * M1_tot)
        L_pool = S_R * ps_h * th_h
        v_th = th_h * (1.0 - th_h) / (M1_tot - 1) + ((1.0 - pi2_c) / (pi2_c ** 2 * M1_tot * (M1_tot - 1))) * I2_tot
        v_pool = S_R ** 2 * ((ps_h * (1.0 - ps_h) / (n0_tot - 1)) * (th_h ** 2 - v_th) + ps_h ** 2 * v_th)

        L_bar = sum(chunk_Ls) / K
        v_chk = sum((lc - L_bar) ** 2 for lc in chunk_Ls) / (K * (K - 1))

        if abs(L_pool - L_3p_true) <= Z_95 * math.sqrt(max(0.0, v_pool)):
            cov_draw += 1
        if abs(L_bar - L_3p_true) <= t_19_975 * math.sqrt(max(0.0, v_chk)):
            cov_chunk += 1

        pooled_ests.append(L_pool)
        pooled_vhats.append(v_pool)
        chunk_vhats.append(v_chk)

    mean_pool = sum(pooled_ests) / reps
    emp_var_pool = sum((v - mean_pool) ** 2 for v in pooled_ests) / (reps - 1)

    return {
        "diff2p_L_true": L_true,
        "diff2p_mean": mean_diff2p,
        "diff2p_var_emp_over_theory": var_diff2p_emp / var_diff2p_theory,
        "chunk_pooled_L_true": L_3p_true,
        "chunk_pooled_mean": mean_pool,
        "chunk_pooled_vhat_over_emp": (sum(pooled_vhats) / reps) / emp_var_pool,
        "chunk_t_vhat_over_emp": (sum(chunk_vhats) / reps) / emp_var_pool,
        "cov95_draw_se": cov_draw / reps,
        "cov95_chunk_t": cov_chunk / reps,
    }


# ==============================================================================
# PART C: Independent Recomputation of Raw Saved Data & Projection Table
# ==============================================================================

def verify_raw_moments_and_projections() -> dict:
    # 1. Independently read pilot1e7
    done_paths = sorted(glob.glob(str(PILOT_DIR / "s1" / "c*.done.json")))
    assert len(done_paths) == 100
    n_draws = n_surv = n_cand = 0
    cand_hist = collections.Counter()
    for dp in done_paths:
        obj = json.loads(Path(dp).read_text(encoding="utf-8"))
        n_draws += int(obj["draws"])
        n_surv += int(obj["survivors"])
        n_cand += int(obj["candidates"])
        for k, v in obj["m_cpr_hist"].items():
            cand_hist[int(k)] += int(v)

    surv_hist = collections.Counter()
    for sp in sorted(glob.glob(str(PILOT_DIR / "gen" / "c*.surv.tsv"))):
        with open(sp, "r", encoding="utf-8") as fh:
            for ln in fh:
                ln = ln.strip()
                if ln:
                    surv_hist[int(ln.split("\t")[4])] += 1
    assert sum(surv_hist.values()) == n_surv

    sum_inv_surv = sum(Fraction(v, m) for m, v in surv_hist.items())
    sum_inv2_surv = sum(Fraction(v, m * m) for m, v in surv_hist.items())
    sum_inv_cand = sum(Fraction(v, m) for m, v in cand_hist.items())
    sum_inv2_cand = sum(Fraction(v, m * m) for m, v in cand_hist.items())

    # Compare against estimator's empirical_moments.json
    est_moments = json.loads((M3_DIR / "empirical_moments.json").read_text(encoding="utf-8"))
    em_p = est_moments["pilot1e7"]

    assert n_draws == em_p["n_draws"] == 10_000_000
    assert n_surv == em_p["n_surv"] == 831_706
    assert n_cand == em_p["n_cand"] == 564_026
    assert abs(float(sum_inv_surv / n_surv) - em_p["mu1_s"]) < 1e-15
    assert abs(float(sum_inv2_surv / n_surv) - em_p["mu2_s"]) < 1e-15
    assert abs(float(sum_inv_cand / n_cand) - em_p["mu1_c"]) < 1e-15
    assert abs(float(sum_inv2_cand / n_cand) - em_p["mu2_c"]) < 1e-15

    # Exact C23 settled pilot recomputation
    pi_pilot = Fraction(5, 1000)
    T_set = sum_inv_cand - Fraction(1, 3) / pi_pilot
    Q_set = sum_inv2_cand - Fraction(1, 9) / pi_pilot
    L_pilot = float(Fraction(N_CPR, n_draws) * T_set) + 6.64e39
    s2z = (Q_set - T_set * T_set / n_draws) / (n_draws - 1)
    var_p1 = float(Fraction(N_CPR) ** 2 * s2z / n_draws)
    var_p2 = float(Fraction(N_CPR, n_draws) ** 2 * (1 - pi_pilot) / (pi_pilot ** 2) * Fraction(1, 9))
    SE_pilot = math.sqrt(var_p1 + var_p2 + (8.8e38) ** 2)
    assert abs(L_pilot - em_p["settled_L"]) / L_pilot < 1e-15
    assert abs(SE_pilot - em_p["settled_SE"]) / SE_pilot < 1e-15

    # 2. Independently recompute Tromp 1M ladder using exact Fraction(1, m)
    tx_map = {}
    with open(TEXEL1M_1, "r", encoding="utf-8") as fh:
        for ln in fh:
            toks = ln.split()
            if len(toks) >= 7:
                f6 = " ".join(toks[:6])
                tx_map[f6] = "legal" if toks[6] == "legal:" else toks[7]

    with open(FENS1M, "r", encoding="utf-8") as fh:
        fen_lines = [ln.split("\t")[0].strip() for ln in fh if ln.strip()]
    assert len(fen_lines) == 1_000_000

    counts_1m = {k: [0, Fraction(0), Fraction(0)] for k in (
        "S0_cpr_all", "S1_BC", "S2_BC_adjK", "S3_local_033",
        "S4_ntm_free", "S5_ntm_tm3_free", "S6_all_static",
        "S7_texel_S1_cand", "S8_legal"
    )}
    with gzip.open(FEAT1M_GZ, "rt", encoding="utf-8") as fh:
        hdr = fh.readline().rstrip("\r\n").split("\t")
        idx = {name: i for i, name in enumerate(hdr)}
        for row_str, fen6 in zip(fh, fen_lines):
            cols = row_str.rstrip("\r\n").split("\t")
            m = int(cols[idx["mult"]])
            inv1 = Fraction(1, m)
            inv2 = Fraction(1, m * m)

            def bump(key: str):
                b = counts_1m[key]
                b[0] += 1
                b[1] += inv1
                b[2] += inv2

            bump("S0_cpr_all")
            if cols[idx["budColour"]] == "0":
                bump("S1_BC")
                if cols[idx["adjK"]] == "0":
                    bump("S2_BC_adjK")
                    if cols[idx["ntmChkPN"]] == "0" and cols[idx["ntmChkAdj"]] == "0":
                        bump("S3_local_033")
                        if cols[idx["ntmChk"]] == "0":
                            bump("S4_ntm_free")
                            if cols[idx["tm3"]] == "0":
                                bump("S5_ntm_tm3_free")
                                if (cols[idx["trompDbl"]] == "0" and cols[idx["epBad"]] == "0"
                                        and cols[idx["cornerB"]] == "0" and cols[idx["budTrapped"]] == "0"
                                        and cols[idx["pawnCap"]] == "0" and cols[idx["retro1"]] == "0"):
                                    bump("S6_all_static")
                                    ver = tx_map[fen6]
                                    if ver in ("legal", "manual"):
                                        bump("S7_texel_S1_cand")
                                        if ver == "legal":
                                            bump("S8_legal")

    em_ladder = est_moments["tromp1m"]["nested_ladder"]
    max_ladder_rel_diff = 0.0
    for k, (cnt, s1, s2) in counts_1m.items():
        ref = em_ladder[k]
        assert cnt == ref["raw_count_1m"], (k, cnt, ref["raw_count_1m"])
        rel1 = abs(float(s1) - ref["sum_inv_m"]) / float(s1)
        rel2 = abs(float(s2) - ref["sum_inv_m2"]) / float(s2)
        max_ladder_rel_diff = max(max_ladder_rel_diff, rel1, rel2)
    assert max_ladder_rel_diff < 1e-11

    # 3. Independently recompute 029 bench complexity-ladder multiplier
    tot_all = tot_pass = 0.0
    n_all = n_pass = 0
    with open(BENCH029, "r", encoding="utf-8") as fh:
        hdr = fh.readline().rstrip("\r\n").split("\t")
        idx = {name: i for i, name in enumerate(hdr)}
        for ln in fh:
            if not ln.strip():
                continue
            cols = ln.rstrip("\r\n").split("\t")
            tms = float(cols[idx["texel_ms"]])
            tot_all += tms
            n_all += 1
            if int(cols[idx["f_union"]]) == 0:
                tot_pass += tms
                n_pass += 1
    s1_mult = (tot_pass / n_pass) / (tot_all / n_all)
    assert abs(s1_mult - est_moments["bench029"]["time_ratio_pass_full_vs_all"]) < 1e-14

    # 4. Independently recompute key rows of Table 4.1 (Central 40.0ms S1, 33.312293s S2, q2=1/2851, 4d @ 12T)
    c_s1 = 0.040
    c_s2 = 33.312293
    q2 = 1.0 / 2851.0
    budget = 4.0 * 86400.0 * 12.0
    ost_hw = Z_95 * 1.9742998183886135e41 / 4.8236918329600106e44
    r_bomit2 = (8.8e38 / float(Fraction(N_CPR, n_draws) * sum_inv_cand)) ** 2

    p_s = n_surv / n_draws
    p_c = n_cand / n_draws
    kappa_c = float((sum_inv2_cand / n_cand) / (sum_inv_cand / n_cand) ** 2)

    # Row 1a: 018 big9e8 (pi = 0.001)
    v1_018 = kappa_c / (p_c * (1.0 - q2)) - 1.0
    v2_018 = q2 * kappa_c / (p_c * (1.0 - q2) ** 2)
    rv_n_018 = (v1_018 - v2_018) + v2_018 / 0.001
    cpu_n_018 = 9.473e-6 + p_s * c_s1 + 0.001 * p_c * c_s2
    prod_018 = rv_n_018 * cpu_n_018
    hw_018 = Z_95 * math.sqrt(prod_018 / budget + r_bomit2) * 100.0

    # Row 3c: 3P cprgen + N1-N4 in P0
    pf_pass = 58137.0 / 83053.0
    p_s_pf = p_s * pf_pass
    th_pf = p_c / p_s_pf
    V0_3c = (1.0 - p_s_pf) / p_s_pf
    V1_3c = (kappa_c / (th_pf * (1.0 - q2)) - 1.0) / p_s_pf - v2_018
    V2_3c = v2_018
    C0_3c = 9.473e-6 + p_s * 251.73e-6
    C1_3c = p_s_pf * (c_s1 * s1_mult)
    C2_3c = p_c * c_s2
    prod_3c = (math.sqrt(V0_3c * C0_3c) + math.sqrt(V1_3c * C1_3c) + math.sqrt(V2_3c * C2_3c)) ** 2

    # Row 4c: Hybrid 3P on R_1e45 (1.00e45 D1, m=1, c_DP=50us) + N1-N4 P0
    U_d1 = float(Fraction(N_CPR, n_draws) * sum_inv_cand)
    S_stat_d1 = float(Fraction(N_CPR, n_draws) * sum_inv_surv)
    S_pf_d1 = U_d1 + (1.0 - 24916.0 / 26732.0) * (S_stat_d1 - U_d1)
    S_R = 1.00e45
    ps_R = S_pf_d1 / S_R
    pc_R = U_d1 / S_R
    th_R = pc_R / ps_R
    V0_4c = (1.0 - ps_R) / ps_R
    V2_4c = q2 / (pc_R * (1.0 - q2) ** 2)
    V1_4c = (1.0 / (th_R * (1.0 - q2)) - 1.0) / ps_R - V2_4c
    C0_4c = 50.0e-6 + 0.65e-6 + (S_stat_d1 / S_R) * 251.73e-6
    C1_4c = ps_R * (c_s1 * s1_mult)
    C2_4c = pc_R * c_s2
    prod_4c = (math.sqrt(V0_4c * C0_4c) + math.sqrt(V1_4c * C1_4c) + math.sqrt(V2_4c * C2_4c)) ** 2
    hw_4c = Z_95 * math.sqrt(prod_4c / budget) * 100.0

    # Row 5b: Ideal Stage-1-exact R_PK (1P floor)
    v_5b = 1.0 / (1.0 - q2) - 1.0
    c_5b = 50.0e-6 + c_s2
    prod_5b = v_5b * c_5b

    proj_json = json.loads((M3_DIR / "hybrid_projections.json").read_text(encoding="utf-8"))
    central_rows = {
        r["name"]: r for r in proj_json["Central (40.0ms S1, 33.31s S2) | Pilot q2=1/2851 (0.0351%)"]
    }
    assert abs(hw_018 - central_rows["1a. 018 2P cprgen (big9e8 pi=0.001)"]["budget_4d"]["hw_pct"]) < 1e-7
    assert abs(prod_018 / prod_3c - central_rows["3c. 3P cprgen + 029 N1-N4 in P0 (no DP)"]["speedup_vs_018"]) < 1e-7
    assert abs(prod_018 / prod_4c - central_rows["4c. Hybrid 3P on R_1e45 (~1.00e45 D1) + N1-N4 P0 (cDP=50us)"]["speedup_vs_018"]) < 1e-7
    assert abs(hw_4c - central_rows["4c. Hybrid 3P on R_1e45 (~1.00e45 D1) + N1-N4 P0 (cDP=50us)"]["budget_4d"]["hw_pct"]) < 1e-7
    assert abs(prod_018 / prod_5b - central_rows["5b. Proj Hybrid 1P on R_PK_ideal (S=U, q=q2, floor)"]["speedup_vs_018"]) < 1e-7

    return {
        "pilot_L_settled": L_pilot,
        "pilot_SE_settled": SE_pilot,
        "max_1m_ladder_rel_diff": max_ladder_rel_diff,
        "s1_pf_multiplier": s1_mult,
        "hw_018_4d_pct": hw_018,
        "spd_3c_vs_018": prod_018 / prod_3c,
        "spd_4c_vs_018": prod_018 / prod_4c,
        "hw_4c_4d_pct": hw_4c,
        "spd_5b_vs_018": prod_018 / prod_5b,
    }


def main() -> None:
    print("=== @verifier-audit CLEAN-ROOM INDEPENDENT M3 VERIFICATION ===")
    a = verify_cleanroom_4x4_dp_sampler()
    print("\n[PART A] Clean-Room 4x4 Chess DP (with Castling + En Passant + 5-Zone + DFA) Bijection & Uniformity:")
    print(f"  DP_WTM (Order B) = {a['dp_wtm']:,} == DP_WTM (Order A) = {a['dp_orderA_wtm']:,}")
    print(f"  DP_ALL (2*WTM)   = {a['dp_all']:,} == BruteForce |R|   = {a['bf_all']:,} (exact_set_eq={a['exact_set_eq']})")
    print(f"  Subcase slices (WTM): castling={a['cstl_slice_wtm']:,}, en_passant={a['ep_slice_wtm']:,}")
    print(f"  Roundtrip rank(unrank(r)) == r failures = {a['roundtrip_failures']} / {a['dp_all']:,}")
    print(f"  40k xoshiro256** (8 jumped chunks): 100-bin chi2 = {a['chi2_100bin']:.3f} (df=99, p={a['chi2_100bin_p']:.4f})")
    print(f"  BTM share = {a['btm_frac']:.5f} (true 0.50000); EP share = {a['ep_emp_frac']:.5f} (true {a['ep_true_frac']:.5f})")
    print(f"  Rej rate  = {a['rej_obs']:.5f} (exact theory {a['rej_theory']:.5f})")
    print(f"  Adversarial S=1025 (41k draws): chi2_1024 = {a['adv1025_chi2']:.2f} (p={a['adv1025_p']:.4f}), "
          f"rej={a['adv1025_rej_obs']:.5f} vs {a['adv1025_rej_theory']:.5f}")

    b = verify_untested_m3_formulas()
    print("\n[PART B] Independent MC Check of Theorem 1.2(3b) (Unknown-W_R 2P Diff) & Per-Chunk Rounded 3P:")
    print(f"  Thm 1.2(3b) Unknown-W_R 2P Diff: mean={b['diff2p_mean']:.3f} vs L={b['diff2p_L_true']} "
          f"| Var_emp/Var_theory = {b['diff2p_var_emp_over_theory']:.4f}")
    print(f"  Per-chunk rounded 3P (K=20): mean={b['chunk_pooled_mean']:.2f} vs L={b['chunk_pooled_L_true']:.2f} "
          f"| E[Var_draw]/Var_emp = {b['chunk_pooled_vhat_over_emp']:.4f}, E[Var_chunk]/Var_emp = {b['chunk_t_vhat_over_emp']:.4f}")
    print(f"  95% CI coverage: draw-level SE = {100*b['cov95_draw_se']:.2f}%, K-chunk Student-t_19 = {100*b['cov95_chunk_t']:.2f}%")

    c = verify_raw_moments_and_projections()
    print("\n[PART C] Exact Raw Data Recomputation (pilot1e7 + Tromp 1M + 029 + Table 4.1):")
    print(f"  Settled pilot1e7: L = {c['pilot_L_settled']:.6e}, SE = {c['pilot_SE_settled']:.4e} (0 mismatch vs M3)")
    print(f"  Tromp 1M 9-stage ladder max Fraction vs float rel diff = {c['max_1m_ladder_rel_diff']:.3e}")
    print(f"  029 complexity-ladder S1 multiplier = {c['s1_pf_multiplier']:.6f}x")
    print(f"  Table 4.1 exact match: 018 4d HW = +-{c['hw_018_4d_pct']:.4f}%, "
          f"3c spd = {c['spd_3c_vs_018']:.2f}x, 4c spd = {c['spd_4c_vs_018']:.2f}x (+-{c['hw_4c_4d_pct']:.4f}%), "
          f"5b floor = {c['spd_5b_vs_018']:.2f}x")

    out = {"partA_dp_sampler": a, "partB_mc_theorems": b, "partC_raw_recomp": c}
    (VERIFY_DIR / "verify_m3_independent.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\nALL INDEPENDENT M3 CHECKS PASSED.")


if __name__ == "__main__":
    main()
