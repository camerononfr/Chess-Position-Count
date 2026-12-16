#!/usr/bin/env python3
"""
Experiment 036 (Task 5b): Exact Arbitrary-Precision Integer Combiner & Baseline Verifier.
Verifies:
  1. Mandatory 033 baseline reproduction digit-for-digit (head & cpr):
       head: 1253672175393175264176293409666205043346097466
       cpr:  1253378825953507417429358323676194116579589426
  2. All 32 A2 subcases' U == 033 local U digit-for-digit (head & cpr),
     and A2 case000 U/S1/S2/B2 == 033 case000 U/S1/S2/B2 digit-for-digit.
  3. Mode B internal conservation:
       sum(14 MODEB_WB) == sum(64 MODEB_SK) == WTM_*_FAIL,
       B2_fail == U_fail - S1_fail + S2_fail,
       GRAND_*_FAIL == 2 * WTM_*_FAIL,
       and optional direct non-mirrored spot-checks (h1, e4) match MODEB_SK digit-for-digit.
  4. Combined exact new proven upper bound (head) and exact cpr space + 4th CV constants:
       B2_modeB_000 = B2_033_000 - B2_fail_000
       N_5b_head    = 2 * (B2_modeB_000 + A2_other17_head_B2)
       N_5b_cpr     = 2 * (B2_modeB_000 + A2_other17_cpr_B2)
"""
import ctypes
import os
import re
import sys

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR033 = os.path.join(ROOT, "experiments", "033-local-bonf2-bound")
DIR036 = os.path.join(ROOT, "experiments", "036-further-exclusions")

TROMP_HEAD = 8727878536878208144190883427864082859392620550
TROMP_CPR = 8726713169886222032347729969256422370854716254
BC_HEAD_033 = 5277601197936340248908216947114238374379880006
LOCAL_HEAD_033 = 2030499442804832780088023891810912606375283274
BONF2_HEAD_033 = 1253672175393175264176293409666205043346097466
BONF2_CPR_033 = 1253378825953507417429358323676194116579589426
OSTERLUND_EST = 4.823692e44


def parse_033_local(path):
    subs = {}
    cases = {}
    wtm = None
    grand = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            m = re.match(r"^SUBCASE\s+(\S+)\s+(\S+)\s+(noEP|EP)\s+(\d+)$", s)
            if m:
                subs[(m.group(1), m.group(2), m.group(3))] = int(m.group(4))
            m = re.match(r"^CASE18\s+(\d{3})\s+(\d+)$", s)
            if m:
                cases[m.group(1)] = int(m.group(2))
            m = re.match(r"^WTM_TOTAL\s+(\d+)$", s)
            if m:
                wtm = int(m.group(1))
            m = re.match(r"^GRAND_TOTAL\s+(\d+)$", s)
            if m:
                grand = int(m.group(1))
    assert len(subs) == 32 and len(cases) == 18 and grand == 2 * wtm
    assert sum(subs.values()) == wtm and sum(cases.values()) == wtm
    return subs, cases, wtm, grand


def parse_033_bonf2_000(path):
    sk = {}
    vals = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            m = re.match(r"^BONF2_SK\s+(\S+)\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)$", s)
            if m:
                sk[m.group(1)] = tuple(int(m.group(i)) for i in range(2, 6))
            for k in ("WTM_U", "WTM_S1", "WTM_S2", "WTM_B2", "GRAND_U", "GRAND_S1", "GRAND_S2", "GRAND_B2"):
                if s.startswith(k + " "):
                    vals[k] = int(s.split()[1])
    assert len(sk) == 64
    assert sum(v[0] for v in sk.values()) == vals["WTM_U"]
    assert sum(v[1] for v in sk.values()) == vals["WTM_S1"]
    assert sum(v[2] for v in sk.values()) == vals["WTM_S2"]
    assert sum(v[3] for v in sk.values()) == vals["WTM_B2"]
    assert vals["WTM_U"] - vals["WTM_S1"] + vals["WTM_S2"] == vals["WTM_B2"]
    return sk, vals


