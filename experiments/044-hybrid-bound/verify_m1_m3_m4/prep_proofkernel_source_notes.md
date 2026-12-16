# Independent Pre-Audit Notes: Texel `ProofKernel` / `ExtProofKernel` / `ProofGameFilter` Input Dependencies

Written by `@verifier-audit` during Prep Phase **before** reading any `@mapper` output, directly from `external/texel` (`b1883f8`) and `experiments/008-texel-false-rejections/texel_session2b_v3.patch`.

## 1. Call Chain in Stage 1 (`ProofGameFilter::computeExtProofKernel`, `proofgamefilter.cpp:259-332`)

When `texelutil proofgame -f` runs on a bare 4-field (or 6-field) FEN `line.fen`, Stage 1 executes four distinct checks in sequence:

1. **FEN & Material Parse (`proofgame.cpp:113-118`)**:
   - `TextIO::readFEN(goal)` + `TextIO::toFEN(goalPos) != goal` -> rejects non-strictly-legal EP (and malformed FENs) as `illegal: Lossy FEN conversion` (`PROVEN`, `proofgame.cpp:114-115`).
   - `ProofGame::validatePieceCounts(goalPos)` -> checks `WPAWN <= 8 - sum max(0, piece - start)` and Black mirror (`Bishops` NOT split by square colour here) -> `illegal: Too many white/black pieces` (`PROVEN`, `proofgame.cpp:277-299`).

2. **2-Node `ProofGame` Bound Check Without Last-Move Analysis (`proofgamefilter.cpp:270-277`)**:
   - Constructs `ProofGame pg(startPosFEN, line.fen, /*analyzeLastMoves=*/false, {}, /*useNFI=*/false, log)` and runs `pg.search(maxNodes=2)`.
   - `distLowerBound` (`proofgame.cpp:549-597`) calls `enoughRemainingPieces`, `computeBlocked`, `capturesFeasible`, and `computeNeededMoves` (`computeShortestPathData`, `solveAssignment`, `computeAllCutSets`, `proofgame.cpp:745-895, 1104-1160`).
   - Because `computeShortestPathData` computes shortest paths to every non-blocked piece's exact square `toSq` in `goalPos` around `blocked` squares (and marks pieces with `fromSquares == (1ULL << sq)` and `!promotionPossible` as `blocked`, requiring `pos.getPiece(sq) == p` at `:1145-1149`), **this pre-check DOES depend on exact non-pawn piece squares** (e.g. trapped rooks/knights/bishops/kings) and rejects failures as `illegal: Other` (`PROVEN`, `proofgamefilter.cpp:276-277`).

3. **Iterated 1-Ply Retrograde `computeLastMoves` (`proofgamefilter.cpp:279-289`, `proofgame.cpp:140-269`)**:
   - Constructs `ProofGame pg(startPosFEN, line.fen, /*analyzeLastMoves=*/true, {}, /*useNonForcedIrreversible=*/(getenv("TEXEL_PATCH_NFI")==nullptr), log)`.
   - In a `while (true)` loop (`proofgame.cpp:144-268`), generates all legal reverse 1-ply moves `RevMoveGen::genMoves(goalPos, unMoves, patchAllEpSquares())`:
     - Tests quiet reverse moves for 2nd-ply existence (`RevMoveGen::genMoves(tmpPos, ...)`), deferring `quietsInCheck` (when `men >= 25`) to `knownIllegal(um)` (`ProofKernel` + `ExtProofKernel` + 2-node `ProofGame`).
     - Tests `irreversibles` (captures, promotions, and pawn moves when `men >= 25`) via `knownIllegal(um)`.
     - If `0` reverse moves survive -> throws `No possible last move` or `No possible last move, all moves rejected` (`proofgame.cpp:243-248`).
     - If `1` reverse move survives (`unMoves.size() == 1`), OR if `useNonForcedIrreversible && !validQuiet` (`TEXEL_PATCH_NFI` unset and only irreversible moves survive, C10 bug), it **unmakes `unMoves[0]` on `goalPos`** (`proofgame.cpp:250-263`) and repeats!
   - Then runs another 2-node `pg.search` (`proofgamefilter.cpp:281-289`), returning `illegal: Other` on `INT_MAX` or `legal:` if solved within 2 nodes.
   - **Crucial consequence (`PROVEN`)**: `ProofKernel` at line 293 receives `pg.getGoalPos()`, which is the **post-`computeLastMoves` mutated position**, NOT the input `line.fen` whenever >= 1 forced (or NFI-assumed) last move was unmade! Thus in full Stage 1, 1-ply (and multi-ply forced) retrograde geometry on all 64 piece squares, STM, EP, and castling rights can change the `goalPos` fed to `ProofKernel`.

4. **`computeBlocked` + `ProofKernel` + `ExtProofKernel` (`proofgamefilter.cpp:290-322`)**:
   - Computes `if (!pg.computeBlocked(startPos, blocked)) blocked = 0xffffffffffffffffULL;` (`:291-292`), then calls `ProofKernel pk(startPos, pg.getGoalPos(), blocked, log); pk.findProofKernel(kernel, extKernel, 8 * (1ULL << 30))`.

