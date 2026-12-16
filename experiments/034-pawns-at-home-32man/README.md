# Experiment 034: Exact D1 Count of 32-Man "Pawns-at-Home" Chess Positions

**Date:** 2026-12-06  
**Task:** Level-3 exact count (`notes/overlooked-ideas.md` §3.3; `CLAIMS.md` C29 item 4) under definition **D1** (`DECISIONS.md`: 4-field FEN = piece placement + STM + historical castling rights + strictly legal EP `-`) of all legal positions reachable from the standard starting position that have **all 32 men on the board and all 16 pawns on their starting home squares (`a2..h2`, `a7..h7`)**.

---

## Headline Result (`PROVEN` + `COMPUTED`)

The exact number of D1-reachable 32-man pawns-at-home positions is:

$$\mathbf{D1_{\text{home}}(32) = 25{,}452{,}174}$$

Computed independently via **two completely independent methods** that agree **digit-for-digit** across the grand total and every single one of `648` rook-state cells (`81 × 8`: reachable + candidate) and `64` castling-mask cells (`16 × 4`) — in fact, `formula_subtables.tsv` and `bfs_subtables.tsv` are **byte-for-byte identical** (`SHA-256: db1af8e97ca322c5cb898b32d581325c531dd87af5328834c1d9ba941faec4b4`):

1. **Way 1 — Exact Combinatorial Formula & Formal Proof** ([proof.md](proof.md), `formula_count.py` → `formula_count_output.txt`): Pure closed-form binomial parity arithmetic over the `81` rook-castling states (ZERO BFS / state-space search), minus the exact closed-form `51` 1-ply retro-blocked states across `22` mirror-paired trap templates (`20` non-empty).
2. **Way 2 — Exhaustive Full-Board FIDE Forward BFS from $S_0$** (`bfs_pawns32.cpp` → `bfs_pawns32_output.txt`): Standalone 64-square C++ forward BFS generating all legal FIDE non-capturing, non-pawn moves (checking all 6 piece types including full FIDE castling checks, with zero structural shortcuts in move generation; dynamically asserting frozen pieces, rook corridors, check-leaf out-degree 0, parity, and no double checks on all `202,339,241` directed edges). Independently cross-checked on `50,000` uniformly sampled visited states (`399,437` legal staying transitions + post-move 4-field FENs) against `python-chess 1.11.2`: **`0` mismatches**.

---

## Global Funnel & Summary Breakdown (`PROVEN` structure, `COMPUTED` counts)

| Stage / Subset | Total | WTM | BTM | Notes |
|---|---:|---:|---:|---|
| Raw 36-square knight × 81 rook × 2 STM | `57,255,660` | `28,627,830` | `28,627,830` | $81 \times \binom{36}{2}\binom{34}{2} \times 2$ |
| After exact bipartite parity ($\Phi_W \oplus \Phi_B = \text{stm}$) | `28,627,830` | `14,315,382` | `14,312,448` | Exact match to C29 item 4 (`WTM - BTM = +2,934`) |
| Candidate space (no NTM check, no double check) | `25,452,225` | `12,727,481` | `12,724,744` | `22,709,889` non-check + `1,371,168` `w_in_check` + `1,371,168` `b_in_check` |
| Minus 1-ply retro-blocked non-check traps ($\mathcal{B}_{51}$) | `−51` | `−24` | `−27` | All `51/51` have `0` legal 1-ply predecessors (`0` 2-ply+ unreachables!) |
| **Exact D1-Reachable Total** | **`25,452,174`** | **`12,727,457`** | **`12,724,717`** | **`22,709,838` non-check + `1,371,168` `w_in_check` + `1,371,168` `b_in_check`** |

