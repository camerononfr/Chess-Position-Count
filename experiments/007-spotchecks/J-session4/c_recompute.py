"""V-J Part C: recompute a pipeline run's estimate from its raw files with independent code (read-only on the run).

    python -I c_recompute.py <outdir> <rawdir> <label> [--ranks]

Independent of pipeline.py/estimate.py: parses the raw files itself, recomputes the stage-2 selection from its
definition (SHA-256 of "s2_seed:seed:chunk:draw" < pi*2^64), merges stage-2 and retry outputs itself (flags any
position with both legal and illegal verdicts), replays every proof game itself in python-chess, and computes the
estimate with exact fractions. --ranks also re-draws every chunk with vj_sampler.py and checks each survivor's rank
and the rejection count.
"""
import sys, os, json, glob, hashlib, math, collections
from fractions import Fraction
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OUT, RAW, LABEL = sys.argv[1:4]
DO_RANKS = '--ranks' in sys.argv
N = 8726713169886222032347729969256422370854716254
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38      # CLAIMS C7
B_TOT, SE_B_TOT = 8.18e39, 9.2e38
Z = 1.959964
cfg = json.load(open(os.path.join(OUT, 'config.json'), encoding='utf-8'))
report = []
def say(s):
    print(s, flush=True); report.append(s)

def lines_of(p):
    with open(p, 'rb') as f:
        return [l for l in f.read().decode('utf-8').replace('\r\n', '\n').split('\n') if l.strip()]

def status(tokens):
    return tokens[6].rstrip(':') if len(tokens) > 6 else 'missing'

# ---------------- phase 1 raw files
n = 0; rej = 0; surv_total = 0
cand = []            # (chunk, draw, m_full, m_cpr, fen4, s1line)
s1count = collections.Counter()
ranks_checked = rej_checked = 0
rulesum = collections.Counter()
problems = []
for c in range(cfg['n_chunks']):
    base = f'c{c:06d}'
    st = dict(l.split() for l in lines_of(os.path.join(OUT, 'gen', base + '.stats')))
    draws = int(st['draws']); n += draws; rej += int(st['rank_rejections'])
    rules = {k: int(v) for k, v in st.items() if k.startswith('rule_')}
    rulesum.update(rules)
    if sum(rules.values()) != draws:
        problems.append(f'{base}: rule counts sum {sum(rules.values())} != draws {draws}')
    tsv = [l.split('\t') for l in lines_of(os.path.join(OUT, 'gen', base + '.surv.tsv'))]
    s1 = lines_of(os.path.join(OUT, 's1', base + '.s1.txt'))
    if not (len(tsv) == len(s1) == rules['rule_survivor']):
        problems.append(f'{base}: surv.tsv {len(tsv)}, s1 {len(s1)}, rule_survivor {rules["rule_survivor"]}')
    surv_total += len(tsv)
    for row, line in zip(tsv, s1):
        t = line.split()
        if ' '.join(t[:4]) != row[2]:
            problems.append(f'{base} draw {row[0]}: FEN mismatch')
        s = status(t)
        s1count[s] += 1
        if s in ('unknown', 'legal'):   # a stage-1 'legal:' (2-node proof) is not proven illegal: a candidate
            cand.append((c, int(row[0]), int(row[3]), int(row[4]), row[2], line))
        elif s != 'illegal':
            problems.append(f'{base} draw {row[0]}: stage-1 status {s}')
    if DO_RANKS:
        from vj_sampler import draw_ranks
        ranks, r_rej = draw_ranks(cfg['seed'], c, draws)
        bad = sum(1 for row in tsv if ranks[int(row[0])] != int(row[1]))
        ranks_checked += len(tsv); rej_checked += r_rej
        if bad or r_rej != int(st['rank_rejections']):
            problems.append(f'{base}: {bad} survivor ranks differ from python; rejections {st["rank_rejections"]} vs {r_rej}')
say(f'[{LABEL}] first-match rule totals: {dict(rulesum)}; stage-1 statuses: {dict(s1count)}')
say(f'[{LABEL}] draws n = {n}; rank rejections {rej} ({rej / (n + rej):.6f}, exact 0.235704); survivors {surv_total}; '
    f'candidates {len(cand)}; ranks re-drawn: {DO_RANKS} ({ranks_checked} survivor ranks compared; '
    f'python rejections {rej_checked})')

# ---------------- stage-2 selection, recomputed
pi = cfg['s2_pi']
def sel_hash(c, i):
    h = hashlib.sha256(f"{cfg['s2_seed']}:{cfg['seed']}:{c}:{i}".encode()).digest()
    return int.from_bytes(h[:8], 'big') < Fraction(pi).limit_denominator(10 ** 12) * 2 ** 64
mine = [x for x in cand if sel_hash(x[0], x[1])]
theirs = [l.split('\t', 4) for l in lines_of(os.path.join(OUT, 's2', 'selected.tsv'))]
same_sel = [(x[0], x[1]) for x in mine] == [(int(t[0]), int(t[1])) for t in theirs] and \
    all(int(t[2]) == x[2] and int(t[3]) == x[3] for x, t in zip(mine, theirs))
