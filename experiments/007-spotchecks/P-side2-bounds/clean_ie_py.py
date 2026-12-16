"""V-P (verifier-bounds) Pure-Python Arbitrary-Precision Clean-Room Verifier (clean_ie_py.py).

Uses Python exact arbitrary-precision `int` (zero fixed-width overflow possibility)
with our independent Signed Inclusion-Exclusion + coordinate-based per-file pawn DP.
Used to cross-check both clean_ie_counter.cpp and @bounds on individual king squares
(a1, a4, b2, d4, e1, d7, e8) and castling/EP slices for Task 1 (bc, adjk, local)
and Task 2 (Bonferroni-2 U, S1, S2).
"""
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

import argparse
import sys
import time
from collections import defaultdict
from math import comb, factorial

F16 = factorial(16)
FACT = [factorial(i) for i in range(21)]
FP = [[0] * 33 for _ in range(65)]
for _n in range(65):
    FP[_n][0] = 1
    for _k in range(1, min(_n, 32) + 1):
        FP[_n][_k] = FP[_n][_k - 1] * (_n - _k + 1)

FREE, NO_PAWN, NO_WPAWN, FIXED_WP, FIXED_BP = 0, 1, 2, 3, 4
RAY_DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def sq_light(f, r):
    return 1 if (f + r) % 2 == 0 else 0


def parse_sq(s):
    return (ord(s[0]) - ord('a'), int(s[1]))


def sq_name(f, r):
    return chr(ord('a') + f) + str(r)


def zone_of(f, r, fk, rk):
    df, dr = abs(f - fk), abs(r - rk)
    if df + dr == 1:
        return 1
    if df == 1 and dr == 1:
        return 2
    if (df, dr) in ((1, 2), (2, 1)):
        return 3
    return 0


