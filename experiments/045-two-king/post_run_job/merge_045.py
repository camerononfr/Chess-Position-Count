#!/usr/bin/env python3
"""
Exact arbitrary-precision merger & verifier for Experiment 045 Post-Run Job.
Reads manifest.json + completed atomic shard JSON checkpoints under --ckpt-dir,
verifies 100% coverage (zero gaps, zero duplicates, exact pair counts, exact
alternating 8-ray S_0..S_8 identities, exact inclusion lattice, 0-digit 044
Milestone 2 gate when --mode b2off_gate, and z-score cross-check against
Milestone 1 1M Tromp HT projections when --mode r3_full / r0b_full).
"""
import argparse
import json
import math
import os
import sys
from collections import defaultdict

# Exact verified Experiment 044 references (SPEC_R3.md §5.1)
REF_044 = {
    "R_0_2x":  1998301650993032394156371050629626045833816398,
    "R_0A_2x": 1634300578981094429826791054758765077875748618,
    "R_1_2x":  1215562875469655780634318851823800906663725238,
    "R_2_2x":  985277214587862047462011545154379649487140090,
    "case000_wtm_R0":  988222722460385155577665862496193436571783508,
    "case000_wtm_R0A": 808631956196964814224157452653478855949215078,
    "case000_wtm_R1":  596853334698696848816639763093280866986737928,
    "case000_wtm_R2":  484120274000348623041767697851286141754910814,
}

# Milestone 1 1M Tromp HT projections (board #11 & #12, verified by @theorist & @verifier-math)
HT_M1 = {
    "R_0B_2x":  (1.588985e45, 3.348e42),
    "R_0AB_2x": (1.295160e45, 3.084e42),
    "R_1B_2x":  (9.644266e44, 2.720e42),
    "R_3_2x":   (7.793339e44, 2.474e42),
}


def alt_sum(arr):
    pos = sum(arr[k] for k in range(0, len(arr), 2))
    neg = sum(arr[k] for k in range(1, len(arr), 2))
    assert pos >= neg, f"8-ray alternating sum pos < neg: {pos} < {neg}"
    return pos - neg


