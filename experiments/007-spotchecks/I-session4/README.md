# V-I: independent check of experiments/019-condition-p/proof.md (condition P)

Verifier V-I, 2026-12-04. I did not write the proof. Nothing outside this folder was edited. Every number below
was computed here by the scripts in this folder (raw outputs in `raw/`), unless it is marked as a claim being
checked. Environment: CPython 3.12.16 (`D:\tools\venv`, python-chess 1.11.2), Windows 11, 12 cores. Scratch:
`D:\tools\tmp\vi\` (smoke tests only). Sources read: `external/ChessPositionRanking` at `e7882b7`
(`src/CountChess.hs` in full, `src/Chess/Position.hs:12,117-120`), `DECISIONS.md` D1, `CLAIMS.md` C6/C16,
`experiments/015-bishop-colour-count/count_bc.py`. I wrote my own test code first and read
`experiments/019-condition-p/invariant_test.py` only afterwards (comparison at the end).

## Overall verdict

**PROVEN with minor corrections.** Lemma 1, Lemma 2, the Theorem and the Corollary are correct; I found no
mathematical gap. The corrections (list below) are wrong line citations, two steps the note leaves implicit
(side to move; why castling-fixed rooks are original rooks), and the missing record of the note's own
computational tests. The "covers" reading of `CountChess.hs`, which the note lists as informal, is now on firmer
ground: by code reading plus an exhaustive identity check (row C1), `count` = Σ over its candidate objects x of
m'(x), where m'(x) = e_minopp(cp_1, …, cp_8) (elementary symmetric polynomial of the numbers of consecutive opposing
pairs per file, e.p. pairs included). Hence every candidate with (F), (G) and O(x) ≥ minopp is counted at least
once, which is exactly the reading the proof uses. No counterexample in about 130 million checked plies, tree edges and tested moves
(COMPUTED, below).

## Verdict per step

| step | verdict | notes |
|---|---|---|
| Definition of opposing pair = Tromp's `mkOpps` | PASS | `Position.hs:12`: square 0 = a8; `mkOpps` scans `co <- [8+f,16+f..48+f]` = ranks 7→2 of file f and takes consecutive `('p',_):('P',_)` in that list = black pawn directly above a white pawn among the file's pawns. Same as proof.md. |
| C1. "covers" reading: (F), (G), (O) + structure | PASS (now code reading + COMPUTED) | Promotion counts enter `CountChess.hs` only at: `_armies` (`np1..np4`, `proms`, `p <- [0..np4]`, lines 19-27), `wpx`/`bpx` (67, 70), `maxuwp`/`maxubp` (78-79), guards (80-81), `minopp` (84). Nothing else in `count`, `_armies`, `armies`, `pawns`, `opps` uses them (`caps`, `space`, multipliers, `fp`, factorial products do not). The ranges `q ≤ 1+np0`, `r ≤ ur+np1`, `b ≤ 2+np2`, `n ≤ 2+np3`, `p ≤ np4` are equivalent to np1,…,np4 ≥ 0 and p ≤ np4, i.e. jointly to p + proms ≤ np0 = 8 − fixp: (F) is the only feasibility condition. `vi_pawns_identity.py`: a literal transcription of `pawns`/`opps`/`choose2` equals, for every (wp, bp, opp) (729 triples without e.p., 576 with e.p.), the direct sum over all pawn placements of e_opp(cp_f) computed by enumerating every file filling (3^6 per file; e.p. files with the fixed pawns and the two empty squares). 0 mismatches; with `Ranking.hs`'s e.p. tables 182 mismatches (sensitivity check, as C6 predicts). Since the piece-placement factor does not depend on the pawn placement, `count` = Σ_x m'(x). |
| e7882b7 e.p. tables list every consecutive pair on the two e.p. files | PASS | By hand: capturer's file (white pawn fixed on 5): pairs 76, 75, 65, 43, 42, 32; pushed pawn's file (black on 5, 6 and 7 empty): 54, 53, 52, 43, 42, 32; table tuples (dopp, dwp, dbp, ds, mul) match each (sandwich sizes and multiplicities 3 and 2 included). Confirmed by C1's identity and by `table_filtered = 0` in every run below (no consecutive pair on an e.p. file ever fell outside the tables). |
| minopp = (wp+W')+(bp+B')−8−c, incl. e.p. (fixp = 1) | PASS | With w̃p = wp − fixp, np = 8 − fixp: wpx = np − w̃p − W' = 8 − wp − W'; caps = 32 − men; minopp = max(0, fixp + w̃p − maxuwp) = max(0, wp + W' − (8 − bp − B') − c). The note drops the max(0,·), harmless since O ≥ 0. Checked numerically against the literal Tromp formula at every checked position of the runs marked (*) below: 0 mismatches. |
| Lemma 1 (R), (I) | PASS | (R): one file's indicator changes. (I): an insertion between the two members of an opposing pair forms a new pair with one of them; elsewhere the pair stays consecutive. |
| Lemma 1 cases 1-8 | PASS | Each case's pawn effect is right (castling and piece moves touch no pawn; pushes cross only empty squares; a pawn on its last rank is the top/bottom of its file's sequence and of the wrong colour to be the relevant member; capture-promotion victims stand on rank 8/1; pawn×pawn and e.p. touch two files). **Machine-checked exhaustively** (`vi_abstract.py`): every file pattern pair (729²) and every geometry, both colours; max decrease 0 for pushes, double pushes, promotions with and without capture, 1 for pawn×piece and piece×pawn, 2 for pawn×pawn and e.p.; never above the allowed amount. Every allowed amount is attained in real games (table below), so the per-ply bound cannot be sharpened case by case. |
| Lemma 2 (bookkeeping) | PASS | Also checked at every checked position: c = 32 − men and q = 16 − wp − bp − W − B (L2 column). |
| Theorem: F_true, O_true, G_true | PASS | G_true from O ≤ min(wp, bp) (distinct files, each with ≥ 1 pawn of each colour) and O ≥ minopp_raw: wp ≥ minopp_raw ⟺ maxuwp ≥ 0; bp ≥ minopp_raw ⟺ maxubp ≥ 0. |
| Corollary (monotonicity) | PASS | (F), (G), (O) are monotone in W', B' as stated; a lower bound valid for every game reaching x is ≤ the counts of the particular game used. |
| Tromp's material bound is valid | PASS, wording to add | Per side max(q−1,0)+max(r_u−(2−k_r),0)+max(b−2,0)+max(n−2,0), r_u = rooks not fixed by castling. Needs: a rook carrying a castling right is an original rook (D1: the right means that rook never moved; any other rook, the other original or a promoted one born on rank 8/1, must move to reach the corner). Then r_u contains ≤ 2 − k_r originals. Note r_u − (2 − k_r) = r − 2, so the term equals max(r−2,0) whatever the castling rights. Checked LB ≤ true count at every checked position: 0 violations. |
| Bishop-colour bound is valid | PASS | Each side starts with one light and one dark bishop (c1 dark, f1 light, c8 light, f8 dark); bishops keep their square colour; distinct promoted pieces come from distinct promotions. 0 violations of LB ≤ true count. |
| Side to move (not in the note) | GAP, closed | `CountChess.hs` counts White to move and doubles (line 159). A legal Black-to-move x is covered via its flip (vertical mirror + colour swap, turn/castling/e.p. mapped), which is injective, keeps O (a black-above-white pair maps to a black-above-white pair) and c, and swaps (wp, W) ↔ (bp, B); (F), (G), (O) are symmetric under that swap, and the bishop-colour bound is symmetric in light/dark (the flip swaps square colours). Lemma 1 is applied to x itself. My checker covers Black-to-move positions exactly this way. |
| Consequences (#legal ≤ 8727878…550 and ≤ 5277601…006) | PASS given the counts | The two totals are COMPUTED elsewhere (C6, C16; recounted by V-D/V-H); not recomputed here. Note also that `count` = Σ m'(x) (C1) makes the bound argument direct: N = 2·Σ_{WTM candidates} m'(x) ≥ #legal when m' ≥ 1 on every legal x and its flip. |
| "Computational tests (see README.md)" in proof.md | FAIL (record) | `experiments/019-condition-p/` contains only `proof.md` and `invariant_test.py`: no README.md, no raw output. proof.md cites README.md twice. Under AGENTS.md these results cannot be reported until their outputs are saved; my runs below stand in for them. |

## Corrections needed in proof.md
1. Line citations for `CountChess.hs` (e7882b7): `count` is lines 59-87 (not 54-77; 54-57 is `choose2`); `pawns`
   105-113 (not 102-108); `wpx` 67, `bpx` 70, `maxuwp`/`maxubp` 78-79, guards **80-81** (not 70-71), `minopp` 84,
   e.p. tables 89-104, `_armies` 13-28.
2. Add the side-to-move step (row above): Tromp counts White to move ×2; Black-to-move positions are covered through
   the colour flip, under which (F), (G), (O) and both promotion bounds are invariant.
3. Tromp's rook term: say why castling-fixed rooks are original (D1 historical rights), or note that the term equals
   max(r_total − 2, 0).
4. (F): note that the army ranges for q, r, b, n impose nothing beyond p + proms ≤ 8 − fixp.
5. "minopp = …": keep the max(0, ·) or say why dropping it is harmless (O ≥ 0).
6. The "Computational tests" section: save README + raw outputs of `invariant_test.py`, or cite this folder instead.
7. "What the proof does not cover", bullet 2: can be narrowed to "the algebraic reading of `count` (armies ×
   `pawns` × multinomial piece placement)", with the pawn-structure identity COMPUTED here (C1) and the totals
   re-derived independently by V-H.

## What remains unproven
- The step from the Haskell text to "count = Σ_x m'(x)" is a code reading (PROVEN by reading, not a formal
  verification of the Haskell program); its pawn-structure part is now an exhaustive COMPUTED identity, and its
  totals match V-H's independent recount (C16). The arithmetic of both totals is COMPUTED, not re-run here.
- Nothing else: Lemma 1, Lemma 2, Theorem and Corollary are complete proofs.

## Computational results (all COMPUTED here; 0 counterexamples everywhere)

Checks: **L1** per-ply decrease ≤ allowed; **L1g** O ≥ 8 − c − q; **L2** bookkeeping; **P** with the game's true
W, B through a literal re-implementation of `count` for that position (feasibility, both guards, O ≥ minopp and
m' ≥ 1 with the e7882b7 e.p. tables, Black to move via flip) plus consistency (m' ≥ 1) ⟺ (F ∧ G ∧ O ≥ minopp);
**LB** Tromp and bishop-colour bounds ≤ true counts, and position covered with each of them. O is computed by my own
upward scan of each file (`vi_core.py`), not by the lead's code.

| run | games / nodes | plies or edges checked | P checked at | violations (L1, L1g, L2, P, cons, LB) |
|---|---|---|---|---|
| (a) `capture` bias, seeds 1000000-1099999 | 100,000 games (80,767 with a promotion; max 13 per game) | 15,898,762 plies | every ply | 0, 0, 0, 0, 0, 0 |
| (b1) `allmoves` (e.p.-hunting bias; **every legal move** at every visited position tested for L1), seeds 3000000-3019999 (*) | 20,000 games | 3,205,777 plies + 74,269,907 tested moves | every ply | 0 |
| (b2) exhaustive tree, start position, depth 5 | all 5,072,212 edges (= Σ perft(1..5)) | 5,072,212 | after every capture, promotion or pawn move | 0 |
| (b3) exhaustive trees from 10 risky seeds (picked from games 4000000-4000599), depth 4 (3 if > 41 moves) (*) | 12,444,874 edges | 12,444,874 | after every capture, promotion or pawn move | 0 |
| (c) Tromp's proof-game corpus, `Texel.out.94903` + `.95544` (*) | 112,754 games (all replay; final FEN equal on all) | 19,367,147 plies | after every capture, promotion or pawn move, and at the end | 0 |
| C1 pawn identity (`vi_pawns_identity.py`) | 1,305 (wp, bp, opp) triples | — | — | 0 mismatches (cpr tables: 182, expected) |
| Lemma 1 abstract (`vi_abstract.py`) | all 729² file-pattern pairs × geometries | 1,198,854 cases | — | 0 |

(*) these runs also checked the minopp identity of row 4 (added after runs (a) and (b2) had started).

How hard the checks bite (they would catch an off-by-one in either inequality):

| quantity | (a) | (b1) | (b2) | (c) |
|---|---|---|---|---|
| e.p. captures played | 30,284 | 22,777 (+23,654 tested) | 258 | 576 |
| positions with a legal e.p. right (fixp = 1 case) | 58,930 | 22,783 | 5,506 | 411,612 |
| promotions played (push / capture; under-promotions incl.) | 206,807 / 50,364 | 70,957 / 25,385 (+354,528 / 177,364 tested) | 0 | 999,350 / 550 |
| pawn×pawn captures played with decrease exactly 2 | 181,126 | (max 2) | (max 2) | 377,365 |
| e.p. captures with decrease exactly 2 | 5,995 | (max 2) | (max 2) | 113 |
| positions with Lemma 1 tight, O = 8 − c − q, c > 0 | 373,043 | 102,969 | 42,231 | 4,522,398 |
| positions with P binding (minopp > 0) / tight (O = minopp > 0) | 2,488,353 / 1,442,407 | 431,478 / 322,549 | 2,924,049 / 2,850,562 | 2,638,460 / 2,503,310 |
| ... of which with an e.p. right and P tight | 17,188 | 9,568 | — | 132,424 |
| proof games ending with O = 8 − c − q exactly | — | — | — | 79,169 of 112,754 |

Max decrease per move type, identical in (a), (b1) (played and tested moves), (b2), (c): pushes, double pushes,
promotions (push or capture, under-promotions included), castling, piece moves, piece×piece: 0; pawn×piece and
piece×pawn: 1; pawn×pawn and e.p.: 2.

Seeds of (b3) (each reached by the listed random game; full UCI move lists in `raw/tree_seeds.json`):

| tag | FEN at the root | c | q | O | minopp (true W, B) | legal moves | depth |
|---|---|---|---|---|---|---|---|
| ep-game4000115-ply16 | `rnb2bnr/ppqp1k2/8/2p1pPpP/P5p1/2P2P2/1P1P4/RNBQKBNR w KQ g6 0 9` | 2 | 2 | 4 | 4 | 32 | 4 |
| ep-game4000273-ply21 | `rnbqkbnr/8/7p/ppP1P1p1/P1pPp1PP/8/4K3/RNBQ1BNR b kq d3 0 11` | 4 | 4 | 3 | 0 | 37 | 4 |
| ep-game4000017-ply22 | `r1b1k1nr/p4p1p/n2q4/1PpPp1p1/p7/N4pP1/2P3BP/R2QK1NR w KQkq c6 0 12` | 5 | 3 | 3 | 0 | 30 | 4 |
| prom-game4000160-ply22 | `r1bqkbnr/p3p1P1/n7/1pp2p1p/PP5P/2PpP3/3P2P1/RNBQKBNR w KQkq - 0 12` | 1 | 1 | 6 | 6 | 34 | 4 |
| prom-game4000003-ply22 | `rnb1kbnr/5qP1/8/pp1ppp1p/PpP1P1P1/7N/3PQ2P/RNB1KB1R w KQkq - 1 12` | 2 | 2 | 4 | 4 | 39 | 4 |
| prom-game4000103-ply16 | `rnbqkbnr/4P3/8/pppp1ppp/2P1P1PP/8/PP3P2/RNBQKBNR w KQkq - 0 9` | 1 | 1 | 6 | 6 | 49 | 3 |
| pxp-game4000158-ply20 | `rnbqkbn1/7r/8/1ppppppp/PpPPPPPP/8/3N4/RNBQKB1R w KQq - 0 11` | 1 | 1 | 6 | 6 | 34 | 4 |
| pxp-game4000058-ply18 | `rnbqkbnr/8/8/1ppppppp/PpPPPPPP/8/3B4/RN1QKBNR w KQkq - 0 10` | 1 | 1 | 6 | 6 | 37 | 4 |
| Ptight-game4000248-ply26 | `rn2kbnr/pP6/6p1/1pppppqp/1PP1PPPP/3P3R/8/RNBQKBN1 w Qkq - 1 14` | 1 | 0 | 7 | 7 | 46 | 3 |
| Ptight-game4000034-ply30 | `1n1qkbnr/3b3P/2r5/1pp1pppP/2pPPP2/1p5N/P7/RNBQKBR1 w Qk - 1 16` | 3 | 3 | 2 | 2 | 42 | 3 |

(b3) moved through 266 e.p. captures, 1,709,764 pawn×pawn captures (960,806 with decrease 2), 37,648 capture-promotions, 2,204 push-promotions; positions with an e.p. right 4,839; Lemma 1 tight at 1,192,462 nodes; P tight (O = minopp > 0) at 1,181,675 checked nodes.

## Commands (from this folder), seeds, outputs
```
python -I vi_pawns_identity.py                                              > raw/pawns_identity_output.txt
python -I vi_abstract.py                                                    > raw/abstract_output.txt
python -I vi_random.py capture 1000000 100000 10 raw/random_capture_100k.json > raw/random_capture_100k.log   # 1597 s
python -I vi_random.py allmoves 3000000 20000 10 raw/random_allmoves_20k.json > raw/random_allmoves_20k.log   # 654 s
python -I vi_tree.py start 2 raw/tree_start_depth5.json                     > raw/tree_start_depth5.log        # 1331 s
python -I vi_tree.py seeds 4000000 300 2 raw/tree_seeds.json                > raw/tree_seeds.log               # 1222 s
python -I vi_corpus.py 10 raw/corpus_proofgames.json ../../../external/ChessPositionRanking/Texel.out.94903 ../../../external/ChessPositionRanking/Texel.out.95544 > raw/corpus_proofgames.log   # 618 s
```
(`python` = `D:\tools\venv\Scripts\python.exe`.) Game g of `vi_random.py MODE FIRST N` uses `random.Random(FIRST+g)`
with MODE's move weights (`weights()`), so any game is replayable from its seed; every JSON keeps up to 20
counterexamples with seed, ply and UCI move list (there were none). The JSONs hold all counters (per-category
counts, max decreases, decrease histograms).

## Files
`vi_core.py` (O, move classification, promotion lower bounds, literal `count` coverage test `tromp_cover`),
`vi_random.py` (a, b1), `vi_tree.py` (b2, b3), `vi_corpus.py` (c), `vi_pawns_identity.py` (C1), `vi_abstract.py`
(exhaustive Lemma-1 cases); `raw/` outputs.

## Comparison with the lead's `invariant_test.py` (read after writing mine)
Same quantities in spirit, different code (theirs collects pawns top-down with `piece_at`; mine scans bitboards
upwards). Theirs checks P only at the end of each game and with the simplified totals formulas (no `fixp = 1` form,
no e.p. tables, no m', no lower-bound coverage); mine checks the literal Tromp form at every ply (or every
non-quiet ply), every legal move (b1), and exhaustive trees. Its outputs are not saved anywhere in the project.
