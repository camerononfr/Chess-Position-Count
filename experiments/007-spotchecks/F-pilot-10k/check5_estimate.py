"""Check 5: Horvitz-Thompson estimate L = N/n * sum_legal 1/m from this folder's own verdicts
(check4_rows.tsv: python-chess-verified proofs; texel 'unknown:' rows) and the tsv's m column.
Exact rational arithmetic; SE from sample variance with n-1; 95% CI with z = 1.959963984540054.
Usage: python -I check5_estimate.py <009 dir>/sample_10k_stage0.tsv check4_rows.tsv"""
import sys, collections
from fractions import Fraction as F
from decimal import Decimal, getcontext
getcontext().prec = 60
N = 8726713169886222032347729969256422370854716254
rows = [l.rstrip("\r\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
n = len(rows); assert n == 10000
v = {r[0]: (r[2], r[3]) for r in (l.rstrip("\r\n").split("\t") for l in list(open(sys.argv[2], encoding="utf-8"))[1:])}
legal = {i for i, (verd, rep) in v.items() if verd == "legal:" and rep.startswith("PASS")}
unk = {i for i, (verd, rep) in v.items() if verd == "unknown:"}
print(f"legal (replayed) = {len(legal)}, texel unknown = {len(unk)}")
mh = collections.Counter(int(r[3]) for r in rows if r[0] in legal); print("legal m histogram:", dict(sorted(mh.items())))
print("unknown rows (idx, m):", sorted((int(r[0]), int(r[3])) for r in rows if r[0] in unk))
def D(x): return Decimal(x.numerator) / Decimal(x.denominator)
for lab, S in (("legal only", legal), ("legal+unknown", legal | unk)):
    w = [F(1, int(r[3])) if r[0] in S else F(0) for r in rows]
    s = sum(w); mu = s / n
    var = sum((x - mu) ** 2 for x in w) / (n - 1)
    est = N * mu
    se = D(var / n).sqrt() * N
    z = Decimal("1.959963984540054")
    print(f"[{lab}] sum 1/m = {s} ; L = {D(est):.7e} ; SE = {se:.7e} ; 95% CI [{D(est) - z*se:.7e}, {D(est) + z*se:.7e}]")
    z2 = Decimal("1.96"); print(f"    (z=1.96: [{D(est) - z2*se:.6e}, {D(est) + z2*se:.6e}])")
