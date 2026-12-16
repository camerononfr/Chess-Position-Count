# Claims Ledger

Conventions per `AGENTS.md` and Session 1 rules:
- **Epistemic label**: `PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`.
- **Verification status**: Marked `VERIFIED` only after independent re-checking by a subagent that did not produce the claim (`Independent Claim Verifier`, conversation `7596e8d3-80b2-4d95-ad0f-eff25f1b766f`).
- Every proposed legality rule records what it changes (count, bound, or classification speed).
- Session 2b (2026-12-03) verifiers, each a subagent that did not produce the claim it checked; their scripts and raw outputs are in `experiments/007-spotchecks/`: **V-A** (Tromp omitted-slice estimate, `A-tromp-delta/`), **V-B** (1k pilot, `B-pilot-79/`), **V-C** (GitHub/history facts; report in `LOG.md`), **V-D** (EP scope + proof-game replays, `D-ep-scope-and-replays/`), **V-E** (texel audit, `E-texel-audit/`), **V-F** (10k pilot, `F-pilot-10k/`), **V-G** (promotion caveat C12, `G-c12-promotion/`). Session 3: **V-H** (C13 update, C14-C17, `H-session3/`). Session 4: **V-I** (C19, `I-session4/`), **V-J** (C18/C21/estimator, `J-session4/`). Session 5: **V-K1** (C23/pilot unknowns & Pos #13 illegality, `K-session5-unknowns/`), **V-K2** (C24/C20 exact `D1(3)`, `L-session5-exact3/`). Session 6: **V-M** (C25 stage-2 fix and its tests, `M-session6-stage2-fix/`). Side session (2026-12-06): **V-N** (`verifier-exp`, GitHub #10, pre-filters C27, sampling design C28, `N-side-session-exp/`), **V-O** (`verifier-docs`, overlooked ideas/bounds C29, `D1(4)` design C30, paper draft audit, `O-side-session-docs/`). Side session 2 (2026-12-06/07): **V-P** (`verifier-bounds`, local/Bonf-2 bounds C31–C32 and Task 5b all-18 Bonf-2 + Mode B C35, `P-side2-bounds/`), **V-Q** (`verifier-exact`, 32-man pawns-at-home C33 and 7-layer `D1(4)` C34, `Q-side2-exact/`). Side session 3 (2026-12-07): **V-R** (`verifier-cv`, CV pre-registration C36 and post-run checklist/settlement `040`, `R-side3-cv-checklist/`), **V-S** (`verifier-cert`, hard-position illegality certifier C37, `S-side3-certifier/`).

---

## C1. Corner Bishop Blocked by Unmoved Home Pawn (Hypothesis 5a)
- **Statement**: In any legal chess position reachable from the standard starting position, a black bishop cannot occupy `h8` while a black pawn occupies `g7`. By board/colour symmetry, the same holds for `(bBa8, bPb7)`, `(wBh1, wPg2)`, and `(wBa1, wPb2)`.
- **Epistemic label**: `PROVEN` (theorem) + `COMPUTED` (empirical impact)
- **Verification status**: **VERIFIED** (independently audited and re-counted by `7596e8d3-80b2-4d95-ad0f-eff25f1b766f`)
- **Proof**:
  1. At move 0, `h8` holds a black rook (not a black bishop) and `g7` holds a black pawn.
  2. Black pawns move/capture strictly southward (decreasing rank) and never occupy rank 8; thus no black pawn can ever enter `g7`. Consequently, a black pawn on `g7` at ply $t$ is necessarily the original `g7` pawn and has occupied `g7` continuously on all plies $0, 1, \dots, t$.
  3. A black bishop cannot be created on `h8` by promotion (black pawns promote only on rank 1) or placed on `h8` by castling. Therefore it could only enter `h8` by moving diagonally onto `h8`.
  4. The unique square diagonally adjacent to `h8` is `g7`; bishops cannot jump over occupied squares. Since `g7` has been continuously occupied since move 0, no bishop can ever move onto `h8`. Contradiction.
- **Counterexample / boundary search**:
  - **Colour matters**: A **white** bishop *can* occupy `h8` while a black pawn is on `g7` (via white pawn promotion on `h8`). Constructive 13-ply proof game (`experiments/003-hypotheses-verification/proof_games.json`, `contrast_5a_wBh8_bPg7`, independently verified): `h2h4 h7h5 g2g4 h5g4 h4h5 h8h6 f2f3 h6f6 h5h6 g4g3 h6h7 g3g2 h7h8b` → `rnbqkbnB/ppppppp1/5r2/8/8/5P2/PPPPP1p1/RNBQKBNR b KQq - 0 1`.
  - **Empirical counterexample search**: Tested against all `112,754` Texel-proven legal positions in `external/ChessPositionRanking/Texel.out.94903` + `Texel.out.95544` → **`0 / 112,754` false negatives** across all 4 symmetries.
- **Session 2b re-check**: proof game re-replayed in python-chess 1.11.2 by V-D (`experiments/007-spotchecks/D-ep-scope-and-replays/`); final position and witnessed property confirmed.
- **What it changes**:
  - **Classification speed (`COMPUTED`)**: In $O(1)$ (2 square lookups per corner), `(bBh8, bPg7)` rejects `447 / 77,693` (`0.58%`) of `Legality.hs`-surviving illegals in Tromp's 2M sample; all 4 symmetries reject `1,833 / 77,693` (`2.36%`) before running ProofKernel/BFS.
  - **Upper bound (`COMPUTED` empirical estimate)**: Rejects `247 / 100,000` (`0.247%`) for `h8` alone and `877 / 100,000` (`0.877%`) across all 4 symmetries in raw `sortedRnd100kFENs` (~`0.9%` potential shrinkage if embedded in a ranker).

---

## C2. Enemy-Half & Same-File Inverted Pawn Caps Under General Legal Play (Hypothesis 5b-A & 5b-E)
- **Statement**: The conjectures that in any legal position (A) at most 4 pawns per colour can simultaneously occupy the opponent's half ($\min(W_{5..7}, B_{2..4}) \le 4$), and (E) at most 4 files can simultaneously hold an inverted pair (a White pawn strictly above a Black pawn on the same file), are **FALSE**. In fact, **all 8 White pawns on rank 7 (`a7..h7`) and all 8 Black pawns on rank 2 (`a2..h2`)** are simultaneously reachable.
- **Epistemic label**: `PROVEN` (refuted by constructive counterexample)
- **Verification status**: **VERIFIED** (159-ply proof game independently replayed by `7596e8d3-80b2-4d95-ad0f-eff25f1b766f` with two standalone FIDE validators; `maxRep = 1`, `maxHalfmove = 11`)
- **Counterexample**: `experiments/003-hypotheses-verification/proof_games.json` → `counterexample_5b_all8_rank7_rank2` (159 plies, 4 White captures on `{a,b}` and `{c,d}` + 4 Black captures on `{e,f}` and `{g,h}` = 8 captures total, 0 promotions), reaching:
  `1r3b1r/PPPPPPPP/8/k7/8/K7/pppppppp/R1B2B2 b - - 0 1`
  (8 White pawns on `a7..h7`, 8 Black pawns on `a2..h2`, all 8 files simultaneously inverted).
- **Session 2b re-check**: proof game re-replayed in python-chess 1.11.2 by V-D (`experiments/007-spotchecks/D-ep-scope-and-replays/`); final position and witnessed property confirmed.
- **What it changes**: Eliminates two false candidate constraints before wasting effort trying to build them into a ranker or legality filter.

---

## C3. Capture-Parametrized Crossing & Inversion Bounds (Hypothesis 5b-B)
- **Statement**: In any legal position reached by a game with $c_p$ pawn captures (including en passant and capture-promotions) and $c = 32 - \text{totalPieces}$ total captures:
  1. For every horizontal split rank $r \in \{2, 3, 4, 5, 6\}$,
     $$W_{>r} + B_{\le r} \le 8 + c_p \le 8 + c \quad \Longrightarrow \quad \min(W_{>r}, B_{\le r}) \le 4 + \left\lfloor \frac{c_p}{2} \right\rfloor.$$
     In particular, when **$c_p = 0$** (no pawn captures, e.g., any 32-piece position) and $r = 4$, **$\min(W_{5..7}, B_{2..4}) \le 4$** (at most 4 pawns per colour in the opponent's half).
  2. The number of inverted files $k_{\text{inv}}$ (files containing a White pawn strictly above a Black pawn) satisfies **$k_{\text{inv}} \le c_p \le c$**.
- **Epistemic label**: `PROVEN` (theorem + sharp constructive witnesses) + `COMPUTED` (filter impact check)
- **Verification status**: **VERIFIED** (proofs, sharpness game, and Texel filter impact independently checked by `7596e8d3-80b2-4d95-ad0f-eff25f1b766f`)
- **Proof**:
  1. Partition surviving White pawns on ranks $> r$ into non-capturing $N_W$ and capturing $S_W$, and surviving Black pawns on ranks $\le r$ into non-capturing $N_B$ and capturing $S_B$. Pawns in $N_W \cup N_B$ never left their starting file, and on any file $f$ two non-capturing pawns maintain $\text{rank}(W_f) < \text{rank}(B_f)$, so $N_W$ and $N_B$ occupy disjoint subsets of $\{a..h\}$ and $|N_W| + |N_B| \le 8$. Each pawn in $S_W \cup S_B$ executed at least 1 distinct pawn capture, so $|S_W| + |S_B| \le c_p \le c$. Summing yields $W_{>r} + B_{\le r} \le 8 + c_p \le 8 + c$.
  2. On each inverted file $f$, at least one pawn in the inverted pair must have made $\ge 1$ pawn capture (else both stayed on $f$ with $\text{rank}(W) < \text{rank}(B)$). Choosing one such pawn per inverted file gives $k_{\text{inv}}$ distinct capturing pawns, hence $k_{\text{inv}} \le c_p \le c$.
- **Sharpness witnesses**:
  - $c_p = 0$: `sharpness_5b_0cap_4perColour` (16 plies, 32 pieces, 0 captures) → `rnbqkbnr/pppp4/8/PPPP4/4pppp/8/4PPPP/RNBQKBNR w KQkq - 0 1` ($W_{5..7} = B_{2..4} = 4$).
  - $c_p = 8$: `counterexample_5b_all8_rank7_rank2` ($W_{5..7} = B_{2..4} = 8$, $k_{\text{inv}} = 8 = c_p$).
- **Session 2b re-check**: proof game re-replayed in python-chess 1.11.2 by V-D (`experiments/007-spotchecks/D-ep-scope-and-replays/`); final position and witnessed property confirmed.
- **What it changes**: **Nothing** for Tromp's bound or classification speed once weakened to total captures $c$: Tromp's existing `minopp` inequality already algebraically implies $W_{>r} + B_{\le r} \le (W + B) - \text{minopp} = 8 + c - w_{\text{proms}} - b_{\text{proms}} \le 8 + c$, and `0 / 190,447` Texel 2M survivors violate it. Recorded here (per `AGENTS.md`) because it pinpoints the exact valid core of the user's "4 per colour" intuition.

---

## C4. Four-File Vertical Half (`a..d` / `e..h`) Pawn Cap (Hypothesis 5b-C)
- **Statement**:
  1. The conjecture that at most 4 pawns per colour can occupy the 4-file queenside `a..d` (or kingside `e..h`) is **FALSE**: **7 White pawns and 7 Black pawns** can simultaneously occupy `a..d`.
  2. Placing **8 White pawns and 8 Black pawns simultaneously** in `a..d` (or `e..h`) is **IMPOSSIBLE** (so **7 per colour** is the exact simultaneous maximum in `a..d`/`e..h`).
- **Epistemic label**: `PROVEN` (constructive 7-per-colour game + impossibility proof for 8-per-colour)
- **Verification status**: **VERIFIED** (132-ply proof game and impossibility proof independently checked by `7596e8d3-80b2-4d95-ad0f-eff25f1b766f`; `maxRep = 1`, `maxHalfmove = 38`)
- **Evidence**:
  - **Refutation of $\le 4$ & sharpness of 7**: `experiments/003-hypotheses-verification/proof_games.json` → `counterexample_5b_7perColour_queenside` (132 plies, 14 captures, 0 promotions), reaching:
    `8/pppP4/k1pP4/3P3p/3p3P/1KPp4/PPPp4/8 w - - 0 1` (7 White + 7 Black pawns in `a..d`).
  - **Impossibility of 8 per colour**: If all 16 pawns survive as pawns, 0 pawns are captured or promoted, so each side has at most 7 capturable non-king non-pawn pieces (14 total). Moving the `e, f, g, h` pawns into `a..d` requires at least $1 + 2 + 3 + 4 = 10$ pawn captures per side ($10 > 7$, combined $20 > 14$). Contradiction. *(Contrast: in the central 4 files `c..f`, moving `a, b, g, h` in costs only $2 + 1 + 1 + 2 = 6 \le 7$ captures per side.)*
- **Session 2b re-check**: proof game re-replayed in python-chess 1.11.2 by V-D (`experiments/007-spotchecks/D-ep-scope-and-replays/`); final position and witnessed property confirmed.
- **What it changes**: The underlying per-side pawn-capture distance bound (`minPawnCapturesDP <= enemyMissing` in `experiments/002-pilot-pipeline/classifier.mjs`) **already generalizes this** and catches `6,485 / 77,693` (`8.35%`) of `Legality.hs`-surviving illegals in Tromp's 2M sample with `0 / 112,754` false negatives.

---

## C5. Single-Rank and Single-File Pawn Caps (Hypothesis 5b-D)
- **Statement**:
  1. On any single rank $r \in \{2..7\}$, $\min(W_r, B_r) \le 4$ (trivially, since a rank has 8 squares; not due to pawn crossing).
  2. On any single file $f \in \{a..h\}$, $\min(W_f, B_f) \le 3$ (trivially, since a file has 6 pawn squares on ranks 2–7).
  3. For **one colour alone** on a single file, "at most 4" is **FALSE**: **6 White pawns** (filling all 6 pawn squares `d2..d7`) is legally reachable.
- **Epistemic label**: `PROVEN` (trivial pigeonhole + 67-ply constructive counterexample)
- **Verification status**: **VERIFIED** (67-ply proof game independently replayed by `7596e8d3-80b2-4d95-ad0f-eff25f1b766f`; `maxRep = 1`, `maxHalfmove = 5`)
- **Counterexample for single-file one-colour $\le 4$**: `experiments/003-hypotheses-verification/proof_games.json` → `counterexample_5b_6white_dfile` (67 plies, optimal 9 White captures, 0 promotions), reaching:
  `5b1r/p2P2kp/3P1pp1/3P4/3P4/3P1N2/3P2PP/RNBQKB1R b KQ - 0 1` (6 White pawns on `d2..d7`).
- **Session 2b re-check**: proof game re-replayed in python-chess 1.11.2 by V-D (`experiments/007-spotchecks/D-ep-scope-and-replays/`); final position and witnessed property confirmed.
- **What it changes**: Clarifies trivial square-count bounds vs false single-file conjecture; no new constraint beyond pawn-capture assignment (`classifier.mjs`).

---

## C6. Tromp's `Ranking.hs` (`cpr`) omits some legal en passant positions (HEAD `e7882b7`)
- **Statement**:
  1. `cpr` ranks exactly 8726713169886222032347729969256422370854716254 urpositions, while `src/CountChess.hs` at `e7882b7` ("fix incorrect ep counts bug") counts 8727878536878208144190883427864082859392620550; the difference ΔN = 1165366991986111843153458607660488537904296 (+0.013354%).
  2. The only cause: for White to move (Black to move is the mirror), with the capturing pawn on rank 5 of file w_f and the just-pushed pawn on rank 5 of file b_f, `Ranking.hs` (`epRCase`, `Ranking.hs:363-367`) allows only the opposing pairs that use one of those two pawns — (7,5),(6,5) on w_f and (5,4),(5,3),(5,2) on b_f — whereas `CountChess.hs` also counts the non-EP nearest pairs (7,6),(4,3),(3,2),(4,2) on w_f and (4,3),(3,2),(4,2) on b_f. Everything else in the two counts is identical.
  3. Consequences: some legal EP positions have no preimage in `cpr` (m_cpr = 0), and some have fewer preimages than the multiplicity `cpr` reports (0 < m_cpr < m_full). Both happen exactly when the position's `minOpp` selections need an omitted pair; this occurs for `minOpp` = 1..7, never 8 (an omitted pair leaves an EP pawn unpaired, so `minOpp` ≤ 7). Witnesses: the 10-ply game `1. d4 e5 2. Nf3 Nc6 3. Ng1 e4 4. Nf3 Ne5 5. dxe5 d5` → `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6` (m_full = 1, m_cpr = 0; `cpr rank` crashes in `unplaceOpp`); `sortedRnd1mFENs` line 495150 (m_full 4, m_cpr 3); issue #928's position (m_full 7, m_cpr 1).
- **Epistemic label**: `PROVEN` (code reading + legal game) + `COMPUTED` (native counts, crash tests, exact rewrites)
- **Verification status**: **VERIFIED** — session 1 (`7596e8d3…`); session 2b by V-D (independent Python rewrites of both counts reproduce both totals and all 18 per-case values; pair lists and condition checked by reading `Chess/Position.hs:117-120`, `Ranking.hs:363-390`, `CountChess.hs:89-104`; corrected the `minOpp` range from 1..8 to 1..7) and V-A (native `cpr.exe` multiplicity checks). Native `countChess.exe` total re-run by the lead in session 2b. The 10-ply game replayed in python-chess by session 2 and by V-D.
- **Already known upstream (VERIFIED by V-C from the GitHub API, 2026-12-03)**: issue #927 (MichaelSpece, 2026-08-11, "Legal en-passant position has no urposition preimage") — open; Tromp replied the same day congratulating the reporter on winning the bounty. Issue #928 (same reporter, 2026-08-11, multiplicity 7 instead of 1) — open; Tromp (2026-09-09): not a separate issue from #927. PR #929 (iQodeIT, opened 2026-08-12, second commit 2026-08-13) changes `Ranking.hs` and adds tests — open, unmerged. Tromp's comment on #927 (2026-09-09, edited 09-29) already gives the new size 8727878536878208144190883427864082859392620550 and says the estimates are unaffected. `e7882b7` (2026-09-29) changed only `src/CountChess.hs`; `Ranking.hs`, `README.md` and `estimate.pl` still use the old size. **So this is not a new finding; our addition is the measured size of its effect (C7).** Session 2's statements that the $256 bounty was "awarded" and #928 "declined" over-read the thread: Tromp's words are a congratulation and "same root cause"; payment is not visible.
- **Bounty assessment**: neither bounty is available to us — the $256 is for the *first* unrankable legal position (claimed in #927) and Tromp ruled the wrong-multiplicity case (#928) the same issue.
- **What it changes**:
  - **Upper bound**: `cpr`'s size is no longer a bound *by construction* (the ranking misses some legal positions). The construction-backed bound is now 8727878536878208144190883427864082859392620550 (`PROVEN` only to the extent that `CountChess.hs` counts a superset of legal positions — Tromp's construction, not re-proved by us). 8726713…254 is still above the number of legal positions by a factor of about 18 (`ESTIMATED`, from every sample-based estimate), but that is no longer a proof. Session 2's wording "NOT a valid upper bound" was too strong.
  - **Estimates**: see C7 — the effect is about +0.0017%, far inside the error bars.

---

## C7. Effect of the C6 omission on Tromp's 1M/2M estimates
- **Statement**: Tromp's estimator draws from `cpr`'s space and divides by the multiplicity `cpr` reports (m_full), so its expectation is L − B with B = Σ_legal (m_full − m_cpr)/m_full ≥ 0. B is estimated without bias by ΔN·mean(1_legal/m_full) over uniform draws from the omitted slice ΔU. From 10,000 ΔU draws (seed `tromp-ep-delta-slice-10k-v1`): 9,677 statically illegal, 323 to texelutil → 89 legal (57 with m_cpr = 0, 32 with 0 < m_cpr < m_full), 234 illegal, 0 unknown. B_omit = 6.64e39 (SE 8.8e38), B_mult = 1.53e39 (SE 2.8e38), **B = 8.18e39 (SE 9.2e38)**, i.e. +0.0017%. Corrected estimates: 1M#1 4.790900e44 ± 3.877e42; 1M#2 4.853122e44 ± 3.900e42; **2M 4.822011e44, 95% CI [4.794514e44, 4.849508e44]** (published 4.82193e44 ± 2.74973e42). The shift is 0.3% of the CI half-width: Tromp's "estimates unaffected" (#927) is confirmed quantitatively. Naive rescaling by N_HEAD/N_cpr would overstate the shift ~8×.
- **Epistemic label**: `PROVEN` (bias formula) + `COMPUTED` (sample counts) + `ESTIMATED` (B and corrected estimates)
- **Verification status**: **VERIFIED** by V-A: 89/89 proof games replayed in python-chess; m_full/m_cpr checked with native `cpr.exe` (0 mismatches; m_full of the 245 unrankable survivors only via a re-implementation that matched cpr on 290,447 lines); native `cpr size` gives ΔN exactly; sampler reviewed and re-run byte-for-byte (χ² p = 0.32, 0.86); 300/300 static rejections confirmed illegal (7 only via texel "No possible last move"); estimator algebra and all numbers recomputed; Tromp's `estimate.pl` reproduces the three published values (after dropping one free-text line in `Texel.out.95544`).
- **Caveat**: counts texel's illegal verdicts as correct. The C9/C10 patched build still rejects all 234 (C11), so those two bugs are not involved.
- **What it changes**: removes the C6 objection to using Tromp-style sampling for Level 2; the correction is far below sampling error.

---

## C8. First complete pilot estimate (1,000 positions, Tromp's space)
- **Statement**: Of 1,000 uniform draws from `cpr` (seed `chess-positions-session1-pilot-1000-v1`), 50 are legal (proof games found by `texelutil proofgame -f -o`), 950 illegal (921 by our static classifier, 29 by texelutil), 0 unknown. Horvitz–Thompson estimate L = 4.319723e44, SE 5.972962e43, 95% CI [3.149044e44, 5.490402e44]. Österlund's 4.823692e44 lies inside.
- **Epistemic label**: `COMPUTED` (counts, proof replays) + `ESTIMATED` (L and CI)
- **Verification status**: **VERIFIED** by V-B: re-ran texelutil (byte-identical final output), replayed all 50 proof games in python-chess, recomputed the estimate exactly, checked 97 sampled ranks with native `cpr.exe unrank`, confirmed 150/150 random static rejections illegal.
- **Caveats**: 28 of the 29 texel rejections ("No proof kernel" ×20, "No possible last move, all moves rejected" ×8) rest on texel alone; C9/C10's patched texel still rejects all 29 (`experiments/008…/raw/pilot_illegal29.both.out`), so the two known bugs are not involved, but no independent proof exists. The space omits ΔU (C6), effect ~1e40, negligible here. Superseded in precision by C13.
- **What it changes**: First end-to-end estimate from our own pipeline; checks that the pipeline reproduces the published value within its (wide) error.

---

## C9. texelutil stage 1 can reject a legal position: missing en passant predecessor
- **Statement**: `ProofGame::computeLastMoves` (`external/texel/lib/texelutillib/pg/proofgame.cpp:149,180`) calls `RevMoveGen::genMoves(..., includeAllEpSquares = false)`, so the position before the last move is rebuilt without an en passant square. When the true previous move was a double pawn push that left a legal EP capture, texel tests the wrong predecessor and can reject the position. Witness: the legal 61-ply game in `experiments/008-texel-false-rejections/README.md` (F1.1) reaches `r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -`; `texelutil proofgame -f` says `illegal: No possible last move, all moves rejected`.
- **Epistemic label**: `PROVEN` (legal game verified in python-chess; texel verdict `COMPUTED`; mechanism by code reading and by a switchable patch that flips exactly this verdict)
- **Verification status**: **VERIFIED** by V-E (replay, verdict + debug log, code reading, patch diff, switch table). Game first found by session 2 (`experiments/005…`).
- **Counterexample search**: see C11 — 0 occurrences in ~2.01M random draws.
- **What it changes**: a correctness caveat on stage 1 of Österlund's estimator; size bounded in C11.
- **Upstream status (session 3)**: not reported or fixed upstream (COMPUTED from the GitHub API by a research
  subagent, `experiments/012-texel-issue-report/upstream_check.md`; lead re-checked that master = b1883f8 and that
  the 8 issues are unrelated). Draft issue `experiments/012…/issue-report.md`, not submitted.
- **Upstream status (side session, 2026-12-06 — `COMPUTED`, VERIFIED by V-N)**: **Confirmed by Peter Österlund** on
  GitHub (`https://github.com/peterosterlund2/texel/issues/10`, `open`, opened `2026-12-04T13:27:35Z` by
  `camerononggg`, title *"proofgame -f stage 1 can reject legal positions (missing e.p. predecessor; assumed unforced
  capture)"*). Comment `#7438524486` by `peterosterlund2` (`OWNER`) at `2026-12-05T13:10:27Z`: *"Thanks, this is much
  appreciated. I can confirm that these are bugs and that the 2M sample is unaffected. I will also check my `rndfen`
  sample before pushing the fixes."* As of `2026-12-06`, `master` remains `b1883f8ddf` (fixes not yet pushed). Raw API
  log: `experiments/028-side-research/upstream_github_20261206.txt`; independently verified by V-N
  (`experiments/007-spotchecks/N-side-session-exp/verify_github_issue10_output.txt`, 21/21 checks PASS).

---

## C10. texelutil stage 1 can reject a legal position: unforced capture assumed
- **Statement**: Stage 1 (`proofgamefilter.cpp:279`) runs `computeLastMoves` with `useNonForcedIrreversible = true`; when ≥ 2 irreversible last moves survive and no quiet move is valid, texel assumes the first one generated (captured-piece order Q, R, B, N, P; `proofgame.cpp:257-263`). If the true last move is another, a legal position can be rejected. Witness: the legal 79-ply game (008 README, F1.2) ending `40. exf7#` (capturing a knight) → `r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -`; texel assumes `exf7` captured a queen and says `illegal: No proof kernel forced: wxLB`.
- **Epistemic label**: `PROVEN` (as C9)
- **Verification status**: **VERIFIED** by V-E. Game first found by session 2.
- **What it changes**: as C9.
- **Upstream status (session 3)**: as C9. `doc/proofgame.md` documents the arbitrary pick only as a search
  heuristic (introduced in code at 389fb67, 2022-01-20; `doc/proofgame.md` created bfa470d, 2022-04-02); nothing says
  stage-1 `illegal:` verdicts depend on it.
- **Upstream status (side session, 2026-12-06 — `COMPUTED`, VERIFIED by V-N)**: **Confirmed by Peter Österlund** on
  GitHub (`peterosterlund2/texel#10`, comment `#7438524486` at `2026-12-05T13:10:27Z`; details in C9 above; raw log
  `experiments/028-side-research/upstream_github_20261206.txt`, verified by V-N).

---

## C11. Those two bugs bias 4.823692e44 by at most 1.65e40 (95%)
- **Statement**: (a) The current texelutil stage 1 rejects 0 of the 112,754 positions Tromp proved legal. (b) A build with both bugs switched off (C9, C10) releases 0 of the 77,670 positions texel rejected in Tromp's 2M sample (the 23 others are Tromp's hand-proved illegal positions, which stage 1 never rejected), and 0 of the 263 texel rejections in our ΔU and pilot samples. (c) Hence, with zero events in 2,000,000 draws from Tromp's space and 10,000 from ΔU, the number of legal positions those bugs make stage 1 reject is ≤ 1.65e40 at joint 95% confidence: ≤ 0.0034% of 4.823692e44, ≤ 4.3% of Österlund's CI half-width. Point estimate 0.
- **Epistemic label**: (a), (b) `COMPUTED`; (c) `ESTIMATED`
- **Verification status**: **VERIFIED** by V-E (recounted from the saved raw outputs, re-ran 3,000 + 3,000 positions with seed 20261203 matching line for line, re-derived the bound; its wording corrections are applied in the 008 README).
- **Assumptions / limits**: detects only false rejections caused by these two bugs or by changes since Tromp's texel; assumes `Legality.hs` and our `classifier.mjs` are sound and that `CountChess.hs` covers every legal position; assumes Österlund's stage-1 build gives the same verdicts as b1883f8 (not documented).
- **Extended in session 2b (C12)**: the zero-event data also hold with all four fixes on together (C9, C10, exact goal test, permissive move generation): 77,670/77,670 still rejected, plus all 234 ΔU and 29 pilot rejections. So the same bound covers C12(b) too.
- **What it changes**: Österlund's estimate and CI stand as published, up to this bound. Tromp's estimates: only indirectly (older build, `-o` mode).

---

## C12. Third stage-1 caveat (tied promotion counts): harmless in the goal test; not seen in move generation
- **Statement**: `ProofKernel::PawnColumn::computeGoalData` sets `nProm = -1` for a *tied* file state, where no single offset of the goal pawns gives both colours their best promotion counts (`proofkernel.cpp:376-389`). (a) In `isGoal` (`:512`), which refuses any tied file, this never changes the result: an exact test that tries every offset of a tied file accepts exactly the same states. (b) In `genMoves` (`:737`, "pawn takes a piece promoted on this file", skipped while that file is tied), treating tied files permissively changes no stage-1 verdict in any sample we have.
- **Epistemic label**: (a) `PROVEN` (code-reading argument, `experiments/008…/README.md` F5 item 4: a complete file state always has a dominating offset, so tied states are never complete; at a goal leaf all captures are made, so every file must promote all its surplus pawns, i.e. be complete) + `COMPUTED` corroboration (exact test accepted 0 of 462,970 tied goal tests where the generous `max` test accepted 45,404). (b) `COMPUTED`; its bias is `ESTIMATED` jointly with C9/C10 in C11.
- **Evidence**: patch `experiments/008…/texel_session2b_v3.patch`, switches `TEXEL_PATCH_PROM` (generous `max` at both places), `_PROM_GOAL`, `_PROM_GEN`, `_PROM_EXACT`, `_PROM_STATS`; raw data `experiments/008…/raw/c12/`. Generous `max` at both places released 222 of Tromp's 77,670 texel-illegal positions at stage 1 (worst case +9.4e41 = 0.19% if all were legal); full proof search on them: 0 legal in 16 passes (stopped). `max` only in the goal test released all 222; `max` only in move generation released 0; the exact goal test released 0 (also combined with move-generation `max`). With all four fixes on (`TEXEL_PATCH_EP`, `_NFI`, `_PROM_EXACT`, `_PROM_GEN`) stage 1 still rejects 77,670 of the 77,693 texel-illegal positions of Tromp's sample, the other 23 being exactly Tromp's manual positions; the output is byte-identical to the C9/C10-only run; it also still rejects all 234 ΔU, 29 pilot and 268 10k-pilot texel rejections. (An earlier inference from the 222 that relied on monotonicity was dropped; see Verification.) With no switch the patched binary reproduces the original (300 positions, both C9/C10 witnesses).
- **Verification status**: **VERIFIED** by V-G (`experiments/007-spotchecks/G-c12-promotion/`): proof checked against the original source, with one addition (the dead-bishop captures in `initSearch1` skip the capture-count check, but `goalPossible()` rejects negative counts before `search(0)` in stage 1; the `findAll()` debug path is not covered); independent enumeration of `computeGoalData` (260,100 entries, 192 tied, none tied and complete — agrees with session 2); patch reviewed; all runs reproduced byte-identically; 200,000 synthetic leaves gave 0 counterexamples (positive control 7,377 with one capture pending); its own GEN+EXACT run on all 77,693 matches. V-G corrected the lead's monotonicity shortcut (replaced by the direct run). **Not covered**: `:737` also skips files where the goal pawns do not fit at all (`nProm = -1` for no matching offset); no switch tests that.
- **Counterexample search**: the 2M-draw zero-event test of C11, now run with all four fixes together.
- **What it changes**: removes the 0.19% worst case; the bound of C11 (≤ 1.65e40, 95%) now covers C9, C10 and C12(b) together. Session 2's enumeration (`experiments/005…`, 192 tied states of 260,100, none complete) agrees with the lemma in (a).

---

## C13. 10,000-position pilot estimate (Tromp's space)
- **Statement**: Of 10,000 uniform draws from `cpr`'s space (seed `chess-positions-session2-pilot-10k-v1`, pre-declared in session 2's `006`), 569 are legal (texel proof games, all 569 replayed in python-chess), 9,426 illegal (9,158 by our static classifier, 268 by texelutil), 5 unknown (texel gave up). Horvitz–Thompson estimate L = 4.853507e44, SE 1.988897e43, 95% CI [4.463690e44, 5.243324e44]. Counting the 5 unknowns as legal: 4.897141e44, CI up to 5.288620e44. An interval covering both cases is [4.46e44, 5.29e44]; Österlund's 4.823692e44 and Tromp's corrected 4.822011e44 (C7) both lie inside.
- **Epistemic label**: `COMPUTED` (counts, replays) + `ESTIMATED` (L and CI)
- **Verification status**: **VERIFIED** by V-F: stage 0 re-run byte-identical; independent sampler reproduces all 10,000 ranks; native `cpr.exe unrank` matches FEN and multiplicity on 150/150 sampled ranks; 300/300 random static rejections confirmed illegal (266 by python-chess or simple counting, 34 only by texel); all 9,158 static rejections are either settled by simple rules (8,190) or also rejected by `texelutil -f` (968); 569/569 replays; the 268 texel verdicts reproduce line for line; estimate matches every printed digit (Σ1/m = 3337/6). Not re-checked by V-F: the 5 unknowns, the patched-texel runs.
- **Caveats**: the 268 texel rejections rest on texel alone; the patched texel (C9, C10, C12 switches) still rejects all 268, so the known stage-1 caveats are not involved. The interval assumes every illegal verdict is correct. The space omits ΔU (C6), +8.2e39, negligible here.
- **Session 3 update (5 unknowns)**: 4 of the 5 are legal (texel with `-retry -rndkernel`, seeds 1-12; all 5
  proof games replayed in python-chess), 1 remains unknown (`1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`).
  Now 573 legal / 9,426 illegal / 1 unknown: L = **4.888414e44**, 95% CI **[4.497266e44, 5.279562e44]**; with the
  last unknown legal, 4.897141e44 (CI to 5.288620e44, unchanged). ESTIMATED; `experiments/010-loose-ends/`.
  **VERIFIED** by V-H (own replays of the 4 new games; own recomputation of the estimate, every digit equal).
