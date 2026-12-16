# Spot-Check N: Side-Session Experimental & Computational Verification Report

**Verifier:** `@verifier-exp`  
**Scope:** Independent clean-room verification of all 3 experimental/computational deliverables in the side session:
1. `@researcher`: Upstream GitHub API record (`experiments/028-side-research/upstream_github_20261206.txt` & board #9)
2. `@prefilters`: New provably sound pre-Stage-1 filters (`experiments/029-sound-prefilters/`)
3. `@sampling`: Mathematical & empirical sampling design (`experiments/030-sampling-design/`)

**Constraints observed:** Owned ONLY `experiments/007-spotchecks/N-side-session-exp/`; zero edits to any author's files or forbidden paths; strictly `<= 1` thread at `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`) for all local compute.

---

## Overall Verdict Summary

| Item | Deliverable | Author | Initial Verdict | Final Verdict | Verification Scripts & Raw Logs |
|---|---|---|---|---|---|
| 1 | `peterosterlund2/texel#10` GitHub API record (`028`) | `@researcher` | **PASS** (#16) | **PASS** | `verify_github_issue10.py` → `verify_github_issue10_output.txt` |
| 2 | Sound pre-Stage-1 filters `N1–N4` (`029`) | `@prefilters` | **PASS** | **PASS** | `verify_prefilters.py` → `verify_prefilters_output.txt`, `adversarial_legal_suite.fen`, `prefilters_fresh.exe` |
| 3 | Sampling design math & empirical analysis (`030`) | `@sampling` | **PASS WITH NOTES** (#23, 4 fixes) | **PASS** (#31) | `verify_sampling.py` → `verify_sampling_output.txt` |

---

## Item 1: Upstream GitHub API Verification (`experiments/028-side-research/upstream_github_20261206.txt`) — **PASS**

- **Method:** Independent read-only HTTPS GET queries (`verify_github_issue10.py`) against live GitHub API endpoints (`peterosterlund2/texel/issues/10`, `/comments`, `/commits`, and `tromp/ChessPositionRanking/commits` & `/issues`), cross-checked against both board #9 and the author's saved raw log (`upstream_github_20261206.txt`).
- **Result (`COMPUTED`, `21/21` assertions passed, `0` failures):**
  - `https://github.com/peterosterlund2/texel/issues/10`: state `open`, author `camerononggg`, title `"proofgame -f stage 1 can reject legal positions (missing e.p. predecessor; assumed unforced capture)"`, `created_at = 2026-12-04T13:27:35Z`, `updated_at = 2026-12-05T13:10:27Z`.
  - Comment `#7438524486` by `peterosterlund2` (`OWNER`) at `2026-12-05T13:10:27Z`, verbatim match:
    > Thanks, this is much appreciated.
    >
    > I can confirm that these are bugs and that the 2M sample is unaffected. I will also check my `rndfen` sample before pushing the fixes.
  - Latest `texel` commit confirmed `b1883f8ddf` (`2026-09-19T22:26:54Z`); latest `ChessPositionRanking` commit `e7882b74f4` (`2026-09-29T16:22:42Z`) & open issues `#927–#929` confirmed.

---

## Item 2: New Provably Sound Pre-Stage-1 Filters (`experiments/029-sound-prefilters/`) — **PASS**

- **Method (`verify_prefilters.py` → `verify_prefilters_output.txt`, `179.85 s`, 1T, `BelowNormal`):**
  1. **Line-by-line mathematical & code soundness audit (`proofs.md` & `prefilters.cpp`):** Audited all 4 rules (`N1_SEALED_CAP`, `N2_PAWN_PROM`, `N3_CHAIN_DP`, `N4_RETRO_ENH`) and compared against `experiments/016-native-generator/cprgen.cpp` (confirmed all 4 rules are genuinely new) and `external/ChessPositionRanking/src/RandomFENs.hs` (confirmed `sortedRnd100kLegalFENs` is genuinely random legal play from `newGame`). Verified every subtle edge case: dead trapped original bishops as `Piece x Piece` captures, all 12 non-home back-rank sealed bishops, sealed promotion-rank bishop caps (`<= 1` surviving bishop per sealed square while counting multiple total promotions), underpromotions (`R/B/N`), capture-promotions over unmoved enemy rank-7/2 pawns (`allowThru=true`), EP column-order invariance, strict D1 EP-absence pin checks (`hasStrictlyLegalEP_sq`), C9 `epUnknown=true` 2-ply retro, un-castling (`b1/b8` empty only, not unattacked), monotone `P'.castle := P.castle`, `OptList`/`DedupPool` dominance, and colour symmetry. **Zero soundness defects found.**
  2. **Fresh compilation & SHA-256 verification:** Confirmed `prefilters.cpp` SHA-256 (`8218d53d...`) and compiled our own fresh static binary (`prefilters_fresh.exe`).
  3. **Adversarial legal proof-game stress battery (`COMPUTED`):** Replayed `2,020` legal positions from $S_0$ in `python-chess 1.11.2` (`20` custom edge-case witnesses including $S_0$, 1-ply, 2-ply, `C9`, `C10`, Texel `265c55f`, dead trapped `c1` bishop + sealed Black `c1=B` promotion, double White promotion on sealed `a8`, capture-promotion onto `b8` over unmoved `b7`, horizontal rank-5 pinned EP with D1 `ep == '-'`, EP capture last move / EP check / 2-ply ago, `O-O-O` with `b1` attacked, `O-O+`, `len=3 k=2` chain with intermediate middle-file promotion, `len=4 bu=0` Black chain, multi-underpromotions `R/B/N`, plus `2,000` capture/promotion/EP/castling-biased random legal positions): **`0 / 2,020` false rejections**.
  4. **Clean-room Python re-implementation of `N1` & `N2` (`COMPUTED`):** Implemented Rules `N1` and `N2` independently from `proofs.md` in Python and cross-checked on all `1,500` `bench_sample_1500.fen` positions (`0` mismatches on `N1`, `0` mismatches on `N2`) and all `2,020` adversarial legal positions (`0` false rejections).
  5. **Full legal corpora + pure OUT-OF-SAMPLE pilot chunks `10..19` (`COMPUTED`):**
     - `0 / 216,173` false rejections across all legal corpora (`56,011` `Texel.out.94903` + `56,743` `Texel.out.95544` + `2,827` Pilot S2 + `23` Resolved 23 + `569` Pilot 10k + `100,000` `sortedRnd100kLegalFENs`; `maxOptList=47/256`, `maxDedupPool=48/256`).
     - Combined `pilot1e7` chunks `0..19` (`165,824` survivors): `49,768 / 53,462 = 93.09%` of Stage-1 illegals (`30.01%` of survivors), **`0 / 112,362` unknown hits**, runtime `257.50 µs/pos`.
     - Pure **OUT-OF-SAMPLE** chunks `10..19` (`82,771` unseen survivors): `24,852 / 26,730 = 92.97%` of Stage-1 illegals (`30.03%` of survivors), **`0 / 56,041` unknown hits** (replicating the author's `93.21%` / `30.00%` on chunks `0..9`).
  6. **Arithmetic audit & independent OUT-OF-SAMPLE Texel Stage-1 timing (`COMPUTED` / `ESTIMATED`):**
     - Recomputed `bench_stage1_1500.tsv` (`n=1,500`): exact match to `bench_stage1_summary_1500.txt` and `README.md` (`29.47%` count, `24.85%` raw `[20.61%, 29.77%]`, `23.79%` net `[19.63%, 28.65%]`).
     - Independent **OUT-OF-SAMPLE** `texelutil -j 1 proofgame -f` (`TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`) timing on `n = 500` unseen survivors from chunks `10..19` (`seed = 314159`): `500/500` verdict match with `pilot1e7/s1/`, `24.80%` count share, **`22.53%` raw time share** (bootstrap 95% CI `[11.14%, 38.31%]`), **`21.80%` net time share** (`[10.41%, 37.59%]`, `1.279×` speedup, filter `233.8 µs/pos` = `0.73%`), and confirmed the same heavy missed `No proof kernel` tail (`8/500 = 1.60%` consuming `16.55%` of Stage-1 time, mean `330.3 ms`).

---

## Item 3: Mathematical & Empirical Sampling Design (`experiments/030-sampling-design/`) — **PASS** (after 4 fixes from #23)

- **Method (`verify_sampling.py` → `verify_sampling_output.txt`, ~30 s, 1T, `BelowNormal`):**
  - Audited every proof in `math.md` from first principles and independently recomputed from raw files (`numlegal.md`, `17_illegal.txt`, `sortedRnd1mFENs`, `Texel.out.94903/95544`, `feat1m.tsv.gz`, `pilot1e7`, `s6_dryrun`):
    - Clean-room exact `cpr` tables (`N`, all 18 WTM cases, `caps`, `pawns`, `caps_pawns`): digit-for-digit match.
    - Part 1: Österlund exact, Pilot/Dry-run empirical moments & timings, closed-form minimax $\pi_{\text{mm}} = \frac{c_1}{c_2}\frac{\rho_1+\rho_2+2\rho_1\rho_2}{2+\rho_1+\rho_2}$ (`0.001238` / `0.001016` / `0.000891`), $\pi^*_{\text{settled}}$, and golden-section $\pi^*_{\text{auto}}$: match to 8+ digits.
    - Part 2A / 3A / 3B / 4A: `caps` Opt (`0.9721`), Pilot 10M multiplicity moments (`0.978191`, `0.968436`, `1.012099`), `v1_cpr = 17.0473`, `v1_BC = 9.9240`, Thinning RB var `1.009960` / P1 CPU `0.987996` / S2 `0.989189`, unweighted 3-phase theorem, and 3-phase `caps_pawns` OOS `5M->5M = 0.7246`: all verified.
- **4 discrepancies caught in initial audit (#23) and independently re-verified fixed (#30 → #31):**
  1. **Naive BC rejection bias sign:** `part3_4_advanced_designs.py` & `README.md` initially printed the inverted ratio `+0.325%` contradicting `math.md`'s `-0.324%`; fixed to `-0.324%` throughout.
  2. **Stage-2 `mu2_h` omission in `part5_crossval_and_summary.py`:** High-pawn candidates have steeply lower `mu2_h = E[1/m^2 | C, bin]` (`le3: 1.0000`, `4-5: 0.9824`, `6-7: 0.8681`, `ge8: 0.6193`); omitting `mu2_h` in `part5` caused `EB-all41 (0.678) < part2b raw (0.697)`. Fixed consistently (`pi_h ∝ sqrt(q_hat_h * mu2_h)`), yielding exact `pawns` OOS `0.772` / `0.676`, `EB-all41 = 0.701`, and `3P + P1 Strat + S2 Pawns = 2.406x` Central / `2.453x` Dry-run.
  3. **`README.md` L193 pooling table arithmetic:** Recomputed directly in `part5_crossval_and_summary.py` on top of 4-day `3P + P1 Strat + S2 Pawns` (`w_Ost = EqCPU saved = +6.76%` Central / `+4.81%` Dry-run, CI gain `+3.56%` / `+2.49%`, pooled `3.85x` / `4.56x`).
  4. **`1/m`-weighted Phase-0 ratio variance formula (`math.md` §4.2(4) & `part3_4_advanced_designs.py`):** Replaced `v_1 - v_0^(w)` with the exact linearized delta-method formula $v_{\text{ratio},1} = \frac{1}{p_s}(\frac{\kappa_{m,c}}{\theta(1-q)} - 2\frac{\mu_{2,c}}{\mu_{1,c}\mu_{1,s}} + \kappa_{m,s}) = 5.7446$ (Central P0+1 `2.562x`, Dry-run `2.522x`).
  - All 3 optional polishes (`h_BC = mBC_cpr/m`, survivor-weighted `E[m_BC_cpr/m | S=1] = 0.99517`, and Stage-2 `pi_{2,h}` rescaling invariance in `math.md`) were also cleanly applied and verified.

---

## Saved Verification Artifacts (`experiments/007-spotchecks/N-side-session-exp/`)
- `REPORT.md` — this report
- `verify_github_issue10.py`, `verify_github_issue10_output.txt`
- `verify_sampling.py`, `verify_sampling_output.txt`
- `verify_prefilters.py`, `verify_prefilters_output.txt`, `adversarial_legal_suite.fen`, `prefilters_fresh.exe`
