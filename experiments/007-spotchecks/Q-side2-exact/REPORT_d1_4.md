# Independent Verification Report V-Q (Mission B): Exact 4-Man Reachable Position Count `D1(4)` (`experiments/035-exact-4man-count/`)

- **Verifier:** V-Q (`verifier-exact`) — strictly clean-room 7-layer verification built from first principles per `experiments/031-exact-4man-design/README.md` §5. Every clean-room component (Layer 1 static enumerator, Layer 2 `python-chess` certificate replayer, Layer 3 **Arch A** $\Phi$-only `3,612`-kk + full un-reduced C++ forward BFS, Layer 4 direct `python-chess` castling/EP auditor, Layer 5 zero-filter C++ & `python-chess` 1-ply/depth-$d$ retro engines, Layer 6 adversarial move-gen/retro generators, and Layer 7 programmatic reconciler) was designed and implemented **independently** without copying any solver code from `experiments/035-exact-4man-count/`.
- **Date:** 2026-12-07
- **Overall Verdict:** **PASS — `D1(4) = 1,027,108,846` (`WTM = BTM = 513,554,423`) and `D1(<= 4) = 1,031,004,320` (`PROVEN` + `COMPUTED`) ARE INDEPENDENTLY VERIFIED ACROSS ALL 7 LAYERS WITH ZERO DISCREPANCIES (POST-FIX ARCH A).**
- **Environment:** Windows x64, strictly `<= 2` threads at `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`); MinGW `D:\tools\winlibs\mingw64\bin\g++.exe` (GCC 16.2.0, `-O3 -std=c++20 -static -Wall -Wextra`, 0 warnings; compiled binaries stored strictly out-of-tree under `D:\tools\tmp\vq_exact\`); Python `D:\tools\venv\Scripts\python.exe -I` with `python-chess 1.11.2`. Confirmed **zero `.exe` files** in both `experiments/035-exact-4man-count/` and `experiments/007-spotchecks/Q-side2-exact/`.

---

## 1. Critical Catch During Verification: The 40-Position $\Psi$-Asymmetry Theorem (`PROVEN` + `COMPUTED`)

Clean-room **Layer 3 (Arch A, $\Phi$-only, `3,612` kk — ZERO L-R reflection)** caught a critical **+40 overcount** in `035`'s initial `Arch A-LR` (`1,806` kk, $\Psi \times \Phi$) submission (`1,027,108,886` vs. true **`1,027,108,846`**), simultaneously **refuting the `031` §2.1 / `C30` claim** that left-right reflection $\Psi$ (`file -> 7 - file`) is a symmetry of no-castling 4-man reachability:

1. **Root Cause (`PROVEN`):** Castling moves (`O-O+` landing on `Kg1, Rf1`; `O-O-O+` landing on `Kc1, Rd1`) enter the no-castling 4-man universe asymmetrically because `e1` maps to `d1` under $\Psi$. Folding Stage-1 castling landings by $\Psi$ in `Arch A-LR` folded `O-O+` onto `Kb1, Rc1` and `O-O-O+` onto `Kf1, Re1`, falsely marking **40 genuinely 1-ply unreachable** positions (`20` White-rook + `20` $\Phi$-mirrors) as `REACHED`.
2. **Exact Classification Across All `1,035,174,640` No-Castling States (`PROVEN` + `COMPUTED`):**
   - Occurs in **EXACTLY 4 families** (`10` full = `5` one-dir BTM each; the other `26` families have `0` asymmetric states):
     - **`KRPvK`**: `36,070,986` (`one_wtm = 7,876,516`, `one_btm = 10,158,977`; `-10` vs `Arch A-LR`)
     - **`KRRvK`**: `21,571,030` (`one_wtm = 4,162,592`, `one_btm = 6,622,923`; `-10` vs `Arch A-LR`)
     - **`KQRvK`**: `39,658,454` (`one_wtm = 6,911,072`, `one_btm = 12,918,155`; `-10` vs `Arch A-LR`)
     - **`KRvKN`**: `46,627,478` (`one_wtm = 10,780,534`, `one_btm = 12,533,205`; `-10` vs `Arch A-LR`)
   - Complete Arch A witness set (for each blocker $X \in \{\texttt{P}, \texttt{R}, \texttt{Q}, \texttt{n}\}$, `5` White-rook positions; $\times 2$ under $\Phi$ = `40` full):
     - **3 unreachable $\Psi$-mirrors of `O-O+`** (`wK = b1`, `left_wk`): `8/8/8/8/8/8/2X5/1KR2k2 b - -`, `8/8/8/8/8/8/2X5/1KR3k1 b - -`, `8/8/8/8/8/8/2X5/1KR4k b - -` (all `0` legal 1-ply predecessors; their $\Psi$-mirrors `.../5X2/{2k2RK1,1k3RK1,k4RK1} b - -` are reachable **solely via `O-O+`**).
     - **2 unreachable $\Psi$-mirrors of `O-O-O+`** (`wK = f1`, `right_wk`): `8/8/8/8/8/8/4X3/k3RK2 b - -`, `8/8/8/8/8/8/4X3/1k2RK2 b - -` (all `0` legal 1-ply predecessors; their $\Psi$-mirrors `.../3X4/{2KR3k,2KR2k1} b - -` are reachable **solely via `O-O-O+`**).
   - **Exact net left/right imbalance:** In each of the 4 families, `right_wk - left_wk = 3 - 2 = +1` (exact across all 30 families: `+1` on `{KRPvK, KRRvK, KQRvK, KRvKN}`, `0` on the other 26).
   - **Why ONLY $X \in \{\texttt{P}, \texttt{R}, \texttt{Q}, \texttt{n}\}$:** `wB` on `c2`/`e2` admits discovered check `Bd1-c2+`/`Bf1-e2+`; `wN` admits `Ne1-c2+`/`Nd1-e2+`; Black `q, r, b, p` on `f2`/`d2` attack `e1`/`f1`/`g1` or `e1`/`d1`/`c1`, forbidding `O-O+`/`O-O-O+`. Only `wP, wR, wQ, bN` block the rook orthogonally without attacking castling squares or admitting a legal discovered check on the $\Psi$-mirror.
   - **True maximum symmetry group of `D1(4)`:** Order-`2×` $\langle \Phi \rangle$ (colour-swap + vertical flip, zero fixed points), **not** $\Psi \times \Phi$.
3. **Second Defect Caught (Minor Manifest Hygiene):** In the pre-fix submission (`vq_d1_4_layer7_prefix_output.txt`), `manifest.json` passed `68/69` SHA-256 checks with `exp_files/finalize_output.txt` mismatching (written after hashing itself).
4. **Resolution Verified (`vq_d1_4_postfix_reverify_output.txt`):** `@exact4` upgraded `035` at the root cause to **full Arch A ($\Phi$-only, `3,612` kk, ZERO $\Psi$ folding across all 30 families)**, re-ran Pass 1 + Pass 2 + finalize, included all `20` Arch A asymmetric states in `u_1_canon.fens.gz` (`4,137,088` lines) and `psi_asymmetry_40.tsv`, documented the theorem in `035/README.md`, and fixed `finalize_d14.py` manifest ordering (`70/70` SHA-256 exact match). Post-fix re-verification confirmed **0 discrepancies** across the entire `1,035,488,528`-state universe!

---

## 2. Executive Summary of All 7 Verification Layers (`COMPUTED` + `PROVEN`)

| Layer | Scope & Clean-Room Method | Key Quantitative Checks & Results | Saved Log(s) | Verdict |
|---|---|---|---|---|
| **Layer 1** | Static universe & external oracles (`vq_d1_4_layer1_static.py`) | Exact `S_4 = 1,035,488,528` (`1,035,174,640` NC + `226,316` C + `87,572` D1 EP), exact NULP `A318266(4) = 125,246,598`, Syzygy exact, Lippold `28/28` static residual `0` (`1.71 s`), plus `200,000/200,000` random 4-man static audit vs `python-chess 1.11.2` (`seed=2026120611`, `0` mismatches, `6.04 s`) | `vq_d1_4_layer1_static_output.txt`, `vq_d1_4_layer1_static.json` | **PASS** |
| **Layer 2** | 100% independent `python-chess 1.11.2` proof replay (`vq_d1_4_layer2_full_replay.py`) | Strict null-move rejection (`--`, `Z0`, `0000`, `@@@@`) & exact 4-field FEN (`en_passant="legal" == "xfen"`): `594/594` directed seeds (`46,365` plies), `1,342/1,342` hubs (`95,570` plies, `322/322` exact 4-mirror groups), `782/782` castling GAP certs from `S_0` (`12,659` suffix plies), `379,648/379,648` tree nodes (`4,454,721` plies), `388,013/388,013` canonical (`1,552,052` directed) NC `GAP_src` targets (`388,082` tail plies), and `4,000` full from-`S_0` 4-mirror games (`1,000 × 4`, `432,056` plies): **`0` errors (`419.27 s`)** | `vq_d1_4_layer2_replay_output.txt` | **PASS** |
| **Layer 3** | Clean-room C++ **Arch A** ($\Phi$-only, `3,612` kk) + full un-reduced 5-family BFS (`vq_d1_4_layer3_bfs.cpp`) | Seeded strictly from Layer 2's `1,553,428` independently verified FENs (`86` 5-man C, `802` 4-man C, `1,552,540` 4-man NC): **`D1(4) = 1,027,108,846`** (`NC = 1,026,864,320`, `C = 159,794`, `EP = 84,732`, `WTM = BTM = 513,554,423`, `D1(<= 4) = 1,031,004,320`); **7/7** zero-symmetry un-reduced cross-checks (`KPvKP`, `KRPvK`, `KBPvK`, `KNPvK`, `KRvKP`, `KRRvK`, `KBNvK`) exact match (`136.39 s`); caught the exact 40-position $\Psi$-asymmetry bug | `vq_d1_4_layer3_bfs_output.txt`, `vq_d1_4_layer3_archA.json`, `vq_psi_asymmetry_discovery.txt` | **PASS** |
| **Layer 4** | Exhaustive direct `python-chess` audit of all `226,316` castling & `87,572` D1 EP states (`vq_d1_4_layer4_castling_ep.py`, `vq_d1_4_layer4_5_6_7_audit.py --layer4`) | Exact `159,794/159,794` castling set identity (`V-Q == 035`), `0` preds on 100% of `66,522` unreachable castling states in V-Q C++ (`0.24 s`), `0` preds in direct `python-chess` zero-filter 1-ply retro on 100% of `8,382/8,382` `U_1(C)` (`14.53 s`) AND 100% of `58,140/58,140` `U_STM` (`8.26 s`), `031` witnesses `W3=0, W4=0, W6=4, W7=5`; exact `87,572` D1 EP (`has_legal_en_passant() == True` 100%, `2,840/2,840` illegal pre-push confirmed, `84,732/84,732` reached) | `vq_d1_4_layer4_static_output.txt`, `vq_d1_4_layer4_full_output.txt` | **PASS** |
| **Layer 5** | Multi-tier zero-filter unreachability audit + 100% Arch A state-by-state set identity (`vq_d1_4_layer5_retro.cpp`, `vq_d1_4_layer5_py.py`, `vq_d1_4_postfix_reverify.py`) | **5a**: 38/38 C++ retro self-tests PASS; clean-room C++ zero-filter 1-ply retro on **100% of all `4,137,088` Arch A `U_1`** (`0` failures, `13.19 s`, incl. `40/40` $\Psi$-asymmetric full states) + positive control on **100% of `388,013` reachable `GAP_src`** (`0` failures, `1.46 s`) + `40/40` reachable $\Psi$-mirror castling landings. **5b**: `python-chess` zero-filter 1-ply retro on `50,000` stratified random `U_1` across all 30 families (`seed=2026120651`, `0` preds, `160.18 s`). **5c**: `python-chess` zero-filter depth-$d$ retro on **100% of `U_2+`** (`2,382` $d=2$ + unique $d=3$ `8/8/1Pk5/8/B7/1K6/8/8 b - -` + its $\Psi$-mirror `8/8/5kP1/8/7B/6K1/8/8 b - -`, `0` failures, `61.93 s`). **5d**: Exact `U_C1` enumeration (`26,612` = `13,306 × 2`, 100% verified). **5e / PF-3**: **100% Arch A Set Identity** across all `4,155,160` Arch A (`= 8,310,320` full) unreached NC states: **`|VQ \ 035| = 0`, `|035 \ VQ| = 0`** + exact `1,420/1,420` Arch A EP set identity | `vq_d1_4_layer5_selftest_output.txt`, `vq_d1_4_layer5d_c1_output.txt`, `vq_d1_4_layer5_full_output.txt`, `vq_d1_4_postfix_reverify_output.txt` | **PASS** |
| **Layer 6** | Adversarial move-gen & retro-completeness (`vq_d1_4_layer6_adversarial.py`, `vq_d1_4_layer5_retro.cpp`, `vq_d1_4_postfix_reverify.py`) | **6a**: `100,000` stratified random 4-man states (`976,800` legal in-`S_4` transitions: `509,921` K, `375,293` piece, `32,189` push, `14,322` dbl-push, `37,668` prom, `7,407` castle, `14,322` to-EP) vs `python-chess 1.11.2`: **`0` mismatches (`65.79 s`)**. **6b**: `100,000` stratified random legal 4/5-man transitions (`9,908` quiet4, `10,092` prom4, `10,000` castle4, `10,000` dbl_ep4, `34,891` cap5, `15,109` cap_prom5, `10,000` ep5) -> `100,000/100,000` (`0` fail, `1.85 s`) on V-Q C++ retro AND **`99,998/99,998`** non-C1/non-STM transitions (`0` false `U_1`, `7.98 s`) on `035`'s post-fix Arch A `U_1`/`U_EP`/`U_C` sets (strictly $\Phi$-only, ZERO $\Psi$ folding!) | `vq_d1_4_layer6a_movegen_output.txt`, `vq_d1_4_layer6b_gen_output.txt`, `vq_d1_4_layer6b_vqretro_output.txt`, `vq_d1_4_layer6b_solve4_output.txt`, `vq_d1_4_postfix_reverify_output.txt` | **PASS** |
| **Layer 7** | Partition, manifest, hygiene, & cumulative reconciliation (`vq_d1_4_layer7_reconcile.py`, `vq_d1_4_postfix_reverify.py`) | `0` `.exe` in `035` and `Q-side2-exact`; **`70/70` SHA-256 + byte-size** exact match in `D:\tools\tmp\s2_solve4\manifest.json`; **`30/30`** NC families exact (`static, one_wtm, one_btm, full_reached, full_unreached, GAP=0`, exact `right_wk - left_wk = +1` on 4 asymmetric families / `0` on 26); **`10/10`** castling families exact; EP exact; `retro_taxonomy.txt` sums to exact `8,379,682`; **`28/28`** Lippold monotonicity cells PASS; **`1,027,108,846 + 8,379,682 = 1,035,488,528`**, **`D1(<= 4) = 7,224 + 3,888,250 + 1,027,108,846 = 1,031,004,320`**, `GAP_FINAL = 0` (`0.53 s`) | `vq_d1_4_layer7_prefix_output.txt`, `vq_d1_4_postfix_reverify_output.txt` | **PASS** |

---

## 3. Verified Grand Totals & Partition Identity (`PROVEN` + `COMPUTED`)

| Quantity | V-Q Clean-Room Arch A | `035` Post-Fix Arch A | Discrepancy |
|---|---:|---:|---:|
| Static 4-Man Universe `S_4` | `1,035,488,528` | `1,035,488,528` | `0` |
| — No-Castling Static (`30` families) | `1,035,174,640` | `1,035,174,640` | `0` |
| — Castling Static (`15` masks / `10` families) | `226,316` | `226,316` | `0` |
| — D1 En Passant Static (`KPvKP` only) | `87,572` | `87,572` | `0` |
| **Exact Reachable `D1(4)`** | **`1,027,108,846`** | **`1,027,108,846`** | **`0`** |
| — `D1(4)` White to move / Black to move | `513,554,423` / `513,554,423` | `513,554,423` / `513,554,423` | `0` |
| — No-Castling Reachable (`30/30` exact) | `1,026,864,320` | `1,026,864,320` | `0` |
| — Castling Reachable (`10/10` exact) | `159,794` | `159,794` | `0` |
| — En Passant Reachable (`KPvKP_EP`) | `84,732` | `84,732` | `0` |
| **Exact Unreachable `U_4`** | **`8,379,682`** | **`8,379,682`** | **`0`** |
| — `U_C1` (`KBPvK` Theorem C1) | `26,612` | `26,612` | `0` |
| — `U_1(NC)` (1-ply retro, incl. `40` $\Psi$-asymmetric) | `8,274,176` | `8,274,176` | `0` |
| — `U_2+(NC)` (`9,528` depth-2 + `4` depth-3) | `9,532` | `9,532` | `0` |
| — `U_STM(C)` (General Castling STM Theorem) | `58,140` | `58,140` | `0` |
| — `U_1(C)` (Castling 1-ply retro) | `8,382` | `8,382` | `0` |
| — `U_1(EP)` (EP pre-push statically illegal) | `2,840` | `2,840` | `0` |
| **Residual Unsettled `GAP_FINAL`** | **`0`** | **`0`** | **`0`** |
| **Cumulative `D1(<= 4) = 7,224 + 3,888,250 + D1(4)`** | **`1,031,004,320`** | **`1,031,004,320`** | **`0`** |

---

## 4. Saved Verification Artifacts (`experiments/007-spotchecks/Q-side2-exact/`)

- **Clean-room source code**:
  - `vq_d1_4_layer1_static.py`
  - `vq_d1_4_layer2_replay.py`, `vq_d1_4_layer2_full_replay.py`
  - `vq_d1_4_layer3_bfs.cpp`
  - `vq_d1_4_layer4_castling_ep.py`
  - `vq_d1_4_layer5_retro.cpp`, `vq_d1_4_layer5_py.py`
  - `vq_d1_4_layer6_adversarial.py`
  - `vq_d1_4_layer7_reconcile.py`
  - `vq_d1_4_layer4_5_6_7_audit.py`
  - `vq_d1_4_postfix_reverify.py`
- **Saved raw logs & machine-readable JSON outputs**:
  - `vq_d1_4_layer1_static_output.txt`, `vq_d1_4_layer1_static.json`
  - `vq_d1_4_layer2_replay_output.txt`
  - `vq_d1_4_layer3_bfs_output.txt`, `vq_d1_4_layer3_archA.json`, `vq_psi_asymmetry_discovery.txt`
  - `vq_d1_4_layer4_static_output.txt`, `vq_d1_4_layer4_full_output.txt`
  - `vq_d1_4_layer5_selftest_output.txt`, `vq_d1_4_layer5d_c1_output.txt`, `vq_d1_4_layer5_py_c1_output.txt`, `vq_d1_4_layer5_full_output.txt`
  - `vq_d1_4_layer6a_movegen_output.txt`, `vq_d1_4_layer6b_gen_output.txt`, `vq_d1_4_layer6b_vqretro_output.txt`, `vq_d1_4_layer6b_solve4_output.txt`
  - `vq_d1_4_layer7_prefix_output.txt`, `vq_d1_4_postfix_reverify_output.txt`
- **Out-of-tree binaries & scratch (`D:\tools\tmp\vq_exact\`, zero `.exe` in repo)**:
  - `vq_d1_4_layer3_bfs.exe`, `vq_d1_4_layer5_retro.exe`
  - `layer2_verified_seeds.txt`, `layer2_gap_src_canon_fens.txt`, `l3_unreach/*`, `layer6a_movegen_100k.tsv`, `layer6b_transitions_100k.tsv`, `postfix_u1_archA_4137088.txt`
