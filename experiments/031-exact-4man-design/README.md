# Experiment 031: Engineering Design for the Exact 4-Man Reachable Chess Position Count, `D1(4)`

- **Scope**: Design + exact combinatorial sizing ONLY (zero heavy 4-man enumeration run while the Level-2 big run is active).
- **Target**: Exact count **`D1(4)`** of all 4-man chess positions reachable by legal FIDE play from the standard starting position under project definition **D1** (`DECISIONS.md`: 4-field FEN = piece placement + side to move + historical castling rights + strictly legal en passant right). Combined with `D1(2) = 7,224` (`PROVEN`) and `D1(3) = 3,888,250` (`PROVEN` + `COMPUTED`, VERIFIED by V-K2 in C24), this completes the Level-3 exact count for **all positions with $\le 4$ men** (`D1(<= 4)`), which has never been published (`notes/tablebase-counts.md`, C20).
- **Coordinate Convention**: Throughout this document, squares are 0-indexed `(f, r)` with `f in {0..7}` (`a..h`), `r in {0..7}` (`rank 1..8`), `sq = 8r + f` (matching `experiments/023-exact-3man-count/solve3.cpp:16-17`). Dark squares satisfy `(f + r) % 2 == 0` (`a1 = (0,0)` dark); light squares satisfy `(f + r) % 2 == 1` (`h1 = (7,0)` light). White pawns advance `+r` (home `r=1`, promote `r=7`); Black pawns advance `-r` (home `r=6`, promote `r=0`).
- **Saved Computation Log**: `experiments/031-exact-4man-design/size_estimate4.py` $\to$ `experiments/031-exact-4man-design/size_estimate4_output.txt` (1 thread, `1.24 s` total wall time in `D:\tools\venv\Scripts\python.exe -I` with `python-chess 1.11.2`). Every exact number and witness check reported as `COMPUTED` below is recorded in that saved output.

---

## Executive Summary

1. **Exact 4-Man Static Universe Size (`COMPUTED` + `PROVEN`)**:
   - There are **`30` undirected 4-man material families** (15 of `K+2 vs K` + 15 of `K+1 vs K+1`; 20 pawnless + 10 pawn-bearing; 5 like-piece + 25 distinct-piece), expanding to **`55` directed signatures** (30 of `K+2 vs K` + 25 of `K+1 vs K+1`: 5 colour-symmetric + 25 asymmetric pairs) and `110` directed `(signature, stm)` slices (`55` canonical up to colour swap).
   - The **exact D1 static 4-man universe `S_4`** contains **`1,035,488,528` positions** (`~1.0355e9`):
     - No-castling, no-EP (`55` directed signatures): **`1,035,174,640`** (`713,028,288` pawnless + `322,146,352` pawn-bearing).
     - Castling-right (all `15` non-empty 4-bit masks; only `10` undirected families eligible): **`226,316`** (`168,176` STM-allowed + **`58,140` immediately proven 1-ply unreachable** by the general Castling STM Theorem).
     - Strictly legal D1 en passant (`KPvKP` only): **`87,572`** (`100%` of empty-origin/empty-target pseudo-legal EP captures are strictly legal under D1, `PROVEN`; of these, **`2,840` are immediately proven 1-ply unreachable** because the unmoved pawn checks the opponent king in the unique pre-push predecessor `y`, leaving `84,732` pre-push-legal states).
     - Both en passant and castling (`E&C`): **`0`** (`PROVEN`: requires $\ge 2$ pawns + $1$ rook + $2$ kings $= 5$ men).
   - **Independent Oracle Cross-Checks (`COMPUTED`, 100% EXACT TO THE LAST DIGIT)**:
     - **Kryukov's NULP / OEIS A318266(4)**: Burnside orbit reduction reproduces **`125,246,598 = 125,110,423 (none) + 113,158 (C, all 10/10 families exact) + 23,017 (E) + 0 (E&C)`** with **0 discrepancy across all 9 digits**! Along the way we discovered and quantified the exact convention difference on EP: NULP's `23,017` classes (`92,068` full positions) omit emptiness checks on `ep_sq` (`+382` classes / `+1,528` full where `wk` sits on `ep_sq`) and `orig_sq` (`+742` classes / `+2,968` full where `wk` or `bk` sits on `orig_sq`), exceeding D1's `21,893` classes (`87,572` full) by exactly `1,124` classes (`4,496` full).
     - **Syzygy `regular-stats.txt`**: Reproduces `KPvKP = 3,718,044`, `KRvKR = 1,347,906`, and ordered like-piece `KPPvK = 7,438,086` (`2 × 3,719,043`) exactly.
     - **Lippold (1996) Tables 1–2**: Reconciles **all `28 / 28` `comW`/`comB` cells** across all 14 tabulated 4-man endgames to **exact `0` residual** via closed-form capture and rank-1 promotion counts.

2. **Critical Symmetry Discovery & Memory Architecture (`PROVEN` + `COMPUTED`)**:
   - **Why $D_4$ (8×) MUST NOT be used for D1 reachability (`PROVEN`)**: Full $D_4$ symmetry holds for *static* legality of pawnless positions only; pawn promotion ranks (`rank 8` for White, `rank 1` for Black) break vertical flip, rotations, and diagonal reflections (already witnessed at 3 men in C24: `wBa1` corner checks are unreachable while their vertical mirrors `wBa8` are reachable via promotion).
   - **Exact maximum reachability symmetry group (`PROVEN`)**: Left-right mirror $\Psi$ (`f -> 7-f`) $\times$ colour-swap + vertical flip $\Phi$ (`W <-> B`, `r -> 7-r`, `stm -> !stm`, `K<->k`, `Q<->q`) = order **`4×` with ZERO fixed points** for all 30 no-castling families (both pawnless and pawn-bearing), and $\langle \Phi \rangle$ (order **`2×`**, zero fixed points) for castling.
   - **Recommended layout (`Arch A-LR`)**: `1,806` L-R canonical king pairs (`wk` on files `a..d`) $\times$ compact piece-pair index across 30 canonical families = **`333,257,568` flat slots** (`258,815,553` canonical static states): **`83.31 MB` at 2 bits/slot** (`333.26 MB` at 1 byte/slot) for the **ENTIRE 4-man universe simultaneously in RAM** (`< 1.1%` of 31.8 GB RAM)! The largest single family (`KBNvK`, `14,794,752` slots) is only **`3.70 MB` at 2 bits/slot (`14.79 MB` at 1 byte/slot)** — fitting inside the i5-12400F's **18 MB L3 cache**.

3. **Zero-Gap Airtight Certificate Architecture & Cost (`ESTIMATED`, calibrated to `solve3.cpp` & `build_proofs.py`)**:
   - **Acyclic 4-stage pipeline**: `Stage 1 (Castling 2-bit -> 1-bit + 5-man KR+Q vs KY BFS)` $\to$ `Stage 2 (No-Castling DAG: Level 2 [KPPvK, joint KPvKP+EP] -> Level 1 [8] -> Level 0 [20])` $\to$ `Stage 3 (1-ply retro + Theorem C1 on UNREACHED)` $\to$ `Stage 4 (3-tier GAP certifier: exact depth-d retro + C1 -> C++ bitboard A* 5-man steering from ~300 verified hubs -> texelutil fallback + python-chess replay)`.
   - **Zero unproven 5-man reachability lemmas**: Every reachable `GAP` source position receives a `python-chess`-replayable UCI proof suffix from a replayed hub game (no null moves); every unreachable position receives either Theorem C1 (`26,612` exact in `KBPvK`, plus newly discovered C1-descendant unreachables `W1a–W1c`), the Castling STM Theorem (`58,140`), or an exhaustive depth-$d$ retro refutation (covering 2-ply unreachables such as newly constructed `KPvKB` witness `W2`).
   - **Estimated end-to-end cost on this PC (i5-12400F, 31.8 GB RAM, 1.7 TB `D:`)**: **`~5–15 min` on 1 thread**, **`~1.5–4.5 min` on 10–12 threads** (after the big run finishes), peak RAM **`< 1 GB`**, compressed disk archive **`< 100 MB`**.

---

## 1. Exact Size Estimation of the 4-Man Universe `S_4`

### 1.1 Complete Material Signature Inventory (`PROVEN` + `COMPUTED`)

With 2 kings (`K, k`) and 2 non-king men chosen from `{Q, R, B, N, P}`:

| Grouping | Description | Undirected (up to $\Phi$) | Directed (W vs B distinct) | `(Directed, stm)` slices | Canonical `(Fam, stm)` up to $\Phi$ |
|---|---|---:|---:|---:|---:|
| **`K + 2 vs K`** (3-vs-1) | $\binom{5+2-1}{2} = 15$ unordered pairs `{A,B}`: 5 like (`QQ,RR,BB,NN,PP`) + 10 distinct (`QR,QB,QN,QP,RB,RN,RP,BN,BP,NP`); 10 pawnless + 5 pawn | **15** | **30** | 60 | 30 |
| **`K + 1 vs K + 1`** (2-vs-2) | 5 colour-symmetric (`QvQ,RvR,BvB,NvN,PvP`) + $\binom{5}{2} = 10$ unordered asymmetric pairs; 10 pawnless + 5 pawn | **15** | **25** (`5 + 10×2`) | 50 | 25 (`5×1 + 10×2`) |
| **Total** | 20 pawnless + 10 pawn-bearing; 5 like-piece + 25 distinct-piece | **30** | **55** | **110** | **55** |

*(This reconciles all published table counts: Syzygy and NULP list `30` 4-man tables, and `notes/tablebase-counts.md` §1.2 notes `25/30` match between old Syzygy and NULP — the 5 discrepancies are exactly the 5 like-piece `K+2 vs K` families `KQQvK, KRRvK, KBBvK, KNNvK, KPPvK`.)*

### 1.2 Exact No-Castling, No-EP Static Counts (`COMPUTED` via `size_estimate4.py`)

Method (`PROVEN` exact, $O(64)$ per king pair): Over all `3,612` non-adjacent `(wk, bk)` king pairs, precompute attack bitmasks to `bk`/`wk` with only `{wk, bk}` occupied, then add exact ray-prefix shielding counts along the 8 rays from `bk`/`wk` for slider checks blocked by the second piece. Burnside NULP classes use exact fixed-point enumeration on the `42` diagonal king pairs (for pawnless $D_4$, only `flip-D1` and `flip-D2` have fixed points; off-diagonal mirror pairs `{s, flip-D1(s)}` are fixed for unordered identical pieces in NULP but not in ordered Syzygy; for pawn tables, L-R mirror has `0` fixed points).

| Family | Dir | Sym (NULP) | One-Dir WTM | One-Dir BTM | Full (all dir) | NULP Classes | Syzygy Orbits |
|---|---:|---|---:|---:|---:|---:|---:|
| `KQQvK` | 2 | 8×2 | 2,828,560 | 6,830,292 | 19,317,704 | 1,208,031 | 2,415,063 |
| `KQRvK` | 2 | 8×2 | 6,911,296 | 13,660,584 | 41,143,760 | 2,571,940 | 2,571,940 |
| `KQBvK` | 2 | 8×2 | 7,698,432 | 13,660,584 | 42,718,032 | 2,670,227 | 2,670,227 |
| `KQNvK` | 2 | 8×2 | 8,245,296 | 13,660,584 | 43,811,760 | 2,738,690 | 2,738,690 |
| `KQPvK` | 2 | 2×2 | 6,547,394 | 10,249,464 | 33,593,716 | 8,398,429 | 8,398,429 |
| `KRRvK` | 2 | 8×2 | 4,162,592 | 6,830,292 | 21,985,768 | 1,374,940 | 2,748,851 |
| `KRBvK` | 2 | 8×2 | 9,366,840 | 13,660,584 | 46,054,848 | 2,878,883 | 2,878,883 |
| `KRNvK` | 2 | 8×2 | 9,905,048 | 13,660,584 | 47,131,264 | 2,946,334 | 2,946,334 |
| `KRPvK` | 2 | 2×2 | 7,877,172 | 10,249,464 | 36,253,272 | 9,063,318 | 9,063,318 |
| `KBBvK` | 2 | 8×2 | 5,082,028 | 6,830,292 | 23,824,640 | 1,489,788 | 2,978,430 |
| `KBNvK` | 2 | 8×2 | 10,875,504 | 13,660,584 | 49,072,176 | 3,067,466 | 3,067,466 |
| `KBPvK` | 2 | 2×2 | 8,633,230 | 10,249,464 | 37,765,388 | 9,441,347 | 9,441,347 |
| `KNNvK` | 2 | 8×2 | 5,749,652 | 6,830,292 | 25,159,888 | 1,573,368 | 3,145,616 |
| `KNPvK` | 2 | 2×2 | 9,149,450 | 10,249,464 | 38,797,828 | 9,699,457 | 9,699,457 |
| `KPPvK` | 2 | 2×2 | 3,613,342 | 3,824,744 | 14,876,172 | 3,719,043 | 7,438,086 |
| `KQvKQ` | 1 | 8×2 | 8,952,608 | 8,952,608 | 17,905,216 | 1,119,216 | 1,119,216 |
| `KQvKR` | 2 | 8×2 | 8,952,608 | 10,780,728 | 39,466,672 | 2,467,122 | 2,467,122 |
| `KQvKB` | 2 | 8×2 | 8,952,608 | 11,832,464 | 41,570,144 | 2,598,414 | 2,598,414 |
| `KQvKN` | 2 | 8×2 | 8,952,608 | 12,535,256 | 42,975,728 | 2,686,438 | 2,686,438 |
| `KQvKP` | 2 | 2×2 | 6,741,936 | 9,963,008 | 33,409,888 | 8,352,472 | 8,352,472 |
| `KRvKR` | 1 | 8×2 | 10,780,728 | 10,780,728 | 21,561,456 | 1,347,906 | 1,347,906 |
| `KRvKB` | 2 | 8×2 | 10,780,728 | 11,832,464 | 45,226,384 | 2,827,104 | 2,827,104 |
| `KRvKN` | 2 | 8×2 | 10,780,728 | 12,535,256 | 46,631,968 | 2,915,128 | 2,915,128 |
| `KRvKP` | 2 | 2×2 | 8,100,040 | 9,963,008 | 36,126,096 | 9,031,524 | 9,031,524 |
| `KBvKB` | 1 | 8×2 | 11,832,464 | 11,832,464 | 23,664,928 | 1,479,198 | 1,479,198 |
| `KBvKN` | 2 | 8×2 | 11,832,464 | 12,535,256 | 48,735,440 | 3,046,420 | 3,046,420 |
| `KBvKP` | 2 | 2×2 | 8,891,360 | 9,963,008 | 37,708,736 | 9,427,184 | 9,427,184 |
| `KNvKN` | 1 | 8×2 | 12,535,256 | 12,535,256 | 25,070,512 | 1,567,222 | 1,567,222 |
| `KNvKP` | 2 | 2×2 | 9,408,532 | 9,963,008 | 38,743,080 | 9,685,770 | 9,685,770 |
| `KPvKP` | 1 | 2×2 | 7,436,088 | 7,436,088 | 14,872,176 | 3,718,044 | 3,718,044 |
| **Total NC** | **55** | — | — | — | **1,035,174,640** | **125,110,423** | — |

- Pawnless (`20` families, `36` directed): `713,028,288` full / `44,573,835` NULP classes.
- Pawn-bearing (`10` families, `19` directed): `322,146,352` full / `80,536,588` NULP classes.
- **Oracle checks (`COMPUTED`)**: NULP E-C- = `125,110,423` (**exact match**); Syzygy `KPvKP = 3,718,044`, `KRvKR = 1,347,906`, `KPPvK = 7,438,086` (**all 3 exact match**).

### 1.3 Exact Castling-Right Static Counts (`COMPUTED` across all 15 non-empty masks)

With 4 men, at most 2 rooks exist, so only masks with `popcount(cr) in {1, 2}` are non-empty (`3` or `4` rights require $\ge 5$ men, `PROVEN`). Because no board mirror preserves castling rights and colour-swap $\Phi$ flips `stm` (zero fixed points), NULP unique classes equal **exactly `Full / 2`** for every castling family (`PROVEN`).

