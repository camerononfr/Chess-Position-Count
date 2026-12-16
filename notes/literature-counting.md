# Literature: counting legal chess positions, upper bounds, exact subset counts (draft)

Draft by the literature subagent for "counting / bounds / exact subsets", 2026-12-03/04. The lead will merge it into
`notes/literature.md`. Legality-checking, retrograde and proof-game methods are covered by the other agent and appear
here only in passing.

## How this was read (integrity note)

- **FULL**: we read the full text ourselves. Shannon 1950, Allis 1994 and Gourion 2022/25 were fetched as PDFs and
  converted with `pdftotext` (scratch copies only, nothing saved in the project).
- **LOCAL**: a local copy in `external/` that we read.
- **SUMMARY**: read through the WebFetch tool. It returns a summary of the page written by a model, not the raw text.
  We asked again for every long integer to be copied character by character, and the long integers below come from
  those answers. Smaller details from SUMMARY sources may contain paraphrase errors.
- **ABSTRACT**: abstract only, because the full text is paywalled.
- **SECONDARY**: known only from how other sources cite it.
- "COMPUTED here" means we did the arithmetic in this session with Node `BigInt` or floats. We re-ran no upstream
  program, in particular neither Chinchalkar's nor Tromp's code.

## Summary table

| # | Source | Year | Number | Kind | Object counted (STM / castling / e.p. / reachable?) | Read? |
|---|---|---|---|---|---|---|
| 1 | Shannon, *Phil. Mag.* | 1950 | 64!/(32!(8!)²(2!)⁶) ≈ 10^43 (= 4.6347e42, COMPUTED here) | rough estimate, no bound | placements of all 32 men; no captures, promotions or legality. His *definition* of a position includes STM, castling, e.p. and the 50-move counter. | FULL |
| 2 | Allis, PhD thesis | 1994 | upper bound 5e52; "true" value assumed ≈1e50 | upper bound (method not given) + guess | "legal positions reachable from the initial position" | FULL (chess section) |
| 3 | Chinchalkar, *ICCA J.* 19(3):181-183 | 1996 | 1.77894e46 (Tromp README); "~10^46.25" (Tromp web page) | upper bound | reachable positions; his code (as summarized) has STM, castling and e.p. factors | SECONDARY; code SUMMARY |
| 4a | Entriken, rec.games.chess.computer | 2006 | 23937533792747905898433845980097921846050276105440 ≈ 2.39e49 | upper bound | diagrams | SECONDARY (via Tromp page) |
| 4b | Entriken, draft README (fulldecent repo) | 2007-10 | 24639467089379915386890365075260915223928803040 ≈ 2.46e46 | upper bound | positions **without** castling or e.p. | SUMMARY |
| 5a | Tromp, tromp.github.io/chess | ~2010? | 45193640626062205213735739171550309047984050718 ≈ 4.52e46 (< 2^155) | upper bound | positions (STM, castling, e.p.) | SUMMARY |
| 5b | Tromp, same page | ? (CPW: "1998") | 7728772977965919677164873487685453137329736522 ≈ 7.73e45 | upper bound, self-described as not verifiable | positions | SUMMARY |
| 5c | Tromp, ChessPositionRanking (CPR) | 2021-22 | N = 8726713169886222032347729969256422370854716254 ≈ 8.73e45 | upper bound (urpositions, a multiset) | FEN without counters; e.p. only with a capturing pawn present | LOCAL |
| 5d | Tromp + Österlund (Texel) | 2022 | (4.82193 ± 0.02750)e44, 95% CI, n = 2e6 | estimate with CI | FEN without counters; e.p. only if a legal e.p. capture exists | LOCAL + forum SUMMARY |
| 5e | Tromp, CountNoProms.hs | 2021 | 2891398339895958031893456691621753206624 ≈ 2.89e39 | upper bound | diagrams without promotion | LOCAL |
| 6 | Österlund, texel `doc/numlegal.md` | 2026 | 4.823692e44, 95% CI [4.819822, 4.827561]e44 | estimate with CI | same as 5d | LOCAL + forum SUMMARY |
| 7 | Steinerberger, *IJGT* 44(3):761-767 | 2015 | ≤ 2e40 (abstract); ≈1.53e40 (as cited by Tromp and Gourion) | upper bound | positions/diagrams without promotion (Gourion: diagrams) | ABSTRACT |
| 8 | Gourion, *ICGA J.* 44(2); arXiv:2112.09386 | 2022 (v2 2025) | 3.7422e37; conjectures the truth is 1e37-3.5e37 | upper bound + conjecture | **diagrams** without promotion; "legal" = reachable | FULL |
| 9 | Labelle, "Statistics on chess positions" | to 2017 | exact distinct positions after n plies, n ≤ 11 (a(11) = 726155461002) | exact counts (small subsets) | FIDE 9.2 positions: STM, castling, e.p. only if legally capturable | SUMMARY |
| 10 | OEIS A083276 / A048987 | 2003-2022 | positions to ply 11; games to ply 15 (2015099950053364471960) | exact | as in 9 | SUMMARY |
| 11 | Kryukov, NULP | 2013-2025 | ≤8 men: 38,603,956,906,065,185 (7 men: 423,836,835,667,331) | exact count of a **different** object | static legality only; symmetry-reduced; e.p. right kept even when the capture is illegal | SUMMARY |
| 12 | Ishii & Tanaka, Minishogi / Shogi (arXiv 2409.00129, 2604.06189) | 2024, 2026 | shogi (6.5506 ± 0.0033)e68 | estimate (method comparator) | shogi positions | SUMMARY |
| 13 | Liftig, GitHub ChessUpperBound | 2011- | 2.394e49 (same digits as Entriken 2006) | loose upper bound | arrangements (diagrams) | SUMMARY |
| 14 | Wikipedia "Shannon number" | 2026 rev. | collects the above | secondary | - | SUMMARY |

