"""V-M (session 6 review): recompute a pipeline run's estimate from its raw files with exact Fraction arithmetic.

Own code (does not import pipeline.py or estimate.py). Inputs: <outdir>/config.json, gen/*.surv.tsv, s1/*.s1.txt,
s1/*.done.json, s2/selected.tsv, results/s2_results.txt; and an independent replay of every legal: line (vm_replay.py's
check_line). Steps:
  1. per chunk: recount survivors, stage-1 statuses, candidates and the m_cpr / m_full histograms from surv.tsv +
     s1.txt (row-by-row FEN match) and compare with done.json;
  2. redo the stage-2 selection from the rule (SHA-256 of "s2_seed:seed:chunk:draw" < pi * 2^64, as documented in
     pipeline.py's docstring) and compare with selected.tsv;
  3. outcome of each selected row: 'legal' only if s2_results.txt has a legal: line for its 4-field FEN whose proof
     replays (own replay) to that FEN; everything else 'unknown' (session-6 rule: no stage-2 'illegal');
  4. the estimator of estimate.py's docstring, evaluated exactly in Fractions (pi as the exact decimal from the config;
     square roots only at the end):  T = A1 - R1/pi, Q = A2 - R2/pi, varz = (Q/n - (T/n)^2) n/(n-1),
     var1 = N^2 varz/n, var2 = (N/n)^2 (1-pi)/pi^2 R2, L = N T/n + B, SE = sqrt(var1 + var2 + SE_B^2),
     low: R = illegal + unknown (unknown counted illegal), high: R = illegal only; interval [low - Z SE_low, high + Z SE_high];
  5. compare with results/estimate.json (relative differences).
Usage: python -I vm_estimate.py <outdir>
"""
import sys, os, json, glob, hashlib, math
from fractions import Fraction
from decimal import Decimal, getcontext
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vm_replay import check_line, fen4, status  # noqa: E402

getcontext().prec = 60
N = 8726713169886222032347729969256422370854716254
B_OMIT, SE_B_OMIT = Fraction('6.64e39'), Fraction('8.8e38')
B_TOTAL, SE_B_TOTAL = Fraction('8.18e39'), Fraction('9.2e38')
Z = Fraction('1.959964')


def lines(p):
    with open(p, encoding='utf-8') as f:
        return [l.rstrip('\r\n') for l in f if l.strip()]


def sqrt(fr):
    """Square root of a non-negative Fraction to ~60 significant digits (Decimal)."""
    if fr < 0:
        raise ValueError('negative variance')
    return Fraction((Decimal(fr.numerator) / Decimal(fr.denominator)).sqrt()) if fr > 0 else Fraction(0)


def estimate(n, pi, hist, rows, B, SEB):
    A1 = sum(Fraction(c, m) for m, c in hist.items())
    A2 = sum(Fraction(c, m * m) for m, c in hist.items())
    out = {}
    for ver, outs in (('low', ('illegal', 'unknown')), ('high', ('illegal',))):
        R1 = sum(Fraction(1, m) for m, o in rows if o in outs)
        R2 = sum(Fraction(1, m * m) for m, o in rows if o in outs)
        T = A1 - R1 / pi
        Q = A2 - R2 / pi
        varz = (Q / n - (T / n) ** 2) * n / (n - 1)
        var1 = Fraction(N) ** 2 * varz / n
        var2 = (Fraction(N, n)) ** 2 * (1 - pi) / pi ** 2 * R2
        L = Fraction(N) * T / n + B
        se = sqrt(var1 + var2 + SEB ** 2)
        out[ver] = {'L': L, 'SE': se, 'SE_phase1': sqrt(var1), 'SE_phase2': sqrt(var2),
                    'CI95': [L - Z * se, L + Z * se]}
    out['interval95'] = [out['low']['CI95'][0], out['high']['CI95'][1]]
    return out


