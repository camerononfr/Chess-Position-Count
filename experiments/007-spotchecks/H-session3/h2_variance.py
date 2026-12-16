"""V-H, H2: recompute the per-draw relative variance of w = 1[legal]/m on Tromp's 1M sample and the draws needed
for Osterlund's relative SE (from texel/doc/numlegal.md: std_dev 0.001974e44 of 4.823692e44); re-tally the
'survive all rules' share from 013's feature table (arithmetic check only, rules not recomputed here)."""
import sys, gzip, math
fens, texel, feat = sys.argv[1:4]
legal = set()
for l in open(texel):
    p = l.split()
    if len(p) > 6 and p[6] == 'legal:':
        legal.add(' '.join(p[:4]))
n = 0; s = 0.0; s2 = 0.0; nl = 0
for l in open(fens):
    p = l.split()
    if len(p) < 6: continue
    n += 1
    if ' '.join(p[:4]) in legal:
        nl += 1
        w = 1.0 / int(p[5]); s += w; s2 += w * w
mu = s / n; var = s2 / n - mu * mu
v0 = var / mu ** 2
print(f'n={n} legal draws={nl} ({nl/n:.4f})  E[w]={mu:.6f}  Var(w)={var:.6f}  relvar per draw={v0:.3f}')
for name, rse in (('numlegal.md std_dev', 0.001974 / 4.823692), ('numlegal.md CI half-width/1.96', 0.003870 / 1.959964 / 4.823692)):
    print(f'{name}: rel SE {rse:.4e} -> draws needed {v0 / rse**2:.4e}; for a 3x narrower CI {9 * v0 / rse**2:.4e}')
print(f'implied rel. SE of the 1M-sample estimate itself: {math.sqrt(v0 / n):.4e}')
STATIC = ['adjK', 'ntmChk', 'tm3', 'trompDbl', 'epBad', 'cornerB', 'budColour', 'budTrapped', 'pawnCap', 'retro1']
with gzip.open(feat, 'rt') as fh:
    H = {h: i for i, h in enumerate(fh.readline().rstrip('\n').split('\t'))}
    tot = surv = 0
    for l in fh:
        r = l.rstrip('\n').split('\t'); tot += 1
        if not any(int(r[H[x]]) == 1 for x in STATIC):
            surv += 1
print(f'feat1m.tsv re-tally: rows {tot}, no rule fires {surv} ({surv/tot:.4f})')
