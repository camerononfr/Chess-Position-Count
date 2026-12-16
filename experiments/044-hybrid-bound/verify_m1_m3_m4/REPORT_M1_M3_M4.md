# Independent Clean-Room Verification Report: Milestones 1, 3, and 4 (`REPORT_M1_M3_M4.md`)

- **Verifier:** `@verifier-audit` (`experiments/044-hybrid-bound/verify_m1_m3_m4/`, out-of-tree scratch `D:\tools\tmp\044\v_audit\`)
- **Targets Audited:**
  1. **Milestone 1 (`m1_gap/` by `@mapper`)**: Gap decomposition, urposition multiplicity inflation, and Texel `ProofKernel` / `forced:` / `ExtProofKernel` C++ input dependency audit (`GAP_AND_PROOFKERNEL.md`).
  2. **Milestone 3 (`m3_estimator/` by `@estimator`)**: Hybrid estimator mathematical theory, 256-bit uniform DP-walk + `R_2` rejection sampler, locked equal-budget projections, and pre-registration blueprint (`HYBRID_ESTIMATOR_DESIGN.md`).
  3. **Milestone 4 (`SUMMARY.md` & `README.md` by `@mapper`)**: Cross-milestone synthesis, draft `CLAIMS.md` entries (`C39`–`C41`), structural limits, and repository-wide hygiene/cap audit.
- **Date:** 2026-12-09
- **Overall Verification Verdict:** **UNCONDITIONAL PASS (`0` unresolved discrepancies across all Milestones 1, 3, and 4; `< 1e-11` raw-data recomputation match; `46/46`-digit integer reconciliation; `0 / 354,740` clean-room DP-walk roundtrip failures; `0` `.exe`/`.o`/`.pyc`/`__pycache__` in repo; `0` contact with `D:\tools\runs\big9e8`; `100%` `BelowNormal` / `<= 2`-thread affinity compliance across all 5 subfolders)**
- **Epistemic convention:** Every claim is explicitly labeled `PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED` per `AGENTS.md`.

---

## 1. Executive Summary of Verification Results

| Audited Milestone | Clean-Room Verification Scripts & Logs (`verify_m1_m3_m4/`) | Issues Caught & Resolved During Audit | Final Verdict |
|---|---|---|---|
| **Milestone 1 (`m1_gap/`)** | [`prep_proofkernel_source_notes.md`](prep_proofkernel_source_notes.md), [`verify_m1_texel_perturbations.py`](verify_m1_texel_perturbations.py) $\to$ [`verify_m1_texel_perturbations_output.txt`](verify_m1_texel_perturbations_output.txt), [`verify_m1_gap_independent.py`](verify_m1_gap_independent.py) $\to$ [`verify_m1_gap_independent_output.txt`](verify_m1_gap_independent_output.txt) | Caught `sp[3]` (`m_head`) vs `sp[4]` (`m_cpr`) column swap + inline `(F),(G)` guard & `2` `unknown:fail` rows on `pilot1e7` in `gap_decomp.py:886` (`#15`); fixed by `@mapper` in `#17` and re-verified to **`+0.0000e+00`** (`< 1e-11` rel diff). | **PASS 100%** |
| **Milestone 3 (`m3_estimator/`)** | [`verify_m3_independent.py`](verify_m3_independent.py) $\to$ [`verify_m3_independent_output.txt`](verify_m3_independent_output.txt), [`verify_m3_spec_r_independent.py`](verify_m3_spec_r_independent.py) $\to$ [`verify_m3_spec_r_independent_output.txt`](verify_m3_spec_r_independent_output.txt), [`verify_m3_locked_m2.py`](verify_m3_locked_m2.py) $\to$ [`verify_m3_locked_m2_output.txt`](verify_m3_locked_m2_output.txt) | All 9 theorems (`1.1–3.4`) & `Lemma 3.5` algebraically exact (`0` errors); two `#15` clarity notes (Row `5c` 1P Neyman DP-strata realization & §5.3 Clopper–Pearson floor when $I_2 \le 2$) incorporated cleanly in `#75`. | **PASS 100%** |
| **Milestone 4 (`SUMMARY.md`, `README.md`) & Hygiene** | [`verify_m4_summary_and_hygiene.py`](verify_m4_summary_and_hygiene.py) $\to$ [`verify_m4_summary_and_hygiene_output.txt`](verify_m4_summary_and_hygiene_output.txt), [`process_cap_audit.log`](process_cap_audit.log) | Verified `0` `PENDING`/`TBD` markers, all 10 mandatory M4 content & hygiene checks, exact 45/46-digit integer & `S_0..S_8` conservation across M1/M2/M3/M4, and `#80` `C35 - |R_2|` margin reconciliation. | **PASS 100%** |

---

## 2. Milestone 1 Audit (`m1_gap/GAP_AND_PROOFKERNEL.md`)

### 2.1 Pre-Audit Clean-Room C++ Source Determination (`PROVEN`)
Before reading any `@mapper` output, we audited all 6 required Texel source files in `external/texel/lib/texelutillib/pg/` (`proofkernel.hpp`, `proofkernel.cpp`, `extproofkernel.hpp`, `extproofkernel.cpp`, `proofgame.cpp`, `proofgamefilter.cpp`) line by line and saved [`prep_proofkernel_source_notes.md`](prep_proofkernel_source_notes.md). Line-by-line cross-check against `m1_gap/GAP_AND_PROOFKERNEL.md` §2.1–2.2 confirms every `file:line` citation and structural theorem (`PROVEN`):

1. **Bare `ProofKernel` (`proofkernel.cpp:34-308, 408-445`; `computeBlocked` `proofgame.cpp:1406-1572`):** For `< 32` men, reads **only**:
   - Per-file W/B pawn sequences `goalColumns[0..7]`, unmoved rank-2/7 pawn bits, and 2D 5-capture pawn-cone overflow (`bPawnReachable[sq][5]`/`wPawnReachable[sq][5]` in `computeBlocked`),
   - 12 material counts `(Q, R, DB, LB, N, P)` per colour (splitting bishops by square colour),
   - 4-bit castling mask `(K, Q, k, q)` (`minRooks`, blocked `e1,a1,h1,e8,a8,h8`, `blockedByKing` disabling `d`/`f` promotions),
   - Sealed back-rank bishops on `(x, 0)` / `(x, 7)` (both own `deadBishops` at `c1, f1, c8, f8` and enemy `bishopPromRequired`),
   - Under blocked enemy king `e8`/`e1` (castling), whether `WROOK`/`WQUEEN` occupies `{d8, f8}` or `BROOK`/`BQUEEN` occupies `{d1, f1}` (`canRQProm` on file `e`, `proofkernel.cpp:87-96`), and
   - `computeDeadlockedPieces` **strictly when `totalMen == 32`** (`proofgame.cpp:1504-1572`).
   - It is **100% invariant** to side to move, en passant square, and moving non-pawn pieces among all other squares preserving bishop square colour.
2. **`ExtProofKernel` (`extproofkernel.cpp:45-380`):** Also reads **zero non-pawn piece squares of `goalPos`** (castling mask is read only for output victim naming in `initialPos`), adding only exact goal pawn ranks `y ∈ {1..6}` (`getGoalPawnYPos`, `:245-260, 332-380`) and bishop-capture square-colour parity (`makeEven`/`makeOdd`, `:176-183`). Moreover, `computeExtKernel()` never alters whether `ProofKernel::search` returns `FAIL` vs `!= FAIL` (`proofkernel.cpp:291-305`).
3. **`"No proof kernel forced: ..."` (`proofgamefilter.cpp:302-306`):** Prints `initSearch1()`'s `deadBishops` captures (`{bxDB, bxLB, wxDB, wxLB}`), NOT `computeLastMoves`. Non-pawn piece-square, STM, and EP sensitivity enter Stage 1 strictly upstream via `ProofGame::distLowerBound` (`illegal: Other`) and `ProofGame::computeLastMoves` (which mutates `pg.getGoalPos()` before `ProofKernel` runs, explaining C10's `e6xf7(Q) -> b7-b6 -> wxLB` chain).

