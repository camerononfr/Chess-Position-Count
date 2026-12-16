"""Session 3, experiment 015: Tromp's urposition count refined by bishop square colours.

Re-implements CountChess.hs (Tromp, e7882b7) with every pawn and piece square's colour tracked, so that
the promotion lower bound can count light and dark bishops separately:
    tromp  : bishop promotions = max(b - 2, 0)                       (Tromp's rule)
    colour : bishop promotions = max(lb - 1, 0) + max(db - 1, 0)      (each side starts with 1 light + 1 dark)
With rule 'tromp' this must reproduce Tromp's totals exactly (self-check, by Vandermonde's identity).
ep tables: 'cpr' = Ranking.hs pairs on the e.p. files (cpr's size), 'head' = CountChess.hs at e7882b7.

Usage: python -I count_bc.py [rule] [ep]      (defaults: run all four combinations)
Square colour: file f = 0..7 (a..h), rank r = 1..8; light iff (f + r) is even (a1 dark, h1 light).
Only White to move is counted; the total is twice that (see README: the vertical flip plus colour swap
is a bijection of the space onto itself that exchanges the side to move and swaps light/dark, and both
rules are symmetric in light/dark).
"""
import sys, time
from math import comb, factorial
from collections import defaultdict

def light(f, r):
    return (f + r) % 2 == 0

F15 = factorial(15)
def fp(n, k):  # falling power n (n-1) ... (n-k+1); 0 if k > n
    if k < 0 or n < 0 or k > n:
        return 0
    out = 1
    for i in range(k):
        out *= n - i
    return out

# ---------- armies ----------
def side_table(fixr, fixp, rule):
    """key (p, a=proms+pcs, lb, db, o) -> sum over armies of 15!/(k! q! r! lb! db! n!).
    pcs counts unfixed pieces incl. an unfixed king; o = non-bishop pieces."""
    ur = 2 - fixr
    k = ur // 2
    np0 = 8 - fixp
    T = defaultdict(int)
    for q in range(0, 2 + np0):
        for r in range(0, ur + np0 + 1):
            for lb in range(0, 3 + np0):      # Tromp allows up to 2 + np0 bishops, all of one colour
                for db in range(0, 3 + np0):
                    for n in range(0, 3 + np0):
                        if rule == 'tromp':
                            bp = max(lb + db - 2, 0)
                        else:
                            bp = max(lb - 1, 0) + max(db - 1, 0)
                        proms = max(q - 1, 0) + max(r - ur, 0) + bp + max(n - 2, 0)
                        if proms > np0:
                            continue
                        pcs = k + q + r + lb + db + n
                        w = F15 // (factorial(k) * factorial(q) * factorial(r) * factorial(lb) * factorial(db) * factorial(n))
                        for p in range(0, np0 - proms + 1):
                            T[(p, proms + pcs, lb, db, pcs - lb - db)] += w
    byp = defaultdict(list)
    for (p, a, lb, db, o), w in T.items():
        byp[p].append((a, lb, db, o, w))
    return byp, np0

# ---------- pawn structures ----------
def file_options(par):
    """Opposing-pair options on a file of parity par: list of (s, lp, ls) for each (white rank i < black rank j)."""
    f = par  # any file with that parity has the same colour pattern
    opts = []
    for i in range(2, 7):
        for j in range(i + 1, 8):
            s = j - i - 1
            lp = light(f, i) + light(f, j)
            ls = sum(light(f, x) for x in range(i + 1, j))
            opts.append((s, lp, ls))
    return opts

def pair_dp(n_even, n_odd):
    """dict p -> dict (s, lp, ls) -> ways, choosing pairs on a subset of n_even even + n_odd odd files."""
    dp = {(0, 0, 0, 0): 1}
    for par in [0] * n_even + [1] * n_odd:
        nd = defaultdict(int)
        opts = file_options(par)
        for (p, s, lp, ls), w in dp.items():
            nd[(p, s, lp, ls)] += w           # no pair on this file
            for (ds, dlp, dls) in opts:
                nd[(p + 1, s + ds, lp + dlp, ls + dls)] += w
        dp = nd
    out = defaultdict(lambda: defaultdict(int))
    for (p, s, lp, ls), w in dp.items():
        out[p][(s, lp, ls)] += w
    return out

PAWN_CACHE = {}
PAIRS_8 = pair_dp(4, 4)
PAIRS_6 = pair_dp(3, 3)

