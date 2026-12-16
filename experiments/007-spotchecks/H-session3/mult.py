"""Verifier V-H: per-position multiplicity in Tromp's urposition space, written from the CountChess.hs /
Ranking.hs definitions (not from mc_check.mjs / urChoices).

m(rule, variant)(position) = sum over e.p. capturer choices of e_k(c_0, ..., c_7), where
  k   = minOpp = max(0, fixp + wp - maxuwp) with promotions counted by `rule`,
  c_f = number of allowed opposing pairs on file f: two pawns consecutive on the file (no pawn between them),
        white below, black above; on the two e.p. files of the chosen capturer, variant 'cpr' allows only
        pairs containing that file's e.p. pawn, variant 'head' allows every such pair;
  e_k = k-th elementary symmetric polynomial (choose k files, one pair on each).
m = 0 when the army fails (pawns + promotions > 8 - fixp) or a guard maxuwp/maxubp < 0, or the castling /
e.p. fixed squares are not as Tromp's structure needs.
rule 'tromp': bishop promotions max(b-2, 0); rule 'colour': max(lb-1, 0) + max(db-1, 0).
proms_override=(white, black) replaces the promotion lower bounds by given (e.g. true) counts.
"""

def light(f, r):   # f 0..7, r 1..8 ; a1 dark
    return (f + r) % 2 == 0

def parse(fen):
    parts = fen.split()
    board, stm, cas, ep = parts[0], parts[1], parts[2], parts[3]
    sq = {}
    rows = board.split('/')
    assert len(rows) == 8
    for i, row in enumerate(rows):
        r = 8 - i
        f = 0
        for ch in row:
            if ch.isdigit():
                f += int(ch)
            else:
                sq[(f, r)] = ch
                f += 1
        assert f == 8, fen
    return sq, stm, cas, ep

def esym(vals, k):
    e = [1] + [0] * k
    for v in vals:
        for j in range(k, 0, -1):
            e[j] += e[j - 1] * v
    return e[k] if k >= 0 else 0

def multiplicity(fen, rule='tromp', variant='cpr', proms_override=None):
    sq, stm, cas, ep = parse(fen)
    fixwr = ('K' in cas) + ('Q' in cas)
    fixbr = ('k' in cas) + ('q' in cas)
    # castling fixed pieces must be in place
    if fixwr and sq.get((4, 1)) != 'K': return 0
    if 'K' in cas and sq.get((7, 1)) != 'R': return 0
    if 'Q' in cas and sq.get((0, 1)) != 'R': return 0
    if fixbr and sq.get((4, 8)) != 'k': return 0
    if 'k' in cas and sq.get((7, 8)) != 'r': return 0
    if 'q' in cas and sq.get((0, 8)) != 'r': return 0
    fixp = 0 if ep == '-' else 1
    # pawns only on ranks 2..7
    for (f, r), ch in sq.items():
        if ch in 'Pp' and r in (1, 8):
            return 0
    cnt = {}
    for (f, r), ch in sq.items():
        key = ch
        if ch in 'Bb':
            key = ch + ('L' if light(f, r) else 'D')
        cnt[key] = cnt.get(key, 0) + 1
    g = lambda k: cnt.get(k, 0)
    def proms(Q, R, BL, BD, N):
        if rule == 'tromp':
            bpr = max(BL + BD - 2, 0)
        else:
            bpr = max(BL - 1, 0) + max(BD - 1, 0)
        return max(Q - 1, 0) + max(R - 2, 0) + bpr + max(N - 2, 0)
    wpr = proms(g('Q'), g('R'), g('BL'), g('BD'), g('N'))
    bpr = proms(g('q'), g('r'), g('bL'), g('bD'), g('n'))
    if proms_override is not None:   # true promotion counts of a known game (premise test, h1c_true_proms.py)
        wpr, bpr = proms_override
    wp, bp = g('P') - fixp, g('p') - fixp
    np_ = 8 - fixp
    if wp + wpr > np_ or bp + bpr > np_:
        return 0
    menW = sum(v for k, v in cnt.items() if k[0].isupper())
    menB = sum(v for k, v in cnt.items() if k[0].islower())
    caps = 32 - menW - menB
    maxuwp = (np_ - bp - bpr) + caps - wpr
    maxubp = (np_ - wp - wpr) + caps - bpr
    if maxuwp < 0 or maxubp < 0:
        return 0
    k = max(0, fixp + wp - maxuwp)
    # e.p. choices: list of {file: rank of its fixed e.p. pawn}
    choices = []
    if fixp == 0:
        choices = [{}]
    else:
        x = ord(ep[0]) - 97
        if stm == 'w':
            assert ep[1] == '6'
            if sq.get((x, 5)) != 'p' or (x, 6) in sq or (x, 7) in sq: return 0
            for wf in (x - 1, x + 1):
                if 0 <= wf < 8 and sq.get((wf, 5)) == 'P':
                    choices.append({wf: 5, x: 5})
        else:
            assert ep[1] == '3'
            if sq.get((x, 4)) != 'P' or (x, 3) in sq or (x, 2) in sq: return 0
            for bf in (x - 1, x + 1):
                if 0 <= bf < 8 and sq.get((bf, 4)) == 'p':
                    choices.append({x: 4, bf: 4})
    total = 0
    for ch in choices:
        c = []
        for f in range(8):
            pawns = [(r, sq[(f, r)]) for r in range(2, 8) if sq.get((f, r), '.') in 'Pp']
            n = 0
            for (r1, a), (r2, b) in zip(pawns, pawns[1:]):
                if a == 'P' and b == 'p':
                    if f in ch and variant == 'cpr' and ch[f] not in (r1, r2):
                        continue
                    n += 1
            c.append(n)
        total += esym(c, k)
    return total
