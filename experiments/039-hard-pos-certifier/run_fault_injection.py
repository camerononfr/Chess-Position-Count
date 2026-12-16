#!/usr/bin/env python3
"""run_fault_injection.py -- Experiment 039: Negative / Tamper Tests for verify_cert.py.

Verifies that verify_cert.py strictly REJECTS tampered, incomplete, aborted, or
falsely-claimed certificates (all 6 fault-injection cases MUST be rejected!).
"""

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CERTS_18 = BASE_DIR / "certificates_18.json"
VERIFY_PY = BASE_DIR / "verify_cert.py"


def run_verify(doc: dict, tag: str) -> tuple[int, str]:
    tmp_dir = Path(r"D:\tools\tmp\s3_cert")
    td = str(tmp_dir) if tmp_dir.exists() else None
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", dir=td, delete=False) as f:
        p = Path(f.name)
        json.dump(doc, f)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(VERIFY_PY), "--certs", str(p), "--strict-all-illegal"],
            capture_output=True, text=True,
        )
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    finally:
        try:
            p.unlink()
        except OSError:
            pass


def main() -> int:
    src = json.loads(CERTS_18.read_text(encoding="utf-8"))
    results = src["results"]

    def wrap(item):
        d = copy.deepcopy(src)
        d["results"] = [item]
        d["summary"]["total"] = 1
        d["summary"]["illegal"] = 1
        d["summary"]["unknown"] = 0
        return d

    tests = []

    # 1. Aborted KERNEL_EXHAUSTION certificate must be REJECTED
    t1 = copy.deepcopy(results[1])  # O1
    t1["certificate"]["stats"]["aborted"] = True
    tests.append(("T1_aborted_kernel_cert", wrap(t1)))

    # 2. Tampered legal position (pos13_e2) paired with Pos13's certificate must be REJECTED
    t2 = copy.deepcopy(results[0])  # Pos13
    t2["fen4"] = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K3b1Pq/8 w - -"
    tests.append(("T2_legal_pos_with_forged_cert", wrap(t2)))

    # 3. Starting position S0 claimed ILLEGAL must be REJECTED
    t3 = copy.deepcopy(results[4])  # O4
    t3["fen4"] = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
    tests.append(("T3_start_pos_claimed_illegal", wrap(t3)))

    # 4. RETRO_1PLY (O17) with its forced predecessor deleted must be REJECTED
    t4 = copy.deepcopy(results[17])  # O17
    t4["certificate"]["children"] = []
    t4["certificate"]["predecessor_count"] = 0
    tests.append(("T4_retro_missing_predecessor", wrap(t4)))

    # 5. Broken TEMPORAL_CYCLE chain (non-cyclic edge list) must be REJECTED
    t5 = copy.deepcopy(results[16])  # O16
    t5["certificate"]["refuted_classes"][0]["obstruction"]["cycle"][0]["to"] = "BOGUS_EVENT"
    tests.append(("T5_broken_temporal_cycle", wrap(t5)))

    # 6. Wrong kernel count claimed in stats must be REJECTED
    t6 = copy.deepcopy(results[10])  # O10 (48 kernels)
    t6["certificate"]["stats"]["total_kernels"] = 47
    tests.append(("T6_wrong_kernel_count", wrap(t6)))

    # 7. Layer 1 FORCED_SEALED_PROM_ROUTING on a position where sealing pawn was removed (O4 without d7)
    t7 = copy.deepcopy(results[4])  # O4
    t7["fen4"] = "2NRB3/1b2rp1q/1p2p1Qb/1r2P1N1/2b1N1PK/1k4nb/1Q1R2rN/B4B2 b - -"
    tests.append(("T7_layer1_unsealed_forgery", wrap(t7)))

    # 8. Empty JSON object {} must be REJECTED
    tests.append(("T8_empty_json_object", {}))

    # 9. JSON array root [] must be REJECTED
    tests.append(("T9_json_array_root", []))

    # 10. Valid schema header with empty results list under --strict-all-illegal must be REJECTED
    t10 = copy.deepcopy(src)
    t10["results"] = []
    tests.append(("T10_empty_results_strict", t10))

    all_ok = True
    lines = ["=== Fault-Injection Verification Suite for verify_cert.py ==="]
    for name, doc in tests:
        rc, out = run_verify(doc, name)
        passed = (rc != 0)
        if not passed:
            all_ok = False
        first_fail = next((ln for ln in out.splitlines() if "FAIL" in ln or "ERROR" in ln), out.splitlines()[0] if out else "")
        lines.append(f"[{'PASS (rejected)' if passed else 'FAIL (accepted!)'}] {name:30s} | rc={rc} | {first_fail}")
    lines.append(f"OVERALL: {'PASS' if all_ok else 'FAIL'} ({sum(1 for ln in lines[1:] if 'PASS' in ln)}/{len(tests)} tampered certs rejected)")
    report = "\n".join(lines) + "\n"
    sys.stdout.write(report)
    (BASE_DIR / "verify_fault_injection_output.txt").write_text(report, encoding="utf-8")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
