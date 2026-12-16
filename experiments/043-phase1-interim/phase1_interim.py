"""Interim result from phase 1 of the big run (9e8 draws), computed while stage 2 runs. Read-only.

Reads only D:\\tools\\runs\\big9e8\\s1\\c*.done.json (900 small files; the m_cpr histogram of each chunk's candidates)
and the pilot's saved estimate. Writes nothing; print to a file in this folder.

What phase 1 alone gives. Every legal position with m_cpr >= 1 survives the sound cheap rules and texel stage 1
(stage-1 caveats bounded by CLAIMS C11: <= 1.65e40 at 95%), so it is a candidate. Hence
    L  <=  U := (N/n) * sum_{candidates} 1/m  +  B_omit   (up to sampling error, plus the C11 caveat),
which is the estimator of estimate.py with no stage-2 illegal found (its 'high' version with an empty stage-2 list).
The final estimate subtracts (N/n)(1/pi) sum_{S2 illegal} 1/m, and its 'low' end also the unknowns; the pilot found
0 illegal + 24 unknown in 2,851 (the one later proved illegal: 1/2,851 = 0.035%), Osterlund 17 illegal in 100,000
of his candidates (0.017%; different space, quoted for scale only).

Usage: D:\\tools\\venv\\Scripts\\python.exe -B -I phase1_interim.py > phase1_interim_output.txt
"""
import glob, json, math, os, sys, importlib.util
from fractions import Fraction

OUTDIR = r'D:\tools\runs\big9e8'
PILOT_EST = r'D:\tools\runs\pilot1e7\results\estimate.json'
EST_PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '018-big-run', 'estimate.py')

N = 8726713169886222032347729969256422370854716254   # Tromp's cpr space (same constant as estimate.py)
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38                  # C7, as in estimate.py
C11_BOUND = 1.65e40                                  # C11: stage-1 caveats, legal positions wrongly rejected, 95%
OST, OST_SE = 4.823692e44, 0.001974e44               # Osterlund numlegal.md, as in estimate.py
OST_CI = (4.819822e44, 4.827561e44)
Z2, Z1 = 1.959964, 1.644854