| Family | Masks Eligible | Full Static | STM-Allowed | STM-Rule Unreach (`PROVEN`) | NULP Calc | NULP Ref (`tablebase-counts.md`) | Match |
|---|---|---:|---:|---:|---:|---:|---|
| `kqrk` | `K,Q,k,q` | 21,356 | 21,356 | 0 | 10,678 | 10,678 | **EXACT** |
| `krrk` | `K,Q,k,q,KQ,kq` | 23,284 | 23,172 | 112 | 11,642 | 11,642 | **EXACT** |
| `krbk` | `K,Q,k,q` | 24,090 | 24,090 | 0 | 12,045 | 12,045 | **EXACT** |
| `krnk` | `K,Q,k,q` | 24,750 | 24,750 | 0 | 12,375 | 12,375 | **EXACT** |
| `krpk` | `K,Q,k,q` | 19,692 | 17,888 | 1,804 | 9,846 | 9,846 | **EXACT** |
| `kqkr` | `K,Q,k,q` | 21,414 | 11,920 | 9,494 | 10,707 | 10,707 | **EXACT** |
| `krkr` | `K,Q,k,q,Kk,Kq,Qk,Qq` | 22,982 | 11,920 | 11,062 | 11,491 | 11,491 | **EXACT** |
| `krkb` | `K,Q,k,q` | 24,268 | 11,920 | 12,348 | 12,134 | 12,134 | **EXACT** |
| `krkn` | `K,Q,k,q` | 24,932 | 11,920 | 13,012 | 12,466 | 12,466 | **EXACT** |
| `krkp` | `K,Q,k,q` | 19,548 | 9,240 | 10,308 | 9,774 | 9,774 | **EXACT** |
| **Total C** | **10 non-empty masks** | **226,316** | **168,176** | **58,140** | **113,158** | **113,158** | **EXACT** |

2-bit castling masks breakdown (`COMPUTED`):
- `KRRvK` (`cr = KQ`, `Ke1, Ra1, Rh1`): `95` static (`39` `wtm` STM-allowed + `56` `btm` STM-unreachable); exact mirror `KvKRR` (`cr = kq`): `95` static (`39` `btm` + `56` `wtm`). Total `190` (`78` allowed + `112` unreachable).
- `KRvKR` (`cr in {Kk, Kq, Qk, Qq}`): `2` static (`wtm, btm`) per mask = `8` static total (`4` NULP classes), **all `8/8` proven 1-ply unreachable**!

### 1.4 Exact En Passant Static Counts & NULP Reconciliation (`PROVEN` + `COMPUTED`)

Only `KPvKP` can carry an EP right at 4 men (`PROVEN`: requires $\ge 1$ White pawn + $\ge 1$ Black pawn + 2 kings $= 4$ men; hence `E&C = 0`).

| Category (`KPvKP` EP) | WTM | Full (W+B) | L-R × $\Phi$ Classes | Status / Explanation |
|---|---:|---:|---:|---|
| NULP raw EP (ignoring empty `ep_sq` / `orig_sq`) | 46,034 | 92,068 | **23,017** | **EXACT match** to Kryukov NULP `kpkp E = 23,017` |
| — Minus `wk` on `ep_sq` (illegal under D1/FIDE) | −764 | −1,528 | −382 | Pushed pawn cannot jump through `wk`; `wP` cannot capture own king |
| — Minus `wk` or `bk` on `orig_sq` (illegal under D1/FIDE) | −1,484 | −2,968 | −742 | Pushed pawn cannot start on a square occupied by a king |
| **D1 static EP (`ep_sq` & `orig_sq` empty)** | **43,786** | **87,572** | **21,893** | **100% strictly legal D1 EP (`PROVEN` + `COMPUTED`)** |
| — Pre-push `y` statically illegal (`bP` on rank 7 checks `wk`) | 1,420 | **2,840** | 710 | **Proven 1-ply unreachable** under D1 |
| — Pre-push `y` statically legal (and `0` fail 1-ply retro) | 42,366 | **84,732** | 21,183 | Reachable iff `y in REACHED(KPvKP_noEP)` (`PROVEN`) |

**Grand Total Static Universe `S_4` & NULP Check (`COMPUTED`)**:
- **D1 static universe `S_4`**: `1,035,174,640 (NC) + 226,316 (C) + 87,572 (D1 EP) + 0 (E&C) =` **`1,035,488,528`** (`~1.035489e9`).
- **After trivial 1-ply STM + pre-push EP filters**: `1,035,488,528 - 58,140 - 2,840 =` **`1,035,427,548`** (`-60,980` proven unreachable).
- **NULP / OEIS A318266(4) total**: `125,110,423 + 113,158 + 23,017 =` **`125,246,598`** (**exact match to all 9 digits**).

### 1.5 Zero-Residual Reconciliation with Lippold (1996) Tables 1–2 (`COMPUTED`)

In Lippold's model (`notes/tablebase-counts.md` §1.5), `comW`/`comB` equal our exact static counts plus closed-form extra "capture" positions (where the moved side stands on the square of the captured piece) and (in Table 2) rank-1 promoted pawns (`bP` on rank 1). All **`28 / 28` cells** across all 14 tabulated 4-man endgames reconcile to **`0` residual** (`size_estimate4_output.txt:100-117`):

- **`K+A+B vs K`** (`KRRvK, KBBvK, KBNvK`): `comW - OurWTM = S3_wtm(A)` (if `A=B`: `+175,168` for RR, `+193,284` for BB) or `S3_wtm(A) + S3_wtm(B)` (if `A!=B`: `+398,780` for BN); `comB - OurBTM = 0`.
- **`K+A vs K+B` pawnless** (`KQvKQ, KQvKR, KQvKB, KQvKN, KRvKR, KRvKB, KRvKN`): `comW - OurWTM = comB - OurBTM = +447,888 = 2 × 223,944` (`bk` or `bB` captured `wA`; mirror for `btm`).
- **`K+X vs K+P`** (`KQvKP, KRvKP, KBvKP, KNvKP`):
  - `comW - OurWTM = prom_r1_wtm(X) + 2 × 168,024 + 27,960` (`bP` on rank 1 without checking `bk`, plus `bk`/`bP` capturing `wX` on ranks 2–7, plus `bP` capture-promoting on rank 1: `+1,469,344 / +1,704,352 / +1,834,560 / +1,927,370`).
  - `comB - OurBTM = 165,912 + 168,024 = +333,936` (`wk` on ranks 2–7 capturing `bP` [`2,676 × 62`] + `wX` on ranks 2–7 capturing `bP`).

---

## 2. Memory Decomposition, Symmetry Analysis, and Indexing Architecture

### 2.1 Critical Symmetry Theorem: Why $D_4$ (8×) Is INVALID for D1 Reachability (`PROVEN`)

- **Trap (`PROVEN` by C24 counterexample)**: While $D_4$ (order 8) preserves *static* legality of pawnless positions, **it does NOT preserve D1 reachability**. Vertical reflection (`r -> 7-r`), 90°/180°/270° rotations, and diagonal reflections fail to preserve White's promotion rank (`r=7`) and Black's promotion rank (`r=0`).
  - Witness (already in C24): `8/8/8/8/8/8/6k1/K6B b - -` (`wBh1`, non-promotion corner) is 1-ply unreachable, whereas its vertical mirror `K6B/6k1/8/8/8/8/8/8 b - -` (`wBh8`, promotion corner) is reachable via `g7xh8=B+` / `h7-h8=B+`. Likewise at 4 men, `KRRvK` double checks exist **only** via promotion on rank 8/1 (`W5`), breaking $D_4$.
- **Exact Maximum Symmetry Group of D1 Reachability (`PROVEN`)**:
  1. **Left-right mirror $\Psi$ (`f -> 7-f`, preserving ranks, colours, `stm`, EP file)**: preserves all FIDE non-castling transitions, promotion ranks, pawn directions, EP legality, and C1 corners (`a1+b2 <-> h1+g2`, `a8+b7 <-> h8+g7`). Order `2`, **zero fixed points** on an $8 \times 8$ board. Broken only by castling (`e1 <-> d1`).
  2. **Colour swap + vertical flip $\Phi$ (`W <-> B`, `r -> 7-r`, `stm -> !stm`, `K<->k`, `Q<->q`, EP rank `3 <-> 6`)**: preserves all FIDE transitions (including castling and EP), promotion ranks, and C1 corners (`a1+b2 <-> a8+b7`). Order `2`, **zero fixed points** (`stm` always flips).
  - **Group**: $\langle \Psi, \Phi \rangle \cong C_2 \times C_2$ (exact **`4×`**, zero fixed points) for all no-castling + EP states (pawnless AND pawn-bearing); $\langle \Phi \rangle \cong C_2$ (exact **`2×`**, zero fixed points) for all castling-right states.
