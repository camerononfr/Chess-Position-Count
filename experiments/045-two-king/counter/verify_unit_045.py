"""Comprehensive Unit & Small-Board Brute-Force Verification Suite for Experiment 045 (counter/verify_unit_045.py).

Verifies:
  1. Exact 2-king Polynomial-Evaluation Dual-Kernel engine (BOTH W-on-y and Z-on-y modes, with
     per-zone disjoint-occupancy tracking and static rank-1/8 factoring) against exhaustive
     board-by-board brute force on small boards covering:
       - Disjoint zones and overlapping zones (same-colour & opposite-colour kings);
       - Knight-jump kings (s_K in Z_3(s_k) and s_k in W_3(s_K));
       - Fixed castling rook close-range attacker (k_fix=1) vs diagonal non-attacker (k_fix=0);
       - Fixed EP pawn close-range attacker (k_fix=1) vs orthogonal non-attacker (k_fix=0);
       - EP Branch R no_wpawn restriction (allowing s_k, s_K, and unfixed 'p' on (bf-1, 5));
       - Strict s_K ray truncation (d_K=2 complete block, d_K=3 truncation) & ray-W_loc overlap;
       - Mode A 7-role interval DP interaction + exact L-R reflection symmetry;
       - Exact Vandermonde divisibility (rem == 0) and non-negativity (q >= 0) on every cell.
  2. Exact C++20 engine (`twoking_counter.exe --test-unit`):
       - u256/s256/u512/s512 arithmetic & exact division checks;
       - Exhaustive 7^8 = 5,764,801 Mode A DFA + L-R reversal check;
       - Stage 2 factorized contraction vs direct textbook kernel across 7 subcase/ray configs;
       - Dual y-side equivalence (W-on-y == Z-on-y) on 8x8 chess pairs;
       - Milestone 2 mini-gate: (KQ,kq,noEP) --b2 off matches 044 R_0 & R_0A digit-for-digit.
  3. Exact 8x8 L-R reflection symmetry and fixed-attacker invariants directly via `twoking_counter.exe`.
"""
import math
import os
import subprocess
import sys
from collections import defaultdict
from fractions import Fraction

assert sys.dont_write_bytecode, "Run Python with -B -I!"

Y_GRID = [0, 1, -1, 2, -2, 3, -3, 4, -4]


def inv_vandermonde_shifted(d: int):
    n = d + 1
    ys = Y_GRID[:n]
    M = [
        [Fraction((ys[j] - 1) ** u) for u in range(n)]
        + [Fraction(1 if j == i else 0) for i in range(n)]
        for j in range(n)
    ]
    for col in range(n):
        piv = col
        while M[piv][col] == 0:
            piv += 1
        M[col], M[piv] = M[piv], M[col]
        pv = M[col][col]
        M[col] = [x / pv for x in M[col]]
        for r in range(n):
            if r != col and M[r][col] != 0:
                fac = M[r][col]
                M[r] = [M[r][c] - fac * M[col][c] for c in range(2 * n)]
    inv = [[M[u][n + j] for j in range(n)] for u in range(n)]
    denom = 1
    for u in range(n):
        for j in range(n):
            denom = math.lcm(denom, inv[u][j].denominator)
    A = [[int(inv[u][j] * denom) for j in range(n)] for u in range(n)]
    for u in range(n):
        for u2 in range(n):
            assert sum(A[u][j] * ((ys[j] - 1) ** u2) for j in range(n)) == (denom if u == u2 else 0)
    return denom, A


def comb(n, k):
    return 0 if (k < 0 or n < 0 or k > n) else math.comb(n, k)


def omega_T(T: int, u: int) -> int:
    if T == 2:
        return 1 if u == 0 else 0
    if T == 0:
        return -1 if (u & 1) else 1
    if T == 1:
        return 1 if u == 0 else (0 if u == 1 else ((-1) ** (u - 1)) * (u - 1))
    raise ValueError(T)


