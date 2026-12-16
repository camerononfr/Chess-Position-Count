# Few-man position counts: tablebases vs our definition D1 (session 4, 2026-12-04)

Research subagent note (task 3 of session 4). Labels follow AGENTS.md. "Quoted" = copied from a source I
opened this session (list at the end). Hand arithmetic is marked "hand count" and has not been machine-checked.
COMPUTED = I ran it (two small scripts, see section 6).

## Answers

1. **No published exact count of D1-reachable positions exists for any k >= 3 men.** Every published
   few-man count (Kryukov's NULP / OEIS A318266, Syzygy generator statistics, Nalimov index tables, Lomonosov)
   counts *static* legality: one king each, no pawn on rank 1/8, side not to move not in check. None tests
   reachability from the start. Bleicher & Haworth (2010) say so directly: "No attempt is made to eliminate
   unreachable positions in EGT statistics" (quoted).
2. **Closest work: Lippold (1996, ICCA J. 1997).** He classified 3- and 4-man endgames by reachability from
   the start. For selected endgames he gives a proven-reachable count ("correct" definition) and a static
   upper count ("complete"). The two agree only for KQK, and for KRK with White to move. He ignores castling
   and counts extra "capture" positions (section 2.5).
3. **k = 2 is trivial**: 3,612 king placements (quoted, OEIS) × 2 sides to move = **7,224 positions**, all
   reachable (PROVEN, section 3.0).
4. **k = 3, static count without symmetry reduction: 3,891,168** (COMPUTED by direct enumeration; equals the
   value un-reduced from Syzygy's orbit counts by Burnside's lemma, and matches Lippold's figures for KQK,
   KRK and KPK). Under D1 the count is 3,891,168 − U + C. Here U >= 2,768 static positions are proven
   unreachable (section 3), and C <= 194 is the number of castling-right positions, which tablebases omit.
   So **D1(3) <= 3,888,594** (upper bound, PROVEN; the 776 and 299 counts are COMPUTED, the 12 and 8 by
   hand). The exact value needs a full one-ply retro check with uncaptures and
   unpromotions. That is small (about 4e6 positions), and it would be a genuinely new exact count.
5. **Missing**: an exact D1 count for k = 3 and k = 4, which nobody has published. Lippold's 4-man tables
   give bounds for 16 endgames only, without castling or e.p. Nothing at all exists for k >= 5.

## 1. Sources and what each counts

| Source | Object counted | STM | Castling | e.p. | Symmetry | Reachability | Read |
|---|---|---|---|---|---|---|---|
| Kryukov NULP (page updated 2025-03-05) = OEIS A318266 | "unique legal positions" | yes | **included statically** (K+R on home squares) | **included, even if capture illegal** | up to 16 (D4 × colour swap; castling and pawn positions get less) | no ("prohibitively expensive", quoted) | FULL + per-endgame files |
| Syzygy `regular-stats.txt` (old generator, 3-6 men) | positions per table and side | separate wtm/btm | none | **excluded** (COMPUTED, 1.2) | 8-fold pawnless, 2-fold with pawns; **like pieces counted as ordered** | no | FULL |
| de Man, new generator (talkchess 2026-05) | "legal positions" per table | yes | none | none | unique (matches NULP) | no | FULL (page 16) |
| Nalimov, Haworth, Heinz, ICGA J. 23(3) 2000 | index sizes + "broken" entries | separate | none | separate index zone | 462 (or 1806) KK pairs, **diagonal duplicates kept** | no | FULL (pdftotext) |
| Lomonosov (tb7.chessok.com) | ">500 trillions" positions in the tables, mirror/rotation removed | – | – | – | yes | no | FULL (about page) |
| Lippold 1996 (Univ. Kaiserslautern) | legal positions per endgame, two definitions | separate | **ignored** | not discussed | **none** (full counts) | **yes, partly** | FULL (rendered images) |
| Bleicher & Haworth, LNCS 6048 (2010) | zugzwang counts | – | absent | counted even if illegal | Nalimov keeps both diagonal versions | "no attempt" | PARTIAL |

### 1.1 Kryukov NULP / OEIS A318266 (quoted)
- Illegal only if: a side does not have exactly 1 king; a pawn is on its last rank; a pawn is behind its 2nd
  rank; or the side to move can capture the king. Equivalence: colour swap (with stm swap), left-right mirror
  (positions without castling), up-down mirror and diagonal mirror (pawnless positions without castling).
  An e.p. right is counted separately "even when the en-passant capture is not a legal move".
- Totals by men 2..8: 462; 368,079; 125,246,598; 25,912,594,054; 3,787,154,440,416; 423,836,835,667,331;
  38,176,306,877,748,245 (sum <= 8 men: 38,603,956,906,065,185).
- Split (none / C / E / E&C): 3: 367,868 / 211 / 0 / 0; 4: 125,110,423 / 113,158 / 23,017 / 0;
  5: 25,870,681,552 / 29,952,401 / 11,957,293 / 2,808; 6: 3,778,872,612,577 / 5,215,329,024 /
  3,065,047,433 / 1,451,382.
- Per endgame, 3 men (no C/E): kqk 46,137; krk 50,015 (+211 C); kbk 52,234; knk 53,806; kpk 165,676.
  4 men E: only kpkp 23,017. 4 men C: kqrk 10,678; krrk 11,642; krbk 12,045; krnk 12,375; kqkr 10,707;
  krkr 11,491; krkb 12,134; krkn 12,466; krpk 9,846; krkp 9,774.
- OEIS A318266 (Banderier 2018) adds that unreachable positions are counted, e.g. White Ka1 against Black
  Kc3, Qc2, Qb3 with Black to move, and gives 3,612 non-adjacent king placements, which reduce to a(2) = 462.
  A357723(8) = 462 confirms the latter. The Wikipedia "Endgame tablebase" table (rev. 2026-11-13) labels these
  NULP totals as the sizes of the Syzygy/Gaviota/Lomonosov sets. That is loose: NULP includes castling and
  e.p. positions that those tablebases do not store.
- **211 castling classes at k = 3, decomposed** (PROVEN, hand count, matches NULP exactly). White K e1 + R h1:
  Black king on 57 squares (64 − e1, h1, and the 5 squares next to e1) with Black to move, and 49 with White
  to move (8 more squares attacked by the rook). R a1: 57 + 48. 57 + 49 + 57 + 48 = 211. So NULP counts
  castling positions with the castling side **not** to move, which are unreachable (section 3.1).

### 1.2 Syzygy statistics (`regular-stats.txt`, 510 tables of 3-6 men; quoted, then COMPUTED checks)
- 3-man (wtm / btm): KQvK 18,081 / 28,056; KRvK 21,959 / 28,056; KBvK 24,178 / 28,056; KNvK 25,750 / 28,056;
  KPvK 81,664 / 84,012. KPvKP 3,718,044 per side; KRvKR 1,347,906 per side.
- What a number is (COMPUTED/PROVEN): the number of orbits of placements under the board symmetries used
  (8 for pawnless tables, 2 with pawns), per side to move, with the side not to move in check excluded.
  Check: btm KXvK = 28,056 = (3,612·62 + 504)/8 by Burnside (504 = placements fixed by the two diagonal
  reflections).
- **COMPUTED**: summing wtm + btm per table (wtm only for symmetric material) gives exactly NULP's
  no-castling, no-e.p. count: 367,868 at 3 men. Per table, it matches NULP for **every table without two like
  pieces of one colour**: 25/30 at 4 men, 60/110 at 5, 110/365 at 6. Pawn-vs-pawn tables match too, so e.p.
  positions are not in the stats; Stockfish's probe code agrees ("TB tables do not contain information on
  position with ep rights"). Tables with like pieces do not match (e.g. kppk 7,438,086 = 2 × 3,719,043). De Man
  explains (talkchess, 2026-05-02) that "The old generator treats each N as a different piece", and that a
  diagonal correction makes the like-piece counts not exactly m! times NULP. His new generator matches NULP
  (KNNNNvKQ 20,322,111,804; KQNNvKQ 3,766,253,475). For KQRvKQR he gets 3,211,734,620 against NULP's
  3,239,241,501, which he puts down to castling positions.

### 1.3 Nalimov (NHH 2000; quoted)
- Gives index sizes and residual "broken" (illegal or unwanted) entries, not position counts: e.g. KBK wtm
  index 27,243, of which 2,507 broken; 3-man btm index 28,644 = 462·62. The 3-5-man total is 30.6 × 10^9
  elements. Index minus broken is not a position count: 27,243 − 2,507 = 24,736 against the 24,178 Syzygy
  orbits (COMPUTED difference), because positions with both kings on a diagonal appear twice (Bleicher &
  Haworth confirm this). E.p. positions are in a separate index zone. Castling is "not included in Nalimov's
  EGTs".

### 1.4 Lomonosov (quoted)
- The about page says the tables hold "more than 500 trillions" positions, mirror and rotation removed. No
  per-k exact count was found; the statistics page returned HTTP 500. Not an exact count.

### 1.5 Lippold 1996, "Legality of Positions of Simple Chess Endgames" (quoted unless marked)
- Definitions: *initially illegal* (static: pawns on rank 1/8, adjacent kings, side to move gives check, ...);
  *derivedly illegal* (no legal predecessor, applied iteratively); *isolatedly illegal* (has predecessors but
  is unreachable). Narrow ("correct") definition: initially illegal, or no predecessor **inside the same
  endgame**. Broad ("complete") definition: initially illegal only, plus one 4-man rule: a bishop in the
  corner with its own unmoved pawn diagonally in front of it (WB a1 + WP b2). His program proved every
  narrow-legal position derivable from the start (canonical initial positions), except in the endgame with two
  pawns of different colours. So correct <= true D1 count (without castling) <= complete.
- **His model adds positions** (COMPUTED reconciliation, exact): in wtm positions a black man may stand on
  the square of the white man it has just captured (+3,612 for KQK and KRK, +2,676 for KPK), and a pawn
  that has just promoted may stand on its last rank (+27,960 btm for KPK). After removing these, his
  "complete" numbers equal the Syzygy full counts exactly (section 2).
- Table 1 (no pawns; corW, comW, corB, comB): wQ 148,120; 148,120; 223,944; 223,944. wR 178,780; 178,780;
  223,896; 223,944. wR wR 4,337,296; 4,337,760; 6,510,920; 6,830,292. wB wB 5,273,596; 5,275,312; 6,630,400;
  6,830,292. wB wN 11,271,724; 11,274,284; 13,466,524; 13,660,584. wQ-bQ 9,325,900; 9,400,496; 9,325,900;
  9,400,496. wQ-bR 9,343,816; 9,400,496; 11,153,868; 11,228,616. wQ-bB 9,311,188; 9,400,496; 12,205,128;
  12,280,352. wQ-bN 9,381,472; 9,400,496; 12,908,468; 12,983,144. wR-bR 11,169,880; 11,228,616; 11,169,880;
  11,228,616. wR-bB 11,127,536; 11,228,616; 12,218,848; 12,280,352. wR-bN 11,209,448; 11,228,616;
  12,922,776; 12,983,144.
- Table 2 (one pawn; promoted pawn counted once): wP (printed "wB", German *Bauer*; identified by the exact
  match below) 165,988; 166,004; 193,426; 195,984. wQ-bP 8,055,204; 8,211,280; 10,241,776; 10,296,944.
  wR-bP 9,622,576; 9,804,392; 10,249,518; 10,296,944. wB-bP 10,528,086; 10,725,920; 10,209,380; 10,296,944.
  wN-bP 11,129,972; 11,335,902; 10,282,148; 10,296,944. Table 3 counts a promoted pawn 4 times.
- Findings: in 3-4 man endgames the only isolatedly illegal positions are the bishop-corner ones. Same-colour
  bishop pairs and double pawns are derived via promotion or captures from smaller endgames. Lists the 5 KRRK
  positions (Black to move) that need a capture predecessor. KPK examples come from Shapiro & Niblett (1982).

## 2. Static counts at k = 2, 3 without symmetry reduction (COMPUTED twice)
These were derived by hand from 1.2 by Burnside: full = 8·orbits − (placements fixed by the two diagonal
reflections), and full = 2·orbits for pawn tables. Diagonal fixed points per diagonal are 70 for wtm with Q
or B (the White king must block) and 252 otherwise. All values were then re-obtained by direct enumeration
(`check3.js`, section 6).

| Material (White has X) | wtm | btm | Check against Lippold "complete" |
|---|---|---|---|
| KvK | 3,612 | 3,612 | – |
| KQvK | 144,508 | 223,944 | 148,120 − 3,612 ✓; 223,944 ✓ |
| KRvK | 175,168 | 223,944 | 178,780 − 3,612 ✓; 223,944 ✓ |
| KBvK | 193,284 | 223,944 | not tabulated |
| KNvK | 205,496 | 223,944 | not tabulated |
| KPvK | 163,328 | 168,024 | 166,004 − 2,676 ✓; 195,984 − 27,960 ✓ |

Total for k = 3, both colours: 2 × 1,945,584 = **3,891,168**. For k = 2: **7,224**.

## 3. How D1 differs from tablebase legality, with examples

**3.0 KvK (k = 2), PROVEN (sketch).** Every non-adjacent placement with either side to move is reachable. A
bare-kings position can be reached (any game in which 30 men are captured; texel proofgame could supply one
as a witness). The king graph has triangles, so king walks of either parity can be routed with the kings kept
apart. Every target square has a neighbour that is not next to the other king. So D1(2) = 7,224.

**3.1 Castling.** Tablebases (Syzygy, Nalimov, Lomonosov) have none; NULP adds all static K+R-at-home cases;
D1 keeps historical rights.
- PROVEN: if a side has castling rights and all its men are its king and unmoved rooks, that side is to move.
  Its last move was made by some other man, which only an opponent move can have removed. Corollary: KRvKR
  with both sides holding rights is unreachable.
- k = 3: of NULP's 422 full positions (211 classes × colour swap), the 228 with Black to move (and their
  colour mirrors) are unreachable (PROVEN). The other 194 (49 + 48 per colour) are CONJECTURED reachable: the
  Black king has just captured White's last other man.