say(f'[{LABEL}] stage-2 selection: mine {len(mine)}, selected.tsv {len(theirs)}, identical (chunk, draw, m_full, m_cpr): {same_sel}')

# ---------------- stage-2 + retry verdicts, merged independently
verdicts = collections.defaultdict(list)   # fen4 -> [(source, status, tokens)]
for p in sorted(glob.glob(os.path.join(OUT, 's2', 'batches', 'b*', 'final.txt'))) + \
         sorted(glob.glob(os.path.join(OUT, 's2', 'retry_seed*', '*', 'final.txt'))):
    src = os.path.relpath(p, OUT)
    for l in lines_of(p):
        t = l.split()
        verdicts[' '.join(t[:4])].append((src, status(t), t))

import chess
def replay(goal, t):
    if len(t) < 8 or t[7] != 'proof:':
        return False, 'no proof token'
    b = chess.Board()
    try:
        for san in t[8:]:
            b.push_san(san)
    except Exception as e:  # noqa: BLE001
        return False, f'bad move: {e}'
    got = ' '.join(b.fen(en_passant='legal').split()[:4])
    return got == goal, f'{len(t) - 8} plies' if got == goal else f'reached {got}'

outcome = {}
conflicts, replay_fail, info = [], [], collections.Counter()
for c, i, mf, mc, f4, _ in mine:
    vs = verdicts.get(f4, [])
    legal_ok = False
    for src, s, t in vs:
        if s == 'legal':
            ok, why = replay(f4, t)
            if ok:
                legal_ok = True
            else:
                replay_fail.append((f4, src, why))
    ill = any(s == 'illegal' for _, s, _ in vs)
    if legal_ok and ill:
        conflicts.append(f4)
    o = 'legal' if legal_ok else 'illegal' if ill else 'unknown'
    outcome[(c, i)] = o
    info[o] += 1
say(f'[{LABEL}] stage-2 outcomes (own merge + own replays): {dict(info)}; replay failures {len(replay_fail)}; '
    f'legal-vs-illegal conflicts {len(conflicts)}')
for x in replay_fail[:5]:
    say(f'   replay failure: {x}')

# ---------------- estimate, exact arithmetic
def estimate(mkey, b, seb):
    A1 = sum(Fraction(1, x[mkey]) for x in cand)
    A2 = sum(Fraction(1, x[mkey] ** 2) for x in cand)
    res = {}
    for ver in ('low', 'high'):
        bad = [x for x in mine if outcome[(x[0], x[1])] == 'illegal' or (ver == 'low' and outcome[(x[0], x[1])] == 'unknown')]
        R1 = sum(Fraction(1, x[mkey]) for x in bad); R2 = sum(Fraction(1, x[mkey] ** 2) for x in bad)
        PI = Fraction(pi).limit_denominator(10 ** 12)
        T = A1 - R1 / PI                # unbiased for sum over draws of y/m
        Q = A2 - R2 / PI                # unbiased for sum of y/m^2
        s2z = (Q - T * T / n) / (n - 1)  # sample variance of z over the n draws
        v1 = Fraction(N) ** 2 * s2z / n
        v2 = (Fraction(N, n)) ** 2 * (1 - PI) / PI ** 2 * R2
        L = float(Fraction(N, n) * T) + b
        se = math.sqrt(float(v1 + v2) + seb ** 2)
        res[ver] = (L, se, math.sqrt(float(v1)), math.sqrt(float(v2)))
    lo = res['low'][0] - Z * res['low'][1]; hi = res['high'][0] + Z * res['high'][1]
    return res, (lo, hi)
for name, k, b, seb in (('m_cpr + B_omit', 3, B_OMIT, SE_B_OMIT), ('m_full + B (Tromp convention)', 2, B_TOT, SE_B_TOT)):
    res, (lo, hi) = estimate(k, b, seb)
    say(f'[{LABEL}] {name}: low L = {res["low"][0]:.6e} SE {res["low"][1]:.4e} (ph1 {res["low"][2]:.3e}, ph2 {res["low"][3]:.3e}); '
        f'high L = {res["high"][0]:.6e} SE {res["high"][1]:.4e}; interval [{lo:.6e}, {hi:.6e}]')
ej = os.path.join(OUT, 'results', 'estimate.json')
if os.path.exists(ej):
    e = json.load(open(ej, encoding='utf-8'))
    p = e['estimate_m_cpr_plus_B_omit']
    say(f'[{LABEL}] pipeline estimate.json: low L = {p["low"]["L"]:.6e} SE {p["low"]["SE"]:.4e}; high L = {p["high"]["L"]:.6e} '
        f'SE {p["high"]["SE"]:.4e}; interval [{p["interval95"][0]:.6e}, {p["interval95"][1]:.6e}]; outcomes {e["stage2_outcomes"]}')
say(f'[{LABEL}] problems: {len(problems)}' + ''.join(f'\n   {x}' for x in problems[:20]))
with open(os.path.join(RAW, f'c_recompute_{LABEL}.txt'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(report) + '\n')
