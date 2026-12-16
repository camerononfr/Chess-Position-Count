# Experiment 045 — Phase 2 Final Milestone 5, Hygiene & Draft-`CLAIMS` Audit Report (`REPORT_FINAL.md`)

- **Verifier:** `@verifier-math` (Independent Verifier #1)
- **Audited Targets:**
  - [SUMMARY.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SUMMARY.md) & [README.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/README.md) (Milestone 5)
  - All primary raw logs & JSONs across [m1_theory/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/), [counter/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/), [post_run_job/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/), [verify_theory/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/), and [verify_exact/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/)
  - All 4 `cpu_cap_verification.log` files, repo binary/cache hygiene, zero-`big9e8`/`018` compliance, and repository `git status` / `git diff` isolation
- **Date:** 2026-12-10
- **Automated Audit Evidence:** [audit_final_045.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/audit_final_045.py) → [audit_final_045_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/audit_final_045_output.txt)
- **Overall Phase 2 / Final Verdict:** **UNCONDITIONAL PASS** (both minor items caught on initial pass `#67` were fixed and re-verified in `#68`; `0` numerical discrepancies, `0` epistemic/honest-limit defects, `0` CPU-cap violations, `0` forbidden repo artifacts, `0` `big9e8`/`018` contacts, `0` edits outside `experiments/045-two-king/`).

Every claim below carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`) per [AGENTS.md](file:///c:/Users/eljay/Music/Chess%20Positions/AGENTS.md).

---

## 1. Line-by-Line Digit & Arithmetic Verification of `SUMMARY.md` and `README.md` (`COMPUTED` — `PASS`)

Programmatically checked by [audit_final_045.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/audit_final_045.py) against all primary saved outputs (`counter/r3_exact_counts.json`, `counter/reconcile_045_output.txt`, `post_run_job/smoke_merged.json`, `post_run_job/smoke_test_output.txt`, `verify_exact/compare_045_exact_output.txt`, `verify_exact/clean_*.txt`, `m1_theory/audit_and_proj_b2_output.txt`, `verify_theory/independent_audit_and_ht_output.txt`, and `experiments/044-hybrid-bound/m2_exact/`):

1. **Exact `>= 30`-Digit Integer Reconciliation (`0`-Digit Tolerance):**
   - `SUMMARY.md`: **`67 / 67`** exact 35..46-digit integers matched against primary raw files (`0` unmatched).
   - `README.md`: **`1 / 1`** exact 45-digit integer (`|R_2|`) matched (`0` unmatched).
2. **Derived Arithmetic, Ratios & 1M Tromp HT Reconciliation:**
   - Exact C34 B2-active asymmetry `Q_kq - K_kq` in `R_0AB`: `32,873,614,699,094,680,435,242,678,015,189,295` (`+3.287e34`) — **EXACT**.
   - All `6` fixed-attacker `R_0B / R_0` retention ratios (`61.51%`, `60.61%`, `85.03%`, `41.34%`, `39.73%`, `78.44%`) and `(d4, d6)` `R_0B / R_0 = 67.33%` — **EXACT**.
   - All **`37 / 37`** headline 1M Tromp HT estimates, SEs, ratios (`-20.5792%`, `1.6222×` Österlund, `11.15×` below Tromp `head`), `k_loc` bucket masses, and pooled `{a1, h1}` / `{d4, e4}` slice projections — **EXACT**.
3. **Wording Defect Caught & Re-Verified Fixed (`#67` → `#68`):**
   - Initial audit caught `SUMMARY.md:55,157` describing `216,321` as "distinct legal FENs"; direct deduplication across the 10 corpora proved `216,321` total corpus rows contain **`213,514` distinct 4-field D1 FENs** (`2,807` cross-corpus overlapping rows). Fixed in `#68` to `216,321 known-legal corpus entries (213,514 distinct 4-field D1 FENs)` and re-verified (`audit_final_045_output.txt`).
   - Initial audit also noted `README.md:68-69` invoked `reconcile_045.py` and `compare_045_exact.py` directly under §2A (*Strictly Capped While `big9e8` Runs*). Fixed in `#68` to route both through `run_capped.ps1` (`-Slot A` / `-Slot B`).
4. **Clickable Link Integrity (`file:///`):**
   - **`0` broken links** across `SUMMARY.md`, `README.md`, `SPEC_R3.md`, `SOUNDNESS_PROOF.md`, `DESIGN_AND_BENCH.md`, `post_run_job/README.md`, and `REPORT_M1.md` (`130 / 131` total links across all 8 markdown files valid; the single non-blocking cosmetic link typo is a context reference inside `verify_exact/REPORT_EXACT.md:11` pointing to `044-mode-a-exact` instead of `044-hybrid-bound`).

---

## 2. Epistemic Labeling, Honest Limits & Draft `CLAIMS.md` Audit (`PASS`)

Line-by-line review of [SUMMARY.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SUMMARY.md) confirms strict compliance with [AGENTS.md](file:///c:/Users/eljay/Music/Chess%20Positions/AGENTS.md):

1. **Plain-English Summary First (§1):** Clearly explains `B2` (`k_loc <= 1`), why close-range attacks are unblockable, projected `|R_3| ≈ 7.825e44` (`-20.58%` below `|R_2|`, `1.622×` Österlund), the exact verified double-blind slice scope, and why full 1,806-pair `|R_3|` triggered Milestone 4 (`post_run_job/`).
2. **Epistemic Hygiene (`PROVEN` / `COMPUTED` / `ESTIMATED`):**
   - Theorems (`B2` soundness, `flip` invariance, $L \subseteq R_3 \subseteq R_2$, `1,806`-pair L–R symmetry, `s_K` ray truncation, Signed-IE identity, overflow headroom) are labeled `PROVEN`.
   - Legal corpus audits, adversarial fuzzers, unit/brute-force tests, `58/58` double-blind overlapping slice counts (`116` exact 37–44 digit integers), `7/7` Milestone 2 `044` gates, `176`-shard manifest checks, and `3/3` smoke shards are labeled `COMPUTED`.
   - Full all-32 `|R_0B|, |R_0AB|, |R_1B|, |R_3|` magnitudes and 12-thread post-run ETAs are strictly labeled `ESTIMATED` (never misrepresented as exact computed totals).
3. **Honest Limits (§5):** Explicitly documents all 4 open limits: (i) full 45-digit `|R_3|` and full 176-shard `--b2 off` `|R_2|` await post-`big9e8` execution of `post_run_job/`; (ii) pure-Python `8×8` slices were capped under live contention (relying on small-board brute-force + $7^8$ DFA in Python + two orthogonal C++20 engines + Python `int` merge checks); (iii) hard-kill orphan `pf_<PID>_*.bin` cleanup note; (iv) future tightening beyond `R_3` (`Mode B`, `N1`, `B1`, all-32 rays).
4. **Draft `CLAIMS.md` Entries (`Draft C42` & `Draft C43`, §6):** Both match `CLAIMS.md`'s exact schema (`Statement`, `Epistemic label`, `Verification status`, `Evidence`, `Counterexamples`, `What it changes`), accurately cite verified evidence and limits, and **`CLAIMS.md` itself was NOT modified**.

---

## 3. CPU-Cap Compliance, Zero-`big9e8` Contact, Repo Hygiene & Git Isolation (`COMPUTED` — `PASS`)

1. **All 4 `cpu_cap_verification.log` Files (`109 / 109` Total Logged Runs, `0` Violations):**
   - [m1_theory/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/m1_theory/cpu_cap_verification.log): `12 / 12` PASS (`BelowNormal`, `prePriority=BelowNormal(0x4000)`, Slot A `aff=1` / selftest Slot B `aff=2`).
   - [counter/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/cpu_cap_verification.log): `49 / 49` PASS (`Slot A`, `BelowNormal`, `Affinity=1`).
   - [verify_exact/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/cpu_cap_verification.log): `39 / 39` PASS (`Slot B`, `BelowNormal`, `Affinity=2`).
   - [verify_theory/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_theory/cpu_cap_verification.log): `9 / 9` PASS (`Slot B`, `BelowNormal`, `Affinity=2`, including final `audit_final_045_recheck` entry #9 appended after reading entries 1–8).
2. **Zero Contact with `D:\tools\runs\big9e8` or `experiments/018-big-run` (`PASS`):**
   - Full code scan of every `.py`, `.cpp`, and `.ps1` file in `experiments/045-two-king/` finds only `6` docstring/comment lines reminding operators not to run 12 threads until `big9e8` completes and `0` filesystem reads, listings, or writes to `big9e8` or `018-big-run`.
3. **Zero Repo Binaries / Bytecode Caches (`PASS`):**
   - Recursive scan of `experiments/045-two-king/` confirms **`0`** `.exe`, `.o`, `.obj`, `.pyc`, `.pyo`, `.bin`, `.dll`, or `__pycache__` artifacts inside the repository (all builds and scratch kept strictly under `D:\tools\builds\twoking045\` and `D:\tools\tmp\045\`).
4. **Git Isolation (`PASS`):**
   - `git diff --name-only` is **empty (`[]`)**: ZERO modifications to `HANDOFF.md`, `LOG.md`, `CLAIMS.md`, `AGENTS.md`, or any tracked experiment folder.
   - `git status --porcelain` shows only `experiments/045-two-king/` plus pre-existing untracked `experiments/041-lower-bound/` (last modified `2026-12-09 02:12 AM`, ~17 hours prior to Experiment 045). When committing, `@theorist` must stage strictly by explicit path: `git add experiments/045-two-king/` (leaving `041-lower-bound/` unstaged and never pushing).

---

## 4. Final Sign-Off

**Experiment 045 Phase 1 (`REPORT_M1.md`) & Phase 2 (`REPORT_FINAL.md`) Verdict: UNCONDITIONAL PASS.**
Cleared for `@theorist` to commit `experiments/045-two-king/` by explicit path (no push) and for `@coordinator` final closure.
