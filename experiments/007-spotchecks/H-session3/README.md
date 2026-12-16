# V-H: independent checks of session 3 (experiments 015, 013, 010)

Verifier V-H, 2026-12-04. I did not produce the work checked here. Nothing outside this folder was edited.
Every number below was computed here by the scripts in this folder (raw outputs in `raw/`), unless it is
marked as a claim being checked. Environment: CPython 3.12.16 (`D:\tools\venv`, python-chess 1.11.2), Node
v26.12.1, Windows 11. Scratch: `D:\tools\tmp\vh\`.

## Results

| item | verdict | evidence (all COMPUTED unless labelled) |
|---|---|---|
| **H1(a)** review of `count_bc.py` vs `CountChess.hs` / `tromp_cpr.mjs` | **PASS** | Colour of a square light iff file+rank even (a1, e1, h8 dark; h1, e8, a8 light): correct. Army ranges cover Tromp's (q ≤ 1+np, r ≤ ur+np, b ≤ 2+np, n ≤ 2+np), proms filter, unfixed king k = ur div 2, Kw − a = maxuwp, Kb − a = maxubp, minOpp: all algebraically identical to `countCase`. e.p. extras equal `EP_WX_BW/BB_CPR` (65, 75 / 54, 53, 52) and the e7882b7 additions (76 43 32 42 / 43 32 42). Sandwich squares are removed from the free-pawn pool (R, RL) but not from the piece squares (FL counts only pawn squares, fixed squares and the one light e.p. empty square): correct. Piece placement fp(F_L,LB)·fp(F_D,DB)·fp(F−LB−DB,O)/factorials is the right multinomial. Note: the Vandermonde self-check is blind to *which* squares are light (it holds for any F_L), so it does not test the colour bookkeeping; H1(b) does. |
| **H1(b)** independent count | **PASS** | (1) `exact_recount.py`: my own exact count with a different decomposition (per-file generating functions, colours from real coordinates, all 14 e.p. placements enumerated, Black to move computed explicitly with its own e.p. geometry). All four totals equal the claims digit for digit (colour/head 5277601197936340248908216947114238374379880006, colour/cpr 5276902434815015936517158933313844442639267630, Tromp/cpr 8726713169886222032347729969256422370854716254, Tromp/head 8727878536878208144190883427864082859392620550); all 16 castling × {noEP, EP} White-to-move cases equal `count_output_*.txt`; Black to move equals White to move and every BTM case equals its mirrored (flip + colour-swap) WTM case, so the ×2 and the 2 × 7 parity classes are confirmed; Tromp/cpr per (fixwr, fixbr, ep) equals all 18 numbers in `CountChess.hs`'s comment block. (2) Monte Carlo, my own multiplicity code (`mult.py`; true cpr multiplicity, not `num1`): **1,000,000 fresh uniform ranks** (Python `random.Random(20261204).randrange(N)` 200k + seed 20261205 800k, unranked with `tromp_cpr.mjs`): N' = 5.274840e45, 95% CI [5.266457e45, 5.283223e45], exact value 0.48 SE away. On Tromp's 1M: 5.269506e45 [5.261119e45, 5.277893e45], 1.73 SE. My Tromp-rule head-variant multiplicity equals cpr's reported `num1` on all 2,000,000 draws. |
| **H1(c)** soundness argument | **PASS, wording to tighten** | Checked: in `CountChess.hs` the promotion count enters only through army feasibility (p + proms ≤ 8 − fixp), maxuwp = bpx + caps − wproms and maxubp (both decrease when either side's proms grow) and minOpp = fixp + wp − maxuwp (grows); coverage of a position = #files with an allowed pair ≥ minOpp. So larger promotion counts only remove positions. max(lb−1,0)+max(db−1,0) ≤ true promotions is PROVEN (each side starts with one light (f1/c8) and one dark (c1/f8) bishop; a bishop never changes colour; promoted pieces are distinct promotions). The bound therefore rests on: **(P) Tromp's construction, including his opposing-pawn lemma, holds with the TRUE promotion counts of some game reaching the position** (stronger than the lower-bound form Tromp's own bound needs, because the guards use bpx = np − bp − bproms); not proved anywhere in the project. Counterexample search for P (`h1c_true_proms.py`): for all 113,466 proven-legal positions, the actual promotions of their proof game T satisfy Tromp LB ≤ colour LB ≤ T and the position keeps multiplicity ≥ 1 with T plugged in: **0 counterexamples** (T = colour LB in 106,332). Also: the cpr-table number is NOT a bound: 64 legal positions have m'(colour, cpr) = 0 (63 in the ΔU slice, 1 more: `2NR2q1/2Qnnr1n/1B3k2/pPBB1b2/Q1Q5/Kp2rRN1/nP1N3P/1br5 w - a6`, Texel.out.95544); only the head figure is a bound (as C16 says). |
| **H1(d)** zero false rejections | **PASS** | `h1d_legal_corpus.py` (own code) on Tromp's 112,754 legal lines (56,011 + 56,743) plus 50 + 569 + 3 + 1 + 89 = **113,466** distinct positions: m'(colour, head) = 0 on **0**. (Tromp rule, head: 0. With the cpr e.p. tables: Tromp rule 57, all in the ΔU slice of 004; colour rule 64 = 63 ΔU + 1, see H1(c).) |
| **H2** illegality-cause shares | **PASS** | `h2_features.py` (python-chess + own budget code) on **all 1,000,000** rows: adjK 0.1025, ntmChk 0.7394, tm3 0.1232, budColour 0.3933 (counts 102,541 / 739,411 / 123,214 / 393,349); row-by-row agreement with `feat1m.tsv.gz` 1,000,000/1,000,000 for each of adjK, ntmChk, number of checkers, tm3, budColour. Fires on none of the 56,011 legal draws (legal share 0.0560, from Texel.out.94903). Variance arithmetic (`h2_variance.py`): E[w] 0.054898, Var 0.051378, relative variance 17.047 per draw; Österlund's rel. SE (numlegal.md std_dev 0.001974e44 / 4.823692e44 = 4.092e-4) needs 1.018e8 draws, 3× narrower 9.16e8: matches. 8.26% survivors (82,606): re-tallied from 013's own feature table only (the other six rules were not recomputed here). |
| **H3(a)** 4 new proof games | **PASS** | `h3_replay_estimate.py`: python-chess replay from the start, every SAN legal, final 4-field FEN (e.p. only if legal) equal: 150 / 167 / 161 plies (round 1) and 166 plies (round 2 seed 5; seed 7's 190-ply game also OK). The 569 proofs of 009 also replay. |
| **H3(b)** updated 10k estimate | **PASS** | Own code, legal only where a proof replayed: 573 legal / 9,426 illegal / 1 unknown; Σ1/m = 3361/6; L = **4.888414e44**, SE 1.995689e43, 95% CI **[4.497266e44, 5.279562e44]**: equal. My multiplicity code agrees with the tsv's m on all 10,000 rows (both head and cpr variants). |
| **H3(c)** golden files | **PASS** for what exists; **1M random unrank/rank PENDING** | `h3c_golden_diff.py` (CR/LF ignored; `raw/golden_diff_output.txt`): unrank and rank of 100 / 1k / 10k / 100k, `legal` on 100 / 1k / 10k, and the round trips 100kLegal and **1mLegal (1,000,000 lines, finished 03:05 per their log)** are IDENTICAL to Tromp's files (sha256 of normalised content equal). randomRs 100/1k/10k differ on every line, as stated (random-1.3.1 vs 1.1). `testRnd1mFENs` had just started (0 lines) and `testRnd1mFENsRanked` did not exist when I stopped: not verified; rerun `h3c_golden_diff.py` after the run ends. |

## Corrections / wording
1. C16 / 015 README "PROVEN relative to Tromp's construction": better **"PROVEN conditional on P"** with P stated as
   above and labelled CONJECTURED (0 counterexamples in 113,466 proof games with true promotion counts, V-H).
   The README text already states the condition; the label in the headline should carry it too.
2. 015 README check 2: "reproduces cpr's reported multiplicity on all 1,000,000 draws" is true of `num1`, but
   `num1` is not cpr's true multiplicity on 16 of Tromp's 1M draws (23 of my fresh 1M): the C6 slice, as the
   script's comment says. Negligible for the estimate.
3. 015 README table: mark the cpr-table total as "size of the refined cpr space, not a bound" (64 legal
   positions fall outside it).
4. 013: "side not to move in check" means attacked by a piece **other than the king** (adjacent kings are rule
   adjK). Counting an adjacent king too would give 0.767 instead of 0.739 (100k subsample, `raw/h2_king_convention.txt`).

## Files
`exact_recount.py` (H1b exact), `compare_recount.py`, `check_countchess_cases.py`, `mult.py` (per-position
multiplicity; `proms_override` for H1c), `gen_ranks.py` + `unrank_ranks.mjs` + `mc_estimate.py` (H1b MC),
`h1c_true_proms.py`, `h1d_legal_corpus.py`, `h2_features.py`, `h2_variance.py`, `h2_king_convention.py`,
`h3_replay_estimate.py`, `h3c_golden_diff.py`; raw outputs in `raw/`. Fresh sample files (65 MB) stay in
`D:\tools\tmp\vh\` (sha256 in `raw/fresh_sample_sha256.txt`; regenerate with the seeds above).

Commands (from this folder; `X` = external/ChessPositionRanking, `E` = experiments):
```
python -I exact_recount.py {tromp|colour} {cpr|head} {w|b} [eponly]   > D:/tools/tmp/vh/recount_<args>.txt   # 7 runs, 5-11 min each
python -I compare_recount.py D:/tools/tmp/vh ../../015-bishop-colour-count
python -I gen_ranks.py 20261204 200000 > ranks200k.txt ; python -I gen_ranks.py 20261205 800000 > ranks800k.txt
node unrank_ranks.mjs <ranks chunk> <fens chunk> ; python -I mc_estimate.py <fens file>
python -I h1d_legal_corpus.py X/Texel.out.94903 X/Texel.out.95544 E/002.../texel_79_out.txt E/009.../texel_final_out.txt E/010.../round1_seed1_final.txt E/010.../round2_seed5_final.txt E/004.../delta_10k_texel_out.txt   (same list for h1c_true_proms.py)
python -I h2_features.py X/sortedRnd1mFENs X/Texel.out.94903 E/013.../feat1m.tsv.gz 1
python -I h2_variance.py X/sortedRnd1mFENs X/Texel.out.94903 E/013.../feat1m.tsv.gz
python -I h3_replay_estimate.py E/009.../sample_10k_stage0.tsv E/009.../texel_final_out.txt E/010.../unknowns/round1_seed1_final.txt E/010.../unknowns/round2_seed5_final.txt E/010.../unknowns/round2_seed7_final.txt
python -I h3c_golden_diff.py D:/tools/tmp/s3/golden X
```