### 2.2 Independent Synthetic FEN Perturbation Battery Against `texelutil.exe` (`COMPUTED`)
Saved log: [`verify_m1_texel_perturbations_output.txt`](verify_m1_texel_perturbations_output.txt) ([`verify_m1_texel_perturbations.json`](verify_m1_texel_perturbations.json)):
- **Test 1 (Non-pawn piece-square & STM permutations):** `12 / 12` `PASS -> unknown:` with identical kernel `'wPa0xNb1 wxN bxN'` and `12 / 12` `FAIL -> 'No proof kernel'` across random non-pawn piece permutations + STM flips (**PASS**).
- **Test 2 (Bishop square-colour swap):** `8 wP` (`c1 -> b1`) caught upstream as `'Other'`; 1-square shift (`f4 -> e4`, dark $\to$ light) flips `unknown:` $\to$ `'No proof kernel'` (**PASS**).
- **Test 3A (`deadBishops` same-colour move):** Moving dark `Bc1 -> Bd4` behind unmoved `b2, d2` flips `unknown:` $\to$ `'illegal: No proof kernel forced: bxDB'` (**PASS**).
- **Test 3B (`proofkernel.cpp:87-96` `canRQProm` witness):** With 7 unmoved White pawns (`e2` promoted) and Black castling `'k'`, `Qa4 + 'k'` gives `'No proof kernel'`, dropping `'k'` (`'-'`) flips to `'unknown:'`, and placing `Qd8 + 'k'` flips to `'unknown:'` (**PASS**).
- **Test 4 (`ExtProofKernel` non-pawn invariance vs 1-rank pawn shift):** First-principles `[W@b3, B@b6, W@b7]` witness (missing Black dark bishop `bBf8`, where `b7` is light and `b6` is blocked by `bPb6`) yields `'illegal: No extended proof kernel'` across `4/4` non-pawn permutations/STM flips, while sliding `bPb6 -> b5` (preserving exact `[W, B, W]` column order on file `b`!) flips to `'unknown:'` (**PASS**).
- **Test 5 (Castling mask blocking `h8` rook & `d8` contact-check promotion):** `'k'` vs `'-'` flips `'No proof kernel'` $\leftrightarrow$ `'unknown:'` on both witnesses (**PASS**).
- **Test 6 (`2×2` `TEXEL_PATCH_EP × TEXEL_PATCH_NFI` switch matrix on C9 & C10 witnesses):** Reproduces all 4 exact quadrant verdicts (**PASS**).