---

## 1. Shannon (1950)

- **Citation**: C. E. Shannon, "Programming a Computer for Playing Chess", *Philosophical Magazine* Ser. 7, 41(314),
  March 1950. Read from the copy Tromp links: https://vision.unipv.it/IA1/ProgrammingaComputerforPlayingChess.pdf (FULL).
- **What it establishes**: In Section 2 Shannon defines a "position" as piece placement, side to move, whether kings and
  rooks have moved, "say, the last move" (for e.p.), and the count of moves since the last pawn move or capture. He sets
  threefold repetition aside. The size estimate comes in one sentence about a "dictionary" of all positions, which he
  puts "of the general order of 64!/32!(8!)²(2!)⁶, or roughly 10^43".
  COMPUTED here: 64!/(32!·8!·8!·2⁶) = 4634726695587809641192045982323285670400000 ≈ 4.63e42.
- **Method**: This is the number of ways to put all 32 men on 64 squares, with identical men treated as
  interchangeable. It has no captures, no promotions and no legality test. It is an order-of-magnitude remark, not a
  bound or an estimate with an error. The paper's 10^120 is a game-tree figure: about 10^3 possibilities per move pair
  over 40 moves.
- **Definition**: Shannon's position includes STM, castling, e.p. and the 50-move counter. His count ignores all of
  these and counts 32-man placements only.
- **For us**: History only. The figure is neither an upper nor a lower bound on our set. Gourion (2022, §2) makes the
  same point: Shannon's count undercounts because it ignores captures and promotions, and overcounts because it
  includes illegal pawn arrangements.

## 2. Allis (1994)

- **Citation**: L. V. Allis, *Searching for Solutions in Games and Artificial Intelligence*, PhD thesis, Maastricht
  1994. The fragrieu.free.fr URL Tromp links timed out. We read the Maastricht copy
  https://project.dke.maastrichtuniversity.nl/games/files/phd/SearchingForSolutions.pdf (FULL text of §6.2 and §6.3.9).
- **What it establishes**: §6.2 defines state-space complexity as the number of legal positions reachable from the
  initial position. §6.3.9 says the count includes positions after minor promotions and that "rules to determine the
  number of possible promotions" given captures produced an upper bound of 5×10^52. Allis notes that some of these are
  illegal (the side that just moved is in check) or unreachable, and so assumes the true value is close to 10^50. He
  calls the often-quoted 10^43 too low. The bound's derivation and code are not given.
- **Method worth noting**: §6.2 describes Monte Carlo legality sampling from a superset of known size, demonstrated on
  tic-tac-toe (10 × 1000 samples from 3^9 configurations, average 5,479 against the exact 5,478). That is Tromp's later
  method in its simplest form.
- **Contradictions**: Tromp's README suspects "a programming bug" behind Allis's numbers. Allis's 5e52 does not conflict
  with later bounds, since it is only looser. His 1e50 guess, however, is contradicted by every later upper bound
  (≤ 1.78e46). CPR's 8.73e45 is a bound on legal positions if CPR is complete (see `notes/existing-work.md` for the e.p.
  caveat), which also contradicts it.
- **For us**: History, and an early statement of the sampling method.

## 3. Chinchalkar (1996), with Entriken

- **Citation**: S. Chinchalkar, "An Upper Bound for the Number of Reachable Positions", *ICCA Journal* 19(3),
  pp. 181-183, 1996. Pages are as cited by Gourion and by Tromp's web page. **We did not read the paper**, which we
  could not find online; the Chessprogramming wiki lists it without pages.
- **Number**: Tromp's CPR README gives 1.77894E46. tromp.github.io gives "~10^46.25". Gourion gives ≈1.78e46.
  COMPUTED here: 10^46.25 = 1.7783e46, which is consistent.
