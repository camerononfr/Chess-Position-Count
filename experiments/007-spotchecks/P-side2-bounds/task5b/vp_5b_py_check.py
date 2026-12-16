"""
V-P Clean-Room Pure-Python Arbitrary-Precision `int` Verifier for Task 5b (Mode B)
Uses FORWARD 8-file DP + direct Python arbitrary-precision `int` + exact Signed-IE
(completely independent of vp_5b_counter.cpp's backward suffix-trie Int384 engine
AND completely independent of @bounds's 036 implementation).

Computes exact U_fail (and optionally S1_fail) for any single (wM, bM) bucket on any sk.
"""
import argparse
import ctypes
import itertools
import math
import os
import sys
import time
from collections import defaultdict

try:
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vp_5b_dfa_clean import (
    ROLE_MASKS, PAIRS15, PAIR_IDX, col_to_role, build_layered_dfa_modeB
)

FACT = [math.factorial(i) for i in range(21)]
F16 = FACT[16]
COMB = [[math.comb(n, k) if 0 <= k <= n else 0 for k in range(33)] for n in range(33)]
FP = [[math.perm(n, k) if 0 <= k <= n else 0 for k in range(33)] for n in range(65)]
RAY_DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


def sq_light(f, r):
    return 1 if ((f + r) & 1) == 0 else 0


def zone_of(f, r, fk, rk):
    df, dr = abs(f - fk), abs(r - rk)
    if df + dr == 1:
        return 1
    if df == 1 and dr == 1:
        return 2
    if (df == 1 and dr == 2) or (df == 2 and dr == 1):
        return 3
    return 0


def parse_sq(s):
    return ord(s[0]) - ord("a"), int(s[1])


def build_bucket_min_dfa(bi):
    _, _, transB, st8B = build_layered_dfa_modeB()
    cur_cls = [0 if ((m >> bi) & 1) else 1 for m in st8B]  # 0=PASS, 1=FAIL
    trans = [None] * 8
    for f in range(7, -1, -1):
        sig_map = {}
        nxt_cls = []
        t_layer = []
        for row in transB[f]:
            sig = tuple(cur_cls[nxt] for nxt in row)
            if sig not in sig_map:
                sig_map[sig] = len(sig_map)
                t_layer.append(sig)
            nxt_cls.append(sig_map[sig])
        trans[f] = t_layer
        cur_cls = nxt_cls
    assert len(trans[0]) == 1
    return trans  # layer 8: 0=PASS, 1=FAIL


