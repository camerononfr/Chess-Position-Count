# V-P Clean-Room Independent Verification Report — Task 5b (`experiments/036-further-exclusions/`)

**Verifier:** `verifier-bounds` (V-P)  
**Target:** `experiments/036-further-exclusions/` (Task 5b Phase 1: Module 1 `A2` All-18 Castling/EP Bonferroni-2 & Module 2 `Mode B` 7-Role 8-File Pawn-Column Chain Subtraction for $w_M + b_M \le 4$ on `case 000`)  
**Verdict:** **PASS** (0 numerical discrepancies across **200/200** clean-room exact multi-precision integers; 0 soundness defects across all 3,364 lines of `bounds5b_counter.cpp` and `soundness_proof_5b.md`; 2 minor non-blocking prose/citation notes logged in §7)

---

## 1. Executive Summary & Certified Headline Bounds

All computations below are labeled per project integrity rules (`PROVEN` / `COMPUTED` / `ESTIMATED`).

| Metric (2 × WTM grand total) | Variant | Exact Verified Integer | Scientific | Status |
| :--- | :--- | :--- | :--- | :--- |
| `033` Baseline (`B2(000) + Local(other17)`) | `head` | `1253672175393175264176293409666205043346097466` | `1.253672e45` | `PROVEN` |
| `033` Baseline (`B2(000) + Local(other17)`) | `cpr` | `1253378825953507417429358323676194116579589426` | `1.253379e45` | `COMPUTED` |
| **Module 1 (`A2`): All-18 Bonferroni-2** | `head` | `1245133656569964110471638584159986359829383942` | `1.245134e45` | `PROVEN` |
| **Module 1 (`A2`): All-18 Bonferroni-2** | `cpr` | `1244939200273161469092607404393190380030179022` | `1.244939e45` | `COMPUTED` |
| **Module 2 (`Mode B`, $w_M+b_M \le 4$): `000` `B2_fail`** | `head=cpr` | `241247981816234149925312940713241077345220384` | `2.412480e44` | `PROVEN` |
| **Module 2 (`Mode B`, $w_M+b_M \le 4$): `000` `B2_pass`** | `head=cpr` | `989510669007107329030444536626685504544429824` | `9.895107e44` | `PROVEN` |
| **Combined `036` (`Mode B 000 + A2 other17`)** | **`head`** | **`1003885674753729960546325643446745282484163558`** | **`1.003886e45`** | **`PROVEN`** |
| **Combined `036` (`Mode B 000 + A2 other17`)** | **`cpr`** | **`1003691218456927319167294463679949302684958638`** | **`1.003691e45`** | **`COMPUTED`** |

- **Reduction vs prior bounds (`head`):** `-19.9244%` vs `033` (`1.2488×`), **`5.2572×`** below `C16+C19` (`5277601197936340248908216947114238374379880006`), **`8.6941×`** below Tromp `head` (`8727878536878208144190883427864082859392620550`), and **`2.0812×`** Österlund's central estimate (`4.823692e44`, `ESTIMATED`).
- **Clean-room methodology:** ALL V-P Task 5b verification software (`vp_5b_dfa_clean.py`, `vp_5b_dfa_stats.py`, `vp_5b_bf_tests.py`, `vp_5b_py_check.py`, `vp_5b_mc_legal.cpp`, `vp_5b_counter.cpp`) was designed, written, compiled, and tested strictly from `experiments/029-sound-prefilters/proofs.md` (Theorem 3.1) and `experiments/036-further-exclusions/survey_report.md` BEFORE reading any code or output file in `experiments/036-further-exclusions/`.
- **Architectural independence:** `036/bounds5b_counter.cpp` uses a direct 5-zone `TableV5` (`QrnKernel` + `H2/A1/A2`), forward Global 2-Trie (`f = 7 -> 0`) with `R_PRE` right-prefix jumps, frozen-zone CSR DP, and `FAR_DP` canonical Trie for `A2`. V-P's `vp_5b_counter.cpp` uses a completely different mathematical and algorithmic decomposition: `(16!)^2`-scaled **Signed Inclusion–Exclusion** (`Int384`, `WhiteIETable` + `BlackTable` + 3D binomial moment transform), **backward suffix-trie DP** (`f = 7 -> 0` from accepting/failing terminal state back to start), and a 3rd independent **pure-Python arbitrary-precision `int` forward DP** (`vp_5b_py_check.py`).

---

## 2. Clean-Room 7-Role DFA Derivation & Symmetry Verification (`COMPUTED`)

