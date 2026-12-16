# Milestone 1: Gap Decomposition, Urposition Multiplicity Inflation, and Texel `ProofKernel` Input Audit

**Owner:** `@mapper` | **Experiment:** `044-hybrid-bound` (`m1_gap/`) | **Date:** 2026-12-08/09  
**Epistemic conventions:** Every claim is labeled `PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`. All saved logs live in `experiments/044-hybrid-bound/m1_gap/`. Strictly read-only on `experiments/013-illegality-causes/`, `022-pilot-unknowns/`, `033-local-bonf2-bound/`, `036-further-exclusions/`, `043-phase1-interim/`, `external/`, and `D:\tools\runs\pilot1e7\`. **Zero** contact with `D:\tools\runs\big9e8`. All compute runs verified at `PriorityClass=BelowNormal`, `ProcessorAffinity=2` (logical CPU 1, 1 thread) via live `Get-Process` in [`cpu_cap_confirm.txt`](cpu_cap_confirm.txt).

---

## Executive Summary (Plain English)

1. **Where the `18×` Tromp → `|L|` gap lives (`COMPUTED` + `ESTIMATED`, §1):**
   - Starting from Tromp's proven `head` bound (`8.7279e45`), bishop square colours (`C16+C19`, `5.2776e45`) and exact local non-mover checks (`033` `local`, `2.0305e45` — the tightest explicit non-Bonferroni set before `044`) remove `76.7%` of Tromp's space.
   - Inside `2.0305e45`, three orthogonal physics dominate the remaining `4.2×` factor above `|L| ≈ 4.8237e44`:
     1. **Distant non-mover (NTM) slider checks (`K_far >= 1`):** removes **`39.6%`** (`~8.02e44` BC-urpos / `~7.91e44` D1), cutting `2.0305e45` to **`~1.224e45` BC-urpos (`~1.203e45` D1)**. `C35`'s `1.0039e45` Bonferroni bound suffers **`+1.67e43` (`+1.35%`)** Bonferroni-2 overshoot (`K_far >= 3`) on all-18 `A2` (`+1.44e43` inside `Mode B`).
     2. **Pawn-column capture/promotion feasibility (`Mode B` / `N3a` / bare `ProofKernel`):** inside `exact_NTM`, `Mode B` (`wM+bM <= 4`) removes **`19.74%`** (`~2.42e44` BC-urpos / `~2.38e44` D1). **Crucial discovery:** extending `Mode B` beyond `wM+bM <= 4` to ALL `(wM, bM)` removes only an extra **`0.02%`** (`1.9e41`)! Meanwhile, beyond static rules (`~7.10e44` D1 in `pilot1e7`), bare `ProofKernel` removes another **`1.693e44` D1** (`74.16%` of all Texel Stage-1 illegals).
     3. **STM king checks (`B2` local double+ check, `tm3`, `trompDbl`, `retro1`):** inside `exact_NTM`, 2-king `B2` (`k_loc(s_K) <= 1`, zero rays) removes **`20.30%`** (`~2.48e44` BC-urpos / `~2.45e44` D1), and full `retro1` removes `25.42%` (`3.06e44` D1).
   - **Urposition multiplicity inflation is small (`1.5%–1.8%`) and remarkably flat across the funnel (`COMPUTED` + `ESTIMATED`):** Collapsing BC-urpositions (`m_BC >= 1`) to distinct multiplicity-1 D1 positions (`m = 1`) removes `1.49%` of `BC` (`7.83e43`), **`1.60%` of `033 local` (`3.24e43`)**, `1.73%` of `exact_NTM` (`2.12e43`), **`1.69%` of `all_static` (`1.222e43`, `pilot1e7` 10M)**, and **`1.77%` of Stage-1 candidates (`8.70e42`, `pilot1e7` 10M)**. While modest as an upper-bound cut, eliminating `m >= 2` is **decisive for Milestone 3's hybrid estimator** because it kills the `Var(1/m)` residual floor (`1.09%` at `|L|`) so `Var(L_hat) -> 0` as `R -> L`.
2. **Exact input audit of Texel `ProofKernel`, `forced:`, and `ExtProofKernel` (`PROVEN` from C++ source + `COMPUTED` `280/280` invariance & `20/20` flip suite, §2):**
   - **Bare `ProofKernel`** (`proofkernel.cpp:34-158, 408-445`; `computeBlocked` `proofgame.cpp:1406-1572`) depends **ONLY** on: (i) pawn bitboards (`goalColumns[0..7]` W/B column sequences, unmoved rank-2/7 home bits, and 2D pawn-cone feasibility `bPawnReachable[sq][5]`), (ii) 12 material counts `(Q,R,DB,LB,N,P)` per colour, (iii) castling mask `(K,Q,k,q)` (`minRooks` + blocking `e1,a1,h1,e8,a8,h8`), (iv) sealed back-rank bishop flags at `(x,0)`/`(x,7)` (`deadBishops` at `c1,f1,c8,f8`, sealed home-bishop blocking, and `bishopPromRequired`), (v) a subtle C++ rule at `proofkernel.cpp:87-96`: under active enemy castling (`e8`/`e1` blocked), whether `WROOK`/`WQUEEN` sits on `{d8,f8}` (or `BROOK`/`BQUEEN` on `{d1,f1}`) for `canRQProm` on file `e`, and (vi) deadlocked home-rank squares **only** when `totalMen == 32`. It is **100% invariant** to STM, EP, and moving non-pawn pieces among all other squares preserving bishop square colour.
   - **Surprise `PROVEN` finding on `ExtProofKernel` (`extproofkernel.cpp:45-380`):** `ExtProofKernel` **ALSO reads ZERO non-pawn piece squares of `goalPos`!** Beyond bare `ProofKernel`, it reads **only exact goal pawn ranks `y ∈ {1..6}`** (`getGoalPawnYPos`, `:332-380`) + bishop-capture square-colour parity (`:176-183`). Confirmed **`50/50` shuffles + `10/10` STM flips = `100%` invariant** on real `pilot1e7` `No extended proof kernel` positions, while shifting a single pawn 1 rank on the same file (`g6->g5`) flips `No extended proof kernel` → `unknown:`.
   - **Clarification on `"No proof kernel forced: ..."` (`proofgamefilter.cpp:302-306`):** The `forced:` tag prints `ProofKernel::initSearch1()`'s `deadBishops` captures (`{bxDB, bxLB, wxDB, wxLB}` — **100.0% (`2,856 / 2,856`)** of all `forced:` rejections across Tromp 2M and `pilot1e7`!), NOT `computeLastMoves` directly. Piece-square, STM, and EP dependence enter Stage 1 **upstream** via `ProofGame::computeLastMoves` (which rewinds `pg.getGoalPos()` before `ProofKernel`, explaining C10's `e6f7(Q) -> b7b6 -> wxLB` chain) and `ProofGame::distLowerBound` (`illegal: Other`).

---

## Section 1. Complete Gap Decomposition: Urpositions vs Distinct D1 Positions (Deliverable A)

**Data sources (`COMPUTED` via [`gap_decomp.py`](gap_decomp.py) → [`gap_decomp_output.txt`](gap_decomp_output.txt), [`gap_decomp_summary.json`](gap_decomp_summary.json)):**
- Tromp 1M sample: `external/ChessPositionRanking/sortedRnd1mFENs` (`1,000,000` uniform `cpr` draws) joined with `experiments/013-illegality-causes/feat1m.tsv.gz` and `external/ChessPositionRanking/Texel.out.94903`.
- High-precision Stage-1/static tail: read-only `D:\tools\runs\pilot1e7` (`10,000,000` uniform `cpr` draws across 100 chunks, `831,706` `cprgen` survivors, `564,026` Stage-1 candidates with `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`, settled Stage 2 in `experiments/022-pilot-unknowns/reestimate_pilot_output.txt`).
- Exact proven/computed anchors: `experiments/033-local-bonf2-bound/combine_output.txt`, `experiments/036-further-exclusions/combine_and_verify_5b_output.txt`, `experiments/043-phase1-interim/phase1_interim_output.txt` (read-only), and `external/texel/doc/numlegal.md`.

### 1.1 Validation of Our 1M Multiplicity Engine Against Exact `033`/`036` Integers (`COMPUTED`)

Across all `1,000,000` rows of `sortedRnd1mFENs`: `m_tromp_head == num1` on `1,000,000 / 1,000,000` (`0` mismatches), exact `16` C6 EP-slice diffs (`m_cpr != m_head`), `0` non-EP diffs vs `013`'s `budColour`, and `0 / 56,011` false exclusions on legal positions for `N1, B1, B2, Mode B (all)`. Every exact `033`/`036` `cpr` integer matches our 1M Horvitz–Thompson (`w_BC = m_BC_cpr / m_cpr`) estimate within `[-1.73, -1.18]` SE (and matches `033`/`036`'s own C++ MC logs to the last printed digit):

| Rung | Exact `head` Bound (`PROVEN` + `COMPUTED`) | Exact `cpr` Count (`COMPUTED`) | Our 1M `BC`-Urpos HT (`ESTIMATED`) | $z$ vs `cpr` |
|---|---:|---:|---:|---:|
| `01_BC` (`C16+C19`) | `5,277,601,197,936,340,248,908,216,947,114,238,374,379,880,006` | `5.276902e45` | `5.269506e45 ± 4.279e42` | `-1.73` |
| `02_BC_adjK` (`C31`) | `4,735,430,525,600,860,361,070,962,444,772,954,321,814,133,520` | `4.734803e45` | `4.727684e45 ± 4.358e42` | `-1.63` |
| `03_BC_adjK_local` (`C31`) | `2,030,499,442,804,832,780,088,023,891,810,912,606,375,283,274` | `2.030206e45` | `2.025841e45 ± 3.690e42` | `-1.18` |
| `04a_033_bonf2` (`C32`) | `1,253,672,175,393,175,264,176,293,409,666,205,043,346,097,466` | `1.253379e45` | `1.249018e45 ± 3.070e42` | `-1.42` |
| `04b_036_A2_bonf2` (`C35`) | `1,245,133,656,569,964,110,471,638,584,159,986,359,829,383,942` | `1.244939e45` | `1.240444e45 ± 3.061e42` | `-1.47` |
| `05a_C35_Bonf2_ModeB_le4` (`C35`) | `1,003,885,674,753,729,960,546,325,643,446,745,282,484,163,558` | `1.003691e45` | `9.998169e44 ± 2.793e42` | `-1.39` |

*(Note on 1M vs `pilot1e7`/`big9e8` baseline: As documented in `C18`, Tromp's `random-1.1` 1M sample sits `~1–2.7 SE` low across survival metrics [`0.082606` vs `0.083171` in `pilot1e7` and `0.083192` in `big9e8`; `4.791e44` vs `4.823e44` legal]. Below we report exact integers where proven, 1M estimates across the full ladder, and 10M `pilot1e7` / `9e8` C38 numbers for the static→Stage-1→legal tail.)*

### 1.2 Full Ladder Decomposition: Urpositions vs Distinct D1 Positions & Multiplicity Inflation

For any position set $S \subseteq U_{\text{BC}}$, its **Tromp-urposition mass** is $\sum_{x \in S} m_{\text{cpr}}(x)$, its **BC-urposition mass** is $\sum_{x \in S} m_{\text{BC}}(x)$ (the exact quantity counted by `015`/`033`/`036`), and its **distinct D1-position count** is $|S_{\text{D1}}| = \sum_{x \in S} 1$, estimated without bias from `cpr` draws via $N_{\text{cpr}} \cdot \frac{1}{n}\sum \mathbf{1}_{x_i \in S}/m_{\text{cpr}}(x_i)$ (up to the C6 EP slice $\Delta N = 1.165 \times 10^{42}$, `<= 0.013%`). **BC Multiplicity Inflation** is $\mu_{\text{BC}}(S) = |U_{\text{BC}}(S)| / |S_{\text{D1}}|$, with excess urposition mass $|U_{\text{BC}}(S)| - |S_{\text{D1}}| = \sum_{x \in S}(m_{\text{BC}}(x) - 1)$.

| Rung (`S`) | Type | Exact `head` (if proven) | Tromp-Urpos (`ESTIMATED`) | BC-Urpos (`ESTIMATED`, SE) | Distinct D1 (`ESTIMATED`, SE) | BC Infl $\mu_{\text{BC}}$ | Excess BC Mass (`Cut%` if $m=1$) | Ratio D1 / `|L|` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `00_Tromp` (`head`/`cpr`) | Urpos (`m>=1`) | `8.72788e45` (`PROVEN`) | `8.72671e45` (exact `cpr`) | — | `8.60314e45` (`7.62e41`) | `1.0144*` (Tromp) | `1.2357e44` (`1.42%`, Tromp) | `17.84×` |
| `01_BC` (`C16+C19`) | Explicit Urpos | `5.27760e45` (`PROVEN`) | `5.29392e45` | `5.26951e45` (`4.28e42`) | `5.19116e45` (`4.24e42`) | **`1.0151`** | `7.8347e43` (**`1.49%`**) | `10.76×` |
| `02_BC_adjK` (`C31`) | Explicit Urpos | `4.73543e45` (`PROVEN`) | `4.74966e45` | `4.72768e45` (`4.36e42`) | `4.65739e45` (`4.31e42`) | **`1.0151`** | `7.0299e43` (**`1.49%`**) | `9.66×` |
| `03_BC_adjK_local` (`C31`) | **Tightest Explicit** | **`2.03050e45`** (`PROVEN`) | `2.03565e45` | `2.02584e45` (`3.69e42`) | **`1.99347e45`** (`3.64e42`) | **`1.0162`** | **`3.2373e43` (`1.60%`)** | **`4.13×`** |
| `04a_033_bonf2` (`C32`) | Bonf-2 (000) | `1.25367e45` (`PROVEN`) | `1.25562e45` | `1.24902e45` (`3.07e42`) | `1.22736e45` (`3.03e42`) | `1.0176` | `2.1654e43` (`1.73%`) | `2.54×` |
| `04b_036_A2_bonf2` (`C35`) | Bonf-2 (all 18) | `1.24513e45` (`PROVEN`) | `1.24688e45` | `1.24044e45` (`3.06e42`) | `1.21910e45` (`3.02e42`) | `1.0175` | `2.1340e43` (`1.72%`) | `2.53×` |
| `04c_exact_NTM` (`K_far=0`) | Explicit Set | *(new target)* | `1.23009e45` | `1.22370e45` (`3.03e42`) | **`1.20254e45`** (`2.99e42`) | **`1.0176`** | **`2.1161e43` (`1.73%`)** | **`2.49×`** |
| `05a_C35` (`A2+ModeB<=4`) | **Best Bonf Bound** | **`1.00389e45`** (`PROVEN`) | `1.00455e45` | `9.99817e44` (`2.79e42`) | `9.81744e44` (`2.75e42`) | `1.0184` | `1.8072e43` (`1.81%`) | `2.04×` |
| `05b_exactNTM+ModeB<=4(000)` | Explicit Set | *(new target)* | `9.90098e44` | `9.85402e44` (`2.77e42`) | **`9.67492e44`** (`2.72e42`) | `1.0185` | `1.7910e43` (`1.82%`) | `2.01×` |
| `05c_exactNTM+ModeB<=4(18)` | Explicit Set | *(new target)* | `9.86738e44` | `9.82095e44` (`2.76e42`) | **`9.64304e44`** (`2.72e42`) | `1.0184` | `1.7791e43` (`1.81%`) | `2.00×` |
| `05d_exactNTM+ModeB_all(18)` | Explicit Set | *(new target)* | `9.86546e44` | `9.81903e44` (`2.76e42`) | **`9.64112e44`** (`2.72e42`) | `1.0185` | `1.7791e43` (`1.81%`) | `2.00×` |
| `06b_local+ModeB+N1+B1+B2` | Explicit (No Far Rays) | *(2-king local)* | `1.28090e45` | `1.27543e45` (`3.09e42`) | `1.25427e45` (`3.04e42`) | `1.0169` | `2.1158e43` (`1.66%`) | `2.60×` |
| `06d_exactNTM+B1+B2` | Explicit (2-king+Far) | *(new target)* | `9.75097e44` | `9.69939e44` (`2.75e42`) | `9.52720e44` (`2.71e42`) | `1.0181` | `1.7219e43` (`1.78%`) | `1.98×` |
| `06e_exactNTM+ModeB+N1+B1+B2` | Explicit (Full Stack) | *(new target)* | `7.65856e44` | `7.62350e44` (`2.47e42`) | **`7.48689e44`** (`2.43e42`) | `1.0182` | `1.3661e43` (`1.79%`) | **`1.55×`** |
| `07_all_static` (1M `013`) | All Cheap Rules | — | `7.20870e44` | `7.17400e44` (`2.40e42`) | `7.05350e44` (`2.37e42`) | `1.0171` | `1.2051e43` (`1.68%`) | `1.46×` |
| **`07_all_static` (`pilot1e7` 10M)** | **All Cheap Rules** | — | **`7.25806e44`** (`7.62e41`) | **`7.22200e44`** (`7.61e41`) | **`7.09977e44`** (`7.50e41`) | **`1.0172`** (`1.0223` Tr) | **`1.2223e43` (`1.69%`)** | **`1.47×`** |
| **`08_Stage1_cand` (`pilot1e7` 10M)** | **Texel S1 (`EP+NFI`)** | — | **`4.92209e44`** (`6.37e41`) | **`4.91051e44`** (`6.37e41`) | **`4.82359e44`** (`6.28e41`, `+B_omit`) | **`1.0180`** (`1.0204` Tr) | **`8.6990e42` (`1.77%`)** | **`1.000×`** |
| **`08_Stage1_cand` (`big9e8` C38)** | **Texel S1 (`9e8` ref)** | — | `4.92581e44` | — | **`4.82763e44`** (`6.62e40`, `+B_omit`) | `1.0204` (Tromp) | `9.818e42` (`1.99%`, Tromp) | `1.0008×` |
| **`09_True_|L|`** (`pilot` C23 / Öst.) | **True Legal `L`** | — | `4.9215e44` | `4.9099e44` | **`4.82300e44`** (`6.30e41`) / **`4.82369e44`** (`1.97e41`) | `1.0180` | `~8.70e42` (`1.77%`) | `1.000×` |

*(Footnotes: [1] On 1M `01_BC`, our table filters `m_BC_cpr > 0` [`5.19116e45` D1] to match the exact `cpr` urposition support, whereas `m2_exact/SPEC_R.md`'s `R_BC` filters `O >= minopp` [`m_BC_head > 0`, `5.19126e45` D1], differing on 12 C6 EP draws; similarly on 1M `07_all_static_013`, `raw = 82,605` vs `013`'s `82,606` because 1 EP draw has `m_BC_cpr = 0` while `m_BC_head >= 1` [C16], and on `pilot1e7`'s `831,706` `cprgen` survivors exactly `8` EP draws have `m_BC_cpr = 0`. [2] In `pilot1e7` `c*.surv.tsv`, column `sp[3]` is `m_full`/`m_head` and `sp[4]` is `m_cpr`; using `sp[4]` and including all `564,026 = 564,024 unknown + 2 unknown:fail` Stage-1 candidates reproduces C21/022's `4.823586e44` [`+B_omit 6.64e39`] digit-for-digit.)*

### 1.3 Anatomy of the `033 local` (`2.0305e45`) → `C35` (`1.0039e45`) Decomposition (`COMPUTED` + `ESTIMATED`)

Separating every component between `033 local` (`2.0305e45` exact `head` / `2.0258e45` 1M BC-urpos) and `C35` (`1.0039e45` exact `head` / `9.9982e44` 1M BC-urpos):

| Component | BC-Urpos Delta (1M `ESTIMATED`) | D1-Pos Delta (1M `ESTIMATED`) | Share of `033 local` |
|---|---:|---:|---:|
| **`033 local` baseline (`BC + adjK + localNTM`)** | `2.02584e45` (exact `head`: `2.03050e45`) | `1.99347e45` | `100.00%` |
| − Exact distant NTM rays (`K_far >= 1`, all 18 cases) | **`-8.02145e44`** | **`-7.90930e44`** | **`-39.60%`** |
|  ↳ `K_far = 1` (single distant checking ray) | `-6.5261e44` | `-6.4315e44` | `-32.21%` |
|  ↳ `K_far = 2` (double distant checking rays) | `-1.3486e44` | `-1.3323e44` | `-6.66%` |
|  ↳ `K_far >= 3` (`3`: `1.371e43`, `4`: `9.25e41`, `5`: `4.36e40`) | `-1.4680e43` | `-1.4551e43` | `-0.72%` |
| `= 04c_exact_NTM` (exact non-Bonferroni `K_far = 0`) | **`1.22370e45`** | **`1.20254e45`** | **`60.40%`** |
| + **Bonferroni-2 overshoot** on all-18 `A2` (`(K-1)(K-2)/2` at `K>=3`) | **`+1.6748e43 ± 4.54e41`** | **`+1.6568e43 ± 4.48e41`** | `+0.83%` (`+1.35%` of `A2`) |
| `= 04b_036_A2_bonf2` (exact `head`: `1.24513e45`) | `1.24044e45` | `1.21910e45` | `61.23%` |
| − **`Mode B` (`wM+bM <= 4`, `case 000`)** on `A2` (incl. Bonf-2 weight) | **`-2.40627e44`** (exact `head`: `-2.41248e44`) | **`-2.37356e44`** | **`-11.88%`** (`-19.40%` of `A2`) |
| **`= C35` (`Mode B <=4 case 000 + A2 all-17`, exact `head`: `1.00389e45`)** | **`9.99817e44`** | **`9.81744e44`** | **`49.35%`** |
| *Contrast: Exact non-Bonferroni `exact_NTM + Mode B <=4 (000)`* | *`9.85402e44`* (`-1.44e43` Bonf-2 overshoot removed!) | *`9.67492e44`* | *`48.64%`* |
| *+ Extend `Mode B <=4` to remaining 17 castling/EP slices* | *`-3.307e42`* (`-0.34%`) | *`-3.188e42`* | *`-0.16%`* |
| *+ Extend `Mode B` from `wM+bM <= 4` to ALL `(wM, bM)` (`5, 6, ...`)* | ***`-1.92e41` (`-0.02%`, negligible!)*** | ***`-1.92e41` (`-0.02%`)*** | *`-0.01%`* |

**Critical Insight for M2 (`@builder-exact`):**
1. **`Mode B` at `wM+bM >= 5` gives virtually zero extra cut (`-0.02%`)!** `99.92%` of `Mode B`'s entire power (`-19.74%` out of `-19.76%` inside `exact_NTM`) already occurs at `wM+bM <= 4` (`C35`'s 15 `(wM, bM)` buckets). Earlier `C35` roadmap prose over-estimated `wM+bM = 5` (confirmed against `036/diag_n3_50k_output.txt` line 16: even full `N3a` removes only `0.52%` at `caps = 5`).
2. **To beat `C35` (`1.003886e45`) with an explicit non-Bonferroni set `R`**, excluding distant NTM rays (`K_far = 0`, `-39.6%`) is **mandatory** — without `K_far = 0`, even stacking `local + Mode B + N1 + B1 + B2` leaves `1.254e45` D1 (`1.275e45` BC-urpos). Conversely, combining `exact_NTM` (`K_far = 0`) + `Mode B (wM+bM <= 4)` + multiplicity-1 D1 collapse ALREADY reaches **`~9.64e44` distinct D1 positions** (strictly below `1.003886e45` AND strictly below `10^{45}`, with ZERO Bonferroni!).

### 1.4 Urposition Multiplicity Distribution (`m_BC` Breakdown, `COMPUTED`)

Across every rung from `BC` to `|L|`, **`98.4%–98.7%`** of distinct D1 positions have `m_BC = 1`; `~74%–77%` of all excess urposition inflation comes from `m_BC = 2` (`1.1%–1.4%` of D1 positions) and `~21%–24%` from `m_BC = 3` (`0.17%–0.21%` of D1 positions); `m_BC >= 4` contributes `< 2.5%` of excess inflation:

| Rung | `m_BC = 1` (% D1) | `m_BC = 2` (% D1 / % Excess) | `m_BC = 3` (% D1 / % Excess) | `m_BC >= 4` (% D1 / % Excess) | Max `m_BC` obs. | BC Infl $\mu_{\text{BC}}$ | Tromp Infl $\mu_{\text{cpr}}$ |
|---|---:|---:|---:|---:|---:|---:|---:|
| `01_BC` (1M) | `98.685%` | `1.137%` / `75.34%` | `0.168%` / `22.23%` | `0.010%` / `2.44%` | `10` | `1.01509` | `1.01980` |
| `03_local` (1M) | `98.592%` | `1.208%` / `74.39%` | `0.188%` / `23.16%` | `0.011%` / `2.45%` | `10` | `1.01624` | `1.02116` |
| `04c_exact_NTM` (1M) | `98.482%` | `1.294%` / `73.56%` | `0.211%` / `23.97%` | `0.013%` / `2.47%` | `10` | `1.01760` | `1.02291` |
| `07_all_static` (`pilot1e7` 10M) | `98.504%`* | `1.280%`* | `0.205%`* | `0.011%`* | `15` | **`1.01722`** | **`1.02230`** |
| `08_S1_cand` (`pilot1e7` 10M) | `98.41%`* | `1.39%`* | `0.19%`* | `0.01%`* | `15` | **`1.01803`** | **`1.02044`** |

*(Starred `pilot1e7` percentages derived directly from `gap_decomp_output.txt` lines 177–179 exact histograms over `831,706` / `564,026` survivors.)*

---

## Section 2. Texel `ProofKernel` / `forced:` / `ExtProofKernel` Exact Input Dependency Audit (Deliverable B)

### 2.1 Complete Stage-1 Call Graph (`PROVEN` from `external/texel/lib/texelutillib/pg/`)

Texel Stage 1 (`texelutil proofgame -f`) executes `ProofGameFilter::computeExtProofKernel(startPos, line, log)` (`proofgamefilter.cpp:259-332`) in **three sequential stages**:

1. **Stage 1A — Bare `ProofGame` lower-bound screen (`proofgamefilter.cpp:270-277`):**
   - Calls `ProofGame(startPosFEN, line.fen, analyzeLastMoves=false, {}, useNonForcedIrreversible=false, log)` (`proofgame.cpp:100-137`):
     - `TextIO::readFEN(goal)` + round-trip check (`proofgame.cpp:113-115`) → throws `"Lossy FEN conversion"` on non-strictly-legal EP (`DECISIONS.md` D1).
     - `validatePieceCounts(goalPos)` (`proofgame.cpp:118, 277-299`).
   - Runs `pg.search(maxNodes=2)` (`proofgame.cpp:302-456`), evaluating `distLowerBound` (`:549-597`): `enoughRemainingPieces`, `computeBlocked`, `capturesFeasible`, and `computeNeededMoves` (`computeShortestPathData` + `solveAssignment` + `computeAllCutSets`, `:745-895`).
   - **Depends on ALL 2D piece squares (routing, shortest paths, blocked-king pawn attacks `:1091-1101`, and 32-man `computeDeadlockedPieces` `:1511-1572`).** Returns `INT_MAX` → `illegal: Other`.

2. **Stage 1B — Retrograde `computeLastMoves` + 2-node search (`proofgamefilter.cpp:279-288`):**
   - Constructs `ProofGame(startPosFEN, line.fen, analyzeLastMoves=true, {}, useNonForcedIrreversible, log)` (default `true`; `false` when `TEXEL_PATCH_NFI=1` per `texel_session2b_v3.patch:62`).
   - Inside the constructor (`proofgame.cpp:120-121`), `computeLastMoves(startPos, goalPos, useNonForcedIrreversible, lastMoves, log)` (`proofgame.cpp:140-269`) **mutates `goalPos` by reference**:
     - Generates reverse moves (`RevMoveGen::genMoves`, `:149, 180`; C9 fix `TEXEL_PATCH_EP=1` sets `includeAllEpSquares=true`).
     - Splits into `quiets`, `quietsInCheck`, and `irreversibles` (captures, or pawn moves when `occupiedBB >= 25`, `:151-164`).
     - Tests `quietsInCheck` and `irreversibles` via `knownIllegal(um)` (`:193-220`), which recursively invokes BOTH `ProofKernel`+`ExtProofKernel` (`:201-206`) AND `ProofGame(..., maxNodes=2)` (`:210-213`) on the predecessor `tmpPos`.
     - If `unMoves.empty()`: throws `"No possible last move"` (`:247`, zero reverse moves) or `"No possible last move, all moves rejected"` (`:245`, all reverse moves failed `knownIllegal`).
     - If `unMoves.size() == 1` (`:250-256`), **OR** if `useNonForcedIrreversible && !validQuiet` (`:257-263`, the C10 bug picking `unMoves[0]`), **unmakes the move on `goalPos` and loops!**
   - **Depends on ALL piece squares, side-to-move, castling rights, and en passant square.** Crucially, any rewind changes `pg.getGoalPos()` before Stage 1C runs!

3. **Stage 1C — `ProofKernel` + `ExtProofKernel` (`proofgamefilter.cpp:289-321`):**
   - Computes `blocked` via `pg.computeBlocked(startPos, blocked)` (`proofgamefilter.cpp:290-292`, `proofgame.cpp:1406-1508`); if `false`, sets `blocked = 0xffffffffffffffffULL`.
   - Constructs `ProofKernel pk(startPos, pg.getGoalPos(), blocked, log)` (`proofgamefilter.cpp:293`) and runs `pk.findProofKernel(kernel, extKernel, 8ULL << 30)` (`:299`, `proofkernel.cpp:181-206`).

### 2.2 Exact Input Dependency Matrix (`PROVEN` line-by-line from C++ source)

Let $G = \text{pg.getGoalPos()}$ be the goal position handed to `ProofKernel` at `proofgamefilter.cpp:293` (equal to the input FEN whenever `computeLastMoves` performs 0 rewinds).

| 4-Field FEN Input Feature | Bare `ProofKernel` (`res == FAIL` vs `!= FAIL`) | `No proof kernel forced: ...` (`proofgamefilter.cpp:302-306`) | `ExtProofKernel` (`res == PROOF_KERNEL` vs `EXT_PROOF_KERNEL`) | Upstream `computeLastMoves` & `distLowerBound` | Exact `file:line` Citations (`PROVEN`) |
|---|---|---|---|---|---|
| **Pawn column W/B sequences (`a..h`)** | **YES** (`goalColumns[0..7]`) | **YES** (via `ProofKernel`) | **YES** (via `PkMove` path) | **YES** | `proofkernel.cpp:40, 135-144, 576` |
| **Unmoved rank-2/7 home pawn bits** | **YES** (`blocked`, `firstCanMove`, `canPromote`, `deadBishops`) | **YES** (seals `c1/f1/c8/f8`!) | **YES** (via `ProofKernel`) | **YES** | `proofgame.cpp:1414-1418`; `proofkernel.cpp:58-72, 81, 146-156` |
| **Exact non-home pawn ranks (`y ∈ 3..6`)** | **ONLY via 2D pawn-cone overflow** in `computeBlocked` (`bPawnReachable[sq][5]` → `blocked=~0ULL`) | **ONLY via `computeBlocked` overflow** | **YES — PRIMARY NEW INPUT** (`goalYPos[i]` rank-CSP bounds `var <= y` / `var >= y`) | **YES** | `proofgame.cpp:1428-1444, 1461-1477`; `extproofkernel.cpp:245-260, 332-380` |
| **12 material counts `(Q,R,DB,LB,N,P)` × 2** | **YES** (`goalCnt`, bishop colour split!) | **YES** (`remainingCaptures`, `excessCnt`) | **YES** (bishop-capture parity `makeEven`/`makeOdd`) | **YES** | `proofkernel.cpp:40, 125-133, 490-506`; `extproofkernel.cpp:176-183` |
| **Castling mask `(K, Q, k, q)`** | **YES** (`minRooks`, `blocked` on `e1,a1,h1,e8,a8,h8`, `blockedByKing` disabling `d`/`f` prom) | **YES** | **Output-only** (`getSquare` avoids castling rooks; zero CSP constraints added) | **YES** | `proofkernel.cpp:41-42, 50-55, 83-87`; `proofgame.cpp:1491-1502`; `extproofkernel.cpp:81, 102-105` |
| **Sealed back-rank bishops at `(x,0)/(x,7)`** | **YES**: `BBISHOP`/`WBISHOP` on sealed home rank (`blocked` + `deadBishops` at `c1,f1,c8,f8`) & enemy bishop on sealed prom rank (`bishopPromRequired`) | **YES — SOLE SOURCE OF `forced:` TOKENS** (`initSearch1` pushes `bxDB/bxLB/wxDB/wxLB`!) | **NO** (never read in `extproofkernel.cpp`) | **YES** (`shortestPaths`) | `proofkernel.cpp:56-73, 215-227, 408-445`; `proofgamefilter.cpp:302-306` |
| **`WROOK`/`WQUEEN` on `{d8,f8}` (or `r/q` on `{d1,f1}`) when enemy `e8`/`e1` blocked** | **YES (subtle C++ catch!)**: sets `canRQProm` on file `e` | **YES** (via `ProofKernel`) | **NO** | **YES** | `proofkernel.cpp:50-55, 87-96, 666-668` |
| **Deadlocked home-rank squares (`totalMen == 32` ONLY)** | **YES** (`computeDeadlockedPieces` → `blocked=~0ULL` if mismatch) | **YES** | **NO** | **YES** | `proofgame.cpp:1504-1505, 1511-1572` |
| **All other non-pawn piece squares (preserving bishop square colour)** | **NO — 100% INVARIANT** | **NO — 100% INVARIANT** *(unless `computeLastMoves` rewinds `G`!)* | **NO — 100% INVARIANT** *(surprise `PROVEN` finding!)* | **YES** (checks, 1-ply retro, routing, NFI) | `proofkernel.cpp:34-1181`; `extproofkernel.cpp:45-409` (exhaustively audited) |
| **Side to move (`w` vs `b`) & En passant square** | **NO — 100% INVARIANT** | **NO — 100% INVARIANT** *(unless `computeLastMoves` rewinds `G`!)* | **NO — 100% INVARIANT** | **YES** | Never referenced anywhere in `proofkernel.*` or `extproofkernel.*` |

**Theorem (`PROVEN` from `proofkernel.cpp:257-308`):** Ignoring `maxNodes` (`ABORT`), `computeExtKernel()` (`extproofkernel.cpp`) NEVER alters whether `ProofKernel::search` returns `FAIL` vs `!= FAIL` because `ht.insert(myState)` executes strictly when `!hasProofKernel` (`:303-305`), and returning `PROOF_KERNEL` vs `EXT_PROOF_KERNEL` both set `hasProofKernel = true` (`:291-297`).

**Why C10's witness emitted `illegal: No proof kernel forced: wxLB` (`PROVEN` + `COMPUTED`):** In `r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -`, `b7` is empty in the input FEN, so `c8` is NOT initially sealed. Under default `useNonForcedIrreversible=true`, `computeLastMoves` (`proofgame.cpp:257-263`) wrongly assumes `40. e6xf7(Q)` (`New goalPos: .../R1pppqpp/1p2PPP1/... w kq -`), which makes Black's `b7-b6` a **second** forced last move (`audit_proofkernel_output.txt:79-82`)! Unmaking `b7-b6` restores `p` on `b7`, sealing `c8` (`b7=p, d7=p`) while `c8=N != b`, putting `c8` into `deadBishops` and causing `initSearch1()` to emit `forced: wxLB`!

### 2.3 Empirical Invariance & Positive-Control Perturbation Tests (`COMPUTED`)

Executed via [`audit_proofkernel.py`](audit_proofkernel.py) → [`audit_proofkernel_output.txt`](audit_proofkernel_output.txt) (`seed = 20261208`, `13.21 s` on CPU 1 `BelowNormal`, `D:\tools\builds\texel-patched\texelutil.exe -j 1 proofgame -f`):

- **Suite 1 — Random Non-Pawn Piece-Square & STM Invariance (`40` real `pilot1e7` `28..31`-man positions with `>= 2` quiet non-check reverse moves; `5` full non-pawn random shuffles preserving bishop square colour & unmoved sealed back-rank squares + `1` shuffle with STM flipped per base position = `280` FENs):**

| Category | Base Re-check | Non-Pawn Piece Shuffles | Shuffle + STM Flip | Result |
|---|---:|---:|---:|---|
| `illegal: No proof kernel` (bare) | `10 / 10` | **`50 / 50`** | **`10 / 10`** | **100% INVARIANT** |
| `illegal: No proof kernel forced: X` (exact same `X`) | `10 / 10` | **`50 / 50`** | **`10 / 10`** | **100% INVARIANT** |
| `illegal: No extended proof kernel` (`ExtProofKernel`) | `10 / 10` | **`50 / 50`** | **`10 / 10`** | **100% INVARIANT** |
| `unknown:` (Stage-1 candidate) | `10 / 10` | **`50 / 50`** | **`10 / 10`** | **100% INVARIANT** |
| **Total Suite 1** | **`40 / 40`** | **`200 / 200`** | **`40 / 40`** | **`280 / 280` (`0` mismatches)** |

- **Suite 2 — Targeted Minimal 1-Edit Positive Controls (`20 / 20` PASS; all exact FENs logged in [`audit_proofkernel_output.txt`](audit_proofkernel_output.txt#L48-L68)):**
  - **`P1` (Bishop colour flip on real `pilot1e7`, `B@f4 -> d1`):** `unknown:` ↔ `illegal: No proof kernel` (**PASS**).
  - **`P2` (Sealed home bishop `deadBishops` on real `pilot1e7`, same-colour dark `b@f8 -> h2`):** `unknown:` ↔ `illegal: No proof kernel forced: wxDB` (**PASS**).
  - **`P3` (Sealed promotion-rank bishop `wLB e4 -> h8` behind `g7,h7=p`, same light colour):** `unknown:` → `illegal: Other` (caught even before `ProofKernel` by Step-1 `distLowerBound`, **PASS**).
  - **`P4` (Castling `blockedByKing`, `cstl='-'` vs `'k'` blocking `d8` promotion):** `unknown:` ↔ `illegal: No proof kernel` (**PASS**).
  - **`P5` (`canRQProm` on file `e` at `proofkernel.cpp:87-96`, `cstl='k'`):** `Q@d8` → `unknown:`, moving ONLY `Q` off `d8 -> a5` → `illegal: No proof kernel`, while `3N` (`N@a5`) stays `unknown:` (**3/3 PASS** — directly witnesses our subtle C++ catch!).
  - **`P6` (`ExtProofKernel` exact pawn-rank sensitivity on real `pilot1e7`, shifting 1 pawn `g6 -> g5` with identical `goalColumns` & home pawns):** `illegal: No extended proof kernel` ↔ `unknown:` (**PASS**).
  - **`P7` (Upstream `computeLastMoves`):** C10 witness flips `illegal: No proof kernel forced: wxLB` (`NFI=0`) ↔ `unknown:` (`NFI=1`); orth+orth double check `Ra5+Rh5` flips `unknown:` → `illegal: No possible last move` (**4/4 PASS**).
  - **`P8` (32-man `computeDeadlockedPieces`):** swapping deadlocked `Ra1 <-> Qd1` behind 8 unmoved pawns flips `legal:` → `illegal: Other` (**3/3 PASS**).

### 2.4 Empirical Breakdown of Stage-1 Rejection Strings (`COMPUTED`)

From [`gap_decomp_output.txt`](gap_decomp_output.txt#L181-L210), across ALL `100` chunks of read-only `D:\tools\runs\pilot1e7` (`10,000,000` draws, `831,706` `cprgen` survivors, `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`) and Tromp's `2M` outputs (`Texel.out.94903` + `Texel.out.95544`, `190,447` `Legality.hs` survivors; `1` free-text line skipped in `95544`):

| Stage-1 Verdict / Rejection String | `pilot1e7` (`cprgen` 831,706) | `% S1 Ill` (`pilot1e7`) | `pilot1e7` D1 Mass (`ESTIMATED`, SE) | Tromp 2M (`94903` + `95544` = 190,447) | `% 2M Ill` | Tromp 1M Post-`013` (`82,605`) |
|---|---:|---:|---:|---:|---:|---:|
| **`unknown:` / `legal:` (Stage-1 pass)** | **`564,024`** (+`2` `fail`) | — | **`4.8235e44`** (`6.27e41`) | `112,754` (`legal:`) | — | `56,011` (`legal:`) |
| **`illegal: No proof kernel` (bare)** | **`198,503`** | **`74.16%`** | **`1.6929e44`** (`3.79e41`) | `40,095` (`20,400 + 19,695`) | `51.61%` | `20,398` (`1.7405e44` D1) |
| **`illegal: No possible last move, all moves rejected`** | **`60,644`** | **`22.66%`** | **`5.1683e43`** (`2.11e41`) | `11,617` (`5,561 + 6,056`) | `14.95%` | `5,284` (`4.5115e43` D1) |
| **`illegal: No extended proof kernel`** | **`3,551`** | **`1.33%`** | **`2.8899e42`** (`4.94e40`) | `762` (`388 + 374`) | `0.98%` | `388` (`3.1496e42` D1) |
| **`illegal: Other`** (`distLowerBound`) | **`2,872`** | **`1.07%`** | **`2.2676e42`** (`4.35e40`) | `9,117` (`4,131 + 4,986`) | `11.73%` | `288` (`2.2697e42` D1) |
| **`illegal: No proof kernel forced: ...`** (`deadBishops`) | **`1,901`** | **`0.71%`** | **`1.3151e42`** (`3.20e40`) | `955` (`487 + 468`) | `1.23%` | `206` (`1.4217e42` D1) |
| **`illegal: No possible last move` (bare)** | **`209`** | **`0.08%`** | **`1.7592e41`** (`1.23e40`) | `14,136` (`7,422 + 6,714`) | `18.19%` | `18` (`1.5708e41` D1) |
| **`illegal: Lossy FEN conversion`** (bad EP) | `0` (caught by `cprgen`) | `0.00%` | `0` | `988` (`491 + 497`) | `1.27%` | `0` |
| **`illegal: manual`** (passed Stage 1!) | *(Stage 2: `1/2,851` `#13`)* | — | *(Stage 2: `~1.7e41`)* | `23` (`12 + 11`) | `0.03%` | `12` (`1.0036e41` D1) |
| **Total Stage-1 Illegal** | **`267,680`** (`32.18%`) | **`100.00%`** | **`2.2763e44`** | **`77,693`** (`40.80%`) | **`100.00%`** | **`26,594`** |

