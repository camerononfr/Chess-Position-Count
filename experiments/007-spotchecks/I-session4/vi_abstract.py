"""V-I (session 4): exhaustive machine check of Lemma 1's per-ply bound over ALL pawn configurations.

Model: a file is the colour pattern of ranks 2..7 ('.', 'W', 'B'); 729 patterns per file. A move changes at most
two files (f and its neighbour g). For every move type that changes pawns, every pair of file patterns (531,441)
and every geometry (rank, direction, colour of the mover), we apply the pawn effect of the move and compute the
decrease of [f has an opposing pair] + [g has an opposing pair]. Reachability is ignored (a superset), so the
maximum found is an upper bound for real games. Moves that change no pawn (piece moves, castling, piece x piece)
leave O unchanged trivially and are not enumerated.

Allowed decrease (Lemma 1): 0 for non-captures, 1 for a capture of a non-pawn, 2 for a capture of a pawn.
Usage: python -I vi_abstract.py
"""
from itertools import product

PATS = [''.join(p) for p in product('.WB', repeat=6)]   # index i -> rank i+2

def has_opp(p):
    below = None
    for ch in p:            # ranks 2..7 upwards
        if ch == 'W':
            below = 'W'
        elif ch == 'B':
            if below == 'W':
                return 1
            below = 'B'
    return 0

HO = {p: has_opp(p) for p in PATS}

def setc(p, rank, ch):
    i = rank - 2
    return p[:i] + ch + p[i + 1:]

def at(p, rank):
    return p[rank - 2] if 2 <= rank <= 7 else '.'

def main():
    res = {}
    def rec(case, dec, allowed):
        cnt, mx = res.get(case, (0, -9))
        res[case] = (cnt + 1, max(mx, dec))
        if dec > allowed:
            raise SystemExit(f'COUNTEREXAMPLE {case} dec={dec}')
    for colour, fwd, enemy in (('W', 1, 'B'), ('B', -1, 'W')):
        home = 2 if colour == 'W' else 7       # double-push origin
        last = 7 if colour == 'W' else 2       # rank from which a pawn promotes
        ep_rank = 5 if colour == 'W' else 4    # rank of the capturer for e.p.
        for pf in PATS:
            o_f = HO[pf]
            for r in range(2, 8):
                if at(pf, r) != colour:
                    continue
                # single-file moves (g irrelevant)
                if r != last and at(pf, r + fwd) == '.':                       # single push
                    rec(f'{colour} push1', o_f - HO[setc(setc(pf, r, '.'), r + fwd, colour)], 0)
                if r == home and at(pf, r + fwd) == '.' and at(pf, r + 2 * fwd) == '.':   # double push
                    rec(f'{colour} push2', o_f - HO[setc(setc(pf, r, '.'), r + 2 * fwd, colour)], 0)
                if r == last:                                                   # promotion by push
                    rec(f'{colour} push=prom', o_f - HO[setc(pf, r, '.')], 0)
                    rec(f'{colour} PxPiece=prom', o_f - HO[setc(pf, r, '.')], 1)  # victim on rank 8/1: not a pawn
                rec(f'piece x {colour} pawn', o_f - HO[setc(pf, r, '.')], 2)
                # two-file moves: the pawn on (f, r) captures onto file g = f +- 1 (either side: same pattern space)
                if r == last:
                    continue
                pf2 = setc(pf, r, '.')
                for pg in PATS:
                    o_g = HO[pg]
                    t = at(pg, r + fwd)
                    if t == '.':        # capture of a piece standing on (g, r+fwd)
                        rec(f'{colour} PxPiece', o_f + o_g - HO[pf2] - HO[setc(pg, r + fwd, colour)], 1)
                    elif t == enemy:    # capture of a pawn
                        rec(f'{colour} PxP', o_f + o_g - HO[pf2] - HO[setc(pg, r + fwd, colour)], 2)
                    if r == ep_rank and at(pg, r) == enemy and at(pg, r + fwd) == '.' and at(pg, r + 2 * fwd) == '.':
                        pg2 = setc(setc(pg, r, '.'), r + fwd, colour)
                        rec(f'{colour} ep', o_f + o_g - HO[pf2] - HO[pg2], 2)
    for k in sorted(res):
        print(f'{k:22s} cases {res[k][0]:9d}  max decrease {res[k][1]}')
    print('RESULT: no configuration exceeds the allowed decrease')

if __name__ == '__main__':
    main()
