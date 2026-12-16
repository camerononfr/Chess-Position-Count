# Literature on counting legal chess positions (session 3, 2026-12-04)

Merged by the lead from two subagent drafts, which are kept as the detailed source notes:
- `notes/literature-counting.md` (counts, bounds, exact subset counts; subagent L1)
- `notes/literature-methods.md` (legality checking, retrograde analysis, proof-game solvers, countable
  constraints; subagent L2)

**How far to trust this file.** L1 and L2 read the sources; the "Read" column says how (FULL = full
text, LOCAL = our copy in `external/`, SUMMARY = through a fetch tool that returns a model-written
summary, with long numbers re-requested digit by digit; ABSTRACT; SECONDARY = only cited by others).
A third agent (L3, which did not write either draft) re-fetched three pages: Gourion's arXiv abstract
(bound "less than 4 × 10^37", v2 16 Jan 2025: **matches**), Tromp's chess page (7728772977965919677164873487685453137329736522,
which the page says needs better documentation to be verifiable; 45193640626062205213735739171550309047984050718;
Entriken's 23937533792747905898433845980097921846050276105440; Chinchalkar only as ~10^46.25: **all match**), and
McDonagh's arXiv abstract (title and author match; the exact count 20,217,623 is not in the abstract, so
**not re-checked**). Everything else here is as read by L1/L2 and not independently re-checked.

## What each source established

| Source | Year | Result | Kind | Object counted | Read |
|---|---|---|---|---|---|
| Shannon, *Phil. Mag.* | 1950 | ≈10^43 (64!/(32!·8!²·2⁶) = 4.63e42) | order-of-magnitude remark | 32-man placements, no legality | FULL |
| Allis, PhD thesis | 1994 | ≤ 5e52; guesses ≈1e50 | bound without method | "reachable positions" | FULL (chess part) |
| Chinchalkar, *ICCA J.* 19(3) | 1996 | 1.77894e46 | upper bound | positions | SECONDARY (+ his code, SUMMARY) |
| Entriken (newsgroup / GitHub) | 2006-07 | 2.39e49 (diagrams); 2.46e46 (no castling/e.p.) | upper bounds | diagrams / positions | SECONDARY / SUMMARY |
| Tromp, chess web page | ~2010-? | 4.519e46 (Haskell program); 7.729e45 ("needs better documentation to be considered verifiable") | upper bounds | positions | SUMMARY, re-checked by L3 |
| Tromp, ChessPositionRanking | 2021-26 | N = 8.7267e45 (ranking); 8.7279e45 (CountChess at e7882b7); 2.89e39 diagrams without promotion; estimate 4.82193e44 ± 0.0275e44 (2M sample, texel) | bounds + estimate | FEN without counters | LOCAL (we reproduced all three counts natively) |
| Österlund, texel `numlegal.md`, `estimator.tex`; talkchess 2026-09-26 | 2026 | 4.823692e44, 95% CI [4.819822, 4.827561]e44, from 2.746e15 draws, 6.03e6 stage-1 candidates, 1e5 stage-2 | estimate | same definition as ours | LOCAL (recomputed in session 1) + SUMMARY |
| Steinerberger, *IJGT* 44(3) | 2015 | ≤ 2e40 (abstract), ≈1.53e40 as cited | upper bound | positions without promotion | ABSTRACT |
| Gourion, *ICGA J.* 44(2); arXiv 2112.09386 v2 | 2022/25 | ≤ 3.7422e37 (abstract: < 4e37); conjectures 1e37-3.5e37 | upper bound + conjecture | **diagrams** without promotion (no STM/castling/e.p.) | FULL (bound re-checked by L3) |
| McDonagh, arXiv 2202.00428 | 2022 | single-side pawn diagram reachable (unlimited captures) iff a matching to start files exists; counts unreachable ones by inclusion-exclusion (20,217,623 on 8×8 per L2) | theorem + exact count | one colour's pawns | L2: FULL?; L3: abstract only |
| Labelle; OEIS A083276, A048987 | to 2022 | exact number of distinct positions after n plies for n ≤ 11 (a(11) = 726,155,461,002); games to ply 15 | exact counts | positions, e.p. only if legally capturable (our convention) | SUMMARY |
| Kryukov NULP; OEIS A318266 | 2013-25 | exact counts of statically legal positions with ≤ 8 men (7 men: 423,836,835,667,331) | exact, **different object** | static legality, symmetry-reduced, weaker e.p. rule; no reachability | SUMMARY |
| Brunner, Demaine et al., arXiv 2010.09271 | 2020 | retrograde problems on n×n boards PSPACE-hard | complexity | generalized chess | (cited by Tromp; L2 read) |
| Proof-game solvers: Euclide, Natch, Jacobi, Popeye, Retractor | 1990s-2020s | shortest proof games / retractions **with a fixed move budget** | software | composed problems | L2: docs/help files, SUMMARY |
| Ishii & Tanaka, arXiv 2409.00129, 2604.06189 | 2024/26 | shogi positions (6.5506 ± 0.0033)e68 from ~5e9 samples | estimate (method comparator) | shogi | SUMMARY |

