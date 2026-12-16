"""Session 3, experiment 013: rank illegality causes by share of Tromp's rankable space.

Input: features TSV for Tromp's uniform 1M sample (features.mjs over sortedRnd1mFENs) and
Texel.out.94903 (texel/manual verdicts for the 94,903 Legality.hs survivors of that sample).
Usage: python -I analyze.py <feat1m.tsv> <sortedRnd1mFENs> <Texel.out.94903> > analyze_output.txt
"""
import sys, collections, math, json

feat_path, fens_path, texel_path = sys.argv[1:4]

fens = [l.split('\t')[0].strip() for l in open(fens_path, encoding='utf-8') if l.strip()]
texel = {}
for l in open(texel_path, encoding='utf-8'):
    p = l.split()
    if len(p) < 7:
        continue
    fen = ' '.join(p[:6])
    verdict = p[6]
    reason = 'legal' if verdict == 'legal:' else 'texel:' + ' '.join(p[7:10]).split(':')[0]
    if fen in texel and texel[fen] != reason:
        print('WARNING conflicting texel verdicts for', fen)
    texel[fen] = reason

rows = []
with open(feat_path, encoding='utf-8') as f:
    header = f.readline().rstrip('\n').split('\t')
    for line in f:
        rows.append(line.rstrip('\n').split('\t'))
assert len(rows) == len(fens) == 1_000_000, (len(rows), len(fens))
H = {h: i for i, h in enumerate(header)}
FEATS = ['adjK', 'ntmChk', 'tm3', 'trompDbl', 'epBad', 'cornerB', 'budColour', 'budTrapped', 'pawnCap', 'retro1']

n = len(rows)
status = []          # 'legal', 'static', or texel reason
mult = []
for r, fen in zip(rows, fens):
    tr = r[H['tromp']]
    m = int(r[H['mult']])
    mult.append(m)
    if tr.startswith('Illegal'):
        status.append('static:' + tr)
    else:
        status.append(texel[fen])
nlegal = sum(1 for s in status if s == 'legal')
wlegal = sum(1 / m for s, m in zip(status, mult) if s == 'legal')
print(f'n = {n}; legal = {nlegal}; sum 1/m over legal = {wlegal:.4f}; p_w = {wlegal / n:.6f}')
print('status tally:')
for k, v in collections.Counter(status).most_common():
    print(f'  {v:8d} {k}')

def fval(r, f):
    v = int(r[H[f]])
    return 1 if v == 1 else 0

# --- soundness on the legal positions of this sample
print('\nSoundness: feature fires on a legal position?')
for f in FEATS:
    bad = sum(1 for r, s in zip(rows, status) if s == 'legal' and fval(r, f))
    print(f'  {f:10s} {bad}')

# --- marginal shares
print('\nMarginal share of the space (fraction of 1M uniform draws where the rule fires):')
print(f'  {"rule":10s} {"count":>8s} {"share":>8s} {"95%CI +-":>9s} {"only rule":>9s}')
for f in FEATS:
    c = sum(fval(r, f) for r in rows)
    only = sum(1 for r in rows if fval(r, f) and sum(fval(r, g) for g in FEATS if g not in (f, 'budColour')) == 0
               and (f != 'budTrapped' or True))
    p = c / n
    print(f'  {f:10s} {c:8d} {p:8.4f} {1.96 * math.sqrt(p * (1 - p) / n):9.4f} {only:9d}')

# ntm check breakdown
print('\nSide-not-to-move-in-check breakdown (shares of the space):')
cnt = collections.Counter()
for r in rows:
    if fval(r, 'ntmChk'):
        pn, adj, far = int(r[H['ntmChkPN']]), int(r[H['ntmChkAdj']]), int(r[H['ntmChkFar']])
        cnt['by pawn/knight'] += pn
        cnt['by adjacent piece'] += adj
        cnt['by P/N or adjacent ("local")'] += 1 if (pn or adj) else 0
        cnt['only distant sliders'] += far
for k, v in cnt.items():
    print(f'  {k:32s} {v:8d} {v / n:.4f}')

# --- greedy cumulative coverage of the illegal mass (unweighted draws)
print('\nGreedy cumulative coverage (share of space removed, legal fraction p\' of what remains):')
remaining = list(range(n))
order = []
avail = [f for f in FEATS if f != 'budColour']
while avail:
    best = max(avail, key=lambda f: sum(fval(rows[i], f) for i in remaining))
    gain = sum(fval(rows[i], best) for i in remaining)
    remaining = [i for i in remaining if not fval(rows[i], best)]
    avail.remove(best)
    wl_rem = sum(1 / mult[i] for i in remaining if status[i] == 'legal')
    print(f'  + {best:10s} removes {gain:8d} ({gain / n:.4f}); remaining {len(remaining):8d} ({len(remaining) / n:.4f}); p\'_w = {wl_rem / len(remaining):.4f}')
    order.append((best, gain, len(remaining)))

# --- residual: positions no rule catches, by final status
print('\nResidual after all rules (what still needs texel):')
res = collections.Counter(status[i] for i in remaining)
for k, v in res.most_common():
    print(f'  {v:8d} {v / n:.4f} {k}')

# --- texel-illegal positions: which static rule (beyond Legality.hs) catches them
print('\nTexel-illegal positions (passed Legality.hs): caught by our extra rules?')
tex_idx = [i for i in range(n) if status[i].startswith('texel:')]
print(f'  total texel-illegal: {len(tex_idx)}')
for f in ['epBad', 'cornerB', 'budColour', 'budTrapped', 'pawnCap', 'retro1']:
    c = sum(fval(rows[i], f) for i in tex_idx)
    print(f'  {f:10s} {c:8d} ({c / len(tex_idx):.3f})')
anyc = sum(1 for i in tex_idx if any(fval(rows[i], f) for f in FEATS))
print(f'  any rule  {anyc:8d} ({anyc / len(tex_idx):.3f})')
print('  by texel reason, caught / total:')
byr = collections.defaultdict(lambda: [0, 0])
for i in tex_idx:
    byr[status[i]][1] += 1
    if any(fval(rows[i], f) for f in FEATS):
        byr[status[i]][0] += 1
for k, (c, t) in sorted(byr.items(), key=lambda kv: -kv[1][1]):
    print(f'    {k:28s} {c:7d} / {t:7d}')

json.dump({'n': n, 'nlegal': nlegal, 'wlegal': wlegal, 'order': order,
           'residual': dict(res)}, open(feat_path + '.summary.json', 'w'), indent=1)
