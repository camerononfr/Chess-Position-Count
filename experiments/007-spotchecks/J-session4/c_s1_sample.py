"""V-J Part C: re-run texel stage 1 on a random sample of the pilot's survivors and compare with its s1 verdicts.

    python -I c_s1_sample.py prepare <outdir> <scratch> <seed> <per_chunk>   -> <scratch>/s1sample.in + .idx
    python -I c_s1_sample.py compare <outdir> <scratch> <rawdir>             (after texelutil wrote s1sample.out)
The sample: <per_chunk> lines of each chunk's gen/cNNNNNN.surv.fen, chosen by random.Random(f'{seed}:{chunk}').
"""
import sys, os, json, random, collections

def lines_of(p):
    with open(p, 'rb') as f:
        return [l for l in f.read().decode('utf-8').replace('\r\n', '\n').split('\n') if l.strip()]

mode, OUT, S = sys.argv[1:4]
cfg = json.load(open(os.path.join(OUT, 'config.json'), encoding='utf-8'))
if mode == 'prepare':
    seed, k = sys.argv[4], int(sys.argv[5])
    ins, idx = [], []
    for c in range(cfg['n_chunks']):
        fens = lines_of(os.path.join(OUT, 'gen', f'c{c:06d}.surv.fen'))
        for i in sorted(random.Random(f'{seed}:{c}').sample(range(len(fens)), k)):
            ins.append(fens[i]); idx.append(f'{c}\t{i}')
    open(os.path.join(S, 's1sample.in'), 'w', encoding='utf-8', newline='\n').write('\n'.join(ins) + '\n')
    open(os.path.join(S, 's1sample.idx'), 'w', encoding='utf-8', newline='\n').write('\n'.join(idx) + '\n')
    print(f'{len(ins)} positions sampled (seed {seed}, {k} per chunk)')
else:
    RAW = sys.argv[4]
    idx = [tuple(map(int, l.split('\t'))) for l in lines_of(os.path.join(S, 's1sample.idx'))]
    mine = lines_of(os.path.join(S, 's1sample.out'))
    s1cache = {}
    same_line = same_status = 0
    diffs = []
    st = collections.Counter()
    assert len(mine) == len(idx), (len(mine), len(idx))
    for (c, i), m in zip(idx, mine):
        if c not in s1cache:
            s1cache[c] = lines_of(os.path.join(OUT, 's1', f'c{c:06d}.s1.txt'))
        p = s1cache[c][i]
        ms, ps = m.split(), p.split()
        assert ms[:4] == ps[:4], (c, i)
        st[(ps[6] if len(ps) > 6 else '-', ms[6] if len(ms) > 6 else '-')] += 1
        same_line += m.split() == p.split()
        same_status += (ms[6:7] == ps[6:7])
        if ms != ps and len(diffs) < 10:
            diffs.append((c, i, p, m))
    out = [f'sample {len(idx)} survivors; identical full lines (all tokens) {same_line}; identical status {same_status}',
           f'(pilot status, re-run status) counts: {dict(st)}']
    for d in diffs:
        out.append(f'  chunk {d[0]} line {d[1]}:\n    pilot {d[2][:300]}\n    rerun {d[3][:300]}')
    print('\n'.join(out))
    open(os.path.join(RAW, 'c_s1_sample_compare.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