def parse_a2_log(path):
    subs_h, subs_c = {}, {}
    cases_h, cases_c = {}, {}
    wtm_h = wtm_c = grand_h = grand_c = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            m = re.match(
                r"^A2_SUB_(HEAD|CPR)\s+(\S+)\s+(\S+)\s+(noEP|EP)\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)",
                s,
            )
            if m:
                tup = tuple(int(m.group(i)) for i in range(5, 9))
                assert tup[0] - tup[1] + tup[2] == tup[3]
                key = (m.group(2), m.group(3), m.group(4))
                if m.group(1) == "HEAD":
                    subs_h[key] = tup
                else:
                    subs_c[key] = tup
            m = re.match(r"^A2_CASE18_(HEAD|CPR)\s+(\d{3})\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)$", s)
            if m:
                tup = tuple(int(m.group(i)) for i in range(3, 7))
                assert tup[0] - tup[1] + tup[2] == tup[3]
                if m.group(1) == "HEAD":
                    cases_h[m.group(2)] = tup
                else:
                    cases_c[m.group(2)] = tup
            m = re.match(r"^A2_(WTM|GRAND)_(HEAD|CPR)\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)$", s)
            if m:
                tup = tuple(int(m.group(i)) for i in range(3, 7))
                assert tup[0] - tup[1] + tup[2] == tup[3]
                if m.group(1) == "WTM" and m.group(2) == "HEAD":
                    wtm_h = tup
                elif m.group(1) == "WTM" and m.group(2) == "CPR":
                    wtm_c = tup
                elif m.group(1) == "GRAND" and m.group(2) == "HEAD":
                    grand_h = tup
                elif m.group(1) == "GRAND" and m.group(2) == "CPR":
                    grand_c = tup
    return {
        "subs_h": subs_h, "subs_c": subs_c,
        "cases_h": cases_h, "cases_c": cases_c,
        "wtm_h": wtm_h, "wtm_c": wtm_c,
        "grand_h": grand_h, "grand_c": grand_c,
    }


