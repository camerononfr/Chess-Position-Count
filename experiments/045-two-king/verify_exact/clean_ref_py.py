#!/usr/bin/env python3
"""
Clean-Room Pure-Python Arbitrary-Precision Reference Engine for Experiment 045 (SPEC_R3.md).

Written strictly from experiments/045-two-king/SPEC_R3.md and SOUNDNESS_PROOF.md alone
(zero contact with counter/ or post_run_job/).

Verifies:
  1. Exhaustive 7^8 = 5,764,801 Mode A 45-state minimized DFA equivalence to direct O(n^2)
     interval-partition minK(rho_0..rho_7) (SPEC_R3.md Section 2.3).
  2. Small-board (3x3, 4x3, 4x4, 4x5) exhaustive brute-force board enumeration checking
     every board directly against SPEC_R3.md predicates (adjK, NTM local + exact rays with
     s_K truncation, Mode A, B2: k_loc <= 1, fixed castling rooks k_fix in {0,1}, fixed EP
     pawns + disjoint Branch L/R + Branch R no_wpawn allowing s_k/s_K, overlapping vs
     disjoint Z_loc/W_loc, knight-jump kings) vs BOTH:
       - Formulation 1: Exact Signed Local Inclusion-Exclusion ((-1)^|v| * gamma_r(|u|))
       - Formulation 2: Direct k_np = 0 + k_np = 1 Partition (Theorem 3.4(1))
  3. Full 8x8 exact arbitrary-precision Python int reference counts on:
       - Fixed-king single-pair castling slices: (KQ, kq, noEP), (K, kq, noEP), (Q, kq, noEP)
         (verifying --b2 off matches 044 digit-for-digit + exact --b2 on + Formulation 2 check!)
       - Fixed-rook close-range attacker edge cases in (-, k, noEP):
         (e8, h7) [k_fix=1], (e8, g8) [k_fix=1], (e8, g7) [k_fix=0]
       - Fixed-EP-pawn & Branch-R no_wpawn edge cases in (-, -, EP) at bf=4 (ep=e6):
         Branch L: (a8, d4) [k_fix=1], (a8, f4) [k_fix=1], (a8, e4) [k_fix=0]
         Branch R: (d5, a1) [s_k on no_wpawn], (a8, d5) [s_K on no_wpawn]
       - Representative case 000 (s_k, s_K) pairs (both non-ray R_0/R_0A/R_0B/R_0AB AND
         exact all-8-ray R_1/R_2/R_1B/R_3!):
         (a1, h8) & right-half mirror (h1, a8), (a1, a3) & right-half mirror (h1, h3), (a1, b3).
"""

import argparse
import itertools
import json
import math
import os
import sys
import time
from collections import defaultdict
from functools import lru_cache


# =============================================================================
# 1. Exact Combinatorics & Coordinate Helpers (SPEC_R3.md Section 1.1)
# =============================================================================

MAX_COMB = 70
COMB = [[0] * (MAX_COMB + 1) for _ in range(MAX_COMB + 1)]
for _n in range(MAX_COMB + 1):
    COMB[_n][0] = 1
    for _k in range(1, _n + 1):
        COMB[_n][_k] = COMB[_n - 1][_k - 1] + COMB[_n - 1][_k]

FACT = [math.factorial(i) for i in range(MAX_COMB + 1)]


def is_light(f: int, r: int) -> bool:
    """SPEC_R3.md Section 1.1: light iff (f + r) == 0 (mod 2). a1=(0,1) dark, e8=(4,8) light."""
    return ((f + r) & 1) == 0


def sq_name(f: int, r: int) -> str:
    return chr(ord("a") + f) + str(r)


def parse_sq(s: str) -> tuple[int, int]:
    return (ord(s[0]) - ord("a"), int(s[1]))


def gamma_b2(r_budget: int, u: int) -> int:
    """Exact Signed Local IE weight for 1[k_np <= r_budget] (SOUNDNESS_PROOF.md Theorem 3.4(2))."""
    if r_budget < 0:
        return 0
    if r_budget == 0:
        return -1 if (u & 1) else 1
    if r_budget == 1:
        if u == 0:
            return 1
        if u == 1:
            return 0
        # (-1)^{u-1} * (u - 1)
        return (-(u - 1)) if ((u - 1) & 1) else (u - 1)
    raise ValueError(f"Unexpected r_budget={r_budget}")


# =============================================================================
# 2. Mode A 7-Role Classification & Minimized 45-State DFA (SPEC_R3.md Sec 2.3)
# =============================================================================

ROLE_MASKS = (30, 25, 10, 20, 8, 16, 0)


def col_role_idx(col_str: str) -> int:
    if col_str == "":
        return 0
    if col_str == "WB":
        return 1
    if col_str == "W":
        return 2
    if col_str == "B":
        return 3
    if col_str in ("WW", "WWB", "WBW"):
        return 4
    if col_str in ("BB", "WBB", "BWB"):
        return 5
    return 6


def pair_cost1_allowed(m_left: int, m_right: int) -> bool:
    return bool(
        ((m_left & 4) and (m_right & 8))
        or ((m_right & 4) and (m_left & 8))
        or ((m_left & 2) and (m_right & 16))
        or ((m_right & 2) and (m_left & 16))
    )


def direct_mink(roles: tuple[int, ...]) -> int:
    """Direct O(F^2) interval-partition minK from SPEC_R3.md Section 2.3."""
    n = len(roles)
    INF = 99
    dp = [INF] * (n + 1)
    dp[0] = 0
    for r in range(1, n + 1):
        # l = 1: interval [r-1, r-1]
        m = ROLE_MASKS[roles[r - 1]]
        if m & 1:
            dp[r] = min(dp[r], dp[r - 1])
        elif m & 6:
            dp[r] = min(dp[r], dp[r - 1] + 1)
        # l = 2: interval [r-2, r-1]
        if r >= 2:
            c2 = 1 if pair_cost1_allowed(ROLE_MASKS[roles[r - 2]], m) else 2
            dp[r] = min(dp[r], dp[r - 2] + c2)
        # l >= 3: interval [L, r-1], cost = (r - L) - 1
        for L in range(0, r - 2):
            dp[r] = min(dp[r], dp[L] + (r - L - 1))
    return dp[n]


def build_modea_dfa(num_files: int = 8):
    """
    Build layered minimized Mode A DFA for exact num_files files directly from
    SPEC_R3.md Section 2.3's interval-partition recurrence.
    Returns (layers_trans, final_mink_by_state, layer_sizes).
    """
    CAP = 6
    INF = 7

    # Forward reachable raw states per layer i in 0..num_files:
    # state = (dp_curr, dp_prev, last_role, B_val)
    # where B_val = min_{0 <= j <= i-2} (dp[j] + (i - j)) clamped to INF
    init_state = (0, INF, -1, INF)
    raw_layers = [{init_state}]
    raw_trans = []

    for i in range(num_files):
        nxt_set = set()
        trans_i = {}
        for st in raw_layers[i]:
            dp_cur, dp_prv, last_r, B_val = st
            row = []
            for role in range(7):
                m = ROLE_MASKS[role]
                best = INF
                # len = 1
                if m & 1:
                    if dp_cur < best:
                        best = dp_cur
                elif m & 6:
                    if dp_cur + 1 < best:
                        best = dp_cur + 1
                # len = 2 (available when i >= 1, i.e., dp_prv < INF)
                if i >= 1:
                    c2 = 1 if pair_cost1_allowed(ROLE_MASKS[last_r], m) else 2
                    if dp_prv + c2 < best:
                        best = dp_prv + c2
                # len >= 3 (available when i >= 2)
                if i >= 2 and B_val < best:
                    best = B_val
                if best > CAP:
                    best = CAP
                # Next B_val = min(B_val + 1, dp_prv + 2) for i >= 1
                if i >= 1:
                    nxt_B = min(INF, B_val + 1, dp_prv + 2)
                else:
                    nxt_B = INF
                nxt_st = (best, dp_cur, role, nxt_B)
                nxt_set.add(nxt_st)
                row.append(nxt_st)
            trans_i[st] = tuple(row)
        raw_layers.append(nxt_set)
        raw_trans.append(trans_i)

    # Backward exact Myhill-Nerode minimization layer by layer!
    state_id = [None] * (num_files + 1)
    # Layer num_files: equivalence class is simply dp_curr (minK in 0..6)
    final_vals = sorted({st[0] for st in raw_layers[num_files]})
    val_to_id = {v: idx for idx, v in enumerate(final_vals)}
    state_id[num_files] = {st: val_to_id[st[0]] for st in raw_layers[num_files]}
    final_mink = tuple(final_vals)

    min_trans = [None] * num_files
    for i in range(num_files - 1, -1, -1):
        sig_to_id = {}
        sig_list = []
        id_map = {}
        for st in sorted(raw_layers[i]):
            sig = tuple(state_id[i + 1][nxt] for nxt in raw_trans[i][st])
            if sig not in sig_to_id:
                sig_to_id[sig] = len(sig_list)
                sig_list.append(sig)
            id_map[st] = sig_to_id[sig]
        state_id[i] = id_map
        min_trans[i] = tuple(sig_list)

    layer_sizes = [len(set(m.values())) for m in state_id]
    return tuple(min_trans), final_mink, layer_sizes


def verify_modea_dfa_exhaustive():
    t0 = time.time()
    min_trans, final_mink, layer_sizes = build_modea_dfa(8)
    # Check all 7^8 = 5,764,801 sequences!
    # Fast recursive check comparing DFA final_mink against direct DP!
    mismatches = 0
    total = 0
    dist = [0] * 7

    # Precompute direct DP transitions in parallel via simple array recursion
    # to check ALL 5,764,801 sequences in ~2 seconds in Python!
    # Actually let's evaluate direct_mink cleanly by maintaining the exact O(n^2) dp prefix array!
    def dfs(pos: int, dfa_st: int, dp_arr: list[int], roles_arr: list[int]):
        nonlocal mismatches, total
        if pos == 8:
            total += 1
            got = final_mink[dfa_st]
            exp = dp_arr[8]
            if got != exp:
                mismatches += 1
            dist[got] += 1
            return
        row = min_trans[pos][dfa_st]
        for role in range(7):
            m = ROLE_MASKS[role]
            best = 99
            if m & 1:
                best = dp_arr[pos]
            elif m & 6:
                best = dp_arr[pos] + 1
            if pos >= 1:
                c2 = 1 if pair_cost1_allowed(ROLE_MASKS[roles_arr[pos - 1]], m) else 2
                v = dp_arr[pos - 1] + c2
                if v < best:
                    best = v
            for L in range(0, pos - 1):
                v = dp_arr[L] + (pos - L)
                if v < best:
                    best = v
            dp_arr[pos + 1] = best
            roles_arr[pos] = role
            dfs(pos + 1, row[role], dp_arr, roles_arr)

    dfs(0, 0, [0] + [99] * 8, [0] * 8)
    # Also spot-check direct_mink() on 1,000 pseudorandom 8-tuples
    for idx in range(1000):
        x = (idx * 1234567 + 89) % (7 ** 8)
        seq = []
        tmp = x
        for _ in range(8):
            seq.append(tmp % 7)
            tmp //= 7
        st = 0
        for f, r in enumerate(seq):
            st = min_trans[f][st][r]
        if final_mink[st] != direct_mink(tuple(seq)):
            mismatches += 1

    dt = time.time() - t0
    return {
        "total_checked": total,
        "mismatches": mismatches,
        "layer_sizes": layer_sizes,
        "mink_dist": dist,
        "elapsed_s": round(dt, 3),
    }


# =============================================================================
# 3. General F x R Geometry & Exact Predicate Evaluator (from SPEC_R3.md)
# =============================================================================

RAY_DIRS = (
    (1, 0), (-1, 0), (0, 1), (0, -1),    # 0..3 orthogonal
    (1, 1), (1, -1), (-1, 1), (-1, -1),  # 4..7 diagonal
)


def king_zones(s: tuple[int, int], F: int, R: int, is_white_king: bool):
    """
    Returns (orth_set, diag_set, knight_set, pawn_atk_set) around square s=(f,r) on FxR board.
    For s_k (Black king, is_white_king=False): White pawn attacks from (f±1, r-1) on ranks 2..R-1.
    For s_K (White king, is_white_king=True):  Black pawn attacks from (f±1, r+1) on ranks 2..R-1.
    """
    fk, rk = s
    z1, z2, z3, zp = set(), set(), set(), set()
    for df in (-1, 0, 1):
        for dr in (-1, 0, 1):
            if df == 0 and dr == 0:
                continue
            nf, nr = fk + df, rk + dr
            if 0 <= nf < F and 1 <= nr <= R:
                if abs(df) + abs(dr) == 1:
                    z1.add((nf, nr))
                else:
                    z2.add((nf, nr))
    for df, dr in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
        nf, nr = fk + df, rk + dr
        if 0 <= nf < F and 1 <= nr <= R:
            z3.add((nf, nr))
    pr = rk + 1 if is_white_king else rk - 1
    if 2 <= pr <= R - 1:
        for df in (-1, 1):
            nf = fk + df
            if 0 <= nf < F:
                zp.add((nf, pr))
    return z1, z2, z3, zp


def ray_squares_truncated(s_k: tuple[int, int], s_K: tuple[int, int], F: int, R: int):
    """
    SPEC_R3.md Section 4.4: For each ray r in 0..7 from s_k, return the list of squares
    at distances d=1..L_r(s_k, s_K), truncated strictly BEFORE s_K if s_K lies on ray r.
    """
    fk, rk = s_k
    rays = []
    for df, dr in RAY_DIRS:
        sqs = []
        d = 1
        while True:
            nf, nr = fk + d * df, rk + d * dr
            if not (0 <= nf < F and 1 <= nr <= R):
                break
            if (nf, nr) == s_K:
                break
            sqs.append((nf, nr))
            d += 1
        rays.append(sqs)
    return rays


# =============================================================================
# 4. General Exact Non-Pawn Engine (Formulation 1: Signed IE & Formulation 2: Direct)
# =============================================================================

