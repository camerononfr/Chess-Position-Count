# Experiment 023: Exact Count of Reachable 3-Man Chess Positions, D1(3) (Session 5, Task 3)

## Main Result (`PROVEN` + `COMPUTED`)
Under project definition D1 (`DECISIONS.md`: piece placement + side to move + historical castling rights + strictly legal en passant right, reachable by a legal FIDE game from the standard starting position):

- **Exact `D1(3)` = `3,888,250`** reachable 3-man chess positions.
- Together with `D1(2) = 7,224` (`3,612 × 2`, `notes/tablebase-counts.md`), the exact number of D1-reachable chess positions with **at most 3 men** is **`3,895,474`**.

This tightens Session 4's upper bound (`D1(3) <= 3,888,594`, C20) by **344 positions** — discovering **344 previously missed unreachable 3-man positions** (`252` edge-blocked bishop checks, `80` opponent-king corner retro-stalemates across KBK/KNK/KPK, and `12` genuine **2-ply** retro-unreachable KBK positions) — and supplies complete constructive reachability certificates for every single one of the `3,888,250` reachable positions (zero gap!).

## Complete Partition of the 3-Man Statically Legal Universe (`S_3`)

En passant is impossible with 3 men (requires >= 2 pawns + 2 kings = 4 men). Every reachable 3-man position lies in the statically legal universe `S_3` (`3,891,590` positions = `3,891,168` no-castling + `422` with one castling right):

| Material class | Castling | Static (otm / opp) | Static total | 1-ply unreach (otm / opp) | 2-ply unreach (otm / opp) | **Exact D1(3) reachable (otm / opp)** | **Reachable total** |
|---|---|---:|---:|---:|---:|---:|---:|
| KQ (W) vs K | `-` | 144,508 / 223,944 | 368,452 | 0 / 0 | 0 / 0 | 144,508 / 223,944 | 368,452 |
| KQ (B) vs K | `-` | 144,508 / 223,944 | 368,452 | 0 / 0 | 0 / 0 | 144,508 / 223,944 | 368,452 |
| KR (W) vs K | `-` | 175,168 / 223,944 | 399,112 | 0 / 6 | 0 / 0 | 175,168 / 223,938 | 399,106 |
| KR (B) vs K | `-` | 175,168 / 223,944 | 399,112 | 0 / 6 | 0 / 0 | 175,168 / 223,938 | 399,106 |
| KB (W) vs K | `-` | 193,284 / 223,944 | 417,228 | 16 / 724 | 6 / 0 | 193,262 / 223,220 | 416,482 |
| KB (B) vs K | `-` | 193,284 / 223,944 | 417,228 | 16 / 724 | 6 / 0 | 193,262 / 223,220 | 416,482 |
| KN (W) vs K | `-` | 205,496 / 223,944 | 429,440 | 16 / 0 | 0 / 0 | 205,480 / 223,944 | 429,424 |
| KN (B) vs K | `-` | 205,496 / 223,944 | 429,440 | 16 / 0 | 0 / 0 | 205,480 / 223,944 | 429,424 |
| KP (W) vs K | `-` | 163,328 / 168,024 | 331,352 | 8 / 780 | 0 / 0 | 163,320 / 167,244 | 330,564 |
| KP (B) vs K | `-` | 163,328 / 168,024 | 331,352 | 8 / 780 | 0 / 0 | 163,320 / 167,244 | 330,564 |
| **Subtotal no-castling** | `-` | 1,763,568 / 2,127,600 | **3,891,168** | 80 / 3,020 (`3,100`) | 12 / 0 (`12`) | 1,763,476 / 2,124,580 | **3,888,056** |
| KR (W) vs K | `K` or `Q` | 97 / 114 | 211 | 0 / 114 | 0 / 0 | 97 / 0 | 97 |
| KR (B) vs K | `k` or `q` | 97 / 114 | 211 | 0 / 114 | 0 / 0 | 97 / 0 | 97 |
| **Grand Total (`S_3`)** | all | 1,763,762 / 2,127,828 | **3,891,590** | 80 / 3,248 (`3,328`) | 12 / 0 (`12`) | **1,763,670 / 2,124,580** | **3,888,250** |

*(Here `otm` = owner of the non-king piece is to move; `opp` = opponent is to move. Note `3,888,056 + 3,100 + 12 = 3,891,168` and `194 + 228 = 422`; every statically legal 3-man position receives exactly one certificate.)*