def ep_extras(wf, ep):
    """Extra structure on the two e.p. files for White to move: white e.p. pawn on (wf,5); black pawn just
    pushed to (bf,5); (bf,6), (bf,7) empty. Returns lists for the wf file and the bf file of options
    (opp, wpawn squares, bpawn squares, sandwich squares). Mirrors EP_WX_BW_* / EP_WX_BB_* of the port."""
    W = [(0, [], [], [])]
    B = [(0, [], [], [])]
    W += [(1, [], [6], []), (1, [], [7], [6])]                        # 65, 75 (pair uses the e.p. pawn)
    B += [(1, [4], [], []), (1, [3], [], [4]), (1, [2], [], [3, 4])]  # 54, 53, 52
    if ep == 'head':
        W += [(1, [6], [7], []), (1, [3], [4], []), (1, [2], [3], []), (1, [2], [4], [3])]  # 76 43 32 42
        B += [(1, [3], [4], []), (1, [2], [3], []), (1, [2], [4], [3])]                    # 43 32 42
    return W, B

def pawn_light_dist(fixp, wf, wp, bp, opp, ep):
    """Lp -> number of pawn placements (Tromp's structure) where Lp = #light squares holding pawns.
    wp, bp exclude the two e.p. pawns. For fixp=1, wf is the white e.p. pawn's file."""
    out = defaultdict(int)
    if fixp == 0:
        for (s, lp, ls), m in PAIRS_8.get(opp, {}).items():
            R, RL = 48 - 2 * opp - s, 24 - lp - ls
            fw, fb = wp - opp, bp - opp
            if fw < 0 or fb < 0:
                continue
            k = fw + fb
            cwb = comb(k, fw)
            for j in range(0, min(k, RL) + 1):
                c = comb(RL, j) * comb(R - RL, k - j)
                if c:
                    out[lp + j] += m * c * cwb
        return out
    Wopt, Bopt = ep_extras(wf, ep)
    res = defaultdict(int)
    for bf in [wf + 1]:   # one representative: every adjacent bf has the opposite parity to wf
        # fixed e.p. squares: (wf,5) white pawn, (bf,5) black pawn, (bf,6), (bf,7) empty
        lp0 = light(wf, 5) + light(bf, 5)
        lpool0 = 24 - (light(wf, 5) + light(bf, 5) + light(bf, 6) + light(bf, 7))
        for (o1, w1, b1, s1) in Wopt:
            for (o2, w2, b2, s2) in Bopt:
                dop = o1 + o2
                dw, db = len(w1) + len(w2), len(b1) + len(b2)
                if dop > opp or dw > wp or db > bp:
                    continue
                sq_p = [(wf, x) for x in w1 + b1] + [(bf, x) for x in w2 + b2]
                sq_s = [(wf, x) for x in s1] + [(bf, x) for x in s2]
                xlp = sum(light(f, r) for f, r in sq_p)
                xls = sum(light(f, r) for f, r in sq_s)
                ds = len(sq_s)
                opp2 = opp - dop
                for (s, lp, ls), m in PAIRS_6.get(opp2, {}).items():
                    R = 44 - dw - db - 2 * opp2 - ds - s
                    RL = lpool0 - xlp - xls - lp - ls
                    fw, fb = wp - dw - opp2, bp - db - opp2
                    if fw < 0 or fb < 0:
                        continue
                    k = fw + fb
                    cwb = comb(k, fw)
                    for j in range(0, min(k, RL) + 1):
                        c = comb(RL, j) * comb(R - RL, k - j)
                        if c:
                            res[lp0 + xlp + lp + j] += m * c * cwb
    return res

# ---------- castling configurations ----------
# (fixr, list of fixed squares (f, r)) per side; the fixed king is included when fixr > 0
WCAST = {'-': (0, []), 'K': (1, [(4, 1), (7, 1)]), 'Q': (1, [(4, 1), (0, 1)]), 'KQ': (2, [(4, 1), (7, 1), (0, 1)])}
BCAST = {'-': (0, []), 'k': (1, [(4, 8), (7, 8)]), 'q': (1, [(4, 8), (0, 8)]), 'kq': (2, [(4, 8), (7, 8), (0, 8)])}

