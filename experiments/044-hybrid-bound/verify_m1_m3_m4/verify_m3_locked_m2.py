"""Clean-room verification of Milestone 3's final locked exact-integer results (#75)
against m2_exact/m2_exact_counts.json, empirical_moments.json, spec_r_moments.json,
and hybrid_projections.json (<0.2s pure Python, strictly read-only, zero big9e8 contact).

Run with: D:\\tools\\venv\\Scripts\\python.exe -B -I verify_m3_locked_m2.py
"""
from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
VERIFY_DIR = REPO / "experiments" / "044-hybrid-bound" / "verify_m1_m3_m4"
M2_JSON = REPO / "experiments" / "044-hybrid-bound" / "m2_exact" / "m2_exact_counts.json"
M3_DIR = REPO / "experiments" / "044-hybrid-bound" / "m3_estimator"

C35_HEAD = 1003885674753729960546325643446745282484163558
TEN_45 = 10 ** 45
Z_95 = 1.959964
OST_L = 4.8236918329600106e44
OST_SE = 1.9742998183886135e41
OST_REL_HALF = Z_95 * OST_SE / OST_L
R_B_OMIT = 8.8e38 / 4.823519152018211e44


def clean_3p(p_s: float, p_c: float, q2: float, c0: float, c_s1: float, c_s2: float,
             kappa_m: float = 1.0, s2_factor: float = 1.0) -> tuple[float, float, float, float]:
    theta = p_c / p_s
    V0 = (1.0 - p_s) / p_s
    v_cond1 = (kappa_m / (theta * (1.0 - q2)) - 1.0) / p_s
    v2_raw = q2 * kappa_m / (p_c * (1.0 - q2) ** 2)
    V1 = v_cond1 - v2_raw
    V2 = v2_raw * s2_factor
    C0 = c0
    C1 = p_s * c_s1
    C2 = p_c * c_s2
    pi1 = min(1.0, math.sqrt((V1 * C0) / (V0 * C1)))
    pi2 = min(1.0, math.sqrt((V2 * C1) / (V1 * C2)))
    rv_n0 = V0 + V1 / pi1 + V2 / (pi1 * pi2)
    cpu_n0 = C0 + pi1 * C1 + pi1 * pi2 * C2
    return rv_n0 * cpu_n0, pi1, pi2, V0 * C0