def build_white_ie_bucket(wM, fQ=0, fR=0, fBc=0):
    # Returns dict[wp][(u1,u2,u3)][(aW, b1_rem, b2, oW_rem)] -> signed int (scaled by F16)
    res = [defaultdict(lambda: defaultdict(int)) for _ in range(9)]
    for q in range(fQ, 10):
        pq = max(0, q - 1)
        for r in range(fR, 11):
            pr = pq + max(0, r - 2)
            if pr > 8: continue
            for b1 in range(fBc, 10):
                pb1 = pr + max(0, b1 - 1)
                if pb1 > 8: continue
                for b2 in range(10):
                    pb2 = pb1 + max(0, b2 - 1)
                    if pb2 > 8: continue
                    for n in range(11):
                        proms = pb2 + max(0, n - 2)
                        if proms > 8: continue
                        pcs_full = 1 + q + r + b1 + b2 + n
                        p = 16 - wM - pcs_full
                        if p < 0 or p > 8 - proms: continue
                        aW = proms + pcs_full
                        qU, rU, b1U, b2U, nU = q - fQ, r - fR, b1 - fBc, b2, n
                        sKQ = 1 + qU
                        kq_split = COMB[sKQ][1]
                        for u1 in range(min(4, sKQ + rU) + 1):
                            for u2 in range(min(4, sKQ + b1U) + 1):
                                for u3 in range(min(8, nU) + 1):
                                    sgn = -1 if ((u1 + u2 + u3) & 1) else 1
                                    n_rem = nU - u3
                                    for v1_kq in range(max(0, u1 - rU), min(u1, sKQ) + 1):
                                        r_rem = rU - (u1 - v1_kq)
                                        w1 = COMB[u1][v1_kq]
                                        for v2_kq in range(max(0, u2 - b1U), min(u2, sKQ - v1_kq) + 1):
                                            b1_rem = b1U - (u2 - v2_kq)
                                            sKQ_rem = sKQ - v1_kq - v2_kq
                                            oW_rem = sKQ_rem + r_rem + n_rem
                                            denom = FACT[n_rem] * FACT[b2U] * FACT[sKQ_rem] * FACT[r_rem] * FACT[b1_rem]
                                            w = sgn * (F16 // denom) * kq_split * w1 * COMB[u2][v2_kq]
                                            res[p][(u1, u2, u3)][(aW, b1_rem, b2U, oW_rem)] += w
    return res


def build_black_bucket(bM):
    # Returns dict[bp] -> list of (aB, pcsU, b1, b2, oB, w)
    res = [defaultdict(int) for _ in range(9)]
    for q in range(10):
        pq = max(0, q - 1)
        for r in range(11):
            pr = pq + max(0, r - 2)
            if pr > 8: continue
            for b1 in range(10):
                pb1 = pr + max(0, b1 - 1)
                if pb1 > 8: continue
                for b2 in range(10):
                    pb2 = pb1 + max(0, b2 - 1)
                    if pb2 > 8: continue
                    for n in range(11):
                        proms = pb2 + max(0, n - 2)
                        if proms > 8: continue
                        pcsU = q + r + b1 + b2 + n
                        p = 15 - bM - pcsU
                        if p < 0 or p > 8 - proms: continue
                        aB = proms + 1 + pcsU
                        oB = q + r + n
                        denom = FACT[q] * FACT[r] * FACT[b1] * FACT[b2] * FACT[n]
                        res[p][(aB, pcsU, b1, b2, oB)] += F16 // denom
    return [list(d.items()) for d in res]


def eval_geom_bucket_py(fk, rk, extra_blk, bi, dfa_trans, W_tab, B_tab):
    ck = sq_light(fk, rk)
    wM, bM = PAIRS15[bi]
    minopp_floor = max(0, 8 - 2 * (wM + bM))
    blk = set(extra_blk) | {(fk, rk)}
    FC_0 = FOPP_0 = Z1_0 = Z2_0 = Z3_0 = 0
    for f in range(8):
        for r in range(1, 9):
            if (f, r) in blk: continue
            if sq_light(f, r) == ck: FC_0 += 1
            else: FOPP_0 += 1
            z = zone_of(f, r, fk, rk)
            if z == 1: Z1_0 += 1
            elif z == 2: Z2_0 += 1
            elif z == 3: Z3_0 += 1

    # Forward DP: state = (dfa_s, o, wp, bp, pc, p1, p2, p3) -> count
    dp = {(0, 0, 0, 0, 0, 0, 0, 0): 1}
    for f in range(8):
        is_near = abs(f - fk) <= 2
        st = {}
        for r in range(2, 8):
            if (f, r) in blk: st[r] = "BLK"
            elif r == rk - 1 and abs(f - fk) == 1: st[r] = "NOW"
            else: st[r] = "FREE"
        opts = [(-1, -1)]
        for i in range(2, 8):
            if st[i] != "FREE": continue
            for j in range(i + 1, 8):
                if st[j] in ("FREE", "NOW"): opts.append((i, j))
        ftrans = defaultdict(int)
        for pi, pj in opts:
            o = 0 if pi == -1 else 1
            frs = [r for r in range(2, 8) if not (pi != -1 and pi <= r <= pj) and st[r] in ("FREE", "NOW")]
            chs = [(".", "B", "W") if st[r] == "FREE" else (".", "B") for r in frs]
            for a in itertools.product(*chs):
                am = dict(zip(frs, a))
                col = []
                wp = bp = pc = p1 = p2 = p3 = 0
                for r in range(2, 8):
                    c = None
                    if pi != -1 and r == pi: c = "W"
                    elif pi != -1 and r == pj: c = "B"
                    elif r in am and am[r] != ".": c = am[r]
                    if c:
                        col.append(c)
                        if c == "W": wp += 1
                        else: bp += 1
                        if sq_light(f, r) == ck: pc += 1
                        if is_near:
                            z = zone_of(f, r, fk, rk)
                            if z == 1: p1 += 1
                            elif z == 2: p2 += 1
                            elif z == 3: p3 += 1
                role = col_to_role("".join(col))
                ftrans[(role, o, wp, bp, pc, p1, p2, p3)] += 1

        min_o_after = max(0, minopp_floor - (7 - f))
        ndp = defaultdict(int)
        t_layer = dfa_trans[f]
        # Group ftrans by role
        by_role = [[] for _ in range(7)]
        for k, cnt in ftrans.items():
            by_role[k[0]].append((k[1:], cnt))
        for (s, o, wp, bp, pc, p1, p2, p3), v in dp.items():
            row = t_layer[s]
            for role in range(7):
                ns = row[role]
                for (do, dw, db, dpc, dp1, dp2, dp3), cnt in by_role[role]:
                    no = o + do
                    if no < min_o_after: continue
                    nwp = wp + dw
                    if nwp > 8: continue
                    nbp = bp + db
                    if nbp > 8: continue
                    ndp[(ns, no, nwp, nbp, pc + dpc, p1 + dp1, p2 + dp2, p3 + dp3)] += v * cnt
        dp = ndp

    # Keep only FAIL (s == 1), convert to moments and contract directly!
    moments = defaultdict(int)  # (wp, bp, o, u1, u2, u3, Xc, Xopp) -> count
    for (s, o, wp, bp, pc, p1, p2, p3), v in dp.items():
        if s != 1: continue
        Fc = FC_0 - pc
        Fopp = FOPP_0 - (wp + bp - pc)
        z1, z2, z3 = Z1_0 - p1, Z2_0 - p2, Z3_0 - p3
        for u1 in range(z1 + 1):
            c1 = COMB[z1][u1]
            for u2 in range(z2 + 1):
                Xc = Fc - u2
                if Xc < 0: continue
                c12 = c1 * COMB[z2][u2]
                for u3 in range(z3 + 1):
                    Xopp = Fopp - u1 - u3
                    if Xopp < 0: continue
                    moments[(wp, bp, o, u1, u2, u3, Xc, Xopp)] += v * c12 * COMB[z3][u3]

    # Exact contraction against W_tab & B_tab in Python int!
    total = 0
    C0 = 32
    b_cache = {}
    for (wp, bp, opp, u1, u2, u3, Xc, Xopp), mv in moments.items():
        wmap = W_tab[wp].get((u1, u2, u3))
        if not wmap or not B_tab[bp]: continue
        Kw = 8 + C0 - wp - 2 * bp
        Kb = 8 + C0 - 2 * wp - bp
        Kmin = min(Kw, Kb)
        if Kmin < 0: continue
        is_eq = opp > 0
        a_target = (Kw - wp + opp) if is_eq else min(Kmin, Kw - wp)
        if is_eq and a_target > Kmin: continue
        if a_target < 0: continue

        kval = 0
        for (aW, wb1, wb2, oW), ww in wmap.items():
            if aW > a_target or wb1 > Xc or wb2 > Xopp: continue
            rc, ro = Xc - wb1, Xopp - wb2
            fb_w = FP[Xc][wb1] * FP[Xopp][wb2]
            need_aB = a_target - aW
            ckey = (bp, is_eq, need_aB, oW, rc, ro)
            bval = b_cache.get(ckey)
            if bval is None:
                bv = 0
                for (aB, pcsU, bb1, bb2, oB), bw in B_tab[bp]:
                    if is_eq:
                        if aB != need_aB: continue
                    else:
                        if aB > need_aB: continue
                    if bb1 > rc or bb2 > ro: continue
                    rsum = rc + ro
                    if rsum < pcsU + oW: continue
                    bv += bw * FP[rc][bb1] * FP[ro][bb2] * FP[rsum - bb1 - bb2][oB] * FP[rsum - pcsU][oW]
                b_cache[ckey] = bv
                bval = bv
            if bval:
                kval += ww * fb_w * bval
        total += mv * kval

    assert total >= 0 and total % (F16 * F16) == 0
    return total // (F16 * F16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sq", default="a1")
    ap.add_argument("--buckets", default="0,1,2", help="Comma-separated bucket indices in 0..14")
    ap.add_argument("--with-s1", action="store_true")
    args = ap.parse_args()
    fk, rk = parse_sq(args.sq)
    t0 = time.time()
    for bstr in args.buckets.split(","):
        bi = int(bstr)
        wM, bM = PAIRS15[bi]
        dfa_trans = build_bucket_min_dfa(bi)
        B_tab = build_black_bucket(bM)
        W0 = build_white_ie_bucket(wM, 0, 0, 0)
        u_val = eval_geom_bucket_py(fk, rk, [], bi, dfa_trans, W0, B_tab)
        if not args.with_s1:
            print(f"PY_MODEB sk={args.sq} bucket=({wM},{bM}) U_fail={u_val} [{time.time()-t0:.2f}s]", flush=True)
        else:
            WQ = build_white_ie_bucket(wM, 1, 0, 0)
            WR = build_white_ie_bucket(wM, 0, 1, 0)
            WB = build_white_ie_bucket(wM, 0, 0, 1)
            s1_val = 0
            for ridx, (df, dr) in enumerate(RAY_DIRS):
                is_orth = ridx < 4
                path = []
                d = 1
                while 0 <= fk + df * d < 8 and 1 <= rk + dr * d <= 8:
                    path.append((fk + df * d, rk + dr * d))
                    if d >= 2:
                        s1_val += eval_geom_bucket_py(fk, rk, path, bi, dfa_trans, WQ, B_tab)
                        s1_val += eval_geom_bucket_py(fk, rk, path, bi, dfa_trans, WR if is_orth else WB, B_tab)
                    d += 1
            print(f"PY_MODEB sk={args.sq} bucket=({wM},{bM}) U_fail={u_val} S1_fail={s1_val} [{time.time()-t0:.2f}s]", flush=True)


if __name__ == "__main__":
    main()
