"""Session 3, experiment 013: the same multi-label rules on the other illegal sets named in the brief.
(i) our 10k pilot (uniform, independent seed): shares of each rule, to compare with the 1M sample;
(ii) Tromp's 77,693 texel-illegal positions (both 1M samples): which of our rules catch them, by texel reason;
(iii) the 10,000 ΔU draws (C6 slice): shares.
Usage: python -I other_sets.py <feat_pilot10k.tsv> <pilot10k_6field.txt> <feat_tromp_illegal.tsv> <tromp_illegal_77693.txt> <delta_10k_all_draws.json> <feat_delta.tsv>
"""
import sys, json, collections, math

RULES = ['adjK', 'ntmChk', 'tm3', 'trompDbl', 'epBad', 'cornerB', 'budColour', 'budTrapped', 'pawnCap', 'retro1']
def load(path):
    with open(path, encoding='utf-8') as f:
        H = {h: i for i, h in enumerate(f.readline().rstrip('\n').split('\t'))}
        rows = [l.rstrip('\n').split('\t') for l in f]
    return H, rows
fire = lambda H, r, x: int(r[H[x]]) == 1

def shares(label, H, rows, status=None):
    n = len(rows)
    print(f'\n{label}: n = {n}')
    for x in RULES:
        c = sum(fire(H, r, x) for r in rows)
        p = c / n
        print(f'  {x:10s} {c:7d} {p:7.4f} +- {1.96 * math.sqrt(p * (1 - p) / n):.4f}')
    surv = [i for i, r in enumerate(rows) if not any(fire(H, r, x) for x in RULES if x != 'budColour')]
    print(f'  survive all rules: {len(surv)} ({len(surv) / n:.4f})')
    if status is not None:
        print('  survivors by final status:', dict(collections.Counter(status[i] for i in surv)))
        bad = [x for x in RULES if any(fire(H, rows[i], x) for i in range(n) if status[i] == 'legal')]
        print('  rules firing on a legal position:', bad or 'none')

fp, pilot_txt, ft, tromp_txt, delta_json, fd = sys.argv[1:7]
H, rows = load(fp)
pst = [l.rstrip('\n').split('\t')[1] for l in open(pilot_txt, encoding='utf-8')]
# final status of the 10k pilot: static illegal / texel results (unknown -> resolved in 010)
tex = {}
for path in ['experiments/009-pilot-10k/texel_final_out.txt', 'experiments/010-loose-ends/unknowns/round1_seed1_final.txt',
             'experiments/010-loose-ends/unknowns/round2_seed5_final.txt']:
    for l in open(path, encoding='utf-8'):
        p = l.split()
        if len(p) > 6:
            k = ' '.join(p[:4])
            if tex.get(k) != 'legal':
                tex[k] = p[6].rstrip(':')
fens = [l.split('\t')[0] for l in open(pilot_txt, encoding='utf-8')]
final = [s if s == 'illegal' else tex.get(' '.join(f.split()[:4]), s) for s, f in zip(pst, fens)]
shares('(i) 10k pilot (seed chess-positions-session2-pilot-10k-v1)', H, rows, final)

H2, rows2 = load(ft)
reasons = [l.rstrip('\n').split('\t')[1] for l in open(tromp_txt, encoding='utf-8')]
print(f'\n(ii) Tromp texel-illegal (both 1M samples): n = {len(rows2)}')
by = collections.defaultdict(lambda: [0, 0])
for r, why in zip(rows2, reasons):
    key = ' '.join(why.split()[:3]).split(':')[0]
    by[key][1] += 1
    if any(fire(H2, r, x) for x in RULES):
        by[key][0] += 1
for k, (c, t) in sorted(by.items(), key=lambda kv: -kv[1][1]):
    print(f'  {k:28s} caught {c:6d} / {t:6d}')
for x in RULES:
    print(f'  {x:10s} fires on {sum(fire(H2, r, x) for r in rows2):6d}')

H3, rows3 = load(fd)
shares('(iii) DeltaU slice, 10k draws (seed tromp-ep-delta-slice-10k-v1)', H3, rows3)
