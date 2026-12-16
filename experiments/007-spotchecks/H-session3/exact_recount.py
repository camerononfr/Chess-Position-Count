"""Verifier V-H, item H1(b): independent exact recount of Tromp's urposition space with bishop colours.

Written from CountChess.hs / Ranking.hs semantics, NOT from experiments/015/count_bc.py. Differences in method:
  * pawn structures by a per-file generating function (each file: no pair or one allowed pair, each
    remaining free square in {empty, W, B}); no binomial/Vandermonde colour split;
  * every square's colour is read off its actual (file, rank) coordinates, fixed squares included;
  * all 14 e.p. placements are enumerated one by one (no parity-class shortcut);
  * Black to move is computed explicitly with its own (mirrored) e.p. geometry, so the "x2" symmetry
    claim is tested, not assumed.
Usage: python -I exact_recount.py RULE VARIANT STM      RULE in {tromp, colour}, VARIANT in {cpr, head}, STM in {w, b}
Prints one line per (castling, ep) case and the side-to-move total.
"""
import sys, time
from math import factorial
from collections import defaultdict

def light(f, r):            # f = 0..7 (a..h), r = 1..8.  a1 dark, h1 light, d1 light, d8 dark.
    return 1 if (f + r) % 2 == 0 else 0

assert light(0, 1) == 0 and light(7, 1) == 1 and light(3, 1) == 1 and light(3, 8) == 0

def ffall(n, k):
    if k < 0 or n < 0 or k > n:
        return 0
    v = 1
    for i in range(k):
        v *= n - i
    return v

S = factorial(16)

# ---------------- per-file generating functions ----------------
def poly_mul(A, B, cap_o=8, cap_w=8, cap_b=8):
    C = defaultdict(int)
    for (o1, w1, b1, l1), c1 in A.items():
        for (o2, w2, b2, l2), c2 in B.items():
            o, w, b = o1 + o2, w1 + w2, b1 + b2
            if o > cap_o or w > cap_w or b > cap_b:
                continue
            C[(o, w, b, l1 + l2)] += c1 * c2
    return C

def free_squares_poly(f, ranks):
    P = {(0, 0, 0, 0): 1}
    for r in ranks:
        L = light(f, r)
        P = poly_mul(P, {(0, 0, 0, 0): 1, (0, 1, 0, L): 1, (0, 0, 1, L): 1})
    return P

def file_poly(f, fixed_pawn, fixed_empty, variant):
    """fixed_pawn: dict rank->'W'/'B' (e.p. pawns on this file); fixed_empty: set of ranks.
    Monomial (o, w, b, L): o = #pairs on the file (0/1), w/b = unfixed pawns, L = light squares of unfixed pawns."""
    fixed = set(fixed_pawn) | set(fixed_empty)
    free = [r for r in range(2, 8) if r not in fixed]
    options = [((), (), 0, 0, 0)]          # (pawn squares of unfixed pawns, sandwich ranks, o, dw, db)
    def between_ok(i, j):
        return all(x not in fixed for x in range(i + 1, j))
    if not fixed_pawn:
        for i in range(2, 8):
            for j in range(i + 1, 8):
                if i in fixed or j in fixed or not between_ok(i, j):
                    continue
                options.append(((i, j), tuple(range(i + 1, j)), 1, 1, 1))
    else:
        # pairs that use the fixed e.p. pawn of this file
        for rk, col in fixed_pawn.items():
            if col == 'W':
                for j in range(rk + 1, 8):
                    if j in fixed or not between_ok(rk, j):
                        continue
                    options.append(((j,), tuple(range(rk + 1, j)), 1, 0, 1))
            else:
                for i in range(2, rk):
                    if i in fixed or not between_ok(i, rk):
                        continue
                    options.append(((i,), tuple(range(i + 1, rk)), 1, 1, 0))
        if variant == 'head':   # CountChess.hs e7882b7: also pairs of two unfixed pawns on the e.p. files
            for i in range(2, 8):
                for j in range(i + 1, 8):
                    if i in fixed or j in fixed or not between_ok(i, j):
                        continue
                    options.append(((i, j), tuple(range(i + 1, j)), 1, 1, 1))
    total = defaultdict(int)
    for psq, sand, o, dw, db in options:
        rest = [r for r in free if r not in psq and r not in sand]
        base = {(o, dw, db, sum(light(f, r) for r in psq)): 1}
        for k, v in poly_mul(base, free_squares_poly(f, rest)).items():
            total[k] += v
    return total

def pawn_table(fixed_by_file, variant):
    P = {(0, 0, 0, 0): 1}
    for f in range(8):
        fp_, fe = fixed_by_file.get(f, ({}, set()))
        P = poly_mul(P, file_poly(f, fp_, fe, variant))
    return P

# ---------------- armies ----------------
def armies(fixr, fixk, fixp, rule):
    """list of (p, men, proms, lb, db, o, weight*S) ; o = unfixed non-bishop pieces (K if unfixed, Q, R, N)."""
    out = defaultdict(int)
    for q in range(0, 10):
        for r in range(0, 11):
            for lb in range(0, 11):
                for db in range(0, 11):
                    for n in range(0, 11):
                        if rule == 'tromp':
                            bprom = max(lb + db - 2, 0)
                        else:
                            bprom = max(lb - 1, 0) + max(db - 1, 0)
                        proms = max(q - 1, 0) + max(r - (2 - fixr), 0) + bprom + max(n - 2, 0)
                        if proms > 8 - fixp:
                            continue
                        k = 1 - fixk
                        wt = S // (factorial(q) * factorial(r) * factorial(lb) * factorial(db) * factorial(n))
                        for p in range(0, 8 - fixp - proms + 1):
                            men = 1 + fixr + fixp + p + q + r + lb + db + n
                            out[(p, men, proms, lb, db, k + q + r + n)] += wt
    byp = defaultdict(list)
    for (p, men, proms, lb, db, o), w in out.items():
        byp[p].append((men, proms, lb, db, o, w))
    return byp

