"""V-P Clean-Room Test 1: Brute-force verification of our independent Inclusion-Exclusion
5-zone placement formula (completely different derivation from notes/overlooked-ideas.md).
"""
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

import random
from itertools import combinations
from math import comb, factorial


def fp(n, k):
    if k < 0 or n < 0 or k > n:
        return 0
    out = 1
    for i in range(k):
        out *= n - i
    return out


def ie_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB):
    """Independent signed Inclusion-Exclusion over forbidden squares in Z1, Z2, Z3.
    Does NOT use the positive sequential formula_place from overlooked-ideas.md.
    """
    F = z1 + z2 + z3 + z4 + z5
    Fc = z2 + z4
    Fopp = z1 + z3 + z5
    sKQ = kW + qW
    oB = qB + rB + nB
    Bopp = bWopp + bBopp

    if kW + qW + rW + bWc + bWopp + nW + qB + rB + bBc + bBopp + nB > F:
        return 0

    b_denom = factorial(bWopp) * factorial(bBopp) * factorial(bBc) * factorial(qB) * factorial(rB) * factorial(nB)
    kq_split = comb(sKQ, kW)

    total_num = 0
    for u1 in range(min(z1, sKQ + rW) + 1):
        c1 = comb(z1, u1)
        for u2 in range(min(z2, sKQ + bWc) + 1):
            c2 = comb(z2, u2)
            for u3 in range(min(z3, nW) + 1):
                c3 = comb(z3, u3)
                sign = -1 if ((u1 + u2 + u3) & 1) else 1
                f_opp_ways = fp(Fopp - u1 - u3, Bopp)
                if f_opp_ways == 0:
                    continue
                nW_rem = nW - u3
                fnW = factorial(nW_rem)
                for v1_kq in range(max(0, u1 - rW), min(u1, sKQ) + 1):
                    v1_r = u1 - v1_kq
                    rW_rem = rW - v1_r
                    frW = factorial(rW_rem)
                    w1 = comb(u1, v1_kq)
                    for v2_kq in range(max(0, u2 - bWc), min(u2, sKQ - v1_kq) + 1):
                        v2_b = u2 - v2_kq
                        bWc_rem = bWc - v2_b
                        sKQ_rem = sKQ - v1_kq - v2_kq
                        f_c_ways = fp(Fc - u2, bWc_rem + bBc)
                        if f_c_ways == 0:
                            continue
                        F_nb = F - u1 - u2 - u3 - (bWc_rem + bBc) - Bopp
                        o_rem = sKQ_rem + rW_rem + nW_rem + oB
                        f_nb_ways = fp(F_nb, o_rem)
                        if f_nb_ways == 0:
                            continue
                        w2 = comb(u2, v2_kq)
                        w_denom = factorial(bWc_rem) * factorial(sKQ_rem) * frW * fnW
                        term_num = c1 * c2 * c3 * w1 * w2 * f_c_ways * f_opp_ways * f_nb_ways * kq_split
                        # Exact integer division for this term? Check!
                        denom = b_denom * w_denom
                        assert term_num % denom == 0, f"non-integer term: {term_num} / {denom}"
                        total_num += sign * (term_num // denom)
    return total_num


def ie_place_adjk(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB):
    """IE formula when ONLY adjacent kings (K forbidden in Z1 union Z2) are excluded."""
    F = z1 + z2 + z3 + z4 + z5
    Fc = z2 + z4
    Fopp = z1 + z3 + z5
    oW = kW + qW + rW + nW
    oB = qB + rB + nB
    Bc = bWc + bBc
    Bopp = bWopp + bBopp
    denom_all = (factorial(kW) * factorial(qW) * factorial(rW) * factorial(bWc) * factorial(bWopp) * factorial(nW)
                 * factorial(qB) * factorial(rB) * factorial(bBc) * factorial(bBopp) * factorial(nB))
    # u = 0: unrestricted placement
    t0 = fp(Fc, Bc) * fp(Fopp, Bopp) * fp(F - Bc - Bopp, oW + oB)
    assert t0 % denom_all == 0
    ans = t0 // denom_all
    if kW == 1:
        # Subtract K in Z1 (z1 ways, removes 1 colour-opp square) and K in Z2 (z2 ways, removes 1 colour-c square)
        denom_nok = denom_all  # since kW=1, 1! = 0! = 1
        t1 = z1 * fp(Fc, Bc) * fp(Fopp - 1, Bopp) * fp(F - 1 - Bc - Bopp, oW - 1 + oB)
        t2 = z2 * fp(Fc - 1, Bc) * fp(Fopp, Bopp) * fp(F - 1 - Bc - Bopp, oW - 1 + oB)
        assert t1 % denom_nok == 0 and t2 % denom_nok == 0
        ans -= (t1 + t2) // denom_nok
    return ans


def brute_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB, mode="local"):
    zones = [1]*z1 + [2]*z2 + [3]*z3 + [4]*z4 + [5]*z5
    cnt = {
        'K': kW, 'Q': qW, 'R': rW, 'Bc': bWc, 'Bo': bWopp, 'N': nW,
        'q': qB, 'r': rB, 'bc': bBc, 'bo': bBopp, 'n': nB,
    }
    cnt = {k: v for k, v in cnt.items() if v > 0}
    if mode == "local":
        allowed = {
            'K': {3, 4, 5}, 'Q': {3, 4, 5}, 'R': {2, 3, 4, 5},
            'Bc': {4}, 'Bo': {1, 3, 5}, 'N': {1, 2, 4, 5},
            'q': {1, 2, 3, 4, 5}, 'r': {1, 2, 3, 4, 5},
            'bc': {2, 4}, 'bo': {1, 3, 5}, 'n': {1, 2, 3, 4, 5},
        }
    elif mode == "adjk":
        allowed = {
            'K': {3, 4, 5}, 'Q': {1, 2, 3, 4, 5}, 'R': {1, 2, 3, 4, 5},
            'Bc': {2, 4}, 'Bo': {1, 3, 5}, 'N': {1, 2, 3, 4, 5},
            'q': {1, 2, 3, 4, 5}, 'r': {1, 2, 3, 4, 5},
            'bc': {2, 4}, 'bo': {1, 3, 5}, 'n': {1, 2, 3, 4, 5},
        }
    types = list(cnt.keys())

    def rec(idx, used_mask):
        if idx == len(types):
            return 1
        t = types[idx]
        c = cnt[t]
        avail = [i for i, z in enumerate(zones) if not (used_mask & (1 << i)) and z in allowed[t]]
        if len(avail) < c:
            return 0
        tot = 0
        for comb_sq in combinations(avail, c):
            nm = used_mask
            for s in comb_sq:
                nm |= (1 << s)
            tot += rec(idx + 1, nm)
        return tot

    return rec(0, 0)


