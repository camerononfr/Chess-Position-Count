# Experiment 024: Session 6 spot checks of session 5 (Gemini), tasks 1(a)-1(d)

Lead: Claude (session 6). Everything here was run in this session; raw outputs are in this folder.

## 1(a) Stage-2 fix: can stage 2 without `TEXEL_PATCH_NFI` produce false results?

**Where texel's stage 2 can say `illegal:`** (read in `D:\tools\src\texel-patched\lib\texelutillib\pg\proofgamefilter.cpp`):
`illegal:` is set only in `computeExtProofKernel` (lines 262-332: "Other", "No proof kernel", "No extended proof
kernel", or a `ChessError` message). `computePath` and `computeProofGame` never set it (`Line::getStatus`, line 1052:
ILLEGAL only if the token exists). `computeExtProofKernel` runs on a line whose status is INITIAL, i.e. a bare FEN, or
any line under `-retry` (which erases the kernel/path/status tokens, lines 134-141, but not an ILLEGAL token). So:
- In the session-4 pipeline, stage 2 received stage 1's `unknown: kernel: … extKernel: …` lines (status KERNEL) and
  never re-ran `computeExtProofKernel`: no stage-2 `illegal:` could appear, but the NFI kernel leaked into stage 2
  (C23's root cause).
- With session 5's recipe (bare FENs, `TEXEL_PATCH_NFI` unset), stage 2 re-runs `computeExtProofKernel` with
  `useNonForcedIrreversible = true` (line 279 of the patched file reads the switch): the C10 bug is active, and texel
  can call a legal position `illegal:`. Demonstrated here: the C10 witness (legal, 103-ply game) gets
  `illegal: No proof kernel forced: wxLB` in every stage-2 pass (`../025-stage2-fix/test_stage2_paths_output.txt`).

**Did the code enforce the two rules before this session?**
- "legal counts only with a replayed proof game": **yes**. `estimate.py` counts `legal` only if
  `replay[fen4] == True`; `pipeline.py` phase 5 replays every `legal:` line from the start position in python-chess and
  compares the 4-field FEN with D1 e.p. (`fen(en_passant='legal')`). Results are keyed by the 4-field FEN, and
  `s2_task` keeps a pass file only if its FENs match the input line by line, so a proof cannot be attributed to another
  position.
- "a stage-2 `illegal:` is never trusted": **no**. Session 5 stated the rule but changed no code. In the committed
  session-4 code, `estimate.py` counted a stage-2 `illegal` as illegal, `s2_task` kept `illegal` lines after a failed
  run, and phase 4 treated `illegal` as settled (no retry). Session 5's recipe applied by only changing the environment
  would therefore have counted C10-type false rejections as illegal: a downward bias.

**Now (session 6, `experiments/018-big-run/pipeline.py`, `estimate.py`, `retro.py`)** the rule is enforced in three
places: `s2_task` rewrites every stage-2 `illegal:` to `unknown: info: untrusted-stage2-illegal <texel's reason>` and
asserts that no stage-2 line is `illegal`; `main` asserts it again before writing `results/s2_results.txt`; and
`estimate.py` counts anything that is not a replayed `legal` (including an `illegal` given to it from elsewhere) as
unknown. Phase 4 (retries) replaces a line only by a `legal:` line; the new phase 4b (one-ply predecessor fallback)
produces only `legal:` lines, which phase 5 replays like any other. Stage 1 is unchanged (EP=1, NFI=1; its `illegal:`
verdicts are trusted as before, C11/C12). Tested: `../025-stage2-fix/` (targeted test, smoke, crash, dry run).

**Found later by the reviewer V-M** (`../007-spotchecks/M-session6-stage2-fix/REPORT.md`, finding 2): the replay itself
had a hole since session 4: python-chess's `parse_san`/`push_san` accept `--`, `Z0`, `0000`, `@@@@` as a null move, so a
"proof" containing one would replay as OK. texel never printed such a token (none in the pilot's 2,827 proofs, the dry
run's 276, session 5's 23, or the 3-man proof file), so no past result is affected; both replays now reject null moves.

**Conclusion (1a)**: with the session-6 code, stage 2 without NFI can make a candidate count as legal (only through a
replayed proof game) or leave it unknown (bounded both ways in the interval); it can never make a candidate count as
illegal. The only effect of a wrong texel verdict in stage 2 is a wider interval, never a biased one.

## 1(b) Position #13's illegality proof (`experiments/022-pilot-unknowns/pos13_illegality_proof.md`)

Read line by line against the board. Every step checks out; I found no gap. Details:
- Material (§1): White 15 men (K, Q×3, R×2, B d6 dark + e4 light, N×3, P a4 f5 g5 g2), Black 13 (k, q×2, r, b g8 light +
  h3 light + e7 dark, n, p a7 d7 e3 f6 g4). So c_B = 1, c_W = 3, W ≥ 3, B ≥ 2, (W,q_w) ∈ {(3,1),(4,0)},
  (B,q_b) ∈ {(2,1),(3,0)}. Correct.
- §2: Pg2, pa7, pd7 never moved (a pawn on its own second rank never moved). The h3 bishop entered h3 along h3-g4-f5-e6
  (g2 is always occupied; d7 always occupied, so it came from g4, f5 or e6); at its last arrival t_B, g4 was free, and the
  final g4 pawn arrives once and stays, so t_B < t_g4. Correct.
- §3 (potential on a file subset S): for one capture the drop is at most [capturer is a pawn leaving a file of S] +
  [victim is a pawn on a file of S]; promotions remove a top/bottom pawn and change nothing; e.p. changes only the two
  files involved. This is C19's Lemma 1 per file, summed over S. Correct.
- Claim 4.1 (the time cycle under configuration (*)): t_{h3→h2} < t_B (h3 is occupied from t_B on); the white h-pawn
  must leave the h-file before the black h-pawn passes it (t_{h2} < t_{h3→h2}); at t_{h2} the black g-pawn must already
  be below rank r ≤ 5 and it never goes below g4, so r = 5 and it is on g4 (t_{g4} < t_{h2}). Cycle. Correct.
- Case split: (i) fails / (i) holds and (ii) fails / (i), (ii) hold and (iii) fails is exhaustive. I re-derived Case B's
  subcases independently: listing every (origin of Pg5, origin of Pf5) with at most 3 White captures and h2→g5-with-one-
  capture excluded gives exactly the proof's B1 (two pairs), B2, B3, B4 (two pairs); extra-capture variants all need ≥ 4
  captures. Each subcase's bound is correct (B2, B3: Δ_bcd ≤ 2 < 3; B4: Δ_bcdh ≤ 3 < 4; B1: the two remaining
  captures would each have to drop O_bcdh by 2, i.e. be pawn-takes-pawn between adjacent files of S'' = {b,c,d,h}, which
  never touches h, so O_h stays 1). Cases A and C1/C2 bounds are correct.