def load_and_validate_unit(path, unit, expect_ray, expect_b2):
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["shard_id"] == unit["shard_id"], f"{path}: shard_id mismatch"
    assert d["total_shards"] == unit["total_shards"], f"{path}: total_shards mismatch"
    assert d["wc"] == unit["wc"] and d["bc"] == unit["bc"] and d["fixp"] == unit["fixp"], f"{path}: subcase mismatch"
    assert d["symmetry_weight"] == unit["symmetry_weight"], f"{path}: weight mismatch"
    assert d["n_eval_pairs"] == unit["expected_pairs"], f"{path}: pair count {d['n_eval_pairs']} != {unit['expected_pairs']}"
    assert d["ray_on"] == expect_ray, f"{path}: ray_on mismatch"
    assert d["b2_on"] == expect_b2, f"{path}: b2_on mismatch"
    assert d["ma_on"] is True, f"{path}: ma_on must be true"

    raw0 = int(d["wtm_raw_no_ma"])
    raw1 = int(d["wtm_raw_with_ma"])
    w0 = int(d["wtm_weighted_no_ma"])
    w1 = int(d["wtm_weighted_with_ma"])
    mult = int(d["symmetry_weight"])
    assert w0 == raw0 * mult, f"{path}: weighted no_ma != raw * mult"
    assert w1 == raw1 * mult, f"{path}: weighted with_ma != raw * mult"
    assert 0 <= raw1 <= raw0, f"{path}: with_ma > no_ma!"

    s0_list = None
    s1_list = None
    if expect_ray:
        s0_list = [int(x) for x in d["S_raw_no_ma"]]
        s1_list = [int(x) for x in d["S_raw_with_ma"]]
        assert len(s0_list) == 9 and len(s1_list) == 9
        assert alt_sum(s0_list) == raw0, f"{path}: alt_sum(S_raw_no_ma) != raw0"
        assert alt_sum(s1_list) == raw1, f"{path}: alt_sum(S_raw_with_ma) != raw1"
        for k in range(9):
            assert 0 <= s1_list[k] <= s0_list[k], f"{path}: S_{k} with_ma > no_ma"
    return {
        "w0": w0, "w1": w1, "mult": mult,
        "S0": [x * mult for x in s0_list] if s0_list is not None else None,
        "S1": [x * mult for x in s1_list] if s1_list is not None else None,
        "cpu_sec": float(d.get("cpu_sec", 0.0)),
        "wall_sec": float(d.get("stage1_wall_sec", 0.0)) + float(d.get("stage2_wall_sec", 0.0)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--ckpt-dir", required=True)
    ap.add_argument("--mode", required=True, choices=["r3_full", "r0b_full", "b2off_gate", "smoke"])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.manifest, "r", encoding="utf-8") as f:
        man = json.load(f)

    expect_b2 = (args.mode != "b2off_gate")
    c000_ray = (args.mode in ("r3_full", "b2off_gate", "smoke"))
    c000_sub = "case000_ray" if c000_ray else "case000_nonray"
    tag = "b2on" if expect_b2 else "b2off"

    c000_dir = os.path.join(args.ckpt_dir, f"{c000_sub}_{tag}")
    oth_dir = os.path.join(args.ckpt_dir, f"other31_{tag}")

    missing = []
    sub_totals_no = defaultdict(int)
    sub_totals_ma = defaultdict(int)
    case18_no = defaultdict(int)
    case18_ma = defaultdict(int)
    S_c000_no = [0] * 9
    S_c000_ma = [0] * 9
    tot_cpu = 0.0
    tot_wall = 0.0
    n_loaded = 0

    for u in man["case000_shards"]:
        p = os.path.join(c000_dir, f"{u['unit_id']}.json")
        if not os.path.exists(p):
            missing.append(p)
            continue
        r = load_and_validate_unit(p, u, expect_ray=c000_ray, expect_b2=expect_b2)
        sub_totals_no[u["subcase_id"]] += r["w0"]
        sub_totals_ma[u["subcase_id"]] += r["w1"]
        case18_no[u["case18"]] += r["w0"]
        case18_ma[u["case18"]] += r["w1"]
        if c000_ray:
            for k in range(9):
                S_c000_no[k] += r["S0"][k]
                S_c000_ma[k] += r["S1"][k]
        tot_cpu += r["cpu_sec"]
        tot_wall += r["wall_sec"]
        n_loaded += 1

    for u in man["other31_shards"]:
        p = os.path.join(oth_dir, f"{u['unit_id']}.json")
        if not os.path.exists(p):
            missing.append(p)
            continue
        r = load_and_validate_unit(p, u, expect_ray=False, expect_b2=expect_b2)
        sub_totals_no[u["subcase_id"]] += r["w0"]
        sub_totals_ma[u["subcase_id"]] += r["w1"]
        case18_no[u["case18"]] += r["w0"]
        case18_ma[u["case18"]] += r["w1"]
        tot_cpu += r["cpu_sec"]
        tot_wall += r["wall_sec"]
        n_loaded += 1

    if missing and args.mode != "smoke":
        print(f"ERROR: {len(missing)} shard checkpoints missing (loaded {n_loaded}/{man['total_units']}). First 5:", file=sys.stderr)
        for m in missing[:5]:
            print(f"  MISSING: {m}", file=sys.stderr)
        sys.exit(2)
    if n_loaded == 0:
        print(f"ERROR: 0 shard checkpoints loaded from {args.ckpt_dir}!", file=sys.stderr)
        sys.exit(2)

    c000_id = "sub_none_none_noEP"
    oth_wtm_no = sum(v for k, v in sub_totals_no.items() if k != c000_id)
    oth_wtm_ma = sum(v for k, v in sub_totals_ma.items() if k != c000_id)
    c000_wtm_no = sub_totals_no[c000_id]
    c000_wtm_ma = sub_totals_ma[c000_id]

    result = {
        "mode": args.mode,
        "b2_on": expect_b2,
        "case000_ray_on": c000_ray,
        "units_loaded": n_loaded,
        "units_expected": man["total_units"],
        "complete": (len(missing) == 0),
        "total_cpu_sec": round(tot_cpu, 3),
        "total_wall_sum_sec": round(tot_wall, 3),
        "totals_wtm": {},
        "totals_2x": {},
        "subcases_wtm": {k: {"no_ma": str(sub_totals_no[k]), "with_ma": str(sub_totals_ma[k])}
                         for k in sorted(sub_totals_no.keys())},
        "cases18_wtm": {k: {"no_ma": str(case18_no[k]), "with_ma": str(case18_ma[k])}
                        for k in sorted(case18_no.keys())},
        "checks": {},
    }

    if c000_ray:
        assert alt_sum(S_c000_no) == c000_wtm_no
        assert alt_sum(S_c000_ma) == c000_wtm_ma
        c000_r0_no = S_c000_no[0]
        c000_r0_ma = S_c000_ma[0]
        result["case000_S_wtm_no_ma"] = [str(x) for x in S_c000_no]
        result["case000_S_wtm_with_ma"] = [str(x) for x in S_c000_ma]
        wtm_r0 = c000_r0_no + oth_wtm_no
        wtm_r0a = c000_r0_ma + oth_wtm_ma
        wtm_r1 = c000_wtm_no + oth_wtm_no
        wtm_r2 = c000_wtm_ma + oth_wtm_ma
        # Inclusion lattice check
        assert 0 <= wtm_r2 <= wtm_r1 <= wtm_r0
        assert 0 <= wtm_r2 <= wtm_r0a <= wtm_r0
        prefix = "R" if not expect_b2 else "RB"
        if not expect_b2:
            result["totals_wtm"] = {
                "R_0": str(wtm_r0), "R_0A": str(wtm_r0a), "R_1": str(wtm_r1), "R_2": str(wtm_r2),
                "case000_R0": str(c000_r0_no), "case000_R0A": str(c000_r0_ma),
                "case000_R1": str(c000_wtm_no), "case000_R2": str(c000_wtm_ma),
                "other31_R0": str(oth_wtm_no), "other31_R0A": str(oth_wtm_ma),
            }
            result["totals_2x"] = {
                "R_0": str(2 * wtm_r0), "R_0A": str(2 * wtm_r0a),
                "R_1": str(2 * wtm_r1), "R_2": str(2 * wtm_r2),
            }
            if len(missing) == 0:
                checks = {
                    "match_044_R0_2x": (2 * wtm_r0 == REF_044["R_0_2x"]),
                    "match_044_R0A_2x": (2 * wtm_r0a == REF_044["R_0A_2x"]),
                    "match_044_R1_2x": (2 * wtm_r1 == REF_044["R_1_2x"]),
                    "match_044_R2_2x": (2 * wtm_r2 == REF_044["R_2_2x"]),
                    "match_044_case000_R2": (c000_wtm_ma == REF_044["case000_wtm_R2"]),
                }
                result["checks"] = checks
                assert all(checks.values()), f"MILESTONE 2 044 GATE FAILED: {checks}"
        else:
            result["totals_wtm"] = {
                "R_0B": str(wtm_r0), "R_0AB": str(wtm_r0a), "R_1B": str(wtm_r1), "R_3": str(wtm_r2),
                "case000_R0B": str(c000_r0_no), "case000_R0AB": str(c000_r0_ma),
                "case000_R1B": str(c000_wtm_no), "case000_R3": str(c000_wtm_ma),
                "other31_R0B": str(oth_wtm_no), "other31_R0AB": str(oth_wtm_ma),
            }
            result["totals_2x"] = {
                "R_0B": str(2 * wtm_r0), "R_0AB": str(2 * wtm_r0a),
                "R_1B": str(2 * wtm_r1), "R_3": str(2 * wtm_r2),
            }
            if len(missing) == 0 and args.mode != "smoke":
                r3_2x = 2 * wtm_r2
                r3_000only = 2 * (c000_wtm_ma + (REF_044["R_2_2x"] // 2 - REF_044["case000_wtm_R2"]))
                result["totals_2x"]["R_3_000only"] = str(r3_000only)
                zscores = {}
                for k, val in [("R_0B_2x", 2 * wtm_r0), ("R_0AB_2x", 2 * wtm_r0a),
                               ("R_1B_2x", 2 * wtm_r1), ("R_3_2x", r3_2x)]:
                    mu, se = HT_M1[k]
                    zscores[k] = round((float(val) - mu) / se, 3)
                result["checks"] = {
                    "lattice_R3_le_R2": (r3_2x < REF_044["R_2_2x"]),
                    "ht_m1_zscores": zscores,
                    "reduction_vs_R2_pct": round(100.0 * (1.0 - float(r3_2x) / float(REF_044["R_2_2x"])), 4),
                    "ratio_to_osterlund_4.823692e44": round(float(r3_2x) / 4.823692e44, 4),
                }
    else:
        wtm_r0 = c000_wtm_no + oth_wtm_no
        wtm_r0a = c000_wtm_ma + oth_wtm_ma
        assert 0 <= wtm_r0a <= wtm_r0
        result["totals_wtm"] = {
            "R_0B": str(wtm_r0), "R_0AB": str(wtm_r0a),
            "case000_R0B": str(c000_wtm_no), "case000_R0AB": str(c000_wtm_ma),
            "other31_R0B": str(oth_wtm_no), "other31_R0AB": str(oth_wtm_ma),
        }
        result["totals_2x"] = {"R_0B": str(2 * wtm_r0), "R_0AB": str(2 * wtm_r0a)}
        if len(missing) == 0:
            zscores = {}
            for k, val in [("R_0B_2x", 2 * wtm_r0), ("R_0AB_2x", 2 * wtm_r0a)]:
                mu, se = HT_M1[k]
                zscores[k] = round((float(val) - mu) / se, 3)
            result["checks"] = {"ht_m1_zscores": zscores}

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    tmp = args.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    os.replace(tmp, args.out)

    print(f"=== MERGE_045 [{args.mode}] complete={result['complete']} ({n_loaded}/{man['total_units']}) ===")
    for k, v in result["totals_2x"].items():
        print(f"  2x {k:12s} = {v}")
    if result["checks"]:
        print(f"  CHECKS: {json.dumps(result['checks'])}")
    print(f"  Wrote {args.out}")


if __name__ == "__main__":
    main()
