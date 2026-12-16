"""Upper bound on how far texel stage-1 false rejections (from the two identified bugs)
can bias Osterlund's estimate. Bias = |R|, R = legal positions rejected by stage 1.
Zero members of R were observed in: n1 = 2,000,000 uniform draws from Tromp's cpr space
(every legal draw either passed stage 1 or, if hidden among texel's illegal verdicts, was
not released by the patched filter) and n2 = 10,000 uniform draws from the omitted slice
DeltaU. A position P in R occupies m(P) >= 1 urpositions, so |R n image(cpr)| <= N * p,
where p = probability that a cpr draw lands in R. Exact one-sided binomial bound with zero
events: p <= 1 - alpha**(1/n). Joint 95% via alpha = 0.025 for each of the two parts."""
from decimal import Decimal, getcontext
getcontext().prec = 30
N_cpr = Decimal(8726713169886222032347729969256422370854716254)
dN = Decimal(1165366991986111843153458607660488537904296)
L_ost, half_ost = Decimal("4.823692e44"), Decimal("3.869557e41")
def ub(n, alpha):
    return 1 - Decimal(alpha) ** (Decimal(1) / Decimal(n))
for alpha, label in ((0.05, "each part one-sided 95%"), (0.025, "each part 97.5% => joint 95%")):
    b1 = N_cpr * ub(2_000_000, alpha)
    b2 = dN * ub(10_000, alpha)
    tot = b1 + b2
    print(f"[{label}] cpr part <= {b1:.4e}; DeltaU part <= {b2:.4e}; total <= {tot:.4e}")
    print(f"    = {tot / L_ost * 100:.5f}% of 4.823692e44; = {tot / half_ost * 100:.2f}% of Osterlund's 95% CI half-width")