### Key Newly Discovered Findings (`PROVEN` + `COMPUTED`)
1. **Exact 51 Unreachable Candidate Positions (`unreachable_51_witnesses.tsv`):** Contrary to naive parity+check counting (`25,452,225`), **exactly `51`** candidate positions (`24` WTM + `27` BTM, all non-check) are unreachable — and **all `51/51`** are 1-ply retro-illegal (`no_1ply_pred = 51`, `has_1ply_pred = 0`), arising from **3 geometric trap families** (`22` mirror-paired templates, `20` non-empty):
   - **Family I (`18` BTM + `18` WTM = `36`):** Pairs of degree-1 trap squares (`{a1, h1, a8, h8, g8}` for White; `{a8, h8, a1, h1, g1}` for Black — `g8`/`g1` drop to degree 1 because `f6`/`f3` are illegal checking origins!) independently blocked by opponent knights.
   - **Family II (`5` BTM + `4` WTM = `9`):** Shared-blocker corner + kingside-edge trap (`wN` on `{h1, h5}` blocked by `bN` on `{g3, f4}`; mirror `bN` on `{h8, h4}` blocked by `wN` on `{g6, f5}` — again kingside-only because `f6`/`f3` check the `e`-file kings!).
   - **Family III (`4` BTM + `2` WTM = `6`):** Mutually-blocking adjacent knight pair (`wN` on `{g8, h6}` blocked by `bN` on `{g4, f5}`; mirror `bN` on `{g1, h3}` blocked by `wN` on `{g5, f4}`). Includes the **unique** unreachable `KQkq` candidate position:
     `r1bqkbNr/pppppppp/7N/5n2/6n1/8/PPPPPPPP/R1BQKB1R b KQkq -`
2. **Exact Check-Leaf Equality (`PROVEN`):** For every single one of the `81` rook states $R$, the reachable count of `w_in_check` (WTM) equals `b_in_check` (BTM) identically (grand total `1,371,168` each; `0` unreachable check leaves).
3. **Exact WTM/BTM Asymmetry (`PROVEN`):** Because $S_0$ is WTM and vertical colour-swap reflection flips all 8 mobile square colours (preserving $\Phi_W \oplus \Phi_B$), WTM and BTM are not symmetric: `WTM - BTM = +2,740` reachable (`+2,737` candidates + `3` fewer retro-traps on WTM: `24` vs `27`).
4. **BFS Diameter (`COMPUTED`):** Maximum shortest-path distance from $S_0$ is **`29` plies** (`2,744` states at depth 29; peak layer is depth `18` with `3,229,570` states). Example depth-29 position:
   `r1bqkb1r/pppppppp/8/8/3N4/N7/PPPPPPPP/RnBQKBnR b KQ -`

---

## Breakdown by All 16 Castling Masks (`COMPUTED`, Way 1 = Way 2 identically)

| Mask | String | `WTM_none` | `WTM_wchk` | `BTM_none` | `BTM_bchk` | Reachable Sum | Candidate Sum | Unreachable ($\mathcal{B}_{51}$) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | `-` | 2,242,998 | 270,848 | 2,242,902 | 270,848 | 5,027,596 | 5,027,600 | 4 |
| 1 | `K` | 1,121,499 | 135,400 | 1,121,449 | 135,400 | 2,513,748 | 2,513,752 | 4 |
| 2 | `Q` | 1,121,499 | 135,448 | 1,121,447 | 135,448 | 2,513,842 | 2,513,848 | 6 |
| 3 | `KQ` | 560,929 | 67,712 | 560,544 | 67,712 | 1,256,897 | 1,256,900 | 3 |
| 4 | `k` | 1,121,497 | 135,448 | 1,121,451 | 135,448 | 2,513,844 | 2,513,848 | 4 |
| 5 | `Kk` | 560,928 | 67,712 | 560,545 | 67,712 | 1,256,897 | 1,256,900 | 3 |
| 6 | `Qk` | 560,569 | 67,736 | 560,904 | 67,736 | 1,256,945 | 1,256,948 | 3 |
| 7 | `KQk` | 280,465 | 33,950 | 280,271 | 33,950 | 628,636 | 628,638 | 2 |
| 8 | `q` | 1,121,495 | 135,400 | 1,121,451 | 135,400 | 2,513,746 | 2,513,752 | 6 |
| 9 | `Kq` | 560,567 | 67,688 | 560,905 | 67,688 | 1,256,848 | 1,256,852 | 4 |
| 10 | `Qq` | 560,928 | 67,712 | 560,544 | 67,712 | 1,256,896 | 1,256,900 | 4 |
| 11 | `KQq` | 280,465 | 33,762 | 280,272 | 33,762 | 628,261 | 628,262 | 1 |
| 12 | `kq` | 560,928 | 67,712 | 560,546 | 67,712 | 1,256,898 | 1,256,900 | 2 |
| 13 | `Kkq` | 280,464 | 33,762 | 280,272 | 33,762 | 628,260 | 628,262 | 2 |
| 14 | `Qkq` | 280,465 | 33,950 | 280,271 | 33,950 | 628,636 | 628,638 | 2 |
| 15 | `KQkq` | 140,593 | 16,928 | 139,775 | 16,928 | 314,224 | 314,225 | 1 |
| **Total** | — | **11,356,289** | **1,371,168** | **11,353,549** | **1,371,168** | **25,452,174** | **25,452,225** | **51** |

