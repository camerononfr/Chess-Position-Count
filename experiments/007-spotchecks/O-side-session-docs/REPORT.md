# Independent Verification Report (`V-O-docs`): Side-Session Research, 4-Man Design, and Paper Draft

- **Verifier**: `verifier-docs` (independent clean-room verifier)
- **Date**: 2026-12-06
- **Scope**: Independent verification of all three documentation, research, and design deliverables produced in the side session:
  1. **Item 1 (`@researcher`)**: `notes/overlooked-ideas.md` and `experiments/028-side-research/`
  2. **Item 2 (`@design4`)**: `experiments/031-exact-4man-design/`
  3. **Item 3 (`@writer`)**: `notes/writeup-draft.md`
- **Resource & Isolation Compliance**: All verification scripts ran strictly single-threaded (`1T`), at `BelowNormal` Windows priority (`0x00004000`), in `D:\tools\venv\Scripts\python.exe -I` (`python-chess 1.11.2`), under `< 5 s` CPU time each. Zero edits were made outside `experiments/007-spotchecks/O-side-session-docs/`; `experiments/018-big-run/`, `D:\tools\runs\big9e8/`, `AGENTS.md`, `HANDOFF.md`, `LOG.md`, `CLAIMS.md`, and `DECISIONS.md` were never touched.

---

## Executive Verdict Summary

| Item | Author & Deliverable | Verification Script & Saved Log | Initial Audit | Fixes Verified | Final Verdict |
|---|---|---|---|---|---|
| **1. Side Research & Overlooked Ideas** | `@researcher`: `notes/overlooked-ideas.md`, `experiments/028-side-research/` | `verify_research.py` $\to$ `verify_research_output.txt` (`0` failures) | `#20` `PASS WITH NOTES` (4 items) | `#22` (all 4 verified) | **PASS** (`#24`) |
| **2. Exact 4-Man `D1(4)` Design** | `@design4`: `experiments/031-exact-4man-design/` | `verify_design4.py` $\to$ `verify_design4_output.txt` (`1.494 s`, `0` failures) | `#21` `PASS WITH NOTES` (3 items) | `#25` (all 3 + `W6`/`W7` verified) | **PASS** (`#27`) |
| **3. Paper Draft Audit** | `@writer`: `notes/writeup-draft.md` | `verify_writeup.py` $\to$ `verify_writeup_output.txt` (`0` failures) | `#11` `PASS WITH NOTES` (4 required + 3 optional) | `#12` (all 4 + 3 verified) | **PASS** (`#13`) |

*(Note: `experiments/028-side-research/upstream_github_20261206.txt` was also independently verified PASS by `@verifier-exp` in `#16` and re-checked line-by-line against `notes/writeup-draft.md` in `verify_writeup.py`.)*

---

## Item 1: `@researcher` — `notes/overlooked-ideas.md` & `experiments/028-side-research/`

