"""Milestone 3 (experiments/044-hybrid-bound/m3_estimator):
Analytical Variance, Optimal Allocation (pi_1*, pi_2*), CPU Budget & Target-CI
Projection Engine Specialized to Milestone 2's SPEC_R.md (R_0, R_0A, R_1, R_2)
vs Prior Designs (018, 038, 030, 029) and Future R_PK.

Key mathematical features:
  - Exact proposal-rejection draw cost for R_2 (from non-negative R_0A at p_acc = |R_2|/|R_0A|)
    and R_1 (from R_0 at p_acc = |R_1|/|R_0|), explicitly comparing Option 1 (exact |R_2|)
    vs Option 2 (R_0A) per Theorem 2.3.
  - Direct measurement on experiments/029-sound-prefilters/bench_stage1_1500.tsv of Mode A's
    exact overlap with N1-N4 and exact complexity-ladder Stage-1 mean time ratio for Mode-A survivors.
  - Exact Prop. 2.3 Stage-2 hard-position yield adjustment for S2 Pawn stratification.
  - Accepts optional --m2-exact-json with Milestone 2's final computed 46-digit integers
    (|R_BC|, |R_0|, |R_0A|, |R_1|, |R_2|); defaults to 1M HT estimates from spec_r_moments.json.

Usage:
  D:\\tools\\venv\\Scripts\\python.exe -B -I project_hybrid.py [--m2-exact-json m2_exact_counts.json]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
OUT_DIR = REPO / "experiments" / "044-hybrid-bound" / "m3_estimator"
MOMENTS_JSON = OUT_DIR / "empirical_moments.json"
SPEC_R_JSON = OUT_DIR / "spec_r_moments.json"
BENCH029 = REPO / "experiments" / "029-sound-prefilters" / "bench_stage1_1500.tsv"

Z_95 = 1.959964
SECONDS_PER_DAY = 86400.0
THREADS = 12

OST_L = 4.8236918329600106e44
OST_SE = 1.9742998183886135e41
OST_REL_HALF = Z_95 * OST_SE / OST_L
R_B_OMIT = 8.8e38 / 4.823519152018211e44
C11_REL_BOUND = 1.65e40 / OST_L

# Exact SPEC_R.md Section 2.3 Mode A evaluator (self-contained, zero cross-experiment imports)
ROLE_MASK = {
    "": 30, "WB": 25, "W": 10, "B": 20,
    "WW": 8, "WWB": 8, "WBW": 8,
    "BB": 16, "WBB": 16, "BWB": 16,
}
ALL_MASKS = (30, 25, 10, 20, 8, 16, 0)
PAIR_COST1 = {
    (ml, mr): bool(((ml & 4) and (mr & 8)) or ((mr & 4) and (ml & 8)) or ((ml & 2) and (mr & 16)) or ((mr & 2) and (ml & 16)))
    for ml in ALL_MASKS for mr in ALL_MASKS
}
SWAP_CASE = str.maketrans("KQRBNPkqrbnp", "kqrbnpKQRBNP")


def mode_a_pass_fen(fen: str) -> bool:
    """Exact SPEC_R.md Mode A predicate minK(rho_0..rho_7) <= c (colour-symmetric)."""
    parts = fen.split()
    placement = parts[0]
    board = ["."] * 64
    r, f, tot_men = 7, 0, 0
    for ch in placement:
        if ch == "/":
            r -= 1
            f = 0
        elif "1" <= ch <= "8":
            f += ord(ch) - 48
        else:
            board[r * 8 + f] = ch
            tot_men += 1
            f += 1
    c = 32 - tot_men
    if c >= 6:
        return True
    # Flip ranks & colours if stm == 'b' (Mode A is actually invariant under vertical+colour flip, but normalize cleanly)
    stm = parts[1]
    masks = []
    for ff in range(8):
        col = []
        if stm == "w":
            for rr in range(1, 7):
                ch = board[rr * 8 + ff]
                if ch == "P":
                    col.append("W")
                elif ch == "p":
                    col.append("B")
        else:
            for rr in range(6, 0, -1):
                ch = board[rr * 8 + ff]
                if ch == "p":
                    col.append("W")
                elif ch == "P":
                    col.append("B")
        masks.append(ROLE_MASK.get("".join(col), 0))
    dp = [99] * 9
    dp[0] = 0
    for i in range(1, 9):
        m = masks[i - 1]
        if m & 1:
            dp[i] = min(dp[i], dp[i - 1])
        elif m & 6:
            dp[i] = min(dp[i], dp[i - 1] + 1)
        if i >= 2:
            dp[i] = min(dp[i], dp[i - 2] + (1 if PAIR_COST1[(masks[i - 2], m)] else 2))
        for l in range(3, i + 1):
            dp[i] = min(dp[i], dp[i - l] + (l - 1))
    return dp[8] <= c


def measure_modea_on_bench029() -> dict:
    """Measure Mode A's exact overlap with N1-N4 and Stage-1 mean time ratio on bench_stage1_1500.tsv."""
    rows = []
    with open(BENCH029, "r", encoding="utf-8") as f:
        hdr = f.readline().rstrip("\r\n").split("\t")
        H = {h: i for i, h in enumerate(hdr)}
        for line in f:
            if not line.strip():
                continue
            r = line.rstrip("\r\n").split("\t")
            fen = r[H["fen"]]
            rows.append({
                "s1_status": r[H["s1_status"]],
                "texel_ms": float(r[H["texel_ms"]]),
                "pf_us": float(r[H["pf_us"]]),
                "f_union": int(r[H["f_union"]]),
                "ma_pass": mode_a_pass_fen(fen),
            })
    n = len(rows)
    assert n == 1500
    mean_all_ms = sum(r["texel_ms"] for r in rows) / n
    ma_pass_rows = [r for r in rows if r["ma_pass"]]
    ma_rej_rows = [r for r in rows if not r["ma_pass"]]
    ma_rej_beyond_pf = [r for r in rows if (not r["ma_pass"]) and r["f_union"] == 0]
    ma_rej_unk = [r for r in rows if (not r["ma_pass"]) and r["s1_status"] == "unknown"]
    mean_ma_pass_ms = sum(r["texel_ms"] for r in ma_pass_rows) / len(ma_pass_rows)
    mean_ma_rej_ms = sum(r["texel_ms"] for r in ma_rej_rows) / len(ma_rej_rows)
    mean_pf_us_on_ma_pass = sum(r["pf_us"] for r in ma_pass_rows) / len(ma_pass_rows)
    return {
        "n": n,
        "n_ma_rej": len(ma_rej_rows),
        "n_ma_pass": len(ma_pass_rows),
        "n_ma_rej_beyond_N1N4": len(ma_rej_beyond_pf),
        "n_ma_rej_unknown": len(ma_rej_unk),
        "mean_all_ms": mean_all_ms,
        "mean_ma_pass_ms": mean_ma_pass_ms,
        "mean_ma_rej_ms": mean_ma_rej_ms,
        "time_ratio_ma_pass_vs_all": mean_ma_pass_ms / mean_all_ms,
        "mean_pf_us_on_ma_pass": mean_pf_us_on_ma_pass,
    }