def count_case(wc, bc, fixp, wf, rule, ep, tables):
    fixwr, wsq = WCAST[wc]
    fixbr, bsq = BCAST[bc]
    fixwk, fixbk = int(fixwr > 0), int(fixbr > 0)
    fixed_light = sum(light(f, r) for f, r in wsq + bsq)
    ep_empty_light = 0
    if fixp:
        # one of (bf,6),(bf,7) is light whichever side bf is on
        ep_empty_light = 1
    Tw, np_ = tables[(fixwr, fixp)]
    Tb, _ = tables[(fixbr, fixp)]
    C0 = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr
    total = 0
    pawn_cache = PAWN_CACHE.setdefault((fixp, wf, ep), {})
    for wp in range(0, np_ + 1):
        for bp in range(0, np_ + 1):
            if wp not in Tw or bp not in Tb:
                continue
            F = 64 - 4 * fixp - fixwk - fixbk - fixwr - fixbr - wp - bp
            Kw = np_ + C0 - wp - 2 * bp   # maxuwp = Kw - (a_w + a_b)
            Kb = np_ + C0 - 2 * wp - bp   # maxubp = Kb - (a_w + a_b)
            # G[(opp, LB, DB)] = sum_Lp pawns(Lp) * fp(F_L, LB) * fp(F_D, DB)
            Gcache = {}
            def G(opp, LB, DB):
                key = (opp, LB, DB)
                if key in Gcache:
                    return Gcache[key]
                pk = (wp, bp, opp)
                if pk not in pawn_cache:
                    pawn_cache[pk] = pawn_light_dist(fixp, wf, wp, bp, opp, ep)
                v = 0
                for Lp, c in pawn_cache[pk].items():
                    FL = 32 - Lp - ep_empty_light - fixed_light
                    FD = F - FL
                    v += c * fp(FL, LB) * fp(FD, DB)
                Gcache[key] = v
                return v
            for (a1, lb1, db1, o1, w1) in Tw[wp]:
                for (a2, lb2, db2, o2, w2) in Tb[bp]:
                    a = a1 + a2
                    if Kw - a < 0 or Kb - a < 0:
                        continue
                    opp = max(0, fixp + wp - (Kw - a))
                    LB, DB, O = lb1 + lb2, db1 + db2, o1 + o2
                    g = G(opp, LB, DB)
                    if g:
                        total += w1 * w2 * g * fp(F - LB - DB, O)
    assert total % (F15 * F15) == 0, 'non-integer count'
    return total // (F15 * F15)

def count_all(rule, ep, log=print):
    tables = {(fr, fx): side_table(fr, fx, rule) for fr in range(3) for fx in range(2)}
    wtm = 0
    per = {}
    for wc in WCAST:
        for bc in BCAST:
            c0 = count_case(wc, bc, 0, None, rule, ep, tables)
            # e.p.: 14 ordered adjacent (wf, bf) placements, 7 with wf even and 7 with wf odd; the count
            # depends only on the parity of wf (bf = wf +- 1 always has the other parity, and the six
            # remaining files are always 3 even + 3 odd), so one representative per parity class
            c1 = 7 * count_case(wc, bc, 1, 0, rule, ep, tables) + 7 * count_case(wc, bc, 1, 1, rule, ep, tables)
            per[(wc, bc)] = (c0, c1)
            wtm += c0 + c1
    return 2 * wtm, per

if __name__ == '__main__':
    combos = [(sys.argv[1], sys.argv[2])] if len(sys.argv) > 2 else [('tromp', 'cpr'), ('tromp', 'head'), ('colour', 'cpr'), ('colour', 'head')]
    TROMP = {'cpr': 8726713169886222032347729969256422370854716254, 'head': 8727878536878208144190883427864082859392620550}
    for rule, ep in combos:
        t = time.time()
        tot, per = count_all(rule, ep)
        msg = f'rule={rule:6s} ep={ep:4s} total={tot}  ({tot:.6e})  {time.time() - t:.0f}s'
        if rule == 'tromp':
            msg += '  matches Tromp' if tot == TROMP[ep] else f'  MISMATCH (Tromp {TROMP[ep]})'
        else:
            msg += f'  ratio to Tromp {ep}: {tot / TROMP[ep]:.6f}'
        print(msg, flush=True)
        for (wc, bc), (c0, c1) in per.items():
            print(f'    {wc:2s} {bc:2s}  noEP {c0}  EP {c1}', flush=True)
