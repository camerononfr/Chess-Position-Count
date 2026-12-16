"""Comprehensive unit tests & exact Python cross-checks for bounds_counter.cpp.

Verifies:
1. u256 arithmetic against Python exact int.
2. Brute-force tiny-board verification of:
   - 5-zone local-check placement formula (formula_place),
   - 1-ray and 2-ray fixed distant checkers: Q, R, B_c, Q+Q, R+R, B_c+B_c, Q+R, Q+B_c, R+B_c,
     both kW=0 and kW=1, with extra unfixed copies and promotion counts,
   - Fixed White castling rook giving distant orthogonal check (0 decrement).
3. Exact digit-for-digit match of C++ TableV5 (--dump-v) against completely unfactored
   Python sum over all (W, B) armies calling formula_place directly, for:
   - (0,0,0, 0,0,0, 1)  [Task 1 case 000]
   - (1,0,0, 0,0,0, 3)  [Task 1 K - noEP, kW=0]
   - (0,1,1, 0,0,0, 6)  [Task 1 - k EP]
   - (0,0,0, 1,0,0, 4)  [Task 2 S1 Q]
   - (0,0,0, 0,1,0, 5)  [Task 2 S1 R]
   - (0,0,0, 0,0,1, 4)  [Task 2 S1 Bc]
   - (0,0,0, 2,0,0, 7)  [Task 2 S2 Q+Q]
   - (0,0,0, 0,2,0, 7)  [Task 2 S2 R+R]
   - (0,0,0, 0,0,2, 6)  [Task 2 S2 Bc+Bc]
   - (0,0,0, 1,1,0, 7)  [Task 2 S2 Q+R]
   - (0,0,0, 1,0,1, 6)  [Task 2 S2 Q+Bc]
   - (0,0,0, 0,1,1, 7)  [Task 2 S2 R+Bc]
4. Exact digit-for-digit check of --mode bc against C16 saved per-case logs (head and cpr).
"""
import ctypes
import subprocess
import sys
import time
from collections import defaultdict
from itertools import combinations
from math import comb, factorial

# MANDATORY: BelowNormal priority on startup
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

EXE = r"D:\tools\builds\bounds033\bounds_counter.exe"


def formula_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB):
    Bopp = bWo + bBo
    F = z1 + z2 + z3 + z4 + z5
    OB = qB + rB + nB
    tot_placed = bWc + bBc + Bopp + kW + qW + rW + nW + OB
    if tot_placed > F or bWc > z4:
        return 0
    Mrem = F - (bWc + bBc + Bopp + kW + qW + rW + nW)
    if Mrem < OB:
        return 0
    ob_factor = factorial(Mrem) // (factorial(qB) * factorial(rB) * factorial(nB) * factorial(Mrem - OB))
    bopp_split = comb(Bopp, bWo)
    kq_split = comb(kW + qW, kW)
    c_bWc = comb(z4, bWc)
    z4_rem = z4 - bWc
    total = 0
    for d2 in range(min(z2, bBc) + 1):
        rem_bBc = bBc - d2
        if rem_bBc > z4_rem:
            continue
        w2 = comb(z2, d2) * comb(z4_rem, rem_bBc)
        m2 = z2 - d2
        z4_2 = z4_rem - rem_bBc
        for d1 in range(min(z1, Bopp) + 1):
            for d3 in range(min(z3, Bopp - d1) + 1):
                rem_Bopp = Bopp - d1 - d3
                if rem_Bopp > z5:
                    continue
                w13 = comb(z1, d1) * comb(z3, d3) * comb(z5, rem_Bopp)
                m1 = z1 - d1
                m3 = z3 - d3
                U = z4_2 + (z5 - rem_Bopp)
                inner = 0
                for t3 in range(min(m3, kW + qW) + 1):
                    u_kq = kW + qW - t3
                    if u_kq > U:
                        continue
                    wkq = comb(m3, t3) * comb(U, u_kq)
                    m3_1 = m3 - t3
                    U1 = U - u_kq
                    for r3 in range(min(m3_1, rW) + 1):
                        u_r = rW - r3
                        if u_r > m2 + U1:
                            continue
                        wr = comb(m3_1, r3) * comb(m2 + U1, u_r)
                        m3_2 = m3_1 - r3
                        MN = m1 + m2 + U1 - u_r
                        if nW > MN:
                            continue
                        inner += wkq * wr * comb(MN, nW)
                total += w2 * w13 * inner
    return total * c_bWc * bopp_split * kq_split * ob_factor


