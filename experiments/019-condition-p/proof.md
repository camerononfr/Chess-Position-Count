# Condition P: Tromp's opposing-pawn argument holds with true promotion counts (session 4, task 2)

Status of this note: written by the lead (session 4); checked by the independent verifier V-I (`experiments/007-spotchecks/I-session4/`): PROVEN with minor corrections, all applied below. Originally: it becomes PROVEN in CLAIMS only after
an independent subagent has checked it (see README.md, "Verification").

## What has to be shown

C16 (session 3) showed that the bishop-colour refinement of Tromp's count, N_BC = 5277601197936340248908216947114238374379880006
(`CountChess.hs` e7882b7 e.p. tables), is an upper bound on the number of legal positions **if** condition P holds:

> **P.** For every legal position x and every legal game G from the start position to x, Tromp's construction covers
> x when the numbers of promotions W, B made by White and Black in G are used in place of his lower bounds.

"Covers" refers to the conditions under which `CountChess.hs` counts at least one urposition for x. Reading
`CountChess.hs` (function `count`, lines 59-87; `_armies`, lines 13-27; `pawns`, lines 105-113; line numbers
corrected after V-I): with W', B' the promotion counts
it attributes to an army (lower bounds computed from material), a position x with wp white and bp black pawns
(e.p. pawns included), c = 32 − (number of men in x) captures and castling/e.p. structure as in x is counted
at least once iff

- (F) wp + W' ≤ 8 and bp + B' ≤ 8 (army feasibility: `p <- [0..np4]` with np4 = np0 − proms; the ranges of q, r,
  b, n in `_armies` are equivalent to np1, …, np4 ≥ 0, so they add nothing beyond p + proms ≤ 8 − fixp);
