"""Experiment 030, Part 1: Exact two-phase optimal allocation of Stage-2 sampling rate pi.

Loads all empirical inputs directly from saved pilot (D:/tools/runs/pilot1e7) and dry run
(D:/tools/runs/s6_dryrun) and verifies Osterlund's exact published SD from external/texel/doc/numlegal.md.

Derives and evaluates:
  1. Exact Lagrange/Cauchy-Schwarz optimal pi*_settled(q) for post-manual-settlement MSE/CI.
  2. Exact optimal pi*_auto(q) for automatic-only interval width (unknowns bounded both ways).
  3. Exact sensitivity / inefficiency curve E(r) = 1 + alpha*(1 - alpha*)(r - 1)^2 / r and minimax pi over q in [0.00017, 0.0015].
  4. Direct comparisons of pi = 0.0005, 0.001, pi*_settled, pi*_auto for:
       - fixed CPU budgets: 1 day, 4 days, 10 days (12 threads),
       - fixed target CI half-widths: 1x, 2x, 3x, 5x narrower than Osterlund,
       - fixed n = 9e8 draws (current big-run scale),
     across 3 measured cost regimes (Dry-run idle, Central/pilot-clean, Pilot-overall)
     and q in {0.00017, 1/3127, 1/2851, 0.0008, 0.0015, pooled 95% Poisson upper}.

CPU rule: single-threaded, BelowNormal priority.
"""
import collections
import ctypes
import glob
import json
import math
import os

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
        )
    except Exception:
        pass

Z95 = 1.959963984540054
N_CPR = 8726713169886222032347729969256422370854716254
B_OMIT = 6.64e39
SE_B_OMIT = 8.8e38
THREADS = 12

PILOT_DIR = r"D:\tools\runs\pilot1e7"
DRY_DIR = r"D:\tools\runs\s6_dryrun"


def poisson_upper(k, conf=0.95):
    lo, hi = 0.0, 50.0 + 10.0 * k
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        cdf = sum(math.exp(-mid) * (mid ** i) / math.factorial(i) for i in range(k + 1))
        if cdf > 1.0 - conf:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def verify_osterlund():
    N_ost = 2 * 3969 * (2 ** 62) * (2 ** 30) * (5 ** 30) * 6
    N1 = 2745567271070740
    N_cand = 6030640
    N2 = 100000
    N_s2_legal = 99983
    p_hat = N_cand / N1
    q_hat = N_s2_legal / N2
    a = (1.0 - p_hat) / (N1 * p_hat)
    b = (1.0 - q_hat) / (N2 * q_hat)
    L_est = N_ost * p_hat * q_hat
    sd = L_est * math.sqrt(a + b + a * b)
    half = Z95 * sd
    return {
        "L": L_est,
        "SD": sd,
        "half_width": half,
        "rel_se": sd / L_est,
        "rel_half": half / L_est,
        "rel_full": 2.0 * half / L_est,
        "a": a,
        "b": b,
        "frac_a": a / (a + b),
    }