- **Status**: **PASS** (`#24`; `0` automated check failures in `verify_research_output.txt`)
- **Independent Checks Performed (`COMPUTED`)**:
  1. **Primary 2025–2026 Source Spot-Checks (Live Read-Only APIs/HTML)**:
     - arXiv Atom API verified `2604.06189v2` (Ishii & Tanaka, updated `2026-10-03`), `2604.07907v1` (Pavlov, `2026-04-09`), `2610.39341v1` (Pricope, `2026-10-29`), `2608.14762v1` (Yim, `2026-08-14`), and `2112.09386v2` (Gourion, updated `2025-01-16`).
     - Live `arxiv.org/html/2604.06189v2` directly contains `6.5500`, `0.0031`, and `40,491,613`.
     - Crossref ICGA Journal 2025–2026 query returned `26` items with `0` chess-counting/retrograde papers.
     - OEIS `A083276` confirmed stopped at `a(11) = 726155461002` (`12` terms); `A318266` confirmed stopped at 8 men `38176306877748245`.
     - OpenAlex `W7225594107` verified (Taniai & Irie, AIIDE 2026).
  2. **Local Texel Source & `doc/17_illegal.txt` Audit**:
     - Confirmed `proofgamefilter.cpp:299` hardcodes `8 * (1ULL << 30)` and `ProofKernel::ABORT` throws `NotImplementedError("aborted")`.
     - Confirmed `doc/17_illegal.txt` has `17` lines (`14/17` explicitly cite the proof kernel; `3/17` [`#4, #5, #11`] are local promotion+routing proofs without kernel mention).
  3. **Mathematical & Clean-Room Combinatorial Checks**:
     - **5-Zone Local-Check Exact Bound (`~2.03e45`)**: `12/12` fresh random king-placement configurations matched brute-force enumeration exactly.
     - **Bonferroni-2 Distant-Ray Bound (`~1.245e45`)**: Multiset inequality $1 - k + \binom{k}{2} = \frac{(k-1)(k-2)}{2} \ge \mathbf{1}_{k=0}$ verified; clean-room 2-ray same-type (`Q+Q = 240`) and mixed-type (`R+Bc = 156`) counts matched brute force exactly; collapsed-bitmask central-king `e4` 8-file DP confirmed `285` `(opp, wp, bp)` triples, max `1,990 <= 3,800` `(p1, p2, p3, pc)` tuples, `229,866` total states.
     - **Disjoint Alternate-Stride `200k` Check (`idx % 5 == 2`)**: Reproduced Bonferroni-2 share `0.61126 -> ~1.2405e45` (vs researcher `0.61326 -> ~1.2445e45`) and 3-feature control variate `R^2 = 0.35499` (`1.550x`, Oracle `0.35863`; vs researcher `0.35571` / `0.35913`). Confirmed multiplicity-exactness ($m_{\text{BC,cpr}} > 0 \Rightarrow m_{\text{cpr}} \ge 1$).
     - **32-Man Pawns-at-Home Parity Cap**: Independently verified `14,315,382 WTM + 14,312,448 BTM = 28,627,830`.
- **Issues Caught in `#20` & Confirmed Fixed in `#22`**:
  1. **Multiplicity Thinning Trade-Off (§1.5 / Rank `#19`)**: Clean-room `1M` check showed `Var(thin)/Var(HT) = 1.00987` (`+0.99%` raw-draw Rao–Blackwell penalty), while pre-Stage-1 thinning saves `-2.15%` Stage-1 calls (`Cost@35ms = 0.97854`), yielding a net **`+1.18%` Phase-1 CPU gain** (`CPU*Var = 0.98820`, independently matching `@sampling` in `#19`). Fixed to distinguish raw-draw variance from Phase-1 CPU cost.
  2. **Epistemic Labels**: MC-projected bound figures (`~2.03e45`, `~1.25e45`, etc.) updated to distinguish `COMPUTED` sample shares from `ESTIMATED` population projections.
  3. **`doc/17_illegal.txt` Breakdown**: Updated to `14/17` kernel+routing + `3/17` (`#4, #5, #11`) local promotion+routing.
  4. **Precision Polish**: Fixed Pavlov arXiv title in `literature_2025_2026.txt`, noted castling/EP fixed-square & local-attack exclusions for $s_k$ in §2.2, and added the $\mathbf{1}_{\text{no-castling, no-EP}}$ mask in §1.1 when using the 98.9% shortcut for `S_1, S_2`.

---

## Item 2: `@design4` — `experiments/031-exact-4man-design/`