# ---------------- one (stm, castling, ep-placement-set) case ----------------
def case_count(fixwr, fixbr, castle_sqs, ep_placements, rule, variant, ARM):
    """castle_sqs: list of (f, r) fixed by castling.  ep_placements: list of (fixed_by_file, extra_fixed_squares)
    (a single entry ({}, []) for no e.p.).  Returns the exact number of urpositions."""
    fixp = 0 if ep_placements[0][1] == [] else 1
    # pawn table summed over placements, keyed (opp, wp, bp) -> {blockedLight: count}
    PT = defaultdict(lambda: defaultdict(int))
    nfixed = None
    for fixed_by_file, ep_sqs in ep_placements:
        blocked = castle_sqs + ep_sqs
        assert len(set(blocked)) == len(blocked)
        nf = len(blocked)
        assert nfixed is None or nfixed == nf
        nfixed = nf
        lfix = sum(light(f, r) for f, r in blocked)
        for (o, w, b, L), c in pawn_table(fixed_by_file, variant).items():
            PT[(o, w, b)][L + lfix] += c
    fixwk, fixbk = int(fixwr > 0), int(fixbr > 0)
    TW = ARM[(fixwr, fixwk, fixp)]
    TB = ARM[(fixbr, fixbk, fixp)]
    np_ = 8 - fixp
    total = 0
    for wp in range(0, np_ + 1):
        for bp in range(0, np_ + 1):
            F = 64 - nfixed - wp - bp
            cache = {}
            for (menw, pw, lbw, dbw, ow, ww) in TW.get(wp, ()):
                for (menb, pb, lbb, dbb, ob, wb) in TB.get(bp, ()):
                    caps = 32 - menw - menb
                    maxuwp = (np_ - bp - pb) + caps - pw
                    maxubp = (np_ - wp - pw) + caps - pb
                    if maxuwp < 0 or maxubp < 0:
                        continue
                    opp = max(0, fixp + wp - maxuwp)
                    LB, DB = lbw + lbb, dbw + dbb
                    key = (opp, LB, DB)
                    g = cache.get(key)
                    if g is None:
                        g = 0
                        for Lb, c in PT.get((opp, wp, bp), {}).items():
                            FL = 32 - Lb
                            FD = F - FL
                            g += c * ffall(FL, LB) * ffall(FD, DB)
                        cache[key] = g
                    if g:
                        total += ww * wb * g * ffall(F - LB - DB, ow + ob)
    assert total % (S * S) == 0
    return total // (S * S)

def ep_list(stm):
    out = []
    for wf in range(8):
        for bf in (wf - 1, wf + 1):
            if not 0 <= bf < 8:
                continue
            if stm == 'w':   # black pawn just moved bf7->bf5; white capturer on wf5
                fbf = {wf: ({5: 'W'}, set()), bf: ({5: 'B'}, {6, 7})}
                sqs = [(wf, 5), (bf, 5), (bf, 6), (bf, 7)]
            else:            # white pawn just moved wf2->wf4; black capturer on bf4
                fbf = {wf: ({4: 'W'}, {2, 3}), bf: ({4: 'B'}, set())}
                sqs = [(wf, 4), (wf, 3), (wf, 2), (bf, 4)]
            out.append((fbf, sqs))
    assert len(out) == 14
    return out

if __name__ == '__main__':
    rule, variant, stm = sys.argv[1], sys.argv[2], sys.argv[3]
    only_ep = len(sys.argv) > 4 and sys.argv[4] == 'eponly'
    t0 = time.time()
    ARM = {}
    for fr in range(3):
        for fp_ in range(2):
            ARM[(fr, int(fr > 0), fp_)] = armies(fr, int(fr > 0), fp_, rule)
    grand = 0
    for wK in (0, 1):
        for wQ in (0, 1):
            for bK in (0, 1):
                for bQ in (0, 1):
                    sq = []
                    if wK or wQ: sq.append((4, 1))
                    if wK: sq.append((7, 1))
                    if wQ: sq.append((0, 1))
                    if bK or bQ: sq.append((4, 8))
                    if bK: sq.append((7, 8))
                    if bQ: sq.append((0, 8))
                    name = ('K' * wK + 'Q' * wQ or '-') + ' ' + ('k' * bK + 'q' * bQ or '-')
                    c0 = 0 if only_ep else case_count(wK + wQ, bK + bQ, sq, [({}, [])], rule, variant, ARM)
                    c1 = case_count(wK + wQ, bK + bQ, sq, ep_list(stm), rule, variant, ARM)
                    grand += c0 + c1
                    print(f'{stm} {name:6s} noEP {c0} EP {c1}  [{time.time() - t0:.0f}s]', flush=True)
    print(f'TOTAL rule={rule} variant={variant} stm={stm} {"(EP only) " if only_ep else ""}{grand}  {time.time() - t0:.0f}s', flush=True)