## Complete Taxonomy of All 3,340 Unreachable 3-Man Positions

1. **Castling-right opponent-to-move (`228` = `114 × 2`, 1-ply unreachable)**: the rook-owner just moved, yet both its king and rook remain unmoved on home squares and it has no third piece (`notes/tablebase-counts.md` §3.1).
2. **Pawn on home 2nd/7th rank giving check (`1,552` = `776 × 2`, 1-ply unreachable)**: pawn never moved and a king move cannot uncover a pawn check (`ex: 8/8/8/8/8/k7/1P6/K7 b - -`).
3. **Corner bishop impossible check (`1,196` = `598 × 2`, 1-ply unreachable)**: bishop in a non-promotion corner (`a1, h1` for White; `a8, h8` for Black) checking the opponent king along the long diagonal with no legal discovery move by own king (`ex: 8/8/8/8/8/8/6k1/K6B b - -`).
4. **Edge-blocked bishop impossible check (`252` = `126 × 2`, 1-ply unreachable — NEW vs Session 4)**: bishop on a non-promotion edge square (`a2..a7, h2..h7, b1..g1` for White; 18 squares × 7 placements = 126 per colour) checking the opponent king along one diagonal while own king blocks the other diagonal immediately adjacent to the bishop with no legal discovery move (`ex: 8/8/8/8/8/1k6/B7/1K6 b - -`).
5. **Corner rook impossible check (`12` = `6 × 2`, 1-ply unreachable)**: rook in a non-promotion corner (`a1, h1` for White; `a8, h8` for Black) checking the opponent king two squares away along an edge while own king sits directly adjacent on the other edge (`ex: 8/8/8/8/8/k7/8/RK6 b - -`; Lippold Fig. 5).
6. **Owner-king corner retro-stalemate (`8` = `4 × 2`, 1-ply unreachable)**: own king trapped in `a1`/`h1` (`a8`/`h8` for Black) by its unmoved `a2`/`h2` (`a7`/`h7`) pawn and the opponent king (`ex: 8/8/8/8/8/8/P7/K1k5 b - -`; Lippold Fig. 1).
7. **Opponent-king corner retro-stalemate (`80` = `32 KBK + 32 KNK + 16 KPK`, 1-ply unreachable — NEW vs Session 4)**: owner to move, so the opponent's bare king just moved into a corner (`a1, h1, a8, h8`), yet all three squares adjacent to that corner are either occupied by the owner's non-checking `B`/`N`/`P` or adjacent to the owner's king (`ex: 8/8/8/8/8/8/B7/k1K5 w - -`).
8. **2-ply retro-unreachable KBK positions (`12` = `6 × 2`, NEW vs Session 4)**: owner to move, opponent's bare king in a corner (`a1/h1/a8/h8`), with ONLY ONE legal predecessor square for the opponent king (yielding 5 statically legal 1-ply predecessors: 1 quiet + 4 captures of `Q/R/B/N`), and in EVERY 1-ply predecessor the owner's bishop on a non-promotion edge square (`b1, g1, a2, h2, a7, h7` for White) gives an **adjacent** diagonal check with BOTH of its diagonal neighbours occupied by the two kings — so no 2nd-ply predecessor exists (no promotion on that rank, no bishop origin square, no possible discovery across an adjacent check):
   - White (6): `8/8/8/8/8/8/2K5/kB6 w - -`, `8/8/8/8/8/8/5K2/6Bk w - -`, `8/8/8/8/8/1K6/B7/k7 w - -`, `8/8/8/8/8/6K1/7B/7k w - -`, `k7/B7/1K6/8/8/8/8/8 w - -`, `7k/7B/6K1/8/8/8/8/8 w - -`.
   - Black (6): exact colour-swap + vertical mirrors (`Kb6/2k5/...`, `6bK/5k2/...`, `K7/b7/1k6/...`, `7K/7b/6k1/...`, `.../1k6/b7/K7 b - -`, `.../6k1/7b/7K b - -`).

