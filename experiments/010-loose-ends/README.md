# Experiment 010: loose ends from session 2b (session 3, 2026-12-03/04)

## A. The 5 unknowns of the 10k pilot (experiment 009)
texel (`-f -o`, default seed) had given up on 5 of the 842 survivors after 20 passes: each had a proof
kernel and an extended kernel, but the search ended with `fail: info: No solution exists`.

- **Round 1** (`run_retries.sh`): texelutil `proofgame -f -o … -retry -rnd S -rndkernel`, seeds 1-4, input
  = texel's saved state (`unknown5_texel_state.txt`). Every seed proved the same **3 legal**:
  `2N2n2/N4nr1/2Q3N1/4bbrp/b1p2n2/5P2/KbkpPQQP/Q3R1NB w - -` (150 plies),
  `N4r2/rP1nknK1/Q1B1R1P1/P6p/Q2Q3p/Q3r2b/1bN1p3/1rn1Nq2 b - -` (167),
  `k1KQr2R/PBn2p1b/4p1B1/1r1bnBRN/4P3/nq1R1Qb1/5Pqq/B4N2 b - -` (161). Final file `round1_seed1_final.txt`.
- **Round 2** (`run_retries2.sh`): seeds 5-12, `-j 1`, on the 2 left (`remaining2_state.txt`). Seeds 5 and 7
  proved `NrN1rQr1/qk4p1/3r1N1b/1Kb3p1/3P1N1R/1Bn3N1/1nq3bQ/4n1n1 w - -` legal (166 and 190 plies;
  `round2_seed5_final.txt`, `round2_seed7_final.txt`); the others failed again.
- **Replays** (`replay_new_proofs.py`, python-chess 1.11.2, from the start position, final 4-field FEN must
  match): 3/3 (round 1) and 2/2 (round 2) OK (`replay_round*_output.txt`). COMPUTED.
- **Still unknown**: `1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -` (m = 1). Twelve seeded
  passes all end in "No solution exists". A single-position search with texel's non-admissible heuristic
  (`proofgame -na -m 4000000`) was started; see section C for its outcome.
- **Updated 10k estimate** (`recompute_estimate.py`, `recompute_round2_output.txt`; ESTIMATED):
  573 legal / 9,426 illegal / 1 unknown; L = **4.888414e44**, SE 1.995689e43, 95% CI
  **[4.497266e44, 5.279562e44]**; counting the last unknown as legal: 4.897141e44, CI up to 5.288620e44
  (identical to session 2b's "5 unknowns legal" figure, a consistency check).

## B. Tromp's golden-file tests, native build (`golden/run_golden.sh`, log `golden/golden_log*.txt`)
Native GHC 9.8.4 builds of `cpr`, `legal`, `randomRs` (`D:\tools\builds\cpr`, source identical to
`external/`), compared with `diff --strip-trailing-cr` against Tromp's files:

| test (Makefile target equivalent) | result |
|---|---|
| `randomRs N 100 / 1000 / 10000 \| sort -n` vs `sortedRnd{100,1k,10k}Ranks` | **DIFFERENT**, as Tromp's README warns: his files come from random-1.1, our build links random-1.3.1. Not a defect of the ranking. |
| `cpr unrank` of `sortedRnd{100,1k,10k,100k}Ranks` vs `…FENs` | **IDENTICAL** (100 / 1,000 / 10,000 / 100,000 lines) |
| `cpr rank` of `sortedRnd{100,1k,10k,100k}FENs` vs `…Ranks` | **IDENTICAL** |
| `legal` (Legality.hs) on `sortedRnd{100,1k,10k}FENs` vs `…Research` | **IDENTICAL** |
| round trip `sortedRnd100kLegalFENs` → rank → unrank | **IDENTICAL** |
| round trip `sortedRnd1mLegalFENs` (rank 1,597 s, unrank 1,956 s) | **IDENTICAL** (1,000,000 lines) |
| unrank/rank of `sortedRnd1m{Ranks,FENs}` | not run (not a Makefile target; stopped by the lead; the `exit=1` line in the log is an artefact of that, see the note there) |

Timings: each batched `cpr` run costs ~10-25 minutes, almost all fixed start-up (100 ranks 577 s, 100k
ranks 1,277 s), consistent with Tromp's README ("startup time of around 30 mins").
All COMPUTED. This replaces session 2's unlogged claim of 0-diff native runs.

## C. Final state
- The last unknown: `proofgame -na -m 4000000` hit the node limit after 1,133 s (`unknowns/na_search_output.txt`).
  It stays unknown; it may be illegal for a reason texel's kernel test does not see.
- Golden files: all Makefile targets that can match do match (table above); see `golden/golden_log.txt`.
- Verified by V-H (`experiments/007-spotchecks/H-session3/`): replays, estimate, golden diffs (100-100k and the 1M
  legal round trip; its diff also shows the interrupted `testRnd1mFENs` empty, as noted in the log).
