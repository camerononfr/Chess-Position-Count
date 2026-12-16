"""E6: independent recomputation of 008 F4 numbers (own code; Decimal at 60 digits, no mpmath in venv).
Zero events in n uniform draws: exact one-sided (Clopper-Pearson) upper limit solves (1-p)^n = alpha,
i.e. p_U = 1 - exp(ln(alpha)/n)."""
from decimal import Decimal as D, getcontext
getcontext().prec = 60
N_cpr = 8726713169886222032347729969256422370854716254          # Tromp cpr size (AGENTS.md benchmark)
N_corr = 8727878536878208144190883427864082859392620550         # 004's corrected CountChess.hs bound
dN = N_corr - N_cpr
print("dN = N_corr - N_cpr =", dN, "| equals bias_bound.py constant:", dN == 1165366991986111843153458607660488537904296)
L = D("4.823692e44"); lo, hi = D("4.819822e44"), D("4.827561e44")
half_ci = (hi - lo) / 2
print("Osterlund half-width from CI endpoints:", f"{half_ci:.6e}", "(numlegal.md: +-0.003870e44; bias_bound.py uses 3.869557e41)")
def pU(n, a):
    return 1 - (a.ln() / n).exp()
for a, label in ((D("0.05"), "per-part 95%"), (D("0.025"), "per-part 97.5% (Bonferroni: joint >= 95%)")):
    p1, p2 = pU(2_000_000, a), pU(10_000, a)
    assert abs((1 - p1) ** 2_000_000 - a) < D("1e-40") and abs((1 - p2) ** 10_000 - a) < D("1e-40")
    b1, b2 = D(N_cpr) * p1, D(dN) * p2
    tot = b1 + b2
    print(f"[{label}] p1<={p1:.6e} -> {b1:.5e}; p2<={p2:.6e} -> {b2:.5e}; total {tot:.5e} "
          f"= {100*tot/L:.5f}% of L = {100*tot/half_ci:.3f}% of CI half-width")
print("rule-of-three cross-check (3/n):", f"{D(N_cpr)*3/2_000_000:.4e}", f"{D(dN)*3/10_000:.4e}")