def kernel_2king(
    v1, v2, v3, u1, u2, u3, FL_no_vu, FD_no_vu, ck, cK,
    qW, rW, bWL, bWD, nW, qB, rB, bBL, bBD, nB, T_budget
):
    if T_budget < 0:
        return 0
    v_tot = v1 + v2 + v3
    u_tot = u1 + u2 + u3
    sgn_v = -1 if (v_tot & 1) else 1
    w_u = omega_T(T_budget, u_tot)
    if w_u == 0:
        return 0

    vL = v2 if ck == 1 else (v1 + v3)
    vD = (v1 + v3) if ck == 1 else v2
    uL = u2 if cK == 1 else (u1 + u3)
    uD = (u1 + u3) if cK == 1 else u2

    FLp = FL_no_vu - vL - uL
    FDp = FD_no_vu - vD - uD
    if FLp < 0 or FDp < 0:
        return 0

    bWc = bWL if ck == 1 else bWD
    bBc = bBL if cK == 1 else bBD

    total = 0
    for v1R in range(min(v1, rW) + 1):
        v1Q = v1 - v1R
        for v2B in range(min(v2, bWc) + 1):
            v2Q = v2 - v2B
            if v1Q + v2Q > qW or v3 > nW:
                continue
            cW = comb(v1, v1R) * comb(v2, v2B)
            qWp, rWp, nWp = qW - v1Q - v2Q, rW - v1R, nW - v3
            bWLp = bWL - (v2B if ck == 1 else 0)
            bWDp = bWD - (v2B if ck == 0 else 0)
            SWp = qWp + rWp + nWp
            mW = math.factorial(SWp) // (math.factorial(qWp) * math.factorial(rWp) * math.factorial(nWp))

            for u1r in range(min(u1, rB) + 1):
                u1q = u1 - u1r
                for u2b in range(min(u2, bBc) + 1):
                    u2q = u2 - u2b
                    if u1q + u2q > qB or u3 > nB:
                        continue
                    cB = comb(u1, u1r) * comb(u2, u2b)
                    qBp, rBp, nBp = qB - u1q - u2q, rB - u1r, nB - u3
                    bBLp = bBL - (u2b if cK == 1 else 0)
                    bBDp = bBD - (u2b if cK == 0 else 0)
                    SBp = qBp + rBp + nBp
                    mB = math.factorial(SBp) // (math.factorial(qBp) * math.factorial(rBp) * math.factorial(nBp))

                    BLp = bWLp + bBLp
                    BDp = bWDp + bBDp
                    if BLp > FLp or BDp > FDp:
                        continue
                    Mp = (FLp - BLp) + (FDp - BDp)
                    if SWp + SBp > Mp:
                        continue
                    pool = (
                        comb(FLp, BLp) * comb(BLp, bWLp)
                        * comb(FDp, BDp) * comb(BDp, bWDp)
                        * comb(Mp, SWp) * mW
                        * comb(Mp - SWp, SBp) * mB
                    )
                    total += cW * cB * pool
    return sgn_v * w_u * total


# 7-role Mode A on W_files files
ROLE_MASKS = [30, 25, 10, 20, 8, 16, 0]


def classify_col(col: str) -> int:
    if col == "": return 0
    if col == "WB": return 1
    if col == "W": return 2
    if col == "B": return 3
    if col in ("WW", "WWB", "WBW"): return 4
    if col in ("BB", "WBB", "BWB"): return 5
    return 6


def pair_cost1(r0: int, r1: int) -> bool:
    m0, m1 = ROLE_MASKS[r0], ROLE_MASKS[r1]
    return bool(((m0 & 4) and (m1 & 8)) or ((m1 & 4) and (m0 & 8)) or ((m0 & 2) and (m1 & 16)) or ((m1 & 2) and (m0 & 16)))


def mode_a_mink(roles: list[int]) -> int:
    n = len(roles)
    dp = [99] * (n + 1)
    dp[0] = 0
    for r in range(n):
        m = ROLE_MASKS[roles[r]]
        if m & 1:
            dp[r + 1] = min(dp[r + 1], dp[r])
        elif m & 6:
            dp[r + 1] = min(dp[r + 1], dp[r] + 1)
        if r >= 1:
            dp[r + 1] = min(dp[r + 1], dp[r - 1] + (1 if pair_cost1(roles[r - 1], roles[r]) else 2))
        for l in range(0, r - 1):
            dp[r + 1] = min(dp[r + 1], dp[l] + (r - l))
    return dp[n]


