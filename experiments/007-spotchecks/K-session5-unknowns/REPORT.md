# Independent Verification Report V-K1 (Session 5, Task 2: `experiments/022-pilot-unknowns/`)

**Verifier**: Independent Verifier V-K1 (clean-room scripts; did not author `experiments/022-pilot-unknowns/`).  
**Environment**: `D:\tools\venv\Scripts\python.exe -I` (`python-chess 1.11.2`), `D:\tools\builds\texel-patched\texelutil.exe` (MinGW `D:\tools\winlibs\mingw64\bin`).  
**Artifacts**: All scripts and raw logs saved under `experiments/007-spotchecks/K-session5-unknowns/`.

## Summary Verdicts

| Item | Scope | Verdict | Notes |
|---|---|---|---|
| **1** | 23 newly settled LEGAL pilot positions & NFI root cause | **PASS** | 23/23 replays strict FIDE-legal & exact 4-field FEN match; 3/3 Stage-1 NFI A/B + #14 Stage-2 A/B confirm root cause. |
| **2** | Position #13 illegality (`pos13_illegality_proof.md` + clean-room solver) | **PROVEN ILLEGAL** *(written proof has 1 fixable gap in Subcase B4 + 1 wording slip in Claim 4.1)* | Clean-room chronological DFS + discrete `(g,h)` BFS confirms **0** legal histories with `bh3` (40,553 without). Written proof needs a 1-line fix on Subcase B4 (use `S''={b,c,d,h}`, not `S'={b,c,d}`) and a 1-line clarification in Claim 4.1. |
| **3** | Settled `10^7` pilot estimate & `9e8` projections (`reestimate_pilot_output.txt`) | **PASS** *(2 minor text/rounding slips)* | 39/40 lines match exact `Fraction` recomputation digit-for-digit; line 25 hardcoded `2.97x` (exact: `2.98x`, `2.9840`); `README.md:55` Poisson `p=0.39` (exact: `0.3841` -> `0.38`). |
| **4** | `D:\tools\src\texel-patched` unchanged & C10 witness fallback replay | **PASS** | Source & exe untouched since Session 2b (`2026-12-03`), 203/203 diff lines match `texel_session2b_v3.patch`; 103-ply C10 fallback game replays cleanly to exact target (`exf7#`). |

---

## Item 1: 23 Newly Settled LEGAL Pilot Positions & NFI Root Cause — **PASS**

- **Script / log**: `verify_item1_replays_and_nfi.py` -> `item1_output.txt` (+ `spot_pos{01,14,24}_*`).
- **Proof-game replays (`COMPUTED`)**:
  - Parsed all 24 lines of `experiments/017-pilot-1e7/results/unknown24.txt` (24 distinct 4-field FENs) and `experiments/022-pilot-unknowns/pass1_summary.txt`.
  - Cross-checked every single legal line in `pass1_summary.txt` byte-for-byte against the raw final iteration file in `experiments/022-pilot-unknowns/pass1_no_nfi/pos*_iter*` (23/23 match).
  - Replayed all 23 proof games from the standard starting position in `python-chess 1.11.2` checking `mv in board.legal_moves` on every ply: **23/23 PASS**, exact 4-field FEN match under both `board.fen(en_passant='legal')` and `en_passant='xfen'`.
  - All 23 positions are distinct and match 23/24 lines of `unknown24.txt`, leaving solely Position #13 (`4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -`).
  - All 23 positions have side to move in check (`in_check=True`) and a capture as the final proof-game move (`last_cap=True`).
- **Direct `texelutil` NFI root-cause spot-checks (`COMPUTED`)**:
  - Ran `D:\tools\builds\texel-patched\texelutil.exe -j 1 proofgame -f` with `TEXEL_PATCH_EP=1`, toggling `TEXEL_PATCH_NFI=1` vs unset, on #1 (`men=27, total_caps=5`), #14 (`men=27, total_caps=5, m_cpr=3`), and #24 (`men=25, total_caps=7`):
    - `texelutil revmoves`: **40/40**, **40/40**, and **25/25** reverse moves are captures (`0` quiet reverse moves on all three).
    - `NFI=1`: `extKernel` consumes **5/5**, **5/5**, **7/7** captures (0 spare captures left).
    - `NFI=unset`: `extKernel` consumes **4/5**, **4/5**, **6/7** captures (1 capture unmade before `ProofKernel`).
  - Direct Stage 2 (`proofgame -f -o`) A/B on Position #14:
    - `NFI=1`: runs 20 iterations -> `unknown` (`fail: info: No possible last move, all moves rejected,`).
    - `NFI=unset`: solves in 3 iterations -> `legal`, independently replayed OK in `python-chess`.

