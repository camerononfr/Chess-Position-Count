"""Check 4: merge sample_1000.tsv with a texelutil verdict file for its 'unknown' rows, tally, and
compute the Horvitz-Thompson estimate with exact rational arithmetic.

Usage: python -I check4_tally_ht.py <sample_1000.tsv> <unknown_79.fen> <texel_out> [<sample_1000_resolved.tsv>]

y_i = 1/m_i if row i is legal else 0 (m_i = 'mult' column of the sample file).
L   = N/n * sum_i y_i
s^2 = sum_i (y_i - ybar)^2 / (n-1)      (sample variance)
SE  = N * sqrt(s^2 / n);  95% CI = L +- z*SE, z = 1.959963984540054 (also shown for z = 1.96)."""
import sys
from collections import Counter
from decimal import Decimal, getcontext
from fractions import Fraction

getcontext().prec = 60
N = 8726713169886222032347729969256422370854716254
Z = Decimal("1.959963984540054")

sample_path, unk_path, texel_path = sys.argv[1:4]
resolved_path = sys.argv[4] if len(sys.argv) > 4 else None


def load_tsv(p):
    with open(p, encoding="utf-8", newline="") as f:
        hdr = f.readline().rstrip("\r\n").split("\t")
        return [dict(zip(hdr, l.rstrip("\r\n").split("\t"))) for l in f if l.strip()]


rows = load_tsv(sample_path)
assert len(rows) == 1000
unk = [l.strip() for l in open(unk_path, encoding="utf-8") if l.strip()]
tex = [l.strip() for l in open(texel_path, encoding="utf-8") if l.strip()]
assert len(unk) == len(tex), (len(unk), len(tex))
verdict = {}
for u, t in zip(unk, tex):
    p = t.split()
    assert p[:4] == u.split()[:4], f"order/FEN mismatch: {u} vs {t[:100]}"
    v = p[6]
    if v == "legal:":
        verdict[u] = ("legal", "proof")
    elif v == "illegal:":
        verdict[u] = ("illegal", " ".join(p[7:]))
    else:
        verdict[u] = ("unknown", " ".join(p[6:])[:80])

status = []
for r in rows:
    s = r["status"]
    if s == "unknown":
        s = verdict[r["fen"]][0]
    status.append(s)
cnt = Counter(status)
print("merged tally:", dict(cnt))
legal_m = [int(r["mult"]) for r, s in zip(rows, status) if s == "legal"]
# cross-check mult column vs FEN field 6
bad_m = [r["idx"] for r in rows if r["fen"].split()[5] != r["mult"]]
print("rows where mult != FEN field 6:", bad_m)
print("legal multiplicity histogram:", dict(Counter(legal_m)))

n = len(rows)
y = [Fraction(1, int(r["mult"])) if s == "legal" else Fraction(0) for r, s in zip(rows, status)]
S = sum(y)
ybar = S / n
s2 = sum((yi - ybar) ** 2 for yi in y) / (n - 1)
L = Fraction(N, n) * S
var_L = Fraction(N) ** 2 * s2 / n


def dec(fr):
    return Decimal(fr.numerator) / Decimal(fr.denominator)


L_d = dec(L)
SE = dec(var_L).sqrt()
print(f"sum 1/m = {S} = {float(S)}")
print(f"L  (exact rational) = {L}")
print(f"L  = {L_d:.6e}")
print(f"SE = {SE:.6e}")
print(f"95% CI (z={Z}) = [{L_d - Z * SE:.6e}, {L_d + Z * SE:.6e}]  half-width {Z * SE:.6e}")
print(f"95% CI (z=1.96)            = [{L_d - Decimal('1.96') * SE:.6e}, {L_d + Decimal('1.96') * SE:.6e}]")

if resolved_path:
    res = load_tsv(resolved_path)
    diffs = [(r["idx"], r["status"], s) for r, s in zip(res, status) if r["status"] != s]
    same_other = all(a[k] == b[k] for a, b in zip(rows, res) for k in ("idx", "rank", "fen", "mult"))
    print("resolved.tsv idx/rank/fen/mult identical to sample.tsv:", same_other)
    print("status differences vs resolved.tsv:", diffs)
    chg = [r["idx"] for a, r in zip(rows, res) if a["status"] != "unknown" and (a["status"], a["reason"]) != (r["status"], r["reason"])]
    print("non-unknown rows whose status/reason changed in resolved.tsv:", chg)
