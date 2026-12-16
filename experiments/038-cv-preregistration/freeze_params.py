#!/usr/bin/env python3
"""Experiment 038: Deterministically generate the frozen prereg_params.json
directly from exact_cpr_constants.json and calibration_summary.json (zero manual transcription!).
"""
import ctypes
import json
import os
from fractions import Fraction

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR038 = os.path.join(ROOT, "experiments", "038-cv-preregistration")

N_CPR = 8726713169886222032347729969256422370854716254


def main():
    with open(os.path.join(DIR038, "exact_cpr_constants.json"), encoding="utf-8") as f:
        consts = json.load(f)
    with open(os.path.join(DIR038, "calibration_summary.json"), encoding="utf-8") as f:
        cal = json.load(f)

    by_name = {x["name"]: int(x["numerator_int_str"]) for x in consts["basis_features"]}
    c3 = cal["C3_p0_3f_B2o17_4f"]
    assert c3["features"] == ["Z_U_pass_000", "Z_S1_pass_000", "Z_S2_pass_000", "Z_B2_o17"]

    # Exact integer numerators (2 * WTM, cpr tables ONLY) derived directly from 033 + 036 raw logs:
    num_u_p0 = by_name["Z_loc_000"] - by_name["Z_MB_U"]
    num_s1_p0 = by_name["Z_S1_000"] - by_name["Z_MB_S1"]
    num_s2_p0 = by_name["Z_S2_000"] - by_name["Z_MB_S2"]
    num_b2_o17 = by_name["Z_loc_o17"] - by_name["Z_S1_o17"] + by_name["Z_S2_o17"]

    # Hard cross-checks against C35 combine_and_verify_5b_output.txt exact integers:
    assert num_u_p0 == 1627575682522443056726284719288336598675229176
    assert num_s1_p0 == 788403279363047624523985893904632669601059104
    assert num_s2_p0 == 150338265847711896828145711242981575470259752
    assert num_b2_o17 == 14180549449819990136849927053263798140528814
    assert (num_u_p0 - num_s1_p0 + num_s2_p0) + num_b2_o17 == 1003691218456927319167294463679949302684958638

    beta_0 = c3["b_pil_set"]
    assert len(beta_0) == 4

    specs = [
        (
            "Z_U_pass_000",
            num_u_p0,
            "w_BC * 1[case000 & !adjK & !localNTM & !(wM+bM<=4 & ModeB_fail)]",
            "033/out_bonf2_case000.txt:GRAND_U - 036/out_modeb_{le3,eq4}.txt:sum(GRAND_U_FAIL) = 036/combine_and_verify_5b_output.txt:CASE000_PASS_GRAND U",
        ),
        (
            "Z_S1_pass_000",
            num_s1_p0,
            "w_BC * 1[case000 & !adjK & !localNTM & !(wM+bM<=4 & ModeB_fail)] * K_far",
            "033/out_bonf2_case000.txt:GRAND_S1 - 036/out_modeb_{le3,eq4}.txt:sum(GRAND_S1_FAIL) = 036/combine_and_verify_5b_output.txt:CASE000_PASS_GRAND S1",
        ),
        (
            "Z_S2_pass_000",
            num_s2_p0,
            "w_BC * 1[case000 & !adjK & !localNTM & !(wM+bM<=4 & ModeB_fail)] * C(K_far, 2)",
            "033/out_bonf2_case000.txt:GRAND_S2 - 036/out_modeb_{le3,eq4}.txt:sum(GRAND_S2_FAIL) = 036/combine_and_verify_5b_output.txt:CASE000_PASS_GRAND S2",
        ),
        (
            "Z_B2_o17",
            num_b2_o17,
            "w_BC * 1[!case000 & !adjK & !localNTM] * (1 - K_far + C(K_far, 2))",
            "036/out_a2_{castling15,ep16}.txt:2*sum(A2_SUB_CPR B2) = 036/combine_and_verify_5b_output.txt:2*A2_OTHER17_CPR_WTM B2",
        ),
    ]

    params = {
        "schema_version": "1.0",
        "model_id": "C3_p0_3f_B2o17_4f",
        "frozen_date": "2026-12-07",
        "blinding": {
            "big9e8_contact": "NONE (100% blind pre-registration before inspecting big9e8)",
            "training_data": "D:/tools/runs/pilot1e7 (10,000,000 cprgen draws, seed 20261204) + experiments/022-pilot-unknowns settled verdicts (2,850 legal, 1 proven illegal #13, 0 unknown)",
            "external_oos_validation_data": "external/ChessPositionRanking/sortedRnd1mFENs + Texel.out.94903 (1,000,000 draws; kept out of beta_0 fit due to C18 Haskell random-1.1 survivor-rate shift)",
        },
        "N_cpr_int_str": str(N_CPR),
        "B_omit": 6.64e39,
        "SE_B_omit": 8.8e38,
        "B_total_tromp": 8.18e39,
        "SE_B_total_tromp": 9.2e38,
        "z_95": 1.959964,
        "osterlund": {"L": 4.823692e44, "SE": 1.974e41},
        "features": [
            {
                "index": i,
                "name": name,
                "definition": defn,
                "numerator_int_str": str(num),
                "mu_exact_float": float(Fraction(num, N_CPR)),
                "beta_0": beta_0[i],
                "source": src,
            }
            for i, (name, num, defn, src) in enumerate(specs)
        ],
        "predicted_performance": {
            "r2_pilot_in_sample": c3["r2_pil_is"],
            "r2_pilot_10fold_oos": c3["r2_10f_pil"],
            "vr_phase1_10fold_oos": c3["vr_10f_pil"],
            "se_ratio_phase1_10fold_oos": c3["se_ratio_10f_pil"],
            "r2_oos_pilot_to_1m": c3["r2_pil_to_1m"],
            "r2_oos_1m_to_pilot": c3["r2_1m_to_pil"],
            "cov_zz_condition_number": c3["cond"],
            "beta_1m_reference": c3["b_1m"],
            "beta_pilot_w1_reference": c3["b_pil_w1"],
            "beta_pooled_11m_reference": c3["b_pool"],
        },
        "diagnostic_gates": {
            "marginal_z_warn": 3.0,
            "marginal_z_fail": 4.0,
            "chi2_df": 4,
            "chi2_p_warn": 0.005,
            "chi2_p_fail": 0.0001,
        },
    }

    out_path = os.path.join(DIR038, "prereg_params.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(params, f, indent=2)
        f.write("\n")
    print(f"Wrote {out_path}")
    for feat in params["features"]:
        print(f"  [{feat['index']}] {feat['name']:15s} mu={feat['mu_exact_float']:.15f}  beta_0={feat['beta_0']:+.12f}")


if __name__ == "__main__":
    main()