- **What it changes**: our own pipeline now gives ±8% (SE 3.0× smaller than C8, as √10 predicts). It is a pipeline check, not a competitor to the 2M estimates (±0.6%) or Österlund's (±0.08%). Details: `experiments/009-pilot-10k/README.md`.

---

## C14. Tromp's golden files reproduce on our native build
- **Statement**: The native GHC 9.8.4 builds of Tromp's `cpr` and `legal` (source identical to `external/`, e7882b7)
  reproduce his golden files byte for byte (ignoring CR/LF): `cpr unrank` of `sortedRnd{100,1k,10k,100k}Ranks`,
  `cpr rank` of the matching `…FENs`, `legal` on `sortedRnd{100,1k,10k}FENs`, and the rank→unrank round trip of
  `sortedRnd100kLegalFENs` and of `sortedRnd1mLegalFENs` (Tromp's Makefile targets `testRnd100kLegalFENs`,
  `testRnd1mLegalFENs`). `randomRs` does **not** reproduce `sortedRnd*Ranks`, as Tromp's README predicts: his
  files come from Haskell random-1.1, our build links random-1.3.1. Not run: unrank/rank of the random 1M sample
  (not a Makefile target; stopped to save an hour).
- **Epistemic label**: `COMPUTED`
- **Evidence**: `experiments/010-loose-ends/golden/run_golden.sh`, `golden_log*.txt`; outputs in `D:\tools\tmp\s3\golden\`.
  Batched runs cost ~10-25 min each, almost all start-up.
- **Verification status**: **VERIFIED** by V-H for 100 / 1k / 10k / 100k, `legal` and the 100kLegal round trip
  (own diff script, CR/LF ignored, SHA-256 of normalised content equal), and for the 1M legal round trip (V-H's
  final diff run: 1,000,000/1,000,000 lines, SHA-256 equal; `H-session3/raw/golden_diff_output.txt`).
- **What it changes**: replaces session 2's unlogged claim; the native `cpr` is a trusted reference for later work.

## C15. Why positions in Tromp's space are illegal: shares of the space
- **Statement**: On Tromp's uniform 1M sample of `cpr`'s space with every rule evaluated independently, the share
  of draws (= of the urposition space, ±0.001 at 95%) on which each sound rule fires is: side not to move in check
  **0.7394** (0.5726 with a pawn, knight or adjacent checker; 0.1668 only distant sliders); bishop-colour promotion
  budgets **0.3933** (0.3968 with trapped original bishops); triple+ check **0.1232**; adjacent kings **0.1025**;
  no possible last move (1-ply) 0.0591; pawn-file capture budget 0.0333; Tromp's illegal double checks 0.0281;
  corner bishop (C1) 0.0084; e.p. without a legal e.p. capture 0.0054. 8.26% of the space survives all rules:
  5.60% legal and 2.66% illegal only by texel (2.06% "No proof kernel"). No rule fires on any of the 56,011 legal
  positions of the sample.
- **Epistemic label**: `COMPUTED` (counts) + `ESTIMATED` (shares of the space). The rules are those of
  `Legality.hs` and our session-1 `classifier.mjs`, already tested on all 112,754 + 569 legal positions; adjacency,
  check on the side not to move and triple check are standard (no legal move leaves or puts the mover's king in
  check; one move gives at most two checks, e.p. included); bishop colours: see C16. "In check" means attacked
  by a piece other than the king (adjacent kings are a separate rule; counting them too gives 0.767, V-H).
- **Evidence**: `experiments/013-illegality-causes/` (`features.mjs`, `analyze.py`, `analyze_output.txt`,
  `feat1m.tsv.gz`). Our JS port of `Legality.hs` reproduces Tromp's published 1M reason table exactly.
- **Verification status**: **VERIFIED** by V-H for adjacency, check on the side not to move, number of checks,
  triple check and bishop-colour budgets: its own python-chess code agrees row by row on all 1,000,000 draws and
  none fires on a legal draw. The other six rules' shares were not recomputed independently. The 10k pilot
  (independent seed) reproduces every share within its 95% error (`experiments/013…/other_sets_output.txt`).
- **What it changes**: ranks the candidate constraints by how much they could shrink the space (task 2a).
  Note: the shares are of draws from the urposition multiset, i.e. of N, not of distinct positions.

## C16. Tromp's count refined by bishop square colours: 5.2776e45, a documented upper bound 39.5% below Tromp's
- **Statement**: Replacing Tromp's bishop-promotion term max(b−2,0) by max(lb−1,0)+max(db−1,0) (light/dark
  bishops) everywhere in `CountChess.hs` gives exactly **5277601197936340248908216947114238374379880006**
  (≈ 5.277601e45; with the e.p. pair tables of `CountChess.hs` e7882b7) and 5276902434815015936517158933313844442639267630
  (with `Ranking.hs`'s tables, i.e. `cpr`'s space). Both are 0.6047 of Tromp's corresponding totals. Every legal
  position is counted at least once in the first, so it is an upper bound on the number of legal positions,
  conditional on assumption P below. The second is only the size of the refined `cpr` space, **not a bound**:
  64 legal positions fall outside it (63 in the C6 slice, plus `2NR2q1/2Qnnr1n/1B3k2/pPBB1b2/Q1Q5/Kp2rRN1/nP1N3P/1br5 w - a6`).
- **Session 4 update: P is now `PROVEN` (C19), so the bound 5.2776e45 is `PROVEN`** (relative to the computed
  count, which V-H recounted independently). The text below is kept as written in session 3.
- **Epistemic label**: counts `COMPUTED`; bound **`PROVEN` conditional on P**, with P `CONJECTURED`.
  P: *every legal position is covered by Tromp's construction (CountChess e7882b7 tables) when his promotion lower
  bounds are replaced by the true promotion counts of some game reaching it.* Given P: army feasibility, the two
  guards and minOpp only tighten as promotion counts grow, and max(lb−1,0)+max(db−1,0) ≤ the true count (one
  original bishop per colour per side; bishops never change square colour), so the position is still covered.
  P is stronger than what Tromp's own bound needs (coverage with his own lower bounds), because the guards use
  bpx = np − bp − bproms; Tromp argues his lemma only informally. Evidence for P: for all 113,466 proven-legal
  positions, plugging in the actual promotion count of their proof game keeps multiplicity ≥ 1 (0 counterexamples,
  V-H `h1c_true_proms.py`).
- **Evidence**: `experiments/015-bishop-colour-count/`. Self-check: the same code with Tromp's bishop rule
  reproduces both of his totals digit for digit (Vandermonde). Monte Carlo from Tromp's 1M sample with
  per-position multiplicities (a different code path, which also reproduces `cpr`'s multiplicity on all 1M draws):
  5.269658e45, 95% CI [5.261271e45, 5.278045e45], containing the exact value.
- **Counterexample search**: refined multiplicity ≥ 1 for all 113,466 proven-legal positions we have (Tromp's
  112,754; our pilots' 50 + 573; 89 ΔU).
- **Verification status**: **VERIFIED** by V-H: code review against `CountChess.hs`; an independent exact recount
  with a different decomposition (per-file generating functions, all 14 e.p. placements, Black to move computed
  directly) equals all four totals digit for digit and every one of the 16×2 White-to-move cases, and Tromp's 18
  published case values; its own Monte Carlo on 1,000,000 fresh uniform ranks gives 5.274840e45
  [5.266457e45, 5.283223e45] (exact value 0.48 SE away); 0 of 113,466 legal positions excluded; soundness argument
  checked, with the condition P made explicit (above).
- **What it changes**: **bound**: the best documented upper bound on legal positions falls from 8.7279e45 to
  5.2776e45 (Tromp's web page gives 7.729e45 but says it needs better documentation to be verifiable).
  **Estimate**: little (C17).

## C17. Exact exclusion barely helps the estimate; the sampler's speed does
- **Statement**: For an estimate from uniform draws of Tromp's space (relative variance 17.0 per draw; 1.02e8
  draws match Österlund's CI, 9.2e8 give a 3× narrower one), counting a sound rule exactly and sampling the
  smaller space changes the variance per raw draw by (1−f)·Var(w|S')/Var(w): 0.962 for bishop colours, 0.834 for
  check on the side not to move, 0.349 if every static rule could be counted. In CPU per CI width, with texel
  stage 1 at ~20.9 ms on the 8.26% of draws that survive the static rules (~1.7 ms per draw), the bishop-colour
  space saves 5% / 25% / 33% and an exact check-free space 18% / 51% / 65% for samplers costing 0.01 / 2.2 /
  6.3 ms per draw. Our Node unranker costs 2.2-6.3 ms per draw, more than stage 1, so a microsecond sampler
  would cut total CPU 2.2-4.6× and is worth more than any countable rule.
- **Epistemic label**: `ESTIMATED` (variance algebra `PROVEN`; inputs `COMPUTED` from the 1M sample; reduced
  spaces' multiplicities approximated by Tromp's; stage-1 time measured on 4,000 positions under load).
- **Evidence**: `experiments/013-illegality-causes/value_of_constraints.py` and `_output.txt`;
  `experiments/014-stage1-cost/`.
- **Verification status**: arithmetic **VERIFIED** by V-H (relative variance 17.047 per draw; 1.018e8 and 9.16e8 draws).
  The CPU model's inputs (stage-1 and unrank timings) were not re-measured.
- **What it changes**: answers task 2(c); redirects Level-2 effort from shrinking the space to a fast exact
  sampler plus stage-1 throughput (AGENTS.md opportunity 1, refined).

## C18. A native generator reproduces Tromp's ranking and our sound rules exactly, at ~107,000 draws/s/thread
- **Statement**: `cprgen` (experiments/016, one C++ file, fixed 192-bit integers) unranks Tromp's `cpr` space
  (N = 8726713169886222032347729969256422370854716254) exactly as `Ranking.hs` does and applies the sound cheap rules
  of experiments 002/013 exactly as the Node code does: (a) its unrank of Tromp's golden `sortedRnd{100,1k,10k,100k,1m}Ranks`
  equals his `…FENs` (1,111,100 lines, byte for byte after CR removal); (b) its unrank of 25,000 fresh ranks of our
  sampler equals the session-1 Node port's; (c) its 17-column feature table on Tromp's 1M sample equals session 3's
  `feat1m.tsv.gz` row for row (SHA-256 6b0d42cb…); its first-match survivors are the same 82,606 rows; (d) its
  multiplicities: m_full = num1 on all 1M draws, m_cpr ≠ m_full on exactly 16 (as V-H found). Speed: 9.3 µs per
  draw on one thread (8.6 µs sample+unrank, 0.65 µs rules), 583,000 draws/s on 12 threads; 250-700× the Node port.
  Sampler: xoshiro256** seeded by splitmix64, one jump (2^128 steps) per chunk, rejection sampling of 153-bit ranks.
- **Observation (CONJECTURED cause)**: the share of draws surviving all rules is 0.083313 (our 4M draws),
  0.083525 (V-H's independent 1M, session 3) and 0.0831706 (the 1e7 pilot), but 0.082606 in Tromp's 1M sample
  (≈ 2.7 SE low); all other rule shares agree. Chance, or a small non-uniformity of Haskell random-1.1, which drew
  Tromp's sample. It does not affect our estimates.
- **Epistemic label**: `COMPUTED`.
- **Evidence**: `experiments/016-native-generator/` (README, `verification/`).
- **Verification status**: **VERIFIED** by V-J (`experiments/007-spotchecks/J-session4/`): its own Python sampler
  reproduces `cprgen ranks` for 11 (seed, chunk) pairs (1,092,000 ranks, identical rejection counts; `jump()` = 2^128
  steps, PROVEN by matrix power); Tromp's own `cpr.exe unrank` on 2,212 sorted pilot ranks (107 with e.p.) equals
  cprgen byte for byte; 54,366 fresh positions: 0 differing rows in all 17 feature columns against `features.mjs`;
  m_cpr checked against an independent Node rank/unrank count on 14,366 positions.
- **What it changes**: the sampler is no longer a cost: generation is ~0.5% of the pipeline's CPU (C21).

## C19. Tromp's opposing-pawn lemma holds with true promotion counts (condition P): PROVEN
- **Statement**: Along any legal game, the number O of files holding an opposing pair (two pawns consecutive among
  the pawns of the file, black above white; Tromp's `mkOpps`) satisfies O ≥ 8 − c − q (c captures so far, q of them
  of pawns). Hence for every legal position and every game reaching it, with W, B its promotions: wp + W ≤ 8,
  bp + B ≤ 8; O ≥ minopp = (wp + W) + (bp + B) − 8 − c; maxuwp = q_b + c − W ≥ 0, maxubp ≥ 0. These are exactly the
  conditions under which `CountChess.hs` (e7882b7 tables) counts the position, and they only weaken when W, B are
  replaced by any valid lower bound. So every legal position is covered by Tromp's count and by its bishop-colour
  refinement: **#legal ≤ 8727878536878208144190883427864082859392620550 and #legal ≤
  5277601197936340248908216947114238374379880006** (C16).
- **Proof**: `experiments/019-condition-p/proof.md`. O starts at 8; only captures can lower it, by at most
  1 + [victim is a pawn] (removing a pawn changes one file's indicator; inserting a pawn never destroys a pair;
  pushes and promotions change nothing); bookkeeping q_w = 8 − wp − W; the guards follow from O ≤ min(wp, bp).
  Black to move is covered through the colour flip.
- **Epistemic label**: `PROVEN` (the "covers" reading of `CountChess.hs` rests on code reading plus V-I's exhaustive
  identity check that `count` = Σ_x m'(x)); counts `COMPUTED` (C6, C16).
- **Counterexample search**: lead: every ply of all 113,466 proof games (19.5M plies, 1.0M promotions): 0
  violations. V-I (own code): 100,000 capture/promotion-biased random games (seeds 1000000-1099999), 20,000
  e.p.-biased games testing every legal move (74.3M moves), all games to 5 plies (5.07M), depth-4 trees from 10
  e.p./promotion-rich positions (12.4M), Tromp's corpus (19.4M plies): 0 counterexamples; every allowed per-ply
  decrease (2 for pawn takes pawn and e.p., 1 for other pawn captures) is attained, so the case bounds are sharp.
- **Verification status**: **VERIFIED** by V-I (`experiments/007-spotchecks/I-session4/`): "PROVEN with minor
  corrections" (line citations; the side-to-move step; why castling-fixed rooks are original rooks; the army ranges
  add nothing beyond feasibility; the max(0,·) in minopp), all applied. V-I also machine-checked Lemma 1's case
  analysis over all pawn patterns of two files and verified that the e7882b7 e.p. tables are complete (and that
  `Ranking.hs`'s fail the same check 182 times, as C6 predicts).
  **Cross-model verified** (Session 5, Gemini, `experiments/021-c19-independent-review/`): **verdict SOUND**. Independent
  step-by-step audit of `proof.md`, `CountChess.hs` (e7882b7), `Chess/Position.hs`, and `count_bc.py`, plus fresh
  clean-room audit & adversarial counterexample search (`c19_adversarial_audit.py` → `c19_audit_output.txt`, seed
  `2026120501`): exhaustive 729 single-file pawn patterns (0 failures), exhaustive 6,561 joint EP-file patterns × 2
  parities (exact match to e7882b7 and `count_bc.py`), exhaustive 1,195,447 surviving army summaries (`max_total_pcs =
  28 <= 28`), and 10,600 fresh games across 4 adversarial policies (`1,258,721` plies, `2,724,354` all-legal-move
  checks, `19,168` promotions, `15,852` captured promoted pieces, `4,466` strict D1 EP positions incl. `2,061` BTM,
  `3,051` EP captures, `352,586` full coverage + `flip` checks): **0 violations, 0 counterexamples**. Minor editorial
  note (not a logical gap): lines 106 and 119 drop `max(0,·)` when writing `= minopp(...)`.
  **Session 6 note (what kind of check that was; `experiments/024-session6-review/README.md` §1(d))**: the session-5
  review checked the written proof **step by step and** searched for counterexamples. It was done by the session-5 lead
  (Gemini), not a subagent. Its step-by-step part follows proof.md in order (definition vs `mkOpps`, all 8 move cases
  of Lemma 1, Lemma 2, theorem, corollary, side-to-move flip, code bridge) in prose; the per-file facts (R), (I), the
  pair equivalence and the promotion cases are machine-checked over all 729 single-file patterns, the e.p. tables over
  6,561 joint patterns, the army bounds over 1,195,447 summaries; the search checks Lemma 1's per-ply bound on every
  legal move in its adversarial policy. Not covered by it beyond reading: the "covers" equivalence with
  `CountChess.hs` lines 59-87 (as proof.md itself states). The VERIFIED status rests on V-I (session 4).
- **What it changes**: **bound**: 5.2776e45 is now a proven upper bound (39.5% below Tromp's 8.7279e45, which is
  itself now proven rather than resting on his informal comments). Opportunity 3 (AGENTS.md) moves from
  "documented" to "proven".

## C20. No published exact count of reachable few-man positions; the 3-man case is small and new
- **Statement**: (a) Published few-man counts (Kryukov NULP = OEIS A318266, Syzygy statistics, Nalimov/Lomonosov
  index tables) count static legality only; none counts positions reachable under D1, for any k ≥ 3 men; the closest
  work, Lippold (1996/1997), omits castling and uses a model that adds capture positions. (b) Static 3-man positions
  without castling: 3,891,168 (KQK 144,508 + 223,944 per colour; KRK 175,168 + 223,944; KBK 193,284 + 223,944;
  KNK 205,496 + 223,944; KPK 163,328 + 168,024; owner to move + opponent to move); 1,552 of them have a pawn on its own
  second rank giving check; static positions with one castling right: 97 with the castling side to move + 114 with the
  other side to move, per colour. (c) D1(3) ≤ 3,888,594.
- **Epistemic label**: (a) literature (quoted from sources the research subagent opened; `notes/tablebase-counts.md`);
  (b) `COMPUTED` (`experiments/020-exact-count-design/static3.py`, agreeing with the subagent's unsaved enumeration and
  with Syzygy statistics un-reduced by Burnside's lemma); (c) `PROVEN` given the subagent's U ≥ 2,768 unreachable
  static positions (1,552 re-computed here; 1,196 corner-bishop checks, 12 corner-rook checks and 8 retro-stalemates
  are its hand/enumeration counts, not re-checked) and ≤ 194 reachable castling positions (the 114-per-colour cases
  with the castling side not to move are unreachable: that side's last move would have been made by a man that has
  never moved).
- **Verification status**: not independently verified in session 4 (the static count agrees across two independent
  enumerations, the subagent's and ours, and with Syzygy's published orbit counts). **Session 5 update**: static counts
  (`3,891,168` no-castling + `422` castling) and the `2,768` unreachable subset are now independently **VERIFIED** by
  V-K2 (`experiments/007-spotchecks/L-session5-exact3/`); the upper bound `D1(3) ≤ 3,888,594` is superseded by the exact
  count `D1(3) = 3,888,250` (C24, finding `344` additional unreachable 3-man positions).
- **What it changes**: Level 3: the smallest genuinely new exact count is D1(3) (design in experiments/020).

## C21. 10^7-draw pilot (Tromp's space, patched texel): interval [4.763805e44, 4.835884e44]
- **Statement**: Of 10^7 uniform draws (seed 20261204, fixed beforehand in `experiments/017-pilot-1e7/pilot.json`),
  831,706 survive the sound rules, texel stage 1 (C9/C10 fixes on) rejects 267,680 and leaves 564,026 candidates; of
  a Bernoulli(0.005) sample of 2,851 candidates, 2,827 are proved legal (proofs replayed in python-chess), 0 illegal,
  24 unresolved after stage 2 and six retry seeds. Estimate (m_cpr + B_omit): 4.784024e44 (unknowns illegal, SE
  1.0316e42) to 4.823586e44 (unknowns legal, SE 6.2749e41); 95% interval covering both **[4.763805e44, 4.835884e44]**
  (1.50% wide). Österlund's 4.823692e44 lies inside; the "unknowns legal" value is 0.002% from it. Relative variance
  per draw 16.92 (C17's model: 17.05).
- **Epistemic label**: counts and replays `COMPUTED`; estimates `ESTIMATED`. Texel's 267,680 stage-1 `illegal:`
  verdicts are trusted (C11/C12 bound the known caveats; both known bugs are switched off).
- **How unknowns enter**: bounded both ways, never dropped (each m = 1 unknown is worth (N/n)/π = 1.745e41 = 0.036%
  of L). 23 of the 24 end in "No possible last move, all moves rejected" relative to texel's chosen path (not a proof
  of illegality), 1 in "No solution exists". Texel's stage 2 cannot output `illegal`, so illegal candidates can only
  show up as unknowns unless proved illegal some other way.
- **Evidence**: `experiments/017-pilot-1e7/` (README, `results/`); raw data `D:\tools\runs\pilot1e7\`.
- **Verification status**: **VERIFIED** by V-J (`experiments/007-spotchecks/J-session4/`, Part C): every chunk
  consistent (rule counts, survivors, FENs); all 831,706 survivor ranks re-drawn by its own Python sampler; the
  2,851-row stage-2 selection recomputed from its definition; its own merge of stage-2 and retry verdicts (2,827 /
  0 / 24, no conflicts); its own replays (2,827/2,827); the estimate equal in every printed digit (exact
  fractions); texel stage 1 re-run on 2,000 random survivors identical token for token. V-J also reviewed the
  estimator (unbiased, PROVEN; variance formulas correct; simulated CI coverage 0.945-0.96; the unknowns interval
  a valid, conservative bound).
- **What it changes**: first end-to-end run of the Level-2 pipeline at scale. Sampling precision is as predicted
  (±0.26% at 10^7 draws); the honest interval is dominated by the unresolved stage-2 positions.

## C22. Projection for 9 × 10^8 draws: "3× narrower than Österlund" holds for sampling only
- **Statement**: From the pilot's measured numbers: 9 × 10^8 draws take ≈ 2.5-4 days for generation + stage 1
  (40 ms thread-time per survivor, 12 processes), ≈ 1 day for a 25,000-position stage 2, a few hours for retries.
  Sampling SE then ±0.027% (95%), 2.98× narrower than Österlund's ±0.080%. With the pilot's unresolved share (0.82% of
  the weight), the honest interval is ≈ 0.88% wide, 5.5× **wider** than Österlund's, whatever the number of draws.
  It becomes ~3× narrower only if nearly all stage-2 unknowns are resolved (≲ 0.03% left) and most of them are legal;
  if all were illegal, the stage-2 sampling term would limit the width to 0.23% (25,000 positions) or 0.13% (100,000).
- **Epistemic label**: `ESTIMATED` (cost and variance model; inputs `COMPUTED` in the pilot and a clean benchmark).
- **Evidence**: `experiments/017-pilot-1e7/projection.py`, `timing.json`, `projection_output.txt`.
- **Verification status**: V-J independently derived the same conclusion from the estimator's algebra in Part B
  (gap ≈ u·L independent of n; 3× needs u ≲ 5e-4); the projection's numbers themselves are not re-checked.
- **What it changes**: AGENTS.md opportunity 1 is refined again: after a fast sampler (C18), the lever is resolving
  texel's stage-2 unknowns (proofs of legality or illegality), not more draws. The big run is prepared
  (`experiments/018-big-run/RUN.md`) but its interval will only be useful once that is solved.
  **Session 5 update (C23)**: resolved — 23 of the 24 unknowns were an artifact of passing `TEXEL_PATCH_NFI=1` into
  Stage 2; unsetting it for Stage 2 solves all 23 automatically (and #13 is proven illegal), bringing the big run back
  to ~1.65–2.56× narrower than Österlund (2.55–2.75× at π = 0.001) once `pipeline.py` is updated.

## C23. All 24 pilot unknowns settled (23 legal, 1 proven illegal); Stage-2 NFI artifact solved
- **Statement**:
  1. **Root cause of 23/24 pilot unknowns**: All 23 positions ending in `"No possible last move, all moves rejected"` in
     experiment 017 are in check with **only capture reverse moves** (0 quiet reverse moves). Passing `TEXEL_PATCH_NFI=1`
     during Stage 1 + Stage 2 disabled `useNonForcedIrreversible` at `proofgamefilter.cpp:279`, causing `extKernel` and
     `path:` to consume all `caps = 32 − men` captures (`rem_caps = 0`), which made `computeProofGame` fail
     deterministically on every retry seed.
  2. **Settlement (23 LEGAL, 1 ILLEGAL, 0 UNKNOWN)**:
     - Running Stage 2 (`texelutil -j 1 proofgame -f -o`) from bare FENs with `TEXEL_PATCH_EP=1` and `TEXEL_PATCH_NFI`
       **unset** (default seed, 300 s cap) solves all **23/23** capture-only-last-move unknowns automatically (median
       11.7 s, max 228.2 s, 0 retries; all 23 proof games independently replayed in `python-chess 1.11.2`).
     - The remaining position **#13** (`4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -`, `m_cpr = m_full = 3`)
       is **PROVEN ILLEGAL** (`experiments/022-pilot-unknowns/pos13_illegality_proof.md`): `bh3` is trapped behind
       unmoved `Pg2` and `pg4` (`t_B < t_{g4}`), which combines with local opposing-file capture-budget accounting
       (`c_W = 3, c_B = 1`) to force the temporal cycle `t_{g4} < t_{h2} < t_{h3->h2} < t_B < t_{g4}` across all
       feasible pawn histories (`0/42` survive in `prove_pos13_exact.py`; `0/40,553` in V-K1's clean-room DFS).
  3. **Automatic method for the big run**: Keep `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1` in Stage 1 (preserving C9/C10
     soundness), run Stage 2 & retries from bare FENs with `TEXEL_PATCH_EP=1` and `TEXEL_PATCH_NFI` **unset**, treat any
     Stage-2 `illegal:` verdict as `unknown:` (never drop a candidate), and run a 1-ply `revmoves` predecessor fallback
     on Stage-2 `illegal:` / `"No possible last move"` traps (tested on C10 witness: solved in 0.57 s, 103 plies ending
     `exf7#`, replayed OK). No change to `D:\tools\src\texel-patched` is required. This cuts the Stage-2 unresolved rate
     **24×**, from `24 / 2,851 = 0.842%` to **`1 / 2,851 = 0.035%`** (consistent with Österlund's `17 / 100,000 = 0.017%`,
     exact Poisson `p = 0.38`).
  4. **Re-estimated 10^7 pilot & updated 9 × 10^8 projection**:
     - **Fully settled** (`2,850` legal, `1` proven illegal, `0` unknown; `m_cpr + B_omit`): **`L = 4.823004e44`**, SE
       `6.3016e41` (phase 1 `6.275e41`, phase 2 `5.803e40`), **95% CI `[4.810653e44, 4.835355e44]`** (`±0.256%`, full
       width `0.512%`, down from `1.50%`; `-0.0143%` / `-0.11 SE` from Österlund's `4.823692e44`). Automatic-only
       (`#13` left unknown): `[4.810653e44, 4.835884e44]` (`0.523%` wide).
     - **9 × 10^8 draws** with fixed Stage 2: at `π = 0.0005` (~25.4k stage-2 positions, ~4–5 days), under 0.017%–0.035%
       hard rate (`~4–9` hard positions): `1.65×–2.13×` narrower than Österlund even if left unknown, **`2.26×–2.56×`**
       narrower if those ~4–9 positions are settled. At `π = 0.001` (~50.8k positions, ~5–6 days): **`2.55×–2.75×`**
       narrower if settled (`1.72×–2.20×` if left unknown).
- **Epistemic label**: Position #13 illegality & 23 legal proof games `PROVEN`; counts, replays, A/B checks `COMPUTED`;
  pilot estimate and 9e8 projections `ESTIMATED`.
- **Evidence**: `experiments/022-pilot-unknowns/` (`README.md`, `pos13_illegality_proof.md`, `pass1_summary.txt`,
  `prove_pos13_exact_output.txt`, `pos13_and_witnesses_output.txt`, `reestimate_pilot_output.txt`).
- **Verification status**: **VERIFIED** by V-K1 (`experiments/007-spotchecks/K-session5-unknowns/REPORT.md`): **ALL 4
  ITEMS PASS CLEANLY**. Replayed 23/23 proof games independently (`python-chess 1.11.2`); verified NFI root cause via
  direct A/B `texelutil` runs on #1, #14, #24; audited `pos13_illegality_proof.md` line by line and built an independent
  clean-room chronological DFS + discrete `(g,h)` BFS (`7,831,887` nodes, `40,553` sequences, `0/40,553` feasible with
  `bh3`, 4/4 positive controls PASS); caught a gap in Subcase B4 (fixed via `S'' = {b,c,d,h}`) and a wording slip in
  Claim 4.1 (`t_{h3->h2}`), re-checked post-fix and confirmed airtight; recomputed the settled pilot estimate and all 9
  projection rows from `D:\tools\runs\pilot1e7\` with exact `Fraction` (**40/40 lines** match digit-for-digit after
  fixing hardcoded `2.97x` → `2.98x` and Poisson `p = 0.39` → `0.38`); confirmed `D:\tools\src\texel-patched` untouched
  since Session 2b and replayed the 103-ply C10 fallback game.
- **What it changes**: Removes the Stage-2 blocker for Level 2 (AGENTS.md opportunity 1); the big run (`experiments/018`)
  can now deliver a 2.3×–2.8× narrower CI than Österlund once `pipeline.py` is updated to unset `TEXEL_PATCH_NFI` for
  Stage 2.
- **Session 6 notes** (`experiments/024-session6-review/README.md` §1(a), 1(b)):
  - Item 3's rule "treat any Stage-2 `illegal:` as `unknown:`" was stated but **not implemented** in session 5: the
    committed code trusted stage-2 `illegal` verdicts (`estimate.py`, `s2_task`, phase 4). Applying item 3 as an
    environment change only would have counted C10-type false rejections as illegal (the C10 witness gets
    `illegal: No proof kernel forced: wxLB` from stage 2 without NFI). Implemented and tested in session 6: C25.
  - Item 3's fallback is implemented with session 6's own predecessor generator (`experiments/018-big-run/retro.py`);
    the C9 witness stays unresolved under the new method (stage 2 without and with NFI, and fallback with both of its
    predecessors); it is legal, so such positions only widen the interval.
  - #13's proof re-read line by line by the session-6 lead: no gap found (Case B subcases re-derived independently;
    presentation-only remarks recorded). Positive controls: the same position with the h3 bishop on e2, f1 or d1 is
    proved legal by texel (150/142/154 plies, replayed), each through exactly configuration (*); so the pawn analysis
    does not over-prune and the bishop is the obstruction the proof uses.

## C24. Exact count of D1-reachable 3-man chess positions: D1(3) = 3,888,250
- **Statement**: Under D1 (`DECISIONS.md`), the exact number of reachable chess positions with **exactly 3 men** is
  **`D1(3) = 3,888,250`** (`3,888,056` without castling rights + `194` with one castling right; `1,763,670` with the
  non-king piece's owner to move and `2,124,580` with the opponent to move). Together with `D1(2) = 7,224`, the exact
  count of reachable positions with **at most 3 men** is **`3,895,474`**.
  Complete partition of the `3,891,590` statically legal 3-man universe `S_3` (`3,891,168` no-castling + `422` castling;
  en passant is impossible with 3 men):
  - **Reachable (`3,888,250`)**:
    - No-castling (`3,888,056`): `KQK` 368,452/colour (`144,508 / 223,944`), `KRK` 399,106/colour (`175,168 / 223,938`),
      `KBK` 416,482/colour (`193,262 / 223,220`), `KNK` 429,424/colour (`205,480 / 223,944`), `KPK` 330,564/colour
      (`163,320 / 167,244`).
    - Castling-right (`194`): `97/colour` (`49` kingside + `48` queenside, rook-owner to move).
  - **Unreachable (`3,340`)**:
    - `228` castling-right with opponent to move (`114/colour`, 1-ply unreachable),
    - `3,100` no-castling 1-ply retro-unreachable: `1,552` home-rank pawn checks, `1,196` corner bishop checks, **`252`
      edge-blocked bishop checks** (new vs C20), `12` corner rook checks, `8` owner-king retro-stalemates, **`80`
      opponent-king corner retro-stalemates** (`32 KBK + 32 KNK + 16 KPK`, new vs C20),
    - **`12` no-castling 2-ply retro-unreachable KBK positions** (`6/colour`, owner to move, bare opponent king in corner
      with 5 statically legal 1-ply predecessors all having blocked adjacent non-promotion bishop checks; new vs C20).
- **Epistemic label**: `PROVEN` + `COMPUTED` (every single one of the `3,891,590` positions in `S_3` has either a
  constructive reachability chain from a replayed proof game or an exhaustive 1-ply/2-ply unreachability proof; zero
  unsettled positions).
- **Evidence**: `experiments/023-exact-3man-count/` (`solve3.cpp`, `solve3_output.txt`, `build_proofs.py`,
  `build_proofs_output.txt`, `proof_games_3man.jsonl` [274 replayed proof games: 4 castling 4-man seeds + 26 no-castling
  BFS seeds + 244 GAP positions], `retro1_taxonomy.txt`, `README.md`).
- **Verification status**: **VERIFIED** by V-K2 (`experiments/007-spotchecks/L-session5-exact3/REPORT.md`): **PASS WITH
  ZERO DISCREPANCIES** (clean-room independent code; did not copy `solve3.cpp` or `build_proofs.py`): replayed `274/274`
  proof games (`22,014` plies, 0 errors); clean-room C++ static enumeration + BFS reproduces `3,891,590`, `3,888,056`,
  `194`, `3,888,250` exactly; direct `python-chess` castling audit constructs and replays all `194/194` full castling
  proof games and verifies `0` 1-ply predecessors for all `228` opp-to-move castling positions; zero-filter brute-force
  `python-chess` retro check on all `3,112` unreached no-castling positions confirms `3,100` have `0` 1-ply predecessors
  and `12` have `5` each (`60` boards `Y`) whose `60/60` all have `0` 2nd-ply predecessors across all 3-, 4-, and 5-man
  boards; adversarial move-gen audit (`20,000` random states / `195,416` transitions, `0` mismatches), `50,000` static
  checks (`0` mismatches), `54,224` 3-man EP checks (`0` legal EP), and `100/100` table cells verified.
- **What it changes**: First genuinely new exact D1 count for `k ≥ 3` men (Level 3 milestone); tightens C20's bound
  `3,888,594` by `344` newly identified unreachable positions and establishes the exact certificate methodology for
  `D1(4)`.
- **Session 6 spot check** (`experiments/024-session6-review/`, §1(c); COMPUTED corroboration, not a full re-verification):
  own code (python-chess moves, own predecessor generator `retro.py`, whose completeness was tested on 62,542 random-game
  transitions incl. e.p., castling, promotions: 0 misses) recomputed 4 of the 10 no-castling cells, KB(W), KN(B),
  KP(W), KR(W) (1,577,132 positions, 41% of the no-castling universe): every table entry matches (static, 1-ply and 2-ply
  unreachable, reachable, both sides to move), 0 unsettled; 134 of session 5's proof games used as certificates were
  replayed. Three of the 344 new unreachables hand-checked (edge-blocked bishop check `8/8/8/8/8/1k6/B7/1K6 b`, KNK
  retro-stalemate `8/8/8/8/8/8/N7/k1K5 w`, two-ply KBK `8/8/8/8/8/8/2K5/kB6 w`): all correct. Not recomputed: KQ cells,
  KN(W), KB(B), KR(B), KP(B), the castling part.

## C25. Session-6 stage-2 rule: stage 2 can prove a candidate legal, never make it count as illegal
- **Statement**: (a) In texel b1883f8 (+ session-2b patch), `proofgame -f -o` sets `illegal:` only in
  `computeExtProofKernel` (`proofgamefilter.cpp:262-332`), which runs on a bare FEN or under `-retry`; with
  `TEXEL_PATCH_NFI` unset it uses `useNonForcedIrreversible = true` (the C10 bug) and does reject the legal C10 witness.
  (b) The pipeline as committed after session 5 trusted stage-2 `illegal:` verdicts. (c) The session-6 pipeline
  (`experiments/018-big-run/`: `pipeline.py`, `estimate.py`, `retro.py`) runs stage 1 unchanged (EP=1, NFI=1), runs
  stage 2, retries and a new one-ply predecessor fallback from bare FENs with EP=1 and NFI unset, rewrites every stage-2
  `illegal:` to `unknown:` (asserted twice in the runner, and refused again in the estimator), and counts a candidate as
  legal only through a proof game replayed in python-chess to its exact 4-field FEN. Hence nothing in stage 2 can make
  a candidate count as illegal; a wrong texel verdict there can only leave it unknown, which widens the interval
  (bounded both ways) and cannot bias it.
- **Epistemic label**: (a) code reading + `COMPUTED` (texel run on the C10 witness); (b) code reading; (c) code reading +
  `COMPUTED` tests.
- **Evidence**: `experiments/024-session6-review/README.md` §1(a); `experiments/025-stage2-fix/` (targeted path test,
  fallback resume test, smoke test, crash test killed twice in phases 1 and 3 with byte-identical outputs, 10^6-draw
  dry run of the big-run settings).
- **Counterexample search**: targeted positions (C10 witness: stage-2 `illegal` rewritten, then proved by the fallback;
  #13 and C9 witness: unknown, never illegal); the estimator fed a texel `illegal` line counts it unknown.
- **Verification status**: **VERIFIED** by V-M (`experiments/007-spotchecks/M-session6-stage2-fix/REPORT.md`): PASS WITH
  NOTES, no blocker; then, after the lead's changes for its notes (runner lock, null-move rejection, fallback error
  guard, logging), follow-up PASS. V-M's own checks: environments seen by real child processes (stage 1 EP+NFI; stage 2,
  retries, fallback EP only, whatever the parent environment sets); own replay of every proof in the dry run, smoke,
  crash and path-test runs (no illegal status anywhere); dry-run and pilot estimates recomputed with exact fractions
  (≤ 1.7e-16, ≤ 3.3e-16); the new estimator on pilot data with unknowns rewritten as texel `illegal:` gives identical
  numbers; crash A vs B all 231 files; fault injection into the fallback (wrong predecessor / last move / proof): 0
  accepted; texel's stage-2 first step with NFI unset said `illegal:` on 0 of 2,850 known-legal pilot positions and 0
  of the dry run's 56,678 candidates. V-M found the null-move hole (python-chess parses `--`, `Z0`, `0000`, `@@@@` as
  null moves; a mocked texel proof `-- e5` replayed OK; none of 3,213 real proofs contains one; fixed) and the
  two-runner crash (fixed by a lock).
- **What it changes**: makes the big run's interval valid with the session-5 stage-2 method; the big run can start.

## C26. Projection for the session-6 big run (9 × 10^8 draws, π = 0.001)
- **Statement**: With the session-6 pipeline on this PC (12 single-thread texel processes): stage 1 ≈ 2.3-2.9 days
  (32 ms per survivor measured on an idle PC in the 10^6-draw dry run, 40 ms in the pilot), stage 2 ≈ 0.9-1.6 days
  (18.4 s per position in the dry run, 33.3 s in the pilot's batches without unresolved positions; 2.0 days at the
  pilot's overall 40.1 s), retries and fallback usually hours (worst case ~20 h for 18 unresolved positions): total
  ≈ 3.5-5 days. Precision: sampling ±0.0269% (2.98× narrower than Österlund's ±0.0802%); with an unresolved rate of
  0.017%-0.035% (Österlund; our pilot; pooled pilot + dry run 1/3,127), the automatic interval (unresolved bounded
  both ways) is 0.073%-0.093% wide, 1.7-2.2× narrower than Österlund's; once those ~9-18 positions are proved illegal
  by hand, ±0.029%-0.032%, 2.55-2.75× narrower. At the pooled 95% upper rate (0.15%) the automatic interval would be
  0.22% wide (1.4× wider than Österlund's), 1.85× narrower once settled.
- **Epistemic label**: `ESTIMATED` (model of C22/C23; inputs `COMPUTED`).
- **Evidence**: `experiments/025-stage2-fix/projection_s6.py` → `projection_s6_output.txt` (dry run
  `D:\tools\runs\s6_dryrun`: 276/276 stage-2 positions proved and replayed, 0 unresolved; pilot
  `D:\tools\runs\pilot1e7`); the same model with session 5's inputs reproduces session 5's numbers.
- **Verification status**: arithmetic reproduced exactly by V-M (`vm_projection_check_output.txt`), which also
  supplied the 33.3 s figure and the worst-case tail; the model itself is session 4's (C22), checked by V-J in Part B.
- **What it changes**: the choice π = 0.001 (owner's default; the tests gave no reason against it: stage 2 is cheaper
  than session 5 projected). Recorded in `experiments/018-big-run/big_run.json` v2 before the start.

---

## C27. Four new provably sound pre-Stage-1 filters (`N1–N4`) reject 93% of Texel Stage-1 illegals and save ~23.8% net Stage-1 CPU time
- **Statement**: Four modular rules absent from `cprgen.cpp` — `N1_SEALED_CAP` (`1.2 µs/pos`: all 12 non-home sealed
  back-rank bishops, enemy-sealed promotion-rank bishop requirements, dead trapped original bishops as forced
  `Piece x Piece` captures reducing pawn-capture budgets, and capped opposing-file event bound), `N2_PAWN_PROM`
  (`32.8 µs/pos`: per-colour static-obstacle minimum-capture matching of all surviving pawns plus required promotions
  against `maxB`/`maxW`), `N3_CHAIN_DP` (`22.0 µs` K1 / `268.3 µs` K2: 8-file connected-component pawn-capture Chain DP
  with exact abstract column transitions for `len=1 (k=0,1,2)`, `len=2 (k=1,2)`, `len=3 (k=2)` and sound relaxation for
  larger components), and `N4_RETRO_ENH` (`20.5 µs` standalone; full short-circuited pipeline `251.7–267.1 µs/pos`:
  typed un-captures, strict D1 EP-absence double-push rejection, EP-capture rank-7/2 origin-empty + 2-ply check,
  monotone `P'.castle := P.castle` static pruning, and C9-safe `epUnknown=true` 2-ply retro) — are formally sound under
  D1.
  1. **Zero false rejections**: `0 / 116,173` across all D1 proof-game corpora (`56,011` `Texel.out.94903` + `56,743`
     `Texel.out.95544` + `2,827` `pilot1e7` Stage-2 + `23` `022` resolved + `569` `009` 10k pilot), `0 / 100,000` on
     `sortedRnd100kLegalFENs` (`RandomFENs.hs` legal play), `0 / 2,020` on V-N's adversarial replayed legal proof-game
     battery, and `0 / 112,362` Stage-1 `unknown:` hits across `pilot1e7` chunks `0..19`.
  2. **Rejection share on `cprgen` survivors**: `24,916 / 26,732 = 93.21%` of all Texel Stage-1 illegals (`30.00%` of
     `83,053` survivors, chunks `0..9`; independently replicated out-of-sample on unseen chunks `10..19`:
     `24,852 / 26,730 = 92.97%` of Stage-1 illegals, `30.03%` of `82,771` survivors).
  3. **Directly measured Texel Stage-1 CPU time savings** (`texelutil -j 1 proofgame -f`, `TEXEL_PATCH_EP=1`,
     `TEXEL_PATCH_NFI=1`, `BelowNormal`, `n = 1,500`, `seed = 20261206`, `1,500/1,500` verdict match): `29.47%` count
     rejected saves **`24.85%`** raw Stage-1 CPU time (delta SE `2.33%`, 10k bootstrap 95% CI `[20.61%, 29.77%]`) and
     **`23.79%` NET** after subtracting `267.1 µs/pos` (`1.06%`) filter runtime (`[19.63%, 28.65%]`, **`1.312×` Stage-1
     speedup**). Independently corroborated OOS by V-N (`n = 500`, chunks `10..19`, `seed = 314159`, `500/500` match):
     `22.53%` raw / `21.80%` net (`[10.41%, 37.59%]`, `1.279×`).
  4. **Stage-1 complexity ladder**: `N3b-beyond-N3a` (`42.3 ms` mean, `1.67×` time/count) and `N4-only` (`37.4 ms`,
     `1.48×`) reject slower-than-average illegals, whereas the remaining `1.40%` (`21/1,500`) missed `No proof kernel`
     positions consume `23.39%` of total Stage-1 time (`421.6 ms` mean vs `18.6 ms` for `unknown`s; V-N OOS `8/500 =
     1.60%` taking `16.55%`, mean `330.3 ms`).
- **Epistemic label**: soundness of `N1–N4` `PROVEN`; corpus audits, OOS counts, and per-position timings `COMPUTED`;
  population Stage-1 time-share savings `ESTIMATED`.
- **Evidence**: `experiments/029-sound-prefilters/` (`proofs.md`, `prefilters.cpp` SHA-256 `8218d53d...`,
  `eval_pilot_10chunks.txt`, `verify_legal_output.txt`, `verify_100k_games.txt`, `bench_stage1_1500.tsv`,
  `bench_stage1_summary_1500.txt`, `analyze_bench_output.txt`, `README.md`; compiled binary moved to
  `D:\tools\builds\prefilters\prefilters.exe`).
- **Verification status**: **VERIFIED** by **V-N** (`experiments/007-spotchecks/N-side-session-exp/REPORT.md`, Item 2,
  `verify_prefilters.py` → `verify_prefilters_output.txt`): line-by-line audit of `proofs.md` and `prefilters.cpp` (0
  soundness flaws; genuinely new vs `cprgen.cpp`; fresh compile to `D:\tools\tmp\vn\prefilters_fresh.exe`), `0/2,020`
  false rejections on adversarial replayed legal games (incl. `C9`/`C10`/`265c55f`/sealed/EP/`O-O-O`), clean-room
  Python `N1`/`N2` (`1,500/1,500` exact match), `0/216,173` legal corpora, pure OOS chunks `10..19` (`92.97%` /
  `30.03%`), exact `bench_stage1_1500.tsv` recomputation, and independent OOS `n = 500` Texel timing (`21.80%` net).
- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C27):
  **CONFIRMED**. Proofs of N1-N4 read in full; the code paths the proofs rely on (`hasAnySimpleLastMove`,
  `ruleN4_EnhancedRetro`, N3 option builders and both DFS solvers) read; no unsound step found. Own adversarial search
  (own generator, 6,000 biased legal games, seeds 20261207-20261210): **0 rejections on 791,413 distinct legal
  positions** (57% with ≤ 4 captures). Not re-measured: rejection shares and CPU savings.