- **Zero-Assumption Proof Strategy for $\Psi$ and $\Phi$ (`PROVEN`)**: Because FIDE transitions are strictly equivariant under $\Phi$ (and no-castling transitions under $\Psi$), retrograde unreachability of depth $d$ is trivially invariant under $\Psi$ and $\Phi$. For constructive reachability, instead of relying on an abstract tempo-shift lemma for $\Phi$ or opening-asymmetry lemma for $\Psi$ (`Qd1/Ke1`), we explicitly generate and replay full FIDE-legal proof games from `S_0` for **all 4 images** `{s, Ψ(s), Φ(s), Ψ(Φ(s))}` of every canonical no-castling seed and every canonical `GAP_src` entry (and both `{s, Φ(s)}` for castling). By transition equivariance, this constructively certifies all 4 (or 2) mirror copies of the BFS graph with **zero unproven symmetry axioms**.

### 2.2 Flat `kk`-Indexed Bitset/Byte Layout (`COMPUTED`)

For any no-castling family under **Arch A-LR** ($\Psi \times \Phi$, recommended):
- Canonicalize every state in 3 instructions: if `file(wk) >= 4`, apply $\Psi$ (`f -> 7-f` to all 4 pieces + `ep_file`). This uniquely maps `(wk, bk)` to an index `kk_id in 0..1805` (`32` left-half `wk` squares $\times$ non-adjacent `bk` = **`1,806` exact canonical king pairs**, zero tie-breakers!).
- For the 5 colour-symmetric families (`KQvKQ, KRvKR, KBvKB, KNvKN, KPvKP`), either keep only `stm = w` (canonicalizing `stm = b` via $\Phi$: `swap(wk,bk)` + `r -> 7-r` + `swap(s1,s2)` + `stm = w`, saving `33.75M` slots) or keep both `stm` during BFS and assert `count(wtm) == count(btm)` as a built-in self-check.
- Piece-pair index `p_id` (given ordered or unordered valid squares):
  - **Distinct pawnless** (`12` asym + `4` sym): `s1 * 64 + s2` (`4,096` slots).
  - **Identical pawnless** (`KQQvK, KRRvK, KBBvK, KNNvK`): canonicalize `s1 < s2`, triangular index `s2 * (s2 - 1) / 2 + s1` (`2,016` slots).
  - **1-pawn** (`8` families): `non_pawn_sq * 48 + (pawn_sq - 8)` (`3,072` slots).
  - **2-pawn same-colour** (`KPPvK`): `p1 < p2 in 0..47`, triangular index `p2 * (p2 - 1) / 2 + p1` (`1,128` slots).
  - **2-pawn opposite-colour** (`KPvKP`): `(wp - 8) * 48 + (bp - 8)` (`2,304` slots), plus a dedicated array of `1,806 × 14 = 25,284` flat slots (`6.3 KB` @ 2b / `25 KB` @ 1B) holding the exact `21,893` canonical D1 static `KPvKP_EP` states (`stm = w`, `file(wk) < 4`, 14 ordered adjacent `(f, wf)` file pairs).

| Architecture | Symmetry | Total Flat Slots (30/55 fam) | RAM @ 2 bits/slot | RAM @ 1 byte/slot | Largest Family @ 2b / 1B | % of 31.8 GB RAM (@ 1B) |
|---|---|---:|---:|---:|---:|---:|
| **Arch A-LR (min, RECOMMENDED)** | $\Psi \times \Phi$ (`4×`, `1,806` kk, `1` stm on sym) | **333,257,568** | **83.31 MB** | **333.26 MB** | **3.70 MB / 14.79 MB** (`KBNvK`, fits in 18 MB L3!) | **1.05%** |
| Arch A-LR (2 stm on sym) | $\Psi \times \Phi$ (`1,806` kk) | 367,008,096 | 91.75 MB | 367.01 MB | 3.70 MB / 14.79 MB | 1.15% |
| Arch A ($\Phi$ only, clean-room verifier) | $\Phi$ (`2×`, `3,612` kk, `1` stm on sym) | 666,515,136 | 166.63 MB | 666.52 MB | 7.40 MB / 29.59 MB | 2.10% |
| Full No-Sym (no symmetry at all) | None (`55` directed, `3,612` kk) | 1,333,030,272 | 333.26 MB | 1,333.03 MB | 7.40 MB / 29.59 MB | 4.19% |

**Why Arch A-LR at `2 bits/slot` (or `1 byte/slot`) is ideal**: Even storing **all 30 no-castling families simultaneously at 1 byte/slot** (`bit0 = static_valid`, `bit1 = reached`, `bit2 = retro1_ok`, `bit3 = gap_settled`) plus the `25,284`-slot `KPvKP_EP` array (`25 KB`) uses only **`333.3 MB`** of RAM (`~1.05%` of 31.8 GB)! Processing one family at a time (or 6–10 families in parallel across CPU cores) keeps each active family's working bitset (`3.70–14.79 MB`) inside the i5-12400F's **18 MB L3 cache**, avoiding DRAM latency bottlenecks. Castling (`113,158` canonical states) uses `< 1 MB`.

---

## 3. Complete Algorithm & Airtight Certificate Architecture for `D1(4)`

### 3.1 Acyclic 4-Stage Pipeline Overview

All in-`S_4` transitions that change castling mask or pawn count are strictly monotone non-increasing (`castling bits: 2 -> 1 -> 0`; `pawns: 2 -> 1 -> 0`). Therefore the entire 4-man state space decomposes into a **strictly acyclic DAG** with zero cross-stage feedback loops (`PROVEN`):

```
Stage 1: Castling S_4 (113,158 canonical Phi states)
  1a. 2-bit masks: KRRvK (cr=KQ: 39 static wtm via 5-man KRR+Q vs K BFS; 56 btm STM-unreach)
                   KRvKR (cr=Kk,Kq,Qk,Qq: 4 canonical classes, all STM-unreach)
        |-- (rook move loses 1 right) --> 1b
        |-- (king move / O-O / O-O-O) --> Stage 2 (KRRvK no-castling)
  1b. 1-bit masks (K, Q):
        - K+R+X vs K (5 families): 4-man BFS inside K+R_fixed+X vs K (incl. KRPvK -> K{Q,R,B,N}RvK prom!);
          unreached states go through castling retro1 + castling GAP certifier including 5-man
          castling-preserving capture, capture-promotion, and 5-man EP predecessors (e.g. W7)!
        - KRvKY (5 families): stm=b 100% STM-unreach; stm=w certified via 5-man BFS (Ke1,Rh1 fixed + wQ + bk + Y),
          where KR+Q vs KP ALSO emits bP x wQ = {Q,R,B,N} capture-promotions into KRvK{Q,R,B,N} (e.g. W6)!
        - Castling retro1 (incl. capture-promotions & 5-man captures/EP) + castling GAP certifier (zero gap!)
        |-- (king move / unmoved rook move / O-O / O-O-O) --> Stage 2 (No-Castling S_4)

Stage 2: No-Castling + EP Forward BFS (Arch A-LR: 258,815,553 canonical states)
  Level 2 (2 pawns, 2 families — run in parallel):
    - KPPvK (36 seeds) --[quiet prom]--> Level 1 (KQPvK, KRPvK, KBPvK, KNPvK)
    - KPvKP + KPvKP_EP JOINT BFS (104 seeds; mandatory double-push -> EP redirection!)
        --[quiet prom]--> Level 1 (KQvKP, KRvKP, KBvKP, KNvKP)
  Level 1 (1 pawn, 8 families — run in parallel):
    - 4 of K+X+P vs K + 4 of K+X vs K+P (80 seeds + Level-2 prom landings + Stage-1 castling landings)
        --[quiet prom]--> Level 0 (20 pawnless families)
  Level 0 (0 pawns, 20 families — run in parallel):
    - 20 pawnless families (31 seeds + Level-1 prom landings + Stage-1 castling landings)

Stage 3: Complete 1-Ply Retrograde Check + Theorem C1 on UNREACHED = S_4 \ REACHED_BFS
  - Mark all 26,612 C1 positions (U_C1) in KBPvK.
  - For every remaining unreached state x: test ALL 4-man & 5-man statically legal 1-ply predecessors y
    (quiet, capture, quiet/cap-prom, 5-man EP with pre-push check, un-castling), rejecting any y that
    violates Theorem C1 or the Castling STM Theorem -> partitions UNREACHED into U_1 and GAP.
  - Soundness self-check: also run retro1 on a 1% sample of REACHED_BFS (must yield 0 failures!).

Stage 4: 3-Tier Airtight GAP Certifier (target: GAP_final = 0)
  - Tier 1: Exact 2-ply (and depth-d) retro refutation + C1/STM pruning -> extracts U_2+;
            decompose remaining GAP into source SCCs (GAP_src) under 4-man forward moves.
  - Tier 2: Pre-build & replay ~300 verified 5-man hubs (mostly +enemy N); run native C++ bitboard A*
            5-man steering from hub -> y --(cap)--> x for every x in GAP_src (plus mirror copies);
            replay 100% of suffixes in python-chess; run Pass-2 forward BFS from certified GAP_src!
  - Tier 3: Fallback on any tiny residual GAP_hard (cap in {B,R,Q,P}, 2-ply reverse y, texelutil -j 1
            with C25 replay-only rule, depth-3/4 retro). If GAP_final > 0, emit honest interval [L_min, L_max].
```

