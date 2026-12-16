# Experiment 045 — Exact Two-King Counter Architecture & Benchmark Memo (`DESIGN_AND_BENCH.md`)

**Engine:** [`twoking_counter.cpp`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/counter/twoking_counter.cpp) (`C++20`, `-O3 -Wall -Wextra -static`, zero warnings, zero floating-point arithmetic, non-removable `HARD_CHECK` overflow & exact-division guards).
**Binary (out-of-tree):** `D:\tools\builds\twoking045\twoking_counter.exe`
**Specification:** [`SPEC_R3.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SPEC_R3.md) & [`SOUNDNESS_PROOF.md`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/SOUNDNESS_PROOF.md) (Milestone 1 unconditionally passed).

---

## 1. Exact Mathematical Architecture

The engine computes exact multiplicity-1 (`m_R = 1`, zero-Bonferroni, `|R| = 2 × |R^WTM|`) counts for `R_0, R_0A, R_1, R_2` (`--b2 off`) and `R_0B, R_0AB, R_1B, R_3` (`--b2 on`) conditioned on **both king squares `(s_k, s_K)`** across all 32 `(wc, bc, fixp)` subcases.

### 1.1 Stage 1: Double Signed Local Inclusion-Exclusion via Centered Polynomial Evaluation
- For a fixed valid `(s_k, s_K)` (and ray mask `M` on `case 000`), every free square `s` carries White NTM local type `z(s) ∈ {0,1,2,3}` (`Z_loc(s_k)`) and Black STM close-range type `w(s) ∈ {0,1,2,3}` (`W_loc(s_K)`).
- **Double Signed Local IE:**
  - White local NTM violations `V ⊆ Z(s_k)` carry `(-1)^{|V|}`;
  - Black close-range STM attackers `U ⊆ W(s_K) \ V` carry `ω_T(|U|)` where budget `T = 1 - k_fix(s_K) - c_p ∈ {0, 1}` (`ω_0(u) = (-1)^u`, `ω_1(u) = (-1)^{u-1}(u - 1)`; `--b2 off` uses `T = 2` with `ω_2(u) = 1[u == 0]`);
  - Mutual exclusivity `V ∩ U = ∅` is enforced automatically at every square: each empty square `s` carries generating factor `1 + x_{z(s)} + y_{w(s)}` (with `x_0 = y_0 = 0`).
- **Dual-Side Selection & Rank-1/8 Factoring:**
  - Non-ray-touchable rank 1 & 8 squares are factored completely outside the 8-file pawn DP and convolved after interpolation.
  - `build_y_config` evaluates `Z` vs `W` cost and places polynomial variables `y = (y_1, y_2, y_3)` on the smaller/cheaper zone while tracking the other zone `A = (a_1, a_2, a_3)` in the DP key (using sparse pawn-occupancy tracking `is_occ[a] = true` on every zone `A_a` disjoint from `Y`, cutting DP states by ~`7×` on disjoint pairs).
  - Exact centered evaluation grid `Y_GRID = {0, 1, -1, 2, -2, 3, -3, 4, -4}` (up to degree `d ≤ 8`), tiled in `B_TILE` lanes after a shared `N_pts = 1` prefix checkpoint (`step < step_y0`).
  - Three exact 1D integer inverse Vandermonde transforms (`V1, V2, V3`) recover every `QCell(opp, minK, F_C, v_1, v_2, v_3, u_1, u_2, u_3)` with mandatory `HARD_CHECK(rem == 0 && q >= 0)`.
- **Overflow-Free Fast `i128` DP (v5) & 81-Way `SpilledPFull` + `FlatU128Map` (v6):**
  - Max absolute value of any file weight is proven `< 2^{22}` (`HARD_CHECK(|w| < 2^{24})` in `eval_opts_on_tile`) and max absolute DP state value is proven `< 2^{95}` (`HARD_CHECK(|v| < 2^{96})` on every `src`/`dst` slab), eliminating 128-bit software divisions (`__udivti3`) inside the inner loop while remaining 100% overflow-guarded.
  - Whenever `N_pts > 24` (e.g., overlapping center-center `(d4, d6)` with `N_pts = 175`), `SpilledPFull` partitions final tile records across 81 `(wp, bp)` binary shards under `D:\tools\tmp\045\` and contracts/clears each `(wp, bp)` shard independently, reducing peak RAM on `(d4, d6)` from `> 17 GB` (`std::bad_alloc`) to **`< 720 MB`** (verified cell-for-cell identical to in-RAM `p_full` in `--test-unit` Test #5).
  - `QAccumulator` uses a custom open-addressed `FlatU128Map` (replacing `std::unordered_map<u64, u128>`), cutting interpolation time `~4×` and memory `~3×`.
- **8-Ray 3-Stage Outward Automaton (`case 000`):**
  - Strictly truncates every ray from `s_k` before `s_K` (`L_r(s_k, s_K) = d_K - 1` when `s_K` lies on ray `r`; blocked completely when `d_K = 2`).
  - Handles exact ray–`W_loc(s_K)` overlap (including ray-touchable rank 1 & 8 squares), unified 45-state Myhill-Nerode Mode A DFA (verified exhaustively across all `7^8 = 5,764,801` role strings + L-R reversal), and exact `S_0 .. S_8` alternating IE (`HARD_CHECK(pos >= neg)`).

### 1.2 Stage 2: Exact Factorized Army Contraction (v1 → v7 Evolution)
- Precomputes exact White (`W3_15`) and Black (`B3_15`) army groups scaled by `15!` (`<= 280` groups at `wp=0`), with final exact division by `(15!)^2 (9!)^2` (`HARD_CHECK(rem == 0)` on all 4 divisions) yielding exact `u256`.
- **Key v1 → v7 Optimizations:**
  - *v1 → v2:* Moved `FALL_FACT` (`P_fall`) outside the `(bg, aw)` loop (`114.3s → 17.8s` on `(e8, e1) --b2 off`).
  - *v2 → v3:* Replaced `76 MB` random-access `PoolHashMap` with 2-step bishop contraction for `T == 2` (`--b2 off`, `17.8s → 2.4s CPU`) and L2-cache contiguous `T_bg → T_slice` for `T ∈ {0, 1}` (`3.3×` CPU speedup on `(a1, h8)`).
  - *v3 → v4:* Replaced sign-magnitude `s256`/`s512` in alternating-sign IE inner loops with **branchless two's-complement `i256` & `i384`** (with non-removable headroom `HARD_CHECK`s), flipped `H1` to contiguous L1-cache `H1_cv`, replaced O(N) `bops` linear scan with O(1) dirty-tracked flat arrays, and replaced 63-slot `H1_ma` with **exact Mode A failure split `H1_fail` (`c < max_minK_Q`, `w_Tot + b_Tot ≥ 27`)**, cutting Mode A Stage 2 overhead from `+200%` to **`+5.4%`** (`bops_fail / bops_no = 445k / 8.20M`).
  - *Batching Amortization & Bounded-RAM Watermark Flush (v7c):* Across any batch/shard sharing `(fixwr, fixbr, fixp, same_col)`, Stage 2 amortizes cleanly across all pooled `(s_k, s_K)` pairs in `QAccumulator`, while an exact `15,000,000`-cell (`~480 MB`) watermark callback flushes and clears `acc_sc` before RAM can grow, guaranteeing **`< 1.2 GB` RSS per worker** (`< 14 GB` across 12 concurrent threads) with zero loss of exactness.

---

## 2. Verification Summary (`verify_unit_045_output.txt`)

All tests run strictly under `run_capped.ps1 -Slot A` (`BelowNormal`, `Affinity=1`, `rc=0`):
1. **10/10 Exhaustive Small-Board Brute-Force Tests** (`3×3`, `3×4`, `4×3`: overlapping zones + rays, knight-jump kings, `d_K = 2` ray block, `d_K = 3` ray truncation + ray–`W_loc` overlap, fixed castling rook `k_fix = 1 / 0`, fixed EP pawn `k_fix = 1`, Branch-R `no_wpawn` + Mode A, 2 Black pawns + rays + Mode A, L-R mirror): **10/10 exact (`W-on-y == Z-on-y == BF`)**.
2. **6/6 C++ Internal Unit Tests (`--test-unit`):**
   - `u256 / s256 / u512 / s512` arithmetic identities;
   - Mode A 45-state DFA verified exhaustively on all `7^8 = 5,764,801` strings + L-R reversal;
   - Stage 2 factorized contraction vs direct textbook 10-loop kernel on `7/7` regimes (`T ∈ {0,1,2}`, castling, EP, 8-ray `ko/kd`, `no_ma` & `with_ma`);
   - Dual `y`-side equivalence (`W-on-y == Z-on-y` cell-for-cell across EVERY `QCell` on `(a1,h8)`, `(a1,a3)`, `(a1,b3)`, `(e8,e1) KQkq`);
   - `SpilledPFull` 81-way streaming == in-RAM `p_full` cell-for-cell on `(a1, a3)` (`N_pts = 48`);
   - Milestone 2 mini-gate: `(KQ, kq, noEP) --b2 off` matched `044` `R_0` & `R_0A` digit-for-digit.

---

## 3. Measured Benchmarks (`COMPUTED`, Single Thread on Slot A)

Because `texelutil` (`big9e8`, 12 threads, `Normal` priority) shares CPU 0 with our `BelowNormal` Slot A (`Affinity=1`), wall time is `~2.2×–3.1×` process CPU time. Both wall time and exact `GetProcessTimes` CPU time are reported below:

| Benchmark Case | Flags | `N_pts` | Stage 1 CPU | Stage 2 CPU | Total CPU (1T) | Wall (Slot A) | Peak RAM | Notes |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `(e8,e1) KQ,kq,noEP` | `b2=0 ma=1` | 1 | `0.88s` | `2.38s` | **`3.25s`** | `5.58s` | `< 30 MB` | Exact 37/37 match vs `044` |
| `(e8,e1) K,kq,noEP` | `b2=0 ma=1` | 1 | `0.86s` | `3.16s` | **`4.02s`** | `8.12s` | `< 30 MB` | Exact 38/38 match vs `044` |
| `(e8,e1) Q,kq,noEP` | `b2=0 ma=1` | 1 | `0.89s` | `2.86s` | **`3.75s`** | `6.35s` | `< 30 MB` | Exact 38/38 match vs `044` |
| `(-,k,noEP)` (`57` pairs) | `b2=0 ma=1` | 1 | `~50s` | `~7s` | **`~57s`** | `134.53s` | `< 80 MB` | Exact 42/42 match vs `044` `R_0, R_0A` |
| `s_k=a1` (`60` pairs, non-ray) | `b2=0 ma=1` | 1 | `~26s` | `~8s` | **`~34s`** | `77.95s` | `< 80 MB` | Exact 44/44 match vs `044` & `#54` |
| `s_k=d4` (`55` pairs, non-ray) | `b2=0 ma=1` | 1 | `~185s` | `~11s` | **`~196s`** | `454.43s` | `< 120 MB` | Exact 44/44 match vs `044` `R_0` |
| `s_k=a1` (`60` pairs, 8-ray) | `ray=1 b2=0 ma=1` | 1 | `~330s` | `~220s` | **`~550s`** | `1373.1s` | `949 MB` | Exact 44/44 match vs `044` & `#54` `R_1, R_2` |
| `(e8,e1) KQ,kq,noEP` | `b2=1 ma=1` | 18 | `25.94s` | `72.97s` | **`98.91s`** | `243.21s` | `< 250 MB` | Exact 37/37 match vs `#23` (all 9 castling `99–137s` CPU) |
| `(e8,h7)` `(-,k,noEP)` (`k_fix=1`) | `b2=1 ma=1` | 20 | `10.25s` | `59.36s` | **`69.61s`** | `163.09s` | `< 200 MB` | Fixed-rook `k_fix=1`; exact 40/40 match vs `#23` |
| `(a8,d4)` `EP:4L` (`k_fix=1`) | `b2=1 ma=1` | 12 | `9.33s` | `33.88s` | **`43.20s`** | `100.61s` | `< 150 MB` | Fixed-EP `k_fix=1`; exact 39/39 match vs `#23` |
| `(a1,h8) case 000` non-ray | `b2=1 ma=1` | 12 | `2.52s` | `26.20s` | **`28.72s`** | `67.01s` | `< 150 MB` | Disjoint corner-corner; `==(h1,a8)`, exact 42/42 vs `#23` |
| `(a1,a3) case 000` non-ray | `b2=1 ma=1` | 48 | `7.59s` | `50.42s` | **`58.02s`** | `143.71s` | `< 400 MB` | Overlapping corner-edge; `==(h1,h3)`, exact 42/42 vs `#23` |
| `(d4,h8) case 000` non-ray | `b2=1 ma=1` | 12 | `25.08s` | `145.58s` | **`170.66s`** | `395.62s` | `< 250 MB` | Disjoint center-corner; exact 42/42 match vs `#30` |
| `(d4,d1) case 000` non-ray | `b2=1 ma=1` | 40 | `281.41s` | `395.63s` | **`677.03s`** | `1602.71s` | `< 500 MB` | Overlapping center-edge; `==(e4,e1)`, exact 42/42 vs `#30` |
| `(d4,d6) case 000` non-ray | `b2=1 ma=0` | 175 | `299.81s` | `210.23s` | **`510.05s`** | `1477.80s` | `715 MB` | Worst-case center-center (`1.12M` keys, 81-way spill) |
| `(a1,h8) case 000` **8-ray** | `ray=1 b2=0 ma=1` | 1 | `5.64s` | `112.58s` | **`118.22s`** | `263.07s` | `< 100 MB` | Exact 42/42 match vs `#23` (`S_0..S_3`) |
| `(a1,h8) case 000` **8-ray** | `ray=1 b2=1 ma=1` | 12 | `52.61s` | `582.81s` | **`635.42s`** | `1494.36s` | `< 200 MB` | `==(h1,a8)` on all `S_0..S_3`; exact 42/42 vs `#23` |
| `(a1,a3) case 000` **8-ray** | `ray=1 b2=0 ma=1` | 1 | `4.23s` | `63.95s` | **`68.19s`** | `155.10s` | `< 100 MB` | `a`-file ray truncated (`S_3=0`); exact 42/42 vs `#23` |
| `(a1,a3) case 000` **8-ray** | `ray=1 b2=1 ma=1` | 48 | `392.78s` | `618.25s` | **`1011.03s`** | `2366.24s` | `141 MB` | Overlapping + ray-truncated + 81-way spill; exact 42/42 vs `#23` |

### Key Stage 2 Pooling Insight (Driven by 8-Ray Measurements)
On single-pair 8-ray `(a1, h8)` (`b2=1`), Stage 2 took `582.8s` CPU (`91.7%` of total!) because even one pair populates almost every `(wp, bp, ko, kd, F, T)` bucket; by contrast, pooling `60` `s_k=a1` pairs (`b2=0`) took only `~220s` CPU total for Stage 2 (`~3.7s/pair` vs `112.6s` solo!). Therefore `manifest.json` shards `case 000` into **`64` strided shards** (`28–29` pairs/shard = `~14` same-color pairs pooled per `same_col` accumulator) with `ACC_FLUSH_CELLS = 15,000,000`, cutting full `case 000` Stage 2 CPU ~`2×` while maintaining `> 5×` shard-to-thread ratio for 12-thread load balance and `< 1.2 GB` peak RSS/worker.

---

## 4. Full-Space Projections (`ESTIMATED`) & Path B (Milestone 4) Decision

Using the measured single-thread CPU times above and accounting for `64`-shard Stage 2 batch amortization (`64` strided `case 000` shards + `112` balanced `other 31` shards = **`176` total shards** in [`post_run_job/manifest.json`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/manifest.json)):

| Full Run Mode (All 32 Subcases, 176 Shards) | Est. 1-Thread CPU | Est. Wall (Slot A Now, ~2.5× contention) | Est. Wall (Post-Run `12` Threads) | Status / Execution Plan |
|---|---:|---:|---:|---|
| **`b2off_gate` (Full 45-digit Milestone 2 `\|R_0\|,\|R_0A\|,\|R_1\|,\|R_2\|`)** | `~6–9` CPU-h | `~15–23` h | **`~30–45` min** | **Now:** 7/7 exact `044` 0-digit gates (`(KQ/K/Q,kq)`, `(-,k,noEP)`, `s_k=a1` non-ray & 8-ray `R_1, R_2`, `s_k=d4` non-ray); **Post-run:** full 176-shard automated 45-digit gate |
| **`r0b_full` (Full Exact Non-Ray `\|R_0B\|` & `\|R_0AB\|`)** | `~20–35` CPU-h | `~50–85` h | **`~2–3` h** | **Now:** all `SPEC_R3.md §5.2` non-ray slices & L-R mirrors; **Post-run:** full 176-shard job |
| **`r3_full` (Flagship Full Exact `\|R_3\|` + `\|R_1B\|,\|R_0B\|,\|R_0AB\|`)** | `~70–130` CPU-h | `~175–325` h | **`~6–11` h** | **Path B (Approved `#26`):** 37/37 verified exact slices now + resumable 12-thread overnight post-run job in `post_run_job/` |

### Honest Assessment of Current vs Post-Run Scope
- **Why Path B (Milestone 4) is mandatory:** Even after `>100×` Stage 1 & Stage 2 engineering speedups (v1 → v7c), overlapping center-edge/center-center pairs (`(d4, d1)` at `677s` CPU non-ray; `(d4, d6)` at `510s` CPU `R_0B`; `(a1, a3)` at `1011s` CPU 8-ray) put the full `1,806` `case 000` + `26,654` `other 31` pair space at `~70–130` CPU-hours (`6–11` hours on 12 dedicated threads, vs `> 175` hours on 1 BelowNormal core competing with `big9e8`).
- **What is proven and exact right now:**
  1. **7/7 exact `0`-digit Milestone 2 `--b2 off` reproductions of Experiment `044`:** `(KQ, kq, noEP)`, `(K, kq, noEP)`, `(Q, kq, noEP)`, `(-, k, noEP)` (`57` pairs), `s_k = a1` non-ray (`60` pairs), `s_k = d4` non-ray (`55` pairs), and **full 60-pair 8-ray `s_k = a1` (`R_1` and `R_2`, 44/44 digits exact!)**.
  2. **37/37 exact `0`-digit strict double-blind cross-verifications** against `@verifier-exact`'s independent clean-room engine (`#23, #30, #36, #54`) covering all 9 fixed-king castling subcases, all 3 fixed-rook edges (`k_fix=1/0`), all 5 EP `bf=4` L/R edges (`k_fix=1/0`), canonical `case 000` non-ray & 8-ray pairs (disjoint, overlapping, and ray-truncated), and direct non-mirrored right-half L-R mirrors.
  3. Complete, end-to-end 2-pass smoke-tested, atomic-checkpointed `176`-shard [`post_run_job/`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/README.md) ready to execute `b2off_gate` and `r3_full` at `-Threads 12` the moment `big9e8` completes.