- Presentation only (no logical effect): Case A's "could Black's h→g capture have taken a White pawn from {b..e}?" is
  irrelevant (that capture contributes 0 whatever the victim's origin); B4's parenthetical about h7 is muddled but the
  bound does not depend on it; in B1, "Can a pawn on g capture a pawn on h? Neither Pg2 nor pg4 ever leaves g!" does not
  answer its own question, but any capture involving the h-file has its other file g ∉ S'', so contributes ≤ 1, which is
  all the argument needs.

**Trying to break it (positive controls, `pos13_controls/`)**: the proof says the pawn structure alone is consistent
(42 pawn histories survive every budget, all of configuration (*)) and that the h3 bishop is the only obstruction. If
the pawn analysis over-constrained, a modified position could also be unprovable. I moved the h3 bishop to three other
light squares (e2, f1, d1) and ran texel stage 2 (bare FEN, EP=1, no NFI, 600 s): **all three are legal**, proofs of
150, 142, 154 plies replayed in python-chess, and each realises exactly configuration (*): g7→g5→g4, h2→h4×g5, and
h7→…→h1=Q, with g4 reached before h×g5 and h7 passing h3 after it (`replay_controls_output.txt`). The original
position stays unknown in the same run. So the case analysis does not over-prune, and the bishop is exactly the
obstruction the proof uses. **Verdict: no break found; the proof stands** (PROVEN, as in C23, already verified by V-K1).

## 1(c) C24 (D1(3) = 3,888,250)

**Own code** (`c24_cells.py`; python-chess as move generator; my own predecessor generator `../018-big-run/retro.py`;
none of session 5's or V-K2's code): for 4 of the 10 no-castling cells, KB(white) vs K, KN(black) vs K, KP(white) vs K,
KR(white) vs K, both sides to move (1,577,132 positions), I enumerated the static universe, took the forward closure
from session 5's seeds (each seed's proof game replayed here), classified every position outside it by its one-ply
predecessors, certified the rest with session 5's proof games (replayed here: 134 games) or with a promotion from a
reachable KP position (my own KP-cell result), and checked 2-ply unreachability directly. **All four cells match the
C24 table in every entry** (static, 1-ply unreachable, 2-ply unreachable, reachable, both sides to move), with zero
unsettled positions (`c24_KBw.out.txt`, `c24_KNb.out.txt`, `c24_KPw.out.txt`, `c24_KRw.out.txt`; lists in
`c24_*_lists.json`). One bug of mine found on the way: my first run ignored promotions into the KB/KR cells and left
642 + 2 positions "unsettled"; adding promotion predecessors settled all of them as reachable, as in C24.