- **Code**: Will Entriken's repo https://github.com/fulldecent/chess-upper-bound-armies (archived 2019) has a folder
  `1996 Chinchalkar/` containing `npos ORIG.c`, `npos.c` and a binary `npos`. We read a WebFetch summary of
  `npos ORIG.c` (SUMMARY) and did not run it. As summarized, the program:
  - enumerates per-side "armies" with promotions limited by missing pawns;
  - pairs armies using a capture-feasibility test;
  - counts pawn placements with special handling of files blocked by opposing pawns (15 placements per blocked file);
  - multiplies by castling factors (×3 with one rook, ×4 with two) and by an "enpassant and side-to-move" factor.

  So the bound covers positions including STM, castling and e.p. The code has no header comment and prints its total
  at run time. **Status: upper bound as stated by others. We have not checked it.**
- **Entriken's own bounds**:
  - The repo's `README` is a draft headed "Will Entriken - 2007-2010" (SUMMARY). It gives "Possible positions:
    24639467089379915386890365075260915223928803040" (log₂ 154.109), explicitly "ONLY INCLUDES WITHOUT CASTLING OR
    ENPASSENT". It reports 58,084,310 attainable army pairs.
  - Tromp's page credits Entriken (2006, rec.games.chess.computer) with a diagram bound of
    23937533792747905898433845980097921846050276105440 (≈ 2^164; COMPUTED log₂ = 164.03).
  - Aaron Liftig's independent hand derivation (GitHub `AaronLiftig/ChessUpperBound`, started 2011, SUMMARY) gives
    exactly the same 50-digit number. It uses only these constraints: one king each, no pawns on ranks 1 or 8, and
    promotions ≤ missing pawns. Two independent derivations of the same loose diagram bound agree.
- **For us**: None of these beats CPR, so they are history only. Chinchalkar's bound stays unverified because neither
  the paper nor a run of the code is in hand. Re-running `npos ORIG.c` would mean downloading and executing third-party
  code, which needs the user's permission.

## 4. John Tromp

### 4a. tromp.github.io/chess/chess.html (SUMMARY; long integers copied verbatim on request)

- **Haskell "armies" program**: an upper bound of 45193640626062205213735739171550309047984050718 positions (≈ 4.52e46,
  "less than 2^155"; COMPUTED log₂ = 154.98).
  - The same code prints 22124621884617108585387385940828998876019391612 diagrams.
  - It handles castling by fixing rooks and kings and handles e.p. by fixing pawns.
  - STM is a factor of 2.
  - Kings are split by whether they are on ranks 1/8, using weights (212, 1448, 1952). These are the same king-placement
    counts that appear as f₂(0,0), f₁(0,0) and f₀(0,0) in Gourion's Table 3.
  - This is the "~4.5e46" earlier Tromp bound mentioned in the brief.
- **"Significantly more complex" program**: an upper bound of 7728772977965919677164873487685453137329736522
  (≈ 7.73e45, 10^45.888, ~2^152.437; COMPUTED: matches). Tromp says it "requires much better documentation to be
  considered verifiable" and does not link the program. The Chessprogramming wiki calls it Tromp's 1998 bound
  (SUMMARY; date unconfirmed).
- **2021 estimate**: the page says the number of legal positions is "approximately 4.8 x 10^44" and points to CPR.

### 4b. ChessPositionRanking README (LOCAL, `external/ChessPositionRanking/README.md`, commit e7882b7)

This is covered in detail in `notes/existing-work.md`. Points relevant to the literature:
- **Upper bound N**: 8726713169886222032347729969256422370854716254 urpositions. CountChess.hs computes it in under
  10 s.