def load_empirical_inputs():
    # Pilot 1e7
    p_dones = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(PILOT_DIR, "s1", "c*.done.json")))]
    assert len(p_dones) == 100
    p_draws = sum(d["draws"] for d in p_dones)
    p_surv = sum(d["survivors"] for d in p_dones)
    p_cand = sum(d["candidates"] for d in p_dones)
    p_gen_s = sum(d["gen"]["seconds"] for d in p_dones)
    p_s1_s = sum(d["s1_thread_seconds"] for d in p_dones)
    p_hist = collections.Counter()
    for d in p_dones:
        for m, c in d["m_cpr_hist"].items():
            p_hist[int(m)] += c
    assert sum(p_hist.values()) == p_cand
    mu1 = sum(c / m for m, c in p_hist.items()) / p_cand
    mu2 = sum(c / (m * m) for m, c in p_hist.items()) / p_cand
    kappa_m = mu2 / (mu1 * mu1)

    # Pilot stage-2 batches: separate clean batches (all 4 legal on first pass) vs batches with unresolved
    p_b_dirs = sorted(glob.glob(os.path.join(PILOT_DIR, "s2", "batches", "b*")))
    s2_all_s, s2_all_n = 0.0, 0
    s2_clean_s, s2_clean_n = 0.0, 0
    s2_unres_batches, s2_unres_s, s2_unres_n = 0, 0.0, 0
    for bd in p_b_dirs:
        meta = json.load(open(os.path.join(bd, "meta.json")))
        sec = meta["seconds"]
        n_b = meta["n"]
        s2_all_s += sec
        s2_all_n += n_b
        # Check if final.txt has any non-legal line
        with open(os.path.join(bd, "final.txt")) as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        has_unres = any(" legal: " not in ln for ln in lines)
        if has_unres:
            s2_unres_batches += 1
            s2_unres_s += sec
            s2_unres_n += n_b
        else:
            s2_clean_s += sec
            s2_clean_n += n_b

    # Pilot retry timings
    retry_metas = glob.glob(os.path.join(PILOT_DIR, "s2", "retry_seed*", "*", "meta.json"))
    p_retry_s = sum(json.load(open(p))["seconds"] for p in retry_metas)

    # Dry run 1e6
    d_dones = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(DRY_DIR, "s1", "c*.done.json")))]
    d_draws = sum(d["draws"] for d in d_dones)
    d_surv = sum(d["survivors"] for d in d_dones)
    d_cand = sum(d["candidates"] for d in d_dones)
    d_gen_s = sum(d["gen"]["seconds"] for d in d_dones)
    d_s1_s = sum(d["s1_thread_seconds"] for d in d_dones)
    d_b_metas = glob.glob(os.path.join(DRY_DIR, "s2", "batches", "b*", "meta.json"))
    d_s2_s = sum(json.load(open(p))["seconds"] for p in d_b_metas)
    d_s2_n = sum(json.load(open(p))["n"] for p in d_b_metas)

    p_est = json.load(open(os.path.join(PILOT_DIR, "results", "estimate.json")))
    L0_ref = p_est["estimate_m_cpr_plus_B_omit"]["high"]["L_without_correction"]

    return {
        "pilot": {
            "draws": p_draws,
            "surv": p_surv,
            "cand": p_cand,
            "p_s": p_surv / p_draws,
            "p_c": p_cand / p_draws,
            "mu1": mu1,
            "mu2": mu2,
            "kappa_m": kappa_m,
            "c_gen_us": 1e6 * p_gen_s / p_draws,
            "c_s1_ms": 1e3 * p_s1_s / p_surv,
            "s2_n": s2_all_n,
            "s2_s_per_pos": s2_all_s / s2_all_n,
            "s2_clean_n": s2_clean_n,
            "s2_clean_s_per_pos": s2_clean_s / s2_clean_n,
            "s2_unres_batches": s2_unres_batches,
            "s2_unres_s_per_pos": s2_unres_s / s2_unres_n if s2_unres_n else 0.0,
            "retry_total_s": p_retry_s,
            "retry_per_s2_pos": p_retry_s / s2_all_n,
            "L0_ref": L0_ref,
        },
        "dry": {
            "draws": d_draws,
            "surv": d_surv,
            "cand": d_cand,
            "p_s": d_surv / d_draws,
            "p_c": d_cand / d_draws,
            "c_gen_us": 1e6 * d_gen_s / d_draws,
            "c_s1_ms": 1e3 * d_s1_s / d_surv,
            "s2_n": d_s2_n,
            "s2_s_per_pos": d_s2_s / d_s2_n,
        },
    }


def variance_coeffs(p_c, kappa_m, q):
    """Exact Phase-1 and Phase-2 relative variance coefficients (assuming m indep of S2 illegality):
    RelVar(L0_hat) = V_a / n + V_b / (n * pi), where:
      v1(q) = kappa_m / (p_c * (1 - q)) - 1
      v2(q) = q * kappa_m / (p_c * (1 - q)^2)
      V_a   = v1(q) - v2(q) = kappa_m * (1 - 2*q) / (p_c * (1 - q)^2) - 1
      V_b   = v2(q)
      v1_hi = kappa_m / p_c - 1   (relative variance of L_high / E[L_high])
    """
    v1 = kappa_m / (p_c * (1.0 - q)) - 1.0
    v2 = q * kappa_m / (p_c * (1.0 - q) ** 2)
    Va = v1 - v2
    Vb = v2
    v1_hi = kappa_m / p_c - 1.0
    return Va, Vb, v1, v1_hi


