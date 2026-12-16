"""V-J Part A.2 (compare): Tromp's own `cpr unrank` vs `cprgen unrank` on the same sorted ranks.

    python -I a2_compare.py <sortedRanks> <tromp_fens> <cprgen_fens> <selection.tsv> <rawdir>
Compares full 6-field lines (board, side, castling, e.p., num0, num1) after stripping CR.
"""
import sys, os, collections
rk, tf, cf, selp, raw = sys.argv[1:6]
ranks = [l.strip() for l in open(rk, encoding='utf-8') if l.strip()]
tb = open(tf, 'rb').read(); cb = open(cf, 'rb').read()
t = [l for l in tb.decode().replace('\r\n', '\n').split('\n') if l.strip()]
c = [l for l in cb.decode().replace('\r\n', '\n').split('\n') if l.strip()]
sel = {l.split('\t')[0]: l.rstrip('\n').split('\t')[1:] for l in open(selp, encoding='utf-8') if not l.startswith('rank')}
out = [f'ranks {len(ranks)}; tromp lines {len(t)} (CRLF {b"\r\n" in tb}); cprgen lines {len(c)} (CRLF {b"\r\n" in cb})']
diff = [(i, a, b) for i, (a, b) in enumerate(zip(t, c)) if a.split() != b.split()]
out.append(f'lines differing (all 6 fields): {len(diff)}')
for i, a, b in diff[:10]:
    out.append(f'  rank {ranks[i]}:\n    tromp  {a}\n    cprgen {b}')
src = collections.Counter(sel[r][2] for r in ranks)
ep = sum(1 for l in c if l.split()[3] != '-')
stm = collections.Counter(l.split()[1] for l in c)
cas = sum(1 for l in c if l.split()[2] != '-')
mult = collections.Counter(l.split()[5] for l in c)
out.append(f'by source: {dict(src)}; e.p. lines {ep}; castling lines {cas}; side to move {dict(stm)}; num1 histogram {dict(sorted(mult.items(), key=lambda x: int(x[0])))}')
out.append(f'IDENTICAL: {len(t) == len(c) == len(ranks) and not diff}')
print('\n'.join(out))
with open(os.path.join(raw, 'a2_tromp_vs_cprgen.txt'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(out) + '\n')