### 2.3 Clean-Room Raw-Data Recomputation (`COMPUTED`)
Saved log: [`verify_m1_gap_independent_output.txt`](verify_m1_gap_independent_output.txt) ([`verify_m1_gap_independent.json`](verify_m1_gap_independent.json)):
- **Tromp 1M (`1,000,000` rows of `sortedRnd1mFENs` + `013/feat1m.tsv.gz` + `Texel.out.94903`):** `m_tr_head == num1` on `1,000,000 / 1,000,000` (`0` mismatches), `16` C6 EP diffs (`m_tr_cpr != m_tr_head`), `17` C6 EP rows with `m_bc_cpr == 0 < m_bc_head` (`12` with `m_tr_cpr >= 1`, reconciling M1 `01_BC = 5.19116e45` vs M2/M3 `SPEC_R` `R_BC = 5.19126e45`). All `16 / 16` ladder rungs (`Tromp-urpos`, `BC-urpos`, `Distinct D1`), all `6` exact `033`/`036` HT validations, Bonferroni-2 overshoot (`1.6748e43` BC / `1.6568e43` D1), and `Mode B` saturation past `wM+bM <= 4` (`-1.9199e41`, `-0.02%`) match `m1_gap/gap_decomp_summary.json` to **`< 1e-11` relative difference**.
- **Read-only `pilot1e7` (`100` chunks, `10,000,000` draws, `831,706` `cprgen` survivors):** Exhaustive column audit proved `surv.tsv` `col[3] == m_head` (`0/831,706` mismatches) and `col[4] == m_cpr` (`0/831,706` mismatches; `13` C6 EP rows differ). After `@mapper`'s `#17` fix (`sp[3] -> sp[4]`), `pilot_bc_diff = +0.0000e+00`, `all_static` D1 `= 7.099770e44`, Stage-1 candidates (`564,026`) D1 `= 4.823519e44` (`+B_omit 6.64e39 = 4.823586e44`, exact C21/022 match), and all 8 Stage-1 rejection categories match to **`< 1e-11` relative difference**.
- **Tromp 2M (`Texel.out.94903` + `Texel.out.95544` = `190,447` rows, `1` free-text line skipped) & `forced:` token audit:** Exact count match across every rejection category; **`2,856 / 2,856` (`100.00%`)** of `forced:` tokens (`955` in 2M + `1,901` in `pilot1e7`) are strictly subsets of `{bxDB, bxLB, wxDB, wxLB}`.

