#!/usr/bin/env python3
"""
Exact integer reconciliation and full-space assembly for Milestone 2 (SPEC_R.md).
Reads exact integer outputs from:
  - out_ur_bc_head.txt
  - out_ur_local_head.txt
  - out_d1_bc.txt
  - out_d1_local.txt
  - out_d1_local_modea.txt
  - out_d1_r1_r2_case000.txt
Verifies every exact toggle, cross-file, S_0, Mode A, and per-square identity to
ZERO error (exact Python arbitrary-precision integers), writes:
  - m2_exact_counts.json (flat exact integer strings for M3 project_hybrid.py --m2-exact-json)
  - stdout summary (redirected to m2_reconciliation_output.txt)
"""

import json
from pathlib import Path

M2 = Path("experiments/044-hybrid-bound/m2_exact")


def parse_subcase_file(path: Path):
    data = {
        "sub": [],
        "agg18": {},
        "c000_sk": {},
        "fail_caps": {},
        "wtm_total": None,
        "wtm_other31": None,
        "grand_total": None,
        "elapsed": None,
    }
    for line in path.read_text(encoding="utf-8").splitlines():
        sp = line.split()
        if not sp:
            continue
        k = sp[0]
        if k == "SUBCASE":
            # SUBCASE TAG wc bc fp val
            data["sub"].append((sp[2], sp[3], int(sp[4]), int(sp[5])))
        elif k == "CASE18":
            data["agg18"][sp[2]] = int(sp[3])
        elif k == "WTM_TOTAL":
            data["wtm_total"] = int(sp[2])
        elif k == "WTM_OTHER31":
            data["wtm_other31"] = int(sp[2])
        elif k == "GRAND_TOTAL":
            data["grand_total"] = int(sp[2])
        elif k == "CASE000_SK":
            data["c000_sk"][sp[1]] = int(sp[2])
        elif k == "LOCAL_MODEA_FAIL_WTM":
            c = int(sp[1].split("=")[1])
            data["fail_caps"][c] = int(sp[2])
        elif k == "ELAPSED_SEC":
            data["elapsed"] = float(sp[1])
    assert data["wtm_total"] * 2 == data["grand_total"]
    assert sum(v for _, _, _, v in data["sub"]) == data["wtm_total"]
    assert sum(data["agg18"].values()) == data["wtm_total"]
    assert data["agg18"]["000"] + data["wtm_other31"] == data["wtm_total"]
    if data["c000_sk"]:
        assert sum(data["c000_sk"].values()) == data["agg18"]["000"]
    return data