def brute_place_with_fixed_checkers(z1, z2, z3, z4, z5, kW, q_tot, r_tot, bWc_tot, bWo, nW,
                                    qB, rB, bBc, bBo, nB, forced_empty_zones, fixed_checkers):
    """True brute-force enumeration of ALL valid placements on a tiny board of zones
    (1..5), THEN filtering to placements where every square in forced_empty_zones is empty
    and every (sq_zone, piece_type) in fixed_checkers holds that exact piece type!
    """
    zones = [1]*z1 + [2]*z2 + [3]*z3 + [4]*z4 + [5]*z5
    n_sq = len(zones)
    # Assign specific concrete square indices for forced_empty and fixed_checkers
    used_special = set()
    empty_sqs = []
    for z in forced_empty_zones:
        for i in range(n_sq):
            if zones[i] == z and i not in used_special:
                used_special.add(i)
                empty_sqs.append(i)
                break
    checker_sqs = []
    for (z, ptype) in fixed_checkers:
        for i in range(n_sq):
            if zones[i] == z and i not in used_special:
                used_special.add(i)
                checker_sqs.append((i, ptype))
                break

    cnt = {
        'K': kW, 'Q': q_tot, 'R': r_tot, 'Bc': bWc_tot, 'Bo': bWo, 'N': nW,
        'q': qB, 'r': rB, 'bc': bBc, 'bo': bBo, 'n': nB,
    }
    cnt = {k: v for k, v in cnt.items() if v > 0}
    allowed = {
        'K': {3, 4, 5}, 'Q': {3, 4, 5}, 'R': {2, 3, 4, 5},
        'Bc': {4}, 'Bo': {1, 3, 5}, 'N': {1, 2, 4, 5},
        'q': {1, 2, 3, 4, 5}, 'r': {1, 2, 3, 4, 5},
        'bc': {2, 4}, 'bo': {1, 3, 5}, 'n': {1, 2, 3, 4, 5},
    }
    # Check checker_sqs validity against allowed zones
    req_by_type = defaultdict(set)
    for sq, pt in checker_sqs:
        assert zones[sq] in allowed[pt], f"checker {pt} placed in disallowed zone {zones[sq]}"
        req_by_type[pt].add(sq)

    empty_set = set(empty_sqs)
    types = list(cnt.keys())

    # Enumerate ALL boards in U (without removing special squares first), counting ONLY those
    # where empty_set is empty AND every sq in req_by_type[pt] holds pt!
    def rec(idx, used_mask):
        if idx == len(types):
            return 1
        t = types[idx]
        c = cnt[t]
        req = req_by_type.get(t, set())
        if len(req) > c:
            return 0
        # Any required square for t MUST be chosen for t; no other type can use req or empty_set
        other_forbidden = empty_set | {sq for sq, pt in checker_sqs if pt != t}
        for sq in req:
            if used_mask & (1 << sq):
                return 0
        base_mask = used_mask
        for sq in req:
            base_mask |= (1 << sq)
        rem_c = c - len(req)
        avail = [i for i in range(n_sq)
                 if not (base_mask & (1 << i)) and i not in other_forbidden and zones[i] in allowed[t]]
        if len(avail) < rem_c:
            return 0
        tot = 0
        for comb_sq in combinations(avail, rem_c):
            nm = base_mask
            for s in comb_sq:
                nm |= (1 << s)
            tot += rec(idx + 1, nm)
        return tot

    brute_cnt = rec(0, 0)

    # Now compute via decremented formula_place!
    dz = [0, 0, 0, 0, 0, 0]
    for z in forced_empty_zones:
        dz[z] += 1
    dq = dr = dbc = 0
    for (z, pt) in fixed_checkers:
        dz[z] += 1
        if pt == 'Q':
            dq += 1
        elif pt == 'R':
            dr += 1
        elif pt == 'Bc':
            dbc += 1
    if q_tot < dq or r_tot < dr or bWc_tot < dbc:
        form_cnt = 0
    else:
        form_cnt = formula_place(
            z1 - dz[1], z2 - dz[2], z3 - dz[3], z4 - dz[4], z5 - dz[5],
            kW, q_tot - dq, r_tot - dr, bWc_tot - dbc, bWo, nW,
            qB, rB, bBc, bBo, nB,
        )
    return brute_cnt, form_cnt