- **Sample history**:
  - n = 100: 3 legal, (2.6 ± 2.9)e44.
  - n = 10k: 538 legal and 385 illegal of 923 survivors, (4.59 ± 0.38)e44, using average 1/m = 0.97847.
  - n = 1M (#1): (4.79082 ± 0.03877)e44.
  - n = 1M (#2, random-1.2): (4.85304 ± 0.039)e44.
  - Combined n = 2M: **(4.82193 ± 0.02750)e44**.
- **King adjacency**: Avoiding adjacent kings "only improves the upper bound by 10%". This fits 5b: 7.73e45 / 8.73e45 =
  0.886 (COMPUTED), so the unverified smaller bound is probably mostly the king-adjacency saving (CONJECTURED).
- **Steinerberger**: The README says "approximately 1.53x10^40" diagrams with no promoted pawns, which CountNoProms
  improves to 2891398339895958031893456691621753206624 ≈ 2.89e39 by limiting unopposed pawns.
  - As the README says, CountNoProms counts **diagrams**: it has no STM, castling or e.p. It allows adjacent kings.
    Its bishop-pair factor is (spc+1)/(2(spc−1)) with integer `div`. Our reading is that this over-approximates the
    opposite-colour fraction 2wb/(spc(spc−1)) ≤ spc/(2(spc−1)), so it stays an upper bound, but we have not proved
    this (CONJECTURED).
- **Allis and Chinchalkar**: as in §2 and §3. **Bounties**: $256 / $128 / $64.

### 4c. Forum record (Tromp's posts)

- **talkchess "On the number of chess positions"** (t=77685, started 9 Jul 2021; SUMMARY of page 1 and page 5):
  - The first post gave N = 8726713455420041500060398901093942235339485278.
  - On 11 Jul 2021 Tromp corrected it to the current 8726713169886222032347729969256422370854716254. The old code
    mirrored the fixbr > fixwr cases, which is wrong with e.p.; the difference is 2.86e38 (COMPUTED).
  - He gave the no-castling, no-e.p. count as D = 4317116501858047620299900728599356147494556640 and said about 1.06% of
    N has castling or e.p. COMPUTED: 1 − 2D/N = 1.06%, which is consistent.
  - A 100-position hand check found about 8% legal, which he scaled to about 7e44.
  - 26 Apr 2022 (p=924987): the 2M result (4.822 ± 0.028)e44.
  - 3 Apr 2022 (p=923949): Österlund projected that a 100M sample would need about 100 days on 24 cores and leave about
    6,500 unresolved positions, so it would need better software.
- **chess.com "On the number of chess positions"** (Jul-Oct 2021; SUMMARY of pages 1 and 4):
  - Upper-bound buckets: 0 captures ≈ 4.4e33 and 4 captures ≈ 6.3e45 (largest). By promotions: 0 promotions ≈ 1.9e40,
    peak at 9 promotions ≈ 2.0e45.
  - The 10k results moved during review: 533 → 535 → 538 legal and 381 illegal (919 positions), giving **(4.48 ± 0.37)e44**
    (5 Oct 2021).
  - This **differs from the README** (923 positions, 385 illegal, (4.59 ± 0.38)e44). We think the change comes from
    averaging 1/m in the README instead of using 1/(average m), as the forum post apparently did (CONJECTURED). Gourion
    v1 cites 4.48 ± 0.37 and v2 cites 4.79 ± 0.04.
- **talkchess "The number of legal chess positions is ~ 4.8 * 10^44"** (t=84719, Jan 2025, 4 pages, SUMMARY):
  - Tromp called his older 7.729e45 bound obsolete because of CPR, even though it is numerically smaller.
  - He restated the 2M output.
  - Österlund argued that the sampling space must be small, since with 1e76 candidates the legal fraction would be
    about 5e-32.
  - On 20 Jan 2025 Österlund corrected a checkmate tally to 4,298 / 112,754 ≈ 3.81% of legal sampled positions, or
    about 1.84e43 mates. He said this ignores multiplicity.
  - Other posters gave nothing quantitative. One quoted "about 4e37 without promotion", which is Gourion's bound.
- **Hacker News**: an Algolia search of comments (SUMMARY) found Tromp comments from 2021 to 2026. They restate the
  figures above (e.g. "8.7E+45 is not sampling-based"; the 2021 story "estimated at 4.5x10^44 – proof games wanted").
  They contain nothing new.
- **Planned paper**: In Oct 2021 Tromp said he would write a paper. We found none in a web search.

## 5. Peter Österlund (texel)

- **`doc/numlegal.md`** (LOCAL, read in full) and **`doc/estimator.tex`** (LOCAL, structure skimmed; derivation
  summarized in `notes/existing-work.md` §4.2):
  - Sample space N = 2·3969·2^62·2^30·5^30·6 ≈ 2.19645e53, with multiplicity 1.
  - N₁ = 2,745,567,271,070,740 draws gave 60,538,165 FENs. Stage 1 (`proofgame -f`) marked 54,507,525 illegal and left
    C = 6,030,640 unknown.
  - A subsample of N₂ = 1e5 gave 99,983 legal (99,346 automatic, the rest semi-manual) and 17 illegal by manual proofs.
  - Result: **4.823692e44, SD 1.9743e41, 95% CI [4.819822, 4.827561]e44**. Stage 1 accounts for 98.985% of the
    variance.
  - It cites its 2022 estimate as talkchess p=924987, which is Tromp's post, so the "2022 estimate" is the joint
    Tromp/Österlund one.
- **talkchess "New estimate of the number of legal chess positions"** (t=86785, 26-27 Sep 2026; SUMMARY):
  - Announces the number above and says the CI is about 7.2× narrower than 2022.
  - Explains the factors: 3969 = king pairs with castling options, which he notes equals 63², possibly by coincidence;
    the 2^30 and 5^30 padding forces multiplicity 1; ≤ 5 e.p. files plus none gives 6.
  - **No replies from Tromp, and no critique, as of our read.**
  - COMPUTED: (Tromp's half-width / Österlund's)² = 50.5, so combining the two by inverse variance changes almost
    nothing. Österlund's whole CI lies inside Tromp's.
- **OEIS A083276 a(11) = 726,155,461,002** (positions after 11 plies): computed by Österlund on 22 Feb 2013 and verified
  by Labelle on 8 Jan 2017. We know this only from OEIS (SUMMARY) and did not read his "Computation of a(11)" post.
- **Status**: ESTIMATED, with CI. It depends on (i) Stage-1 soundness (no false "illegal"), (ii) the 17 manual proofs,
  and (iii) uniform sampling. See `notes/existing-work.md` §3.3 for the code-level caveats.

## 6. François Labelle and OEIS

- **"Statistics on chess positions"**, http://wismuth.com/chess/statistics-positions.html (SUMMARY; last updated
  19 Aug 2017; Gourion cites it as 2011).
  - **Definitions**: It sets out four meanings of "position". Its "position" is the FIDE Art. 9.2 notion (placement,
    STM, castling, e.p.), with the e.p. square recorded **only if an e.p. capture is legally possible**. This is the
    same convention as our DECISIONS and as texel's `fixupEPSquare`. "Diagram" means placement only.
  - **Exact tables** for n ≤ 11 plies: distinct positions (1, 20, 400, 5362, 72078, 822518, 9417681, 96400068,
    988187354, 9183421888, 85375278064, 726155461002); distinct diagrams (… 692390232505 at ply 11); uniquely realizable
    counts; diagrams with no shorter realization (616052245142 at ply 11); and checkmate diagrams to ply 13.
  - The page observes that summing the "no shorter realization" column over all n gives the number of legal
    **diagrams**. Its tables give no total and no bound.
  - The method is not described on the page.
- **OEIS A083276** ("Number of distinct chess positions after n plies", SUMMARY): terms n = 0..11 as above.
  - Credits: a(9) Byrne 2004, a(10) Wesolowski 2012 (confirmed by Byrne), a(11) Österlund 2013 (verified by Labelle
    2017).
  - A comment says the "erroneous" A057745 differs from it at ply 6 because of e.p. equivalence, which shows the e.p.
    convention matters even at ply 6.
  - **No a(12)** as of our read.
  - The sequence links an archived Scharnagl page with an estimate of about 2.28e46 positions, which we did not read.
- **OEIS A048987** (games after n plies, i.e. perft; SUMMARY): known to n = 15 (2015099950053364471960; a(14) from
  Österlund and Banerjee, 2018). A 2026 comment (Greathouse) says Labelle finds a(17697) is the last term.
- **"The longest possible chess game…"** (wismuth.com, 2015-2020, SUMMARY): the longest game is 17,697 plies under the
  75-move rule. The number of games lies between 10^29241 and 10^34082. It says nothing about the number of positions.
- **For us**: These are the only **exact, reachability-based** counts in the literature, and they cover positions
  reachable in exactly n ≤ 11 plies. They are tiny next to 4.8e44 but give exact test data for any reachability code.
  They use the same e.p. convention as ours.

## 7. Steinerberger (2015)

- **Citation**: S. Steinerberger, "On the number of positions in chess without promotion", *International Journal of
  Game Theory* 44(3):761-767 (2015), doi:10.1007/s00182-014-0453-7. Springer is paywalled, ResearchGate returned 403,
  and we found no arXiv version. We read **only the abstract** (via EconPapers/RePEc).
- **Abstract**: It notes the commonly quoted range of 10^40 to 10^50, calls 10^46 the best upper bound, and calls
  Shannon's 5e42 the usual approximation. It bounds positions in which any number of men may be captured but no
  promotion has occurred by **2×10^40**, and says the true number should be "quite a bit smaller".
- **Method, as described by Gourion (FULL) since we did not read it**:
  - bishops are restricted to their colour;
  - pawns are kept off ranks 1 and 8;
  - the 32-man case is treated separately, with a sharper pawn count.

  Gourion re-ran this method and reports ≈1.53e40 overall. Tromp's README gives the same figure.
- **Definition**: The abstract says "positions". Gourion treats the result as a count of **diagrams**.
- **For us**: Superseded by Tromp (2.89e39) and Gourion (3.74e37).

## 8. Gourion (2022; arXiv v2 2025)

- **Citation**: D. Gourion, "An upper bound for the number of chess diagrams without promotion", *ICGA Journal* 44(2)
  (2022), DOI 10.3233/ICG-220210. The pages, 44-55, come from a search snippet only. arXiv:2112.09386 v1 is dated
  17 Dec 2021 and v2 16 Jan 2025. We read v2 in full. Code (MATLAB `.m` files, GPL-3) is at
  https://github.com/DanielGourion/ChessDiagrams; we read the repo page only.
- **Definitions**: A diagram is the contents of the 64 squares. A position is a diagram plus STM, castling and e.p.
  "Legal" means reachable from the start in a valid game. The paper bounds **diagrams only**.
- **Result** (upper bound): **3.7422…×10^37** legal diagrams without promotion. Breakdown by number of men:
  - 26-27 men contribute most (each ≈1.05-1.08e37);
  - 32 men: 4.93e32;
  - 2-23 men combined: 6.68e35.

  The paper **conjectures** the true number is between 10^37 and 3.5×10^37, "probably close to 3×10^37". This rests on
  the arguments that few pawn classes are illegal, that excluding adjacent kings would save about 10%, that the
  bishop-placement slack is at most 13%, and that remaining illegality comes mostly from both kings being in check. It
  proves no lower bound.
- **Method**:
  1. Partition diagrams by the quadruplet (Pw, Pb, pw, pb). Without promotions, the edges between quadruplets are
     captures.
  2. Define a "class of pawn arrangements": per file, the ordered list of pawn colours. Only captures change a class.
     Starting from the unique 32-man class (w below b on every file), propagate classes along capture edges for 24-31
     men.
     - The four capture types act on classes as follows: piece takes piece changes nothing; pawn takes piece moves a
       pawn to an adjacent file; piece takes pawn removes a pawn; pawn takes pawn removes one pawn and recolours
       another.
     - Each class contributes ∏C(6,kᵢ) pawn placements.
  3. Place pieces with same-colour bishop pairs on opposite colours, bounded by n²/4. Kings may be adjacent in this
     step.
  4. For ≤ 23 men use Steinerberger's method, refined by a hand-computed, enumeration-checked table of king/bishop
     placements on the back ranks that excludes adjacent kings. For example, 3612 of the 4032 placements of the two
     kings on an empty board are legal.

  The class counts grow fast, e.g. 31,265,498 classes for (5,5,7,7), taking more than 8 h in MATLAB. That is why the
  class method stops at 24 men.
- **Proposed next steps in the paper**:
  - rank and sample its diagram space following Tromp to *estimate* the no-promotion diagram count;
  - extend the method to promotions (harder: quadruplet vertices split by possible promotions);
  - extend it to positions (STM, castling, e.p.).
- **Cross-source checks** (COMPUTED): Gourion is 77× tighter than Tromp's CountNoProms (2.89e39 / 3.74e37). Shannon's
  4.63e42 exceeds Gourion's bound by 1.2e5. The paper cites Tromp 2021b for 8.73e45 and (4.79 ± 0.04)e44, and
  Chinchalkar for 1.78e46.
- **For us**: This gives the best rigorous handle on the **no-promotion subset**, which matters for Level 3 thinking. The
  subset is about 1e37 diagrams, so it cannot be counted exactly by enumeration. Gourion's pawn-class graph is the
  natural tool for decomposing by material and pawn structure (brief opportunity #2). Note that his classes
  over-approximate, and he gives a concrete within-class illegal example in Table 5.

## 9. Newer and adjacent work (2015-2026)

- **arXiv search** (extended web search, Dec 2026): we found no new chess position-count paper from 2023-2026 beyond
  Gourion v2. The newest chess result is Österlund's Sep 2026 texel document (§5), which is not a paper.
- **Ishii & Tanaka, Minishogi** (arXiv:2409.00129v2, 2024, SUMMARY):
  - This explicitly applies Tromp's method to Minishogi. The sampling space (≈1.6e19) is ranked and unranked by the
    Kreher-Stinson approach.
  - Reachability is decided by **exhaustive backward search to a goal set** of king-only positions, not to the start
    position. A separate theorem establishes that each goal position can be reached from the start.
  - 1e8 samples gave 14,849,198 reachable, so ≈2.38e18 positions.
- **Ishii & Tanaka, Shogi** (arXiv:2604.06189, Feb 2026, SUMMARY): the same method with 5e9 samples, giving
  **(6.5506 ± 0.0033)e68**, a 3σ relative half-width of 0.050%. They cite Tromp's CPR. They use no stratified or
  importance sampling.
  - **Relevance**: This is the closest methodological analogue. At a 95% level its relative half-width is 0.033%
    (COMPUTED), about 2.4× tighter than Österlund's 0.080%. It works because shogi drops make backward search to a king-only set terminate; their unreachable
    cases die within 8 plies (Minishogi) or 3 plies (Shogi). Chess has no drops, so the method does not transfer
    directly. For the methods agent: "goal set of easy positions plus a constructive lemma" is a sound pattern.
- **Kryukov, NULP** (https://kirill-kryukov.com/chess/nulp/, updated Mar 2025; SUMMARY):
  - Counts unique positions with 2-8 men: 462; 368,079; 125,246,598; 25,912,594,054; 3,787,154,440,416;
    423,836,835,667,331; 38,176,306,877,748,245. The total for ≤8 men is 38,603,956,906,065,185.
  - **Definition differs from ours in three ways**:
    1. Legality is static only: one king each, pawn ranks, and the side to move cannot capture the king. There is no
       reachability test and no adjacent-king or impossible-check analysis beyond that.
    2. Positions are reduced by up to 16 symmetries.
    3. Positions differing only by an e.p. right are counted separately **even when the e.p. capture is illegal**.
  - At 8 men it reports 0.179% of positions with castling rights and 0.169% with e.p. rights.
  - These are the figures that Wikipedia and Lichess quote as "legal 7-piece positions" for the Syzygy and Lomonosov
    tablebases: 423,836,835,667,331, matching the Wikipedia table (SUMMARY).
  - Per Wikipedia, tablebases **assume no castling** and include e.p. only when both sides have pawns. **Neither
    tablebases nor NULP count reachable positions.** COMPUTED consistency check: the NULP 2-5 man sum is 26,038,209,193,
    which equals Wikipedia's "5 or fewer" row.
- **Wikipedia "Shannon number"** (SUMMARY, revision of Oct 2026): secondary. It lists Allis 5e52/1e50,
  Steinerberger/Gourion, and Tromp's 8.7e45 and (4.822 ± 0.028)e44.
  - It **does not yet cite Österlund 2026**.
  - It appears to attach "4×10^37" to Steinerberger as well as Gourion; Steinerberger's figure is 2e40.

## Contradictions and loose ends found

1. **Smallest upper bound on positions**:
   - Documented: CPR's 8.73e45. existing-work.md notes an e.p. completeness caveat in `Ranking.hs`.
   - Undocumented and unverified: Tromp's own 7.73e45 (≈ 0.886 N). It is probably mostly the 10% king-adjacency saving
     (CONJECTURED).

   A documented bound of about 7.8e45 looks within reach (excluding adjacent kings), but it only pays off in sampler
   efficiency.
2. **Tromp's 10k estimate**: chess.com gives (4.48 ± 0.37)e44 from 538/919, while the README gives (4.59 ± 0.38)e44 from
   538/923 with average 1/m. The README is later. Both are superseded.
3. **Steinerberger**: 2e40 (abstract) versus ≈1.53e40 (Tromp, Gourion). These are consistent, since the abstract
   rounds up. Wikipedia appears to misattribute 4e37 to him.
4. **Allis's 1e50 guess** is contradicted by all later bounds.
5. **Diagrams versus positions**: Steinerberger, Tromp's CountNoProms and Gourion bound **diagrams**. Shannon counts
   32-man placements. Chinchalkar, Tromp CPR and Österlund count positions with STM, castling and e.p. Entriken's 2.46e46
   omits castling and e.p.
6. **e.p. convention**: Labelle, Tromp's legal set (via texel) and Österlund use "e.p. only if legally capturable". CPR's
   *candidate* space and Kryukov use weaker conventions.
7. **No published estimate exists for the no-promotion subset**: there is only Gourion's conjecture (1e37-3.5e37
   diagrams), and no figure for positions.

---

## Routes suggested by the literature

### (a) Level 2: a tighter estimate than ±0.080%

Österlund's half-width is 0.0802% (COMPUTED). The variance is about 1/C (Stage 1), so the number of Stage-1 candidates
needed is (COMPUTED):

| Target half-width | Candidates needed |
|---|---|
| ±0.025% | C ≈ 6.2e7 |
| ±0.01% | C ≈ 3.9e8 |

These assume Stage 2 stays at least 10× smaller in variance. The shogi work (§9) shows that 5e9 draws are a realistic
scale when each draw is cheap.

1. **Two-stage estimator on CPR draws, made uniform by multiplicity thinning.** This is our proposal; the literature
   does not do it.
   - **Cost of each sampler** (COMPUTED from published counts):
     - Österlund's space needs 4.55e8 raw draws per candidate and sends about 10 FENs to Stage 1 per candidate.
     - CPR needs about 18 urpositions per legal position, and after Tromp's `Legality.hs` pre-filter only 1.69
       positions per legal one reach texel.
   - **Making the draws uniform**: Accept a legal-looking urposition with probability 1/m. Each distinct position is
     then drawn with probability exactly 1/N per draw. The binomial and hypergeometric model of `estimator.tex` then
     applies unchanged, at a cost of about 2% of draws (average 1/m ≈ 0.98).
   - **Preconditions**:
     - fix or bound the CPR e.p. multiplicity and completeness bug (existing-work.md);
     - Stage-1 soundness (CLAIMS C11 and the texel caveats);
     - uniform unranking in bulk. The README reports "many millions of positions within an hour", so 1e9 draws is
       cluster-scale but not exotic.
   - **Feasibility**: The draws are cheap and the cost moves to the texel Stage-1 filter on about 1.7 positions per
     candidate. Österlund's throughput is not reported, so this needs a pilot timing (the 10k pilot in session 2b may
     already give one).
2. **Stratify by material** (army statistics or capture count, whose exact stratum sizes CPR already computes).
   - Neither Tromp, Österlund nor the shogi authors stratify.
   - The gain depends on how much the legal fraction varies between strata. Tromp's early observation that castling
     and e.p. strata (about 1% of N) are rarely legal suggests some gain.
   - We can estimate the gain **for free** from the 190,447 classified CPR positions in `Texel.out.*` before committing
     compute. The likely gain is under 2× in variance (CONJECTURED).
3. **Shrinking the space further does little for Level 2.** A documented king-adjacency cut (about 10%) or Gourion-style
   pawn classes would only raise CPR's legal fraction from 5.5% to about 6%. Under route 1 the bottleneck is the
   classification throughput per candidate, not the number of draws. This supports and sharpens AGENTS.md opportunity
   #1.
4. **A new, well-defined subset estimate that nobody has published: legal positions or diagrams without promotion.**
   - Sample from a no-promotion space: CountNoProms (2.89e39 diagrams), or better, a ranking of Gourion's class space
     (3.74e37). Classify with texel and report an estimate with CI.
   - Gourion proposes this himself (§5.2). His conjectured legal fraction is high (≥ about 27% of his bound), so a few
     thousand classified samples would already test his 1e37-3.5e37 conjecture.
   - Feasible now. The main work is a ranking of the no-promotion space (CountNoProms is a counting program, not a
     ranking).

### (b) Level 3: exact count of a well-defined subset

Nothing in the literature counts reachable positions exactly beyond ply 11. All the whole-space and no-promotion figures
are bounds or estimates. Candidate subsets, in order of feasibility:

1. **Positions with ≤ k men, for k = 3, 4, 5 (perhaps 6), with full reachability.**
   - Kryukov's NULP gives static-legal, symmetry-reduced counts with a different e.p. rule, for example 25,912,594,054
     classes at 5 men. These are an upper-bound-like reference, but **not our object**.
   - What is needed:
     - enumerate positions without symmetry reduction, or un-reduce carefully;
     - apply our e.p. convention;
     - decide reachability.

     With few men, illegality should come almost only from last-move retro constraints: impossible checks or double
     checks, e.p. needing a double push, and castling rights with king and rook at home. Material and pawn constraints
     are slack. This needs a stated characterization proved for small k, or a proof-game-template argument per class,
     with every exceptional class checked by texel `proofgame` (CONJECTURED characterization).
   - Size: 2-5 men is about 2.6e10 classes (≤ 16× that raw), which is enumerable in hours.
   - Value: a genuinely exact, reachable count. It also cross-checks CPR's per-material buckets and the classifier.
2. **Positions reachable in exactly n plies (or within n plies), n = 12.**
   - A083276 stops at a(11) = 726,155,461,002. a(12) ≈ 6e12 by ratio extrapolation (CONJECTURED).
   - It needs disk-based deduplication of about 6e12 positions under our e.p. convention (partition by material or pawn
     structure). That is heavy but bounded, and an independent check of a(11) comes first.
   - It is exact and well defined, but far from the total.
3. **32-man positions (no captures).**
   - Gourion shows the pawn class is unique (on each file the white pawn is below the black pawn, so 15^8 pawn
     placements). His bound is 4.93e32 diagrams.
   - An exact count would need, for each pawn structure, which piece placements are reachable: pieces trapped behind
     unmoved pawns, bishops, STM parity (knight tours are even), castling rights, and checks. At about 1e32 it cannot be
     enumerated. It would have to be a structured count per pawn structure.
   - Not feasible without new theory. A **smaller version** is the subset with all 16 pawns on their home squares (only
     knights, and pieces released by them, can move). That looks tractable but is mainly a test bed for parity and
     castling reasoning.
4. **The whole no-promotion subset** (≈ 1e37 diagrams): out of reach for exact counting. Use route (a)4 to estimate it
   instead.

## Sources actually consulted (URLs)

- Shannon 1950: https://vision.unipv.it/IA1/ProgrammingaComputerforPlayingChess.pdf (FULL)
- Allis 1994: https://project.dke.maastrichtuniversity.nl/games/files/phd/SearchingForSolutions.pdf (FULL, §6.2 and §6.3.9)
- Chinchalkar 1996: not read. Code: https://github.com/fulldecent/chess-upper-bound-armies (`1996 Chinchalkar/npos ORIG.c`,
  `README`; SUMMARY)