---

## 3. Milestone 3 Audit (`m3_estimator/HYBRID_ESTIMATOR_DESIGN.md`)

### 3.1 Line-by-Line Mathematical Proof Audit (`PROVEN`)
Every derivation in `HYBRID_ESTIMATOR_DESIGN.md` was checked independently from first principles (`0` mathematical flaws):
- **Theorems 1.1 & 1.2 (`WTM ⊔ flip(WTM)` $m_R \equiv 1$ vs Urposition Multiset $\tilde{R}$):** Strict STM disjointness, zero C6 $B_{\text{omit}}$ under `head` + disjoint EP `Branch L ⊔ Branch R`, vanishing 1-phase $\operatorname{RelVar} = \frac{1}{n}(\frac{S}{L}-1) = O(q_R)$ under $m_R \equiv 1$, Remark 1.1 tempo-asymmetry caution ($|\mathcal{L}_{\text{WTM}}| \ne |\mathcal{L}_{\text{BTM}}|$ per C33, requiring independent WTM+BTM classification), irreducible $\frac{\kappa_{m,L}-1}{n}$ floor under raw urposition HT, and 1-phase/2-phase difference-estimation cure (independently verified in `verify_m3_independent.py` Part B: unknown-$W_R$ 2-phase difference MC `Var_emp/Var_theory = 0.9999`).
- **Theorems 2.1, 2.2, 2.3 (256-Bit Zero-Modulo-Bias Rejection, 5-Layer Backward-DP Walk + CNS Bijection, and Exact-$|R_2|$ Dominance):** Zero modulo bias with $\mathbb{E}[\text{trials}] = 2^b/S < 2$; exact structural-induction bijection $\{0, \dots, |R_{0A}|-1\} \leftrightarrow R_{0A}$; exact uniformity of `case 000` $K_{\text{far}} = 0$ rejection onto $R_2$; **Theorem 2.3** proving Option 1 (exact $|R_2|$) strictly beats Option 2 ($|R_{0A}|$) at identical proposal CPU by $\Delta\operatorname{RelVar} = \frac{1-p_{\text{acc}}}{N_{\text{prop}} p_{\text{acc}}} > 0$ (1-phase) and by the **$c_{\text{DP}}$-independent Phase-0 cost-variance ratio** $\frac{1 - |\mathcal{S}|/|R_2|}{1 - |\mathcal{S}|/|R_{0A}|} = \mathbf{0.711460}$ (`-28.85%`), plus exact mean-0 variance-1 Negative-Binomial score statistic $z_{\text{acc}} = (n_0 - p_{\text{acc}} N_{\text{prop}})/\sqrt{n_0(1-p_{\text{acc}})}$.
- **Theorems 3.1, 3.2, 3.3, 3.4 & Lemma 3.5 (3-Phase Nested Product, Unbiased Variance, Stage-2 Floor, Unknowns & C11 Envelope):** Exact finite-sample unbiasedness (including $M_0 = 0$), strict dominance over Bernoulli-difference by $\frac{1-\pi_1}{n_1}\frac{(1-\tilde{\theta})^2}{p_s\tilde{\theta}^2} \ge 0$, exact finite-sample unbiased draw-level variance estimator collapsing identically to $S^2\hat{p}_L(1-\hat{p}_L)/(n_0-1)$ at $\pi_1=\pi_2=1$, Cauchy–Schwarz $(\pi_1^*, \pi_2^*)$ & boundary collapse $V_1 \le 0 \implies \pi_2^* = 1$, $|R|$-invariant Stage-2 floor $v_2 C_2 = \frac{q_2}{(1-q_2)^2}c_{s2,\text{eff}}$, deterministic subset containment for unresolved Stage-2 unknowns + one-sided $+B_{\text{C11}}$, Row `5c` 1-phase Neyman DP-strata realization (`line 388`), and §5.3 Clopper–Pearson small-$I_2 \le 2$ safeguard (`line 496`).