**3.2 En passant.** Syzygy stats and tablebase files exclude e.p. positions; NULP counts pseudo-legal e.p.;
D1 needs a strictly legal capture **and** a reachable pre-push position.
- k <= 3: no e.p. possible. k = 4 (only KPvKP): every pseudo-legal e.p. capture is strictly legal (PROVEN:
  the opponent has no slider to pin or expose along the rank, and the only possible check comes from the
  pushed pawn, which the capture removes). Still, some are unreachable. Example (PROVEN): WP e4, BP d4,
  bK f3, Black to move, e.p. e3. Before e2-e4, the e2 pawn attacked f3 while White was to move.
- k = 5: pins and rank exposure appear, so NULP-style e.p. markers start to be stripped as well.

**3.3 Side not to move in check:** excluded by all sources and by D1. No difference.

**3.4 Impossible checks** (counted by every tablebase source; D1 excludes them). All examples are PROVEN by
listing every possible last move: piece move or capture, promotion, king discovery, castling, e.p.
- k = 3, KPK: a pawn on its 2nd rank checking the king. The pawn never moved, and a king move cannot uncover a
  pawn check. 14 (pawn, king) pairs × 55 or 58 White king squares = **776** per colour, **1,552** in all (hand
  count, COMPUTED by enumeration). Shapiro & Niblett (1982) already excluded these (Lippold).
