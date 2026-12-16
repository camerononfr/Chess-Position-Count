#!/usr/bin/env python3
"""Experiment 038: Extract and verify all exact integer `cpr` control-variate numerators
directly from the raw saved outputs of Experiments 033 and 036 (NEVER `head` tables!).

Outputs:
  experiments/038-cv-preregistration/exact_cpr_constants.json
"""
import ctypes
import json
import os
import re
from fractions import Fraction

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR033 = os.path.join(ROOT, "experiments", "033-local-bonf2-bound")
DIR036 = os.path.join(ROOT, "experiments", "036-further-exclusions")
DIR038 = os.path.join(ROOT, "experiments", "038-cv-preregistration")

N_CPR = 8726713169886222032347729969256422370854716254


def parse_033_grand(path):
    subs = {}
    cases = {}
    wtm = grand = None
    with open(path, encoding="utf-8") as f:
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
    assert len(subs) == 32 and len(cases) == 18
    assert sum(subs.values()) == wtm == sum(cases.values())
    assert grand == 2 * wtm
    return subs, cases, wtm, grand


def parse_033_bonf2_case000(path):
    sk = {}
    vals = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            m = re.match(r"^BONF2_SK\s+([a-h][1-8])\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)$", s)
            if m:
                tup = tuple(int(m.group(i)) for i in range(2, 6))
                assert tup[0] - tup[1] + tup[2] == tup[3]
                sk[m.group(1)] = tup
            for k in ("WTM_U", "WTM_S1", "WTM_S2", "WTM_B2", "GRAND_U", "GRAND_S1", "GRAND_S2", "GRAND_B2"):
                if s.startswith(k + " "):
                    vals[k] = int(s.split()[1])
    assert len(sk) == 64
    for idx, k in enumerate(("U", "S1", "S2", "B2")):
        assert sum(v[idx] for v in sk.values()) == vals[f"WTM_{k}"]
        assert 2 * vals[f"WTM_{k}"] == vals[f"GRAND_{k}"]
    assert vals["WTM_U"] - vals["WTM_S1"] + vals["WTM_S2"] == vals["WTM_B2"]
    return sk, vals


def parse_036_a2_cpr(path):
    subs = {}
    wtm = grand = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            m = re.match(r"^A2_SUB_CPR\s+(\S+)\s+(\S+)\s+(noEP|EP)\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)", s)
            if m:
                tup = tuple(int(m.group(i)) for i in range(4, 8))
                assert tup[0] - tup[1] + tup[2] == tup[3]
                subs[(m.group(1), m.group(2), m.group(3))] = tup
            m = re.match(r"^A2_WTM_CPR\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)$", s)
            if m:
                wtm = tuple(int(m.group(i)) for i in range(1, 5))
                assert wtm[0] - wtm[1] + wtm[2] == wtm[3]
            m = re.match(r"^A2_GRAND_CPR\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)$", s)
            if m:
                grand = tuple(int(m.group(i)) for i in range(1, 5))
                assert grand[0] - grand[1] + grand[2] == grand[3]
    return subs, wtm, grand


def parse_036_modeb(path):
    sk = {}
    vals = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            m = re.match(
                r"^MODEB_SK\s+([a-h][1-8])\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)$",
                s,
            )
            if m:
                tup = tuple(int(m.group(i)) for i in range(2, 6))
                assert tup[0] - tup[1] + tup[2] == tup[3]
                sk[m.group(1)] = tup
            for k in (
                "WTM_U_FAIL", "WTM_S1_FAIL", "WTM_S2_FAIL", "WTM_B2_FAIL",
                "GRAND_U_FAIL", "GRAND_S1_FAIL", "GRAND_S2_FAIL", "GRAND_B2_FAIL",
            ):
                if s.startswith(k + " "):
                    vals[k] = int(s.split()[1])
    assert len(sk) == 64
    for idx, k in enumerate(("U", "S1", "S2", "B2")):
        assert sum(v[idx] for v in sk.values()) == vals[f"WTM_{k}_FAIL"]
        assert 2 * vals[f"WTM_{k}_FAIL"] == vals[f"GRAND_{k}_FAIL"]
    assert vals["WTM_U_FAIL"] - vals["WTM_S1_FAIL"] + vals["WTM_S2_FAIL"] == vals["WTM_B2_FAIL"]
    return sk, vals


