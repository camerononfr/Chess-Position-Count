"""Session 4: estimator for the pipeline (two-phase sampling with a Bernoulli stage-2 sample).

Usage (standalone, after `pipeline.py run` has finished):  python -I estimate.py <config.json>

Notation. n uniform draws from Tromp's cpr space (size N). C = stage-1 candidates (survived the sound cheap rules and
texel stage 1). m(i) = multiplicity of candidate i: the number of cpr urpositions mapping to its position (m_cpr;
m_full = what cpr reports, used only for the Tromp-convention variant). Each candidate is in the stage-2 sample S2
independently with probability pi. y(i) = 1 if position i is legal.
  T = sum_{i in C} y_i/m_i is estimated without bias by  T^ = sum_C 1/m - (1/pi) sum_{S2, illegal} 1/m
  L^ = (N/n) T^ + B_omit, where B_omit = legal positions with m_cpr = 0 (never drawn), from C7 (session 2b).
Variance: phase 1 (draws) N^2 Var(z)/n, with z = y/m on a candidate draw and 0 otherwise, Var(z) estimated from
the candidates' 1/m and 1/m^2 sums minus the illegal part; phase 2 (N/n)^2 (1-pi)/pi^2 sum_{S2 illegal} 1/m^2;
plus SE(B_omit)^2.
Unknowns (stage-2 positions neither proven legal by a replayed proof game nor reported illegal by texel) are
bounded, never dropped: 'low' treats them as illegal, 'high' as legal; the reported interval is
[low - 1.96 SE_low, high + 1.96 SE_high].
Stage-1 `illegal:` verdicts are texel's and are trusted (CLAIMS C11/C12 bound the known caveats). Session 6: a
stage-2 `illegal:` is NEVER trusted (stage 2 runs without TEXEL_PATCH_NFI, so its illegal verdicts can be C10 false
rejections; CLAIMS C23/C25). pipeline.py already rewrites them to `unknown:`; this file also counts any `illegal`
status it is given as unknown, so the rule holds even for a results file from elsewhere. A stage-2 position can only
count as illegal through an explicit, separately proved list, which this file does not read (none exists yet).
"""
import sys, os, json, glob, math
from fractions import Fraction

N = 8726713169886222032347729969256422370854716254
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38      # C7: legal positions outside cpr's space (m_cpr = 0)
B_TOTAL, SE_B_TOTAL = 8.18e39, 9.2e38    # C7: total bias of the m_full (Tromp) convention
Z = 1.959964
OSTERLUND = (4.823692e44, 0.001974e44)


def read_lines(path):
    with open(path, encoding='utf-8') as f:
        return [l.rstrip('\r\n') for l in f if l.strip()]


def fen4(line):
    return ' '.join(line.split()[:4])


def status_of(line):
    p = line.split()
    return p[6].rstrip(':') if len(p) > 6 else 'missing'


def compute(n, pi, hist, s2rows, b, seb):
    """hist: {m: count} over candidates; s2rows: list of (m, outcome). Returns dict for low/high versions."""
    A1 = sum(Fraction(c, m) for m, c in hist.items())
    A2 = sum(Fraction(c, m * m) for m, c in hist.items())
    I1 = sum(Fraction(1, m) for m, o in s2rows if o == 'illegal')
    I2 = sum(Fraction(1, m * m) for m, o in s2rows if o == 'illegal')
    U1 = sum(Fraction(1, m) for m, o in s2rows if o == 'unknown')
    U2 = sum(Fraction(1, m * m) for m, o in s2rows if o == 'unknown')
    out = {}
    for ver, (r1, r2) in (('low', (I1 + U1, I2 + U2)), ('high', (I1, I2))):
        T = float(A1) - float(r1) / pi
        Q = float(A2) - float(r2) / pi
        Ez, Ez2 = T / n, Q / n
        varz = (Ez2 - Ez * Ez) * n / (n - 1)
        var1 = N * N * varz / n
        var2 = (N / n) ** 2 * (1 - pi) / pi ** 2 * float(r2)
        L0 = N * T / n
        se = math.sqrt(var1 + var2 + seb * seb)
        out[ver] = {'T': T, 'L_without_correction': L0, 'L': L0 + b, 'SE': se, 'SE_phase1': math.sqrt(var1),
                    'SE_phase2': math.sqrt(var2), 'SE_correction': seb, 'CI95': [L0 + b - Z * se, L0 + b + Z * se],
                    'rel_var_per_draw': varz / (Ez * Ez) if Ez > 0 else None}
    out['interval95'] = [out['low']['CI95'][0], out['high']['CI95'][1]]
    return out


