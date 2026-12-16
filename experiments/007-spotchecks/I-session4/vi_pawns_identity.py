"""V-I (session 4): does CountChess.hs's `pawns` count exactly what proof.md says it counts?

Claim being tested ("covers" reading of experiments/019-condition-p/proof.md):
  pawns fixp wp bp opp = sum over pawn placements P (Tromp's structure) of
                         m(P, opp) = sum_{S subset of files, |S| = opp} prod_{f in S} cp_f(P),
  where cp_f(P) = number of consecutive opposing pairs on file f (black directly above white in the
  rank-ordered list of the file's pawns, no pawn in between), INCLUDING pairs that use the fixed e.p. pawns.
If this identity holds for every (wp, bp, opp), then each counted object is (P, chosen files, one consecutive
pair per chosen file) and a placement P has at least one representation iff #files with cp_f > 0 >= opp.

Left side: a literal Python transcription of CountChess.hs (e7882b7) lines 54-57, 89-125.
Right side: direct enumeration of every file filling (3^6 per ordinary file), counting consecutive pairs by a
scan from rank 2 upwards; product of per-file generating functions. No code shared with the left side.
Also run with the Ranking.hs (cpr) e.p. tables, which are known to omit pairs (C6): they must NOT match.

Usage: python -I vi_pawns_identity.py
"""
from functools import lru_cache
from collections import defaultdict

# ---------------- left side: transcription of CountChess.hs ----------------
@lru_cache(maxsize=None)
def choose2(n, k1, k2):
    if n == 0 and k1 == 0 and k2 == 0:
        return 1
    if k1 < 0 or k2 < 0 or k1 + k2 > n:
        return 0
    return choose2(n - 1, k1 - 1, k2) + choose2(n - 1, k1, k2 - 1) + choose2(n - 1, k1, k2)

@lru_cache(maxsize=None)
def opps(p, s, n):
    if p == 0 and s == 0:
        return 1
    if p == 0:
        return 0
    if n == 0:
        return 0
    return opps(p, s, n - 1) + sum((5 - i) * opps(p - 1, s - i, n - 1) for i in range(0, min(s, 4) + 1))

EPWXBW_HEAD = [(0, 0, 0, 0, 1), (1, 1, 1, 0, 3), (1, 1, 1, 1, 1), (1, 0, 1, 0, 1), (1, 0, 1, 1, 1)]
EPWXBB_HEAD = [(0, 0, 0, 0, 1), (1, 1, 1, 0, 2), (1, 1, 1, 1, 1), (1, 1, 0, 0, 1), (1, 1, 0, 1, 1), (1, 1, 0, 2, 1)]
# Ranking.hs (cpr) tables per C6: only pairs using an e.p. pawn: (7,5),(6,5) on the white file, (5,4),(5,3),(5,2) on the black file
EPWXBW_CPR = [(0, 0, 0, 0, 1), (1, 0, 1, 0, 1), (1, 0, 1, 1, 1)]
EPWXBB_CPR = [(0, 0, 0, 0, 1), (1, 1, 0, 0, 1), (1, 1, 0, 1, 1), (1, 1, 0, 2, 1)]

def pawns(fixp, wp, bp, opp, tw=EPWXBW_HEAD, tb=EPWXBB_HEAD):
    if fixp == 0:
        return sum(opps(opp, s, 8) * choose2(48 - 2 * opp - s, wp - opp, bp - opp) for s in range(0, 4 * opp + 1))
    def pawnsep(dop, dw, db, ds):
        o = opp - dop
        return sum(opps(o, s, 6) * choose2(44 - dw - db - 2 * o - ds - s, wp - dw - o, bp - db - o)
                   for s in range(0, 4 * o + 1))
    tot = 0
    for (o1, w1, b1, s1, m1) in tw:
        for (o2, w2, b2, s2, m2) in tb:
            if o1 + o2 <= opp and w1 + w2 <= wp and b1 + b2 <= bp:
                tot += m1 * m2 * pawnsep(o1 + o2, w1 + w2, b1 + b2, s1 + s2)
    return tot

