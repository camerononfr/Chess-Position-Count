"""Session 3, experiment 013, task 2(c): what would excluding a rule's positions EXACTLY (a counted, smaller
space) buy for the estimate's CI, per draw and per CPU second?

Model (ESTIMATED): w = 1/m if the draw is legal, else 0 (m = Tromp multiplicity; the reduced space's own
multiplicities are approximated by m, except where noted). For a rule removing a fraction f of Tromp's space:
  rejection sampling from Tromp's space + exact N' : Var ratio per raw draw     = (1-f) Var(w|S') / Var(w)
  direct sampler of S'                              : Var ratio per draw of S'   = (1-f)^2 Var(w|S') / Var(w)
CPU per draw = c_u (draw/unrank) + c_f (static rules, ~0.03 ms) + q * c_1 (texel stage 1 on survivors);
a rule that is already one of the static rules removes no stage-1 work, so in S' q' = q/(1-f).
Usage: python -I value_of_constraints.py <feat1m.tsv> <sortedRnd1mFENs> <Texel.out.94903> [c1_ms]
"""
import sys, math

feat_path, fens_path, texel_path = sys.argv[1:4]
c1 = float(sys.argv[4]) if len(sys.argv) > 4 else 20.9
fens = [l.split('\t')[0].strip() for l in open(fens_path, encoding='utf-8') if l.strip()]
legal = set()
for l in open(texel_path, encoding='utf-8'):
    p = l.split()
    if len(p) > 6 and p[6] == 'legal:':
        legal.add(' '.join(p[:6]))
rows = []
with open(feat_path, encoding='utf-8') as f:
    H = {h: i for i, h in enumerate(f.readline().rstrip('\n').split('\t'))}
    for line in f:
        rows.append(line.rstrip('\n').split('\t'))
n = len(rows)
w = [(1.0 / int(r[H['mult']])) if fens[i] in legal else 0.0 for i, r in enumerate(rows)]
def fire(r, rule):
    return any(int(r[H[x]]) == 1 for x in rule)
STATIC = ['adjK', 'ntmChk', 'tm3', 'trompDbl', 'epBad', 'cornerB', 'budTrapped', 'pawnCap', 'retro1']
q = sum(1 for r in rows if not fire(r, STATIC)) / n      # fraction of draws that reach texel stage 1

def stats(idx):
    m = len(idx)
    s = sum(w[i] for i in idx); s2 = sum(w[i] ** 2 for i in idx)
    mu = s / m
    return m, mu, s2 / m - mu * mu

_, mu0, var0 = stats(range(n))
v0 = var0 / mu0 ** 2
print(f'n={n}  E[w]={mu0:.6f}  Var(w)={var0:.6f}  relvar per draw v0={v0:.3f}  q (reach stage 1)={q:.4f}  c1={c1} ms')
eps_ost = (4.827561e44 - 4.819822e44) / 2 / 1.959964 / 4.823692e44
print(f'draws for Osterlund-level rel. SE {eps_ost:.3e}: {v0 / eps_ost ** 2:.3e};  for 1/3 of it: {9 * v0 / eps_ost ** 2:.3e}')
print()
print('rule set (excluded exactly)            f      p\'_w   VR/raw  VR/direct  CPU ratio direct (c_u = 0.01 / 2.2 / 6.3 ms)')
sets = [['adjK'], ['ntmChk'], ['tm3'], ['budColour'], ['budTrapped'], ['pawnCap'], ['retro1'],
        ['ntmChk', 'budColour'], ['ntmChk', 'budColour', 'adjK', 'tm3'], STATIC]
for rule in sets:
    keep = [i for i in range(n) if not fire(rows[i], rule)]
    m, mu, var = stats(keep)
    f = 1 - m / n
    vr_raw = (1 - f) * var / var0
    vr_dir = (1 - f) ** 2 * var / var0
    out = []
    for cu in (0.01, 2.2, 6.3):
        base = cu + 0.03 + q * c1
        new = cu + 0.03 + q * c1 / (1 - f)
        out.append(vr_dir * new / base)
    name = '+'.join(rule) if rule is not STATIC else 'ALL static rules'
    print(f'{name[:38]:38s} {f:6.4f} {mu:7.4f} {vr_raw:7.3f} {vr_dir:9.3f}   ' + ' / '.join(f'{x:.3f}' for x in out))
print()
print('VR = variance ratio vs. plain sampling of Tromp\'s space (CI width scales with sqrt(VR)).')
print('CPU ratio < 1 means the counted space reaches a given CI with less CPU, given a sampler as fast as c_u.')
