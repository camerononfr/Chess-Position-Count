# Experiment 045: Two-King Close-Range Double-Check Rule (`B2`) & Explicit Multiplicity-1 Superset $R_3$ (`README.md`)

**Goal:** Intersect Experiment `044`'s exact multiplicity-1 (`m_R = 1`), zero-Bonferroni explicit D1 superset $R_2$ (`|R_2| = 985,277,214,587,862,047,462,011,545,154,379,649,487,140,090 ≈ 9.852772e44`) with the **two-king close-range double-check exclusion (`B2`: $k_{\text{loc}}(x) \le 1$)** to obtain the tighter explicit superset $R_3 = R_2 \cap \mathrm{B2}$ (projected `|R_3| ≈ 7.825e44`, `-20.58%` vs `|R_2|`, `1.622×` Österlund's `4.823692e44`, `ESTIMATED`).

**Executive Summary & Full Results:** See [`SUMMARY.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SUMMARY.md).  
**Status:** Milestones 1, 2 (sliced + full post-run gate), 3, 4, and 5 **COMPLETE** and independently verified **PASS** (`0` proof gaps, `0` discrepancies across `58/58` strict double-blind slices = `116` exact 37–44 digit integers, `0 / 216,321` known-legal corpus & `0 / 355,160` adversarial legal-ply false exclusions, `0` code/manifest/hygiene defects). Full all-32 exact 45-digit `|R_3|` is packaged as a verified, 2-pass smoke-tested, atomic-checkpointed **176-shard 12-thread post-`big9e8` job** in [`post_run_job/`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/README.md) (`~6–11` h wall at 12 threads, `ESTIMATED`).

---

## 1. Directory & File Inventory

All compiled binaries and temporary scratch files live strictly out-of-tree under `D:\tools\builds\twoking045\` and `D:\tools\tmp\045\` (`0` `.exe`, `.o`, `.pyc`, or `__pycache__` artifacts inside this repository).

### Core Specification, Proof & Launcher
- [`SUMMARY.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SUMMARY.md) — Executive summary, verified exact tables, honest limits, and draft `CLAIMS.md` entries (`C42`, `C43`).
- [`SPEC_R3.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SPEC_R3.md) — Complete, self-contained formal specification of `k_loc`, `B2`, `R_0B`, `R_0AB`, `R_1B`, `R_3`, fixed-piece/EP/ray rules, symmetries, and verification slices.
- [`SOUNDNESS_PROOF.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SOUNDNESS_PROOF.md) — Formal proofs (Unblockability Lemma, exhaustive 8-case FIDE proof of `k_loc <= 1`, `flip` invariance, `L ⊆ R_3 ⊆ R_2`, `1,806`-pair symmetry, ray truncation, Direct & Signed-IE B2 decompositions, 256-bit bounds).
- [`run_capped.ps1`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/run_capped.ps1) — Shared Win32 `CREATE_SUSPENDED` + `BelowNormal` + `AffinityMask` + per-slot OS mutex launcher (`Slot A` = CPU 0, `Slot B` = CPU 1).

### Milestone 1: Stress Tests, Legal Audit & 1M HT Projection (`m1_theory/`)
- [`m1_theory/run_capped_selftest.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/run_capped_selftest.txt) — Slot A/B pre-resume, mid-run `Get-Process`, grandchild inheritance, 200 KB pipe, and exit-code self-tests.
- [`m1_theory/stress_test_b2.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/stress_test_b2.py) → [`m1_theory/stress_test_b2_output.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/stress_test_b2_output.txt) — `16/16` constructive FIDE games from `S_0`, `24/24` minimal controls, `165,476` biased adversarial legal plies (`0` violations).
- [`m1_theory/audit_and_proj_b2.cpp`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/audit_and_proj_b2.cpp) → [`m1_theory/audit_and_proj_b2_output.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/audit_and_proj_b2_output.txt) — `0 / 216,271` 9-corpus legal audit & 1,000,000-draw Tromp HT projection (`|R_3| ≈ 7.825e44`).
- [`m1_theory/cpu_cap_verification.log`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/cpu_cap_verification.log) — `12/12` `BelowNormal` capped-run records.

