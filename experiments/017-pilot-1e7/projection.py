"""Session 4, experiment 017: project time and precision of a larger run from the pilot's measured numbers.

Usage: python -I projection.py <pilot estimate.json> <timing.json>
timing.json gives the cost model, all measured in this session (see README):
  {"threads": 12, "gen_thread_us_per_draw": ..., "s1_thread_ms_per_survivor": ..., "s2_thread_s_per_position": ...,
   "retry_thread_s_per_unresolved": ..., "parallel_efficiency": ...}
Model (ESTIMATED): wall time = thread time / (threads * parallel_efficiency).
Precision: phase-1 relative SE = sqrt(v1/n) with v1 the pilot's relative variance per draw; phase-2 relative SE
scales as 1/sqrt(s) from the pilot's value; the unknown gap (high - low) / L is a rate, taken from the pilot
(point value and a one-sided 95% Poisson upper bound on the unknown count).
"""
import sys, json, math

Z = 1.959964
OST_L, OST_SE = 4.823692e44, 0.001974e44
OST_WIDTH_REL = 2 * Z * OST_SE / OST_L


def poisson_upper(k, conf=0.95):
    # smallest mu with P(X <= k | mu) <= 1 - conf
    lo, hi = 0.0, 10.0 + 10 * k
    for _ in range(200):
        mid = (lo + hi) / 2
        p, term = 0.0, math.exp(-mid)
        for i in range(k + 1):
            p += term
            term *= mid / (i + 1)
        if p > 1 - conf:
            lo = mid
        else:
            hi = mid
    return hi


def main():
    est = json.load(open(sys.argv[1]))
    tm = json.load(open(sys.argv[2]))
    n0 = est['draws']
    e = est['estimate_m_cpr_plus_B_omit']
    L = (e['low']['L'] + e['high']['L']) / 2
    v1 = e['high']['rel_var_per_draw']
    s0 = est['stage2_selected']
    se2_rel0 = e['high']['SE_phase2'] / L
    gap_rel0 = (e['high']['L'] - e['low']['L']) / L
    unk0 = est['stage2_outcomes']['unknown']
    gap_rel_up = gap_rel0 * poisson_upper(unk0) / unk0 if unk0 else (poisson_upper(0) / s0)
    surv_rate = est['survivors'] / n0
    cand_rate = est['candidates'] / n0
    eff = tm.get('parallel_efficiency', 1.0)
    thr = tm['threads']
    print(f'pilot: n={n0:.3g}, L~{L:.6e}, v1={v1:.3f}, s={s0}, phase-2 rel SE {se2_rel0:.3e}, '
          f'unknown gap {gap_rel0:.3e} (95% upper {gap_rel_up:.3e}) from {unk0} unknowns')
    print(f'Osterlund 95% width (relative): {OST_WIDTH_REL:.4%}; 3x narrower = {OST_WIDTH_REL / 3:.4%}')
    print()
    hdr = (f'{"draws":>8} {"s2 sample":>9} | {"gen h":>6} {"s1 h":>7} {"s2 h":>7} {"retry h":>7} {"total h":>7} | '
           f'{"rel SE1":>8} {"rel SE2":>8} {"gap":>8} {"width":>8} {"vs Ost":>6} | {"width(gap 95%up)":>16}')
    print(hdr)
    for n in (1e8, 3e8, 9e8, 2e9):
        for s in (1e4, 5e4, 1e5):
            th_gen = n * tm['gen_thread_us_per_draw'] * 1e-6
            th_s1 = n * surv_rate * tm['s1_thread_ms_per_survivor'] * 1e-3
            th_s2 = s * tm['s2_thread_s_per_position']
            unresolved_rate = tm.get('unresolved_after_stage2_rate', 0.0)
            th_retry = s * unresolved_rate * tm.get('retry_thread_s_per_unresolved', 0.0)
            wall = [x / (thr * eff) / 3600 for x in (th_gen, th_s1, th_s2, th_retry)]
            se1 = math.sqrt(v1 / n)
            se2 = se2_rel0 * math.sqrt(s0 / s)
            se = math.sqrt(se1 ** 2 + se2 ** 2)
            width = gap_rel0 + 2 * Z * se
            width_up = gap_rel_up + 2 * Z * se
            print(f'{n:8.0e} {s:9.0e} | {wall[0]:6.1f} {wall[1]:7.1f} {wall[2]:7.1f} {wall[3]:7.1f} {sum(wall):7.1f} | '
                  f'{se1:8.2e} {se2:8.2e} {gap_rel0:8.2e} {width:8.3%} {OST_WIDTH_REL / width:6.2f} | {width_up:16.3%}')
    print(f'\ncandidates per draw {cand_rate:.5f}; survivors per draw {surv_rate:.5f}')
    # Scenarios: every unknown resolved. All legal: phase-2 term 0 (no illegal in S2), gap 0. All illegal: the
    # phase-2 SE is the pilot's 'low' phase-2 SE, scaled by sqrt(s0/s).
    se2_low_rel0 = e['low']['SE_phase2'] / L
    print('\nScenario "every unknown resolved" (95% width relative to L, and Osterlund width / ours):')
    print(f'{"draws":>8} {"s2 sample":>9} | {"all legal":>10} {"ratio":>6} | {"all illegal":>11} {"ratio":>6}')
    for n in (1e8, 3e8, 9e8, 2e9):
        for s in (1e4, 2.5e4, 5e4, 1e5):
            se1 = math.sqrt(v1 / n)
            w_leg = 2 * Z * se1
            w_ill = 2 * Z * math.sqrt(se1 ** 2 + (se2_low_rel0 * math.sqrt(s0 / s)) ** 2)
            print(f'{n:8.0e} {s:9.1e} | {w_leg:10.4%} {OST_WIDTH_REL / w_leg:6.2f} | {w_ill:11.4%} {OST_WIDTH_REL / w_ill:6.2f}')


if __name__ == '__main__':
    main()
