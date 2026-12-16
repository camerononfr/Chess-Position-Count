"""V-J Part A.2 (prepare): pick ~2,000+ ranks of the pilot's stream (seed 20261204) and check the pilot's gen files.

    python -I a2_prepare.py <pilot_gen_dir> <scratchdir> <rawdir>

1. Regenerates with vj_sampler.py the full 100,000-draw streams of chunks 0, 1, 2, 50, 99.
2. For every pilot chunk whose gen files exist among those: each survivor row (draw index, rank) of cNNNNNN.surv.tsv
   must equal the Python rank at that draw index, and rank_rejections in cNNNNNN.stats must equal Python's count.
3. Selects draws 0-199 and 99800-99999 of each of the 5 chunks, plus every pilot survivor of chunks 0-2 with an
   e.p. square or with m_full != m_cpr, plus 60 further survivors per chunk 0-2 (first ones); writes them sorted
   ascending (unique) to <scratch>/a2_sortedRanks.txt and the (chunk, draw, rank, source) list to raw/a2_selection.tsv.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vj_sampler import draw_ranks

GEN, SCRATCH, RAW = sys.argv[1:4]
SEED = 20261204
CHUNKS = [0, 1, 2, 50, 99]
log = []
def say(s):
    print(s, flush=True); log.append(s)

sel = {}   # rank -> (chunk, draw, source)
for c in CHUNKS:
    ranks, rej = draw_ranks(SEED, c, 100000)
    for i in list(range(200)) + list(range(99800, 100000)):
        sel.setdefault(ranks[i], (c, i, 'stream'))
    base = os.path.join(GEN, f'c{c:06d}')
    if os.path.exists(base + '.stats'):
        st = dict(l.split() for l in open(base + '.stats', encoding='utf-8') if l.strip())
        rows = [l.rstrip('\n').split('\t') for l in open(base + '.surv.tsv', encoding='utf-8') if l.strip()]
        bad = sum(1 for r in rows if ranks[int(r[0])] != int(r[1]))
        say(f'pilot chunk {c}: stats draws {st["draws"]}, rank_rejections {st["rank_rejections"]} (python {rej}); '
            f'{len(rows)} survivor rows, {bad} with a rank different from python at the same draw index; '
            f'rows with e.p. {sum(1 for r in rows if r[2].split()[3] != "-")}, m_full != m_cpr '
            f'{sum(1 for r in rows if r[3] != r[4])}')
        extra = [r for r in rows if r[2].split()[3] != '-' or r[3] != r[4]] + rows[:60]
        for r in extra:
            sel.setdefault(int(r[1]), (c, int(r[0]), 'pilot-survivor' + (' ep' if r[2].split()[3] != '-' else '')
                                       + (' m_full!=m_cpr' if r[3] != r[4] else '')))
    else:
        say(f'pilot chunk {c}: no gen files yet (stream only)')
srt = sorted(sel)
with open(os.path.join(SCRATCH, 'a2_sortedRanks.txt'), 'w', encoding='utf-8', newline='\n') as f:
    f.write(''.join(f'{r}\n' for r in srt))
with open(os.path.join(RAW, 'a2_selection.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('rank\tchunk\tdraw\tsource\n' + ''.join(f'{r}\t{sel[r][0]}\t{sel[r][1]}\t{sel[r][2]}\n' for r in srt))
say(f'selected {len(srt)} unique ranks (sorted ascending)')
with open(os.path.join(RAW, 'a2_prepare.txt'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(log) + '\n')
