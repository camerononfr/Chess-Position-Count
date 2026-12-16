"""Independent re-implementation (Python, exact integers) of
  (A) CountChess.hs at e7882b7  (full epWxBw / epWxBb lists),
  (B) CountChess.hs with epWxBw / epWxBb restricted to the pair types that
      involve wep / bep (i.e. the 7 "non-EP" pair types deleted), and
  (C) the size of the cpr ranking in Chess/Position/Ranking.hs, following its
      own structure (sideToMove, case, armyStats, guard, enPassant, epOpp,
      sandwich, oppose/epRCase, pawn, castle, wArmy, bArmy, piece), computed
      separately for White-to-move and Black-to-move, and both "literally"
      (uniform binds evaluated at the first element, as bindUR does) and
      "honestly" (summing every element) to test the uniformity assumptions.

Usage: python -I count_compare.py
"""
import sys
from fractions import Fraction
from functools import lru_cache
from math import factorial as fac

# ---------------------------------------------------------------- shared
def falling(n, k):
    if n < 0:
        return 0
    r = 1
    for i in range(k):
        r *= (n - i)
    return r


def choose2(n, k1, k2):  # CountChess.hs:54-57
    if n == 0 and k1 == 0 and k2 == 0:
        return 1
    if k1 < 0 or k2 < 0 or k1 + k2 > n:
        return 0
    return fac(n) // (fac(k1) * fac(k2) * fac(n - k1 - k2))


@lru_cache(maxsize=None)
def opps(p, s, n):  # CountChess.hs:116-120 == Ranking.hs:339-343
    if p == 0 and s == 0:
        return 1
    if p == 0:
        return 0
    if n == 0:
        return 0
    return opps(p, s, n - 1) + sum((5 - i) * opps(p - 1, s - i, n - 1) for i in range(0, min(s, 4) + 1))


def gen_armies(fixr, fixp):  # CountChess.hs:13-28 == Ranking.hs:196-211
    ur = 2 - fixr
    k = ur // 2
    np0 = 8 - fixp
    out = []
    for q in range(0, 1 + np0 + 1):
        np1 = np0 - max(q - 1, 0)
        for r in range(0, ur + np1 + 1):
            np2 = np1 - max(r - ur, 0)
            for b in range(0, 2 + np2 + 1):
                np3 = np2 - max(b - 2, 0)
                for n in range(0, 2 + np3 + 1):
                    np4 = np3 - max(n - 2, 0)
                    proms = np0 - np4
                    for p in range(0, np4 + 1):
                        out.append((p, proms, (k, q, r, b, n)))
    return out


def multFR(f):
    return {0: 1, 1: 2, 2: 1}[f]


# ---------------------------------------------------------------- (A)/(B) CountChess
EPWXBW_FULL = [(0, 0, 0, 0, 1), (1, 1, 1, 0, 3), (1, 1, 1, 1, 1), (1, 0, 1, 0, 1), (1, 0, 1, 1, 1)]
EPWXBB_FULL = [(0, 0, 0, 0, 1), (1, 1, 1, 0, 2), (1, 1, 1, 1, 1), (1, 1, 0, 0, 1), (1, 1, 0, 1, 1), (1, 1, 0, 2, 1)]
# keep only none + pairs using wep (dwp=0) on the white file, none + pairs using bep (dbp=0) on the black file
EPWXBW_EPONLY = [t for t in EPWXBW_FULL if t[0] == 0 or t[1] == 0]
EPWXBB_EPONLY = [t for t in EPWXBB_FULL if t[0] == 0 or t[2] == 0]


def make_pawns(W, B):
    @lru_cache(maxsize=None)
    def pawns(fixp, wp, bp, opp):
        if fixp == 0:
            return sum(opps(opp, s, 8) * choose2(48 - 2 * opp - s, wp - opp, bp - opp) for s in range(0, 4 * opp + 1))
        tot = 0
        for (o1, w1, b1, s1, m1) in W:
            for (o2, w2, b2, s2, m2) in B:
                if o1 + o2 <= opp and w1 + w2 <= wp and b1 + b2 <= bp:
                    dop, dw, db, ds = o1 + o2, w1 + w2, b1 + b2, s1 + s2
                    oppp = opp - dop
                    sep = sum(opps(oppp, s, 6) * choose2(44 - dw - db - 2 * oppp - ds - s, wp - dw - oppp, bp - db - oppp)
                              for s in range(0, 4 * oppp + 1))
                    tot += m1 * m2 * sep
        return tot
    return pawns