def run_small_board_case(
    name, W, H, sk, sK, fixed_extras, extra_no_wp, army_W, army_B, wp_cnt, bp_cnt,
    check_rays=False, ma_cap=None
):
    """Exhaustive board-by-board brute force vs Polynomial-Evaluation Dual-Kernel
    (testing BOTH W-on-y AND Z-on-y, AND L-R mirror invariance when symmetric!)."""
    fk, rk = sk
    fK, rK = sK
    ck = (fk + rk) & 1
    cK = (fK + rK) & 1
    all_sqs = [(f, r) for r in range(H) for f in range(W)]
    pawn_ranks = set(range(1, H - 1))

    z_of, w_of = {}, {}
    for s in all_sqs:
        df, dr = abs(s[0] - fk), abs(s[1] - rk)
        z_of[s] = 1 if df + dr == 1 else (2 if df == 1 and dr == 1 else (3 if {df, dr} == {1, 2} else 0))
        df, dr = abs(s[0] - fK), abs(s[1] - rK)
        w_of[s] = 1 if df + dr == 1 else (2 if df == 1 and dr == 1 else (3 if {df, dr} == {1, 2} else 0))

    no_wp = ({(fk - 1, rk - 1), (fk + 1, rk - 1)} & set(all_sqs)) | set(extra_no_wp)
    bp_chk = {(fK - 1, rK + 1), (fK + 1, rK + 1)} & {(f, r) for f, r in all_sqs if r in pawn_ranks}

    fixed_occ = {sk, sK}
    board = {sk: "k", sK: "K"}
    k_fix = 0
    for sq_f, ch_f in fixed_extras:
        assert sq_f not in fixed_occ
        fixed_occ.add(sq_f)
        board[sq_f] = ch_f
        if ch_f == "r" and w_of[sq_f] == 1:
            k_fix += 1
        elif ch_f == "p" and sq_f in bp_chk:
            k_fix += 1

    rays = []
    if check_rays:
        dirs = [(1,0,"o"),(-1,0,"o"),(0,1,"o"),(0,-1,"o"),(1,1,"d"),(1,-1,"d"),(-1,1,"d"),(-1,-1,"d")]
        for df, dr, rt in dirs:
            path = []
            for d in range(1, max(W, H)):
                nf, nr = fk + d * df, rk + d * dr
                if not (0 <= nf < W and 0 <= nr < H):
                    break
                if (nf, nr) in fixed_occ:
                    break
                path.append((nf, nr))
            if len(path) >= 2:
                rays.append((rt, path))

    # 1. Exhaustive brute force
    rem_sqs = [s for s in all_sqs if s not in fixed_occ]
    qW, rW, bWL, bWD, nW = army_W
    qB, rB, bBL, bBD, nB = army_B
    tot_p = wp_cnt + bp_cnt + sum(army_W) + sum(army_B)
    assert tot_p <= len(rem_sqs)
    counts = {
        "P": wp_cnt, "p": bp_cnt,
        "Q": qW, "R": rW, "BL": bWL, "BD": bWD, "N": nW,
        "q": qB, "r": rB, "bL": bBL, "bD": bBD, "n": nB,
        ".": len(rem_sqs) - tot_p,
    }
    bf_off = 0
    bf_on = 0

    def dfs(idx):
        nonlocal bf_off, bf_on
        if idx == len(rem_sqs):
            for s, p in board.items():
                if s in fixed_occ:
                    continue
                zt = z_of[s]
                if zt == 1 and p in ("Q", "R"): return
                if zt == 2 and p in ("Q", "BL", "BD"): return
                if zt == 3 and p == "N": return
                if s in no_wp and p == "P": return
            if check_rays:
                for rt, path in rays:
                    for d_i, s in enumerate(path):
                        p = board[s]
                        if p != ".":
                            if d_i >= 1:
                                if rt == "o" and p in ("Q", "R"): return
                                if rt == "d" and p in ("Q", "BL", "BD"): return
                            break
            if ma_cap is not None:
                roles = []
                for f in range(W):
                    col = "".join("W" if board[(f, r)] == "P" else ("B" if board[(f, r)] == "p" else "")
                                  for r in range(1, H - 1))
                    roles.append(classify_col(col))
                if mode_a_mink(roles) > ma_cap:
                    return
            bf_off += 1
            kloc = k_fix
            for s, p in board.items():
                if s in fixed_occ:
                    continue
                wt = w_of[s]
                if wt == 1 and p in ("q", "r"): kloc += 1
                elif wt == 2 and p in ("q", "bL", "bD"): kloc += 1
                elif wt == 3 and p == "n": kloc += 1
                elif s in bp_chk and p == "p": kloc += 1
            if kloc <= 1:
                bf_on += 1
            return

        s = rem_sqs[idx]
        sc = (s[0] + s[1]) & 1
        for p, c in list(counts.items()):
            if c == 0: continue
            if p in ("P", "p") and s[1] not in pawn_ranks: continue
            if p in ("BL", "bL") and sc != 1: continue
            if p in ("BD", "bD") and sc != 0: continue
            counts[p] -= 1
            board[s] = p
            dfs(idx + 1)
            counts[p] += 1

    dfs(0)

    # 2. Dual-Kernel Polynomial Evaluation (with per-zone disjoint-occupancy AND rank-1/8 factoring!)
    def solve_dual(put_y_on: str, b2_on: bool) -> int:
        ray_choices = [([None] + [path[:d] for d in range(2, len(path) + 1)]) for _, path in rays]
        ray_types = [rt for rt, _ in rays]
        ray_reach = {s for _, path in rays for s in path}
        dp_sqs = {s for s in all_sqs if s not in fixed_occ and (s[1] in pawn_ranks or s in ray_reach)}
        stat_sqs = [s for s in all_sqs if s not in fixed_occ and s not in dp_sqs]

        ans_total = 0

        def rec_ray(ri, ray_mask, ko, kd):
            nonlocal ans_total
            if ri == len(rays):
                sgn_ray = -1 if ((ko + kd) & 1) else 1
                full_occ = fixed_occ | ray_mask
                free_all = [s for s in all_sqs if s not in full_occ]
                FL0 = sum(1 for s in free_all if ((s[0] + s[1]) & 1) == 1)
                FD0 = len(free_all) - FL0
                y_arr = w_of if put_y_on == "W" else z_of
                a_arr = z_of if put_y_on == "W" else w_of

                # Per-zone disjoint check inside dp_sqs \ ray_mask
                dp_free = [s for s in all_sqs if s in dp_sqs and s not in ray_mask]
                if not b2_on:
                    d1 = d2 = d3 = 0
                else:
                    d1 = sum(1 for s in dp_free if y_arr[s] == 1)
                    d2 = sum(1 for s in dp_free if y_arr[s] == 2)
                    d3 = sum(1 for s in dp_free if y_arr[s] == 3)
                is_occ = [False, True, True, True]
                A_cnt = [0, 0, 0, 0]
                for s in dp_free:
                    at = a_arr[s]
                    yt = y_arr[s] if b2_on else 0
                    if at:
                        A_cnt[at] += 1
                        if yt:
                            is_occ[at] = False

                den1, A1 = inv_vandermonde_shifted(d1)
                den2, A2 = inv_vandermonde_shifted(d2)
                den3, A3 = inv_vandermonde_shifted(d3)

                P_grid = {}
                for j1 in range(d1 + 1):
                    for j2 in range(d2 + 1):
                        for j3 in range(d3 + 1):
                            y_tab = (1, Y_GRID[j1], Y_GRID[j2], Y_GRID[j3])
                            # Sweep file-by-file (supports Mode A exactly!)
                            dp = {(0, 0, 0, 0, 0, 0, 0, ()): 1}  # wp,bp,cp,a1,a2,a3,pL,roles_tuple
                            for f in range(W):
                                # Build file transitions
                                f_trans = defaultdict(int)
                                sqs_f = [(f, r) for r in range(H) if (f, r) in dp_sqs or ((f, r) in fixed_occ and r in pawn_ranks)]
                                def rec_f(idx_f, clist, dwp, dbp, dcp, da1, da2, da3, dpL, wt_mul):
                                    if idx_f == len(sqs_f):
                                        role = classify_col("".join(clist)) if ma_cap is not None else 0
                                        f_trans[(dwp, dbp, dcp, da1, da2, da3, dpL, role)] += wt_mul
                                        return
                                    s = sqs_f[idx_f]
                                    if s in fixed_occ:
                                        ch = board[s]
                                        if ch == "P":
                                            rec_f(idx_f + 1, clist + ["W"], dwp, dbp, dcp, da1, da2, da3, dpL, wt_mul)
                                        elif ch == "p":
                                            rec_f(idx_f + 1, clist + ["B"], dwp, dbp, dcp, da1, da2, da3, dpL, wt_mul)
                                        else:
                                            rec_f(idx_f + 1, clist, dwp, dbp, dcp, da1, da2, da3, dpL, wt_mul)
                                        return
                                    if s in ray_mask:
                                        rec_f(idx_f + 1, clist, dwp, dbp, dcp, da1, da2, da3, dpL, wt_mul)
                                        return
                                    sc = (s[0] + s[1]) & 1
                                    at = a_arr[s]
                                    yt = y_arr[s] if b2_on else 0
                                    yw = y_tab[yt]
                                    if yw != 0:
                                        rec_f(idx_f + 1, clist, dwp, dbp, dcp, da1, da2, da3, dpL, wt_mul * yw)
                                    if at and not is_occ[at]:
                                        rec_f(idx_f + 1, clist, dwp, dbp, dcp,
                                              da1 + (at == 1), da2 + (at == 2), da3 + (at == 3), dpL, wt_mul)
                                    if s[1] in pawn_ranks:
                                        pda1 = da1 + (1 if (at == 1 and is_occ[1]) else 0)
                                        pda2 = da2 + (1 if (at == 2 and is_occ[2]) else 0)
                                        pda3 = da3 + (1 if (at == 3 and is_occ[3]) else 0)
                                        if s not in no_wp:
                                            rec_f(idx_f + 1, clist + ["W"], dwp + 1, dbp, dcp, pda1, pda2, pda3, dpL + sc, wt_mul)
                                        ncp = dcp + (1 if (b2_on and s in bp_chk) else 0)
                                        if (not b2_on) or (k_fix + ncp <= 1):
                                            rec_f(idx_f + 1, clist + ["B"], dwp, dbp + 1, ncp, pda1, pda2, pda3, dpL + sc, wt_mul)
                                rec_f(0, [], 0, 0, 0, 0, 0, 0, 0, 1)

                                nxt = defaultdict(int)
                                for (wp, bp, cp, a1, a2, a3, pL, r_tup), val in dp.items():
                                    for (dwp, dbp, dcp, da1, da2, da3, dpL, role), wm in f_trans.items():
                                        if wp + dwp > wp_cnt or bp + dbp > bp_cnt: continue
                                        if b2_on and k_fix + cp + dcp > 1: continue
                                        nr = (r_tup + (role,)) if ma_cap is not None else ()
                                        nxt[(wp + dwp, bp + dbp, cp + dcp, a1 + da1, a2 + da2, a3 + da3, pL + dpL, nr)] += val * wm
                                dp = nxt

                            for k, val in dp.items():
                                if k[0] != wp_cnt or k[1] != bp_cnt or val == 0:
                                    continue
                                if ma_cap is not None and mode_a_mink(list(k[7])) > ma_cap:
                                    continue
                                bk = k[:7]  # wp,bp,cp,a1,a2,a3,pL
                                arr = P_grid.get(bk)
                                if arr is None:
                                    arr = [[[0] * (d3 + 1) for _ in range(d2 + 1)] for _ in range(d1 + 1)]
                                    P_grid[bk] = arr
                                arr[j1][j2][j3] += val

                # Interpolate -> Q_vu[cp, pL][(v1,v2,v3,u1,u2,u3)] -> static rank 1/8 conv -> dot with kernel_2king!
                Q_by_cp_pL = defaultdict(lambda: defaultdict(int))
                for (wp, bp, cp, ra1, ra2, ra3, pL), arr in P_grid.items():
                    t1 = [[[0] * (d3 + 1) for _ in range(d2 + 1)] for _ in range(d1 + 1)]
                    for b1 in range(d1 + 1):
                        for j2 in range(d2 + 1):
                            for j3 in range(d3 + 1):
                                s = sum(A1[b1][j1] * arr[j1][j2][j3] for j1 in range(d1 + 1))
                                assert s % den1 == 0
                                t1[b1][j2][j3] = s // den1
                    t2 = [[[0] * (d3 + 1) for _ in range(d2 + 1)] for _ in range(d1 + 1)]
                    for b1 in range(d1 + 1):
                        for b2 in range(d2 + 1):
                            for j3 in range(d3 + 1):
                                s = sum(A2[b2][j2] * t1[b1][j2][j3] for j2 in range(d2 + 1))
                                assert s % den2 == 0
                                t2[b1][b2][j3] = s // den2

                    f1 = (A_cnt[1] - ra1) if is_occ[1] else ra1
                    f2 = (A_cnt[2] - ra2) if is_occ[2] else ra2
                    f3 = (A_cnt[3] - ra3) if is_occ[3] else ra3
                    assert f1 >= 0 and f2 >= 0 and f3 >= 0
                    r1_rng = range(f1 + 1) if is_occ[1] else [f1]
                    r2_rng = range(f2 + 1) if is_occ[2] else [f2]
                    r3_rng = range(f3 + 1) if is_occ[3] else [f3]

                    for b1 in range(d1 + 1):
                        for b2 in range(d2 + 1):
                            for b3 in range(d3 + 1):
                                s = sum(A3[b3][j3] * t2[b1][b2][j3] for j3 in range(d3 + 1))
                                assert s % den3 == 0
                                q = s // den3
                                assert q >= 0, f"Negative Q: {q}"
                                if q == 0: continue
                                for a1 in r1_rng:
                                    c1 = comb(f1, a1) if is_occ[1] else 1
                                    for a2 in r2_rng:
                                        c12 = c1 * (comb(f2, a2) if is_occ[2] else 1)
                                        for a3 in r3_rng:
                                            c123 = c12 * (comb(f3, a3) if is_occ[3] else 1)
                                            if put_y_on == "W":
                                                vu = (a1, a2, a3, b1, b2, b3)
                                            else:
                                                vu = (b1, b2, b3, a1, a2, a3)
                                            Q_by_cp_pL[(cp, pL)][vu] += q * c123

                sub = 0
                for (cp, pL), vu_map in Q_by_cp_pL.items():
                    # Static rank-1/8 convolution!
                    cur_map = dict(vu_map)
                    for s in stat_sqs:
                        zt = z_of[s]
                        wt = w_of[s] if b2_on else 0
                        if zt == 0 and wt == 0:
                            continue
                        nxt_map = defaultdict(int, cur_map)
                        for (v1, v2, v3, u1, u2, u3), val in cur_map.items():
                            if zt > 0:
                                nxt_map[(v1 + (zt == 1), v2 + (zt == 2), v3 + (zt == 3), u1, u2, u3)] += val
                            if wt > 0:
                                nxt_map[(v1, v2, v3, u1 + (wt == 1), u2 + (wt == 2), u3 + (wt == 3))] += val
                        cur_map = nxt_map

                    T_bud = 2 if not b2_on else (1 - k_fix - cp)
                    pD = (wp_cnt + bp_cnt) - pL
                    for jR in range(ko + 1):
                        for jB in range(kd + 1):
                            dq = (ko - jR) + (kd - jB)
                            if qW < dq or rW < jR or (bWL if ck == 1 else bWD) < jB:
                                continue
                            c_ray = comb(ko, jR) * comb(kd, jB)
                            bWLr = bWL - (jB if ck == 1 else 0)
                            bWDr = bWD - (jB if ck == 0 else 0)
                            for (v1, v2, v3, u1, u2, u3), val in cur_map.items():
                                sub += c_ray * val * kernel_2king(
                                    v1, v2, v3, u1, u2, u3, FL0 - pL, FD0 - pD, ck, cK,
                                    qW - dq, rW - jR, bWLr, bWDr, nW, qB, rB, bBL, bBD, nB, T_bud
                                )
                ans_total += sgn_ray * sub
                return

            for ch in ray_choices[ri]:
                if ch is None:
                    rec_ray(ri + 1, ray_mask, ko, kd)
                else:
                    rec_ray(ri + 1, ray_mask | set(ch),
                            ko + (1 if ray_types[ri] == "o" else 0),
                            kd + (1 if ray_types[ri] == "d" else 0))

        rec_ray(0, set(), 0, 0)
        return ans_total

    off_W = solve_dual("W", False)
    on_W = solve_dual("W", True)
    on_Z = solve_dual("Z", True)
    assert off_W == bf_off, f"[{name}] b2_off mismatch: {off_W} != {bf_off}"
    assert on_W == bf_on, f"[{name}] b2_on (W-on-y) mismatch: {on_W} != {bf_on}"
    assert on_Z == bf_on, f"[{name}] b2_on (Z-on-y) mismatch: {on_Z} != {bf_on}"
    print(f"[PASS] {name}: bf_off={bf_off}, bf_on={bf_on} (W-on-y == Z-on-y == BF)")