- k = 3, KRK: Lippold's 48 btm positions with no predecessor inside KRK (corB − comB). All have the shape
  "rook on an edge, king two squares away along that edge, own king directly inward of the rook" (A358339
  counts 6 such classes, i.e. 48 positions). 40 are reachable via a capture along the line (e.g. Rh1xe1 for
  Ke2, Re1 vs Kc1; CONJECTURED, as the 4-man predecessor must itself be reachable). 2 per colour are reachable
  via promotion (a7-a8=R+ with bK a6, WK b8; CONJECTURED). **6 per colour are unreachable**: corner rook, e.g.
  Ra1, Ka2 vs Kc1 (Lippold Fig. 5), or Ra1, Kb1 vs Ka3. That gives **12**.
- k = 3, KBK: a bishop in a non-promotion corner checking along the long diagonal, when the White king cannot
  have uncovered the check. E.g. Ba1, Ka8 vs Kh8, Black to move. Count for Ba1 with bK at distance t:
  55, 54, 47, 42, 37, 32, 32 = 299 (formula 71 − 5t − |N[bK]| for t >= 3; hand count, COMPUTED by
  enumerating this criterion). Corners a1 and h1, both colours: **1,196**. Bishops on the promotion rank are rescued by b7xa8=B / a7-a8=B.