---

## 2. Exact Input Dependencies of Bare `ProofKernel` (`PROVEN` from C++ source)

Consider `ProofKernel(startPos, G, blocked)` directly on a position `G` (with `blocked` from `ProofGame::computeBlocked(startPos, G, blocked)`), **excluding** the `computeExtKernel()` call at `proofkernel.cpp:258`:

### A. What `computeBlocked(startPos, G, blocked)` (`proofgame.cpp:1406-1572`) reads from `G`:
- Because `startPos` has `wCurrPawns == maskRow2` and `bCurrPawns == maskRow7`:
  - `goalUnMovedPawns = (wGoalPawns & maskRow2) | (bGoalPawns & maskRow7)` is added to `blocked` (`:1414-1418`).
  - In the pawn-cone loops (`:1428-1489`), every remaining goal pawn `sq` in `wGoalPawns & ~blocked` has `y >= 2`, so `wCurrPawns & (1ULL << sq)` is **identically 0**, and `wGoalPawns & wCurrPawns & ~blocked` is **identically 0** (and symmetrically for Black). Therefore, for `pos == startPos`, lines 1425-1489 **never add any square to `blocked`**; they only return `false` if a backward 5-capture pawn cone from some `sq` in `wGoalPawns` or `bGoalPawns` contains more goal pawns than starting pawns on rank 2/7 (`nCurr < nGoal`, `:1435-1436, 1468-1469`)!
  - Castling mask (`:1492-1502`): adds `{E1,H1}` (`K`), `{E1,A1}` (`Q`), `{E8,H8}` (`k`), `{E8,A8}` (`q`) to `blocked`.
  - `computeDeadlockedPieces(startPos, G, blocked)` (`:1511-1572`): if `men(G) <= 31`, line 1513 (`32 > men(G)`) returns `true` immediately without reading `G` or modifying `blocked`! Only when `men(G) == 32` does it check that every starting piece deadlocked in `startPos` by `blocked` still occupies its home square in `G` (`:1565-1569`).
- **Result (`PROVEN`)**: Whenever `men(G) <= 31` and `G` passes the 5-capture pawn-cone count check, `blocked` equals:
  `blocked = (wGoalPawns & maskRow2) | (bGoalPawns & maskRow7) | castleEndpoints(G.castleMask)`.

### B. Every field of `G` read inside `ProofKernel` (`proofkernel.cpp`, excluding line 1131 `ExtProofKernel`):
1. **Material counts by colour and bishop square colour** (`posToState`, `proofkernel.cpp:125-133`):
   - `goalCnt[c][QUEEN, ROOK, DARK_BISHOP, LIGHT_BISHOP, KNIGHT, PAWN]` for `c in {WHITE, BLACK}`.
2. **Per-file pawn colour order (`ranks 2..7`) and unmoved home pawns (`rank 2` W / `rank 7` B)** (`proofkernel.cpp:135-157`, plus `blocked` from `computeBlocked`):
   - `goalColumns[x]` stores only the bottom-to-top sequence of pawn colours (`W`/`B`) on file `x`, not their exact rank coordinates (`y in 1..6`).
   - `isBlocked(x, 1)` (unmoved `wP` on `(x, 1)`) and `isBlocked(x, 6)` (unmoved `bP` on `(x, 6)`) control `columns[x].firstCanMove`, `deadBishops`, `setCanPromote`, and `calcBishopPromotions`.
3. **Castling rights (`K, Q, k, q`)** (`proofkernel.cpp:41-42` + `blocked`):
   - `minRooks[WHITE] = a1Castle + h1Castle`, `minRooks[BLACK] = a8Castle + h8Castle` (prevents capturing castling rooks in `genPawnMoves :697` and `genPieceXPieceMoves :789`).
   - Castling `blocked` bits `{E1, A1, H1, E8, A8, H8}` block promotion squares on rank 1 / rank 8 (`setCanPromote`, `:82-86`).
