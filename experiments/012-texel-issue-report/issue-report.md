# Draft GitHub issue for peterosterlund2/texel (NOT SUBMITTED)

Session 3, 2026-12-03. Drafted for the project owner to review. Nothing has been posted anywhere.
Upstream check (`upstream_check.md` in this folder, spot-checked by the lead: the compare
`b1883f8...master` is `identical` and the repo has 8 issues in total, none related): neither problem
is reported, discussed or fixed upstream, and texel master is still b1883f8 (2026-09-26).

---

**Title:** `proofgame -f` stage 1 can reject legal positions (missing e.p. predecessor; assumed unforced capture)

**Body:**

`texelutil proofgame -f` (single pass, as used for stage 1 of `doc/numlegal.md`) marks two legal
positions `illegal:`. Built from b1883f8 (Windows, GCC 16.2.0, Release, POPCNT+CTZ, no AVX2).
`numlegal.md` relies on stage 1 never rejecting a legal position, so I thought you would want to know.
Measured on random positions, the effect looks negligible (see the last section).

### 1. En passant square missing in the rebuilt predecessor

Position (Black to move):
```
r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq - 0 1
```
`echo "<fen>" | texelutil proofgame -f` →
`illegal: No possible last move, all moves rejected`

A legal game reaching it (61 plies; every move checked with python-chess 1.11.2):
```
1. e4 f5 2. e5 Nf6 3. Nc3 Nd5 4. Nxd5 Nc6 5. Ne3 Nb8 6. Nxf5 Nc6 7. Nd4 Nb8 8. f4 Nc6 9. f5 Nb8
10. f6 Nc6 11. g4 Nb8 12. g5 Nc6 13. g6 Nb8 14. Ne6 Nc6 15. Nxd8 Nb8 16. Ne6 Nc6 17. Nxf8 Nb8
18. Ne6 Nc6 19. Nc5 Nb8 20. Na4 Nc6 21. Nb6 Nb8 22. Nxc8 Nc6 23. Nb6 Nb8 24. Nd5 Nc6 25. Nf4 Nb8
26. Ne6 Na6 27. Ke2 Nb8 28. Kd3 Na6 29. Kc4 Nc5 30. Kxc5 d5 31. f7+
```
Cause: the only possible last move is f6-f7+. Before it, Black had just played d7-d5 (from d6 the
pawn would have given check to the king on c5, and Black has made no captures), so the predecessor
has en passant square d6 (exd6 is legal there). `ProofGame::computeLastMoves`
(`lib/texelutillib/pg/proofgame.cpp:149` and `:180`) calls `RevMoveGen::genMoves(..., false)`, i.e.
`includeAllEpSquares = false`, so the predecessor is rebuilt without the e.p. square, that (different)
position is rejected, and with it the only last move. Passing `true` at both calls makes stage 1 return
`unknown:` for this position.

### 2. Unforced irreversible last move assumed

Position (Black to move, checkmated):
```
r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq - 0 1
```
`texelutil proofgame -f` → `illegal: No proof kernel forced: wxLB`

A legal game reaching it (79 plies; python-chess confirms every move):
```
1. e3 f5 2. e4 Nh6 3. e5 Ng4 4. e6 Nc6 5. b4 Nh6 6. Bb2 Ng4 7. Qf3 Nh6 8. Qa3 Ng4 9. Qa6 Nh6
10. Qb6 axb6 11. Bd4 Ng4 12. Bc5 bxc5 13. Bd3 c4 14. Nc3 cxd3 15. cxd3 b6 16. Nb5 Ba6 17. Na7 Nb8
18. Nc8 Bb7 19. g3 Na6 20. Nf3 Nc5 21. Nh4 Ne4 22. dxe4 Nh6 23. exf5 Ng4 24. Rg1 Bg2 25. f6 Bh1
26. Rg2 Nh6 27. f4 Ng4 28. f5 Nf2 29. g4 Nd3+ 30. Kd1 Nxb4 31. Ke1 Nxa2 32. g5 Nb4 33. Ra7 Nc6
34. g6 Ne5 35. Nf3 Ng4 36. Ng5 Nf2 37. Nf7 Nh3 38. Nh6 Ng5 39. Ng8 Nf7 40. exf7#
```
Cause: stage 1 (`lib/texelutillib/pg/proofgamefilter.cpp:279`) constructs `ProofGame` with
`useNonForcedIrreversible = true`. When several irreversible last moves remain and no quiet move is
valid, `computeLastMoves` (`proofgame.cpp:257-263`) keeps only the first one generated. Here it
assumes e6xf7 captured a queen (debug log line: `Only irreversible moves possible, assuming move:
e6f7 (Q, kq, -, 0)`); in the game it captured a knight. The assumed predecessor has no proof kernel, so the position is rejected. `doc/proofgame.md`
("Improving the success rate") describes this pick as a search heuristic, which is fine for finding
proof games, but in stage 1 it turns into an `illegal:` verdict. Passing `false` there makes stage 1
return `unknown:` for this position.

### Reproduction
```
printf '%s\n' "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq - 0 1" \
              "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq - 0 1" | texelutil -j 1 proofgame -f
```
Our output from the unmodified build: `repro_original_stage1.out` (debug log
`repro_original_stage1.debug.txt`). With both one-line changes (as environment switches in our patched
copy): `repro_patched_both_stage1.out`, both `unknown:`.

### Measured impact on the estimate (small)
- Current stage 1 rejects **0 of 112,754** positions that Tromp's 2M sample proved legal.
- With both changes, stage 1 still rejects **77,670 of 77,670** positions it rejected in that sample
  (the other 23 of the 77,693 illegal ones are hand-proved and stage 1 never rejected them), plus all
  of about 530 other rejections from our own samples.
- So in about 2,010,000 uniform draws from Tromp's ranking space, no legal position was lost to either
  problem. A zero-event 95% bound gives at most about 1.65e40 positions, i.e. at most 0.0034% of
  4.823692e44, or about 4% of the published 95% half-width. Point estimate 0.
- Not measured: whether either change slows stage 1, and whether `rndfen`'s own space (rather than
  Tromp's) contains such positions at a different rate.

Thanks for texel and the proof-game tools; they made all of this checkable.

---

## Notes for the project owner (not part of the issue)
- Evidence chain: `CLAIMS.md` C9, C10, C11 (all VERIFIED by V-E in session 2b); replays
  `experiments/008-texel-false-rejections/raw/replay_witnesses_output.txt`; patch
  `experiments/008…/texel_session2b_v3.patch` (switches `TEXEL_PATCH_EP`, `TEXEL_PATCH_NFI`).
- Re-run in session 3 (this folder): `witnesses.fen`, `repro_original_stage1.out`,
  `repro_patched_both_stage1.out`, commands as above with `D:\tools\builds\texel\texelutil.exe` and
  `D:\tools\builds\texel-patched\texelutil.exe` (`TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1`).
- The SAN above is copied from the 008 README, where the games were replayed move by move.
- Consider also mentioning C12's untested "no matching offset" skip (`proofkernel.cpp:737`) only after
  it is tested; it is not included here.