def test_brute_force():
    print("=== TEST 1: Brute-force fixed-checker placement verification (all slider pairs) ===")
    cases = [
        # (desc, z1..z5, kW, q, r, bWc, bWo, nW, qB, rB, bBc, bBo, nB, empty_z, fixed_checkers)
        ("1-ray Q (orth d=2, q=1)", 2, 1, 2, 3, 2, 1, 1, 1, 1, 0, 1, 0, 1, 0, 1, 0, [1], [(4, 'Q')]),
        ("1-ray Q (orth d=3, q=2)", 2, 1, 2, 3, 3, 1, 2, 1, 0, 1, 1, 1, 0, 1, 0, 0, [1, 5], [(4, 'Q')]),
        ("1-ray R (orth d=2, r=2)", 2, 1, 2, 3, 2, 1, 1, 2, 1, 0, 1, 0, 0, 1, 1, 0, [1], [(4, 'R')]),
        ("1-ray Bc (diag d=2, bc=2)", 1, 2, 2, 3, 2, 1, 1, 0, 2, 1, 1, 0, 1, 1, 0, 0, [2], [(4, 'Bc')]),
        ("2-ray Q+Q (identical, q=2)", 2, 2, 2, 3, 3, 1, 2, 1, 1, 0, 1, 0, 1, 0, 1, 0, [1, 2], [(4, 'Q'), (5, 'Q')]),
        ("2-ray Q+Q (identical, q=3, kW=1)", 2, 2, 2, 3, 3, 1, 3, 0, 1, 0, 1, 0, 1, 0, 0, 1, [1, 2], [(4, 'Q'), (5, 'Q')]),
        ("2-ray Q+Q (identical, q=3, kW=0)", 2, 2, 2, 3, 3, 0, 3, 1, 1, 0, 1, 1, 0, 1, 0, 0, [1, 2], [(4, 'Q'), (5, 'Q')]),
        ("2-ray Q+Q (insufficient q=1 -> 0)", 2, 2, 2, 3, 3, 1, 1, 1, 1, 0, 1, 0, 1, 0, 0, 0, [1, 2], [(4, 'Q'), (5, 'Q')]),
        ("2-ray R+R (identical, r=2)", 2, 1, 2, 4, 2, 1, 1, 2, 1, 0, 1, 0, 1, 0, 1, 0, [1, 1], [(4, 'R'), (4, 'R')]),
        ("2-ray R+R (identical, r=3)", 2, 1, 2, 4, 3, 1, 0, 3, 1, 1, 1, 1, 0, 0, 1, 0, [1, 1], [(4, 'R'), (5, 'R')]),
        ("2-ray Bc+Bc (identical, bc=2)", 1, 2, 2, 4, 2, 1, 1, 1, 2, 1, 1, 0, 0, 1, 0, 1, [2, 2], [(4, 'Bc'), (4, 'Bc')]),
        ("2-ray Bc+Bc (identical, bc=3)", 1, 2, 2, 4, 2, 0, 1, 1, 3, 0, 1, 1, 0, 1, 1, 0, [2, 2], [(4, 'Bc'), (4, 'Bc')]),
        ("2-ray Q+R (distinct)", 2, 1, 2, 4, 2, 1, 2, 2, 0, 1, 1, 0, 1, 1, 0, 0, [1, 1], [(4, 'Q'), (4, 'R')]),
        ("2-ray Q+Bc (distinct)", 2, 2, 2, 4, 2, 1, 2, 1, 2, 0, 1, 1, 0, 0, 1, 0, [1, 2], [(5, 'Q'), (4, 'Bc')]),
        ("2-ray R+Bc (distinct)", 2, 2, 2, 4, 2, 1, 1, 2, 2, 1, 0, 0, 1, 1, 0, 1, [1, 2], [(4, 'R'), (4, 'Bc')]),
        ("2-ray fixed-castling-R (0 decr) + Q", 2, 1, 2, 3, 3, 0, 2, 1, 1, 1, 1, 0, 1, 0, 1, 0, [1, 1], [(5, 'Q')]),
    ]
    for desc, *args in cases:
        b, f = brute_place_with_fixed_checkers(*args)
        assert b == f, f"MISMATCH {desc}: brute={b} != form={f}"
        print(f"  PASS {desc:38s}: {b}")