4. **Specific back-rank (`rank 1` and `rank 8`) non-pawn piece occupancies — and NO OTHER non-pawn squares!**:
   - **Sealed back-rank bishops (both own AND enemy promoted bishops!)**:
     - Own bishops (`proofkernel.cpp:57-73`): for `x in 0..7`, if `(x==0 || isBlocked(x-1, 6)) && (x==7 || isBlocked(x+1, 6))`, checks `G.getPiece(x, 7) == BBISHOP` (adds `(x, 7)` to `blocked`; if false and `x in {2, 5}` [`c8, f8`], adds `(x, 7)` to `deadBishops`). Mirror on rank 1 (`y=0`, `WBISHOP`, `c1/f1`).
     - Enemy promoted bishops (`calcBishopPromotions`, `proofkernel.cpp:422-442`): if `(x==0 || isBlocked(x-1, 6)) && (x==7 || isBlocked(x+1, 6))`, checks `G.getPiece(x, 7) == WBISHOP` (sets `bishopPromLimit[WHITE] = 1, bishopPromRequired[WHITE] = true`; else `bishopPromLimit[WHITE] = 0`). Mirror on rank 1 (`y=0`, `BBISHOP`).
   - **Blocked home king (`e8` / `e1`) AND adjacent `d8, f8` (`WROOK`/`WQUEEN`) / `d1, f1` (`BROOK`/`BQUEEN`) (`proofkernel.cpp:50-55, 83-96`)**:
     - `blockedByKing(x, promY, c)` checks `isBlocked(x, promY) && G.getPiece(x, promY) == oKing`. For `men(G) <= 31`, `(x, promY)` can hold an enemy king AND be in `blocked` **only** at `(4, 7) = e8` (when Black has `k` or `q` castling right and `BKING` is on `e8`) or `(4, 0) = e1` (when White has `K` or `Q` castling right and `WKING` is on `e1`).
     - When `blockedByKing(4, 7, WHITE)` is true (`Ke8` with Black castling):
       - `kingDiagBlock` disables all White promotions (`promLeft, promForward, promRight = false`) from files `d` (`x=3`) and `f` (`x=5`) (`:83-86`).
       - On file `e` (`x=4`), `rqPromote` (`canRQProm[WHITE]`) is `false` **UNLESS `d8` (`(3, 7)`) or `f8` (`(5, 7)`) in `G` contains `WROOK` or `WQUEEN`** (`:87-96`)!
     - Mirror for `blockedByKing(4, 0, BLACK)` (`Ke1` with White castling): disables Black promotions from `d, f`, and sets `canRQProm[BLACK]` on file `e` to `false` unless **`d1` (`(3, 0)`) or `f1` (`(5, 0)`) in `G` contains `BROOK` or `BQUEEN`**.
5. **Exact Invariances of Bare `ProofKernel` (`PROVEN`)**:
   - Bare `ProofKernel` does **NOT** read `sideToMove` (`w`/`b`) or `epSquare`.
   - For `men(G) <= 31` (with `computeBlocked == true`), bare `ProofKernel` is **100% invariant** to moving any non-pawn piece (preserving bishop square colour) among all squares outside the back-rank trap/king/adjacent-RQ test squares listed in (4) — in particular, **all 48 squares of ranks 2..7 (`a2..h7`) have ZERO non-pawn piece-square effect on bare `ProofKernel`**!
   - Furthermore, in `ProofKernel::search` (`proofkernel.cpp:257-308`), `ht` only caches `!hasProofKernel` (`FAIL`) states (`:302-305`), so `findProofKernel(...) == ProofKernel::FAIL` (`"No proof kernel"`) is completely independent of `ExtProofKernel` (modulo the `8 * 2^30` node abort cap).

---

## 3. Two Subtle Clarifications to Watch For in Milestone 1 (`@mapper`)

1. **What `"forced: ..."` in `illegal: No proof kernel forced: ...` actually is (`PROVEN`, `proofgamefilter.hpp:67`, `proofgamefilter.cpp:300-306`, `proofkernel.cpp:215-227`)**:
   - The `forced:` token in `texelutil` output prints `kernel` when `res == ProofKernel::FAIL`, which consists **solely** of `ProofKernel::initSearch1()`'s `deadBishops` forced initial `pieceXPiece` captures (`wxLB`, `wxDB`, `bxLB`, `bxDB`) — **NOT** the reverse chess moves unmade by `ProofGame::computeLastMoves`!
   - Separately, `computeLastMoves` (`proofgamefilter.cpp:279`) mutates `pg.getGoalPos()` before `ProofKernel` runs (both via genuinely forced 1-ply reverse moves AND, when `TEXEL_PATCH_NFI` is unset, via assumed unforced irreversible reverse moves). If `computeBlocked` fails on the mutated `goalPos`, `proofgamefilter.cpp:292` sets `blocked = 0xffffffffffffffffULL`, which artificially marks missing home bishops as `deadBishops` and thus emits `forced: ...`!
2. **What `ExtProofKernel` (`extproofkernel.cpp:1-409`) actually reads from `goalPos` (`PROVEN`)**:
   - `ExtProofKernel` itself **NEVER reads non-pawn piece squares of `goalPos`**! Its only reads of `goalPos` are `goalPos.getCastleMask()` (`extproofkernel.cpp:81`, protecting `A1/H1/A8/H8` rooks in `initialPos`) and `getGoalPawnYPos` (`extproofkernel.cpp:336`, reading exact `WPAWN`/`BPAWN` ranks `y in 1..6` on each file `x`).
   - What `ExtProofKernel` adds over bare `ProofKernel` is **1D pawn rank (`y in 1..6`) inequality feasibility and bishop-capture square-parity (`makeEven`/`makeOdd`, `:176-183`)** along the `PkMove` sequence — whereas non-pawn goal-square routing in Stage 1 comes from `ProofGame::distLowerBound` (`illegal: Other`) and `ProofGame::computeLastMoves` (`1-ply retro`), and `MultiBoard` / `computePath` only runs in Stage 2!