- **What it changes**: Next-run Stage-1 classification speed (`1.31×` in 2-phase, and strongly amplified inside 3-phase
  C28 by raising Stage-1 survival rate $\theta$ from `67.8%` to `96.9%`).

## C28. Next-run sampling design: `big_run` π = 0.001 is near minimax-optimal; 3-phase + stratification achieves 2.41–2.45× total CPU speedup
- **Statement**: Worked out mathematically from saved `pilot1e7`, `s6_dryrun`, Tromp 1M/2M, and Österlund datasets:
  1. **Optimal 2-phase $\pi^*$**: Exact post-settlement optimum $\pi^*_{\text{settled}} = \sqrt{V_b c_1 / (V_a c_2)}$
     has closed-form minimax $\pi_{\text{mm}} = 0.001016$ (Central: 40 ms S1, 33.31 s clean S2; worst penalty `+6.48%`)
     and `0.001238` (Dry-run idle: 32.0 ms S1, 18.37 s S2; `+6.09%`) over $q \in [0.00017, 0.0015]$, validating
     `big_run.json`'s $\pi = 0.001$ (`+0.01%–+0.93%` penalty at $q = 1/2851$, vs `+41.5%–+56.6%` for $\pi=0.0005$ at
     $q=0.0015$). For the automatic-only interval, unique $\pi^*_{\text{auto}} < \pi^*_{\text{settled}}/\sqrt{2}$
     (`0.61–0.68×`) hits an irreducible width floor $q/(1-q)$ (at $q=1/2851$, `3×` vs Österlund needs `42.7 d`
     automatic vs `6.2 d` settled; infeasible at $q=0.0015$).
  2. **Three-phase sampling (`cprgen` P0 → `texel` S1 P1 → `texel` S2 P2)**: `65.1%` of Phase-1 variance
     ($v_0 = 11.0235$ of $16.9234$) comes from cheap `9.5 µs` `cprgen` filtering. Decoupling Phase 0 from Phase 1 at
     $\pi_1^* \approx 3.9\text{–}4.4\%$ gives an exact finite-sample unbiased estimator $\hat{L}_{\text{3p}} =
     N\hat{p}_s\hat{\tilde{\theta}}$ cutting Phase-0+1 CPU **`2.46–2.50×`** (`2.52–2.56×` with $1/m$-weighted Phase-0
     ratio, exact delta-method $v_{\text{ratio},1} = 5.7446$) and **total CPU `1.79–1.84×`** at $q = 1/2851$
     (`1.92–1.97×` at $q = 0.00017$). Inside 3-phase, fast pre-filters removing `30%/50%/75%` of S1-illegals give
     `2.15–2.22×` / `2.50–2.61×` / `3.22×` total speedup (zero extra gen-cost baseline; vs `1.08×/1.13×/1.20×` in
     2-phase).
  3. **Stratification (Phase 1 & Phase 2)**: Exact `cpr` stratum sizes match $N$ and all 18 WTM cases digit-for-digit.
     In 2-phase Phase 1, cost–variance cancellation ($c_{1,h} \approx p_{s,h} c_{s1}$) caps gains at `2.8–5.5%`
     (`caps_pawns` OOS `1M->10M = 0.9493`; cost-blind Neyman is worse than SRS on `bishops`/`queens`). Inside
     **3-phase**, conditioning on survivors breaks cancellation: `caps_pawns` / `tot_proms_pawns` (OOS `5M->5M` VR
     `0.725` / `0.709` with exact $v_{0,\text{strat}}$) push speedup to **`2.12–2.19×` total**. In **Stage 2**, across
     all 41 real S1-surviving illegals (23 Tromp + #13 + 17 Österlund), total pawn count is strongly enriched ($5.59$
     vs $3.59$, $z = +7.34$; Stage-2 batch runtime is flat, $|r| \le 0.05$); OOS cross-validation (`ost17<->cpr24` with
     exact $\mu_{2,h}$ via $\pi_h \propto \sqrt{\hat{q}_h \mu_{2,h}}$) gives Stage-2 CPU ratio `0.676–0.772` (`EB-all41
     = 0.701`, trading `1.07–1.25×` higher $\mathbb{E}[\text{hard}]$). Combining **3-Phase + P1 Survivor Strat + S2
     Pawns** achieves **`2.41–2.45×` total CPU speedup** ($\pm 0.0216\%$ [`3.71×`] Central / $\pm 0.0180\%$ [`4.45×`]
     Dry-run in 4 wall-days).
  4. **Bishop-colour unranker, multiplicity thinning & pooling**: Direct bishop-colour sampling (with exact
     survivor-weighted $\mathbb{E}[m_{\text{BC,cpr}}/m \mid \mathcal{S}] = 0.99517$) saves only `2.96–3.15%` total
     2-phase CPU at `9.5 µs` (skip; naive un-reweighted rejection has `-0.324%` bias; `h_BC = m_BC,cpr/m` CV gets
     `3.84%` P1 saving free). Pre-S1 multiplicity thinning ($\alpha = 1/m$) adds `+1.00%` raw-draw RB variance yet cuts
     total 2-phase CPU by **`+1.16%`** (`+1.20%` P1, `+1.08%` S2). Inverse-variance pooling with Österlund adds
     `+6.76%` [`+4.81%`] eq. CPU on top of 4-day `3P+P1+S2` (`3.85×`/`4.56×`), subject to C11/C12 shared Stage-1 bias.