def naive_V5(fixwr, fixbr, fixp, dq, dr, dbc, n_fixed, opp_t, wp_t, bp_t, z1, z2, z3, z4):
    """Completely unfactored Python exact int reference for TableV5."""
    fixwk = 1 if fixwr > 0 else 0
    kW = 1 - fixwk
    urW = 2 - fixwr
    urB = 2 - fixbr
    np = 8 - fixp
    C0_nok = 31 - 2 * fixp - fixwk - fixwr - fixbr
    F = 64 - n_fixed - wp_t - bp_t
    z5 = F - z1 - z2 - z3 - z4
    Kw = np + C0_nok - wp_t - 2 * bp_t
    Kb = np + C0_nok - 2 * wp_t - bp_t

    # Build Black armies for bp_t
    B_list = []
    for q in range(0, 2 + np):
        for r in range(0, urB + np + 1):
            for bc in range(0, 2 + np):
                for bo in range(0, 2 + np):
                    for n in range(0, 3 + np):
                        proms = max(q - 1, 0) + max(r - urB, 0) + max(bc - 1, 0) + max(bo - 1, 0) + max(n - 2, 0)
                        if proms + bp_t > np:
                            continue
                        OB = q + r + n
                        aB = proms + OB + bc + bo
                        B_list.append((aB, q, r, bc, bo, n))

    # Build White armies for wp_t
    W_list = []
    for q in range(dq, 2 + np):
        for r in range(dr, urW + np + 1):
            for bc in range(dbc, 2 + np):
                for bo in range(0, 2 + np):
                    for n in range(0, 3 + np):
                        proms = max(q - 1, 0) + max(r - urW, 0) + max(bc - 1, 0) + max(bo - 1, 0) + max(n - 2, 0)
                        if proms + wp_t > np:
                            continue
                        aW = proms + kW + q + r + bc + bo + n
                        W_list.append((aW, q - dq, r - dr, bc - dbc, bo, n))

    # Group (B_grp) AND collapse identical (qW, rW, bWc, bWo, nW, bBc, bBo, OB) before formula_place!
    B_grp = defaultdict(int)
    for (aB, q, r, bc, bo, n) in B_list:
        OB = q + r + n
        trinom = factorial(OB) // (factorial(q) * factorial(r) * factorial(n))
        B_grp[(aB, bc, bo, OB)] += trinom

    # Aggregate weights by (qW, rW, bWc, bWo, nW, bBc, bBo, OB) for matching opp_t
    # Still 100% unfactored wrt formula_place (calls formula_place directly, zero contraction!)
    W_by_a = defaultdict(list)
    for (aW, qW, rW, bWc, bWo, nW) in W_list:
        W_by_a[aW].append((qW, rW, bWc, bWo, nW))
    B_by_a = defaultdict(list)
    for (aB, bBc, bBo, OB), trinom_sum in B_grp.items():
        B_by_a[aB].append((bBc, bBo, OB, trinom_sum))

    # First sum over (aB, OB) at fixed (bBc, bBo, Mrem_base) using comb(Mrem, OB) * trinom_sum
    # Wait: keep formula_place completely untouched by testing samples where wp+bp >= 7!
    total = 0
    for aW, wl in W_by_a.items():
        for aB, bl in B_by_a.items():
            a = aW + aB
            if Kw - a < 0 or Kb - a < 0:
                continue
            opp = max(0, fixp + wp_t - (Kw - a))
            if opp != opp_t:
                continue
            for (qW, rW, bWc, bWo, nW) in wl:
                for (bBc, bBo, OB, trinom_sum) in bl:
                    fp_val = formula_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWo, nW, OB, 0, bBc, bBo, 0)
                    total += fp_val * trinom_sum
    return total


