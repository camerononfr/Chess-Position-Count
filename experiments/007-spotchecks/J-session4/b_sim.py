"""V-J Part B: Monte Carlo check of experiments/018-big-run/estimate.py `compute()` (the real function is imported).

Synthetic two-phase design with known truth: n uniform draws from a space of size NS; a draw is a candidate with
probability PC; a candidate has multiplicity m (1, 2 or 3) and is legal with a probability depending on m.
Stage 2: each candidate selected independently with probability PI; a selected one's outcome is revealed, except
that with probability U it is 'unknown' (independently of the truth). Truth: L = NS * E[y/m * 1{cand}].
Counts are drawn with exact binomials (random.binomialvariate), so pilot-sized n is cheap.
Checks: mean of L^ vs L (bias), mean of SE^2 vs empirical variance, CI coverage (outcomes revealed), coverage of
the reported [low CI low, high CI high] interval when there are unknowns; failures of compute() are counted.

    python -I -B b_sim.py <path to experiments/018-big-run> <seed> <reps> <rawdir> [config-name-substring outname]
"""
import sys, os, random, math, statistics
sys.path.insert(0, sys.argv[1])
import estimate

SEED, REPS, RAW = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
NS = 8726713169886222032347729969256422370854716254
estimate.N = NS
PM = [(1, 0.95), (2, 0.04), (3, 0.01)]

CONFIGS = [  # name, n, PC, PLEGAL by m, pi, u
    ('pilot-like', 10 ** 7, 0.056, {1: 0.995, 2: 0.99, 3: 0.98}, 0.005, 0.01),
    ('pilot-like, no unknowns', 10 ** 7, 0.056, {1: 0.995, 2: 0.99, 3: 0.98}, 0.005, 0.0),
    ('stress: 30% illegal at stage 2', 10 ** 5, 0.07, {1: 0.7, 2: 0.8, 3: 0.4}, 0.1, 0.0),
    ('stress + 5% unknown', 10 ** 5, 0.07, {1: 0.7, 2: 0.8, 3: 0.4}, 0.1, 0.05),
    ('stress, small pi', 10 ** 5, 0.07, {1: 0.7, 2: 0.8, 3: 0.4}, 0.02, 0.0),
    ('rare stage-2 illegal (0.1%)', 10 ** 7, 0.056, {1: 0.999, 2: 0.999, 3: 0.999}, 0.005, 0.0),
    ('rare stage-2 illegal (0.5%), pi 0.005', 10 ** 7, 0.056, {1: 0.995, 2: 0.995, 3: 0.995}, 0.005, 0.0),
    ('tiny n, small pi (domain check)', 4000, 0.07, {1: 0.6, 2: 0.8, 3: 0.4}, 0.02, 0.0),
]

def one(rng, n, pc, plegal, pi, u):
    hist, s2, s2_true = {}, [], []
    left_n, left_p = n, 1.0
    ncand = rng.binomialvariate(n, pc)
    rem, remp = ncand, 1.0
    for m, p in PM:
        k = rem if m == PM[-1][0] else rng.binomialvariate(rem, min(1.0, p / remp))
        rem -= k; remp -= p
        hist[m] = k
        kl = rng.binomialvariate(k, plegal[m])
        for y, cnt in ((True, kl), (False, k - kl)):
            sel = rng.binomialvariate(cnt, pi)
            unk = rng.binomialvariate(sel, u) if u > 0 else 0
            s2 += [(m, 'unknown')] * unk + [(m, 'legal' if y else 'illegal')] * (sel - unk)
            s2_true += [(m, 'legal' if y else 'illegal')] * sel
    return estimate.compute(n, pi, hist, s2, 0.0, 0.0), estimate.compute(n, pi, hist, s2_true, 0.0, 0.0)

ONLY = sys.argv[5] if len(sys.argv) > 5 else ''
OUTNAME = sys.argv[6] if len(sys.argv) > 6 else 'b_sim.txt'
out = [f'seed {SEED}; reps {REPS}; multiplicity law {PM}; NS = cpr size']
for name, n, pc, plegal, pi, u in [c for c in CONFIGS if ONLY in c[0]]:
    L_TRUE = NS * pc * sum(p * plegal[m] / m for m, p in PM)   # = NS * E[z]
    rng = random.Random(f'{SEED}:{name}')
    Ls, SE2s, cov, cov_int, widths, fails = [], [], 0, 0, [], 0
    v1s, v2s = [], []
    for _ in range(REPS):
        try:
            e, et = one(rng, n, pc, plegal, pi, u)
        except ValueError:
            fails += 1
            continue
        L, se = et['high']['L'], et['high']['SE']
        Ls.append(L); SE2s.append(se * se)
        v1s.append(et['high']['SE_phase1'] ** 2); v2s.append(et['high']['SE_phase2'] ** 2)
        cov += (L - estimate.Z * se <= L_TRUE <= L + estimate.Z * se)
        lo, hi = e['interval95']
        cov_int += (lo <= L_TRUE <= hi)
        widths.append(hi - lo)
    k = len(Ls)
    mean = statistics.fmean(Ls); var = statistics.variance(Ls)
    out.append(f'[{name}] n={n} pc={pc} pi={pi} u={u}: truth {L_TRUE:.6e}; mean L^ {mean:.6e} '
               f'(bias {(mean - L_TRUE) / L_TRUE:+.4%} +- {math.sqrt(var / k) / L_TRUE:.4%}); empirical SD/L '
               f'{math.sqrt(var) / L_TRUE:.4%}; mean SE^2 / empirical Var {statistics.fmean(SE2s) / var:.3f} '
               f'(phase-2 share of mean SE^2 {statistics.fmean(v2s) / statistics.fmean(SE2s):.3f}); '
               f'CI95 coverage (outcomes revealed) {cov / k:.4f}; reported interval coverage {cov_int / k:.4f}, '
               f'mean width/L {statistics.fmean(widths) / L_TRUE:.4%}; compute() failures {fails}/{REPS}')
    print(out[-1], flush=True)
with open(os.path.join(RAW, OUTNAME), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(out) + '\n')