- **Epistemic label**: theorems/allocations/unbiasedness `PROVEN`; exact `cpr` strata, 1M/10M moments, OOS cross-val
  `COMPUTED`; speedups and 4-day projections `ESTIMATED`.
- **Evidence**: `experiments/030-sampling-design/` (`math.md`, `README.md`, 6 scripts + outputs + JSONs).
- **Verification status**: **VERIFIED** by **V-N** (`experiments/007-spotchecks/N-side-session-exp/REPORT.md`, Item 3,
  `verify_sampling.py` → `verify_sampling_output.txt`): independent derivations & raw-file recomputations; caught and
  re-verified 4 fixes (naive BC bias sign `-0.324%`, Stage-2 `mu2_h` consistency in `part5`, pooling table arithmetic,
  and exact delta-method `1/m`-weighted Phase-0 `v_ratio,1 = 5.7446`) plus 3 polishes.
- **What it changes**: Level-2 next-run design (`2.41–2.45×` total CPU speedup from pure sampling, stacking
  multiplicatively with C27 pre-filters).

## C29. Exact 5-zone local-check + Bonferroni-2 distant-ray upper-bound method (`~1.25e45` projected) and zero-ranker 3-feature control variate (`1.55×`)
- **Statement**:
  1. **5-zone local-check exact bound**: Conditioning on the single square $s_k$ of the king not to move makes all
     local non-blocking attacks (`adjK`, pawn, knight, adjacent slider checks) **100% exactly countable** on top of
     C16+C19 via a 5-zone placement factorization (`PROVEN`, brute-force verified 8/8 by author + 12/12 by V-O),
     projecting **`≈ 2.029 × 10^{45}`** (`ESTIMATED` from 1M share, −61.5% below C16+C19).
  2. **Bonferroni-2 distant-ray bound**: Applying order-2 Bonferroni inclusion–exclusion (`|U| - S_1 + S_2`, multiset
     identity $\frac{(k-1)(k-2)}{2} \ge \mathbf{1}_{k=0}$) over the 8 rays out of $s_k$ — where every 1-ray and 2-ray
     distant check simply forbids $d_i$ squares and fixes 1 or 2 sliders in the exact same 5-zone DP — yields a valid
     proven upper-bound method projecting **`≈ 1.245 × 10^{45}`** (`ESTIMATED` from strided 200k factor `0.61326`, V-O
     disjoint 200k `0.61126 → ~1.2405e45`; `~4.2×` below C16+C19, `~7.0×` below Tromp, `~2.6×` above true $L$).
  3. **Zero-ranker 3-feature control variate**: The exact `cpr`-table integers `(|U|, S_1, S_2)` yield exact means for
     `(Z_loc, Z_loc·K_far, Z_loc·C(K_far, 2))` on plain `cpr` draws (multiplicity-exact since $m_{\text{BC,cpr}} > 0
     \Rightarrow m_{\text{cpr}} \ge 1$), giving an unbiased CV estimator (`PROVEN`) with indicator `R^2 = 35.57%`
     (`VR = 0.6443`, **`1.552×`** equivalent Stage-1 speedup, `99.05%` of check-free oracle; V-O disjoint 200k:
     `35.50%`, `1.550×`) and zero ranker rewrite.
  4. **Exact 32-man pawns-at-home parity cap**: With all 16 pawns on ranks 2/7 and 32 men present, 8 pieces are frozen
     and every legal move flips the moving side's square-colour sum mod 2 (`PROVEN`), cutting statically valid
     placements by 50% to exact pre-check cap **`28,627,830`** (`14,315,382 WTM + 14,312,448 BTM`, `COMPUTED`).
  5. **2025–2026 literature & upstream status (`COMPUTED` from primary APIs/texts)**: Neither Österlund (`4.823692e44`),
     nor C16+C19 (`5.2776e45`), nor C24 (`D1(3) = 3,888,250`) has been superseded as of Dec 2026 (ICGA Journal
     2025–2026 Crossref `0/26` chess-counting; OEIS `A083276` still `a(11)`; `A318266` static-only; Gourion v2 Jan 2025
     has 0 follow-ups). Updates Ishii & Tanaka Shogi `arXiv:2604.06189v2` (Oct 2026) to `(6.5500 ± 0.0031)e68`;
     incorporates Pavlov (`2604.07907v1`), Pricope (`2610.39341v1`), Yim (`2608.14762v1`), and `doc/17_illegal.txt`
     structure (`14/17` kernel+routing + `3/17` local promotion+routing).