def countchess(W, B):
    pawns = make_pawns(W, B)
    per_case = {}
    for fwr in range(3):
        for fbr in range(3):
            for ep in range(2):
                fixp = ep
                np_ = 8 - fixp
                fixwk = 1 if fwr else 0
                fixbk = 1 if fbr else 0
                # group armies by (pcs, p, proms) with weight sum(mul/prod)
                def groups(fixr):
                    g = {}
                    for (p, proms, pcs) in gen_armies(fixr, fixp):
                        key = (sum(pcs), p, proms)
                        prod = 1
                        for c in pcs:
                            prod *= fac(c)
                        g[key] = g.get(key, Fraction(0)) + Fraction(1, prod)
                    return g
                Wg, Bg = groups(fwr), groups(fbr)
                tot = Fraction(0)
                for (wpcs, wp, wproms), ww in Wg.items():
                    wpx = np_ - wp - wproms
                    for (bpcs, bp, bproms), bw in Bg.items():
                        bpx = np_ - bp - bproms
                        caps = 32 - 2 * fixp - fixwk - fixbk - fwr - fbr - wp - bp - wpcs - bpcs
                        maxuwp = bpx + caps - wproms
                        maxubp = wpx + caps - bproms
                        if maxuwp < 0 or maxubp < 0:
                            continue
                        minopp = max(0, fixp + wp - maxuwp)
                        space = 64 - 4 * fixp - fixwk - fixbk - fwr - fbr - wp - bp
                        tot += ww * bw * pawns(fixp, wp, bp, minopp) * falling(space, wpcs + bpcs)
                assert tot.denominator == 1
                per_case[(fwr, fbr, ep)] = int(tot) * multFR(fwr) * multFR(fbr) * (14 if ep else 1)
    wtm = sum(per_case.values())
    return 2 * wtm, per_case


# ---------------------------------------------------------------- (C) cpr ranking size
def fakefac_table():
    inc = [0, 0o100, 0o010, 0o200, 0o002, 0o110, 0o001, 0o300, 0o020, 0o102]
    t = [0]
    for x in inc:
        t.append(t[-1] + x)
    return t  # indices 0..10


FAKEFAC = fakefac_table()


def facProd(xs):
    return sum(FAKEFAC[x] for x in xs)


def armyStats(fr, fp):  # Ranking.hs:215-220 ; Map ArmyStat [[Int]] (list order = generation order, prepended by fromListWith (++))
    m = {}
    for (p, proms, pcs) in gen_armies(fr, fp):
        stat = (fr + fp + p + 1 + sum(pcs[1:]), p, proms, facProd(pcs))
        m.setdefault(stat, []).append(list(pcs))
    # fromListWith (++) f new old => new ++ old, so the Map's list is in reverse generation order
    return {k: list(reversed(v)) for k, v in sorted(m.items())}


