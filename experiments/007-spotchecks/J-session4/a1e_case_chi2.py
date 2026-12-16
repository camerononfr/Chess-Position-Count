"""V-J A.1e: end-to-end uniformity of sampler + unrank by case: (side to move, #white castling rooks, #black castling
rooks, e.p.) of 650,000 unranked draws vs the exact case sizes printed by `cprgen size`; chi-square (Wilson-Hilferty p).
    python -I a1e_case_chi2.py <cprgen_size.txt> <fens...>
"""
import sys, math, collections
size = {}
N = None
for l in open(sys.argv[1], encoding='utf-8'):
    p = l.split()
    if p[0] == 'N': N = int(p[1])
    if p[0] == 'stm': size[(p[1], int(p[3]), int(p[5]), int(p[7]))] = int(p[9])
assert sum(size.values()) == N
cnt = collections.Counter(); n = 0
for f in sys.argv[2:]:
    for l in open(f, encoding='utf-8'):
        b, stm, cs, ep = l.split()[:4]
        key = (stm, sum(ch in 'KQ' for ch in cs), sum(ch in 'kq' for ch in cs), 0 if ep == '-' else 1)
        cnt[key] += 1; n += 1
chi = 0.0; k = 0; lines = []; pool_o = 0; pool_e = 0.0
for key, sz in sorted(size.items()):
    e = n * sz / N
    o = cnt.get(key, 0)
    if e >= 5:
        chi += (o - e) ** 2 / e; k += 1
    else:
        pool_o += o; pool_e += e
    lines.append(f'{key}: observed {o}, expected {e:.3f}')
chi += (pool_o - pool_e) ** 2 / pool_e; k += 1
lines.append(f'pooled cells with expected < 5: observed {pool_o}, expected {pool_e:.3f}')
assert sum(cnt.values()) == n and all(key in size for key in cnt)
df = k - 1
z = ((chi / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
p = 0.5 * math.erfc(z / math.sqrt(2))
print('\n'.join(lines))
print(f'n = {n}; cells {k}; chi2 = {chi:.2f}, df = {df}, p = {p:.3f} (Wilson-Hilferty)')
