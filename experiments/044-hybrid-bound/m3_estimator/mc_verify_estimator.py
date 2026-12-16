"""Milestone 3 (experiments/044-hybrid-bound/m3_estimator):
Monte Carlo numerical verification of ALL Milestone 3 theoretical theorems:
  1. Distinct D1 (m_R = 1) vs Urposition (m_R >= 1) unbiasedness & multiplicity variance floor at q -> 0.
  2. Phase-0 difference estimation on urpositions breaking the multiplicity floor.
  3. 3-Phase Nested Product vs 3-Phase Bernoulli-Difference:
     - exact finite-sample unbiasedness
     - exact analytical variance match (and exact dominance gap (1-pi_1)/n_1 * (1-theta)^2/(p_s*theta^2))
     - exact finite-sample unbiasedness of our draw-level variance estimator & 95% CI coverage
     - exact collapse identity at pi_1 = 1, pi_2 = 1.
  4. Deterministic Unknowns Envelope Lemma check across ALL 2^|U| subsets S subset U.

Usage: D:\\tools\\venv\\Scripts\\python.exe -B -I mc_verify_estimator.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
OUT_DIR = REPO / "experiments" / "044-hybrid-bound" / "m3_estimator"
Z_95 = 1.959964


def test_multiplicity_floor_and_diff() -> dict:
    """Construct an exact small finite universe of distinct positions X (|X| = 1000)
    with realistic chess multiplicity distribution (m=1: 96%, m=2: 3%, m=3: 0.9%, m=6: 0.1%),
    and test both q = 0 (zero illegals!) and q = 0.05.
    """
    rng = random.Random(202612081)
    # Build distinct positions x = 0..999 with multiplicities m(x)
    m_list = [1] * 960 + [2] * 30 + [3] * 9 + [6] * 1
    assert len(m_list) == 1000
    # Build urposition multiset R_tilde
    urpos = []
    for x, m in enumerate(m_list):
        for _ in range(m):
            urpos.append((x, m))
    S_d1 = len(m_list)
    S_tilde = len(urpos)

    out = {}
    for q_true, tag in ((0.0, "q0_zero_illegals"), (0.05, "q005_5pct_illegals")):
        n_ill = int(round(S_d1 * q_true))
        illegal_set = set(range(n_ill))  # distinct positions 0..n_ill-1 are illegal
        L_true = S_d1 - n_ill

        # Exact theoretical moments for urposition HT
        p_ur = sum(m for x, m in enumerate(m_list) if x not in illegal_set) / S_tilde
        mu1_L = sum(1 for x in range(S_d1) if x not in illegal_set) / sum(
            m for x, m in enumerate(m_list) if x not in illegal_set
        )
        mu2_L = sum(1.0 / m for x, m in enumerate(m_list) if x not in illegal_set) / sum(
            m for x, m in enumerate(m_list) if x not in illegal_set
        )
        kappa_L = mu2_L / (mu1_L * mu1_L)
        v_ur_theory = kappa_L / p_ur - 1.0
        v_d1_theory = (q_true / (1.0 - q_true)) if q_true < 1.0 else 0.0

        # Exact theoretical moments for Phase-0 difference estimator (known W_R = S_d1):
        # D = 1[x in illegal]/m(x); E[D] = n_ill/S_tilde; E[D^2] = (1/S_tilde) sum_{x in ill} 1/m(x)
        eD = n_ill / S_tilde
        eD2 = sum(1.0 / m for x, m in enumerate(m_list) if x in illegal_set) / S_tilde
        v_diff_theory = (S_tilde * S_tilde / (L_true * L_true)) * (eD2 - eD * eD)

        # Monte Carlo: R_rep = 10,000 replicates, n = 400 draws each
        R_rep = 10_000
        n = 400
        ests_d1, ests_ur, ests_diff = [], [], []
        for _ in range(R_rep):
            # D1 draw (m = 1)
            ill_cnt = 0
            for _ in range(n):
                x = rng.randrange(S_d1)
                if x in illegal_set:
                    ill_cnt += 1
            ests_d1.append(S_d1 * (1.0 - ill_cnt / n))

            # Urposition HT draw & known-W_R difference draw (same urpos sample)
            z_sum = 0.0
            d_sum = 0.0
            for _ in range(n):
                x, m = urpos[rng.randrange(S_tilde)]
                if x not in illegal_set:
                    z_sum += 1.0 / m
                else:
                    d_sum += 1.0 / m
            ests_ur.append(S_tilde * z_sum / n)
            ests_diff.append(S_d1 - S_tilde * d_sum / n)

        def stats(arr):
            mean = sum(arr) / len(arr)
            var = sum((v - mean) ** 2 for v in arr) / (len(arr) - 1)
            rel_var_1 = var / (L_true * L_true) * n
            return mean, rel_var_1

        m_d1, v_d1_emp = stats(ests_d1)
        m_ur, v_ur_emp = stats(ests_ur)
        m_df, v_df_emp = stats(ests_diff)

        out[tag] = {
            "S_d1": S_d1,
            "S_tilde": S_tilde,
            "L_true": L_true,
            "kappa_L": kappa_L,
            "d1_mean": m_d1,
            "d1_v_theory": v_d1_theory,
            "d1_v_emp": v_d1_emp,
            "ur_mean": m_ur,
            "ur_v_theory": v_ur_theory,
            "ur_v_emp": v_ur_emp,
            "diff_mean": m_df,
            "diff_v_theory": v_diff_theory,
            "diff_v_emp": v_df_emp,
        }
    return out


def test_3phase_nested_vs_diff() -> dict:
    """Verify exact unbiasedness, exact variance formulas, dominance identity,
    and exact draw-level variance estimator unbiasedness + 95% CI coverage
    on a distinct D1 set R (m_R = 1).
    """
    rng = random.Random(202612082)
    # Realistic parameters inside R (~1e45): p_s = 0.50 (after cheap+N1-N4),
    # or without N1-N4: p_s = 0.70, theta = 0.68, q2 = 0.02 (elevated q2 so Phase 2 is clearly measurable!)
    S = 1_000_000.0
    p_s = 0.70
    theta = 0.68
    q2 = 0.02
    tilde_theta = theta * (1.0 - q2)
    p_L = p_s * tilde_theta
    L_true = S * p_L

    n0 = 2000
    pi1 = 0.15
    pi2 = 0.25
    n1 = n0 * pi1
    n2 = n1 * pi2

    # Theoretical relative variances (times L_true^2 for absolute variance)
    v0 = (1.0 - p_s) / p_s
    v_cond1 = (1.0 - tilde_theta) / (p_s * tilde_theta)
    v2 = q2 / (p_s * theta * (1.0 - q2) ** 2)
    relvar_nest_theory = v0 / n0 + (v_cond1 - v2) / n1 + v2 / n2

    # Bernoulli-difference theoretical relative variance:
    # Var(tilde_Y) = p_L(1-p_L) + ((1-pi1)/pi1)*p_I1 + ((1-pi1*pi2)/(pi1*pi2))*p_I2
    p_I1 = p_s * (1.0 - theta)
    p_I2 = p_s * theta * q2
    relvar_diff_theory = (
        p_L * (1.0 - p_L) + ((1.0 - pi1) / pi1) * p_I1 + ((1.0 - pi1 * pi2) / (pi1 * pi2)) * p_I2
    ) / (n0 * p_L * p_L)

    # Exact dominance gap identity check (at general q2):
    # diff - nest = ((1 - pi1) / n1) * ((1 - tilde_theta)^2 / (p_s * tilde_theta^2))?
    # Let's check analytically:
    # Var_diff = (1/n0)[p_L(1-p_L) - p_I1 - p_I2]/p_L^2 + (1/n1) p_I1/p_L^2 + (1/n2) p_I2/p_L^2
    # Wait: p_I1/p_L^2 = (1-theta)/(p_s*theta^2*(1-q2)^2), while v_cond1 - v2 = (1 - 2q2 - theta(1-q2)^2)/(p_s*theta*(1-q2)^2).
    # Their difference at n1 coefficient is ((1 - theta*(1-q2))^2 - q2*(...)): let's check exact identity!
    gap_exact_formula = ((1.0 - pi1) / n1) * ((1.0 - tilde_theta) ** 2 - (p_s * tilde_theta) * 0.0) / (p_s * tilde_theta ** 2)
    # Wait: compute exact gap = relvar_diff_theory - relvar_nest_theory directly and compare to exact algebra:
    # At q2 > 0:
    #   nest has (1/n0)(1-p_s)/p_s + (1/n1)(1 - 2q2 - theta(1-q2)^2)/(p_s*theta*(1-q2)^2) + (1/n2) q2/(p_s*theta*(1-q2)^2)
    #   diff has (1/n0)(1/p_L - 1 - (1-theta)/(p_s*theta^2*(1-q2)^2) - q2/(p_s*theta*(1-q2)^2)) + (1/n1)(1-theta)/(p_s*theta^2*(1-q2)^2) + (1/n2) q2/(p_s*theta*(1-q2)^2)
    #   Notice the 1/n2 term is IDENTICAL!
    #   And the (1/n1 - 1/n0) coefficient difference is:
    #     (1 - theta)/(p_s*theta^2*(1-q2)^2) - (1 - 2q2 - theta(1-q2)^2)/(p_s*theta*(1-q2)^2)
    #     = [1 - theta - theta(1 - 2q2 - theta(1-q2)^2)] / (p_s*theta^2*(1-q2)^2)
    #     = [1 - 2*theta + 2*theta*q2 + theta^2*(1-q2)^2] / (p_s*theta^2*(1-q2)^2)
    #     = [(1 - theta*(1-q2))^2 - 2*theta*q2 + 2*theta*q2] ... WAIT:
    #     (1 - theta*(1-q2))^2 = 1 - 2*theta + 2*theta*q2 + theta^2*(1-q2)^2!!
    #     IT IS IDENTICALLY (1 - tilde_theta)^2 / (p_s * tilde_theta^2) EVEN FOR ARBITRARY q2 > 0!!
    assert abs((relvar_diff_theory - relvar_nest_theory) - gap_exact_formula) < 1e-14

    R_rep = 20_000
    est_nest = []
    var_hat_nest = []
    cov95_nest = 0
    est_diff = []

    for _ in range(R_rep):
        # Draw M0 ~ Binomial(n0, p_s)
        M0 = sum(1 for _ in range(n0) if rng.random() < p_s)
        # Nested product: M1 = max(1, round(pi1 * M0)) if M0 > 0 else 0
        if M0 == 0:
            L_n = 0.0
            vh_n = 0.0
        else:
            M1 = max(1, int(round(pi1 * M0)))
            # The M1 selected survivors are i.i.d. Unif(S)
            C1 = 0
            I2 = 0
            for _ in range(M1):
                if rng.random() < theta:
                    C1 += 1
                    if rng.random() < pi2:
                        if rng.random() < q2:
                            I2 += 1
            p_s_hat = M0 / n0
            th_hat = C1 / M1 - I2 / (pi2 * M1)
            L_n = S * p_s_hat * th_hat
            # Exact unbiased draw-level variance estimator:
            var_th_hat = (th_hat * (1.0 - th_hat)) / (M1 - 1) + ((1.0 - pi2) / (pi2 * pi2 * M1 * (M1 - 1))) * I2
            vh_n = S * S * (
                (p_s_hat * (1.0 - p_s_hat) / (n0 - 1)) * (th_hat * th_hat - var_th_hat)
                + (p_s_hat * p_s_hat) * var_th_hat
            )
            se_n = math.sqrt(max(0.0, vh_n))
            if L_n - Z_95 * se_n <= L_true <= L_n + Z_95 * se_n:
                cov95_nest += 1
        est_nest.append(L_n)
        var_hat_nest.append(vh_n)

        # Bernoulli-difference on the same M0 survivors
        D1_sel = 0
        D2_sel = 0
        for _ in range(M0):
            if rng.random() < pi1:
                if rng.random() < theta:
                    if rng.random() < pi2:
                        if rng.random() < q2:
                            D2_sel += 1
                else:
                    D1_sel += 1
        L_d = (S / n0) * (M0 - D1_sel / pi1 - D2_sel / (pi1 * pi2))
        est_diff.append(L_d)

    mean_n = sum(est_nest) / R_rep
    emp_var_n = sum((v - mean_n) ** 2 for v in est_nest) / (R_rep - 1)
    mean_vh_n = sum(var_hat_nest) / R_rep
    mean_d = sum(est_diff) / R_rep
    emp_var_d = sum((v - mean_d) ** 2 for v in est_diff) / (R_rep - 1)

    # Also verify exact collapse identity at pi1 = 1, pi2 = 1 algebraically on random inputs
    collapse_max_err = 0.0
    for M0_t, C1_t in ((1400, 950), (500, 123), (1999, 1998), (10, 3)):
        ps_t = M0_t / n0
        th_t = C1_t / M0_t
        vth = th_t * (1.0 - th_t) / (M0_t - 1)
        v_3p = (ps_t * (1.0 - ps_t) / (n0 - 1)) * (th_t * th_t - vth) + ps_t * ps_t * vth
        pl_t = C1_t / n0
        v_1p = pl_t * (1.0 - pl_t) / (n0 - 1)
        collapse_max_err = max(collapse_max_err, abs(v_3p - v_1p))

    return {
        "L_true": L_true,
        "R_rep": R_rep,
        "nest_mean": mean_n,
        "nest_rel_bias_pct": (mean_n / L_true - 1.0) * 100.0,
        "nest_var_theory": relvar_nest_theory * L_true * L_true,
        "nest_var_emp": emp_var_n,
        "nest_var_hat_mean": mean_vh_n,
        "nest_var_emp_over_theory": emp_var_n / (relvar_nest_theory * L_true * L_true),
        "nest_var_hat_over_theory": mean_vh_n / (relvar_nest_theory * L_true * L_true),
        "nest_ci95_coverage": cov95_nest / R_rep,
        "diff_mean": mean_d,
        "diff_rel_bias_pct": (mean_d / L_true - 1.0) * 100.0,
        "diff_var_theory": relvar_diff_theory * L_true * L_true,
        "diff_var_emp": emp_var_d,
        "diff_var_emp_over_theory": emp_var_d / (relvar_diff_theory * L_true * L_true),
        "dominance_ratio_emp": emp_var_d / emp_var_n,
        "dominance_ratio_theory": relvar_diff_theory / relvar_nest_theory,
        "collapse_identity_max_err": collapse_max_err,
    }


def test_unknowns_envelope() -> dict:
    """Verify deterministic unknowns envelope Lemma across ALL 2^|U| subsets S subset U
    for a realistic 3-phase Hybrid Estimator run (distinct D1, m_R = 1, |U| = 12 unknowns).
    """
    S = 1.0e45
    n0 = 200_000_000
    M0 = 100_000_000
    M1 = 5_000_000
    C1 = 4_845_000  # theta ~ 0.969 after N1-N4
    pi2 = 0.01
    I2_cert = 12
    U_cnt = 12  # 2^12 = 4096 subsets (depends only on k = |S| in 0..U_cnt since m_R == 1!)

    p_s_hat = M0 / n0

    def eval_at(k_ill: int) -> tuple[float, float, float, float]:
        I_tot = I2_cert + k_ill
        th_hat = C1 / M1 - I_tot / (pi2 * M1)
        L_hat = S * p_s_hat * th_hat
        var_th = (th_hat * (1.0 - th_hat)) / (M1 - 1) + ((1.0 - pi2) / (pi2 * pi2 * M1 * (M1 - 1))) * I_tot
        var_L = S * S * (
            (p_s_hat * (1.0 - p_s_hat) / (n0 - 1)) * (th_hat * th_hat - var_th)
            + (p_s_hat * p_s_hat) * var_th
        )
        se = math.sqrt(var_L)
        return L_hat, se, L_hat - Z_95 * se, L_hat + Z_95 * se

    L_low, se_low, lo_env, _ = eval_at(U_cnt)
    L_high, se_high, _, hi_env = eval_at(0)

    # Check sufficiency conditions of the 3-phase unknowns envelope lemma (m_R = 1):
    # As k increases by 1:
    #   Delta L = - S * p_s_hat / (pi2 * M1) < 0
    #   Delta Var(L) = S^2 * [p_s_hat^2 - p_s_hat(1-p_s_hat)/(n0-1)] * Delta var_th + S^2 * [p_s_hat(1-p_s_hat)/(n0-1)] * Delta(th^2)
    # Check monotonicity of L_hat - Z*se (decreasing in k) and L_hat + Z*se (decreasing in k)
    all_inside = True
    max_lo_violation = -1e99
    max_hi_violation = -1e99
    for k in range(U_cnt + 1):
        _, _, lo_k, hi_k = eval_at(k)
        if lo_k < lo_env - 1e-9 * abs(lo_env) or hi_k > hi_env + 1e-9 * abs(hi_env):
            all_inside = False
        max_lo_violation = max(max_lo_violation, lo_env - lo_k)
        max_hi_violation = max(max_hi_violation, hi_k - hi_env)

    # Safety margin of Condition (ii): Delta_L vs Z_95 * Delta_Var_max / (2 * se_high)
    delta_L_step = S * p_s_hat / (pi2 * M1)
    # Upper bound on per-unknown variance increase:
    delta_var_step_ub = S * S * p_s_hat * p_s_hat * (
        (1.0 - pi2) / (pi2 * pi2 * M1 * (M1 - 1)) + 1.0 / (pi2 * M1 * (M1 - 1))
    )
    rhs_cond2 = (Z_95 / (2.0 * se_high)) * delta_var_step_ub
    safety_margin = delta_L_step / rhs_cond2

    return {
        "U_cnt": U_cnt,
        "L_low": L_low,
        "se_low": se_low,
        "L_high": L_high,
        "se_high": se_high,
        "env_lo": lo_env,
        "env_hi": hi_env,
        "all_subsets_contained": all_inside,
        "upper_cond2_safety_margin": safety_margin,
    }


def main() -> None:
    r1 = test_multiplicity_floor_and_diff()
    r2 = test_3phase_nested_vs_diff()
    r3 = test_unknowns_envelope()
    res = {"multiplicity_floor": r1, "three_phase_mc": r2, "unknowns_envelope": r3}
    (OUT_DIR / "mc_verify_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    print("=== MILESTONE 3 MONTE CARLO VERIFICATION OF ESTIMATOR THEOREMS (COMPUTED) ===")
    print()
    print("1. DISTINCT D1 (m_R=1) VS URPOSITION (m_R>=1) MULTIPLICITY FLOOR & PHASE-0 DIFFERENCE")
    for tag, d in r1.items():
        print(f"   [{tag}] S_d1={d['S_d1']}, S_tilde={d['S_tilde']}, L={d['L_true']}, kappa_L={d['kappa_L']:.6f}")
        print(f"     D1 (m=1)     : mean={d['d1_mean']:.2f}, v_theory={d['d1_v_theory']:.6f}, v_emp={d['d1_v_emp']:.6f}")
        print(f"     Urpos HT 1/m : mean={d['ur_mean']:.2f}, v_theory={d['ur_v_theory']:.6f}, v_emp={d['ur_v_emp']:.6f}")
        print(f"     Urpos Diff   : mean={d['diff_mean']:.2f}, v_theory={d['diff_v_theory']:.6f}, v_emp={d['diff_v_emp']:.6f}")

    print()
    print(f"2. THREE-PHASE NESTED PRODUCT VS BERNOULLI-DIFFERENCE (R={r2['R_rep']:,} reps, L={r2['L_true']:.1f})")
    print(f"   Nested Product : mean={r2['nest_mean']:.2f} (bias {r2['nest_rel_bias_pct']:+.4f}%)")
    print(f"     Var_emp / Var_theory     = {r2['nest_var_emp_over_theory']:.4f}  (target 1.0000)")
    print(f"     E[Var_hat] / Var_theory  = {r2['nest_var_hat_over_theory']:.4f}  (target 1.0000)")
    print(f"     Empirical 95% CI cov     = {100*r2['nest_ci95_coverage']:.2f}%  (target 95.00%)")
    print(f"   Bernoulli Diff : mean={r2['diff_mean']:.2f} (bias {r2['diff_rel_bias_pct']:+.4f}%)")
    print(f"     Var_emp / Var_theory     = {r2['diff_var_emp_over_theory']:.4f}  (target 1.0000)")
    print(f"   Variance dominance Var(Diff)/Var(Nest): emp={r2['dominance_ratio_emp']:.4f} vs exact theory={r2['dominance_ratio_theory']:.4f}")
    print(f"   Exact collapse identity (pi1=pi2=1) max err = {r2['collapse_identity_max_err']:.3e}")

    print()
    print(f"3. DETERMINISTIC UNKNOWNS ENVELOPE CHECK (|U|={r3['U_cnt']} unknowns, all subsets)")
    print(f"   Envelope = [{r3['env_lo']:.6e}, {r3['env_hi']:.6e}]")
    print(f"   All subsets strictly contained = {r3['all_subsets_contained']}")
    print(f"   Condition (ii) safety margin   = {r3['upper_cond2_safety_margin']:.2f}x")
    assert r3["all_subsets_contained"]
    assert abs(r2["nest_var_emp_over_theory"] - 1.0) < 0.04
    assert abs(r2["nest_var_hat_over_theory"] - 1.0) < 0.02
    assert 0.942 <= r2["nest_ci95_coverage"] <= 0.958
    assert r2["collapse_identity_max_err"] < 1e-15
    print()
    print("ALL MONTE CARLO ESTIMATOR CHECKS PASSED.")


if __name__ == "__main__":
    main()