def main(cfg, outdir, results=None, replay=None):
    s1_dir, s2_dir, res_dir = (os.path.join(outdir, d) for d in ('s1', 's2', 'results'))
    if results is None:
        results = {fen4(l): l for l in read_lines(os.path.join(res_dir, 's2_results.txt'))}
    if replay is None:
        replay = {}
        for l in read_lines(os.path.join(res_dir, 'replay.tsv')):
            g, ok, _ = l.split('\t')
            replay[g] = ok == 'OK'
    dones = []
    for p in sorted(glob.glob(os.path.join(s1_dir, 'c*.done.json'))):
        with open(p, encoding='utf-8') as f:
            dones.append(json.load(f))
    if len(dones) != cfg['n_chunks']:
        raise SystemExit(f'only {len(dones)} of {cfg["n_chunks"]} chunks done')
    n = sum(d['draws'] for d in dones)
    hist_cpr, hist_full = {}, {}
    rules = {}
    for d in dones:
        for m, c in d['m_cpr_hist'].items():
            hist_cpr[int(m)] = hist_cpr.get(int(m), 0) + c
        for m, c in d['m_full_hist'].items():
            hist_full[int(m)] = hist_full.get(int(m), 0) + c
        for k, v in d['gen'].items():
            if k.startswith('rule_') or k == 'rank_rejections':
                rules[k] = rules.get(k, 0) + v
    sel = [l.split('\t', 4) for l in read_lines(os.path.join(s2_dir, 'selected.tsv'))]
    s2_cpr, s2_full, outcomes = [], [], {'legal': 0, 'illegal': 0, 'unknown': 0}
    bad_replays = []
    unknown_list = []
    for c, idx, m_full, m_cpr, line in sel:
        r = results.get(fen4(line))
        st = status_of(r) if r else 'missing'
        if st == 'legal':
            if replay.get(fen4(line)):
                o = 'legal'
            else:
                o = 'unknown'
                bad_replays.append(fen4(line))
        else:
            o = 'unknown'      # includes a stage-2 'illegal' (never trusted, session 6) and missing results
        if o == 'unknown':
            unknown_list.append({'chunk': int(c), 'draw': int(idx), 'fen': fen4(line), 'm_cpr': int(m_cpr),
                                 'texel_status': st, 'texel_info': ' '.join(r.split()[6:16]) if r else ''})
        outcomes[o] += 1
        s2_cpr.append((int(m_cpr), o))
        s2_full.append((int(m_full), o))
    pi = cfg['s2_pi']
    if pi <= 0:
        print('s2_pi = 0: no stage-2 sample, so no estimate (test configuration)')
        return None
    est = compute(n, pi, hist_cpr, s2_cpr, B_OMIT, SE_B_OMIT)
    est_tromp = compute(n, pi, hist_full, s2_full, B_TOTAL, SE_B_TOTAL)
    cand = sum(hist_cpr.values())
    surv = sum(d['survivors'] for d in dones)
    gen_secs = sum(d['gen']['seconds'] for d in dones)
    s1_secs = sum(d['s1_thread_seconds'] for d in dones)
    s2_secs = 0.0
    for p in glob.glob(os.path.join(s2_dir, 'batches', 'b*', 'meta.json')):
        s2_secs += json.load(open(p))['seconds']
    retry_secs = 0.0
    for p in glob.glob(os.path.join(s2_dir, 'retry_seed*', '*', 'meta.json')):
        retry_secs += json.load(open(p))['seconds']
    fb_secs = 0.0          # session 6: phase 4b (one-ply predecessor fallback)
    for p in glob.glob(os.path.join(s2_dir, 'fallback', '*', 'meta.json')):
        fb_secs += json.load(open(p)).get('seconds', 0.0)
    summary = {'draws': n, 'rank_rejections': rules.get('rank_rejections'),
               'rule_first_match': {k[5:]: v for k, v in rules.items() if k.startswith('rule_')},
               'survivors': surv, 'stage1_illegal': surv - cand, 'candidates': cand, 'pi': pi,
               'stage2_selected': len(sel), 'stage2_outcomes': outcomes, 'replay_failures': bad_replays,
               'unknowns': unknown_list,
               'estimate_m_cpr_plus_B_omit': est, 'estimate_tromp_convention_m_full_plus_B': est_tromp,
               'timing': {'gen_thread_seconds': gen_secs, 'stage1_thread_seconds': s1_secs,
                          'stage2_thread_seconds': s2_secs, 'retry_thread_seconds': retry_secs,
                          'fallback_thread_seconds': fb_secs},
               'osterlund': {'L': OSTERLUND[0], 'SE': OSTERLUND[1]}}
    os.makedirs(res_dir, exist_ok=True)
    with open(os.path.join(res_dir, 'estimate.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=1)
    e = est
    lines = [f'draws n = {n}; survivors {surv} ({surv / n:.5f}); stage-1 illegal {surv - cand}; candidates {cand} '
             f'({cand / n:.5f})',
             f'stage 2: pi = {pi}; selected {len(sel)}; legal {outcomes["legal"]}, illegal {outcomes["illegal"]}, '
             f'unknown {outcomes["unknown"]} (replay failures {len(bad_replays)})',
             f'estimate (m_cpr, + B_omit {B_OMIT:.3g}):',
             f'  unknowns illegal: L = {e["low"]["L"]:.6e}  SE {e["low"]["SE"]:.4e} (phase1 {e["low"]["SE_phase1"]:.3e},'
             f' phase2 {e["low"]["SE_phase2"]:.3e})  CI95 [{e["low"]["CI95"][0]:.6e}, {e["low"]["CI95"][1]:.6e}]',
             f'  unknowns legal:   L = {e["high"]["L"]:.6e}  SE {e["high"]["SE"]:.4e}  CI95 '
             f'[{e["high"]["CI95"][0]:.6e}, {e["high"]["CI95"][1]:.6e}]',
             f'  95% interval covering both: [{e["interval95"][0]:.6e}, {e["interval95"][1]:.6e}]',
             f'  relative variance per draw (phase 1): {e["high"]["rel_var_per_draw"]:.4f}',
             f'Tromp convention (m_full, + B {B_TOTAL:.3g}): low {est_tromp["low"]["L"]:.6e}, high '
             f'{est_tromp["high"]["L"]:.6e}, interval [{est_tromp["interval95"][0]:.6e}, {est_tromp["interval95"][1]:.6e}]',
             f'Osterlund: {OSTERLUND[0]:.6e} +- {Z * OSTERLUND[1]:.4e} (95%)',
             f'thread-seconds: gen {gen_secs:.0f}, stage 1 {s1_secs:.0f}, stage 2 {s2_secs:.0f}, retries {retry_secs:.0f}, '
             f'fallback {fb_secs:.0f}']
    text = '\n'.join(lines) + '\n'
    with open(os.path.join(res_dir, 'estimate.txt'), 'w', encoding='utf-8') as f:
        f.write(text)
    print(text)
    return summary


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8') as f:
        cfg = json.load(f)
    main(cfg, cfg['outdir'])