def eval_1phase(
    name: str,
    q2: float,
    p_s: float,
    p_c: float,
    c0: float,
    c_s1: float,
    c_s2: float,
    kappa_m: float = 1.0,
    s2_var_factor: float = 1.0,
    s2_hard_yield_mult: float = 1.0,
    has_b_omit: bool = False,
) -> dict:
    v_draw = (kappa_m / (p_c * (1.0 - q2)) - 1.0) * s2_var_factor
    c_draw = c0 + p_s * c_s1 + p_c * c_s2
    return {
        "name": name,
        "phases": 1,
        "pi1": 1.0,
        "pi2": 1.0,
        "v_draw": v_draw,
        "c_draw": c_draw,
        "relvar_x_cpu": v_draw * c_draw,
        "cpu_split": (c0 / c_draw, (p_s * c_s1) / c_draw, (p_c * c_s2) / c_draw),
        "p_s": p_s,
        "p_c": p_c,
        "q2": q2,
        "s2_hard_yield_mult": s2_hard_yield_mult,
        "has_b_omit": has_b_omit,
    }


def eval_2phase(
    name: str,
    p_s: float,
    p_c: float,
    q2: float,
    c0: float,
    c_s1: float,
    c_s2: float,
    kappa_m: float = 1.0,
    pi2_fixed: float | None = None,
    p1_vr_factor: float = 1.0,
    s2_cpu_factor: float = 1.0,
    extra_c0: float = 0.0,
    has_b_omit: bool = False,
) -> dict:
    v1 = (kappa_m / (p_c * (1.0 - q2)) - 1.0) * p1_vr_factor
    v2_raw = q2 * kappa_m / (p_c * (1.0 - q2) ** 2)
    Va = v1 - v2_raw
    Vb = v2_raw * s2_cpu_factor
    c1 = c0 + extra_c0 + p_s * c_s1
    c2_raw = p_c * c_s2

    if pi2_fixed is not None:
        pi2 = pi2_fixed
    else:
        pi2 = 1.0 if Va <= 0.0 else min(1.0, math.sqrt((Vb * c1) / (Va * c2_raw)))

    relvar_per_n = Va + Vb / pi2
    cpu_per_n = c1 + pi2 * c2_raw
    return {
        "name": name,
        "phases": 2,
        "pi1": 1.0,
        "pi2": pi2,
        "relvar_per_n0": relvar_per_n,
        "cpu_per_n0": cpu_per_n,
        "relvar_x_cpu": relvar_per_n * cpu_per_n,
        "cpu_split": ((c0 + extra_c0) / cpu_per_n, (p_s * c_s1) / cpu_per_n, (pi2 * c2_raw) / cpu_per_n),
        "p_s": p_s,
        "p_c": p_c,
        "q2": q2,
        "s2_hard_yield_mult": (1.25 / s2_cpu_factor) if s2_cpu_factor < 1.0 else 1.0,
        "has_b_omit": has_b_omit,
    }


