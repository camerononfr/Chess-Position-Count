# Independent Verification Report V-K2: Exact 3-Man Count `D1(3) = 3,888,250` (`experiments/023-exact-3man-count/` and C20)

- **Verifier**: Independent Verifier V-K2 (clean-room verification; did not read or copy `solve3.cpp` or `build_proofs.py`).
- **Date**: 2026-12-04
- **Overall Verdict**: **PASS — `D1(3) = 3,888,250` (`PROVEN` + `COMPUTED`) IS INDEPENDENTLY VERIFIED WITH ZERO DISCREPANCIES.**
- **Environment**: Windows 11, single-threaded execution; Python venv `D:\tools\venv\Scripts\python.exe -I` (`python-chess 1.11.2`), MinGW `g++ 16.2.0` (`-O2 -std=c++17 -static -Wall -Wextra`, 0 warnings), compiled binary stored out-of-tree at `D:\tools\tmp\vk2\independent_bfs3.exe`.
- **Reproducibility**: Single command `D:\tools\venv\Scripts\python.exe -I experiments/007-spotchecks/L-session5-exact3/run_all.py` compiles and runs all 5 verification stages end-to-end in ~50 s (`run_all_output.txt`).

---

## Summary of Verdicts

| # | Verification Item | Method & Scope | Raw Output Log | Verdict |
|---|---|---|---|---|
| 1 | Replay all **274 proof games** (`proof_games_3man.jsonl`) | Independent `python-chess 1.11.2` replay from standard start position; FIDE legality of all 22,014 plies, exact 4-field `en_passant='legal'`/`xfen` match, kind breakdown (`4/26/228/16`), distinctness | `replay_output.txt` | **PASS** |
| 2a | Independent static enumeration of `S_3` (`3,891,590`) | Clean-room C++ flat-indexed enumeration (`independent_bfs3.cpp`) + `python-chess` castling enumeration across all 15 masks + 50,000 random static-legality checks against `python-chess` | `bfs3_output.txt`, `castling_verify_output.txt`, `audit_output.txt` | **PASS** |
| 2b | Independent forward BFS (`D1(3) = 3,888,250`) | Clean-room C++ 4-man castling BFS + 3-man no-castling BFS (Pass 1: `3,887,812`; Pass 2: `3,888,056`; castling: `194`; total `3,888,250`), plus **direct `python-chess` 4-man BFS** constructing & replaying **all 194/194 full FIDE-legal castling proof games from the start position** | `bfs3_output.txt`, `castling_verify_output.txt` | **PASS** |
| 2c | Exhaustive `python-chess` verification of all **3,112** unreachable no-castling positions (`U_nc`) | **Zero-filter** brute force (all empty squares `0..63`, all 5 capture types `Q/R/B/N/P`, quiet/capture promotions, en passant, castling, under pure static validity) + 9 move-type positive controls + 244 GAP positive test -> **3,100** with 0 valid 1-ply predecessors; **12** with 5 each (`60` boards `Y`), all **60/60** having **0** valid 2nd-ply predecessors `Z` under relaxed post-condition | `unreachable_3112_output.txt` | **PASS** |
| 2d | Exhaustive `python-chess` verification of all **228** unreachable castling-right positions | Zero-filter brute force across all 64 squares, all captures, promotions, and all 16 castling masks -> **0** valid 1-ply predecessors for all 228 | `castling_verify_output.txt` | **PASS** |
| 2e | Exact cell-by-cell reconciliation with `023` README table, `023` position sets, and C20 (`3,888,594`) | Programmatic check of all 100 no-castling table cells + castling rows + grand totals + exact set identity with `retro1_unreachable.txt` (`3,100`) and `gap_positions.txt` (`256 = 244 + 12`) + C20 delta (`344 = 252 + 80 + 12`) | `audit_output.txt` | **PASS** |
| 3 | Adversarial move-gen & universe completeness audit | Exact non-capture legal move set comparison on **20,000** random 3-man states (**195,416** transitions, 0 mismatches); exhaustive 3-man EP check (**54,224** candidate KPK+ep boards -> 0 legal EP); multi-bit castling check across all 15 masks -> 0 multi-bit valid boards | `audit_output.txt`, `castling_verify_output.txt`, `movegen_audit_20k.tsv.gz` | **PASS** |