if __name__ == "__main__":
    rng = random.Random(20261206)
    fixed_tests = [
        (2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 0, 1, 0, 1),
        (1, 2, 3, 2, 2, 1, 0, 2, 0, 1, 1, 0, 1, 1, 1, 0),
        (2, 1, 2, 3, 2, 0, 2, 1, 1, 0, 2, 1, 1, 0, 1, 0),
        (0, 2, 3, 2, 3, 1, 1, 0, 1, 2, 1, 0, 0, 1, 1, 1),
        (3, 2, 2, 2, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1),
        (1, 1, 4, 2, 2, 1, 1, 1, 1, 1, 1, 0, 1, 0, 0, 1),
        (2, 2, 3, 2, 1, 0, 1, 2, 1, 1, 1, 1, 1, 0, 0, 0),
        (4, 4, 0, 1, 1, 1, 2, 1, 1, 0, 2, 0, 1, 1, 0, 0),
        (0, 0, 5, 2, 2, 1, 0, 0, 0, 2, 3, 1, 0, 1, 0, 0),
        (3, 3, 3, 0, 1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1),
        (2, 2, 2, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    ]
    for i, args in enumerate(fixed_tests):
        v_ie = ie_place(*args)
        v_br = brute_place(*args, mode="local")
        assert v_ie == v_br, f"local mismatch fixed {i}: {v_ie} != {v_br}"
        a_ie = ie_place_adjk(*args)
        a_br = brute_place(*args, mode="adjk")
        assert a_ie == a_br, f"adjk mismatch fixed {i}: {a_ie} != {a_br}"
    print(f"Fixed tests: {len(fixed_tests)}/{len(fixed_tests)} PASS (local + adjk)")

    n_rand = 60
    for i in range(n_rand):
        z = [rng.randint(0, 3), rng.randint(0, 3), rng.randint(0, 4), rng.randint(0, 3), rng.randint(0, 3)]
        if sum(z) > 10:
            z = [x // 2 for x in z]
        kW = rng.randint(0, 1)
        pieces = [rng.randint(0, 2) for _ in range(10)]
        # keep brute force fast: total pieces <= 8
        while kW + sum(pieces) > 8:
            idx = rng.randrange(10)
            if pieces[idx] > 0:
                pieces[idx] -= 1
        args = tuple(z) + (kW,) + tuple(pieces)
        v_ie = ie_place(*args)
        v_br = brute_place(*args, mode="local")
        assert v_ie == v_br, f"local mismatch rand {i}: {args} -> {v_ie} != {v_br}"
        a_ie = ie_place_adjk(*args)
        a_br = brute_place(*args, mode="adjk")
        assert a_ie == a_br, f"adjk mismatch rand {i}: {args} -> {a_ie} != {a_br}"
    print(f"Random tests: {n_rand}/{n_rand} PASS (local + adjk)")