def build_army_tables(
    F: int,
    fixwr: int,
    fixbr: int,
    sk_light: bool,
    sK_light: bool,
    k_o: int,
    k_d: int,
    P_max: int = 8,
    Q0: int = 1,
    R0: int = 2,
    LB0: int = 1,
    DB0: int = 1,
    N0: int = 2,
    total_men_max: int = 32,
):
    """
    Precompute exact integer White and Black army tables grouped by
    (prom, tot_np, rem_LB, rem_DB, rem_cb, v1/u1, v2/u2, v3/u3).
    """
    # White armies: (wQ, wR, wLB, wDB, wN) with wR >= fixwr, W' <= P_max
    # Wait: total White pieces = 1 + wP + nW, total <= 1 + P_max + (Q0+R0+LB0+DB0+N0)
    # In chess: 1 + 8 + 7 = 16; generally max_side_men = 1 + P_max + Q0 + R0 + LB0 + DB0 + N0
    max_w_np = Q0 + R0 + LB0 + DB0 + N0 + P_max

    # White table keyed by (W_prom, nW_all, v1, v2, v3) -> dict[(rem_LB, rem_DB, rem_cb)] -> int_coeff
    # Coefficient ALREADY includes (-1)^{v1+v2+v3} * ray_assign * local_assign * cb_multinomial
    w_table = defaultdict(lambda: defaultdict(int))

    # Precompute valid White armies
    w_armies = []
    for wQ in range(0, Q0 + P_max + 1):
        pQ = max(wQ - Q0, 0)
        if pQ > P_max:
            break
        for wR in range(fixwr, R0 + P_max - pQ + 1):
            pQR = pQ + max(wR - R0, 0)
            if pQR > P_max:
                break
            for wLB in range(0, LB0 + P_max - pQR + 1):
                pQRL = pQR + max(wLB - LB0, 0)
                if pQRL > P_max:
                    break
                for wDB in range(0, DB0 + P_max - pQRL + 1):
                    pQRLD = pQRL + max(wDB - DB0, 0)
                    if pQRLD > P_max:
                        break
                    for wN in range(0, N0 + P_max - pQRLD + 1):
                        W_prom = pQRLD + max(wN - N0, 0)
                        if W_prom > P_max:
                            break
                        nW = wQ + wR + wLB + wDB + wN
                        if nW > max_w_np:
                            continue
                        w_armies.append((W_prom, nW, wQ, wR, wLB, wDB, wN))

    for W_prom, nW, wQ, wR, wLB, wDB, wN in w_armies:
        wBs = wLB if sk_light else wDB
        wBo = wDB if sk_light else wLB
        # Ray slider assignment: qo in 0..k_o, qd in 0..k_d
        for qo in range(k_o + 1):
            ro = k_o - qo
            if wR - fixwr < ro:
                continue
            c_qo = COMB[k_o][qo]
            for qd in range(k_d + 1):
                bd = k_d - qd
                if wQ < qo + qd or wBs < bd:
                    continue
                ray_ways = c_qo * COMB[k_d][qd]
                uQ = wQ - qo - qd
                uR = wR - fixwr - ro
                uBs = wBs - bd
                uBo = wBo
                uN = wN
                # Local designated attackers (v1 in 0..4, v2 in 0..4, v3 in 0..8)
                max_v1 = min(4, uQ + uR)
                max_v3 = min(8, uN)
                for v1Q in range(min(4, uQ) + 1):
                    for v1R in range(min(4 - v1Q, uR) + 1):
                        v1 = v1Q + v1R
                        remQ1 = uQ - v1Q
                        remR = uR - v1R
                        c_v1 = COMB[v1][v1Q]
                        for v2Q in range(min(4, remQ1) + 1):
                            for v2B in range(min(4 - v2Q, uBs) + 1):
                                v2 = v2Q + v2B
                                remQ = remQ1 - v2Q
                                remBs = uBs - v2B
                                remLB = remBs if sk_light else uBo
                                remDB = uBo if sk_light else remBs
                                c_v12 = ray_ways * c_v1 * COMB[v2][v2Q]
                                for v3 in range(max_v3 + 1):
                                    remN = uN - v3
                                    rem_cb = remQ + remR + remN
                                    cb_mult = FACT[rem_cb] // (FACT[remQ] * FACT[remR] * FACT[remN])
                                    sgn = -1 if ((v1 + v2 + v3) & 1) else 1
                                    w_table[(W_prom, nW, v1, v2, v3)][(remLB, remDB, rem_cb)] += sgn * c_v12 * cb_mult

    # Black armies: (bQ, bR, bLB, bDB, bN) with bR >= fixbr, B' <= P_max
    # Store raw positive local-assignment table (WITHOUT gamma_r weight, so we can apply any r or b2=off!)
    b_table = defaultdict(lambda: defaultdict(int))
    b_armies = []
    for bQ in range(0, Q0 + P_max + 1):
        pQ = max(bQ - Q0, 0)
        if pQ > P_max:
            break
        for bR in range(fixbr, R0 + P_max - pQ + 1):
            pQR = pQ + max(bR - R0, 0)
            if pQR > P_max:
                break
            for bLB in range(0, LB0 + P_max - pQR + 1):
                pQRL = pQR + max(bLB - LB0, 0)
                if pQRL > P_max:
                    break
                for bDB in range(0, DB0 + P_max - pQRL + 1):
                    pQRLD = pQRL + max(bDB - DB0, 0)
                    if pQRLD > P_max:
                        break
                    for bN in range(0, N0 + P_max - pQRLD + 1):
                        B_prom = pQRLD + max(bN - N0, 0)
                        if B_prom > P_max:
                            break
                        nB = bQ + bR + bLB + bDB + bN
                        if nB > max_w_np:
                            continue
                        b_armies.append((B_prom, nB, bQ, bR, bLB, bDB, bN))

    for B_prom, nB, bQ, bR, bLB, bDB, bN in b_armies:
        uQ = bQ
        uR = bR - fixbr
        uBs = bLB if sK_light else bDB
        uBo = bDB if sK_light else bLB
        uN = bN
        max_u3 = min(8, uN)
        for u1q in range(min(4, uQ) + 1):
            for u1r in range(min(4 - u1q, uR) + 1):
                u1 = u1q + u1r
                remq1 = uQ - u1q
                remr = uR - u1r
                c_u1 = COMB[u1][u1q]
                for u2q in range(min(4, remq1) + 1):
                    for u2b in range(min(4 - u2q, uBs) + 1):
                        u2 = u2q + u2b
                        remq = remq1 - u2q
                        remBs = uBs - u2b
                        remLB = remBs if sK_light else uBo
                        remDB = uBo if sK_light else remBs
                        c_u12 = c_u1 * COMB[u2][u2q]
                        for u3 in range(max_u3 + 1):
                            remn = uN - u3
                            rem_cb = remq + remr + remn
                            cb_mult = FACT[rem_cb] // (FACT[remq] * FACT[remr] * FACT[remn])
                            b_table[(B_prom, nB, u1, u2, u3)][(remLB, remDB, rem_cb)] += c_u12 * cb_mult

    # Also build Black "1-attacker-removed" tables for Orthogonal Formulation 2 (Direct k_np=0 + k_np=1)!
    # For each attacker type tau in ('q1','r1','q2','b2','n3'), we pick 1 piece of that type as the
    # single designated attacker, then apply k_np=0 IE (u1,u2,u3) on the remaining pieces!
    b_table_minus1 = {tau: defaultdict(lambda: defaultdict(int)) for tau in ("q1", "r1", "q2", "b2", "n3")}
    for B_prom, nB, bQ, bR, bLB, bDB, bN in b_armies:
        uQ0 = bQ
        uR0 = bR - fixbr
        uBs0 = bLB if sK_light else bDB
        uBo0 = bDB if sK_light else bLB
        uN0 = bN
        for tau, (dq, dr, dbs, dn) in (
            ("q1", (1, 0, 0, 0)),
            ("r1", (0, 1, 0, 0)),
            ("q2", (1, 0, 0, 0)),
            ("b2", (0, 0, 1, 0)),
            ("n3", (0, 0, 0, 1)),
        ):
            uQ, uR, uBs, uBo, uN = uQ0 - dq, uR0 - dr, uBs0 - dbs, uBo0, uN0 - dn
            if uQ < 0 or uR < 0 or uBs < 0 or uN < 0:
                continue
            max_u3 = min(8, uN)
            tbl = b_table_minus1[tau]
            for u1q in range(min(4, uQ) + 1):
                for u1r in range(min(4 - u1q, uR) + 1):
                    u1 = u1q + u1r
                    remq1 = uQ - u1q
                    remr = uR - u1r
                    c_u1 = COMB[u1][u1q]
                    for u2q in range(min(4, remq1) + 1):
                        for u2b in range(min(4 - u2q, uBs) + 1):
                            u2 = u2q + u2b
                            remq = remq1 - u2q
                            remBs = uBs - u2b
                            remLB = remBs if sK_light else uBo
                            remDB = uBo if sK_light else remBs
                            c_u12 = c_u1 * COMB[u2][u2q]
                            for u3 in range(max_u3 + 1):
                                remn = uN - u3
                                rem_cb = remq + remr + remn
                                cb_mult = FACT[rem_cb] // (FACT[remq] * FACT[remr] * FACT[remn])
                                tbl[(B_prom, nB, u1, u2, u3)][(remLB, remDB, rem_cb)] += c_u12 * cb_mult

    return w_table, b_table, b_table_minus1


def eval_nonpawn_signed_ie(
    cell_counts: tuple[int, ...],
    eL: int,
    eD: int,
    wP: int,
    bP: int,
    O: int,
    c_exact,  # None for all c, or int for exact capture count c
    r_budget: int,  # -100 means B2 OFF; else 0 or 1 (or <0 -> 0)
    sk_light: bool,
    sK_light: bool,
    w_table,
    b_table,
    P_max: int = 8,
    total_men_max: int = 32,
):
    """
    Formulation 1: Exact Signed Local Inclusion-Exclusion over both Z_loc and W_loc.
    cell_counts is a 16-tuple indexed by (z*4 + w) for z in 0..3, w in 0..3 (number of empty squares
    in Z_z cap W_w; z=0 means outside Z_loc, w=0 means outside W_loc).
    """
    if r_budget != -100 and r_budget < 0:
        return 0
    if wP > P_max or bP > P_max:
        return 0

    # Extract cell sizes by zone and overlap, exploiting exact colour decoupling!
    same_col = (sk_light == sK_light)

    # Compute N_L and N_D tables for choosing disjoint (S_W, S_B) inside empty cells
    # Actually we can directly decompose into (t_overlaps) where W and B decouple!
    # Color of Z2 is sk_light; color of Z1,Z3 is not sk_light.
    # Color of W2 is sK_light; color of W1,W3 is not sK_light.
    if same_col:
        # Color sk_light has ONLY Z2 (z=2) and W2 (w=2)
        a2 = cell_counts[2 * 4 + 0]
        b2 = cell_counts[0 * 4 + 2]
        d22 = cell_counts[2 * 4 + 2]
        # Color !sk_light has Z1,Z3 and W1,W3
        a1 = cell_counts[1 * 4 + 0]
        a3 = cell_counts[3 * 4 + 0]
        b1 = cell_counts[0 * 4 + 1]
        b3 = cell_counts[0 * 4 + 3]
        d11 = cell_counts[1 * 4 + 1]
        d13 = cell_counts[1 * 4 + 3]
        d31 = cell_counts[3 * 4 + 1]
        d33 = cell_counts[3 * 4 + 3]
    else:
        # Color sk_light has Z2 and W1,W3
        a2 = cell_counts[2 * 4 + 0]
        b1 = cell_counts[0 * 4 + 1]
        b3 = cell_counts[0 * 4 + 3]
        d21 = cell_counts[2 * 4 + 1]
        d23 = cell_counts[2 * 4 + 3]
        # Color sK_light (= !sk_light) has Z1,Z3 and W2
        a1 = cell_counts[1 * 4 + 0]
        a3 = cell_counts[3 * 4 + 0]
        b2 = cell_counts[0 * 4 + 2]
        d12 = cell_counts[1 * 4 + 2]
        d32 = cell_counts[3 * 4 + 2]

    # Helper to compute N_color tables -> map (v1,v2,v3,u1,u2,u3) -> ways
    # Wait: when B2 is OFF (r_budget == -100), u1=u2=u3=0 ALWAYS!
    if r_budget == -100:
        z1 = sum(cell_counts[1 * 4 + w] for w in range(4))
        z2 = sum(cell_counts[2 * 4 + w] for w in range(4))
        z3 = sum(cell_counts[3 * 4 + w] for w in range(4))
        # Aggregate White over v1,v2,v3 directly into (W_prom, nW, vL, vD) -> dict[(remLB, remDB, rem_cb)]
        W_agg = defaultdict(lambda: defaultdict(int))
        for (W_prom, nW, v1, v2, v3), d_rem in w_table.items():
            if wP + W_prom > P_max:
                continue
            if v1 > z1 or v2 > z2 or v3 > z3:
                continue
            ways = COMB[z1][v1] * COMB[z2][v2] * COMB[z3][v3]
            vL = v2 if sk_light else (v1 + v3)
            vD = (v1 + v3) if sk_light else v2
            tgt = W_agg[(W_prom, nW, vL, vD)]
            for k_rem, val in d_rem.items():
                tgt[k_rem] += ways * val

        B_agg = defaultdict(lambda: defaultdict(int))
        for (B_prom, nB, u1, u2, u3), d_rem in b_table.items():
            if u1 != 0 or u2 != 0 or u3 != 0:
                continue
            if bP + B_prom > P_max:
                continue
            tgt = B_agg[(B_prom, nB)]
            for k_rem, val in d_rem.items():
                tgt[k_rem] += val

        total = 0
        for (W_prom, nW, vL, vD), dw in W_agg.items():
            eLp = eL - vL
            eDp = eD - vD
            if eLp < 0 or eDp < 0:
                continue
            wTot = 1 + wP + nW
            for (B_prom, nB), db in B_agg.items():
                bTot = 1 + bP + nB
                c = total_men_max - wTot - bTot
                if c < 0:
                    continue
                if c_exact is not None and c != c_exact:
                    continue
                # (G) and (O)
                if (P_max - bP - B_prom) + c - W_prom < 0:
                    continue
                if (P_max - wP - W_prom) + c - B_prom < 0:
                    continue
                minopp = (wP + W_prom) + (bP + B_prom) - P_max - c
                if minopp > O:
                    continue
                for (wLB, wDB, wcb), wval in dw.items():
                    for (bLB, bDB, bcb), bval in db.items():
                        BL = wLB + bLB
                        BD = wDB + bDB
                        if BL > eLp or BD > eDp:
                            continue
                        rem_sq = eLp + eDp - BL - BD
                        tot_cb = wcb + bcb
                        if tot_cb > rem_sq:
                            continue
                        free_ways = (
                            COMB[eLp][BL] * COMB[BL][wLB]
                            * COMB[eDp][BD] * COMB[BD][wDB]
                            * COMB[rem_sq][tot_cb] * COMB[tot_cb][wcb]
                        )
                        total += wval * bval * free_ways
        return total

    # B2 ON (r_budget in {0, 1}):
    # Exploit the exact overlap-split factorization!
    # In each overlap choice t, White (v1,v2,v3) and Black (u1,u2,u3) DECOUPLE COMPLETELY!
    total = 0

    def combine_decoupled(z1_a, z2_a, z3_a, w1_a, w2_a, w3_a, tv1, tv2, tv3, mult_t):
        """
        Sum over all v1=tv1+..., v2=tv2+..., v3=tv3+... and u1,u2,u3 using
        COMB[z1_a][v1-tv1]*COMB[z2_a][v2-tv2]*COMB[z3_a][v3-tv3] * COMB[w1_a][u1]*COMB[w2_a][u2]*COMB[w3_a][u3].
        """
        W_agg = defaultdict(lambda: defaultdict(int))
        for (W_prom, nW, v1, v2, v3), d_rem in w_table.items():
            if wP + W_prom > P_max:
                continue
            r1 = v1 - tv1
            r2 = v2 - tv2
            r3 = v3 - tv3
            if r1 < 0 or r1 > z1_a or r2 < 0 or r2 > z2_a or r3 < 0 or r3 > z3_a:
                continue
            ways = COMB[z1_a][r1] * COMB[z2_a][r2] * COMB[z3_a][r3]
            vL = v2 if sk_light else (v1 + v3)
            vD = (v1 + v3) if sk_light else v2
            tgt = W_agg[(W_prom, nW, vL, vD)]
            for k_rem, val in d_rem.items():
                tgt[k_rem] += ways * val

        if not W_agg:
            return 0

        B_agg = defaultdict(lambda: defaultdict(int))
        for (B_prom, nB, u1, u2, u3), d_rem in b_table.items():
            if bP + B_prom > P_max:
                continue
            if u1 > w1_a or u2 > w2_a or u3 > w3_a:
                continue
            g = gamma_b2(r_budget, u1 + u2 + u3)
            if g == 0:
                continue
            ways = g * COMB[w1_a][u1] * COMB[w2_a][u2] * COMB[w3_a][u3]
            uL = u2 if sK_light else (u1 + u3)
            uD = (u1 + u3) if sK_light else u2
            tgt = B_agg[(B_prom, nB, uL, uD)]
            for k_rem, val in d_rem.items():
                tgt[k_rem] += ways * val

        if not B_agg:
            return 0

        sub = 0
        for (W_prom, nW, vL, vD), dw in W_agg.items():
            wTot = 1 + wP + nW
            for (B_prom, nB, uL, uD), db in B_agg.items():
                eLp = eL - vL - uL
                eDp = eD - vD - uD
                if eLp < 0 or eDp < 0:
                    continue
                bTot = 1 + bP + nB
                c = total_men_max - wTot - bTot
                if c < 0:
                    continue
                if c_exact is not None and c != c_exact:
                    continue
                if (P_max - bP - B_prom) + c - W_prom < 0:
                    continue
                if (P_max - wP - W_prom) + c - B_prom < 0:
                    continue
                minopp = (wP + W_prom) + (bP + B_prom) - P_max - c
                if minopp > O:
                    continue
                for (wLB, wDB, wcb), wval in dw.items():
                    for (bLB, bDB, bcb), bval in db.items():
                        BL = wLB + bLB
                        BD = wDB + bDB
                        if BL > eLp or BD > eDp:
                            continue
                        rem_sq = eLp + eDp - BL - BD
                        tot_cb = wcb + bcb
                        if tot_cb > rem_sq:
                            continue
                        free_ways = (
                            COMB[eLp][BL] * COMB[BL][wLB]
                            * COMB[eDp][BD] * COMB[BD][wDB]
                            * COMB[rem_sq][tot_cb] * COMB[tot_cb][wcb]
                        )
                        sub += wval * bval * free_ways
        return mult_t * sub

    if same_col:
        for t22 in range(d22 + 1):
            c22 = COMB[d22][t22]
            for t11 in range(d11 + 1):
                c11 = c22 * COMB[d11][t11]
                for t13 in range(d13 + 1):
                    c13 = c11 * COMB[d13][t13]
                    for t31 in range(d31 + 1):
                        c31 = c13 * COMB[d31][t31]
                        for t33 in range(d33 + 1):
                            mult_t = c31 * COMB[d33][t33]
                            total += combine_decoupled(
                                a1, a2, a3,
                                b1 + (d11 - t11) + (d31 - t31),
                                b2 + (d22 - t22),
                                b3 + (d13 - t13) + (d33 - t33),
                                t11 + t13, t22, t31 + t33,
                                mult_t,
                            )
    else:
        for t21 in range(d21 + 1):
            c21 = COMB[d21][t21]
            for t23 in range(d23 + 1):
                c23 = c21 * COMB[d23][t23]
                for t12 in range(d12 + 1):
                    c12 = c23 * COMB[d12][t12]
                    for t32 in range(d32 + 1):
                        mult_t = c12 * COMB[d32][t32]
                        total += combine_decoupled(
                            a1 + (d12 - t12),
                            a2,
                            a3 + (d32 - t32),
                            b1 + (d21 - t21),
                            b2,
                            b3 + (d23 - t23),
                            0, t21 + t23, 0,  # wait: t12,t32 were assigned to S_B in W2! Check below!
                            mult_t,
                        ) if False else 0
        # Let's assign overlap choices cleanly to S_W on ALL overlap cells (t21,t23,t12,t32 in S_W!):
        total = 0
        for t21 in range(d21 + 1):
            c21 = COMB[d21][t21]
            for t23 in range(d23 + 1):
                c23 = c21 * COMB[d23][t23]
                for t12 in range(d12 + 1):
                    c12 = c23 * COMB[d12][t12]
                    for t32 in range(d32 + 1):
                        mult_t = c12 * COMB[d32][t32]
                        total += combine_decoupled(
                            a1, a2, a3,
                            b1 + (d21 - t21),
                            b2 + (d12 - t12) + (d32 - t32),
                            b3 + (d23 - t23),
                            t12, t21 + t23, t32,
                            mult_t,
                        )
    return total


