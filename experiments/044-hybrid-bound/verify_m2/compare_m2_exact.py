#!/usr/bin/env python3
"""
Automated Digit-for-Digit Clean-Room Reconciliation between:
  - @builder-exact's Milestone 2 outputs in `experiments/044-hybrid-bound/m2_exact/`
  - @verifier-exact's independent clean-room outputs in `experiments/044-hybrid-bound/verify_m2/`
    (both C++ Signed-IE / 45-state Mode-A / 3-Stage Outward 8-Ray engine AND Pure-Python arbitrary-precision int slices)

Asserts 0-digit discrepancy across EVERY headline count, WTM total, 32-subcase slice, 18-case aggregate,
64-square case-000 table, 8-ray inclusion-exclusion order S_0..S_8, Mode-A capture-failure slice caps=1..5,
representative per-square S_0..S_8 detail, and pure-Python reference slice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
M2_DIR = ROOT / "experiments" / "044-hybrid-bound" / "m2_exact"
V2_DIR = ROOT / "experiments" / "044-hybrid-bound" / "verify_m2"

C16_REF = 5277601197936340248908216947114238374379880006
LOCAL033_REF = 2030499442804832780088023891810912606375283274
BONF2_033_CASE000_WTM_REF = 615379325411670739477878738669963290944825104
C35_BONF2_REF = 1003885674753729960546325643446745282484163558
TEN_45 = 10 ** 45


def parse_builder_subcase_file(path: Path) -> dict:
    data = {
        "sub": {},
        "case18": {},
        "sk64": {},
        "fail_caps": {},
        "wtm_total": None,
        "wtm_other31": None,
        "grand_total": None,
    }
    for line in path.read_text(encoding="utf-8").splitlines():
        sp = line.split()
        if not sp:
            continue
        k = sp[0]
        if k == "SUBCASE":
            # SUBCASE TAG wc bc fp val
            fp_tag = "EP" if int(sp[4]) == 1 else "noEP"
            data["sub"][(sp[2], sp[3], fp_tag)] = int(sp[5])
        elif k == "CASE18":
            data["case18"][sp[2]] = int(sp[3])
        elif k == "CASE000_SK":
            data["sk64"][sp[1]] = int(sp[2])
        elif k == "LOCAL_MODEA_FAIL_WTM":
            c = int(sp[1].split("=")[1])
            data["fail_caps"][c] = int(sp[2])
        elif k == "WTM_TOTAL":
            data["wtm_total"] = int(sp[2])
        elif k == "WTM_OTHER31":
            data["wtm_other31"] = int(sp[2])
        elif k == "GRAND_TOTAL":
            data["grand_total"] = int(sp[2])
    return data


def parse_builder_case000_r1_r2(path: Path) -> dict:
    data = {
        "r1_Sk": {},
        "r1_b2": None,
        "r1_wtm": None,
        "r2_Sk": {},
        "r2_wtm": None,
        "fail_caps": {},
        "fail_wtm_tot": None,
        "rep_r1": {},
        "rep_r2": {},
    }
    for line in path.read_text(encoding="utf-8").splitlines():
        sp = line.split()
        if not sp:
            continue
        k = sp[0]
        if k == "CASE000_R1_WTM_S":
            data["r1_Sk"][int(sp[1])] = int(sp[2])
        elif k == "CASE000_R1_WTM_B2":
            data["r1_b2"] = int(sp[1])
        elif k == "CASE000_R1_WTM":
            data["r1_wtm"] = int(sp[1])
        elif k == "CASE000_R2_WTM_S":
            data["r2_Sk"][int(sp[1])] = int(sp[2])
        elif k == "CASE000_R2_WTM":
            data["r2_wtm"] = int(sp[1])
        elif k == "CASE000_MODEA_FAIL_WTM_TOT":
            data["fail_wtm_tot"] = int(sp[1])
        elif k == "CASE000_MODEA_FAIL":
            c = int(sp[1].split("=")[1])
            kv = dict(tok.split("=") for tok in sp[2:] if "=" in tok)
            data["fail_caps"][c] = {tk: int(tv) for tk, tv in kv.items()}
        elif k == "REP_SK_R1":
            sq = sp[1]
            data["rep_r1"][sq] = {tk: int(tv) for tk, tv in (tok.split("=") for tok in sp[2:])}
        elif k == "REP_SK_R2":
            sq = sp[1]
            data["rep_r2"][sq] = {tk: int(tv) for tk, tv in (tok.split("=") for tok in sp[2:])}
    return data


def parse_verifier_sections(paths: list[Path]) -> tuple[dict[str, dict], dict]:
    sections: dict[str, dict] = {}
    extras: dict = {
        "r1_Sk": {},
        "r2_Sk": {},
        "r1_c000_kfar0": None,
        "r2_c000_kfar0": None,
        "fail_c000_Sk": {c: {} for c in range(1, 6)},
        "fail_c000_kfar0": {},
        "r0_fail_cap": {},
        "detail_r1": {},
        "detail_r2": {},
        "urpos_8ray_Sk": {},
        "urpos_8ray_bonf2": None,
        "urpos_8ray_kfar0": None,
    }
    cur_sec = None
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("# === ") and s.endswith(" ==="):
                cur_sec = s[6:-4].strip()
                if cur_sec not in sections:
                    sections[cur_sec] = {
                        "sub": {},
                        "case18": {},
                        "sk64": {},
                        "wtm_total": None,
                        "grand_total": None,
                    }
                continue
            if s.startswith("#"):
                continue
            sp = s.split()
            k = sp[0]
            if k == "SUBCASE" and cur_sec is not None:
                sections[cur_sec]["sub"][(sp[1], sp[2], sp[3])] = int(sp[4])
            elif k == "CASE18" and cur_sec is not None:
                sections[cur_sec]["case18"][sp[1]] = int(sp[2])
            elif k == "SK" and sp[1] == "case000" and cur_sec is not None:
                sections[cur_sec]["sk64"][sp[2]] = int(sp[3])
            elif k == "WTM_TOTAL" and cur_sec is not None:
                sections[cur_sec]["wtm_total"] = int(sp[1])
            elif k == "GRAND_TOTAL" and cur_sec is not None:
                sections[cur_sec]["grand_total"] = int(sp[1])
            elif k.startswith("D1_R1_CASE000_WTM_S"):
                order = int(k.removeprefix("D1_R1_CASE000_WTM_S"))
                extras["r1_Sk"][order] = int(sp[1])
            elif k == "D1_R1_CASE000_WTM_KFAR0":
                extras["r1_c000_kfar0"] = int(sp[1])
            elif k.startswith("D1_R2_CASE000_WTM_S"):
                order = int(k.removeprefix("D1_R2_CASE000_WTM_S"))
                extras["r2_Sk"][order] = int(sp[1])
            elif k == "D1_R2_CASE000_WTM_KFAR0":
                extras["r2_c000_kfar0"] = int(sp[1])
            elif k.startswith("D1_FAIL_CASE000_CAP"):
                # D1_FAIL_CASE000_CAP{c}_WTM_{KFAR0|S{k}}
                rest = k.removeprefix("D1_FAIL_CASE000_CAP")
                c = int(rest[0])
                tail = rest.split("_WTM_")[1]
                if tail == "KFAR0":
                    extras["fail_c000_kfar0"][c] = int(sp[1])
                elif tail.startswith("S"):
                    extras["fail_c000_Sk"][c][int(tail[1:])] = int(sp[1])
            elif k == "D1_R0_FAIL_CAP":
                c = int(sp[1])
                kv = dict(tok.split("=") for tok in sp[2:])
                extras["r0_fail_cap"][c] = {tk: int(tv) for tk, tv in kv.items()}
            elif k == "DETAIL_R1":
                sq = sp[1]
                extras["detail_r1"][sq] = {tk: int(tv) for tk, tv in (tok.split("=") for tok in sp[2:])}
            elif k == "DETAIL_R2":
                sq = sp[1]
                extras["detail_r2"][sq] = {tk: int(tv) for tk, tv in (tok.split("=") for tok in sp[2:])}
            elif k.startswith("URPOS_CASE000_WTM_S"):
                order = int(k.removeprefix("URPOS_CASE000_WTM_S"))
                extras["urpos_8ray_Sk"][order] = int(sp[1])
            elif k == "URPOS_CASE000_WTM_BONF2":
                extras["urpos_8ray_bonf2"] = int(sp[1])
            elif k == "URPOS_CASE000_WTM_KFAR0":
                extras["urpos_8ray_kfar0"] = int(sp[1])
    return sections, extras


def parse_pure_python_refs(path: Path) -> dict[str, int]:
    refs: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and line.startswith("  WTM "):
            lhs, rhs = line.rsplit("=", 1)
            refs[lhs.strip()] = int(rhs.strip())
    return refs


def main() -> int:
    b_json = json.loads((M2_DIR / "m2_exact_counts.json").read_text(encoding="utf-8"))
    b_ur_bc = parse_builder_subcase_file(M2_DIR / "out_ur_bc_head.txt")
    b_ur_loc = parse_builder_subcase_file(M2_DIR / "out_ur_local_head.txt")
    b_d1_bc = parse_builder_subcase_file(M2_DIR / "out_d1_bc.txt")
    b_d1_loc = parse_builder_subcase_file(M2_DIR / "out_d1_local.txt")
    b_d1_ma = parse_builder_subcase_file(M2_DIR / "out_d1_local_modea.txt")
    b_c000 = parse_builder_case000_r1_r2(M2_DIR / "out_d1_r1_r2_case000.txt")

    v_sec, v_ext = parse_verifier_sections([
        V2_DIR / "clean_m2_urpos_toggles_output.txt",
        V2_DIR / "clean_m2_urpos_8ray_output.txt",
        V2_DIR / "clean_m2_d1_nonray_output.txt",
        V2_DIR / "clean_m2_flagship_r1_r2_output.txt",
    ])
    py_refs = parse_pure_python_refs(V2_DIR / "clean_m2_unit_and_ref_output.txt")

    total_exact_checks = 0
    mismatches: list[str] = []

    def check_eq(label: str, v_builder: int, v_verifier: int) -> None:
        nonlocal total_exact_checks
        total_exact_checks += 1
        if v_builder != v_verifier:
            mismatches.append(f"MISMATCH [{label}]: builder={v_builder} != verifier={v_verifier}")

    # 1. Benchmark & JSON headline comparisons
    v_r1 = v_sec["FLAGSHIP_R_1_EXACT_NTM"]
    v_r2 = v_sec["FLAGSHIP_R_2_EXACT_NTM_MODEA"]

    headline_pairs = [
        ("UR_BC_HEAD (== C16)", int(b_json["UR_BC_HEAD"]), v_sec["TOGGLE_URPOS_BC_HEAD"]["grand_total"]),
        ("UR_LOCAL_HEAD (== 033 local)", int(b_json["UR_LOCAL_HEAD"]), v_sec["TOGGLE_URPOS_LOCAL_HEAD"]["grand_total"]),
        ("R_BC", int(b_json["R_BC"]), v_sec["D1_R_BC"]["grand_total"]),
        ("R_0", int(b_json["R_0"]), v_sec["D1_R_0_LOCAL"]["grand_total"]),
        ("R_0A", int(b_json["R_0A"]), v_sec["D1_R_0A_LOCAL_MODEA"]["grand_total"]),
        ("R_1 (Flagship D1 exact NTM)", int(b_json["R_1"]), v_r1["grand_total"]),
        ("R_2 (Flagship D1 exact NTM+ModeA)", int(b_json["R_2"]), v_r2["grand_total"]),
        ("R_0_CASE000", int(b_json["R_0_CASE000"]), 2 * v_sec["D1_R_0_LOCAL"]["case18"]["000"]),
        ("R_0A_CASE000", int(b_json["R_0A_CASE000"]), 2 * v_sec["D1_R_0A_LOCAL_MODEA"]["case18"]["000"]),
        ("R_1_CASE000", int(b_json["R_1_CASE000"]), 2 * v_ext["r1_c000_kfar0"]),
        ("R_2_CASE000", int(b_json["R_2_CASE000"]), 2 * v_ext["r2_c000_kfar0"]),
    ]
    for lbl, bv, vv in headline_pairs:
        check_eq(f"JSON/{lbl}", bv, vv)

    check_eq("BENCHMARK/C16", C16_REF, v_sec["TOGGLE_URPOS_BC_HEAD"]["grand_total"])
    check_eq("BENCHMARK/033_LOCAL", LOCAL033_REF, v_sec["TOGGLE_URPOS_LOCAL_HEAD"]["grand_total"])
    check_eq("BENCHMARK/033_BONF2_CASE000_WTM", BONF2_033_CASE000_WTM_REF, v_ext["urpos_8ray_bonf2"])

    # 2. Full 32-subcase, 18-case, WTM, GRAND, and 64-square comparisons across all 5 full-file modes
    mode_maps = [
        ("UR_BC_HEAD", b_ur_bc, v_sec["TOGGLE_URPOS_BC_HEAD"], False),
        ("UR_LOCAL_HEAD", b_ur_loc, v_sec["TOGGLE_URPOS_LOCAL_HEAD"], True),
        ("D1_R_BC", b_d1_bc, v_sec["D1_R_BC"], False),
        ("D1_R_0_LOCAL", b_d1_loc, v_sec["D1_R_0_LOCAL"], True),
        ("D1_R_0A_LOCAL_MODEA", b_d1_ma, v_sec["D1_R_0A_LOCAL_MODEA"], True),
    ]
    for mname, b_mod, v_mod, has_sk64 in mode_maps:
        check_eq(f"{mname}/WTM_TOTAL", b_mod["wtm_total"], v_mod["wtm_total"])
        check_eq(f"{mname}/GRAND_TOTAL", b_mod["grand_total"], v_mod["grand_total"])
        assert len(b_mod["sub"]) == 32 and len(v_mod["sub"]) == 32, f"Expected 32 subcases in {mname}"
        for skey, bval in sorted(b_mod["sub"].items()):
            check_eq(f"{mname}/SUBCASE/{skey}", bval, v_mod["sub"][skey])
        assert len(b_mod["case18"]) == 18 and len(v_mod["case18"]) == 18, f"Expected 18 cases in {mname}"
        for ckey, bval in sorted(b_mod["case18"].items()):
            check_eq(f"{mname}/CASE18/{ckey}", bval, v_mod["case18"][ckey])
        if has_sk64:
            assert len(b_mod["sk64"]) == 64 and len(v_mod["sk64"]) == 64, f"Expected 64 squares in {mname}"
            for sq, bval in sorted(b_mod["sk64"].items()):
                check_eq(f"{mname}/SK64/{sq}", bval, v_mod["sk64"][sq])

    # 3. R_1 and R_2 18-case, 32-subcase, and 8-ray S_0..S_8 inclusion-exclusion orders
    for k in range(9):
        check_eq(f"R1_CASE000_S{k}", b_c000["r1_Sk"][k], v_ext["r1_Sk"][k])
        check_eq(f"R2_CASE000_S{k}", b_c000["r2_Sk"][k], v_ext["r2_Sk"][k])
    check_eq("R1_CASE000_B2", b_c000["r1_b2"], v_ext["r1_Sk"][0] - v_ext["r1_Sk"][1] + v_ext["r1_Sk"][2])
    check_eq("R1_CASE000_WTM", b_c000["r1_wtm"], v_ext["r1_c000_kfar0"])
    check_eq("R2_CASE000_WTM", b_c000["r2_wtm"], v_ext["r2_c000_kfar0"])
    check_eq("R1_CASE000_WTM_SEC", b_c000["r1_wtm"], v_r1["case18"]["000"])
    check_eq("R2_CASE000_WTM_SEC", b_c000["r2_wtm"], v_r2["case18"]["000"])
    check_eq("R1_SK64_SUM", b_c000["r1_wtm"], sum(v_r1["sk64"].values()))
    check_eq("R2_SK64_SUM", b_c000["r2_wtm"], sum(v_r2["sk64"].values()))

    for ckey in sorted(b_d1_loc["case18"].keys()):
        b_r1_c = b_c000["r1_wtm"] if ckey == "000" else b_d1_loc["case18"][ckey]
        b_r2_c = b_c000["r2_wtm"] if ckey == "000" else b_d1_ma["case18"][ckey]
        check_eq(f"R1/CASE18/{ckey}", b_r1_c, v_r1["case18"][ckey])
        check_eq(f"R2/CASE18/{ckey}", b_r2_c, v_r2["case18"][ckey])

    # 4. Mode-A capture-failure breakdowns caps=1..5 (all32, case000 U, S1, S2, EXACT, plus alternating sum S0..S8)
    for c in range(1, 6):
        check_eq(f"MODEA_FAIL_ALL32/cap{c}", b_d1_ma["fail_caps"][c], v_ext["r0_fail_cap"][c]["all32_wtm"])
        check_eq(f"MODEA_FAIL_C000_U_NONRAY/cap{c}", b_c000["fail_caps"][c]["U_fail"], v_ext["r0_fail_cap"][c]["case000_wtm"])
        check_eq(f"MODEA_FAIL_C000_U_8RAY/cap{c}", b_c000["fail_caps"][c]["U_fail"], v_ext["fail_c000_Sk"][c][0])
        check_eq(f"MODEA_FAIL_C000_S1/cap{c}", b_c000["fail_caps"][c]["S1_fail"], v_ext["fail_c000_Sk"][c][1])
        check_eq(f"MODEA_FAIL_C000_S2/cap{c}", b_c000["fail_caps"][c]["S2_fail"], v_ext["fail_c000_Sk"][c][2])
        check_eq(f"MODEA_FAIL_C000_EXACT/cap{c}", b_c000["fail_caps"][c]["EXACT_fail"], v_ext["fail_c000_kfar0"][c])
        alt_ie = sum(((-1) ** k) * v_ext["fail_c000_Sk"][c][k] for k in range(9))
        check_eq(f"MODEA_FAIL_C000_ALT_IE/cap{c}", v_ext["fail_c000_kfar0"][c], alt_ie)

    check_eq("MODEA_FAIL_C000_WTM_TOT", b_c000["fail_wtm_tot"], sum(v_ext["fail_c000_kfar0"].values()))
    for k in range(9):
        check_eq(
            f"MODEA_ORDER_CONSERVATION_S{k}",
            v_ext["r1_Sk"][k] - v_ext["r2_Sk"][k],
            sum(v_ext["fail_c000_Sk"][c][k] for c in range(1, 6)),
        )

    # Also check all 32 subcases of R1 and R2!
    for skey in sorted(b_d1_loc["sub"].keys()):
        b_r1_sub = b_c000["r1_wtm"] if skey == ("-", "-", "noEP") else b_d1_loc["sub"][skey]
        b_r2_sub = b_c000["r2_wtm"] if skey == ("-", "-", "noEP") else b_d1_ma["sub"][skey]
        check_eq(f"R1/SUBCASE/{skey}", b_r1_sub, v_r1["sub"][skey])
        check_eq(f"R2/SUBCASE/{skey}", b_r2_sub, v_r2["sub"][skey])

    # 5. Representative per-s_k checks (a1, b2, a4, d4, d7, a8, d8==e8) + direct non-mirrored right-half checks
    for sq in ("a1", "b2", "a4", "d4", "d7", "a8", "d8"):
        v_detail_sq = "e8" if sq == "d8" else sq
        b_rep1 = b_c000["rep_r1"][sq]
        b_rep2 = b_c000["rep_r2"][sq]
        v_det1 = v_ext["detail_r1"][v_detail_sq]
        v_det2 = v_ext["detail_r2"][v_detail_sq]
        check_eq(f"REP_SK_R1/{sq}/U", b_rep1["U"], v_det1["S0"])
        check_eq(f"REP_SK_R1/{sq}/S1", b_rep1["S1"], v_det1["S1"])
        check_eq(f"REP_SK_R1/{sq}/S2", b_rep1["S2"], v_det1["S2"])
        check_eq(f"REP_SK_R1/{sq}/S3", b_rep1["S3"], v_det1["S3"])
        check_eq(f"REP_SK_R1/{sq}/S4", b_rep1["S4"], v_det1["S4"])
        check_eq(f"REP_SK_R1/{sq}/EXACT_DET", b_rep1["EXACT"], v_det1["KFAR0"])
        check_eq(f"REP_SK_R1/{sq}/EXACT_SK64", b_rep1["EXACT"], v_r1["sk64"][sq])
        check_eq(f"REP_SK_R2/{sq}/R1", b_rep2["R1"], v_det1["KFAR0"])
        check_eq(f"REP_SK_R2/{sq}/FAIL", b_rep2["FAIL"], v_det1["KFAR0"] - v_det2["KFAR0"])
        check_eq(f"REP_SK_R2/{sq}/R2_DET", b_rep2["R2"], v_det2["KFAR0"])
        check_eq(f"REP_SK_R2/{sq}/R2_SK64", b_rep2["R2"], v_r2["sk64"][sq])

    for k in range(9):
        sk_key = f"S{k}"
        check_eq(f"DIRECT_MIRROR_R1_a1_h1/{sk_key}", v_ext["detail_r1"]["a1"][sk_key], v_ext["detail_r1"]["direct_h1"][sk_key])
        check_eq(f"DIRECT_MIRROR_R2_a1_h1/{sk_key}", v_ext["detail_r2"]["a1"][sk_key], v_ext["detail_r2"]["direct_h1"][sk_key])
        check_eq(f"DIRECT_MIRROR_R1_d4_e4/{sk_key}", v_ext["detail_r1"]["d4"][sk_key], v_ext["detail_r1"]["direct_e4"][sk_key])
        check_eq(f"DIRECT_MIRROR_R2_d4_e4/{sk_key}", v_ext["detail_r2"]["d4"][sk_key], v_ext["detail_r2"]["direct_e4"][sk_key])

    # 6. Pure-Python arbitrary-precision reference slices vs builder & verifier C++
    py_pairs = [
        ("PY/KQkq_noEP/urpos_bc", b_ur_bc["sub"][("KQ", "kq", "noEP")], py_refs["WTM (KQ,kq,noEP) urpos_bc"]),
        ("PY/KQkq_noEP/urpos_local", b_ur_loc["sub"][("KQ", "kq", "noEP")], py_refs["WTM (KQ,kq,noEP) urpos_local"]),
        ("PY/KQkq_noEP/d1_bc", b_d1_bc["sub"][("KQ", "kq", "noEP")], py_refs["WTM (KQ,kq,noEP) d1_bc"]),
        ("PY/KQkq_noEP/d1_local", b_d1_loc["sub"][("KQ", "kq", "noEP")], py_refs["WTM (KQ,kq,noEP) d1_local"]),
        ("PY/KQkq_noEP/d1_local_modea", b_d1_ma["sub"][("KQ", "kq", "noEP")], py_refs["WTM (KQ,kq,noEP) d1_local_modea"]),
        ("PY/Kkq_noEP/d1_local_C34_L", b_d1_loc["sub"][("K", "kq", "noEP")], py_refs["WTM (K,kq,noEP)  d1_local"]),
        ("PY/Qkq_noEP/d1_local_C34_R", b_d1_loc["sub"][("Q", "kq", "noEP")], py_refs["WTM (Q,kq,noEP)  d1_local"]),
        ("PY/case000_a1/urpos_local", b_ur_loc["sk64"]["a1"], py_refs["WTM case000 a1   urpos_local"]),
        ("PY/case000_h1/urpos_local", b_ur_loc["sk64"]["h1"], py_refs["WTM case000 h1   urpos_local"]),
        ("PY/case000_a1/d1_local", b_d1_loc["sk64"]["a1"], py_refs["WTM case000 a1   d1_local"]),
        ("PY/case000_h1/d1_local", b_d1_loc["sk64"]["h1"], py_refs["WTM case000 h1   d1_local"]),
    ]
    for lbl, bv, pv in py_pairs:
        check_eq(lbl, bv, pv)

    # Confirm C34 single-wing castling L-R asymmetry explicitly!
    c34_diff_r0 = b_d1_loc["sub"][("Q", "kq", "noEP")] - b_d1_loc["sub"][("K", "kq", "noEP")]
    c34_diff_r2 = v_r2["sub"][("Q", "kq", "noEP")] - v_r2["sub"][("K", "kq", "noEP")]
    assert c34_diff_r0 > 0 and c34_diff_r2 > 0, "Expected strict C34 castling L-R asymmetry!"

    r1_tot = v_r1["grand_total"]
    r2_tot = v_r2["grand_total"]
    r0_tot = v_sec["D1_R_0_LOCAL"]["grand_total"]
    r0a_tot = v_sec["D1_R_0A_LOCAL_MODEA"]["grand_total"]
    rbc_tot = v_sec["D1_R_BC"]["grand_total"]

    print("=== MILESTONE 2 AUTOMATED DIGIT-FOR-DIGIT CLEAN-ROOM COMPARISON (COMPUTED) ===")
    print(f"Total exact 40..46-digit integer equality checks executed : {total_exact_checks}")
    print(f"Total digit discrepancies found                           : {len(mismatches)}")
    if mismatches:
        for m in mismatches:
            print("  " + m)
        return 1

    print("\n1. HEADLINE EXACT 45..46-DIGIT MATCHES (BUILDER == CLEAN-ROOM VERIFIER C++ == 0-DIGIT ERROR):")
    for lbl, bv, vv in headline_pairs[:7]:
        print(f"   [EXACT MATCH] {lbl:<35s} = {vv}")

    print("\n2. EXACT BENCHMARK & TARGET MARGINS (PROVEN CONTAINMENT + COMPUTED EXACT INTEGERS):")
    print(f"   10^45 - |R_2|          = {TEN_45 - r2_tot}  ({(TEN_45 - r2_tot) / TEN_45 * 100:.4f}% below 10^45)")
    print(f"   C35_Bonf2 - |R_2|      = {C35_BONF2_REF - r2_tot}  ({(C35_BONF2_REF - r2_tot) / C35_BONF2_REF * 100:.4f}% below C35)")
    print(f"   033_local - |R_1|      = {LOCAL033_REF - r1_tot}  ({(LOCAL033_REF - r1_tot) / LOCAL033_REF * 100:.4f}% below 033 local)")
    print(f"   033_local - |R_2|      = {LOCAL033_REF - r2_tot}  ({(LOCAL033_REF - r2_tot) / LOCAL033_REF * 100:.4f}% below 033 local)")
    r1_b2_overshoot = 2 * (b_c000["r1_b2"] - b_c000["r1_wtm"])
    r2_b2_wtm = v_ext["r2_Sk"][0] - v_ext["r2_Sk"][1] + v_ext["r2_Sk"][2]
    r2_b2_overshoot = 2 * (r2_b2_wtm - b_c000["r2_wtm"])
    print(f"   R_1 Bonf-2 overshoot eliminated (2x case000) = {r1_b2_overshoot}")
    print(f"   R_2 Bonf-2 overshoot eliminated (2x case000) = {r2_b2_overshoot}")
    print(f"   D1 m=1 collapse UR_BC -> R_BC                = {C16_REF - rbc_tot}  (-{(C16_REF - rbc_tot) / C16_REF * 100:.4f}%)")
    print(f"   D1 m=1 collapse UR_LOCAL -> R_0              = {LOCAL033_REF - r0_tot}  (-{(LOCAL033_REF - r0_tot) / LOCAL033_REF * 100:.4f}%)")
    print(f"   C34 L-R castling asymmetry (Q,kq)-(K,kq) R_0 = +{c34_diff_r0} (WTM)")
    print(f"   C34 L-R castling asymmetry (Q,kq)-(K,kq) R_2 = +{c34_diff_r2} (WTM)")
    print(f"   M3 acceptance p_acc(R_2 | R_0A)              = {r2_tot / r0a_tot:.10f} ({r0a_tot / r2_tot:.6f} proposals/draw)")
    print(f"   M3 acceptance p_acc(R_1 | R_0)               = {r1_tot / r0_tot:.10f} ({r0_tot / r1_tot:.6f} proposals/draw)")

    print("\n3. SLICE COVERAGE SUMMARY (ALL 100% DIGIT-FOR-DIGIT IDENTICAL):")
    print("   - 5 full modes x (WTM + GRAND + 32 subcases + 18 cases) + 3 local modes x 64 case000 squares : PASS")
    print("   - R_1 & R_2 case000 all 9 IE orders S_0..S_8 + all 18 cases + 64-square exact sums           : PASS")
    print("   - Mode A caps=1..5 failure slices (all32, case000 U, S1, S2, EXACT, S_0..S_8 conservation)   : PASS")
    print("   - 7 representative squares (a1,b2,a4,d4,d7,a8,d8/e8) + direct non-mirrored h1==a1 & e4==d4   : PASS")
    print("   - 11 pure-Python arbitrary-precision Signed-IE 8x8 reference slices (incl. C34 L-R castling) : PASS")
    print(f"\nVERDICT: ZERO-DIGIT DISCREPANCY ACROSS ALL {total_exact_checks} EXACT INTEGER CHECKS (PASS)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
