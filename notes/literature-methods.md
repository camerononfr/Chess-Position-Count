# Literature on methods: legality checking, retrograde analysis, proof games, countable constraints

Draft by the literature-methods subagent, 2026-12-03/04, for the lead to merge into
`notes/literature.md`. A second agent covers the counting and bounds literature; overlaps
(Gourion, Kryukov) are kept here only for their *methods*.

**Integrity notes**
- "Read" means I read the page or file myself, through WebFetch, curl (plain-HTTP pages and raw
  GitHub source files) or a standard-library PDF text extractor I wrote in the session scratchpad.
  Nothing was installed and no archive or binary was downloaded. Some PDFs came through WebFetch,
  which saves them automatically.
- "Snippet only" means I saw a search-engine summary and did not read the source. Those sources
  are listed so nobody repeats the search. **Do not cite them as read.**
- Status words for what a source establishes: **proven** (theorem with proof in the source),
  **implemented** (working code, no proof of soundness), **heuristic** (no soundness claim).
  Our own remarks carry the project labels (PROVEN / COMPUTED / ESTIMATED / CONJECTURED).
- Local baseline: `external/texel/doc/proofgame.md` (Österlund: proof kernel, extended kernel
  plus CSP, last-move analysis, A*), read in full. `notes/existing-work.md` already covers it.

---

## Summary table

Relevance: **(a)** sound illegality proofs that are faster or more complete;
**(b)** a constraint that can be counted exactly into a ranking. H/M/L = high/medium/low.

| # | Source | Year | Kind | Read? | (a) | (b) |
|---|---|---|---|---|---|---|
| 1 | Euclide (É. Dupuis): help file, home page, GitHub source | 2001–2021 | SPG solver | Yes (help file in full; `euclide.cpp`, `partitions.*` partly) | M | L |
| 2 | Natch (P. Wassong): home page EN/FR | 1990s–2020 | SPG solver | Pages yes; algorithm undocumented there; source tarball not downloaded | L | L |
| 3 | Jacobi (F. Labelle): home page and changelog | 2017–2019+ | Fairy SPG solver | Yes | L | – |
| 4 | Popeye: GitHub `solving/proofgames.c`, `optimisations/intelligent/proof.c` | ongoing | General solver | Partly (function list, `Impossible()`) | L | – |
| 5 | Retractor 2.0 (T. Hwa, C. Whipkey): README, `legalityChecker.js`, `pawnCaptures.js` | 1998/2021 | Retro explorer with legality checker | Partly; mailing-list announcement unreachable | M | L |
| 6 | Wikipedia, "Software for handling chess problems" | 2026 snapshot | Survey | Yes | L | – |
| 7 | Brunner, Demaine, Hendrickson, Wellman, *Complexity of Retrograde and Helpmate Chess Problems* (arXiv 2010.09271) | 2020 | Complexity theory | Yes (ar5iv: intro and retrograde section) | L | – |
| 8 | Shitov, *Chess God's number grows exponentially* (arXiv 1409.1530) | 2014 | Complexity theory | Abstract page only | L | – |
| 9 | Althöfer, ICCA J. 12(2):74–78 (DOI 10.3233/ICG-1989-12204) | 1989 | Research questions | **No** (publisher 403; snippet only) | – | – |
| 10 | Maliković, *A formal system for automated reasoning about retrograde chess problems using Coq* (CECIIS 2008) | 2008 | Formalised retro logic | Yes (full text) | L | – |
| 11 | W. Keym, "Castling and En-passant capture in the Codex 2009", Janko Retro Corner | 2010–2011 | Retro conventions | Yes | M (tests) | L |
| 12 | K. Kryukov, NULP page; OEIS A318266 | 2013–2025 | Exact per-material counts | Yes | – | M |
| 13 | Talkchess "Tablebase suggestion", p. 16 (de Man / Kryukov counts) | 2026 | Forum | Yes (that page) | – | M |
| 14 | Chaiken, Hanusa, Zaslavsky, *A q-Queens Problem I* (arXiv 1303.1879) | 2013/14 | Counting nonattacking riders | Abstract only; Kotěšovec's book **not read** | – | L |
| 15 | D. Gourion, *An upper bound for the number of chess diagrams without promotion* (arXiv 2112.09386v2) | 2022/2025 | Counting with pawn classes | Yes (HTML v2) | – | **H** |
| 16 | C. McDonagh, *Counting Unreachable Single-Side Pawn Diagrams with Limitless Captures* (arXiv 2202.00428) | 2022 | Matching criterion + exact count | Yes (full text) | M | **H** |
| 17 | `fulldecent/pawn-bfs` (W. Entriken) README | ~2020s | Pawn-diagram BFS | Yes (README) | – | L |
| 18 | Labelle, wismuth.com `chess.html`, `statistics-positions.html` | 2003–2017 | Exact counts by ply | Yes | M (tests) | M (Level 3) |
| 19 | Tromp, Hacker News comment 28424931 (proof-kernel origin) | 2021 | Forum | Yes | context | – |
| 20 | Talkchess "On the number of chess positions" (t=77685), pages 2–4 | 2021–22 | Forum | Pages 2–4 yes; pages 1, 5 no | M | M |
| 21 | Talkchess "The number of legal chess positions is ~4.8e44" (t=84719), pages 1–3 | 2025 | Forum | Yes | L | L |
| 22 | Talkchess revmoves/proof-game thread (page with p=915267–915772) | 2021 | Forum | Yes | L | – |
| 23 | Talkchess "Position Legally Reachable?" | 2017 | Forum | Yes | L | – |
| 24 | Tromp, "John's Chess Playground" (`tromp.github.io/chess/chess.html`) | ongoing | Bounds page | Yes | – | L |
| 25 | K. Rotaris, *Single-Player Chess as a Planning Problem* (BSc thesis, Basel) | 2022 | Planning | Abstract and conclusion | – | – |
| – | Not read: R. Stanley `spg.pdf` (fetched, unreadable); Filman thesis (DTIC ADA076794), Alden 1987 "RETRO" thesis, K. F. White 1990 MS thesis (snippets or citations only); Steinerberger 2015 and Chinchalkar 1996 (counting, left to the other agent); "Teddy" (no source found under that name) | | | No | | |

