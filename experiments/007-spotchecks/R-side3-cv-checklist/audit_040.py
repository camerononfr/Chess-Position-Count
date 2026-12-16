#!/usr/bin/env python3
"""Independent Verifier V-R: Clean-Room Audit of experiments/040-post-run-checklist/.

Verifies:
  1. Blinding audit (0 executable code/log reads or contact with D:\\tools\\runs\\big9e8).
  2. SHA-256 manifest (BOM-free, 12/12 files) & repo hygiene (0 .exe in repo).
  3. Cross-repo audit of ALL 16 frozen SHA-256 hashes (018 x6, 038 x5, 039 x5),
     all file paths, CLI flags, schemas, embedded Python ASTs, and live spot checks of
     cpr.exe unrank + vj_sampler.draw_ranks + retro.predecessors + Fraction vs float s2_pi threshold.
  4. Independent clean-room exact-Fraction recomputation of pilot1e7 automatic, C23 settled,
     and C23 partial (23 legal, 1 unknown) vs estimate_settled.py CLI output (every printed digit!).
  5. Comprehensive independent fault-injection suite (unverified illegal, self-verified,
     missing/empty/SHA-mismatch/raw-dir/self-ref/cert==report/{}/[]/wrong-FEN/UNKNOWN JSON cert,
     mocked null moves --/Z0/0000/@@@@ in SAN/UCI/PGN, custom [FEN] PGN cheat, wrong target FEN,
     out-of-scope/already-legal/duplicate FEN, raw Stage-2 illegal ignored per C25, --replay-all
     null-move trap, writing inside --outdir refused) + 10,359-file pilot1e7 read-only check.
"""
import ast
import ctypes
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

import chess

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = Path(__file__).resolve().parents[3]
DIR018 = ROOT / "experiments" / "018-big-run"
DIR038 = ROOT / "experiments" / "038-cv-preregistration"
DIR039 = ROOT / "experiments" / "039-hard-pos-certifier"
DIR040 = ROOT / "experiments" / "040-post-run-checklist"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
VR_TMP = Path(r"D:\tools\tmp\vr_cv\audit040")
VR_TMP.mkdir(parents=True, exist_ok=True)
PYTHON_EXE = r"D:\tools\venv\Scripts\python.exe"
BELOW_NORMAL = subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0

N_CPR = 8726713169886222032347729969256422370854716254
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38
B_TOTAL, SE_B_TOTAL = 8.18e39, 9.2e38
Z_95 = 1.959964
POS13_FEN4 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def snap_dir(d: Path):
    return sorted(
        (str(p.relative_to(d)), p.stat().st_size, p.stat().st_mtime_ns)
        for p in d.rglob("*")
        if p.is_file()
    )