def solve_pi_opt_settled(Va, Vb, c1, c2):
    if Vb <= 0.0:
        return 0.0
    return min(1.0, math.sqrt((Vb * c1) / (Va * c2)))


def solve_pi_opt_auto(Va, Vb, v1_hi, q, c1, c2):
    """Exact unique root pi* in (0, 1] of:
      c1 * Vb / pi^2 = c2 * (Va + (sqrt(v1_hi)/(1 - q)) * sqrt(Va + Vb / pi))
    Equivalently: f(pi) = c2 * pi^2 * (Va + s_hi * sqrt(Va + Vb / pi)) - c1 * Vb = 0.
    Strictly increasing in pi on (0, inf), f(0+) = -c1*Vb < 0.
    """
    if Vb <= 0.0:
        return 0.0
    s_hi = math.sqrt(v1_hi) / (1.0 - q)

    def f(pi):
        return c2 * (pi * pi) * (Va + s_hi * math.sqrt(Va + Vb / pi)) - c1 * Vb

    if f(1.0) <= 0.0:
        return 1.0
    lo, hi = 1e-12, 1.0
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    pi_star = 0.5 * (lo + hi)
    # Verify derivative of g(pi) = sqrt(c1 + pi*c2) * (sqrt(Va + Vb/pi) + s_hi) is ~0
    eps = pi_star * 1e-6

    def g(pi):
        return math.sqrt(c1 + pi * c2) * (math.sqrt(Va + Vb / pi) + s_hi)

    dg = (g(pi_star + eps) - g(pi_star - eps)) / (2.0 * eps)
    assert abs(dg) < 1e-6 * g(pi_star) / pi_star, f"Derivative check failed: {dg}"
    return pi_star


def eval_design(n, pi, Va, Vb, v1_hi, q, c1, c2, r_B):
    """Compute exact CPU (thread-s, wall-days on 12 threads), settled CI half-width, auto full width."""
    C_thread_s = n * (c1 + pi * c2)
    wall_days = C_thread_s / THREADS / 86400.0
    rvar_settled = Va / n + Vb / (n * pi) + r_B * r_B
    rse_settled = math.sqrt(rvar_settled)
    half_settled = Z95 * rse_settled
    # Automatic-only interval: [L_low - Z*SE_low, L_high + Z*SE_high], normalized by L0
    # E[L_high - L_low] / L0 = q / (1 - q)
    # SE_high / L0 = sqrt(v1_hi / (n * (1-q)^2) + r_B^2)
    rse_hi = math.sqrt(v1_hi / (n * (1.0 - q) ** 2) + r_B * r_B)
    gap = q / (1.0 - q)
    full_auto = gap + Z95 * (rse_settled + rse_hi)
    return {
        "n": n,
        "pi": pi,
        "C_thread_s": C_thread_s,
        "wall_days": wall_days,
        "s2_frac_cpu": (pi * c2) / (c1 + pi * c2),
        "rse_settled": rse_settled,
        "half_settled": half_settled,
        "full_settled": 2.0 * half_settled,
        "full_auto": full_auto,
        "gap": gap,
    }


def solve_minimax_pi(p_c, kappa_m, c1, c2, q_lo, q_hi):
    """Find pi minimizing max_{q in [q_lo, q_hi]} E_settled(pi; q), where
    E_settled(pi; q) = (Va + Vb/pi)*(c1 + pi*c2) / (sqrt(Va*c1) + sqrt(Vb*c2))^2.
    Because E is strictly convex in log(pi) and unimodal, the minimax point equates E(pi; q_lo) = E(pi; q_hi).
    """
    Va_lo, Vb_lo, _, _ = variance_coeffs(p_c, kappa_m, q_lo)
    Va_hi, Vb_hi, _, _ = variance_coeffs(p_c, kappa_m, q_hi)
    opt_lo = (math.sqrt(Va_lo * c1) + math.sqrt(Vb_lo * c2)) ** 2
    opt_hi = (math.sqrt(Va_hi * c1) + math.sqrt(Vb_hi * c2)) ** 2

    def eff(pi, Va, Vb, opt):
        return (Va + Vb / pi) * (c1 + pi * c2) / opt

    lo = solve_pi_opt_settled(Va_lo, Vb_lo, c1, c2)
    hi = solve_pi_opt_settled(Va_hi, Vb_hi, c1, c2)
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        if eff(mid, Va_lo, Vb_lo, opt_lo) < eff(mid, Va_hi, Vb_hi, opt_hi):
            lo = mid
        else:
            hi = mid
    pi_mm = 0.5 * (lo + hi)
    worst = eff(pi_mm, Va_lo, Vb_lo, opt_lo)
    return pi_mm, worst