- **Status**: **PASS** (`#27`; `0` automated check failures in `verify_design4_output.txt`, `1.494 s`, 1T)
- **Independent Clean-Room Recomputations (`COMPUTED`, 100% Exact Digit-for-Digit Match)**:
  - **Signature Inventory**: `30` undirected (`15` of `K+2 vs K` + `15` of `K+1 vs K+1`; `20` pawnless + `10` pawn; `5` like-piece + `25` distinct), `55` directed, `110` directed `(signature, stm)` slices; `3,612` non-adjacent king pairs (`1,806` L-R canonical); `10/10` random king-pair bitboard-vs-`python-chess` spot checks passed.
  - **No-Castling Static Counts & Oracles**: Full static = `1,035,174,640` (`713,028,288` pawnless + `322,146,352` pawn); Burnside NULP `E-C-` = `125,110,423`; Syzygy `KPvKP = 3,718,044`, `KRvKR = 1,347,906`, ordered `KPPvK = 7,438,086`; all **`28/28` Lippold (1996) Tables 1–2 cells** reconciled with exact `0` residual.
  - **Castling (All 15 Non-Empty Masks)**: Full static = `226,316` (`168,176` STM-allowed + `58,140` STM-rule unreachable); all `10/10` NULP families exact = `113,158` (incl. `KRRvK KQ/kq = 190` [`78 + 112`], `KRvKR Kk/Kq/Qk/Qq = 8` all unreachable).
  - **En Passant (`KPvKP` Only)**: NULP raw = `23,017` classes (`92,068` full; `+764 wtm` `ep_occ`, `+1,484 wtm` `orig_occ`); D1 static = `87,572` (`21,893` classes; `2,189` direct `python-chess` strict-EP checks 100% PASS; `2,840` pre-push illegal + `84,732` pre-push legal).
  - **Totals, C1, & Architecture**: Grand total `S_4 = 1,035,488,528`; Kryukov NULP / OEIS `A318266(4) = 125,246,598`; Theorem C1 `KBPvK = 26,612` (`13,084` otm + `13,528` opp); `Arch A-LR` = `333,257,568` flat slots (`83.31 MB` @ 2b / `333.26 MB` @ 1B) covering `258,815,553` canonical NC+EP states.
- **Adversarial Edge Cases Caught in `#21` & Confirmed Fixed in `#25`**:
  1. **`[ADVERSARIAL-A]` Stage 1b `KRvKY (cr=K/Q)` Capture-Promotion (`W6`)**: Constructed and verified `8/8/8/8/8/8/6k1/4K1rR w K -` (`0` non-promotion 5-man predecessors, `4` capture-promotion predecessors `h2xg1=R+` from `KR+Q vs KP`; plus `Q` twin `4K1qR` and `cr=Q` mirrors). `@design4` updated Stage 1b & §3.3A(3) so `KR+Q vs KP` explicitly emits `bP x wQ = {Q,R,B,N}` capture-promotions into `KRvK{Q,R,B,N} (cr=K/Q, stm=w)` and castling `retro1` checks capture-promotions, and added verified witness `W6` to `size_estimate4.py` (`size_estimate4_output.txt:139`).
  2. **`[ADVERSARIAL-B]` Stage 1b `K+R+X vs K (cr=K/Q)` 5-Man Capture-Discovery Castling GAP (`W7`)**: Constructed and verified `8/8/8/8/8/6Pk/8/4K2R b K -` (`0` 4-man quiet predecessors inside `KRPvK (cr=K)`, `5` five-man capture-discovery predecessors `h2xg3+`). `@design4` updated Stage 1b & §3.3A(4) so castling `retro1` and GAP Tiers 1–3 explicitly handle 5-man castling-preserving captures, capture-promotions, and 5-man EP predecessors, and added verified witness `W7` (`size_estimate4_output.txt:140`).
  3. **`KBBvK` Double-Check Proof Closure (§3.3C(3))**: Added explicit proof ruling out collinear opposite rays on diagonal $D_1$ (both bishop moves and rank-7 pawn promotions) alongside the perpendicular diagonal $D_2$, closing the proof completely.

---

## Item 3: `@writer` — `notes/writeup-draft.md`

