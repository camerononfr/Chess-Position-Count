# Experiment 015: Tromp's count refined by bishop square colours (session 3, task 2(d))

## Question
Bishop-colour budgets are the largest illegality cause in Tromp's space that fits his counting structure
(39.3% of the space, experiment 013). What is the exact size of Tromp's space once bishops are counted by
square colour, and is it a rigorous upper bound on the number of legal positions?

## The refinement (rule statement)
Tromp's armies count bishop promotions as max(b − 2, 0). Each side starts with one light-squared and one
dark-squared bishop, and a bishop never changes square colour, so a side with lb light and db dark bishops
has made at least max(lb − 1, 0) + max(db − 1, 0) bishop promotions. The refined count replaces Tromp's
bishop term by this one everywhere it enters: the army feasibility p + proms ≤ 8 − fixp, the guards
maxuwp, maxubp ≥ 0 and the opposing-pair minimum minOpp. Everything else (cases, castling, e.p. pairs,
opposing pairs and sandwiches, free pawns, multinomial piece placement) is Tromp's construction.

## Method (`count_bc.py`, exact integers)
- Re-implements `CountChess.hs` with each square's colour tracked (light iff file + rank is even, a1 dark):
  per-file opposing-pair options (white rank i < black rank j) record how many of the two pawn squares and
  of the sandwiched squares are light; a DP over 4 even + 4 odd files (3 + 3 with e.p.) gives the pair
  structures; free pawns are split by colour with binomials; the pieces are placed with light bishops on
  light free squares, dark bishops on dark ones and the rest anywhere, so the placement count is
  fp(F_L, LB)·fp(F_D, DB)·fp(F − LB − DB, O)/(factorials). Castling configurations are enumerated
  (K/Q rooks on h1 light / a1 dark; k/q on h8 dark / a8 light; kings e1 dark, e8 light); the 14 e.p.
  placements fall into two parity classes of 7. Only White to move is computed; the total is doubled,
  because flipping the board vertically and swapping colours maps the space onto itself, exchanges the
  side to move and swaps light/dark, and both bishop rules are symmetric in light/dark.
- Two e.p. variants: `cpr` (the pairs `Ranking.hs` allows; the space `cpr` ranks) and `head` (the extra
  pairs added by `CountChess.hs` at e7882b7; the construction-backed superset, see C6).
- **Self-check** with Tromp's bishop rule: by Vandermonde's identity the colour split must give back
  Tromp's numbers exactly.

## Results (COMPUTED; `count_output_*.txt`, 618-714 s each)

| rule | e.p. tables | total | ratio to Tromp |
|---|---|---|---|
| Tromp (self-check) | cpr | 8726713169886222032347729969256422370854716254 | **equal** |
| Tromp (self-check) | head | 8727878536878208144190883427864082859392620550 | **equal** |
| bishop colours | cpr | 5276902434815015936517158933313844442639267630 (5.276902e45): size of the refined `cpr` space, **not a bound** (64 legal positions fall outside it, V-H) | 0.604684 |
| **bishop colours** | head | **5277601197936340248908216947114238374379880006** (5.277601e45) | 0.604683 |

Checks:
1. Self-check above (both totals digit for digit). Per-case values of Tromp's count are in
   `tromp_case_values_js.txt` (our session-1 JS port) for comparison with `count_output_tromp_*.txt`.
2. **Monte Carlo** (`mc_check.mjs`, different code path: per-position multiplicities from `urChoices` of the
   session-1 port, on Tromp's uniform 1M sample): with Tromp's rule it reproduces the multiplicity
   `cpr` reports (`num1`) on all 1,000,000 draws (`num1` differs from `cpr`'s true multiplicity on 16 draws,
   the C6 slice; negligible); with colours it estimates N' = 5.269658e45, 95% CI
   [5.261271e45, 5.278045e45], which contains the exact 5.276902e45 (1.7 SE away). 393,349 draws have
   refined multiplicity 0 (exactly the draws where `budColour` fires in 013); 1,507 get a larger and 8,053
   a smaller nonzero multiplicity (a larger minOpp can increase the number of ways to pick the pairs).
3. **Zero false rejections** (`legal_corpus_check.mjs`): refined multiplicity ≥ 1 for all **113,466**
   proven-legal positions we have: Tromp's 112,754, our 1k pilot's 50, our 10k pilot's 573
   (569 + 3 + 1) and the 89 ΔU positions.

## Status of the bound
N_BC(head) = 5.277601e45 ≥ (number of legal positions) is **PROVEN conditional on P** (P CONJECTURED):
P = Tromp's count with the e7882b7 e.p. tables covers every legal position *with the true number of
promotions (of some game reaching it) in place of his lower bound*. P is stronger than what Tromp's own
bound needs (V-H): his guards use bpx = np − bp − bproms. Evidence: 0 counterexamples when the proof games'
actual promotion counts are plugged in for all 113,466 legal positions (V-H). All quantities in his construction (army feasibility,
the two guards, minOpp) only get stricter as the promotion counts grow, and the colour term is a valid
lower bound on promotions, so any legal position that Tromp's argument covers is still covered. We have
not re-proved Tromp's opposing-pawn lemma (his comments argue it informally); every bound based on his
count, including his own, rests on it. Empirically: 0 of 113,466 legal positions excluded.
This is a 39.5% smaller documented bound than Tromp's 8.7279e45 and smaller than his undocumented
7.729e45 (his web page), which probably excludes adjacent kings (L1, CONJECTURED).

## What it changes
- **Bound** (AGENTS.md opportunity 3): best documented upper bound on legal positions 8.7279e45 → 5.2776e45.
- **Estimate**: little (C17). Sampling this space directly would need a ranking or sampler built on the
  same structure (not done); per raw draw the variance falls only 4%, and the CPU saving is 5-33%
  depending on sampler speed.

## Files and commands (from this folder)
```
D:\tools\venv\Scripts\python.exe -I count_bc.py tromp cpr  > count_output_tromp_cpr.txt    # likewise tromp head, colour cpr, colour head (run in parallel)
node mc_check.mjs ../../external/ChessPositionRanking/sortedRnd1mFENs > mc_check_output.txt
node legal_corpus_check.mjs <Tromp's 112,754 legal lines> ../009-pilot-10k/texel_final_out.txt ../010-loose-ends/unknowns/round1_seed1_final.txt ../010-loose-ends/unknowns/round2_seed5_final.txt ../002-pilot-pipeline/texel_79_out.txt ../004-tromp-ep-bug/delta_10k_texel_out.txt
#   Tromp's legal lines: grep -h " legal: " external/ChessPositionRanking/Texel.out.94903 external/ChessPositionRanking/Texel.out.95544
```
`mc_check_lib.mjs` is a verbatim copy of `mults()` from `mc_check.mjs` for reuse. Environment: CPython
3.12.16 (exact integers), Node v26.12.1. No randomness.

## Verification
V-H (`experiments/007-spotchecks/H-session3/`): independent exact recount (different decomposition, Black to move
computed directly) equals all four totals and every case; own Monte Carlo on 1,000,000 fresh ranks agrees (0.48 SE);
0 of 113,466 legal positions excluded; soundness argument checked with condition P made explicit. See CLAIMS C16.