### Milestones 2 & 3: Exact Two-King Counter (`counter/`)
- [`counter/twoking_counter.cpp`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/twoking_counter.cpp) — Production 4,862-line exact 256/512-bit C++20 two-king counter (`0` warnings, `HARD_CHECK` guards, 81-way `SpilledPFull`, 15M-cell watermark flush).
- [`counter/DESIGN_AND_BENCH.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/DESIGN_AND_BENCH.md) — Mathematical architecture, measured 1-thread CPU/wall benchmarks, and calibrated 12-thread ETAs.
- [`counter/verify_unit_045.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/verify_unit_045.py) → [`counter/verify_unit_045_output.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/verify_unit_045_output.txt) — `10/10` small-board brute-force + `6/6` C++ internal unit tests (`PASS`).
- [`counter/run_slices_045.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/run_slices_045.py) → `counter/out_*.txt` & `counter/bench_d4d6_r0b.txt` — Raw exact slice outputs (`63` records).
- [`counter/reconcile_045.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/reconcile_045.py) → [`counter/reconcile_045_output.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/reconcile_045_output.txt) & [`counter/r3_exact_counts.json`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/r3_exact_counts.json) — Exact reconciliation & structured JSON (`PASS`, `0` discrepancies).
- [`counter/cpu_cap_verification.log`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/cpu_cap_verification.log) — `49/49` Slot A `BelowNormal` records.

### Milestone 4: Ready-to-Run 12-Thread Post-Run Job (`post_run_job/`)
- [`post_run_job/README.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/README.md) — Step-by-step post-`big9e8` build, run, resume, and verification guide.
- [`post_run_job/build_manifest.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/build_manifest.py) → [`post_run_job/manifest.json`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/manifest.json) — Deterministic `176`-shard manifest covering all `32` subcases (`28,460` eval / `52,159` full pairs; `0` gaps/overlaps).
- [`post_run_job/run_full_045.ps1`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/run_full_045.ps1) & [`post_run_job/merge_045.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/merge_045.py) — Configurable-thread atomic-checkpoint runner (`b2off_gate`, `r0b_full`, `r3_full`, `smoke`) and exact 256-bit merger/reconciler.
- [`post_run_job/smoke_manifest.json`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/smoke_manifest.json), [`post_run_job/smoke_test_output.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/smoke_test_output.txt), [`post_run_job/smoke_merged.json`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/smoke_merged.json) — 2-pass end-to-end smoke test (`3/3` exact `0`-digit match + `Pending=0/3` resume-skip).

### Independent Verification (`verify_theory/` & `verify_exact/`)
- [`verify_theory/REPORT_M1.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/REPORT_M1.md) & `verify_theory/REPORT_FINAL.md` (plus `independent_b2_attack.py`, `independent_audit_and_ht.cpp`, `verify_theorist_m1.py`, `audit_final_045.py`, outputs, `cpu_cap_verification.log` [100% Slot B `BelowNormal`]) — `@verifier-math` Phase 1 **UNCONDITIONAL PASS** & Phase 2 final audit.
- [`verify_exact/REPORT_EXACT.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/REPORT_EXACT.md) (plus `clean_ref_py.py`, `clean_twoking_counter.cpp`, `clean_twoking_fast.cpp`, `compare_045_exact.py`, `compare_045_exact_output.txt`, `compare_045_exact_summary.json`, `clean_*.txt`, `verify_post_run_clean.ps1`, `cpu_cap_verification.log` [`39/39` Slot B `BelowNormal`]) — `@verifier-exact` strict double-blind clean-room **PASS (`0` discrepancies across `58` overlap records = `116` exact integers)**.

---

## 2. Exact Reproduction & Post-`big9e8` Execution Commands

