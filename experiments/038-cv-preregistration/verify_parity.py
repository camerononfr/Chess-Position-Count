#!/usr/bin/env python3
"""Experiment 038: Comprehensive parity, end-to-end, and fault-injection test suite.

Tests:
  1. Pure-Python math helpers (exact chi2_4 survival, exact Student-t quantiles).
  2. Row-by-row parity between `cv_scan.exe eval-fens` (C++) and `apply_cv.eval_cv4_py` (Python)
     across a diverse corpus (>8,000 FENs: all 2,851 pilot1e7 s2/selected.tsv + strided & edge-case
     FENs from Tromp 1M covering WTM/BTM, castling, EP incl. all m_cpr != m_full cases, ModeB fail/pass,
     K_far = 0..4, m_cpr > 1, m_bc_cpr == 0, m_bc_cpr > m_cpr).
  3. Exact numeric parity of production `cv_scan.exe` outputs (100 pilot1e7 chunks + Tromp 1M)
     against independent 18-feature `calib_scan.exe` outputs AND `036/mc_and_legal_5b_output.txt`.
  4. End-to-end `apply_cv.py` verification on unmodified `D:\\tools\\runs\\pilot1e7`
     (automatic baseline vs C21, full settlement vs C23, partial settlement vs C23-auto)
     and Tromp 1M external OOS validation.
  5. Fault-injection battery (read-only guard, unverified illegal, self-verified illegal,
     cert inside outdir, null moves --/Z0/0000/@@@@, wrong FEN, tampered CV chunk)
     + read-only filesystem audit of `D:\\tools\\runs\\pilot1e7`.
"""
from __future__ import annotations

import copy
import ctypes
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = Path(__file__).resolve().parents[2]
DIR038 = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR038))

import apply_cv  # noqa: E402

CV_SCAN_EXE = Path(r"D:\tools\builds\cv038\cv_scan.exe")
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
PILOT_CV_DIR = Path(r"D:\tools\tmp\s3_cv\pilot1e7_cv_chunks")
TROMP1M_CV_JSON = Path(r"D:\tools\tmp\s3_cv\tromp1m_cv.json")
CALIB_PILOT_JSON = Path(r"D:\tools\tmp\s3_cv\calib_pilot1e7.json")
CALIB_1M_JSON = Path(r"D:\tools\tmp\s3_cv\calib_1m.json")
TROMP1M_FENS = ROOT / "external" / "ChessPositionRanking" / "sortedRnd1mFENs"
SETTLED_FULL = ROOT / "experiments" / "040-post-run-checklist" / "pilot1e7_settled_unknowns.json"
SETTLED_PARTIAL = ROOT / "experiments" / "040-post-run-checklist" / "pilot1e7_settled_23legal_1unk.json"
PYTHON_EXE = sys.executable

N_CPR = 8726713169886222032347729969256422370854716254


def snapshot_dir(d: Path) -> list[tuple[str, int, int]]:
    snap = []
    for root, _, files in os.walk(d):
        for fn in files:
            p = Path(root) / fn
            st = p.stat()
            snap.append((str(p.relative_to(d)), st.st_size, st.st_mtime_ns))
    snap.sort()
    return snap


def test_math_helpers() -> None:
    print("[1/5] Testing pure-Python math helpers (Student-t, chi2_4)...")
    # Reference 0.975 quantiles of Student-t (standard statistical tables to 8+ digits)
    refs = [
        (1, 12.7062047364),
        (10, 2.22813885196),
        (99, 1.98421695151),
        (899, 1.96260626929),
    ]
    for df, expected in refs:
        got = apply_cv.student_t_quantile(df, 0.975)
        err = abs(got - expected)
        assert err < 1e-8, f"t_{df} mismatch: got {got}, expected {expected}"
        print(f"  t_{df:3d},0.975 = {got:.10f} (ref {expected:.10f}, err={err:.2e}) PASS")

    # Exact chi2_4 survival at 5% critical value 9.487729036781154 -> 0.05
    p_05 = apply_cv.chi2_survival_even(9.487729036781154, 4)
    assert abs(p_05 - 0.05) < 1e-12, f"chi2_4 p(9.4877)={p_05}"
    p_pil = apply_cv.chi2_survival_even(1.048, 4)
    assert abs(p_pil - (1.0 + 0.524) * math.exp(-0.524)) < 1e-15
    print(f"  chi2_4 survival at 9.487729 = {p_05:.12f} PASS")