def build_white_ie(fixwr, fixp, mode, fQ=0, fR=0, fBc=0, cap_u=(4, 4, 8)):
    urW = 2 - fixwr
    fixwk = 1 if fixwr > 0 else 0
    kW = 1 - fixwk
    np_ = 8 - fixp
    u1_cap, u2_cap, u3_cap = cap_u
    maps = defaultdict(lambda: defaultdict(int))

    for q in range(fQ, 2 + np_):
        pq = max(q - 1, 0)
        for r in range(fR, urW + np_ + 1):
            pr = pq + max(r - urW, 0)
            if pr > np_:
                continue
            for b1 in range(fBc, 2 + np_):
                pb1 = pr + max(b1 - 1, 0)
                if pb1 > np_:
                    continue
                for b2 in range(0, 2 + np_):
                    pb2 = pb1 + max(b2 - 1, 0)
                    if pb2 > np_:
                        continue
                    for n in range(0, 3 + np_):
                        proms = pb2 + max(n - 2, 0)
                        if proms > np_:
                            continue
                        aW = proms + (kW + q + r + b1 + b2 + n)
                        qU, rU, b1U, b2U, nU = q - fQ, r - fR, b1 - fBc, b2, n
                        sKQ = kW + qU
                        oW_base = sKQ + rU + nU
                        max_p = np_ - proms

                        if mode == 'bc':
                            denom = FACT[kW] * FACT[qU] * FACT[rU] * FACT[b1U] * FACT[b2U] * FACT[nU]
                            w = F16 // denom
                            for p in range(max_p + 1):
                                maps[(p, 0, 0, 0)][(aW, b1U, b2U, oW_base)] += w
                        elif mode == 'adjk':
                            denom = FACT[kW] * FACT[qU] * FACT[rU] * FACT[b1U] * FACT[b2U] * FACT[nU]
                            w = F16 // denom
                            for p in range(max_p + 1):
                                maps[(p, 0, 0, 0)][(aW, b1U, b2U, oW_base)] += w
                                if kW == 1:
                                    maps[(p, 1, 0, 0)][(aW, b1U, b2U, oW_base - 1)] -= w
                                    maps[(p, 0, 1, 0)][(aW, b1U, b2U, oW_base - 1)] -= w
                        else:
                            kq_split = comb(sKQ, kW)
                            for u1 in range(min(u1_cap, sKQ + rU) + 1):
                                for u2 in range(min(u2_cap, sKQ + b1U) + 1):
                                    for u3 in range(min(u3_cap, nU) + 1):
                                        sign = -1 if ((u1 + u2 + u3) & 1) else 1
                                        n_rem = nU - u3
                                        fn_b2 = FACT[n_rem] * FACT[b2U]
                                        for v1_kq in range(max(0, u1 - rU), min(u1, sKQ) + 1):
                                            v1_r = u1 - v1_kq
                                            r_rem = rU - v1_r
                                            w1 = comb(u1, v1_kq)
                                            for v2_kq in range(max(0, u2 - b1U), min(u2, sKQ - v1_kq) + 1):
                                                v2_b = u2 - v2_kq
                                                b1_rem = b1U - v2_b
                                                sKQ_rem = sKQ - v1_kq - v2_kq
                                                oW_rem = sKQ_rem + r_rem + n_rem
                                                denom = fn_b2 * FACT[sKQ_rem] * FACT[r_rem] * FACT[b1_rem]
                                                w = sign * (F16 // denom) * kq_split * w1 * comb(u2, v2_kq)
                                                key = (aW, b1_rem, b2U, oW_rem)
                                                for p in range(max_p + 1):
                                                    maps[(p, u1, u2, u3)][key] += w

    out = {}
    for k, mp in maps.items():
        lst = [(aW, b1, b2, oW, w) for (aW, b1, b2, oW), w in mp.items() if w != 0]
        if lst:
            out[k] = lst
    return out


def build_black_collapsed(fixbr, fixp):
    urB = 2 - fixbr
    fixbk = 1 if fixbr > 0 else 0
    kB_orig = 1 - fixbk
    np_ = 8 - fixp
    maps = [defaultdict(int) for _ in range(9)]
    for q in range(0, 2 + np_):
        pq = max(q - 1, 0)
        for r in range(0, urB + np_ + 1):
            pr = pq + max(r - urB, 0)
            if pr > np_:
                continue
            for b1 in range(0, 2 + np_):
                pb1 = pr + max(b1 - 1, 0)
                if pb1 > np_:
                    continue
                for b2 in range(0, 2 + np_):
                    pb2 = pb1 + max(b2 - 1, 0)
                    if pb2 > np_:
                        continue
                    for n in range(0, 3 + np_):
                        proms = pb2 + max(n - 2, 0)
                        if proms > np_:
                            continue
                        pcsU = q + r + b1 + b2 + n
                        aB = proms + kB_orig + pcsU
                        oB = q + r + n
                        w = F16 // (FACT[q] * FACT[r] * FACT[b1] * FACT[b2] * FACT[n])
                        for p in range(np_ - proms + 1):
                            maps[p][(aB, pcsU, b1, b2, oB)] += w
    by_bp_aB = []
    for p in range(9):
        grp = defaultdict(list)
        for (aB, pcsU, b1, b2, oB), w in maps[p].items():
            grp[(aB, pcsU)].append((b1, b2, oB, w))
        by_aB = defaultdict(list)
        for (aB, pcsU), lst in grp.items():
            by_aB[aB].append((pcsU, lst))
        by_bp_aB.append(dict(by_aB))
    return by_bp_aB


def add_board_moments_py(sk, fixp, wf, bf, castle_sqs, extra_blocked, mode, variant, mult, agg):
    fk, rk = sk
    ck = sq_light(fk, rk)
    np_ = 8 - fixp
    blocked = {sk} | set(castle_sqs) | set(extra_blocked)
    if fixp == 1:
        blocked |= {(wf, 5), (bf, 5), (bf, 6), (bf, 7)}

    Z1_0 = Z2_0 = Z3_0 = Fc_0 = F_0 = 0
    for f in range(8):
        for r in range(1, 9):
            if (f, r) in blocked:
                continue
            F_0 += 1
            if sq_light(f, r) == ck:
                Fc_0 += 1
            z = zone_of(f, r, fk, rk)
            if z == 1: Z1_0 += 1
            elif z == 2: Z2_0 += 1
            elif z == 3: Z3_0 += 1

    track_z1 = (mode != 'bc')
    track_z2 = (mode != 'bc')
    track_z3 = (mode == 'local')

    def file_poly(f, is_near):
        st = {}
        for r in range(2, 8):
            if fixp == 1 and f == wf and r == 5: st[r] = FIXED_WP
            elif fixp == 1 and f == bf and r == 5: st[r] = FIXED_BP
            elif (f, r) in blocked: st[r] = NO_PAWN
            elif mode == 'local' and r == rk - 1 and abs(f - fk) == 1: st[r] = NO_WPAWN
            else: st[r] = FREE
        is_ep = (fixp == 1 and (f == wf or f == bf))
        opts = [None]
        for i in range(2, 8):
            if st[i] not in (FREE, FIXED_WP):
                continue
            for j in range(i + 1, 8):
                if st[j] not in (FREE, FIXED_BP, NO_WPAWN):
                    continue
                if any(st[x] in (FIXED_WP, FIXED_BP) for x in range(i + 1, j)):
                    continue
                if is_ep and variant == 'cpr' and st[i] != FIXED_WP and st[j] != FIXED_BP:
                    continue
                opts.append((i, j))

        res = defaultdict(int)
        for opt in opts:
            o = 0 if opt is None else 1
            dw = db = p1 = p2 = p3 = pc = 0
            used_sand = set()
            if opt is not None:
                i, j = opt
                used_sand = set(range(i, j + 1))
                if st[i] == FREE:
                    dw += 1
                    if sq_light(f, i) == ck: pc += 1
                    if is_near:
                        z = zone_of(f, i, fk, rk)
                        if z == 1 and track_z1: p1 += 1
                        elif z == 2 and track_z2: p2 += 1
                        elif z == 3 and track_z3: p3 += 1
                if st[j] in (FREE, NO_WPAWN):
                    db += 1
                    if sq_light(f, j) == ck: pc += 1
                    if is_near:
                        z = zone_of(f, j, fk, rk)
                        if z == 1 and track_z1: p1 += 1
                        elif z == 2 and track_z2: p2 += 1
                        elif z == 3 and track_z3: p3 += 1
            cur = {(o, dw, db, p1, p2, p3, pc): 1}
            for r in range(2, 8):
                if r in used_sand or st[r] in (NO_PAWN, FIXED_WP, FIXED_BP):
                    continue
                ic = 1 if sq_light(f, r) == ck else 0
                z1 = z2 = z3 = 0
                if is_near:
                    z = zone_of(f, r, fk, rk)
                    if z == 1 and track_z1: z1 = 1
                    elif z == 2 and track_z2: z2 = 1
                    elif z == 3 and track_z3: z3 = 1
                nxt = defaultdict(int)
                for (co, cw, cb, c1, c2, c3, cc), val in cur.items():
                    nxt[(co, cw, cb, c1, c2, c3, cc)] += val
                    nxt[(co, cw, cb + 1, c1 + z1, c2 + z2, c3 + z3, cc + ic)] += val
                    if st[r] == FREE:
                        nxt[(co, cw + 1, cb, c1 + z1, c2 + z2, c3 + z3, cc + ic)] += val
                cur = nxt
            for k, v in cur.items():
                res[k] += v
        return list(res.items())

    dp = {(0, 0, 0, 0, 0, 0, 0): 1}
    # Far files first, then near files
    far_f = [f for f in range(8) if not ((track_z1 or track_z2 or track_z3) and abs(f - fk) <= 2)]
    near_f = [f for f in range(8) if ((track_z1 or track_z2 or track_z3) and abs(f - fk) <= 2)]
    for f in far_f:
        fs = file_poly(f, False)
        nd = defaultdict(int)
        for (o, w, b, _, _, _, pc), v in dp.items():
            for (fo, fw, fb, _, _, _, fpc), fv in fs:
                no, nw, nb = o + fo, w + fw, b + fb
                if no <= 8 and nw <= np_ and nb <= np_:
                    nd[(no, nw, nb, 0, 0, 0, pc + fpc)] += v * fv
        dp = nd
    for f in near_f:
        fs = file_poly(f, True)
        nd = defaultdict(int)
        for (o, w, b, p1, p2, p3, pc), v in dp.items():
            for (fo, fw, fb, fp1, fp2, fp3, fpc), fv in fs:
                no, nw, nb = o + fo, w + fw, b + fb
                if no <= 8 and nw <= np_ and nb <= np_:
                    nd[(no, nw, nb, p1 + fp1, p2 + fp2, p3 + fp3, pc + fpc)] += v * fv
        dp = nd

    # Convert to moments (u1, u2, u3, Xc, Xopp)
    max_u1 = 0 if mode == 'bc' else (1 if mode == 'adjk' else Z1_0)
    max_u2 = 0 if mode == 'bc' else (1 if mode == 'adjk' else Z2_0)
    max_u3 = Z3_0 if mode == 'local' else 0

    for (o, wp, bp, p1, p2, p3, pc), val in dp.items():
        F = F_0 - wp - bp
        Fc = Fc_0 - pc
        Fopp = F - Fc
        z1 = (Z1_0 - p1) if track_z1 else 0
        z2 = (Z2_0 - p2) if track_z2 else 0
        z3 = (Z3_0 - p3) if track_z3 else 0
        if mode == 'bc':
            agg[(wp, bp, o)][(0, 0, 0, Fc, Fopp)] += val * mult
        elif mode == 'adjk':
            agg[(wp, bp, o)][(0, 0, 0, Fc, Fopp)] += val * mult
            if z1 > 0 and Fopp >= 1:
                agg[(wp, bp, o)][(1, 0, 0, Fc, Fopp - 1)] += val * z1 * mult
            if z2 > 0 and Fc >= 1:
                agg[(wp, bp, o)][(0, 1, 0, Fc - 1, Fopp)] += val * z2 * mult
        else:
            for u1 in range(min(max_u1, z1) + 1):
                c1 = comb(z1, u1)
                for u2 in range(min(max_u2, z2) + 1):
                    Xc = Fc - u2
                    if Xc < 0: continue
                    c12 = c1 * comb(z2, u2)
                    for u3 in range(min(max_u3, z3) + 1):
                        Xopp = Fopp - u1 - u3
                        if Xopp < 0: continue
                        agg[(wp, bp, o)][(u1, u2, u3, Xc, Xopp)] += val * c12 * comb(z3, u3) * mult


def contract_py(fixwr, fixbr, fixp, W_ie, B_by_bp_aB, agg):
    np_ = 8 - fixp
    fixwk = 1 if fixwr > 0 else 0
    fixbk = 1 if fixbr > 0 else 0
    C0 = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr
    total = 0

    # Lazy memoized B_val(bp, aB, oW, rc, ro) and prefix B_le(bp, aB_max, oW, rc, ro)
    bval_cache = {}
    def get_beq(bp, aB, oW, rc, ro):
        key = (bp, aB, oW, rc, ro)
        v = bval_cache.get(key)
        if v is not None:
            return v
        acc = 0
        rsum = rc + ro
        for pcsU, lst in B_by_bp_aB[bp].get(aB, ()):
            rem = rsum - pcsU
            if rem < oW:
                continue
            f_ow = FP[rem][oW]
            sub = 0
            for b1, b2, oB, w in lst:
                if b1 <= rc and b2 <= ro:
                    sub += w * FP[rc][b1] * FP[ro][b2] * FP[rsum - b1 - b2][oB]
            acc += sub * f_ow
        bval_cache[key] = acc
        return acc

    ble_cache = {}
    def get_ble(bp, aB_max, oW, rc, ro):
        if aB_max < 0:
            return 0
        key = (bp, aB_max, oW, rc, ro)
        v = ble_cache.get(key)
        if v is not None:
            return v
        acc = 0
        for aB in B_by_bp_aB[bp]:
            if aB <= aB_max:
                acc += get_beq(bp, aB, oW, rc, ro)
        ble_cache[key] = acc
        return acc

    for (wp, bp, opp), mp in agg.items():
        Kw = np_ + C0 - wp - 2 * bp
        Kb = np_ + C0 - 2 * wp - bp
        Kmin = min(Kw, Kb)
        if Kmin < 0:
            continue
        is_eq = (opp > 0)
        a_target = (Kw - fixp - wp + opp) if is_eq else min(Kmin, Kw - fixp - wp)
        if (is_eq and a_target > Kmin) or a_target < 0:
            continue

        for (u1, u2, u3, Xc, Xopp), mval in mp.items():
            if mval == 0:
                continue
            wlst = W_ie.get((wp, u1, u2, u3))
            if not wlst:
                continue
            kval = 0
            for aW, b1, b2, oW, wW in wlst:
                if aW > a_target or b1 > Xc or b2 > Xopp:
                    continue
                aB_idx = a_target - aW
                rc, ro = Xc - b1, Xopp - b2
                bv = get_beq(bp, aB_idx, oW, rc, ro) if is_eq else get_ble(bp, aB_idx, oW, rc, ro)
                if bv:
                    kval += wW * FP[Xc][b1] * FP[Xopp][b2] * bv
            total += kval * mval

    assert total >= 0, f"Negative total: {total}"
    assert total % (F16 * F16) == 0, "Non-integer division by (16!)^2"
    return total // (F16 * F16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["bc", "adjk", "local", "bonf2"], required=True)
    ap.add_argument("--variant", choices=["head", "cpr"], default="head")
    ap.add_argument("--sq", default="a1", help="Comma-separated squares, e.g. a1,b2,a4,d4,e1,d7,e8")
    ap.add_argument("--wc", default="-", choices=["-", "K", "Q", "KQ"])
    ap.add_argument("--bc", default="-", choices=["-", "k", "q", "kq"])
    ap.add_argument("--ep", type=int, default=0, choices=[0, 1])
    args = ap.parse_args()

    t0 = time.time()
    fixwr = (1 if 'K' in args.wc else 0) + (1 if 'Q' in args.wc else 0)
    fixbr = (1 if 'k' in args.bc else 0) + (1 if 'q' in args.bc else 0)
    castle_sqs = []
    if fixwr > 0: castle_sqs.append((4, 1))
    if 'K' in args.wc: castle_sqs.append((7, 1))
    if 'Q' in args.wc: castle_sqs.append((0, 1))
    if 'k' in args.bc: castle_sqs.append((7, 8))
    if 'q' in args.bc: castle_sqs.append((0, 8))

    B_tab = build_black_collapsed(fixbr, args.ep)

    if args.mode in ("bc", "adjk", "local"):
        sqs = [parse_sq(s) for s in args.sq.split(",")]
        z1_cap = max(sum(1 for df, dr in RAY_DIRS[:4] if 0 <= fk+df < 8 and 1 <= rk+dr <= 8) for fk, rk in sqs)
        z2_cap = max(sum(1 for df, dr in RAY_DIRS[4:] if 0 <= fk+df < 8 and 1 <= rk+dr <= 8) for fk, rk in sqs)
        z3_cap = max(sum(1 for df, dr in [(-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)] if 0 <= fk+df < 8 and 1 <= rk+dr <= 8) for fk, rk in sqs)
        W_ie = build_white_ie(fixwr, args.ep, args.mode, cap_u=(z1_cap, z2_cap, z3_cap))
        ep_pairs = [(-1, -1)] if args.ep == 0 else [(wf, bf) for wf in range(8) for bf in (wf - 1, wf + 1) if 0 <= bf < 8]
        for fk, rk in sqs:
            agg = defaultdict(lambda: defaultdict(int))
            for wf, bf in ep_pairs:
                # Check sk validity
                if fixbr > 0 and (fk, rk) != (4, 8): continue
                if (fk, rk) in castle_sqs: continue
                if args.ep == 1 and (fk, rk) in ((wf, 5), (bf, 5), (bf, 6), (bf, 7)): continue
                if args.mode in ("adjk", "local") and fixwr > 0 and max(abs(fk - 4), abs(rk - 1)) == 1: continue
                if args.mode == "local":
                    if 'K' in args.wc and abs(fk - 7) + abs(rk - 1) == 1: continue
                    if 'Q' in args.wc and abs(fk - 0) + abs(rk - 1) == 1: continue
                    if args.ep == 1 and rk == 6 and abs(fk - wf) == 1: continue
                add_board_moments_py((fk, rk), args.ep, wf, bf, castle_sqs, [], args.mode, args.variant, 1, agg)
            val = contract_py(fixwr, fixbr, args.ep, W_ie, B_tab, agg)
            print(f"PY mode={args.mode} var={args.variant} {args.wc}_{args.bc} ep={args.ep} sk={sq_name(fk,rk)} val={val} [{time.time()-t0:.2f}s]", flush=True)
    else:
        assert fixwr == 0 and fixbr == 0 and args.ep == 0
        sqs = [parse_sq(s) for s in args.sq.split(",")]
        VARS = [
            ("U", 0, 0, 0, 0), ("Q", 1, 0, 0, 1), ("R", 0, 1, 0, 1), ("Bc", 0, 0, 1, 1),
            ("QQ", 2, 0, 0, 2), ("RR", 0, 2, 0, 2), ("BB", 0, 0, 2, 2),
            ("QR", 1, 1, 0, 2), ("QBc", 1, 0, 1, 2), ("RBc", 0, 1, 1, 2),
        ]
        def v2(t1, t2):
            a, b = sorted((t1, t2))
            return {(0,0):4,(1,1):5,(2,2):6,(0,1):7,(0,2):8,(1,2):9}[(a, b)]

        for fk, rk in sqs:
            z1_max = sum(1 for df, dr in RAY_DIRS[:4] if 0 <= fk+df < 8 and 1 <= rk+dr <= 8)
            z2_max = sum(1 for df, dr in RAY_DIRS[4:] if 0 <= fk+df < 8 and 1 <= rk+dr <= 8)
            z3_max = sum(1 for df, dr in [(-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)] if 0 <= fk+df < 8 and 1 <= rk+dr <= 8)
            U = S1 = S2 = 0
            for vi, (vname, fq, fr, fb, kind) in enumerate(VARS):
                W_ie = build_white_ie(0, 0, "local", fq, fr, fb, cap_u=(z1_max, z2_max, z3_max))
                agg = defaultdict(lambda: defaultdict(int))
                if kind == 0:
                    add_board_moments_py((fk, rk), 0, -1, -1, [], [], "local", "head", 1, agg)
                elif kind == 1:
                    for ridx, (df, dr) in enumerate(RAY_DIRS):
                        is_orth = ridx < 4
                        if vi == 2 and not is_orth: continue
                        if vi == 3 and is_orth: continue
                        rsqs = []
                        d = 1
                        while 0 <= fk + df*d < 8 and 1 <= rk + dr*d <= 8:
                            rsqs.append((fk + df*d, rk + dr*d))
                            if d >= 2:
                                add_board_moments_py((fk, rk), 0, -1, -1, [], rsqs, "local", "head", 1, agg)
                            d += 1
                else:
                    for r1 in range(8):
                        t1s = (0, 1) if r1 < 4 else (0, 2)
                        for r2 in range(r1 + 1, 8):
                            t2s = (0, 1) if r2 < 4 else (0, 2)
                            mult = sum(1 for a in t1s for b in t2s if v2(a, b) == vi)
                            if mult == 0: continue
                            df1, dr1 = RAY_DIRS[r1]
                            df2, dr2 = RAY_DIRS[r2]
                            s1 = []
                            d1 = 1
                            while 0 <= fk + df1*d1 < 8 and 1 <= rk + dr1*d1 <= 8:
                                s1.append((fk + df1*d1, rk + dr1*d1))
                                if d1 >= 2:
                                    s2 = []
                                    d2 = 1
                                    while 0 <= fk + df2*d2 < 8 and 1 <= rk + dr2*d2 <= 8:
                                        s2.append((fk + df2*d2, rk + dr2*d2))
                                        if d2 >= 2:
                                            add_board_moments_py((fk, rk), 0, -1, -1, [], s1 + s2, "local", "head", mult, agg)
                                        d2 += 1
                                d1 += 1
                val = contract_py(0, 0, 0, W_ie, B_tab, agg)
                if kind == 0: U += val
                elif kind == 1: S1 += val
                else: S2 += val
            print(f"PY_BONF2 sk={sq_name(fk,rk)} U={U} S1={S1} S2={S2} Bonf2={U-S1+S2} [{time.time()-t0:.2f}s]", flush=True)


if __name__ == "__main__":
    main()