def main() -> None:
    m2 = {k: int(v) for k, v in json.loads(M2_JSON.read_text(encoding="utf-8")).items()}
    moments = json.loads((M3_DIR / "empirical_moments.json").read_text(encoding="utf-8"))
    spec_r = json.loads((M3_DIR / "spec_r_moments.json").read_text(encoding="utf-8"))
    proj = json.loads((M3_DIR / "hybrid_projections.json").read_text(encoding="utf-8"))

    # 1. Exact 46-digit integer & hybrid_prereg.json v1.2 identities
    S_RBC = m2["R_BC"]
    S_R0 = m2["R_0"]
    S_R0A = m2["R_0A"]
    S_R1 = m2["R_1"]
    S_R2 = m2["R_2"]

    assert S_RBC == 5199514917152395474130778019660126160708328314
    assert S_R0 == 1998301650993032394156371050629626045833816398
    assert S_R0A == 1634300578981094429826791054758765077875748618
    assert S_R1 == 1215562875469655780634318851823800906663725238
    assert S_R2 == 985277214587862047462011545154379649487140090

    # Check WTM halves in hybrid_prereg.json
    assert S_R0A == 2 * 817150289490547214913395527379382538937874309
    assert S_R2 == 2 * 492638607293931023731005772577189824743570045
    assert S_RBC > S_R0 > S_R0A > S_R2 > 0
    assert S_R0 > S_R1 > S_R2 > 0
    assert S_R2 < TEN_45 < C35_HEAD

    # Bit-mask parameters for R_0A 256-bit zero-modulo-bias rejection sampler
    b_bits = (S_R0A - 1).bit_length()
    w_words = (b_bits + 63) // 64
    top_mask = (1 << (b_bits - 64 * (w_words - 1))) - 1
    e_trials = float(Fraction(1 << b_bits, S_R0A))
    assert b_bits == 151 and w_words == 3 and top_mask == 0x7fffff
    assert abs(e_trials - 1.746616) < 1e-6

    p_acc_R2 = float(Fraction(S_R2, S_R0A))
    p_acc_R1 = float(Fraction(S_R1, S_R0))
    assert abs(p_acc_R2 - 0.60287393) < 1e-8
    assert abs(p_acc_R1 - 0.60829799) < 1e-8

    cut_vs_c35_pct = float(Fraction(S_R2 - C35_HEAD, C35_HEAD)) * 100.0
    cut_vs_1e45_pct = float(Fraction(S_R2 - TEN_45, TEN_45)) * 100.0
    assert abs(cut_vs_c35_pct - (-1.853643)) < 1e-5
    assert abs(cut_vs_1e45_pct - (-1.472279)) < 1e-5

    # Check 1M HT z-scores against exact 46-digit counts
    s1m = spec_r["tromp1m_spec_r"]["sets"]
    z_scores = {}
    for k, exact_i in [("R_BC", S_RBC), ("R_0", S_R0), ("R_0A", S_R0A), ("R_1", S_R1), ("R_2", S_R2)]:
        z_scores[k] = (s1m[k]["d1_est"] - float(exact_i)) / s1m[k]["d1_se"]
        assert -2.0 <= z_scores[k] <= -1.30, (k, z_scores[k])

    # 2. Clean-room recomputation of locked projections & Theorem 2.3 P0 ratio
    pilot = moments["pilot1e7"]
    b029 = moments["bench029"]
    e10 = b029["eval_pilot_10chunks"]
    ma_b = proj["ma_bench029"]
    p10_ma = spec_r["pilot10_spec_r"]

    U_D1 = pilot["cand_distinct_est"]
    S_stat_D1 = pilot["surv_distinct_est"]
    S_stat_MA_D1 = S_stat_D1 * p10_ma["d1_surv_remaining_frac"]
    S_pf_D1 = U_D1 + (1.0 - e10["pf_rej_share_of_s1_ill"]) * (S_stat_D1 - U_D1)

    eq23_p0_ratio = (1.0 - S_pf_D1 / float(S_R2)) / (1.0 - S_pf_D1 / float(S_R0A))
    assert round(eq23_p0_ratio, 4) == 0.7115, eq23_p0_ratio  # rounds to 0.7115 (-28.85%)
    for sr in proj["dp_speed_sensitivity"]:
        assert abs(sr["p0_cpu_ratio_r2_over_r0a"] - eq23_p0_ratio) < 1e-13

    # Recompute Central (40ms, 33.312293s, q2=1/2851, c_DP=50us) rows independently
    q2 = 1.0 / 2851.0
    c_s1 = 0.040
    c_s2 = 33.312293
    c_s1_pf = c_s1 * b029["time_ratio_pass_full_vs_all"]
    c_s1_ma = c_s1 * ma_b["time_ratio_ma_pass_vs_all"]
    pf_full = e10["pf_us_per_surv_full"] * 1e-6
    pf_ma = ma_b["mean_pf_us_on_ma_pass"] * 1e-6

    # Baseline 1a (018 2P cprgen, pi2=0.001)
    p_s_cpr, p_c_cpr, kap_cpr = pilot["p_s"], pilot["p_c"], pilot["kappa_m_c"]
    v1_018 = kap_cpr / (p_c_cpr * (1.0 - q2)) - 1.0
    v2_018 = q2 * kap_cpr / (p_c_cpr * (1.0 - q2) ** 2)
    base_prod_018 = ((v1_018 - v2_018) + v2_018 / 0.001) * (9.473e-6 + p_s_cpr * c_s1 + 0.001 * p_c_cpr * c_s2)

    # Row 3c (3P cprgen + N1-N4)
    prod_3c, _, _, _ = clean_3p(
        p_s_cpr * (e10["n_pf_pass"] / e10["n_surv"]), p_c_cpr, q2,
        9.473e-6 + p_s_cpr * pf_full, c_s1_pf, c_s2, kappa_m=kap_cpr
    )

    # Row 4-Opt2 (R_0A direct, c_DP=50us)
    prod_opt2, _, _, v0c0_opt2 = clean_3p(
        S_pf_D1 / float(S_R0A), U_D1 / float(S_R0A), q2,
        50e-6 + 0.10e-6 + p_acc_R2 * 0.65e-6 + (S_stat_MA_D1 / float(S_R0A)) * pf_ma,
        c_s1_pf, c_s2
    )

    # Row 4c (Flagship R_2 + N1-N4, c_DP=50us)
    c0_r2_pf = (50e-6 + 0.10e-6) / p_acc_R2 + 0.65e-6 + (S_stat_MA_D1 / float(S_R2)) * pf_ma
    prod_4c, pi1_4c, pi2_4c, v0c0_4c = clean_3p(
        S_pf_D1 / float(S_R2), U_D1 / float(S_R2), q2, c0_r2_pf, c_s1_pf, c_s2
    )
    assert abs(v0c0_4c / v0c0_opt2 - eq23_p0_ratio) < 1e-13

    # Row 4d (Flagship R_2 + N1-N4 + S2 Pawns 0.772)
    prod_4d, pi1_4d, pi2_4d, _ = clean_3p(
        S_pf_D1 / float(S_R2), U_D1 / float(S_R2), q2, c0_r2_pf, c_s1_pf, c_s2, s2_factor=0.772
    )

    # Row 4c0 (Flagship R_2 WITHOUT N1-N4)
    prod_4c0, _, _, _ = clean_3p(
        S_stat_MA_D1 / float(S_R2), U_D1 / float(S_R2), q2,
        (50e-6 + 0.10e-6) / p_acc_R2 + 0.65e-6, c_s1_ma, c_s2
    )

    t_cent = {r["name"].split()[0]: r for r in proj["tables"]["Central (40.0ms S1, 33.31s S2) | Pilot q2=1/2851 (0.0351%)"]}
    for pfx, prod_clean in [("3c.", prod_3c), ("4-Opt2.", prod_opt2), ("4c0.", prod_4c0), ("4c.", prod_4c), ("4d.", prod_4d)]:
        got_spd = base_prod_018 / prod_clean
        ref_spd = t_cent[pfx]["speedup_vs_018"]
        assert abs(got_spd - ref_spd) / ref_spd < 1e-12, (pfx, got_spd, ref_spd)

    # Exact breakeven c_DP(R_0A) where R_2 + N1-N4 equals 3P cprgen + N1-N4
    lo, hi = 0.0, 2000.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        c0_m = (mid * 1e-6 + 0.10e-6) / p_acc_R2 + 0.65e-6 + (S_stat_MA_D1 / float(S_R2)) * pf_ma
        pm, _, _, _ = clean_3p(S_pf_D1 / float(S_R2), U_D1 / float(S_R2), q2, c0_m, c_s1_pf, c_s2)
        if pm < prod_3c:
            lo = mid
        else:
            hi = mid
    breakeven_us = 0.5 * (lo + hi)
    assert 420.0 <= breakeven_us <= 430.0

    res = {
        "m2_exact_locked": m2,
        "r0a_bits_b": b_bits,
        "r0a_words_w": w_words,
        "r0a_top_mask_hex": hex(top_mask),
        "r0a_expected_trials": e_trials,
        "p_acc_R2_from_R0A": p_acc_R2,
        "p_acc_R1_from_R0": p_acc_R1,
        "R2_vs_C35_pct": cut_vs_c35_pct,
        "R2_vs_1e45_pct": cut_vs_1e45_pct,
        "tromp_1m_z_scores_vs_exact_M2": z_scores,
        "thm23_locked_p0_ratio": eq23_p0_ratio,
        "central_4c_speedup": base_prod_018 / prod_4c,
        "central_4c_pi1": pi1_4c,
        "central_4c_pi2": pi2_4c,
        "central_4d_speedup": base_prod_018 / prod_4d,
        "central_4c0_speedup": base_prod_018 / prod_4c0,
        "breakeven_c_dp_us_vs_3P_cpr_pf": breakeven_us,
        "all_locked_m3_checks_passed": True,
    }
    (VERIFY_DIR / "verify_m3_locked_m2.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    print("=== @verifier-audit CLEAN-ROOM LOCKED M3 EXACT-INTEGER VERIFICATION (COMPUTED) ===")
    print(f"1. Exact 46-digit M2 integers & hybrid_prereg.json v1.2: b={b_bits}, w={w_words}, mask={hex(top_mask)}, E[trials]={e_trials:.6f} -> PASS")
    print(f"   p_acc(R_2|R_0A) = {p_acc_R2:.8f} ({1/p_acc_R2:.6f} walks/draw); p_acc(R_1|R_0) = {p_acc_R1:.8f}")
    print(f"   |R_2| vs C35 Bonf-2 = {cut_vs_c35_pct:+.4f}%; |R_2| vs 10^45 = {cut_vs_1e45_pct:+.4f}%")
    print(f"   1M HT z-scores vs exact M2: " + ", ".join(f"{k}={v:+.2f}" for k, v in z_scores.items()))
    print(f"2. Theorem 2.3 locked P0 ratio = {eq23_p0_ratio:.6f} (-{100*(1-eq23_p0_ratio):.2f}%) invariant across c_DP=10..1000 us -> PASS")
    print(f"3. Locked Central projections (<1e-12 rel diff): 3c={base_prod_018/prod_3c:.2f}x, 4-Opt2={base_prod_018/prod_opt2:.2f}x, "
          f"4c0={base_prod_018/prod_4c0:.2f}x, 4c={base_prod_018/prod_4c:.2f}x (pi1*={pi1_4c:.4f}, pi2*={pi2_4c:.5f}), "
          f"4d={base_prod_018/prod_4d:.2f}x, breakeven={breakeven_us:.1f} us -> PASS")
    print("ALL LOCKED MILESTONE 3 CHECKS PASSED.")


if __name__ == "__main__":
    main()
