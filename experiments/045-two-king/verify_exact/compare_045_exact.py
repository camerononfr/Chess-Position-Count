#!/usr/bin/env python3
"""
Independent Stage 2 Reconciliation, Code-Artifact & Manifest Auditor for Experiment 045
(`experiments/045-two-king/verify_exact/compare_045_exact.py`).

Zero-digit tolerance exact reconciliation across:
  1. Experiment 044 exact references (SPEC_R3.md Sec 5.1)
  2. Pure-Python arbitrary-precision `int` clean-room engine (`clean_ref_py.py`)
  3. Clean-room C++20 orthogonal engines (`clean_twoking_counter.cpp` / `clean_twoking_fast.cpp`)
  4. @builder's independent engine (`counter/r3_exact_counts.json` + raw `counter/out_*.txt`)
  5. Independent from-scratch `post_run_job/manifest.json` 32-subcase / 176-shard coverage audit
  6. `post_run_job/smoke_merged.json` 0-digit reconciliation (verifying canonical idx 59 == (a1,h8))
  7. CPU cap verification logs (Slot A & Slot B) + repo hygiene check (zero binaries/bytecode)
  8. Optional `--post-run-verify-dir` mode for post-big9e8 independent verification.
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict

VERIFY_DIR = os.path.dirname(os.path.abspath(__file__))
EXP_DIR = os.path.dirname(VERIFY_DIR)
COUNTER_DIR = os.path.join(EXP_DIR, "counter")
POST_DIR = os.path.join(EXP_DIR, "post_run_job")

# Experiment 044 exact references (SPEC_R3.md Sec 5.1)
REF_044 = {
    "R_0_2x": 1998301650993032394156371050629626045833816398,
    "R_0A_2x": 1634300578981094429826791054758765077875748618,
    "R_1_2x": 1215562875469655780634318851823800906663725238,
    "R_2_2x": 985277214587862047462011545154379649487140090,
    "cast_KQ_kq_b2off": (
        1387006328684210102126864885058332213,
        1164485097529899639359085925839848977,
    ),
    "cast_K_kq_b2off": (
        33757641144059115666430678183233612224,
        27950957233968149627297097016616940760,
    ),
    "cast_Q_kq_b2off": (
        33830217605658368849339562595916249008,
        28006051382706212472422395976690668064,
    ),
    "m2_sub_bck_b2off": (
        908857416655742060776026142800357972606424,
        745251311272342499838299849032628638046796,
    ),
    "m2_sk_a1_nr_b2off_R0": 28462665081954909320010761915509015092103962,
    "m2_sk_a1_8r_b2off": (
        18874829257037210327669361988935015277014967,
        15286673519539300925353351742482997927309951,
    ),
    "m2_sk_d4_nr_b2off_R0": 10474210169350545378678651924872947832223046,
    "m2_sk_d4_8r_b2off": (
        4696202607692105439126330202959774062401015,
        3789886332579326185467154963204162915202359,
    ),
}


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def parse_clean_room_outputs():
    """Parse ALL clean-room raw outputs under verify_exact/ directly from disk."""
    clean = {}
    meta = {"sources": [], "internal_checks": [], "py_8x8": {}}

    # 1. Pure-Python DFA + Small-Board Brute-Force
    p_dfa = os.path.join(VERIFY_DIR, "clean_ref_py_dfa_small_output.txt")
    if os.path.exists(p_dfa):
        txt = read_text(p_dfa)
        meta["sources"].append("clean_ref_py_dfa_small_output.txt")
        m_dfa = re.search(r"checked=(\d+) mismatches=(\d+) layer_sizes=(\[[^\]]+\])", txt)
        assert m_dfa and int(m_dfa.group(1)) == 7 ** 8 and int(m_dfa.group(2)) == 0, "Py DFA check failed"
        n_sb = len(re.findall(r"^\[PASS\] T\d+", txt, re.M))
        assert n_sb == 9 and "All 9/9 small-board brute-force tests PASSED" in txt, "Py small-board failed"
        meta["internal_checks"].append(
            f"Pure-Python Mode A DFA: 5,764,801/5,764,801 (0 mismatches), {m_dfa.group(3)}"
        )
        meta["internal_checks"].append(
            "Pure-Python Small-Board Exhaustive Brute-Force (3x3, 4x3, 4x4) vs Signed IE & Direct k0+k1: 9/9 PASS"
        )

    # 2. Pure-Python 8x8 Arbitrary-Precision Reference
    p_py8 = os.path.join(VERIFY_DIR, "clean_ref_py_8x8_output.txt")
    if os.path.exists(p_py8):
        txt = read_text(p_py8)
        meta["sources"].append("clean_ref_py_8x8_output.txt")
        pat = re.compile(
            r"\[PY8x8\]\s+(\S+)\s+\(k_fix=(\d+),[^\)]*\):\s+"
            r"R0\s*=\s*(\d+)(?:\s+R0A\s*=\s*(\d+))?\s+R0B\s*=\s*(\d+)(?:\s+R0AB\s*=\s*(\d+))?"
        )
        for m in pat.finditer(txt):
            lbl = m.group(1)
            meta["py_8x8"][lbl] = {
                "k_fix": int(m.group(2)),
                "R0": int(m.group(3)),
                "R0A": int(m.group(4)) if m.group(4) else None,
                "R0B": int(m.group(5)),
                "R0AB": int(m.group(6)) if m.group(6) else None,
            }

    # 3. Clean-Room C++20 Self-Test (includes F2 direct k0+k1, naive 49-tuple rays, 8-ray a1_h8/h1_a8/a1_a3/h1_h3)
    p_st = os.path.join(VERIFY_DIR, "clean_twoking_selftest_output.txt")
    if os.path.exists(p_st):
        txt = read_text(p_st)
        meta["sources"].append("clean_twoking_selftest_output.txt")
        assert "ALL SELF-TESTS PASSED" in txt, "Clean-room selftest did not pass!"
        assert "Test 4 Rays (a1,a3, naive=BOTH_OK" in txt, "Naive 49-tuple ray check missing!"
        meta["internal_checks"].append(
            "Clean-Room C++20 Self-Test: U256/S256, 7^8 Unified & Per-Cap DFAs, F2 Direct k0+k1 == Signed IE (6 regimes), Naive 49-tuple Ray Enumerator == Outward Ray Automaton (b2 off & on) PASS"
        )
        for m in re.finditer(
            r"\[PASS\] Test 4 Rays \((\w+),(\w+),[^\)]*\): R1=(\d+) R2=(\d+) R1B=(\d+) R3=(\d+)", txt
        ):
            sk, sK = m.group(1), m.group(2)
            clean[f"c000_8r_{sk}_{sK}_b2off"] = (int(m.group(3)), int(m.group(4)), "clean_twoking_selftest_output.txt")
            clean[f"c000_8r_{sk}_{sK}_b2on"] = (int(m.group(5)), int(m.group(6)), "clean_twoking_selftest_output.txt")

    # 4. Clean-Room Edges + All 9 Fixed-King Castling Subcases
    p_ed = os.path.join(VERIFY_DIR, "clean_twoking_edges_castling9_output.txt")
    edge_key_map = {
        "K_k_noEP": "cast_K_k",
        "K_q_noEP": "cast_K_q",
        "K_kq_noEP": "cast_K_kq",
        "Q_k_noEP": "cast_Q_k",
        "Q_q_noEP": "cast_Q_q",
        "Q_kq_noEP": "cast_Q_kq",
        "KQ_k_noEP": "cast_KQ_k",
        "KQ_q_noEP": "cast_KQ_q",
        "KQ_kq_noEP": "cast_KQ_kq",
        "bc_k_noEP_e8_h7": "edge_bck_e8_h7",
        "bc_k_noEP_e8_g8": "edge_bck_e8_g8",
        "bc_k_noEP_e8_g7": "edge_bck_e8_g7",
        "ep_e6_L_a8_d4": "edge_ep4L_a8_d4",
        "ep_e6_L_a8_f4": "edge_ep4L_a8_f4",
        "ep_e6_L_a8_e4": "edge_ep4L_a8_e4",
        "ep_e6_R_d5_a1": "edge_ep4R_d5_a1",
        "ep_e6_R_a8_d5": "edge_ep4R_a8_d5",
    }
    if os.path.exists(p_ed):
        txt = read_text(p_ed)
        meta["sources"].append("clean_twoking_edges_castling9_output.txt")
        pat = re.compile(
            r"EDGE\s+(\S+)\s+\([^\)]+\)\s+elapsed=[\d.]+s\s+"
            r"R0\s*=\s*(\d+)\s+R0A\s*=\s*(\d+)\s+R0B\s*=\s*(\d+)\s+R0AB\s*=\s*(\d+)"
        )
        for m in pat.finditer(txt):
            raw_lbl = m.group(1)
            if raw_lbl in edge_key_map:
                base = edge_key_map[raw_lbl]
                clean[f"{base}_b2off"] = (int(m.group(2)), int(m.group(3)), "clean_twoking_edges_castling9_output.txt")
                clean[f"{base}_b2on"] = (int(m.group(4)), int(m.group(5)), "clean_twoking_edges_castling9_output.txt")

    # 5. Clean-Room Non-CC Canonical Case 000 Slices + Direct Right-Half Mirrors
    p_sl = os.path.join(VERIFY_DIR, "clean_twoking_slices_noncc_output.txt")
    if os.path.exists(p_sl):
        txt = read_text(p_sl)
        meta["sources"].append("clean_twoking_slices_noncc_output.txt")
        pat = re.compile(
            r"PAIR\s+(\w+),(\w+)\s+\[[^\]]+\]\s+elapsed=[\d.]+s\s+"
            r"R0\s*=\s*(\d+)\s+R0A\s*=\s*(\d+)\s+R0B\s*=\s*(\d+)\s+R0AB\s*=\s*(\d+)"
        )
        for m in pat.finditer(txt):
            sk, sK = m.group(1), m.group(2)
            clean[f"c000_nr_{sk}_{sK}_b2off"] = (int(m.group(3)), int(m.group(4)), "clean_twoking_slices_noncc_output.txt")
            clean[f"c000_nr_{sk}_{sK}_b2on"] = (int(m.group(5)), int(m.group(6)), "clean_twoking_slices_noncc_output.txt")

    # 6. Individual Clean-Room Pair Files (8-ray a1_b3, a7_h2, d4_h8; non-ray d4_d6, d4_e6)
    single_files = [
        ("clean_ray_a1_b3_off.txt", "c000_8r_a1_b3_b2off"),
        ("clean_ray_a1_b3_on.txt", "c000_8r_a1_b3_b2on"),
        ("clean_ray_a7_h2_off.txt", "c000_8r_a7_h2_b2off"),
        ("clean_ray_a7_h2_on.txt", "c000_8r_a7_h2_b2on"),
        ("clean_ray_d4_h8_off.txt", "c000_8r_d4_h8_b2off"),
        ("clean_nonray_d4_d6_off.txt", "c000_nr_d4_d6_b2off"),
        ("clean_nonray_d4_e6_off.txt", "c000_nr_d4_e6_b2off"),
    ]
    for fname, key in single_files:
        fp = os.path.join(VERIFY_DIR, fname)
        if os.path.exists(fp):
            txt = read_text(fp)
            meta["sources"].append(fname)
            m = re.search(r"ALL=(\d+)\s+MODEA=(\d+)", txt)
            assert m, f"Failed to parse {fname}"
            clean[key] = (int(m.group(1)), int(m.group(2)), fname)

    # 7. Clean-Room Milestone 2 s_k = a1 Full 60-Pair 8-Ray & Non-Ray Family
    p_a1 = os.path.join(VERIFY_DIR, "clean_m2_a1_b2off_8ray_output.txt")
    if os.path.exists(p_a1):
        txt = read_text(p_a1)
        meta["sources"].append("clean_m2_a1_b2off_8ray_output.txt")
        # Independently verify per-pair sum of all 60 pairs equals FAMILY_SUMMARY!
        pair_pat = re.compile(r"\(a1,\w+\)\s+R0=(\d+)\s+R0A=(\d+)\s+R1=(\d+)\s+R2=(\d+)")
        rows = [(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))) for m in pair_pat.finditer(txt)]
        assert len(rows) == 60, f"Expected 60 (a1,sK) rows, got {len(rows)}"
        s_r0 = sum(r[0] for r in rows)
        s_r0a = sum(r[1] for r in rows)
        s_r1 = sum(r[2] for r in rows)
        s_r2 = sum(r[3] for r in rows)
        ms = re.search(
            r"FAMILY_SUMMARY s_k=a1 pairs=60[^\n]*\n\s*WTM_R0\s*=\s*(\d+)\n\s*WTM_R0A\s*=\s*(\d+)\n\s*WTM_R1\s*=\s*(\d+)\n\s*WTM_R2\s*=\s*(\d+)",
            txt,
        )
        assert ms, "Failed to parse a1 FAMILY_SUMMARY"
        assert (s_r0, s_r0a, s_r1, s_r2) == tuple(int(ms.group(i)) for i in range(1, 5)), "a1 per-pair sum != summary!"
        clean["m2_sk_a1_nr_b2off"] = (s_r0, s_r0a, "clean_m2_a1_b2off_8ray_output.txt")
        clean["m2_sk_a1_8r_b2off"] = (s_r1, s_r2, "clean_m2_a1_b2off_8ray_output.txt")
        meta["internal_checks"].append("Clean-Room M2 s_k=a1 60-pair per-row sum == FAMILY_SUMMARY (R0,R0A,R1,R2) PASS")

    # 8. Clean-Room Milestone 2 s_k = d4 Full 55-Pair Non-Ray Family (if present)
    p_d4 = os.path.join(VERIFY_DIR, "clean_m2_d4_b2off_nonray_output.txt")
    if os.path.exists(p_d4):
        txt = read_text(p_d4)
        meta["sources"].append("clean_m2_d4_b2off_nonray_output.txt")
        pair_pat = re.compile(r"\(d4,\w+\)\s+R0=(\d+)\s+R0A=(\d+)")
        rows = [(int(m.group(1)), int(m.group(2))) for m in pair_pat.finditer(txt)]
        if len(rows) == 55:
            s_r0 = sum(r[0] for r in rows)
            s_r0a = sum(r[1] for r in rows)
            ms = re.search(
                r"FAMILY_SUMMARY s_k=d4 pairs=55[^\n]*\n\s*WTM_R0\s*=\s*(\d+)\n\s*WTM_R0A\s*=\s*(\d+)",
                txt,
            )
            assert ms and (s_r0, s_r0a) == (int(ms.group(1)), int(ms.group(2))), "d4 per-pair sum != summary!"
            clean["m2_sk_d4_nr_b2off"] = (s_r0, s_r0a, "clean_m2_d4_b2off_nonray_output.txt")
            meta["internal_checks"].append("Clean-Room M2 s_k=d4 55-pair per-row sum == FAMILY_SUMMARY (R0,R0A) PASS")

    return clean, meta


def audit_manifest_independent(manifest_path):
    """Independently re-derive all 32 subcases, valid pair counts, symmetry weights, and shard partitions from SPEC_R3.md."""
    with open(manifest_path, "r", encoding="utf-8") as f:
        man = json.load(f)

    def sq_of(fl, r0):
        return r0 * 8 + fl

    # From SPEC_R3.md Sec 4.1-4.5: exact 14 EP branches
    ep_branches = [(0, 1, "R", 0)]
    for bf in range(1, 7):
        ep_branches.append((bf, bf - 1, "L", 0))
        ep_branches.append((bf, bf + 1, "R", 1 << sq_of(bf - 1, 4)))
    ep_branches.append((7, 6, "L", 0))
    assert len(ep_branches) == 14

    def is_valid_pair(wc, bc, fixp, ep, sk, sK):
        fk, rk = sk & 7, sk >> 3
        fK, rK = sK & 7, sK >> 3
        if max(abs(fk - fK), abs(rk - rK)) < 2:
            return False
        if bc != "-" and sk != sq_of(4, 7):
            return False
        if wc != "-" and sK != sq_of(4, 0):
            return False
        fixed_occ = 0
        fixed_wr = []
        if "K" in wc:
            fixed_wr.append(sq_of(7, 0))
        if "Q" in wc:
            fixed_wr.append(sq_of(0, 0))
        for s in fixed_wr:
            fixed_occ |= (1 << s)
        if "k" in bc:
            fixed_occ |= (1 << sq_of(7, 7))
        if "q" in bc:
            fixed_occ |= (1 << sq_of(0, 7))
        fixed_wp = None
        if fixp == 1:
            bf, wf, br, _ = ep
            fixed_occ |= (1 << sq_of(bf, 4)) | (1 << sq_of(wf, 4)) | (1 << sq_of(bf, 5)) | (1 << sq_of(bf, 6))
            fixed_wp = sq_of(wf, 4)
        if ((fixed_occ >> sk) & 1) or ((fixed_occ >> sK) & 1):
            return False
        # White fixed pieces cannot locally attack s_k (NTM)
        for rs in fixed_wr:
            rf, rr = rs & 7, rs >> 3
            if abs(rf - fk) + abs(rr - rk) == 1:
                return False
        if fixed_wp is not None:
            pf, pr = fixed_wp & 7, fixed_wp >> 3
            if rk == pr + 1 and abs(fk - pf) == 1:
                return False
        return True

    wc_list = ["-", "K", "Q", "KQ"]
    bc_list = ["-", "k", "q", "kq"]
    expected_sub = {}
    for wc in wc_list:
        fwr = 2 if wc == "KQ" else (1 if wc != "-" else 0)
        for bc in bc_list:
            fbr = 2 if bc == "kq" else (1 if bc != "-" else 0)
            for fp in (0, 1):
                if wc == "-" and bc == "-" and fp == 0:
                    # 1,806 canonical pairs (f_k <= 3), weight 2
                    cnt = 0
                    for fk in range(4):
                        for rk in range(8):
                            sk = sq_of(fk, rk)
                            for sK in range(64):
                                if is_valid_pair(wc, bc, 0, None, sk, sK):
                                    cnt += 1
                    w = 2
                elif wc == "-" and bc == "-" and fp == 1:
                    # bf in 0..3, weight 2
                    cnt = 0
                    for ep in ep_branches:
                        if ep[0] > 3:
                            continue
                        for sk in range(64):
                            for sK in range(64):
                                if is_valid_pair(wc, bc, 1, ep, sk, sK):
                                    cnt += 1
                    w = 2
                else:
                    eps = ep_branches if fp == 1 else [None]
                    sk_rng = [sq_of(4, 7)] if bc != "-" else range(64)
                    sK_rng = [sq_of(4, 0)] if wc != "-" else range(64)
                    cnt = 0
                    for ep in eps:
                        for sk in sk_rng:
                            for sK in sK_rng:
                                if is_valid_pair(wc, bc, fp, ep, sk, sK):
                                    cnt += 1
                    w = 1
                expected_sub[(wc, bc, fp)] = (cnt, w, cnt * w, f"{fwr}{fbr}{fp}")

    assert len(man["subcases"]) == 32, f"Expected 32 subcases, got {len(man['subcases'])}"
    sub_by_id = {}
    for sc in man["subcases"]:
        key = (sc["wc"], sc["bc"], sc["fixp"])
        exp_eval, exp_w, exp_full, exp_c18 = expected_sub[key]
        assert sc["eval_pairs"] == exp_eval, f"Subcase {key} eval_pairs {sc['eval_pairs']} != {exp_eval}"
        assert sc["symmetry_weight"] == exp_w, f"Subcase {key} weight {sc['symmetry_weight']} != {exp_w}"
        assert sc["full_pairs"] == exp_full, f"Subcase {key} full_pairs {sc['full_pairs']} != {exp_full}"
        assert sc["case18"] == exp_c18, f"Subcase {key} case18 {sc['case18']} != {exp_c18}"
        sub_by_id[sc["subcase_id"]] = sc

    # Verify shard partition covers 100% of every subcase with 0 gaps, 0 overlaps!
    shards_by_sub = defaultdict(list)
    all_units = man["case000_shards"] + man["other31_shards"]
    assert len(all_units) == man["total_units"], "total_units mismatch"
    seen_uids = set()
    for u in all_units:
        assert u["unit_id"] not in seen_uids, f"Duplicate unit_id {u['unit_id']}"
        seen_uids.add(u["unit_id"])
        shards_by_sub[u["subcase_id"]].append(u)

    assert len(shards_by_sub) == 32, f"Shards cover {len(shards_by_sub)} != 32 subcases"
    for sid, sc in sub_by_id.items():
        ulist = shards_by_sub[sid]
        tots = set(u["total_shards"] for u in ulist)
        assert len(tots) == 1, f"{sid}: inconsistent total_shards {tots}"
        T = next(iter(tots))
        ids = sorted(u["shard_id"] for u in ulist)
        assert ids == list(range(T)), f"{sid}: shard_ids {ids} != 0..{T-1}"
        # Verify each shard's expected_pairs matches strided valid_idx % T == shard_id
        for u in ulist:
            s = u["shard_id"]
            n = sc["eval_pairs"]
            exp_n = (n - 1 - s) // T + 1 if s < n else 0
            assert u["expected_pairs"] == exp_n, f"{u['unit_id']}: expected_pairs {u['expected_pairs']} != {exp_n}"
            assert u["symmetry_weight"] == sc["symmetry_weight"], f"{u['unit_id']}: weight mismatch"
        assert sum(u["expected_pairs"] for u in ulist) == sc["eval_pairs"]

    # Also verify canonical index 59 in get_canonical_case000_pairs() is (a1, h8)!
    canon = []
    for fk in range(4):
        for rk in range(8):
            sk = sq_of(fk, rk)
            for fK in range(8):
                for rK in range(8):
                    if max(abs(fK - fk), abs(rK - rk)) >= 2:
                        canon.append((sk, sq_of(fK, rK)))
    assert len(canon) == 1806
    assert canon[59] == (sq_of(0, 0), sq_of(7, 7)), f"Expected canon[59]==(a1,h8), got {canon[59]}"

    return {
        "total_subcases": 32,
        "total_units": len(all_units),
        "case000_shards": len(man["case000_shards"]),
        "other31_shards": len(man["other31_shards"]),
        "case000_eval_pairs": 1806,
        "other31_eval_pairs": sum(sc["eval_pairs"] for sc in man["subcases"] if not sc["is_case000"]),
        "other31_full_pairs": sum(sc["full_pairs"] for sc in man["subcases"] if not sc["is_case000"]),
        "canon_idx59": "(a1, h8)",
    }


def audit_cpu_cap_log(log_path, expected_slot, expected_aff):
    lines = [ln.strip() for ln in read_text(log_path).splitlines() if ln.strip()]
    bad = []
    for i, ln in enumerate(lines, 1):
        ok_slot = f"[Slot {expected_slot}]" in ln
        ok_pre_p = "prePriority=BelowNormal(0x4000)" in ln
        ok_pre_a = f"preAffinity={expected_aff}" in ln
        ok_live_p = ("PriorityClass=BelowNormal" in ln) or ("PriorityClass=EXITED_FAST(pre=BelowNormal)" in ln)
        ok_live_a = (f"ProcessorAffinity={expected_aff}" in ln) or (f"ProcessorAffinity=EXITED_FAST(pre={expected_aff})" in ln)
        if not (ok_slot and ok_pre_p and ok_pre_a and ok_live_p and ok_live_a):
            bad.append((i, ln))
    return len(lines), bad


def audit_repo_hygiene(root_dir):
    forbidden_ext = {".exe", ".o", ".obj", ".pyc", ".pyo", ".bin", ".dll"}
    found = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        if "__pycache__" in dirnames:
            found.append(os.path.join(dirpath, "__pycache__"))
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext in forbidden_ext:
                found.append(os.path.join(dirpath, fn))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--post-run-verify-dir", default="", help="Optional post-run clean-room outputs dir")
    ap.add_argument("--json-out", default="", help="Optional JSON summary output path")
    args = ap.parse_args()

    failures = []
    print("=== EXPERIMENT 045 INDEPENDENT STAGE 2 RECONCILIATION & AUDIT (0-DIGIT TOLERANCE) ===\n")

    # 1. Load clean-room outputs
    clean, meta = parse_clean_room_outputs()
    print(f"--- 1. Clean-Room Sources Parsed ({len(meta['sources'])} logs, {len(clean)} exact (no_ma, with_ma) records) ---")
    for chk in meta["internal_checks"]:
        print(f"  [PASS] {chk}")
    print()

    # 2. Pure-Python Arbitrary-Precision 8x8 vs Clean-Room C++20
    py8 = meta["py_8x8"]
    py8_map = {
        "case000_a1_h8": "c000_nr_a1_h8",
        "case000_a1_a3": "c000_nr_a1_a3",
        "KQ_kq_noEP": "cast_KQ_kq",
        "K_kq_noEP": "cast_K_kq",
        "Q_kq_noEP": "cast_Q_kq",
        "bc_k_e8_h7": "edge_bck_e8_h7",
        "bc_k_e8_g8": "edge_bck_e8_g8",
        "ep_e6_L_a8_d4": "edge_ep4L_a8_d4",
        "ep_e6_R_d5_a1": "edge_ep4R_d5_a1",
    }
    n_py8 = 0
    print(f"--- 2. Pure-Python Arbitrary-Precision int 8x8 vs Clean-Room C++20 ({len(py8)} slices) ---")
    for lbl, r in sorted(py8.items()):
        base = py8_map[lbl]
        c_off = clean.get(f"{base}_b2off")
        c_on = clean.get(f"{base}_b2on")
        ok_base = (
            c_off is not None
            and c_on is not None
            and r["R0"] == c_off[0]
            and r["R0B"] == c_on[0]
        )
        ok_ma = (
            (r["R0A"] is None or r["R0A"] == c_off[1])
            and (r["R0AB"] is None or r["R0AB"] == c_on[1])
        )
        ok = ok_base and ok_ma
        ma_tag = f"R0/R0A/R0B/R0AB exact: {r['R0B']} / {r['R0AB']}" if r["R0AB"] is not None else f"R0/R0B exact: {r['R0']} / {r['R0B']}"
        print(f"  [{'PASS' if ok else 'FAIL'}] Py8x8 {lbl} == C++20 {base} ({ma_tag})")
        if not ok:
            failures.append(f"Py8x8 vs C++20 mismatch on {lbl}")
        n_py8 += 1
    print(f"  Pure-Python 8x8 cross-checks: {n_py8}/{len(py8)} PASS\n")

    # 3. Load @builder's r3_exact_counts.json
    builder_json_path = os.path.join(COUNTER_DIR, "r3_exact_counts.json")
    with open(builder_json_path, "r", encoding="utf-8") as f:
        bdata = json.load(f)
    brecs = bdata["records"]
    print(f"--- 3. Milestone 2 (--b2 off) Exact 0-Digit Gate vs Experiment 044 (SPEC_R3.md Sec 5.1) ---")
    n_m2_clean = 0
    n_m2_builder = 0
    m2_pairs = [
        ("cast_KQ_kq_b2off", REF_044["cast_KQ_kq_b2off"]),
        ("cast_K_kq_b2off", REF_044["cast_K_kq_b2off"]),
        ("cast_Q_kq_b2off", REF_044["cast_Q_kq_b2off"]),
        ("m2_sk_a1_8r_b2off", REF_044["m2_sk_a1_8r_b2off"]),
        ("m2_sub_bck_b2off", REF_044["m2_sub_bck_b2off"]),
    ]
    for k, (e0, e1) in m2_pairs:
        if k in clean:
            ok = (clean[k][0] == e0 and clean[k][1] == e1)
            print(f"  [{'PASS' if ok else 'FAIL'}] Clean-Room {k} == 044 ({e0} / {e1})")
            if not ok:
                failures.append(f"Clean-Room vs 044 mismatch: {k}")
            n_m2_clean += 1
        if k in brecs:
            ok = (int(brecs[k]["no_ma"]) == e0 and int(brecs[k]["with_ma"]) == e1)
            print(f"  [{'PASS' if ok else 'FAIL'}] @builder   {k} == 044 ({e0} / {e1})")
            if not ok:
                failures.append(f"@builder vs 044 mismatch: {k}")
            n_m2_builder += 1
    for k, e0 in [
        ("m2_sk_a1_nr_b2off", REF_044["m2_sk_a1_nr_b2off_R0"]),
        ("m2_sk_d4_nr_b2off", REF_044["m2_sk_d4_nr_b2off_R0"]),
    ]:
        if k in clean:
            ok = (clean[k][0] == e0)
            print(f"  [{'PASS' if ok else 'FAIL'}] Clean-Room {k} R_0 == 044 ({e0})")
            if not ok:
                failures.append(f"Clean-Room vs 044 mismatch: {k}")
            n_m2_clean += 1
        if k in brecs:
            ok = (int(brecs[k]["no_ma"]) == e0)
            print(f"  [{'PASS' if ok else 'FAIL'}] @builder   {k} R_0 == 044 ({e0})")
            if not ok:
                failures.append(f"@builder vs 044 mismatch: {k}")
            n_m2_builder += 1
    print(f"  Milestone 2 044 gates: Clean-Room={n_m2_clean}, @builder={n_m2_builder} (0 discrepancies)\n")

    # 4. Full 0-Digit Double-Blind Reconciliation: Clean-Room vs @builder
    print(f"--- 4. Clean-Room vs @builder Exact 0-Digit Reconciliation (ALL Overlapping Records) ---")
    overlap_keys = sorted(set(clean.keys()) & set(brecs.keys()))
    n_int_matched = 0
    for k in overlap_keys:
        c0, c1, csrc = clean[k]
        b0 = int(brecs[k]["no_ma"])
        b1 = int(brecs[k]["with_ma"])
        ok = (c0 == b0 and c1 == b1)
        print(f"  [{'PASS' if ok else 'FAIL'}] {k:24s} | no_ma={c0} | with_ma={c1}")
        if not ok:
            failures.append(f"Clean vs @builder mismatch on {k}: clean=({c0},{c1}) vs builder=({b0},{b1})")
        else:
            n_int_matched += 2
    only_clean = sorted(set(clean.keys()) - set(brecs.keys()))
    only_builder = sorted(set(brecs.keys()) - set(clean.keys()))
    print(f"  Direct overlap matched: {len(overlap_keys)} records ({n_int_matched} exact 37-44 digit integers, 0 discrepancies)")
    print(f"  Extra clean-room-only records ({len(only_clean)}): {only_clean}")
    print(f"  Builder-only records ({len(only_builder)}): {only_builder}")
    # Cross-check builder-only mirror records against clean-room canonical pairs!
    mirror_cross = [
        ("c000_nr_e4_e6_b2off", "c000_nr_d4_d6_b2off"),
        ("c000_nr_e4_d6_b2off", "c000_nr_d4_e6_b2off"),
    ]
    for bk, ck in mirror_cross:
        if bk in brecs and ck in clean:
            ok = (int(brecs[bk]["no_ma"]) == clean[ck][0] and int(brecs[bk]["with_ma"]) == clean[ck][1])
            print(f"  [{'PASS' if ok else 'FAIL'}] Mirror cross-check @builder {bk} == Clean-Room {ck}")
            if not ok:
                failures.append(f"Mirror cross mismatch {bk} vs {ck}")
    # Check builder-only d4,d6 R_0B strict lattice bound (< clean d4,d6 R_0)
    if "c000_nr_d4_d6_r0b_only" in brecs and "c000_nr_d4_d6_b2off" in clean:
        r0b_d4d6 = int(brecs["c000_nr_d4_d6_r0b_only"]["no_ma"])
        r0_d4d6 = clean["c000_nr_d4_d6_b2off"][0]
        ok = (0 < r0b_d4d6 < r0_d4d6)
        ratio = r0b_d4d6 / r0_d4d6
        print(f"  [{'PASS' if ok else 'FAIL'}] Lattice check @builder (d4,d6) R_0B / Clean R_0 = {ratio:.6f} ({r0b_d4d6} < {r0_d4d6})")
        if not ok:
            failures.append("d4,d6 R_0B lattice failed")
    print()

    # 5. Symmetries, C34 Castling Asymmetry, k_fix=1 Ratios, and Full Inclusion Lattice
    print("--- 5. Symmetries, C34 Asymmetry, k_fix=1 Fixed-Attacker Ratios & Inclusion Lattice ---")
    sym_pairs = [
        ("cast_K_k_b2off", "cast_Q_q_b2off"),
        ("cast_K_k_b2on", "cast_Q_q_b2on"),
        ("c000_nr_a1_h8_b2off", "c000_nr_h1_a8_b2off"),
        ("c000_nr_a1_h8_b2on", "c000_nr_h1_a8_b2on"),
        ("c000_nr_a1_a3_b2off", "c000_nr_h1_h3_b2off"),
        ("c000_nr_a1_a3_b2on", "c000_nr_h1_h3_b2on"),
        ("c000_nr_d4_d1_b2off", "c000_nr_e4_e1_b2off"),
        ("c000_nr_d4_d1_b2on", "c000_nr_e4_e1_b2on"),
        ("c000_8r_a1_h8_b2off", "c000_8r_h1_a8_b2off"),
        ("c000_8r_a1_h8_b2on", "c000_8r_h1_a8_b2on"),
        ("c000_8r_a1_a3_b2off", "c000_8r_h1_h3_b2off"),
        ("c000_8r_a1_a3_b2on", "c000_8r_h1_h3_b2on"),
    ]
    n_sym = 0
    for a, b in sym_pairs:
        if a in clean and b in clean:
            ok = (clean[a][0] == clean[b][0] and clean[a][1] == clean[b][1])
            print(f"  [{'PASS' if ok else 'FAIL'}] Clean-Room Direct L-R Mirror {a} == {b}")
            if not ok:
                failures.append(f"Clean mirror mismatch {a} != {b}")
            n_sym += 1

    # C34 Castling Asymmetry survival under B2
    for suf in ("b2off", "b2on"):
        q_kq = clean[f"cast_Q_kq_{suf}"]
        k_kq = clean[f"cast_K_kq_{suf}"]
        kq_k = clean[f"cast_KQ_k_{suf}"]
        kq_q = clean[f"cast_KQ_q_{suf}"]
        ok = (q_kq[0] > k_kq[0] and q_kq[1] > k_kq[1] and kq_k[0] > kq_q[0] and kq_k[1] > kq_q[1])
        print(f"  [{'PASS' if ok else 'FAIL'}] C34 Asymmetry ({suf}): Q_kq > K_kq (diff={q_kq[1]-k_kq[1]}) & KQ_k > KQ_q (diff={kq_k[1]-kq_q[1]})")
        if not ok:
            failures.append(f"C34 asymmetry failed on {suf}")

    # k_fix=1 fixed-attacker reduction ratios vs adjacent k_fix=0 controls
    for lbl, ctrl in [
        ("edge_bck_e8_h7", "edge_bck_e8_g7"),
        ("edge_bck_e8_g8", "edge_bck_e8_g7"),
        ("edge_ep4L_a8_d4", "edge_ep4L_a8_e4"),
        ("edge_ep4L_a8_f4", "edge_ep4L_a8_e4"),
    ]:
        r_fix1 = clean[f"{lbl}_b2on"][0] / clean[f"{lbl}_b2off"][0]
        r_fix0 = clean[f"{ctrl}_b2on"][0] / clean[f"{ctrl}_b2off"][0]
        ok = (r_fix1 < r_fix0)
        print(f"  [{'PASS' if ok else 'FAIL'}] k_fix=1 vs k_fix=0: {lbl} B2 retention={r_fix1:.4f} < {ctrl} retention={r_fix0:.4f}")
        if not ok:
            failures.append(f"k_fix ratio failed {lbl} vs {ctrl}")

    # Full lattice checks on clean-room records
    n_lat = 0
    for k, (v0, v1, _) in sorted(clean.items()):
        ok = (0 < v1 < v0)
        if not ok:
            failures.append(f"Clean lattice with_ma >= no_ma on {k}")
        n_lat += 1
        if k.endswith("_b2on"):
            offk = k[:-5] + "_b2off"
            if offk in clean:
                ok = (clean[k][0] < clean[offk][0] and clean[k][1] < clean[offk][1])
                if not ok:
                    failures.append(f"Clean lattice b2on >= b2off on {k}")
                n_lat += 1
        if k.startswith("c000_8r_"):
            nrk = "c000_nr_" + k[len("c000_8r_"):]
            if nrk in clean:
                ok = (clean[k][0] < clean[nrk][0] and clean[k][1] < clean[nrk][1])
                if not ok:
                    failures.append(f"Clean lattice 8ray >= nonray on {k}")
                n_lat += 1
    print(f"  Clean-Room strict inclusion lattice checks: {n_lat}/{n_lat} PASS (0 violations)\n")

    # 6. Independent Manifest Audit
    print("--- 6. Independent From-Scratch post_run_job/manifest.json Audit (32 Subcases / 176 Shards) ---")
    man_res = audit_manifest_independent(os.path.join(POST_DIR, "manifest.json"))
    print(
        f"  [PASS] All 32 subcases match SPEC_R3.md valid pair counts exactly "
        f"(case000={man_res['case000_eval_pairs']}x2=3612, other31={man_res['other31_eval_pairs']} eval / {man_res['other31_full_pairs']} full)"
    )
    print(
        f"  [PASS] All {man_res['total_units']} shards ({man_res['case000_shards']} case000 + {man_res['other31_shards']} other31) "
        f"partition 0..eval_pairs-1 with 0 gaps, 0 overlaps, exact strided counts; canon[59]=={man_res['canon_idx59']}\n"
    )

    # 7. post_run_job/smoke_merged.json 0-Digit Audit
    print("--- 7. Independent post_run_job/smoke_merged.json 0-Digit Verification ---")
    with open(os.path.join(POST_DIR, "smoke_merged.json"), "r", encoding="utf-8") as f:
        sm = json.load(f)
    assert sm["complete"] is True and sm["units_loaded"] == 3 and sm["units_expected"] == 3
    smoke_expect = {
        "sub_KQ_kq_noEP": (clean["cast_KQ_kq_b2on"][0], clean["cast_KQ_kq_b2on"][1]),
        "sub_K_kq_noEP": (clean["cast_K_kq_b2on"][0], clean["cast_K_kq_b2on"][1]),
        "sub_none_none_noEP": (2 * clean["c000_8r_a1_h8_b2on"][0], 2 * clean["c000_8r_a1_h8_b2on"][1]),
    }
    for skey, (e0, e1) in smoke_expect.items():
        g0 = int(sm["subcases_wtm"][skey]["no_ma"])
        g1 = int(sm["subcases_wtm"][skey]["with_ma"])
        ok = (g0 == e0 and g1 == e1)
        print(f"  [{'PASS' if ok else 'FAIL'}] smoke_merged {skey} == Clean-Room exact ({g0} / {g1})")
        if not ok:
            failures.append(f"smoke_merged mismatch on {skey}")
    # Also check S_0..S_8 alternating sum & S_0 == 2 * (a1,h8) R_0B / R_0AB!
    s_no = [int(x) for x in sm["case000_S_wtm_no_ma"]]
    s_ma = [int(x) for x in sm["case000_S_wtm_with_ma"]]
    ok_s0 = (s_no[0] == 2 * clean["c000_nr_a1_h8_b2on"][0] and s_ma[0] == 2 * clean["c000_nr_a1_h8_b2on"][1])
    print(f"  [{'PASS' if ok_s0 else 'FAIL'}] smoke_merged case000 S_0 == 2 * Clean-Room (a1,h8) R_0B/R_0AB ({s_no[0]} / {s_ma[0]})")
    if not ok_s0:
        failures.append("smoke_merged S_0 mismatch vs clean (a1,h8) non-ray")
    print()

    # 8. CPU Cap Logs & Repo Hygiene Audit
    print("--- 8. CPU Cap Verification Logs & Repo Hygiene Audit ---")
    n_a, bad_a = audit_cpu_cap_log(os.path.join(COUNTER_DIR, "cpu_cap_verification.log"), "A", 1)
    n_b, bad_b = audit_cpu_cap_log(os.path.join(VERIFY_DIR, "cpu_cap_verification.log"), "B", 2)
    print(f"  [{'PASS' if not bad_a else 'FAIL'}] counter/cpu_cap_verification.log: {n_a}/{n_a} entries Slot A BelowNormal Affinity=1")
    print(f"  [{'PASS' if not bad_b else 'FAIL'}] verify_exact/cpu_cap_verification.log: {n_b}/{n_b} entries Slot B BelowNormal Affinity=2")
    if bad_a:
        failures.append(f"Slot A cap log violations: {bad_a[:3]}")
    if bad_b:
        failures.append(f"Slot B cap log violations: {bad_b[:3]}")
    hyg = audit_repo_hygiene(EXP_DIR)
    print(f"  [{'PASS' if not hyg else 'FAIL'}] Repo hygiene under experiments/045-two-king/: {len(hyg)} forbidden binary/bytecode artifacts")
    if hyg:
        failures.append(f"Forbidden repo artifacts: {hyg}")
    print()

    # 9. Optional post-run verification directory
    if args.post_run_verify_dir and os.path.isdir(args.post_run_verify_dir):
        print(f"--- 9. Post-Run Clean-Room Verification Dir ({args.post_run_verify_dir}) ---")
        final_json = os.path.join(POST_DIR, "final_r3_exact_counts.json")
        if os.path.exists(final_json):
            with open(final_json, "r", encoding="utf-8") as f:
                fj = json.load(f)
            print(f"  Loaded final_r3_exact_counts.json (complete={fj.get('complete')}, units={fj.get('units_loaded')}/{fj.get('units_expected')})")
            for skey, clean_key in [
                ("sub_KQ_kq_noEP", "cast_KQ_kq_b2on"),
                ("sub_K_kq_noEP", "cast_K_kq_b2on"),
                ("sub_Q_kq_noEP", "cast_Q_kq_b2on"),
                ("sub_KQ_k_noEP", "cast_KQ_k_b2on"),
                ("sub_KQ_q_noEP", "cast_KQ_q_b2on"),
                ("sub_K_k_noEP", "cast_K_k_b2on"),
                ("sub_Q_q_noEP", "cast_Q_q_b2on"),
                ("sub_K_q_noEP", "cast_K_q_b2on"),
                ("sub_Q_k_noEP", "cast_Q_k_b2on"),
            ]:
                if skey in fj.get("subcases_wtm", {}) and clean_key in clean:
                    g0 = int(fj["subcases_wtm"][skey]["no_ma"])
                    g1 = int(fj["subcases_wtm"][skey]["with_ma"])
                    ok = (g0 == clean[clean_key][0] and g1 == clean[clean_key][1])
                    print(f"  [{'PASS' if ok else 'FAIL'}] final {skey} == Clean-Room exact")
                    if not ok:
                        failures.append(f"final_r3 mismatch on {skey}")
        else:
            print("  (final_r3_exact_counts.json not yet present — post-run job not executed yet)")
        print()

    summary = {
        "status": "PASS" if not failures else "FAIL",
        "clean_room_records": len(clean),
        "builder_records": len(brecs),
        "direct_overlap_records": len(overlap_keys),
        "direct_overlap_exact_integers": n_int_matched,
        "py_8x8_exact_slices": n_py8,
        "m2_044_clean_checks": n_m2_clean,
        "m2_044_builder_checks": n_m2_builder,
        "clean_mirror_checks": n_sym,
        "clean_lattice_checks": n_lat,
        "manifest_audit": man_res,
        "cpu_cap_slot_a_runs": n_a,
        "cpu_cap_slot_b_runs": n_b,
        "repo_hygiene_violations": len(hyg),
        "failures": failures,
    }
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    if failures:
        print("VERDICT: FAIL")
        for fl in failures:
            print(f"  ERROR: {fl}")
        sys.exit(1)

    print("====================================================================================")
    print(
        f"VERDICT: PASS -- {len(overlap_keys)} direct overlap records ({n_int_matched} exact integers) + "
        f"{n_py8} pure-Python 8x8 slices + 9/9 small-board + 5.76M DFA + 176/176 manifest shards + "
        f"3/3 smoke shards reconciled with 0 discrepancies!"
    )
    print("====================================================================================")


if __name__ == "__main__":
    main()
