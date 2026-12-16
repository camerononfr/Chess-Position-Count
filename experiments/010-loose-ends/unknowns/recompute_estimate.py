"""Recompute the 10k-pilot estimate after resolving some of its 5 unknowns.
Usage: python -I recompute_estimate.py <sample_10k_stage0.tsv> <009 texel_final_out.txt> <resolved texel out> [more...]
A position is legal if 009 or any later run gives 'legal:' with a proof (proofs replayed separately)."""
import sys, math
from fractions import Fraction

N = 8726713169886222032347729969256422370854716254
tsv, texel009, *later = sys.argv[1:]
rows = [l.rstrip('\n').split('\t') for l in open(tsv, encoding='utf-8')][1:]
n = len(rows)
key = lambda fen: ' '.join(fen.split()[:4])
verdict = {}
for path in [texel009] + later:
    for l in open(path, encoding='utf-8'):
        p = l.split()
        if len(p) >= 7:
            v = p[6].rstrip(':')
            if verdict.get(key(l)) != 'legal':  # never downgrade a proven legal position
                verdict[key(l)] = v
mult, status = [], []
for r in rows:
    fen, m, st = r[2], int(r[3]), r[4]
    if st == 'unknown':
        st = verdict[key(fen)]
    mult.append(m)
    status.append(st)
cnt = {s: status.count(s) for s in set(status)}
print('status counts:', cnt)

def est(legal_set):
    w = [Fraction(1, m) if s in legal_set else Fraction(0) for s, m in zip(status, mult)]
    S = sum(w)
    mean = float(S) / n
    var = (sum(float(x) ** 2 for x in w) - n * mean ** 2) / (n - 1)
    L = N * mean
    se = N * math.sqrt(var / n)
    return S, L, se

for label, ls in [('legal only', {'legal'}), ('unknowns counted legal', {'legal', 'unknown'})]:
    S, L, se = est(ls)
    print(f'{label:24s} sum 1/m = {S} ; L = {L:.6e} ; SE = {se:.6e} ; 95% CI [{L - 1.959964 * se:.6e}, {L + 1.959964 * se:.6e}]')