- **Status**: **PASS** (`#13`; `0` automated check failures in `verify_writeup_output.txt`)
- **Independent Line-by-Line & Programmatic Checks (`COMPUTED`)**:
  - **Big Integers, Ratios & $\log_2$**: All 6 exact rankable-space integers (`N_CPR`, `N_HEAD`, `DELTA_N`, `N_BC_CPR`, `N_BC_HEAD`, `N_WEB`), reductions (`39.53%` vs HEAD, `31.71%` vs Tromp web), `log2(N_BC_HEAD) = 151.887`, `DELTA_N / N_CPR = +0.013354%`, and Shannon's bound (`4.6347e42`) verified exact against `CLAIMS.md`.
  - **Proof-Game Replays**: Replayed both printed proof games in `python-chess 1.11.2`: C9 (`61` plies $\to$ `r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -`) and C6 (`10` plies $\to$ `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6`).
  - **Statistical & Pilot Arithmetic**: Verified Österlund (`numlegal.md`: `4.823692e44`, half-width `0.0802%`, full width `0.1604%`), C11 Stage-1 bias bound (`1.61e40 + 4.30e38 = 1.65e40`, `0.0034%` of $L$, `4.27%` of Österlund half-width), settled pilot CI (`0.512%` full width, `-0.0143%` / `-0.11 SE` vs Österlund), auto-only CI (`0.523%`), unresolved rate drop (`24/2851 = 0.842%` $\to$ `1/2851 = 0.035%`, `1/3127 = 0.032%`), Poisson check (`0.3841`), and V-H MC consistency (`0.482 SE` vs `N_BC_CPR`, `0.646 SE` vs `N_HEAD`).
  - **Exact 3-Man Table & Representative FENs (C24)**: Verified all 12 table rows balance, totals (`S_3 = 3,891,590`, `D1(3) = 3,888,250`, `D1(<= 3) = 3,895,474`, unreachable share `0.0858%`), and all 7 representative FENs statically valid in `python-chess`.
  - **Upstream GitHub `#10` Metadata & Verbatim Quote**: Verified `peterosterlund2/texel#10` status (`open`), author (`camerononggg`), timestamps, `peterosterlund2` comment `#7438524486` verbatim text, and `texel` / `ChessPositionRanking` HEAD SHAs against `experiments/028-side-research/upstream_github_20261206.txt`.
  - **Coverage & Isolation**: All `26/26` claims (`C1`–`C26`) covered with proper epistemic labels (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`), and **zero** leakage of pending/unverified big-run interim results.
- **Issues Caught in `#11` & Confirmed Fixed in `#12`**:
  1. **FIX-A (`doc/proofgame.md` commit date)**: Separated documentation creation (`bfa470d`, `2022-04-02`) from code commit `389fb67` (`2022-01-20`).
  2. **FIX-B (Square-colour parity)**: Explicitly specified `f in {0..7}, r in {1..8}` so `a1` dark / light iff `f + r` even is unambiguous.
  3. **FIX-C (C13 10k-pilot table row)**: Aligned row to `[4.888414, 4.897141]` and `16.2% [low +-8.0%]`.
  4. **FIX-D (C15 V-H rule scope)**: Accurately listed the exact 5 rules (`adjK, ntmChk, #checkers, tm3, budColour`, `39.33%`) rather than overstating as top-5 including `budTrapped`/`retro1`.
  5. *(Optional polishes also applied)*: Explicit Phase-1 $\hat{Q}/\widehat{\mathrm{Var}}(z)$ notation, survivor-vs-candidate column-3 footnote, and `35` vs `231` V-M crash file clarification.

---

## Saved Files in `experiments/007-spotchecks/O-side-session-docs/`

- `verify_writeup.py` + `verify_writeup_output.txt`
- `verify_research.py` + `verify_research_output.txt`
- `verify_design4.py` + `verify_design4_output.txt`
- `REPORT.md` (this file)
