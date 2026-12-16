"""Session 6: run time and precision of the 9e8-draw big run with the session-6 stage-2 rule, from measured inputs.

Inputs (all read from saved outputs):
  * the 1e6-draw dry run (D:/tools/runs/s6_dryrun, config dryrun.json = big_run.json with seed 20261206, 1 chunk,
    pi 0.005): survivors and candidates per draw, stage-1 thread-seconds per survivor, stage-2 thread-seconds per
    position, retry and fallback thread-seconds, unresolved positions;
  * the 1e7 pilot (D:/tools/runs/pilot1e7): relative variance per draw of phase 1 (10x more draws than the dry run),
    candidate multiplicity moments, and its stage-2 sample under the session-5/6 method (2,850 legal, #13 unresolved).
Model (as session 4's projection.py and session 5's reestimate_pilot.py; CLAIMS C22/C23):
  rel. SE phase 1 = sqrt(v1/n);  unresolved positions u ~ n_s2 * p_u, each worth (N/n)/(pi m) of L, so the interval is
  [low - 1.96 SE_low, high + 1.96 SE_high] with high - low ~ p_u * L (relative), and SE_low^2 adds the phase-2 term
  (1-pi)/(pi^2) * sum 1/m^2 ~ (1-pi)/(n_s2) * p_u * E[1/m^2]/E[1/m]^2 (relative).
  Time: thread-seconds / 12 (12 single-thread texel processes on 6 cores / 12 threads, as measured).
Usage: python -I projection_s6.py   (writes projection_s6_output.txt via Tee)
"""
import os, json, glob, math, collections

Z = 1.959964
OST_HALF = Z * 0.001974e44 / 4.823692e44          # Osterlund 95% half-width, relative (0.0802%)
DRY = 'D:/tools/runs/s6_dryrun'
PILOT = 'D:/tools/runs/pilot1e7'
N_BIG = 900_000_000
THREADS = 12


def load_dones(d):
    return [json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, 's1', 'c*.done.json')))]


def secs(pattern):
    v = [json.load(open(p))['seconds'] for p in glob.glob(pattern)]
    return sum(v), len(v), v


