"""Experiment 009 finalize: merge stage-0 static verdicts with texelutil -f -o verdicts,
replay every texel proof game in python-chess, and compute Tromp's Horvitz-Thompson estimate
L_hat = N/n * sum_{legal} 1/m with its SE and 95% CI. Unknowns (if any) give a partial-identification
interval: lower = unknowns counted illegal, upper = unknowns counted legal.
Usage: python -I finalize.py <exp_dir> <final texel out file>"""
import sys, os, math, collections, chess
exp, tex = sys.argv[1], sys.argv[2]
N = 8726713169886222032347729969256422370854716254
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(exp, 'sample_10k_stage0.tsv'))][1:]
n = len(rows)
tv = {}
for line in open(tex):
    t = line.split()
    if len(t) >= 7:
        tv[" ".join(t[:4])] = (t[6], t[7:])
def norm4(fen4):
    return " ".join(chess.Board(fen4 + " 0 1").fen(en_passant="legal").split()[:4])
status = []; reasons = collections.Counter(); proofs_ok = proofs_bad = 0; bad = []
for idx, rank, fen4, mult, st, reason in rows:
    m = int(mult)
    if st == 'illegal':
        status.append(('illegal', m)); reasons['static: ' + reason] += 1; continue
    v, rest = tv[fen4]
    if v == 'legal:':
        assert rest[0] == 'proof:'
        b = chess.Board()
        try:
            for san in rest[1:]:
                b.push(b.parse_san(san))
            ok = " ".join(b.fen(en_passant="legal").split()[:4]) == norm4(fen4)
        except Exception as e:
            ok = False
        if ok: proofs_ok += 1
        else: proofs_bad += 1; bad.append(fen4)
        status.append(('legal' if ok else 'unknown', m)); reasons['texel: legal (proof verified)' if ok else 'texel: legal (PROOF FAILED)'] += 1
    elif v == 'illegal:':
        status.append(('illegal', m)); reasons['texel: illegal: ' + " ".join(rest)[:60]] += 1
    else:
        status.append(('unknown', m)); reasons['texel: ' + v] += 1
def ht(include_unknown):
    w = [1.0 / m if (s == 'legal' or (include_unknown and s == 'unknown')) else 0.0 for s, m in status]
    mu = sum(w) / n
    var = sum((x - mu) ** 2 for x in w) / (n - 1)
    se = math.sqrt(var / n)
    z = 1.959963984540054
    return mu * N, se * N, (mu - z * se) * N, (mu + z * se) * N, sum(1 for x in w if x > 0)
c = collections.Counter(s for s, _ in status)
print(f"n={n} legal={c['legal']} illegal={c['illegal']} unknown={c['unknown']} | proofs replayed OK in python-chess: {proofs_ok}, failed: {proofs_bad}")
for k, v in reasons.most_common(): print(f"  {v:6d}  {k}")
mh = collections.Counter(m for s, m in status if s == 'legal'); print("legal multiplicity histogram:", dict(sorted(mh.items())))
for lab, inc in (("legal only", False), ("legal+unknown", True)):
    est, se, lo, hi, k = ht(inc)
    print(f"[{lab}] L_hat = {est:.6e}  SE = {se:.6e}  95% CI [{lo:.6e}, {hi:.6e}]  (positions counted: {k})")
if bad: print("FAILED PROOFS:", *bad, sep="\n  ")
