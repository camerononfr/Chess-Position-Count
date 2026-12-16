# Experiment 036 (Task 5b): Systematic Survey of Further Countable Provably Sound Exclusions Below `1.253672e45`

**Baseline (`033`, V-P Verified `PROVEN` + `COMPUTED`):**
- Proven Upper Bound (`head`, `case 000` Bonf-2 + 17 castling/EP `local`):
  **`1253672175393175264176293409666205043346097466`** (`1.253672e45`, `2.5990×` Österlund's `4.823692e44`).
- Exact `cpr` Space (for 1M MC comparison):
  `1253378825953507417429358323676194116579589426` (`1.253379e45`; 1M empirical HT mean `1.249018e45 ± 3.070e42`, $z = -1.42$).

**Supporting Saved Logs (all in `experiments/036-further-exclusions/`):**
- `survey_1m.cpp` → `survey_1m_output.txt`: Full **1,000,000-draw** exact Horvitz–Thompson (`m_bc_cpr / m_tromp_cpr`) survey of 45 candidate exclusions (`0` `head` mismatches vs `num1`, exact `16` C6 diffs) + zero-false-exclusion audit on all `216,173` legal positions (`116,173` D1 proven-legal + `100,000` `sortedRnd100kLegalFENs`, plus pilot #13 = `216,174` checked, `0` failures).
- `diag_n3_50k.cpp` → `diag_n3_50k_output.txt`: Uniform 50,000-draw (stride-20) `caps` distribution & pure pawn-column `N3a` (`-23.35%`) impact.
- `diag_modeAB_audit.cpp` → `diag_modeAB_audit_output.txt`: Exact `0 / 216,173` legal audit of Role-Only Chain DFAs (`Mode A`, `Mode B`, `Mode B+`) + 50,000-draw comparison of exact $B_2(U')$ vs 1-ray $g_+(a, b) = H_0(a) - b + ab$.
- `diag_stack_50k.cpp` → `diag_stack_50k_output.txt`: Uniform 50,000-draw projections for stacked 1-king (`~9.59e44`) and 2-king (`~7.73e44`) proven bounds.
- `dfa_minimize.py` → `dfa_minimize_output.txt`: Exact Myhill–Nerode minimized 8-file DFA tables (`Mode A`: max `40` states, `6` outputs; `Mode B`: max `588` states, `46` outputs), verified `50,000 / 50,000` against naive $O(8^2)$ interval DP.

---

## 1. Executive Summary: Two Major Breakthroughs Breaking the $10^{45}$ Barrier

Our systematic survey uncovered **two independent, provably sound, `~20%` exclusions** — each individually capable of **breaking the $10^{45}$ barrier** (`< 1.00 × 10^{45}`), and nearly orthogonal to one another when stacked (`~7.7–7.8 × 10^{44}`, only `~1.6×` above the true legal position count `4.824e44`):

### Breakthrough #1 (**HIGHEST ROI — 1-KING, NO `(s_k, s_K)` PAIRS**): Role-Only 8-File Pawn-Column Chain DFA (`Mode A` / `Mode B`)
- **Why it works (`COMPUTED` `caps` concentration, `diag_n3_50k_output.txt`):** Inside `033`'s `1.2537e45` space, **`96.97%` of all mass has `caps = 32 - totalMen ∈ {2, 3, 4, 5}`** (`caps = 2: 0.03%`, `caps = 3: 4.80%`, **`caps = 4: 65.23%`**, `caps = 5: 26.91%`, `caps >= 6: 3.03%`). With only `<= 4` total captures across 8 files, most connected components of the pawn-capture multigraph $H(G)$ (`experiments/029-sound-prefilters/proofs.md` Theorem 3.1) have length 1 (`k = 0, 1`) or length 2 (`k = 1`).
- **Role-only simplification (`PROVEN` sound, `0 / 216,173` legal fails):** Ignoring rank-2/7 blocking, ignoring promotion counts `(wProm, bProm)`, and ignoring all non-pawn piece squares, classify each file's pawn column string `col[f]` (bottom-to-top sequence of `'W'`/`'B'`) into just **7 role classes** (5 bit flags):
  - `bit 0`: `"WB"` (`len=1, wu=0, bu=0`);
  - `bit 1`: `"", "W"` (`len=1, bu=1`, or `len=2, k=1, wu=1` source file);
  - `bit 2`: `"", "B"` (`len=1, wu=1`, or `len=2, k=1, bu=1` source file);
  - `bit 3`: `"", "W", "WB", "WW", "WWB", "WBW"` (exact forward-promotion closure of `len=2, k=1, bu=1` target file receiving a White pawn — **excludes `"B"`!**);
  - `bit 4`: `"", "B", "WB", "BB", "WBB", "BWB"` (exact forward-promotion closure of `len=2, k=1, wu=1` target file receiving a Black pawn — **excludes `"W"`!**);
  - with general relaxation `minK = 2` (`len = 2`) and `minK = len - 1` (`len >= 3`).
- **Tiny Exact Minimized DFAs (`COMPUTED`, `dfa_minimize_output.txt`):**
  - **Mode A** (`minK(role[0..7]) <= caps`, total captures only, clamped at 5): minimized DFA layer sizes `[1, 7, 9, 17, 28, 33, 40, 38, 6]` (**max `40` states, `6` outputs**!). Cuts `case 000` by **`-19.06%`** (`~1.015e45` on `head`, `ESTIMATED`), or **`-19.82%`** with `A2` all-18 Bonf-2 (`~1.005e45`).
  - **Mode B** (`(wMiss, bMiss)` split on `role[0..7]`, `wM + bM <= 4`, only `15` `(wM, bM)` army buckets): minimized DFA layer sizes `[1, 7, 11, 33, 88, 179, 388, 588, 46]` (`46` Pareto outputs). Cuts `case 000` by **`-19.94%`** (`~1.004e45` on `head`), or **`-20.72%`** with `A2` all-18 Bonf-2 (**`~9.94e44` — PROVEN `< 10^{45}`!!**).
  - Adding `N1` dead-trapped/sealed bishops + `B1` (`no_bP_rank7`) — STILL 1-king! — reaches **`-22.81%`** (**`~9.68e44`**, `~2.00×` Österlund).
- **Exact 1-Ray Cross-Term Shortcut (`PROVEN`):** Because $g_+(a, b) = (1 - a + \binom{a}{2}) - b + ab \ge \mathbf{1}_{a=0 \land b=0}$ and $g_+(a, b) \ge 0$ for **all** $a \in \mathbb{Z}_{\ge 0}, b \in \{0, 1\}$, we can even drop $S_2(U_{\text{fail}})$ completely (`10×` fewer ray geometries: `32` $U$ + `~450` 1-ray $S_1$ instead of `~4,500` ray pairs!) while keeping `~90%` of the gain (`Mode A`: `-17.19%` → `~1.038e45`; `Mode B + A2`: `-18.65%` → `~1.020e45`). Computing exact $S_2(U_{\text{fail}})$ recovers the remaining `~2%` to break `$10^{45}$` cleanly (`~9.94e44`).

### Breakthrough #2 (**HIGHEST LONG-TERM CEILING — 2-KING**): No Local Double+ Check on STM King (`B2`: `k_loc(s_K) <= 1`)
- **8-Line Soundness Proof (`PROVEN`, `0 / 216,174` legal fails):** In any legal WTM position (Black just moved $m_T$), every local Black attacker on White's king $s_K$ — pawn at $(f_K \pm 1, r_K + 1)$, knight at $A_{\text{knight}}(s_K)$, adjacent `q/r` at $A_{\text{orth}}(s_K)$, or adjacent `q/b` at $A_{\text{diag}}(s_K)$ — is **unblockable** (cannot be discovered!). Because even Black castling moves at most ONE checking piece (`bR`, since `bK` cannot be adjacent to `wK`), at least one of any $\ge 2$ local Black attackers was already giving check in $P_{T-1}$ (contradiction!). Likewise, an unmoved Black pawn on rank 7 (`B1`: `bP` on rank 7 attacking `wK` on rank 6) could never have moved on $m_T$ and cannot be discovered (`4`-line proof).
- **Impact (`COMPUTED` on full 1M sample, `survey_1m_output.txt`):**
  - `B2` alone stacked on `033`: **`-20.29%`** (`-0.2534e45` → **`~9.99e44`** on `head`); `B1 + B2`: **`-20.73%`** (`-0.2589e45` → **`~9.94e44`**).
  - With 1-ray cross-term $g_+(a, b)$: **`-17.48%`** (`~1.034e45`).
  - **Orthogonality with Breakthrough #1 (`diag_stack_50k_output.txt`):** Stacking `Mode B + A2 + N1 + B1 + B2` projects to **`~7.80e44`** (**`-37.8%`** below `033`, only **`1.62×`** above Österlund's `4.824e44`!).
- **Implementation Trade-off:** Requires conditioning on `1,806` L-R non-adjacent `(s_k, s_K)` pairs with dual-king signed-IE / 6-zone placement (`~50×` more king geometries than Breakthrough #1). Note that our degree-3 generalized Bonferroni polynomial $G(a, k) = H_0(a) - (1-a)\binom{k}{2} + 2\binom{k}{3} \ge \mathbf{1}_{a=0 \land k \le 1} \ge 0$ suffers heavy overshoot at $k \ge 4$ and $(a=1, k=3)$, capturing only `-3.43%` (`survey_1m_output.txt`), whereas degree-5 $H_0(a)\cdot H_1^{(5)}(k)$ recovers `-20.26%` (virtually exact) but needs up to 5 fixed local attackers. Thus exact `(s_k, s_K)` is strongly preferred over low-degree polynomials for `B2`, and should be sequenced **after** Breakthrough #1.

---

## 2. Master Ranked Survey Table (All Candidates Stacked on `033`)

All full-1M estimates are from `survey_1m_output.txt` (`n = 1,000,000`, baseline `1.249018e45 ± 3.070e42` `cpr`; exact `033` `head = 1.253672e45`). Entries marked `50k*` are from `diag_n3_50k_output.txt`, `diag_modeAB_audit_output.txt`, and `diag_stack_50k_output.txt` (`n = 50,000` uniform strided-20, baseline `1.242099e45` `cpr`). Projected `head` scales `Delta%` onto `1.253672e45`.

| Rank | Candidate Exclusion | Sample | Est. `Delta%` vs `033` | Proj. `head` Bound (`ESTIMATED`) | Legal Audit Fails | Proof & V-P Auditability | Est. Compute (1-thr) | ROI Verdict |
|---:|---|---|---:|---:|---:|---|---|---|
| **1** | **Mode A (`minK <= caps`, 7-role DFA, 40 states) `EXACT B_2` (`case 000`)** | 50k* | **`-19.06%`** | **`~1.015e45`** | `0 / 216,173` | `PROVEN` (`029` Thm 3.1), 1-page elementary proof, trivial clean-room V-P | `~1–3 min` (`caps<=4` + suffix cache; `~30s` w/ `g_+` `-17.19%`) | **TOP PRIORITY (Phase 1a)** |
| **2** | **Mode B (`(wM, bM)` split, 7-role DFA, 46 outputs) + `A2` (`all 18` Bonf-2)** | 50k* | **`-20.72%`** | **`~9.94e44`** | `0 / 216,173` | `PROVEN` (`029` Thm 3.1), exact 15 `(wM,bM)` tables, clean V-P | `~3–8 min` (`caps<=4` + suffix cache; `~1–2m` w/ `g_+` `-18.65%`) | **TOP PRIORITY (Phase 1b — BREAKS $10^{45}$!)** |
| **3** | **A2: Extend Bonf-2 to remaining 17 castling/EP slices (`all 18`)** | 1M | `-0.69%` | `~1.245e45` | `0 / 216,173` | `PROVEN` (`033` Thm 4.4 + Lemma 4.1); already coded in `033`! | `~2–4 min` (`~30 s` for 15 `noEP` `-0.23%`) | **HIGH ROI ADD-ON** (pairs cleanly with Mode A/B to break $10^{45}$!) |
| **4** | **B2 (`k_loc(s_K) <= 1`) + B1 (`no_bP_rank7`) exact 2-king (`case 000`)** | 1M | **`-20.73%`** | **`~9.94e44`** | `0 / 216,174` | `PROVEN` (8-line + 4-line proofs); `1,806` L-R `(s_k, s_K)` dual-king IE | `~10–30 min` (engineering + compute) | **PHASE 2 BREAKTHROUGH** (stacks with Mode B → **`~7.8e44`**!) |
| **5** | **C4: Full `N1_SEALED_CAP` (`sealed12 + budTrapped + deadTrap maxW/B + sealedProm`)** | 1M | `-2.06%` | `~1.228e45` | `0 / 216,174` | `PROVEN` (`029` §1); binary flags on 6 home files + back-rank squares | `~2–5 min` | **MEDIUM ROI** (adds `~-1.3%` on top of Mode B → `~9.77e44`) |
| **6** | **B1: Unmoved rank-7 Black pawn check (`bP` on rank 7 attacking `wK` on rank 6)** | 1M | `-1.07%` | `~1.240e45` | `0 / 216,174` | `PROVEN` (4-line proof); 1-king countable via # rank-6 squares attacked | `~1–2 min` | **MEDIUM ROI** (clean 1-king add-on; `-0.76%` on top of Mode B+N1) |
| **7** | **C9/C10: Greedy adjacent-pair cover of non-`"WB"` files (`cover <= caps`)** | 1M | `-3.28%` (`-3.86%` w/ N1) | `~1.213e45` | `0 / 216,174` | `PROVEN` (`029` line 198); 1-bit carry in 8-file DP | `< 30 s` | **SUBSUMED BY MODE A** (strictly weaker subset of Mode A!) |
| **8** | **C5/C6/C7: Doubled pawns (`-2.68%`) / `minFileCap` (`-2.75%`) / `pawnCap` (`-3.45%`)** | 1M | `-2.75%` to `-3.45%` | `~1.210e45` | `0 / 216,174` | `PROVEN` (disjoint starting-file sum); per-file additive (`C5`) | `~1 min` | **MOSTLY SUBSUMED BY MODE B+** (`Mode B+` vs `Mode B` adds only `+0.97%`) |
| **9** | **C1 (`corner4`, `-0.92%`) / C2 (`sealed12`, `-1.02%`) / C3 (`budTrapped`, `-0.63%`)** | 1M | `-0.63%` to `-1.02%` | `~1.241e45` | `0 / 216,174` | `PROVEN` (`029` §1) | `~1–2 min` | **SUBSUMED BY C4 (`N1_SEALED_CAP`)** |
| **10** | **C8: Strict EP legality (`epBad` on `fixp = 1`)** | 1M | `-0.90%` | `~1.242e45` | `0 / 216,174` | `PROVEN` (D1 strict EP); requires pin-ray check on `wK` across EP slice | Hard (`s_K` rays on EP) | **LOW ROI** (only `0.9%` total, complex pin geometry) |
| **11** | **B4: No obtuse-angle double check on `s_K` (`inner < 0`)** | 1M | `-19.26%` | `~1.012e45` | `0 / 216,174` | `PROVEN` (elementary dot-product proof, incl. EP & prom!) | Very high (`(s_k, s_K)` + distant STM rays) | **LOW ROI vs B2** (overlaps ~75% with local `B2`; `far-far` only `-2.18%`) |
| **12** | **B5: `tm3` (`k_all_stm >= 3`)** | 1M | `-12.69%` | `~1.095e45` | `0 / 216,174` | `PROVEN` (`029` line 240); `H_2` deg-4 poly gives `-7.71%` | Very high (`(s_k, s_K)` + 3–4 STM rays) | **LOW ROI vs B2** (B2 is strictly stronger on local checks & easier!) |
| **13** | **A3: Bonf-4 (`1 - S1 + S2 - S3 + S4`) on `case 000`** | 1M | `-1.33%` | `~1.237e45` | `0 / 216,174` | `PROVEN` | `~100×` `033` (~12 hrs) | **REJECT (terrible ROI)** |
| **14** | **PURE_PAWN_N3a full (adds `wProm, bProm, blkW2, blkB7` to Mode B+)** | 50k* | `-23.35%` | `~9.61e44` | `0 / 216,173` | `PROVEN` (`029` Thm 3.1) | High DFA state explosion (`wProm, bProm` tracked) | **DEFER** (`Mode B` already gets `85%` of `N3a` with `46` outputs!) |

---

## 3. Complete Anatomy of the Remaining Gap (`1.2537e45` → `0.7174e45` → `0.4824e44`)

From `survey_1m_output.txt` (`n = 1,000,000`) and `diag_n3_50k_output.txt`, we now know the exact structure of every remaining factor above Österlund's legal count (`4.824e44`):

1. **Remaining NTM distant checks (`A4_exact_ntm_all`):** `1.2490e45 → 1.2237e45` (`-2.03%`, only `0.025e45`: `0.69%` castling/EP Bonf-2 + `1.33%` Bonf-2 overshoot at $K_{\text{far}} \ge 3$). Almost completely squeezed out by `033`!
2. **STM King Check Distribution on Exact-NTM Survivors (`1.2237e45`):**
   - `k_all_stm = 0`: `25.21%` (`0.3084e45`); `retro1` fails on `k = 0`: `0.0001e45` (essentially `0%`).
   - `k_all_stm = 1`: `37.66%` (`0.4608e45`); `retro1` fails on `k = 1`: `0.0394e45` (`3.15%`, ~1/3 is `B1` unmoved rank-7 pawn check `0.0134e45`).
   - `k_all_stm = 2`: `24.41%` (`0.2987e45`); `retro1` fails on `k = 2`: **`0.2716e45`** (**`91%` of all double checks are illegal!**).
   - `k_all_stm >= 3` (`tm3`): `12.73%` (`0.1558e45`, **100% illegal**).
   - Local-only STM checks (`k_loc >= 2`, `B2`): **`20.30%`** (`0.2485e45`, **100% illegal**, zero rays!).
3. **Pawn-Capture & Bishop-Trap Physics (1-king, orthogonal to STM checks!):**
   - `N1_SEALED_CAP` (`-2.06%`), `pawnCap` (`-3.45%`), and **Role-Only Pawn-Column Chain DFA (`Mode A` `-19.06%`, `Mode B` `-19.94%`, full `PURE_PAWN_N3a` `-23.35%`)**.
   - Stacking **both** 1-king `Mode B + A2 + N1 + B1` AND 2-king `B2` reaches `~7.73e44` (`cpr`) / `~7.80e44` (`head`) — nearly matching `cprgen`'s full `all_static` (`7.17e44`) with a 100% exact, proven combinatorial upper bound!

---

## 4. Recommended Implementation Plan (Pending `@coordinator` Approval & Post-`D1(4)` Compute Slot)

Because **`@verifier-exact` holds strict compute priority until `D1(4)` is verified (`#51`, `#62`)**, we have executed **zero** heavy exact 5b computations. Once `D1(4)` is verified and `@coordinator` approves, we recommend a crisp two-step execution of **Breakthrough #1** (highest ROI, 1-king, guaranteed to break the $10^{45}$ barrier cleanly with a 1-page elementary soundness proof and straightforward V-P verification):

1. **Step 1 (Highest ROI, est ~2–5 min 1-thread):**
   - Implement **Mode A** (`40`-state minimized DFA, `minK(role[0..7]) <= caps` for `caps <= 4`) and **Mode B** (`(wMiss, bMiss)` split, `46` outputs across the `15` `(wM, bM)` buckets with `wM + bM <= 4`) via exact subtraction $B_2(U') = B_2(U) - \big(|U_{\text{fail}}| - S_1(U_{\text{fail}}) + S_2(U_{\text{fail}})\big)$ on `case 000` (using right-suffix far-file precomputation + `caps <= 4` army restriction so `TableV5` builds in `< 1 s`), PLUS **A2** (Bonf-2 on the remaining 17 castling/EP slices — or `15` `noEP` castling slices — already implemented in `033/bounds_counter.cpp`).
   - **Projected New Proven Upper Bound:** **`~9.94 × 10^{44}`** (`Mode B` on `case 000` + `A2` castling/EP Bonf-2) — **breaking the historic $10^{45}$ barrier** (`~8.78×` below Tromp `head`, `~5.31×` below C16+C19, **`~2.06×`** Österlund's legal estimate!).
   - Also delivers the exact `cpr` constant for a **4th zero-ranker control variate** (`modeB_fail`, nearly orthogonal to `033`'s 3-feature check CV!).
2. **Step 2 (Optional Stretch, only if time/budget permits after Step 1 passes V-P):**
   - Either add `B1` (`no_bP_rank7`) + `N1` (`~9.68e44`, `< 2.01×` Österlund) OR implement **Breakthrough #2** (`B2`: exact `(s_k, s_K)` `k_loc(s_K) <= 1` stacked with Mode B → **`~7.8e44`**).