---

## Detailed Findings

### 1. Proof Game Replays (`verify_proof_games.py` -> `replay_output.txt`) — **PASS** (`COMPUTED`)
- Replayed all **274 / 274** JSONL records from `chess.Board()` (standard initial position) in `python-chess 1.11.2`.
- Every move across all **22,014 plies** (min 58, max 188) is FIDE-legal (`mv in board.legal_moves`), every `len(uci) == plies`, every final board passes `board.is_valid()`, and every final 4-field FEN (`board.fen(en_passant='legal')` == `board.fen(en_passant='xfen')`) matches the claimed FEN byte-for-byte.
- Kind counts match exactly: `castling_seed = 4` (each 4 pieces with 1 castling right), `nc_seed = 26`, `gap_direct = 228`, `gap_kpk_otm1 = 16` (each 3 pieces, castling `-`, ep `-`).
- All **274** target FENs and tags are pairwise distinct.
- Only our independently replayed target FENs (`verified_seeds.json` / `verified_seeds.tsv`) were fed into Step 2.

### 2. Clean-Room Independent Static Enumeration & Forward BFS (`independent_bfs3.cpp` -> `bfs3_output.txt`) — **PASS** (`COMPUTED`)
Built from scratch without reading `solve3.cpp`, using a flat bijective array of `2 × 5 × 2 × 64³ = 5,242,880` slots for no-castling 3-man states (`(owner, ptype, stm, wk, bk, psq)`), explicit coordinate-step attack checks, and separate 4-man castling BFS + 3-man no-castling BFS:

- **Static `S_3` counts** (100% match with C20 and `023` README):
  - No-castling (`3,891,168`): per colour `KQ = 144,508 / 223,944`, `KR = 175,168 / 223,944`, `KB = 193,284 / 223,944`, `KN = 205,496 / 223,944`, `KP = 163,328 / 168,024` (`otm / opp`).
  - Castling (`422`): `K = 49 / 57`, `Q = 48 / 57`, `k = 49 / 57`, `q = 48 / 57` (`97 / 114 = 211` per colour).
  - Grand total `|S_3| = 3,891,590`.
- **4-man Castling BFS** (from the 4 verified `castling_seed` games, holding `K` and `R` fixed and following legal `opp_K × own_Q` captures):
  - Visited `4,872` (`K`), `4,769` (`Q`), `4,872` (`k`), `4,769` (`q`) 4-man states -> reached **all `194 / 194`** owner-to-move 3-man castling positions (`49 + 48 + 49 + 48`), emitting **188** legal `O-O`/`O-O-O` landings into no-castling `S_3`.
- **No-Castling 3-man Forward BFS**:
  - **Pass 1** (`26 nc_seed` + castling landings only): reached **`3,887,812`**, unreached **`3,356`** (`= 3,100 + 256`), exactly reproducing `023`'s intermediate split.
  - **Pass 2** (`26 nc_seed` + `244 gap` + castling landings): reached **`3,888,056`** (`+244` over Pass 1), leaving exact complement `|U_nc| = 3,112` (`unreached_nc_3112.txt`).
  - **Grand total reached `D1(3)`**: `3,888,056 + 194 =` **`3,888,250`** (`1,763,670 otm / 2,124,580 opp`). Together with `D1(2) = 7,224`, positions with `<= 3` men total `3,895,474`.