- KQK and KNK: Lippold's corB = comB for KQK, so no unreachable positions. KNK: CONJECTURED none, since a
  knight always has a free origin square.
- k = 4 double checks: e.g. Ra1 + Rh8 vs Ka8, Black to move, is unreachable (PROVEN: neither rook can move
  without the other check already standing; no promotion or king move uncovers both lines). Lippold's KRRK
  comB − corB = 319,372 bounds the number of unreachable btm KRRK positions, double checks included.

**3.5 No predecessor without check (retro-stalemate).** PROVEN example at k = 3 (Lippold Fig. 1): WK a1,
WP a2 vs Kc1 or Kc2, Black to move. The pawn never moved, and the king's only origins b1, b2 are next to the
Black king. With mirrors and colours that makes **8**. U3 >= 1,552 + 12 + 1,196 + 8 = **2,768**.

**3.6 Pawn and capture consistency.**
- Counting rules (each pawn's file change <= its captures, summed against the opponent's lost men): never
  binding for k <= 5 (PROVEN: <= 3 pawns per side need <= 3 captures, and the opponent has lost >= 12 men).
  CONJECTURED never binding up to k = 8. Promotion counts (extra pieces <= missing pawns) are slack for
  k <= 11 (PROVEN by the count: extra + pawns <= k − 3).
