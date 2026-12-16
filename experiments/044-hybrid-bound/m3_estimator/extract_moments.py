"""Milestone 3 (experiments/044-hybrid-bound/m3_estimator):
Extract exact empirical moments from saved read-only datasets:
  1. D:\\tools\\runs\\pilot1e7 (100 chunks, 10^7 draws; strictly read-only)
  2. experiments/013-illegality-causes/feat1m.tsv.gz + sortedRnd1mFENs + Texel.out.94903
  3. experiments/029-sound-prefilters/bench_stage1_1500.tsv + eval_pilot_10chunks.txt
  4. experiments/030-sampling-design/part1_summary.json

FORBIDDEN: Never reads or touches D:\\tools\\runs\\big9e8.
Usage: D:\\tools\\venv\\Scripts\\python.exe -B -I extract_moments.py
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import math
import os
from fractions import Fraction
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
OUT_DIR = REPO / "experiments" / "044-hybrid-bound" / "m3_estimator"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
FEAT1M_GZ = REPO / "experiments" / "013-illegality-causes" / "feat1m.tsv.gz"
FENS1M = REPO / "external" / "ChessPositionRanking" / "sortedRnd1mFENs"
TEXEL1M = REPO / "external" / "ChessPositionRanking" / "Texel.out.94903"
BENCH029 = REPO / "experiments" / "029-sound-prefilters" / "bench_stage1_1500.tsv"
PART1_030 = REPO / "experiments" / "030-sampling-design" / "part1_summary.json"

N_CPR = 8726713169886222032347729969256422370854716254
N_HEAD = 8727878536878208144190883427864082859392620550
N_BC_HEAD = 5277601197936340248908216947114238374379880006
N_LOCAL_HEAD = 2030499442804832780088023891810912606375283274
N_C35_HEAD = 1003885674753729960546325643446745282484163558
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38
Z_95 = 1.959964


def extract_pilot1e7() -> dict:
    done_files = sorted(glob.glob(str(PILOT_DIR / "s1" / "c*.done.json")))
    assert len(done_files) == 100, f"expected 100 chunks, got {len(done_files)}"

    n_draws = 0
    n_surv = 0
    n_cand = 0
    gen_sec = 0.0
    s1_sec = 0.0
    cand_m_cpr: dict[int, int] = collections.Counter()
    cand_m_full: dict[int, int] = collections.Counter()
    rules: dict[str, int] = collections.Counter()

    for p in done_files:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        n_draws += int(d["draws"])
        n_surv += int(d["survivors"])
        n_cand += int(d["candidates"])
        gen_sec += float(d["gen"]["seconds"])
        s1_sec += float(d["s1_thread_seconds"])
        for m, c in d["m_cpr_hist"].items():
            cand_m_cpr[int(m)] += int(c)
        for m, c in d["m_full_hist"].items():
            cand_m_full[int(m)] += int(c)
        for k, v in d["gen"].items():
            if k.startswith("rule_"):
                rules[k[5:]] += int(v)

    # Read survivor multiplicities from gen/c*.surv.tsv (col 3 = m_full, col 4 = m_cpr)
    surv_m_cpr: dict[int, int] = collections.Counter()
    surv_files = sorted(glob.glob(str(PILOT_DIR / "gen" / "c*.surv.tsv")))
    assert len(surv_files) == 100, f"expected 100 surv.tsv, got {len(surv_files)}"
    surv_rows_total = 0
    for p in surv_files:
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                parts = line.rstrip("\r\n").split("\t")
                m_cpr = int(parts[4])
                surv_m_cpr[m_cpr] += 1
                surv_rows_total += 1
    assert surv_rows_total == n_surv, (surv_rows_total, n_surv)

    # Exact Fraction moments on survivors and candidates
    S1_surv = sum(Fraction(c, m) for m, c in surv_m_cpr.items())
    S2_surv = sum(Fraction(c, m * m) for m, c in surv_m_cpr.items())
    A1_cand = sum(Fraction(c, m) for m, c in cand_m_cpr.items())
    A2_cand = sum(Fraction(c, m * m) for m, c in cand_m_cpr.items())

    # Exact multiplicity-conditional Stage-1 pass rate theta(m)
    theta_by_m = {}
    for m in sorted(surv_m_cpr):
        sc = surv_m_cpr[m]
        cc = cand_m_cpr.get(m, 0)
        theta_by_m[str(m)] = {"surv": sc, "cand": cc, "theta": cc / sc}

    mu1_s = float(S1_surv / n_surv)
    mu2_s = float(S2_surv / n_surv)
    kappa_s = mu2_s / (mu1_s * mu1_s)

    mu1_c = float(A1_cand / n_cand)
    mu2_c = float(A2_cand / n_cand)
    kappa_c = mu2_c / (mu1_c * mu1_c)

    # Settled C23 pilot (2850 legal, 1 illegal pos #13 with m_cpr=3, 0 unknown)
    pi = Fraction("0.005")
    I1 = Fraction(1, 3)
    I2 = Fraction(1, 9)
    T_set = A1_cand - I1 / pi
    Q_set = A2_cand - I2 / pi
    Ez = T_set / n_draws
    Ez2 = Q_set / n_draws
    s2z = (Q_set - T_set * T_set / n_draws) / (n_draws - 1)
    var1 = float(Fraction(N_CPR) ** 2 * s2z / n_draws)
    var2 = float((Fraction(N_CPR, n_draws) ** 2) * (1 - pi) / (pi * pi) * I2)
    L_set = float(Fraction(N_CPR, n_draws) * T_set) + B_OMIT
    se_set = math.sqrt(var1 + var2 + SE_B_OMIT * SE_B_OMIT)
    rel_var_draw = float(s2z / (Ez * Ez))

    # Stage-2 selected histogram
    sel_m_cpr: dict[int, int] = collections.Counter()
    with open(PILOT_DIR / "s2" / "selected.tsv", "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            parts = line.rstrip("\r\n").split("\t")
            sel_m_cpr[int(parts[3])] += 1
    n_s2 = sum(sel_m_cpr.values())

    return {
        "n_draws": n_draws,
        "n_surv": n_surv,
        "n_cand": n_cand,
        "p_s": n_surv / n_draws,
        "p_c": n_cand / n_draws,
        "theta": n_cand / n_surv,
        "p_s_distinct_mass": float(S1_surv / n_draws),
        "p_c_distinct_mass": float(A1_cand / n_draws),
        "surv_distinct_est": float(Fraction(N_CPR, n_draws) * S1_surv),
        "cand_distinct_est": float(Fraction(N_CPR, n_draws) * A1_cand),
        "mu1_s": mu1_s,
        "mu2_s": mu2_s,
        "kappa_m_s": kappa_s,
        "mean_mult_s": 1.0 / mu1_s,
        "mu1_c": mu1_c,
        "mu2_c": mu2_c,
        "kappa_m_c": kappa_c,
        "mean_mult_c": 1.0 / mu1_c,
        "theta_by_m": theta_by_m,
        "surv_m_hist": {str(k): v for k, v in sorted(surv_m_cpr.items())},
        "cand_m_hist": {str(k): v for k, v in sorted(cand_m_cpr.items())},
        "s2_n": n_s2,
        "q2_unw": 1.0 / n_s2,
        "q2_w": float((I1 / pi) / A1_cand),
        "q2_w2": float((I2 / pi) / A2_cand),
        "settled_L": L_set,
        "settled_SE": se_set,
        "settled_SE_p1": math.sqrt(var1),
        "settled_SE_p2": math.sqrt(var2),
        "settled_rel_var_draw": rel_var_draw,
        "gen_sec": gen_sec,
        "s1_sec": s1_sec,
        "rule_first_match": dict(rules),
    }


def extract_tromp_1m() -> dict:
    # Load Texel.out.94903 verdicts keyed by 6-field FEN
    texel: dict[str, str] = {}
    with open(TEXEL1M, "r", encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) < 7:
                continue
            fen6 = " ".join(p[:6])
            verdict = p[6]
            if verdict == "legal:":
                reason = "legal"
            else:
                reason = "texel:" + " ".join(p[7:10]).split(":")[0]
            texel[fen6] = reason

    fens = []
    with open(FENS1M, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s:
                fens.append(s.split("\t")[0].strip())
    assert len(fens) == 1_000_000, len(fens)

    # Nested superset buckets (urposition count, sum 1/m, sum 1/m^2)
    stages = [
        "S0_cpr_all",
        "S1_BC",
        "S2_BC_adjK",
        "S3_local_033",
        "S4_ntm_free",
        "S5_ntm_tm3_free",
        "S6_all_static",
        "S7_texel_S1_cand",
        "S8_legal",
    ]
    acc = {s: [0, 0.0, 0.0] for s in stages}
    # Also track static-survivor Stage-1 rejection reasons (both raw count & 1/m weight)
    s6_reasons_raw: dict[str, int] = collections.Counter()
    s6_reasons_w: dict[str, float] = collections.defaultdict(float)
    s6_reasons_w2: dict[str, float] = collections.defaultdict(float)

    # Also track per-rule counts inside S3_local_033 and S4_ntm_free
    local_extra = collections.Counter()
    ntm_free_extra = collections.Counter()

    with gzip.open(FEAT1M_GZ, "rt", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        H = {h: i for i, h in enumerate(header)}
        i_mult = H["mult"]
        i_tromp = H["tromp"]
        i_adjK = H["adjK"]
        i_ntmChk = H["ntmChk"]
        i_ntmPN = H["ntmChkPN"]
        i_ntmAdj = H["ntmChkAdj"]
        i_ntmFar = H["ntmChkFar"]
        i_tm3 = H["tm3"]
        i_tdbl = H["trompDbl"]
        i_epBad = H["epBad"]
        i_corB = H["cornerB"]
        i_budC = H["budColour"]
        i_budT = H["budTrapped"]
        i_pCap = H["pawnCap"]
        i_ret1 = H["retro1"]

        n_rows = 0
        for row_line, fen in zip(f, fens):
            r = row_line.rstrip("\n").split("\t")
            n_rows += 1
            m = int(r[i_mult])
            w = 1.0 / m
            w2 = w * w

            tr = r[i_tromp]
            if tr.startswith("Illegal"):
                st = "static"
            else:
                st = texel[fen]

            adjK = int(r[i_adjK]) == 1
            ntmChk = int(r[i_ntmChk]) == 1
            ntmLoc = (int(r[i_ntmPN]) == 1) or (int(r[i_ntmAdj]) == 1)
            ntmFar = int(r[i_ntmFar]) == 1
            tm3 = int(r[i_tm3]) == 1
            tdbl = int(r[i_tdbl]) == 1
            epBad = int(r[i_epBad]) == 1
            corB = int(r[i_corB]) == 1
            budC = int(r[i_budC]) == 1
            budT = int(r[i_budT]) == 1
            pCap = int(r[i_pCap]) == 1
            ret1 = int(r[i_ret1]) == 1

            is_legal = (st == "legal")
            is_s1_cand = (st == "legal") or (st == "texel:manual")

            def add(name: str):
                a = acc[name]
                a[0] += 1
                a[1] += w
                a[2] += w2

            add("S0_cpr_all")
            if not budC:
                add("S1_BC")
                if not adjK:
                    add("S2_BC_adjK")
                    if not ntmLoc:
                        add("S3_local_033")
                        if ntmFar:
                            local_extra["ntmFar"] += 1
                        if tm3:
                            local_extra["tm3"] += 1
                        if budT:
                            local_extra["budTrapped_only"] += 1
                        if pCap:
                            local_extra["pawnCap"] += 1
                        if not ntmChk:
                            add("S4_ntm_free")
                            if tm3:
                                ntm_free_extra["tm3"] += 1
                            if tdbl:
                                ntm_free_extra["trompDbl"] += 1
                            if budT:
                                ntm_free_extra["budTrapped_only"] += 1
                            if pCap:
                                ntm_free_extra["pawnCap"] += 1
                            if corB:
                                ntm_free_extra["cornerB"] += 1
                            if epBad:
                                ntm_free_extra["epBad"] += 1
                            if ret1:
                                ntm_free_extra["retro1"] += 1
                            if not tm3:
                                add("S5_ntm_tm3_free")
                                if not (tdbl or epBad or corB or budT or pCap or ret1):
                                    add("S6_all_static")
                                    s6_reasons_raw[st] += 1
                                    s6_reasons_w[st] += w
                                    s6_reasons_w2[st] += w2
                                    if is_s1_cand:
                                        add("S7_texel_S1_cand")
                                        if is_legal:
                                            add("S8_legal")
        assert n_rows == 1_000_000, n_rows

    # Compute summary metrics for each nested stage
    w_legal = acc["S8_legal"][1]
    w2_legal = acc["S8_legal"][2]
    n_legal = acc["S8_legal"][0]
    summary = {}
    for s in stages:
        cnt, sw, sw2 = acc[s]
        mu1 = sw / cnt
        mu2 = sw2 / cnt
        kappa = mu2 / (mu1 * mu1)
        # Estimated urposition size and distinct D1 size
        urpos_est = N_CPR * (cnt / 1_000_000.0)
        d1_est = N_CPR * (sw / 1_000_000.0)
        # If sampling from THIS distinct D1 set (m=1):
        p_L_d1 = w_legal / sw
        q_R_d1 = 1.0 - p_L_d1
        v_R_d1 = q_R_d1 / p_L_d1
        # If sampling from THIS urposition set (using cpr multiplicities as proxy):
        p_L_ur = n_legal / cnt
        # Relative variance of HT 1/m draw inside this urposition set:
        # E[Z] = w_legal / cnt, E[Z^2] = w2_legal / cnt
        ez = w_legal / cnt
        ez2 = w2_legal / cnt
        v_R_ur = (ez2 / (ez * ez)) - 1.0
        summary[s] = {
            "raw_count_1m": cnt,
            "sum_inv_m": sw,
            "sum_inv_m2": sw2,
            "urpos_est": urpos_est,
            "d1_est": d1_est,
            "mean_mult": cnt / sw,
            "mult_inflation_pct": (cnt / sw - 1.0) * 100.0,
            "mu1": mu1,
            "mu2": mu2,
            "kappa_m": kappa,
            "p_L_d1": p_L_d1,
            "q_R_d1": q_R_d1,
            "v_R_d1": v_R_d1,
            "p_L_ur": p_L_ur,
            "v_R_ur": v_R_ur,
        }

    reasons_out = {}
    s6_raw_tot = acc["S6_all_static"][0]
    s6_w_tot = acc["S6_all_static"][1]
    for k, v in sorted(s6_reasons_raw.items(), key=lambda kv: -kv[1]):
        reasons_out[k] = {
            "raw_count": v,
            "raw_share_of_s6": v / s6_raw_tot,
            "raw_share_of_1m": v / 1_000_000.0,
            "d1_weight": s6_reasons_w[k],
            "d1_share_of_s6": s6_reasons_w[k] / s6_w_tot,
            "d1_est": N_CPR * (s6_reasons_w[k] / 1_000_000.0),
            "mean_mult": v / s6_reasons_w[k],
        }

    return {
        "nested_ladder": summary,
        "s6_reasons": reasons_out,
        "local_extra_counts": dict(local_extra),
        "ntm_free_extra_counts": dict(ntm_free_extra),
    }


def extract_029_bench() -> dict:
    rows = []
    with open(BENCH029, "r", encoding="utf-8") as f:
        hdr = f.readline().rstrip("\r\n").split("\t")
        H = {h: i for i, h in enumerate(hdr)}
        for line in f:
            if not line.strip():
                continue
            r = line.rstrip("\r\n").split("\t")
            rows.append({
                "s1_status": r[H["s1_status"]],
                "s1_reason": r[H["s1_reason"]],
                "texel_ms": float(r[H["texel_ms"]]),
                "pf_us": float(r[H["pf_us"]]),
                "f_N1": int(r[H["f_N1"]]),
                "f_N2": int(r[H["f_N2"]]),
                "f_N3a": int(r[H["f_N3a"]]),
                "f_N3b": int(r[H["f_N3b"]]),
                "f_N4a": int(r[H["f_N4a"]]),
                "f_union": int(r[H["f_union"]]),
            })
    n = len(rows)
    assert n == 1500, n
    tot_ms = sum(r["texel_ms"] for r in rows)
    mean_all_ms = tot_ms / n
    mean_pf_us = sum(r["pf_us"] for r in rows) / n

    pass_full = [r for r in rows if r["f_union"] == 0]
    rej_full = [r for r in rows if r["f_union"] == 1]
    pass_k1 = [r for r in rows if (r["f_N1"] or r["f_N2"] or r["f_N3a"] or r["f_N4a"]) == 0]
    unk_rows = [r for r in rows if r["s1_status"] == "unknown"]
    ill_rows = [r for r in rows if r["s1_status"] == "illegal"]

    # From eval_pilot_10chunks.txt (83,053 pilot survivors chunks 0..9):
    eval10 = {
        "n_surv": 83053,
        "n_s1_ill": 26732,
        "n_s1_unk": 56321,
        "n_pf_rej": 24916,
        "n_pf_pass": 58137,
        "pf_rej_share_of_surv": 24916 / 83053,
        "pf_rej_share_of_s1_ill": 24916 / 26732,
        "theta_before_pf": 56321 / 83053,
        "theta_after_pf": 56321 / 58137,
        "pf_us_per_surv_full": 251.73,  # N4b_RETRO_FULL from eval_pilot_10chunks.txt line 26
        "pf_us_per_surv_k1_approx": 1.21 + 32.77 + 21.95 + 20.46,  # conservative sum without short-circuit
    }

    mean_pass_full_ms = sum(r["texel_ms"] for r in pass_full) / len(pass_full)
    mean_rej_full_ms = sum(r["texel_ms"] for r in rej_full) / len(rej_full)
    mean_pass_k1_ms = sum(r["texel_ms"] for r in pass_k1) / len(pass_k1)
    mean_unk_ms = sum(r["texel_ms"] for r in unk_rows) / len(unk_rows)
    mean_ill_ms = sum(r["texel_ms"] for r in ill_rows) / len(ill_rows)

    return {
        "n_bench": n,
        "mean_all_ms": mean_all_ms,
        "mean_pf_us": mean_pf_us,
        "n_pass_full": len(pass_full),
        "n_rej_full": len(rej_full),
        "mean_pass_full_ms": mean_pass_full_ms,
        "mean_rej_full_ms": mean_rej_full_ms,
        "time_ratio_pass_full_vs_all": mean_pass_full_ms / mean_all_ms,
        "raw_time_saved_full": sum(r["texel_ms"] for r in rej_full) / tot_ms,
        "n_pass_k1": len(pass_k1),
        "mean_pass_k1_ms": mean_pass_k1_ms,
        "time_ratio_pass_k1_vs_all": mean_pass_k1_ms / mean_all_ms,
        "mean_unk_ms": mean_unk_ms,
        "mean_ill_ms": mean_ill_ms,
        "eval_pilot_10chunks": eval10,
    }


def main() -> None:
    pilot = extract_pilot1e7()
    tromp1m = extract_tromp_1m()
    bench029 = extract_029_bench()
    part1_030 = json.loads(PART1_030.read_text(encoding="utf-8"))

    out = {
        "pilot1e7": pilot,
        "tromp1m": tromp1m,
        "bench029": bench029,
        "part1_030_osterlund": part1_030["osterlund"],
        "part1_030_dry": part1_030["empirical"]["dry"],
    }
    (OUT_DIR / "empirical_moments.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print("=== MILESTONE 3 EMPIRICAL MOMENT EXTRACTION (COMPUTED, READ-ONLY) ===")
    print()
    print("1. PILOT 1e7 (10,000,000 cprgen draws; settled C23: 2,850 legal, 1 illegal #13 m=3, 0 unknown)")
    print(f"   draws={pilot['n_draws']:,}  surv={pilot['n_surv']:,} (p_s={pilot['p_s']:.7f})  "
          f"cand={pilot['n_cand']:,} (p_c={pilot['p_c']:.7f})  theta={pilot['theta']:.6f}")
    print(f"   Survivors:  mu1_s={pilot['mu1_s']:.6f}  mu2_s={pilot['mu2_s']:.6f}  "
          f"kappa_m_s={pilot['kappa_m_s']:.6f}  mean_mult={pilot['mean_mult_s']:.6f}  "
          f"distinct_est={pilot['surv_distinct_est']:.6e}")
    print(f"   Candidates: mu1_c={pilot['mu1_c']:.6f}  mu2_c={pilot['mu2_c']:.6f}  "
          f"kappa_m_c={pilot['kappa_m_c']:.6f}  mean_mult={pilot['mean_mult_c']:.6f}  "
          f"distinct_est={pilot['cand_distinct_est']:.6e}")
    print(f"   Settled C23 check: L={pilot['settled_L']:.6e}  SE={pilot['settled_SE']:.4e} "
          f"(P1={pilot['settled_SE_p1']:.4e}, P2={pilot['settled_SE_p2']:.4e})  "
          f"rel_var_draw={pilot['settled_rel_var_draw']:.4f}")
    print(f"   Stage-2 illegal rate: q2_unw={pilot['q2_unw']:.6f} (1/{pilot['s2_n']}), "
          f"q2_w={pilot['q2_w']:.6f}, q2_w2={pilot['q2_w2']:.6f}")
    print("   Conditional Stage-1 pass rate theta(m) by multiplicity m_cpr:")
    for m, d in pilot["theta_by_m"].items():
        print(f"     m={int(m):2d}: surv={d['surv']:7d}  cand={d['cand']:7d}  theta={d['theta']:.5f}")

    print()
    print("2. TROMP 1M NESTED SUPERSET LADDER (feat1m.tsv.gz + sortedRnd1mFENs + Texel.out.94903)")
    print(f"   {'Stage':<18s} {'Raw1M':>8s} {'Sum(1/m)':>10s} {'UrposEst':>11s} {'D1_Est':>11s} "
          f"{'m_bar':>7s} {'Infl%':>6s} {'kappa':>7s} {'p_L(D1)':>8s} {'q_R(D1)':>8s} {'v_R(D1)':>8s} {'v_R(Ur)':>8s}")
    for s, d in tromp1m["nested_ladder"].items():
        print(f"   {s:<18s} {d['raw_count_1m']:8d} {d['sum_inv_m']:10.2f} {d['urpos_est']:11.4e} {d['d1_est']:11.4e} "
              f"{d['mean_mult']:7.4f} {d['mult_inflation_pct']:5.2f}% {d['kappa_m']:7.4f} "
              f"{d['p_L_d1']:8.5f} {d['q_R_d1']:8.5f} {d['v_R_d1']:8.4f} {d['v_R_ur']:8.4f}")

    print()
    print("   Static-survivor (S6_all_static) Stage-1 outcome breakdown on Tromp 1M:")
    print(f"   {'Reason':<28s} {'RawCnt':>7s} {'Raw%S6':>8s} {'D1_Wt':>9s} {'D1%S6':>8s} {'D1_Est':>11s} {'m_bar':>7s}")
    for k, d in tromp1m["s6_reasons"].items():
        print(f"   {k:<28s} {d['raw_count']:7d} {100*d['raw_share_of_s6']:7.3f}% {d['d1_weight']:9.2f} "
              f"{100*d['d1_share_of_s6']:7.3f}% {d['d1_est']:11.4e} {d['mean_mult']:7.4f}")

    print()
    print("3. EXPERIMENT 029 N1-N4 PREFILTER & COMPLEXITY-LADDER ADJUSTMENTS (n=1,500 + chunks 0..9)")
    e10 = bench029["eval_pilot_10chunks"]
    print(f"   Pilot chunks 0..9 (n={e10['n_surv']:,}): pf_rej={e10['n_pf_rej']:,} ({100*e10['pf_rej_share_of_surv']:.2f}% of surv, "
          f"{100*e10['pf_rej_share_of_s1_ill']:.2f}% of S1-ill)")
    print(f"   theta_before_pf={e10['theta_before_pf']:.5f} -> theta_after_pf={e10['theta_after_pf']:.5f} "
          f"(q1 drops from {100*(1-e10['theta_before_pf']):.2f}% to {100*(1-e10['theta_after_pf']):.2f}%, "
          f"{(1-e10['theta_before_pf'])/(1-e10['theta_after_pf']):.2f}x smaller)")
    print(f"   Bench n=1,500: mean_all={bench029['mean_all_ms']:.3f} ms, mean_pass_full={bench029['mean_pass_full_ms']:.3f} ms "
          f"(ratio={bench029['time_ratio_pass_full_vs_all']:.4f}x), mean_rej_full={bench029['mean_rej_full_ms']:.3f} ms")
    print(f"   Bench n=1,500: mean_pass_k1={bench029['mean_pass_k1_ms']:.3f} ms "
          f"(ratio={bench029['time_ratio_pass_k1_vs_all']:.4f}x), mean_unk={bench029['mean_unk_ms']:.3f} ms, "
          f"mean_ill={bench029['mean_ill_ms']:.3f} ms")
    print(f"   Prefilter runtime: full={e10['pf_us_per_surv_full']:.2f} us/surv (83k), "
          f"{bench029['mean_pf_us']:.2f} us/surv (1.5k)")


if __name__ == "__main__":
    main()