### 3. Direct `python-chess` Verification of All 422 Castling Positions (`verify_castling_python_chess.py` -> `castling_verify_output.txt`) — **PASS** (`PROVEN` + `COMPUTED`)
- Tested all **15** non-empty 4-bit castling masks (`K, Q, k, q` subsets) in `python-chess` (`board.is_valid()`): exact count = **`422`** (`194 otm + 228 opp`), occurring strictly on single-bit masks `{K: 106, Q: 105, k: 106, q: 105}` (0 multi-bit masks, 0 non-rook castling boards), matching the C++ solver's sets `194/194` and `228/228`.
- Re-ran the 4-man castling BFS **directly using `python-chess` `board.legal_moves`** (exact same 4-man state counts: `4,872 / 4,769 / 4,872 / 4,769`), extracted explicit move suffixes for **every single one of the 194 reachable castling positions**, and replayed **all 194 / 194 full FIDE-legal proof games from the standard starting position** (max 103 plies). Confirmed exact **188** `O-O`/`O-O-O` landings into no-castling `S_3`.
- Ran exhaustive brute-force 1-ply predecessor search in `python-chess` (all 64 empty squares, all captures `Q/R/B/N/P`, promotions, and all 16 castling masks under pure static validity) on all **228 / 228** opponent-to-move castling positions -> **0 predecessors found**.