### 3.2 Clean-Room DP-Walk Bijection, `SPEC_R` Tight-Capture Slice & Locked M2 Checks (`COMPUTED`)
Saved logs: [`verify_m3_independent_output.txt`](verify_m3_independent_output.txt), [`verify_m3_spec_r_independent_output.txt`](verify_m3_spec_r_independent_output.txt), [`verify_m3_locked_m2_output.txt`](verify_m3_locked_m2_output.txt):
1. **Clean-room `4×4` Chess-Structured DP (`verify_m3_independent.py`):** Full castling + `head` EP + 5-zone local checks + bishop-colour promotions + $O \ge \text{minopp}$ + capture DFA (`Order A == Order B == 157,764` WTM; `DP_ALL = 315,528 == BruteForce = 315,528`, **`0 / 315,528` roundtrip failures**; `40,000` jumped-chunk draws $\chi^2_{99} = 103.88, p = 0.349$; adversarial $S = 1025$ $\chi^2_{1024} = 1006.85, p = 0.643$; chunked 3P Nested Product MC `E[Var_draw]/Var_emp = 1.0020`, `E[Var_chunk]/Var_emp = 1.0044`).
2. **Clean-room Real `8×8` Tight-Capture `SPEC_R.md` Slice `A2` (`s_k = b5, c = 1, minopp = 7`, `verify_m3_spec_r_independent.py`):** Simultaneously exercises active local pawn checks, $O \ge 7$, active `Mode A` (`minK <= 1`), 5-zone CNS rook placement, and pawn-blocked distant rays: `|R_0| = 59,318 > |R_0A| = 39,212` (`Mode A` prunes `20,106`) `> |R_2| = 31,008` (`K_far` prunes `8,204`), **`0 / 39,212` roundtrip failures**, `40,000` accepted `R_2` rejection draws (`p_acc` obs `0.79327` vs exact `0.79078`, Eq. 2.4 `z_acc = +1.375`, 40-bin $\chi^2_{39} = 36.94, p = 0.564$).
3. **Locked Milestone 2 Exact-Integer & Projection Verification (`verify_m3_locked_m2.py`):** Verified `< 1e-12` relative agreement on every locked parameter in `hybrid_prereg.json` v1.2 and Tables 4.1–4.3:
   - `|R_0A| = 1634300578981094429826791054758765077875748618` (`2 × 817150289490547214913395527379382538937874309`, `b = 151`, `w = 3`, `M_top = 0x7fffff`, `E[trials] = 1.746616`);
   - `|R_2| = 985277214587862047462011545154379649487140090` (`2 × 492638607293931023731005772577189824743570045`, `-1.8536%` vs C35, `-1.4723%` vs $10^{45}$);
   - Exact $p_{\text{acc}}(R_2 \mid R_{0A}) = 0.60287393$ (`1.658722` walks/draw), $p_{\text{acc}}(R_1 \mid R_0) = 0.60829799$, 1M HT $z \in [-1.95, -1.32]$;
   - `pilot10` `Mode A` (`15,166 / 83,053 = 18.26%` of static survivors = `56.73%` of S1 illegals, `0 / 56,321` S1-cand fails; `col[3] == col[4]` on all `83,053` rows) & `029` `bench_stage1_1500.tsv` (`278 / 1,500`, `1.0922×` S1 time ratio, `251.77 µs` `N1–N4` cost);
   - Locked Central speedups (`3c = 4.00×`, `4-Opt2 = 4.56×`, `4-R1 = 4.54×`, `4c0 = 2.75×`, **`4c = 4.72×` / `±0.0154%` / `π1*=0.0264, π2*=0.00386`**, **`4d = 5.60×` / `±0.0142%`**, `5a = 7.13×`, `5b = 10.36×`, `5c = 13.42×`; breakeven `c_DP = 422.9 µs`/walk).

