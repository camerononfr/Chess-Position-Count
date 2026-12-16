# Experiment 008: Can texel's stage-1 filter reject legal positions, and does it bias 4.823692e44?

Session 2b (2026-12-03, Claude). Finishes session-2 task 4 (audit of texel stage-1 soundness caveats).

## Why this matters
Österlund's estimate (`external/texel/doc/numlegal.md`) has two stages. Stage 1 runs
`texelutil -j 16 proofgame -f` (one pass, no `-o`) on 6.05e7 `rndfen` positions and throws away
every position marked `illegal:`; only the 6,030,640 `unknown:` ones go on to stage 2. The estimator
assumes stage 1 never throws away a legal position ("`S_sample` contains the same legal positions as
`S_n1_candidates`"). Any legal position stage 1 wrongly rejects makes the estimate too low by one
position's worth of weight. Stage 2 (`-f -o` on 100k candidates) produced no `illegal:` verdicts
(99,346 legal + 654 unknown, then 17 manual illegality proofs), so only stage 1 matters.

## Findings

### F1. Two real soundness bugs (PROVEN by verified counterexamples; code reading)
Both live in `ProofGame::computeLastMoves` (`lib/texelutillib/pg/proofgame.cpp:139-269`), which
stage 1 calls through `ProofGameFilter::computeExtProofKernel`
(`lib/texelutillib/pg/proofgamefilter.cpp:279`: `ProofGame pg(..., true, {}, true, log)`).

1. **En passant predecessor not generated** (`proofgame.cpp:149` and `:180`,
   `RevMoveGen::genMoves(..., false)`). With `includeAllEpSquares = false`, the reverse move
   generator (`revmovegen.cpp:134-176`) builds the position *before* the last move without an en
   passant square, unless the last move itself was an en passant capture. If the move before that was
   a double pawn push that left a legal en passant capture, the rebuilt predecessor is the wrong
   position; texel then proves *that* position illegal and rejects the last move.
   - Witness (61 plies, from session 2's `005-texel-soundness-audit/verify_soundness_bugs.py`):
     `1. e4 f5 2. e5 Nf6 3. Nc3 Nd5 4. Nxd5 Nc6 5. Ne3 Nb8 6. Nxf5 Nc6 7. Nd4 Nb8 8. f4 Nc6 9. f5 Nb8
     10. f6 Nc6 11. g4 Nb8 12. g5 Nc6 13. g6 Nb8 14. Ne6 Nc6 15. Nxd8 Nb8 16. Ne6 Nc6 17. Nxf8 Nb8
     18. Ne6 Nc6 19. Nc5 Nb8 20. Na4 Nc6 21. Nb6 Nb8 22. Nxc8 Nc6 23. Nb6 Nb8 24. Nd5 Nc6 25. Nf4 Nb8
     26. Ne6 Na6 27. Ke2 Nb8 28. Kd3 Na6 29. Kc4 Nc5 30. Kxc5 d5 31. f7+`
     → `r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -`.
     python-chess 1.11.2 replays every move as legal (`replay_witnesses.py`,
     `raw/replay_witnesses_output.txt`). texelutil stage 1: `illegal: No possible last move, all moves
     rejected`. Its log shows the only candidate last move `f6f7` "rejected by recursive proof game
     search": the predecessor was built without the d6 en passant square. Black has made no captures
     (White still has all 16 men), so Black's d-pawn reached d5 straight down the d-file; from d6 it
     would have checked the king on c5, so the move was `d7-d5`, which leaves EP d6 (exd6 is legal).
2. **Unforced capture assumed** (`proofgamefilter.cpp:279` passes `useNonForcedIrreversible = true`;
   used at `proofgame.cpp:257-263`). When two or more irreversible last moves remain and none is a
   valid quiet move, texel *assumes* the first one in generation order and continues. If that guess
   is wrong, the position is rejected.
   - Witness (79 plies): `1. e3 f5 2. e4 Nh6 3. e5 Ng4 4. e6 Nc6 5. b4 Nh6 6. Bb2 Ng4 7. Qf3 Nh6
     8. Qa3 Ng4 9. Qa6 Nh6 10. Qb6 axb6 11. Bd4 Ng4 12. Bc5 bxc5 13. Bd3 c4 14. Nc3 cxd3 15. cxd3 b6
     16. Nb5 Ba6 17. Na7 Nb8 18. Nc8 Bb7 19. g3 Na6 20. Nf3 Nc5 21. Nh4 Ne4 22. dxe4 Nh6 23. exf5 Ng4
     24. Rg1 Bg2 25. f6 Bh1 26. Rg2 Nh6 27. f4 Ng4 28. f5 Nf2 29. g4 Nd3+ 30. Kd1 Nxb4 31. Ke1 Nxa2
     32. g5 Nb4 33. Ra7 Nc6 34. g6 Ne5 35. Nf3 Ng4 36. Ng5 Nf2 37. Nf7 Nh3 38. Nh6 Ng5 39. Ng8 Nf7
     40. exf7#` → `r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -` (checkmate).
     python-chess: all moves legal. texelutil stage 1: `illegal: No proof kernel forced: wxLB`. Its
     log shows it assumed the last move was `exf7` capturing a **queen**; the game's last move captured
     a **knight**.

### F2. A patched copy confirms the root causes (COMPUTED)
`texel_session2b.patch` (applied to a copy in `D:\tools\src\texel-patched`, `external/` untouched;
superseded by `texel_session2b_v3.patch`, which adds the F5 switches) adds two environment switches: `TEXEL_PATCH_EP` (pass `true` for `includeAllEpSquares` at
`proofgame.cpp:149,180`) and `TEXEL_PATCH_NFI` (pass `false` for `useNonForcedIrreversible` at
`proofgamefilter.cpp:279`). With neither switch the patched binary gives the original verdicts. A
switch is on whenever the variable exists, whatever its value.

| Binary / switches | EP witness | NFI witness |
|---|---|---|
| original | illegal (all moves rejected) | illegal (No proof kernel) |
| patched, no switch | illegal | illegal |
| `TEXEL_PATCH_EP` | **unknown** | illegal |
| `TEXEL_PATCH_NFI` | illegal | **unknown** |
| both | **unknown** | **unknown** |

### F3. How often does it happen? Never, in about 2 million random positions (COMPUTED)
Tromp's 2M sample (`Texel.out.94903` + `Texel.out.95544`): 190,447 positions survive `Legality.hs`;
texel proved 112,754 legal and called 77,693 illegal.
- Original texelutil stage 1 on all **112,754 proven-legal** positions: **112,754 `unknown:`,
  0 `illegal:`** (13 min 49 s, `-j 5`). So no regression: current stage 1 rejects none of them.
- Patched stage 1 (both switches) on all **77,693 texel-illegal** positions: 77,670 still `illegal:`;
  the other 23 are exactly Tromp's 23 `illegal: manual` positions (hand-proved illegal), which the
  *original* stage 1 also leaves `unknown:` (`raw/flipped23.orig.out`). So fixing both bugs releases
  **0** of the positions texel rejected.
- Session 2's other texel rejections are also unaffected: the 234 omitted-slice (ΔU) positions
  (`004`) and the 29 pilot positions (`002`) are all still `illegal:` at stage 1 with both switches
  (`raw/delta_illegal234.*.out`, `raw/pilot_illegal29.*.out`).

### F4. Bound on the bias of 4.823692e44 (ESTIMATED)
Let R be the legal positions stage 1 rejects because of either bug. Zero members of R appeared in
2,000,000 uniform draws from Tromp's space (size N = 8.7267e45; a position occupies m ≥ 1 draws) and
in 10,000 uniform draws from the omitted slice ΔU (size 1.1654e42). Exact zero-event binomial bounds,
1 − α^(1/n) per part, with α = 0.025 for each part so the total is a joint 95% bound (`bias_bound.py`,
`raw/bias_bound_output.txt`):

- Tromp-space part ≤ 1.61e40, ΔU part ≤ 4.3e38, so **|R| ≤ 1.65e40 at 95% confidence**: at most
  **0.0034%** of 4.823692e44, or **4.3%** of Österlund's 95% half-width (3.87e41).
- (The script also prints 1.34e40, the sum of two separate one-sided 95% bounds; that sum is *not* a
  95% bound on |R|. Use 1.65e40.)

Point estimate of the bias: 0. **Conclusion: the two bugs exist, but at 95% confidence and under the
assumptions below they lower Österlund's estimate by at most about 4% of its own error bar.** For
Tromp's 2022 estimates only the Tromp-space part is relevant, and his verdicts came from a 2022 texel
build run with `-o`, so this measurement (current build, stage 1 only) speaks to his numbers only
indirectly.

### F5. The third caveat (non-unique promotion counts): harmless in the goal test (PROVEN), never seen in move generation (COMPUTED)
`PawnColumn::computeGoalData` (`proofkernel.cpp:330-390`) considers each way ("offset") the goal pawns
of a file can sit inside the file's current pawns, and counts the white pawns above them (`wp`, they
can promote) and the black pawns below them (`bp`). It keeps the offset with the largest `wp + bp`; if
another offset beats it for one colour (a **tied** file, e.g. pawns B,W,B,W bottom to top with goal
pawns B,W: one offset gives White a promotion, the other gives Black one), it stores `nProm = -1`.
Two places read that value: `isGoal` (`:512`) refuses any tied file, and `genMoves` (`:737`) skips
"pawn takes a piece that promoted on this file" while that file is tied. Experiments (all switches
in `texel_session2b_v3.patch`, off by default; raw data in `raw/c12/`):

1. **A deliberately generous switch** `TEXEL_PATCH_PROM` gives a tied file each colour's best count
   at once (`max` over offsets) in both places. With the C9/C10 fixes it releases **222** of the
   77,670 texel-illegal positions of Tromp's sample at stage 1 (`raw/c12/tromp_illegal.all3.out.gz`,
   `prom222.fen`). Worst case, if all 222 were legal: +9.4e41 (0.19% of 4.823692e44, 2.4x Österlund's
   half-width), so this needed settling. A full proof search (`-f -o`) on them found **0 legal** in
   16 passes (49 min; texel gave up on 198, 24 still searching; `prom222.fullsearch_*`) and was stopped
   once step 3 showed the 222 are artefacts of the generous switch.