def eval_3phase(
    name: str,
    p_s: float,
    p_c: float,
    q2: float,
    c0: float,
    c_s1: float,
    c_s2: float,
    kappa_m: float = 1.0,
    p1_surv_vr: float = 1.0,
    v0_strat_extra: float = 0.0,
    s2_cpu_factor: float = 1.0,
    has_b_omit: bool = False,
) -> dict:
    theta = p_c / p_s
    V0 = (1.0 - p_s) / p_s + v0_strat_extra
    v_cond1 = ((kappa_m / (theta * (1.0 - q2)) - 1.0) / p_s) * p1_surv_vr
    v2_raw = q2 * kappa_m / (p_c * (1.0 - q2) ** 2)
    V1 = v_cond1 - v2_raw
    V2 = v2_raw * s2_cpu_factor
    C0 = c0
    C1 = p_s * c_s1
    C2 = p_c * c_s2

    if V1 <= 0.0:
        V12 = v_cond1
        C12 = C1 + C2
        pi1 = 1.0 if V0 <= 0.0 else min(1.0, math.sqrt((V12 * C0) / (V0 * C12)))
        pi2 = 1.0
        relvar_per_n0 = V0 + V12 / pi1
        cpu_per_n0 = C0 + pi1 * C12
        cpu_split = (C0 / cpu_per_n0, (pi1 * C1) / cpu_per_n0, (pi1 * C2) / cpu_per_n0)
    else:
        pi1 = 1.0 if V0 <= 0.0 else min(1.0, math.sqrt((V1 * C0) / (V0 * C1)))
        pi2 = min(1.0, math.sqrt((V2 * C1) / (V1 * C2)))
        if pi1 == 1.0 and pi2 < 1.0:
            pi2 = min(1.0, math.sqrt((V2 * (C0 + C1)) / ((V0 + V1) * C2)))
        elif pi2 == 1.0 and pi1 < 1.0:
            pi1 = 1.0 if V0 <= 0.0 else min(1.0, math.sqrt(((V1 + V2) * C0) / (V0 * (C1 + C2))))
        relvar_per_n0 = V0 + V1 / pi1 + V2 / (pi1 * pi2)
        cpu_per_n0 = C0 + pi1 * C1 + pi1 * pi2 * C2
        cpu_split = (C0 / cpu_per_n0, (pi1 * C1) / cpu_per_n0, (pi1 * pi2 * C2) / cpu_per_n0)

    return {
        "name": name,
        "phases": 3,
        "pi1": pi1,
        "pi2": pi2,
        "V0": V0,
        "V1": V1,
        "V2": V2,
        "C0": C0,
        "C1": C1,
        "C2": C2,
        "relvar_per_n0": relvar_per_n0,
        "cpu_per_n0": cpu_per_n0,
        "relvar_x_cpu": relvar_per_n0 * cpu_per_n0,
        "cpu_split": cpu_split,
        "p_s": p_s,
        "p_c": p_c,
        "q2": q2,
        "s2_hard_yield_mult": (1.25 / s2_cpu_factor) if s2_cpu_factor < 1.0 else 1.0,
        "has_b_omit": has_b_omit,
    }