- Tromp: https://tromp.github.io/chess/chess.html (SUMMARY, digits verbatim); `external/ChessPositionRanking/README.md`
  and `src/CountNoProms.hs` (LOCAL); https://talkchess.com/viewtopic.php?t=77685 (pages 1 and 5),
  https://talkchess.com/viewtopic.php?t=84719 (pages 1-4); https://www.chess.com/forum/view/general/on-the-number-of-chess-positions
  (pages 1 and 4); https://www.chessprogramming.org/John_Tromp; HN Algolia comment search (all SUMMARY)
- Österlund: `external/texel/doc/numlegal.md` (LOCAL), `estimator.tex` (LOCAL, skimmed);
  https://talkchess.com/viewtopic.php?p=997798 (SUMMARY)
- Labelle / OEIS: http://wismuth.com/chess/statistics-positions.html, http://wismuth.com/chess/longest-game.html,
  https://oeis.org/A083276, https://oeis.org/A048987 (SUMMARY)
- Steinerberger: https://econpapers.repec.org/RePEc:spr:jogath:v:44:y:2015:i:3:p:761-767 (ABSTRACT)
- Gourion: https://arxiv.org/pdf/2112.09386v2 (FULL); https://github.com/DanielGourion/ChessDiagrams (repo page)
- Ishii & Tanaka: https://arxiv.org/html/2409.00129, https://arxiv.org/html/2604.06189v1 (SUMMARY)
- Kryukov NULP: https://kirill-kryukov.com/chess/nulp/ (SUMMARY); Wikipedia "Endgame tablebase" and "Shannon number"
  (SUMMARY)
- Liftig: https://github.com/AaronLiftig/ChessUpperBound (SUMMARY)
