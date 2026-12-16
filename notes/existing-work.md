# Existing Work: Tromp (`ChessPositionRanking`) and Österlund (`texel`)

Repositories cloned and inspected in this workspace:
- **Tromp**: `external/ChessPositionRanking` at commit `e7882b74f43fe403150902fa5170d9e1a7886c3b` (2026-09-29, *"fix incorrect ep counts bug"*).
- **Österlund**: `external/texel` at commit `b1883f8ddf28802871a5ae0b1e930982bac40d37` (2026-09-26, *"Document estimation of number of legal chess positions"*).

All claims follow `AGENTS.md` epistemic labels (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`), distinguishing computations run directly here from figures quoted from upstream docs.

---

## 1. Definition of a Chess Position (`PROVEN` from source)

Both projects target the **same mathematical set** of legal chess positions (see `DECISIONS.md` for full details):
- **State tuple**: 4-field FEN (piece placement on 64 squares, side to move, 4-bit castling rights, en passant target square), ignoring halfmove clock and fullmove counter (`external/texel/lib/texellib/position.hpp:335-346`, `external/texel/lib/texelutillib/pg/proofgame.cpp:94-98,116`, `external/ChessPositionRanking/src/Chess/Position.hs:49-56`).
- **Castling rights**: Historical unmoved-king/unmoved-rook rights (`K, Q, k, q`), requiring the corresponding king on `e1`/`e8` and rook on `h1`/`a1`/`h8`/`a8`, without requiring castling to be currently legal (`external/texel/lib/texellib/position.cpp:42-52,292-293`, `external/texel/lib/texellib/textio.cpp:96-104`, `external/ChessPositionRanking/src/Chess/Position/Ranking.hs:149-150,278-299`).
- **En passant rights**:
  - **In the candidate spaces**: Both Tromp's `cpr` (`Ranking.hs:71,75,151-152,302-320`) and Österlund's `rndfen` (`posgen.cpp:972-995`) generate EP squares whenever an opposing pawn sits on rank 5/4 with both trail squares behind it empty and an adjacent friendly pawn present (pseudo-legal adjacency, ignoring pins/checks).
  - **In legality classification (the counted legal set)**: `texelutil proofgame` calls `TextIO::readFEN` → `TextIO::fixupEPSquare` (`external/texel/lib/texellib/textio.cpp:176,181-201`) and rejects `toFEN(goalPos) != goal` with `ChessParseError("Lossy FEN conversion")` (`external/texel/lib/texelutillib/pg/proofgame.cpp:113-115`). Therefore an EP square is legal **only if at least one strictly legal en passant capture exists** (not pinned, resolves any check). Because Tromp's 1M/2M estimates run `texelutil proofgame` (`external/ChessPositionRanking/Texel.out.94903` has 491 `Lossy FEN conversion` rejections; `Texel.923` has 4, corroborated by Tromp's 10k manual audit in `README.md:67-72`), **both published estimates count strictly-legal EP positions** (matching FIDE threefold-repetition state equivalence).

---

## 2. How Each Builds Its Candidate Space

### 2.1 Tromp (`ChessPositionRanking`) — 14-Stage Combinatorial Multiset Ranking (`PROVEN` from source)

Tromp builds an invertible lexicographic bijection (`Data.Ranking`, `Data.Ranking.Batched`) over **uniquely rankable positions (`URPosition`)** — chess positions annotated with choices of en passant capturing pawn and `minOpp` opposing pawn pairs (`external/ChessPositionRanking/README.md:17-29`, `src/Chess/Position/Ranking.hs:28-43,444-445`). Because a single chess position can correspond to $m \in [1, 140]$ distinct `URPosition`s (`README.md:24,204-210`), the space is a **multiset** over chess positions with exact per-position multiplicity $m$ (`num1` in Tromp's modified 6-field FEN).

The 14 stages in `src/Chess/Position/Ranking.hs:445` and `src/Main.hs:10` (note `composeURI` binds tighter than `composeRI`, `src/Data/Ranking.hs:116-121`):
1. **`sideToMoveRanking`** (`Ranking.hs:170-175`): factor `2` (`w` = 0, `b` = 1).
2. **`caseRanking`** (`178-185`): 18 triples `(fixwr, fixbr, fixp) ∈ {0,1,2} × {0,1,2} × {0,1}` fixing castling rooks/kings and EP flag.
3. **`wArmyStatRanking` & `bArmyStatRanking`** (`187-238`): enumerates all feasible piece/pawn multisets `(q,r,b,n,p)` respecting promotion budget $\max(q-1,0)+\max(r-(2-\text{fixr}),0)+\max(b-2,0)+\max(n-2,0)+p \le 8-\text{fixp}$, grouped by `ArmyStat (tot, p, proms, facProd)` so armies with identical placement counts are combined.
4. **`guardRanking`** (`241-255`): computes total captures `caps = 32 - wtot - btot`, captured pawns `wpx = (8-fixp)-wp-wproms`, `bpx = (8-fixp)-bp-bproms`, and maximum unopposed pawns `maxuwp = bpx + caps - wproms`, `maxubp = wpx + caps - bproms`. Prunes if `min(maxuwp, maxubp) < 0`; otherwise requires at least `minOpp = max(0, fixp + wp - maxuwp)` opposing `(p, P)` file pairs (`CountChess.hs:72-84`).
5. **`enPassantRanking`** (`302-320`): `1` if `fixp=0`, else `14` ordered adjacent `(wep, bep)` pairs on rank 5 (`w`) or rank 4 (`b`), fixing both pawns and keeping the 2 squares behind the pushed pawn empty.
6. **`epOppRanking`** (`322-328`): chooses whether `wep` and/or `bep` participate in an opposing pair `(wopp, bopp) ∈ {0,1}²`.
7. **`sandwichRanking`** (`331-336`): chooses total pawn-free squares `oppSep ∈ [0 .. 4 * max(0, minOpp)]` sandwiched strictly between the `minOpp` opposing pairs.
8. **`opposeRanking`** (`339-399`): uses DP `mopps(p, s, n)` to choose `p` files and one `(p, P)` pair per file sandwiching `s` total squares.
9. **`pawnRanking`** (`415-428`): multinomial placement of remaining free `'P'` and `'p'` on the remaining `48 - 4*ep - wpOpp - bpOpp - oppSep` pawn squares (ranks 2..7).
10. **`castleRanking`** (`278-299`): chooses which rook(s) are fixed (`1`, `2`, or `1` per side).
11. **`wArmyRanking` & `bArmyRanking`** (`258-275`): selects concrete piece counts `[k,q,r,b,n]` inside each `ArmyStat` bucket.
12. **`pieceRanking`** (`431-441`): multinomial placement of unfixed non-pawn pieces (including unfixed kings, allowing adjacent kings — `README.md:212-213`) across `64 - 2*ep - wtot - btot + sum(pcs)` squares (pieces *are* allowed on sandwiched pawn-free squares, not on the 2 empty EP trail squares).

**Important discrepancy discovered at HEAD `e7882b7` (`PROVEN` from source, `COMPUTED` in Step 3)**:
- `size cpr` in `Chess/Position/Ranking.hs` equals `8726713169886222032347729969256422370854716254` ($\approx 8.7267 \times 10^{45}$), matching `README.md:26,186` and the stale comment in `src/CountChess.hs:182`.
- Commit `e7882b7` (*"fix incorrect ep counts bug"*) added non-EP opposing pairs on the two EP files to `src/CountChess.hs:91-104` (`epWxBw`, `epWxBb`), increasing `CountChess.hs`'s output, **without updating `Chess/Position/Ranking.hs`** (`opposeRanking:363-374`). Consequently, in `Ranking.hs`: (i) `toPosition`'s `urChoices` (`Ranking.hs:87-95`, calling `mkOpps`) over-reports multiplicity `num1` on EP positions that have a non-EP opposing pair on an EP file (verified directly on line 495,150 of `sortedRnd1mFENs`: `2N1B1r1/p3Np2/1Nq1pQQK/p2pP1p1/2brpb2/3P4/2knPP2/b2n4 w - d6 1 4`, true `cpr` multiplicity is 3, not 4); and (ii) legal EP positions whose only way to achieve `minOpp` opposing files uses a non-EP pair on an EP file are unrankable by `cpr`. (In `Texel.out.94903` + `Texel.out.95544`, only 4 legal positions are EP with `m > 2` and none hits this bug, so empirical impact on the 2M estimate is negligible, but it refutes the strict completeness claim for `Ranking.hs`.)

Tromp also provides a standalone **no-promotions diagram** upper bound (`src/CountNoProms.hs:1-99`, `README.md:175-177`) of `2891398339895958031893456691621753206624` ($\approx 2.89 \times 10^{39}$).

### 2.2 Österlund (`texel`) — Flat Multiplicity-1 Product Space + Rejection Sampling (`PROVEN` from source)

Österlund (`external/texel/app/texelutil/posgen.cpp:796-1053`, `doc/numlegal.md:25-44`) samples uniformly **with multiplicity 1** (no duplicates, no $1/m$ weighting) from a simple Cartesian product space $S$ of size:
$$N = 2 \times 3969 \times 2^{62} \times 2^{30} \times 5^{30} \times 6 = 219{,}645{,}381{,}685{,}659{,}631{,}091{,}712 \times 10^{30} \approx 2.196454 \times 10^{53}$$
(`COMPUTED` here in Node.js `BigInt`, matching `doc/numlegal.md:28` and `doc/sample_estimate.py:11`):
- `2`: side to move (`posgen.cpp:882`).
- `3969`: valid non-adjacent `(wk, bk, castleMask)` triples with `wk != e1 => !(K|Q)` and `bk != e8 => !(k|q)` (`posgen.cpp:807-828`).
- `2^62`: subset of occupied non-king squares (`posgen.cpp:883,922-928`).
- `2^30` and `5^30`: colors and piece types for up to 30 non-king pieces, using a **padding trick** (`posgen.cpp:889-905`): unused slots (`30 - nPieces`) must draw color `0` and piece type `pawn` (sampled early for fast rejection), keeping every valid board at exact probability $1/N$.
- `6`: `epCode ∈ 0..5` (`posgen.cpp:943,972-995`): `0` = no EP; `1..5` = the `epCode`-th valid pseudo-legal EP file (at most 5 files on an 8-square rank can hold an enemy pawn adjacent to a friendly pawn, e.g., `pPppPppP`).

Because $N / N_{\text{legal}} \approx 4.55 \times 10^8$ (compared to $N_{\text{Tromp}} / N_{\text{legal}} \approx 18.1$), `texelutil rndfen` executes $N_1 = 2.746 \times 10^{15}$ ultra-fast rejection-sampling draws (`posgen.cpp:854-952`) to emit ~60.5M candidate FENs (~10× the legal count).

---

## 3. How Legality Is Decided (`PROVEN` from source)

### 3.1 Tromp's Pre-Filter (`external/ChessPositionRanking/src/Legality.hs`)
Fast static checks (`Legality.hs:12-97`) reject **90.51%** of Tromp's 1M sample (`README.md:99-110`):
1. Adjacent kings (`71,91`); both kings in check (`73,92`); side-not-to-move in check (`93`); $\ge 3$ checkers (`94`).
2. `Illegal Bishops Too Monochromatic` (`17-42,95`): recomputes `wproms`/`bproms` separating dark- and light-squared bishops, rejecting if `nOppFiles < minopp` or `wpx < 0` or `bpx < 0`.
3. Double-check geometry (`74-90,96`): rejects double knight check (`"nn"`), obtuse/non-discoverable checker angles (`innerProd`, `taxiCab >= minDist`), with special handling for checkers on the promotion rank.
Survivors (`94,903 / 1,000,000`) are passed to `texelutil proofgame`.

### 3.2 Österlund's 4-Stage Pipeline (`external/texel`)
1. **Stage 0 — Online filter in `texelutil rndfen`** (`app/texelutil/posgen.cpp:885-1049`): piece count limits, no rank-1/8 pawns, castling rooks present, EP adjacency/emptiness, `!canTakeKing`, `ProofGame` constructor (`TextIO::readFEN` + `fixupEPSquare` lossy FEN check + `validatePieceCounts`), `computeBlocked`, and `ProofKernel::isGoalPossible()` (`proofkernel.cpp:56-73,184-267`). *(Reported in `doc/numlegal.md:43,56-57`: reduced $2.746\times 10^{15}$ draws to $60{,}538{,}165$ FENs.)*
2. **Stage 1 — Automated illegality filter (`texelutil proofgame -f`)** (`lib/texelutillib/pg/proofgamefilter.cpp:259-332`):
   - **Static lower bound (`maxNodes=2`)** (`270-277`, `proofgame.cpp:549-597`): `computeBlocked`, 8×8 Hungarian pawn-capture assignment (`capturesFeasible`), BFS shortest-path distances avoiding blocked squares, iterative immobile-piece blocking, piece-matching assignment (`moveAP`), and iterative capture cut-sets (`computeCutSets`).
   - **Reverse-move last-move analysis (`computeLastMoves`)** (`279-289`, `proofgame.cpp:140-269`, `revmovegen.cpp:25-148`): generates legal reverse moves, unmakes forced moves, and tests quiet-in-check and irreversible predecessors recursively with `ProofKernel` + `ProofGame(maxNodes=2)`.
   - **Exhaustive Proof Kernel + Extended Proof Kernel CSP** (`290-321`, `proofkernel.cpp`, `extproofkernel.cpp`, `cspsolver.cpp`): searches the relaxed capture/promotion state space (8 ordered pawn columns + 12 piece counts splitting light/dark bishops + exact 128-bit failed-state transposition table + blocked squares + trapped promoted bishops, up to $8\cdot 2^{30}$ nodes). At each leaf, solves an integer-rank CSP (`CspSolver`) enforcing pawn advancement monotonicity, capture rank equalities, and bishop square-color parity. Failure yields `illegal: No proof kernel` or `illegal: No extended proof kernel`; timeout (`ABORT`) stays `unknown:`.
   - *(Reported in `doc/numlegal.md:56-64`: reduced $60{,}538{,}165$ FENs to $54{,}507{,}525$ `illegal:` and $C = 6{,}030{,}640$ `unknown:` candidates.)*
3. **Stage 2 — Iterated proof-game search (`texelutil proofgame -f -o out`)** (`proofgamefilter.cpp:334-955`): chooses promotions (`decidePromotions`), orders kernel moves (`PkSequence::improve`), builds intermediate waypoints (`MultiBoard` + divide-and-conquer weighted A* `w=1:5`), then solves full proof game with scaling node limits (`50k → 800k`, 18 passes). Emits only `LEGAL` (with full move list) or `UNKNOWN`, **never** `ILLEGAL` (`917-921`). *(Reported in `doc/numlegal.md:97-100`: solved $99{,}346 / 100{,}000$ in `out18`, leaving 654 `unknown:`.)*
4. **Stage 3 — Retries and manual proofs** (`doc/numlegal.md:103-106`, `doc/17_illegal.txt`): custom flags/random seeds/semi-manual waypoints resolved 637 more into proof games (`99,983` total legal) and 17 into manual prose illegality proofs (all involving geometric trapping / move-ordering deadlocks abstracted away by `ProofKernel`+CSP).

### 3.3 Soundness Audit & Caveats (`PROVEN` from source)
- **`LEGAL` verdicts are constructively sound**: every proof game is a concrete sequence of legal moves from the starting position verifiable independently (e.g., via `app/texelutil/validate.py`).
- **`ILLEGAL` verdicts have 3 concrete code caveats worth testing before pushing to Level 2**:
  1. `external/texel/lib/texelutillib/pg/proofgamefilter.cpp:279` passes `useNonForcedIrreversible = true` in Stage 1 (`computeExtProofKernel`), meaning `pg.getGoalPos()` at line `293` can be a *guessed* irreversible predecessor rather than a strictly forced unmove when no valid quiet predecessor exists — potentially causing a false `No proof kernel` / `No extended proof kernel` if an alternative irreversible last move was needed.
  2. `external/texel/lib/texelutillib/pg/proofkernel.cpp:737` checks `columns[promFile].nAllowedPromotions(oc, false) <= 0` (which returns `-1` on some incomplete columns with extra pawns, `proofkernel.cpp:376-389`) instead of `nPromotions(oc) <= 0` when generating `pawnXPromPawn` captures.
  3. `external/texel/lib/texelutillib/pg/proofgame.cpp:149,180` passes `includeAllEpSquares = false` to `RevMoveGen::genMoves`, ignoring predecessors with an unused strictly-legal EP square.
  4. The 17 manual proofs in `doc/17_illegal.txt` (and 12 bare `illegal: manual` entries in `Texel.out.94903` + 11 sketches in `Texel.out.95544`) are not machine-checked certificates.

---

## 4. How Estimates and Confidence Intervals Are Computed

### 4.1 Tromp — Horvitz–Thompson / Inverse-Multiplicity Monte Carlo (`src/estimate.pl`)
- Draw $X_1, \dots, X_n \stackrel{\text{i.i.d.}}{\sim} \text{Uniform}(\{0, \dots, N-1\})$ and define $Y_i = \mathbf{1}_{\text{legal}}(X_i) \cdot N / m(X_i)$.
- Unbiasedness (`PROVEN` assuming exact completeness and multiplicities): $\mathbb{E}[Y] = \sum_m \frac{m l_m}{N}\frac{N}{m} = L$ (`README.md:33-44`).
- Sample mean $\hat{\mu} = \frac{1}{n}\sum_{i=1}^n Y_i / N$, unbiased sample variance $s^2 = \frac{1}{n-1}\sum (Y_i/N - \hat{\mu})^2$, 95% normal CI: $\hat{\mu} N \pm 1.96\, N s/\sqrt{n}$ (`src/estimate.pl:43-74`).
- **Verified here (`COMPUTED` via `perl external/ChessPositionRanking/src/estimate.pl`)**:
  - $n=100$ (`Texel.out.5`, 3/5 legal): $(2.618 \pm 2.932) \times 10^{44}$.
  - $n=10{,}000$ (`Texel.out.923`, 538/923 legal): $(4.594 \pm 0.380) \times 10^{44}$.
  - $n=10^6$ #1 (`Texel.out.94903`, 56,011/94,903 legal): $(4.79082 \pm 0.03877) \times 10^{44}$.
  - *Quoted from `README.md:130,140`* ($n=10^6$ #2 `Texel.out.95544`, 56,743/95,544 legal, note wrapped newline at line 34063 breaks raw `estimate.pl`): $(4.85304 \pm 0.03900) \times 10^{44}$; combined $n=2\times 10^6$: **$(4.82193 \pm 0.02750) \times 10^{44}$** (`ESTIMATED`).

### 4.2 Österlund — Two-Stage Binomial / Hypergeometric Estimator (`doc/numlegal.md`, `doc/estimator.tex`, `doc/sample_estimate.py`)
- Stage 1 draws $n = N_1 = 2{,}745{,}567{,}271{,}070{,}740$ i.i.d. points from $S$, yielding $C = N_{\text{n1\_candidates}} \sim \operatorname{Binomial}(n, p)$ where $p = N_{\text{candidates}}/N$ (`doc/numlegal.md:43,63`, `doc/estimator.tex:59-90`).
- Stage 2 draws a uniform sample without replacement of size $m = N_2 = 100{,}000$ from the $C$ candidates, finding $H = N_{\text{s2\_legal}} = 99{,}983$ legal (17 illegal) (`doc/numlegal.md:72-90`).
- Because $L \mid C \sim \operatorname{Binomial}(C, q)$ ($q = N_{\text{legal}}/N_{\text{candidates}}$) and $H \mid C, L \sim \operatorname{HyperGeometric}(C, L, m)$, marginally (assuming $C \ge m$) $H \mid C \sim \operatorname{Binomial}(m, q)$ is **independent** of $C$ (`doc/estimator.tex:162-178`).
- **Estimator & exact variance** (`PROVEN` under idealized model, `doc/estimator.tex:77,118-198`):
  $$\hat{N}_{\text{legal}} = N \hat{p}\hat{q} = N \frac{C}{n}\frac{H}{m}, \qquad \operatorname{SD}(\hat{N}_{\text{legal}}) = N_{\text{legal}}\sqrt{a + b + ab}, \qquad a = \frac{1-p}{np},\quad b = \frac{1-q}{mq}.$$
- **Independently recomputed here (`COMPUTED` via Node.js from `doc/sample_estimate.py` inputs, matching `doc/numlegal.md:10-18,207-218` to all printed digits)**:
  - $\hat{N}_{\text{legal}} = 4.823692 \times 10^{44}$ (`ESTIMATED` from Österlund's Stage 1/2 counts)
  - $\widehat{\operatorname{SD}} = 1.974300 \times 10^{41}$
  - 95% normal CI ($k = \sqrt{2}\operatorname{erf}^{-1}(0.95) \approx 1.959964$): **$[4.819822 \times 10^{44},\; 4.827561 \times 10^{44}]$** (half-width $3.869557 \times 10^{41}$)
  - Variance split: $\hat{a} = 1.65820 \times 10^{-7}$, $\hat{b} = 1.70029 \times 10^{-9}$, **$\hat{a}/(\hat{a}+\hat{b}) = 0.98985$**.

### 4.3 Challenge to `AGENTS.md` Opportunity #1 (`COMPUTED` / strategic finding)
`AGENTS.md` hypothesizes that semi-manual illegality proofs are the primary bottleneck to tighter CIs. Österlund's 2026 two-stage variance split (`doc/numlegal.md:214-216`) refutes this for his pipeline: **98.99% of total variance comes from Stage 1 ($N_1$), and only 1.01% comes from Stage 2 ($N_2$, which needed only 17 manual illegality proofs out of 100k)!** Because Österlund's Stage 1 wastes a factor of $\sim 2.5 \times 10^7$ on raw rejection draws in $S$ ($2.20\times 10^{53}$) compared to Tromp's space ($8.73\times 10^{45}$), the highest-leverage Level 2 route is combining a **fast, bug-fixed, multi-threaded unranker** over Tromp's (or a tightened) space with **Österlund's two-stage estimator** (and auditing Stage 1's soundness caveats first!).

---

## 5. Summary Table: Proven vs. Computed vs. Estimated

| Quantity / Claim | Source | Status | Notes |
|---|---|---|---|
| $N_{\text{legal}} \le N_{\text{Texel}} \approx 2.196454 \times 10^{53}$ | `texel/app/texelutil/posgen.cpp:846-852` | **PROVEN** | Exact multiplicity-1 superset of all legal positions. |
| $N_{\text{cpr}} = 8726713169886222032347729969256422370854716254$ | `ChessPositionRanking/src/Chess/Position/Ranking.hs` | **COMPUTED** (verified in Step 3) | Exact `urposition` count of `cpr`; **not** a strictly proven upper bound due to EP non-EP-pair bug in `Ranking.hs` (fixed in `CountChess.hs` at `e7882b7`, yielding a slightly larger valid upper bound — see Step 3). |
| No-promotions diagram bound $= 2891398339895958031893456691621753206624$ | `ChessPositionRanking/src/CountNoProms.hs:96` | **COMPUTED** (upstream; not yet re-run) | Upper bound on no-promotion diagrams only (no STM/castling/EP). |
| Unbiasedness & variance formulas of Tromp's and Österlund's estimators | `ChessPositionRanking/README.md:33-44`, `texel/doc/estimator.tex` | **PROVEN** (conditional) | Conditional on completeness of $S$, zero false negatives in Stage 1, exact Stage 2 labels, i.i.d. uniform draws (and $C \ge m$ for Österlund). |
| Tromp 2M estimate: $(4.82193 \pm 0.02750) \times 10^{44}$ (95% CI) | `ChessPositionRanking/README.md:140` | **ESTIMATED** (upstream 2M; 1M #1 recomputed here) | Normal approximation CI; ignores tiny EP bug in `Ranking.hs`. |
| Österlund 2-stage estimate: $4.823692 \times 10^{44}$, 95% CI $[4.819822, 4.827561] \times 10^{44}$ | `texel/doc/numlegal.md:10-18` | **ESTIMATED** (arithmetic recomputed here; upstream $N_1, C, H$ not re-run) | 98.99% of variance from Stage 1 ($C=6{,}030{,}640$); depends on Stage 1 soundness + 17 manual proofs. |
| Rigorous non-trivial lower bound on $N_{\text{legal}}$ | Neither repo | **NONE** | Neither repository proves a non-trivial lower bound. |