### 3.2 Complete Within-Signature Seed Coverage (`PROVEN` complete for all quiet-move invariants)

Every invariant of non-capturing, non-promoting 4-man moves must have a verified seed in each component so no bulk reachable component leaks into `GAP` (note: both $\Psi$ [`f -> 7-f`] and $\Phi$ [`r -> 7-r`] invert square colour `(f+r) mod 2`, so seeding every colour class explicitly before canonicalizing ensures complete coverage regardless of parity flips):
1. **Bishop square-colour invariant** (`31` canonical-direction seeds = `7` on 4 symmetric + `24` on 16 asymmetric $\to$ `55` directed):
   - Single-bishop pawnless (`6` asymmetric families: `KQBvK, KRBvK, KBNvK, KQvKB, KRvKB, KBvKN`): `2` seeds each (`L, D`) = `12` (`24` directed).
   - Two same-colour bishops (`KBBvK`, asymmetric): `3` seeds (`LL, DD, LD`; `LL`/`DD` via promotion in their proof games, also reached from `KBPvK` promotions; `6` directed).
   - Two opposite-colour bishops (`KBvKB`, colour-symmetric): `4` seeds (`wL-bL, wL-bD, wD-bL, wD-bD`; note $\Phi$ pairs `wL-bL <-> wD-bD` while fixing `wL-bD` and `wD-bL` [`3` $\Phi$-orbits], and $\Psi$ pairs `wL-bD <-> wD-bL` [`2` $\Psi\times\Phi$-orbits]).
   - Non-bishop pawnless (`3` symmetric + `9` asymmetric = `12` families): `1` seed each = `12` (`21` directed).
2. **1-pawn file invariant (`8` asymmetric families, `80` canonical-direction $\to$ `160` directed)**:
   - `6` non-bishop 1-pawn families (`KQPvK, KRPvK, KNPvK, KQvKP, KRvKP, KNvKP`): `8` files (`a..h`, pawn on home rank `r=1` or `r=6`) = `48` (`96` directed).
   - `2` bishop + pawn families (`KBPvK, KBvKP`): `8 files × 2 bishop colours = 16` each (placing `B` on `c4`/`d4`, never in a C1 corner!) = `32` (`64` directed).
3. **2-pawn same-colour (`KPPvK`, asymmetric, `36` canonical-direction $\to$ `72` directed)**:
   - Distinct files `{f1, f2}` (`f1 < f2`, $\binom{8}{2} = 28$): both pawns on rank 2 `(f1, 1), (f2, 1)` $\to$ covers all `(r1, r2) in {1..6}^2`.
   - **Doubled pawns** on same file `f` (`8` files): pawns on `(f, 1)` and `(f, 2)` (reached by 1 capture onto `(f, 2)`) $\to$ covers all `1 <= r1 < r2 <= 6`.
4. **2-pawn opposite-colour (`KPvKP`, colour-symmetric, `104` directed) — completely resolving Lippold's swapped-pawn case (`PROVEN`)**:
   - Distinct files `wf != bf` (`8 × 7 = 56`): `wP` on `(wf, 1)`, `bP` on `(bf, 6)` $\to$ covers all `(wr, br) in {1..6}^2` (including crossed/passed pawns).
   - Same file `wf = bf = f`, normal order `wr < br` (`8` files): `wP` on `(f, 1)`, `bP` on `(f, 6)` $\to$ covers all `1 <= wr < br <= 6`.
   - Same file `wf = bf = f`, **swapped (inverted) order `wr > br`** (`8 × 5 = 40` seeds): because `wP` can only move up and `bP` only down, the minimal elements of `{(wr, br) : 1 <= br < wr <= 6}` under quiet pushes are **all 5 adjacent swapped pairs `(wP on (f, r+1), bP on (f, r))` for `r in {1, 2, 3, 4, 5}`** (ranks 2..6). Every adjacent pair is reachable from `S_0` via a single pawn capture onto `(f, r+1)` or `(f, r)`, and forward pushes from these 5 minimal pairs cover 100% of all swapped pairs on file `f`!
5. **Castling seeds (`53` canonical under $\Phi$ $\to$ `106` directed)**:
   - `KRRvK (cr=KQ)` + mirror (`kq`): `2` 5-man seeds (`Ke1, Ra1, Rh1, wQ vs bk` + mirror).
   - `K+R+X vs K` (`cr in {K,Q,k,q}`): per mask, `3` (`Q,R,N`) + `2` (`B` light/dark) + `8` (`P` files `a..h`) = `13` $\times 4 = 52$ directed (`26` canonical under $\Phi$).
   - `KRvKY` 5-man castling BFS (`Ke1, R` fixed + `wQ + bk + Y`, `cr in {K,Q,k,q}`): per mask, `3 + 2 + 8 = 13` $\times 4 = 52$ directed (`26` canonical under $\Phi$).

Total seeds: **`251` canonical-direction no-castling** (`391` directed covering all $\Psi$-mirrors and both colours of asymmetric families, plus `111` optional $\Phi$-mirrors of symmetric seeds if replaying both sides explicitly) + **`106` directed castling (`53` canonical)** = **`497` directed seeds** (`~608` with symmetric $\Phi$-mirrors). All are built and replayed from `S_0` in `python-chess` in `< 50 s`.

---

### 3.3 Deep Analysis of All 4-Man Legality & Reachability Subtleties

#### A. Castling at 4 Men (`PROVEN` + `COMPUTED`)

**Theorem (General Castling STM Rule, `PROVEN`)**: *At any piece count $k$, if side $S$ holds at least one castling right and every man of side $S$ on the board is unmoved by necessity (its king on `e1`/`e8`, its castling-right rook(s) on `a1`/`h1` or `a8`/`h8`, and any pawn of $S$ on its home 2nd/7th rank), then $S$ cannot have made the immediately preceding move; hence `stm` MUST equal $S$.*