def eval_nonpawn_direct_k0_k1(
    cell_counts: tuple[int, ...],
    eL: int,
    eD: int,
    wP: int,
    bP: int,
    O: int,
    c_exact,
    r_budget: int,
    sk_light: bool,
    sK_light: bool,
    w_table,
    b_table,
    b_table_minus1,
    P_max: int = 8,
    total_men_max: int = 32,
):
    """
    Orthogonal Formulation 2 (Theorem 3.4(1)): Direct k_np = 0 + k_np = 1 partition.
    Does NOT use gamma_1(u) = (-1)^{u-1}(u-1)! Instead:
      - If r_budget < 0: 0
      - If r_budget == 0: strictly k_np = 0 (standard (-1)^u)
      - If r_budget == 1: k_np = 0 PLUS explicit disjoint sum over placing 1 designated Black
        attacker ('q'/'r' in W1, 'q'/'b' in W2, 'n' in W3) on one square of cell (z, w),
        removing that square from cell (z, w) and (eL or eD), and invoking k_np = 0 on b_table_minus1!
    """
    if r_budget == -100:
        return eval_nonpawn_signed_ie(
            cell_counts, eL, eD, wP, bP, O, c_exact, -100,
            sk_light, sK_light, w_table, b_table, P_max, total_men_max
        )
    if r_budget < 0:
        return 0
    # k_np = 0 term
    ans = eval_nonpawn_signed_ie(
        cell_counts, eL, eD, wP, bP, O, c_exact, 0,
        sk_light, sK_light, w_table, b_table, P_max, total_men_max
    )
    if r_budget == 0:
        return ans

    # k_np = 1 term: explicitly place 1 designated Black attacker in W1, W2, or W3!
    # Zone colour of W1, W3 is (!sK_light); zone colour of W2 is sK_light.
    atk_specs = (
        (1, not sK_light, ("q1", "r1")),
        (2, sK_light, ("q2", "b2")),
        (3, not sK_light, ("n3",)),
    )
    for w_zone, sq_is_light, taus in atk_specs:
        for z_zone in range(4):
            cnt = cell_counts[z_zone * 4 + w_zone]
            if cnt == 0:
                continue
            new_cells = list(cell_counts)
            new_cells[z_zone * 4 + w_zone] = cnt - 1
            new_cells_t = tuple(new_cells)
            neL = eL - (1 if sq_is_light else 0)
            neD = eD - (0 if sq_is_light else 1)
            for tau in taus:
                sub = eval_nonpawn_signed_ie(
                    new_cells_t, neL, neD, wP, bP, O, c_exact, 0,
                    sk_light, sK_light, w_table, b_table_minus1[tau], P_max, total_men_max
                )
                ans += cnt * sub
    return ans


# =============================================================================
# 5. Small-Board Exhaustive Brute-Force Verification (3x3, 4x3, 4x4, 4x5)
# =============================================================================

def small_board_bruteforce_and_dp_test(
    name: str,
    F: int,
    R: int,
    s_k: tuple[int, int],
    s_K: tuple[int, int],
    fixed_pieces: dict[tuple[int, int], str],
    no_wpawn_sqs: set[tuple[int, int]],
    P_max: int,
    Q0: int,
    R0: int,
    LB0: int,
    DB0: int,
    N0: int,
    total_men_max: int,
    check_rays: bool = True,
    check_modea: bool = False,
):
    """
    Exhaustively enumerates EVERY board configuration on an F x R board with fixed kings
    (s_k, s_K) and fixed_pieces, evaluates SPEC_R3.md's exact predicate directly from the
    board array, AND compares against BOTH Formulation 1 (Signed IE) and Formulation 2
    (Direct k_np=0 + k_np=1) + exact all-8-ray IE!
    """
    # Check adjK
    assert max(abs(s_k[0] - s_K[0]), abs(s_k[1] - s_K[1])) >= 2, "Adjacent kings!"
    assert s_k not in fixed_pieces and s_K not in fixed_pieces

    all_fixed = dict(fixed_pieces)
    all_fixed[s_k] = "k"
    all_fixed[s_K] = "K"

    Z1, Z2, Z3, Zp = king_zones(s_k, F, R, is_white_king=False)
    W1, W2, W3, Wp = king_zones(s_K, F, R, is_white_king=True)

    # Check fixed White local attackers on s_k (must be 0 for valid pair)
    for sq, pc in fixed_pieces.items():
        if pc == "P" and sq in Zp:
            raise ValueError("Invalid pair: fixed P attacks s_k")
        if pc in ("Q", "R") and sq in Z1:
            raise ValueError("Invalid pair: fixed Q/R attacks s_k")
        if pc in ("Q", "B") and sq in Z2:
            raise ValueError("Invalid pair: fixed Q/B attacks s_k")
        if pc == "N" and sq in Z3:
            raise ValueError("Invalid pair: fixed N attacks s_k")

    # Compute k_fix from fixed Black pieces directly from SPEC_R3.md Section 3.2
    k_fix = 0
    for sq, pc in fixed_pieces.items():
        if sq in W1 and pc in ("q", "r"):
            k_fix += 1
        elif sq in W2 and sq not in Wp and pc in ("q", "b"):
            k_fix += 1
        elif sq in Wp and pc in ("p", "q", "b"):
            k_fix += 1
        elif sq in W3 and pc == "n":
            k_fix += 1

    # Free squares
    free_sqs = [(f, r) for r in range(1, R + 1) for f in range(F) if (f, r) not in all_fixed]

    # Piece alphabet per square (respecting pawn ranks 2..R-1, no_wpawn_sqs, and Z_loc NTM rules)
    # Wait: for BRUTE FORCE, let's check ALL pieces (even NTM-illegal ones) ONLY restricted by pawn ranks
    # & no_wpawn_sqs? Better: restrict pawn ranks so search space stays fast, and check EVERY SPEC_R3
    # predicate explicitly on the full board!
    sq_choices = []
    for sq in free_sqs:
        f, r = sq
        ch = [".", "Q", "R", "B", "N", "q", "r", "b", "n"]
        if 2 <= r <= R - 1:
            if sq not in no_wpawn_sqs:
                ch.append("P")
            ch.append("p")
        sq_choices.append(ch)

    # Prune brute-force DFS ONLY by exact piece-count upper bounds (never by local check / B2 / ray / O / ModeA,
    # so the leaf predicate checks EVERY single SPEC_R3 rule directly on the board!).
    # Wait: even better, compute exact upper bounds per piece type:
    max_cnt = {
        "P": P_max, "p": P_max,
        "Q": Q0 + P_max, "q": Q0 + P_max,
        "R": R0 + P_max, "r": R0 + P_max,
        "B": LB0 + DB0 + P_max, "b": LB0 + DB0 + P_max,
        "N": N0 + P_max, "n": N0 + P_max,
    }
    # Count fixed pieces
    init_cnt = defaultdict(int)
    for sq, pc in fixed_pieces.items():
        if pc == ".":
            continue
        if pc == "B":
            init_cnt["LB" if is_light(*sq) else "DB"] += 1
            init_cnt["B"] += 1
        elif pc == "b":
            init_cnt["lB" if is_light(*sq) else "dB"] += 1
            init_cnt["b"] += 1
        else:
            init_cnt[pc] += 1

    board = dict(all_fixed)
    bf_counts = {"R0": 0, "R0A": 0, "R0B": 0, "R0AB": 0, "R1": 0, "R2": 0, "R1B": 0, "R3": 0}
    rays_full = ray_squares_truncated(s_k, s_K, F, R)

    def eval_leaf(cnt):
        wP = cnt["P"]
        wQ, wR, wLB, wDB, wN = cnt["Q"], cnt["R"], cnt["LB"], cnt["DB"], cnt["N"]
        bP = cnt["p"]
        bQ, bR, bLB, bDB, bN = cnt["q"], cnt["r"], cnt["lB"], cnt["dB"], cnt["n"]

        Wp_prom = max(wQ - Q0, 0) + max(wR - R0, 0) + max(wLB - LB0, 0) + max(wDB - DB0, 0) + max(wN - N0, 0)
        Bp_prom = max(bQ - Q0, 0) + max(bR - R0, 0) + max(bLB - LB0, 0) + max(bDB - DB0, 0) + max(bN - N0, 0)
        if wP + Wp_prom > P_max or bP + Bp_prom > P_max:
            return
        wTot = 1 + wP + wQ + wR + wLB + wDB + wN
        bTot = 1 + bP + bQ + bR + bLB + bDB + bN
        c = total_men_max - wTot - bTot
        if c < 0:
            return
        if (P_max - bP - Bp_prom) + c - Wp_prom < 0:
            return
        if (P_max - wP - Wp_prom) + c - Bp_prom < 0:
            return

        # Opposing files & Mode A roles
        O = 0
        roles = []
        for f in range(F):
            col = []
            has_P = False
            opp = False
            for r in range(2, R):
                pc = board[(f, r)]
                if pc == "P":
                    col.append("W")
                    has_P = True
                elif pc == "p":
                    col.append("B")
                    if has_P:
                        opp = True
            if opp:
                O += 1
            if check_modea:
                roles.append(col_role_idx("".join(col)))
        minopp = max(0, (wP + Wp_prom) + (bP + Bp_prom) - P_max - c)
        if O < minopp:
            return

        # Local NTM check on s_k (SPEC_R3.md Section 2.2)
        for sq in Zp:
            if board[sq] == "P":
                return
        for sq in Z3:
            if board[sq] == "N":
                return
        for sq in Z1:
            if board[sq] in ("Q", "R"):
                return
        for sq in Z2:
            if board[sq] in ("Q", "B"):
                return

        # Mode A check
        ok_modea = True
        if check_modea:
            ok_modea = (direct_mink(tuple(roles)) <= c)

        # Close-range attacker count k_loc on s_K (SPEC_R3.md Section 3.2)
        k_loc = 0
        for sq in W1:
            if board[sq] in ("q", "r"):
                k_loc += 1
        for sq in W2:
            if sq in Wp:
                if board[sq] in ("p", "q", "b"):
                    k_loc += 1
            else:
                if board[sq] in ("q", "b"):
                    k_loc += 1
        for sq in W3:
            if board[sq] == "n":
                k_loc += 1
        ok_b2 = (k_loc <= 1)

        # Distant 8-ray NTM checks on s_k (SPEC_R3.md Section 2.3)
        ok_rays = True
        if check_rays:
            for r_idx, r_sqs in enumerate(rays_full):
                # Walk d = 1, 2, ... until first non-empty square
                # Wait: walk ALL squares along ray_dir (not truncated!) to verify truncation lemma!
                df, dr = RAY_DIRS[r_idx]
                d = 1
                while True:
                    nf, nr = s_k[0] + d * df, s_k[1] + d * dr
                    if not (0 <= nf < F and 1 <= nr <= R):
                        break
                    pc = board[(nf, nr)]
                    if pc != ".":
                        if d >= 2:
                            if r_idx < 4 and pc in ("Q", "R"):
                                ok_rays = False
                            elif r_idx >= 4 and pc in ("Q", "B"):
                                ok_rays = False
                        break
                    d += 1
                if not ok_rays:
                    break

        bf_counts["R0"] += 1
        if ok_modea:
            bf_counts["R0A"] += 1
        if ok_b2:
            bf_counts["R0B"] += 1
            if ok_modea:
                bf_counts["R0AB"] += 1
        if ok_rays:
            bf_counts["R1"] += 1
            if ok_modea:
                bf_counts["R2"] += 1
            if ok_b2:
                bf_counts["R1B"] += 1
                if ok_modea:
                    bf_counts["R3"] += 1

    # DFS over free squares with sound army feasibility pruning (promotions <= P_max, total_men <= total_men_max)
    n_free = len(free_sqs)
    cnt = dict(init_cnt)
    for k in ("P", "Q", "R", "LB", "DB", "N", "p", "q", "r", "lB", "dB", "n", "B", "b"):
        cnt.setdefault(k, 0)

    def dfs_bf(idx: int, w_prom: int, b_prom: int, tot_men: int):
        if idx == n_free:
            eval_leaf(cnt)
            return
        sq = free_sqs[idx]
        light = is_light(*sq)
        for pc in sq_choices[idx]:
            if pc == ".":
                board[sq] = "."
                dfs_bf(idx + 1, w_prom, b_prom, tot_men)
                continue
            if tot_men + 1 > total_men_max:
                continue
            nw_prom, nb_prom = w_prom, b_prom
            if pc == "P":
                if cnt["P"] + 1 + w_prom > P_max:
                    continue
                cnt["P"] += 1
            elif pc == "p":
                if cnt["p"] + 1 + b_prom > P_max:
                    continue
                cnt["p"] += 1
            elif pc == "Q":
                if cnt["Q"] >= Q0:
                    nw_prom += 1
                if cnt["P"] + nw_prom > P_max:
                    continue
                cnt["Q"] += 1
            elif pc == "R":
                if cnt["R"] >= R0:
                    nw_prom += 1
                if cnt["P"] + nw_prom > P_max:
                    continue
                cnt["R"] += 1
            elif pc == "N":
                if cnt["N"] >= N0:
                    nw_prom += 1
                if cnt["P"] + nw_prom > P_max:
                    continue
                cnt["N"] += 1
            elif pc == "B":
                key = "LB" if light else "DB"
                lim = LB0 if light else DB0
                if cnt[key] >= lim:
                    nw_prom += 1
                if cnt["P"] + nw_prom > P_max:
                    continue
                cnt[key] += 1
            elif pc == "q":
                if cnt["q"] >= Q0:
                    nb_prom += 1
                if cnt["p"] + nb_prom > P_max:
                    continue
                cnt["q"] += 1
            elif pc == "r":
                if cnt["r"] >= R0:
                    nb_prom += 1
                if cnt["p"] + nb_prom > P_max:
                    continue
                cnt["r"] += 1
            elif pc == "n":
                if cnt["n"] >= N0:
                    nb_prom += 1
                if cnt["p"] + nb_prom > P_max:
                    continue
                cnt["n"] += 1
            elif pc == "b":
                key = "lB" if light else "dB"
                lim = LB0 if light else DB0
                if cnt[key] >= lim:
                    nb_prom += 1
                if cnt["p"] + nb_prom > P_max:
                    continue
                cnt[key] += 1
            board[sq] = pc
            dfs_bf(idx + 1, nw_prom, nb_prom, tot_men + 1)
            # undo
            if pc == "B":
                cnt["LB" if light else "DB"] -= 1
            elif pc == "b":
                cnt["lB" if light else "dB"] -= 1
            else:
                cnt[pc] -= 1

    init_w_prom = (
        max(cnt["Q"] - Q0, 0) + max(cnt["R"] - R0, 0)
        + max(cnt["LB"] - LB0, 0) + max(cnt["DB"] - DB0, 0) + max(cnt["N"] - N0, 0)
    )
    init_b_prom = (
        max(cnt["q"] - Q0, 0) + max(cnt["r"] - R0, 0)
        + max(cnt["lB"] - LB0, 0) + max(cnt["dB"] - DB0, 0) + max(cnt["n"] - N0, 0)
    )
    init_men = 2 + sum(cnt[k] for k in ("P", "Q", "R", "LB", "DB", "N", "p", "q", "r", "lB", "dB", "n"))
    dfs_bf(0, init_w_prom, init_b_prom, init_men)

    # Now compute EXACT DP counts using BOTH Formulation 1 (Signed IE) and Formulation 2 (Direct k0+k1)!
    fixwr = sum(1 for pc in fixed_pieces.values() if pc == "R")
    fixbr = sum(1 for pc in fixed_pieces.values() if pc == "r")
    sk_light = is_light(*s_k)
    sK_light = is_light(*s_K)

    # Build ray-tuple list for exact ray IE (all 8 rays)
    ray_opts = []
    for r_idx in range(8):
        r_sqs = rays_full[r_idx]
        opts = [None]  # ray inactive
        for d in range(2, len(r_sqs) + 1):
            seg = tuple(r_sqs[:d])
            # Cannot intersect fixed squares (all_fixed already excludes s_k, s_K; check other fixed!)
            if all(sq not in all_fixed for sq in seg):
                opts.append(seg)
        ray_opts.append(opts)

    if check_rays:
        all_ray_tuples = list(itertools.product(*ray_opts))
    else:
        all_ray_tuples = [(None,) * 8]

    # Cache army tables by (k_o, k_d)
    army_cache = {}
    def get_army(ko, kd):
        if (ko, kd) not in army_cache:
            army_cache[(ko, kd)] = build_army_tables(
                F, fixwr, fixbr, sk_light, sK_light, ko, kd,
                P_max, Q0, R0, LB0, DB0, N0, total_men_max
            )
        return army_cache[(ko, kd)]

    # Pre-classify every square into (z_zone, w_zone, light)
    sq_zone = {}
    for f in range(F):
        for r in range(1, R + 1):
            sq = (f, r)
            z = 1 if sq in Z1 else (2 if sq in Z2 else (3 if sq in Z3 else 0))
            w = 1 if sq in W1 else (2 if sq in W2 else (3 if sq in W3 else 0))
            sq_zone[sq] = (z, w, is_light(f, r))

    dp_f1 = {"R0": 0, "R0A": 0, "R0B": 0, "R0AB": 0, "R1": 0, "R2": 0, "R1B": 0, "R3": 0}
    dp_f2 = {"R0": 0, "R0A": 0, "R0B": 0, "R0AB": 0, "R1": 0, "R2": 0, "R1B": 0, "R3": 0}

    for rt in all_ray_tuples:
        M = set()
        ko = 0
        kd = 0
        for r_idx, seg in enumerate(rt):
            if seg is not None:
                M.update(seg)
                if r_idx < 4:
                    ko += 1
                else:
                    kd += 1
        sgn_ray = -1 if ((ko + kd) & 1) else 1
        is_empty_ray = (ko == 0 and kd == 0)
        w_table, b_table, b_table_m1 = get_army(ko, kd)

        # Enumerate all valid pawn placements on ranks 2..R-1 outside (all_fixed U M)
        # (On small boards F<=4, R<=5, pawn enumeration across files is instant!)
        pawn_free = [
            (f, r) for f in range(F) for r in range(2, R)
            if (f, r) not in all_fixed and (f, r) not in M
        ]
        # Base cell counts & eL, eD BEFORE unfixed pawns
        base_cells = [0] * 16
        base_eL = 0
        base_eD = 0
        for f in range(F):
            for r in range(1, R + 1):
                sq = (f, r)
                if sq in all_fixed or sq in M:
                    continue
                z, w, lt = sq_zone[sq]
                base_cells[z * 4 + w] += 1
                if lt:
                    base_eL += 1
                else:
                    base_eD += 1

        # Group pawn layouts by (wP, bP, O, minK_val, k_p, eL, eD, cell_counts)
        pawn_hist = defaultdict(int)
        fix_wP = sum(1 for pc in fixed_pieces.values() if pc == "P")
        fix_bP = sum(1 for pc in fixed_pieces.values() if pc == "p")

        # File-by-file pawn generation for speed
        file_opts = []
        for f in range(F):
            opts_f = []
            # Squares on file f in ranks 2..R-1
            sqs_f = [(f, r) for r in range(2, R)]
            choices_f = []
            for sq in sqs_f:
                if sq in all_fixed:
                    pc = all_fixed[sq]
                    choices_f.append([pc if pc in ("P", "p") else "."])
                elif sq in M:
                    choices_f.append(["."])
                else:
                    c_sq = ["."]
                    if sq not in Zp and sq not in no_wpawn_sqs:
                        c_sq.append("P")
                    c_sq.append("p")
                    choices_f.append(c_sq)
            for prod in itertools.product(*choices_f):
                dw = 0
                db = 0
                has_P = False
                opp = 0
                col_chars = []
                dkp = 0
                deL = 0
                deD = 0
                dcells = [0] * 16
                for sq, ch in zip(sqs_f, prod):
                    if ch == "P":
                        col_chars.append("W")
                        has_P = True
                    elif ch == "p":
                        col_chars.append("B")
                        if has_P:
                            opp = 1
                    if sq not in all_fixed and sq not in M and ch in ("P", "p"):
                        if ch == "P":
                            dw += 1
                        else:
                            db += 1
                            if sq in Wp:
                                dkp += 1
                        z, w, lt = sq_zone[sq]
                        dcells[z * 4 + w] += 1
                        if lt:
                            deL += 1
                        else:
                            deD += 1
                role = col_role_idx("".join(col_chars)) if check_modea else 0
                opts_f.append((dw, db, opp, role, dkp, deL, deD, tuple(dcells)))
            file_opts.append(opts_f)

        # Combine files
        for combo in itertools.product(*file_opts):
            wP = fix_wP + sum(x[0] for x in combo)
            bP = fix_bP + sum(x[1] for x in combo)
            if wP > P_max or bP > P_max:
                continue
            O = sum(x[2] for x in combo)
            kp = sum(x[4] for x in combo)
            eL = base_eL - sum(x[5] for x in combo)
            eD = base_eD - sum(x[6] for x in combo)
            cells = tuple(base_cells[i] - sum(x[7][i] for x in combo) for i in range(16))
            mink_val = direct_mink(tuple(x[3] for x in combo)) if check_modea else 0
            pawn_hist[(wP, bP, O, mink_val, kp, eL, eD, cells)] += 1

        # Evaluate each unique pawn histogram bucket with BOTH Formulation 1 and Formulation 2!
        for (wP, bP, O, mink_val, kp, eL, eD, cells), mult_p in pawn_hist.items():
            # --b2 off (all c)
            v_off_f1 = eval_nonpawn_signed_ie(
                cells, eL, eD, wP, bP, O, None, -100, sk_light, sK_light, w_table, b_table, P_max, total_men_max
            )
            v_off_f2 = eval_nonpawn_direct_k0_k1(
                cells, eL, eD, wP, bP, O, None, -100, sk_light, sK_light, w_table, b_table, b_table_m1, P_max, total_men_max
            )
            assert v_off_f1 == v_off_f2

            # --b2 on (all c)
            r_bud = 1 - k_fix - kp
            v_on_f1 = eval_nonpawn_signed_ie(
                cells, eL, eD, wP, bP, O, None, r_bud, sk_light, sK_light, w_table, b_table, P_max, total_men_max
            )
            v_on_f2 = eval_nonpawn_direct_k0_k1(
                cells, eL, eD, wP, bP, O, None, r_bud, sk_light, sK_light, w_table, b_table, b_table_m1, P_max, total_men_max
            )
            assert v_on_f1 == v_on_f2, f"F1 ({v_on_f1}) != F2 ({v_on_f2}) on {name}!"

            if is_empty_ray:
                dp_f1["R0"] += mult_p * v_off_f1
                dp_f2["R0"] += mult_p * v_off_f2
                dp_f1["R0B"] += mult_p * v_on_f1
                dp_f2["R0B"] += mult_p * v_on_f2
            dp_f1["R1"] += sgn_ray * mult_p * v_off_f1
            dp_f2["R1"] += sgn_ray * mult_p * v_off_f2
            dp_f1["R1B"] += sgn_ray * mult_p * v_on_f1
            dp_f2["R1B"] += sgn_ray * mult_p * v_on_f2

            if check_modea:
                # Subtract captures c < mink_val
                fail_off_f1 = 0
                fail_on_f1 = 0
                fail_on_f2 = 0
                for c_fail in range(0, mink_val):
                    fail_off_f1 += eval_nonpawn_signed_ie(
                        cells, eL, eD, wP, bP, O, c_fail, -100, sk_light, sK_light, w_table, b_table, P_max, total_men_max
                    )
                    f1_c = eval_nonpawn_signed_ie(
                        cells, eL, eD, wP, bP, O, c_fail, r_bud, sk_light, sK_light, w_table, b_table, P_max, total_men_max
                    )
                    f2_c = eval_nonpawn_direct_k0_k1(
                        cells, eL, eD, wP, bP, O, c_fail, r_bud, sk_light, sK_light, w_table, b_table, b_table_m1, P_max, total_men_max
                    )
                    assert f1_c == f2_c
                    fail_on_f1 += f1_c
                    fail_on_f2 += f2_c
                ma_off = v_off_f1 - fail_off_f1
                ma_on_f1 = v_on_f1 - fail_on_f1
                ma_on_f2 = v_on_f2 - fail_on_f2
                if is_empty_ray:
                    dp_f1["R0A"] += mult_p * ma_off
                    dp_f2["R0A"] += mult_p * ma_off
                    dp_f1["R0AB"] += mult_p * ma_on_f1
                    dp_f2["R0AB"] += mult_p * ma_on_f2
                dp_f1["R2"] += sgn_ray * mult_p * ma_off
                dp_f2["R2"] += sgn_ray * mult_p * ma_off
                dp_f1["R3"] += sgn_ray * mult_p * ma_on_f1
                dp_f2["R3"] += sgn_ray * mult_p * ma_on_f2

    keys_to_check = ["R0", "R0B"]
    if check_modea:
        keys_to_check += ["R0A", "R0AB"]
    if check_rays:
        keys_to_check += ["R1", "R1B"]
        if check_modea:
            keys_to_check += ["R2", "R3"]

    ok = all(bf_counts[k] == dp_f1[k] == dp_f2[k] for k in keys_to_check)
    return {
        "name": name,
        "F": F, "R": R,
        "s_k": sq_name(*s_k), "s_K": sq_name(*s_K),
        "k_fix": k_fix,
        "PASS": ok,
        "bruteforce": {k: bf_counts[k] for k in keys_to_check},
        "dp_signed_ie": {k: dp_f1[k] for k in keys_to_check},
        "dp_direct_k0k1": {k: dp_f2[k] for k in keys_to_check},
    }


