# Experiment 035: Exact 4-Man Reachable Chess Position Count, `D1(4)`

- **Status**: `COMPUTED` + `PROVEN` (**Arch A, $\Phi$-only, `3,612` kk — ZERO $\Psi$ folding**; 100% constructively certified with `GAP_final = 0`, zero unproven symmetry axioms, zero external/unverified oracles).
- **Definition**: Project definition **D1** (`DECISIONS.md`): 4-field FEN = piece placement + side to move + historical castling rights + strictly legal en passant right, reachable by a legal FIDE game from the standard starting position `S_0`.
- **Engineering Design & Critical Symmetry Correction**: Follows `experiments/031-exact-4man-design/README.md` §2–§4, **upgraded to Arch A ($\Phi$-only, order `2×`, `3,612` kk)** after Layer 3 clean-room verification (`V-Q`) proved that left-right reflection $\Psi$ (`f -> 7-f`) is **FALSE** for no-castling 4-man reachability (refuting `031` §2.1 / `C30` via **40 exact asymmetric castling-landing mirrors** across `KRPvK, KRRvK, KQRvK, KRvKN`; see §3.1).
- **Toolchain & Execution Environment**:
  - Hardware: Intel Core i5-12400F, 31.8 GB RAM, Windows.
  - Compiler: MinGW `D:\tools\winlibs\mingw64\bin\g++.exe` (GCC 16.2.0), `-O3 -std=c++20 -static -Wall -Wextra` (zero warnings across all 4 binaries; binaries placed in `D:\tools\builds\solve4\`, zero `.exe` files in repo).
  - Python: `D:\tools\venv\Scripts\python.exe -I` with `python-chess 1.11.2`.
  - Compute discipline: Every C++ binary calls `SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)` and every Python script sets `0x00004000` (`BELOW_NORMAL`), strictly `<= 2` threads throughout.

---

## 1. Executive Summary (`PROVEN` + `COMPUTED`)

| Quantity | Exact Count | Share of `S_4` | Classification / Evidence |
|---|---:|---:|---|
| **Static 4-Man Universe `S_4`** | **`1,035,488,528`** | `100.0000%` | `COMPUTED` + `PROVEN` (exact match to `031` / NULP A318266(4) / Syzygy / Lippold) |
| — No-Castling, No-EP Static (`55` directed / `30` families) | `1,035,174,640` | `99.9697%` | `COMPUTED` (`solve4_pass1_output.txt`) |
| — Castling-Right Static (all `15` masks / `10` families) | `226,316` | `0.0219%` | `COMPUTED` (`solve4_stage1_output.txt`) |
| — Strictly Legal D1 En Passant Static (`KPvKP` only) | `87,572` | `0.0085%` | `COMPUTED` (`solve4_pass1_output.txt`) |
| **EXACT REACHABLE `D1(4)`** | **`1,027,108,846`** | **`99.1907%`** | **`PROVEN` + `COMPUTED`** (`WTM = BTM = 513,554,423`; 100% BFS + `python-chess` replayed proof games) |
| — No-Castling Reachable (`Pass 1 = 1,025,300,664`, `+GAP = 1,563,656`) | `1,026,864,320` | `99.1671%` | `COMPUTED` (`solve4_pass2_output.txt`, `settle_gap_output.txt`) |
| — Castling-Right Reachable (`Pass 1 = 159,012`, `+GAP = 782`) | `159,794` | `0.0154%` | `COMPUTED` (`solve4_stage1_output.txt`) |
| — En Passant Reachable (`KPvKP_EP`) | `84,732` | `0.0082%` | `COMPUTED` (`solve4_pass2_output.txt`; `0` EP GAP) |
| **EXACT UNREACHABLE `U_4`** | **`8,379,682`** | **`0.8092%`** | **`PROVEN` + `COMPUTED`** |
| — Theorem C1 Isolated Illegality (`U_C1` in `KBPvK`) | `26,612` | `0.0026%` | `PROVEN` (`13,306` Arch A $\times 2$; C1) |
| — No-Castling 1-Ply Retrograde Unreachable (`U_1(NC)`) | `8,274,176` | `0.7991%` | `PROVEN` + `COMPUTED` (`4,137,088` Arch A $\times 2$; incl. `40` $\Psi$-asymmetric castling mirrors & C1-descendants) |
| — No-Castling Depth-$\ge 2$ Retrograde Unreachable (`U_2+(NC)`) | `9,532` | `0.0009%` | `PROVEN` + `COMPUTED` (`4,764` depth-2 + **`2` depth-3** Arch A $\times 2$) |
| — Castling General STM Theorem (`U_STM`) | `58,140` | `0.0056%` | `PROVEN` + `COMPUTED` (`031` §3.3A) |
| — Castling 1-Ply Retrograde Unreachable (`U_1(C)`) | `8,382` | `0.0008%` | `PROVEN` + `COMPUTED` (`0` depth-$\ge 2$ castling unreachables) |
| — En Passant Pre-Push Statically Illegal (`U_1(EP)`) | `2,840` | `0.0003%` | `PROVEN` + `COMPUTED` (`1,420` Arch A $\times 2$) |
| **UNSETTLED RESIDUAL `GAP_FINAL`** | **`0`** | **`0.0000%`** | **`PROVEN` + `COMPUTED`** (`solve4_pass2_output.txt`, `finalize_output.txt`) |

### Cumulative Exact Count for $\le 4$ Men (`PROVEN` + `COMPUTED`)

$$D_1(\le 4) = D_1(2) + D_1(3) + D_1(4) = 7{,}224 + 3{,}888{,}250 + 1{,}027{,}108{,}846 = \mathbf{1{,}031{,}004{,}320}$$

- `D1(2) = 7,224` (`PROVEN`, C24)
- `D1(3) = 3,888,250` (`PROVEN` + `COMPUTED`, verified by V-K2 in C24)
- `D1(4) = 1,027,108,846` (`PROVEN` + `COMPUTED`, this experiment — first exact reachable 4-man chess position count under D1, with `WTM = BTM = 513,554,423` by exact $\Phi$ symmetry!)
- Exact partition reconciliation: `1,027,108,846 + 8,379,682 = 1,035,488,528 = S_4`, `GAP_FINAL = 0`.
- **Lippold (1996) Tables 1–2 Monotonicity (`COMPUTED`)**: All **`28 / 28` cells** across all 14 tabulated 4-man endgames satisfy `Lippold_cor - pred <= D1(4)_one_dir <= Static` (`finalize_output.txt`), and on the three `K+2 vs K` BTM tables (`predB = 0`), `Lippold_corB <= D1(4)_BTM <= Static` holds directly (`KRRvK`: `6,510,920 <= 6,622,923 <= 6,830,292`, where our 5-man capture `GAP` adds `+111,442` and `KRPvK -> KRRvK` promotions + `O-O+`/`O-O-O+` add `+561` = exact `+112,003` above Lippold's 4-man-only count!).

---

## 2. Complete Per-Family Results (`COMPUTED`, Arch A $\Phi$-only)

### 2.1 No-Castling Families (`30` Undirected Families / `55` Directed Signatures)

Full counts include both colour directions (for asymmetric families) and both sides to move (`Sym = true` for the 5 colour-symmetric families `KPvKP, KQvKQ, KRvKR, KBvKB, KNvKN`, where `One-Dir WTM == One-Dir BTM`). All numbers are exported verbatim from `solve4_summary.json`. Notice the **4 $\Psi$-asymmetric families** (`KRPvK, KRRvK, KQRvK, KRvKN`), whose one-dir BTM reached counts are **odd** (`-5` one-dir / `-10` full relative to a $\Psi$-folded estimate)!

| # | Family | Sym | Static (Full) | One-Dir WTM Reached | One-Dir BTM Reached | Full Reached | Pass 1 (Full) | `+GAP` (Full) | `U_C1` | `U_1` | `U_2+` | `GAP` |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | `KPPvK` | F | 14,876,172 | 3,612,954 | 3,788,216 | 14,802,340 | 14,787,652 | 14,688 | 0 | 73,808 | 24 | 0 |
| 1 | `KPvKP` | T | 14,872,176 | 7,401,608 | 7,401,608 | 14,803,216 | 14,789,536 | 13,680 | 0 | 68,960 | 0 | 0 |
| 2 | `KQPvK` | F | 33,593,716 | 6,546,936 | 10,137,786 | 33,369,444 | 33,314,384 | 55,060 | 0 | 224,156 | 116 | 0 |
| 3 | **`KRPvK`** | F | 36,253,272 | 7,876,516 | **10,158,977** | **36,070,986** | 36,012,634 | 58,352 | 0 | **181,886** | 400 | 0 |
| 4 | `KBPvK` | F | 37,765,388 | 8,625,144 | 10,138,682 | 37,527,652 | 37,488,420 | 39,232 | **26,612** | 210,424 | **700** | 0 |
| 5 | `KNPvK` | F | 38,797,828 | 9,148,168 | 10,179,826 | 38,655,988 | 38,647,112 | 8,876 | 0 | 141,756 | 84 | 0 |
| 6 | `KQvKP` | F | 33,409,888 | 6,710,646 | 9,962,946 | 33,347,184 | 33,336,084 | 11,100 | 0 | 62,704 | 0 | 0 |
| 7 | `KRvKP` | F | 36,126,096 | 8,062,440 | 9,961,810 | 36,048,500 | 36,011,696 | 36,804 | 0 | 77,576 | 20 | 0 |
| 8 | `KBvKP` | F | 37,708,736 | 8,849,898 | 9,926,990 | 37,553,776 | 37,537,152 | 16,624 | 0 | 154,844 | 116 | 0 |
| 9 | `KNvKP` | F | 38,743,080 | 9,364,626 | 9,962,780 | 38,654,812 | 38,639,928 | 14,884 | 0 | 88,268 | 0 | 0 |
| 10 | `KQQvK` | F | 19,317,704 | 2,827,964 | 6,133,714 | 17,923,356 | 17,641,644 | 281,712 | 0 | 1,393,156 | 1,192 | 0 |
| 11 | **`KRRvK`** | F | 21,985,768 | 4,162,592 | **6,622,923** | **21,571,030** | 21,348,146 | 222,884 | 0 | **414,738** | 0 | 0 |
| 12 | `KBBvK` | F | 23,824,640 | 5,080,698 | 6,706,698 | 23,574,792 | 23,490,388 | 84,404 | 0 | 248,972 | 876 | 0 |
| 13 | `KNNvK` | F | 25,159,888 | 5,748,640 | 6,785,364 | 25,068,008 | 25,067,956 | 52 | 0 | 91,816 | 64 | 0 |
| 14 | **`KQRvK`** | F | 41,143,760 | 6,911,072 | **12,918,155** | **39,658,454** | 39,239,994 | 418,460 | 0 | **1,484,858** | 448 | 0 |
| 15 | `KQBvK` | F | 42,718,032 | 7,697,014 | 13,116,836 | 41,627,700 | 41,460,692 | 167,008 | 0 | 1,089,096 | 1,236 | 0 |
| 16 | `KQNvK` | F | 43,811,760 | 8,244,360 | 13,342,216 | 43,173,152 | 43,170,196 | 2,956 | 0 | 638,336 | 272 | 0 |
| 17 | `KRBvK` | F | 46,054,848 | 9,364,822 | 13,372,204 | 45,474,052 | 45,468,416 | 5,636 | 0 | 578,584 | 2,212 | 0 |
| 18 | `KRNvK` | F | 47,131,264 | 9,903,780 | 13,467,130 | 46,741,820 | 46,728,656 | 13,164 | 0 | 388,732 | 712 | 0 |
| 19 | `KBNvK` | F | 49,072,176 | 10,873,122 | 13,497,314 | 48,740,872 | 48,739,028 | 1,844 | 0 | 330,284 | 1,020 | 0 |
| 20 | `KQvKQ` | T | 17,905,216 | 8,952,564 | 8,952,564 | 17,905,128 | 17,905,116 | 12 | 0 | 88 | 0 | 0 |
| 21 | `KRvKR` | T | 21,561,456 | 10,778,926 | 10,778,926 | 21,557,852 | 21,537,340 | 20,512 | 0 | 3,604 | 0 | 0 |
| 22 | `KBvKB` | T | 23,664,928 | 11,790,128 | 11,790,128 | 23,580,256 | 23,577,204 | 3,052 | 0 | 84,672 | 0 | 0 |
| 23 | `KNvKN` | T | 25,070,512 | 12,535,028 | 12,535,028 | 25,070,056 | 25,070,052 | 4 | 0 | 456 | 0 | 0 |
| 24 | `KQvKR` | F | 39,466,672 | 8,951,178 | 10,780,662 | 39,463,680 | 39,446,204 | 17,476 | 0 | 2,992 | 0 | 0 |
| 25 | `KQvKB` | F | 41,570,144 | 8,920,640 | 11,832,394 | 41,506,068 | 41,503,088 | 2,980 | 0 | 64,076 | 0 | 0 |
| 26 | `KQvKN` | F | 42,975,728 | 8,952,454 | 12,535,186 | 42,975,280 | 42,975,148 | 132 | 0 | 448 | 0 | 0 |
| 27 | `KRvKB` | F | 45,226,384 | 10,742,454 | 11,830,688 | 45,146,284 | 45,120,676 | 25,608 | 0 | 80,060 | 40 | 0 |
| 28 | **`KRvKN`** | F | 46,631,968 | 10,780,534 | **12,533,205** | **46,627,478** | 46,604,354 | 23,124 | 0 | **4,490** | 0 | 0 |
| 29 | `KBvKN` | F | 48,735,440 | 11,832,264 | 12,490,288 | 48,645,104 | 48,641,768 | 3,336 | 0 | 90,336 | 0 | 0 |
| — | **Total NC** | — | **1,035,174,640** | — | — | **1,026,864,320** | **1,025,300,664** | **1,563,656** | **26,612** | **8,274,176** | **9,532** | **0** |

*(In `KBPvK`, `U_2+ = 700` = `696` depth-2 [`348 × 2`] + **`4` genuine depth-3** [`2 × 2`]; see §3.2 below.)*

### 2.2 Castling-Right Families (`10` Eligible Families, All `15` Non-Empty Masks)

Stage 1 (`stage1_castling.cpp` + `settle_gap.py`) solves **both colours directly** (no $\Phi$ quotient assumed), confirming exact $\Phi$ symmetry across every mask (`K = k = 40,331`, `Q = q = 39,527`, `KQ = kq = 39`; `Kk = Kq = Qk = Qq = 0` reached / `2` `U_STM` each; `0` retro1 self-audit failures across all `159,794` reached states).

| Family | Static | Pass 1 Reached | `+GAP` (Certified) | Final Reached | `U_STM` | `U_1` | `U_2+` | `GAP` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `kqrk` | 21,356 | 19,282 | 90 | 19,372 | 0 | 1,984 | 0 | 0 |
| `krrk` | 23,284 | 21,098 | 90 | 21,188 | 112 | 1,984 | 0 | 0 |
| `krbk` | 24,090 | 22,528 | 86 | 22,614 | 0 | 1,476 | 0 | 0 |
| `krnk` | 24,750 | 22,934 | 86 | 23,020 | 0 | 1,730 | 0 | 0 |
| `krpk` | 19,692 | 16,272 | 416 | 16,688 | 1,804 | 1,200 | 0 | 0 |
| `kqkr` | 21,414 | 11,920 | 0 | 11,920 | 9,494 | 0 | 0 | 0 |
| `krkr` | 22,982 | 11,920 | 0 | 11,920 | 11,062 | 0 | 0 | 0 |
| `krkb` | 24,268 | 11,898 | **14** | 11,912 | 12,348 | 8 | 0 | 0 |
| `krkn` | 24,932 | 11,920 | 0 | 11,920 | 13,012 | 0 | 0 | 0 |
| `krkp` | 19,548 | 9,240 | 0 | 9,240 | 10,308 | 0 | 0 | 0 |
| **Total C** | **226,316** | **159,012** | **782** | **159,794** | **58,140** | **8,382** | **0** | **0** |

Stage 1 exported **`674,287`** unique Arch A ($\Phi$-only, NO $\Psi$ folding) castling-loss landings (`O-O`, `O-O-O`, king moves, unmoved rook moves) into Stage 2.

### 2.3 En Passant (`KPvKP_EP` Only)

| Category | Arch A ($\Phi$-only) | Full (`× 2`) | Status |
|---|---:|---:|---|
| D1 Static `KPvKP_EP` | 43,786 | **87,572** | `COMPUTED` + `PROVEN` |
| Pre-push `y` statically illegal (`U_1(EP)`) | 1,420 | **2,840** | `PROVEN` 1-ply unreachable |
| Reachable (`KPvKP_EP` joint BFS with `KPvKP_noEP`) | 42,366 | **84,732** | `COMPUTED` (`0` EP GAP, `0` `U_2(EP)`) |

### 2.4 Unreachability Taxonomy (`retro_taxonomy.txt`, Full 4-Man Counts)

| Cause | Full Count | Share of `U_4` |
|---|---:|---:|
| `U_1_double_check_impossible` (impossible double checks) | 6,753,712 | 80.596% |
| `U_1_home_rank_pawn_check` (rank-2/7 pawn checks without valid discovery) | 745,032 | 8.891% |
| `U_1_corner_bishop_check_or_c1_desc` | 512,140 | 6.112% |
| `U_1_blocked_bishop_check_or_c1_desc` | 205,436 | 2.452% |
| `U_C_STM_theorem` (General Castling STM Theorem) | 58,140 | 0.694% |
| `U_1_blocked_rook_check` *(incl. `40` $\Psi$-asymmetric castling mirrors!)* | **28,340** | 0.338% |
| `U_C1_KBPvK_corner_bishop` (Theorem C1 isolated illegality) | 26,612 | 0.318% |
| `U_1_retro_stalemate_or_c1_desc` | 24,580 | 0.293% |
| `U_2plus_NC` (`9,528` depth-2 + **`4` genuine depth-3**) | 9,532 | 0.114% |
| `U_C_1ply_retro` (castling 1-ply retro) | 8,382 | 0.100% |
| `U_1_blocked_knight_check` | 3,244 | 0.039% |
| `U_EP_prepush_illegal` | 2,840 | 0.034% |
| `U_1_blocked_queen_check` | 1,184 | 0.014% |
| `U_1_other_pawn_check` | 508 | 0.006% |
| **TOTAL UNREACHABLE `U_4`** | **8,379,682** | **100.000%** |

---

## 3. Newly Discovered 4-Man Chess Theorems & Edge Cases (`PROVEN` + `COMPUTED`)

Executing `D1(4)` to `GAP_final = 0` and verifying it independently under Arch A ($\Phi$-only) uncovered **six concrete structural phenomena** beyond the 3-man taxonomy:

### 3.1 The 40-Position $\Psi$-Asymmetry Theorem (`PROVEN` + `COMPUTED`, refuting `031` §2.1 / `C30`)

- **Statement (`PROVEN` + `COMPUTED`)**: Left-right reflection $\Psi$ (`f -> 7-f`) is **NOT** a symmetry of no-castling 4-man D1 reachability; the true maximum symmetry group of `D1(4)` is order-`2×` $\langle \Phi \rangle$ alone (Arch A, `3,612` kk). Across all `1,035,174,640` no-castling 4-man positions, **exactly `40` positions (`20` Arch A + `20` $\Phi$-mirrors)** are 1-ply unreachable while their $\Psi$-mirrors are reachable **solely via `O-O+` or `O-O-O+`** (`solve4_pass2_output.txt`, `D:\tools\tmp\s2_solve4\psi_asymmetry_40.tsv`).
- **Discovery Credit**: First caught by clean-room Layer 3 Arch A verification (`V-Q`), then independently proved and verified natively by upgrading `035` to full Arch A ($\Phi$-only, zero $\Psi$ folding across all 30 families).
- **Why ONLY $X \in \{\texttt{P}, \texttt{R}, \texttt{Q}, \texttt{n}\}$ (`KRPvK, KRRvK, KQRvK, KRvKN`) break $\Psi$**:
  - After `O-O+` (`Ke1-g1, Rh1-f1+`) with `bk in {a1, b1, c1}` and a blocker $X$ on `f2` (or `O-O-O+` `Ke1-c1, Ra1-d1+` with `bk in {g1, h1}` and $X$ on `d2`), `wR` is completely boxed in (`f2`/`d2` occupied by $X$, `g1`/`c1` occupied by `wK`, `e1`/`d1` on the check ray).
  - Under $\Psi$, `Kg1,Rf1,f2` maps to `Kb1,Rc1,c2` (3 `bk` squares `{f1, g1, h1}`) and `Kc1,Rd1,d2` maps to `Kf1,Re1,e2` (2 `bk` squares `{a1, b1}`), where **no legal castling move exists**.
  - White `B` on `c2` could have discovered the check from `d1` (`Bd1-c2+`), White `N` from `e1` (`Ne1-c2+`); Black `q, r, b, p` on `f2`/`d2` either attack `e1`/`f1`/`g1` (forbidding `O-O+`/`O-O-O+`) or check `wK` on `g1`/`c1`. Only $X \in \{\texttt{P}, \texttt{R}, \texttt{Q}, \texttt{n}\}$ leaves `O-O+`/`O-O-O+` legal while admitting **zero** legal 1-ply predecessors for its $\Psi$-mirror (`5` Arch A = `10` full per family, net `right_wk - left_wk = 3 - 2 = +1` per family).
- **Complete Arch A Witness Set** (`20` pairs in `D:\tools\tmp\s2_solve4\psi_asymmetry_40.tsv`; $\times 2$ with $\Phi$ = `40` full):
  - For each $X \in \{\texttt{P}, \texttt{R}, \texttt{Q}, \texttt{n}\}$ (`3` unreachable $\Psi$-mirrors of `O-O+`): `8/8/8/8/8/8/2X5/1KR2k2 b - -`, `.../1KR3k1 b - -`, `.../1KR4k b - -` (mirrors `.../5X2/{2k2RK1,1k3RK1,k4RK1} b - -` reachable ONLY via `O-O+`).
  - For each $X \in \{\texttt{P}, \texttt{R}, \texttt{Q}, \texttt{n}\}$ (`2` unreachable $\Psi$-mirrors of `O-O-O+`): `8/8/8/8/8/8/4X3/k3RK2 b - -`, `.../1k2RK2 b - -` (mirrors `.../3X4/{2KR3k,2KR2k1} b - -` reachable ONLY via `O-O-O+`).

### 3.2 Five Further 4-Man Structural Edge Cases (`PROVEN` + `COMPUTED`)

1. **4 Genuine Depth-3 Retro-Unreachable 4-Man Positions (`KBPvK`, Unique up to $\Psi\times\Phi$!)** — `PROVEN` + `COMPUTED`:
   - Representatives: **`8/8/1Pk5/8/B7/1K6/8/8 b - -`** and **`8/8/5kP1/8/7B/6K1/8/8 b - -`** (`+2` $\Phi$-mirrors; `u_2plus_canon.fens.gz` last 2 lines, `nc_extra_unreach.tsv`). This is the **only** equivalence class in the entire `1,035,488,528`-state 4-man universe with minimum retrograde refutation depth `3` (and `0` require depth `>= 4`).
   - *Complete 3-ply proof*:
     - **Ply 1 back**: `wBa4` checks `kc6` with `b5` empty. `wPb6` cannot un-move from `b5` (`wPb5` would already check `kc6` on White's turn!), `wKb3` cannot un-move from `b5`, and `wBa4` is blocked on `a4-d1` by `wKb3`. Hence `x` has **zero** non-EP 1-ply predecessors; its **only** two statically legal 1-ply predecessors are 5-man en passant discovered checks `a5xb6 e.p.+` (`y_a = 8/8/2k5/Pp6/B7/1K6/8/8 w - b6`) and `c5xb6 e.p.+` (`y_c = 8/8/2k5/1pP5/B7/1K6/8/8 w - b6`).
     - **Ply 2 back**: Because `ep = b6`, Black's previous move MUST be the check-interposing double-push `b7-b5`, yielding unique **statically legal** 2-ply predecessors `z_a = 8/1p6/2k5/P7/B7/1K6/8/8 b - -` and `z_c = 8/1p6/2k5/2P5/B7/1K6/8/8 b - -` (Black to move, in check from `wBa4`). Thus depth-1 and depth-2 retro BOTH pass!
     - **Ply 3 back**: In both `z_a` and `z_c`, `wBa4` cannot have arrived on `a4` (`b3` is occupied by `wKb3`, `b5` is on the check ray), and neither `wKb3` nor `wPa5`/`wPc5` can have uncovered `b5` (`0` normal, promotion, EP, or castling 1-ply predecessors). Hence `z_a` and `z_c` are 1-ply unreachable $\implies$ `x` is strictly **3-ply retro-unreachable**!
2. **14 Six-Man Double-Capture Castling Positions (`krkb`)** — `PROVEN` + `COMPUTED`:
   - Witness (`gap_src_certs.jsonl.gz`): **`8/8/8/7k/7b/8/8/4K2R w K -`** (`+13` mirror/king variants).
   - `bh4` simultaneously checks `Ke1` (along `h4-e1`) and shields `Rh1` from `kh5`, while `Ke1` and `Rh1` are castling-frozen; no 5-man single capture can create this configuration without leaving an illegal check or stalemate. All 14 are constructively certified via **6-man double captures** (e.g., `... Ng2xh4+ Bg5xh4+`) and 100% replayed from `S_0`!
3. **16 Six-Man Double-Capture No-Castling Positions (`KBvKP`, `KPvKP`)** — `PROVEN` + `COMPUTED`:
   - Witnesses (`gap_tree_targets.tsv.gz`, `N379644..N379647`):
     - `2` $\Psi\times\Phi$-orbits `KBvKP` (`8` full): **`k7/B7/pK6/8/8/8/8/8 w - -`** and **`k7/B7/1Kp5/8/8/8/8/8 w - -`**.
     - `2` $\Psi\times\Phi$-orbits `KPvKP` (`8` full): **`k7/P1K5/p7/8/8/8/8/8 w - -`** and **`k1K5/P7/p7/8/8/8/8/8 w - -`**.
   - *Why 5 men cannot reach them*: `bP` on `a6`/`c6` must have captured from `b7`. In the 5-man predecessor (`bk=a8`, `bP=b7`, `wB`/`wP=a7`, `wK`, `cap`), `bk` is frozen on `a8` (`b8` attacked by `a7`, `b7` unmoved) and `b6`/`b8` prevent any prior Black move in 5 men. Certified constructively via **6-man double captures** (`Nb5-a7`, `Bb8xa7`, `b7xN` for `KBvKP`; `Nc6-a7`, `b6xa7`, `b7xa6` for `KPvKP`), 100% replayed from `S_0` across all 4 mirrors!
4. **84 Three-Ply EP Double-Discovered Check Positions (`KBPvK`)** — `PROVEN` + `COMPUTED`:
   - `21` $\Psi\times\Phi$-orbits (`84` full), witness: **`8/8/2kP4/8/8/8/8/K6B b - -`** (`N379607`, tail `e4e5 d7d5 e5d6`).
   - `wBh1` checks `kc6` while `wPd6` blocks nothing along `h1-c6` (`d5, e4` empty), reached cleanly via 3-ply sequence `e4-e5`, `d7-d5`, `e5xd6 e.p.+` uncovering `wBh1`!
5. **16 C1-Colour-Contrast Promoted `wBa8` Positions (`KBvKP`)** — `PROVEN` + `COMPUTED`:
   - `4` $\Psi\times\Phi$-orbits (`16` full), witness: **`B7/k7/p7/1K6/8/8/8/8 w - -`** (`N379639`, tail `b7a6`).
   - Unlike `KBPvK` Theorem C1 (`wBa1` trapped behind unmoved `wPb2`, unreachable), `wBa8` behind unmoved **opponent** `bPb7` IS reachable by promoting a White pawn on `a8` (`a7-a8=B`) before Black captures `b7xa6`/`b7xc6`!

---

## 4. Pipeline Architecture, Proof-Certificate Format & Timings

### 4.1 Exact Reproducible Pipeline & Measured Wall Times (`COMPUTED`, Arch A $\Phi$-only)

| Step | Script / Binary | Threads | Wall Time | Saved Log |
|---|---|---:|---:|---|
| 0. Unit tests (Arch A `666.5M` slots, `14/14` witnesses incl. $\Psi$-asymmetry) + `python-chess` retro (`9,721` transitions, `0` misses) + move-gen audit (`3,200` states, `38,265` Arch A edges, `0` mismatches) | `test_common4.exe`, `test_common4.py`, `test_movegen4.py` | 1 | `6.9 s` | `unit_tests_output.txt` |
| 1. Build & 100% replay all **`594` directed seeds** (`488` NC + `106` Castling, `46,365` plies from `S_0`) | `build_seeds.py` | 1 | `118.4 s` | `build_seeds_output.txt` |
| 2. Stage 1 Castling Pass 1 + `settle_gap.py` (`782/782` castling GAP via `54` hubs, 100% from-`S_0` replayed) + Arch A Castling Pass 2 (`GAP_C = 0`, `674,287` Arch A landings) | `stage1_castling.exe`, `settle_gap.py` | 1 | `13.0 s` | `solve4_stage1_output.txt` |
| 3. Stages 2–4 Pass 1 (**Arch A $\Phi$-only, `3,612` kk**: No-Castling + EP DAG BFS [`24.32 s`], C1 + 1-ply retro + 1% `REACHED` self-audit [`4,507,633` checked, `0` failures], depth-2 retro, Tarjan SCC -> `776,028` Arch A `GAP_src`) | `solve4_nc.exe --pass1 --threads 2` | 2 | `42.7 s` | `solve4_pass1_output.txt` |
| 4a. Stage 4 NC Tree Steering (3 rounds `r1_fast`, `r2a_caps_fast`, `r2b_deep` -> `387,973` $\Psi\times\Phi$ orbits solved + depth-3 retro -> `1` orbit `U_3`) | `settle_nc_tree.py`, `steer5.exe --steer-tree --threads 2` | 2 | `~171 s` | `D:\tools\tmp\s2_solve4\nctree_*` |
| 4b. Stage 4 Hub Dedup + Constructive Tail 40 + **100% Independent `python-chess 1.11.2` Replay** (`1,342` hubs from `S_0` + `379,648` tree nodes + `388,013` orbits [`4,842,803` plies] + `2,160` full from-`S_0` 4-mirror games) | `finish_stage4.py` | 1 | `214.8 s` | `settle_gap_output.txt` |
| 5. Stage 4 Pass 2 Final Arch A BFS (`776,026` Arch A certified `GAP_src` + `2` Arch A depth-3 `U_3`), Native $\Psi$-Asymmetry Audit (`20` Arch A = `40` full), & Reconciliation (`GAP_FINAL = 0`) | `solve4_nc.exe --pass2 --threads 2` | 2 | `~4 s` | `solve4_pass2_output.txt` |
| 6. Final Merge + Lippold `28/28` Check + Gzip Archive + Clean `70/70` SHA-256 `manifest.json` | `finalize_d14.py` | 1 | `~2.5 s` | `finalize_output.txt` |

*(Combined end-to-end log also saved in `solve4_output.txt`.)*

### 4.2 Zero-Unproven-Symmetry Proof Certificate Schemas (for Layer 2)

Every certificate strictly forbids null moves (`--`, `Z0`, `0000`, `@@@@`) and matches exact 4-field FEN (`piece_placement stm castling ep_legal`):

1. **`seeds_4man.jsonl.gz`** (`594` JSON lines): `488` directed NC seeds (all 4 $\Psi\times\Phi$ images) + `106` directed castling seeds (both $\Phi$ images), replayed from `S_0`.
2. **`hubs_5man.jsonl.gz`** (`1,342` JSON lines): `54` castling hubs (`H0000..H0053`) + **`322` exact 4-mirror NC hub groups** (`G0000..G0321`, each with `_id`, `_psi`, `_phi`, `_psiphi`, `322 × 4 = 1,288` games from `S_0`). Because the NC gap tree contains **strictly non-castling moves** (`cr = 0` throughout), exact FIDE transition equivariance of non-castling moves under $\Psi$ and $\Phi$ constructively certifies **all `776,026` Arch A (`1,552,052` directed) NC `GAP_src` positions** from `S_0` with zero unproven symmetry axioms.
3. **`gap_src_certs.jsonl.gz`** (`782` JSON lines): All `782` directed castling `GAP` targets (incl. `14` six-man `krkb`).
4. **`gap_tree_nodes.tsv.gz`** (`379,648` nodes) & **`gap_tree_targets.tsv.gz`** (`388,013` orbits = `776,026` Arch A = `1,552,052` directed NC `GAP_src` targets, `4,842,803` plies rooted at `Gxxxx_id`).

### 4.3 Verifier Binary & FEN Dump Format (`D:\tools\tmp\s2_solve4\`)

Complete machine-readable manifest with `70/70` exact SHA-256 hashes is saved at **`D:\tools\tmp\s2_solve4\manifest.json`**:

- **`reach_nc_fam_00.bin` .. `reach_nc_fam_29.bin`** (`666,515,136` total bytes, **Arch A $\Phi$-only `3,612` kk**, 1 byte/slot, family order in `manifest.json`) and **`reach_ep.bin`** (`50,568` bytes):
  - `bit0 (1) = FL_STATIC`, `bit1 (2) = FL_PASS1`, `bit2 (4) = FL_PASS2 / FINAL_REACHED`, `bit3 (8) = FL_U_C1`, `bit4 (16) = FL_U_1`, `bit5 (32) = FL_U_2PLUS`, `bit6 (64) = FL_GAP_SRC`.
- **Arch A ($\Phi$-only) Unreachable, Castling & $\Psi$-Asymmetry Dumps**:
  - `castling_all.tsv.gz` (`226,316` full rows: `status\tfamily\tmask\tfen4`, both colours)
  - `psi_asymmetry_40.tsv` (`20` Arch A pairs = `40` full unreachable mirrors of `O-O+` / `O-O-O+`)
  - `u_c1_canon.fens.gz` (`13,306` Arch A lines = `26,612 / 2`)
  - `u_1_canon.fens.gz` (`4,137,088` Arch A lines = `8,274,176 / 2`, **including all `20` Arch A $\Psi$-asymmetric castling mirrors!**)
  - `u_2plus_canon.fens.gz` (`4,766` Arch A lines = `4,764` depth-2 + `2` depth-3 = `9,532 / 2`)
  - `u_ep_canon.fens.gz` (`1,420` Arch A lines = `2,840 / 2`)
  - `gap_src_canon.tsv.gz` (`776,028` Arch A rows = `776,026` reachable + `2` depth-3 unreachable)
  - `nc_certified_gap.txt` (`388,013` certified orbit FEN4s -> `776,026` Arch A), `nc_extra_unreach.tsv` (`1` orbit -> `2` Arch A depth-3), `verified_seeds_list.txt`, `castling_to_nc.bin` (`674,287` Arch A landings).

---

## 5. Key Artifact & SHA-256 Manifest

*(Full 70-file SHA-256 manifest in `D:\tools\tmp\s2_solve4\manifest.json` — verified 70/70 exact match!)*

| Location / File | Size (Bytes) | SHA-256 |
|---|---:|---|
| `experiments/035-exact-4man-count/solve4_summary.json` | 12,942 | `59a8dddf1801b7af030b6950f98fe22b6c462267164f6082f6795cc18e583db2` |
| `experiments/035-exact-4man-count/retro_taxonomy.txt` | 2,164 | `bdfb4209815de253cbd1452f31acc71e906e8b079c02a7691ca0fa8f54a444e0` |
| `experiments/035-exact-4man-count/seeds_4man.jsonl.gz` | 77,551 | `c01c4c18d805dbd41f3848432c1589fa746b6323eb7739b4e281aa0af05e2b51` |
| `experiments/035-exact-4man-count/hubs_5man.jsonl.gz` | 195,763 | `a332a63f1cfde3e018be3f6af1a963eb710bdb45419bc2b55bedde3ff62f3f25` |
| `experiments/035-exact-4man-count/gap_src_certs.jsonl.gz` | 32,032 | `92cd0d29cb951f7636ee1bac4b28b64010317814d0b7eaf0c97b17558d43c592` |
| `experiments/035-exact-4man-count/gap_tree_nodes.tsv.gz` | 7,203,469 | `a75e9b1ae964a4b2a551283bcac650088a5a62db65d9ec4ff470577f9a641bef` |
| `experiments/035-exact-4man-count/gap_tree_targets.tsv.gz` | 5,338,005 | `fd112507fe3a95062d2c696a0d2b04267431e0acd3446fe4127395bbc323e90c` |
| `D:\tools\tmp\s2_solve4\castling_all.tsv.gz` | 690,138 | `6acf6f4481dd2d7629144d7ca0c3e6587cba89615ea93b4633f69a4d69df3b7b` |
| `D:\tools\tmp\s2_solve4\psi_asymmetry_40.tsv` | 1,327 | `292953429d0622f235b2ec30573d04ddc268ca70a160df4ae227448d9d4355fc` |
| `D:\tools\tmp\s2_solve4\u_c1_canon.fens.gz` | 36,559 | `4f2c0f910db86e23558aebd5ed2123623115444d3389e897eb5ccf604ffa32b1` |
| `D:\tools\tmp\s2_solve4\u_1_canon.fens.gz` | 15,699,228 | `fe7b136e4fc47253ea6f304dd23db0b6548973ad8b7bdb2fd46361354c32c369` |
| `D:\tools\tmp\s2_solve4\u_2plus_canon.fens.gz` | 21,282 | `7fbd22457b23b3d64a148a57a646eda88516a86bf4bd01f3d84ec26708daebbf` |
| `D:\tools\tmp\s2_solve4\u_ep_canon.fens.gz` | 4,922 | `9b31cc12d416c0db449427f412f71365ed5e96f6ff72d3b77dcc74c01cc04b83` |
| `D:\tools\tmp\s2_solve4\gap_src_canon.tsv.gz` | 7,223,419 | `5f6f3c6fbc52f47343ef8c0684d36849ece74e5839017b5db56fc54631292836` |
| `D:\tools\tmp\s2_solve4\reach_ep.bin` | 50,568 | `eaadf3edf01016b42faac8031511c303cef9d3e2fa7851409dcd304f824d9844` |