- **Artifact & logs:** `vp_5b_dfa_clean.py` (`vp_5b_dfa_clean_output.txt`), `vp_5b_dfa_stats.py` (`vp_5b_dfa_stats_output.txt`), `vp_5b_mc_selftest_output.txt`.
- Independently derived the 7 column-role masks `{0, 8, 16, 10, 20, 25, 30}` from `029` Theorem 3.1 and ran Hopcroft/Myhill–Nerode layer minimization from scratch:
  - Joint Mode A layer sizes: `[1, 7, 9, 17, 28, 33, 40, 38, 6]` (exact match to `survey_report.md`).
  - Joint Mode B layer sizes: `[1, 7, 11, 33, 88, 179, 388, 588, 46]` (exact match to `survey_report.md`).
  - Per-`(wM, bM)` minimal binary DFAs (15 buckets, `0 <= wM + bM <= 4`): max state count is `45` (at `(1,2)` and `(2,1)` layers 4–5), strictly below `bounds5b_counter.cpp`'s hardcoded `48` (`ensure_modeb_rpre`) and `64` (`act_srcs[64]`).
- **Random oracle & symmetry checks:**
  - `15,000 / 15,000` random 8-file role strings (`5,000` Python + `10,000` C++): exact agreement between minimized DFAs, naive $O(8^2)$ interval DP, and `ModeA == min(wM+bM)`.
  - `20,000 / 20,000` random 8-file role strings: exact L–R reversal (`palindrome`) invariance AND exact `flip` invariance (colour-swap + vertical reversal, `(wM, bM) <-> (bM, wM)`).

---

## 3. Exhaustive Reachable Simulation & 2D Toy-Board Brute-Force Suite (`PROVEN` / `COMPUTED`)

- **Artifact & log:** `vp_5b_bf_tests.py` (`vp_5b_bf_tests_output.txt`).
- **Part 1 — Exhaustive Reachable Pawn-Column Simulation (029 §3 Soundness):** Simulated ALL legal pawn-column histories across all 6 legal move types (straight push, capture-stay, promotion, pawn-captures-pawn, capture-to-adjacent-file, en passant) on 3-file (`k <= 3`: `2,654` reachable states) and 4-file (`k <= 2`: `3,422` reachable states) boards: **`6,076 / 6,076` reachable `(cols, wu, bu)` states passed Mode B with `0` false rejections**.
- **Part 2 — Exhaustive 2D Toy-Board Mode B Subtraction (`5/5` PASS):** Verified exact `B2(U_pass) = B2(U) - B2(U_fail)` against exhaustive brute-force board enumeration, including identical sliders (`Q+Q`), 3-queen `k_far >= 3` Bonferroni-2 overshoot with nonzero `Fail` (`U_fail`, `S1_fail`, `S2_fail`, `B2_fail`), and exact Signed-IE equality.
- **Part 3 — Exhaustive 2D Toy-Board `A2` Castling/EP Bonf-2 (`12/12` PASS):** Exhaustively enumerated all legal placements testing:
  - Fixed White castling rook distant check (`0` unfixed-army decrement),
  - Fixed White king (`e1`) blocking castling rook ray,
  - Fixed Black rook (`a8`/`h8`) blocking distant rays,
  - Fixed EP pawns (`wf,5` / `bf,5`) blocking rays,
  - Rays passing transparently THROUGH fixed-empty EP squares `(bf,6)` and `(bf,7)` without placing checkers there or double-counting fixed squares,
  - Sharp `head != cpr` EP divergence (`B2 = 494` vs `470`, exact match).

---

## 4. Clean-Room Exact Digit-for-Digit Reconciliation (`200 / 200` Integers, `0` Mismatches) (`COMPUTED`)

- **Artifacts & logs:** `vp_5b_py_check.py`, `vp_5b_counter.cpp`, `vp_5b_reconcile.py` (`vp_5b_reconcile_output.txt`), `vp_5b_py_vs_cpp_bucket_test.txt`, `vp_5b_modeB_9sq.txt`, `vp_5b_modeB_extra6sq.txt`, `vp_5b_a2_noep_fbr12.txt`, `vp_5b_a2_KQm_noep.txt`, `vp_5b_a2_ep_fbr12_head.txt`, `vp_5b_a2_ep_fbr12_cpr.txt`, `vp_5b_selftest_output.txt`.

### 4.1 Mode B Triple-Match: Pure-Python Forward DP == V-P C++ Backward Suffix-Trie == `036` Direct `TableV5` (`12/12` exact 36-digit integers)
| King Sq | `(wM, bM)` | `U_fail` (exact) | `B2_fail` (exact) | Status |
| :--- | :--- | :--- | :--- | :--- |
| `a1` | `(0, 0)` | `0` | `0` | **EXACT TRIPLE PASS** |
| `a1` | `(0, 1)` | `801975635254579905507549655006128000` | `604065784290961322575415336154387120` | **EXACT TRIPLE PASS** |
| `a1` | `(1, 0)` | `823310939572042006386201949159608000` | `640581577409308387462946714758508940` | **EXACT TRIPLE PASS** |