**Completeness of my predecessor generator** (`retro_completeness.py`, output `retro_completeness_output.txt`): on every
ply of random legal games biased to captures, promotions, e.p. and castling, the true predecessor (Y, move) was always
among `retro.predecessors(P)`, and every returned predecessor really leads to P. **RESULT: PASS**: 600 games, 62,542
transitions (45,885 quiet, 15,740 captures, 481 e.p., 151 castling, 260 promotions, 25 capture-promotions; 708 with an
unused e.p. square in Y; 2,026 that removed castling rights), 7,621,276 returned predecessors checked, 0 failures.
(A first run with 1,500 games was stopped after 200 games, 0 failures, to keep the timed dry run free of load.)
Note (after V-M's null-move finding, `../007-spotchecks/M-session6-stage2-fix/`): my cell check replays session 5's
games with `parse_uci`, which would accept `0000` as a null move; the proof file contains no such token (checked: 0).

**Hand checks of three of the 344 newly found unreachables** (also confirmed by my generator: 0 predecessors, resp. 5
predecessors each with 0 predecessors):
1. Edge-blocked bishop check `8/8/8/8/8/1k6/B7/1K6 b - -` (Ba2, Kb1 vs kb3, Black to move, in check from the adjacent
   bishop). White's last move cannot have been the bishop's: its only lines into a2 run through b1 (own king, which
   stood there before the move too) and b3 (the black king); a2 is not a promotion square. Any other White move cannot
   create an adjacent bishop check (nothing can be uncovered between adjacent squares). No last move: unreachable.
2. Opponent-king corner retro-stalemate, KNK `8/8/8/8/8/8/N7/k1K5 w - -` (Na2, Kc1 vs ka1, White to move; Black is not in
   check). Black's last move was a king move to a1, from a2 (occupied by the knight, which did not move), b1 or b2 (both
   adjacent to Kc1, so the position before would have adjacent kings), with or without a capture on a1. No last move.
3. Two-ply KBK `8/8/8/8/8/8/2K5/kB6 w - -` (Kc2, Bb1 vs ka1, White to move). Black's last move: Ka2→a1 (b2 is adjacent
   to Kc2), possibly capturing a white Q/R/B/N on a1: 5 predecessors, each with the black king on a2 in check from the
   adjacent Bb1 and White having just moved. As in (1), Bb1 cannot have just moved (its lines run through a2 and c2,
   both occupied by kings; b1 is not a White promotion square) and no other move uncovers an adjacent check. So none of
   the 5 has a predecessor: unreachable in 2 plies.

**Verdict (1c)**: no discrepancy. C24 stands; my recomputation of 4 of its 10 no-castling cells (41% of the
no-castling positions) is a COMPUTED corroboration, not a re-verification of the whole count (the KQ, KN(white),
KB(black), KR(black), KP(black) cells and the castling part were not recomputed here).

## 1(d) C19's cross-model review (session 5, `experiments/021-c19-independent-review/`): step by step, or only a search?

**Both.** The review was done by the session-5 lead (Gemini), not by a subagent. Its README has a section "Step-by-step
adversarial check of proof.md" that follows `experiments/019-condition-p/proof.md` in order: the definition of an
opposing pair against `Chess/Position.hs:117-120`; all 8 move cases of Lemma 1 one by one (with the promotion and e.p.
cases spelled out); Lemma 2 and the theorem's three conditions; the corollary (valid lower bounds, rook and bishop
terms); the side-to-move flip; and the bridge to `CountChess.hs` / `count_bc.py` (array bounds, e.p. tables). It also
found one editorial point (lines 106/119 drop `max(0,·)`). Parts of that walk-through are machine-checked: the per-file
facts (R), (I), the equivalence "consecutive pair ⇔ some black pawn above some white pawn", and the promotion cases over
all 729 single-file pawn patterns; the e.p. tables over all 6,561 joint patterns; the army bounds over 1,195,447
summaries. Separately it ran a counterexample search (10,600 games, 1.26M plies; in the adversarial policy every legal
move is checked against Lemma 1's per-ply bound; `c19_adversarial_audit.py` lines 557-579 and 641-656).
**Limits I record**: the step-by-step part is prose (it restates each step and says why it holds; it adds no new
argument where the proof is already explicit); the "covers" reading of `CountChess.hs` lines 59-87 (that conditions
(F), (G), (O) are exactly when a position is counted) was checked by reading only, as proof.md itself says, and the
review's code-bridge item covers bounds and e.p. tables rather than that equivalence. C19's VERIFIED status rests on
V-I (session 4, a subagent); the session-5 review adds a cross-model step-by-step reading plus a fresh search.

## Files
- `c24_cells.py`, `c24_{KBw,KNb,KPw,KRw}.out.txt`, `c24_*_lists.json` (1c)
- `retro_completeness.py`, `retro_completeness_output.txt` (1c, generator completeness)
- `pos13_controls/` (`run_controls.sh`, `replay_controls.py`, `replay_controls_output.txt`, texel outputs) (1b)
- Commands: `D:\tools\venv\Scripts\python.exe -I c24_cells.py <cell>` (KPw first: the KB/KR cells read its reachable
  set from `D:\tools\tmp\s6\c24_KPw_reach.txt`); `python -I retro_completeness.py 600 20261206`;
  `bash pos13_controls/run_controls.sh` then `python -I replay_controls.py` (in `pos13_controls/`).
- Environment: Windows 11, python-chess 1.11.2 in `D:\tools\venv`, texel-patched b1883f8 + session-2b patch v3.