*(Full 81-rook-state table and full 30-entry BFS depth histogram are in `bfs_pawns32_output.txt`, `formula_count_output.txt`, `bfs_subtables.tsv`, and `formula_subtables.tsv`.)*

---

## Reproducibility: Environment, Exact Commands & Seeds

- **OS / Compute:** Windows x64, strictly **1 thread** at **`BELOW_NORMAL_PRIORITY_CLASS`** (`0x00004000` in every Python script and C++ binary).
- **Compiler:** `D:\tools\winlibs\mingw64\bin\g++.exe` (MinGW-W64 GCC `16.2.0`). Binary compiled out-of-tree to `D:\tools\builds\pawns32\bfs_pawns32.exe` (0 `.exe` files in repo).
- **Python:** `D:\tools\venv\Scripts\python.exe -I` with `python-chess 1.11.2`.
- **Random seed for 50,000-state move-gen cross-check:** `20261206` (`std::mt19937_64` reservoir sampling over BFS queue; intermediate dump stored in `D:\tools\tmp\s2_pawns32\verify_50k.tsv`).

### Exact Commands Executed
```powershell
# 1. Build C++ BFS binary out-of-tree (0 warnings with -Wall -Wextra)
& "D:\tools\winlibs\mingw64\bin\g++.exe" -O3 -std=c++20 -static -Wall -Wextra `
  "experiments\034-pawns-at-home-32man\bfs_pawns32.cpp" `
  -o "D:\tools\builds\pawns32\bfs_pawns32.exe"

# 2. Run Way 2: Full exhaustive BFS (30.98 s BFS, 37.90 s total) + dump 50k states & all 51 unreachables
& "D:\tools\builds\pawns32\bfs_pawns32.exe" `
  --verify-dump 50000 20261206 "D:\tools\tmp\s2_pawns32\verify_50k.tsv" `
  --subtable-tsv "experiments\034-pawns-at-home-32man\bfs_subtables.tsv" `
  --unreach-dump "D:\tools\tmp\s2_pawns32\unreach_dump.tsv" `
  | Out-File -Encoding utf8 "experiments\034-pawns-at-home-32man\bfs_pawns32_output.txt"

# 3. Cross-check 50,000 visited states (399,437 legal staying transitions + post-move FENs) vs python-chess 1.11.2 (65.68 s, 0 mismatches)
& "D:\tools\venv\Scripts\python.exe" -I "experiments\034-pawns-at-home-32man\verify_movegen.py" `
  "D:\tools\tmp\s2_pawns32\verify_50k.tsv" `
  | Out-File -Encoding utf8 "experiments\034-pawns-at-home-32man\verify_movegen_50k_output.txt"

# 4. Run Way 1: Pure combinatorial closed-form formula (< 0.2 s)
& "D:\tools\venv\Scripts\python.exe" -I "experiments\034-pawns-at-home-32man\formula_count.py" `
  | Out-File -Encoding utf8 "experiments\034-pawns-at-home-32man\formula_count_output.txt"