### 4.2 Mode B Full 15-Bucket King-Square Reconciliation (`10/10` diverse squares = `40/40` exact 43-digit integers)
| King Sq | Geometry / Color | `U_fail` (exact 43 digits) | `B2_fail` (exact 43 digits) | Status |
| :--- | :--- | :--- | :--- | :--- |
| `a1` | corner, dark | `5568130797481484685352071623797520887745588` | `3804444170637824139537335821958826042063928` | **EXACT 43-DIGIT PASS** |
| `b1` | back-rank, light | `4302701310769957626340326538239582999177900` | `2964775120807693377908034128137462031443788` | **EXACT 43-DIGIT PASS** |
| `h1` | corner mirror, light | `5568130797481484685352071623797520887745588` | `3804444170637824139537335821958826042063928` | **EXACT PASS (`== a1`)** |
| `b2` | inner diag, dark | `2615532708506110796079926480518381448540722` | `1885018942442195160201482395592750306086058` | **EXACT 43-DIGIT PASS** |
| `a4` | edge, light | `3529178175231200862194514388668864122306686` | `2203669146370665169880867148066431500966630` | **EXACT 43-DIGIT PASS** |
| `d4` | center, dark | `2009335972331999545764770622034500609234156` | `1012237972179213094459730128680301275020772` | **EXACT 43-DIGIT PASS** |
| `a7` | 7th-rank edge, dark | `3630557032080073278182196288132764376741108` | `2596404306120367068433297606228124147210898` | **EXACT 43-DIGIT PASS** |
| `a8` | corner, light | `5278532289324884011438124148289885125184146` | `3581349445816056617748713041529854393591528` | **EXACT 43-DIGIT PASS** |
| `b8` | 8th-rank, dark | `3845796091007276823906957387354753915823870` | `2631490971363186572941673612980747441479282` | **EXACT 43-DIGIT PASS** |
| `h8` | corner mirror, dark | `5278532289324884011438124148289885125184146` | `3581349445816056617748713041529854393591528` | **EXACT PASS (`== a8`)** |

- Direct right-half L–R mirror identities `a1 == h1` and `a8 == h8` independently verified across all 4 quantities (`U_fail, S1_fail, S2_fail, B2_fail`), confirming colour-flip invariance (`ck = 0 <-> 1`).

### 4.3 `A2` Castling & En Passant Exact Subcase Reconciliation (`37` subcase runs = `148/148` exact 34..42-digit integers)
- **`noEP` castling (`13/15` subcases = `52/52` exact integers, `head == cpr`):**
  - All `12/12` `fbr >= 1` subcases (`-_k, -_q, -_kq, K_k, K_q, K_kq, Q_k, Q_q, Q_kq, KQ_k, KQ_q, KQ_kq`) matched `036/out_a2_castling15.txt` to all 37–42 digits.
  - `KQ_-_noEP` (`fbr = 0, fwr = 2`: all 58 movable Black king squares + fixed White king `e1` + both fixed castling rooks `a1`/`h1`) matched `036` to all 41 digits (`B2 = 17143511103024210346050792881431753163028`, `1542s`).
- **`EP` castling (`12/16` subcases × BOTH `head` and `cpr` = `24` runs = `96/96` exact integers):**
  - All `12/12` `fbr >= 1` `EP` subcases (`-_k, -_q, -_kq, K_k, K_q, K_kq, Q_k, Q_q, Q_kq, KQ_k, KQ_q, KQ_kq` × all 14 `(wf, bf)` EP pairs) matched `036/out_a2_ep16.txt` digit-for-digit in BOTH `head` (`48/48`) AND `cpr` (`48/48`).
  - All `12/12` exact `head - cpr` EP divergences matched digit-for-digit (e.g., `KQ_kq_EP`: `138960255212676425517987452620682`; `-_k_EP`: `93542055357203310419067323004318434374`).

---

## 5. Independent 1M Monte Carlo & 216,173 Legal-Corpus Audit (`ESTIMATED` / `COMPUTED`)