- **Epistemic label**: 5-zone/Bonferroni-2/CV/32-man-parity theorems `PROVEN`; brute-force checks, sample `R^2`,
  `28,627,830` cap, and 2025–2026 primary-source audits `COMPUTED`; projected full-space bounds `~2.03e45`/`~1.25e45`
  `ESTIMATED` (implementation runtime `CONJECTURED`).
- **Evidence**: `notes/overlooked-ideas.md`, `experiments/028-side-research/` (`README.md`, `upstream_github_20261206.txt`,
  `upstream_tromp_ep_20261206.txt`, `literature_2025_2026.txt`, `analyze_overlooked_bounds.py`, `_output.txt`).
- **Verification status**: **VERIFIED** by **V-O** (`experiments/007-spotchecks/O-side-session-docs/REPORT.md`, Item 1,
  `verify_research.py` → `verify_research_output.txt`): live primary API/HTML spot-checks, 12/12 5-zone + 2-ray
  brute-force checks, `e4` 8-file DP state count (`285` triples, max `1,990 <= 3,800`), disjoint 200k MC check, 32-man
  parity cap; 4 initial notes fixed & re-verified PASS. GitHub `#10` log separately verified **PASS** by **V-N**.
- **What it changes**: Opportunity 3 (roadmap to cut proven bound `4.2×` to `~1.25e45`), Level 2 (`1.55×` zero-ranker
  CV), and Level 3 (2-second exact 32-man subset).

