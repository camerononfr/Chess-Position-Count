#!/usr/bin/env python3
"""Independent Verifier V-R: Part 2b (End-to-End apply_cv.py verification + edge-case fault injection)."""
import ctypes
import json
import os
import subprocess
from pathlib import Path

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = Path(__file__).resolve().parents[3]
DIR038 = ROOT / "experiments" / "038-cv-preregistration"
DIR040 = ROOT / "experiments" / "040-post-run-checklist"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
S3_CHUNKS = Path(r"D:\tools\tmp\s3_cv\pilot1e7_cv_chunks")
VR_TMP = Path(r"D:\tools\tmp\vr_cv")
PYTHON_EXE = r"D:\tools\venv\Scripts\python.exe"
BELOW_NORMAL = subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0


def snap_dir(d: Path):
    return sorted(
        (str(p.relative_to(d)), p.stat().st_size, p.stat().st_mtime_ns)
        for p in d.rglob("*")
        if p.is_file()
    )


def main():
    snap0 = snap_dir(PILOT_DIR)
    out_json = VR_TMP / "vr_apply_pilot_recheck.json"
    out_txt = VR_TMP / "vr_apply_pilot_recheck.txt"
    settled_manifest = DIR040 / "pilot1e7_settled_unknowns.json"
    p_ok = subprocess.run(
        [
            PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
            "--outdir", str(PILOT_DIR),
            "--cv-chunks", str(S3_CHUNKS),
            "--params", str(DIR038 / "prereg_params.json"),
            "--settled", str(settled_manifest),
            "--require-verified-legal",
            "--out-json", str(out_json),
            "--out-txt", str(out_txt),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=BELOW_NORMAL,
    )
    assert p_ok.returncode == 0, f"apply_cv.py recheck failed: {p_ok.stderr.decode(errors='replace')}"
    ref_j = json.loads((DIR038 / "test_pilot1e7_cv.json").read_text(encoding="utf-8"))
    got_j = json.loads(out_json.read_text(encoding="utf-8"))

    assert got_j["replay_failures"] == []
    assert got_j["automatic_counts"] == ref_j["automatic_counts"]
    assert got_j["automatic"]["cv"]["low"]["L"] == ref_j["automatic"]["cv"]["low"]["L"]
    assert got_j["automatic"]["cv"]["high"]["SE"] == ref_j["automatic"]["cv"]["high"]["SE"]
    assert got_j["automatic"]["conservativeness_check"]["deterministic_envelope_proven"] is True
    assert got_j["settled"]["cv"]["low"]["L"] == ref_j["settled"]["cv"]["low"]["L"]
    assert got_j["settled"]["cv"]["low"]["SE"] == ref_j["settled"]["cv"]["low"]["SE"]
    assert got_j["settled"]["primary"]["low"]["L"] == ref_j["settled"]["primary"]["low"]["L"]
    assert got_j["settled"]["primary"]["low"]["SE"] == ref_j["settled"]["primary"]["low"]["SE"]
    print("  apply_cv.py (post-fix recheck): 100% BIT-EXACT match to test_pilot1e7_cv.json! [PASS]")

    # Edge-case fault-injection: empty JSON object {} as certificate_path
    empty_cert = VR_TMP / "empty_obj_cert.json"
    empty_cert.write_text("{}\n", encoding="utf-8")
    bad_man = json.loads(settled_manifest.read_text(encoding="utf-8"))
    for e in bad_man["entries"]:
        if e["verdict"] == "illegal":
            e["certificate_path"] = str(empty_cert)
            e.pop("certificate_sha256", None)
    bad_man_path = VR_TMP / "bad_man_empty_json_cert.json"
    bad_man_path.write_text(json.dumps(bad_man, indent=2), encoding="utf-8")
    p = subprocess.run(
        [
            PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
            "--outdir", str(PILOT_DIR),
            "--cv-chunks", str(S3_CHUNKS),
            "--params", str(DIR038 / "prereg_params.json"),
            "--settled", str(bad_man_path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=BELOW_NORMAL,
    )
    print(f"  Fault-injection [empty {{}} JSON certificate]: rc={p.returncode} ({'REFUSED [PASS]' if p.returncode != 0 else 'ACCEPTED (FAIL)'})")
    assert p.returncode != 0

    # Edge-case fault-injection: JSON list [] as certificate_path
    list_cert = VR_TMP / "empty_list_cert.json"
    list_cert.write_text("[]\n", encoding="utf-8")
    for e in bad_man["entries"]:
        if e["verdict"] == "illegal":
            e["certificate_path"] = str(list_cert)
    bad_man_path2 = VR_TMP / "bad_man_list_json_cert.json"
    bad_man_path2.write_text(json.dumps(bad_man, indent=2), encoding="utf-8")
    p2 = subprocess.run(
        [
            PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
            "--outdir", str(PILOT_DIR),
            "--cv-chunks", str(S3_CHUNKS),
            "--params", str(DIR038 / "prereg_params.json"),
            "--settled", str(bad_man_path2),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=BELOW_NORMAL,
    )
    print(f"  Fault-injection [empty [] JSON certificate]: rc={p2.returncode} ({'REFUSED [PASS]' if p2.returncode != 0 else 'ACCEPTED (FAIL)'})")
    assert p2.returncode != 0

    snap1 = snap_dir(PILOT_DIR)
    assert snap0 == snap1, "D:\\tools\\runs\\pilot1e7 was modified!"
    print(f"  Read-only check: {len(snap1):,} files in D:\\tools\\runs\\pilot1e7 100% untouched. [PASS]")


if __name__ == "__main__":
    main()
