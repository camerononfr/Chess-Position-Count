"""V-H: compare our tromp/cpr WTM recount, aggregated to (fixwr, fixbr, ep), with the 18 numbers printed in the
comment block of Tromp's CountChess.hs (external/ChessPositionRanking/src/CountChess.hs)."""
import re, sys
rec, hs = sys.argv[1:3]
agg = {}
for l in open(rec):
    m = re.match(r'w (\S+)\s+(\S+)\s+noEP (\d+) EP (\d+)', l)
    if m:
        fw = 0 if m.group(1) == '-' else len(m.group(1)); fb = 0 if m.group(2) == '-' else len(m.group(2))
        agg[(fw, fb, 0)] = agg.get((fw, fb, 0), 0) + int(m.group(3))
        agg[(fw, fb, 1)] = agg.get((fw, fb, 1), 0) + int(m.group(4))
ok = 0
for l in open(hs):
    m = re.match(r'fixwr=(\d) fixbr=(\d) ep=(\d) (\d+)', l)
    if m:
        k = tuple(int(x) for x in m.groups()[:3])
        same = agg[k] == int(m.group(4)); ok += same
        print(k, 'equal' if same else f'DIFF ours {agg[k]} vs {m.group(4)}')
print(f'{ok}/18 equal')