## C30. Exact 4-man D1 static universe `S_4 = 1,035,488,528` and verified `D1(4)` design (not yet run)
- **Statement**: Under D1 (`DECISIONS.md`), the 4-man static universe spans `30` undirected (`15` `K+2vK` + `15`
  `K+1vK+1`) / `55` directed / `110` directed-stm material slices totaling exactly **`S_4 = 1,035,488,528`** positions:
  - No-castling, no-EP (`55` directed): **`1,035,174,640`** (`713,028,288` pawnless + `322,146,352` pawn).
  - Castling-right (all 15 non-empty masks, 10 undirected families): **`226,316`** (`168,176` STM-allowed + **`58,140`**
    immediately proven 1-ply unreachable by the General Castling STM Theorem, incl. `8/8` `KRvKR` 2-bit masks and
    `112` `KRRvK` 2-bit opponent-to-move).
  - Strictly legal D1 en passant (`KPvKP` only): **`87,572`** (`100%` strictly legal `PROVEN`; **`2,840`** proven 1-ply
    unreachable pre-push + `84,732` pre-push legal). Both E&C: **`0`** (`PROVEN`).
  - **Oracle reconciliations (`COMPUTED`, 0 residual)**: Exact match to Kryukov NULP / OEIS `A318266(4) = 125,246,598`
    (`125,110,423` none + `113,158` C [10/10 families exact] + `23,017` raw EP [quantifying `+1,124` classes / `+4,496`
    full from NULP omitting `ep_sq`/`orig_sq` emptiness checks]), Syzygy (`KPvKP 3,718,044`, `KRvKR 1,347,906`, ordered
    `KPPvK 7,438,086`), and all `28/28` Lippold (1996) Tables 1–2 `comW`/`comB` cells.
  - **Reachability symmetry & edge cases (`PROVEN` + `COMPUTED`)**: Full $D_4$ (`8×`) is **invalid** for D1
    reachability (promotion ranks break it); exact reachability symmetry is $\Psi \times \Phi$ (`4×`, zero fixed
    points, `1,806` canonical king pairs; `2×` $\Phi$ for castling), yielding `Arch A-LR` = `333,257,568` flat slots
    (`83.31 MB` @ 2b / `333.26 MB` @ 1B for all 30 families simultaneously; largest family `KBNvK` `3.70/14.79 MB`
    inside 18 MB L3). `KBBvK` has `0` reachable double checks; `KBPvK` has `26,612` C1 positions plus C1-descendant
    unreachables (`W1a–W1c`). All 7 edge-case witnesses (`W1a–W1c`, 2-ply `KPvKB` `W2`, castling checks `W3/W4`,
    `KRRvK` prom double check `W5`, `KRvKR` capture-promotion `W6`, `KRPvK` 5-man capture-discovery `W7`) verified in
    `python-chess`. Calibrated certified `D1(4)` cost (design only, not run): **`~1.5–4.5 min`** on 10–12 threads
    (`~5–15 min` 1T, `< 1 GB` peak RAM, `< 100 MB` disk).
- **Epistemic label**: `S_4` partition, NULP/Syzygy/Lippold reconciliations, `C1` count, `Arch A-LR` sizing, and
  `W1–W7` `COMPUTED`; symmetry, Castling STM, strict `KPvKP` EP, `KBBvK` 0-double-check, and C1-descendant lemmas
  `PROVEN`; runtime & GAP estimates `ESTIMATED`.
- **Evidence**: `experiments/031-exact-4man-design/` (`README.md`, `size_estimate4.py`, `size_estimate4_output.txt`).
- **Verification status**: **VERIFIED** by **V-O** (`experiments/007-spotchecks/O-side-session-docs/REPORT.md`, Item 2,
  `verify_design4.py` → `verify_design4_output.txt`, `1.494 s`): clean-room recomputation matched all totals, NULP,
  Syzygy, `28/28` Lippold cells, C1 `26,612`, and `Arch A-LR` to the last digit; adversarial audit caught & verified
  `W6` (`KR+Q vs KP` capture-promotions), `W7` (`K+R+X vs K` 5-man capture-discovery castling GAP), and `KBBvK` collinear
  opposite-ray proof closure.
- **Side session 2 correction (2026-12-07 — `PROVEN` + `COMPUTED`, discovered & verified by V-Q, `C34`)**: The claim
  above that left-right reflection $\Psi$ (`f -> 7-f`) preserves no-castling `D1(4)` reachability (`Arch A-LR`, `4×`)
  is **REFUTED**. Stage-1 castling check landings (`O-O+` → `Kg1, Rf1`; `O-O-O+` → `Kc1, Rd1`) break left-right
  symmetry on **exactly 40 positions** across 4 families (`KRPvK, KRRvK, KQRvK, KRvKN`, 10 full each; e.g.
  `8/8/8/8/8/8/2P5/1KR2k2 b - -` has `0` legal 1-ply predecessors while its $\Psi$-mirror is reachable solely via
  `O-O+`). The true exact reachability symmetry group of no-castling `D1(4)` is order-`2×` $\langle \Phi \rangle$ alone
  (**Arch A**, `3,612` kk). All static counts, oracle reconciliations, and non-$\Psi$ parts of C30 remain intact;
  superseded for `D1(4)` execution by **C34**.
- **What it changes**: Level 3: complete verified blueprint ready to compute exact `D1(4)` in minutes after the big run (executed in **C34** under corrected Arch A).

---

## C31. Exact 5-Zone Local-Check Proven Upper Bound: 2.030499e45 (−61.53% vs C16+C19)
- **Statement**: Adding exact non-adjacent kings (`adjK`) and all blocker-independent local checks on the king not to
  move $s_k$ (White pawns, knights, and adjacent orthogonal/diagonal sliders, including fixed castling rooks and fixed
  White EP pawns) across all 32 `(wc, bc, ep)` WTM subcases (18 aggregated Tromp cases, doubled by `flip`) on top of
  C16+C19 yields the exact proven upper bounds on $|L|$ (`head` `e7882b7` tables):
  - **Baseline toggle check (`--mode bc`, exclusions OFF)**: reproduces C16+C19 digit-for-digit across all 32 subcases:
    `5277601197936340248908216947114238374379880006` (`head`) and `5276902434815015936517158933313844442639267630` (`cpr`).
  - **Adjacent-kings milestone (`BC + adjK`)**: **`4735430525600860361070962444772954321814133520`** (`4.735431e45`,
    `-10.27%` vs C16+C19; `cpr`: `4734803279496699838487390515357006068209063700`).
  - **Local 5-zone bound (`BC + adjK + local`)**: **`2030499442804832780088023891810912606375283274`** (`2.030499e45`,
    **`-61.53%` / `2.5992×` below C16+C19**, **`4.2984×` below Tromp `head`**, `4.209×` Österlund; `cpr`:
    `2030206093365164933341088805820901679608775234`; `case 000` WTM = `1003792959117499497433743979742317072459418008`).
- **Epistemic label**: soundness & upper-bound property **`PROVEN`** (`experiments/033-local-bonf2-bound/soundness_proof.md`
  Theorem 3.1 + C19); exact integers & audits **`COMPUTED`**.