def main():
    ost = verify_osterlund()
    emp = load_empirical_inputs()
    p = emp["pilot"]
    d = emp["dry"]

    print("=== 1. VERIFIED BENCHMARKS & MEASURED INPUTS (COMPUTED) ===")
    print(
        f"Osterlund (numlegal.md exact): L = {ost['L']:.6e}, SD = {ost['SD']:.6e}, "
        f"95% half-width = +-{100*ost['rel_half']:.4f}% (full {100*ost['rel_full']:.4f}%), "
        f"a/(a+b) = {ost['frac_a']:.5f}"
    )
    print(
        f"Pilot 1e7: p_s = {p['p_s']:.7f}, p_c = {p['p_c']:.7f}, "
        f"mu1 = {p['mu1']:.6f}, mu2 = {p['mu2']:.6f}, kappa_m = {p['kappa_m']:.6f}"
    )
    print(
        f"  Pilot timings: c_gen = {p['c_gen_us']:.2f} us/draw, c_s1 = {p['c_s1_ms']:.2f} ms/surv, "
        f"c_s2_all = {p['s2_s_per_pos']:.2f} s/pos ({p['s2_n']} pos), "
        f"c_s2_clean = {p['s2_clean_s_per_pos']:.2f} s/pos ({p['s2_clean_n']} pos in clean batches), "
        f"retry = {p['retry_per_s2_pos']:.2f} s/s2_pos ({p['s2_unres_batches']} batches w/ unresolved)"
    )
    print(
        f"Dry run 1e6: p_s = {d['p_s']:.7f}, p_c = {d['p_c']:.7f}, "
        f"c_gen = {d['c_gen_us']:.2f} us/draw, c_s1 = {d['c_s1_ms']:.2f} ms/surv, "
        f"c_s2 = {d['s2_s_per_pos']:.2f} s/pos ({d['s2_n']} pos, 0 retries)"
    )

    p_s = p["p_s"]
    p_c = p["p_c"]
    kappa_m = p["kappa_m"]
    r_B = SE_B_OMIT / p["L0_ref"]
    print(f"B_omit relative SE r_B = {r_B:.3e} (r_B^2 = {r_B**2:.3e}; negligible until n ~ 1e12)")

    # Three measured cost regimes (thread-seconds per raw draw):
    # Note: in c2 we also note optional retry+fallback cost per hard pos (~45s retry + 4.2s fallback ~ 50s,
    # which at q <= 0.0015 adds <= 0.075 s/pos, i.e. <0.4% of c_s2!).
    regimes = [
        ("Dry-run idle (fixed S2)", d["c_gen_us"] * 1e-6, d["c_s1_ms"] * 1e-3, d["s2_s_per_pos"]),
        ("Central (40ms S1, clean 33.3s S2)", d["c_gen_us"] * 1e-6, 0.040, p["s2_clean_s_per_pos"]),
        ("Pilot overall (40ms S1, 42.8s S2+ret)", p["c_gen_us"] * 1e-6, 0.040, p["s2_s_per_pos"] + p["retry_per_s2_pos"]),
    ]

    q_upper_pooled = poisson_upper(1) / (2851 + 276)
    q_list = [
        ("Osterlund 17/100k", 17 / 100000),
        ("Pooled 1/3127", 1 / 3127),
        ("Pilot 1/2851", 1 / 2851),
        ("Mid 0.0008", 0.0008),
        ("Upper 0.0015", 0.0015),
        ("Pooled 95%Pois", q_upper_pooled),
    ]

    summary_json = {"osterlund": ost, "empirical": emp, "regimes": {}}

    for rname, c_gen, c_s1, c_s2 in regimes:
        c1 = c_gen + p_s * c_s1
        c2 = p_c * c_s2
        pi_mm, worst_mm = solve_minimax_pi(p_c, kappa_m, c1, c2, 0.00017, 0.0015)
        print(f"\n======================================================================")
        print(f"REGIME: {rname}")
        print(
            f"  c1 = {c1*1e3:.4f} ms/draw (gen {c_gen*1e6:.2f} us + {p_s:.5f}*{c_s1*1e3:.2f} ms), "
            f"c2 = {c2:.4f} s/draw ({p_c:.5f}*{c_s2:.2f} s), c1/c2 = {c1/c2:.5e}"
        )
        print(
            f"  Minimax-optimal settled pi over q in [0.00017, 0.0015]: pi_mm = {pi_mm:.6f} "
            f"(worst-case CPU penalty = +{(worst_mm-1)*100:.2f}% vs oracle pi*(q))"
        )
        print(
            f"\n  {'q scenario':20s} {'q':>8s} | {'pi*_set':>8s} {'a*_set':>6s} | {'pi*_auto':>8s} {'ratio':>6s} | "
            f"{'CPU pen @5e-4':>13s} {'CPU pen @1e-3':>13s}"
        )
        reg_out = {"c1": c1, "c2": c2, "pi_minimax": pi_mm, "worst_mm_penalty": worst_mm, "by_q": {}}
        for qname, q in q_list:
            Va, Vb, v1, v1_hi = variance_coeffs(p_c, kappa_m, q)
            pi_s = solve_pi_opt_settled(Va, Vb, c1, c2)
            pi_a = solve_pi_opt_auto(Va, Vb, v1_hi, q, c1, c2)
            alpha_s = (pi_s * c2) / (c1 + pi_s * c2)
            opt_prod = (math.sqrt(Va * c1) + math.sqrt(Vb * c2)) ** 2
            pen_5e4 = (Va + Vb / 0.0005) * (c1 + 0.0005 * c2) / opt_prod
            pen_1e3 = (Va + Vb / 0.001) * (c1 + 0.001 * c2) / opt_prod
            print(
                f"  {qname:20s} {q:8.5f} | {pi_s:8.6f} {100*alpha_s:5.1f}% | {pi_a:8.6f} {pi_a/pi_s:6.3f} | "
                f"{(pen_5e4-1)*100:+12.2f}% {(pen_1e3-1)*100:+12.2f}%"
            )
            reg_out["by_q"][qname] = {
                "q": q,
                "Va": Va,
                "Vb": Vb,
                "pi_opt_settled": pi_s,
                "alpha_opt_settled": alpha_s,
                "pi_opt_auto": pi_a,
                "cpu_pen_5e4": pen_5e4,
                "cpu_pen_1e3": pen_1e3,
            }
        summary_json["regimes"][rname] = reg_out

    # Detailed fixed-CPU (1, 4, 10 wall-days at 12 threads) comparison for Central and Dry-run regimes
    for rname, c_gen, c_s1, c_s2 in regimes[:2]:
        c1 = c_gen + p_s * c_s1
        c2 = p_c * c_s2
        print(f"\n=== FIXED CPU BUDGET COMPARISON ({rname}, 12 threads) ===")
        for days in (1.0, 4.0, 10.0):
            C_tot = days * 86400.0 * THREADS
            print(f"\n  Budget = {days:.0f} wall-day(s) ({days*THREADS:.0f} thread-days):")
            print(
                f"  {'q':>8s} {'pi label':14s} {'pi':>8s} {'n (draws)':>11s} {'E[n_s2]':>8s} {'E[hard]':>7s} {'S2 CPU%':>7s} | "
                f"{'Set +-95%':>9s} {'vs Ost':>6s} | {'Auto full':>9s} {'vs Ost':>6s}"
            )
            for qname, q in [("0.00017", 0.00017), ("1/2851", 1 / 2851), ("0.00150", 0.0015)]:
                Va, Vb, v1, v1_hi = variance_coeffs(p_c, kappa_m, q)
                pi_s = solve_pi_opt_settled(Va, Vb, c1, c2)
                pi_a = solve_pi_opt_auto(Va, Vb, v1_hi, q, c1, c2)
                for plab, pi in [("pi=0.0005", 0.0005), ("pi=0.001", 0.001), ("pi*_settled", pi_s), ("pi*_auto", pi_a)]:
                    n = C_tot / (c1 + pi * c2)
                    ev = eval_design(n, pi, Va, Vb, v1_hi, q, c1, c2, r_B)
                    ns2 = n * p_c * pi
                    nhard = ns2 * q
                    print(
                        f"  {q:8.5f} {plab:14s} {pi:8.6f} {n:11.3e} {ns2:8.0f} {nhard:7.1f} {100*ev['s2_frac_cpu']:6.1f}% | "
                        f"+-{100*ev['half_settled']:6.4f}% {ost['rel_half']/ev['half_settled']:5.2f}x | "
                        f"{100*ev['full_auto']:8.4f}% {ost['rel_full']/ev['full_auto']:5.2f}x"
                    )

    # Fixed target precision (settled CI half-width = Osterlund / K for K = 1, 2, 3, 5)
    print(f"\n=== FIXED TARGET SETTLED CI (CPU wall-days on 12 threads, Central regime: 40ms S1, 33.3s S2) ===")
    _, c_gen, c_s1, c_s2 = regimes[1]
    c1 = c_gen + p_s * c_s1
    c2 = p_c * c_s2
    print(
        f"  {'Target':12s} {'q':>8s} | {'days @5e-4':>10s} {'days @1e-3':>10s} {'days @pi*':>10s} | "
        f"{'n*':>10s} {'E[n_s2]*':>8s} {'E[hard]*':>8s}"
    )
    for K in (1, 2, 3, 5):
        target_rvar = (ost["rel_se"] / K) ** 2 - r_B * r_B
        assert target_rvar > 0
        for q in (0.00017, 1 / 2851, 0.0015):
            Va, Vb, _, _ = variance_coeffs(p_c, kappa_m, q)
            pi_s = solve_pi_opt_settled(Va, Vb, c1, c2)
            days_vals = []
            for pi in (0.0005, 0.001, pi_s):
                n_req = (Va + Vb / pi) / target_rvar
                days_req = n_req * (c1 + pi * c2) / THREADS / 86400.0
                days_vals.append((days_req, n_req))
            n_opt = days_vals[2][1]
            ns2_opt = n_opt * p_c * pi_s
            print(
                f"  {K:d}x Ost (+-{100*ost['rel_half']/K:.4f}%) {q:8.5f} | "
                f"{days_vals[0][0]:10.2f} {days_vals[1][0]:10.2f} {days_vals[2][0]:10.2f} | "
                f"{n_opt:10.3e} {ns2_opt:8.0f} {ns2_opt*q:8.1f}"
            )

    # Also check automatic-only fixed target full width (highlighting the asymptotic floor q/(1-q)!)
    print(f"\n=== FIXED TARGET AUTOMATIC-ONLY FULL WIDTH (Central regime, 12 threads) ===")
    print("  Note: automatic full width has asymptotic floor gap = q/(1-q); target <= gap is INFEASIBLE without manual settlement.")
    for K in (1, 2, 3):
        W_tgt = ost["rel_full"] / K
        for q in (0.00017, 1 / 2851, 0.0015):
            gap = q / (1.0 - q)
            if W_tgt <= gap:
                print(f"  {K}x Ost ({100*W_tgt:.4f}%)  q={q:.5f}: INFEASIBLE (gap = {100*gap:.4f}% >= target)")
                continue
            Va, Vb, _, v1_hi = variance_coeffs(p_c, kappa_m, q)
            pi_a = solve_pi_opt_auto(Va, Vb, v1_hi, q, c1, c2)
            s_hi = math.sqrt(v1_hi) / (1.0 - q)
            days_vals = []
            for pi in (0.0005, 0.001, pi_a):
                # Neglecting tiny r_B^2 (<1e-11) for closed form, then verify
                num = Z95 * (math.sqrt(Va + Vb / pi) + s_hi)
                n_req = (num / (W_tgt - gap)) ** 2
                days_req = n_req * (c1 + pi * c2) / THREADS / 86400.0
                days_vals.append(days_req)
            print(
                f"  {K}x Ost ({100*W_tgt:.4f}%)  q={q:.5f}: gap={100*gap:.4f}% | "
                f"days @5e-4={days_vals[0]:7.2f}, @1e-3={days_vals[1]:7.2f}, @pi*_auto({pi_a:.5f})={days_vals[2]:7.2f}"
            )

    with open("experiments/030-sampling-design/part1_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary_json, f, indent=2)
    print("\nSaved part1_summary.json")


if __name__ == "__main__":
    main()
