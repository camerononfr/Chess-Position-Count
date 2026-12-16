# Decisions & Conventions

This file records fixed definitions and conventions for the project, with justification and source references.

---

## D1. Definition of a Legal Chess Position (2026-12-03)

**Decision**: Match the exact state-space definition counted by both Österlund's `texel` (`doc/numlegal.md`) and Tromp's published 1M/2M estimates (`ChessPositionRanking` using `texelutil proofgame`):

A **position** is the 4-tuple consisting of:
1. **Piece placement** on the 64 squares (`a1..h8`).
2. **Side to move** (`w` or `b`).
3. **Castling rights** (`K`, `Q`, `k`, `q` — a 4-bit mask), representing **historical** unmoved-king/unmoved-rook rights (the relevant king on `e1`/`e8` and rook on `h1`/`a1`/`h8`/`a8` have never moved or been captured). Current castling legality (e.g., intervening pieces, king in check, attacked transit squares) is **not** required for the right to exist.
4. **En passant right** (either `-` or a target square on rank 6 for White to move / rank 3 for Black to move), under the **strictly legal en passant capture** convention (FIDE Laws of Chess threefold-repetition / X-FEN rule):
   - The immediately preceding move must have been a double pawn push of the opponent's pawn across the target square (from empty origin square on rank 7/2 across empty skipped square on rank 6/3 to rank 5/4), **AND**
   - At least one **strictly legal** en passant capture onto the target square must exist in the resulting position (i.e., an adjacent pawn of the side to move can legally make the capture without leaving or keeping its own king in check — pinned pawns and unresolved checks do **not** carry an en passant right).

Halfmove clock, fullmove counter, 50-move/75-move draw claims, and threefold-repetition history are **excluded** (standard 4-field FEN). A position is **legal** iff there exists a finite sequence of legal chess moves starting from the standard initial position (`rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -`) that reaches it.

**Evidence (`PROVEN` from source)**:
- `external/texel/lib/texellib/position.hpp:335-346` (`Position::drawRuleEquals`), `position.cpp:42-52,292-293` (historical castling mask), `textio.cpp:96-104,176,181-201` (`TextIO::fixupEPSquare` strips EP unless a strictly legal EP move exists), `lib/texelutillib/pg/proofgame.cpp:94-98,113-116` (`Lossy FEN conversion` rejects non-strictly-legal EP).
- `external/ChessPositionRanking/src/Chess/Position/Ranking.hs:149-150,278-299` (identical historical castling rights). Although Tromp's combinatorial ranker generates pseudo-legal adjacent-pawn EP candidates (`README.md:28`, `Ranking.hs:71,75,151-152,302-320`), his published 1M and 2M legal counts classify candidates via `texelutil proofgame` (`Texel.out.94903` rejects 491 positions as `Lossy FEN conversion`, and `Texel.923` rejects 4, matching Tromp's manual 10k audit in `README.md:67-72`).

---

## D2. Upstream Repo Storage & Local Reproducibility (2026-12-03)

**Decision**:
- Keep upstream clones under `external/ChessPositionRanking` (pinned at `e7882b7`) and `external/texel` (pinned at `b1883f8`) as read-only references; never modify files inside `external/`.
- Because this machine currently lacks GHC (Haskell), Python, and C/C++ compilers (and `C:` has only 9.4 GB free while `D:` has 1,720 GB free), do not install heavy system toolchains onto `C:` without user approval. Use the installed Node.js v26.12.1 (`BigInt`) runtime for Session 1 exact arithmetic, Tromp port/verification, and pilot pipeline.

---

## D3. Version control of this project (2026-12-03, session 2b)

**Decision**: The project folder is a git repository (branch `master`). `external/` is excluded via
`.gitignore` (the clones are 422 MB and are themselves shallow git clones); their pinned HEADs are
recorded here and in commit messages: `external/ChessPositionRanking` = `e7882b7`,
`external/texel` = `b1883f8`. Large raw outputs go into experiments as `.gz` with SHA-256 hashes;
scratch files stay under `D:\tools\tmp\`.
**Reason**: keep the record of what was run without committing third-party trees.

## D4. Modified third-party code (2026-12-03, session 2b)

**Decision**: Never edit `external/`. When a tool must be changed, copy it to `D:\tools\src\<name>`,
apply a patch that is saved in the experiment folder, put behaviour changes behind switches that are
off by default (so the patched binary with no switch reproduces the original), and build out of tree
under `D:\tools\builds\<name>`. First use: `experiments/008-texel-false-rejections/texel_session2b.patch`
(env switches `TEXEL_PATCH_EP`, `TEXEL_PATCH_NFI`).
Later in session 2b `texel_session2b_v3.patch` (same folder) superseded it: it adds the C12 switches
`TEXEL_PATCH_PROM`, `_PROM_GOAL`, `_PROM_GEN`, `_PROM_EXACT`, `_PROM_STATS`; with no switch it still
reproduces the original (checked on 300 positions and both witnesses).
**Reason**: an A/B comparison against the unmodified binary on the same inputs is what makes a
claimed bug effect measurable.
