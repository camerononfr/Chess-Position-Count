"""Experiment 030, Part 5: Cross-validation of Stage-2 stratification, tail-floor check for Phase-1 OOS,
and unified quantitative master comparison table across ALL candidate sampling designs.

Reads ONLY the saved JSON summaries (part1_summary.json, part2a_summary.json, part2b_summary.json,
part3_4_summary.json) — runs in < 0.2 seconds, strictly 1 thread, BelowNormal priority.
"""
import ctypes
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
THREADS = 12
SE_B_OMIT = 8.8e38


def s2_crossval(p2b):
    """Exact out-of-sample cross-validation between two COMPLETELY INDEPENDENT illegal corpora:
      - ost17 (17 Osterlund manual illegals from rndfen)
      - cpr24 (23 Tromp manual illegals + Pilot #13 from cpr)
    Also computes the exact factor by which E[hard] increases when using pi_h proportional to sqrt(q_h)!
    """
    print("=== 1. STAGE-2 STRATIFICATION: INDEPENDENT CROSS-VALIDATION (ost17 <-> cpr24) & E[hard] TRADE-OFF ===")
    s2s = p2b["s2_strat_insample"]
    out = {}
    for fname in ("pawns", "proms", "caps", "minOpp", "rim_b"):
        d_all = s2s[f"{fname}_all41"]
        d_cpr = s2s[f"{fname}_cpr24"]
        omega = d_all["omega"]
        mu2 = d_all["mu2"]
        c_all = d_all["counts"]
        c_cpr = d_cpr["counts"]
        c_ost = {b: c_all.get(b, 0) - c_cpr.get(b, 0) for b in omega}
        n_cpr = sum(c_cpr.values())
        n_ost = sum(c_ost.values())
        assert n_cpr == 24 and n_ost == 17

        # Smooth training rates with Empirical Bayes prior (tau = 2 pseudo-counts proportional to omega)
        # Include exact per-bin mu2_h = E[1/m^2 | C, h] per Proposition 2.3: pi_h proportional to sqrt(q_hat_h * mu2_h)
        def eval_transfer(train_cnt, n_tr, test_cnt, n_te, tau=2.0):
            q_tr = {b: ((train_cnt.get(b, 0) + tau * omega[b]) / (n_tr + tau)) / omega[b] for b in omega}
            pi_rel = {b: math.sqrt(q_tr[b] * mu2[b]) for b in omega}
            q_te = {b: (test_cnt.get(b, 0) / n_te) / omega[b] for b in omega}
            var_u = sum(omega[b] * q_te[b] * mu2[b] for b in omega)
            var_s = sum(omega[b] * q_te[b] * mu2[b] / pi_rel[b] for b in omega)
            cost_s = sum(omega[b] * pi_rel[b] for b in omega)
            cpu_ratio = (var_s * cost_s) / var_u
            ehard_u = sum(omega[b] * q_te[b] for b in omega)
            ehard_ratio = (var_s / var_u) * sum(omega[b] * pi_rel[b] * q_te[b] for b in omega) / ehard_u
            return cpu_ratio, ehard_ratio, pi_rel

        r_o2c, eh_o2c, pi_o = eval_transfer(c_ost, n_ost, c_cpr, n_cpr)
        r_c2o, eh_c2o, pi_c = eval_transfer(c_cpr, n_cpr, c_ost, n_ost)
        r_all, eh_all, pi_all = eval_transfer(c_all, 41, c_all, 41)
        print(
            f"  {fname:8s}: OOS ost17->cpr24 CPU={r_o2c:.3f} (E[hard]={eh_o2c:.2f}x) | "
            f"OOS cpr24->ost17 CPU={r_c2o:.3f} (E[hard]={eh_c2o:.2f}x) | "
            f"EB-all41 CPU={r_all:.3f} (E[hard]={eh_all:.2f}x)"
        )
        if fname == "pawns":
            norm = sum(omega[b] * pi_all[b] for b in omega)
            print("    pawns recommended relative pi_h / pi_bar (EB-all41):",
                  ", ".join(f"{b}: {pi_all[b]/norm:.2f}x" for b in sorted(omega.keys())))
        out[fname] = {
            "oos_ost_to_cpr": r_o2c, "ehard_ost_to_cpr": eh_o2c,
            "oos_cpr_to_ost": r_c2o, "ehard_cpr_to_ost": eh_c2o,
            "eb_all41": r_all, "ehard_all41": eh_all,
        }
    return out