def parse_modeb_logs(paths):
    wb = {}
    sk = {}
    sk_wb = {}
    mir_chk = {}
    tot_wtm = [0, 0, 0, 0]
    tot_grand = [0, 0, 0, 0]
    for path in paths:
        f_wb = {}
        f_sk = {}
        f_mir = {}
        f_vals = {}
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                m = re.match(
                    r"^MODEB_WB\s+\((\d+),(\d+)\)\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)",
                    s,
                )
                if m:
                    tup = tuple(int(m.group(i)) for i in range(3, 7))
                    assert tup[0] - tup[1] + tup[2] == tup[3]
                    k = (int(m.group(1)), int(m.group(2)))
                    assert k not in wb, f"Duplicate WB pair {k}"
                    f_wb[k] = tup
                    wb[k] = tup
                m = re.match(
                    r"^MODEB_SK_WB\s+(\S+)\s+\((\d+),(\d+)\)\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)$",
                    s,
                )
                if m:
                    tup = tuple(int(m.group(i)) for i in range(4, 8))
                    assert tup[0] - tup[1] + tup[2] == tup[3]
                    sk_wb.setdefault(m.group(1), {})[(int(m.group(2)), int(m.group(3)))] = tup
                m = re.match(
                    r"^MODEB_MIRROR_CHECK\s+(\S+)\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)$",
                    s,
                )
                if m:
                    tup = tuple(int(m.group(i)) for i in range(2, 6))
                    assert tup[0] - tup[1] + tup[2] == tup[3]
                    f_mir[m.group(1)] = tup
                m = re.match(
                    r"^MODEB_SK\s+(\S+)\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)$",
                    s,
                )
                if m:
                    tup = tuple(int(m.group(i)) for i in range(2, 6))
                    assert tup[0] - tup[1] + tup[2] == tup[3]
                    f_sk[m.group(1)] = tup
                for k in (
                    "WTM_U_FAIL", "WTM_S1_FAIL", "WTM_S2_FAIL", "WTM_B2_FAIL",
                    "GRAND_U_FAIL", "GRAND_S1_FAIL", "GRAND_S2_FAIL", "GRAND_B2_FAIL",
                ):
                    if s.startswith(k + " "):
                        f_vals[k] = int(s.split()[1])
        assert len(f_sk) == 64
        for idx, k in enumerate(("WTM_U_FAIL", "WTM_S1_FAIL", "WTM_S2_FAIL", "WTM_B2_FAIL")):
            assert sum(v[idx] for v in f_wb.values()) == f_vals[k], f"WB sum mismatch on {path} {k}"
            assert sum(v[idx] for v in f_sk.values()) == f_vals[k], f"SK sum mismatch on {path} {k}"
            assert 2 * f_vals[k] == f_vals[k.replace("WTM_", "GRAND_")]
            tot_wtm[idx] += f_vals[k]
            tot_grand[idx] += f_vals[k.replace("WTM_", "GRAND_")]
        for sq_m, tup in f_mir.items():
            assert f_sk[sq_m] == tup, f"Inline mirror check mismatch on {path} {sq_m}"
            mir_chk[sq_m] = tuple(mir_chk.get(sq_m, (0, 0, 0, 0))[i] + tup[i] for i in range(4))
        for sq_k, tup in f_sk.items():
            sk[sq_k] = tuple(sk.get(sq_k, (0, 0, 0, 0))[i] + tup[i] for i in range(4))

    assert len(wb) == 14 and len(sk) == 64
    vals = {
        "WTM_U_FAIL": tot_wtm[0], "WTM_S1_FAIL": tot_wtm[1],
        "WTM_S2_FAIL": tot_wtm[2], "WTM_B2_FAIL": tot_wtm[3],
        "GRAND_U_FAIL": tot_grand[0], "GRAND_S1_FAIL": tot_grand[1],
        "GRAND_S2_FAIL": tot_grand[2], "GRAND_B2_FAIL": tot_grand[3],
    }
    for idx, k in enumerate(("WTM_U_FAIL", "WTM_S1_FAIL", "WTM_S2_FAIL", "WTM_B2_FAIL")):
        assert sum(v[idx] for v in wb.values()) == vals[k], f"Total WB sum mismatch on {k}"
        assert sum(v[idx] for v in sk.values()) == vals[k], f"Total SK sum mismatch on {k}"
        assert 2 * vals[k] == vals[k.replace("WTM_", "GRAND_")]
    for sq_k, d_wb in sk_wb.items():
        assert len(d_wb) == 14
        for idx in range(4):
            assert sum(v[idx] for v in d_wb.values()) == sk[sq_k][idx], f"SK_WB sum mismatch on {sq_k}"
    for sq_m, tup in mir_chk.items():
        assert sk[sq_m] == tup, f"Total inline mirror check mismatch on {sq_m}"
    assert vals["WTM_U_FAIL"] - vals["WTM_S1_FAIL"] + vals["WTM_S2_FAIL"] == vals["WTM_B2_FAIL"]
    return wb, sk, mir_chk, vals


