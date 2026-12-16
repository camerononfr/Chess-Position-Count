"""V-H, item H1(d): every proven-legal position must keep refined multiplicity m'(colour) >= 1.
Reads 'FEN(6 fields) legal: ...' lines (other verdicts skipped). Uses our own mult.py.
Usage: python -I h1d_legal_corpus.py <files...>"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mult import multiplicity

tot = 0; uniq = set(); z = collections.Counter(); ep = 0
for path in sys.argv[1:]:
    n = 0
    for line in open(path, encoding='utf-8'):
        p = line.split()
        if len(p) < 7 or p[6] != 'legal:':
            continue
        fen = ' '.join(p[:4]); n += 1; tot += 1; uniq.add(fen)
        ep += p[3] != '-'
        for rule, var in (('colour', 'head'), ('colour', 'cpr'), ('tromp', 'head'), ('tromp', 'cpr')):
            if multiplicity(fen, rule, var) == 0:
                z[(rule, var)] += 1
                if rule == 'colour' and var == 'head':
                    print('ZERO colour/head', fen)
    print(f'{path}: {n} legal lines')
print(f'total legal lines {tot}, distinct positions {len(uniq)}, with e.p. square {ep}')
for rule in ('colour', 'tromp'):
    for var in ('head', 'cpr'):
        print(f'  m({rule},{var}) = 0 on {z[(rule, var)]} lines')