---

## Item 2: Position #13 Illegality Audit & Independent Clean-Room Solver — **PROVEN ILLEGAL** *(with 1 fixable gap in written proof)*

Target FEN: `4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1`.

### 2A. Line-by-Line Adversarial Audit of `experiments/022-pilot-unknowns/pos13_illegality_proof.md`

- **Section 1 (Material, square colours, promotion & capture accounting)**: **SOUND**.
  - Verified independently in `python-chess` (`item2_solver_output.txt`): White 15 men (`c_B = 1`), `3 Q, 2 R, 2 B` (`e4` light, `d6` dark), `3 N, 4 P` -> `W >= 3`, `W + q_w = 4` -> `q_w <= 1`. Black 13 men (`c_W = 3`), `2 q, 1 r, 3 b` (`g8` light, `h3` light, `e7` dark), `1 n, 5 p` -> `B >= 2`, `B + q_b = 3` -> `q_b <= 1`.
- **Section 2 (Unmoved pawns & `t_B < t_{g4}`)**: **SOUND**.
  - `Pg2`, `pa7`, `pd7` are permanently fixed on plies `0..T`.
  - `bh3` cannot start on `h3`, cannot promote on `h3` (rank 1 only), cannot arrive from `f1` or `g2` (SW diagonal permanently blocked by `Pg2`), and cannot promote on `h1` and exit (trapped by `Pg2`). Its last entry onto `h3` at ply `t_B` must pass through or start on `g4`, so `g4` is empty immediately after `t_B`; since `pg4` enters `g4` once and remains on `g4` until `T`, `t_B < t_{g4}`.
- **Section 3 (Local opposing-file potential `O_S(t)`)**: **SOUND**.
  - Checked all 8 FIDE move classes (including single/double pushes, push-promotions, capture-promotions, normal pawn-takes-pawn, and en passant): $\Delta_S(m) \le [\text{capturer pawn on } S \text{ before } m] + [\text{victim pawn on } S \text{ before } m]$ holds strictly. Goal values `O_{bcde}(T) = 0`, `O_{bcd}(T) = 0`, `O_{bcdh}(T) = 0` verified.
- **Claim 4.1 (line 65) — MINOR WORDING SLIP**:
  - Line 65 states: *"Under (iii), `h7` passes through `h3` at some ply `t_{h3}`. ... Because `h2` starts on `h2` (below `h3`) and pawns on the same file cannot pass each other, `h2` must vacate the `h`-file at some ply `t_{h2} < t_{h3}`."*
  - If `t_{h3}` denotes the ply `h7` *enters* `h3`, "`h2` starts on `h2` (below `h3`)" alone does **not** forbid `h7` entering `h3` while `h2` still sits on `h2` (and `h2` then playing `h2xg3` before `h7` plays `h3-h2`).
  - **Fix (1 line)**: Either define `t_{h3}` explicitly as the ply `h7` *leaves* `h3` (`h3 -> h2`, since `h3xg2` is impossible against unmoved `Pg2`), giving `t_{h2} < t_{h3->h2} < t_B`; or deduce `r = 5` first (since `g7` ends on `g4` and stays below `h2` on `g`, `h2` must land on `g5` via `h4xg5`, so `h2` was on `h4` above `h3` and vacated `h4` before `h7` even reached `h4` or `h3`).