- Local blocking still binds. k = 4: WB a1, WP b2 (+ kings) is unreachable, because the only way into a1 is
  through the unmoved b2 pawn (PROVEN; Lippold Fig. 14). k = 5: WP a2, b2, a3, because both possible origins
  of the a3 pawn are still occupied by unmoved pawns (PROVEN). Lippold could not settle reachability in
  K+P vs K+P with "swapped" pawns on one file.

**3.7 Same-colour bishops.** These need a promotion; with <= 4 men Lippold derived all of them via promotion
from smaller endgames (reported, not re-checked).

**3.8 Model and convention traps for anyone reusing published numbers.** NULP is reduced by up to 16
symmetries, and like pieces add extra fixed points (Halbersma, talkchess). Old Syzygy stats count like pieces
as ordered. Nalimov keeps diagonal duplicates. Lippold adds capture and promotion "positions". Recount from
scratch rather than un-reducing.

## 4. Which differences are zero, by number of men

| Difference | k=2 | k=3 | k=4 | k=5 |
|---|---|---|---|---|
| castling (D1 adds wtm-only cases; NULP's btm cases unreachable) | 0 | 194 at most | yes | yes |
| e.p. legality / reachability | 0 | 0 | reachability only | yes |
| impossible single checks | 0 | >= 2,760 | yes | yes |
| impossible double checks | 0 | 0 (one checker) | yes | yes |
| retro-stalemate | 0 | >= 8 | yes | yes |
| pawn/promotion counting rules | 0 | 0 | 0 | 0 (PROVEN) |
| local pawn blocking (isolated illegality) | 0 | 0 (Lippold) | bishop-corner only (Lippold) | yes |

Everything marked "yes" needs real retrograde analysis with uncaptures and unpromotions: a one-ply check
inside the endgame is not enough (cf. KRK, where 42 of the 48 in-endgame orphans are CONJECTURED reachable
through captures or promotions).

## 5. What would be new
- An exact D1(3): about 3.9e6 static positions. Needs a one-ply retro check that includes (k+1)-man
  predecessors, plus reachability witnesses (Lippold's canonical-initial-position method). Test oracles: the
  numbers in sections 2 and 3, and Lippold's KQK/KRK/KPK figures.
- An exact D1(4) (about 1.0e9 static full positions, ESTIMATED as 4 × 80.6e6 pawn classes + 16 × 44.7e6
  pawnless classes from NULP): needs the same machinery plus double checks, e.p. and castling.

## 6. What I ran (COMPUTED) and environment notes
- Script `sumstats.js` (Node, scratchpad, not kept): parses `regular-stats.txt`, sums the
  wins/draws/losses/cursed lines per side, and merges sides as NULP does (wtm + btm; wtm only when both sides
  have the same men). It then compares per table with NULP `*.E-C-.by-endgame.txt` for 4, 5 and 6 men.
  Results as in 1.2.
- Script `check3.js` (Node, scratchpad, not kept; about 1 s): enumerates all 3-man placements without
  symmetry. Output: 3,612 KK placements; KQ 144,508/223,944, KR 175,168/223,944, KB 193,284/223,944,
  KN 205,496/223,944, KP 163,328/168,024 (wtm/btm); total 3,891,168; 776 rank-2 pawn checks; 299 Ba1 checks
  without a discovery square; 211 KRK castling positions for one colour (= NULP's 211 classes).
  The lead may want to re-create both scripts in an `experiments/` folder.
- Rendering the image-only Lippold PDF needed PyMuPDF. It is installed in a new scratch venv
  `D:\tools\tmp\pdfvenv` (uv, cache on D:); the project venv is untouched. The lead should log this.
- Not fetched: syzygy-tables.info (Anubis bot wall; not bypassed); lichess.org 7-piece blog (403); IOS Press
  Lippold 1997 page (403; abstract read via Heinz's ICCA index); CORE copies of Haworth papers (403);
  Lomonosov statistics (500). Not opened: Edwards 1994 position-count summaries (rec.games.chess); Haworth
  et al., TCS 349 (2005).

## Sources (all accessed 2026-12-04)
1. Kryukov, NULP: https://kirill-kryukov.com/chess/nulp/ (full page) and per-endgame files under
   https://kirill-kryukov.com/chess/nulp/results/08x08-2-2-s-ep-c/ and `...s-ep-c.E+-C+-/` (02-04 totals;
   03/04/05/06 E-C-; 03 E-C+; 04 E+C-, E-C+).
2. OEIS A318266 https://oeis.org/A318266 (internal format); A357723, A358339, A274683, A274684 (text
   format). OEIS searches ("chess positions pieces", "tablebase", "chess endgame positions", "KRK endgame",
   "chess positions reachable") found no other few-men count sequence.
3. Syzygy stats: https://raw.githubusercontent.com/niklasf/syzygy-tables.info/master/stats/regular/regular-stats.txt
   (last commit to `stats/` 2019-03-27); https://github.com/syzygy1/tb README (`--stats`).
4. Talkchess "Tablebase suggestion", page 16: https://talkchess.com/viewtopic.php?p=992440 (posts by
   Kryukov, syzygy (de Man), Ajedrecista, Halbersma, Jan-May 2026).
5. Nalimov, Haworth, Heinz, "Space-efficient indexing of chess endgame tables", ICGA J. 23(3) 148-162 (2000):
   https://centaur.reading.ac.uk/4562/1/2000c_ICGA_J_NHH_Space-Efficient_Indexing.pdf (Tables 1, 2, 9, 10,
   14; section 3.5).