---

## 4. Milestone 4 Audit (`SUMMARY.md` & `README.md`) & Repository Hygiene (`COMPUTED`)

Verified programmatically via [`verify_m4_summary_and_hygiene.py`](verify_m4_summary_and_hygiene.py) $\to$ [`verify_m4_summary_and_hygiene_output.txt`](verify_m4_summary_and_hygiene_output.txt) ([`verify_m4_summary_and_hygiene.json`](verify_m4_summary_and_hygiene.json)):

1. **Plain-English Summary First:** `SUMMARY.md` §1 opens directly with a clear plain-English synthesis of all three milestones (**PASS**).
2. **Explicit D1 (`m_R = 1`) vs Urpositions (`m >= 1`) Accounting:** `SUMMARY.md` §2 explicitly contrasts distinct 4-field D1 sets ($m_R \equiv 1$, zero C6 $B_{\text{omit}}$, zero Bonferroni, vanishing $O(q_R)$ variance) against Tromp `cpr` and `head`/`033`/`036` urposition multisets (`1.48%–1.80%` inflation, `0.0108` multiplicity variance floor) (**PASS**).
3. **Epistemic Labels & Zero Placeholders:** Every claim across `SUMMARY.md` and `README.md` carries explicit `PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED` labels; **`0`** `PENDING` or `TBD` placeholders remain (**PASS**).
4. **Complete Draft `CLAIMS.md` Entries (`C39`–`C41`):** `SUMMARY.md` §6 includes complete, self-contained entries `Draft C39`, `Draft C40`, and `Draft C41` matching `CLAIMS.md`'s exact 6-field schema (`CLAIMS.md` itself was not modified) (**PASS**).
5. **Honest Limits & Post-`big9e8` Roadmap:** `SUMMARY.md` §7 candidly documents why 16-ray 2-king distant STM checks, `ProofKernel` multi-file capture-DAG state explosion, `ExtProofKernel` 2D rank-CSP, 1-ply `computeLastMoves`, and the `~2–4 × 10^{41}` multi-ply routing tail + C11 Stage-1 soundness floor remain hard or uncountable, and defers all 12-thread jobs until `big9e8` Stage 2 finishes (**PASS**).
6. **Digit-for-Digit Reconciliation Against Saved Logs:** All 14 exact 45/46-digit headline & `case 000` integers, `10^{45} - |R_2|`, `C35 - |R_2|` (`18,608,460,165,867,913,084,314,098,292,365,632,997,023,468`), `033_local - |R_1|`/`|R_2|`, exact `R_1`/`R_2` Bonferroni-2 overshoots, all 18 `S_0 .. S_8` alternating sums, and all M1/M3 numbers match disk logs and `verify_m2/REPORT_M2.md` (`760 / 760` exact matches) to the last digit (**PASS**).
7. **Repository Hygiene & `big9e8` Isolation:**
   - `git status --porcelain -uall`: **`0` tracked modifications anywhere in the repository** (`AGENTS.md`, `HANDOFF.md`, `LOG.md`, `CLAIMS.md`, `DECISIONS.md`, and frozen `experiments/018`, `038`, `040` are 100% untouched).
   - **`0`** `.exe`, `.o`, `.obj`, `.dll`, `.pyc`, `.pyo`, `.pyd`, or `__pycache__` files anywhere under `experiments/044-hybrid-bound/`.
   - **`0`** filesystem reads, listings, or touches of `D:\tools\runs\big9e8` across all code in `experiments/044-hybrid-bound/`.