- **Case A (lines 71–79)**: **SOUND** (in fact `Delta_{bcde} <= 2 < 4` holds unconditionally even without the line 76 check, since Black's `h -> g` capture has both endpoints outside `{b,c,d,e}`, White's capture of `g7` on `g` has both endpoints outside `{b,c,d,e}` and spends `q_b = 1`, leaving at most 2 White captures of non-pawns).
- **Case B (lines 81–101) — GENUINE GAP IN SUBCASE B4 (lines 88–89), EASILY FIXED**:
  - Line 88 states `Subcase B4: Pg5 or Pf5 comes from {a..d} -> needs >= 2 caps (d->e->f or more) PLUS f->g = 3 White caps!` without showing a contradiction, and line 89 claims *"Thus the only subcase with any captures left for `{b, c, d}` is B1"*.
  - **Why this is a gap on `S' = {b, c, d}`**: In B4 (`d2 -> Pf5` via `d->e->f` + `f2 -> Pg5` via `f->g`, OR `d2 -> Pg5` via `d->e->f->g` + `f2 -> Pf5`), White's capture `d -> e` has capturer on `d in {b, c, d}` (`+1` to `Delta_{bcd}`), and Black's `c_B = 1` capture (e.g., `c7xb` taking `b2`) contributes `+2`, constructively achieving **`Delta_{bcd} = 3` (`O_{bcd}: 3 -> 0`)** (`verify_item2_controls.py` -> `item2_controls_output.txt`, Section 2). So `S' = {b, c, d}` does **not** refute B4!
  - **Fix (1 line)**: Apply `S'' = {b, c, d, h}` (`O_{bcdh}: 4 -> 0`) directly to B4. White's 3 captures `{d->e, e->f, f->g}` contribute at most `1 + 0 + 0 = 1` to `Delta_{bcdh}` (since `e, f, g notin S''`), and Black's 1 capture contributes at most `2`, giving `Delta_{bcdh} <= 1 + 2 = 3 < 4`. Contradiction!
  - Subcases B1, B2, B3 are **SOUND** (and note B1's `S''` argument doesn't even need lines 98–100: because `h` has unique neighbor `g notin S''`, *any* capture touching `h` lowers `O_{bcdh}` by at most `1`, forcing `Delta_{bcdh} <= 0 + 0 + 1 + 2 = 3 < 4`).
- **Case C (lines 103–108)**: **SOUND**. Note Subcase C1 validly allows the possibility that `h2 -> g5` itself captures `h7` on `g5` (still spending `c_B = 1`, `h2 -> g5`, and `q_b = 1` outside `{b,c,d,e}`, leaving `Delta_{bcde} <= 2 < 4`), and Subcase C2 validly handles en passant capture of `h7` on `h` (still distinct from `h2 -> g5` and outside `{b,c,d,e}`, giving `Delta_{bcde} <= 3 < 4`).

### 2B. Completely Independent Clean-Room Solver (`COMPUTED`)

- **Scripts / logs**: `verify_item2_pos13_solver.py` -> `item2_solver_output.txt`; `verify_item2_controls.py` -> `item2_controls_output.txt`.
- **Method (distinct from `prove_pos13_exact.py`)**:
  1. Chronological state-space DFS tracking exact bottom-to-top pawn identity lists on all 8 files over all ordered sequences of captures (`c_W = 3, c_B = 1`: normal pawn-takes-piece, pawn-takes-pawn including en passant, capture-promotions including around unmoved pawns, piece-takes-pawn, unused piece-takes-piece) and interleaved push-promotions (canonicalized consecutively without loss). Only sound invariants used (`w_cnt, b_cnt, q_w <= 1, q_b <= 1`, exact local `O_{bcdeh}` drop bound).
  2. For every surviving chronological sequence, an exact discrete-square 2-file `(g, h)` BFS simulating single/double pushes, normal & en passant captures, promotions, and permanent `bh3` placement on `h3` at any step when `h3` and `g4` are empty.