def main():
    _, _, _, grand_bc = parse_033_grand(os.path.join(DIR033, "out_bc_cpr.txt"))
    _, _, _, grand_adjk = parse_033_grand(os.path.join(DIR033, "out_adjk_cpr.txt"))
    subs_loc, cases_loc, wtm_loc, grand_loc = parse_033_grand(os.path.join(DIR033, "out_local_cpr.txt"))
    sk_000, b000 = parse_033_bonf2_case000(os.path.join(DIR033, "out_bonf2_case000.txt"))

    # Verify case 000 local U matches across out_local_cpr.txt and out_bonf2_case000.txt (head == cpr on case 000)
    assert cases_loc["000"] == b000["WTM_U"]
    assert subs_loc[("-", "-", "noEP")] == b000["WTM_U"]

    subs_c15, _, _ = parse_036_a2_cpr(os.path.join(DIR036, "out_a2_castling15.txt"))
    subs_ep16, wtm_ep16, grand_ep16 = parse_036_a2_cpr(os.path.join(DIR036, "out_a2_ep16.txt"))
    assert len(subs_c15) == 15 and len(subs_ep16) == 16
    assert tuple(sum(v[i] for v in subs_ep16.values()) for i in range(4)) == wtm_ep16
    assert tuple(2 * x for x in wtm_ep16) == grand_ep16

    subs_o17 = {**subs_c15, **subs_ep16}
    assert len(subs_o17) == 31
    for k, tup in subs_o17.items():
        assert tup[0] == subs_loc[k], f"U mismatch on {k}"
    o17_wtm = tuple(sum(v[i] for v in subs_o17.values()) for i in range(4))
    o17_grand = tuple(2 * x for x in o17_wtm)
    assert o17_grand[0] + b000["GRAND_U"] == grand_loc

    sk_le3, v_le3 = parse_036_modeb(os.path.join(DIR036, "out_modeb_le3.txt"))
    sk_eq4, v_eq4 = parse_036_modeb(os.path.join(DIR036, "out_modeb_eq4.txt"))

    mb_u = v_le3["GRAND_U_FAIL"] + v_eq4["GRAND_U_FAIL"]
    mb_s1 = v_le3["GRAND_S1_FAIL"] + v_eq4["GRAND_S1_FAIL"]
    mb_s2 = v_le3["GRAND_S2_FAIL"] + v_eq4["GRAND_S2_FAIL"]
    mb_b2 = v_le3["GRAND_B2_FAIL"] + v_eq4["GRAND_B2_FAIL"]
    assert mb_u - mb_s1 + mb_s2 == mb_b2

    # Per-square B2_pass (2 * WTM) on case 000
    sk_b2_pass_grand = {}
    for sq in sk_000:
        b2_all_wtm = sk_000[sq][3]
        b2_fail_wtm = sk_le3[sq][3] + sk_eq4[sq][3]
        assert b2_all_wtm > b2_fail_wtm
        sk_b2_pass_grand[sq] = 2 * (b2_all_wtm - b2_fail_wtm)
    assert sum(sk_b2_pass_grand.values()) == b000["GRAND_B2"] - mb_b2

    def sq_fr(sq):
        return ord(sq[0]) - ord("a"), int(sq[1])

    b2_pass_corner = sum(v for sq, v in sk_b2_pass_grand.items() if sq in ("a1", "h1", "a8", "h8"))
    b2_pass_edge = sum(
        v for sq, v in sk_b2_pass_grand.items()
        if (sq_fr(sq)[0] in (0, 7) or sq_fr(sq)[1] in (1, 8)) and sq not in ("a1", "h1", "a8", "h8")
    )
    b2_pass_rank18 = sum(v for sq, v in sk_b2_pass_grand.items() if sq_fr(sq)[1] in (1, 8))
    b2_pass_inner = sum(
        v for sq, v in sk_b2_pass_grand.items() if sq_fr(sq)[0] in (2, 3, 4, 5) and sq_fr(sq)[1] in (3, 4, 5, 6)
    )

    # Basis 18 features (must match calib_scan.cpp indices 0..17!)
    basis = [
        ("Z_BC", grand_bc, "033/out_bc_cpr.txt:GRAND_TOTAL"),
        ("Z_adjK", grand_adjk, "033/out_adjk_cpr.txt:GRAND_TOTAL"),
        ("Z_loc_000", b000["GRAND_U"], "033/out_bonf2_case000.txt:GRAND_U"),
        ("Z_S1_000", b000["GRAND_S1"], "033/out_bonf2_case000.txt:GRAND_S1"),
        ("Z_S2_000", b000["GRAND_S2"], "033/out_bonf2_case000.txt:GRAND_S2"),
        ("Z_loc_o17", o17_grand[0], "036/out_a2_{castling15,ep16}.txt:2*sum(A2_SUB_CPR U)"),
        ("Z_S1_o17", o17_grand[1], "036/out_a2_{castling15,ep16}.txt:2*sum(A2_SUB_CPR S1)"),
        ("Z_S2_o17", o17_grand[2], "036/out_a2_{castling15,ep16}.txt:2*sum(A2_SUB_CPR S2)"),
        ("Z_MB_U", mb_u, "036/out_modeb_{le3,eq4}.txt:sum(GRAND_U_FAIL)"),
        ("Z_MB_S1", mb_s1, "036/out_modeb_{le3,eq4}.txt:sum(GRAND_S1_FAIL)"),
        ("Z_MB_S2", mb_s2, "036/out_modeb_{le3,eq4}.txt:sum(GRAND_S2_FAIL)"),
        ("Z_MB_le3_B2", v_le3["GRAND_B2_FAIL"], "036/out_modeb_le3.txt:GRAND_B2_FAIL"),
        ("Z_loc_ep", grand_ep16[0], "036/out_a2_ep16.txt:A2_GRAND_CPR U"),
        ("Z_B2_ep", grand_ep16[3], "036/out_a2_ep16.txt:A2_GRAND_CPR B2"),
        ("Z_B2_pass_corner", b2_pass_corner, "033/out_bonf2_case000.txt - 036/out_modeb_{le3,eq4}.txt (a1,h1,a8,h8)"),
        ("Z_B2_pass_edge", b2_pass_edge, "033/out_bonf2_case000.txt - 036/out_modeb_{le3,eq4}.txt (non-corner edge)"),
        ("Z_B2_pass_rank18", b2_pass_rank18, "033/out_bonf2_case000.txt - 036/out_modeb_{le3,eq4}.txt (ranks 1,8)"),
        ("Z_B2_pass_inner", b2_pass_inner, "033/out_bonf2_case000.txt - 036/out_modeb_{le3,eq4}.txt (c3..f6)"),
    ]

    # Also verify exact derived totals from C31/C32/C35
    derived = {
        "N_local_cpr": grand_loc,
        "S1_all18_cpr": b000["GRAND_S1"] + o17_grand[1],
        "S2_all18_cpr": b000["GRAND_S2"] + o17_grand[2],
        "B2_000": b000["GRAND_B2"],
        "B2_o17_cpr": o17_grand[3],
        "A2_all18_B2_cpr": b000["GRAND_B2"] + o17_grand[3],
        "MB_B2_fail": mb_b2,
        "MB_B2_pass_000": b000["GRAND_B2"] - mb_b2,
        "N_036_comb_cpr": (b000["GRAND_B2"] - mb_b2) + o17_grand[3],
        "N_033_bonf2_comb_cpr": b000["GRAND_B2"] + o17_grand[0],
    }
    assert derived["A2_all18_B2_cpr"] == 1244939200273161469092607404393190380030179022
    assert derived["N_036_comb_cpr"] == 1003691218456927319167294463679949302684958638
    assert derived["N_033_bonf2_comb_cpr"] == 1253378825953507417429358323676194116579589426

    out = {
        "N_cpr_int_str": str(N_CPR),
        "basis_features": [
            {
                "index": i,
                "name": name,
                "numerator_int_str": str(val),
                "mu_exact_float": float(Fraction(val, N_CPR)),
                "source": src,
            }
            for i, (name, val, src) in enumerate(basis)
        ],
        "derived_totals": {
            k: {
                "numerator_int_str": str(v),
                "mu_exact_float": float(Fraction(v, N_CPR)),
            }
            for k, v in derived.items()
        },
    }
    out_path = os.path.join(DIR038, "exact_cpr_constants.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=2)
        f.write("\n")

    print(f"Wrote {out_path} ({len(basis)} basis features, all reconciliations PASS)")
    for item in out["basis_features"]:
        print(f"  [{item['index']:2d}] {item['name']:18s} num={item['numerator_int_str']:>46s}  mu={item['mu_exact_float']:.12f}")


if __name__ == "__main__":
    main()