def parse_case000_r1_r2(path: Path):
    data = {
        "r1_Sk": {},
        "r1_b2": None,
        "r1_wtm": None,
        "fail_caps": {},
        "fail_wtm_tot": None,
        "r2_wtm": None,
        "r2_Sk": {},
        "rep_r1": {},
        "rep_r2": {},
        "mirror_r1_ok": False,
        "mirror_modea_ok": 0,
        "elapsed": None,
    }
    for line in path.read_text(encoding="utf-8").splitlines():
        sp = line.split()
        if not sp:
            continue
        k = sp[0]
        if k == "MIRROR_CHECK_R1" and "PASS" in line:
            data["mirror_r1_ok"] = True
        elif k == "CASE000_R1_WTM_S":
            data["r1_Sk"][int(sp[1])] = int(sp[2])
        elif k == "CASE000_R1_WTM_B2":
            data["r1_b2"] = int(sp[1])
        elif k == "CASE000_R1_WTM":
            data["r1_wtm"] = int(sp[1])
        elif k == "CASE000_MODEA_FAIL":
            c = int(sp[1].split("=")[1])
            u_f = int(sp[2].split("=")[1])
            s1_f = int(sp[3].split("=")[1])
            s2_f = int(sp[4].split("=")[1])
            ex_f = int(sp[5].split("=")[1])
            data["fail_caps"][c] = {"U": u_f, "S1": s1_f, "S2": s2_f, "EXACT": ex_f}
            if "MIRROR_PASS" in line:
                data["mirror_modea_ok"] += 1
        elif k == "CASE000_MODEA_FAIL_WTM_TOT":
            data["fail_wtm_tot"] = int(sp[1])
        elif k == "CASE000_R2_WTM":
            data["r2_wtm"] = int(sp[1])
        elif k == "CASE000_R2_WTM_S":
            data["r2_Sk"][int(sp[1])] = int(sp[2])
        elif k == "REP_SK_R1":
            sq = sp[1]
            d = {}
            for tok in sp[2:]:
                tk, tv = tok.split("=")
                d[tk] = int(tv)
            data["rep_r1"][sq] = d
        elif k == "REP_SK_R2":
            sq = sp[1]
            d = {}
            for tok in sp[2:]:
                tk, tv = tok.split("=")
                d[tk] = int(tv)
            data["rep_r2"][sq] = d
        elif k == "ELAPSED_SEC":
            data["elapsed"] = float(sp[1])
    assert data["mirror_r1_ok"], "R1 mirror check failed!"
    assert data["mirror_modea_ok"] == 5, "Mode A mirror checks incomplete!"
    # Exact IE check for R1 and R2
    r1_ie = sum(((-1) ** k) * data["r1_Sk"][k] for k in range(9))
    assert r1_ie == data["r1_wtm"], "R1 exact IE mismatch!"
    assert data["r1_Sk"][0] - data["r1_Sk"][1] + data["r1_Sk"][2] == data["r1_b2"]
    assert sum(v["EXACT"] for v in data["fail_caps"].values()) == data["fail_wtm_tot"]
    assert data["r1_wtm"] - data["fail_wtm_tot"] == data["r2_wtm"]
    r2_ie = sum(((-1) ** k) * data["r2_Sk"][k] for k in range(9))
    assert r2_ie == data["r2_wtm"], "R2 exact IE mismatch!"
    return data


