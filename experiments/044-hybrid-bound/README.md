# Experiment 044: Hybrid Exact-Bound + Uniform DP-Walk Sampling Architecture

**Read [`SUMMARY.md`](SUMMARY.md) first** for the plain-English synthesis, complete exact 46-digit integer tables, locked hybrid estimator projections, draft `CLAIMS.md` entries (`C39–C41`), honest structural limits, and post-`big9e8` roadmap.

---

## Headline Results at a Glance

| Milestone | Key Result | Epistemic Label | Verification Status |
|---|---|---|---|
| **M1 (`m1_gap/`)** | Full Tromp $\to$ `|L|` gap decomposition in both urpositions and distinct D1 positions (`1.5%–1.8%` multiplicity inflation; `Mode B` past `wM+bM <= 4` adds only `-0.02%`); exact C++ line-by-line audit proving **both bare `ProofKernel` (`74.16%` of post-static S1 illegals) AND `ExtProofKernel` (`1.33%`) ignore all non-pawn piece squares** (modulo sealed back-rank bishops, `{d8,f8}` castling rook/queen, and 32-man deadlocks), confirmed `280/280` shuffles + `20/20` controls. | `PROVEN` + `COMPUTED` + `ESTIMATED` | **VERIFIED PASS 100%** (`verify_m1_m3_m4/`) |
| **M2 (`m2_exact/`)** | First **explicit, zero-Bonferroni, multiplicity-1 (`m_R = 1`)** D1 supersets of all legal chess positions $L \subseteq R_2 \subseteq R_1$: **`|R_1| = 1215562875469655780634318851823800906663725238`** (`1.215563e45`) and **`|R_2| = 985277214587862047462011545154379649487140090`** (**`9.852772e44`**, **`-1.4723%` below $10^{45}$**, **`-1.8536%` below C35's `1.003886e45`**, `-51.48%` below `033 local`, `2.0426×` Österlund); `0 / 216,271` (`m2_exact`) + `0 / 216,718` (`verify_m2`) legal fails across known-legal corpora (incl. `89/89` C6-EP legals) + `0 / 52,807` biased adversarial plies, `27/27` + `15/15` boundary controls PASS. | `PROVEN` + `COMPUTED` | **VERIFIED UNCONDITIONAL PASS** (`verify_m2/REPORT_M2.md`: **`760 / 760`** exact integer matches, `0` discrepancies) |
| **M3 (`m3_estimator/`)** | Exact uniform 256-bit DP-walk unranker on `R_0A` + `case 000` `K_far=0` rejection onto exact `R_2` ($p_{\text{acc}} = 0.60287393$); Theorem 2.3 DP-speed-invariant `-28.85%` P0 dominance + exact NegBin gate $z_{\text{acc}}$; 3-Phase Nested Product locked to exact M2 counts gives **`4.72×`** (`±0.0154%`, `5.20×` Öst) / **`5.60×`** with S2 Pawns (`±0.0142%`; **`5.22×–6.11×`** Dry-run) over `big9e8`, with `hybrid_prereg.json` v1.2 ready to freeze post-`big9e8`. | `PROVEN` + `COMPUTED` + `ESTIMATED` | **VERIFIED PASS 100%** (`verify_m1_m3_m4/`) |

---

## Directory & File Guide

### Top-Level Synthesis (Milestone 4)
- [`SUMMARY.md`](SUMMARY.md) — Complete plain-English + technical synthesis of Milestones 1–3, explicit D1 vs urposition accounting, draft `C39`/`C40`/`C41` entries, structural limits, post-`big9e8` roadmap, and verification ledger.
- [`README.md`](README.md) — This directory guide.

### Milestone 1: Gap Decomposition & `ProofKernel` Audit (`m1_gap/`)
- [`m1_gap/GAP_AND_PROOFKERNEL.md`](m1_gap/GAP_AND_PROOFKERNEL.md) — Full M1 report, ladder tables, exact `file:line` C++ input dependency matrix, and master ROI ranking table.
- [`m1_gap/gap_decomp.py`](m1_gap/gap_decomp.py) $\to$ [`m1_gap/gap_decomp_output.txt`](m1_gap/gap_decomp_output.txt), [`m1_gap/gap_decomp_summary.json`](m1_gap/gap_decomp_summary.json) — 1M Tromp, 2M Tromp, and 10M read-only `pilot1e7` decomposition, multiplicity inflation, and Stage-1 rejection string audit.
- [`m1_gap/audit_proofkernel.py`](m1_gap/audit_proofkernel.py) $\to$ [`m1_gap/audit_proofkernel_output.txt`](m1_gap/audit_proofkernel_output.txt) — Deterministic (`seed=20261208`) `280/280` invariance battery + `20/20` targeted minimal 1-edit controls (`P1–P8`) against `texelutil.exe`.
- [`m1_gap/run_capped.ps1`](m1_gap/run_capped.ps1), [`m1_gap/cpu_cap_confirm.txt`](m1_gap/cpu_cap_confirm.txt) — `BelowNormal` / CPU-1 (`Aff=2`) launcher and live `Get-Process` logs.

### Milestone 2: Exact Multiplicity-1 Explicit Bounds (`m2_exact/`)
- [`m2_exact/README.md`](m2_exact/README.md) — M2 summary, exact 46-digit ladder, `S_0..S_8` table, and reproduction commands.
- [`m2_exact/SPEC_R.md`](m2_exact/SPEC_R.md) — Formal mathematical specification of `R_BC`, `R_0`, `R_0A`, `R_1`, `R_2` (clean-room interface).
- [`m2_exact/SOUNDNESS_PROOF.md`](m2_exact/SOUNDNESS_PROOF.md) — Formal proofs of $L \subseteq R_2$, $m_R = 1$, exact DP/IE/Mode-A/symmetries/toggles/`u256` bounds.
- [`m2_exact/hybrid_counter.cpp`](m2_exact/hybrid_counter.cpp) — Exact 256-bit C++17 counter (out-of-tree binary in `D:\tools\builds\hybrid044\`).
- [`m2_exact/out_unit_tests.txt`](m2_exact/out_unit_tests.txt), [`m2_exact/out_ur_bc_head.txt`](m2_exact/out_ur_bc_head.txt), [`m2_exact/out_ur_local_head.txt`](m2_exact/out_ur_local_head.txt), [`m2_exact/out_d1_bc.txt`](m2_exact/out_d1_bc.txt), [`m2_exact/out_d1_local.txt`](m2_exact/out_d1_local.txt), [`m2_exact/out_d1_local_modea.txt`](m2_exact/out_d1_local_modea.txt), [`m2_exact/out_d1_r1_r2_case000.txt`](m2_exact/out_d1_r1_r2_case000.txt) — Raw exact integer outputs.
- [`m2_exact/reconcile_m2.py`](m2_exact/reconcile_m2.py) $\to$ [`m2_exact/m2_reconciliation_output.txt`](m2_exact/m2_reconciliation_output.txt), [`m2_exact/m2_exact_counts.json`](m2_exact/m2_exact_counts.json) — Cross-file exact integer reconciliation & flat JSON for M3.
- [`m2_exact/verify_unit_m2.py`](m2_exact/verify_unit_m2.py) $\to$ [`m2_exact/verify_unit_m2_output.txt`](m2_exact/verify_unit_m2_output.txt) — Small-board brute-force tests (`5/5 PASS`).
- [`m2_exact/edge_games_m2.py`](m2_exact/edge_games_m2.py) $\to$ [`m2_exact/edge_games_m2_output.txt`](m2_exact/edge_games_m2_output.txt) — Constructive `python-chess` boundary games & 1-step illegal tweaks (`27/27 PASS`).
- [`m2_exact/mc_and_legal_m2.cpp`](m2_exact/mc_and_legal_m2.cpp) $\to$ [`m2_exact/mc_and_legal_m2_output.txt`](m2_exact/mc_and_legal_m2_output.txt) — `0 / 216,271` 9-corpus legal audit & 1M Tromp HT check.
- [`m2_exact/run_capped.ps1`](m2_exact/run_capped.ps1), [`m2_exact/cpu_cap_verification.log`](m2_exact/cpu_cap_verification.log) — `BelowNormal` / CPU-0 (`Aff=1`) launcher and live `Get-Process` log.

### Milestone 3: Hybrid Estimator Design & Pre-Registration (`m3_estimator/`)
- [`m3_estimator/HYBRID_ESTIMATOR_DESIGN.md`](m3_estimator/HYBRID_ESTIMATOR_DESIGN.md) — Full theorems (`1.1–3.4`, `Lemma 3.5`), DP-walk sampler proof, locked equal-budget tables, and `hybrid_prereg.json` v1.2 blueprint.
- [`m3_estimator/extract_moments.py`](m3_estimator/extract_moments.py) $\to$ [`m3_estimator/extract_moments_output.txt`](m3_estimator/extract_moments_output.txt), [`m3_estimator/empirical_moments.json`](m3_estimator/empirical_moments.json) — Saved `pilot1e7`, Tromp 1M, and `029` complexity-ladder moments.
- [`m3_estimator/eval_spec_r_moments.py`](m3_estimator/eval_spec_r_moments.py) $\to$ [`m3_estimator/eval_spec_r_moments_output.txt`](m3_estimator/eval_spec_r_moments_output.txt), [`m3_estimator/spec_r_moments.json`](m3_estimator/spec_r_moments.json) — Direct `SPEC_R` predicate evaluation on Tromp 1M & `pilot1e7` chunks `0..9`.
- [`m3_estimator/verify_dp_sampler.py`](m3_estimator/verify_dp_sampler.py) $\to$ [`m3_estimator/verify_dp_sampler_output.txt`](m3_estimator/verify_dp_sampler_output.txt), [`m3_estimator/dp_sampler_results.json`](m3_estimator/dp_sampler_results.json) — Toy 5-layer bijection (`0/68,160` fails) & 150-bit uniformity tests.
- [`m3_estimator/verify_spec_r_slice.py`](m3_estimator/verify_spec_r_slice.py) $\to$ [`m3_estimator/verify_spec_r_slice_output.txt`](m3_estimator/verify_spec_r_slice_output.txt), [`m3_estimator/spec_r_slice_results.json`](m3_estimator/spec_r_slice_results.json) — Real 8×8 `SPEC_R` Slice A1 (`R_0A`/`R_2` rejection + Thm 2.3 MC) & Slice B (EP Branch L/R).
- [`m3_estimator/mc_verify_estimator.py`](m3_estimator/mc_verify_estimator.py) $\to$ [`m3_estimator/mc_verify_estimator_output.txt`](m3_estimator/mc_verify_estimator_output.txt), [`m3_estimator/mc_verify_results.json`](m3_estimator/mc_verify_results.json) — Monte Carlo verification of multiplicity floor, 3P Nested vs Diff, unbiased variance (`95.02%` coverage), and unknowns envelope.
- [`m3_estimator/project_hybrid.py`](m3_estimator/project_hybrid.py) $\to$ [`m3_estimator/project_hybrid_output.txt`](m3_estimator/project_hybrid_output.txt), [`m3_estimator/hybrid_projections.json`](m3_estimator/hybrid_projections.json) — Locked M2 equal-budget / equal-CI tables & DP-speed sensitivity.
- [`m3_estimator/cpu_cap_verification.log`](m3_estimator/cpu_cap_verification.log) — Live `Get-Process` verification (`BelowNormal`, Aff `2`).

### Independent Clean-Room Verification (`verify_m1_m3_m4/` & `verify_m2/`)
- **`verify_m1_m3_m4/` (`@verifier-audit`):** Independent recomputations & synthetic batteries for M1 ([`verify_m1_gap_independent.py`](verify_m1_m3_m4/verify_m1_gap_independent.py), [`verify_m1_texel_perturbations.py`](verify_m1_m3_m4/verify_m1_texel_perturbations.py), [`prep_proofkernel_source_notes.md`](verify_m1_m3_m4/prep_proofkernel_source_notes.md)) and M3 ([`verify_m3_independent.py`](verify_m1_m3_m4/verify_m3_independent.py), [`verify_m3_spec_r_independent.py`](verify_m1_m3_m4/verify_m3_spec_r_independent.py), [`verify_m3_locked_m2.py`](verify_m1_m3_m4/verify_m3_locked_m2.py)), all `*_output.txt`/`*.json` logs, and [`process_cap_audit.log`](verify_m1_m3_m4/process_cap_audit.log).
- **`verify_m2/` (`@verifier-exact` — UNCONDITIONAL PASS):** Full verification report ([`REPORT_M2.md`](verify_m2/REPORT_M2.md)), automated `760`-integer reconciliation ([`compare_m2_exact.py`](verify_m2/compare_m2_exact.py) $\to$ [`compare_m2_exact_output.txt`](verify_m2/compare_m2_exact_output.txt), `0` discrepancies), independent clean-room C++20 counter ([`clean_m2_counter.cpp`](verify_m2/clean_m2_counter.cpp)) and outputs ([`clean_m2_selftest_output.txt`](verify_m2/clean_m2_selftest_output.txt), [`clean_m2_urpos_toggles_output.txt`](verify_m2/clean_m2_urpos_toggles_output.txt), [`clean_m2_d1_nonray_output.txt`](verify_m2/clean_m2_d1_nonray_output.txt), [`clean_m2_urpos_8ray_output.txt`](verify_m2/clean_m2_urpos_8ray_output.txt), [`clean_m2_step_a_s0_output.txt`](verify_m2/clean_m2_step_a_s0_output.txt), [`clean_m2_step_a_s1_output.txt`](verify_m2/clean_m2_step_a_s1_output.txt), [`clean_m2_flagship_r1_r2_output.txt`](verify_m2/clean_m2_flagship_r1_r2_output.txt)), pure-Python arbitrary-precision unit & 8×8 Signed-IE reference suite ([`clean_m2_unit_and_ref.py`](verify_m2/clean_m2_unit_and_ref.py) $\to$ [`clean_m2_unit_and_ref_output.txt`](verify_m2/clean_m2_unit_and_ref_output.txt)), independent 10-corpus `216,718`-row legal sweep + sharp boundary games (`minK = 6 == c = 6`) + `600`-game (`52,807`-ply) biased fuzzer ([`load_legal_corpora.py`](verify_m2/load_legal_corpora.py) $\to$ [`prep_corpora_check.txt`](verify_m2/prep_corpora_check.txt), [`clean_m2_legal_and_adversarial.py`](verify_m2/clean_m2_legal_and_adversarial.py) $\to$ [`clean_m2_legal_and_adversarial_output.txt`](verify_m2/clean_m2_legal_and_adversarial_output.txt)), and [`run_capped.ps1`](verify_m2/run_capped.ps1) / [`process_cap_audit.log`](verify_m2/process_cap_audit.log).

---

## Hygiene & Safety Rules Followed

- **Zero contact with `D:\tools\runs\big9e8`** across every script and log.
- **Strictly read-only** on `D:\tools\runs\pilot1e7`, `experiments/018-big-run/`, `038-cv-preregistration/`, `040-post-run-checklist/`, and all prior experiment folders.
- **Zero `.exe`, `.o`, `.pyc`, or `__pycache__`** anywhere under `experiments/044-hybrid-bound/` (Python always invoked with `D:\tools\venv\Scripts\python.exe -B -I`; C++ binaries compiled strictly out-of-tree under `D:\tools\builds\hybrid044\` and `D:\tools\tmp\044\`).
- **All compute runs verified `BelowNormal` within the `<= 2`-thread swarm cap** via live `Get-Process` logs in all 5 subfolders.