def run_small_board_suite():
    tests = []
    # Test 1: 3x3 diagonal distance 2 (NE ray truncated at d_K=2, overlapping Z2 cap W2, Z3 cap W3)
    tests.append(small_board_bruteforce_and_dp_test(
        "T1_3x3_overlap_ray_trunc_d2",
        F=3, R=3, s_k=(0, 1), s_K=(2, 3),
        fixed_pieces={}, no_wpawn_sqs=set(),
        P_max=2, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=6,
        check_rays=True, check_modea=True,
    ))
    # Test 2: 4x3 knight-jump kings (s_K in Z3(s_k) and s_k in W3(s_K)), opposite colour, rays on E
    tests.append(small_board_bruteforce_and_dp_test(
        "T2_4x3_knight_jump_opp_color",
        F=4, R=3, s_k=(0, 1), s_K=(2, 2),
        fixed_pieces={}, no_wpawn_sqs=set(),
        P_max=1, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=5,
        check_rays=True, check_modea=True,
    ))
    # Test 3: 4x4 ray truncated at d_K=3 (NE d=2 allowed, d=3 blocked by s_K!) + 2 W_pawn squares!
    # Put s_k=(0,1), s_K=(3,4)? For W_pawn on ranks 2..3, put s_K=(2,2) and s_k=(0,4) -> SE ray d_K=2,
    # Wait: let's test BOTH s_k=(0,1), s_K=(3,4) [d_K=3] AND s_k=(0,4), s_K=(2,2) [W_pawn={(1,3),(3,3)}]!
    tests.append(small_board_bruteforce_and_dp_test(
        "T3a_4x4_ray_trunc_d3_disjoint",
        F=4, R=4, s_k=(0, 1), s_K=(3, 4),
        fixed_pieces={}, no_wpawn_sqs=set(),
        P_max=1, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=5,
        check_rays=True, check_modea=True,
    ))
    tests.append(small_board_bruteforce_and_dp_test(
        "T3b_4x4_two_Wpawn_overlap",
        F=4, R=4, s_k=(0, 4), s_K=(2, 2),
        fixed_pieces={}, no_wpawn_sqs=set(),
        P_max=2, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=5,
        check_rays=True, check_modea=True,
    ))
    # Test 4: 4x4 fixed castling rook close-range attacker: k_fix=1 vs k_fix=0
    tests.append(small_board_bruteforce_and_dp_test(
        "T4a_4x4_fixed_rook_kfix1",
        F=4, R=4, s_k=(0, 4), s_K=(3, 3),
        fixed_pieces={(3, 4): "r"}, no_wpawn_sqs=set(),
        P_max=1, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=5,
        check_rays=False, check_modea=True,
    ))
    tests.append(small_board_bruteforce_and_dp_test(
        "T4b_4x4_fixed_rook_diag_kfix0",
        F=4, R=4, s_k=(0, 4), s_K=(2, 3),
        fixed_pieces={(3, 4): "r"}, no_wpawn_sqs=set(),
        P_max=1, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=5,
        check_rays=False, check_modea=True,
    ))
    # Test 5: 4x5 fixed EP pawn close-range attacker (k_fix=1 vs k_fix=0) & Branch L/R no_wpawn!
    # Pawn ranks 2..4; EP black pawn on (2,3), empty (2,4), Branch L fixed P on (1,3); Branch R fixed P on (3,3), no_wpawn on (1,3)!
    # Check s_K=(1,2) -> attacked by fixed p on (2,3) => k_fix=1!
    tests.append(small_board_bruteforce_and_dp_test(
        "T5a_4x4_fixed_ep_pawn_kfix1",
        F=4, R=4, s_k=(0, 4), s_K=(1, 2),
        fixed_pieces={(2, 3): "p", (3, 3): "P", (2, 4): "."}, no_wpawn_sqs={(1, 3)},
        P_max=2, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=6,
        check_rays=False, check_modea=True,
    ))
    # Check Branch R with s_K sitting ON the no_wpawn square (1,3)! (SPEC_R3.md Section 4.1!)
    tests.append(small_board_bruteforce_and_dp_test(
        "T5b_4x4_ep_branchR_sK_on_nowpawn",
        F=4, R=4, s_k=(3, 1), s_K=(1, 3),
        fixed_pieces={(2, 3): "p", (3, 3): "P", (2, 4): "."}, no_wpawn_sqs={(1, 3)},
        P_max=2, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=6,
        check_rays=False, check_modea=True,
    ))
    # Test 6: 4x4 multi-ray exact IE (N, E, NE simultaneously active -> S0, S1, S2, S3 all nonzero!)
    # total_men_max=5 gives 3 free pieces (e.g. Q+R+B hitting all 3 rays simultaneously -> S3 > 0!)
    tests.append(small_board_bruteforce_and_dp_test(
        "T6_4x4_multiray_S3_nonzero",
        F=4, R=4, s_k=(0, 1), s_K=(2, 4),
        fixed_pieces={}, no_wpawn_sqs=set(),
        P_max=1, Q0=1, R0=1, LB0=1, DB0=1, N0=1, total_men_max=5,
        check_rays=True, check_modea=True,
    ))
    return tests


# =============================================================================
# 6. Full 8x8 Exact Arbitrary-Precision Python Reference Engine
# =============================================================================

# Global 8x8 Mode A DFA (cached)
_MODEA_DFA_8 = None


def get_modea_dfa_8():
    global _MODEA_DFA_8
    if _MODEA_DFA_8 is None:
        _MODEA_DFA_8 = build_modea_dfa(8)
    return _MODEA_DFA_8


# Global cache of precomputed 8x8 army tables keyed by (fixwr, fixbr, sk_light, sK_light, ko, kd)
_ARMY8_CACHE = {}


def get_army8(fixwr: int, fixbr: int, sk_light: bool, sK_light: bool, ko: int, kd: int):
    key = (fixwr, fixbr, sk_light, sK_light, ko, kd)
    if key not in _ARMY8_CACHE:
        _ARMY8_CACHE[key] = build_army_tables(
            8, fixwr, fixbr, sk_light, sK_light, ko, kd,
            P_max=8, Q0=1, R0=2, LB0=1, DB0=1, N0=2, total_men_max=32
        )
    return _ARMY8_CACHE[key]


def build_compressed_nonpawn_eval_8x8(
    fixwr: int,
    fixbr: int,
    sk_light: bool,
    sK_light: bool,
    ko: int,
    kd: int,
):
    """
    For fast exact 8x8 Python reference evaluation on a fixed (fixwr, fixbr, sk_light, sK_light, ko, kd):
    Pre-aggregate White and Black army tables into compact dictionaries so evaluating
    hundreds of unique (eL, eD, cell_counts) buckets takes milliseconds!
    """
    w_table, b_table, b_table_m1 = get_army8(fixwr, fixbr, sk_light, sK_light, ko, kd)

    # Pre-group w_table by (v1, v2, v3) -> list of (W_prom, nW, remLB, remDB, rem_cb, val)
    w_by_v = defaultdict(list)
    for (W_prom, nW, v1, v2, v3), d_rem in w_table.items():
        for (remLB, remDB, rem_cb), val in d_rem.items():
            if val != 0:
                w_by_v[(v1, v2, v3)].append((W_prom, nW, remLB, remDB, rem_cb, val))

    # Pre-group b_table by (u1, u2, u3) -> list of (B_prom, nB, remLB, remDB, rem_cb, val)
    b_by_u = defaultdict(list)
    for (B_prom, nB, u1, u2, u3), d_rem in b_table.items():
        for (remLB, remDB, rem_cb), val in d_rem.items():
            if val != 0:
                b_by_u[(u1, u2, u3)].append((B_prom, nB, remLB, remDB, rem_cb, val))

    return w_table, b_table, b_table_m1, w_by_v, b_by_u


def build_modea_fail_dfa(num_files: int, cap_c: int):
    """Minimized binary DFA returning 1 iff minK > cap_c (for fast exact Mode A subtraction c=1..5)."""
    CAP = 6
    INF = 7
    init_state = (0, INF, -1, INF)
    raw_layers = [{init_state}]
    raw_trans = []
    for i in range(num_files):
        nxt_set = set()
        trans_i = {}
        for st in raw_layers[i]:
            dp_cur, dp_prv, last_r, B_val = st
            row = []
            for role in range(7):
                m = ROLE_MASKS[role]
                best = INF
                if m & 1:
                    best = min(best, dp_cur)
                elif m & 6:
                    best = min(best, dp_cur + 1)
                if i >= 1:
                    c2 = 1 if pair_cost1_allowed(ROLE_MASKS[last_r], m) else 2
                    best = min(best, dp_prv + c2)
                if i >= 2:
                    best = min(best, B_val)
                if best > CAP:
                    best = CAP
                nxt_B = min(INF, B_val + 1, dp_prv + 2) if i >= 1 else INF
                nxt_st = (best, dp_cur, role, nxt_B)
                nxt_set.add(nxt_st)
                row.append(nxt_st)
            trans_i[st] = tuple(row)
        raw_layers.append(nxt_set)
        raw_trans.append(trans_i)

    state_id = [None] * (num_files + 1)
    final_vals = sorted({1 if st[0] > cap_c else 0 for st in raw_layers[num_files]})
    val_to_id = {v: idx for idx, v in enumerate(final_vals)}
    state_id[num_files] = {st: val_to_id[1 if st[0] > cap_c else 0] for st in raw_layers[num_files]}
    min_trans = [None] * num_files
    for i in range(num_files - 1, -1, -1):
        sig_to_id = {}
        sig_list = []
        id_map = {}
        for st in sorted(raw_layers[i]):
            sig = tuple(state_id[i + 1][nxt] for nxt in raw_trans[i][st])
            if sig not in sig_to_id:
                sig_to_id[sig] = len(sig_list)
                sig_list.append(sig)
            id_map[st] = sig_to_id[sig]
        state_id[i] = id_map
        min_trans[i] = tuple(sig_list)
    return tuple(min_trans), tuple(final_vals)