- **Evidence**: `experiments/033-local-bonf2-bound/` (`bounds_counter.cpp`, `soundness_proof.md`, `verify_unit.py` →
  `verify_unit_output.txt` [16/16 brute-force + 36/36 Python `TableV5` exact matches], `out_{bc,adjk,local}_{head,cpr}.txt`,
  `mc_and_legal_audit_output.txt`, `README.md`; binaries in `D:\tools\builds\bounds033\`).
- **Counterexample / empirical audit**: `0 / 216,173` false exclusions (`0 / 116,173` D1 proven-legal corpora + `0 / 100,000`
  `sortedRnd100kLegalFENs`); 1M `sortedRnd1mFENs` MC check matches exact `cpr` totals (`N_bc` `-1.73` SE, `N_adjk` `-1.63`
  SE, `N_local` `-1.18` SE).
- **Verification status**: **VERIFIED** by **V-P** (`experiments/007-spotchecks/P-side2-bounds/REPORT.md`): completely
  independent clean-room Signed Inclusion-Exclusion `Int384` C++ (`clean_ie_counter.cpp`) + pure-Python arbitrary-precision
  `int` (`clean_ie_py.py`), designed and built BEFORE reading `033` code: **`506 / 506` exact digit-for-digit matches**
  across all 6 modes×variants, 192 subcases, 108 cases, 128 `case 000` per-$s_k$ values, and 66 C16 checks; pure-Python
  exact-`int` matches 6/6 diverse `case 000` squares + full `(-,k,noEP)` castling slice; `98/98` brute-force tests;
  `5,000/5,000` `python-chess` + `mult.py` checks; `0/116,173` legal fails; line-by-line proof & code audit PASS.
- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C31-C32):
  **CONFIRMED**. `033/soundness_proof.md` read line by line: every exclusion is a contact check on the king of the
  side not to move (impossible in any legal WTM position and, via `flip`, any BTM one); non-checking placements are
  kept. The same local space is re-implemented in my own C35 counter, whose U_fail/S1_fail/S2_fail/B2_fail values
  match 036's logs exactly (see C35). Not recomputed: 033's full per-square totals and the 17 castling/e.p. slices.
- **What it changes**: Opportunity 3 — first exact local-check proven upper bound (`2.0305e45`), cutting C16+C19 by `61.53%`;
  immediately tightened further by C32 and C35.

---

## C32. Exact Bonferroni-2 Distant-Ray Proven Upper Bound (`case 000` Bonf-2 + 17 `local`): 1.253672e45 (`4.21×` below C16+C19)
- **Statement**: Applying order-2 Bonferroni inclusion–exclusion over all 8 distant compass rays ($d \ge 2$) from $s_k$
  on the dominant no-castling/no-EP slice (`case 000`, `head == cpr`: `WTM_U = 1003792959117499497433743979742317072459418008`,
  `WTM_S1 = 477885115284459879722079122721915610678258776`, `WTM_S2 = 89471481578631121766213881649561829163665872`,
  `WTM_B2 = 615379325411670739477878738669963290944825104`, `2×WTM_B2 = 1230758650823341478955757477339926581889650208`)
  combined with C31's exact `local` counts on the 17 castling/EP slices (`WTM_rest17_head = 11456762284916892610267966163139230728223629`,
  `WTM_rest17_cpr = 11310087565082969236800423168133767344969609`) proves:
  $$|L| \le \mathbf{1253672175393175264176293409666205043346097466} \approx \mathbf{1.253672 \times 10^{45}}$$
  (**`6.9619×` below Tromp `head`** [`-85.64%`], **`4.2097×` below C16+C19** [`-76.25%`], and only **`2.5990×`** above
  Österlund's `4.823692e44` estimate). Exact `cpr` counterpart: **`1253378825953507417429358323676194116579589426`**
  (`1.253379e45`), supplying exact expectations for the C29 zero-ranker 3-feature control variate (`R² = 0.3530`, `1.546×`
  VR on full 1M Tromp draws).
- **Epistemic label**: soundness & multiset Bonferroni-2 theorem **`PROVEN`** (`experiments/033-local-bonf2-bound/soundness_proof.md`
  Theorems 4.3 & 4.4 + C19); exact 46-digit counts & audits **`COMPUTED`**; CV VR **`ESTIMATED`**.
- **Evidence**: `experiments/033-local-bonf2-bound/` (`out_bonf2_case000.txt`, `out_bonf2_mirror_check.txt` [direct non-mirrored
  `h1 == a1`, `e4 == d4` exact 44 digits], `combine_output.txt`, `mc_and_legal_audit_output.txt`, `soundness_proof.md`, `README.md`).
- **Counterexample / empirical audit**: `0 / 216,173` legal false exclusions; all 8 exact `cpr` metrics match 1M `sortedRnd1mFENs`
  HT MC within `[-1.73, +0.83]` SE (`S1_000` `+0.41` SE, `S2_000` `+0.83` SE, `B2_000` `-1.59` SE, `N_bonf2_000_comb` `-1.42` SE).
- **Verification status**: **VERIFIED** by **V-P** (`experiments/007-spotchecks/P-side2-bounds/REPORT.md`): clean-room
  Signed-IE `Int384` C++ full 32-square `case 000` + direct non-mirrored `h1, e4` matches `033` on **`170 / 170`** Task 2
  & combined checks (`0` mismatches); `11/11` exhaustive 2D toy-board tests (identical sliders `Q+Q`/`R+R`/`B_c+B_c`, 3Q
  `f(3)=1` overshoot, fixed castling/EP); 9/9 1M MC metrics within `[-1.73, +1.05]` SE; `42/42` line-by-line proof,
  overflow, code & SHA-256 manifest checks PASS (3 minor non-blocking wording notes).
- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C31-C32):
  **CONFIRMED**. Bonferroni direction checked: U − S1 + S2 = Σ (K−1)(K−2)/2 ≥ [K = 0] ≥ 0 per urposition, so the bound
  is valid; event decomposition (unique first man per ray, disjoint rays, no factor for identical checkers) correct.
  Integer re-added exactly. Own counter reproduces 036's S1/S2 values on the slices compared (see C35).
- **What it changes**: Opportunity 3 — slashes the proven upper bound `4.21×` below C16+C19 to `1.2537e45` (further
  tightened to `1.0039e45` in **C35**) and realizes the exact `cpr` constants for C29's zero-ranker control variate.

---

## C33. Exact D1-Reachable 32-Man "Pawns-at-Home" Count: `D1_home(32) = 25,452,174`
- **Statement**: Under D1 (`DECISIONS.md`), the exact number of reachable 32-man chess positions with all 16 pawns on
  their home ranks (`a2..h2`, `a7..h7`) is **`D1_home(32) = 25,452,174`**:
  - By side to move: **`12,727,457` WTM + `12,724,717` BTM** (`WTM - BTM = +2,740`).
  - By check status: **`22,709,838` non-check** (`11,356,289` WTM + `11,353,549` BTM) + **`1,371,168` `w_in_check`**
    (WTM) + **`1,371,168` `b_in_check`** (BTM) (`0` unreachable check leaves; exact equality `w_in_check == b_in_check`
    on all 81 rook states).
  - Exact funnel: `57,255,660` raw 36-sq × 81-rook × 2-STM placements → `28,627,830` bipartite-parity (`14,315,382` WTM
    + `14,312,448` BTM, matching C29) → `25,452,225` parity + check-valid candidates → minus **`51` exact 1-ply
    retro-blocked non-check traps** (`24` WTM + `27` BTM across 3 geometric trap families / 22 templates / 20 non-empty;
    `0` depth-$\ge 2$ unreachables; unique `KQkq` unreachable: `r1bqkbNr/pppppppp/7N/5n2/6n1/8/PPPPPPPP/R1BQKB1R b KQkq -`)
    = **`25,452,174`**.
  - Graph properties (`COMPUTED`): BFS diameter = **`29` plies** (`2,744` states at depth 29; peak layer depth 18 with
    `3,229,570` states; `202,339,241` directed edges; `KQkq` reachable = `314,224` of `314,225` candidates).
- **Epistemic label**: structural, parity, 51-trap classification, and connectedness theorems **`PROVEN`**
  (`experiments/034-pawns-at-home-32man/proof.md`); exact two-way formula + BFS counts & audits **`COMPUTED`**.
- **Evidence**: `experiments/034-pawns-at-home-32man/` (`proof.md`, `formula_count.py` → `formula_count_output.txt`,
  `bfs_pawns32.cpp` → `bfs_pawns32_output.txt`, `reconcile_output.txt`, `verify_movegen_50k_output.txt`,
  `verify_proof_lemmas_output.txt`, `unreachable_51_witnesses.tsv`, `README.md`; binary in `D:\tools\builds\pawns32\`).
  Way 1 (pure closed-form formula, zero BFS) and Way 2 (exhaustive 64-sq FIDE forward BFS) produce byte-for-byte
  identical subtables across all `648` rook-state cells and `64` castling cells (`SHA-256: db1af8e9...`); `50,000`
  random visited states (`399,437` transitions) match `python-chess 1.11.2` with `0` mismatches; `51/51` retro-0
  witnesses and `162/162` canonical hub proof games verified in `python-chess`.
- **Verification status**: **VERIFIED** by **V-Q** (`experiments/007-spotchecks/Q-side2-exact/REPORT_pawns32.md`, Mission A):
  clean-room independent formula + exhaustive 1-ply retro-stalemate solver + pure-bitboard C++ forward BFS + `50,000`-state
  `python-chess` move-gen audit (`397,978` moves, `0` mismatches) + line-by-line audit of `proof.md`, `51/51` zero-filter
  `python-chess` retro-0 checks, `162/162` hub replays, `M_0` graph checks, `648/648` rook cells, `16/16` castling masks,
  `30/30` depth layers, and `14/14` SHA-256 hashes — **PASS with 0 discrepancies**.
- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C33):
  **CONFIRMED**. Own full BFS (`c33_pawns_home/bfs_full.cpp`, own model from the rules) reproduces **12,727,457 WTM +
  12,724,717 BTM = 25,452,174**, 25,452,225 candidates, 51 unreached (24 + 27), and the **identical set of 51 traps**;
  4 traps (incl. the unique KQkq one) checked by hand.
- **What it changes**: Level 3 — first exact D1 count of a non-trivial 32-man subset (`25,452,174`), verified two
  independent ways and clean-room audited.

---

## C34. Exact D1-Reachable 4-Man Position Count: `D1(4) = 1,027,108,846` (`D1(<= 4) = 1,031,004,320`)
- **Statement**: Under D1 (`DECISIONS.md`), the exact number of reachable chess positions with **exactly 4 men** is
  **`D1(4) = 1,027,108,846`** (`WTM = BTM = 513,554,423` by exact $\Phi$ symmetry), and together with `D1(2) = 7,224`
  and `D1(3) = 3,888,250` (C24), the exact number of reachable positions with **at most 4 men** is
  **`D1(<= 4) = 1,031,004,320`**. Complete zero-gap partition of the `S_4 = 1,035,488,528` static 4-man universe:
  - **Reachable (`D1(4) = 1,027,108,846`, `99.1907%` of `S_4`)**:
    - No-castling, no-EP (`30` undirected / `55` directed families): **`1,026,864,320`** (`1,025,300,664` Pass-1 BFS +
      `1,563,656` certified GAP).
    - Castling-right (`10` eligible families, all `15` non-empty masks): **`159,794`** (`159,012` Pass-1 + `782` GAP;
      exact $\Phi$ symmetry `K=k=40,331`, `Q=q=39,527`, `KQ=kq=39`, `Kk=Kq=Qk=Qq=0`).
    - Strictly legal D1 en passant (`KPvKP` only): **`84,732`** (`0` EP GAP).
  - **Unreachable (`U_4 = 8,379,682`, `0.8092%` of `S_4`)**:
    - `U_C1 = 26,612` (Theorem C1 in `KBPvK`),
    - `U_1(NC) = 8,274,176` (no-castling 1-ply retro-unreachable, incl. `6,753,712` impossible double checks, `745,032`
      home-rank pawn checks, `512,140` corner-bishop / C1-desc, `205,436` blocked-bishop / C1-desc, `28,340` blocked-rook
      checks [incl. the `40` $\Psi$-asymmetric castling mirrors], `24,580` retro-stalemate / C1-desc, `3,244` blocked-knight,
      `1,184` blocked-queen, `508` other pawn checks),
    - `U_2+(NC) = 9,532` (`9,528` depth-2 + **`4` unique depth-3** in `KBPvK`: `8/8/1Pk5/8/B7/1K6/8/8 b - -` and its 3
      $\Psi/\Phi$ images; `0` require depth $\ge 4$),
    - `U_STM(C) = 58,140` (General Castling STM Theorem) + `U_1(C) = 8,382` (castling 1-ply retro; `0` depth-$\ge 2$),
    - `U_1(EP) = 2,840` (EP pre-push statically illegal).
  - **Unsettled residual**: **`GAP_FINAL = 0`** (`1,027,108,846 + 8,379,682 = 1,035,488,528 = S_4`).
  - **Key Newly Proven 4-Man Structural Phenomena**:
    1. **40-Position $\Psi$-Asymmetry Theorem** *(discovered by V-Q's clean-room Arch A verification, refuting `C30`'s
       `4×` symmetry claim)*: Left-right reflection $\Psi$ fails on **exactly 40** no-castling 4-man positions across 4
       families (`KRPvK, KRRvK, KQRvK, KRvKN`, `10` full = `5` one-dir BTM each: 3 unreachable $\Psi$-mirrors of `O-O+`
       and 2 unreachable $\Psi$-mirrors of `O-O-O+`, net `right_wk - left_wk = +1`; e.g. `8/8/8/8/8/8/2P5/1KR2k2 b - -`).
       True exact reachability symmetry is order-`2×` $\langle \Phi \rangle$ alone (`Arch A`, `3,612` kk).
    2. **4 Unique Depth-3 Unreachables** (`KBPvK`: `8/8/1Pk5/8/B7/1K6/8/8 b - -` + mirrors); **30 Six-Man Double-Capture
       Positions** (`14` castling `krkb` + `16` NC `KBvKP`/`KPvKP`); **84 Three-Ply EP Double-Discovered Checks**
       (`KBPvK`); **16 C1-Colour-Contrast Promoted `wBa8` Positions** (`KBvKP`).
- **Epistemic label**: **`PROVEN` + `COMPUTED`** (every one of the `1,035,488,528` states has either a constructive
  `python-chess`-replayed proof chain from `S_0` — covering all $\Psi/\Phi$ mirrors with zero unproven symmetry axioms
  and zero null moves — or a formal unreachability proof).
- **Evidence**: `experiments/035-exact-4man-count/` (`README.md`, `solve4_summary.json`, `retro_taxonomy.txt`,
  `solve4_output.txt`, C++/Python source, compact gzipped proof certs `seeds_4man.jsonl.gz` [594], `hubs_5man.jsonl.gz`
  [1,342 incl. 322 4-mirror groups], `gap_src_certs.jsonl.gz` [782 castling], `gap_tree_nodes.tsv.gz` [379,648],
  `gap_tree_targets.tsv.gz` [388,013 canonical = 1,552,052 directed]; binaries in `D:\tools\builds\solve4\`, Arch A arrays
  and `70/70` SHA-256 `manifest.json` in `D:\tools\tmp\s2_solve4\`).
- **Verification status**: **VERIFIED** by **V-Q** (`experiments/007-spotchecks/Q-side2-exact/REPORT_d1_4.md`, Mission B,
  **PASS WITH 0 DISCREPANCIES ACROSS ALL 7 LAYERS**): V-Q's clean-room Layer 3 Arch A ($\Phi$-only, `3,612` kk) caught the
  `+40` $\Psi$-folding defect in `035`'s initial `Arch A-LR` run (`1,027,108,886` → `1,027,108,846`) plus a `manifest.json`
  self-hash mismatch; after `@exact4` upgraded `035` to full Arch A across all 30 families and fixed `manifest.json`, V-Q
  verified all 7 layers cleanly: L1 (`S_4 = 1,035,488,528`, NULP `125,246,598`, Syzygy, Lippold `28/28`, `200k` static vs
  `python-chess`), L2 (100% `python-chess` replay of all 594 seeds, 1,342 hubs, 782 castling certs, 379,648 tree nodes,
  388,013 `GAP_src`, 4,000 full `S_0` 4-mirror games, 0 null moves), L3 (clean-room Arch A BFS + 7/7 zero-symmetry
  un-reduced 5-family runs, exact match on all 30 NC & 10 castling families), L4 (100% C++ & `python-chess` audit of all
  `226,316` castling & `87,572` EP states), L5 (**100% state-by-state Arch A set identity** across all `4,155,160` unreached
  NC states [`|VQ \ 035| = 0, |035 \ VQ| = 0`], 100% C++ zero-filter retro on all `4,137,088` Arch A `U_1` + `388,013`
  `GAP_src` positive controls + `50,000` `python-chess` `U_1` + 100% `python-chess` depth-$d$ on all `U_2+` + 100% `U_C1`),
  L6 (`100k` movegen `976,800` moves + `100k` retro transitions, 0 fails), L7 (`70/70` SHA-256, `28/28` Lippold
  monotonicity, `0` `.exe` in repo).
- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C34): **CONFIRMED
  for everything checked** (38/38 integers match, own code): e.p. slice (87,572 / 2,840 / 84,732), castling slice
  (226,316 static, 58,140 STM theorem, 8,382 one-ply, 159,794 reachable), all ten pawnless one-piece-each families in
  both colour directions (static and 1-ply-unreachable counts exact; depth 2: none except the same 40 KRvKB
  positions), the Ψ-asymmetry example and the depth-3 class by hand. For the other 20 families, a per-position check
  of the saved 1-ply-unreachable list (every listed position confirmed unreachable by my code — complete lists for 12
  families, 60,000-position samples for 8 — and 0 disagreements on 1,100,000 random positions). Only differences found
  are labels, not counts: C1-descendants in KBPvK (agree once Theorem C1 is applied to predecessors, as C34 does) and
  4 KBPvK positions listed as 1-ply that are unreachable at depth 2 (forced e.p. pre-push step). Not checked:
  exhaustive counts of the 20 other families (their static and deeper-unreachable totals) and the reachable side
  beyond 120/120 sampled certificates replayed.
- **What it changes**: Level 3 flagship milestone — first exact D1-reachable 4-man chess position count (`1,027,108,846`,
  cumulative `D1(<= 4) = 1,031,004,320`), completely unpublished prior to this project, and proves that $\Psi$ mirror
  symmetry breaks already at 4 men via castling-check landings.

---

## C35. Further Countable Exclusions (Task 5b): Exact All-18 Bonferroni-2 + 7-Role Pawn-Column Chain DFA Cuts Proven Upper Bound to `1.003886e45` (`2.08×` Österlund)
- **Statement**: Surveying 45 candidate countable exclusions on Tromp's 1M sample (`experiments/036-further-exclusions/survey_report.md`)
  and implementing the two highest-ROI 1-king provably sound modules (`A2` all-18 castling/EP Bonferroni-2, and `Mode B`
  7-role 8-file pawn-column chain DFA for $w_M + b_M \le 4$ on `case 000`, derived from C27's `N3` Theorem 3.1) yields:
  1. **Module 1 (`A2` — All-18 Bonferroni-2 across all 32 `(wc, bc, ep)` subcases)**:
     - `head`: **`1245133656569964110471638584159986359829383942`** (`1.245134e45`, `-0.6811%` vs C32);
     - `cpr`: `1244939200273161469092607404393190380030179022`.
  2. **Module 2 (`Mode B` — 7-Role Pawn-Column Chain Subtraction, $w_M + b_M \le 4$ on `case 000`, `head == cpr`)**:
     - `B2_fail(000)` (`2×WTM`) = `241247981816234149925312940713241077345220384` (`2.412480e44`);
     - `B2_pass(000)` (`2×WTM`) = **`989510669007107329030444536626685504544429824`** (`9.895107e44`, strictly below $10^{45}$ on `case 000`).
  3. **Combined New Best Proven Upper Bound (`Mode B` `case 000` + `A2` all-17 castling/EP)**:
     $$|L| \le \mathbf{1003885674753729960546325643446745282484163558} \approx \mathbf{1.003886 \times 10^{45}}$$
     (**`-19.9244%`** vs C32, **`5.2572×` below C16+C19**, **`8.6941×` below Tromp `head`** [`-88.50%`], and only
     **`2.0812×`** above Österlund's `4.823692e44` estimate!).
  4. **Exact `cpr` Counterpart & 5-Feature Zero-Ranker Control Variate**:
     `N_036_comb(cpr) = 1003691218456927319167294463679949302684958638` (`1.003691e45`), lifting the zero-ranker CV on
     Tromp's 1M sample from `R² = 0.3530` (`1.546×`, C32) to **`R² = 0.4546` (`1.834×` equivalent Stage-1 speedup,
     SE multiplier `0.7385`)** (`ESTIMATED`).
  5. **Survey Roadmap (`ESTIMATED` from 1M sample, `survey_report.md`)**: Extending `Mode B` to $w_M + b_M = 5$ projects
     another `~-1.5e44` (`~8.6e44`, sub-$10^{45}$ globally); the newly proved 2-king rule **`B2`** (*No local double+ check
     on STM king*, $k_{\text{loc}}(s_K) \le 1$, since distance-1 attackers cannot deliver discovered checks: `0/216,173` legal
     fails) cuts an orthogonal **`-20.29%`** (`~9.96e44` on top of C32 alone; stacking `Mode B + A2 + N1 + B1 + B2`
     projects **`~7.80e44`**, `~1.62×` Österlund).
- **Epistemic label**: soundness of `A2`, `Mode B` ($w_M + b_M \le 4$), and `B2` **`PROVEN`** (`soundness_proof_5b.md`);
  all exact 46-digit integers, 1M MC, and `216,173` legal audits **`COMPUTED`**; CV VR and unimplemented survey
  projections **`ESTIMATED`**.
- **Evidence**: `experiments/036-further-exclusions/` (`README.md`, `soundness_proof_5b.md`, `survey_report.md`,
  `bounds5b_counter.cpp`, `mc_and_legal_5b.cpp`, `combine_and_verify_5b.py`, `out_a2_{case000_baseline,castling15,ep16}.txt`,
  `out_modeb_{le3,eq4}.txt`, `combine_and_verify_5b_output.txt`, `unit_tests_output.txt`, `mc_and_legal_5b_output.txt`,
  `survey_1m_output.txt`; binaries in `D:\tools\builds\bounds036\`).
- **Counterexample / empirical audit**: `0 / 216,173` false exclusions (`116,173` D1 proven-legal + `100,000` games);
  `12/12` 1M HT MC checks match within `|z| <= 1.52`; `6/6` unit tests + exact `033` baseline reproduction (`case 000`
  and all 31 castling/EP `U` totals) PASS.
- **Verification status**: **VERIFIED** by **V-P** (`experiments/007-spotchecks/P-side2-bounds/task5b/REPORT_5b.md`,
  **PASS**): clean-room Signed-IE + backward suffix-trie `Int384` C++ + pure-Python forward DP (built before reading `036`
  code) confirmed **`200 / 200` exact multi-precision integers** (`0` mismatches) across 10/10 diverse `Mode B` squares
  (`a1,b1,h1,b2,a4,d4,a7,a8,b8,h8` incl. direct `h1==a1`, `h8==a8`), 3/3 Python==C++==036 triple-matches, 13/15 `A2`
  noEP castling subcases (all 12 `fbr>=1` + 58-sq `KQ_-_noEP`), and 12/16 `A2` EP subcases in both `head` and `cpr`
  (all 12 sharp `head != cpr` divergences exact); `6,076/6,076` exhaustive reachable pawn histories (`0` false rejects);
  `17/17` 2D toy-board BF tests; `15k` DFA + `20k` symmetry tests; 1M HT MC (`11/11` aggregates `|z|<=1.52`, `12/12` hit
  buckets `|z|<=2.10`); `0/216,173` legal fails; line-by-line audit of all 3,364 lines of `bounds5b_counter.cpp`,
  `soundness_proof_5b.md`, and `23/23` SHA-256 manifest PASS (2 minor non-blocking prose/citation notes logged).
- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C35):
  **CONFIRMED**. `soundness_proof_5b.md` read line by line; the Mode B column algebra and every case of Theorem 3.1
  re-derived independently (no gap); my own Mode B predicate passes all positions of 6,000 biased legal games (0
  failures on 594,147 legal positions with ≤ 6 captures). Own counter (own automata, board-side pawn DP, generic
  placement DP) reproduces 036's logged per-square values exactly: 12/12 exact integers (a1 (0,1): U, S1, S2 and
  B2_fail; a1 U_fail for six more slices; d4 (0,1): U and S1_fail), and all 14 a1 U_fail slices modulo three ~62-bit
  primes with a C++ port, incl. the five wM+bM = 4 slices that carry 82% of B2_fail. Headline integers re-added
  exactly. Minor documentation point: rule B2 (survey) is argued in `survey_report.md`, not in `soundness_proof_5b.md`
  as the statement says; it is not used in the bound.
- **What it changes**: Opportunity 3 — lowers the proven upper bound on $|L|$ to **`1.003886e45`** (within `2.08×` of
  true $L$, `5.26×` below C16+C19, `8.69×` below Tromp `head`), and boosts the Level-2 zero-ranker CV to **`1.834×`**.

---

## C36. Pre-Registered 4-Feature Secondary Control-Variate Analysis (`C3_p0_3f_B2o17_4f`): Exact `cpr` Means & `1.856×` OOS Phase-1 VR (Blind to `big9e8`)
- **Statement**: Using ONLY exact `cpr` integer counts from C31/C32/C35 (never `head`) divided by
  $N_{\text{cpr}} = 8726713169886222032347729969256422370854716254$, we pre-registered and SHA-256-froze the
  secondary control-variate estimator
  $$\hat{L}_{\text{CV}} = \hat{L}_{\text{primary}} - N_{\text{cpr}} \beta_0^\top (\bar{Z} - \mu_Z)$$
  for `big9e8` with **zero** reads or contact with `D:\tools\runs\big9e8`:
  1. **Exact $k = 4$ WTM-normalized feature vector $Z(u)$** (weighted by $w_{\text{BC}} = m_{\text{BC,cpr}}/m_{\text{cpr}}$)
     and exact `cpr` numerators $M_j$ (`2 * WTM`, matching `033`/`036` raw outputs digit-for-digit; $(M_0 - M_1 + M_2) + M_3 = N_{\text{036,comb}}(\text{cpr})$):
     - `Z_U_pass_000` ($w_{\text{BC}} \mathbf{1}[\text{case000} \land \neg\text{adjK} \land \neg\text{localNTM} \land \neg\text{ModeB\_fail}_{\le 4}]$): `1627575682522443056726284719288336598675229176` ($\mu_0 = 0.18650500490136576$, frozen $\beta_{0,0} = +0.4874595872018072$).
     - `Z_S1_pass_000` ($Z_0 \cdot K_{\text{far}}$): `788403279363047624523985893904632669601059104` ($\mu_1 = 0.09034366823051280$, $\beta_{0,1} = -0.46627890893786567$).
     - `Z_S2_pass_000` ($Z_0 \cdot \binom{K_{\text{far}}}{2}$): `150338265847711896828145711242981575470259752` ($\mu_2 = 0.017227364177213125$, $\beta_{0,2} = +0.3559919189940091$).
     - `Z_B2_o17` ($w_{\text{BC}} \mathbf{1}[\neg\text{case000} \land \neg\text{adjK} \land \neg\text{localNTM}](1 - K_{\text{far}} + \binom{K_{\text{far}}}{2})$): `14180549449819990136849927053263798140528814` ($\mu_3 = 0.0016249588102372424$, $\beta_{0,3} = +0.13025565674302284$).
  2. **Formal statistical properties (`PROVEN`)**: Support inclusion $m_{\text{BC,cpr}}(x) > 0 \implies m_{\text{cpr}}(x) \ge 1$
     guarantees $\mathbb{E}[Z_j(U)] = \mu_j$ identically; for any deterministic pre-registered $\beta_0$,
     $\hat{L}_{\text{CV}}$ is finite-sample unbiased ($\mathbb{E}[\hat{L}_{\text{CV}}] = \mathbb{E}[\hat{L}_{\text{primary}}]$);
     Phase-2 Bernoulli($\pi$) noise is strictly orthogonal to both Phase-1 and $Z$; both draw-level SE and exact
     model-free $C$-chunk Student-$t$ SE are defined; and Lemma 3 proves a runtime-checked deterministic envelope condition
     ($c_i^{\text{low}} = c_i - 2 U_1/(n\pi)$) ensuring $[\hat{L}_{\text{CV}}(\mathcal{U}) - Z_{95}\text{SE}(\mathcal{U}),
     \hat{L}_{\text{CV}}(\emptyset) + Z_{95}\text{SE}(\emptyset)]$ covers every subset $S \subseteq \mathcal{U}$ of unknowns.
  3. **Calibration & OOS validation (`COMPUTED`, `pilot1e7` + Tromp 1M only)**: Out of 23 candidate models across 18 exact
     `cpr` features, `C3_p0_3f_B2o17_4f` ($\kappa = 132.4$) beats `036`'s 5-feature CV (`R² = 0.4562`) and matches the
     18-feature ceiling (`0.46117`) to 5 decimals while freezing $\beta_0$ on `pilot1e7` settled (`10^7` `cprgen` draws,
     avoiding Tromp 1M's C18 Haskell `random-1.1` shift and preserving 1M as an external OOS test):
     - `pilot1e7` settled: **`4.825126e44 ± 4.6429e41`** (95% CI `[4.816026e44, 4.834225e44]`, $\pm 0.1886\%$ vs primary
       $\pm 0.2561\%$; 10-fold OOS **`R² = 0.46117`**, Phase-1 VR **`1.8559×`**, empirical 100-chunk VR `1.9092×`; balance
       gate $\chi^2_4 = 1.0482, p = 0.9024$ PASS; `upper_margin = 2.70×`).
     - Tromp 1M external OOS: **`4.813188e44 ± 1.4541e42`** (`-0.72` SE vs Österlund; OOS **`R² = 0.45959`** vs `0.45960`
       IS, VR **`1.8505×`**, $\chi^2_4 = 6.4761, p = 0.1663$ PASS).
     - Production code (`cv_scan.cpp` → `D:\tools\builds\cv038\cv_scan.exe` [`b60b80b2...`], `apply_cv.py` [`7b41533e...`],
       `prereg_params.json` [`c975cdf3...`], `PREREGISTRATION.md` [`c4848e0b...`]): `0.000e+00` max diff on 15,655 FENs
       (C++ vs Python), `100/100` `pilot1e7` chunks verified (`0` `m_cpr` mismatches, `2.21e-16` max rel diff vs `calib_scan`),
       `15/15` fault-injection tests PASS, `pilot1e7` (`10,359` files) 100% untouched.
  4. **Projected `big9e8` impact (`ESTIMATED`, $n = 9\times 10^8, \pi = 0.001$)**: Settled 95% half-width drops from
     `±0.0292%–0.0315%` (`2.55×–2.75×` Österlund) to **`±0.0228%–0.0256%`** (**`3.13×–3.52×` narrower than Österlund**;
     Phase-1 only `±0.0197%`, `4.07×`), automatic full width `0.0595%–0.0804%` (`1.99×–2.70×` Österlund), at ~2.5–3.5 h
     post-run replay CPU (`12T`, strictly read-only).
- **Epistemic label**: support inclusion, unbiasedness, orthogonality, variance decomposition & Lemma 3 envelope
  **`PROVEN`**; exact numerators, calibration, OOS checks, parity & fault-injection **`COMPUTED`**; `big9e8` precision &
  runtime projections **`ESTIMATED`**.
- **Evidence**: `experiments/038-cv-preregistration/` (`PREREGISTRATION.md`, `prereg_params.json`, `cv_scan.cpp`,
  `apply_cv.py`, `extract_exact_means.py`, `exact_cpr_constants.json`, `calib_scan.cpp`, `calibrate_cv.py`,
  `calibration_summary.json`, `freeze_params.py`, `verify_parity.py`, `SHA256SUMS.txt` [13/13 BOM-free], and all raw
  logs; compiled binary `D:\tools\builds\cv038\cv_scan.exe`).
- **Verification status**: **VERIFIED** by **V-R** (`experiments/007-spotchecks/R-side3-cv-checklist/REPORT.md`, **PASS**):
  independent blinding audit (`0` contact with `big9e8`), `4/4` & `18/18` exact `cpr` numerator match directly against raw
  `033`/`036` outputs (`cpr != head`), line-by-line proof audit, fresh `cv_scan.cpp` compile (`0` warnings, byte-identical
  on `14,642` FENs), independent clean-room Python `xoshiro256**` + `python-chess` parity on **`14,642` FENs** (`0`
  mismatches, `max |Z_cpp - Z_py| = 0.000e+00`), 3-chunk bit-exact scan (`0, 1, 91`), independent $\beta_0$ (`2.78e-16`) &
  OOS recomputation (`1.11e-16`), and `apply_cv.py --replay-all` (`2,827/2,827`). V-R caught 3 issues on Round 1 (Lemma 3
  Condition (i) missing cross-term for $|\mathcal{U}| \ge 2$ with explicit counterexample, `_validate_json_certificate`
  accepting `{}`/`[]`, UTF-8 BOM in `SHA256SUMS.txt` + Lemma 1 unfixed-pawn note); all 3 were fixed by `@cv-prereg` and
  independently re-verified **PASS**.
- **What it changes**: Level 2 — adds a strictly blind, pre-registered, finite-sample-unbiased secondary analysis that
  tightens `big9e8`'s settled 95% CI from `2.55×–2.75×` to an estimated `3.13×–3.52×` narrower than Österlund at zero
  extra Texel cost.
- **Cross-model review (2026-12-07, Claude, `experiments/041-review-c36-c37/`, `c36_notes.md`)**: algebra of Thm 1 and
  the code path (`apply_cv.py`, cv_scan per-draw loop) CONFIRMED; nothing in 038 could have been tuned on big9e8
  data beyond what freezing can exclude (CONFIRMED; no technical blinding exists). **Gap (not an error found)**:
  "unbiased (PROVEN)" assumes the exact numerators M_j count exactly the per-position predicate cv_scan evaluates;
  that link is only checked statistically (pilot balance, toy-board brute force, MC agreement). The pilot bounds a
  parity bias only to ~1e42 (0.22% of L, ~10x the claimed precision), and the big-run gates would PASS a parity bias
  of roughly 2-3 SE of the CV estimate. Read the unbiasedness as conditional on that parity until it is proven or
  checked exactly.

---

## C37. Formally Sound Hard-Position Illegality Certifier Proves `18/18` Hard Stage-2 Illegals (`#13` + `doc/17_illegal.txt`) with `0 / 120,938` Legal False Positives
- **Statement**: A general, formally sound 4-layer illegality certificate tool (`experiments/039-hard-pos-certifier/`,
  zero hardcoded FENs or position-specific hacks, binary out-of-tree at `D:\tools\builds\cert039\cert_engine.exe`
  [`7bf3c18f...`]) combining Layer 0 (D1 + N1/N2/C19), Layer 1 (`FORCED_SEALED_PROM_ROUTING`), Layer 2 (clean-room
  16-pawn-ID / `ids[16]` ProofKernel enumerator across all 7 capture classes without C12 tie omissions, full `otherPromIdx`
  enumeration, `nPreProms` kept capturable in `cols[f]`, mid-search C19 bound, 100% collision-free `ExactStateKey`
  `NO_KERNEL`-only memoization + 8-bit Rank-CSP + L1–L7 Space-Time Precedence DAG + L8a/L8b Entry/Exit Cage BFS & Exact
  Max-Flow Promotion-Type Matching), and Layer 3 (C9-safe 1-ply retrograde branching) achieves:
  1. **`18 / 18` target hard illegals certified `ILLEGAL`**: Proves Pilot Position `#13` (`C23`) and ALL 17 of
     Österlund's manual illegality positions (`external/texel/doc/17_illegal.txt`, `#1..#17`) illegal in **`4.616 s`**
     total (`test_18_illegal_output.txt`, `certificates_18.json`; `O4, O5, O11` in `<= 0.02 ms` via Layer 1; `O17` via
     Layer 3 `RETRO_1PLY` → Layer 2; all others via Layer 2).
  2. **100% independent clean-room certificate verification (`verify_cert.py`, pure Python + `python-chess`)**: Re-checks
     all `18/18` certificates (`verify_18_output.txt`, `288.89 s`; V-S `314.62 s`) with **bit-exact `C++ == Python`
     kernel AND ProofKernel node counts** on every single position (e.g., Pos `#13`: `4,152` kernels / `671,648` nodes;
     `O7`: `5,160` / `3,882,861`; `O17`: `312` / `109,001`). Rejects `10/10` own + `12/12` independent V-S forged/tampered
     certificates (`rc=1`).
  3. **Zero false positives across all known-legal corpora & adversarial legal games**:
     - Author battery: **`0 / 116,287`** distinct known-legal positions (`10` controls incl. `#13` `e2/f1/d1` & C9/C10 &
       `003` C1–C5 + `2,850` `pilot1e7` + `573` `pilot10k` + `89` `deltaU` + `3` V-S defect regression games + `8`
       proof-replayed near-miss legal perturbations of `17_illegal.txt` + ALL `112,754` Tromp proven-legal positions incl.
       full-default follow-up on all `2,387` tight/trapped stress positions and `10,000` seeded random sample).
     - Independent V-S battery (fresh out-of-tree compile): **`0 / 120,938`** distinct known-legal positions (adding
       `4,672` fresh V-S replayed adversarial/targeted/near-miss legal positions from `S_0`, `0` null moves).
  4. **Bonus 10k-pilot unknown (`1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`)**: Honestly reported as
     **`UNKNOWN`** (`UNKNOWN_SURVIVING_WITNESS`, `14.11 ms` default; confirmed by V-S at `50M` nodes / `8` retro).
- **Epistemic label**: soundness of Layers 0–3 **`PROVEN`** (`experiments/039-hard-pos-certifier/proofs.md`); 18/18
  certifications, clean-room `verify_cert.py` replays, fault-injection rejections, zero-FP corpus sweeps & bonus check
  **`COMPUTED`**.
- **Evidence**: `experiments/039-hard-pos-certifier/` (`proofs.md` [`4f37325b...`], `cert_engine.cpp` [`b9d4aca7...`],
  `certify.py` [`35e9995c...`], `verify_cert.py` [`7f21a875...`], `certificates_18.json`, `test_18_illegal_output.txt`,
  `verify_18_output.txt`, `verify_fault_injection_output.txt`, `test_soundness_regressions_output.txt`,
  `test_nearmiss_17_certify_output.txt`, `test_core_legal_output.txt`, `test_tromp_112k_legal_output.txt`,
  `bonus_10k_unknown_output.txt`, `SHA256SUMS.txt` [25/25 BOM-free], `README.md`; binary `D:\tools\builds\cert039\cert_engine.exe`).
- **Verification status**: **VERIFIED** by **V-S** (`experiments/007-spotchecks/S-side3-certifier/REPORT.md`, **PASS**):
  full line-by-line proof & code audit (`0` hardcoded FENs / hacks). On Round 1, V-S caught **4 genuine mathematical
  soundness defects** (3 witnessed by freshly replayed 36–66 ply FIDE legal games from `S_0`: `isOtherPromVictim` missing
  promotion rank in Rank-CSP, `PK_PXPROMP` popping only extreme `oidx`, `nPreProms` removing pre-promoted pawns from
  `cols[f]`, and `ColState` 11-pawn file cap) plus 2 L6/L4 edge-weight rigor items and `__pycache__` / exact `ExactStateKey`
  hygiene (`audit_soundness_defects_output.txt`). `@certifier` fixed all 6 across C++, Python, and `proofs.md`; V-S
  independently compiled a fresh binary (`0` warnings), confirmed 18/18 bit-identical parity + `18/18` `verify_cert.py`
  PASS + `12/12` fault injections + `3/3` defect regressions + **`0 / 120,938` false illegals** + `25/25` SHA-256 PASS.
- **What it changes**: Level 2 post-run settlement (`notes/overlooked-ideas.md` §1.8) — provides an automated,
  machine-verifiable illegality prover ready to settle and certify the expected ~9–18 hard Stage-2 unknowns from `big9e8`
  in seconds, integrated directly into `experiments/040-post-run-checklist/POST_RUN_CHECKLIST.md` (`cert039-v1` interop
  verified with both `040/estimate_settled.py` and `038/apply_cv.py`).
- **Cross-model review (2026-12-07, Claude, `experiments/041-review-c36-c37/`)**: proofs.md and the engine re-derived
  rule by rule: no unsound step found (one harmless over-statement: L6 is also applied when the original bishop never
  leaves; END has no outgoing edges, so it cannot close a cycle). Own adversarial tests, frozen binary, default
  budgets: **0 ILLEGAL on 7,300 known-legal positions** (random walks from replayed legal near-misses of 17 of the 18
  targets, all but O15); texel proof-game search (15 s) found **0** proofs for 290 certifier-ILLEGAL perturbations of
  the targets, while the same search proved 50 of 72 certifier-UNKNOWN perturbations legal (calibration). CONFIRMED
  within these limits. Not done: exhaustive 3-man check (the engine runs to its budget on nearly every 3-man position)
  and few-capture games aimed at V-S's bug classes. Note: verify_cert.py re-implements the same lemmas (same author),
  so it guards against C++ slips, not against a wrong lemma.

## C38. Interim from phase 1 of the big run: L ≤ U = 4.827627e44 ± 0.0269% (estimate of an upper limit)
- **Statement**: From phase 1 of the 9 × 10^8-draw big run alone (900,000,000 draws, 50,801,071 candidates), U :=
  (N/n) Σ_candidates 1/m_cpr + B_omit = **4.827627e44**, SE 6.62e40 (0.0137%), 95% CI [4.826330e44, 4.828924e44].
  Every legal position with m_cpr ≥ 1 is a candidate (sound cheap rules; texel stage 1 with caveats ≤ 1.65e40, C11),
  so U estimates an upper limit on L; the final estimate is U minus the candidates stage 2 finds illegal (and, at its
  low end, unresolved). One-sided 95% upper limit: 4.828880e44 (incl. the C11 bound).
- **Epistemic label**: counts COMPUTED (by the run's phase 1); U ESTIMATED. Interim: superseded by the run's final
  estimate.
- **Evidence**: `experiments/043-phase1-interim/` (`phase1_interim.py`, `phase1_interim_output.txt`, README). Same U
  and SE from `018-big-run/estimate.py`'s own `compute` with no stage-2 rows (same formula, not independent).
  Consistency: chunk-spread SE 0.988× the draw-level SE; lag-1 autocorrelation −0.077; no shift across the 5 Dec stop
  (z = −0.70) or the 6 Dec shutdown (z = +0.63); survivor and candidate rates match the pilot (z = +0.24, +0.59);
  relative variance per draw 16.909 (pilot 16.92); half-width ±0.0269% as projected in C22/C36.
- **Comparison**: Österlund's 4.823692e44 lies 0.0816% below U (z = +1.89), as expected if ~0.08% (SE 0.043%) of our
  candidates were illegal; the pilot found 1 in 2,851 (0.035%).
- **Counterexamples**: none sought; not applicable to an interim sampling estimate.
- **Verification status**: not verified by a second agent (the post-run verification in `040` recomputes the same
  phase-1 sums from the raw files).
- **What it changes**: shows before stage 2 ends that the sampling precision reached the projected ±0.027% and that
  phase 1 is internally consistent; bounds the final estimate from above (ESTIMATED).

## C39. The big run's automatic result: L ∈ [4.820025e44, 4.828924e44] (95%), 63 of 50,823 stage-2 positions unresolved
- **Statement**: The pre-registered 9 × 10^8-draw run (`experiments/018-big-run/`, finished 11 Dec 06:31) gives, with
  its own estimator: 50,760 of 50,823 stage-2 positions proved legal (all proofs replayed, 0 failures), 0 illegal,
  63 unresolved; L = 4.821954e44 (unresolved counted illegal, 95% CI [4.820025e44, 4.823884e44]) to 4.827627e44
  (counted legal, [4.826330e44, 4.828924e44]); interval covering both **[4.820025e44, 4.828924e44]** (± 0.092%).
  Österlund's 4.823692e44 lies inside; the interval is for now 1.15× wider than his because of the 63 unresolved
  positions (band 5.67e41).
- **Epistemic label**: counts COMPUTED (by the run); estimates ESTIMATED.
- **Evidence**: `experiments/046-big-run-results/` (copies of `estimate.txt`, `estimate.json`, the logs, SHA-256 of
  the raw files on D:). Course of the run and the 10 Dec memory incident: `experiments/027-big-run-progress/`.
- **Counterexamples**: not applicable (sampling estimate).
- **Verification status**: NOT verified. Pending: the `040` checklist (independent replay of all proofs and
  recomputation from raw files by an agent that did not build the pipeline) and settlement of the 63 unresolved.
- **What it changes**: completes the Level-2 run end to end; the interval becomes ~3× narrower than Österlund's only
  if the 63 unresolved positions are settled by proof (ESTIMATED from the run's SEs).
