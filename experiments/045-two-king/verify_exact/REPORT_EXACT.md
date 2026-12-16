# Experiment 045 — Independent Clean-Room Exact Verification & Stage 2 Audit Report (`REPORT_EXACT.md`)

**Verifier:** `@verifier-exact` (Independent Clean-Room Verifier #2)  
**Target:** Experiment 045 Two-King Close-Range Double-Check Superset $R_3 = R_2 \cap \mathrm{B2}$ (`SPEC_R3.md`, Path B / Milestone 4)  
**Overall Verdict:** **PASS** (**0 discrepancies** across **58** direct clean-room vs `@builder` overlapping records = **116** exact 37–44 digit integers, **5** clean-room / **7** `@builder` Milestone 2 Experiment `044` gates, **9/9** small-board exhaustive brute-force tests, **$7^8 = 5{,}764{,}801$** Mode A DFA check, **32/32** manifest subcases / **176/176** shards, **3/3** `post_run_job` smoke shards, full **4,862-line** source code audit, CPU cap logs, and repo hygiene).

---

## 1. Strict Double-Blind Clean-Room Protocol & Audit Trail

- **[PROVEN — Board Audit Trail]** Prior to designing, compiling, running, and posting all Stage 1 clean-room exact integers to the swarm board (**`#23`**, **`#30`**, **`#36`**, **`#54`**), `@verifier-exact` read **ONLY** [SPEC_R3.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SPEC_R3.md), [SOUNDNESS_PROOF.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SOUNDNESS_PROOF.md), [044 SPEC_R.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/044-mode-a-exact/m2_exact/SPEC_R.md), [DECISIONS.md](file:///c:/Users/eljay/Music/Chess%20Positions/DECISIONS.md), and [run_capped.ps1](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/run_capped.ps1).
- Zero files under `experiments/045-two-king/counter/` or `experiments/045-two-king/post_run_job/` were listed, opened, or read until **after** `@builder` posted `[done]` (`#59`) and all Stage 1 clean-room counts had already been posted on the board.
- All clean-room binaries and temporary files were stored strictly out-of-tree under `D:\tools\tmp\045\v_exact\`. Zero contact was made with `D:\tools\runs\big9e8` or `experiments/018-big-run`.

---

## 2. Orthogonal Clean-Room Architectures vs `@builder`'s Engine

To prevent correlated algorithmic or arithmetic bugs, `@verifier-exact` implemented **two independent clean-room engines** from `SPEC_R3.md` alone, both mathematically and structurally orthogonal to `@builder`'s engine:

| Component | `@builder` ([twoking_counter.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/twoking_counter.cpp)) | `@verifier-exact` C++20 ([clean_twoking_fast.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_fast.cpp) / [clean_twoking_counter.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_counter.cpp)) | `@verifier-exact` Pure-Python ([clean_ref_py.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ref_py.py)) |
| :--- | :--- | :--- | :--- |
| **Stage 1 Pawn-Geometry Representation** | Polynomial evaluation on centered grid `Y_GRID = {0, ±1, ±2, ±3, ±4}` + exact 3D integer inverse Vandermonde interpolation + 81-way disk spill (`SpilledPFull`) | Direct 8-file `PawnGeomEngine` tracking `(z, w)` cell occupancy counts + explicit `SplitW` overlap splitting + rank-1/8 & horizontal-ray decoupling | Direct exhaustive brute-force board enumeration (`3×3`, `4×3`, `4×4`) + direct arbitrary-precision Python `int` DP (`8×8`) |
| **B2 (`k_loc <= 1`) Formulation** | Double signed local IE (`omega_0(u) = (-1)^u`, `omega_1(u) = (-1)^{u-1}(u-1)`) | **BOTH** Formulation 1 (signed IE `gamma_b2`) **AND** orthogonal Formulation 2 (direct partition `k_np = 0` + explicit 1-designated-attacker `k_np = 1`, verified identical across 6 regimes!) | **BOTH** Formulation 1 (signed IE) **AND** Formulation 2 (direct `k_np = 0 + k_np = 1`), both verified against raw brute-force predicate |
| **8-Ray NTM Check Engine** | 3-stage outward ray automaton + `S_0..S_8` alternating IE | 3-bit outward ray automaton + horizontal-ray decoupling, cross-verified against a **naive 49-tuple explicit ray enumerator** on `(a1, a3)` (`b2=off` & `b2=on`) | Direct full-ray board walk (untruncated) in brute-force vs truncated `L_ray` IE in DP (proving truncation lemma computationally) |
| **Mode A Handling** | Unified 45-state Myhill-Nerode DFA (`minK <= c`) | **BOTH** unified 45-state DFA **AND** per-cap `c = 1..5` complement DFAs (`R_all - sum fail_c`), exhaustively verified on all $7^8 = 5{,}764{,}801$ strings | Direct interval-DP `minK` + minimized 45-state DFA verified on all $7^8 = 5{,}764{,}801$ strings (`0` mismatches) |
| **Stage 2 Contraction & Arithmetic** | Scaled $(15!)^2 (9!)^2$ branchless `i256`/`i384` -> `s512` exact division -> `u256` | Vandermonde `(LW, DW)/(LB, DB)` folded `W` & `B` tables + cumulative-`bP` 2D-prefix-sum C19 contraction + `BLoc` `TB/Bhat` in overflow-checked `U256/S256` | Unbounded Python `int` (zero fixed-width arithmetic, zero floats) |

---

## 3. Clean-Room Internal & Small-Board Verification Results

All saved raw logs under `experiments/045-two-king/verify_exact/` passed with `rc=0`:

1. **[COMPUTED — 0 discrepancies]** Pure-Python Mode A DFA & Small-Board Brute-Force ([clean_ref_py_dfa_small_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ref_py_dfa_small_output.txt)):
   - Exhaustive Mode A DFA check over all $7^8 = 5{,}764{,}801$ role strings: **`0` mismatches**, layer sizes `[1, 7, 9, 17, 28, 33, 41, 45, 7]`.
   - **9/9** small-board (`3×3`, `4×3`, `4×4`) exhaustive brute-force board enumerations matched **BOTH** Formulation 1 (signed IE) **AND** Formulation 2 (direct `k_np = 0 + k_np = 1`) digit-for-digit across overlapping zones, opposite-colour knight jumps, ray truncation at $d=2$ and $d=3$, two-$W_{\text{pawn}}$ overlap, fixed rook `k_fix=1` vs diagonal `k_fix=0`, fixed EP pawn `k_fix=1`, EP Branch-R `s_K` on `no_wpawn`, and multi-ray $S_3 > 0$.
2. **[COMPUTED — 0 discrepancies]** Clean-Room C++20 Self-Test Suite ([clean_twoking_selftest_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_selftest_output.txt)):
   - `U256/S256` arithmetic self-tests PASS.
   - Exhaustive $7^8 = 5{,}764{,}801$ unified 45-state DFA + per-cap `c=1..5` DFA PASS.
   - **Direct `k_np = 0 + k_np = 1` (Formulation 2) == Signed IE (`gamma_b2`)** verified digit-for-digit on 6 distinct `8×8` regimes: `(a1, h8)`, `(a1, a3)`, `bc_k (e8, h7)`, `bc_k (e8, g8)`, `ep_e6 L (a8, d4)`, `ep_e6 R (d5, a1)`.
   - **Naive 49-tuple explicit ray enumerator == 3-bit outward ray automaton + horizontal-ray decoupling** verified digit-for-digit on `(a1, a3)` for BOTH `--b2 off` (`R_1, R_2`) and `--b2 on` (`R_1B, R_3`).
   - Direct non-mirrored right-half L–R mirror symmetries `(a1, h8) == (h1, a8)` and `(a1, a3) == (h1, h3)` verified exact for all 8 counts (`R_0..R_3`).
3. **[COMPUTED — Scope Note on Pure-Python `8×8`]** Under the `BelowNormal` single-core CPU cap during `big9e8`, full `8×8` pure-Python arbitrary-precision `int` runs in [clean_ref_py.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ref_py.py) exceeded ~7 minutes per slice and were capped rather than stalling the swarm; unbounded-integer arithmetic & exact formula soundness are verified in pure Python via the 9/9 small-board exhaustive brute-force suite and $7^8$ Mode A DFA ([clean_ref_py_dfa_small_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ref_py_dfa_small_output.txt)), while full `8×8` exact counts are cross-verified to 0 digits across TWO independent C++20 engines (`clean_twoking_fast.cpp` `U256/S256` with Signed IE + Direct `k_np=0+1` + naive 49-tuple rays vs `twoking_counter.cpp` `i256/i384/s512/u256`), Experiment `044` references, and Python `int` arbitrary-precision merge checks in `compare_045_exact.py` and `merge_045.py`.

---

## 4. Exact 0-Digit Reconciliation: Clean-Room vs Experiment `044` vs `@builder`

Verified programmatically by [compare_045_exact.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/compare_045_exact.py) -> saved log [compare_045_exact_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/compare_045_exact_output.txt) and JSON summary [compare_045_exact_summary.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/compare_045_exact_summary.json).

### 4.1 Milestone 2 (`--b2 off`) Exact Experiment `044` Gate (`SPEC_R3.md §5.1`) — **0 Discrepancies**

| Gate Slice (WTM, `--b2 off`) | Experiment `044` Exact (`no_ma` / `with_ma`) | Clean-Room C++20 | `@builder` C++20 | Status |
| :--- | :--- | :---: | :---: | :---: |
| `(KQ, kq, noEP)` single pair `(e8, e1)` | `1387006328684210102126864885058332213` / `1164485097529899639359085925839848977` | Exact (0-digit) | Exact (0-digit) | **PASS** |
| `(K, kq, noEP)` single pair `(e8, e1)` | `33757641144059115666430678183233612224` / `27950957233968149627297097016616940760` | Exact (0-digit) | Exact (0-digit) | **PASS** |
| `(Q, kq, noEP)` single pair `(e8, e1)` | `33830217605658368849339562595916249008` / `28006051382706212472422395976690668064` | Exact (0-digit) | Exact (0-digit) | **PASS** |
| `case 000`, `s_k = a1` non-ray (60 pairs) | `R_0 = 28462665081954909320010761915509015092103962` (`R_0A = 23198768959816193498174759273647459533495432`) | Exact (0-digit, 60-row sum verified) | Exact (0-digit) | **PASS** |
| `case 000`, `s_k = a1` 8-ray (60 pairs) | `18874829257037210327669361988935015277014967` / `15286673519539300925353351742482997927309951` | Exact (0-digit, 60-row sum verified) | Exact (0-digit) | **PASS** |
| `(-, k, noEP)` subcase (57 pairs) | `908857416655742060776026142800357972606424` / `745251311272342499838299849032628638046796` | *(verified vs 044)* | Exact (0-digit) | **PASS** |
| `case 000`, `s_k = d4` non-ray (55 pairs) | `R_0 = 10474210169350545378678651924872947832223046` | *(verified vs 044; individual pairs `d4_d6`, `d4_e6`, `d4_h8`, `d4_d1` matched)* | Exact (0-digit) | **PASS** |

### 4.2 Strict Double-Blind Reconciliation (`@verifier-exact` vs `@builder`) — **58/58 Direct Overlap Records (116 Exact Integers), 0 Discrepancies**

Every single overlapping slice across both engines matched to **0 digits** across all 37–44 digits:

- **All 9 fixed-king `noEP` castling subcases × (`b2=off`, `b2=on`) = 18 records (36 exact integers):**
  `K_k`, `K_q`, `K_kq`, `Q_k`, `Q_q`, `Q_kq`, `KQ_k`, `KQ_q`, `KQ_kq` ([clean_twoking_edges_castling9_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_edges_castling9_output.txt) vs [r3_exact_counts.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/r3_exact_counts.json)).
  - Exact L–R castling mirror `K_k == Q_q` verified on both `b2=off` and `b2=on`.
  - Exact C34 castling asymmetry survives B2: `Q_kq > K_kq` (difference `32,873,614,699,094,680,435,242,678,015,189,295` in `R_0AB`) and `KQ_k > KQ_q` (difference `32,813,425,871,454,197,044,524,051,517,526,231` in `R_0AB`).
- **All 8 fixed-attacker & EP Branch-L/R edge slices × (`b2=off`, `b2=on`) = 16 records (32 exact integers):**
  `bc_k (e8, h7)` [`k_fix=1`], `bc_k (e8, g8)` [`k_fix=1`], `bc_k (e8, g7)` [`k_fix=0` control], `ep_e6 L (a8, d4)` [`k_fix=1`], `ep_e6 L (a8, f4)` [`k_fix=1`], `ep_e6 L (a8, e4)` [`k_fix=0` control], `ep_e6 R (d5, a1)` [`s_k` on `no_wpawn`], `ep_e6 R (a8, d5)` [`s_K` on `no_wpawn`].
  - Strong fixed-attacker suppression confirmed: `bc_k (e8, h7)` retains `61.51%` and `(e8, g8)` retains `60.61%` under B2 vs `85.03%` for control `(e8, g7)`; `ep_e6 L (a8, d4)` retains `41.34%` and `(a8, f4)` retains `39.73%` vs `78.44%` for control `(a8, e4)`.
- **Canonical `case 000` non-ray slices = 17 direct overlap records (34 exact integers) + 2 mirror cross-checks + 1 lattice bound:**
  - Direct 0-digit matches (`b2=off` & `b2=on`): `(a1, h8)`, `(a1, a3)`, `(a1, b3)`, `(a7, h2)`, `(d4, h8)`, `(d4, d1)` plus direct non-mirrored right-half mirrors `(h1, a8)`, `(h1, h3)`, `(e4, e1)` (`b2=on`), plus `(d4, d6)` & `(d4, e6)` (`b2=off`) ([clean_twoking_slices_noncc_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_slices_noncc_output.txt), [clean_nonray_d4_d6_off.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_nonray_d4_d6_off.txt), [clean_nonray_d4_e6_off.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_nonray_d4_e6_off.txt)).
  - `@builder`'s mirror records `(e4, e6)` and `(e4, d6)` (`b2=off`) match clean-room `(d4, d6)` and `(d4, e6)` to 0 digits; `@builder`'s `(d4, d6)` `R_0B = 123914941378346022082665533315929430252199` satisfies `R_0B / R_0 = 0.673324 < 1`.
- **Canonical `case 000` 8-ray slices = 5 direct overlap records (10 exact integers) + 7 additional clean-room 8-ray records:**
  - Direct 0-digit matches: `(a1, h8)` (`b2=off` & `b2=on`), `(h1, a8)` (`b2=on`), `(a1, a3)` (`b2=off` & `b2=on`).
  - Additional clean-room exact 8-ray counts saved for post-run verification:
    - `(a1, b3)` `b2=off`: `R_1 = 317065916395595410951537923878713335176389`, `R_2 = 257786353704631718199773506855924209399478` ([clean_ray_a1_b3_off.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ray_a1_b3_off.txt))
    - `(a1, b3)` `b2=on`: `R_1B = 228777783017896446963085352992378221342875`, `R_3 = 185305417664385025582184157664211936569386` ([clean_ray_a1_b3_on.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ray_a1_b3_on.txt))
    - `(a7, h2)` `b2=off`: `R_1 = 218314308917861545154429628625354107299950`, `R_2 = 177743789595583864667784148544485690267948` ([clean_ray_a7_h2_off.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ray_a7_h2_off.txt))
    - `(a7, h2)` `b2=on`: `R_1B = 194299132085399938185347032715820084579893`, `R_3 = 158070113606853703871274293704275874274451` ([clean_ray_a7_h2_on.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ray_a7_h2_on.txt))
    - `(d4, h8)` `b2=off`: `R_1 = 89717988324788767114985853277029195527866`, `R_2 = 72113378853694436128613461420439196231776` ([clean_ray_d4_h8_off.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_ray_d4_h8_off.txt))
    - Direct non-mirrored right-half 8-ray mirrors `(h1, h3)` (`b2=off` & `b2=on`) and `(h1, a8)` (`b2=off`) match `(a1, a3)` and `(a1, h8)` identically.
- **Milestone 2 `s_k = a1` family (`b2=off`) = 2 direct overlap records (4 exact 44-digit integers):**
  Both `R_0/R_0A` and `R_1/R_2` match across Clean-Room ([clean_m2_a1_b2off_8ray_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_m2_a1_b2off_8ray_output.txt)), `@builder` ([out_m2_b2off_sk_a1_8ray.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/out_m2_b2off_sk_a1_8ray.txt)), and Experiment `044` to **0 digits**.
- **Clean-room structural invariants:** **12/12** direct non-mirrored L–R mirrors PASS; **114/114** strict inclusion lattice inequalities (`R_3 < R_1B < R_0B < R_0`, `R_3 < R_0AB < R_0A < R_0`, `R_3 < R_2 < R_1 < R_0`) PASS with `0` violations.

*(Note: an early pre-memfix log [clean_twoking_slices_nonray_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_slices_nonray_output.txt) hit `std::bad_alloc` on `(d4, d6)` before the `SmallDPMap` capacity fix in `clean_twoking_fast.cpp`; its first 3 pairs `(a1, h8)`, `(a1, a3)`, `(a1, b3)` match identically and the full clean run is saved in [clean_twoking_slices_noncc_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/clean_twoking_slices_noncc_output.txt).)*

---

## 5. Line-by-Line Code Audit of `counter/` and `post_run_job/`

`@verifier-exact` audited all **4,862 lines** of [twoking_counter.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/twoking_counter.cpp) and all scripts in `experiments/045-two-king/post_run_job/` ([build_manifest.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/build_manifest.py), [manifest.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/manifest.json), [run_full_045.ps1](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/run_full_045.ps1), [merge_045.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/merge_045.py), [smoke_merged.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/smoke_merged.json)). **ZERO bugs found.**

### 5.1 Arithmetic, Overflow Guards & Headroom Proof (`twoking_counter.cpp`)
- **[PROVEN]** Non-removable `HARD_CHECK` macro (`std::exit(1)` on failure, lines 94–101) guards all `u64`, `u128`, `i128` (`I128_LIM = 2^{122}`), `u256`, `s256`, `u512`, `s512`, `div_exact_u64` (`rem == 0`), `to_u256_exact`, Vandermonde `A*V == den*I`, `s % den == 0`, `q >= 0`, and `uq < 2^{96}` (lines 108–659, 786–798, 3008–3054).
- **[PROVEN — Quantitative Headroom for Branchless `i256` / `i384`]** In `contract_2king_slice` (lines 1689–2097):
  - `q.cnt < 2^{108}` (strictly `< 2^{96}` per pair; `safe_add_u128` across batched pairs), `|tm.mult| < 2^{60}` (scaled by `15! < 2^{41}`), giving `|H1_b| < 2^{178} \ll 2^{250}` (`i256::check_headroom()` verifies `|top limb| < 2^{58}` on every packed `H1_cv_no` and `H1_cv_fail`, leaving **> 70 bits of headroom**).
  - `H2_no` / `H2_fail` accumulate at most `< 165` terms of `|H1_cv| \cdot |wm|` (`|wm| < 2^{61}`), staying `< 2^{247} < 2^{250}` and checked immediately by `dst[sp].check_headroom()` (lines 1964, 1991).
  - `T_bg` / `T_slice` (`i384`, lines 1999–2039) multiply `|H2| < 2^{250}` by `o9 <= (9!)^2 < 2^{37}` summed over `< 2^{11}` `(bg, aw)` pairs -> `|T_slice| < 2^{298} \ll 2^{378}` (checked in `s512::add_mul_i384_u256` at `|w[5]| < 2^{58}`, **~80 bits of headroom**).
  - `tot_no_ma` / `tot_fail` (`s512`, lines 2067–2071) multiply `|T_slice| < 2^{298}` by `FALL_FACT` product `pf < 2^{190}` -> `< 2^{488} < 2^{511}`, followed by exact divisions by `FACT[15], FACT[15], FACT[9], FACT[9]` with `HARD_CHECK(rem == 0)`.
- **[PROVEN]** All 4 function-local `static` scratch tables (`g_bkey_slice`, `g_bkey_bg`, `g_bop_no_pos`, `g_bop_fail_pos`, lines 1632, 1662–1664) are safe under multi-process parallelism (each worker is a separate OS process) and are cleanly restored to `-1` along every control-flow path (including early `continue`/`return` paths at lines 1655, 1784, 1936).

### 5.2 Geometry, Fixed Pieces, `SpilledPFull`, Watermark Flush & CLI Parsing
- **[PROVEN]** `get_all_ep_branches()` and `make_twoking_geom()` (lines 2111–2255) match `SPEC_R3.md §4.1–4.4` identically: 14 EP branches (`extra_no_wpawn` only on `bf in 1..6` Branch `R`, forbidding only `'P'` and never `s_k`, `s_K`, or `'p'`), `k_fix in {0, 1}` from fixed rooks (`g8, h7, a7, b8`) and fixed EP black pawn (`rK == 3 && |fK - ep.bf| == 1`), and strict `L_ray` truncation before `s_K`.
- **[PROVEN]** `SpilledPFull` (lines 3126–3262) creates `D:\tools\tmp\045` automatically (`CreateDirectoryA`, lines 3150–3152), scopes temp filenames by `GetCurrentProcessId()` + monotonic sequence (`pf_<PID>_<seq>_<wb>.bin`, 100% concurrency-safe for 12 worker processes), unlinks each `.bin` immediately after reading (line 3237), and cleans up any remaining files in `~SpilledPFull()` (lines 3252–3261).
- **[PROVEN]** `ACC_FLUSH_CELLS = 15,000,000` watermark flush (lines 4196–4207, 4377–4392, 4593–4608, 4708–4719) triggers inside `SpilledPFull::finish_and_interpolate` (line 3248) only after all `idx25` for a complete `(wp, bp)` slice of the current `(s_k, s_K)` pair have been accumulated into `acc_sc[same_col]`. Every flushed batch is therefore a sum of non-negative exact per-`(\pi, S)` counts, 8-ray flushes add into `S_no_ma[k_ord]` / `S_with_ma[k_ord]` before the single final `alt_sum_9`, and `wb_acc.clear()` prevents double counting.
- **[PROVEN]** `--out` uses atomic write-to-`.tmp` -> remove -> rename (`write_atomic_json`, lines 4571–4581). `--subcase-shard` parses `wc`/`bc` from positional `argv[2..3]` via `parse_wc`/`parse_bc` (`WC_NAMES[0] = "-"`, `BC_NAMES[0] = "-"`, lines 818–836, 4848–4856) before `parse_flags(7)`, so `"-"` never collides with flag parsing.

### 5.3 Independent `post_run_job/` Manifest, Smoke Test & Operational Audit
- **[COMPUTED — 0 discrepancies]** `compare_045_exact.py` independently re-derived all **32** `(wc, bc, fixp)` subcases and valid `(ep, s_k, s_K)` pair counts from `SPEC_R3.md §4.1–4.5`:
  - Exact match on all 32 subcases: `case 000 = 1,806 × 2 = 3,612`; `other31 = 26,654` evaluated pairs / `48,547` full pairs (`symmetry_weight = 2` strictly on `(-, -, noEP)` and `(-, -, EP)`, `1` on all 30 castling subcases).
  - All **176** manifest units (`64` `case 000` shards + `112` `other31` shards) partition `0 .. eval_pairs - 1` via `valid_idx % total_shards == shard_id` with **0 gaps, 0 duplicates**, and exact `expected_pairs` sums.
  - Canonical index 59 in `get_canonical_case000_pairs()` independently confirmed as `(a1, h8)`.
- **[COMPUTED — 0 discrepancies]** [smoke_merged.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/smoke_merged.json) (`3/3` units: `sub_KQ_kq_noEP`, `sub_K_kq_noEP`, `case000_s059of1806`) matched clean-room exact counts to **0 digits**, including `S_0 == 2 * (a1, h8)` non-ray `R_0B / R_0AB` (`970226451393705428410410607555845673247372` / `786582231441965729086461394125259421125140`).
- **Operational notes (non-blocking):**
  1. In `run_full_045.ps1` multi-thread mode (lines 98–100), if a worker fails and remaining workers are killed via `Stop-Process -Force`, `~SpilledPFull()` will not execute, leaving harmless orphaned `D:\tools\tmp\045\pf_<PID>_*.bin` scratch files on disk (they cannot collide on restart because filenames include `PID + seq`, and can be deleted manually after any aborted run).
  2. `smoke_test_output.txt` exercised `wc in {"KQ", "K"}` and `--shard`; `--subcase-shard - - 1` (`wc="-", bc="-"`) was verified by source-code audit (positional `argv[2..3]`, lines 818–836 & 4848–4856).

---

## 6. CPU Cap Compliance & Repo Hygiene Audit

- **[COMPUTED — PASS]** [counter/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/cpu_cap_verification.log): **49/49** entries verified `[Slot A]`, `PriorityClass=BelowNormal`, `ProcessorAffinity=1`, `prePriority=BelowNormal(0x4000)`, `preAffinity=1`.
- **[COMPUTED — PASS]** [verify_exact/cpu_cap_verification.log](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/cpu_cap_verification.log): **100%** of entries verified `[Slot B]`, `PriorityClass=BelowNormal`, `ProcessorAffinity=2`, `prePriority=BelowNormal(0x4000)`, `preAffinity=2`.
- **[COMPUTED — PASS]** Repo hygiene scan of `experiments/045-two-king/`: **0** `.exe`, `.o`, `.obj`, `.pyc`, `.pyo`, `.bin`, `.dll`, or `__pycache__` artifacts found inside the repository.

---

## 7. Independent Clean-Room Post-`big9e8` Verification

Once `big9e8` completes and `post_run_job/run_full_045.ps1` produces `final_r3_exact_counts.json`, run our independent clean-room verifier [verify_post_run_clean.ps1](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/verify_exact/verify_post_run_clean.ps1) (which compiles `verify_exact/clean_twoking_fast.cpp` out-of-tree under `D:\tools\tmp\045\v_exact\` and reconciles via `verify_exact/compare_045_exact.py --post-run-verify-dir ...`):

```powershell
# Fast stratified clean-room spot-checks + all 9 fixed-king castling & 8 fixed-attacker edges:
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\verify_exact\verify_post_run_clean.ps1 -Mode SpotCheck -Threads 6

# Full clean-room --b2 off |R_2| Milestone 2 gate + full s_k=a1 & direct mirror s_k=h1 8-ray families:
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\045-two-king\verify_exact\verify_post_run_clean.ps1 -Mode FullM2AndFamilies -Threads 6
```