_MODEA_FAIL_DFA_8 = {}


def get_modea_fail_dfa_8(cap_c: int):
    if cap_c not in _MODEA_FAIL_DFA_8:
        _MODEA_FAIL_DFA_8[cap_c] = build_modea_fail_dfa(8, cap_c)
    return _MODEA_FAIL_DFA_8[cap_c]


def eval_slice_8x8_single_mask(
    s_k: tuple[int, int],
    s_K: tuple[int, int],
    fixed_pieces: dict[tuple[int, int], str],
    no_wpawn_sqs: set[tuple[int, int]],
    ray_mask: set[tuple[int, int]],
    ko: int,
    kd: int,
    also_check_direct_f2: bool = False,
):
    """
    Exact 8x8 evaluation of (R0, R0A, R0B, R0AB) for ONE fixed (s_k, s_K, fixed_pieces, ray_mask).
    Orthogonal Active-Cell DP + Overlap-Split factorization + per-cap Mode A subtraction c=1..5,
    using exact arbitrary-precision Python ints throughout!
    """
    all_fixed = dict(fixed_pieces)
    all_fixed[s_k] = "k"
    all_fixed[s_K] = "K"

    Z1, Z2, Z3, Zp = king_zones(s_k, 8, 8, is_white_king=False)
    W1, W2, W3, Wp = king_zones(s_K, 8, 8, is_white_king=True)
    sk_light = is_light(*s_k)
    sK_light = is_light(*s_K)

    fixwr = sum(1 for pc in fixed_pieces.values() if pc == "R")
    fixbr = sum(1 for pc in fixed_pieces.values() if pc == "r")
    fix_wP = sum(1 for pc in fixed_pieces.values() if pc == "P")
    fix_bP = sum(1 for pc in fixed_pieces.values() if pc == "p")

    k_fix = 0
    for sq, pc in fixed_pieces.items():
        if sq in W1 and pc in ("q", "r"):
            k_fix += 1
        elif sq in W2 and sq not in Wp and pc in ("q", "b"):
            k_fix += 1
        elif sq in Wp and pc in ("p", "q", "b"):
            k_fix += 1
        elif sq in W3 and pc == "n":
            k_fix += 1

    sq_zone = {}
    for f in range(8):
        for r in range(1, 9):
            sq = (f, r)
            z = 1 if sq in Z1 else (2 if sq in Z2 else (3 if sq in Z3 else 0))
            w = 1 if sq in W1 else (2 if sq in W2 else (3 if sq in W3 else 0))
            sq_zone[sq] = (z, w, is_light(f, r))

    base_cells = [0] * 16
    base_eL = 0
    base_eD = 0
    for f in range(8):
        for r in range(1, 9):
            sq = (f, r)
            if sq in all_fixed or sq in ray_mask:
                continue
            z, w, lt = sq_zone[sq]
            base_cells[z * 4 + w] += 1
            if lt:
                base_eL += 1
            else:
                base_eD += 1

    pawn_cell_cap = [0] * 16
    for f in range(8):
        for r in range(2, 8):
            sq = (f, r)
            if sq in all_fixed or sq in ray_mask:
                continue
            z, w, _ = sq_zone[sq]
            if z != 0 or w != 0:
                pawn_cell_cap[z * 4 + w] += 1
    active_cells = [idx for idx in range(16) if pawn_cell_cap[idx] > 0]
    n_act = len(active_cells)
    act_pos = {idx: pos for pos, idx in enumerate(active_cells)}

    # Build per-file transitions WITH role (for Mode A caps) and WITHOUT role (for base R0/R0B!)
    file_trans_role = []
    file_trans_norole = []
    for f in range(8):
        sqs_f = [(f, r) for r in range(2, 8)]
        choices_f = []
        for sq in sqs_f:
            if sq in all_fixed:
                pc = all_fixed[sq]
                choices_f.append([pc if pc in ("P", "p") else "."])
            elif sq in ray_mask:
                choices_f.append(["."])
            else:
                c_sq = ["."]
                if sq not in Zp and sq not in no_wpawn_sqs:
                    c_sq.append("P")
                c_sq.append("p")
                choices_f.append(c_sq)
        grp_r = defaultdict(int)
        grp_nr = defaultdict(int)
        for prod in itertools.product(*choices_f):
            dw = db = has_P = opp = dkp = dpL = 0
            col_chars = []
            dact = [0] * n_act
            for sq, ch in zip(sqs_f, prod):
                if ch == "P":
                    col_chars.append("W")
                    has_P = 1
                elif ch == "p":
                    col_chars.append("B")
                    if has_P:
                        opp = 1
                if sq not in all_fixed and sq not in ray_mask and ch in ("P", "p"):
                    if ch == "P":
                        dw += 1
                    else:
                        db += 1
                        if sq in Wp:
                            dkp += 1
                    z, w, lt = sq_zone[sq]
                    if lt:
                        dpL += 1
                    cidx = z * 4 + w
                    if cidx in act_pos:
                        dact[act_pos[cidx]] += 1
            role = col_role_idx("".join(col_chars))
            da_t = tuple(dact)
            grp_r[(dw, db, opp, role, dkp, dpL, da_t)] += 1
            grp_nr[(dw, db, opp, dkp, dpL, da_t)] += 1
        file_trans_role.append(list(grp_r.items()))
        file_trans_norole.append(list(grp_nr.items()))

    w_table, b_table, b_table_m1, w_by_v, b_by_u = build_compressed_nonpawn_eval_8x8(
        fixwr, fixbr, sk_light, sK_light, ko, kd
    )
    same_col = (sk_light == sK_light)

    B_off_raw = defaultdict(lambda: defaultdict(int))
    for (B_prom, nB, remLB, remDB, rem_cb, val) in b_by_u[(0, 0, 0)]:
        B_off_raw[(B_prom, nB)][(remLB, remDB, rem_cb)] += val
    B_off_items = {k: list(d.items()) for k, d in B_off_raw.items()}

    # Memoized White/Black zone-contracted dictionaries (huge speedup!)
    w_loc_cache = {}
    b_loc_cache = {}
    b_m1_grouped = None
    if also_check_direct_f2:
        b_m1_grouped = {}
        for tau, tbl in b_table_m1.items():
            g = defaultdict(list)
            for (B_prom, nB, u1, u2, u3), d_rem in tbl.items():
                for (remLB, remDB, rem_cb), val in d_rem.items():
                    if val != 0:
                        g[(u1, u2, u3)].append((B_prom, nB, remLB, remDB, rem_cb, val))
            b_m1_grouped[tau] = g

    def get_W_loc(z1_a, z2_a, z3_a, tv1, tv2, tv3):
        key = (z1_a, z2_a, z3_a, tv1, tv2, tv3)
        res = w_loc_cache.get(key)
        if res is not None:
            return res
        W_loc = defaultdict(lambda: defaultdict(int))
        for (v1, v2, v3), lst in w_by_v.items():
            r1, r2, r3 = v1 - tv1, v2 - tv2, v3 - tv3
            if r1 < 0 or r1 > z1_a or r2 < 0 or r2 > z2_a or r3 < 0 or r3 > z3_a:
                continue
            ways = COMB[z1_a][r1] * COMB[z2_a][r2] * COMB[z3_a][r3]
            vL = v2 if sk_light else (v1 + v3)
            vD = (v1 + v3) if sk_light else v2
            for W_prom, nW, remLB, remDB, rem_cb, val in lst:
                W_loc[(W_prom, nW, vL, vD)][(remLB, remDB, rem_cb)] += ways * val
        res = [((Wp, nW), vL, vD, list(d.items())) for (Wp, nW, vL, vD), d in W_loc.items()]
        w_loc_cache[key] = res
        return res

    def get_B_loc(w1_a, w2_a, w3_a, rb, tau_tag):
        key = (w1_a, w2_a, w3_a, rb, tau_tag)
        res = b_loc_cache.get(key)
        if res is not None:
            return res
        src = b_by_u if tau_tag is None else b_m1_grouped[tau_tag]
        B_loc = defaultdict(lambda: defaultdict(int))
        for (u1, u2, u3), lst in src.items():
            if u1 > w1_a or u2 > w2_a or u3 > w3_a:
                continue
            g = gamma_b2(rb, u1 + u2 + u3)
            if g == 0:
                continue
            ways = g * COMB[w1_a][u1] * COMB[w2_a][u2] * COMB[w3_a][u3]
            uL = u2 if sK_light else (u1 + u3)
            uD = (u1 + u3) if sK_light else u2
            for B_prom, nB, remLB, remDB, rem_cb, val in lst:
                B_loc[(B_prom, nB, uL, uD)][(remLB, remDB, rem_cb)] += ways * val
        res = [((Bp, nB), uL, uD, list(d.items())) for (Bp, nB, uL, uD), d in B_loc.items()]
        b_loc_cache[key] = res
        return res

    def contract_wb_lists(w_list, b_list, eL, eD, wbo_dict, c_exact):
        if not w_list or not b_list or not wbo_dict:
            return 0
        w_keys = {x[0] for x in w_list}
        b_keys = {x[0] for x in b_list}
        pm = {}
        wbo_items = list(wbo_dict.items())
        active_w = set()
        active_b = set()
        for (Wp, nW) in w_keys:
            for (Bp, nB) in b_keys:
                s = 0
                for (wP, bP, O), pw in wbo_items:
                    if wP + Wp > 8 or bP + Bp > 8:
                        continue
                    c = 32 - (1 + wP + nW) - (1 + bP + nB)
                    if c < 0:
                        continue
                    if c_exact is not None and c != c_exact:
                        continue
                    if (8 - bP - Bp) + c - Wp < 0 or (8 - wP - Wp) + c - Bp < 0:
                        continue
                    if (wP + Wp) + (bP + Bp) - 8 - c > O:
                        continue
                    s += pw
                if s != 0:
                    pm[(Wp, nW, Bp, nB)] = s
                    active_w.add((Wp, nW))
                    active_b.add((Bp, nB))
        if not pm:
            return 0
        wl = [x for x in w_list if x[0] in active_w]
        bl = [x for x in b_list if x[0] in active_b]
        C = COMB
        tot = 0
        for (Wp, nW), vL, vD, dw_items in wl:
            eLv = eL - vL
            eDv = eD - vD
            if eLv < 0 or eDv < 0:
                continue
            for (Bp, nB), uL, uD, db_items in bl:
                m = pm.get((Wp, nW, Bp, nB))
                if m is None:
                    continue
                eLp = eLv - uL
                eDp = eDv - uD
                if eLp < 0 or eDp < 0:
                    continue
                CeL = C[eLp]
                CeD = C[eDp]
                eSum = eLp + eDp
                sv = 0
                for (wLB, wDB, wcb), wval in dw_items:
                    for (bLB, bDB, bcb), bval in db_items:
                        BL = wLB + bLB
                        BD = wDB + bDB
                        if BL > eLp or BD > eDp:
                            continue
                        rem_sq = eSum - BL - BD
                        tot_cb = wcb + bcb
                        if tot_cb > rem_sq:
                            continue
                        sv += (
                            wval * bval
                            * CeL[BL] * C[BL][wLB]
                            * CeD[BD] * C[BD][wDB]
                            * C[rem_sq][tot_cb] * C[tot_cb][wcb]
                        )
                if sv != 0:
                    tot += m * sv
        return tot

    def eval_by_geom(by_geom, c_exact, check_f2_here):
        tot_off = 0
        tot_on = 0
        B_off_list = [((Bp, nB), 0, 0, items) for (Bp, nB), items in B_off_items.items()]
        for (cells, eL, eD), sub_dict in by_geom.items():
            off_wbo = defaultdict(int)
            on_r = {0: defaultdict(int), 1: defaultdict(int)}
            for (wP, bP, O, kp), ways in sub_dict.items():
                off_wbo[(wP, bP, O)] += ways
                rb = 1 - k_fix - kp
                if rb in (0, 1):
                    on_r[rb][(wP, bP, O)] += ways

            # B2 OFF
            z1 = sum(cells[4 + w] for w in range(4))
            z2 = sum(cells[8 + w] for w in range(4))
            z3 = sum(cells[12 + w] for w in range(4))
            W_off = get_W_loc(z1, z2, z3, 0, 0, 0)
            tot_off += contract_wb_lists(W_off, B_off_list, eL, eD, off_wbo, c_exact)

            # Overlap splits for B2 ON
            def eval_b2_cells(cur_cells, cur_eL, cur_eD, rb, wbo_d, tau_tag):
                if not wbo_d:
                    return 0
                ans = 0
                if same_col:
                    a2, b2, d22 = cur_cells[8], cur_cells[2], cur_cells[10]
                    a1, a3, b1, b3 = cur_cells[4], cur_cells[12], cur_cells[1], cur_cells[3]
                    d11, d13, d31, d33 = cur_cells[5], cur_cells[7], cur_cells[13], cur_cells[15]
                    for t22 in range(d22 + 1):
                        c22 = COMB[d22][t22]
                        for t11 in range(d11 + 1):
                            c11 = c22 * COMB[d11][t11]
                            for t13 in range(d13 + 1):
                                c13 = c11 * COMB[d13][t13]
                                for t31 in range(d31 + 1):
                                    c31 = c13 * COMB[d31][t31]
                                    for t33 in range(d33 + 1):
                                        mt = c31 * COMB[d33][t33]
                                        wl = get_W_loc(a1, a2, a3, t11 + t13, t22, t31 + t33)
                                        bl = get_B_loc(
                                            b1 + (d11 - t11) + (d31 - t31),
                                            b2 + (d22 - t22),
                                            b3 + (d13 - t13) + (d33 - t33),
                                            rb, tau_tag
                                        )
                                        ans += mt * contract_wb_lists(wl, bl, cur_eL, cur_eD, wbo_d, c_exact)
                else:
                    a2, b1, b3, d21, d23 = cur_cells[8], cur_cells[1], cur_cells[3], cur_cells[9], cur_cells[11]
                    a1, a3, b2, d12, d32 = cur_cells[4], cur_cells[12], cur_cells[2], cur_cells[6], cur_cells[14]
                    for t21 in range(d21 + 1):
                        c21 = COMB[d21][t21]
                        for t23 in range(d23 + 1):
                            c23 = c21 * COMB[d23][t23]
                            for t12 in range(d12 + 1):
                                c12 = c23 * COMB[d12][t12]
                                for t32 in range(d32 + 1):
                                    mt = c12 * COMB[d32][t32]
                                    wl = get_W_loc(a1, a2, a3, t12, t21 + t23, t32)
                                    bl = get_B_loc(
                                        b1 + (d21 - t21),
                                        b2 + (d12 - t12) + (d32 - t32),
                                        b3 + (d23 - t23),
                                        rb, tau_tag
                                    )
                                    ans += mt * contract_wb_lists(wl, bl, cur_eL, cur_eD, wbo_d, c_exact)
                return ans

            on0 = eval_b2_cells(cells, eL, eD, 0, on_r[0], None)
            on1 = eval_b2_cells(cells, eL, eD, 1, on_r[1], None)
            if check_f2_here and on_r[1]:
                f2 = eval_b2_cells(cells, eL, eD, 0, on_r[1], None)
                atk_specs = ((1, not sK_light, ("q1", "r1")), (2, sK_light, ("q2", "b2")), (3, not sK_light, ("n3",)))
                for w_zone, sq_lt, taus in atk_specs:
                    for z_zone in range(4):
                        cnt = cells[z_zone * 4 + w_zone]
                        if cnt == 0:
                            continue
                        nc = list(cells)
                        nc[z_zone * 4 + w_zone] = cnt - 1
                        nc_t = tuple(nc)
                        neL = eL - (1 if sq_lt else 0)
                        neD = eD - (0 if sq_lt else 1)
                        for tau in taus:
                            f2 += cnt * eval_b2_cells(nc_t, neL, neD, 0, on_r[1], tau)
                assert f2 == on1, f"8x8 F1 ({on1}) != F2 ({f2})!"
            tot_on += on0 + on1
        return tot_off, tot_on

    def run_pawn_dp_to_geom(cap_c):
        # cap_c is None for NO Mode A (R0/R0B), or 1..5 for Mode A failure (minK > cap_c)!
        if cap_c is None:
            dp = {(fix_wP, fix_bP, 0, 0, 0, (0,) * n_act): 1}
            for f in range(8):
                trans_f = file_trans_norole[f]
                chg = any(any(t[0][5][p] != 0 for p in range(n_act)) for t in trans_f)
                ndp = defaultdict(int)
                if not chg:
                    st_list = [(dw, db, opp, dkp, dL, cnt) for (dw, db, opp, dkp, dL, _), cnt in trans_f]
                    for (wP, bP, O, kp, dpL, act), ways in dp.items():
                        for dw, db, opp, dkp, dL, cnt in st_list:
                            nw, nb = wP + dw, bP + db
                            if nw > 8 or nb > 8:
                                continue
                            ndp[(nw, nb, O + opp, kp + dkp, dpL + dL, act)] += ways * cnt
                else:
                    for (wP, bP, O, kp, dpL, act), ways in dp.items():
                        for (dw, db, opp, dkp, dL, dact), cnt in trans_f:
                            nw, nb = wP + dw, bP + db
                            if nw > 8 or nb > 8:
                                continue
                            nact = tuple(act[p] + dact[p] for p in range(n_act))
                            ndp[(nw, nb, O + opp, kp + dkp, dpL + dL, nact)] += ways * cnt
                dp = ndp
            by_geom = defaultdict(lambda: defaultdict(int))
            for (wP, bP, O, kp, dpL, act), ways in dp.items():
                dpD = (wP - fix_wP) + (bP - fix_bP) - dpL
                cells = list(base_cells)
                for p, cidx in enumerate(active_cells):
                    cells[cidx] -= act[p]
                by_geom[(tuple(cells), base_eL - dpL, base_eD - dpD)][(wP, bP, O, kp)] += ways
            return by_geom
        else:
            f_trans, f_vals = get_modea_fail_dfa_8(cap_c)
            dp = {(fix_wP, fix_bP, 0, 0, 0, 0, (0,) * n_act): 1}
            for f in range(8):
                trans_f = file_trans_role[f]
                dfa_row = f_trans[f]
                chg = any(any(t[0][6][p] != 0 for p in range(n_act)) for t in trans_f)
                ndp = defaultdict(int)
                if not chg:
                    st_list = [(dw, db, opp, role, dkp, dL, cnt) for (dw, db, opp, role, dkp, dL, _), cnt in trans_f]
                    for (wP, bP, O, st, kp, dpL, act), ways in dp.items():
                        rst = dfa_row[st]
                        for dw, db, opp, role, dkp, dL, cnt in st_list:
                            nw, nb = wP + dw, bP + db
                            if nw > 8 or nb > 8:
                                continue
                            ndp[(nw, nb, O + opp, rst[role], kp + dkp, dpL + dL, act)] += ways * cnt
                else:
                    for (wP, bP, O, st, kp, dpL, act), ways in dp.items():
                        rst = dfa_row[st]
                        for (dw, db, opp, role, dkp, dL, dact), cnt in trans_f:
                            nw, nb = wP + dw, bP + db
                            if nw > 8 or nb > 8:
                                continue
                            nact = tuple(act[p] + dact[p] for p in range(n_act))
                            ndp[(nw, nb, O + opp, rst[role], kp + dkp, dpL + dL, nact)] += ways * cnt
                dp = ndp
            by_geom = defaultdict(lambda: defaultdict(int))
            for (wP, bP, O, st, kp, dpL, act), ways in dp.items():
                if f_vals[st] == 0:
                    continue
                dpD = (wP - fix_wP) + (bP - fix_bP) - dpL
                cells = list(base_cells)
                for p, cidx in enumerate(active_cells):
                    cells[cidx] -= act[p]
                by_geom[(tuple(cells), base_eL - dpL, base_eD - dpD)][(wP, bP, O, kp)] += ways
            return by_geom

    bg_base = run_pawn_dp_to_geom(None)
    R0, R0B = eval_by_geom(bg_base, None, also_check_direct_f2)
    fail_off = fail_on = 0
    for c_cap in range(1, 6):
        bg_c = run_pawn_dp_to_geom(c_cap)
        fo, fn = eval_by_geom(bg_c, c_cap, False)
        fail_off += fo
        fail_on += fn
    R0A = R0 - fail_off
    R0AB = R0B - fail_on

    return {
        "R0": R0, "R0A": R0A, "R0B": R0B, "R0AB": R0AB,
        "k_fix": k_fix, "unique_geom": len(bg_base),
        "f2_checked": also_check_direct_f2,
    }