6. Lomonosov: https://tb7.chessok.com/about-site.
7. Lippold, "Legality of Positions of Simple Chess Endgames" (27 Aug 1996; transl. J. Schrage), 22 pp.:
   http://web.archive.org/web/20201106232421/https://digilander.libero.it/gargamellachess/papers/legality%20of%20positions.zip
   (link from https://www.chessprogramming.org/Endgame_Tablebases). Lippold, "The Legitimacy of Positions in
   Endgame Databases", ICCA J. 20(1) 20-28 (1997): abstract at https://people.csail.mit.edu/heinz/iccaj_db/node22.html.
8. Bleicher & Haworth, "6-man chess and zugzwangs", LNCS 6048 (2010):
   https://centaur.reading.ac.uk/4518/1/ACG12_6-man_Chess_and_Zugzwangs_v9.19.pdf (section on statistics).
9. Wikipedia "Endgame tablebase", rev. 1385483308 (2026-11-13), raw wikitext (status table; castling and e.p.
   paragraphs).
10. Chessprogramming wiki: Endgame_Tablebases, Syzygy_Bases, Nalimov_Tablebases, Lomonosov_Tablebases,
    Chess_Position, Kirill_Kryukov (grepped for conventions; led to Lippold).
11. Stockfish `src/syzygy/tbprobe.cpp` (master, last commit 2026-11-25), lines ~1440-1500 and 1924.
12. Iqbal, arXiv 1803.00874 (raw placements, no legality; irrelevant).