Applied to all 4-man castling states (`226,316` static), this yields **4 exact corollaries** (removing **`58,140`** states immediately, `COMPUTED`):
1. **`KRvKR` with 2 rights (`cr in {Kk, Kq, Qk, Qq}`)**: Both sides have only unmoved `K+R` $\implies$ **all `8/8` static states unreachable** regardless of `stm`.
2. **`KRRvK` with 2 rights (`cr = KQ`, mirror `kq`)**: All 3 owner pieces (`Ke1, Ra1, Rh1`) are unmoved $\implies$ **all `112` (`56 × 2`) opponent-to-move states unreachable**. The **`78` (`39 × 2`) owner-to-move states** are entered via `opp_K x own_Q` from a 5-man `KRR+Q vs K (cr=KQ)` BFS (`61 × 60 × 2 = 7,320` slots); all 39 squares `{b..g} × {2..8} \ {d2,e2,f2}` are connected, so all `78` are expected reachable (`CONJECTURED`, verified constructively by Stage 1a).
3. **`KRvKY` (`Y in {Q,R,B,N,P}`) with 1 right (`cr in {K,Q}`, mirror `k,q`)**: White has only unmoved `Ke1 + R` $\implies$ **all `56,216` (`56,224` from Table 1.3 minus the `8` two-bit `KRvKR` states above) opponent-to-move states unreachable** (even though Black has a mobile piece `Y`, Black did not make the last move!). Every reachable `stm = w` state (`56,920` static across all 5 families) must be entered by a **5-man capture** (`bk` or `Y` capturing White's last mobile piece, `bP` EP-capturing a White pawn, or **`bP` capture-promoting onto rank 1**), certified by Stage 1b's 5-man BFS (`Ke1, Rh1` fixed + `wQ` + `bk` + `Y`, `~454k` states per `(cr, Y)`), where `KR+Q vs KP` explicitly emits all `bP x wQ = {Q,R,B,N}` capture-promotions into `KRvK{Q,R,B,N} (cr=K/Q, stm=w)` and castling `retro1` checks capture-promotions! **Capture-promotion witness `W6`** (`COMPUTED`, `size_estimate4_output.txt:139`): `8/8/8/8/8/8/6k1/4K1rR w K -` (`KRvKR`, `cr=K`, `stm=w`) has **`0` non-promotion** 5-man `KR+Q vs KR` predecessors and **`4` capture-promotion** predecessors (`h2xg1=R+` taking `Q/R/B/N` on `g1`, plus `Q` twin `4K1qR` and `cr=Q` mirrors `Rr2K3`/`Rq2K3` via `a2xb1=`). **Unreachability subtlety**: Even with `stm = w`, some `KRvKY (cr=K)` states are **1-ply unreachable** due to impossible checks by `Y` onto `Ke1` — **verified witness `W4`** (`COMPUTED`): `8/8/1k6/b7/8/8/8/4K2R w K -` (`0` castling-preserving 1-ply predecessors: `ba5` checks `Ke1` along `a5-e1`, `b6` is blocked by `bk`, and `bk` cannot have uncovered `a5-e1`).
4. **`K+R+X vs K` (`X in {Q,R,B,N,P}`) with 1 right (`cr in {K,Q}`, mirror `k,q`)**: Contrast with 3-man `KRvK`! Because `X` is mobile, **opponent-to-move (`stm = b`) IS REACHABLE** for most positions, EXCEPT:
   - **`KRPvK` with `wP` on rank 2 and `stm = b`**: All 3 White men are unmoved $\implies$ **all `1,804` states 1-ply unreachable**.
   - **Impossible discovered checks by unmoved `Rh1`/`Ra1` when `stm = b`**: Because `Ke1` and `Rh1` cannot move, `X` MUST have discovered the check from a square strictly between `Rh1` and `bk`. This is impossible whenever `bk` is adjacent to `Rh1` (`g1, h2`) or `X` cannot reach its current square from `(h1, bk)` in 1 move (including `h7xg8=X+` for `bk=h8`). **Verified witness `W3`** (`COMPUTED`): `8/8/8/7k/8/8/8/R3K2R b K -` (`KRRvK` with `cr = K` only, `R_other = a1`, `bk = h5` checked by unmoved `Rh1`, `0` castling-preserving 1-ply predecessors).
   - **5-man capture-discovery castling GAP**: Some reachable `K+R+X vs K (cr=K/Q, stm=b)` positions have **0** 4-man quiet predecessors inside `K+R+X vs K (cr=K/Q)` and are entered only via a 5-man castling-preserving capture, capture-promotion, or EP capture — **verified witness `W7`** (`COMPUTED`, `size_estimate4_output.txt:140`): `8/8/8/8/8/6Pk/8/4K2R b K -` (`KRPvK`, `cr=K`, `stm=b`: `0` 4-man quiet predecessors, `5` five-man capture-discovery predecessors `h2xg3+` uncovering `Rh1` check). Therefore Stage 1b's castling `retro1` and GAP certifier explicitly enumerate 5-man castling-preserving captures, capture-promotions, and 5-man EP captures (enforcing castling immobility of `Ke1` and the unmoved rook), settling all such states through Tiers 1–3!
   - Note distinctness of masks: `(Ke1, Ra1, Rh1, bk)` carries 4 distinct D1 states (`-`, `K`, `Q`, `KQ`), and `KRPvK (cr=K/Q)` emits castling-preserving quiet promotions into `K{Q,R,B,N}RvK (cr=K/Q)`.
   - **Castling transit check vs 3-man**: In `KRvKY`, checking legality of `O-O`/`O-O-O` (both forward in Stage 1 and backward in 1-ply un-castling) MUST check that `e1,f1,g1` (or `e1,d1,c1`) are not attacked by `bk` **nor by Black's piece `Y`**, and `f1,g1` (or `b1,c1,d1`) contain neither `bk` nor `Y` (`b1` may be attacked, just empty).

#### B. En Passant at 4 Men (`PROVEN` + `COMPUTED`)

1. **100% Strict D1 Legality in `KPvKP` (`PROVEN`)**: After `wP` on `(wf, 4)` executes the EP capture onto `(f, 5)` removing `bP` on `(f, 4)`, Black's **only** remaining piece is `bk`, which is non-adjacent to `wk` by static legality; hence `wk` can never be in check after the capture. Pinned-pawn and rank-exposure EP failures first appear at $k = 5$ men.
2. **Unique Predecessor Equivalence (`PROVEN`)**: No 5-man capture can create an EP right. Thus a D1 static EP state `x` (`87,572` total) has a **unique** 1-ply predecessor `y` in `KPvKP_noEP` (putting the pushed pawn back on rank 7/2 with `stm` flipped). Exactly **`2,840`** have a statically illegal `y` (`bP` on rank 7 attacks `wk`, or mirror); the remaining **`84,732`** are D1-reachable iff `y in REACHED(KPvKP_noEP)` (and `0 / 42,366` fail 1-ply retro, `COMPUTED`).
3. **Mandatory EP Redirection in `KPvKP` BFS & Retro (`PROVEN`, critical bug prevention!)**:
   - In `KPvKP_noEP` forward BFS, if `bP` double-pushes `(f, 6) -> (f, 4)` while `wP` stands on `(f ± 1, 4)`, FIDE/D1 rules **mandate** `ep = (f, 5)`; the edge MUST target `KPvKP_EP`, **NEVER** `KPvKP_noEP`! Conversely, popping `KPvKP_EP` emits all legal non-EP quiet moves back into `KPvKP_noEP`. Hence `KPvKP_noEP` and `KPvKP_EP` are solved together in **one joint BFS**.
   - Symmetrically, in 1-ply retro for `KPvKP_noEP`, double pawn pushes that land adjacent to an enemy pawn MUST be forbidden as predecessors of `ep = -` states.
4. **5-Man EP Un-Captures into 4-Man States**: A 5-man EP capture can enter any `K+X+P vs K` or `K+P vs K+Y` state (`wP` on rank 6, `stm=b`, or mirror). When Stage 3 tests a 5-man EP un-capture `y -> x`, it MUST verify not only static legality of `y` (`ep_sq` and `orig_sq` empty; `bk` not in check in `y`), **but also static legality of the unique pre-push 5-man board `z`** (`wk` not attacked in `z` by the unmoved `bP` on `orig_sq` **nor by Black's piece `Y`** in `K+P vs K+Y`).

#### C. Isolated Illegality, C1-Descendants, Double Checks, and Multi-Ply Deadlocks (`PROVEN` + `COMPUTED`)

1. **Theorem C1 (`KBPvK`, `26,612` exact static positions, `COMPUTED`)**: `(wBa1, wPb2)`, `(wBh1, wPg2)`, `(bBa8, bPb7)`, `(bBh8, bPg7)` (`4 × (3,271 otm + 3,382 opp) = 13,084 otm + 13,528 opp`). These possess infinite king-shuffle backward chains, so no finite-depth retro check can refute them; they are marked directly via proven Theorem C1 (`CLAIMS.md` C1).
2. **NEW Discovery — C1-Descendant Unreachables in `KBPvK` (`PROVEN` + `COMPUTED`)**: Positions outside C1 whose **only** statically legal 1-ply predecessors violate C1! Whenever `wBa1` checks `bk` along `a1-h8` (`bk in {d4..h8}`), `wK` cannot uncover from `b2..`, and `wP` sits on `b3`, `b4`, `a3`, or `c3`, the only legal last moves are `b2-b3+`, `b2-b4+`, `b2xa3+`, or `b2xc3+` — **every predecessor `y` (4-man or 5-man) has `(wBa1, wPb2)`!** Verified in `python-chess` (`size_estimate4_output.txt:132-134`):
   - `W1a`: `8/8/8/8/3k4/1P6/8/B3K3 b - -` $\to$ `1` static 1-ply pred (`b2b3`), `100%` C1-unreachable.
   - `W1b`: `8/8/8/8/1P1k4/8/8/B3K3 b - -` $\to$ `1` static 1-ply pred (`b2b4`), `100%` C1-unreachable.
   - `W1c`: `8/8/8/8/3k4/P7/8/B3K3 b - -` $\to$ `5` static 5-man capture preds (`b2xa3` taking `Q/R/B/N/P`), `100%` C1-unreachable.
   - **Defense**: Because Theorem C1 holds at **all** piece counts $k$, applying `is_C1_unreachable(y)` to **every candidate predecessor `y`** inside Stage 3 (1-ply retro) and Stage 4 (depth-$d$ retro) automatically refutes all C1-descendants in $O(1)$!
3. **Double Checks (`K+2 vs K`, `PROVEN`)**:
   - `KNNvK` and `KPPvK`: **`0`** reachable double checks (no slider to discover).
   - `KBBvK`: **`0`** reachable double checks — not even via promotion! (*Proof*: Let `prev = (f_p, r_p)` lie strictly between `wB2` and `bk = (f_k, r_k)` on diagonal $D_1$ (`f_p - r_p = f_k - r_k`, `f_p != f_k`). First, `wB1` and `wB2` cannot check along **collinear opposite rays** of $D_1$: a bishop moving from `prev` along $D_1$ cannot jump over `bk` (nor land on `wB2`), and a rank-7 pawn at `prev = (f_p, 6)` promotes to `r = 7`, which lies either on `bk`'s rank (`r_k = 7`, not diagonal) or on the same side of `bk` as `wB2` (`r_k <= 5`, never on the opposite ray of $D_1$ nor on `wB2`). Second, `wB1` cannot check along the **perpendicular diagonal** $D_2$ (`f + r = f_k + r_k`): (1) if `wB1` moved from `prev`, its perpendicular diagonal $D_\perp$ satisfies `f + r = f_p + r_p = f_k + r_k + 2(f_p - f_k) != f_k + r_k`, so $D_\perp \parallel D_2$ and $D_\perp \cap D_2 = \emptyset$; (2) if a pawn on `prev = (f_p, 6)` promoted to `wB1` on `b1 = (f_1, 7)` with `r_k <= 5` (`wB2` on `r=7`), reaching $D_2$ requires `f_1` on the opposite side of `f_k` from `f_p`, forcing `|f_1 - f_p| = (6 - r_k) + (7 - r_k) = 13 - 2r_k >= 3 > 1`, impossible for a pawn promotion!)
   - `KRRvK`: double checks are reachable **only** via promotion on rank 8/1 (**verified witness `W5`**, `COMPUTED`: `2Rk4/8/8/8/8/8/8/3R1K2 b - -` via `d7xc8=R++` from `2nk4/3P4/8/8/8/8/8/3R1K2 w - -`).
   - All other `K+2 vs K` families (`KQQ, KQR, KQB, KQN, KQP, KRB, KRN, KRP, KBN, KBP`): Stage 3's complete 1-ply retro (testing quiet, capture, quiet/cap-promotion, 5-man EP, and un-castling) handles every double check without hardcoded geometric tables.
4. **Multi-Ply Retro-Unreachable Deadlocks (`PROVEN` + `COMPUTED`)**:
   - Beyond `~3,000+` 4-man generalizations of C24's 12 two-ply `KBK` positions (adding a 4th White piece to `8/8/8/8/8/8/2K5/kB6 w - -`), 4-man chess introduces **new 2-ply mechanisms with pawns** — **verified witness `W2`** (`COMPUTED`, `size_estimate4_output.txt:135`): `8/8/8/8/8/1k6/bP6/K7 b - -` (`KPvKB`: `wPb2` unmoved, `wKa1` must come from `b1` giving `5` statically legal 1-ply preds `y` [1 quiet + 4 captures on `a1`], and in all 5 `bBa2` gives an adjacent non-promotion diagonal check to `wKb1` with both diagonal neighbours `b1, b3` occupied by the kings $\implies$ `0` 2nd-ply predecessors!).
   - Stage 4 Tier 1 runs an **exact, depth-general retrograde refuter** ($d = 2$, escalating to $d = 3, 4, \dots$ on any unresolved tail) enumerating all explicit captured piece types `cap_pt in {Q, R, B, N, P}` (excluding `P` on ranks 1/8) plus C1 + Castling-STM pruning on every ancestor board.

#### D. Soundness of 5-Man Capture Predecessors — 3-Tier Airtight GAP Architecture

**Why naive 5-man predecessor acceptance is UNSOUND (`PROVEN`)**: At 4 men, an unreached position `x` can have statically legal 5-man capture predecessors `y` that are **themselves unreachable** — e.g. `W1c` (all 5 five-man predecessors violate C1), `W2` (4 of its 5 predecessors are 5-man captures with blocked adjacent bishop checks), or 5-man retro-stalemates/double checks. Therefore **existence of a statically legal 5-man capture predecessor MUST NEVER be used as a reachability certificate.**

Instead, Stage 4 settles `GAP = S_4 \ REACHED_BFS \ U_1 \ U_C1` via **three strictly constructive / formally sound tiers**:
- **Tier 1 (Exact Depth-$d$ Retro Refutation + Source-SCC Reduction)**:
  1. Run exact 2-ply retro (with explicit `cap_pt`, C1, and Castling-STM pruning) on all `GAP` states $\to$ moves all 2-ply unreachables to `U_2`.
  2. Build the induced subgraph of 4-man forward quiet/promotion moves on remaining `GAP`, and find its source strongly connected components (`GAP_src`, picking 1 representative per source SCC). Any descendant in `GAP \ GAP_src` is automatically certified once its source is certified (generalizing `023`'s 16 `KPK otm=1` GAP positions).
- **Tier 2 (Native C++ Constructive 5-Man Hub + Bitboard A\* Steering)**:
  1. Pre-build and replay from `S_0` in `python-chess` **~300 verified 5-man hub games** (`clear_board_to` from `build_proofs.py` extended to 5 men, adding one enemy **Knight** `N` — which occupies all 64 squares, never creates long-range slider pins, and cannot be corner-trapped — covering all `(family, pawn files, bishop colours)` combinations, plus ~20 hubs with enemy `B/R/Q/P` for rare cases).
  2. For each `x in GAP_src`, enumerate its cleanest statically legal 5-man capture/cap-prom/EP predecessor `y --(last_mv)--> x` (preferring `cap_pt = N`, neither king in check, non-C1, non-corner) and run a **native C++ bitboard weighted A\* search** (`> 10^6` nodes/s, ~`0.3–1.0 ms` per position) inside 5-man quiet moves from the verified hub `H(y)` to `y`, outputting compact certificate `(hub_id, suffix_uci, last_mv)`.
  3. **100% Independent Replay**: Replay every hub prefix once from `S_0` in `python-chess 1.11.2` (zero null moves!), then replay **100%** of `(suffix_uci + [last_mv])` from the cached hub `chess.Board` to verify exact 4-field FEN match! (Also generate mirror certificates for $\Psi, \Phi, \Psi\Phi$ so no unproven symmetry axiom is needed.)
  4. Feed all certified `GAP_src` states into **Pass-2 Forward BFS** inside `S_4` to certify all `GAP \ GAP_src` descendants.
- **Tier 3 (Hard-Tail Fallback & Honesty Invariant)**:
  - Any tiny residual `GAP_hard` where Tier 2 fails (e.g. requiring 2 captures from 6 men, `cap_pt != N`, or genuine depth-$\ge 3$ unreachability) goes to: (a) expanded C++ steering over all `cap_pt in {B,R,Q,P}` + 2-ply reverse expansion of `y`, (b) `texelutil -j 1 proofgame -f -o` (bare FEN, `TEXEL_PATCH_EP=1`, NFI unset, **C25 replay-only rule: never trust `illegal:`**), and (c) exhaustive depth-$3/4$ retro refutation.
  - **Honesty invariant**: Every single state in `S_4` must obtain either a constructive reachability certificate or a formal unreachability proof. If `|GAP_final| > 0`, output the exact interval `[L_min, L_max]` and dump all unsettled FENs for manual proof; never drop or guess.

---

## 4. Calibrated Runtime, RAM, Disk, and Engineering Estimates

**Target Hardware** (`HANDOFF.md`): Intel Core i5-12400F (6 cores / 12 threads, 18 MB L3 cache), 31.8 GB RAM, `D:` drive with ~1.7 TB free (`C:` ~13 GB free — store all binaries, runs, and archives on `D:`). Compilers/tools already installed: MinGW `g++ 16.2.0` (`-O3 -std=c++20`), Python 3.12.16 + `python-chess 1.11.2`, `texelutil`.

**3-Man Calibration Baselines (`COMPUTED` in `experiments/023` & V-K2)**:
- `solve3.cpp`: `3,891,168` static states (`5.24M` slots) did **both** full BFS (`9.77` avg quiet moves/state) **and** 1-ply retro on 100% of static states in **`~1.5 s` on 1 thread** (`~2.6M` static states/s/thread using unoptimized loop-based `piece_attacks`).
- `build_proofs.py`: `274` full proof games (`30` hubs + Python A\* steering + replay) in **`25.86 s` on 1 thread** (`~94 ms`/game).

**Scaled 4-Man Engineering Estimates (`ESTIMATED` for Arch A-LR: `258.8M` canonical states, `333.3M` slots)**:

| Stage | Workload | RAM | 1 Thread | 10–12 Threads (post-big-run) | Disk Output (gzipped) |
|---|---|---:|---:|---:|---:|
| **Stage 1**: Castling 4-man + 5-man `KR+Q vs KY` BFS + retro | `~113k` 4-man + `~4.6M` 5-man states | `< 20 MB` | `~2–4 s` | `~1–2 s` | `< 1 MB` |
| **Stage 2**: No-Castling + EP Forward BFS (all 30 families, DAG Levels 2$\to$1$\to$0) | `258.8M` canonical states; `~14–16` avg quiet moves/state (`~1.5×` 3-man), bitboard lookup (`~2×` faster), retro skipped on reached | `83 MB` (@ 2b) / `333 MB` (@ 1B) + `~20 MB`/thread queue (`< 0.8 GB` total) | `~2.5–8.5 min` (`0.5–1.8M` states/s) | **`~25–90 s`** (~`5.5–7×` on 6C/12T) | Optional full reachability bitset: `~5–10 MB` (`41.7 MB` raw) |
| **Stage 3**: 1-ply Retro + C1 on `UNREACHED` (+ 1% `REACHED` self-audit) | `~1M–3M` canonical unreached (`~0.4–1.2%` of `S_4`, calibrated from Lippold Tables 1–2) + `~2.6M` audit | Reuses Stage 2 arrays | `~3–10 s` | `~1–3 s` | Taxonomy + `U_1` IDs: `~10–30 MB` |
| **Stage 4a**: Tier 1 Exact 2-ply Retro + Source-SCC on `GAP` | `ESTIMATED` `~10k–150k` canonical `GAP` (`~40k–600k` full); `~50–100 µs`/state | `< 50 MB` | `~1–15 s` | `~1–3 s` | `U_2+` FENs: `~0.5–3 MB` |
| **Stage 4b**: Pre-build & replay `~500` seeds + `~300` 5-man hubs (`python-chess`) | `~800` full games from `S_0` (`build_proofs.py` rate `~80 ms`/game) | `< 100 MB` | `~40–75 s` | `~10–20 s` | `~0.6 MB` JSONL |
| **Stage 4c**: Tier 2 C++ Bitboard A\* 5-man Steering + `python-chess` Suffix Replay | `ESTIMATED` `~5k–80k` canonical `GAP_src` (`× 4` mirrors); `~0.5 ms`/C++ steer + `~0.2 ms`/Py replay | `< 200 MB` | `~15–120 s` | `~5–30 s` | Suffix certs: `~0.5–6 MB` |
| **Stage 4d**: Tier 3 Fallback (`texelutil` + depth-3/4 retro on hard tail) | `ESTIMATED` `~0–100` hard positions | `< 500 MB` | `~0–5 min` | `~0–1.5 min` | `< 1 MB` |
| **TOTAL (Certified `D1(4)`)** | **Full `1,035,488,528` universe, zero gap** | **`< 1.0 GB` peak** (`< 3.2%` of 31.8 GB) | **`~5–15 min`** | **`~1.5–4.5 min`** | **`~20–60 MB`** (`< 0.01%` of `D:`) |

*(Even running **Arch A** without L-R mirror takes only `2×` Stage 2 time = `~1–3 min` on 10–12 threads and `< 1.3 GB` peak RAM — making clean-room cross-architecture verification trivial!)*

---

## 5. Multi-Layered Clean-Room Independent Verification Plan (V-K2 Standard)

Matching and scaling up V-K2 (`experiments/007-spotchecks/L-session5-exact3/REPORT.md`), an independent verifier who does **not** copy any solver code will execute **7 orthogonal verification layers** (estimated total verification wall time: `~10–20 min` post-big-run):

| Layer | Target & Method (Clean-Room Independent Implementation) | Pass Criterion |
|---|---|---|
| **1. Exact Static & Oracle Cross-Checks** | Clean-room enumeration of all 55 directed signatures + all 15 castling masks + EP; Burnside orbit check vs Kryukov NULP (`125,246,598`) and Syzygy (all 30 tables); zero-residual check vs Lippold Tables 1–2 (`28/28` cells) + monotonicity `Lippold_cor <= D1(4)_fam <= Lippold_com` (adjusted); `200,000` random 4-man static checks vs `python-chess` `board.is_valid()`. | **0 discrepancies** across all totals, orbits, cells, and `200k` static checks. |
| **2. 100% Proof-Game & Suffix Replay** | Independent `python-chess 1.11.2` replay of **100%** of seeds (all 4 $\Psi\times\Phi$ mirrors), castling seeds, 5-man hubs from `S_0`, and **100%** of `GAP_src` suffixes from cached replayed hubs (+ full from-`S_0` replay of `1,000` random `GAP_src` entries, or 100% if `|GAP_src| <= 10k`). Strict null-move rejection (`--`, `Z0`, `0000`, `@@@@`, per C25/V-M) and exact 4-field `en_passant='legal'`/`xfen` match. | **100% replay PASS**, 0 null moves, 0 FEN mismatches. |
| **3. Independent Clean-Room C++ BFS (Different Symmetry/Indexing)** | Separate C++ solver using **Arch A ($\Phi$ only, `3,612` kk — NO L-R mirror)** seeded solely from Layer 2's verified targets, PLUS full un-reduced 2-colour + un-mirrored verification on 5 diverse families (`KPvKP`, `KBPvK`, `KRRvK`, `KBNvK`, `KRvKP`). | Exact **0-discrepancy** match on all 30 families, `wtm`/`btm`, castling, EP, and exact `4×`/`2×` orbit identities. |
| **4. Exhaustive Direct `python-chess` Castling & EP Audit** | Direct `python-chess` verification of all `226,316` static castling states (all 15 masks), all reachable castling states, zero-filter brute-force 1-ply retro on **100%** of unreachable castling states (`>= 58,140`), and **100%** of all `87,572` D1 EP states (`has_legal_en_passant() == True`, `2,840` illegal pre-push, exact bijection with `REACHED(KPvKP_noEP)`). | **100% exact match** on all `226,316` castling and `87,572` EP states. |
| **5. Multi-Tier Zero-Filter Unreachability Audit** | (a) Clean-room C++ zero-filter 1-ply retro (all 64 squares, all 5 `cap_pt`, prom, 5-man EP, castling) on **100%** of `U_1` (`~1M–3M` canonical) + positive controls on every FIDE move type (all 9 V-K2 types + double-check discovery + 5-man EP + castling-preserving capture + `KPvKP` double-push EP exclusion) + positive test on **100%** of reachable `GAP_src` ($\ge 1$ pred each). (b) Zero-filter `python-chess` 1-ply retro on `50,000` stratified random `U_1` states. (c) Zero-filter `python-chess` depth-$d$ retro (relaxed post-condition + C1) on **100%** of `U_2+`. (d) Exact pattern check on **100%** of `U_C1` (`26,612`). | **0** valid predecessors found for any declared unreachable; **100%** positive controls PASS. |
| **6. Adversarial Move-Gen & Retro-Completeness Audit** | (a) `100,000` stratified random 4-man states (oversampling promotions, doubled/swapped pawns, checks, double checks, castling, `KPvKP` rank-5/4 pushes): exact outgoing in-`S_4` move-set comparison vs `python-chess` (4-field FEN equality). (b) `100,000` random legal 4-man and 5-man transitions $y \to x$ generated by `python-chess` (all move types): assert `solve4` retro accepts $y$ as a predecessor of $x$. | **0** forward mismatches; **0** backward retro false misses. |
| **7. Partition & Cumulative Reconciliation** | Programmatic verification that `|R_4| + |U_1| + |U_C1| + |U_2+| + |U_C| + |U_EP| == 1,035,488,528`, `R_4 ∩ U = ∅`, `GAP_final = 0`, every table row/column sums identically, and `D1(<= 4) = 7,224 + 3,888,250 + D1(4)`. | **100% exact identity**. |

---

## 6. Files in This Design Folder

- `README.md` (this complete engineering design document).
- `size_estimate4.py` — standalone exact combinatorial sizing, Burnside/NULP/Syzygy/Lippold reconciliation, memory-layout calculator, and `python-chess` witness verifier (1 thread, `1.24 s`).
- `size_estimate4_output.txt` — raw saved output from running `size_estimate4.py` (`D:\tools\venv\Scripts\python.exe -I`).