def main(outdir):
    cfg = json.load(open(os.path.join(outdir, 'config.json'), encoding='utf-8'))
    pi = Fraction(str(cfg['s2_pi']))
    problems = []
    n = 0
    hist_cpr, hist_full = {}, {}
    cand_rows = []          # (chunk, draw, m_full, m_cpr, fen4)
    for c in range(cfg['n_chunks']):
        name = f'c{c:06d}'
        tsv = [l.split('\t') for l in lines(os.path.join(outdir, 'gen', name + '.surv.tsv'))]
        s1 = lines(os.path.join(outdir, 's1', name + '.s1.txt'))
        done = json.load(open(os.path.join(outdir, 's1', name + '.done.json'), encoding='utf-8'))
        stats = dict(l.split() for l in lines(os.path.join(outdir, 'gen', name + '.stats')))
        if len(tsv) != len(s1) or len(tsv) != int(stats['rule_survivor']) or int(stats['draws']) != done['draws']:
            problems.append(f'{name}: counts disagree')
        st, hc, hf = {}, {}, {}
        for row, l in zip(tsv, s1):
            if row[2] != fen4(l):
                problems.append(f'{name}: FEN mismatch at draw {row[0]}')
            s = status(l)
            st[s] = st.get(s, 0) + 1
            if s in ('unknown', 'legal'):
                hc[row[4]] = hc.get(row[4], 0) + 1
                hf[row[3]] = hf.get(row[3], 0) + 1
                cand_rows.append((c, int(row[0]), int(row[3]), int(row[4]), row[2]))
            elif s != 'illegal':
                problems.append(f'{name}: stage-1 status {s}')
        if st != done['s1_status'] or hc != done['m_cpr_hist'] or hf != done['m_full_hist']:
            problems.append(f'{name}: recount differs from done.json')
        n += int(stats['draws'])
        for m, k in hc.items():
            hist_cpr[int(m)] = hist_cpr.get(int(m), 0) + k
        for m, k in hf.items():
            hist_full[int(m)] = hist_full.get(int(m), 0) + k
    print(f'draws {n}; candidates {len(cand_rows)} (recounted from raw files); hist m_cpr {dict(sorted(hist_cpr.items()))}')
    # 2. selection
    thr = pi * 2 ** 64
    mine_sel = [(c, d) for c, d, _, _, _ in cand_rows
                if int.from_bytes(hashlib.sha256(f"{cfg['s2_seed']}:{cfg['seed']}:{c}:{d}".encode()).digest()[:8], 'big') < thr]
    sel = [l.split('\t', 4) for l in lines(os.path.join(outdir, 's2', 'selected.tsv'))]
    theirs = [(int(c), int(d)) for c, d, _, _, _ in sel]
    print(f'selection: recomputed {len(mine_sel)}, selected.tsv {len(theirs)}, identical: {mine_sel == theirs}')
    if mine_sel != theirs:
        problems.append('selection differs')
    bych = {(c, d): (mf, mc, f) for c, d, mf, mc, f in cand_rows}
    for c, d, mf, mc, line in sel:
        if bych.get((int(c), int(d))) != (int(mf), int(mc), fen4(line)):
            problems.append(f'selected row {c} {d} does not match the raw candidate')
    # 3. outcomes
    res = {}
    for l in lines(os.path.join(outdir, 'results', 's2_results.txt')):
        if fen4(l) in res:
            problems.append(f'duplicate result line {fen4(l)}')
        res[fen4(l)] = l
    rows_cpr, rows_full, oc = [], [], {'legal': 0, 'illegal': 0, 'unknown': 0}
    for c, d, mf, mc, line in sel:
        r = res.get(fen4(line))
        o = 'unknown'
        if r is not None and status(r) == 'legal':
            ok, info = check_line(r)
            if ok:
                o = 'legal'
            else:
                print('  replay failure:', fen4(line), info)
        if r is not None and status(r) == 'illegal':
            problems.append(f'stage-2 illegal line present: {fen4(line)}')
        oc[o] += 1
        rows_cpr.append((int(mc), o))
        rows_full.append((int(mf), o))
    print(f'stage-2 outcomes (own replay): {oc}')
    for r in res.values():
        if status(r) != 'legal':
            print('  unresolved:', r[:200])
    # 4./5. estimate
    est = estimate(n, pi, hist_cpr, rows_cpr, B_OMIT, SE_B_OMIT)
    estT = estimate(n, pi, hist_full, rows_full, B_TOTAL, SE_B_TOTAL)
    theirs = json.load(open(os.path.join(outdir, 'results', 'estimate.json'), encoding='utf-8'))
    if theirs['stage2_outcomes'] != oc:
        problems.append(f'outcomes differ: {theirs["stage2_outcomes"]}')
    worst = 0.0
    for tag, mine, th in (('m_cpr', est, theirs['estimate_m_cpr_plus_B_omit']),
                          ('tromp', estT, theirs['estimate_tromp_convention_m_full_plus_B'])):
        for ver in ('low', 'high'):
            for k in ('L', 'SE', 'SE_phase1', 'SE_phase2'):
                a, b = float(mine[ver][k]), th[ver][k]
                rel = abs(a - b) / abs(b) if b else abs(a)
                worst = max(worst, rel)
                print(f'  {tag:5s} {ver:4s} {k:9s} exact {a:.10e}  estimate.json {b:.10e}  rel.diff {rel:.1e}')
            for i in (0, 1):
                a, b = float(mine[ver]['CI95'][i]), th[ver]['CI95'][i]
                worst = max(worst, abs(a - b) / abs(b))
        for i in (0, 1):
            a, b = float(mine['interval95'][i]), th['interval95'][i]
            worst = max(worst, abs(a - b) / abs(b))
            print(f'  {tag:5s} interval95[{i}] exact {a:.10e}  estimate.json {b:.10e}')
    print(f'largest relative difference vs estimate.json: {worst:.2e}')
    if worst > 1e-9:
        problems.append(f'estimate differs by {worst:.2e}')
    e = est
    print(f'EXACT (m_cpr + B_omit): low L {float(e["low"]["L"]):.6e} SE {float(e["low"]["SE"]):.4e}; '
          f'high L {float(e["high"]["L"]):.6e} SE {float(e["high"]["SE"]):.4e}; '
          f'interval [{float(e["interval95"][0]):.6e}, {float(e["interval95"][1]):.6e}]')
    print('RESULT:', 'PASS' if not problems else 'FAIL ' + '; '.join(problems[:20]))


if __name__ == '__main__':
    main(sys.argv[1])
