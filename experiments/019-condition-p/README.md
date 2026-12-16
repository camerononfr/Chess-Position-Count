# Experiment 019: condition P (Tromp's opposing-pawn argument with true promotion counts), session 4 task 2

## Result
`proof.md` proves condition P, and with it that the bishop-colour count of experiment 015,
5277601197936340248908216947114238374379880006, and Tromp's own `CountChess.hs` total are upper bounds on the
number of legal positions (modulo the "covers" reading of `CountChess.hs`, stated there).

The key is a one-line invariant (Lemma 1): along any legal game, the number O of files that hold an opposing pair
(two pawns consecutive on the file, black above white) satisfies O ≥ 8 − c − q, where c is the number of captures so
far and q the number of captured pawns. It holds because O starts at 8, only captures lower it, and a capture lowers
it by at most 1 + [the victim is a pawn]. With the pawn bookkeeping q_w = 8 − wp − W, Tromp's minopp is exactly
8 − c − q_w − q_b, his two guards follow from O ≤ min(wp, bp), and every valid material lower bound on promotions
only weakens all three conditions.

## Computational tests (COMPUTED)
`invariant_test.py` (python-chess 1.11.2, 12 processes):
- **All 113,466 proof games** we have (Tromp's Texel.out.94903 + .95544, the 1k and 10k pilots, the session-3
  retries, the 89 ΔU games): every ply replayed and checked; **19,487,392 plies, 1,006,017 promotions, 0 violations**
  of the per-ply decrease bound or of O ≥ 8 − c − q; at the end of every game the three conditions of P hold with
  the game's true promotion counts; every final position equals its goal (`invariant_proofs_output.txt`, 190 s).
  Command (repo root): `python -I experiments/019-condition-p/invariant_test.py proofs external/ChessPositionRanking/Texel.out.94903 external/ChessPositionRanking/Texel.out.95544 experiments/002-pilot-pipeline/texel_79_out.txt experiments/009-pilot-10k/texel_final_out.txt experiments/010-loose-ends/unknowns/round1_seed1_final.txt experiments/010-loose-ends/unknowns/round2_seed5_final.txt experiments/004-tromp-ep-bug/delta_10k_texel_out.txt`
- Random legal games: not run by the lead; V-I ran its own searches (100,000 capture/promotion-biased games,
  20,000 e.p.-biased games, all games to 5 plies, depth-4 trees from 10 rich positions; 0 counterexamples).

## Verification
Independent verifier V-I (`experiments/007-spotchecks/I-session4/`): **PROVEN with minor corrections** (line numbers, the side-to-move step, why castling-fixed rooks are original, the feasibility ranges, the max(0,·) in minopp), all applied to proof.md. V-I also showed by an exhaustive identity check that `count` = Σ_x m'(x) over its candidate objects, which puts the "covers" reading on code reading plus computation; and found 0 counterexamples in about 130 million checks with its own code. See CLAIMS C19.

## Files
`proof.md` (the proof), `invariant_test.py`, outputs `invariant_*_output.txt`.