## Constructive Reachability Certificates (Zero Unsettled Positions)
1. **`solve3.cpp`** (compiled to `D:\tools\builds\solve3\solve3.exe`, 1 CPU core, ~1.5 s, output `solve3_output.txt`):
   - **Castling-right 4-man BFS**: Starting from 4 verified 4-man seeds (`K, Q, k, q` with an extra Queen), keeps king and rook fixed (preserving castling right) and follows all legal `opp_K x own_Q` captures → certifies all **194 / 194** owner-to-move castling-right 3-man positions (and emits their legal castling transitions into no-castling `S_3`).
   - **No-castling 3-man forward BFS**: Starting from **26** canonical no-castling seeds (16 `KPK` home-rank seeds + 10 piece seeds covering Q, R, N, light B, dark B for both colours) plus the castling landings, propagates all FIDE-legal quiet moves and quiet promotions → certifies **`3,887,812`** no-castling positions.
   - **Complete 1-ply retro check** (including quiet, capture, quiet/capture promotion, en passant, and castling predecessors): certifies **`3,100`** no-castling positions 1-ply unreachable (`0` overlap with BFS).
   - **GAP**: leaves exactly **`256`** no-castling positions (`80 KRK` capture checks, `4 KBK` king-capture shields, `4 KBK` capture-promotions, `140 KPK` pawn-capture checks behind own king, `16 KPK` 1 ply after rank-7 pawn-capture check, and `12 KBK` 2-ply unreachable).
2. **`build_proofs.py`** (1 CPU core, 25.9 s, output `build_proofs_output.txt`, proof archive `proof_games_3man.jsonl`):
   - Constructs and independently replays from the standard starting position in `python-chess 1.11.2` **all 274 full FIDE-legal proof games**:
     - **4 / 4** castling-right 4-man BFS seeds (60–93 plies),
     - **26 / 26** no-castling 3-man BFS seeds,
     - **244 / 244** reachable GAP positions (`228` direct 4-man captures + `16` 1-ply-after-capture `KPK`),
   - And verifies by brute-force 2-ply enumeration in `python-chess` that all **12 / 12** remaining `KBK` GAP positions have only 1-ply predecessors with blocked adjacent non-promotion bishop checks (2-ply unreachable).

## Files
- `solve3.cpp`, `solve3_output.txt`, `seeds_nc.txt`, `gap_positions.txt`, `gap_summary.txt`, `retro1_unreachable.txt`, `retro1_taxonomy.txt`
- `build_proofs.py`, `build_proofs_output.txt`, `proof_games_3man.jsonl` (274 verified full proof games from the starting position)
- Built binary (on D:): `D:\tools\builds\solve3\solve3.exe`

## Independent verification
Independent verifier V-K2 (`experiments/007-spotchecks/L-session5-exact3/REPORT.md`): **PASS WITH ZERO DISCREPANCIES** (completely independent clean-room code; did not read or copy `solve3.cpp` or `build_proofs.py`):
1. Replayed **274 / 274** proof games in `proof_games_3man.jsonl` from the standard starting position in `python-chess 1.11.2` (`22,014` plies, 0 errors, exact 4-field FEN match, 274 distinct targets).
2. Independent clean-room C++ static enumeration + BFS (`D:\tools\tmp\vk2\independent_bfs3.exe`): reproduces `3,891,168 + 422 = 3,891,590` static, `194` castling reachable (`188` castling landings), `3,887,812` Pass-1 reached, `3,888,056` Pass-2 reached, **`D1(3) = 3,888,250`** (`3,895,474` for `<= 3` men).
3. Independent direct `python-chess` castling audit: verified all `422` (`194 + 228`) single-bit castling positions, constructed and replayed **194 / 194** full castling proof games from the starting position, and brute-force verified `0` 1-ply predecessors for all `228` opponent-to-move castling positions.
4. Exhaustive zero-filter `python-chess` retro audit on all `3,112` unreached no-castling positions (positive controls passed for all FIDE move types + all `244/244` GAP positions): exactly **`3,100`** have `0` 1-ply predecessors; exactly **`12`** (`6 W + 6 B` `KBK otm`) have `5` 1-ply predecessors each (`60` boards `Y`), and all `60/60` have `0` 2nd-ply predecessors across all 3-, 4-, and 5-man boards.
5. Adversarial audits: `20,000` random 3-man states (`195,416` transitions, `0` mismatches vs `python-chess`), `50,000/50,000` static-legality matches, `54,224` 3-man EP candidates (`0` legal EP rights), and programmatic check of all `100/100` table cells + C20 reconciliation (`3,888,594 - 344 = 3,888,250`).