def main():
    ur_bc = parse_subcase_file(M2 / "out_ur_bc_head.txt")
    ur_loc = parse_subcase_file(M2 / "out_ur_local_head.txt")
    d1_bc = parse_subcase_file(M2 / "out_d1_bc.txt")
    d1_loc = parse_subcase_file(M2 / "out_d1_local.txt")
    d1_loc_ma = parse_subcase_file(M2 / "out_d1_local_modea.txt")
    c000 = parse_case000_r1_r2(M2 / "out_d1_r1_r2_case000.txt")

    # 1. Exact Toggle Reproduction Assertions
    C16_REF = 5277601197936340248908216947114238374379880006
    LOCAL033_REF = 2030499442804832780088023891810912606375283274
    C35_BONF2_REF = 1003885674753729960546325643446745282484163558  # 036 combine_and_verify_5b_output.txt:27
    TEN_45 = 10 ** 45

    assert ur_bc["grand_total"] == C16_REF, "C16 toggle mismatch!"
    assert ur_loc["grand_total"] == LOCAL033_REF, "033 local toggle mismatch!"

    # 2. Cross-File Exact Integer Reconciliation Assertions
    assert c000["r1_Sk"][0] == d1_loc["agg18"]["000"], "S_0(R1 case000) != D1_LOCAL case000!"
    assert c000["r2_Sk"][0] == d1_loc_ma["agg18"]["000"], "S_0(R2 case000) != D1_LOCAL_MODEA case000!"
    c000_u_fail = sum(v["U"] for v in c000["fail_caps"].values())
    assert d1_loc["agg18"]["000"] - c000_u_fail == d1_loc_ma["agg18"]["000"], "Mode A case000 U_fail sum mismatch!"
    for sq, d in c000["rep_r1"].items():
        assert d["U"] == d1_loc["c000_sk"][sq], f"REP_SK {sq} U mismatch vs D1_LOCAL!"

    # 3. Assemble Full 32-Subcase Exact Counts for R_1 and R_2
    r1_wtm = c000["r1_wtm"] + d1_loc["wtm_other31"]
    r1_total = 2 * r1_wtm
    r2_wtm = c000["r2_wtm"] + d1_loc_ma["wtm_other31"]
    r2_total = 2 * r2_wtm

    # Strict nesting & milestone target checks
    assert r2_total < TEN_45, f"|R_2| = {r2_total} not < 10^45!"
    assert r2_total < C35_BONF2_REF, f"|R_2| = {r2_total} not < C35 1.003886e45!"
    assert r2_total < r1_total < d1_loc_ma["grand_total"] < d1_loc["grand_total"] < d1_bc["grand_total"] < C16_REF

    # Write flat JSON for M3 estimator
    counts_json = {
        "UR_BC_HEAD": str(ur_bc["grand_total"]),
        "UR_LOCAL_HEAD": str(ur_loc["grand_total"]),
        "R_BC": str(d1_bc["grand_total"]),
        "R_0": str(d1_loc["grand_total"]),
        "R_0A": str(d1_loc_ma["grand_total"]),
        "R_1": str(r1_total),
        "R_2": str(r2_total),
        "R_0_CASE000": str(2 * d1_loc["agg18"]["000"]),
        "R_0A_CASE000": str(2 * d1_loc_ma["agg18"]["000"]),
        "R_1_CASE000": str(2 * c000["r1_wtm"]),
        "R_2_CASE000": str(2 * c000["r2_wtm"]),
    }
    (M2 / "m2_exact_counts.json").write_text(json.dumps(counts_json, indent=2) + "\n", encoding="utf-8")

    # Print full exact reconciliation report
    print("=== MILESTONE 2 EXACT INTEGER RECONCILIATION (ALL CHECKS PASS, 0-DIGIT ERROR) ===")
    print()
    print("1. TOGGLE-OFF BASELINE REPRODUCTIONS (COMPUTED, EXACT):")
    print(f"   UR_BC_HEAD    = {ur_bc['grand_total']}  (== C16 5277601197936340248908216947114238374379880006, EXACT)")
    print(f"   UR_LOCAL_HEAD = {ur_loc['grand_total']}  (== 033 2030499442804832780088023891810912606375283274, EXACT)")
    print()
    print("2. EXACT EXPLICIT MULTIPLICITY-1 D1 POSITION SETS (ZERO BONFERRONI, COMPUTED):")
    rows = [
        ("R_BC (D1 BC, m=1)",         d1_bc["wtm_total"],     d1_bc["grand_total"]),
        ("R_0  (D1 local, m=1)",      d1_loc["wtm_total"],    d1_loc["grand_total"]),
        ("R_0A (D1 local+ModeA)",     d1_loc_ma["wtm_total"], d1_loc_ma["grand_total"]),
        ("R_1  (D1 exact NTM)",       r1_wtm,                 r1_total),
        ("R_2  (D1 exact NTM+ModeA)", r2_wtm,                 r2_total),
    ]
    for name, wtm, tot in rows:
        vs_local = (tot / LOCAL033_REF - 1.0) * 100.0
        vs_c35 = (tot / C35_BONF2_REF - 1.0) * 100.0
        print(f"   {name:<26s} | WTM = {wtm}")
        print(f"   {'':26s} | |R| = {tot}  ({tot:.6e} | vs 033 local: {vs_local:+6.2f}% | vs C35 Bonf-2: {vs_c35:+6.2f}%)")
    print()
    print("3. CROSS-FILE & ALGEBRAIC RECONCILIATION CHECKS:")
    print(f"   [PASS] S_0(R_1 case000) == CASE18 D1_LOCAL 000        = {c000['r1_Sk'][0]}")
    print(f"   [PASS] S_0(R_2 case000) == CASE18 D1_LOCAL_MODEA 000  = {c000['r2_Sk'][0]}")
    print(f"   [PASS] D1_LOCAL 000 - sum(U_fail caps=1..5) == D1_LOCAL_MODEA 000 (U_fail_sum = {c000_u_fail})")
    print(f"   [PASS] All 7 representative squares (a1,b2,a4,d4,d7,a8,d8) REP_SK_R1 U == D1_LOCAL CASE000_SK")
    print(f"   [PASS] Direct right-half mirror checks h1==a1 & e4==d4 passed for R_1 and ALL caps=1..5 Mode A")
    print(f"   [PASS] |R_2| < 10^45 (margin = {TEN_45 - r2_total} = {(TEN_45 - r2_total)/TEN_45*100:.3f}%)")
    print(f"   [PASS] |R_2| < C35 Bonf-2 1.003886e45 (margin = {C35_BONF2_REF - r2_total} = {(C35_BONF2_REF - r2_total)/C35_BONF2_REF*100:.3f}%)")
    print()
    print("4. EXACT ALL-8-RAY INCLUSION-EXCLUSION ORDERS ON CASE 000 (WTM):")
    bonf2_overshoot_r1 = 2 * (c000["r1_b2"] - c000["r1_wtm"])
    for k in range(9):
        print(f"   S_{k}: R_1_WTM = {c000['r1_Sk'][k]:>46d} | R_2_WTM = {c000['r2_Sk'][k]:>46d}")
    print(f"   Bonf-2 (case000, 2xWTM) R_1 = {2 * c000['r1_b2']}  (exact overshoot eliminated = {bonf2_overshoot_r1} = {bonf2_overshoot_r1:.6e})")
    print()
    print("5. EXACT ACCEPTANCE PROBABILITIES FOR MILESTONE 3 UNIFORM DP-WALK SAMPLER:")
    p_acc_r2 = r2_total / d1_loc_ma["grand_total"]
    p_acc_r1 = r1_total / d1_loc["grand_total"]
    print(f"   p_acc(R_2 | R_0A) = |R_2| / |R_0A| = {p_acc_r2:.8f} ({1.0/p_acc_r2:.6f} proposals/draw)")
    print(f"   p_acc(R_1 | R_0)  = |R_1| / |R_0|  = {p_acc_r1:.8f} ({1.0/p_acc_r1:.6f} proposals/draw)")
    print(f"   D1 multiplicity collapse |R_BC|/|UR_BC| = {d1_bc['grand_total']/C16_REF:.6f} ({(1 - d1_bc['grand_total']/C16_REF)*100:.3f}% removed)")
    print(f"   D1 multiplicity collapse |R_0|/|UR_LOC| = {d1_loc['grand_total']/LOCAL033_REF:.6f} ({(1 - d1_loc['grand_total']/LOCAL033_REF)*100:.3f}% removed)")
    print()
    print("6. EXACT 18-CASE BREAKDOWN OF R_1 AND R_2 (WTM):")
    print(f"   {'CASE':<6s} {'R_1_WTM':>46s} {'R_2_WTM':>46s}")
    for key in sorted(d1_loc["agg18"].keys()):
        v1 = c000["r1_wtm"] if key == "000" else d1_loc["agg18"][key]
        v2 = c000["r2_wtm"] if key == "000" else d1_loc_ma["agg18"][key]
        print(f"   {key:<6s} {v1:>46d} {v2:>46d}")
    print()
    print("7. MODE A FAILURE BREAKDOWN BY CAPTURE COUNT (WTM):")
    for c in range(1, 6):
        tot_loc_f = d1_loc_ma["fail_caps"][c]
        c000_uf = c000["fail_caps"][c]["U"]
        o31_f = tot_loc_f - c000_uf
        c000_exf = c000["fail_caps"][c]["EXACT"]
        print(f"   caps={c}: local_fail_tot={tot_loc_f} | case000_U_fail={c000_uf} | other31_fail={o31_f} | case000_Kfar0_fail={c000_exf}")
    print()
    print(f"Saved flat exact JSON: {M2 / 'm2_exact_counts.json'}")


if __name__ == "__main__":
    main()