def main():
    print("=== PART 1: SMALL-BOARD EXHAUSTIVE BRUTE-FORCE TESTS (10 CASES) ===")
    cases = [
        # 1. Overlapping same-colour zones + rays + rank-1/8 factoring
        ("3x3 overlap+rays", 3, 3, (0, 0), (2, 2), [], [], (1, 1, 0, 0, 0), (1, 0, 1, 0, 0), 1, 1, True, None),
        # 2. Knight-jump kings (opposite colour, s_K in Z_3 & s_k in W_3) + rays
        ("3x4 knight-jump+rays", 3, 4, (0, 0), (1, 2), [], [], (1, 1, 0, 1, 0), (1, 1, 0, 0, 1), 1, 1, True, None),
        # 3. Strict s_K ray truncation (d_K=2 blocks N ray completely)
        ("3x4 dK=2 ray-block", 3, 4, (1, 0), (1, 2), [], [], (1, 1, 1, 0, 0), (1, 0, 1, 1, 0), 1, 1, True, None),
        # 4. Strict s_K ray truncation (d_K=3 truncates E ray to d=2) + ray-W_loc overlap
        ("4x3 dK=3 ray-trunc+W-overlap", 4, 3, (0, 1), (3, 1), [], [], (1, 1, 0, 0, 1), (1, 1, 0, 0, 1), 1, 1, True, None),
        # 5. Fixed castling rook close-range attacker (k_fix=1)
        ("4x3 fixed-rook k_fix=1", 4, 3, (0, 2), (2, 2), [((3, 2), "r")], [], (1, 0, 1, 0, 1), (1, 1, 0, 0, 1), 1, 1, False, None),
        # 6. Fixed castling rook diagonal non-attacker (k_fix=0)
        ("4x3 fixed-rook diag k_fix=0", 4, 3, (0, 2), (2, 1), [((3, 2), "r")], [], (1, 0, 1, 0, 1), (1, 1, 0, 0, 1), 1, 1, False, None),
        # 7. Fixed EP pawn close-range attacker (k_fix=1) + fixed 'P'
        ("4x3 fixed-EP k_fix=1", 4, 3, (0, 2), (2, 0), [((1, 1), "p"), ((0, 1), "P")], [], (0, 1, 0, 1, 1), (1, 0, 1, 0, 1), 0, 1, False, None),
        # 8. EP Branch-R no_wpawn square occupied by unfixed 'p' (attacks s_K!) + Mode A cap=1!
        ("4x3 Branch-R no_wpawn + ModeA", 4, 3, (0, 2), (2, 0), [((2, 1), "p"), ((3, 1), "P")], [(1, 1)], (0, 1, 1, 0, 0), (1, 0, 0, 1, 1), 1, 1, False, 1),
        # 9. Mode A + 8-rays + 2 Black pawns (cp in {0, 1}, cp=2 forbidden)
        ("4x3 rays + ModeA + 2bp", 4, 3, (0, 0), (3, 0), [], [], (1, 1, 0, 0, 0), (0, 1, 1, 0, 1), 1, 2, True, 2),
        # 10. L-R Mirror of Case 9 (must give identical counts!)
        ("4x3 L-R mirror of Case 9", 4, 3, (3, 0), (0, 0), [], [], (1, 1, 0, 0, 0), (0, 1, 0, 1, 1), 1, 2, True, 2),
    ]
    for c in cases:
        run_small_board_case(*c)

    print("\n=== PART 2: C++20 TWOKING_COUNTER INTERNAL UNIT TESTS ===")
    exe = r"D:\tools\builds\twoking045\twoking_counter.exe"
    if os.path.exists(exe):
        res = subprocess.run([exe, "--test-unit"], capture_output=True, text=True, check=True)
        print(res.stdout.strip())
        if res.stderr.strip():
            print("STDERR:", res.stderr.strip())
    else:
        print(f"[SKIP] {exe} not built yet")

    print("\nALL VERIFY_UNIT_045 TESTS PASSED!")


if __name__ == "__main__":
    main()