---

## 1. Proof-game solvers

### 1.1 Euclide (Étienne Dupuis)
- **Citation/URLs:** home page and help file at `http://lestourtereaux.free.fr/euclide/` and
  `.../euclide/euclide.html` (plain HTTP only; HTTPS refused). Source:
  `https://github.com/svart-riddare/euclide` (C++, last push 2021-09-13; the `master` branch is
  a rewrite, the 1.x code is on `branches/archives`).
- **What I read:** the help file in full (v1.01 help page for release 1.11); the home page;
  `euclide/source/euclide.cpp` (the deduction loop) and the comments and headers of
  `partitions.h/.cpp`; the repo file tree.
- **Problem solved:** orthodox shortest proof games (SPGs) with a *given number of half-moves*.
  The help file says it was built to "solve exactly orthodox proofgames given a position and a
  number of halfmoves". Its purpose is to verify that a composed problem has a unique solution.
- **Algorithm** (help file, "Random notes"; **implemented**):
  1. Preliminary analysis: deductions read straight off the position.
  2. Strategy enumeration: permutations of "which piece is which, which captured which, which
     promoted where". The user-constraint syntax shows a strategy is, for each of the 32 men,
     `Piece[=Promotion]->Square[(Capture)]`: a full *destiny* assignment.
  3. Partial analysis of move dependencies: rebuilds fragments of the game and orders moves
     within them. The author calls this part unique to Euclide.
  4. Forward search over moves, with branches cut using part 3.
  The rewrite (`euclide.cpp`) iterates to a fixpoint. Per side:
  `freeMoves = moves − Σ requiredMoves` and
  `freeCaptures = capturedPieces(opponent) − Σ requiredCaptures`; if either is negative there is
  no solution. **Partitions** group men with target squares and capture squares and prune when a
  partition has fewer men than destinations (a Hall-type condition). **Tandems** are pairwise
  mutual obstructions with a joint move cost. **Triangulation** is a parity argument on spare
  moves.
- **Soundness/completeness:** within the given move budget it is meant to be exhaustive (that is
  what "C+" means for composers). The help file lists "No solution for a valid problem" among the
  possible bug outcomes and says the code has not been tested extensively. It also warns that
  solutions found under user constraints are not C+. No proofs are given.