def epRCase_sizes(wtm, wopp, bopp, p, s):
    """Ranking.hs:363-368 for the FIRST en-passant choice (i=0), plus a check of all 14."""
    def sizes_for(wep, bep):
        def epopp(dp, ds):
            return 0 if ds > s else opps(p - dp, s - ds, 6)
        if (wopp, bopp) == (0, 0):
            items = [(), ]
            return [epopp(0, 0)], [()]
        if (wopp, bopp) == (0, 1):
            L = [((bep, bep + 8 + ds * 8),) for ds in range(0, 5 - bep // 8 + 1)]
            return [epopp(1, ds) for ds in range(0, 5 - bep // 8 + 1)], L
        if (wopp, bopp) == (1, 0):
            L = [((wep - 8 - 8 * ds, wep),) for ds in range(0, wep // 8 - 2 + 1)]
            return [epopp(1, ds) for ds in range(0, wep // 8 - 2 + 1)], L
        out, L = [], []
        for dr1 in range(1, 6 - bep // 8 + 1):
            for dr2 in range(1, wep // 8 - 1 + 1):
                out.append(epopp(2, dr1 + dr2 - 2))
                L.append(((bep, bep + dr1 * 8), (wep - 8 * dr2, wep)))
        return out, L
    def ep_choice(i, wtm):
        i7, i2 = i // 2, i % 2
        row = 24 if wtm else 32
        return row + i7 + i2, row + i7 + 1 - i2
    all_sizes = []
    for i in range(14):
        wep, bep = ep_choice(i, wtm)
        sz, _ = sizes_for(wep, bep)
        all_sizes.append(sum(sz))
    wep0, bep0 = ep_choice(0, wtm)
    sz0, L0 = sizes_for(wep0, bep0)
    return sum(sz0), all_sizes, L0


def cpr_size():
    """cpr size following Ranking.hs, aggregated for speed.
    Uniformity assumptions of bindUR are checked explicitly:
      * pieceRanking size must be constant within an ArmyStat group (wArmy/bArmy `composeURI` piece),
      * epRCase size must be the same for all 14 en-passant choices (enPassant `composeURI` ...),
      * BTM size must equal WTM size (sideToMove `composeURI` ...).
    Returns ({wtm: (total, per_case)}, nonuniform_list, pair_sets)."""
    nonuniform = []
    pair_sets = {}

    def stat_weights(fr, fp):
        w = {}
        for stat, lst in armyStats(fr, fp).items():
            tot, p, proms, _ = stat
            sums = {sum(pcs) for pcs in lst}
            prods = set()
            for pcs in lst:
                d = 1
                for c in pcs:
                    d *= fac(c)
                prods.add(d)
            if len(sums) != 1 or len(prods) != 1:
                nonuniform.append(("piece-group", fr, fp, stat))
            # literal bindUR: |group| * size(first element)
            first = lst[0]
            d = 1
            for c in first:
                d *= fac(c)
            key = (tot, p, proms, sum(first))
            w[key] = w.get(key, Fraction(0)) + Fraction(len(lst), d)
        return w

    @lru_cache(maxsize=None)
    def G(wtm, ep, wp, bp, mo):
        p = max(0, mo)
        if ep == 0:
            opptions = [(0, 0)]
        else:
            opptions = [(wo, bo) for wo in range(max(0, mo - wp), 2) for bo in range(max(0, mo - bp), 2) if wo + bo <= p]
        nep = 14 if ep else 1
        g = 0
        for (wo, bo) in opptions:
            for s in range(0, 4 * p + 1):
                if ep == 0:
                    osz = opps(p, s, 8)
                else:
                    osz, all14, L0 = epRCase_sizes(wtm, wo, bo, p, s)
                    if any(x != osz for x in all14):
                        nonuniform.append(("ep-choice", wtm, wp, bp, mo, wo, bo, s))
                    for t in L0:
                        pair_sets.setdefault((wtm, wo, bo), set()).add(t)
                wpOpp = p - wo
                bpOpp = p - bo
                wpp = wp - wpOpp
                bpp = bp - bpOpp
                assert wpp >= 0 and bpp >= 0
                pspace = 48 - 4 * ep - wpOpp - bpOpp - s
                psz = falling(pspace, wpp + bpp) // (fac(wpp) * fac(bpp))
                g += nep * osz * psz
        return g

    res = {}
    for wtm in (True, False):
        total = 0
        per_case = {}
        for fwr in range(3):
            for fbr in range(3):
                for ep in range(2):
                    Wk, Bk = stat_weights(fwr, ep), stat_weights(fbr, ep)
                    acc = Fraction(0)
                    for (wtot, wp, wproms, sw), ww in Wk.items():
                        for (btot, bp, bproms, sb), bw in Bk.items():
                            caps = 32 - wtot - btot
                            np_ = 8 - ep
                            wpx = np_ - wp - wproms
                            bpx = np_ - bp - bproms
                            maxuwp = bpx + caps - wproms
                            maxubp = wpx + caps - bproms
                            if min(maxuwp, maxubp) < 0:
                                continue
                            mo = ep + wp - maxuwp
                            emptySpace = 64 - 2 * ep - wtot - btot
                            n = sw + sb
                            acc += G(wtm, ep, wp, bp, mo) * falling(emptySpace + n, n) * ww * bw
                    assert acc.denominator == 1
                    c = int(acc) * multFR(fwr) * multFR(fbr)
                    per_case[(fwr, fbr, ep)] = c
                    total += c
        res[wtm] = (total, per_case)
    return res, nonuniform, pair_sets


def sq(i):
    return "abcdefgh"[i % 8] + str(8 - i // 8)


if __name__ == "__main__":
    full, full_cases = countchess(EPWXBW_FULL, EPWXBB_FULL)
    eponly, eponly_cases = countchess(EPWXBW_EPONLY, EPWXBB_EPONLY)
    print("EPWXBW_EPONLY =", EPWXBW_EPONLY)
    print("EPWXBB_EPONLY =", EPWXBB_EPONLY)
    print("CountChess full (A)          :", full)
    print("CountChess EP-only lists (B) :", eponly)
    print("difference (A)-(B)           :", full - eponly)
    res, nonuniform, pair_sets = cpr_size()
    wl, wcases = res[True]
    bl, bcases = res[False]
    print("cpr WTM size                 :", wl)
    print("cpr BTM size                 :", bl)
    print("cpr size = 2*WTM (C)         :", 2 * wl)
    print("WTM == BTM                   :", wl == bl, "| per-case WTM(fwr,fbr,ep)==BTM(fbr,fwr,ep):", all(wcases[(a, b, e)] == bcases[(b, a, e)] for (a, b, e) in wcases))
    print("uniformity violations        :", len(nonuniform), nonuniform[:5])
    print("(B) == (C)                   :", eponly == 2 * wl)
    print("per-case: (fwr,fbr,ep)  cpr_WTM  countchess_eponly_WTM  countchess_full_WTM")
    for k in sorted(wcases):
        print(k, wcases[k], eponly_cases[k], full_cases[k], "OK" if wcases[k] == eponly_cases[k] else "DIFF")
    print("EP pairs (black,white) generated by epRCase at first EP choice:")
    for k in sorted(pair_sets):
        print("  wtm=%s wopp=%d bopp=%d :" % k, sorted(tuple((sq(b), sq(w)) for (b, w) in t) for t in pair_sets[k]))
