# Experiment 022: Settling the 24 Pilot Unknowns & Solving the Stage-2 Bottleneck (Session 5, Task 2)

## Headline result
**All 24 of the `experiments/017-pilot-1e7` unresolved stage-2 positions are now settled (`23 LEGAL`, `1 ILLEGAL`, `0 UNKNOWN`):**
- **23 of 24 are LEGAL** — every single one was a **self-inflicted artifact of passing `TEXEL_PATCH_NFI=1` to Stage 2 (and feeding Stage-1's NFI-generated `extKernel` into Stage 2)**! With `TEXEL_PATCH_NFI` unset for Stage 2 (`TEXEL_PATCH_EP=1` kept), all 23 solve automatically on default seed (median 11.7 s, max 228.2 s, 0 retries) and all 23 proof games replay cleanly from the standard starting position in `python-chess 1.11.2`.
- **1 of 24 (#13) is ILLEGAL** (`PROVEN` in `pos13_illegality_proof.md`, corroborated exhaustively by `prove_pos13_exact.py`): `bh3` is trapped behind unmoved `Pg2` and `pg4`, creating an inescapable temporal cycle (`t_g4 < t_h2 < t_h3 < t_B < t_g4`) across all 42 pawn-history configurations that satisfy capture/promotion/opposing-file budgets.
- **No change to `D:\tools\src\texel-patched` was needed**: the automatic Stage-2 fix is purely in how `texelutil` is invoked (`TEXEL_PATCH_NFI=1` for Stage 1 soundness; bare FENs + `TEXEL_PATCH_NFI` unset for Stage 2, plus a 1-ply `revmoves` fallback if Stage 2 ever returns `illegal:` on a C10-type position).

## Root cause of the 23/24 `"No possible last move, all moves rejected"` failures
Diagnostic run (`diagnose24.py` → `diag_unknown24.txt`) revealed that **all 23** of these positions share two exact properties:
1. The side to move is in check, and **every** legal reverse move (`texelutil revmoves`) is a **capture** (no quiet last move exists — e.g. the checking piece captured a shield in front of a battery, or promoted by capture).
2. In Session 4's pipeline (`experiments/018-big-run/pipeline.py` + `pilot.json`), `TEXEL_PATCH_NFI=1` was set for **both** Stage 1 and Stage 2. In `ProofGameFilter::computeExtProofKernel` (`proofgamefilter.cpp:279`), disabling `useNonForcedIrreversible` prevented `computeLastMoves` from unmaking one capture before calling `ProofKernel`. Consequently, `extKernel` and `path:` consumed **all `caps = 32 - men` captures** (`rem_caps = 0` in all 23 positions!). Then `computeProofGame` tried to reach `goalPos` (which requires `men + 1` pieces before its last move) from `startPos + path` (which only has `men` pieces left), throwing `"No possible last move, all moves rejected"` deterministically on every retry seed!

Original (unpatched) Stage 1 (`s1_orig24.txt`, `s1_orig24.stderr.txt`) unmakes one capture via `useNonForcedIrreversible=true`, generating a `(caps - 1)`-capture kernel that leaves 1 capture spare for `computeProofGame`.

## Per-position record of all 24 pilot unknowns

All 24 positions were previously tried in Session 4 with `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1` (Stage 2 default seed + retry seeds 1–6 with `-rndkernel`, 1 h cap each). In Session 5 (`run_stage2_24.py` → `pass1_stdout.txt`, `pass1_summary.txt`), all 24 were run from bare FENs with `TEXEL_PATCH_EP=1`, `TEXEL_PATCH_NFI` unset, default seed, 300 s cap (`texelutil -j 1 proofgame -f -o`). Additional methods for #13 are noted below.

| # | FEN (4 fields) | `m_cpr` | S4 failure | What was tried in S5 | Verdict | Evidence |
|---|---|---|---|---|---|---|
| 1 | `1R1N4/1R3q2/R2b2qQ/B3nB1q/2qnb2P/qr4rK/QBrqkq1N/8 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (190 plies, 10.6 s) | replayed in python-chess (`pass1_summary.txt`) |
| 2 | `1R2nbR1/5r1b/2q4n/3P2rq/n1BrQQP1/B1kqqK2/RR2r1N1/5b2 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (186 plies, 8.0 s) | replayed (`pass1_summary.txt`) |
| 3 | `1RR1Nnn1/3pknrP/2qn1R1B/2BP1bQ1/3r4/6p1/3QB3/BQ1rK1Q1 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (170 plies, 2.2 s) | replayed (`pass1_summary.txt`) |
| 4 | `1kr5/N2BbR2/B7/1n3B2/1rPppK1N/nBb2qR1/2R1Q3/1Q2Nrr1 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (180 plies, 8.4 s) | replayed (`pass1_summary.txt`) |
| 5 | `1qrN4/1bQ1r1Qq/4Bn2/3N1RRQ/2nk1B1r/2b5/B2n1PpB/2Kr1r2 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (190 plies, 11.9 s) | replayed (`pass1_summary.txt`) |
| 6 | `1r2N1Qk/rrp1QR2/p4r1Q/7R/n1N3r1/3K1bqR/1bP4N/B2n1RB1 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (151 plies, 1.6 s) | replayed (`pass1_summary.txt`) |
| 7 | `1r2RQb1/3Q1ppq/1PN3r1/2b2N1q/R4p1K/nQpP4/2P1nkp1/2B4B w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (122 plies, 1.5 s) | replayed (`pass1_summary.txt`) |
| 8 | `1rRb2r1/2B2R1P/1RRRn1Bk/6p1/3rn3/1bN2P2/1pQ5/N1KR1Rq1 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (152 plies, 13.8 s) | replayed (`pass1_summary.txt`) |
| 9 | `1rRn1q2/5qq1/pb1R3K/PB1NQ2b/1B2P1r1/1Nr1RQ1r/k7/N1q4n w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (180 plies, 45.3 s) | replayed (`pass1_summary.txt`) |
| 10 | `2n1n1Q1/P2N2Qq/BQ1BQn2/rR4b1/2BKBqR1/4n3/2N1b1PR/4b2k b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (191 plies, 9.0 s) | replayed (`pass1_summary.txt`) |
| 11 | `3k1R2/2qpRrr1/1nQ3B1/2NBQ1P1/3b1q2/b1bNBPQ1/1p1nR1b1/4K3 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (173 plies, 28.1 s) | replayed (`pass1_summary.txt`) |
| 12 | `4Q1R1/1bbp4/R1Q2r1Q/1q3NBQ/1B1Rq1R1/2Q2N2/2nQB3/q1k1bK1n b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (185 plies, 11.3 s) | replayed (`pass1_summary.txt`) |
| 13 | `4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -` | 3 | No solution exists | Stage 2 no-NFI default (0.6 s); 12 `-rndkernel` retry seeds (`s01..s12`, all `No solution exists`); 50 random kernels (`pos13_kernels50.txt`); direct `-w 1:5 -na -m 500000` (68.7 s, bound 29); exhaustive pawn-history solver (`prove_pos13_exact.py`: 0/42 survive `bh3` cycle); written proof | **ILLEGAL** (`PROVEN`) | `pos13_illegality_proof.md`, `prove_pos13_exact_output.txt` |
| 14 | `4q1N1/Qn1PpR2/PR2PQ1p/Q1q3p1/b1r3P1/rN1prk1P/1KR1r3/8 b - -` | 3 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (155 plies, 1.3 s) | replayed (`pass1_summary.txt`) |
| 15 | `K3Q3/pr1PPqPP/1PN1bR2/r1qk2N1/2NR4/2nR4/n1b2n2/2Q3n1 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (201 plies, 45.0 s) | replayed (`pass1_summary.txt`) |
| 16 | `Qr1nbb1B/4N2R/b2P1N1n/1N4rp/2r1rNBN/3Kqq1P/1P3Q2/2k5 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (174 plies, 12.7 s) | replayed (`pass1_summary.txt`) |
| 17 | `R2Nn1B1/R7/1Q3qp1/2Qp3p/3P2B1/1b1rQb1r/2r2bPP/k2n1QBK b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (153 plies, 48.3 s) | replayed (`pass1_summary.txt`) |
| 18 | `R4rq1/1Bp3p1/1r1B1R1b/2B3B1/1b1rNPkN/1p3RrN/1p2r2n/2K5 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (152 plies, 26.8 s) | replayed (`pass1_summary.txt`) |
| 19 | `b1q2BRb/nk3pPN/6b1/1nnQKR2/3BB3/Pr2R3/r1Nq2R1/4RB2 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (155 plies, 27.5 s) | replayed (`pass1_summary.txt`) |
| 20 | `b1rk1R2/3bbRQ1/1Nnr1b1K/b5Bn/2b5/B1pn1p1B/5NQ1/Q1B3q1 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (207 plies, 228.2 s) | replayed (`pass1_summary.txt`) |
| 21 | `b3r3/B5N1/1BpN1Qpn/Q2B4/q1P1b1Q1/2QR1pbB/1k1Kn1Qn/5q2 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (145 plies, 21.7 s) | replayed (`pass1_summary.txt`) |
| 22 | `kB3Q2/1R2nbPR/3rn3/Pr2B3/Rq1r1b1N/2BQb2Q/nq2R3/1K3B2 w - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (174 plies, 11.7 s) | replayed (`pass1_summary.txt`) |
| 23 | `n1R1q2r/6bR/k2BQ1Nb/1Bn1b1pQ/2QR2NR/1b1Q1K2/2n4b/4N2r b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (171 plies, 2.1 s) | replayed (`pass1_summary.txt`) |
| 24 | `n2R3n/1N1Rp1QP/bRP2QB1/3q4/Q4P2/rr1n3K/1R1QkB2/n7 b - -` | 1 | No possible last move | Stage 2 no-NFI default seed | **LEGAL** (187 plies, 2.1 s) | replayed (`pass1_summary.txt`) |

## Answer to the Big-Run Question: Is there an automatic method at the rate needed?
**YES.**
1. **The automatic method**:
   - **Stage 1 (`proofgame -f`)**: keep `TEXEL_PATCH_EP=1` and `TEXEL_PATCH_NFI=1` (preserves 100% of C9/C10 Stage-1 soundness).
   - **Stage 2 (`proofgame -f -o`) & retries**: feed **bare FENs** (`fen4 + " 0 1"`, discarding Stage 1's NFI `extKernel`) with `TEXEL_PATCH_EP=1` and **`TEXEL_PATCH_NFI` UNSET**.
   - **Soundness guard & C10 fallback**: never trust a Stage-2 `illegal:` verdict (only Stage 1 can declare `illegal:`); if Stage 2 returns `illegal:` or `"No possible last move"` (a rare C10/C9 trap), enumerate 1-ply reverse moves via `texelutil revmoves` and run Stage 2 on each predecessor `y`, appending the final move and replaying in `python-chess`. Tested on the C10 witness (`pos13_and_witnesses_output.txt`): direct Stage 2 hit `illegal:` in 0.04 s, and the automatic `revmoves` fallback solved and replayed it (103 plies ending `exf7#`) in 0.57 s!
   - Every Stage-2 `legal:` proof is still independently replayed in `python-chess`.
2. **Resolution rate achieved**:
   - Drops the Stage-2 unresolved rate on the `10^7` pilot from **24 / 2,851 (0.842%)** down to **1 / 2,851 (0.035%)** — a **24× reduction**, completely consistent with Österlund's published rate (**17 / 100,000 = 0.017%**, exact Poisson `P(X >= 1 | lambda = 0.4847) = 0.384`, i.e. `p = 0.38`).
   - Crucially, the single remaining position (#13) is **genuinely illegal**, not a missed legal position!
3. **Updated `10^7` pilot estimate (`reestimate_pilot.py` → `reestimate_pilot_output.txt`)**:
   - **Fully settled (2,850 legal, 1 proven illegal [`m_cpr = 3`], 0 unknown)**:
     - **`L = 4.823004e44`**, SE `6.3016e41` (Phase 1 `6.275e41`, Phase 2 `5.803e40`), **95% CI `[4.810653e44, 4.835355e44]`** (`±0.256%`, full width `0.512%` — down from `1.50%`, and **-0.11 SE** from Österlund's `4.823692e44`!).
   - **Automatic-only (2,850 legal, 0 illegal, 1 unknown)**: `[4.810653e44, 4.835884e44]` (full width `0.523%`).
4. **Updated `9 × 10^8` big-run projection (`reestimate_pilot_output.txt`)**:
   - At `π = 0.0005` (`E[n_s2] ≈ 25,381`, ~1 day Stage 2, ~4–5 days total):
     - Under Österlund's 0.017% hard rate (`E[hard] ≈ 4.3`) to our pilot point estimate 0.035% (`E[hard] ≈ 8.9`):
       - **100% automatic (hard positions left as unknown)**: full width `0.075% – 0.097%` (**1.65× – 2.13× narrower than Österlund's 0.1604%**).
       - **With those ~4–9 hard positions settled** (same effort as #13): `±0.031% – 0.036%` (**2.26× – 2.56× narrower than Österlund**).
   - At `π = 0.001` (`E[n_s2] ≈ 50,762`, ~2 days Stage 2, ~5–6 days total):
     - Settled: `±0.029% – 0.032%` (**2.55× – 2.75× narrower than Österlund**); automatic-only: `1.72× – 2.20×` narrower.
   - **Important**: `experiments/018-big-run/pipeline.py` and `big_run.json` MUST be updated to unset `TEXEL_PATCH_NFI` and strip Stage-1 `extKernel` for Stage 2 before starting the big run (otherwise it will hit the same 0.84% artifact).

## Files
- `fens24.txt`, `diagnose24.py`, `diag_unknown24.txt`, `s1_orig24.txt`, `s1_orig24.stderr.txt`
- `run_stage2_24.py`, `pass1_stdout.txt`, `pass1_summary.txt`, `pass1_no_nfi/` (raw texel outputs & stderr logs)
- `pos13_kernels50.txt`, `pos13_direct_na.txt`, `test_pos13_and_witnesses.py`, `pos13_and_witnesses_output.txt`, `pos13_and_witnesses/`
- `prove_pos13_illegal.py`, `prove_pos13_output.txt`, `prove_pos13_exact.py`, `prove_pos13_exact_output.txt`, `pos13_illegality_proof.md`
- `reestimate_pilot.py`, `reestimate_pilot_output.txt`

## Independent verification
Independent verifier V-K1 (`experiments/007-spotchecks/K-session5-unknowns/REPORT.md`): **ALL 4 ITEMS PASS CLEANLY** after applying its corrections:
1. Replayed all 23 newly settled proof games in `python-chess 1.11.2` (23/23 strictly legal, exact 4-field FEN match, byte-identical to raw `pass1_no_nfi` outputs) and independently confirmed the `TEXEL_PATCH_NFI` root cause via direct A/B `texelutil` runs on #1, #14, and #24.
2. Audited `pos13_illegality_proof.md` line by line and built an independent clean-room chronological DFS (`7,831,887` nodes, `40,553` chronological event sequences, all 100% matching Configuration (*); discrete `(g,h)` BFS: `40,553/40,553` feasible without `bh3`, `0/40,553` feasible with `bh3`, 4/4 positive controls PASS). Caught a gap in Subcase B4 (fixed via `S'' = {b,c,d,h}`) and a wording slip in Claim 4.1 (`t_{h3->h2}` made explicit); re-checked post-fix and confirmed completely airtight.
3. Recomputed the settled `10^7` pilot estimate and all 9 rows of the `9e8` projection directly from `D:\tools\runs\pilot1e7\` using exact `Fraction` arithmetic (**40/40 lines** match digit-for-digit after fixing the hardcoded `2.97x` → `2.98x` and Poisson `p = 0.39` → `0.38`).
4. Confirmed `D:\tools\src\texel-patched` and `D:\tools\builds\texel-patched\texelutil.exe` are untouched since Session 2b (`texel_session2b_v3.patch`) and independently replayed the 103-ply C10 witness fallback proof game.