- **Artifacts & logs:** `vp_5b_mc_legal.cpp` (`vp_5b_mc_1m_output.txt`, `vp_5b_legal_216k_output.txt`), `vp_5b_audit_036.py` (`vp_5b_audit_036_output.txt`).
- **Tromp 1M HT check (`sortedRnd1mFENs`, `n = 1,000,000`, `6.15s`):**
  - `0` mismatches between V-P's independent `m_tromp(head)` and `num1`, exact `16` C6 `head != cpr` diffs, `0` zeros.
  - All `9/9` shared MC metrics match `036/mc_and_legal_5b_output.txt` (`rel_err < 1e-5`).
  - All `11/11` aggregate metrics match exact `cpr` integers within `|z| <= 1.52`:
    - `A2_all18(B2_all)`: `1.240444e45 ± 3.0614e42` vs `1.244939e45` (`z = -1.47`)
    - `A2_castling15_noEP(B2)`: `4.304451e42 ± 1.9393e41` vs `4.118862e42` (`z = +0.96`)
    - `A2_EP16(B2)`: `1.021098e43 ± 3.0119e41` vs `1.006169e43` (`z = +0.50`)
    - `ModeB_000_B2_fail`: `2.406269e44 ± 1.4322e42` vs `2.412480e44` (`z = -0.43`)
    - `Phase1_comb(ModeB_000+A2_17)`: `9.998169e44 ± 2.7932e42` vs `1.003691e45` (`z = -1.39`)
  - **Per-`(wM, bM)` 14-bucket 1M MC audit:** Across all 12 hit buckets `(0,2)` through `(4,0)`, comparing V-P's independent board-color MC estimates against exact `WTM(wM, bM) + WTM(bM, wM)` (by `flip` symmetry) gives `|z| <= 2.10` on EVERY SINGLE bucket (`-1.44, +2.10, +0.84, +2.06, -1.26, -0.78, -0.03, -0.27, -0.96, -0.49, -0.25, +1.07`)!
- **Zero-false-exclusion legal audit (`216,173` positions, `1.14s`):**
  - `56,011` (`Texel.out.94903`) + `56,743` (`Texel.out.95544`) + `2,850` (`pilot_s2_and_022`) + `569` (`009-pilot-10k`) = `116,173` D1 proven-legal positions, PLUS `100,000` `sortedRnd100kLegalFENs` = **`216,173` legal positions**: **`0` failures** across `BC(head)`, `adjK`, `localNTM`, `farNTM`, `Mode A`, and `Mode B`.

---

## 6. Adversarial Code, Overflow, Conservation & Manifest Audit (`PROVEN` / `COMPUTED`)

- **Full line-by-line review completed:** `bounds5b_counter.cpp` (all `3,364` lines), `soundness_proof_5b.md` (`241` lines), `combine_and_verify_5b.py` (`400` lines), `mc_and_legal_5b.cpp` (`501` lines), and `README.md` (`198` lines).
- **Subtle algorithmic optimizations verified mathematically exact:**
  1. `min_opp = max(0, 8 - 2 * caps)` pruning (`bounds5b_counter.cpp` L855, L1210, L1879): Proved exact via `wpcs_tot <= 8 + proms_W` and `bpcs_nok <= 7 + proms_B`, yielding `wp + bp + proms_W + proms_B >= 16 - caps` and `wp - (Kw - a) >= 8 - 2*caps`, AND runtime-guarded by `HARD_CHECK(slot >= 0)`.
  2. `R_PRE` `ck = 0 -> ck = 1` flip (`p4' = wp + bp - p4`, L948–956): Exact bijection on untouched files since every square in ranks 2–7 is in zone 4 or zone 5.
  3. `QrnKernel` 5-zone non-bishop White placement contraction (L1730–1832): Exact binomial decomposition (`T1 -> T1b -> T2 -> T3 -> out`), every operation guarded by `safe_add_u128`/`safe_mul_u128`.
  4. `TableV5` `cap_z1=3, cap_z2=2, cap_z3=4` when `fixbr > 0` (`sk = e8`, L1862–1864) and `bkey < 1900` (max `1899`): Exact.
  5. `A2` `(-, -, EP)` L–R mirror symmetry (`ep_lr_sym`, 7 pairs × weight 2 = all 14 EP pairs, `sk` unhalved `0..63`, L2255–2277) and fixed castling rook `checker_type = 3` (`0` decrement, bitwise-OR `fixed_mask` avoids double-counting, L2207 & L2308): Exact.
  6. `modeb_dp_one_step` frozen-zone CSR + `min_opp_now` `dop=1` split (L1202–1540): Exact; `tv_all` and `tv_dop1` preserve `dw` sort order; `z_base - p_off` mixed-radix subtraction is borrow-free (`0 <= pk <= z0[k]`).
  7. **Exact numeric overflow proof (`vp_5b_audit_036_output.txt` §3):**
     - Exact max single-file `FileTrans.ways` (even without role split) = `54` (`1,276` total configs per untouched file).
     - Exact global 7-file max `P_7(opp, wp, bp) = 5,318,716,600,413,216` (`2^52.24`).
     - Exact global 8-file max `P_8(opp, wp, bp) = 66,480,822,689,396,544` (`2^55.88 < 2^57 < HARD_CHECK(2^58) << 2^64`).
     - Worst-case inner product `sval(k<=7) * max(ways) <= 287,210,696,422,313,664` (`2^57.99 << 2^64`); `uint64_t` overflow is mathematically impossible and runtime-asserted.