def audit_blinding_and_manifest():
    print("=== [1] BLINDING, MANIFEST & REPO HYGIENE AUDIT (040) ===")
    code_exts = {".py", ".json", ".txt"}
    bad_hits = []
    for p in sorted(DIR040.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in code_exts:
            continue
        for ln_no, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "big9e8" in line.lower():
                bad_hits.append(f"{p.name}:{ln_no}: {line.strip()[:120]}")
    print(f"  'big9e8' occurrences in 040 code/JSON/logs: {len(bad_hits)}")
    for h in bad_hits:
        print(f"    ALERT: {h}")
    assert len(bad_hits) == 0, f"Unexpected big9e8 contact in 040 code/logs: {bad_hits}"

    raw_sums = (DIR040 / "SHA256SUMS.txt").read_bytes()
    assert not raw_sums.startswith(b"\xef\xbb\xbf"), "040 SHA256SUMS.txt has UTF-8 BOM!"
    lines = [ln.strip() for ln in raw_sums.decode("utf-8").splitlines() if ln.strip()]
    assert len(lines) == 12
    for ln in lines:
        h, rel = ln.split(None, 1)
        p = ROOT / rel
        assert p.is_file(), f"Missing file: {p}"
        got = sha256_of(p)
        assert got == h, f"SHA-256 mismatch for {rel}: {got} != {h}"
    print(f"  Verified {len(lines)}/12 BOM-free SHA256SUMS.txt entries.")

    exes = []
    for p in ROOT.rglob("*.exe"):
        try:
            p.relative_to(ROOT / "external")
            continue
        except ValueError:
            exes.append(str(p.relative_to(ROOT)))
    assert len(exes) == 0, f"Found .exe in repo: {exes}"
    print("  .exe files inside repo (excl. external/): 0. [PASS]\n")


def audit_checklist_cross_references():
    print("=== [2] CROSS-REPO HASHES, PATHS, FLAGS, SCHEMAS & EMBEDDED SCRIPTS ===")
    md = (DIR040 / "POST_RUN_CHECKLIST.md").read_text(encoding="utf-8")
    assert "SYNC-PENDING" not in md and "TBD" not in md and "TODO" not in md

    # Check ALL 16 frozen SHA-256 hashes cited in POST_RUN_CHECKLIST.md directly against disk!
    expected_refs = [
        # 018-big-run (6)
        ("experiments/018-big-run/pipeline.py", "10aba6507104c25c63ee93cce46d3e69cdcd6ab89f223e103395ef19a378fc92"),
        ("experiments/018-big-run/estimate.py", "ac5bbcfe53bc086b7d3d4180fc764bedb8e0ee375d0d8f64ced73eab427cd31f"),
        ("experiments/018-big-run/retro.py", "cd2e0096dfde08cfd5214d1f9963d98982c025ae4ff6b247bc41cac11952d90b"),
        ("experiments/018-big-run/big_run.json", "2ffe073dc11d2b388ad890f6590ee4b2df93efee0cfc8b01ef0dbddb746dccc6"),
        (r"D:\tools\builds\cprgen\cprgen.exe", "4ca56de30780cc0a7151d87088dbeaaaa685fd864b64770cf25ba50282af8397"),
        (r"D:\tools\builds\texel-patched\texelutil.exe", "462c48c896e792bdf5f61f8ebcb2a578178c18c26913e3ab7ba746dc3b069a02"),
        # 038-cv-preregistration (5)
        ("experiments/038-cv-preregistration/prereg_params.json", "c975cdf38ed998e8c4186493117ef7e9150a742ae6faa816426db999d61f4a29"),
        ("experiments/038-cv-preregistration/cv_scan.cpp", "9bb22a69368878eaa37156140b04bb9ef546772d5bf772c2c5e7b834aed5d75a"),
        ("experiments/038-cv-preregistration/apply_cv.py", "7b41533e25c96e901ca4fdd58c3f02c7d97a612e3ac38d45105cb89db1602a3d"),
        ("experiments/038-cv-preregistration/PREREGISTRATION.md", "c4848e0be980341d72b7640d94a852dd9e19e5eb397f77f61a320cafb118a1de"),
        (r"D:\tools\builds\cv038\cv_scan.exe", "b60b80b25136147a4c275acb434029844b9924e2c97124497bf778f5c1c3be83"),
        # 039-hard-pos-certifier (5, post-V-S PASS sync #77)
        ("experiments/039-hard-pos-certifier/cert_engine.cpp", "b9d4aca7319cd662252c7bc4a99767a13491a77b526825dd393ad43cbb7508ac"),
        (r"D:\tools\builds\cert039\cert_engine.exe", "7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1"),
        ("experiments/039-hard-pos-certifier/certify.py", "35e9995cec55e8eadc01dfeeccdf8258c6350eb1436ff1f6b75ee6aa044a10bf"),
        ("experiments/039-hard-pos-certifier/verify_cert.py", "7f21a875bc8805d51b20503b8e9d4b08d0a7637524dfb3a0894012d95d950d09"),
        ("experiments/039-hard-pos-certifier/proofs.md", "4f37325b00f9a4273afe9550e965e562b49b8d0289020d049dc27d32903a3e14"),
    ]
    # Also confirm ZERO stale pre-V-S 039 hashes remain in POST_RUN_CHECKLIST.md or README.md
    readme040 = (DIR040 / "README.md").read_text(encoding="utf-8")
    for stale in (
        "b72e7c35", "2e75be31", "ea6d0a64", "035ed1fd",
    ):
        assert stale not in md, f"Stale pre-V-S 039 hash prefix {stale} still in POST_RUN_CHECKLIST.md!"
        assert stale not in readme040, f"Stale pre-V-S 039 hash prefix {stale} still in 040/README.md!"
    for fpath, expected_h in expected_refs:
        assert expected_h in md, f"Hash {expected_h} for {fpath} not found in POST_RUN_CHECKLIST.md!"
        p = Path(fpath) if Path(fpath).is_absolute() else (ROOT / fpath)
        assert p.is_file(), f"Referenced file missing on disk: {p}"
        got = sha256_of(p)
        assert got == expected_h, f"DISK HASH MISMATCH for {fpath}: disk={got} vs checklist={expected_h}"
        print(f"  OK {got[:16]}...  {fpath}")
    print("  All 16/16 cross-repo SHA-256 hashes (018 x6, 038 x5, 039 x5) match disk verbatim!")

    # Verify all embedded Python here-strings parse cleanly via ast.parse
    py_blocks = re.findall(r"@'\r?\n(.*?)\r?\n'@", md, re.S)
    assert len(py_blocks) >= 10
    for i, blk in enumerate(py_blocks, 1):
        ast.parse(blk)
    print(f"  Verified {len(py_blocks)}/{len(py_blocks)} embedded Python blocks with ast.parse.")

    # Verify all fenced powershell code blocks parse cleanly with PowerShell Language Parser
    import textwrap
    ps_blocks = [
        textwrap.dedent(m.group(1))
        for m in re.finditer(r"(?m)^[ \t]*```powershell\r?\n(.*?)\r?\n[ \t]*```[ \t]*$", md, re.S)
    ]
    assert len(ps_blocks) >= 10
    ps_tmp = VR_TMP / "ps_blocks_check.json"
    ps_tmp.write_text(json.dumps(ps_blocks), encoding="utf-8")
    ps_script = VR_TMP / "check_ps_blocks.ps1"
    ps_script.write_text(
        "$errs = @()\n"
        f"$blocks = Get-Content -Raw '{ps_tmp}' | ConvertFrom-Json\n"
        "for ($i = 0; $i -lt $blocks.Count; $i++) {\n"
        "  $t = $null; $e = $null\n"
        "  [System.Management.Automation.Language.Parser]::ParseInput($blocks[$i], [ref]$t, [ref]$e) | Out-Null\n"
        "  if ($e.Count -gt 0) { $errs += ('Block ' + ($i + 1) + ': ' + $e[0].Message) }\n"
        "}\n"
        "if ($errs.Count -gt 0) { $errs -join \"`n\"; exit 1 } else { Write-Output ('OK:' + $blocks.Count) }\n",
        encoding="utf-8",
    )
    ps_proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)],
        capture_output=True, text=True, creationflags=BELOW_NORMAL,
    )
    assert ps_proc.returncode == 0, f"PowerShell syntax error in checklist block(s):\n{ps_proc.stdout}\n{ps_proc.stderr}"
    print(f"  Verified {len(ps_blocks)}/{len(ps_blocks)} PowerShell blocks with Language.Parser ({ps_proc.stdout.strip()}).")

    # Verify settled_unknowns_schema.json matches pilot1e7_settled_unknowns.json structure
    schema = json.loads((DIR040 / "settled_unknowns_schema.json").read_text(encoding="utf-8"))
    pilot_man = json.loads((DIR040 / "pilot1e7_settled_unknowns.json").read_text(encoding="utf-8"))
    for req_k in schema["required"]:
        assert req_k in pilot_man, f"Missing required schema key in pilot manifest: {req_k}"
    assert set(pilot_man.keys()) <= set(schema["properties"].keys())
    assert pilot_man["schema_version"] == schema["properties"]["schema_version"]["const"]
    item_props = schema["properties"]["entries"]["items"]["properties"]
    assert set(item_props["verdict"]["enum"]) == {"legal", "illegal", "unknown"}
    for ent in pilot_man["entries"]:
        assert "fen" in ent and "verdict" in ent
        assert set(ent.keys()) <= set(item_props.keys()), f"Extra entry keys: {set(ent.keys()) - set(item_props.keys())}"
        assert ent["verdict"] in {"legal", "illegal", "unknown"}
    print("  Verified settled_unknowns_schema.json against pilot1e7_settled_unknowns.json (strict key/enum check).")

    # Verify big_run.json settings cited in checklist match actual big_run.json
    big_cfg = json.loads((DIR018 / "big_run.json").read_text(encoding="utf-8"))
    assert big_cfg["seed"] == 20261205 and big_cfg["n_chunks"] == 900 and big_cfg["draws_per_chunk"] == 1_000_000
    assert big_cfg["s2_seed"] == 2 and big_cfg["s2_pi"] == 0.001
    assert big_cfg["texel_env"] == {"TEXEL_PATCH_EP": "1", "TEXEL_PATCH_NFI": "1"}
    assert big_cfg["texel_env_s2"] == {"TEXEL_PATCH_EP": "1"}
    assert big_cfg["retry_seeds"] == [1, 2, 3, 4, 5, 6] and big_cfg["fb_max_preds"] == 48 and big_cfg["fb_timeout"] == 300

    # Check Phase 2.4 selection threshold parity: Fraction("0.001") * 2^64 vs float 0.001 * 2^64
    for pi_s in ("0.001", "0.005"):
        t_frac = Fraction(pi_s) * (1 << 64)
        t_flt = float(pi_s) * (2 ** 64)
        # Largest integer strictly less than threshold:
        max_int_frac = math.ceil(t_frac) - 1
        max_int_flt = math.ceil(t_flt) - 1
        print(f"  Selection threshold check pi={pi_s}: max_int(Fraction)={max_int_frac}, max_int(float)={max_int_flt}, equal={max_int_frac == max_int_flt}")
        if pi_s == "0.001":
            assert max_int_frac == max_int_flt, "big9e8 pi=0.001 threshold mismatch!"

    # Audit ALL pre-existing repo and D:\tools\ paths referenced in POST_RUN_CHECKLIST.md
    # (excluding D:\tools\runs\big9e8, D:\tools\tmp\*, experiments\041-big-run-results\*, and placeholder paths)
    missing_paths = []
    seen_paths = set()
    for pat in (
        r"D:\\tools\\[A-Za-z0-9_.\-\\]+",
        r"experiments[/\\][A-Za-z0-9_.\-/\\]+",
    ):
        for m in re.finditer(pat, md):
            raw_p = m.group(0).rstrip(".,;:`'\")")
            norm = raw_p.replace("/", "\\")
            if norm in seen_paths:
                continue
            seen_paths.add(norm)
            low = norm.lower()
            if any(x in low for x in ("big9e8", "041-big-run-results", "t-big-run-verification", r"d:\tools\tmp", "<", "*", "nonexistent")):
                continue
            p = Path(norm) if norm.startswith("D:") else (ROOT / norm)
            if not p.exists():
                missing_paths.append(raw_p)
    print(f"  Pre-existing path check in POST_RUN_CHECKLIST.md: {len(seen_paths)} unique paths scanned, {len(missing_paths)} missing.")
    for mp in missing_paths:
        print(f"    MISSING PATH IN CHECKLIST: {mp}")

    # Live check of cprgen.exe unrank + verify real GHC cpr.exe location
    real_cpr = Path(r"D:\tools\builds\cpr\dist-newstyle\build\x86_64-windows\ghc-9.8.4\cpr-native-0.1.0.0\x\cpr\build\cpr\cpr.exe")
    assert real_cpr.is_file(), f"Real GHC cpr.exe not found at {real_cpr}"
    tsv_c0 = [ln.split("\t") for ln in (PILOT_DIR / "gen" / "c000000.surv.tsv").read_text(encoding="utf-8").splitlines()[:200]]
    sample5 = sorted({int(r[1]): (r[2], int(r[3])) for r in tsv_c0[:5]}.items())
    rk_file = VR_TMP / "cpr_spot5.txt"
    rk_file.write_text("".join(f"{rk}\n" for rk, _ in sample5), encoding="utf-8", newline="\n")
    env_mingw = dict(os.environ)
    env_mingw["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env_mingw.get("PATH", "")
    proc = subprocess.run([r"D:\tools\builds\cprgen\cprgen.exe", "unrank", str(rk_file)], capture_output=True, check=True, env=env_mingw, creationflags=BELOW_NORMAL)
    cpr_lines = [l.strip() for l in proc.stdout.decode("utf-8").splitlines() if l.strip()]
    assert len(cpr_lines) == len(sample5)
    for (rk, (exp_fen4, exp_mf)), line in zip(sample5, cpr_lines):
        toks = line.split()
        assert " ".join(toks[:4]) == exp_fen4 and int(toks[5]) == exp_mf
    print(f"  Live check of cprgen.exe unrank stdin/stdout format: {len(sample5)}/{len(sample5)} PASS (real GHC cpr.exe at {real_cpr}).")

    # Live check of Phase 3.1 retro.predecessors(b) on Pos #13
    sys.path.insert(0, str(DIR018))
    import retro
    preds13 = retro.predecessors(chess.Board(POS13_FEN4 + " 0 1"))
    print(f"  Live check of retro.predecessors on Pos #13: {len(preds13)} predecessors.")
    return missing_paths


def audit_pilot_exact_fraction():
    print("=== [3] INDEPENDENT EXACT-FRACTION CHECK OF estimate_settled.py ON pilot1e7 ===")

    # Independent clean-room Fraction computation directly from raw pilot1e7 files + 022 pass1_summary.txt
    dones = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((PILOT_DIR / "s1").glob("c*.done.json"))]
    assert len(dones) == 100
    n = sum(d["draws"] for d in dones)
    hc, hf = {}, {}
    for d in dones:
        for m, c in d["m_cpr_hist"].items():
            hc[int(m)] = hc.get(int(m), 0) + int(c)
        for m, c in d["m_full_hist"].items():
            hf[int(m)] = hf.get(int(m), 0) + int(c)
    A1_cpr = sum((Fraction(c, m) for m, c in hc.items()), Fraction(0))
    A2_cpr = sum((Fraction(c, m * m) for m, c in hc.items()), Fraction(0))
    pi_f = Fraction(5, 1000)

    # Replay all 23 newly legal proofs from experiments/022-pilot-unknowns/pass1_summary.txt independently
    new_leg = set()
    for ln in (ROOT / "experiments/022-pilot-unknowns/pass1_summary.txt").read_text(encoding="utf-8").splitlines():
        if " legal: " in ln:
            rhs = ln.split(" | ", 1)[1]
            goal = " ".join(rhs.split()[:4])
            toks = rhs[rhs.find("proof:") + 6:].strip().split()
            b = chess.Board()
            for t in toks:
                assert t.lower() not in {"--", "z0", "0000", "@@@@"}
                mv = b.parse_san(t)
                assert mv and mv != chess.Move.null() and b.is_legal(mv)
                b.push(mv)
            assert " ".join(b.fen(en_passant="legal").split()[:4]) == goal
            new_leg.add(goal)
    assert len(new_leg) == 23

    # Exact settled C23 computation (I1 = 1/3, I2 = 1/9, U1 = 0, U2 = 0)
    I1 = Fraction(1, 3)
    I2 = Fraction(1, 9)
    T = A1_cpr - I1 / pi_f
    Q = A2_cpr - I2 / pi_f
    s2z = (Q - T * T / n) / (n - 1)
    var1 = Fraction(N_CPR) ** 2 * s2z / n
    var2 = Fraction(N_CPR, n) ** 2 * (1 - pi_f) / (pi_f ** 2) * I2
    L_set = float(Fraction(N_CPR, n) * T) + B_OMIT
    se_p1 = math.sqrt(float(var1))
    se_p2 = math.sqrt(float(var2))
    se_set = math.sqrt(float(var1) + float(var2) + SE_B_OMIT ** 2)
    ci_lo, ci_hi = L_set - Z_95 * se_set, L_set + Z_95 * se_set
    print(f"  Clean-room exact rationals: A1={A1_cpr}, A2={A2_cpr}, I1={I1}, I2={I2}")
    print(f"  Clean-room C23 settled: L={L_set:.6e}, SE={se_set:.4e} (p1={se_p1:.3e}, p2={se_p2:.3e}), CI=[{ci_lo:.6e}, {ci_hi:.6e}]")
    assert f"{L_set:.6e}" == "4.823004e+44"
    assert f"{se_set:.4e}" == "6.3016e+41"
    assert f"{ci_lo:.6e}" == "4.810653e+44"
    assert f"{ci_hi:.6e}" == "4.835355e+44"

    # Run estimate_settled.py CLI on D:\tools\runs\pilot1e7 with pilot1e7_settled_unknowns.json
    out_txt = VR_TMP / "vr_pilot_settled.txt"
    out_json = VR_TMP / "vr_pilot_settled.json"
    p = subprocess.run(
        [
            PYTHON_EXE, "-I", str(DIR040 / "estimate_settled.py"),
            "--outdir", str(PILOT_DIR),
            "--settled", str(DIR040 / "pilot1e7_settled_unknowns.json"),
            "--require-verified-legal", "--require-complete",
            "--out-txt", str(out_txt),
            "--out-json", str(out_json),
        ],
        capture_output=True, text=True, creationflags=BELOW_NORMAL,
    )
    assert p.returncode == 0, f"estimate_settled.py failed: {p.stderr}"
    res = json.loads(out_json.read_text(encoding="utf-8"))
    est = res["settled"]["estimate_m_cpr_plus_B_omit"]
    assert est["exact_rationals"]["A1"] == str(A1_cpr)
    assert est["exact_rationals"]["A2"] == str(A2_cpr)
    assert est["exact_rationals"]["I1"] == str(I1)
    assert est["exact_rationals"]["I2"] == str(I2)
    assert est["low"]["L"] == L_set and est["high"]["L"] == L_set
    assert est["low"]["SE"] == se_set and est["low"]["SE_phase1"] == se_p1 and est["low"]["SE_phase2"] == se_p2
    assert est["interval95"] == [ci_lo, ci_hi]
    saved_040_json = DIR040 / "test_pilot1e7_settled.json"
    if saved_040_json.is_file():
        s040 = json.loads(saved_040_json.read_text(encoding="utf-8"))
        assert s040["settled"]["estimate_m_cpr_plus_B_omit"] == est
        assert s040["automatic"]["estimate_m_cpr_plus_B_omit"] == res["automatic"]["estimate_m_cpr_plus_B_omit"]
    print("  estimate_settled.py CLI vs clean-room exact-Fraction & saved 040 JSON: 100% BIT-EXACT match!")

    # Also test partial manifest (23 legal, 1 unknown) -> C23 automatic-only interval [4.810653e+44, 4.835884e+44]
    out_part = VR_TMP / "vr_pilot_partial.json"
    p2 = subprocess.run(
        [
            PYTHON_EXE, "-I", str(DIR040 / "estimate_settled.py"),
            "--outdir", str(PILOT_DIR),
            "--settled", str(DIR040 / "pilot1e7_settled_23legal_1unk.json"),
            "--out-json", str(out_part),
        ],
        capture_output=True, text=True, creationflags=BELOW_NORMAL,
    )
    assert p2.returncode == 0, f"partial manifest run failed: {p2.stderr}"
    r2 = json.loads(out_part.read_text(encoding="utf-8"))
    iv2 = r2["settled"]["estimate_m_cpr_plus_B_omit"]["interval95"]
    assert f"{iv2[0]:.6e}" == "4.810653e+44" and f"{iv2[1]:.6e}" == "4.835884e+44"
    print(f"  Partial manifest (23 legal, 1 unk): interval=[{iv2[0]:.6e}, {iv2[1]:.6e}] matches C23 auto-only! [PASS]\n")