# 5. Reconcile Way 1 vs Way 2 across all 648 rook-state cells & 64 castling cells (0 discrepancies)
& "D:\tools\venv\Scripts\python.exe" -I "experiments\034-pawns-at-home-32man\reconcile.py" `
  | Out-File -Encoding utf8 "experiments\034-pawns-at-home-32man\reconcile_output.txt"

# 6. Verify all finite proof lemmas in python-chess (51/51 retro-0, 162/162 hub proof games, M0 cuts/escapes, 349 B51 successors; 2.55 s)
& "D:\tools\venv\Scripts\python.exe" -I "experiments\034-pawns-at-home-32man\verify_proof_lemmas.py" `
  | Out-File -Encoding utf8 "experiments\034-pawns-at-home-32man\verify_proof_lemmas_output.txt"
```

---

## File Inventory & SHA-256 Checksums

| File | Description | SHA-256 |
|---|---|---|
| `proof.md` | Complete formal theorem & proof (Necessity + 51-state classification + Sufficiency) | `ebc45eade23d9d3c7a322af102f5c3683a5bdcadb20c623a464d53d47cf9f4b4` |
| `formula_count.py` | Way 1: pure closed-form combinatorial formula + algebraic completeness check | `9121de4ea1069334446029d35a46cbcb5fff8766eca08e9dd81495fa8ab29bf9` |
| `formula_count_output.txt` | Raw stdout of `formula_count.py` | `9fb5592b57b163d8f9ebac7b672c7e0ca559d60eb4495c26f709f80080c211dc` |
| `formula_subtables.tsv` | Way 1 exact 81-rook-state × 8-column table | `db1af8e97ca322c5cb898b32d581325c531dd87af5328834c1d9ba941faec4b4` |
| `bfs_pawns32.cpp` | Way 2: standalone full-board FIDE forward BFS from $S_0$ | `79c03424426f857479c7dfba19db64e51702b1b852a6ea186b8da72434b78abc` |
| `bfs_pawns32_output.txt` | Raw stdout of full BFS (totals, depth histogram 0..29, 16 castling, 81 rook) | `28508a7691111362dd225506c5db248a6858c61bc08df9c985ebb5fde64c981c` |
| `bfs_subtables.tsv` | Way 2 exact 81-rook-state × 8-column table (identical SHA-256 to Way 1!) | `db1af8e97ca322c5cb898b32d581325c531dd87af5328834c1d9ba941faec4b4` |
| `reconcile.py` | Programmatic cell-by-cell reconciliation of Way 1 vs Way 2 | `cf3d95588c8c16fc85f19b4125458198b05f486aeaa78554396402fc49042ebc` |
| `reconcile_output.txt` | Raw stdout confirming 0 discrepancies across 648 + 64 cells & grand total | `a8b1dc4b3b16d310a7ea70e9d0c34c9aed5fd2f17c0ec796fc382601bbd775c1` |
| `verify_movegen.py` | Independent `python-chess 1.11.2` move-gen & post-move FEN verifier | `6e6edee71b8e148b0c2ede0d31062b33e0deaa38946052d255b3fc7bb05b9399` |
| `verify_movegen_50k_output.txt` | Raw stdout: `50,000` states (`399,437` moves, `5,216` in-check), `0` mismatches | `31b19f9b0c12b42fbe307f62d30396bce5364b7ddfb2c0aaa7d64651558eeee7` |
| `verify_proof_lemmas.py` | `python-chess 1.11.2` verification of 51/51 retro-0, 162/162 hubs, $M_0$, $\mathcal{B}_{51}$ | `cd5ede6309a426ae6fd484f61287f013a56091c7c9ef06663c0e5aed74ba150f` |
| `verify_proof_lemmas_output.txt` | Raw stdout confirming all 4 proof-lemma test suites PASS | `f11201d3c0c79c9ab78ce07d83e0a677a7ca1ad6877b9b0f6d15eb3a1d7375a9` |
| `unreachable_51_witnesses.tsv` | Exact list of all 51 unreachable candidate FENs (`24` WTM + `27` BTM) | `0b4a220e3a7b9cf87b907a4ea0ce652d8025596487e76be408ff1ca38e366e5a` |