**`forced:` Token Exhaustive Audit (`COMPUTED`):** Across all `1,901` `pilot1e7` `forced:` rejections (`wxDB: 499, bxLB: 476, wxLB: 464, bxDB: 459, bxDB wxLB: 2, bxLB wxDB: 1`) AND all `955` Tromp 2M `forced:` rejections (`487` + `468`), **`2,856 / 2,856` (`100.00%`)** are strictly subsets of the four `deadBishops` home-bishop captures `{bxDB, bxLB, wxDB, wxLB}`!

**Key Strategic Takeaway:** After static cheap rules (`all_static = 7.100e44` D1), **`76.20%` (`1.735e44` D1)** of the entire remaining `all_static → Stage 1` gap (`2.276e44` D1) is **`ProofKernel` + `ExtProofKernel`**, which depend **zero** on non-pawn piece squares (modulo sealed back-rank bishops)! Even much of the remaining `22.66%` (`5.17e43` D1, `all moves rejected`) is 1-ply retro calling `ProofKernel` on check-evasion predecessors (`proofgame.cpp:193-206`).

---

## Section 3. Master Ranking Table: Candidate Exclusions Inside `2.0305e45` (Deliverable C)

All standalone cuts below are **`ESTIMATED`** from Tromp 1M (`gap_decomp_output.txt` §4), `pilot1e7` 10M (§5), and `036/diag_n3_50k_output.txt`, ranked by **explicit non-Bonferroni countability ROI** (exact mass removed vs exact-DP state space & uniform DP-walk samplability for M2/M3).

