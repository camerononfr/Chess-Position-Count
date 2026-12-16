"""V-H, item H1(c): counterexample search for the PREMISE of the bishop-colour bound, i.e. Tromp's conditions
(army, guards, minOpp / opposing-pair files) evaluated with the TRUE promotion counts of an actual game.
For every 'legal: proof:' line, count the promotions each side makes in the proof game (SAN tokens that move a
pawn to rank 8/1 with a piece letter), check T >= the colour lower bound >= Tromp's lower bound, and that the
position still has multiplicity >= 1 in Tromp's head-variant structure with T in place of the lower bounds.
Usage: python -I h1c_true_proms.py <files...>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mult import multiplicity, parse, light

PROM = re.compile(r'^[a-h](x[a-h])?[18]=?[QRBN]')

def lower_bounds(fen):
    sq, *_ = parse(fen)
    c = collections.Counter()
    for (f, r), ch in sq.items():
        c[ch + (('L' if light(f, r) else 'D') if ch in 'Bb' else '')] += 1
    out = {}
    for side, (Q, R, BL, BD, N) in (('w', ('Q', 'R', 'BL', 'BD', 'N')), ('b', ('q', 'r', 'bL', 'bD', 'n'))):
        base = max(c[Q] - 1, 0) + max(c[R] - 2, 0) + max(c[N] - 2, 0)
        out[side] = (base + max(c[BL] + c[BD] - 2, 0), base + max(c[BL] - 1, 0) + max(c[BD] - 1, 0))
    return out

tot = 0; fail = 0; order_bad = 0; slack = collections.Counter(); tight = 0
for path in sys.argv[1:]:
    for line in open(path, encoding='utf-8'):
        p = line.split()
        if len(p) < 8 or p[6] != 'legal:' or p[7] != 'proof:':
            continue
        fen = ' '.join(p[:4])
        T = [0, 0]
        for i, tok in enumerate(p[8:]):
            if PROM.match(tok):
                T[i % 2] += 1
        tot += 1
        lb = lower_bounds(fen)
        if not (lb['w'][0] <= lb['w'][1] <= T[0] and lb['b'][0] <= lb['b'][1] <= T[1]):
            order_bad += 1
            print('LB ORDER VIOLATED', fen, T, lb)
        m_true = multiplicity(fen, 'tromp', 'head', proms_override=tuple(T))
        if m_true == 0:
            fail += 1
            print('PREMISE FAILS (multiplicity 0 with true promotions)', fen, 'T =', T)
        slack[(T[0] - lb['w'][1]) + (T[1] - lb['b'][1])] += 1
print(f'legal positions with proof games: {tot}')
print(f'  T >= colour LB >= Tromp LB violated: {order_bad}')
print(f'  multiplicity 0 with true promotion counts (premise counterexamples): {fail}')
print('  distribution of (T_w + T_b) - (colour LB_w + LB_b):', dict(sorted(slack.items())))