def metrics_for_budget(design: dict, wall_days: float = 4.0) -> dict:
    budget_sec = wall_days * SECONDS_PER_DAY * THREADS
    if design["phases"] == 1:
        n0 = budget_sec / design["c_draw"]
        M1 = n0 * design["p_s"]
        M2 = n0 * design["p_c"]
        rel_var = design["v_draw"] / n0
    else:
        n0 = budget_sec / design["cpu_per_n0"]
        M1 = n0 * design["pi1"] * design["p_s"]
        M2 = n0 * design["pi1"] * design["pi2"] * design["p_c"]
        rel_var = design["relvar_per_n0"] / n0

    if design.get("has_b_omit", False):
        rel_var += R_B_OMIT * R_B_OMIT

    rel_se = math.sqrt(rel_var)
    hw_pct = Z_95 * rel_se * 100.0
    vs_ost = OST_REL_HALF / (Z_95 * rel_se)
    return {
        "n0": n0,
        "M1": M1,
        "M2": M2,
        "E_hard": M2 * design["q2"] * design.get("s2_hard_yield_mult", 1.0),
        "rel_se": rel_se,
        "hw_pct": hw_pct,
        "vs_ost": vs_ost,
    }


def wall_days_for_target_hw(design: dict, target_hw_pct: float) -> float:
    target_rel_var = (target_hw_pct / 100.0 / Z_95) ** 2
    if design.get("has_b_omit", False):
        target_rel_var -= R_B_OMIT * R_B_OMIT
        if target_rel_var <= 0:
            return float("inf")
    return (design["relvar_x_cpu"] / target_rel_var) / (SECONDS_PER_DAY * THREADS)