### 4. Exhaustive Zero-Filter `python-chess` Verification of All 3,112 Unreachable No-Castling Positions (`verify_unreachable_3112.py` -> `unreachable_3112_output.txt`) — **PASS** (`PROVEN` + `COMPUTED`)
- **Positive controls (all PASS)**: Verified that `enumerate_1ply_predecessors_zero_filter` explicitly finds valid predecessors for every single FIDE move type (`quiet`, `cap_q`, `cap_r`, `cap_b`, `cap_n`, `cap_p`, `prom_quiet`, `prom_cap_q/r/b/n` for both White & Black, `ep_capture` for both White & Black, `castle_O-O`, `castle_O-O-O`, `castle_o-o`, `castle_o-o-o`), and confirmed all **244 / 244** reachable GAP positions (`pass2_newly_reached.txt`) have `>= 4` valid 1-ply predecessors.
- **Exhaustive 1-ply check (zero geometric filter — tries every empty square `0..63`!)**:
  - Uses `pure_static_valid()` (checking standard static validity while deliberately ignoring `python-chess`'s `STATUS_TOO_MANY_CHECKERS` and `STATUS_IMPOSSIBLE_CHECK` flags, so it is strictly more permissive than `board.is_valid()`).
  - Across all **3,112** positions in `U_nc`:
    - **Exactly `3,100`** have **ZERO** valid 1-ply predecessors in `python-chess`:
      - `1,552` home-rank pawn checks (`776 × 2`),
      - `1,196` non-promotion corner bishop checks (`598 × 2`),
      - `252` non-promotion edge-blocked bishop checks (`126 × 2`),
      - `12` corner rook checks (`6 × 2`),
      - `8` owner-king corner retro-stalemates (`4 × 2`),
      - `80` opponent-king corner retro-stalemates (`32 KBK + 32 KNK + 16 KPK`).
    - **Exactly `12`** (6 White KBK + 6 Black KBK, all `otm`) have valid 1-ply predecessors: **5 each** (`1 quiet + 4 captures of Q/R/B/N` by the opponent king stepping into the corner), yielding **60** 1-ply predecessor boards `Y`.
- **Exhaustive 2-ply check (zero geometric filter + relaxed post-condition)**:
  - For **all `60 / 60`** 1-ply predecessor boards `Y` (all 60 also pass strict `board.is_valid()`), ran zero-filter all-64-empty-squares 2nd-ply predecessor enumeration testing all 3-man, 4-man, and 5-man boards `Z` (quiet, captures `Q/R/B/N/P`, quiet/capture promotions, en passant, castling) under the relaxed post-condition requiring only `piece_map()` and `turn` to match `Y` (ignoring `castling_rights` and `ep_square` on `Z -> Y`, which is strictly more permissive than D1).
  - Result: **0 valid 2nd-ply predecessors `Z` across all 60 boards `Y`**.
  - Mathematical sanity check: in every board `Y`, the owner's bishop sits on a non-promotion edge square (`b1, g1, a2, h2, a7, h7` for White; `b8, g8, a7, h7, a2, h2` for Black) giving an adjacent diagonal check to the opponent king while both diagonal neighbours of the bishop are occupied by the two kings — so no bishop origin square, no promotion square, and no discovered-check interposition square can exist.

### 5. Adversarial Sanity Checks, Table Verification & C20 Reconciliation (`audit_movegen_and_tables.py` -> `audit_output.txt`) — **PASS** (`PROVEN` + `COMPUTED`)
1. **Move-generator equivalence audit**: Exported **20,000** random statically legal 3-man states (`movegen_audit_20k.tsv.gz`, SHA-256 `5906b646ab74e972b0e521bc9f9516416c3c3fec0c971f0f7eeba727a5fa8ab7`) with their full outgoing non-capture move sets from our clean-room C++ solver and compared against `python-chess` `legal_moves` (excluding captures): **0 mismatches across 20,000 states and 195,416 transitions** (`109,482` king quiet, `83,241` piece quiet, `1,360` pawn single push, `1,068` quiet promotion, `265` pawn double push).
2. **Static legality equivalence audit**: Sampled **50,000** random 3-man placements (including overlaps, adjacent kings, backrank pawns, opposite-side checks) and confirmed **50,000 / 50,000** exact agreement (`37,065` valid) with `python-chess` `board.is_valid()`.
3. **Universe `S_3` completeness edge cases (`PROVEN` + `COMPUTED`)**:
   - *Multiple castling rights?* Impossible (`>= 2` unmoved rooks + `2` kings `>= 4` men); confirmed exhaustively across all 15 non-empty castling masks in `python-chess`.
   - *3-man en passant right?* Impossible under D1 (`>= 1` White pawn + `>= 1` Black pawn + `2` kings `>= 4` men); additionally tested all **54,224** candidate 3-man KPK boards with a rank-3/rank-6 `ep_square` in `python-chess` -> **0** have `has_legal_en_passant() == True`.
   - *Missed 4-man en passant/castling/capture/promotion entry into `U_nc`?* Exhaustively ruled out on all `3,112` positions in `U_nc` by the zero-filter `python-chess` predecessor search in Step 4.
4. **Per-class table & C20 reconciliation**:
   - Every single cell of the `experiments/023-exact-3man-count/README.md` partition table (all 10 no-castling rows = 100 cells, both castling rows, subtotals, and grand total `3,891,590 = 3,888,250 + 3,328 + 12`) matches our independent computation **100% exactly**.
   - C20 reconciliation confirmed exactly:
     - C20 static no-castling (`3,891,168`) − C20 known unreachable (`1,552 + 1,196 + 12 + 8 = 2,768`) + castling (`194`) = **`3,888,594`**.
     - Newly discovered unreachable in 023 (`252` edge-blocked bishop checks + `80` opponent-king corner retro-stalemates + `12` 2-ply KBK) = **`344`**.
     - `3,888,594 - 344 =` **`3,888,250`**.
5. **Post-hoc exact set-identity check against `023` saved lists**:
   - Our independently computed `3,100` 1-ply unreachable set == `experiments/023-exact-3man-count/retro1_unreachable.txt` (**3,100 / 3,100** exact set identity).
   - Our independently computed `(12 2-ply unreachable) ∪ (244 Pass-2 newly reached)` == `experiments/023-exact-3man-count/gap_positions.txt` (**256 / 256** exact set identity, disjoint union).

---

## Saved Verification Files (`experiments/007-spotchecks/L-session5-exact3/`)
- Scripts: `run_all.py`, `verify_proof_games.py`, `independent_bfs3.cpp`, `verify_castling_python_chess.py`, `verify_unreachable_3112.py`, `audit_movegen_and_tables.py`
- Raw logs: `run_all_output.txt`, `replay_output.txt`, `bfs3_output.txt`, `castling_verify_output.txt`, `unreachable_3112_output.txt`, `audit_output.txt`
- Data artifacts: `verified_seeds.json`, `verified_seeds.tsv`, `reached_castling_194.txt`, `unreached_castling_228.txt`, `unreached_nc_3112.txt`, `pass2_newly_reached.txt`, `movegen_audit_20k.tsv.gz` (SHA-256 `5906b646ab74e972b0e521bc9f9516416c3c3fec0c971f0f7eeba727a5fa8ab7`)
- Out-of-tree binary: `D:\tools\tmp\vk2\independent_bfs3.exe`