2. **Which place matters**: `max` only in the goal test (`TEXEL_PATCH_PROM_GOAL`) releases all 222;
   `max` only in move generation (`TEXEL_PATCH_PROM_GEN`) releases **0** (`prom222.v3_*.out`).
3. **The exact goal test** (`TEXEL_PATCH_PROM_EXACT`) tries every matching offset of a tied file in
   turn, which is what texel already does when one offset dominates. It releases **0** of the 222, also
   with `PROM_GEN` (`prom222.exact*.out`). Counters (`TEXEL_PATCH_PROM_STATS`,
   `prom_stats_summary.txt`): over 462,970 goal tests that met a tied file (the 222, plus 1,000 legal
   and 1,000 illegal positions from Tromp's sample), `max` accepted 45,404 and the exact test **0**.
4. **Why (PROVEN, code reading)**. (a) If an offset `o` makes a file *complete* (every surplus pawn
   can promote: all pawns below the window black, all above it white), it dominates every other
   offset: another matching offset `o' < o` with more white promotions would need the white run from
   the top to reach into window `o`; since both windows show the same colour pattern, this forces the
   pattern to be all black, a contradiction; `o' > o` is symmetric. So a tied file is never complete.
   (b) The goal test runs at leaves, where every capture has been made (`remainingMoves = 0`; it
   counts all surplus material, `:106-114`; all five capture generators require the captured side to
   have captures left, and the dead-bishop captures that `initSearch1` makes without that check are
   followed by `goalPossible()`, which rejects any negative count before `search(0)`; V-G noted that
   the `findAll()` debug path skips that call, so the proof covers stage 1, not that debug command). Each side's material then equals the goal's, so for each colour: promotions
   needed >= missing pieces = surplus pawns = sum over files of surplus pawns >= sum over files of
   promotions available. The test needs available >= needed, so every file must promote all its
   surplus pawns, i.e. be complete at the chosen offset. By (a) a tied file never can. **So texel's
   `-1` in the goal test never discards anything an exact test would keep; the 222 were released only
   because `max` lets a tied file promote for both colours at once.**
5. **Move generation** is not covered by that proof. Empirically, a binary with **all four fixes on**
   (`TEXEL_PATCH_EP`, `_NFI`, `_PROM_EXACT`, `_PROM_GEN`: the C9/C10 fixes, the exact goal test and
   permissive move generation) still rejects 77,670 of the 77,693 texel-illegal positions of Tromp's
   sample at stage 1; the other 23 are exactly Tromp's 23 manual positions, as in F3 (3 min 57 s,
   `-j 6`, `raw/c12/tromp_illegal.fixall.out.gz`). That output is byte-identical (after CR stripping)
   to the C9/C10-only run of F3. It also still rejects all 234 ΔU, 29 pilot and 268 10k-pilot texel
   rejections (`raw/c12/*.fixall.out`). (An earlier inference from the 222 alone, assuming releases
   grow monotonically with a looser kernel, was dropped: V-G showed `computeLastMoves` also uses the
   kernel, so a looser kernel can change which last move is forced. The direct run replaces it.)
   Not tested by any switch: `:737` also skips files whose current pawns cannot hold the goal pawns at
   all (`nProm = -1` for "no matching offset", 243,728 table entries). That is outside the tied case.
   So the zero-event bound of F4 covers it as well: **C9, C10 and the move-generation side of this
   caveat together lower 4.823692e44 by at most 1.65e40 at 95% confidence** (point estimate 0).