def main():
    print("=== Experiment 036 (Task 5b): Exact Reconciliation & Verification ===")
    subs033_h, cases033_h, wtm033_h, grand033_h = parse_033_local(os.path.join(DIR033, "out_local_head.txt"))
    subs033_c, cases033_c, wtm033_c, grand033_c = parse_033_local(os.path.join(DIR033, "out_local_cpr.txt"))
    sk033_000, b033_000 = parse_033_bonf2_000(os.path.join(DIR033, "out_bonf2_case000.txt"))

    other17_local_h_wtm = wtm033_h - cases033_h["000"]
    other17_local_c_wtm = wtm033_c - cases033_c["000"]
    assert 2 * (b033_000["WTM_B2"] + other17_local_h_wtm) == BONF2_HEAD_033
    assert 2 * (b033_000["WTM_B2"] + other17_local_c_wtm) == BONF2_CPR_033
    print("[PASS] 033 reference logs reconciled digit-for-digit:")
    print(f"       033 head = {BONF2_HEAD_033}")
    print(f"       033 cpr  = {BONF2_CPR_033}")

    # 1. Check optional case000 A2 baseline reproduction log
    c000_log = os.path.join(DIR036, "out_a2_case000_baseline.txt")
    if os.path.exists(c000_log):
        a2_000 = parse_a2_log(c000_log)
        assert a2_000["wtm_h"] == (
            b033_000["WTM_U"], b033_000["WTM_S1"], b033_000["WTM_S2"], b033_000["WTM_B2"]
        ), "A2 case000 mismatch vs 033!"
        print("[PASS] Mandatory baseline: bounds5b_counter A2 case000 matches 033 U/S1/S2/B2 digit-for-digit!")

    # 2. Check A2 other17 (31 subcases, 17 aggregated cases, head & cpr)
    # Supports either single out_a2_other17.txt OR split out_a2_castling15.txt + out_a2_ep16.txt
    o17_path = os.path.join(DIR036, "out_a2_other17.txt")
    c15_path = os.path.join(DIR036, "out_a2_castling15.txt")
    ep16_path = os.path.join(DIR036, "out_a2_ep16.txt")
    if os.path.exists(c15_path) and os.path.exists(ep16_path):
        a2_c15 = parse_a2_log(c15_path)
        a2_ep16 = parse_a2_log(ep16_path)
        subs_h = {**a2_c15["subs_h"], **a2_ep16["subs_h"]}
        subs_c = {**a2_c15["subs_c"], **a2_ep16["subs_c"]}
        assert len(a2_c15["subs_h"]) == 15 and len(a2_ep16["subs_h"]) == 16
        assert len(subs_h) == 31 and len(subs_c) == 31
        def sum4(d):
            u = sum(v[0] for v in d.values())
            s1 = sum(v[1] for v in d.values())
            s2 = sum(v[2] for v in d.values())
            b2 = sum(v[3] for v in d.values())
            assert u - s1 + s2 == b2
            return (u, s1, s2, b2)
        a2_o17 = {
            "subs_h": subs_h, "subs_c": subs_c,
            "wtm_h": sum4(subs_h), "wtm_c": sum4(subs_c),
        }
    else:
        a2_o17 = parse_a2_log(o17_path)
        assert len(a2_o17["subs_h"]) == 31 and len(a2_o17["subs_c"]) == 31
        assert len(a2_o17["cases_h"]) == 17 and len(a2_o17["cases_c"]) == 17
    for key, tup in a2_o17["subs_h"].items():
        assert tup[0] == subs033_h[key], f"A2 head U mismatch on {key}"
    for key, tup in a2_o17["subs_c"].items():
        assert tup[0] == subs033_c[key], f"A2 cpr U mismatch on {key}"
    assert a2_o17["wtm_h"][0] == other17_local_h_wtm
    assert a2_o17["wtm_c"][0] == other17_local_c_wtm
    # Reconstruct 033 baseline purely from 036 A2 outputs (case000 B2 + other17 U)
    base_rec_h = 2 * (b033_000["WTM_B2"] + a2_o17["wtm_h"][0])
    base_rec_c = 2 * (b033_000["WTM_B2"] + a2_o17["wtm_c"][0])
    assert base_rec_h == BONF2_HEAD_033 and base_rec_c == BONF2_CPR_033
    print("[PASS] Mandatory baseline: all 31 castling/EP U match 033 digit-for-digit (head & cpr)!")
    print(f"       Reconstructed 033 head = {base_rec_h} (EXACT)")
    print(f"       Reconstructed 033 cpr  = {base_rec_c} (EXACT)")

    a2_all18_h_wtm = b033_000["WTM_B2"] + a2_o17["wtm_h"][3]
    a2_all18_c_wtm = b033_000["WTM_B2"] + a2_o17["wtm_c"][3]
    a2_all18_h_grand = 2 * a2_all18_h_wtm
    a2_all18_c_grand = 2 * a2_all18_c_wtm
    a2_gain_h = BONF2_HEAD_033 - a2_all18_h_grand
    a2_gain_c = BONF2_CPR_033 - a2_all18_c_grand
    print()
    print("--- Module 1: A2 (All-18 Bonf-2, before Mode B) ---")
    print(f"A2_OTHER17_HEAD_WTM   U={a2_o17['wtm_h'][0]} S1={a2_o17['wtm_h'][1]} S2={a2_o17['wtm_h'][2]} B2={a2_o17['wtm_h'][3]}")
    print(f"A2_OTHER17_CPR_WTM    U={a2_o17['wtm_c'][0]} S1={a2_o17['wtm_c'][1]} S2={a2_o17['wtm_c'][2]} B2={a2_o17['wtm_c'][3]}")
    print(f"A2_ALL18_HEAD_GRAND   {a2_all18_h_grand}  ({a2_all18_h_grand:.6e}, {-100.0*a2_gain_h/BONF2_HEAD_033:+.4f}% vs 033)")
    print(f"A2_ALL18_CPR_GRAND    {a2_all18_c_grand}  ({a2_all18_c_grand:.6e}, {-100.0*a2_gain_c/BONF2_CPR_033:+.4f}% vs 033)")

    # 3. Check Mode B on case000 (supports either single out_modeb_case000.txt OR split out_modeb_le3.txt + out_modeb_eq4.txt)
    mb_le3 = os.path.join(DIR036, "out_modeb_le3.txt")
    mb_eq4 = os.path.join(DIR036, "out_modeb_eq4.txt")
    mb_log = os.path.join(DIR036, "out_modeb_case000.txt")
    if os.path.exists(mb_le3) and os.path.exists(mb_eq4):
        mb_paths = [mb_le3, mb_eq4]
    elif os.path.exists(mb_log):
        mb_paths = [mb_log]
    else:
        print("\n[INFO] Mode B output logs not yet present; stopping after A2 checks.")
        return

    wb_mb, sk_mb, mir_chk_mb, v_mb = parse_modeb_logs(mb_paths)
    print()
    print("[PASS] Mode B internal conservation: sum(14 WB) == sum(64 SK) == WTM_*_FAIL digit-for-digit!")
    if mir_chk_mb:
        print(f"[PASS] Mode B inline direct right-half mirror checks matched MODEB_SK on {sorted(mir_chk_mb.keys())} digit-for-digit!")

    # Optional direct non-mirrored mirror check log
    mir_log = os.path.join(DIR036, "out_modeb_mirror_check.txt")
    if os.path.exists(mir_log):
        checked = 0
        with open(mir_log, "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(
                    r"^MODEB_SINGLE_SK\s+(\S+)\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)$",
                    line.strip(),
                )
                if m:
                    sq = m.group(1)
                    tup = tuple(int(m.group(i)) for i in range(2, 6))
                    assert sk_mb[sq] == tup, f"Mirror check mismatch on {sq}!"
                    checked += 1
        assert checked > 0
        print(f"[PASS] Mode B direct non-mirrored spot-checks matched MODEB_SK on {checked} square(s) digit-for-digit!")

    # Per-square positivity check for B2(U'_000) = B2(U_000) - B2(U_fail)
    for sq, (u0, s10, s20, b20) in sk033_000.items():
        uf, s1f, s2f, b2f = sk_mb[sq]
        assert u0 > uf and s10 > s1f and s20 > s2f and b20 > b2f
        assert (u0 - uf) - (s10 - s1f) + (s20 - s2f) == (b20 - b2f)

    u_pass_000_wtm = b033_000["WTM_U"] - v_mb["WTM_U_FAIL"]
    s1_pass_000_wtm = b033_000["WTM_S1"] - v_mb["WTM_S1_FAIL"]
    s2_pass_000_wtm = b033_000["WTM_S2"] - v_mb["WTM_S2_FAIL"]
    b2_pass_000_wtm = b033_000["WTM_B2"] - v_mb["WTM_B2_FAIL"]
    assert u_pass_000_wtm - s1_pass_000_wtm + s2_pass_000_wtm == b2_pass_000_wtm

    # Mode B alone (with 033 other17 local)
    mb_only_h_grand = 2 * (b2_pass_000_wtm + other17_local_h_wtm)
    mb_only_c_grand = 2 * (b2_pass_000_wtm + other17_local_c_wtm)

    # Combined 036: Mode B on case000 + A2 on all 17 castling/EP cases!
    comb_h_wtm = b2_pass_000_wtm + a2_o17["wtm_h"][3]
    comb_c_wtm = b2_pass_000_wtm + a2_o17["wtm_c"][3]
    comb_h_grand = 2 * comb_h_wtm
    comb_c_grand = 2 * comb_c_wtm

    print()
    print("--- Module 2: Mode B (wM+bM <= 4 on case 000, head == cpr) ---")
    print(f"CASE000_FAIL_GRAND    U={v_mb['GRAND_U_FAIL']} S1={v_mb['GRAND_S1_FAIL']} S2={v_mb['GRAND_S2_FAIL']} B2={v_mb['GRAND_B2_FAIL']}")
    print(f"CASE000_PASS_GRAND    U={2*u_pass_000_wtm} S1={2*s1_pass_000_wtm} S2={2*s2_pass_000_wtm} B2={2*b2_pass_000_wtm}")
    print(f"MODEB_ONLY_HEAD_GRAND {mb_only_h_grand}  ({mb_only_h_grand:.6e}, {-100.0*(BONF2_HEAD_033-mb_only_h_grand)/BONF2_HEAD_033:+.4f}% vs 033)")
    print(f"MODEB_ONLY_CPR_GRAND  {mb_only_c_grand}  ({mb_only_c_grand:.6e}, {-100.0*(BONF2_CPR_033-mb_only_c_grand)/BONF2_CPR_033:+.4f}% vs 033)")
    print()
    print("=== COMBINED 036 EXACT PROVEN UPPER BOUND (Mode B case000 + A2 all-17 castling/EP) ===")
    print(f"COMB_036_HEAD_WTM     {comb_h_wtm}")
    print(f"COMB_036_HEAD_GRAND   {comb_h_grand}")
    print(f"COMB_036_CPR_WTM      {comb_c_wtm}")
    print(f"COMB_036_CPR_GRAND    {comb_c_grand}")
    print(f"SCI_HEAD              {comb_h_grand:.6e}  (< 1e45? {comb_h_grand < 10**45})")
    print(f"SCI_CPR               {comb_c_grand:.6e}")
    print(f"DELTA_VS_033_HEAD     -{BONF2_HEAD_033 - comb_h_grand}  ({-100.0*(BONF2_HEAD_033 - comb_h_grand)/BONF2_HEAD_033:+.4f}%)")
    print(f"RATIO_TROMP_HEAD      {TROMP_HEAD / comb_h_grand:.6f}x below Tromp head")
    print(f"RATIO_TROMP_CPR       {TROMP_CPR / comb_c_grand:.6f}x below Tromp cpr")
    print(f"RATIO_C16_HEAD        {BC_HEAD_033 / comb_h_grand:.6f}x below C16+C19")
    print(f"RATIO_033_HEAD        {BONF2_HEAD_033 / comb_h_grand:.6f}x below 033")
    print(f"RATIO_OSTERLUND       {comb_h_grand / OSTERLUND_EST:.6f}x Osterlund est ({OSTERLUND_EST:.6e})")
    print()
    mc_pairs = [
        ("a2_o17_U", 2 * a2_o17["wtm_c"][0]),
        ("a2_o17_S1", 2 * a2_o17["wtm_c"][1]),
        ("a2_o17_S2", 2 * a2_o17["wtm_c"][2]),
        ("a2_o17_B2", 2 * a2_o17["wtm_c"][3]),
        ("a2_all18_B2", a2_all18_c_grand),
        ("mb_fail_U", v_mb["GRAND_U_FAIL"]),
        ("mb_fail_S1", v_mb["GRAND_S1_FAIL"]),
        ("mb_fail_S2", v_mb["GRAND_S2_FAIL"]),
        ("mb_fail_B2", v_mb["GRAND_B2_FAIL"]),
        ("mb_pass_000_B2", 2 * b2_pass_000_wtm),
        ("comb_036_B2", comb_c_grand),
        ("base_033_B2", BONF2_CPR_033),
    ]
    print("MC_ARGS " + " ".join(f"--{k} {float(v):.15e}" for k, v in mc_pairs))


if __name__ == "__main__":
    main()