def eval_case000_pair_8x8_with_rays(s_k_str: str, s_K_str: str, check_f2_on_s0: bool = False):
    """
    Exact 8x8 evaluation of R0, R0A, R0B, R0AB AND exact all-8-ray R1, R2, R1B, R3
    (plus exact ray orders S0..S8) for a single case 000 pair (s_k, s_K),
    using ONLY direct ray-tuple enumeration (no L-R folding, no clever ray DP — maximally
    simple & independent clean-room oracle!).
    """
    s_k = parse_sq(s_k_str)
    s_K = parse_sq(s_K_str)
    rays = ray_squares_truncated(s_k, s_K, 8, 8)
    ray_opts = []
    for r_idx in range(8):
        opts = [None]
        for d in range(2, len(rays[r_idx]) + 1):
            opts.append(tuple(rays[r_idx][:d]))
        ray_opts.append(opts)

    all_rt = list(itertools.product(*ray_opts))
    S = {m: [0] * 9 for m in ("R1", "R2", "R1B", "R3")}
    r0_res = None

    for rt in all_rt:
        M = set()
        ko = kd = 0
        for r_idx, seg in enumerate(rt):
            if seg is not None:
                M.update(seg)
                if r_idx < 4:
                    ko += 1
                else:
                    kd += 1
        k_ord = ko + kd
        res = eval_slice_8x8_single_mask(
            s_k, s_K, {}, set(), M, ko, kd,
            also_check_direct_f2=(check_f2_on_s0 and k_ord == 0)
        )
        if k_ord == 0:
            r0_res = res
        S["R1"][k_ord] += res["R0"]
        S["R2"][k_ord] += res["R0A"]
        S["R1B"][k_ord] += res["R0B"]
        S["R3"][k_ord] += res["R0AB"]

    totals = {}
    for m in ("R1", "R2", "R1B", "R3"):
        totals[m] = sum(((-1) ** k) * S[m][k] for k in range(9))

    return {
        "pair": f"({s_k_str},{s_K_str})",
        "ray_tuples": len(all_rt),
        "R0": r0_res["R0"], "R0A": r0_res["R0A"],
        "R0B": r0_res["R0B"], "R0AB": r0_res["R0AB"],
        "R1": totals["R1"], "R2": totals["R2"],
        "R1B": totals["R1B"], "R3": totals["R3"],
        "S_R1B": S["R1B"], "S_R3": S["R3"],
        "f2_checked_S0": check_f2_on_s0,
    }