- **Results**:
  - Visited **7,831,887** nodes (323,365 dead states memoized, 18.24 s).
  - **40,553** chronological event sequences reach the goal pawn stacks (projecting onto **17** distinct static pawn-path configurations — strictly tighter than `prove_pos13_exact.py`'s 42, 25 of which ignore non-passing of `e2`/`e7` before capture-promotion `e7xd8`/`e7xf8`).
  - **40,553 / 40,553 (100%)** have the unique `(g, h)` signature `pg4 = g7` (0 caps), `Pg5 = h2` (1 cap `hxg`), `h7` push-promotes on `h1` (0 caps) — matching Configuration (*).
  - Exact discrete-square `(g, h)` BFS: **40,553 / 40,553** feasible **without** `bh3`, **0 / 40,553** feasible **with** `bh3`.
  - **4/4 BFS positive controls passed** (`item2_controls_output.txt`: disabling `bh3`, allowing `bh3` via unblocked `g2`/`g4`, moving `pg4` to `g3`, and moving `Pg5` to `g3` all return `reachable=True`).
- **Final Verdict on Position #13**: **PROVEN ILLEGAL** (theorem holds unconditionally; apply the 1-line Subcase B4 fix and Claim 4.1 clarification to `pos13_illegality_proof.md`).

---

## Item 3: Independent Recomputation of Settled `10^7` Pilot Estimate & `9e8` Projection — **PASS** *(minor text slips)*

- **Script / log**: `verify_item3_estimate_and_proj.py` -> `item3_output.txt`.
- **Direct raw data audit (`COMPUTED`)**:
  - Loaded 100 chunk files `D:\tools\runs\pilot1e7\s1\c*.done.json`: `n = 10,000,000`, candidates = `564,026`.
  - Exact rational sums: `A1(cpr) = 66327641/120`, `A2(cpr) = 7885162333/14400`, `A1(full) = 22109087/40`, `A2(full) = 7885095533/14400`.
  - `D:\tools\runs\pilot1e7\s2\selected.tsv`: `2,851` rows = `2,827` in `results/replay.tsv` (`0` non-OK, `0` overlap with the 23 new) + `23` newly verified legal + `1` Position #13 (`chunk=91, draw=89014`, **`m_cpr = 3, m_full = 3`**).
- **Exact `fractions.Fraction` Horvitz-Thompson comparison vs `experiments/022-pilot-unknowns/reestimate_pilot_output.txt`**:
  - **Fully settled** (`2,850` legal, `1` illegal, `0` unknown):
    - `m_cpr + B_omit`: `L = 4.823004e+44`, `SE = 6.3016e+41` (`p1 = 6.275e+41`, `p2 = 5.803e+40`), `CI95 = [4.810653e+44, 4.835355e+44]` (width `0.5122%`, `+-0.2561%`), `-0.0143% (-0.11 SE)` from Österlund. **EXACT MATCH**.
    - `m_full + B_total`: `L = 4.822992e+44`, `iv = [4.810641e+44, 4.835342e+44]`. **EXACT MATCH**.
  - **Automatic-only** (`2,850` legal, `0` illegal, `1` unknown):
    - `m_cpr + B_omit`: `low = 4.823004e+44`, `high = 4.823586e+44` (`SE = 6.2749e+41`), `iv = [4.810653e+44, 4.835884e+44]` (width `0.5231%`, `+-0.2616%`). **EXACT MATCH**.
    - `m_full + B_total`: `L_low = 4.822992e+44`, `L_high = 4.823573e+44`, `iv = [4.810641e+44, 4.835872e+44]`. **EXACT MATCH**.
  - **`9e8` projection table (`pi = 0.0005, 0.001, 0.002`)**:
    - Every computed number in all 9 table rows (`E[n_s2]`, `s2_days`, `E[hard]`, `if settled`, `if left unknown`, all ratios) matches digit-for-digit (`39 / 40` lines of `reestimate_pilot_output.txt` identical).
    - **Minor discrepancy (line 25 of `reestimate_pilot_output.txt`)**: prints `Phase 1 only (9e8 draws): +- 0.0269% (2.97x narrower than Osterlund)` because `reestimate_pilot.py:157` hardcoded `"2.97x"`; the exact computed ratio is `0.08020575 / 0.02687864 = 2.9840x` (**`2.98x`**, agreeing with C22).
    - **Minor rounding note (`README.md:55`)**: states `Poisson p = 0.39` for `1/2851` under Österlund's `17/100,000` rate; exact `lambda = 0.48467`, `P(X >= 1) = 0.3841` (both Poisson and binomial round to `0.38`, not `0.39`).
    - Confirmed `0.195%` is the exact two-sided 95% Clopper-Pearson upper bound (`alpha/2 = 0.025 -> 0.001953`; one-sided 95% is `0.001663`), and `SE_B_OMIT` adds `< 0.01%` to relative SE at `9e8` draws.

---

## Item 4: `D:\tools\src\texel-patched` Unchanged & C10 Witness Fallback Replay — **PASS**

- **Script / log**: `verify_item4_texel_and_c10.py` -> `item4_output.txt`.
- **Source & binary integrity (`COMPUTED`)**:
  - Newest file in `D:\tools\src\texel-patched`: `lib\texelutillib\pg\proofkernel.cpp`, mtime `2026-12-03T22:43:02` (Session 2b).
  - `D:\tools\builds\texel-patched\texelutil.exe`: size `8,795,485` bytes, mtime `2026-12-03T22:47:15` (Session 2b), SHA-256 `462c48c896e792bdf5f61f8ebcb2a578178c18c26913e3ab7ba746dc3b069a02`.
  - Relative to `external/texel`: 0 extra files, 0 deleted files, exactly 4 modified files (`proofgame.cpp`, `proofgamefilter.cpp`, `proofkernel.cpp`, `proofkernel.hpp`). All `203` `+/-` diff lines match `experiments/008-texel-false-rejections/texel_session2b_v3.patch` identically (`exact_match=True`).
- **C10 witness fallback replay (`COMPUTED`)**:
  - Target (`c10_witness_direct_in.txt`): `r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -`.
  - Direct Stage 2 (`c10_witness_direct_iter01`): confirmed `illegal: No proof kernel forced: wxLB`.
  - Independent `texelutil revmoves`: 5 reverse moves (`e6f7 captP: Q, R, B, N, P`); `rev[03]` is `e6f7 captP: N`, yielding predecessor `r1NqkbNr/R1pppnpp/1p2PPP1/5P2/8/8/3P2RP/4K2b w kq -`.
  - Independently replayed `c10_witness_rev03_iter02` (102 plies) in `python-chess`: every move strictly FIDE-legal, reaching exact predecessor FEN; appending `exf7#` (capturing `n` on `f7`, `is_checkmate=True`) gives a strictly FIDE-legal **103-ply** proof game reaching the exact C10 witness FEN4.

---

## Post-Fix Verification Addendum

All four requested corrections were independently re-checked after application:

1. **`pos13_illegality_proof.md` Claim 4.1 (lines 64–67)**: Verified — `t_{h3->h2}` is now explicitly defined as the ply `h7` steps `h3 -> h2`, cleanly yielding `t_{g4} < t_{h2} < t_{h3->h2} < t_B < t_{g4}`. **PASS**.
2. **`pos13_illegality_proof.md` Subcase B4 (lines 88–91)**: Verified — Subcase B4 now applies `S'' = {b, c, d, h}` (`O_{bcdh}: 4 -> 0`) directly, giving `Delta_{bcdh} <= 1 + 0 + 0 + 2 = 3 < 4`, and line 91 transitions cleanly to Subcase B1. Written proof is now completely airtight end-to-end. **PASS**.
3. **`reestimate_pilot_output.txt` (line 25)**: Re-ran `verify_item3_estimate_and_proj.py` -> saved raw log `item3_postfix_output.txt`: **ALL 40 / 40 lines match exact `fractions.Fraction` recomputation digit-for-digit** (`2.98x narrower than Osterlund`). **PASS**.
4. **`experiments/022-pilot-unknowns/README.md` (line 55)**: Verified updated to `exact Poisson P(X >= 1 | lambda = 0.4847) = 0.384, i.e. p = 0.38`. **PASS**.

**Final Post-Fix Overall Verdict**: **ALL 4 ITEMS PASS CLEANLY** (`Item 1: PASS`, `Item 2: PROVEN ILLEGAL / PASS`, `Item 3: PASS`, `Item 4: PASS`).