| Rank | Candidate Exclusion | Mass Removed inside `033 local` (`2.0305e45` BC / `1.9935e45` D1) | Mass Removed inside `exact_NTM` (`1.224e45` BC / `1.203e45` D1) | Explicit Non-Bonf? | Exact-Counting DP Difficulty & State Space | M2/M3 Verdict |
|---:|---|---:|---:|---|---|---|
| **1** | **Exact 8-ray distant NTM slider checks (`K_far = 0`)** | **`-8.02e44` (`-39.60%`)** / `-7.91e44` D1 | *(defines baseline; removes `+1.67e43` Bonf-2 overshoot vs `A2`)* | **YES** (beats `033`/`036` Bonf-2!) | **Moderate–Hard (1-king):** Full 8-ray signed IE over $2^8 = 256$ subsets (actually $\le 8$ rays of length $\ge 2$, many short; on `case 000`, 32 L-R king squares; ray-pawn coupling along 8 files is exact via per-file pawn masks along active rays + 5-zone placement). Or exact ray-blocker DP! | **#1 ESSENTIAL LEVER** — mandatory to beat `1.0039e45` explicitly! |
| **2** | **`Mode B` 7-role Pawn-Column Chain DFA (`wM+bM <= 4`)** | **`-3.87e44` (`-19.08%`)** / `-3.81e44` D1 | **`-2.42e44` (`-19.74%`)** / **`-2.38e44` D1** | **YES** | **Easy–Moderate (1-king):** Minimized 8-file DFA has max `588` states / `46` Pareto outputs (`036` verified), only 15 `(wM, bM)` buckets (`wM+bM <= 4`); zero non-pawn square coupling! Directly DP-walk samplable. | **#1 PARTNER TO `K_far=0`** → `~9.82e44` BC / **`~9.64e44` D1** (beats `C35` & `$10^{45}$`!) |
| **3** | **2-King `B2` (`k_loc(s_K) <= 1`: no local STM double+ check) + `B1` (`no_bP_rank7`)** | **`-4.19e44` (`-20.66%`)** / `-4.13e44` D1 (`B2`: `-20.24%`, `B1`: `-1.03%`) | **`-2.54e44` (`-20.74%`)** / **`-2.50e44` D1** (`B2`: `-20.30%`, `B1`: `-1.06%`) | **YES** | **Moderate (2-king):** Condition on `1,806` L-R non-adjacent `(s_k, s_K)` pairs (`case 000`); zero ray coupling (pure local neighborhoods around `s_k` & `s_K`, 6-zone placement with $k_{\text{loc}}(s_K) \in \{0, 1\}$). Stacks orthogonally with `Mode B` + `exact_NTM` → **`~7.49e44` D1 (`1.55×` `|L|`)**! | **HIGH-CEILING PHASE 2** (huge orthogonal `-20.7%`, `~50×` more king pairs than 1-king) |
| **4** | **Multiplicity-1 D1 Pawn Collapse (`m_R(x) = 1`, `R = R_WTM ⊔ flip(R_WTM)`)** | **`-3.24e43` (`-1.60%`)** (excess urpositions collapsed) | **`-2.12e43` (`-1.73%`)** (`-1.78e43` after `Mode B`) | **YES** (true set `R ⊂ D1`!) | **Easy (1-king file DP):** Replace Tromp's `C(O, minopp)` opposing-pair selection with direct file-by-file placement of valid pawn subsets tracking `(wp, bp, O_files, light_pawns)` — each 8-file pawn board is counted **once (`m = 1`)**! Check `O >= minopp` directly at file 8 (C19 proved). | **HIGHEST M3 ROI** — eliminates `1/m` variance floor & C6 `B_omit`, clean pure Bernoulli hybrid! |
| **5** | **`N1` Sealed/Trapped Home & Promotion-Rank Bishops (`C1 + sealed12 + deadTrap + sealedProm`)** | `-4.03e43` (`-1.99%`) / `-3.84e43` D1 | `-2.54e43` (`-2.07%`) / `-2.41e43` D1 | **YES** | **Easy–Moderate (1-king):** Only reads home-rank unmoved pawn bits on `a2..h2, a7..h7` (already in pawn file DP) + special back-rank bishop slots on `(x,0)/(x,7)`! Orthogonal to `B2`; adds `~-1.3%` on top of `Mode B`. | **CLEAN 1-KING ADD-ON** (good secondary tighten, ~1.3%–2.0%) |
| **6** | **Full `N3a` / Bare `ProofKernel` File-DP (beyond `Mode B`)** | `~-4.7e44` (`~-23.3%`, `036` `N3a` 50k) up to `~-5.5e44` (full bare PK) | `~-2.86e44` (`~-23.35%`, `N3a`) + `~1.71e44` D1 past `all_static` | **YES** (`PROVEN` piece-sq invariant!) | **Hard (Research Project):** Bare `ProofKernel` is `PROVEN` (§2.2) invariant to non-pawn squares (modulo sealed back-rank bishops & `{d8,f8}` castling), so in principle it is a **pure 8-file pawn-structure + material count predicate**! However, exact counting requires tracking `(goalColumns[0..7], unmoved2/7, wProm, bProm, wM, bM)` — naive 8-file DFA explodes (`>10^6` states without aggressive Myhill–Nerode minimization by `(caps <= 5)`). | **FUTURE HOLY GRAIL** (would push `|R|` from `~7.5e44` down to `~5.4e44`–`~4.9e44`, `~1.05×–1.12×` `|L|`!) |
| **7** | **`Mode B` Extension to ALL `(wM, bM)` (`wM+bM >= 5`)** | `-2.4e41` (`-0.01%` over `<=4`) | **`-1.9e41` (`-0.02%` over `<=4`)** | **YES** | **Easy** (same DFA, larger `(wM, bM)` table), **but essentially ZERO mass gain!** | **SKIP** (`wM+bM <= 4` captures `99.92%` of `Mode B`) |
| **8** | **Distant STM Double/Triple Checks (`tm3`, `trompDbl`, `B4` obtuse)** | `tm3`: `-2.53e44` (`-12.5%`); `trompDbl`: `-2.44e44` (`-12.1%`) | `tm3`: `-1.56e44` (`-12.7%`); `trompDbl`: `-2.44e44` (`-20.0%`) | **YES** (in principle) | **Very Hard (2-king + 16 rays):** Simultaneous distant ray blockers around BOTH `s_k` and `s_K` (`~1,806` king pairs × up to 8 STM rays, many intersecting NTM rays!). Note `B2` (Rank 3, zero STM rays!) already captures `~75%` of `B4` / `trompDbl`! | **DEFER / SKIP** (`B2` gets the lion's share with zero STM rays!) |
| **9** | **1-Ply Retrograde (`retro1` + Stage-1 `No possible last move`)** | `retro1`: `-3.11e44` (`-15.4%`) | `retro1`: `-3.11e44` (`-25.4%`); S1 `all moves rejected`: `-5.17e43` D1 past `all_static` | **NO** (per-position retro) | **Intractable for exact DP:** Depends on exact piece-attack geometry, pinned pieces, last-move un-captures, and recursive `ProofKernel` on predecessors (`proofgame.cpp:140-269`). Note `B1 + B2 + tm3` already subsume ~`80%` of `retro1`! | **LEAVE TO HYBRID SAMPLING** (cheap `cprgen` filter in Phase 0) |
| **10** | **`ExtProofKernel` (Pawn Rank-CSP beyond bare `ProofKernel`)** | *(in `all_static` tail)* | **`-2.89e42` D1** (`1.33%` of S1 illegals; `0.60%` of `|L|`) | **YES** (in principle, `PROVEN` §2.2) | **Very Hard vs Tiny Mass:** Although `ExtProofKernel` ignores non-pawn squares, it reads **exact 2D pawn ranks** (`y ∈ 2..7`, `3^6 = 729` patterns/file instead of `128` column strings) AND solves a global rank-inequality CSP across all 8 files, for only `0.60%` of `|L|`! | **LEAVE TO HYBRID SAMPLING** (tiny `2.89e42` mass, huge state blowup) |
| **11** | **Stage-1 `Other` (`distLowerBound` routing) & Deep Stage-2 Search (`#13`, `17_illegal`)** | *(deep tail)* | `Other`: **`-2.27e42` D1** (`0.47%` of `|L|`); Stage-2 hard: **`~1.7e41–3.9e41` D1** (`0.035%–0.08%` of `|L|`) | **NO** | **Fundamentally Uncountable (`PROVEN` structural limit):** Global 2D piece routing, shortest-path cutsets, and multi-ply temporal cycles (like Pilot `#13` / `C37` `cert039` space-time DAGs) cannot be factored into a counting DP. | **HYBRID SAMPLING CORE** — this `~0.04%–0.08%` tail is why exact counting + small sampled correction is the right architecture! |

---

## Section 4. Reproduction Commands & Saved Artifacts (`experiments/044-hybrid-bound/m1_gap/`)

| File | Description |
|---|---|
| [`run_capped.ps1`](run_capped.ps1) | Zero-popup PowerShell launcher enforcing `PriorityClass=BelowNormal` & `ProcessorAffinity=2` with live `Get-Process` logging (including `uv` venv child PIDs) |
| [`cpu_cap_confirm.txt`](cpu_cap_confirm.txt) | Saved live `Get-Process` confirmations for all `python` and `texelutil` runs (`PriorityClass=BelowNormal`, `ProcessorAffinity=2`) |
| [`gap_decomp.py`](gap_decomp.py) | Read-only gap decomposition, exact `m_BC`/`m_cpr` multiplicity inflation, standalone exclusion table, and 2M + `pilot1e7` Stage-1 rejection string audit |
| [`gap_decomp_output.txt`](gap_decomp_output.txt) | Full raw output (`1,000,000` Tromp 1M rows + `10,000,000` `pilot1e7` draws / `831,706` survivors + `190,447` Tromp 2M rows) |
| [`gap_decomp_summary.json`](gap_decomp_summary.json) | Machine-readable JSON summary of all rung/exclusion/rejection metrics |
| [`audit_proofkernel.py`](audit_proofkernel.py) | Deterministic (`seed=20261208`) invariance (`280` FENs) & minimal 1-edit positive-control (`20` FENs) battery against `texelutil.exe` |
| [`audit_proofkernel_output.txt`](audit_proofkernel_output.txt) | Full raw output (`280/280` 100% invariant + `20/20` controls PASS + exact FENs + C10 stderr excerpt) |
| [`GAP_AND_PROOFKERNEL.md`](GAP_AND_PROOFKERNEL.md) | This Milestone 1 report |

```powershell
# Re-run Deliverable A + empirical B (strictly BelowNormal, CPU 1 affinity 2):
powershell -NoProfile -ExecutionPolicy Bypass -File "experiments\044-hybrid-bound\m1_gap\run_capped.ps1" `
  -FilePath "D:\tools\venv\Scripts\python.exe" `
  -Arguments "-B -I experiments\044-hybrid-bound\m1_gap\gap_decomp.py" `
  -StdOutPath "experiments\044-hybrid-bound\m1_gap\gap_decomp_output.txt" `
  -StdErrPath "D:\tools\tmp\044\m1\gap_decomp.err" -AffinityMask 2

# Re-run Deliverable B invariance & positive-control battery (strictly BelowNormal, CPU 1 affinity 2):
powershell -NoProfile -ExecutionPolicy Bypass -File "experiments\044-hybrid-bound\m1_gap\run_capped.ps1" `
  -FilePath "D:\tools\venv\Scripts\python.exe" `
  -Arguments "-B -I experiments\044-hybrid-bound\m1_gap\audit_proofkernel.py" `
  -StdOutPath "experiments\044-hybrid-bound\m1_gap\audit_proofkernel_output.txt" `
  -StdErrPath "D:\tools\tmp\044\m1\audit_proofkernel.err" -AffinityMask 2
```