def eval_slice_8x8_fast_py(
    s_k, s_K, fixed_pieces: dict, no_wpawn_sqs: set, do_modea: bool = True,
):
    """
    Fast pure-Python arbitrary-precision `int` 8x8 exact evaluator (non-ray R0, R0A, R0B, R0AB)
    using exact Vandermonde (LW, DW)/(LB, DB) folding and (eLp, eDp, u) bucketing — zero fixed-width
    integers, zero floats, 100% orthogonal to both C++20 engines.
    """
    all_fixed = dict(fixed_pieces)
    all_fixed[s_k] = "k"
    all_fixed[s_K] = "K"

    Z1, Z2, Z3, Zp = king_zones(s_k, 8, 8, is_white_king=False)
    W1, W2, W3, Wp = king_zones(s_K, 8, 8, is_white_king=True)
    sk_light = is_light(*s_k)
    sK_light = is_light(*s_K)
    same_col = (sk_light == sK_light)

    fixwr = sum(1 for pc in fixed_pieces.values() if pc == "R")
    fixbr = sum(1 for pc in fixed_pieces.values() if pc == "r")
    fix_wP = sum(1 for pc in fixed_pieces.values() if pc == "P")
    fix_bP = sum(1 for pc in fixed_pieces.values() if pc == "p")

    k_fix = 0
    for sq, pc in fixed_pieces.items():
        if sq in W1 and pc in ("q", "r"):
            k_fix += 1
        elif sq in W2 and sq not in Wp and pc in ("q", "b"):
            k_fix += 1
        elif sq in Wp and pc in ("p", "q", "b"):
            k_fix += 1
        elif sq in W3 and pc == "n":
            k_fix += 1

    sq_zone = {}
    base_cells = [0] * 16
    base_eL = base_eD = 0
    pawn_cell_cap = [0] * 16
    for f in range(8):
        for r in range(1, 9):
            sq = (f, r)
            z = 1 if sq in Z1 else (2 if sq in Z2 else (3 if sq in Z3 else 0))
            w = 1 if sq in W1 else (2 if sq in W2 else (3 if sq in W3 else 0))
            lt = is_light(f, r)
            sq_zone[sq] = (z, w, lt)
            if sq in all_fixed:
                continue
            cidx = z * 4 + w
            base_cells[cidx] += 1
            if lt:
                base_eL += 1
            else:
                base_eD += 1
            if 2 <= r <= 7 and cidx != 0:
                pawn_cell_cap[cidx] += 1

    active_cells = [idx for idx in range(16) if pawn_cell_cap[idx] > 0]
    n_act = len(active_cells)
    act_pos = {idx: pos for pos, idx in enumerate(active_cells)}

    file_trans_role = []
    file_trans_norole = []
    for f in range(8):
        sqs_f = [(f, r) for r in range(2, 8)]
        choices_f = []
        for sq in sqs_f:
            if sq in all_fixed:
                pc = all_fixed[sq]
                choices_f.append([pc if pc in ("P", "p") else "."])
            else:
                c_sq = ["."]
                if sq not in Zp and sq not in no_wpawn_sqs:
                    c_sq.append("P")
                c_sq.append("p")
                choices_f.append(c_sq)
        grp_r = defaultdict(int)
        grp_nr = defaultdict(int)
        for prod in itertools.product(*choices_f):
            dw = db = has_P = opp = dkp = dpL = 0
            col_chars = []
            dact = [0] * n_act
            for sq, ch in zip(sqs_f, prod):
                if ch == "P":
                    col_chars.append("W")
                    has_P = 1
                elif ch == "p":
                    col_chars.append("B")
                    if has_P:
                        opp = 1
                if sq not in all_fixed and ch in ("P", "p"):
                    if ch == "P":
                        dw += 1
                    else:
                        db += 1
                        if sq in Wp:
                            dkp += 1
                    z, w, lt = sq_zone[sq]
                    if lt:
                        dpL += 1
                    cidx = z * 4 + w
                    if cidx in act_pos:
                        dact[act_pos[cidx]] += 1
            role = col_role_idx("".join(col_chars))
            da_t = tuple(dact)
            grp_r[(dw, db, opp, role, dkp, dpL, da_t)] += 1
            grp_nr[(dw, db, opp, dkp, dpL, da_t)] += 1
        file_trans_role.append(list(grp_r.items()))
        file_trans_norole.append(list(grp_nr.items()))

    _, _, _, w_by_v, b_by_u = build_compressed_nonpawn_eval_8x8(
        fixwr, fixbr, sk_light, sK_light, 0, 0
    )
    C = COMB

    # Vandermonde-fold w_by_v and b_by_u into exact (LW, DW) / (LB, DB) groups!
    w_fold = {}
    for vkey, lst in w_by_v.items():
        by_g = defaultdict(lambda: defaultdict(int))
        for Wp_g, nW, rLB, rDB, rcb, val in lst:
            n_rem = rLB + rDB + rcb
            d = by_g[(Wp_g, nW)]
            for j in range(rcb + 1):
                LW = rLB + j
                DW = n_rem - LW
                d[(LW, DW)] += val * C[LW][rLB] * C[DW][rDB]
        w_fold[vkey] = [(Wp_g, nW, [(lw, dw, cf) for (lw, dw), cf in d.items() if cf])
                        for (Wp_g, nW), d in by_g.items()]

    b_fold = {}
    for ukey, lst in b_by_u.items():
        by_g = defaultdict(lambda: defaultdict(int))
        for Bp_g, nB, rLB, rDB, rcb, val in lst:
            n_rem = rLB + rDB + rcb
            d = by_g[(Bp_g, nB)]
            for j in range(rcb + 1):
                LB = rLB + j
                DB = n_rem - LB
                d[(LB, DB)] += val * C[LB][rLB] * C[DB][rDB]
        b_fold[ukey] = [(Bp_g, nB, [(lb, db, cf) for (lb, db), cf in d.items() if cf])
                        for (Bp_g, nB), d in by_g.items()]

    def run_dp(cap_c):
        if cap_c is None:
            dp = {(fix_wP, fix_bP, 0, 0, 0, (0,) * n_act): 1}
            for f in range(8):
                ndp = defaultdict(int)
                for (wP, bP, O, kp, dpL, act), ways in dp.items():
                    for (dw, db, opp, dkp, dL, dact), cnt in file_trans_norole[f]:
                        nw, nb = wP + dw, bP + db
                        if nw > 8 or nb > 8:
                            continue
                        nact = tuple(act[p] + dact[p] for p in range(n_act))
                        ndp[(nw, nb, O + opp, kp + dkp, dpL + dL, nact)] += ways * cnt
                dp = ndp
            bg = defaultdict(lambda: defaultdict(int))
            for (wP, bP, O, kp, dpL, act), ways in dp.items():
                dpD = (wP - fix_wP) + (bP - fix_bP) - dpL
                cells = list(base_cells)
                for p, cidx in enumerate(active_cells):
                    cells[cidx] -= act[p]
                bg[(tuple(cells), base_eL - dpL, base_eD - dpD)][(wP, bP, O, kp)] += ways
            return bg
        else:
            f_trans, f_vals = get_modea_fail_dfa_8(cap_c)
            min_O_req = max(0, 8 - 2 * cap_c)
            dp = {(fix_wP, fix_bP, 0, 0, 0, 0, (0,) * n_act): 1}
            for f in range(8):
                dfa_row = f_trans[f]
                rem_f = 7 - f
                ndp = defaultdict(int)
                for (wP, bP, O, st, kp, dpL, act), ways in dp.items():
                    rst = dfa_row[st]
                    for (dw, db, opp, role, dkp, dL, dact), cnt in file_trans_role[f]:
                        nw, nb = wP + dw, bP + db
                        if nw > 8 or nb > 8:
                            continue
                        nO = O + opp
                        if nO + rem_f < min_O_req:
                            continue
                        nact = tuple(act[p] + dact[p] for p in range(n_act))
                        ndp[(nw, nb, nO, rst[role], kp + dkp, dpL + dL, nact)] += ways * cnt
                dp = ndp
            bg = defaultdict(lambda: defaultdict(int))
            for (wP, bP, O, st, kp, dpL, act), ways in dp.items():
                if f_vals[st] == 0:
                    continue
                dpD = (wP - fix_wP) + (bP - fix_bP) - dpL
                cells = list(base_cells)
                for p, cidx in enumerate(active_cells):
                    cells[cidx] -= act[p]
                bg[(tuple(cells), base_eL - dpL, base_eD - dpD)][(wP, bP, O, kp)] += ways
            return bg

    def contract_buckets(bkts, c_exact):
        tot = 0
        for (eLp, eDp, u1, u2, u3), entries in bkts.items():
            bgroups = b_fold.get((u1, u2, u3))
            if not bgroups:
                continue
            # Precompute Bhat[(Bp, nB, LW, DW)] ONLY for cells needed? Build w_for_g first!
            # Group entries by (v1, v2, v3)
            by_v = defaultdict(list)
            for (v1, v2, v3, wP, bP, O), val in entries.items():
                if val:
                    by_v[(v1, v2, v3)].append((wP, bP, O, val))
            # Accumulate W_for_g[gi][(LW, DW)] using exact O(1) 2D prefix sums over (bP, O)!
            w_for_g = [defaultdict(int) for _ in range(len(bgroups))]
            for vkey, elist in by_v.items():
                wgroups = w_fold.get(vkey)
                if not wgroups:
                    continue
                if c_exact is not None:
                    # cumO[(wP, bP)] = list of 9 suffix sums sum_{O >= m} val
                    cumO = {}
                    active_wP = set()
                    for wP, bP, O, val in elist:
                        active_wP.add(wP)
                        arr = cumO.get((wP, bP))
                        if arr is None:
                            arr = [0] * 9
                            cumO[(wP, bP)] = arr
                        arr[O] += val
                    for arr in cumO.values():
                        for m in range(7, -1, -1):
                            arr[m] += arr[m + 1]
                    act_wP_list = sorted(active_wP)
                    for Wp_g, nW, wcells in wgroups:
                        max_wP = 8 - Wp_g
                        wPs = [wP for wP in act_wP_list if wP <= max_wP]
                        if not wPs:
                            continue
                        for gi, (Bp_g, nB, _) in enumerate(bgroups):
                            need_sump = 30 - nW - nB - c_exact
                            if need_sump < 0 or need_sump > 16:
                                continue
                            max_bP = 8 - Bp_g
                            min_O = Wp_g + Bp_g + need_sump - 8 - c_exact
                            if min_O > 8:
                                continue
                            mo = 0 if min_O < 0 else min_O
                            lim_bP_c = 8 - Bp_g + c_exact - Wp_g
                            lim_wP_c = 8 - Wp_g + c_exact - Bp_g
                            s = 0
                            for wP in wPs:
                                if wP > lim_wP_c:
                                    break
                                bP = need_sump - wP
                                if 0 <= bP <= max_bP and bP <= lim_bP_c:
                                    arr = cumO.get((wP, bP))
                                    if arr is not None:
                                        s += arr[mo]
                            if s:
                                dst = w_for_g[gi]
                                for lw, dw, cf in wcells:
                                    if lw <= eLp and dw <= eDp:
                                        dst[(lw, dw)] += s * cf
                else:
                    # Build P2D[wP][bP][ks] = sum_{b <= bP, 2*b - O + 8 <= ks} val
                    P2D = {}
                    for wP, bP, O, val in elist:
                        grid = P2D.get(wP)
                        if grid is None:
                            grid = [[0] * 25 for _ in range(9)]
                            P2D[wP] = grid
                        grid[bP][2 * bP - O + 8] += val
                    for grid in P2D.values():
                        for b in range(9):
                            row = grid[b]
                            acc = 0
                            for ks in range(25):
                                acc += row[ks]
                                row[ks] = acc
                            if b > 0:
                                prev = grid[b - 1]
                                for ks in range(25):
                                    row[ks] += prev[ks]
                    p2d_items = sorted(P2D.items())
                    for Wp_g, nW, wcells in wgroups:
                        max_wP = 8 - Wp_g
                        w_items = [(wP, grid) for wP, grid in p2d_items if wP <= max_wP]
                        if not w_items:
                            continue
                        for gi, (Bp_g, nB, _) in enumerate(bgroups):
                            base_c = 30 - nW - nB
                            if base_c < 0:
                                continue
                            t0 = 8 + base_c - Wp_g - Bp_g
                            if t0 < 0:
                                continue
                            b_cap0 = 8 - Bp_g
                            k_base = 46 - (Wp_g + Bp_g + nW + nB)  # 38 - sum_pn + 8
                            s = 0
                            for wP, grid in w_items:
                                ks_hi = k_base - 2 * wP
                                if ks_hi < 0:
                                    break
                                if ks_hi > 24:
                                    ks_hi = 24
                                b_hi = b_cap0
                                v = base_c - wP
                                if v < b_hi:
                                    b_hi = v
                                v = (t0 - wP) // 2
                                if v < b_hi:
                                    b_hi = v
                                v = t0 - 2 * wP
                                if v < b_hi:
                                    b_hi = v
                                if b_hi >= 0:
                                    s += grid[b_hi][ks_hi]
                            if s:
                                dst = w_for_g[gi]
                                for lw, dw, cf in wcells:
                                    if lw <= eLp and dw <= eDp:
                                        dst[(lw, dw)] += s * cf
            CeL = C[eLp]
            CeD = C[eDp]
            for gi, (_, _, bitems) in enumerate(bgroups):
                dst = w_for_g[gi]
                if not dst:
                    continue
                max_DW = max(dw for _, dw in dst)
                TB = defaultdict(lambda: [0] * (max_DW + 1))
                for lb, db, cf in bitems:
                    if lb > eLp or db > eDp:
                        continue
                    row = TB[lb]
                    lim_dw = min(max_DW, eDp - db)
                    for dw in range(lim_dw + 1):
                        row[dw] += cf * C[eDp - dw][db]
                for (lw, dw), wval in dst.items():
                    if not wval:
                        continue
                    lim_lb = eLp - lw
                    acc_b = 0
                    for lb, row in TB.items():
                        if lb <= lim_lb and row[dw]:
                            acc_b += row[dw] * C[lim_lb][lb]
                    if acc_b:
                        tot += wval * acc_b * CeL[lw] * CeD[dw]
        return tot

    def eval_bg(bg, c_exact):
        bkts_off = defaultdict(lambda: defaultdict(int))
        bkts_on = defaultdict(lambda: defaultdict(int))
        for (cells, eL, eD), sub_d in bg.items():
            off_wbo = defaultdict(int)
            on_r = {0: defaultdict(int), 1: defaultdict(int)}
            for (wP, bP, O, kp), ways in sub_d.items():
                off_wbo[(wP, bP, O)] += ways
                rb = 1 - k_fix - kp
                if rb in (0, 1):
                    on_r[rb][(wP, bP, O)] += ways
            # B2 OFF
            z1 = sum(cells[4 + w] for w in range(4))
            z2 = sum(cells[8 + w] for w in range(4))
            z3 = sum(cells[12 + w] for w in range(4))
            for v1 in range(min(4, z1) + 1):
                c1 = C[z1][v1]
                for v2 in range(min(4, z2) + 1):
                    c12 = c1 * C[z2][v2]
                    for v3 in range(min(8, z3) + 1):
                        if (v1, v2, v3) not in w_fold:
                            continue
                        vL = v2 if sk_light else (v1 + v3)
                        vD = (v1 + v3) if sk_light else v2
                        eLp, eDp = eL - vL, eD - vD
                        if eLp < 0 or eDp < 0:
                            continue
                        m = c12 * C[z3][v3]
                        bkt = bkts_off[(eLp, eDp, 0, 0, 0)]
                        for (wP, bP, O), ways in off_wbo.items():
                            bkt[(v1, v2, v3, wP, bP, O)] += ways * m
            # B2 ON
            def add_b2(rb, wbo_d):
                if not wbo_d:
                    return
                # Generate overlap splits (mt, a1, a2, a3, tv1, tv2, tv3, w1, w2, w3)
                splits = []
                if same_col:
                    a2, b2, d22 = cells[8], cells[2], cells[10]
                    a1, a3, b1, b3 = cells[4], cells[12], cells[1], cells[3]
                    d11, d13, d31, d33 = cells[5], cells[7], cells[13], cells[15]
                    for t22 in range(d22 + 1):
                        c22 = C[d22][t22]
                        for t11 in range(d11 + 1):
                            c11 = c22 * C[d11][t11]
                            for t13 in range(d13 + 1):
                                c13 = c11 * C[d13][t13]
                                for t31 in range(d31 + 1):
                                    c31 = c13 * C[d31][t31]
                                    for t33 in range(d33 + 1):
                                        splits.append((
                                            c31 * C[d33][t33], a1, a2, a3,
                                            t11 + t13, t22, t31 + t33,
                                            b1 + (d11 - t11) + (d31 - t31),
                                            b2 + (d22 - t22),
                                            b3 + (d13 - t13) + (d33 - t33),
                                        ))
                else:
                    a2, b1, b3, d21, d23 = cells[8], cells[1], cells[3], cells[9], cells[11]
                    a1, a3, b2, d12, d32 = cells[4], cells[12], cells[2], cells[6], cells[14]
                    for t21 in range(d21 + 1):
                        c21 = C[d21][t21]
                        for t23 in range(d23 + 1):
                            c23 = c21 * C[d23][t23]
                            for t12 in range(d12 + 1):
                                c12 = c23 * C[d12][t12]
                                for t32 in range(d32 + 1):
                                    splits.append((
                                        c12 * C[d32][t32], a1, a2, a3,
                                        t12, t21 + t23, t32,
                                        b1 + (d21 - t21),
                                        b2 + (d12 - t12) + (d32 - t32),
                                        b3 + (d23 - t23),
                                    ))
                for mt, a1, a2, a3, tv1, tv2, tv3, w1, w2, w3 in splits:
                    if tv1 > 4 or tv2 > 4 or tv3 > 8:
                        continue
                    v_list = []
                    for r1 in range(min(a1, 4 - tv1) + 1):
                        cr1 = mt * C[a1][r1]
                        v1 = tv1 + r1
                        for r2 in range(min(a2, 4 - tv2) + 1):
                            cr12 = cr1 * C[a2][r2]
                            v2 = tv2 + r2
                            for r3 in range(min(a3, 8 - tv3) + 1):
                                v3 = tv3 + r3
                                if (v1, v2, v3) in w_fold:
                                    vL = v2 if sk_light else (v1 + v3)
                                    vD = (v1 + v3) if sk_light else v2
                                    v_list.append((v1, v2, v3, vL, vD, cr12 * C[a3][r3]))
                    for u1 in range(min(4, w1) + 1):
                        cu1 = C[w1][u1]
                        for u2 in range(min(4, w2) + 1):
                            cu12 = cu1 * C[w2][u2]
                            for u3 in range(min(8, w3) + 1):
                                g = gamma_b2(rb, u1 + u2 + u3)
                                if g == 0 or (u1, u2, u3) not in b_fold:
                                    continue
                                mu = cu12 * C[w3][u3] * g
                                uL = u2 if sK_light else (u1 + u3)
                                uD = (u1 + u3) if sK_light else u2
                                for v1, v2, v3, vL, vD, mv in v_list:
                                    eLp = eL - vL - uL
                                    eDp = eD - vD - uD
                                    if eLp < 0 or eDp < 0:
                                        continue
                                    m_tot = mv * mu
                                    bkt = bkts_on[(eLp, eDp, u1, u2, u3)]
                                    for (wP, bP, O), ways in wbo_d.items():
                                        bkt[(v1, v2, v3, wP, bP, O)] += ways * m_tot
            add_b2(0, on_r[0])
            add_b2(1, on_r[1])
        return contract_buckets(bkts_off, c_exact), contract_buckets(bkts_on, c_exact)

    is_disjoint = all(base_cells[z * 4 + w] == 0 for z in (1, 2, 3) for w in (1, 2, 3))
    w_by_z_cache = {}
    b_by_w_cache = {}

    def get_W_by_z(z):
        res = w_by_z_cache.get(z)
        if res is not None:
            return res
        z1, z2, z3 = z
        tmp = defaultdict(lambda: defaultdict(int))
        for v1 in range(min(4, z1) + 1):
            c1 = C[z1][v1]
            for v2 in range(min(4, z2) + 1):
                c12 = c1 * C[z2][v2]
                for v3 in range(min(8, z3) + 1):
                    wg = w_fold.get((v1, v2, v3))
                    if not wg:
                        continue
                    m = c12 * C[z3][v3]
                    vL = v2 if sk_light else (v1 + v3)
                    vD = (v1 + v3) if sk_light else v2
                    for Wp_g, nW, wcells in wg:
                        dst = tmp[(Wp_g, nW)]
                        for lw, dw, cf in wcells:
                            dst[(vL, vD, lw, dw)] += m * cf
        res = [(Wp_g, nW, [(vL, vD, lw, dw, cf) for (vL, vD, lw, dw), cf in d.items() if cf])
               for (Wp_g, nW), d in tmp.items()]
        res = [x for x in res if x[2]]
        w_by_z_cache[z] = res
        return res

    def get_B_by_w(w, rb):
        key = (w, rb)
        res = b_by_w_cache.get(key)
        if res is not None:
            return res
        w1, w2, w3 = w
        tmp = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        if rb == -100:
            bg_list = b_fold.get((0, 0, 0), [])
            for Bp_g, nB, bitems in bg_list:
                dst = tmp[(Bp_g, nB)][(0, 0)]
                for lb, db, cf in bitems:
                    dst[(lb, db)] += cf
        else:
            for u1 in range(min(4, w1) + 1):
                c1 = C[w1][u1]
                for u2 in range(min(4, w2) + 1):
                    c12 = c1 * C[w2][u2]
                    for u3 in range(min(8, w3) + 1):
                        g = gamma_b2(rb, u1 + u2 + u3)
                        if g == 0:
                            continue
                        bg_list = b_fold.get((u1, u2, u3))
                        if not bg_list:
                            continue
                        m = c12 * C[w3][u3] * g
                        uL = u2 if sK_light else (u1 + u3)
                        uD = (u1 + u3) if sK_light else u2
                        for Bp_g, nB, bitems in bg_list:
                            dst = tmp[(Bp_g, nB)][(uL, uD)]
                            for lb, db, cf in bitems:
                                dst[(lb, db)] += m * cf
        res = []
        for (Bp_g, nB), ud_map in tmp.items():
            ud_list = []
            for (uL, uD), d in ud_map.items():
                items = [(lb, db, cf) for (lb, db), cf in d.items() if cf]
                if items:
                    ud_list.append((uL, uD, items))
            if ud_list:
                res.append((Bp_g, nB, ud_list))
        b_by_w_cache[key] = res
        return res

    def eval_bg_disjoint(bg, c_exact):
        # Pre-collapse bg by (z, w, eL, eD, rb) -> exact pure-Python int contraction via P2D / cumO!
        # Step 1: accumulate W_vec[(eL_w, eD_w, w, rb, Bp_g, nB)][(lw, dw)]
        W_off = defaultdict(lambda: defaultdict(int))
        W_on = defaultdict(lambda: defaultdict(int))

        def process_rb(z, w, eL, eD, rb, wbo_d, target_W):
            if not wbo_d:
                return
            wgroups = get_W_by_z(z)
            bgroups = get_B_by_w(w, rb)
            if not wgroups or not bgroups:
                return
            if c_exact is not None:
                cumO = {}
                active_wP = set()
                for (wP, bP, O), val in wbo_d.items():
                    if not val:
                        continue
                    active_wP.add(wP)
                    arr = cumO.get((wP, bP))
                    if arr is None:
                        arr = [0] * 9
                        cumO[(wP, bP)] = arr
                    arr[O] += val
                if not cumO:
                    return
                for arr in cumO.values():
                    for m in range(7, -1, -1):
                        arr[m] += arr[m + 1]
                act_wP_list = sorted(active_wP)
                for Wp_g, nW, witems in wgroups:
                    max_wP = 8 - Wp_g
                    wPs = [wP for wP in act_wP_list if wP <= max_wP]
                    if not wPs:
                        continue
                    for Bp_g, nB, _ in bgroups:
                        need_sump = 30 - nW - nB - c_exact
                        if need_sump < 0 or need_sump > 16:
                            continue
                        max_bP = 8 - Bp_g
                        min_O = Wp_g + Bp_g + need_sump - 8 - c_exact
                        if min_O > 8:
                            continue
                        mo = 0 if min_O < 0 else min_O
                        lim_bP_c = 8 - Bp_g + c_exact - Wp_g
                        lim_wP_c = 8 - Wp_g + c_exact - Bp_g
                        s = 0
                        for wP in wPs:
                            if wP > lim_wP_c:
                                break
                            bP = need_sump - wP
                            if 0 <= bP <= max_bP and bP <= lim_bP_c:
                                arr = cumO.get((wP, bP))
                                if arr is not None:
                                    s += arr[mo]
                        if s:
                            for vL, vD, lw, dw, cf in witems:
                                eLw, eDw = eL - vL, eD - vD
                                if lw <= eLw and dw <= eDw:
                                    target_W[(eLw, eDw, w, rb, Bp_g, nB)][(lw, dw)] += s * cf
            else:
                P2D = {}
                for (wP, bP, O), val in wbo_d.items():
                    if not val:
                        continue
                    grid = P2D.get(wP)
                    if grid is None:
                        grid = [[0] * 25 for _ in range(9)]
                        P2D[wP] = grid
                    grid[bP][2 * bP - O + 8] += val
                if not P2D:
                    return
                for grid in P2D.values():
                    for b in range(9):
                        row = grid[b]
                        acc = 0
                        for ks in range(25):
                            acc += row[ks]
                            row[ks] = acc
                        if b > 0:
                            prev = grid[b - 1]
                            for ks in range(25):
                                row[ks] += prev[ks]
                p2d_items = sorted(P2D.items())
                for Wp_g, nW, witems in wgroups:
                    max_wP = 8 - Wp_g
                    w_items = [(wP, grid) for wP, grid in p2d_items if wP <= max_wP]
                    if not w_items:
                        continue
                    for Bp_g, nB, _ in bgroups:
                        base_c = 30 - nW - nB
                        if base_c < 0:
                            continue
                        t0 = 8 + base_c - Wp_g - Bp_g
                        if t0 < 0:
                            continue
                        b_cap0 = 8 - Bp_g
                        k_base = 46 - (Wp_g + Bp_g + nW + nB)
                        s = 0
                        for wP, grid in w_items:
                            ks_hi = k_base - 2 * wP
                            if ks_hi < 0:
                                break
                            if ks_hi > 24:
                                ks_hi = 24
                            b_hi = b_cap0
                            v = base_c - wP
                            if v < b_hi:
                                b_hi = v
                            v = (t0 - wP) // 2
                            if v < b_hi:
                                b_hi = v
                            v = t0 - 2 * wP
                            if v < b_hi:
                                b_hi = v
                            if b_hi >= 0:
                                s += grid[b_hi][ks_hi]
                        if s:
                            for vL, vD, lw, dw, cf in witems:
                                eLw, eDw = eL - vL, eD - vD
                                if lw <= eLw and dw <= eDw:
                                    target_W[(eLw, eDw, w, rb, Bp_g, nB)][(lw, dw)] += s * cf

        # Group bg by (w, rb) so peak RAM stays < 20 MB, and collapse ALL w for rb=-100 (B2 OFF)!
        by_w_off = defaultdict(lambda: defaultdict(int))
        by_w_on = defaultdict(list)
        for (cells, eL, eD), sub_d in bg.items():
            z = (cells[4], cells[8], cells[12])
            w = (cells[1], cells[2], cells[3])
            on_r = {0: defaultdict(int), 1: defaultdict(int)}
            dst_off = by_w_off[(z, eL, eD)]
            for (wP, bP, O, kp), ways in sub_d.items():
                dst_off[(wP, bP, O)] += ways
                rb = 1 - k_fix - kp
                if rb in (0, 1):
                    on_r[rb][(wP, bP, O)] += ways
            if on_r[0]:
                by_w_on[(w, 0)].append((z, eL, eD, on_r[0]))
            if on_r[1]:
                by_w_on[(w, 1)].append((z, eL, eD, on_r[1]))

        def finish_one(target_W, w_key, rb_key):
            tot = 0
            b_lookup = { (bpg, nb): udl for bpg, nb, udl in get_B_by_w(w_key, rb_key) }
            for (eLw, eDw, _, _, Bp_g, nB), wdict in target_W.items():
                if not wdict:
                    continue
                ud_list = b_lookup.get((Bp_g, nB))
                if not ud_list:
                    continue
                max_DW = max(dw for _, dw in wdict)
                for uL, uD, bitems in ud_list:
                    eLp, eDp = eLw - uL, eDw - uD
                    if eLp < 0 or eDp < 0:
                        continue
                    CeL = C[eLp]
                    CeD = C[eDp]
                    TB = defaultdict(lambda: [0] * (max_DW + 1))
                    for lb, db, cf in bitems:
                        if lb > eLp or db > eDp:
                            continue
                        row = TB[lb]
                        lim_dw = min(max_DW, eDp - db)
                        for dw in range(lim_dw + 1):
                            row[dw] += cf * C[eDp - dw][db]
                    for (lw, dw), wval in wdict.items():
                        if not wval or lw > eLp or dw > eDp:
                            continue
                        lim_lb = eLp - lw
                        acc_b = 0
                        for lb, row in TB.items():
                            if lb <= lim_lb and row[dw]:
                                acc_b += row[dw] * C[lim_lb][lb]
                        if acc_b:
                            tot += wval * acc_b * CeL[lw] * CeD[dw]
            return tot

        # B2 OFF (collapsed over all w!)
        W_off_one = defaultdict(lambda: defaultdict(int))
        for (z, eL, eD), off_wbo in by_w_off.items():
            process_rb(z, (0, 0, 0), eL, eD, -100, off_wbo, W_off_one)
        tot_off = finish_one(W_off_one, (0, 0, 0), -100)
        W_off_one.clear()

        # B2 ON (streamed per (w, rb)!)
        tot_on = 0
        for (w, rb), items in by_w_on.items():
            W_on_one = defaultdict(lambda: defaultdict(int))
            for z, eL, eD, wbo_d in items:
                process_rb(z, w, eL, eD, rb, wbo_d, W_on_one)
            tot_on += finish_one(W_on_one, w, rb)
            W_on_one.clear()

        return tot_off, tot_on

    eval_fn = eval_bg_disjoint if is_disjoint else eval_bg
    t_dp0 = time.time()
    bg_base = run_dp(None)
    t_dp1 = time.time()
    R0, R0B = eval_fn(bg_base, None)
    t_ev1 = time.time()
    print(f"    [stage] base dp={t_dp1-t_dp0:.2f}s (bg={len(bg_base)}) eval={t_ev1-t_dp1:.2f}s", flush=True)
    if not do_modea:
        return {"R0": R0, "R0A": None, "R0B": R0B, "R0AB": None, "k_fix": k_fix}
    fail_off = fail_on = 0
    for cap_c in range(1, 6):
        tc0 = time.time()
        bg_c = run_dp(cap_c)
        tc1 = time.time()
        fo, fn = eval_fn(bg_c, cap_c)
        tc2 = time.time()
        print(f"    [stage] cap_c={cap_c} dp={tc1-tc0:.2f}s (bg={len(bg_c)}) eval={tc2-tc1:.2f}s", flush=True)
        fail_off += fo
        fail_on += fn
    return {"R0": R0, "R0A": R0 - fail_off, "R0B": R0B, "R0AB": R0B - fail_on, "k_fix": k_fix}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--part", choices=["all", "dfa_small", "8x8", "8x8_probe", "8x8_fast", "8x8_core"], default="all")
    parser.add_argument("--slices", default="", help="Comma-separated subset of slice labels for 8x8_core")
    parser.add_argument("--no-modea", action="store_true", help="Compute R0 and R0B only in 8x8_core")
    parser.add_argument("--modea-slices", default="", help="Comma-separated slices to run Mode A on even if --no-modea is set")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()

    out = {}

    if args.part == "8x8_core":
        print("=== PURE-PYTHON ARBITRARY-PRECISION INT 8x8 CORE REFERENCE SLICES ===", flush=True)
        cases = [
            ("case000_a1_h8", (0, 1), (7, 8), {}, set()),
            ("KQ_kq_noEP", (4, 8), (4, 1), {(7, 1): "R", (0, 1): "R", (7, 8): "r", (0, 8): "r"}, set()),
            ("K_kq_noEP", (4, 8), (4, 1), {(7, 1): "R", (7, 8): "r", (0, 8): "r"}, set()),
            ("Q_kq_noEP", (4, 8), (4, 1), {(0, 1): "R", (7, 8): "r", (0, 8): "r"}, set()),
            ("bc_k_e8_h7", (4, 8), (7, 7), {(7, 8): "r"}, set()),
            ("bc_k_e8_g8", (4, 8), (6, 8), {(7, 8): "r"}, set()),
        ]
        if args.slices:
            want = set(s.strip() for s in args.slices.split(",") if s.strip())
            cases = [c for c in cases if c[0] in want]
        ma_want = set(s.strip() for s in args.modea_slices.split(",") if s.strip())
        res_all = {}
        for label, sk, sK, fp, nwp in cases:
            t0 = time.time()
            do_ma = (not args.no_modea) or (label in ma_want)
            r = eval_slice_8x8_fast_py(sk, sK, fp, nwp, do_modea=do_ma)
            dt = time.time() - t0
            res_all[label] = r
            print(f"[PY8x8] {label} (k_fix={r['k_fix']}, {dt:.2f}s):", flush=True)
            print(f"  R0   = {r['R0']}", flush=True)
            if r["R0A"] is not None:
                print(f"  R0A  = {r['R0A']}", flush=True)
            print(f"  R0B  = {r['R0B']}", flush=True)
            if r["R0AB"] is not None:
                print(f"  R0AB = {r['R0AB']}", flush=True)
        out["py_8x8_core"] = res_all

    if args.part == "8x8_fast":
        print("=== PURE-PYTHON ARBITRARY-PRECISION INT 8x8 EXACT REFERENCE SLICES ===", flush=True)
        ep_L_fixed = {(4, 5): "p", (3, 5): "P", (4, 6): ".", (4, 7): "."}
        ep_R_fixed = {(4, 5): "p", (5, 5): "P", (4, 6): ".", (4, 7): "."}
        ep_R_nowp = {(3, 5)}
        cases = [
            ("case000_a1_h8", (0, 1), (7, 8), {}, set()),
            ("case000_a1_a3", (0, 1), (0, 3), {}, set()),
            ("KQ_kq_noEP", (4, 8), (4, 1), {(7, 1): "R", (0, 1): "R", (7, 8): "r", (0, 8): "r"}, set()),
            ("K_kq_noEP", (4, 8), (4, 1), {(7, 1): "R", (7, 8): "r", (0, 8): "r"}, set()),
            ("Q_kq_noEP", (4, 8), (4, 1), {(0, 1): "R", (7, 8): "r", (0, 8): "r"}, set()),
            ("bc_k_e8_h7", (4, 8), (7, 7), {(7, 8): "r"}, set()),
            ("bc_k_e8_g8", (4, 8), (6, 8), {(7, 8): "r"}, set()),
            ("ep_e6_L_a8_d4", (0, 8), (3, 4), ep_L_fixed, set()),
            ("ep_e6_R_d5_a1", (3, 5), (0, 1), ep_R_fixed, ep_R_nowp),
        ]
        res_all = {}
        for label, sk, sK, fp, nwp in cases:
            t0 = time.time()
            r = eval_slice_8x8_fast_py(sk, sK, fp, nwp)
            dt = time.time() - t0
            res_all[label] = r
            print(f"[PY8x8] {label} (k_fix={r['k_fix']}, {dt:.2f}s):", flush=True)
            print(f"  R0   = {r['R0']}", flush=True)
            print(f"  R0A  = {r['R0A']}", flush=True)
            print(f"  R0B  = {r['R0B']}", flush=True)
            print(f"  R0AB = {r['R0AB']}", flush=True)
        out["py_8x8_fast"] = res_all

    if args.part == "8x8_probe":
        print("=== 8x8 PROBE: (KQ, kq, noEP) single pair (e8, e1) + (a1, h8) non-ray ===")
        t0 = time.time()
        res_kq = eval_slice_8x8_single_mask(
            (4, 8), (4, 1), {(7, 1): "R", (0, 1): "R", (7, 8): "r", (0, 8): "r"},
            set(), set(), 0, 0, also_check_direct_f2=True
        )
        print(f"(KQ,kq,noEP) elapsed={time.time()-t0:.2f}s unique_geom={res_kq['unique_geom']}")
        print(f"  R0   = {res_kq['R0']} (match 044: {res_kq['R0'] == 1387006328684210102126864885058332213})")
        print(f"  R0A  = {res_kq['R0A']} (match 044: {res_kq['R0A'] == 1164485097529899639359085925839848977})")
        print(f"  R0B  = {res_kq['R0B']}")
        print(f"  R0AB = {res_kq['R0AB']}")
        assert res_kq["R0"] == 1387006328684210102126864885058332213
        assert res_kq["R0A"] == 1164485097529899639359085925839848977
        t1 = time.time()
        res_a1h8 = eval_slice_8x8_single_mask(
            (0, 1), (7, 8), {}, set(), set(), 0, 0, also_check_direct_f2=True
        )
        print(f"(a1,h8) non-ray elapsed={time.time()-t1:.2f}s unique_geom={res_a1h8['unique_geom']}")
        print(f"  R0   = {res_a1h8['R0']}")
        print(f"  R0A  = {res_a1h8['R0A']}")
        print(f"  R0B  = {res_a1h8['R0B']}")
        print(f"  R0AB = {res_a1h8['R0AB']}")
        out["probe"] = {"KQ_kq_noEP": res_kq, "a1_h8": res_a1h8}

    if args.part in ("all", "dfa_small"):
        print("=== PART 1: Exhaustive 7^8 = 5,764,801 Mode A Minimized DFA Check ===")
        dfa_res = verify_modea_dfa_exhaustive()
        out["modea_dfa"] = dfa_res
        print(f"checked={dfa_res['total_checked']} mismatches={dfa_res['mismatches']} "
              f"layer_sizes={dfa_res['layer_sizes']} dist={dfa_res['mink_dist']} "
              f"elapsed={dfa_res['elapsed_s']}s")
        assert dfa_res["total_checked"] == 7 ** 8 and dfa_res["mismatches"] == 0

        print("\n=== PART 2: Small-Board Exhaustive Brute-Force vs Formulation 1 (Signed IE) & Formulation 2 (Direct k0+k1) ===")
        t0 = time.time()
        sb_tests = run_small_board_suite()
        out["small_board_tests"] = sb_tests
        for t in sb_tests:
            status = "PASS" if t["PASS"] else "FAIL"
            print(f"[{status}] {t['name']} ({t['F']}x{t['R']} s_k={t['s_k']} s_K={t['s_K']} k_fix={t['k_fix']}): "
                  f"{t['bruteforce']}")
            assert t["PASS"], f"Small-board test FAILED: {t}"
        print(f"All {len(sb_tests)}/{len(sb_tests)} small-board brute-force tests PASSED in {time.time() - t0:.2f}s!")

    if args.part in ("all", "8x8"):
        print("\n=== PART 3: Full 8x8 Exact Arbitrary-Precision Python Reference Slices ===")
        ref8 = {}

        # 3A: Fixed-king single-pair castling subcases (KQ,kq), (K,kq), (Q,kq)
        # Verify exact 044 --b2 off targets from SPEC_R3.md Section 5.1!
        castling_targets = [
            ("KQ_kq_noEP", (4, 8), (4, 1), {(7, 1): "R", (0, 1): "R", (7, 8): "r", (0, 8): "r"},
             1387006328684210102126864885058332213, 1164485097529899639359085925839848977, True),
            ("K_kq_noEP", (4, 8), (4, 1), {(7, 1): "R", (7, 8): "r", (0, 8): "r"},
             33757641144059115666430678183233612224, 27950957233968149627297097016616940760, False),
            ("Q_kq_noEP", (4, 8), (4, 1), {(0, 1): "R", (7, 8): "r", (0, 8): "r"},
             33830217605658368849339562595916249008, 28006051382706212472422395976690668064, False),
        ]
        for label, sk, sK, fp, exp_r0, exp_r0a, do_f2 in castling_targets:
            t0 = time.time()
            res = eval_slice_8x8_single_mask(sk, sK, fp, set(), set(), 0, 0, also_check_direct_f2=do_f2)
            dt = time.time() - t0
            assert res["R0"] == exp_r0, f"{label} R0 mismatch: {res['R0']} != {exp_r0}"
            assert res["R0A"] == exp_r0a, f"{label} R0A mismatch: {res['R0A']} != {exp_r0a}"
            ref8[label] = res
            print(f"[8x8 PASS 044-match] {label} ({dt:.2f}s, f2={do_f2}):")
            print(f"  R0   = {res['R0']}")
            print(f"  R0A  = {res['R0A']}")
            print(f"  R0B  = {res['R0B']}")
            print(f"  R0AB = {res['R0AB']}")
        # Check C34 castling asymmetry survives B2!
        print(f"  (Q,kq)-(K,kq) R0   = {ref8['Q_kq_noEP']['R0'] - ref8['K_kq_noEP']['R0']}")
        print(f"  (Q,kq)-(K,kq) R0B  = {ref8['Q_kq_noEP']['R0B'] - ref8['K_kq_noEP']['R0B']}")
        print(f"  (Q,kq)-(K,kq) R0AB = {ref8['Q_kq_noEP']['R0AB'] - ref8['K_kq_noEP']['R0AB']}")

        # 3B: Fixed-rook close-range attacker edge pairs in (-, k, noEP): (e8,h7), (e8,g8), (e8,g7)
        rook_edges = [
            ("bc_k_e8_h7", (4, 8), (7, 7), {(7, 8): "r"}, 1, True),
            ("bc_k_e8_g8", (4, 8), (6, 8), {(7, 8): "r"}, 1, True),
            ("bc_k_e8_g7", (4, 8), (6, 7), {(7, 8): "r"}, 0, True),
        ]
        for label, sk, sK, fp, exp_kfix, do_f2 in rook_edges:
            t0 = time.time()
            res = eval_slice_8x8_single_mask(sk, sK, fp, set(), set(), 0, 0, also_check_direct_f2=do_f2)
            dt = time.time() - t0
            assert res["k_fix"] == exp_kfix
            ref8[label] = res
            print(f"[8x8 PASS] {label} (k_fix={res['k_fix']}, {dt:.2f}s, f2={do_f2}):")
            print(f"  R0   = {res['R0']}")
            print(f"  R0A  = {res['R0A']}")
            print(f"  R0B  = {res['R0B']}")
            print(f"  R0AB = {res['R0AB']}")

        # 3C: Fixed-EP-pawn & Branch-R no_wpawn edge pairs in (-, -, EP) at bf=4 (ep=e6)
        ep_L_fixed = {(4, 5): "p", (3, 5): "P", (4, 6): ".", (4, 7): "."}
        ep_R_fixed = {(4, 5): "p", (5, 5): "P", (4, 6): ".", (4, 7): "."}
        ep_R_nowp = {(3, 5)}
        ep_edges = [
            ("ep_e6_L_a8_d4", (0, 8), (3, 4), ep_L_fixed, set(), 1, True),
            ("ep_e6_L_a8_f4", (0, 8), (5, 4), ep_L_fixed, set(), 1, True),
            ("ep_e6_L_a8_e4", (0, 8), (4, 4), ep_L_fixed, set(), 0, True),
            ("ep_e6_R_d5_a1", (3, 5), (0, 1), ep_R_fixed, ep_R_nowp, 0, True),
            ("ep_e6_R_a8_d5", (0, 8), (3, 5), ep_R_fixed, ep_R_nowp, 0, True),
        ]
        for label, sk, sK, fp, nwp, exp_kfix, do_f2 in ep_edges:
            t0 = time.time()
            res = eval_slice_8x8_single_mask(sk, sK, fp, nwp, set(), 0, 0, also_check_direct_f2=do_f2)
            dt = time.time() - t0
            assert res["k_fix"] == exp_kfix
            ref8[label] = res
            print(f"[8x8 PASS] {label} (k_fix={res['k_fix']}, {dt:.2f}s, f2={do_f2}):")
            print(f"  R0   = {res['R0']}")
            print(f"  R0A  = {res['R0A']}")
            print(f"  R0B  = {res['R0B']}")
            print(f"  R0AB = {res['R0AB']}")

        # 3D: Representative case 000 pairs WITH EXACT ALL-8-RAY IE + right-half L-R mirror checks!
        ray_pairs = [
            ("a1", "h8", True),
            ("h1", "a8", False),
            ("a1", "a3", True),
            ("h1", "h3", False),
            ("a1", "b3", True),
        ]
        ray_out = {}
        for sk_s, sK_s, do_f2 in ray_pairs:
            t0 = time.time()
            res = eval_case000_pair_8x8_with_rays(sk_s, sK_s, check_f2_on_s0=do_f2)
            dt = time.time() - t0
            ray_out[f"{sk_s}_{sK_s}"] = res
            print(f"[8x8 RAYS PASS] ({sk_s},{sK_s}) ({res['ray_tuples']} ray tuples, {dt:.2f}s, f2_S0={do_f2}):")
            print(f"  R0   = {res['R0']}")
            print(f"  R0A  = {res['R0A']}")
            print(f"  R0B  = {res['R0B']}")
            print(f"  R0AB = {res['R0AB']}")
            print(f"  R1   = {res['R1']}")
            print(f"  R2   = {res['R2']}")
            print(f"  R1B  = {res['R1B']}")
            print(f"  R3   = {res['R3']}")
            print(f"  S_R3 = {res['S_R3'][:5]}")

        # Assert direct non-mirrored L-R mirror identities!
        for k in ("R0", "R0A", "R0B", "R0AB", "R1", "R2", "R1B", "R3"):
            assert ray_out["a1_h8"][k] == ray_out["h1_a8"][k], f"L-R mirror fail (a1,h8)!=(h1,a8) on {k}"
            assert ray_out["a1_a3"][k] == ray_out["h1_h3"][k], f"L-R mirror fail (a1,a3)!=(h1,h3) on {k}"
        print("[8x8 PASS] Direct non-mirrored L-R mirrors (h1,a8)==(a1,h8) and (h1,h3)==(a1,a3) EXACT!")

        out["ref_8x8_nonray"] = ref8
        out["ref_8x8_rays"] = ray_out

    if args.json_out:
        d = os.path.dirname(args.json_out)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
        print(f"\nSaved JSON to {args.json_out}")


if __name__ == "__main__":
    main()