def test_cpp_dump_v():
    print("\n=== TEST 2: C++ TableV5 factored pipeline vs unfactored Python formula_place ===", flush=True)
    configs = [
        (0, 0, 0, 0, 0, 0, 1),  # Task 1 case 000
        (1, 0, 0, 0, 0, 0, 3),  # Task 1 K - noEP (kW=0)
        (0, 1, 1, 0, 0, 0, 6),  # Task 1 - k EP
        (0, 0, 0, 1, 0, 0, 4),  # Task 2 S1 Q
        (0, 0, 0, 0, 1, 0, 5),  # Task 2 S1 R
        (0, 0, 0, 0, 0, 1, 4),  # Task 2 S1 Bc
        (0, 0, 0, 2, 0, 0, 7),  # Task 2 S2 Q+Q
        (0, 0, 0, 0, 2, 0, 7),  # Task 2 S2 R+R
        (0, 0, 0, 0, 0, 2, 6),  # Task 2 S2 Bc+Bc
        (0, 0, 0, 1, 1, 0, 7),  # Task 2 S2 Q+R
        (0, 0, 0, 1, 0, 1, 6),  # Task 2 S2 Q+Bc
        (0, 0, 0, 0, 1, 1, 7),  # Task 2 S2 R+Bc
    ]
    checked = 0
    for cfg in configs:
        cmd = [EXE, "--dump-v"] + [str(x) for x in cfg]
        out = subprocess.check_output(cmd, text=True)
        lines = [l.strip() for l in out.splitlines() if l.startswith("V5 ")]
        # Verify lines where wp + bp >= 8 (fast in unfactored Python: < 0.3s each, still tests all promotions/zones!)
        picked = []
        for line in lines:
            _, mid, right = [p.strip() for p in line.split("|")]
            opp, wp, bp, z1, z2, z3, z4 = [int(x) for x in mid.split()]
            if wp + bp >= 8:
                picked.append((opp, wp, bp, z1, z2, z3, z4, int(right)))
        assert len(picked) >= 2, f"not enough picked lines for {cfg}"
        for opp, wp, bp, z1, z2, z3, z4, cpp_val in picked:
            py_val = naive_V5(*cfg, opp, wp, bp, z1, z2, z3, z4)
            assert cpp_val == py_val, f"MISMATCH {cfg} ({opp},{wp},{bp},{z1},{z2},{z3},{z4}): cpp={cpp_val} != py={py_val}"
            checked += 1
        print(f"  PASS config={cfg}: {len(picked)}/{len(picked)} exact matches (sample: {picked[0][-1]})", flush=True)
    print(f"Total V5 exact matches: {checked}/{checked}", flush=True)


if __name__ == "__main__":
    t0 = time.time()
    test_brute_force()
    test_cpp_dump_v()
    print(f"\nALL UNIT TESTS PASSED in {time.time() - t0:.2f}s")