def main():
    files = sorted(glob.glob(os.path.join(OUTDIR, 's1', 'c*.done.json')))
    print(f'phase-1 interim from {len(files)} files in {OUTDIR}\\s1 (read-only)')
    n = surv = cand = 0
    hist = {}
    chunks = []
    for f in files:
        with open(f, encoding='utf-8') as fh:
            d = json.load(fh)
        n += d['draws']; surv += d['survivors']; cand += d['candidates']
        a1c = Fraction(0)
        hc = 0
        for m, c in d['m_cpr_hist'].items():
            m = int(m)
            hist[m] = hist.get(m, 0) + c
            a1c += Fraction(c, m)
            hc += c
        assert hc == d['candidates'], f
        chunks.append((d['chunk'], d['draws'], a1c))
    chunks.sort()
    assert [c[0] for c in chunks] == list(range(len(chunks))), 'chunk numbers not 0..K-1'
    A1 = sum(Fraction(c, m) for m, c in hist.items())
    A2 = sum(Fraction(c, m * m) for m, c in hist.items())
    print(f'draws {n:,}; survivors {surv:,} ({surv / n:.7f}); candidates {cand:,} ({cand / n:.7f})')
    print(f'm_cpr histogram over candidates: {dict(sorted(hist.items()))}')
    print(f'sum 1/m = {float(A1):.3f}; mean 1/m over candidates = {float(A1) / cand:.6f} (pilot 0.97997)')

    # U = (N/n) A1 + B_omit, SE from the draw-level variance (same formulas as estimate.compute)
    Ez, Ez2 = A1 / n, A2 / n
    varz = float(Ez2 - Ez * Ez) * n / (n - 1)
    var1 = N * N * varz / n
    U0 = float(N * A1 / n)
    U = U0 + B_OMIT
    se = math.sqrt(var1 + SE_B_OMIT ** 2)
    print()
    print('U = (N/n) sum 1/m + B_omit: the estimate if every candidate were legal, i.e. an estimate of an upper limit on L')
    print(f'  U = {U:.6e}  (without B_omit {U0:.6e}); SE {se:.4e} ({100 * se / U:.4f}%); SE_phase1 {math.sqrt(var1):.4e}')
    print(f'  95% two-sided CI [{U - Z2 * se:.6e}, {U + Z2 * se:.6e}]  (+-{100 * Z2 * se / U:.4f}%)')
    print(f'  relative variance per draw (phase 1): {varz / float(Ez * Ez):.4f}  (pilot 16.92, C17 model 17.05)')
    up = U + Z1 * se + C11_BOUND
    print(f'  95% one-sided upper limit on L: U + 1.645 SE + C11 bound = {up:.6e}')

    # cross-check with the run's own estimator (imported read-only, no stage-2 rows)
    spec = importlib.util.spec_from_file_location('estimate_ro', EST_PY)
    est = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(est)
    e = est.compute(n, 0.001, hist, [], B_OMIT, SE_B_OMIT)['high']
    print(f'  cross-check, 018/estimate.py compute(..., no stage-2 rows) high: L {e["L"]:.6e}, SE {e["SE"]:.4e}'
          f' -> {"MATCH" if abs(e["L"] - U) <= 1e-9 * U and abs(e["SE"] - se) <= 1e-9 * se else "MISMATCH"}')

    # chunk-level checks (900 independent chunks)
    K = len(chunks)
    W = [float(N * a / dr) for _, dr, a in chunks]
    mw = sum(W) / K
    sdw = math.sqrt(sum((w - mw) ** 2 for w in W) / (K - 1))
    se_chunk = sdw / math.sqrt(K)
    r1 = sum((W[i] - mw) * (W[i + 1] - mw) for i in range(K - 1)) / sum((w - mw) ** 2 for w in W)
    print()
    print(f'chunk level: mean chunk estimate {mw:.6e} (+B_omit {mw + B_OMIT:.6e}); SE from the spread of {K} chunks'
          f' {se_chunk:.4e} = {se_chunk / math.sqrt(var1):.3f} x draw-level SE_phase1; lag-1 autocorrelation {r1:+.4f}'
          f' (|r1| < {3 / math.sqrt(K):.3f} expected)')

    def split(lo, hi, label):
        a = W[lo:hi]; b = W[hi:]
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        va = sum((x - ma) ** 2 for x in a) / (len(a) - 1); vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
        z = (ma - mb) / math.sqrt(va / len(a) + vb / len(b))
        print(f'  {label}: chunks {lo}-{hi - 1} mean {ma:.6e} vs {hi}-{K - 1} mean {mb:.6e}, z = {z:+.2f}')
    split(0, 68, 'before / after the 5 Dec stop')
    split(0, 332, 'before / after the 6 Dec shutdown')

    # comparisons
    with open(PILOT_EST, encoding='utf-8') as fh:
        p = json.load(fh)
    ph = p['estimate_m_cpr_plus_B_omit']['high']
    print()
    print('comparisons (independent samples; z = difference / sqrt(SE1^2 + SE2^2)):')
    zp = (U - ph['L']) / math.sqrt(se ** 2 + ph['SE'] ** 2 - SE_B_OMIT ** 2)
    print(f'  pilot 1e7, same quantity (its "unknowns legal" end, 0 stage-2 illegal): {ph["L"]:.6e} SE {ph["SE"]:.4e};'
          f' big run - pilot = {100 * (U / ph["L"] - 1):+.4f}%, z = {zp:+.2f}')
    ps, pc, pn = p['survivors'], p['candidates'], p['draws']
    for lab, a, b in (('survivor rate', surv, ps), ('candidate rate', cand, pc)):
        r, rp = a / n, b / pn
        z = (r - rp) / math.sqrt(r * (1 - r) / n + rp * (1 - rp) / pn)
        print(f'  {lab}: big run {r:.7f}, pilot {rp:.7f}, z = {z:+.2f}')
    zo = (U - OST) / math.sqrt(se ** 2 + OST_SE ** 2)
    print(f'  Osterlund {OST:.6e} (SE {OST_SE:.3e}, CI [{OST_CI[0]:.6e}, {OST_CI[1]:.6e}]): U is'
          f' {100 * (U / OST - 1):+.4f}% above it, z = {zo:+.2f}; Osterlund estimates L itself, U an upper limit, so'
          f' U >= L is expected and U - Osterlund estimates the illegal share among candidates')
    print(f'  implied illegal share among our candidates if Osterlund were exact: {100 * (1 - OST / U):.4f}%'
          f' (SE {100 * math.sqrt(se ** 2 + OST_SE ** 2) / U:.4f}%)')
    print()
    print('what the final estimate would be for a given illegal share q among candidates (ESTIMATED projection;'
          ' the unknowns band comes on top):')
    for q in (0.0, 0.00017, 0.00035, 0.001):
        print(f'  q = {100 * q:.3f}%: L ~ {U0 * (1 - q) + B_OMIT:.6e}')


if __name__ == '__main__':
    main()