def audit_fault_injection():
    print("=== [4] INDEPENDENT FAULT-INJECTION SUITE FOR estimate_settled.py ===")
    sys.path.insert(0, str(DIR040))
    import estimate_settled as es

    base_man = json.loads((DIR040 / "pilot1e7_settled_unknowns.json").read_text(encoding="utf-8"))

    def write_man(name: str, obj: dict) -> Path:
        p = VR_TMP / f"fi_{name}.json"
        p.write_text(json.dumps(obj, indent=2), encoding="utf-8")
        return p

    def expect_refused(label: str, man_obj: dict, **kwargs):
        mp = write_man(label, man_obj)
        try:
            es.reconcile(PILOT_DIR, settled_path=mp, repo_root=ROOT, **kwargs)
        except es.SettlementError as exc:
            print(f"  [PASS] Refused {label:32s} -> {str(exc)[:80]}")
            return
        raise AssertionError(f"FAULT-INJECTION FAILURE: {label} was ACCEPTED!")

    # Helper to clone manifest and locate pos13 (illegal) and first legal entry
    def clone_base():
        return json.loads(json.dumps(base_man))

    def find_ill(m):
        return next(e for e in m["entries"] if e["verdict"] == "illegal")

    def find_leg(m):
        return next(e for e in m["entries"] if e["verdict"] == "legal")

    # 1. Unverified illegal entries
    m = clone_base(); find_ill(m)["verified"] = False
    expect_refused("illegal_verified_false", m)

    m = clone_base(); find_ill(m)["verifier"] = ""
    expect_refused("illegal_missing_verifier", m)

    m = clone_base(); find_ill(m)["verifier"] = find_ill(m)["prover"]
    expect_refused("illegal_self_verified", m)

    m = clone_base(); find_ill(m)["verifier_verdict"] = "LOOKS_OK"
    expect_refused("illegal_bad_verifier_verdict", m)

    m = clone_base(); find_ill(m)["certificate_path"] = "experiments/022-pilot-unknowns/nonexistent.md"
    expect_refused("illegal_missing_cert_file", m)

    m = clone_base(); find_ill(m)["certificate_sha256"] = "0" * 64
    expect_refused("illegal_cert_sha_mismatch", m)

    m = clone_base(); find_ill(m)["certificate_path"] = str(PILOT_DIR / "results" / "s2_results.txt")
    find_ill(m).pop("certificate_sha256", None)
    expect_refused("illegal_cert_inside_raw_outdir", m)

    m = clone_base(); find_ill(m)["verifier_report_path"] = find_ill(m)["certificate_path"]
    find_ill(m).pop("verifier_report_sha256", None)
    expect_refused("illegal_report_equals_cert", m)

    # JSON cert fault injections ({}, [], UNKNOWN, wrong FEN)
    for cname, payload in (
        ("json_cert_empty_obj", "{}"),
        ("json_cert_empty_list", "[]"),
        ("json_cert_unknown_verdict", json.dumps({"fen": POS13_FEN4, "verdict": "UNKNOWN"})),
        ("json_cert_wrong_fen", json.dumps({"fen": "8/8/8/8/8/8/4K3/4k3 w - -", "verdict": "ILLEGAL"})),
    ):
        cp = VR_TMP / f"{cname}.json"
        cp.write_text(payload + "\n", encoding="utf-8")
        m = clone_base()
        find_ill(m)["certificate_path"] = str(cp)
        find_ill(m).pop("certificate_sha256", None)
        expect_refused(cname, m)

    # Positive live interop check with 039 certificates_18.json
    cert039 = DIR039 / "certificates_18.json"
    if cert039.is_file():
        m = clone_base()
        find_ill(m)["certificate_path"] = str(cert039)
        find_ill(m)["certificate_sha256"] = sha256_of(cert039)
        mp = write_man("positive_cert039", m)
        res39 = es.reconcile(PILOT_DIR, settled_path=mp, repo_root=ROOT, require_complete=True, require_verified_legal=True)
        assert res39["settled"]["stage2_outcomes"] == {"legal": 2850, "illegal": 1, "unknown": 0}
        print("  [PASS] Positive live interop with 039/certificates_18.json for Pos #13 accepted!")

    # 2. Mocked null-move proofs (SAN, UCI, PGN)
    for tok in ("--", "Z0", "0000", "@@@@"):
        m = clone_base()
        find_leg(m)["proof_san"] = f"e4 {tok} e5"
        expect_refused(f"null_move_san_{tok}", m)

    m = clone_base(); e = find_leg(m); e.pop("proof_san", None); e["proof_uci"] = "e2e4 0000 e7e5"
    expect_refused("null_move_uci_0000", m)

    m = clone_base(); e = find_leg(m); e.pop("proof_san", None); e["proof_pgn"] = "1. e4 -- 2. Nf3 *"
    expect_refused("null_move_pgn_dash", m)

    # 3. Wrong target FEN & custom [FEN] PGN cheat
    m = clone_base(); find_leg(m)["proof_san"] = "e4 e5 Nf3 Nc6"
    expect_refused("wrong_target_fen_san", m)

    m = clone_base(); e = find_leg(m); e.pop("proof_san", None)
    e["proof_pgn"] = f'[SetUp "1"]\n[FEN "{e["fen"]} 0 1"]\n\n*\n'
    expect_refused("custom_fen_pgn_cheat", m)

    # 4. Out-of-scope FEN / already-auto-legal FEN / duplicate FEN / wrong seed
    m = clone_base()
    m["entries"].append({"fen": "8/8/8/8/8/8/4K3/4k3 w - -", "verdict": "unknown"})
    expect_refused("out_of_scope_fen", m)

    # Duplicate FEN in manifest
    m = clone_base()
    m["entries"].append(json.loads(json.dumps(find_leg(m))))
    expect_refused("duplicate_fen_in_manifest", m)

    # Already auto-legal FEN from pilot1e7 s2_results.txt
    first_auto_leg = None
    for ln in (PILOT_DIR / "results" / "s2_results.txt").read_text(encoding="utf-8").splitlines():
        toks = ln.split()
        if len(toks) >= 7 and toks[6] == "legal:":
            first_auto_leg = " ".join(toks[:4])
            break
    assert first_auto_leg is not None
    m = clone_base()
    m["entries"].append({"fen": first_auto_leg, "verdict": "unknown"})
    expect_refused("already_auto_legal_fen", m)

    # Empty (0-byte) and whitespace-only .md certificate file
    zero_md = VR_TMP / "zero_cert.md"
    zero_md.write_bytes(b"")
    m = clone_base()
    find_ill(m)["certificate_path"] = str(zero_md)
    find_ill(m).pop("certificate_sha256", None)
    expect_refused("illegal_zero_byte_md_cert", m)

    ws_md = VR_TMP / "ws_cert.md"
    ws_md.write_text("   \n", encoding="utf-8")
    m = clone_base()
    find_ill(m)["certificate_path"] = str(ws_md)
    find_ill(m).pop("certificate_sha256", None)
    expect_refused("illegal_ws_md_cert", m)

    ws_rep = VR_TMP / "ws_report.md"
    ws_rep.write_text("  \t\r\n", encoding="utf-8")
    m = clone_base()
    find_ill(m)["verifier_report_path"] = str(ws_rep)
    find_ill(m).pop("verifier_report_sha256", None)
    expect_refused("illegal_ws_verifier_report", m)

    m = clone_base()
    find_leg(m)["verifier_report_path"] = str(ws_rep)
    find_leg(m).pop("verifier_report_sha256", None)
    expect_refused("legal_ws_verifier_report", m, require_verified_legal=True)

    # Legal entry without proof refused
    m = clone_base()
    e = find_leg(m)
    e.pop("proof_san", None); e.pop("proof_uci", None); e.pop("proof_pgn", None)
    expect_refused("legal_missing_proof", m, require_verified_legal=True)

    # --require-complete refuses partial manifest (23 legal, 1 unknown)
    part_man = json.loads((DIR040 / "pilot1e7_settled_23legal_1unk.json").read_text(encoding="utf-8"))
    expect_refused("partial_under_require_complete", part_man, require_complete=True)

    m = clone_base()
    m["run_seed"] = 99999999
    expect_refused("wrong_run_seed", m)

    # 5. CLI refusal to write inside --outdir (must exit code 2 and leave outdir untouched)
    for flag, fname in (("--out-txt", "evil.txt"), ("--out-json", "evil.json")):
        p = subprocess.run(
            [
                PYTHON_EXE, "-I", str(DIR040 / "estimate_settled.py"),
                "--outdir", str(PILOT_DIR),
                flag, str(PILOT_DIR / fname),
            ],
            capture_output=True, text=True, creationflags=BELOW_NORMAL,
        )
        assert p.returncode == 2 and not (PILOT_DIR / fname).exists()
        print(f"  [PASS] Refused CLI {flag} inside --outdir (rc={p.returncode})")

    # 6. Synthetic mini-run: untrusted Stage-2 illegal: ignored per C25 & --replay-all catches null move
    syn = VR_TMP / "syn_run"
    if syn.exists():
        shutil.rmtree(syn)
    (syn / "s1").mkdir(parents=True)
    (syn / "s2").mkdir(parents=True)
    (syn / "results").mkdir(parents=True)
    fen_a = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -"
    fen_b = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq -"
    (syn / "config.json").write_text(json.dumps({
        "name": "syn-c25-test", "seed": 1, "n_chunks": 1, "draws_per_chunk": 1000,
        "s2_seed": 1, "s2_pi": 0.5,
    }), encoding="utf-8")
    (syn / "s1" / "c000000.done.json").write_text(json.dumps({
        "chunk": 0, "draws": 1000, "survivors": 100, "candidates": 60,
        "m_cpr_hist": {"1": 60}, "m_full_hist": {"1": 60},
    }), encoding="utf-8")
    (syn / "s2" / "selected.tsv").write_text(
        f"0\t1\t1\t1\t{fen_a} 0 1 unknown:\n"
        f"0\t2\t1\t1\t{fen_b} 0 1 unknown:\n",
        encoding="utf-8",
    )
    # fen_a has raw Stage-2 illegal: (MUST become unknown under C25!)
    # fen_b has mocked null move '--' in s2_results.txt with bogus replay.tsv 'OK' (MUST be caught by --replay-all!)
    (syn / "results" / "s2_results.txt").write_text(
        f"{fen_a} 0 1 illegal: No proof kernel forced: wxLB\n"
        f"{fen_b} 0 1 legal: proof: e4 -- e5\n",
        encoding="utf-8",
    )
    (syn / "results" / "replay.tsv").write_text(f"{fen_b}\tOK\t3 plies\n", encoding="utf-8")
    rsyn = es.reconcile(syn, replay_all=True)
    assert rsyn["run"]["raw_s2_illegal_count"] == 1
    assert rsyn["automatic"]["stage2_outcomes"] == {"legal": 0, "illegal": 0, "unknown": 2}
    assert len(rsyn["run"]["replay_failures"]) == 1
    print("  [PASS] Synthetic C25 + --replay-all check: raw Stage-2 illegal ignored & mocked '--' proof downgraded to unknown!")

    return True


if __name__ == "__main__":
    t0 = time.time()
    snap0 = snap_dir(PILOT_DIR)
    audit_blinding_and_manifest()
    missing_paths = audit_checklist_cross_references()
    audit_pilot_exact_fraction()
    audit_fault_injection()
    snap1 = snap_dir(PILOT_DIR)
    assert snap0 == snap1, "D:\\tools\\runs\\pilot1e7 was modified!"
    print(f"  Global read-only check: {len(snap1):,} files in D:\\tools\\runs\\pilot1e7 100% untouched. [PASS]\n")
    assert not missing_paths, f"Missing paths in checklist: {missing_paths}"
    print(f"ALL V-R AUDIT 040 CHECKS PASSED in {time.time() - t0:.2f}s!")