### A. Reproduce Verification Suites Now (Strictly Capped While `big9e8` Runs)
```powershell
# 1. Milestone 1 stress test & 9-corpus legal audit + 1M HT projection (Slot A)
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\run_capped.ps1 `
  -Slot A -Exe D:\tools\venv\Scripts\python.exe `
  -CmdArgs "-B -I experiments\045-two-king\m1_theory\stress_test_b2.py" `
  -OutFile experiments\045-two-king\m1_theory\stress_test_b2_output.txt `
  -LogFile experiments\045-two-king\m1_theory\cpu_cap_verification.log -Label "repro-stress-b2"

powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\run_capped.ps1 `
  -Slot A -Exe D:\tools\winlibs\mingw64\bin\g++.exe `
  -CmdArgs "-O3 -std=c++20 -Wall -Wextra -static experiments\045-two-king\m1_theory\audit_and_proj_b2.cpp -o D:\tools\builds\twoking045\audit_and_proj_b2.exe" `
  -LogFile experiments\045-two-king\m1_theory\cpu_cap_verification.log -Label "repro-compile-audit"

powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\run_capped.ps1 `
  -Slot A -Exe D:\tools\builds\twoking045\audit_and_proj_b2.exe `
  -OutFile experiments\045-two-king\m1_theory\audit_and_proj_b2_output.txt `
  -LogFile experiments\045-two-king\m1_theory\cpu_cap_verification.log -Label "repro-audit-b2"

# 2. Re-run exact reconciliation (Slot A) & independent 0-digit comparator (Slot B)
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\run_capped.ps1 `
  -Slot A -Exe D:\tools\venv\Scripts\python.exe `
  -CmdArgs "-B -I experiments\045-two-king\counter\reconcile_045.py" `
  -OutFile experiments\045-two-king\counter\reconcile_045_output.txt `
  -LogFile experiments\045-two-king\counter\cpu_cap_verification.log -Label "repro-reconcile-045"

powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\run_capped.ps1 `
  -Slot B -Exe D:\tools\venv\Scripts\python.exe `
  -CmdArgs "-B -I experiments\045-two-king\verify_exact\compare_045_exact.py" `
  -OutFile experiments\045-two-king\verify_exact\compare_045_exact_output.txt `
  -LogFile experiments\045-two-king\verify_exact\cpu_cap_verification.log -Label "repro-compare-045"
```

### B. Execute Full Exact All-32 `|R_3|` After `big9e8` Finishes (`12` Dedicated Threads)
> [!CAUTION]
> Run `-Threads 12` **ONLY AFTER** `big9e8` (`texelutil`) has completely finished!

```powershell
# 1. Build out-of-tree production binary (0 warnings) & run unit self-tests
New-Item -ItemType Directory -Force -Path D:\tools\builds\twoking045, D:\tools\tmp\045, D:\tools\runs\twoking045_ckpt | Out-Null
& D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -static `
    experiments\045-two-king\counter\twoking_counter.cpp `
    -o D:\tools\builds\twoking045\twoking_counter.exe
& D:\tools\venv\Scripts\python.exe -B -I experiments\045-two-king\counter\verify_unit_045.py

# 2. Full 45-digit Milestone 2 gate (--b2 off == exact 044 |R_2|; ~30-45 min @ 12T)
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\post_run_job\run_full_045.ps1 `
    -Mode b2off_gate -Threads 12 `
    -CkptDir D:\tools\runs\twoking045_ckpt `
    -OutJson experiments\045-two-king\post_run_job\final_b2off_gate.json

# 3. Full all-32 exact |R_3| (also yields |R_0B|, |R_0AB|, |R_1B|, |R_{3,000only}|; ~6-11 h overnight @ 12T, resumable)
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\post_run_job\run_full_045.ps1 `
    -Mode r3_full -Threads 12 `
    -CkptDir D:\tools\runs\twoking045_ckpt `
    -OutJson experiments\045-two-king\post_run_job\final_r3_exact_counts.json

# 4. Independent clean-room post-run verification (@verifier-exact)
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\verify_exact\verify_post_run_clean.ps1 `
    -Mode SpotCheck -Threads 6
```