## What this does NOT cover (honest limits)
- **Other causes.** The released-by-patch test only detects false rejections caused by these two
  bugs. A legal position that both Tromp's texel and the current texel reject for some *other*
  reason would sit undetected in Tromp's illegal set. The third known caveat was handled separately
  (F5): proven harmless in the goal test; its move-generation side is covered only by the F4-style
  zero-event bound, not by proof. The related "no matching offset" skip at `:737` is untested.
- **Assumptions (not verified here):** (i) Tromp's `Legality.hs` pre-filter (2M → 190,447) is sound;
  (ii) our `classifier.mjs`, which removed 9,677 of the 10,000 ΔU draws in experiment 004, is sound;
  (iii) coverage: every legal position has at least one urposition in Tromp's space or in ΔU (i.e.
  `CountChess.hs` at e7882b7 counts a superset of legal positions — Tromp's construction, not
  re-proved by us).
- **Version:** F3 measured the current build (b1883f8). The bound applies to Österlund's run only if
  the build he used gives the same stage-1 verdicts. `numlegal.md` gives no build commit.
  `proofgame.cpp` and `proofgamefilter.cpp` last changed in commit 89dc7da (2026-09-01), 18–19 days
  before the document (GitHub history read by a subagent; our clone is shallow). Both flags date from
  2021–2022, so any version he could have used had both bugs.