- **Speed:** a 26-move SPG solved in under 10 minutes (2001, 1.3 GHz). Slow when many captured
  pieces are promoted, because parts 1 and 2 are separate.
- **What it changes for us:**
  (a) Almost everything Euclide prunes with is *move-count* reasoning (required moves ≤ budget,
  tandems, triangulation). That has no force for legality, where game length is unbounded. What
  transfers is the *capture-budget* reasoning (`freeCaptures < 0`) and the Hall-type partition
  test on targets. Texel already has both in stronger form (Hungarian pawn-capture assignment,
  proof kernel, `moveAP`). Part 3, move-dependency analysis, is the closest published idea to the
  "move-ordering deadlocks" in texel's 17 manual proofs, but it is budget-based and undocumented
  beyond the help file.
  (b) Nothing countable.
  **Bonus:** `problems/` in the repo holds SPG test sets with expected outputs
  (`natch-test-problems.txt`, `no-captures.txt`, `single-capture.txt`, `edupuis.txt`, and fairy
  sets). Presumably most orthodox diagrams there are **legal** positions with a known proof game
  (keep only those whose `.output.txt` shows a solution). That makes a free false-rejection test
  set for texel stage 1 (see Implications #3). I only listed the files; I have not read their
  contents.

### 1.2 Natch (Pascal Wassong)
- **URLs:** `http://natch.free.fr/Natch.html` and `Natch_fr.html` (plain HTTP). Version 3.3
  (April 2020), GPL v2, source tarball `Natch/Natch-3.3.tar.gz`. **Not downloaded**: downloading a
  file needs the user's permission.
- **What I read:** both pages in full. They contain no algorithm description. The only
  second-hand statement is Euclide's help file: Natch does the preliminary analysis and the
  strategy (destiny) enumeration simultaneously, and Euclide was inspired by watching Natch at
  work. Natch has an option `-k` (per that help file), which Dupuis compares to Euclide's part 3.
- **Establishes:** SPG solving within a move budget (**implemented**). Example: a 23-move
  Frolkin-theme SPG solved in 3 s on an Athlon XP. The page also warns that for some positions
  "Natch needs days, if not weeks".
- **What it changes for us:** (a) same limitation as Euclide: built for a move budget. (b)
  nothing. If the lead wants Natch's deduction rules, reading the GPL source is the only route,
  and it needs permission to download the tarball.

### 1.3 Jacobi (François Labelle)
- **URL:** `https://wismuth.com/jacobi/`, C engine compiled to WebAssembly; C source private;
  CC BY-ND.
- **What I read:** home page and changelog.
- **Establishes:** fairy-chess SPG solver; it "solves fairy proof games faster than Popeye in
  most cases". The page expects it to be slower than Natch or Euclide on orthodox SPGs. The
  changelog mentions pawn-structure analysis, doubled pawns, "obstacle pawns", capture squares
  from constraints, and fixes for missing solutions. No soundness claims (**implemented**).
- **What it changes for us:** nothing directly. It confirms that composer solvers work within a
  budget and are not legality deciders.

### 1.4 Popeye
- **URL:** `https://github.com/thomas-maeder/popeye`.
- **What I read:** `solving/proofgames.c` (header and function list) and
  `optimisations/intelligent/proof.c` (function list and the `Impossible()` pruning test).
- **Establishes (implemented):** forward search to depth n, with a goal-reachability guard.
  `Impossible()` prunes on too many pawns captured or promoted, too many pieces captured, not
  enough moves left to make the required captures, a blocked piece captured, an unmoved
  second-rank or seventh-rank pawn having moved, and finally `ArrangePawns` / `ArrangePieces`
  (minimum moves to bring pawns and pieces to targets under a capture allowance) compared with
  the moves left.
- **What it changes for us:** nothing new. It is the same capture-budget and move-budget family
  as Euclide, weaker than texel's kernel.

### 1.5 Retractor 2.0 (Theodore Hwa, with Chad Whipkey for 1.0)
- **URLs:** `https://github.com/hwatheod/retractor`, hosted at `hwatheod.github.io/retractor`.
  The announcement on the Retros mailing list (pairlist1.pair.net, April 2021) timed out for me.
  The search snippet says it is a JavaScript port of the 1998 Windows program, and that its
  author named more general detection of illegal retro-cages as a needed improvement (snippet,
  not read).
- **What I read:** the README, which calls it "a Javascript application for exploring retrograde
  analysis chess problems"; the repo file tree; the outline of `legalityChecker.js`
  (`isPositionLegalInternal`) and `pawnCaptures.js`.
- **Establishes (implemented, no soundness claim):** a static legality checker with these rules:
  too many pawns or units; side not to move in check; more than 2 checkers; check by a frozen
  (unmoved) pawn; impossible double checks (`checkIllegalDoubleCheck`, including discovered
  double check by an en passant capture, `canDiscoverEnPassantCheck`); bishop colours;
  retro-**cages** (`checkIllegalCage`, `verifyCage.js`, with some common cases hard-coded); a
  king inside an enemy pawn cage; promotion-file feasibility (no promotion on a square with a
  frozen piece, or where all escape squares are held by enemy pawns); an impossible pawn
  structure; too many captures. Pawn captures: a single-colour **Hungarian** assignment of pawns
  to files (solved as if the board were vertically infinite), then a two-colour best-first
  search over assignments with capture budgets, computing min white captures, min black captures
  and min total captures.
- **What it changes for us:**
  (a) A second, independent implementation of capture accounting and check geometry. Useful as a
  cross-check oracle for texel's static stage and for Tromp's `Legality.hs` double-check table.
  The *cage* rules (pieces provably locked in by frozen pawns) are static. Texel finds the same
  facts by search (blocked squares, deadlocks), so cage rules could cut stage-1 time if stage 1
  is a cost bottleneck. Each rule needs the CLAIMS.md treatment before use.
  (b) Nothing countable.

### 1.6 Other solvers named in the brief
- **Stelvio** (R. Aschwanden, Java, orthodox SPGs), **WinChloe** (C. Poisson) and the
  **Chess Problem Database Server** (PDB, Die Schwalbe, 428,703 problems as of Nov 2019): known
  only from the Wikipedia survey (source 6). None read beyond that.
- **"Teddy":** no program by that name turned up in three searches. Possibly a confusion with
  Retractor or WinChloe. Not pursued.

---

## 2. Retrograde analysis and legality: complexity, formalisation, conventions

### 2.1 Brunner, Demaine, Hendrickson, Wellman (2020), arXiv 2010.09271
- **Read:** ar5iv HTML (intro and retrograde section).
- **Establishes (proven):** on n×n boards, the problem "is it possible to reach that position from
  a starting position?" is **PSPACE-complete**. The start is a natural generalised initial
  array. Lemma 1.1 puts reachability and helpmate in PSPACE (NPSPACE = PSPACE). Hardness is by
  reduction from Subway Shuffle. The paper argues the problems are likely not in NP, citing
  Shitov. Castling and en passant are not discussed. Nothing is said about the fixed 8×8 board.
- **For us:** (a) no polynomial-time complete legality test exists for generalised chess unless
  P = PSPACE. That justifies texel's "relax, then search" design and says not to expect a finite
  list of static rules to be complete. For 8×8 the question is finite, so the result gives no
  practical bound. (b) Nothing.

### 2.2 Shitov (2014), arXiv 1409.1530
- **Read:** abstract page.
- **Establishes (proven):** there are n×n position pairs A→B, reachable from each other, for which
  every connecting sequence has length exp Θ(n). The positions are not reached from the standard
  start; kings are added afterwards.
- **For us:** background only. It is why proof games can't be bounded in length in general.

### 2.3 Althöfer (1989), ICCA Journal 12(2) — not read
- Publisher returned 403. A search snippet says the abstract asks whether a legal game leads from
  configuration A to B, and notes no program seemed available. Listed for completeness only.

### 2.4 Maliković (2008), Coq formalisation of retro analysis
- **Read:** full text (CECIIS 2008 proceedings PDF).
- **Establishes (implemented in Coq):** chess state and retro-move axioms in Coq; an Ltac tactic
  `One_Move` that generates retro moves; solutions of small Smullyan problems ("which side is
  white", "last n moves") as Coq goals. The heuristics are explicitly left out of the paper.
  About 5,500 lines of Coq.
- **For us:** (a) the only formal, machine-checked retro reasoning I found, and only at toy scale.
  It shows that *machine-checked illegality certificates* are conceptually possible (relevant to
  the unchecked manual proofs, existing-work.md §3.3 item 4), but it gives nothing usable at our
  scale. (b) Nothing. It cites K. F. White's 1990 MS thesis on a production-system retro analyser
  (not read).

### 2.5 Keym, castling and en passant in the Codex (Janko Retro Corner)
- **Read:** `https://www.janko.at/Retros/Glossary/Castling-and-En-passant.htm` (Die Schwalbe 2010,
  updated 2011).
- **Establishes (convention plus worked examples):** composition conventions, Codex Art. 16: the
  castling convention ("castling is permitted unless it can be proved that it is not
  permissible"), the en passant convention, PRA, RS, AP, SPRA. The useful content for us is the
  examples of **mutually dependent rights**: two castlings that exclude each other; castling
  rights that force the last move to be a double step (so an ep right follows); two ep rights
  that exclude each other; rights excluded by history (a promoted piece from an edge pawn, a king
  or rook that captured).
- **For us:** our definition (DECISIONS.md) fixes the rights as part of the position, so
  composition conventions don't apply. But the examples are a ready-made **test set for joint
  rights**: diagrams where each right is achievable alone but not together. Texel must reject the
  combined FEN; a Tromp-style ranking counts it. (a) test cases; (b) not countable as such, since
  joint-rights legality depends on history.

### 2.6 Forum discussions of legality checking (sources 20–23)
- **Tromp, talkchess t=77685, page 2 (30 Jul 2021):** breakdown of 10M random `cpr` positions by
  his checker: both kings in check 59% (including 10% adjacent kings), side not to move in check
  17%, unsupported monochromatic bishop promotion 8%, illegal triple check 3%, illegal double
  check 3%; 90% "definitely illegal" in total. Later posts on that page include Ajedrecista's
  review of the `minDist` double-check table (pawn+queen and pawn+rook double checks can arise
  when a pawn captures onto the line). On page 4, a `Legality.hs` bug (Dec 2021) made rare legal
  positions illegal; the fix added 170 candidates to the 1M sample.
- **Tromp, t=84719 (Jan 2025):** a complete list of illegality reasons is practically impossible
  to write, and "the corresponding events are not independent". So there is no product formula
  for the legal fraction.
- **Österlund, revmoves thread (Dec 2021):** RevMoveGen does not check pawn-structure feasibility;
  his separate capture-only kernel analysis can take seconds; A* often fails on difficult
  problems by running out of memory.
- **"Position Legally Reachable?" (2017):** the participants note that SPG solvers (Natch,
  Euclide) look for shortest games, which differs from legality checking. No algorithm emerged.
- **For us:** the 59% + 17% figures matter for Implications #2 (they imply about 76% of `cpr`
  draws have the side not to move in check: ESTIMATED from a forum post, to re-measure). No forum
  source describes an illegality method beyond texel's.

### 2.7 Tromp's HN comment (origin of the proof kernel)
- **Read:** `news.ycombinator.com/item?id=28424931`, tromp, 5 Sep 2021, plus his 12 Sep reply.
- **Establishes (heuristic proposal):** a "proof game kernel" is the subsequence of pawn moves,
  promotions and pawn captures. Pawn structure is abstracted to the per-file colour order of
  pawns, and many of the 381 hand-classified illegal positions fail simply because no kernel
  reaches their pawn structure. No soundness argument is written out. Österlund's proofgame.md
  cites this comment as the origin of the idea.

---

## 3. Pawn-structure and capture-assignment reasoning

### 3.1 McDonagh (2022), arXiv 2202.00428
- **Read:** full text, via my PDF extractor (9 pages).
- **Establishes:**
  - Theorem 2.1 (**stated, with a one-line justification**): a single-colour pawn diagram, with
    pawns allowed unlimited diagonal advances ("capturing empty squares"), is reachable iff the
    bipartite graph from pawn squares to their possible starting files has a perfect matching on
    the pawn side. It can be checked greedily (earliest deadline first).
  - An exact **inclusion–exclusion count** of unreachable single-side diagrams over
    "Hall-violating" file intervals and their pawn-square cones. Sanity-checked against brute
    force with OR-Tools for n ≤ 7. Table 1: on 8×8 there are **20,217,623 unreachable
    single-side diagrams (4.35%)**, computed in 3 s; 10×10 takes about 4 h. Code:
    `github.com/ctmcdo/epiphainein` (not read).
- **For us:**
  (a) This is the relaxed, infinite-captures version of texel's pawn-cone test. It is sound but
  weaker, since we have finite capture budgets and two colours.
  (b) **Important precedent:** a pawn-reachability constraint counted *exactly* by
  inclusion–exclusion, not just checked per position. The structure (start-file sets are
  intervals, so Hall violators can be taken to be file intervals) is what makes it countable. A
  budgeted version (minimum total file displacement ≤ number of captured enemy men) is the
  natural next step. That is a min-cost matching whose cost is the sum of |file shifts|.
  CONJECTURED: for one colour it is still interval-structured and countable by DP over files.

### 3.2 Gourion (2022, v2 2025), arXiv 2112.09386
- **Read:** arXiv HTML v2 (method and computation sections).
- **Establishes (computer-assisted count; the counting is exact, the result is an upper bound):**
  fewer than 4×10^37 legal diagrams without promotion (computed total ≈ 3.7422×10^37). Method:
  - Diagrams are partitioned by quadruplet (white pieces, black pieces, white pawns, black pawns).
  - For ≥ 24 men, **pawn classes** are enumerated: the ordered per-file colour sequence of
    pawns, propagated forward from the start through the capture rules, with duplicates removed.
    That is exactly the pawn-column abstraction of texel's proof kernel, restricted to no
    promotions.
  - Each class contributes Π C(6, k_i) pawn placements, times combinatorial piece placements
    (bishop colours handled; adjacent kings excluded only for ≤ 23 men).
  - Checks are **not** excluded.
  - Cost: (7,7,7,7) took 9 s with 122,524 classes; (5,5,7,7) took over 8 h with 31,265,498
    classes (MATLAB).
- **For us (b), highest value:** proof that kernel-style pawn-column reachability can be
  **enumerated and counted exactly** per material. The ratio to Tromp's no-promotion diagram
  bound (2.8914×10^39, `CountNoProms.hs`) is ≈ 77 (COMPUTED here from the two published totals;
  definitions still to be checked by the counting agent). That suggests pawn-structure
  reachability carries most of the slack in Tromp-style bounds, at least without promotions.
  Extending the class enumeration to promotions (spare-pawn and promotion accounting as in
  texel's kernel) is the obvious research step. See Implications #1.

### 3.3 Texel (local) versus the above
Texel's stage-1 static test (8×8 Hungarian pawn-capture assignment, pawn cones with truncation by
capture budget, blocked squares) plus the exhaustive proof-kernel search plus the extended-kernel
CSP is strictly richer than every published pawn method I found: Euclide and Popeye
(capture-count budgets), Retractor (Hungarian plus best-first), McDonagh (infinite-capture Hall
test), Gourion (kernel pawn classes without promotions, no rank or bishop-square CSP). **No
published source proves the soundness of any of these beyond McDonagh's one-line Theorem 2.1.**
Texel's own argument (every legal game maps to a kernel) is the strongest stated justification.

### 3.4 pawn-bfs (Entriken)
- **Read:** README. BFS over pawn diagrams with per-record "moves left" and minimum-captures
  curves, folded by symmetry. **Unfinished**; the README lists known bugs. No counts reported.
- **For us:** none, beyond confirming the approach has been tried.

---

## 4. Counting under constraints

### 4.1 Kryukov NULP and OEIS A318266
- **Read:** `https://kirill-kryukov.com/chess/nulp/` (updated 2025-03-05) and OEIS A318266.
- **Establishes (exact enumeration, implemented; no independent verification listed on the
  page):** counts of "unique legal positions" by number of men, symmetry-reduced: 2 → 462,
  3 → 368,079, 4 → 125,246,598, 5 → 25,912,594,054, 6 → 3,787,154,440,416,
  7 → 423,836,835,667,331, 8 → 38,176,306,877,748,245; total ≤ 8 men
  38,603,956,906,065,185. A position is illegal **only** if: a side doesn't have exactly one
  king; a pawn is on its promotion rank; a pawn is behind its starting rank; or the side to move
  can capture the enemy king. Full reachability is called "prohibitively expensive". Castling
  and ep rights are included and broken down. The ep square is counted **even when the ep
  capture is illegal** (unlike texel and Labelle). OEIS gives an unreachable example (Ka1 vs
  Kc3, Qc2, Qb3) that is still counted, and derives a(2) = 462 from the 3,612 non-adjacent king
  placements.
- **Cross-check (source 13, read):** de Man's new Syzygy generator matches Kryukov's per-table
  counts for castling-free tables (for example KNNNNvKQ = 20,322,111,804). A KQRvKQR difference
  (3,239,241,501 vs 3,211,734,620) was tentatively put down to castling-rights positions.
- **For us:** (b) "side not to move is not in check" **has** been counted exactly, but only by
  brute-force enumeration over each material, up to 8 men. No source gives a combinatorial
  method that scales to 32 men with blocking sliders. The NULP tables (with an ep and symmetry
  adjustment) are a ready **test oracle** for any check-exclusion counting code we write.

### 4.2 Nonattacking-placement counting (q-Queens series; Kotěšovec)
- **Read:** abstract of Chaiken–Hanusa–Zaslavsky, *A q-Queens Problem I* (EJC 21(3) P3.33, 2014).
  Counts of nonattacking placements of riders are quasipolynomials in board size (Ehrhart theory
  of inside-out polytopes). The abstract does not say whether intermediate pieces block attacks;
  the line-based framing suggests not (my inference). Kotěšovec's book was **not read**; search
  snippets say its formulas were mostly found empirically.
- **For us:** low. Our constraint is a *single* king being unattacked, with blocking by arbitrary
  other men, not pairwise nonattack among identical riders. See Implications #6 for a
  generating-function idea of our own (CONJECTURED).

### 4.3 Labelle: exact counts by ply
- **Read:** `wismuth.com/chess/statistics-positions.html`.
- **Establishes (computed; method and verification not stated on the page):** distinct positions
  after exactly n plies (OEIS A083276): 1, 20, 400, 5,362, 72,078, 822,518, 9,417,681,
  96,400,068, 988,187,354, 9,183,421,888, 85,375,278,064, 726,155,461,002 (n = 0..11). Also
  uniquely realisable counts (A089957). The position definition matches FIDE 9.2 and ours: the ep
  square is recorded only when a legal ep capture exists.
- **For us:** (b) the only exact counts of a natural *reachable* subset (Level 3 flavour), and a
  check on our move generator and ep convention. (a) Every one of those positions is legal, so
  "all positions at ply ≤ 5" (≈ 0.9M) is an exhaustive false-rejection test for texel stage 1
  (Implications #3).

### 4.4 Tromp, "John's Chess Playground"
- **Read.** It describes his older bounds: under 2^155 positions, a Haskell multinomial count
  over armies with ep and castling handled by fixing pawns and rooks; and a 7.73×10^45 program
  flagged as needing documentation. Chinchalkar 1996 (10^46.25) is cited. Nothing about
  excluding checks.

---

## Implications (ranked by expected value for this project)

**0. Framing for the lead (our analysis, PROVEN by inspection of the estimator).** In
Österlund's two-stage estimator N·(C/n)·(H/m), any *sound* cheap filter can be applied to raw
draws without being counted. Only N (the sampled space) must be known exactly. So an exactly
counted constraint helps the *estimate* only by cutting raw-draw cost per surviving candidate,
roughly 1/0.095 ≈ 10.5 unranks per `Legality.hs` survivor in Tromp's space. Exact counting matters
mainly for (i) rigorous upper bounds (opportunity 3) and (ii) exact subset counts (Level 3).
Decide #2 and #6 only after measuring unrank cost against stage-1 cost
(`experiments/014-stage1-cost` may already measure the latter).

1. **Counted pawn-class stage (H for bounds and N/L; research-sized).** Replace Tromp's
   `guard` / `oppose` / `sandwich` / `pawn` stages with an exact enumeration of kernel-reachable
   per-file pawn orders (Gourion's pawn classes), weighted by Π C(6, k_i). Smaller first version:
   no promotions. Reproduce Gourion's 3.7422×10^37 independently; that checks both his work and
   ours, and the ≈ 77× gap to `CountNoProms.hs` says the payoff is large. Then extend to
   promotions with texel's kernel transitions (spare pawns, promotion files, the trapped-bishop
   rule only if it can be made static). Changes: a rigorous bound and a smaller N/L. Risk: the
   class count with promotions; ep and multiplicity bookkeeping.
2. **Measure the share of checks in `cpr` before anything else (cheap).** Tromp's forum figures
   imply about 76% of `cpr` draws have the side not to move in check (59% both, 17% only that
   side): ESTIMATED; re-measure with `Legality.hs` on our own sample. If raw-draw cost matters
   (per #0), a check-free counted space would be about 4× smaller (N/L ≈ 18 → ≈ 4.3).
3. **Free false-rejection test corpora for texel stage 1 (cheap, high value for C11-type
   soundness).**
   (i) All positions reachable in ≤ 4 or ≤ 5 plies (72,078 and 822,518 at exactly 4 and 5 plies),
   generated by our own forward enumeration. Reproducing A083276 also checks our ep convention.
   (ii) The orthodox SPG diagrams in Euclide's `problems/*.txt`, keeping those whose
   `.output.txt` shows a solution.
   (iii) Keym's mutually-dependent-rights diagrams, for the castling and ep logic.
   (iv) Janko's "Last Single Move" collection, which Hwa used as a benchmark (snippet only; not
   read). It targets exactly the last-move-analysis code where C9 and C10 lived.
   Any `illegal:` verdict on (i), or on a solved diagram in (ii), is a bug by definition.
4. **Cheap static rules as a pre-stage-1 filter (M; only if stage-1 time is the bottleneck).**
   Candidates from Retractor: retro-cage verification, king inside an enemy pawn cage, check by
   an unmoved pawn, en passant discovered-double-check geometry, promotion-file exclusion by
   frozen pieces or enemy-pawn-held escape squares. Each needs a precise statement, a test
   against texel (which should already reject these, more slowly) and a CLAIMS.md entry.
   Cross-check Tromp's `minDist` double-check table against Retractor's `checkIllegalDoubleCheck`
   (Ajedrecista's pawn+Q/R remark).
5. **The residual hard cases (17 manual proofs, unknowns): low expected value from the
   literature.** No published automated method beyond texel addresses move-order deadlocks for
   unbounded games. Euclide's part 3 (move dependencies) and tandems are the nearest ideas but
   depend on a move budget. Formal certificates exist only at toy scale (Maliković). Recommend
   recording the manual proofs as structured claims rather than chasing automation.
6. **Exact check-exclusion count (M for bounds, L for the estimate).** No source does this for
   32 men. Our idea (CONJECTURED): for a fixed square of the king not to move, its 8 rays and 8
   knight squares are pairwise disjoint. "Not attacked" is then a product of per-ray
   first-blocker conditions plus knight-square and pawn-square conditions, so the count is a
   generating-function convolution followed by a multinomial over the free squares. The obstacle
   is coupling with Tromp's file-based pawn stages (pawns block rays and give checks). Validate
   any implementation on NULP's ≤ 8-man tables after adjusting for symmetry and the ep
   convention.
7. **Single-colour budgeted Hall/interval counting (M, small project).** Extend McDonagh's
   inclusion–exclusion to a finite capture budget per colour. It would give an exactly countable,
   provably sound per-colour pawn constraint. It is weaker than #1 but much simpler, and a good
   warm-up whose results can be checked against texel's cones.

---

## Appendix: interesting but not useful for counts

- PSPACE-completeness (2.1) and exponential distances (2.2): they explain why no finite rule list
  is complete, but give nothing for 8×8.
- Composer conventions (Codex Art. 16: PRA, RS, AP): irrelevant to our FEN-based definition
  except as test cases.
- Rotaris (2022) treats *solo-chess puzzles* as a PDDL planning problem (Fast Downward too slow;
  a domain-specific best-first search with a memory bottleneck). It is not about reachability
  from the start.
- Popeye and Jacobi internals: confirm the move-budget design and nothing more.
- Forum estimate of checkmate positions (Österlund, Jan 2025): ≈ 3.81% of legal sample
  positions, so ≈ 1.84×10^43, ignoring multiplicity as he notes. Not our question.
