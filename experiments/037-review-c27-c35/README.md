# 037 — Cross-model review of side-session claims C27-C35 (session 7 review, Claude)

Date: 2026-12-07. Reviewer: Claude (Opus 5.5), a different model from the side sessions that produced C27-C35
(Gemini). Scope and order set by the owner: C35, C31-C32, C34, C33, C27. Rules followed: the big run
(`experiments/018-big-run/`, `D:\tools\runs\big9e8\`) was not touched (I only read the tail of `progress.log` and
the texel process list a few times); at most 2 local CPU threads for my jobs (one ~18 s overlap of a third); no
installs; binaries built to `D:\tools\tmp\r037_*.exe`, not committed. One incident: two of my C35 Python jobs grew to
~14 GB RAM together (unbounded memo caches); free RAM fell to 7 GB; I stopped them, bounded the caches and ran a RAM
watchdog (`c35_modeb/memwatch_log.txt`) for the rest. The big run kept its 12 workers busy throughout.

All code here is my own, written from the written definitions and the rules of chess. I did not read 036's counter,
035's solver, 034's BFS or any verifier's (V-N, V-O, V-P, V-Q) code; for C27 I did read `prefilters.cpp`, because
reviewing it was part of the task. Where I compare with a number, the number comes from the side sessions' saved
logs (cited per item); comparison scripts print MATCH/MISMATCH per integer.

**Verdicts (details below)**

| Claim | Verdict | Main evidence |
|---|---|---|
| C35 (bound 1.003886e45) | CONFIRMED (see limits) | proof read line by line, Mode B module re-derived; own counter reproduces 036's logged values: 12 exact integers (incl. a full U/S1/S2/B2 slice) and all 14 a1 U_fail slices modulo three ~62-bit primes |
| C31-C32 (2.0305e45, 1.2537e45) | CONFIRMED (see limits) | proof read; exclusions and Bonferroni direction checked; same counting engine reproduced exactly inside the C35 slices |
| C34 (D1(4) = 1,027,108,846) | CONFIRMED for everything I checked (see limits) | 38/38 integers: e.p. and castling slices; all 10 pawnless one-piece-each families (static, 1-ply and depth-2 unreachables); the other 20 families' unreachable lists checked position by position (only label differences); 120/120 certificate replays |
| C33 (D1_home(32) = 25,452,174) | CONFIRMED | own full BFS reproduces every number and the identical 51-position set; traps checked by hand |
| C27 (pre-filters N1-N4) | CONFIRMED (see limits) | proofs read; N4 code read; own adversarial legal-game search |

No soundness issue was found in any of the five items. Minor points only: C35's statement cites the wrong file for
rule B2 (which is not used in the bound); C34's KBPvK unreachable list files some positions under "1-ply" that need
Theorem C1 or a forced e.p. step to be seen as dead (labels only, counts unaffected). Raw outputs are in the
sub-folders.

---

## C33 — pawns-at-home count `D1_home(32) = 25,452,174`: CONFIRMED

What I did (`c33_pawns_home/`):
1. **Full independent BFS** (`bfs_full.cpp`, own model written from the rules, ~5 s): in this space no pawn ever
   moved and nothing was captured, so every game stays inside the space; kings, queens and bishops are boxed in;
   knights roam ranks 3-6 plus whichever corner/b/g squares are empty; each rook shuttles between its corner and
   the adjacent square, keeping its castling right until it first moves; the only possible checks are knight checks
   (e1 from d3/f3, e8 from d6/f6). BFS from the start over (4 rook states, white knight pair, black knight pair, side
   to move).
   Output `bfs_full_output.txt`: **reachable WTM 12,727,457, BTM 12,724,717, total 25,452,174**; candidates (side not to
   move not in check, no double knight check, ply parity) **25,452,225**; **51 candidates unreached (24 WTM + 27 BTM)**;
   my 51 unreached positions and C33's `unreachable_51_witnesses.tsv` are **the identical set** (`diff` of sorted lists,
   "SETS IDENTICAL"). Every number in the C33 statement that I recomputed matches.
2. A first, smaller check of the KQkq cell alone in Python (`bfs_kqkq_cell.py` → `bfs_kqkq_cell_output.txt`):
   314,224 reached of 314,225 valid candidates; the one left is C33's unique KQkq trap.
3. **Hand checks** of 4 traps, including the unique KQkq one (`trap_handchecks.txt`): in each, the side that just
   moved has no possible last move.

Limits: none material. (My BFS and C33's share the modelling facts above, which I derived myself from the rules.)

## C34 — exact `D1(4) = 1,027,108,846`: CONFIRMED for everything checked

What I did (`c34_d1_4/`, comparison script `compare_with_035.py` → `compare_with_035_output.txt`: **38/38 integers
match**, 0 mismatches):
1. **E.p. slice** (`ep_castling_static.py`): own enumeration of all KPvKP positions with a D1 e.p. square (both
   colours): **87,572**; of these **2,840** have an illegal pre-push predecessor (White king on the square attacked by
   the black pawn back on its 7th rank); **84,732** left = C34's reachable e.p. count.
2. **Castling slice**: own enumeration of all 4-man positions with a non-empty castling mask: **226,316**; the
   "general STM theorem" set (every man of the side that just moved is unmoved by necessity: castling-locked king and
   rook(s), pawns on their home rank) **58,140** (my first, locked-only version gave 56,336; the 1,804 difference is the
   home-rank pawns, which 031 README line 259 states as part of the theorem); own 1-ply retro check of the remaining
   168,176 (`castling_retro1.py`): **8,382** have no legal last move, leaving **159,794** = C34's reachable castling count.
   Example checked by hand: `4k2r/8/8/8/8/8/8/q6K w k -` (White king in double check by Qa1 and the never-moved
   Rh8 — impossible).
3. **All ten pawnless one-piece-each families, both colour directions, no castling** (`retro1_family.cpp`, own C++
   1-ply retro: quiet and capturing un-moves with every capturable type, un-promotions, un-castling): KQvKQ, KRvKR,
   KBvKB, KNvKN, KQvKR, KQvKB, KQvKN, KRvKB, KRvKN, KBvKN. For each, the static count and the 1-ply-unreachable count
   **match C34 exactly** (e.g. KQvKQ 17,905,216 / 88; KQvKB 41,570,144 / 64,076; KRvKN 46,631,968 / 4,490; KBvKN
   48,735,440 / 90,336). For the 9 families where C34 reports no deeper unreachables, static − U_1 equals C34's reached
   count.
4. **Depth 2, same ten families** (`retro2_family.cpp` + `depth2_check.py` → `depth2_KRvKB_output.txt`,
   `depth2_all_output.txt`): positions alive at 1 ply only through 5-man un-capture predecessors were re-examined by
   checking each such predecessor's own last move. Result: **none** in the nine families where C34 has none, and in
   KRvKB exactly **20 per colour direction (40)**, **the same set** as C34's list.
5. **Ψ asymmetry** (the 40-position correction to C30): in my KRvKN results `8/8/8/8/8/8/2n5/1KR2k2 b - -` is
   1-ply unreachable while its left-right mirror is reachable only through O-O, as C34 states.
6. **Depth-3 class** `8/8/1Pk5/8/B7/1K6/8/8 b - -`: checked by hand (`depth3_handcheck.txt`); unreachable at depth 3.
7. **Certificate replays** (`replay_cert_sample.py`, seed 20261207 → `replay_cert_sample_output.txt`): 40 random
   4-man seeds, 40 random 5-man hubs and 40 random castling GAP certificates (hub game + suffix) replayed from the
   start with python-chess: **120/120** legal, no null moves, final 4-field FEN (D1 e.p.) as stated.

8. **The other 20 families (10 with pawns, 10 pawnless K+2-v-K): per-position check of C34's saved 1-ply-unreachable
   list** (`D:\tools\tmp\s2_solve4\u_1_canon.fens.gz`, one position per colour-flip orbit) with my general Python
   retro code (`pawn_family_check.py`, using `castling_retro1.has_pred`: pawn single/double un-pushes with the D1 e.p.
   rule, pawn and e.p. un-captures, un-promotions, typed un-captures). (a) Listed positions and their colour flips
   must have no legal last move by my code; (b) in a seeded random sample of statically legal positions, my verdict
   and list membership must agree position by position. Outputs: `pawn_family_check_output.txt`,
   `family_list_check_output.txt`, `family_list_check_part2/3/4_output.txt`, `kbpvk_c1_check_output.txt`.
   Results (all 20 families): every list size equals C34's U_1 count for the family; **(a) 0 listed positions with a
   predecessor** (complete lists for the 10 pawn families and KNNvK, KBNvK; a seeded sample of 60,000 of the canonical
   positions, plus their flips, for KQQvK, KRRvK, KBBvK, KQRvK, KQBvK, KQNvK, KRBvK, KRNvK); **(b) 0 disagreements**
   on 100,000 (KQvKP, KPvKP) or 50,000 (others) random positions each — 1,100,000 in all — with two KBPvK exceptions
   that are labels, not counts:
   * **C1-descendants**: with my plain 1-ply rule, 1,716 of KBPvK's 210,424 listed positions have a predecessor, and
     3 sampled positions disagree. All have predecessors only through positions with a bishop sealed behind a
     never-moved pawn (example `8/5K2/2k5/8/8/7P/8/7B b`: the only last move is g2xh3 uncovering Bh1's check, and the
     predecessor has Bh1 behind an unmoved g2 pawn — impossible by Theorem C1). With C1 applied to predecessors (as
     C34 does; `--c1`): 4 listed positions left, 0 sample disagreements (39 sampled positions that are themselves
     C1-sealed set aside).
   * **The 4 left** (`8/8/3KPk2/8/8/8/8/B7 b - -` and its mirrors): their only predecessors are e.p. positions whose
     forced pre-push predecessor is illegal (White's king on d6 attacked by the e7 pawn), so they are unreachable at
     depth 2; C34's 1-ply step includes that forced e.p. step, mine does not (`kbpvk_c1_check_output.txt`, checked
     with `depth2_check.py`).

Limits (what this does **not** check): exhaustive static and unreachable *counts* for the 20 families of item 8 (66%
of the 1,035,174,640 no-castling 4-man positions; the ten families counted exhaustively hold 352,808,448 = 34%) —
item 8 checks their unreachable lists position by position, on samples where noted; their depth ≥ 2 sets except via
the hand-checked depth-3 class; and the reachable side in general: "reached = static − unreachable" relies on C34's
constructive certificates (replayed 100% by V-Q; I replayed a sample of 120). In the depth-2 step I treat an
un-promotion or un-castling predecessor as alive without looking further, as C34's counts imply.

## C35 — bound `1.003886e45` (A2 + Mode B): CONFIRMED (limits below)

### Proof review (`soundness_proof_5b.md`, line by line)
- §1 (flip doubling, local urposition space): unchanged from 033; see C31-C32 below.
- §2 A2 (Bonferroni-2 on the 31 castling/e.p. subcases): the ray walk is right. A fixed occupied square ends the
  ray (fixed Ke1 / black men / e.p. pawns block; a castling rook gives a check only orthogonally, at d ≥ 2, through
  empty squares); the fixed-empty e.p. squares (bf6, bf7) are transparent. In a legal WTM e.p. position Black has
  just moved, so Black's king cannot be in check — every excluded configuration is a check on the side not to move.
  Rays from one square meet only at that square, so the pair masks are disjoint. No gap.
- §3 Mode B (the pawn-column chain): I re-derived the six ways a ply changes the files' pawn strings and every
  case of Theorem 3.1 myself, then compared with the text:
  * quiet moves never change the strings (a pawn cannot pass a pawn on its file); a forward promotion removes the
    top W / bottom B; pawn takes pawn (incl. e.p.: the landing square is empty and adjacent to the captured pawn)
    replaces one B by W in place; pawn takes piece inserts; capture-promotion removes the top W; piece takes pawn
    removes one pawn.
  * components of the capture graph are intervals; nothing crosses between them; the per-component budgets add up
    to at most (wM, bM).
  * single file: 0 captures → "WB"; one Black man captured → {"", "W"}; one White man → {"", "B"}; two → "" (covered
    at cost (0,1)). Two files, one capture by a White pawn (cost (0,1)): before it both files are "WB" (no promotion
    possible), the source ends in {"", "B"}, the target in {"", "W", "WB", "WW", "WWB", "WBW"} (capture-promotion is
    impossible: the source's B blocks the W). Mirror for a Black pawn capture. Longer components: any strings, cost
    length − 1. These are exactly bits 0-4 of the 7 role classes and rules R1/R2/R3+. Theorem 3.1 holds.
  * flip invariance (Lemma 3.2): checked string by string ("WWB"↔"WBB", "WBW"↔"BWB", "W"↔"B", ...).
  * Lemma 3.4 (no failures at wM+bM = 0) only lets them skip a slice; skipping is conservative anyway.
  * Theorem 3.2: Mode B depends only on the board, so every urposition of a legal position survives; weights
    f(K) = (K−1)(K−2)/2 ≥ [K = 0] ≥ 0, so subtracting B2 over the failing set keeps an upper bound.
  Verdict: **no gap found**. Empirically (`adversarial/check_modeb.py` → `adversarial_output.txt`), my own Mode B
  predicate passes **all 594,147** distinct positions with ≤ 6 captures from 6,000 biased legal games (314,968 of
  them have ≤ 4 captures and at least one file that is not "WB", where the predicate actually constrains): **0 failures**.
- §4 arithmetic: the headline integers re-add exactly in Python (combined bound, C32 bound, sum of the 14 B2_fail
  slices) — see `c35_modeb/arith_check_output.txt`.
- Minor documentation point (no effect on the bound): the C35 statement says rule B2 ("no local double check on
  the side to move") is proved in `soundness_proof_5b.md`; it is only argued in `survey_report.md` §"Breakthrough
  #2". The argument is right (a local attacker can never be uncovered, and one move adds at most one local
  checker), but B2 is not part of the proven bound; it only feeds the ESTIMATED ~7.8e44 projection.

### Independent recomputation (`c35_modeb/`)
Own code, written from the definitions (033 §1.3/§3/§4, 036 §3), not from 036's or V-P's code:
- `modeb_dfa.py`: my Mode B predicate (from my own derivation above) as a layered automaton per (wM, bM), minimised;
  each automaton cross-checked against a brute-force search over all interval partitions on 20,000 random role
  sequences (`dfa_build_output.txt`, all 14 budgets OK).
- `pawn_dp.cpp`: board-side pawn-structure DP (enumerates the 3^6 contents of each file; opposing-pair multiplicity =
  number of adjacent "W then B" pairs; zones relative to the black king; white pawns barred from the two squares
  that would check it).
- `slice_count.py`: armies (C19 bishop-colour promotion bounds, (F), (G), minopp), piece placement by a generic
  zone-by-zone DP (a different decomposition from 033's closed form Φ), and the Bonferroni events by masking ray
  squares and fixing the checker, with no extra factor for identical checkers.
Compared with 036's logged per-square values (`compare_with_036.py` → `compare_with_036_output.txt`).
The counter was first written straightforwardly, then sped up by grouping Black's unrestricted Q/R/N (they only
enter through a binomial factor); the fast version reproduces the slow version's integers exactly on (0,1) and (0,2)
at a1 before being used for the larger slices.

**Results — every compared value matches, 0 mismatches:**
- Exact integers (Python, `compare_with_036_output.txt`, 12/12): a1 (wM,bM) = (0,1): **U_fail, S1_fail, S2_fail and
  B2_fail** (a complete Bonferroni-2 slice); a1 U_fail for (1,0), (0,2), (1,1), (2,0), (0,3), (3,0); d4 (0,1): U_fail
  and S1_fail.
- All 14 (wM,bM) slices at a1, U_fail, with the C++ port `slice_mod.cpp` (same definitions, bottom-up placement DP)
  evaluated modulo the primes 2^61−1, 2^62−57 and 2^63−25 (`mod_check.py` → `mod_check_a1_output.txt`,
  `mod_check_a1_part2_output.txt`): **14/14 agree with 036's logged integers in all three residues**, and the 7 of
  them that I also have exactly in Python agree with those too. This includes the five slices with wM+bM = 4, which
  carry 82% of the subtracted B2_fail. Since 036's 14 per-pair a1 values add up exactly to its logged a1 total
  (checked), my values reproduce 036's per-square a1 total (U_fail) as well. (Agreement in three independent ~62-bit
  residues by chance would have probability about 2^-180.)
- Not recomputed: S1/S2 for slices other than a1 (0,1) and d4 (0,1) S1 — the event sums need several hundred
  separate counts per slice, too slow here for wM+bM ≥ 2.

Limits: (1) A2 on the 31 castling/e.p. subcases was checked by reading only, not recomputed by me (V-P recomputed 25
of the 31). It is worth only 0.85% of the bound: without A2 (plain local counts on those slices) the same Mode B bound
is 1.012424e45 (036 README table). (2) Per-pair values are logged by 036 only for a1 and d4, so my exact comparisons
are on those two squares (plus the per-square subtotals); other squares rest on 036's run, V-P's 10-square clean-room
recount and the 1M Monte Carlo check.

## C31-C32 — local 5-zone bound 2.030499e45 and Bonferroni-2 bound 1.253672e45: CONFIRMED (limits below)

Proof review (`033/soundness_proof.md`, line by line):
- **Every excluded configuration is impossible in any legal position.** The counted space is WTM urpositions;
  legal WTM positions enter as themselves and legal BTM positions through `flip` (an injective involution that keeps
  C19's conditions). In both, the king of the side *not* to move is Black's and cannot be attacked. The exclusions
  are exactly attacks on that king: adjacent white king; white pawn on the two squares diagonally below it; white
  knight a knight's move away; white Q/R orthogonally adjacent; white Q/B diagonally adjacent (only bishops of the
  king's square colour can be there); the fixed castling rook on g1/h2 (resp. b1/a2) next to it; the fixed e.p. pawn
  attacking (2wf−bf, 6). Each is a check by a piece with no square in between, so it holds whatever else is on the
  board. Placements that are *not* checks (white rook diagonally adjacent, white knight adjacent, white king or queen
  a knight's move away, bishop of the other colour anywhere, black pieces anywhere) are all kept. Correct.
- **Bonferroni direction.** With K = number of rays from Black's king on which the first man at distance ≥ 2 is a
  white slider of the right kind, U − S1 + S2 = Σ f(K) with f(K) = 1 − K + C(K,2) = (K−1)(K−2)/2: f(0) = 1,
  f(1) = f(2) = 0, f(K) ≥ 1 for K ≥ 3. So every urposition gets weight ≥ 0 and every urposition of a legal position
  (K = 0) gets weight 1: the sum is ≥ the number of legal WTM positions (and of flipped BTM ones). The direction is
  right. Exact counting needs S1 not overcounted and S2 not undercounted; the event decomposition (unique first
  piece on a ray; rays from one square disjoint; identical checkers need no factor because they are placed on two
  distinct named squares) is right.
- Combining case 000 (Bonferroni) with plain local counts on the other 17 slices is valid (U ≥ B2 slice by slice).
- Arithmetic: C32's integer re-adds exactly (`c35_modeb/arith_check_output.txt`).

Independent numbers: my C35 counter is built on the same space (C19 bishop-colour armies, the 5-zone local
exclusions, the Bonferroni events), coded independently. Its exact agreement with 036's per-square U_fail, S1_fail,
S2_fail and B2_fail values (which 036 obtained on top of 033's machinery) exercises every exclusion and the event
counting, on the slices compared. In addition, on 6,000 biased legal games (`adversarial/`) all **789,005** distinct
no-e.p. positions satisfy the C16/C19 coverage conditions ((F), (G), enough opposing-pair files): **0 failures**.

Limits: I did not recompute 033's full per-square totals (all armies, all squares) or the 17 castling/e.p. slices;
those rest on 033's runs, V-P's clean-room recount (506/506 and 170/170 integers) and the 1M Monte Carlo check.

## C27 — pre-filters N1-N4: CONFIRMED (limits below)

Proof review (`029/proofs.md`, all four rules) plus code reading of the parts the proofs leave to the code
(`prefilters.cpp`: `hasAnySimpleLastMove`, `ruleN4_EnhancedRetro`, the N3 chain-DP option builders and solver):
- N1: sealed back-rank bishops, dead-trapped original bishops (captured on their home square by a piece, since the
  only pawn-capture squares are occupied all game), promotion lower bounds and the capped opposing-file event bound
  are all correct; every inequality goes the safe way.
- N2: pawn paths avoid squares occupied all game; capture costs are lower bounds; distinct items need distinct
  starting pawns; promoted bishops not on a sealed square cannot have promoted on one. Correct.
- N3: same column algebra as C35's Mode B (re-derived above) plus exact k = 2 enumerations; I read the option
  builders, the forward-promotion matching, the unmoved-pawn walls, the general relaxation and both DFS solvers and
  found no unsound pruning (the quick-reject cover bound, the "remaining files" promotion bound and the
  `len − 1 > remaining captures` cut are all valid lower bounds).
- N4: every kind of last move is generated (typed un-captures incl. pawns on ranks 2-7, un-promotions, D1-correct
  double pushes, e.p. un-captures with the origin square empty, un-castling only without remaining rights); the
  predecessor keeps P's castling rights (a subset of the true ones, which only loosens N1-N3); the 2-ply test leaves
  the predecessor's e.p. status open (the C9 fix). The dummy captured knight in `hasAnySimpleLastMove` is fine: any
  captured man blocks the same lines and cannot attack its own king.
- Empirical counterexample search (own generator, `adversarial/gen_games.py`, 6,000 games, seeds 20261207-20261210,
  policies biased to pawn captures, e.p., promotions incl. under-promotion, castling, few captures, frozen home pawns
  to create sealed/dead-trapped bishops): **791,413 distinct legal positions, 0 rejections** by any of
  N1/N2/N3a/N3b/N4a/N4b (`adversarial/adversarial_output.txt`). 57% of them (447,942) have ≤ 4 captures, where N1-N3 bite.

Limits: the CPU-time savings (23.8% net, 1.31×) and the rejection shares are measured numbers I did not re-measure.

---

## Files, exact commands, environment

Environment: Windows 11, i5-12400F, Python `D:\tools\venv\Scripts\python.exe -I` (CPython 3.12.16, python-chess
1.11.2), g++ 16.2.0 (WinLibs, `D:\tools\winlibs\mingw64\bin`), all builds `g++ -O2 -std=c++17`, binaries in
`D:\tools\tmp\r037_*.exe`. Run from the sub-folder named.

`c35_modeb/` (C35, C31-C32)
- `python -I modeb_dfa.py wM bM dfa_wM_bM.txt` for the 14 budgets → `dfa_build_output.txt` (brute-force cross-check,
  seed 1234 + 10 wM + bM).
- `g++ ... pawn_dp.cpp -o D:\tools\tmp\r037_pawn_dp.exe`; `g++ ... slice_mod.cpp -o D:\tools\tmp\r037_slice_mod.exe`.
- exact Python counts: `python -I slice_count.py wM bM SQ [U|S1|ALL]` → `recount_*_output.txt`
  (`recount_d4_output.txt` was stopped by me after d4 (0,1) S1; `R037_SLOW=1` selects the first, slower placement).
- modular C++ counts: `python -I mod_check.py SQ wM bM ...` → `mod_check_a1_output.txt`, `mod_check_a1_part2_output.txt`;
  `mod_events.py` (S1/S2 with the modular counter) was written but not run: too slow for the larger slices here.
- `python -I compare_with_036.py` → `compare_with_036_output.txt`; `python -I arith_check.py` → `arith_check_output.txt`.
- RAM watchdog used for the later Python runs: `memwatch.ps1` (run as `D:\tools\tmp\r037_memwatch.ps1`; output
  `memwatch_log.txt`).

`c34_d1_4/` (C34)
- `python -I ep_castling_static.py` → `ep_castling_static_output.txt`; `python -I castling_retro1.py` →
  `castling_retro1_output.txt`, `castling_retro1_dead.txt`.
- `retro1_family.exe X Y dead_KXvKY.fen` (10 families × both directions) → `retro1_output.txt`, `dead_*.fen.gz`.
- `retro2_family.exe X Y NUL cand2_KXvKY.txt` then `python -I depth2_check.py cand2_KXvKY.txt [claimed]` →
  `depth2_KRvKB_output.txt`, `depth2_all_output.txt`, `cand2_*.txt.gz` (gunzip before rerunning `depth2_check.py`).
- `python -I replay_cert_sample.py 20261207 40` → `replay_cert_sample_output.txt`; `python -I compare_with_035.py`
  → `compare_with_035_output.txt`. SHA-256 of the gzipped lists: `raw_lists_sha256.txt`. Hand checks:
  `depth3_handcheck.txt`.

`c33_pawns_home/` (C33)
- `g++ ... bfs_full.cpp -o D:\tools\tmp\r037_bfs_full.exe`, run in this folder → `bfs_full_output.txt`,
  `bfs_full_unreached.txt`; `mine51_sorted.txt` / `theirs51_sorted.txt` (diff: identical).
- `python -I bfs_kqkq_cell.py > bfs_kqkq_cell_output.txt`; hand checks `trap_handchecks.txt`.

`adversarial/` (C27, C35, C31-C32)
- `python -I gen_games.py SEED 1500 D:\tools\tmp\r037_games_SEED.fen` for SEED = 20261207..20261210 → 815,325 lines
  (`gen_games_output.txt`); the position files stay in `D:\tools\tmp\` (scratch, 47 MB; reproducible from the seeds).
- `python -I run_prefilters_check.py D:\tools\tmp\r037_games_all.fen` (uses `D:\tools\builds\prefilters\prefilters.exe
  classify-file`) and `python -I check_modeb.py D:\tools\tmp\r037_games_all.fen` → `adversarial_output.txt`.