- **Raw-log conservation & manifest hygiene (`vp_5b_audit_036_output.txt` §§1–2, 4):**
  - **23/23 SHA-256 checksums and exact byte counts** in `036/README.md` §6 verified (`0` mismatches, `0` unlisted files, `0` `.exe`/binary artifacts in `036/` or `task5b/`).
  - **100% `BELOW_NORMAL` priority compliance** across all `8/8` `.cpp`/`.py` files in `036/` and all `7/7` in `task5b/`.
  - All conservation laws (`sum(14 WB) == sum(64 SK)`, `h1 == a1`, `e4 == d4`, `31 A2 U == 033 local_other17` for `head` & `cpr`, `033` baseline reconstruction, exact combined `head`/`cpr` bounds and ratios) independently confirmed from raw logs.

---

## 7. Minor Non-Blocking Notes (0 Soundness / 0 Numerical Impact)

1. **`036/soundness_proof_5b.md` line 70 (citation typo):** Refers to `033` *Theorem 4.2* for fixed-checker reduction; in `033/soundness_proof.md`, Lemma 4.2 is pairwise ray disjointness and **Theorem 4.3** is Exact Fixed-Checker Reduction.
2. **`036/soundness_proof_5b.md` line 205 (prose overflow bound typo):** Writes $\sum_{w,b \le 8}\binom{48}{w}\binom{48-w}{b}\cdot 2^8 < 2.9\times 10^{16}$, omitting the $2^8$ factor (`sum C(48,w)C(48-w,b) = 4.91e16`, times $2^8 = 1.26\times 10^{19}$; $2.90\times 10^{16}$ is only the $(8,8)$ term without $2^8$). The **actual** exact Tromp 8-file pawn DP cap is $6.648\times 10^{16} < 2^{57} < 2^{58} \ll 2^{64}$ (total across all `(opp,wp,bp)` is $2.920\times 10^{17} < 2^{59}$), proved in §6 above and enforced at runtime by `HARD_CHECK(v < (1ULL << 58))` with `0` aborts.
3. **`036/mc_and_legal_5b.cpp` `calc_mult_cpr` (defense-in-depth note, same as `033`):** Omits explicit castling-square occupancy and rank-1/8 pawn checks, harmless on valid FEN corpora (`sortedRnd1mFENs` and legal corpora); independently verified by V-P's `vp_5b_mc_legal.cpp` (which enforces all checks and confirms `0` mismatches vs `num1`).

---

## 8. Verification Artifacts Saved in `experiments/007-spotchecks/P-side2-bounds/task5b/`

All compiled binaries reside exclusively out-of-tree in `D:\tools\tmp\vp_bounds5b\` (**0 `.exe`/`.pyc` files in repo**):
- **Clean-room code:** `vp_5b_dfa_clean.py`, `vp_5b_dfa_stats.py`, `vp_5b_bf_tests.py`, `vp_5b_py_check.py`, `vp_5b_counter.cpp`, `vp_5b_mc_legal.cpp`, `vp_5b_reconcile.py`, `vp_5b_audit_036.py`.
- **Saved raw logs:** `vp_5b_dfa_clean_output.txt`, `vp_5b_dfa_stats_output.txt`, `vp_5b_bf_tests_output.txt`, `vp_5b_py_vs_cpp_bucket_test.txt`, `vp_5b_selftest_output.txt`, `vp_5b_modeB_9sq.txt`, `vp_5b_modeB_extra6sq.txt`, `vp_5b_a2_noep_fbr12.txt`, `vp_5b_a2_KQm_noep.txt`, `vp_5b_a2_ep_fbr12_head.txt`, `vp_5b_a2_ep_fbr12_cpr.txt`, `vp_5b_mc_selftest_output.txt`, `vp_5b_mc_1m_output.txt`, `vp_5b_legal_216k_output.txt`, `vp_5b_reconcile_output.txt`, `vp_5b_audit_036_output.txt`, and `REPORT_5b.md`.