def main():
    # ---- dry run
    dd = load_dones(DRY)
    n = sum(d['draws'] for d in dd)
    surv = sum(d['survivors'] for d in dd)
    cand = sum(d['candidates'] for d in dd)
    s1 = sum(d['s1_thread_seconds'] for d in dd)
    wall1 = sum(d['chunk_wall_seconds'] for d in dd)
    est = json.load(open(os.path.join(DRY, 'results', 'estimate.json')))
    n_s2 = est['stage2_selected']
    s2_tot, n_b, s2_list = secs(os.path.join(DRY, 's2', 'batches', 'b*', 'meta.json'))
    r_tot, n_r, _ = secs(os.path.join(DRY, 's2', 'retry_seed*', '*', 'meta.json'))
    fb_tot = sum(json.load(open(p))['seconds'] for p in glob.glob(os.path.join(DRY, 's2', 'fallback', '*', 'meta.json')))
    n_fb = len(glob.glob(os.path.join(DRY, 's2', 'fallback', '*', 'meta.json')))
    oc = est['stage2_outcomes']
    print(f'DRY RUN (1e6 draws, seed 20261206, pi 0.005): survivors/draw {surv / n:.5f}, candidates/draw {cand / n:.5f}')
    print(f'  stage 1: {s1:.0f} thread-s / {surv} survivors = {1000 * s1 / surv:.1f} ms per survivor; chunk wall {wall1:.0f} s')
    print(f'  stage 2: {n_s2} positions in {n_b} batches, {s2_tot:.0f} thread-s = {s2_tot / n_s2:.1f} s per position; '
          f'batch times (s): median {sorted(s2_list)[len(s2_list) // 2]:.0f}, max {max(s2_list):.0f}')
    print(f'  outcomes after stage 2 + retries + fallback: {oc}; retry tasks {n_r} ({r_tot:.0f} thread-s), '
          f'fallback positions {n_fb} ({fb_tot:.0f} thread-s)')
    for u in est['unknowns']:
        print(f'    unresolved: m_cpr={u["m_cpr"]} {u["fen"]}  [{u["texel_info"][:70]}]')
    # ---- pilot (phase-1 variance; multiplicity moments)
    pd = load_dones(PILOT)
    pn = sum(d['draws'] for d in pd)
    hist = collections.Counter()
    for d in pd:
        for m, c in d['m_cpr_hist'].items():
            hist[int(m)] += c
    pc = sum(hist.values())
    e1 = sum(c / m for m, c in hist.items()) / pc
    e2 = sum(c / (m * m) for m, c in hist.items()) / pc
    mratio = e2 / e1 ** 2
    v1 = 16.9234       # pilot (C21, session-4 estimate.txt): relative variance per draw, phase 1
    print(f'PILOT: cand/draw {pc / pn:.5f}, E[1/m^2]/E[1/m]^2 = {mratio:.5f}, v1 = {v1}')
    # ---- unresolved rate scenarios
    u_dry = oc['unknown']
    rates = [('Osterlund 17/100,000', 17 / 100000),
             ('pilot, new method 1/2,851', 1 / 2851),
             (f'pilot+dry pooled {1 + u_dry}/{2851 + n_s2}', (1 + u_dry) / (2851 + n_s2)),
             ('pooled 95% upper (Poisson)', poisson_upper(1 + u_dry) / (2851 + n_s2))]
    cand_rate = pc / pn
    surv_rate = 0.08317
    t1 = s1 / surv
    t2 = s2_tot / n_s2
    print(f'\nPROJECTION for {N_BIG:.0e} draws (stage-1 {1000 * t1:.1f} ms/survivor, stage-2 {t2:.1f} s/position, '
          f'{THREADS} threads; Osterlund 95% half-width {100 * OST_HALF:.4f}%)')
    h1 = Z * math.sqrt(v1 / N_BIG)
    print(f'  phase-1 sampling only: +-{100 * h1:.4f}% ({OST_HALF / h1:.2f}x narrower than Osterlund)')
    s1_days = N_BIG * surv_rate * t1 / THREADS / 86400
    for t1_alt in (0.040, t1):
        print(f'  stage 1 at {1000 * t1_alt:.1f} ms/survivor: {N_BIG * surv_rate * t1_alt / THREADS / 86400:.2f} days')
    for pi in (0.0005, 0.001, 0.002):
        ns2 = N_BIG * cand_rate * pi
        for t2_alt, lab in ((40.1, 'pilot 40.1 s'), (t2, f'dry run {t2:.1f} s')):
            print(f'  pi = {pi}: E[n_s2] = {ns2:,.0f}; stage 2 at {lab}: {ns2 * t2_alt / THREADS / 86400:.2f} days')
        for name, p in rates:
            rv1 = v1 / N_BIG
            rv2 = (1 - pi) / ns2 * p * mratio
            se_low = math.sqrt(rv1 + rv2)
            se_high = math.sqrt(rv1)
            width_unk = p + Z * (se_low + se_high)            # unresolved left unknown (automatic result)
            half_set = Z * math.sqrt(rv1 + rv2)                # unresolved later proved illegal by hand
            print(f'     {name:30s} E[unresolved] {ns2 * p:6.1f} | left unknown: full width {100 * width_unk:.4f}% '
                  f'({2 * OST_HALF / width_unk:.2f}x narrower) | settled: +-{100 * half_set:.4f}% '
                  f'({OST_HALF / half_set:.2f}x)')


def poisson_upper(k, conf=0.95):
    """Exact one-sided upper limit for a Poisson count k (chi-square via bisection on the CDF)."""
    lo, hi = 0.0, 50.0 + 10 * k
    for _ in range(200):
        mid = (lo + hi) / 2
        cdf = sum(math.exp(-mid) * mid ** i / math.factorial(i) for i in range(k + 1))
        if cdf > 1 - conf:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


if __name__ == '__main__':
    main()