- (G) maxuwp = q'_b + c − W' ≥ 0 and maxubp = q'_w + c − B' ≥ 0, where q'_w = 8 − wp − W', q'_b = 8 − bp − B'
  (Tromp's `wpx`, `bpx` at lines 67, 70; `maxuwp`, `maxubp` at 78-79; guards at lines 80-81);
- (O) O(x) ≥ minopp = max(0, wp − maxuwp), where O(x) is the number of files that contain an *opposing pair*;
- plus the castling and e.p. structure (king and rooks on their home squares for every castling right; for an e.p.
  right the two pawns on rank 5 (4), the two squares behind the pushed pawn empty), which every position with those
  rights under DECISIONS.md D1 has.

Here an *opposing pair* on a file is two pawns that are consecutive among the pawns of that file (no pawn strictly
between them) with the black pawn on the higher rank. This is Tromp's `mkOpps` (`Chess/Position.hs:117-120`) and
our `cprgen.cpp`/`tromp_cpr.mjs` `mkOpps`. Tromp's construction picks `minopp` files and one opposing pair on each,
keeps the squares between the two pawns of a pair free of other pawns, and places all other pawns freely; for the
e.p. files the e7882b7 tables list every consecutive pair that can exist there (white file: 76, 75, 65, 43, 42, 32;
black file: 54, 53, 52, 43, 42, 32, ranks black-white; checked in session 2b by V-D and in session 3 by V-H). So a
position meeting (O) has at least one representation: choose any `minopp` of its opposing files and one
consecutive pair on each. (This "covers" reading is also what the session-3 checks measured: the Monte Carlo
N' = N·E[m'/m] matched the exact count, and m' ≥ 1 on all 113,466 legal positions.)

Since minopp = max(0, wp − q'_b − c + W') = max(0, (wp + W') + (bp + B') − 8 − c) and O(x) ≥ 0, condition (O)
reads O(x) ≥ (wp + W') + (bp + B') − 8 − c. This is symmetric in the colours. (With e.p., Tromp's wp, bp exclude
the two fixed pawns and np = 7; in totals the same identity holds.)

**Side to move** (added after V-I). `CountChess.hs` counts White-to-move objects and doubles the total (line 159).
A legal Black-to-move position x is covered through its flip (vertical mirror plus colour swap, with side to move,
castling rights and e.p. square mapped): the flip is injective, keeps O and c, swaps (wp, W) with (bp, B), and (F),
(G), (O) and both promotion bounds are invariant under that swap (the flip swaps square colours, and the
bishop-colour bound is symmetric in light and dark). Lemma 1 is applied to x itself.

## Lemma 1 (opposing-file lemma)

Let G be a legal game from the start position to x. Let c be the number of captures in G and q the number of
captures in G whose victim is a pawn (en passant included). Then

  O(x) ≥ 8 − c − q.

**Proof.** Let O_t be the number of files with an opposing pair after ply t. At the start every file holds a black
pawn on rank 7 and a white pawn on rank 2 and no other pawn, so O_0 = 8. We show that each ply decreases O by at most
1 + [the ply captures a pawn] if it is a capture and by 0 otherwise; summing over the plies of G gives
O(x) ≥ 8 − c − q.

For each file f, let S_f be the sequence of pawns on f ordered by rank; O counts the files whose S_f contains two
consecutive entries "black, then the white one directly below it in the sequence". Two facts about one file:

- (R) *Removing* one pawn from S_f can only change whether f counts, so it lowers O by at most 1.
- (I) *Inserting* one pawn into S_f never makes f stop counting. If the new pawn lands between the two members of
  an opposing pair (black above, white below), then either it is white, and it forms an opposing pair with the black
  pawn above it, or it is black, and it forms one with the white pawn below it. If it lands anywhere else, the
  existing pair stays consecutive.

Now go through the moves.

1. **Moves of pieces (king, queen, rook, bishop, knight) without capture, and castling.** No pawn moves. O unchanged.
2. **Pawn pushes (single or double) without promotion.** The pawn stays on its file and passes no pawn (the squares
   it crosses or enters are empty), so every S_f keeps its order. O unchanged.
3. **Promotion by a push.** A white pawn on rank 7 is the highest pawn of its file (no pawn can stand on rank 8), so
   it is not the lower member of an opposing pair; it is white, so it is never the upper member. Removing it from
   S_f therefore changes nothing. The new piece is not a pawn. O unchanged. Black: symmetric (rank 2 is the lowest
   pawn rank; a black pawn there is never the upper member of a pair, since a pair needs a white pawn below it).
4. **A piece captures a piece.** No pawn involved. O unchanged (decrease 0 ≤ 1).
5. **A piece captures a pawn.** One removal from one file: decrease ≤ 1 by (R) (allowed: 1 + 1 = 2).
6. **A pawn captures a piece (no promotion).** The pawn leaves its file f: decrease ≤ 1 on f by (R); it is inserted
   into the file f ± 1: no decrease by (I); the victim is not a pawn. Decrease ≤ 1 (allowed: 1).
7. **A pawn captures a piece with promotion.** The capturing pawn stood on rank 7 (white) or 2 (black) and is
   removed from its file without effect (as in 3); the victim stood on rank 8 (1), so it is not a pawn; no pawn is
   inserted. Decrease 0 (allowed: 1).
8. **A pawn captures a pawn (normal or en passant).** Two files are touched: the capturer's file f (one removal) and
   the victim's file g = f ± 1 (one removal and one insertion). O is a sum of 0/1 indicators over files, so the
   decrease is at most 2 (allowed: 1 + 1 = 2).

A capture of a pawn by a pawn on rank 8/1 cannot happen (no pawn stands there). So every ply decreases O by at most
the allowed amount, and O(x) ≥ 8 − c − q. ∎

## Lemma 2 (bookkeeping)

In G, let W and B be the numbers of promotions by White and Black, and let wp, bp be the numbers of pawns in x.
Every one of White's 8 original pawns is, at the end of G, exactly one of: still a pawn (wp of them), promoted
(W), or captured while a pawn (q_w). So q_w = 8 − wp − W, likewise q_b = 8 − bp − B, and q = q_w + q_b. Also
c = 32 − (number of men in x), since every capture removes exactly one man and nothing else does. ∎

## Theorem (P holds)

For every legal x, every legal game G reaching it, with W, B its promotion counts:

- (F_true) wp + W ≤ 8 and bp + B ≤ 8 (Lemma 2, q ≥ 0).
- (O_true) O(x) ≥ 8 − c − q_w − q_b = (wp + W) + (bp + B) − 8 − c = minopp(W, B) (Lemmas 1, 2).
- (G_true) Every file counted by O holds at least one white and one black pawn, and these files are distinct, so
  O(x) ≤ min(wp, bp). With (O_true): wp ≥ (wp + W) + (bp + B) − 8 − c, i.e. W ≤ (8 − bp − B) + c = q_b + c, i.e.
  maxuwp(W, B) ≥ 0; and symmetrically maxubp(W, B) ≥ 0.

So Tromp's conditions hold with the true promotion counts: this is P. ∎

## Corollary (any valid lower bound works)

Let W' ≤ W and B' ≤ B for every game G reaching x (a *valid* lower bound computed from x alone). Then (F), (G), (O)
hold with W', B':
- (F): wp + W' ≤ wp + W ≤ 8.
- (G): maxuwp(W', B') = (8 − bp − B') + c − W' ≥ (8 − bp − B) + c − W = maxuwp(W, B) ≥ 0; same for maxubp.
- (O): minopp(W', B') = (wp + W') + (bp + B') − 8 − c ≤ minopp(W, B) ≤ O(x).

Both bounds used so far are valid:
- Tromp's: max(q − 1, 0) + max(r − (2 − k_r), 0) + max(b − 2, 0) + max(n − 2, 0) per side (r = rooks not fixed by
  castling, k_r = rooks fixed by castling rights; each piece beyond the original complement is a promoted piece
  still on the board, and distinct pieces come from distinct promotions). A rook that carries a castling right is
  an original rook: under D1 the right means that rook has never moved, while any other rook (the other original,
  or a promoted rook, born on rank 8/1) must have moved to reach the corner. So the unfixed rooks contain at most
  2 − k_r original rooks (the term equals max(r_total − 2, 0) whatever the rights; added after V-I).
- The colour refinement: the bishop term becomes max(lb − 1, 0) + max(db − 1, 0) (each side starts with one light
  and one dark bishop; bishops never change square colour); proved in session 3 (V-H, H1(c)).

**Consequences.** Every legal position is covered by Tromp's count (`CountChess.hs` e7882b7) and by its bishop-colour
refinement; hence #legal ≤ 8727878536878208144190883427864082859392620550 (Tromp) and
#legal ≤ 5277601197936340248908216947114238374379880006 (C16). The proof also re-proves Tromp's own lemma, which
until now rested on his informal comments ("a pawn can pass its original opposite if either captures or latter is
captured").

## What the proof does not cover
- The arithmetic of the two counts (COMPUTED, verified by independent recounts in sessions 2b/3).
- The reading of "covers" above: it is a statement about `CountChess.hs`' construction (each counted object is a
  choice of `minopp` opposing files with one consecutive pair each, plus free placement of everything else). It was
  checked computationally (session 3 Monte Carlo and the per-position multiplicity m' ≥ 1 on all 113,466 legal
  positions) and by reading the code, but it is not a formal proof about the Haskell program.
- The `cpr` (Ranking.hs) e.p. tables omit some pairs (C6), so the `cpr`-table totals are not bounds; the theorem is
  about the e7882b7 tables.

## Computational tests (see README.md)
- Along every ply of every proof game we have (113,466 games), O_t ≥ 8 − c_t − q_t and the per-ply decrease bound.
- Random legal games with many captures (counterexample search for Lemma 1).