# ---------------- right side: direct enumeration ----------------
def file_gf(fixed):
    """fixed: dict rank -> 'W' | 'B' | '.' for fixed squares (not counted in w, b). Free ranks 2..7 otherwise.
    Returns dict (w, b) -> [sum of 1, sum of cp] over fillings."""
    free = [r for r in range(2, 8) if r not in fixed]
    out = defaultdict(lambda: [0, 0])
    for code in range(3 ** len(free)):
        col = dict(fixed)
        x = code
        w = b = 0
        for r in free:
            v = x % 3
            x //= 3
            col[r] = '.WB'[v]
            w += v == 1
            b += v == 2
        # scan upwards; a consecutive opposing pair = a black pawn whose nearest pawn below is white
        cp = 0
        below = None
        for r in range(2, 8):
            if col[r] == 'W':
                below = 'W'
            elif col[r] == 'B':
                if below == 'W':
                    cp += 1
                below = 'B'
        out[(w, b)][0] += 1
        out[(w, b)][1] += cp
    return out

def poly_mul(A, B):
    C = defaultdict(int)
    for (w1, b1, z1), c1 in A.items():
        for (w2, b2, z2), c2 in B.items():
            if w1 + w2 <= 8 and b1 + b2 <= 8 and z1 + z2 <= 8:
                C[(w1 + w2, b1 + b2, z1 + z2)] += c1 * c2
    return C

def as_poly(gf):
    P = defaultdict(int)
    for (w, b), (n, cp) in gf.items():
        P[(w, b, 0)] += n
        if cp:
            P[(w, b, 1)] += cp
    return P

def direct(files):
    P = {(0, 0, 0): 1}
    for fx in files:
        P = poly_mul(P, as_poly(file_gf(fx)))
    return P

def main():
    ordinary = {}
    wfile = {5: 'W'}                       # white e.p. capturer on rank 5 of its file
    bfile = {5: 'B', 6: '.', 7: '.'}       # black pawn just pushed to rank 5; ranks 6, 7 empty
    D0 = direct([ordinary] * 8)
    D1 = direct([wfile, bfile] + [ordinary] * 6)
    res = {}
    for label, fixp, D, rng, tw, tb in [('noEP', 0, D0, 9, None, None), ('EP head tables', 1, D1, 8, EPWXBW_HEAD, EPWXBB_HEAD),
                                        ('EP cpr tables', 1, D1, 8, EPWXBW_CPR, EPWXBB_CPR)]:
        n = mism = 0
        first = None
        for wp in range(rng):
            for bp in range(rng):
                for opp in range(0, 9):
                    lhs = pawns(fixp, wp, bp, opp) if fixp == 0 else pawns(fixp, wp, bp, opp, tw, tb)
                    rhs = D.get((wp, bp, opp), 0)
                    n += 1
                    if lhs != rhs:
                        mism += 1
                        if first is None:
                            first = (wp, bp, opp, lhs, rhs)
        print(f'{label:16s}: {n} (wp,bp,opp) triples compared, {mism} mismatches' + (f'; first {first}' if first else ''))
        res[label] = mism
    # extra sanity: the sum over opp=0 equals the plain number of pawn placements
    assert pawns(0, 8, 8, 0) == choose2(48, 8, 8)
    print('sanity: pawns 0 8 8 0 == multinomial(48; 8, 8, 32):', pawns(0, 8, 8, 0) == choose2(48, 8, 8))
    ok = res['noEP'] == 0 and res['EP head tables'] == 0 and res['EP cpr tables'] > 0
    print('RESULT:', 'identity holds for head tables (and fails for cpr tables, as C6 predicts)' if ok else 'UNEXPECTED')

if __name__ == '__main__':
    main()