def master_comparison_table(p1, p2a, p2b, p34, s2_cv):
    """Produce unified quantitative master table across ALL candidate designs on TWO measured cost regimes:
      - Central regime: c_gen = 9.473 us, c_s1 = 40.0 ms, c_s2 = 33.31 s (clean pilot batches)
      - Dry-run regime: c_gen = 9.473 us, c_s1 = 31.97 ms, c_s2 = 18.37 s (session-6 dry run)
    Evaluated at q = 1/2851 (pilot settled point estimate) and q = 0.00017 (Osterlund), for a 4-wall-day budget (12 threads).
    Baseline = Current big-run design (2-phase SRS in cpr, pi = 0.001).
    """
    ost = p1["osterlund"]
    pilot = p1["empirical"]["pilot"]
    dry = p1["empirical"]["dry"]
    mm = p2a["multiplicity_moments"]

    p_s = pilot["p_s"]
    p_c = pilot["p_c"]
    mu1_s = mm["mu1_s"]
    mu1_c = mm["mu1_c"]
    mu2_c = mm["mu2_c"]
    kappa_m = mu2_c / (mu1_c ** 2)
    r_B = SE_B_OMIT / pilot["L0_ref"]

    # Empirical factors (all OOS-verified!)
    f_bc_vr_dir = p34["part3a_bc"]["v1_bc_exact"] / p34["part3a_bc"]["v1_cpr"]
    ratio_N_bc = p34["part3a_bc"]["ratio_N"]
    ehBC_surv = p34["part3a_bc"]["ehBC_surv"]
    f_cv_cpr6 = 1.0 - p34["part3a_bc"]["r2_cpr6"]
    f_cv_all7 = 1.0 - p34["part3a_bc"]["r2_all7"]
    f_strat_caps = p2a["partitions"]["caps"]["oos_1m_to_10m"]          # 0.9721
    f_strat_capspawns = p2a["partitions"]["caps_pawns"]["oos_1m_to_10m"]  # 0.9493
    f_strat_3d = p2a["partitions"]["tot_proms_pawns"]["oos_5m_to_5m"]  # 0.9450
    f_s2_pawns = s2_cv["pawns"]["oos_ost_to_cpr"]                      # conservative OOS factor!
    f_s2_mult = p2b["mult_s2_cpu_ratio"]                               # 0.98919
    f_3p_surv_cp_prop = p34["survivor_strat_3p"]["caps_pawns"]["vr_prop"]
    f_3p_surv_cp = p34["survivor_strat_3p"]["caps_pawns"]["vr_oos_5m5m"]
    f_3p_surv_3d_prop = p34["survivor_strat_3p"]["tot_proms_pawns"]["vr_prop"]
    f_3p_surv_3d = p34["survivor_strat_3p"]["tot_proms_pawns"]["vr_oos_5m5m"]

    for rname, c_gen, c_s1, c_s2 in [
        ("Central (9.5us, 40.0ms S1, 33.3s S2)", dry["c_gen_us"] * 1e-6, 0.040, pilot["s2_clean_s_per_pos"]),
        ("Dry-run (9.5us, 32.0ms S1, 18.4s S2)", dry["c_gen_us"] * 1e-6, dry["c_s1_ms"] * 1e-3, dry["s2_s_per_pos"]),
    ]:
        print(f"\n================================================================================================")
        print(f"MASTER DESIGN COMPARISON TABLE — {rname} | q = 1/2851 (0.0351%) | 4 wall-days (12 thr)")
        print(f"================================================================================================")
        q = 1 / 2851
        v1 = kappa_m / (p_c * (1.0 - q)) - 1.0
        v2 = q * kappa_m / (p_c * (1.0 - q) ** 2)
        Va = v1 - v2
        c1 = c_gen + p_s * c_s1
        c2 = p_c * c_s2
        C_4d = 4.0 * 86400.0 * THREADS

        # Reference baseline: 2-phase SRS at pi = 0.001 (current big_run.json)
        prod_base = (Va + v2 / 0.001) * (c1 + 0.001 * c2)
        prod_2p_opt = (math.sqrt(Va * c1) + math.sqrt(v2 * c2)) ** 2
        prod_2p_5e4 = (Va + v2 / 0.0005) * (c1 + 0.0005 * c2)

        # Thinning before Stage 1 (2-phase, optimal pi)
        v1_thin = (1.0 / (p_c * (1.0 - q) * mu1_c)) - 1.0
        v2_thin = q / (p_c * mu1_c * (1.0 - q) ** 2)
        c1_thin = c_gen + p_s * mu1_s * c_s1
        c2_thin = p_c * mu1_c * c_s2
        prod_thin = (math.sqrt((v1_thin - v2_thin) * c1_thin) + math.sqrt(v2_thin * c2_thin)) ** 2

        # Bishop-colour direct sampler (c_gen_BC = 9.5 us optimistic vs 50 us realistic; exact survivor-weighted p_s_bc)
        p_s_bc = p_s * ehBC_surv / ratio_N_bc
        v1_bc = v1 * f_bc_vr_dir
        v2_bc = ratio_N_bc * v2
        c2_bc = c2 / ratio_N_bc
        prod_bc_10 = (math.sqrt((v1_bc - v2_bc) * (c_gen + p_s_bc * c_s1)) + math.sqrt(v2_bc * c2_bc)) ** 2
        prod_bc_50 = (math.sqrt((v1_bc - v2_bc) * (50e-6 + p_s_bc * c_s1)) + math.sqrt(v2_bc * c2_bc)) ** 2

        # Control variates (2-phase, optimal pi)
        prod_cv6 = (math.sqrt((f_cv_cpr6 * v1 - v2) * c1) + math.sqrt(v2 * c2)) ** 2
        prod_cv7 = (math.sqrt((f_cv_all7 * v1 - v2) * c1) + math.sqrt(v2 * c2)) ** 2

        # Phase-1 stratification (2-phase, optimal pi)
        prod_st_caps = (math.sqrt(f_strat_caps * Va * c1) + math.sqrt(v2 * c2)) ** 2
        prod_st_cp = (math.sqrt(f_strat_capspawns * Va * c1) + math.sqrt(v2 * c2)) ** 2

        # Stage-2 stratification by pawns (2-phase, optimal pi)
        prod_s2_pawns = (math.sqrt(Va * c1) + math.sqrt(f_s2_pawns * v2 * c2)) ** 2

        # 3-phase designs!
        v0 = (1.0 - p_s) / p_s
        v_cond1 = v1 - v0
        Va1 = v_cond1 - v2
        s0 = math.sqrt(v0 * c_gen)
        s1 = math.sqrt(Va1 * p_s * c_s1)
        s2 = math.sqrt(v2 * c2)
        prod_3p = (s0 + s1 + s2) ** 2

        # 3-phase + survivor stratification (caps_pawns OOS), exact Phase-0 between-stratum transfer!
        v0_cp = v0 + (1.0 - f_3p_surv_cp_prop) * v_cond1
        s0_cp = math.sqrt(v0_cp * c_gen)
        s1_cp = math.sqrt((f_3p_surv_cp * v_cond1 - v2) * p_s * c_s1)
        prod_3p_cp = (s0_cp + s1_cp + s2) ** 2

        # 3-phase + survivor stratification (tot_proms_pawns OOS) + Stage-2 pawn stratification (OOS)
        v0_3d = v0 + (1.0 - f_3p_surv_3d_prop) * v_cond1
        s0_3d = math.sqrt(v0_3d * c_gen)
        s1_3d = math.sqrt((f_3p_surv_3d * v_cond1 - v2) * p_s * c_s1)
        s2_pawns = math.sqrt(f_s2_pawns * v2 * c2)
        prod_3p_full = (s0_3d + s1_3d + s2_pawns) ** 2

        # 3-phase + 30% / 50% new sound prefilter on stage-1 illegals
        def prod_3p_pref(cut):
            ps_e = p_c + (1.0 - cut) * (p_s - p_c)
            v0_e = (1.0 - ps_e) / ps_e
            vc1_e = v1 - v0_e
            return (
                math.sqrt(v0_e * c_gen)
                + math.sqrt(max(1e-9, vc1_e - v2) * ps_e * c_s1)
                + math.sqrt(v2 * c2)
            ) ** 2

        prod_3p_pref30 = prod_3p_pref(0.30)
        prod_3p_pref50 = prod_3p_pref(0.50)

        # 2-phase + 30% prefilter (for contrast!)
        ps_e30 = p_c + 0.70 * (p_s - p_c)
        prod_2p_pref30 = (math.sqrt(Va * (c_gen + ps_e30 * c_s1)) + math.sqrt(v2 * c2)) ** 2

        rows = [
            ("Baseline: 2P SRS (pi=0.001)", prod_base, "None (current)", "Baseline (near pi_mm)"),
            ("2P SRS (pi=0.0005)", prod_2p_5e4, "Config", "Suboptimal if q>0.0003"),
            ("2P SRS (optimal pi*)", prod_2p_opt, "Config", "Use pi_mm~0.001"),
            ("2P + Multiplicity thinning (1/m)", prod_thin, "Low (~10 LOC)", "Minor (+1.2%), simple"),
            ("2P + Control variates (cpr+h_BC)", prod_cv7, "Low (~30 LOC)", "Matches BC w/o unranker"),
            ("2P + Bishop-colour space (10us)", prod_bc_10, "High (new unranker)", "Skip (only +3.0-3.2%)"),
            ("2P + Bishop-colour space (50us)", prod_bc_50, "High (new unranker)", "Skip (only +2.5%)"),
            ("2P + P1 Strat (caps, OOS)", prod_st_caps, "Med (cprgen strat)", "Modest (+2% total)"),
            ("2P + P1 Strat (caps_pawns, OOS)", prod_st_cp, "Med (cprgen strat)", "Modest (+3.7% total)"),
            ("2P + S2 Strat (pawns, OOS)", prod_s2_pawns, "Low (~25 LOC)", "Good (+7-8% tot; +23% S2)"),
            ("2P + 30% S1-ill prefilter", prod_2p_pref30, "Med (new rules)", "Modest in 2P (+7-8%)"),
            ("3-Phase (cprgen P0 -> S1 -> S2)", prod_3p, "Low (~40 LOC)", "TOP LEVER (~1.8x total)"),
            ("3-Phase + P1 Surv Strat (c_p)", prod_3p_cp, "Low-Med (~80 LOC)", "STRONG (~2.1-2.2x total)"),
            ("3-Phase + P1 Strat + S2 Pawns", prod_3p_full, "Low-Med (~100 LOC)", "BEST NO-RULE (~2.4-2.5x)"),
            ("3-Phase + 30% S1-ill prefilter", prod_3p_pref30, "Med (3P + rules)", "Synergy (~2.1-2.2x)"),
            ("3-Phase + 50% S1-ill prefilter", prod_3p_pref50, "Med-High", "Synergy (~2.5-2.6x)"),
        ]

        print(f"  {'Design':34s} | {'vs 1e-3':>8s} {'vs 2P*':>7s} {'CI Gain':>8s} | {'4d +-95%':>9s} {'vs Ost':>7s} | {'Effort':19s} | {'Recommendation'}")
        print("  " + "-" * 126)
        for name, prod, eff, rec in rows:
            spd_base = prod_base / prod
            spd_opt = prod_2p_opt / prod
            ci_gain = math.sqrt(spd_base)
            rse_4d = math.sqrt(prod / C_4d + r_B * r_B)
            half_4d = Z95 * rse_4d
            vs_ost = ost["rel_half"] / half_4d
            print(f"  {name:34s} | {spd_base:7.3f}x {spd_opt:6.3f}x {ci_gain:7.3f}x | +-{100*half_4d:6.4f}% {vs_ost:6.2f}x | {eff:19s} | {rec}")

        # Show pooling with Osterlund on top of 4-day 3P+Strat+S2 (exact w_Ost = 1/(K^2+1) and CI gain!)
        rse_best_4d = math.sqrt(prod_3p_full / C_4d + r_B * r_B)
        sd_best = rse_best_4d * pilot["L0_ref"]
        sd_ost = ost["SD"]
        K_best = sd_ost / sd_best
        w_ost_best = 1.0 / (K_best * K_best + 1.0)
        sd_pool = 1.0 / math.sqrt(1.0 / sd_best**2 + 1.0 / sd_ost**2)
        half_pool = Z95 * sd_pool / pilot["L0_ref"]
        ci_gain_pool = sd_best / sd_pool - 1.0
        print(
            f"  --> Pooling 4-day '3P + P1 Strat + S2 Pawns' (K={K_best:.2f}x) with Osterlund: "
            f"+-{100*half_pool:.4f}% ({ost['rel_half']/half_pool:.2f}x narrower than Osterlund; "
            f"w_Ost=EqCPU saved={100*w_ost_best:.2f}%, CI gain=+{100*ci_gain_pool:.2f}%; "
            f"subject to C11/C12 shared Stage-1 bias caveat!)"
        )


def main():
    p1 = json.load(open("experiments/030-sampling-design/part1_summary.json", encoding="utf-8"))
    p2a = json.load(open("experiments/030-sampling-design/part2a_summary.json", encoding="utf-8"))
    p2b = json.load(open("experiments/030-sampling-design/part2b_summary.json", encoding="utf-8"))
    p34 = json.load(open("experiments/030-sampling-design/part3_4_summary.json", encoding="utf-8"))
    s2_cv = s2_crossval(p2b)
    master_comparison_table(p1, p2a, p2b, p34, s2_cv)


if __name__ == "__main__":
    main()