def run_suite(
    moments: dict,
    spec_r: dict,
    ma_bench: dict,
    sizes: dict[str, float],
    c_s1_base: float,
    c_s2_base: float,
    q2: float,
    c_dp_us: float = 50.0,
) -> list[dict]:
    pilot = moments["pilot1e7"]
    b029 = moments["bench029"]
    e10 = b029["eval_pilot_10chunks"]
    p10_ma = spec_r["pilot10_spec_r"]

    p_s_cpr = pilot["p_s"]
    p_c_cpr = pilot["p_c"]
    kappa_cpr = pilot["kappa_m_c"]
    c_gen_cpr = 9.473e-6
    pf_us_full = e10["pf_us_per_surv_full"] * 1e-6  # 251.73 us/surv on all cprgen survivors
    pf_us_ma_pass = ma_bench["mean_pf_us_on_ma_pass"] * 1e-6  # measured directly on Mode-A survivors!
    pf_pass_frac = e10["n_pf_pass"] / e10["n_surv"]
    c_s1_after_pf = c_s1_base * b029["time_ratio_pass_full_vs_all"]
    c_s1_after_ma = c_s1_base * ma_bench["time_ratio_ma_pass_vs_all"]

    # Distinct D1 reference populations (calibrated to pilot1e7)
    U_D1 = pilot["cand_distinct_est"]            # 4.823519e44
    S_stat_D1 = pilot["surv_distinct_est"]       # 7.099770e44
    S_stat_MA_D1 = S_stat_D1 * p10_ma["d1_surv_remaining_frac"]  # ~5.7967e44 (18.35% already cut by Mode A!)
    S_s1_ill_D1 = S_stat_D1 - U_D1
    S_pf_D1 = U_D1 + (1.0 - e10["pf_rej_share_of_s1_ill"]) * S_s1_ill_D1  # ~4.97815e44 (Mode A is strict subset of N1-N4!)

    # Bare ProofKernel projected populations
    s6r = moments["tromp1m"]["s6_reasons"]
    w_leg = s6r["legal"]["d1_weight"]
    w_nolast = s6r["texel:No possible last"]["d1_weight"]
    w_noext = s6r["texel:No extended proof"]["d1_weight"]
    w_other = s6r["texel:Other"]["d1_weight"]
    S_barePK_D1 = U_D1 * (1.0 + (w_nolast + w_noext + w_other) / w_leg)
    S_barePK_after_N4_D1 = U_D1 * (1.0 + (0.018 * w_nolast + 1.0 * w_noext + 0.034 * w_other) / w_leg)

    S_R0 = sizes["R_0"]
    S_R0A = sizes["R_0A"]
    S_R1 = sizes["R_1"]
    S_R2 = sizes["R_2"]
    p_acc_R2 = S_R2 / S_R0A
    p_acc_R1 = S_R1 / S_R0

    c_dp = c_dp_us * 1e-6
    c_ray = 0.10e-6
    c_cheap = 0.65e-6

    designs = []

    # (1) 018 2-phase cprgen
    designs.append(eval_2phase(
        "1a. 018 2P cprgen (big9e8 pi=0.001)",
        p_s_cpr, p_c_cpr, q2, c_gen_cpr, c_s1_base, c_s2_base,
        kappa_m=kappa_cpr, pi2_fixed=0.001, has_b_omit=True,
    ))
    designs.append(eval_2phase(
        "1b. 018 2P cprgen (optimal pi*)",
        p_s_cpr, p_c_cpr, q2, c_gen_cpr, c_s1_base, c_s2_base,
        kappa_m=kappa_cpr, pi2_fixed=None, has_b_omit=True,
    ))

    # (2) 038 4-feature CV
    designs.append(eval_2phase(
        "2a. 038 4-feat CV (on big9e8 pi=0.001)",
        p_s_cpr, p_c_cpr, q2, c_gen_cpr, c_s1_base, c_s2_base,
        kappa_m=kappa_cpr, pi2_fixed=0.001, p1_vr_factor=(1.0 - 0.46117),
        extra_c0=26.7e-6, has_b_omit=True,
    ))

    # (3) 030 3-phase cprgen (+ C28 strat, + 029 N1-N4)
    designs.append(eval_3phase(
        "3a. 030 3P cprgen (plain, C28)",
        p_s_cpr, p_c_cpr, q2, c_gen_cpr, c_s1_base, c_s2_base,
        kappa_m=kappa_cpr, has_b_omit=True,
    ))
    designs.append(eval_3phase(
        "3b. 030 3P cprgen + P1+S2 Strat (C28)",
        p_s_cpr, p_c_cpr, q2, c_gen_cpr, c_s1_base, c_s2_base,
        kappa_m=kappa_cpr, p1_surv_vr=0.7090, v0_strat_extra=(12.477 - (1 - p_s_cpr) / p_s_cpr),
        s2_cpu_factor=0.772, has_b_omit=True,
    ))
    p_s_cpr_pf = p_s_cpr * pf_pass_frac
    c0_cpr_pf = c_gen_cpr + p_s_cpr * pf_us_full
    designs.append(eval_3phase(
        "3c. 3P cprgen + 029 N1-N4 P0 (no DP)",
        p_s_cpr_pf, p_c_cpr, q2, c0_cpr_pf, c_s1_after_pf, c_s2_base,
        kappa_m=kappa_cpr, has_b_omit=True,
    ))

    # (4) Milestone 2 ACTUAL SPEC_R.md Sets (R_0A, R_1, R_2; m_R = 1, zero B_omit!)
    # 4.0 Option 2: Direct non-negative R_0A walk (no K_far rejection; K_far checked in cheap filter)
    p_stat_R0A = S_stat_MA_D1 / S_R0A
    p_pf_R0A = S_pf_D1 / S_R0A
    p_c_R0A = U_D1 / S_R0A
    c0_R0A_pf = c_dp + c_ray + p_acc_R2 * c_cheap + p_stat_R0A * pf_us_ma_pass
    designs.append(eval_3phase(
        f"4-Opt2. Hybrid 3P on R_0A direct (cDP={c_dp_us:.0f}us)",
        p_pf_R0A, p_c_R0A, q2, c0_R0A_pf, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))

    # 4.1 Flagship R_1 (via R_0 proposal + K_far==0 rejection, exact |R_1|)
    p_stat_R1 = S_stat_D1 / S_R1
    p_pf_R1 = S_pf_D1 / S_R1
    p_c_R1 = U_D1 / S_R1
    c0_R1_pf = (c_dp + c_ray) / p_acc_R1 + c_cheap + p_stat_R1 * pf_us_full
    designs.append(eval_3phase(
        f"4-R1. Hybrid 3P on M2 R_1 + N1-N4 P0",
        p_pf_R1, p_c_R1, q2, c0_R1_pf, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))

    # 4.2 Flagship R_2 (via R_0A proposal + K_far==0 rejection, exact |R_2|!)
    p_stat_R2 = S_stat_MA_D1 / S_R2
    p_pf_R2 = S_pf_D1 / S_R2
    p_c_R2 = U_D1 / S_R2
    c0_R2_nopf = (c_dp + c_ray) / p_acc_R2 + c_cheap
    c0_R2_pf = (c_dp + c_ray) / p_acc_R2 + c_cheap + p_stat_R2 * pf_us_ma_pass

    # 4a: 1-Phase Direct on R_2
    designs.append(eval_1phase(
        "4a. Hybrid 1P on M2 R_2 (all draws -> S2)",
        q2, p_pf_R2, p_c_R2, c0_R2_pf, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    # 4b0: 2-Phase on R_2 WITHOUT N1-N4 (shows R_2's built-in 56.7% S1-ill cut!)
    designs.append(eval_2phase(
        "4b0. Hybrid 2P on M2 R_2 (NO N1-N4, built-in MA)",
        p_stat_R2, p_c_R2, q2, c0_R2_nopf, c_s1_after_ma, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    # 4b: 2-Phase on R_2 WITH N1-N4
    designs.append(eval_2phase(
        "4b. Hybrid 2P on M2 R_2 + N1-N4",
        p_pf_R2, p_c_R2, q2, c0_R2_pf, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    # 4c0: 3-Phase on R_2 WITHOUT N1-N4 in P0 (cheap P0 -> S1 on Mode-A survivors -> S2)
    designs.append(eval_3phase(
        "4c0. Hybrid 3P on M2 R_2 (NO N1-N4, built-in MA)",
        p_stat_R2, p_c_R2, q2, c0_R2_nopf, c_s1_after_ma, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    # 4c: 3-Phase Flagship on R_2 (Option 1 exact |R_2| + N1-N4 P0!)
    designs.append(eval_3phase(
        f"4c. Hybrid 3P on M2 R_2 + N1-N4 P0 (cDP={c_dp_us:.0f}us)",
        p_pf_R2, p_c_R2, q2, c0_R2_pf, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    # 4d: 3-Phase Flagship on R_2 + N1-N4 P0 + S2 Pawns
    designs.append(eval_3phase(
        "4d. Hybrid 3P on M2 R_2 + N1-N4 + S2 Pawns",
        p_pf_R2, p_c_R2, q2, c0_R2_pf, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, s2_cpu_factor=0.772, has_b_omit=False,
    ))

    # (5) Projected Future R_PK
    p_pf_bpk = S_barePK_after_N4_D1 / S_barePK_D1
    p_c_bpk = U_D1 / S_barePK_D1
    designs.append(eval_3phase(
        "5a. Proj Hybrid 3P on R_barePK (~5.33e44, N4 P0)",
        p_pf_bpk, p_c_bpk, q2, c_dp + 55e-6, c_s1_after_pf, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    designs.append(eval_1phase(
        "5b. Proj Hybrid 1P on R_PK_ideal (S=U, q=q2 floor)",
        q2, 0.0, 1.0, c_dp, 0.0, c_s2_base,
        kappa_m=1.0, has_b_omit=False,
    ))
    designs.append(eval_1phase(
        "5c. Proj Hybrid 1P on R_PK_ideal + S2 Pawns (0.772)",
        q2, 0.0, 1.0, c_dp, 0.0, c_s2_base,
        kappa_m=1.0, s2_var_factor=0.772, s2_hard_yield_mult=(1.25 / 0.772), has_b_omit=False,
    ))

    base_prod = designs[0]["relvar_x_cpu"]
    rows = []
    for d in designs:
        m4 = metrics_for_budget(d, 4.0)
        rows.append({
            **d,
            "speedup_vs_018": base_prod / d["relvar_x_cpu"],
            "budget_4d": m4,
            "days_ost_00802": wall_days_for_target_hw(d, OST_REL_HALF * 100.0),
            "days_big9e8_0025": wall_days_for_target_hw(d, 0.025),
            "days_ultra_0010": wall_days_for_target_hw(d, 0.010),
        })
    return rows


def print_table(title: str, rows: list[dict]) -> None:
    print()
    print("=" * 142)
    print(title)
    print("=" * 142)
    print(
        f"{'Design':<52s} | {'Spd':>6s} | {'4d +-95%':>9s} {'vOst':>5s} | "
        f"{'CPU(0/1/2)%':>13s} | {'pi1':>6s} {'pi2':>7s} | {'E[h]':>5s} | "
        f"{'d@Ost':>5s} {'d@.025':>6s} {'d@.010':>6s}"
    )
    print("-" * 142)
    for r in rows:
        m4 = r["budget_4d"]
        c0p, c1p, c2p = (100 * x for x in r["cpu_split"])
        cs = f"{c0p:4.1f}/{c1p:4.1f}/{c2p:4.1f}"
        print(
            f"{r['name']:<52s} | {r['speedup_vs_018']:5.2f}x | +-{m4['hw_pct']:6.4f}% {m4['vs_ost']:4.2f}x | "
            f"{cs:>13s} | {r['pi1']:6.4f} {r['pi2']:7.5f} | {m4['E_hard']:5.1f} | "
            f"{r['days_ost_00802']:5.2f} {r['days_big9e8_0025']:6.2f} {r['days_ultra_0010']:6.2f}"
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--m2-exact-json", type=str, default=None, help="JSON with Milestone 2 exact integer |R| counts")
    args = ap.parse_args()

    moments = json.loads(MOMENTS_JSON.read_text(encoding="utf-8"))
    spec_r = json.loads(SPEC_R_JSON.read_text(encoding="utf-8"))
    ma_bench = measure_modea_on_bench029()

    if args.m2_exact_json:
        m2_raw = json.loads(Path(args.m2_exact_json).read_text(encoding="utf-8"))
        exact_ints = {k: int(v) for k, v in m2_raw.items()}
        sizes = {k: float(v) for k, v in exact_ints.items()}
        size_source = f"EXACT Milestone 2 integers ({args.m2_exact_json})"
    else:
        exact_ints = None
        s1m = spec_r["tromp1m_spec_r"]["sets"]
        sizes = {k: float(s1m[k]["d1_est"]) for k in ("R_0", "R_0A", "R_1", "R_2")}
        size_source = "1M HT D1 estimates from spec_r_moments.json (pending M2 exact 46-digit integers)"

    print("=== MILESTONE 3 PROJECTIONS SPECIALIZED TO SPEC_R.md (R_0A, R_1, R_2) ===")
    print(f"Size source: {size_source}")
    if exact_ints is not None:
        for k in ("R_BC", "R_0", "R_0A", "R_1", "R_2"):
            if k in exact_ints:
                assert exact_ints[k] % 2 == 0, f"{k} must be even (2*WTM)"
                print(f"  |{k:4s}| exact = {exact_ints[k]} ({sizes[k]:.6e}; WTM = {exact_ints[k] // 2})")
        s_r0a = exact_ints["R_0A"]
        b_r0a = (s_r0a - 1).bit_length()
        w_r0a = (b_r0a + 63) // 64
        m_top = (1 << (b_r0a - 64 * (w_r0a - 1))) - 1
        e_trials_r0a = (1 << b_r0a) / s_r0a
        print(f"  R_0A 256-bit rejection params: b={b_r0a} bits, w={w_r0a} u64 words, M_top=0x{m_top:x}, E[trials]={e_trials_r0a:.6f} (< 2)")
        print(f"  Exact p_acc(R_2|R_0A) = {exact_ints['R_2']/exact_ints['R_0A']:.8f} ({exact_ints['R_0A']/exact_ints['R_2']:.6f} walks/draw)")
        print(f"  Exact p_acc(R_1|R_0)  = {exact_ints['R_1']/exact_ints['R_0']:.8f} ({exact_ints['R_0']/exact_ints['R_1']:.6f} walks/draw)")
    else:
        print(f"  |R_0|={sizes['R_0']:.6e}, |R_0A|={sizes['R_0A']:.6e}, |R_1|={sizes['R_1']:.6e}, |R_2|={sizes['R_2']:.6e}")
        print(f"  p_acc(R_2|R_0A)={sizes['R_2']/sizes['R_0A']:.5f} ({sizes['R_0A']/sizes['R_2']:.4f} walks/draw), "
              f"p_acc(R_1|R_0)={sizes['R_1']/sizes['R_0']:.5f} ({sizes['R_0']/sizes['R_1']:.4f} walks/draw)")
    print()
    print("Mode A overlap & complexity-ladder measurement on 029 bench_stage1_1500.tsv (COMPUTED):")
    print(f"  n={ma_bench['n']}, ma_rej={ma_bench['n_ma_rej']} ({100*ma_bench['n_ma_rej']/ma_bench['n']:.2f}%), "
          f"ma_rej_beyond_N1N4={ma_bench['n_ma_rej_beyond_N1N4']}, ma_rej_unknown={ma_bench['n_ma_rej_unknown']}")
    print(f"  mean_all={ma_bench['mean_all_ms']:.3f} ms, mean_ma_pass={ma_bench['mean_ma_pass_ms']:.3f} ms "
          f"(ratio={ma_bench['time_ratio_ma_pass_vs_all']:.4f}x), mean_ma_rej={ma_bench['mean_ma_rej_ms']:.3f} ms")
    print(f"  mean N1-N4 pf_us on Mode-A survivors = {ma_bench['mean_pf_us_on_ma_pass']:.2f} us/surv")
    assert ma_bench["n_ma_rej_unknown"] == 0

    regimes = [
        ("Central (40.0ms S1, 33.31s S2)", 0.040, 33.312293),
        ("Dry-run idle (31.97ms S1, 18.37s S2)", 0.0319685, 18.369084),
    ]
    q_scenarios = [
        ("Pilot q2=1/2851 (0.0351%)", 1.0 / 2851.0),
        ("C38-gap q2=0.0008 (0.0800%)", 0.0008),
    ]

    all_out = {
        "size_source": size_source,
        "exact_counts_decimal": ({k: str(v) for k, v in exact_ints.items()} if exact_ints is not None else None),
        "sizes": sizes,
        "ma_bench029": ma_bench,
        "tables": {},
    }
    for reg_name, c_s1, c_s2 in regimes:
        for q_name, q2 in q_scenarios:
            rows = run_suite(moments, spec_r, ma_bench, sizes, c_s1, c_s2, q2, c_dp_us=50.0)
            key = f"{reg_name} | {q_name}"
            all_out["tables"][key] = rows
            print_table(f"{reg_name} | {q_name} | 4 wall-days @ 12 threads", rows)

    # DP-walk sampler speed sensitivity: Option 1 (exact |R_2|) vs Option 2 (R_0A) vs 3P cprgen+N1-N4
    print()
    print("=" * 130)
    print("DP-WALK SAMPLER SPEED SENSITIVITY: Option 1 (R_2 exact |R_2| from R_0A) vs Option 2 (R_0A) vs 3P cprgen+N1-N4 (Central, q2=1/2851)")
    print("=" * 130)
    sens = []
    for c_dp_us in (10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0):
        rows = run_suite(moments, spec_r, ma_bench, sizes, 0.040, 33.312293, 1.0 / 2851.0, c_dp_us=c_dp_us)
        cpr3p = [x for x in rows if x["name"].startswith("3c.")][0]
        r0a = [x for x in rows if x["name"].startswith("4-Opt2.")][0]
        r2 = [x for x in rows if x["name"].startswith("4c.")][0]
        p0_ratio = (r2["V0"] * r2["C0"]) / (r0a["V0"] * r0a["C0"])
        m4 = r2["budget_4d"]
        c0p, c1p, c2p = (100 * x for x in r2["cpu_split"])
        print(
            f"  c_DP(R_0A)={c_dp_us:6.1f} us | R_2 Spd={r2['speedup_vs_018']:5.2f}x | R_0A Spd={r0a['speedup_vs_018']:5.2f}x | "
            f"P0_ratio(R2/R0A)={p0_ratio:.4f} | R_2 vs 3P-cpr+N1N4={cpr3p['relvar_x_cpu']/r2['relvar_x_cpu']:5.3f}x | "
            f"4d +-95%=+-{m4['hw_pct']:.4f}% ({m4['vs_ost']:.2f}x Ost) | CPU={c0p:4.1f}/{c1p:4.1f}/{c2p:4.1f}%"
        )
        sens.append({
            "c_dp_us": c_dp_us,
            "r2_speedup_vs_018": r2["speedup_vs_018"],
            "r0a_speedup_vs_018": r0a["speedup_vs_018"],
            "p0_cpu_ratio_r2_over_r0a": p0_ratio,
            "r2_vs_3p_cpr_pf": cpr3p["relvar_x_cpu"] / r2["relvar_x_cpu"],
            "r2_4d_hw_pct": m4["hw_pct"],
        })
    all_out["dp_speed_sensitivity"] = sens
    (OUT_DIR / "hybrid_projections.json").write_text(json.dumps(all_out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
