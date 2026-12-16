"""Session 6b: are the chunks finished after the resume (09:05:38) consistent with those finished before the stop?
Light, read-only: reads the small s1/c*.done.json files, progress.log, and the s1.txt / gen files of the resumed chunks.
Run: D:\\tools\\venv\\Scripts\\python.exe -I consistency_check.py > consistency_check_output.txt
"""
import glob, json, os, re, statistics, sys

OUT = r'D:\tools\runs\big9e8'
RESUME = '2026-12-05 09:05:38'

done = {}
for p in glob.glob(os.path.join(OUT, 's1', 'c*.done.json')):
    d = json.load(open(p, encoding='utf-8'))
    done[d['chunk']] = d
log = open(os.path.join(OUT, 'progress.log'), encoding='utf-8').read().splitlines()
s1_lines = {}
for line in log:
    m = re.match(r'\S+ \S+ s1 c(\d{6}):', line)
    if m:
        c = int(m.group(1))
        s1_lines[c] = s1_lines.get(c, 0) + 1

before = sorted(c for c, d in done.items() if d['finished'] < RESUME)
after = sorted(c for c, d in done.items() if d['finished'] >= RESUME)
print(f'done chunks: {len(done)}; finished before the stop: {len(before)} ({before[0]}..{before[-1]}); '
      f'after the resume: {len(after)} {after}')
problems = []
if before != list(range(len(before))):
    problems.append('chunks finished before the stop are not 0..k-1')
dup = [c for c, k in s1_lines.items() if k != 1]
if dup:
    problems.append(f'chunks logged as finished more than once: {dup}')
missing = [c for c in done if c not in s1_lines]
if missing:
    problems.append(f'done.json without a progress.log line: {missing}')

keys = ('survivors', 'candidates')
def illegal(d): return d['s1_status'].get('illegal', 0)
ref = {k: [done[c][k] for c in before] for k in keys}
ref['illegal'] = [illegal(done[c]) for c in before]
ref['candidate_fraction'] = [done[c]['candidates'] / done[c]['survivors'] for c in before]
print('\nreference (chunks finished before the stop): mean, sd, min, max')
for k, v in ref.items():
    print(f'  {k:18s} {statistics.mean(v):12.4f} {statistics.stdev(v):9.4f} {min(v):10.4f} {max(v):10.4f}')

print('\nresumed chunks: value (z-score against the reference); checks')
for c in after:
    d = done[c]
    vals = {'survivors': d['survivors'], 'candidates': d['candidates'], 'illegal': illegal(d),
            'candidate_fraction': d['candidates'] / d['survivors']}
    zs = {k: (vals[k] - statistics.mean(ref[k])) / statistics.stdev(ref[k]) for k in vals}
    # internal consistency, re-derived here from the files (finalize_chunk already enforces these)
    name = f'c{c:06d}'
    s1 = open(os.path.join(OUT, 's1', name + '.s1.txt'), encoding='utf-8').read().splitlines()
    surv = open(os.path.join(OUT, 'gen', name + '.surv.fen'), encoding='utf-8').read().splitlines()
    fen4 = lambda s: ' '.join(s.split()[:4])
    aligned = len(s1) == len(surv) == d['survivors'] == d['gen']['rule_survivor'] and \
        all(fen4(a) == fen4(b) for a, b in zip(s1, surv))
    status_ok = sum(d['s1_status'].values()) == d['survivors']
    draws_ok = d['draws'] == 1000000
    print(f'  {name}: ' + ', '.join(f'{k} {vals[k]:.4f} ({zs[k]:+.2f})' if k == 'candidate_fraction'
                                    else f'{k} {vals[k]} ({zs[k]:+.2f})' for k in vals) +
          f'; draws 10^6 {draws_ok}; s1 lines = survivors = generator count, same FENs in order {aligned}; '
          f'statuses sum {status_ok}; finished {d["finished"]}')
    if not (aligned and status_ok and draws_ok):
        problems.append(f'{name} failed an internal check')
    if max(abs(z) for z in zs.values()) > 4:
        problems.append(f'{name} is more than 4 sd from the reference')

print('\nproblems:', problems if problems else 'none')
sys.exit(1 if problems else 0)