## What it changes for us
1. **Benchmarks stand.** Nothing newer than Österlund (2026) and Tromp (2022 estimate, 2026 count fix)
   was found. Tromp's 7.729e45 bound is smaller than 8.73e45 but self-declared unverifiable; our
   session-3 bishop-colour count (experiment 015) gives a documented smaller one (see CLAIMS C16).
2. **Texel is the only published tool that proves random positions illegal.** The proof-game solvers
   all assume a move budget, which random positions don't have; their capture-budget reasoning is
   already inside texel's proof kernel in a stronger form (L2). So no off-the-shelf method will speed
   up or replace stage 1.
3. **For positions without promotion, pawn structure is the whole story.** Gourion's class counting is
   77× below Tromp's no-promotion count. In the full space, pawn constraints matter much less (our
   experiment 013: the pawn-file capture rule removes 3.3% of Tromp's space; texel's "No proof kernel"
   residue is 2.1%), because typical urpositions have ~10 promotions and few pawns.
4. **Excluding "side not to move in check" has never been counted for 32 men**, only brute-forced up
   to 8 men (Kryukov). L2's sketch (per-ray first-blocker conditions are independent for a fixed king
   square) is plausible but collides with Tromp's file-based pawn stages.
5. **Free test corpora for stage-1 soundness** (L2): all positions within 4-5 plies (our own
   enumeration, checkable against A083276), Euclide's solved proof-game problems, Keym's castling/e.p.
   examples, Janko's "last single move" problems. Any `illegal:` verdict on them is a texel bug.

## Answers to the session-3 questions

### Most promising realistic route to Level 2 (a tighter, independently checkable estimate)
**A two-stage estimator in Tromp's space, driven by a fast exact sampler, with our static rules and a
C9/C10-fixed texel stage 1, and a stage-2 subsample of full proof searches.** (ESTIMATED costs from
experiments 013/014, this session.)
- Tromp's space needs ~18 draws per legal position against Österlund's ~4.6e8, and only 8.3% of draws
  survive our static rules (0 false rejections on 113,466 legal positions). Stage 1 rejects all but
  ~0.02% of the illegal survivors (Tromp's 23 manual cases in 190k), so stage 2 contributes little
  variance, as in Österlund's run.
- Matching Österlund's CI needs ~1.0e8 draws; a CI three times narrower needs ~9.2e8.
- Cost per draw: unranking 2-6 ms in our Node port (native `cpr` batches have a ~20-minute fixed
  cost); static rules 0.03 ms; texel stage 1 ~21 ms on each survivor, i.e. ~1.7 ms per draw. A
  hierarchical sampler that picks Tromp's choices by exact counts and places pawns and pieces by
  uniform permutations should cost microseconds per draw. Then 9.2e8 draws ≈ 1.6e6 CPU-seconds ≈
  1.5 days on this machine's 12 threads (ESTIMATED, assumes the 21 ms stage-1 figure holds at scale).
- Shrinking the space by an exact count helps little here: even an exact count of the 74% of the
  space where the side not to move is in check would cut CPU by only ~18% once draws are cheap
  (experiment 013, `value_of_constraints_output.txt`).
- Independence: a different sampled space, different static filter and a fixed stage 1 make it a
  genuinely independent check of 4.8237e44. L1's multiplicity-thinning idea or Tromp's
  1/m weighting both work; the e.p. slice C6 must be sampled from the CountChess (HEAD) space or
  corrected as in C7.

### Most promising route to a Level 3 exact count of a well-defined subset
**All legal positions with at most k men (k = 3, then 4, then 5), counted exactly under our definition
(STM, castling, strictly legal e.p., reachability from the start).** (CONJECTURED feasibility.)
- Enumeration is small: ≤ 5 men is ~1e10-1e11 raw positions; Kryukov's static-legal counts give an
  external (different-convention) cross-check per material.
- Legality: with few men, material and pawn budgets are slack, so illegality comes from retro
  geometry (impossible checks and double checks, e.p. needing a double push, castling with king/rook
  at home). Plan: (i) static + 1-ply retro rules prove most illegal positions; (ii) legality by
  forward closure: within one material signature, positions linked by non-capturing moves are all
  legal once one is (texel proves a few seeds per connected component); positions whose last move
  must have been a capture need a legal predecessor with one more man; (iii) texel and manual work
  on the small residue.
- Alternatives considered: positions within n = 12 plies (exact but ~6e12 positions and far from the
  total); 32-man positions (needs new theory); the no-promotion subset (only an *estimate* is
  realistic: sample Gourion's class space, which nobody has done yet, a good Level-2-style side
  project).