8. **Process Priority & CPU Affinity Compliance Across All 5 Subfolders:** Live `Get-Process` logs confirm `PriorityClass = BelowNormal` and `ProcessorAffinity ⊆ {1, 2}` (`<= 2` threads total across the swarm) across every subfolder:
   - `m1_gap/cpu_cap_confirm.txt`: `23` entries (`BelowNormal`, Affinity `{2}`)
   - `m2_exact/cpu_cap_verification.log`: `35` entries (`BelowNormal`, Affinity `{1}`)
   - `m3_estimator/cpu_cap_verification.log`: `10` entries (`BelowNormal`, Affinity `{2}`)
   - `verify_m2/process_cap_audit.log`: `38` entries (`BelowNormal`, Affinity `{1, 2}`)
   - `verify_m1_m3_m4/process_cap_audit.log`: `29` entries (`BelowNormal`, Affinity `{2}`)

---

## 5. Complete Artifact Inventory (`experiments/044-hybrid-bound/verify_m1_m3_m4/`)

- [`run_capped.ps1`](run_capped.ps1) & [`process_cap_audit.log`](process_cap_audit.log) — Zero-popup `BelowNormal` / `Affinity=2` runner and 29 live `Get-Process` confirmations.
- [`prep_proofkernel_source_notes.md`](prep_proofkernel_source_notes.md) — Pre-audit line-by-line C++ determination of `ProofKernel`, `ExtProofKernel`, `ProofGame`, and `ProofGameFilter`.
- [`verify_m1_texel_perturbations.py`](verify_m1_texel_perturbations.py) $\to$ [`verify_m1_texel_perturbations_output.txt`](verify_m1_texel_perturbations_output.txt), [`verify_m1_texel_perturbations.json`](verify_m1_texel_perturbations.json) — 6-family synthetic FEN perturbation battery against `texelutil.exe`.
- [`verify_m1_gap_independent.py`](verify_m1_gap_independent.py) $\to$ [`verify_m1_gap_independent_output.txt`](verify_m1_gap_independent_output.txt), [`verify_m1_gap_independent.json`](verify_m1_gap_independent.json) — Clean-room 1M, 2M, and `pilot1e7` (`10M` draws / `831,706` survivors) recomputation (`< 1e-11` rel diff).
- [`verify_m3_independent.py`](verify_m3_independent.py) $\to$ [`verify_m3_independent_output.txt`](verify_m3_independent_output.txt), [`verify_m3_independent.json`](verify_m3_independent.json) — Clean-room `4×4` DP-walk bijection (`315,528` boards, `0` fails), MC verification of Thm 1.2(3b) & chunked 3P Nested Product, and raw `pilot1e7`/`013`/`029` moment recomputation.
- [`verify_m3_spec_r_independent.py`](verify_m3_spec_r_independent.py) $\to$ [`verify_m3_spec_r_independent_output.txt`](verify_m3_spec_r_independent_output.txt), [`verify_m3_spec_r_independent.json`](verify_m3_spec_r_independent.json) — Real `8×8` tight-capture `c=1, minopp=7` `SPEC_R` Slice A2 (`39,212` `R_0A` $\to$ `31,008` `R_2`, `0` fails) + `pilot10` & `029` `Mode A` audit.
- [`verify_m3_locked_m2.py`](verify_m3_locked_m2.py) $\to$ [`verify_m3_locked_m2_output.txt`](verify_m3_locked_m2_output.txt), [`verify_m3_locked_m2.json`](verify_m3_locked_m2.json) — Locked 46-digit M2 exact-integer, `hybrid_prereg.json` v1.2, Theorem 2.3 `0.711460` ratio, and projection table audit (`< 1e-12` rel diff).
- [`verify_m4_summary_and_hygiene.py`](verify_m4_summary_and_hygiene.py) $\to$ [`verify_m4_summary_and_hygiene_output.txt`](verify_m4_summary_and_hygiene_output.txt), [`verify_m4_summary_and_hygiene.json`](verify_m4_summary_and_hygiene.json) — Milestone 4 `SUMMARY.md`/`README.md` 46-digit cross-check & repository hygiene audit.
- [`REPORT_M1_M3_M4.md`](REPORT_M1_M3_M4.md) — This final verification report.