def test_row_by_row_parity() -> None:
    print("\n[2/5] Testing row-by-row C++ (cv_scan eval-fens) vs Python (eval_cv4_py) parity...")
    assert CV_SCAN_EXE.is_file(), f"Missing {CV_SCAN_EXE}"
    fens: list[str] = []
    seen: set[str] = set()

    def add_fen(raw: str) -> None:
        f4 = " ".join(raw.split()[:4])
        if f4 not in seen:
            seen.add(f4)
            fens.append(f4)

    # All 2,851 pilot1e7 Stage-2 selected FENs
    with (PILOT_DIR / "s2" / "selected.tsv").open("r", encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                parts = ln.strip().split("\t", 4)
                add_fen(parts[4])
    n_pilot_s2 = len(fens)

    # Diverse sample from Tromp 1M: every 200th line (5,000) + ALL EP lines + first 500 castling lines
    ep_count = 0
    cstl_count = 0
    with TROMP1M_FENS.open("r", encoding="utf-8") as f:
        for idx, ln in enumerate(f):
            if not ln.strip():
                continue
            parts = ln.split()
            if idx % 200 == 0:
                add_fen(ln)
            elif parts[3] != "-":
                add_fen(ln)
                ep_count += 1
            elif parts[2] != "-" and cstl_count < 500:
                add_fen(ln)
                cstl_count += 1

    with tempfile.TemporaryDirectory(prefix="cv038_par_") as td:
        in_p = Path(td) / "fens.txt"
        out_p = Path(td) / "eval_cpp.tsv"
        in_p.write_text("\n".join(fens) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [str(CV_SCAN_EXE), "eval-fens", "--fens", str(in_p), "--out", str(out_p), "--priority", "below_normal"],
            capture_output=True,
            text=True,
            check=True,
        )
        print(f"  C++ eval-fens: {proc.stdout.strip()}")
        rows = out_p.read_text(encoding="utf-8").splitlines()
        assert len(rows) == len(fens) + 1, f"Row count mismatch: {len(rows)} vs {len(fens) + 1}"

        max_err = 0.0
        stats = {
            "total": 0, "wtm": 0, "btm": 0, "ep": 0, "cstl": 0,
            "nz_z0": 0, "nz_z1": 0, "nz_z2": 0, "nz_z3": 0,
            "m_cpr_gt1": 0, "m_bc_zero": 0, "m_bc_gt_m_cpr": 0,
            "m_cpr_ne_m_bc": 0, "modeb_zeroed": 0,
        }
        for raw_row in rows[1:]:
            cols = raw_row.split("\t")
            f4 = cols[0]
            mc_cpp, mbc_cpp = int(cols[1]), int(cols[2])
            z_cpp = [float(cols[3 + j]) for j in range(4)]

            z_py, mc_py, mbc_py = apply_cv.eval_cv4_py(f4)
            assert mc_cpp == mc_py, f"m_cpr mismatch on {f4}: cpp={mc_cpp} py={mc_py}"
            assert mbc_cpp == mbc_py, f"m_bc_cpr mismatch on {f4}: cpp={mbc_cpp} py={mbc_py}"
            for j in range(4):
                err = abs(z_cpp[j] - z_py[j])
                if err > max_err:
                    max_err = err
                assert err <= 1e-14, f"z[{j}] mismatch on {f4}: cpp={z_cpp[j]} py={z_py[j]} err={err}"

            stats["total"] += 1
            p4 = f4.split()
            if p4[1] == "w":
                stats["wtm"] += 1
            else:
                stats["btm"] += 1
            if p4[3] != "-":
                stats["ep"] += 1
            if p4[2] != "-":
                stats["cstl"] += 1
            if z_py[0] != 0.0:
                stats["nz_z0"] += 1
            if z_py[1] != 0.0:
                stats["nz_z1"] += 1
            if z_py[2] != 0.0:
                stats["nz_z2"] += 1
            if z_py[3] != 0.0:
                stats["nz_z3"] += 1
            if mc_py > 1:
                stats["m_cpr_gt1"] += 1
            if mbc_py == 0 and mc_py > 0:
                stats["m_bc_zero"] += 1
            if mbc_py > mc_py:
                stats["m_bc_gt_m_cpr"] += 1
            if mbc_py != mc_py:
                stats["m_cpr_ne_m_bc"] += 1

    print(
        f"  Verified {stats['total']:,} distinct FENs (pilot_s2={n_pilot_s2}, ep={stats['ep']}, cstl={stats['cstl']}, "
        f"wtm={stats['wtm']}, btm={stats['btm']})"
    )
    print(
        f"  Coverage: nz(Z0..Z3)=({stats['nz_z0']},{stats['nz_z1']},{stats['nz_z2']},{stats['nz_z3']}), "
        f"m_cpr>1={stats['m_cpr_gt1']}, m_bc!=m_cpr={stats['m_cpr_ne_m_bc']}, "
        f"m_bc==0={stats['m_bc_zero']}, m_bc>m_cpr={stats['m_bc_gt_m_cpr']}"
    )
    print(f"  Max |z_cpp - z_py| = {max_err:.3e}, 0 integer mismatches -> PASS")


def test_numeric_parity_against_calib_and_036() -> None:
    print("\n[3/5] Testing numeric parity of cv_scan.exe against calib_scan.exe and 036 ground truth...")
    # A. pilot1e7: 100 chunks summed vs calib_pilot1e7.json
    cal_p = json.loads(CALIB_PILOT_JSON.read_text(encoding="utf-8"))
    idx_map = {name: i for i, name in enumerate(cal_p["feature_names"])}
    # C3_p0_3f_B2o17_4f basis in 18-feature calib_scan:
    # Z0 = Z_loc_000 - Z_MB_U; Z1 = Z_S1_000 - Z_MB_S1; Z2 = Z_S2_000 - Z_MB_S2
    # Z3 = Z_loc_o17 - Z_S1_o17 + Z_S2_o17
    # Build linear transform M (4 x 18)
    M = [[0.0] * len(idx_map) for _ in range(4)]
    M[0][idx_map["Z_loc_000"]] = 1.0
    M[0][idx_map["Z_MB_U"]] = -1.0
    M[1][idx_map["Z_S1_000"]] = 1.0
    M[1][idx_map["Z_MB_S1"]] = -1.0
    M[2][idx_map["Z_S2_000"]] = 1.0
    M[2][idx_map["Z_MB_S2"]] = -1.0
    M[3][idx_map["Z_loc_o17"]] = 1.0
    M[3][idx_map["Z_S1_o17"]] = -1.0
    M[3][idx_map["Z_S2_o17"]] = 1.0

    def matvec(A, v):
        return [math.fsum(A[i][j] * v[j] for j in range(len(v))) for i in range(len(A))]

    def matmatT(A, S):
        # A * S * A^T
        k = len(A)
        m = len(S)
        AS = [[math.fsum(A[i][p] * S[p][j] for p in range(m)) for j in range(m)] for i in range(k)]
        return [[math.fsum(AS[i][p] * A[j][p] for p in range(m)) for j in range(k)] for i in range(k)]

    ch_files = sorted(PILOT_CV_DIR.glob("c*.cv.json"))
    assert len(ch_files) == 100, f"Expected 100 pilot CV chunks, found {len(ch_files)}"
    chunks = [json.loads(p.read_text(encoding="utf-8")) for p in ch_files]
    cal_chunks = cal_p["chunks"]
    assert len(cal_chunks) == 100

    max_rel = 0.0
    for c_idx, (cvc, calc) in enumerate(zip(chunks, cal_chunks)):
        assert cvc["draws"] == calc["draws"] and cvc["survivors"] == calc["survivors"] and cvc["candidates"] == calc["candidates"]
        exp_z = matvec(M, calc["sum_z"])
        exp_zw1 = matvec(M, calc["sum_zw"])
        exp_zz = matmatT(M, calc["sum_zz"])
        for j in range(4):
            rz = abs(cvc["sum_z"][j] - exp_z[j]) / max(1.0, abs(exp_z[j]))
            rzw = abs(cvc["sum_zw1"][j] - exp_zw1[j]) / max(1.0, abs(exp_zw1[j]))
            max_rel = max(max_rel, rz, rzw)
            assert rz < 1e-12 and rzw < 1e-12, f"Pilot chunk {c_idx} j={j}: rz={rz}, rzw={rzw}"
            for l in range(4):
                rzz = abs(cvc["sum_zz"][j][l] - exp_zz[j][l]) / max(1.0, abs(exp_zz[j][l]))
                max_rel = max(max_rel, rzz)
                assert rzz < 1e-11, f"Pilot chunk {c_idx} sum_zz[{j}][{l}]: rzz={rzz}"
        assert abs(cvc["sum_w1"] - calc["sum_w"]) / max(1.0, calc["sum_w"]) < 1e-13
        assert abs(cvc["sum_w1_sq"] - calc["sum_w2"]) / max(1.0, calc["sum_w2"]) < 1e-13
    print(f"  Pilot 1e7 (all 100 chunks individually vs 18-feat calib_scan): max rel diff = {max_rel:.3e} PASS")

    # B. Tromp 1M: tromp1m_cv.json vs calib_1m.json AND 036/mc_and_legal_5b_output.txt
    cv1m = json.loads(TROMP1M_CV_JSON.read_text(encoding="utf-8"))
    cal1m = json.loads(CALIB_1M_JSON.read_text(encoding="utf-8"))["chunks"][0]
    exp_z1 = matvec(M, cal1m["sum_z"])
    exp_zw1_1m = matvec(M, cal1m["sum_zw"])
    exp_zz1 = matmatT(M, cal1m["sum_zz"])
    max_rel_1m = 0.0
    for j in range(4):
        rz = abs(cv1m["sum_z"][j] - exp_z1[j]) / max(1.0, abs(exp_z1[j]))
        rzw = abs(cv1m["sum_zw1"][j] - exp_zw1_1m[j]) / max(1.0, abs(exp_zw1_1m[j]))
        max_rel_1m = max(max_rel_1m, rz, rzw)
        assert rz < 1e-13 and rzw < 1e-13
        for l in range(4):
            rzz = abs(cv1m["sum_zz"][j][l] - exp_zz1[j][l]) / max(1.0, abs(exp_zz1[j][l]))
            max_rel_1m = max(max_rel_1m, rzz)
            assert rzz < 1e-12
    print(f"  Tromp 1M (cv_scan vs 18-feat calib_scan): max rel diff = {max_rel_1m:.3e} PASS")

    # Independent cross-check vs experiments/036-further-exclusions/mc_and_legal_5b_output.txt:
    # a2_o17_B2 = 1.451543e+43, mb_pass_000_B2 = 9.853015e+44, comb_036_B2 = 9.998169e+44
    n1m = cv1m["draws"]
    sz1 = cv1m["sum_z"]
    o17_b2 = N_CPR * sz1[3] / n1m
    p0_b2 = N_CPR * (sz1[0] - sz1[1] + sz1[2]) / n1m
    comb_b2 = p0_b2 + o17_b2
    assert f"{o17_b2:.6e}" == "1.451543e+43", f"a2_o17_B2 mismatch: {o17_b2:.6e}"
    assert f"{p0_b2:.6e}" == "9.853015e+44", f"mb_pass_000_B2 mismatch: {p0_b2:.6e}"
    assert f"{comb_b2:.6e}" == "9.998169e+44", f"comb_036_B2 mismatch: {comb_b2:.6e}"
    print(
        f"  Tromp 1M vs 036/mc_and_legal_5b_output.txt: "
        f"a2_o17_B2={o17_b2:.6e}, mb_pass_000_B2={p0_b2:.6e}, comb_036_B2={comb_b2:.6e} (exact 7-digit match) PASS"
    )


def test_end_to_end_apply_cv() -> None:
    print("\n[4/5] Testing end-to-end apply_cv.py on pilot1e7 (full + partial settled) & Tromp 1M...")
    with tempfile.TemporaryDirectory(prefix="cv038_e2e_") as td:
        tdp = Path(td)
        # Full settled (all 24 unknowns settled)
        out_full = tdp / "pilot_full.json"
        subprocess.run(
            [
                PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
                "--outdir", str(PILOT_DIR),
                "--cv-chunks", str(PILOT_CV_DIR),
                "--settled", str(SETTLED_FULL),
                "--require-verified-legal",
                "--out-json", str(out_full),
            ],
            capture_output=True, text=True, check=True,
        )
        rf = json.loads(out_full.read_text(encoding="utf-8"))
        # Primary C21 & C23 exact digit checks
        ap = rf["automatic"]["primary"]
        assert f"{ap['low']['L']:.6e}" == "4.784024e+44"
        assert f"{ap['high']['L']:.6e}" == "4.823586e+44"
        assert f"{ap['interval95'][0]:.6e}" == "4.763805e+44"
        assert f"{ap['interval95'][1]:.6e}" == "4.835884e+44"

        sp = rf["settled"]["primary"]
        assert f"{sp['low']['L']:.6e}" == "4.823004e+44"
        assert f"{sp['low']['SE']:.4e}" == "6.3016e+41"
        assert f"{sp['interval95'][0]:.6e}" == "4.810653e+44"
        assert f"{sp['interval95'][1]:.6e}" == "4.835355e+44"

        # Secondary CV checks
        assert rf["diagnostics"]["gate_status"] == "PASS"
        assert rf["settled"]["conservativeness_check"]["deterministic_envelope_proven"] is True
        assert rf["automatic"]["conservativeness_check"]["deterministic_envelope_proven"] is True
        scv = rf["settled"]["cv"]
        assert abs(scv["low"]["achieved_r2_phase1"] - 0.46107) < 1e-4
        assert abs(scv["low"]["achieved_vr_phase1"] - 1.8555) < 1e-3
        print(
            f"  Pilot full settled: primary={sp['low']['L']:.6e} +- {sp['low']['SE']:.4e} | "
            f"CV={scv['low']['L']:.6e} +- {scv['low']['SE']:.4e} (R2={scv['low']['achieved_r2_phase1']:.5f}, "
            f"VR={scv['low']['achieved_vr_phase1']:.4f}x, chunk_VR={scv['low']['achieved_vr_chunk_empirical']:.4f}x) PASS"
        )

        # Partial settled (23 legal + 1 unknown)
        out_part = tdp / "pilot_part.json"
        subprocess.run(
            [
                PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
                "--outdir", str(PILOT_DIR),
                "--cv-chunks", str(PILOT_CV_DIR),
                "--settled", str(SETTLED_PARTIAL),
                "--out-json", str(out_part),
            ],
            capture_output=True, text=True, check=True,
        )
        rp = json.loads(out_part.read_text(encoding="utf-8"))
        pp = rp["settled"]["primary"]
        assert f"{pp['interval95'][0]:.6e}" == "4.810653e+44"
        assert f"{pp['interval95'][1]:.6e}" == "4.835884e+44"
        assert rp["settled"]["conservativeness_check"]["deterministic_envelope_proven"] is True
        print(
            f"  Pilot partial settled (23 legal, 1 unk): CV interval=[{rp['settled']['cv']['interval95'][0]:.6e}, "
            f"{rp['settled']['cv']['interval95'][1]:.6e}], cons_margin={rp['settled']['conservativeness_check']['upper_safety_margin']:.2f}x PASS"
        )

        # Tromp 1M external OOS
        out_1m = tdp / "tromp1m.json"
        subprocess.run(
            [
                PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
                "--mode", "1m",
                "--scan-json", str(TROMP1M_CV_JSON),
                "--out-json", str(out_1m),
            ],
            capture_output=True, text=True, check=True,
        )
        r1m = json.loads(out_1m.read_text(encoding="utf-8"))
        assert r1m["diagnostics"]["gate_status"] == "PASS"
        assert f"{r1m['cv']['L']:.6e}" == "4.813188e+44"
        assert abs(r1m["cv"]["achieved_r2_phase1"] - 0.45959) < 1e-4
        print(
            f"  Tromp 1M OOS: primary={r1m['primary']['L']:.6e} -> CV={r1m['cv']['L']:.6e} +- {r1m['cv']['SE']:.4e} "
            f"(R2={r1m['cv']['achieved_r2_phase1']:.5f}, VR={r1m['cv']['achieved_vr_phase1']:.4f}x) PASS"
        )


def test_fault_injection_and_readonly() -> None:
    print("\n[5/5] Running fault-injection battery and read-only audit on pilot1e7...")
    snap_before = snapshot_dir(PILOT_DIR)
    base_manifest = json.loads(SETTLED_FULL.read_text(encoding="utf-8"))

    def expect_fail(label: str, cmd: list[str], expect_substr: str) -> None:
        p = subprocess.run(cmd, capture_output=True, text=True)
        assert p.returncode != 0, f"{label}: unexpectedly succeeded!"
        msg = (p.stderr + "\n" + p.stdout).lower()
        assert expect_substr.lower() in msg, f"{label}: missing {expect_substr!r} in stderr={p.stderr!r}"
        print(f"  Fault [{label}] refused as expected PASS")

    with tempfile.TemporaryDirectory(prefix="cv038_fi_") as td:
        tdp = Path(td)
        # 1. Refusing output inside --outdir
        expect_fail(
            "out-json inside outdir",
            [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR),
             "--cv-chunks", str(PILOT_CV_DIR), "--out-json", str(PILOT_DIR / "results" / "bad.json")],
            "inside read-only",
        )
        expect_fail(
            "out-txt inside outdir",
            [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR),
             "--cv-chunks", str(PILOT_CV_DIR), "--out-txt", str(PILOT_DIR / "bad.txt")],
            "inside read-only",
        )

        # Find illegal entry and legal entry indices
        ill_idx = next(i for i, e in enumerate(base_manifest["entries"]) if e["verdict"] == "illegal")
        leg_idx = next(i for i, e in enumerate(base_manifest["entries"]) if e["verdict"] == "legal")

        def run_bad_manifest(name: str, mutator, substr: str) -> None:
            m = copy.deepcopy(base_manifest)
            mutator(m)
            mp = tdp / f"{name}.json"
            mp.write_text(json.dumps(m), encoding="utf-8")
            expect_fail(
                name,
                [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR),
                 "--cv-chunks", str(PILOT_CV_DIR), "--settled", str(mp)],
                substr,
            )

        run_bad_manifest("unverified_illegal", lambda m: m["entries"][ill_idx].update({"verified": False}), "unverified illegal")
        run_bad_manifest(
            "self_verified_illegal",
            lambda m: m["entries"][ill_idx].update({"prover": "V-K1", "verifier": "V-K1"}),
            "self-verified",
        )
        run_bad_manifest(
            "cert_inside_outdir",
            lambda m: m["entries"][ill_idx].update({"certificate_path": str(PILOT_DIR / "results" / "s2_results.txt"), "certificate_sha256": None}),
            "inside raw --outdir",
        )
        run_bad_manifest(
            "null_move_san",
            lambda m: m["entries"][leg_idx].update({"proof_san": "-- e5"}),
            "null move",
        )
        run_bad_manifest(
            "null_move_uci",
            lambda m: m["entries"][leg_idx].update({"proof_san": None, "proof_uci": "0000 e7e5"}),
            "null move",
        )
        run_bad_manifest(
            "wrong_target_fen",
            lambda m: m["entries"][leg_idx].update({"proof_san": "e4 e5"}),
            "mismatch",
        )

        # JSON certificate fault-injection + positive cert039-v1 check
        ill_fen = base_manifest["entries"][ill_idx]["fen"]
        for cname, payload, expect_s in (
            ("json_cert_empty_obj", "{}", "unrecognized json certificate"),
            ("json_cert_empty_list", "[]", "unrecognized json certificate"),
            ("json_cert_missing_fen", '{"verdict": "ILLEGAL"}', "missing target fen"),
            ("json_cert_unknown_verdict", json.dumps({"fen4": ill_fen, "verdict": "UNKNOWN"}), "expected 'illegal'"),
        ):
            cp = tdp / f"cert_{cname}.json"
            cp.write_text(payload, encoding="utf-8")
            run_bad_manifest(
                cname,
                lambda m, p=cp: m["entries"][ill_idx].update({"certificate_path": str(p), "certificate_sha256": None}),
                expect_s,
            )

        # Positive check: cert039-v1 collection using 'fen4' key MUST be accepted
        good_cert = tdp / "cert039_valid.json"
        good_cert.write_text(json.dumps({"schema_version": "cert039-v1", "results": [{"fen4": ill_fen, "verdict": "ILLEGAL"}]}), encoding="utf-8")
        m_good = copy.deepcopy(base_manifest)
        m_good["entries"][ill_idx].update({"certificate_path": str(good_cert), "certificate_sha256": None})
        mp_good = tdp / "manifest_good_cert039.json"
        mp_good.write_text(json.dumps(m_good), encoding="utf-8")
        subprocess.run(
            [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR),
             "--cv-chunks", str(PILOT_CV_DIR), "--settled", str(mp_good)],
            capture_output=True, text=True, check=True,
        )
        print("  Positive [cert039-v1 fen4 JSON certificate] accepted PASS")

        # Lemma 3 Condition (i) counterexample check (n=100, pi=0.999, |U|=10, m_i=1, c_i=0.02)
        n_cx, pi_cx, u1_cx, ci_cx = 100, 0.999, 10.0, 0.02
        ci_low_cx = ci_cx - 2.0 * u1_cx / (n_cx * pi_cx)
        dv2_cx = (1.0 / (n_cx * n_cx)) * (1.0 - pi_cx) / (pi_cx * pi_cx)
        dv1_lb_cx = (1.0 / (n_cx * (n_cx - 1) * pi_cx)) * ci_low_cx
        assert dv2_cx + dv1_lb_cx < 0.0, f"Expected Lemma 3 Cond(i) to reject counterexample, got {dv2_cx + dv1_lb_cx}"
        print(f"  Lemma 3 Cond(i) counterexample check (dv2+dv1_lb={dv2_cx + dv1_lb_cx:.3e} < 0) PASS")

        # Tampered CV chunk tests (seed mismatch, altered sum_w1)
        bad_cv = tdp / "bad_cv_chunks"
        shutil.copytree(PILOT_CV_DIR, bad_cv)
        c0_p = bad_cv / "c000000.cv.json"
        c0_orig = json.loads(c0_p.read_text(encoding="utf-8"))

        c0_seed = copy.deepcopy(c0_orig)
        c0_seed["seed"] = 999999
        c0_p.write_text(json.dumps(c0_seed), encoding="utf-8")
        expect_fail(
            "tampered_chunk_seed",
            [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR), "--cv-chunks", str(bad_cv)],
            "seed",
        )

        c0_w1 = copy.deepcopy(c0_orig)
        c0_w1["sum_w1"] = c0_w1["sum_w1"] + 1.0
        c0_p.write_text(json.dumps(c0_w1), encoding="utf-8")
        expect_fail(
            "tampered_chunk_sum_w1",
            [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR), "--cv-chunks", str(bad_cv)],
            "sum_w1 parity",
        )

        c0_mm = copy.deepcopy(c0_orig)
        c0_mm["m_cpr_mismatches"] = 1
        c0_p.write_text(json.dumps(c0_mm), encoding="utf-8")
        expect_fail(
            "nonzero_m_cpr_mismatches",
            [PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"), "--outdir", str(PILOT_DIR), "--cv-chunks", str(bad_cv)],
            "m_cpr_mismatches",
        )

    snap_after = snapshot_dir(PILOT_DIR)
    assert snap_before == snap_after, "D:\\tools\\runs\\pilot1e7 was modified!"
    print(f"  Read-only audit: {len(snap_before)} files in {PILOT_DIR} 100% untouched PASS")


def main() -> int:
    test_math_helpers()
    test_row_by_row_parity()
    test_numeric_parity_against_calib_and_036()
    test_end_to_end_apply_cv()
    test_fault_injection_and_readonly()
    print("\nALL VERIFY_PARITY CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