- **Distribution:** frequencies were measured on Tromp's sample, not on `rndfen` output. Both sample
  legal positions uniformly (Tromp's with 1/m weights), so the bound on |R| applies to either.

## Reproduce
```bash
# build the patched copy (out of tree; external/ untouched)
cp -r external/texel D:/tools/src/texel-patched   # then: patch -p0 < texel_session2b.patch (paths in the diff header)
cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DUSE_POPCNT=ON -DUSE_CTZ=ON D:/tools/src/texel-patched  # in D:/tools/builds/texel-patched
ninja texelutil
# inputs: FEN fields 1-6 of the legal:/illegal: lines of Texel.out.94903 + Texel.out.95544 (awk '$7=="legal:"' ...)
texelutil.exe -j 5 proofgame -f < tromp_legal.fen > tromp_legal.orig.out                      # original binary
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 texelutil.exe -j 5 proofgame -f < tromp_illegal.fen > tromp_illegal.both.out  # patched
python -I compare_runs.py <workdir> external/ChessPositionRanking
python -I bias_bound.py
# F5 (patched binary built from texel_session2b_v3.patch); inputs/outputs in raw/c12/
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM=1 texelutil.exe -j 6 proofgame -f < tromp_illegal.fen > tromp_illegal.all3.out   # 222 not illegal -> prom222.fen
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_GOAL=1 texelutil.exe -j 6 proofgame -f < prom222.fen > prom222.v3_goal.out      # likewise _PROM_GEN, none
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_STATS=1 texelutil.exe -j 6 proofgame -f < prom222.fen > prom222.exact_stats.out 2> prom222.exact_stats.err
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_GEN=1 texelutil.exe -j 6 proofgame -f < tromp_illegal.fen > tromp_illegal.fixall.out
```
Raw outputs: `raw/tromp_legal.orig.out.gz`, `raw/tromp_illegal.both.out.gz` (SHA-256 of inputs,
outputs and both binaries in `raw/sha256.txt`). Environment: Windows 11, i5-12400F, GCC 16.2.0
(WinLibs), CMake 4.4.4, Ninja 1.13.2, texel b1883f8, python-chess 1.11.2.

Also here: `raw/texelutiltest.log` — texel's own test suite (original build): 59/60 pass; all 31
ProofGameTest, 11 ProofKernelTest and 4 RevMoveGenTest tests pass. The one failure,
`BookBuildTest.testSelector`, shells out to Unix commands in `/tmp/booktest` and cannot run on Windows.

## Verification
Independently re-checked by a subagent that did not produce these results
(`experiments/007-spotchecks/E-texel-audit/`): witness replays, stage-1 verdicts and logs, root-cause
reading, patch diff and switch table, the F3 recount (plus fresh re-runs of 3,000 + 3,000 positions,
seed 20261203, matching line for line), and the bound arithmetic all PASS. Its corrections to the
wording of F1/F4 and the limits list are applied above.

F5 was independently re-checked by V-G (`experiments/007-spotchecks/G-c12-promotion/`): the proof
read against the original source (PASS, with the `initSearch1` point added above); its own Python
enumeration of `computeGoalData` (260,100 entries, 192 tied, 48 per mask, none tied and complete);
the patch reviewed (`isGoalExact2` matches `isGoal` except on tied files); re-runs byte-identical
(300 own lines original vs no-switch; EXACT+STATS 458,192 / 45,089 / 0 and 222/222 illegal; GOAL-only
releases 222, GEN-only 0); 200,000 synthetic leaves, 0 counterexamples, with a positive control
(one capture pending: 7,377); its own GEN+EXACT run on all 77,693 is byte-identical to the
C9/C10-only run. Its corrections (monotonicity, `initSearch1`, the untested no-match skip) are applied.

