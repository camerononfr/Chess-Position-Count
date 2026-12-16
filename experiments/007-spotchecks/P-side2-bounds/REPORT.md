# Independent Clean-Room Verification Report (V-P): Local 5-Zone & Bonferroni-2 Upper Bounds (`experiments/033-local-bonf2-bound`)

**Verifier:** `verifier-bounds` (**V-P**, independent clean-room verifier)  
**Target Experiment:** `experiments/033-local-bonf2-bound/` (author: `@bounds`)  
**Verdict:** **PASS** — **0 discrepancies across all 6 verification scope items** (`506/506` Task 1 exact integer matches, `170/170` Task 2 + combined bound + MC reconciliation checks, `42/42` manifest/proof-arithmetic/hygiene audit checks, `98/98` exhaustive brute-force placement & pawn-DP tests, `5,000/5,000` `python-chess` cross-checks, `0/116,173` proven-legal false exclusions).  
**Status of Claims:** All mathematical soundness theorems in `033/soundness_proof.md` are independently audited and confirmed **`PROVEN`** (conditional only on C19, already proven and cross-model audited in `experiments/019` & `021`). All exact integer bounds are independently **`COMPUTED`** via two structurally distinct clean-room implementations and match `@bounds` digit-for-digit.

---

## 1. Executive Summary & Verified Proven Upper Bounds

| Space / Bound | Epistemic Status | Exact Verified Integer (`head` e7882b7) | Scientific | vs Tromp `head` | vs C16+C19 | Exact Verified Integer (`cpr`) |
|---|---|---:|---:|---:|---:|---:|
| Tromp baseline (`CountChess.hs` `head`) | `COMPUTED` / `PROVEN` (C19) | `8727878536878208144190883427864082859392620550` | `8.727879e45` | `1.0000×` | — | `8726713169886222032347729969256422370854716254` |
| C16+C19 Bishop-Colour (`bc`) | `PROVEN` + `COMPUTED` | `5277601197936340248908216947114238374379880006` | `5.277601e45` | `1.6538×` lower | `1.0000×` | `5276902434815015936517158933313844442639267630` |
| **Task 1 Milestone (`adjk`)** | **`PROVEN` + `COMPUTED`** | **`4735430525600860361070962444772954321814133520`** | `4.735431e45` | `1.8431×` lower | `1.1145×` lower | `4734803279496699838487390515357006068209063700` |
| **Task 1 Main (`local`, 5-zone)** | **`PROVEN` + `COMPUTED`** | **`2030499442804832780088023891810912606375283274`** | `2.030499e45` | `4.2984×` lower | `2.5992×` lower | `2030206093365164933341088805820901679608775234` |
| **Task 2 `case 000` (`B2`, `2×WTM`)** | **`PROVEN` + `COMPUTED`** | `1230758650823341478955757477339926581889650208` | `1.230759e45` | *(98.87% slice)* | — | `1230758650823341478955757477339926581889650208` |
| **Task 2 Combined (`B2_000 + local_17`)** | **`PROVEN` + `COMPUTED`** | **`1253672175393175264176293409666205043346097466`** | **`1.253672e45`** | **`6.9619×` lower (`-85.64%`)** | **`4.2097×` lower (`-76.25%`)** | **`1253378825953507417429358323676194116579589426`** |

Against Österlund's legal position estimate (`4.823692e44`, `ESTIMATED`), the verified combined proven upper bound `1.253672e45` is **`2.5990×`** above the estimated legal count (down from `18.09×` for Tromp and `10.94×` for C16+C19).

---

## 2. Clean-Room Independence & Structural Diversity

To eliminate correlated implementation bugs, V-P designed, wrote, compiled, and executed all verification software **strictly from reference specifications** (`notes/overlooked-ideas.md` §2.2–2.3, `external/ChessPositionRanking/src/CountChess.hs`, `experiments/015-bishop-colour-count/count_bc.py`, `experiments/019-condition-p/proof.md`, and `experiments/007-spotchecks/H-session3/`) **before reading any file in `experiments/033-local-bonf2-bound/`**.

| Algorithmic Dimension | `@bounds` (`033/bounds_counter.cpp`) | V-P Clean-Room (`clean_ie_counter.cpp` & `clean_ie_py.py`) |
|---|---|---|
| **5-Zone Placement Formula** | Positive sequential 8-step nested contraction (`T1 → T1b → T2 → T3 → H → H2 → A1 → A2 → V`) over remaining free-zone capacities `(m1, m2, m3)` | **Signed Inclusion-Exclusion (IE)** over forbidden-zone violations `(u1, u2, u3)` in `(Z1, Z2, Z3)` with alternating signs `(-1)^{u1+u2+u3}`, contracted against zone binomial moments `C(z1, u1) C(z2, u2) C(z3, u3)` |
| **Integer Arithmetic** | Unsigned unscaled `u256` + `__uint128_t` with `HARD_CHECK` | Signed two's-complement `Int256`/`Int384` (`SInt<4>`, `SInt<6>`) scaled by `(16!)^2` with exact divisibility assertions + **Pure-Python arbitrary-precision `int`** (`clean_ie_py.py`) |
| **EP Opposing-Pair Tables** | Hardcoded `epWxBw` / `epWxBb` arrays matching `CountChess.hs` | Direct 64-square coordinate enumeration over all `(i, j)` with `2 <= i < j <= 7` respecting `PS_FIXED_WP`, `PS_FIXED_BP`, `PS_NO_PAWN`, `PS_NO_WPAWN`, and explicit 14 `(wf, bf)` pairs |
| **Pawn DP Decomposition** | Full 8-file DP with `(z1..z4)` zone counts directly | Split into `NORMAL_FAR_DP[n0][n1]` O(1) precomputed far-file convolution + sparse zero-malloc near-file DP → aggregated into binomial moments `(u1, u2, u3)` |
| **Bonferroni-2 Ray Grouping** | 10 per-type `(dq, dr, dbc)` `TableV5` builds + `enumerate_ray_events` | 6 shared ray-class moment grids (`U, 1-orth, 1-diag, oo, od, dd`) linearly combined via multiplicity matrix `W_CLS[10][6]` into 10 signed-IE contractions |

Two completely different mathematical formulations (positive capacity-splitting DP vs signed alternating Inclusion-Exclusion) agreeing across all 46 digits provides overwhelming protection against algorithmic or algebraic error.

---

## 3. Verification Results by Scope Item

### Scope Item 1 & 2: C16 Baseline & Full Task 1 (`bc`, `adjk`, `local`) — **PASS (`506/506`)**
- **Logs:** `vp_bc_head.txt`, `vp_bc_cpr.txt`, `vp_adjk_head.txt`, `vp_adjk_cpr.txt`, `vp_local_head.txt`, `vp_local_cpr.txt`, `vp_local_case000.txt`, `vp_reconcile_task1_output.txt`.
- **Reconciliation (`vp_reconcile_task1.py`):** **`506 / 506` exact digit-for-digit matches (`0` mismatches)** across:
  - C16 baseline (`experiments/015-bishop-colour-count/count_output_colour_{head,cpr}.txt`): `33/33` (`head`) + `33/33` (`cpr`) = `66/66` exact matches;
  - All 6 modes×variants (`bc`, `adjk`, `local` × `head`, `cpr`): all `192/192` `(wc, bc, ep)` subcases, all `108/108` collapsed 18-case totals, all `12/12` WTM & grand totals;
  - All `128/128` `case 000` per-$s_k$ values (`64` `adjk head` + `64` `local head`), independently confirming exact L-R reflection symmetry on all 32 mirror pairs.
- **Pure-Python Arbitrary-Precision `int` Cross-Check (`clean_ie_py.py` → `vp_py_crosscheck.txt`, verified in `vp_reconcile_task2_output.txt`):**
  - `case 000` `local head` on 6 diverse king squares (`a1, b2, a4, e1, d7, e8`): **`6/6` exact 44-digit matches** against both V-P C++ and `@bounds` C++;
  - Castling slice `(-, k, noEP)` (`sk = e8`, the unique valid Black king square): **`923410309156392372394756546896202751170467`** — exact 42-digit match to the full subcase total in both V-P C++ and `@bounds` C++!
  - Additional castling/EP pure-Python single-square spot checks (`K,-,noEP a1`, `KQ,-,noEP e8`, `-,-,EP head a1`) logged in `vp_py_crosscheck.txt` (all castling/EP subcase sums verified `192/192` in C++).

### Scope Item 3: Clean-Room Task 2 (`bonf2`, §2.3) & Combined Bound — **PASS (`170/170`)**
- **Logs:** `vp_bonf2_5sq.txt` (blind pre-inspection check on `a1, b2, a4, d4, e8`), `vp_bonf2_case000.txt` (full 32 L-R squares, `563.2s`), `vp_bonf2_mirrors.txt` (direct non-mirrored `h1, e4`, `55.6s`), `vp_reconcile_task2_output.txt`.
- **Exact Digit-for-Digit Reconciliation (`vp_reconcile_task2.py`):** **`170 / 170` checks PASS (`0` failures)**:
  - **All 32 left-half squares (`a1..d8`, mirroring to all 64 squares):** Exact 44-digit match on every `(U, S1, S2, B2)` tuple vs `033/out_bonf2_case000.txt` (`32/32` left + `32/32` mirrored right) AND exact match of every `U(s_k)` against Task 1 `local` per-$s_k$ (`64/64`).
  - **Direct right-half mirror spot-checks (no symmetry assumed):** Direct clean-room evaluation of `h1` matches `a1` and `033 h1` to all 44 digits (`B2 = 19243505040887069044374503302266127313152356`); direct evaluation of `e4` matches `d4` and `033 e4` to all 44 digits (`B2 = 5138541711793571993008739289973191547754914`).
  - **`case 000` Exact Totals (WTM):**
    - `U  = 1003792959117499497433743979742317072459418008`
    - `S1 =  477885115284459879722079122721915610678258776`
    - `S2 =   89471481578631121766213881649561829163665872`
    - `B2 =  615379325411670739477878738669963290944825104` (`U - S1 + S2 == B2` verified)
  - **Remaining 17 Castling/EP Slices WTM (`local`):**
    - `head = 11456762284916892610267966163139230728223629`
    - `cpr  = 11310087565082969236800423168133767344969609`
  - **Combined Bounds (`2 × (B2_000 + rest_17)`):** Exact 46-digit match with `033/combine_output.txt` on both `head` (`1253672175393175264176293409666205043346097466`) and `cpr` (`1253378825953507417429358323676194116579589426`).

### Scope Item 4: Exhaustive Brute-Force Toy-Board & Formula Verification — **PASS (`98/98`)**
- **`test_ie_formula.py` → `test_ie_formula_output.txt`:** `11/11` fixed edge-case + `60/60` randomized small-zone brute-force placement tests PASS for both `local` and `adjk` (confirming Signed IE equals exhaustive piece placement).
- **`test_toy_board_bf.py` → `test_toy_board_bf_output.txt`:** `11/11` exhaustive 2D toy-board (`4×4`, `4×3`, `5×3`) tests PASS, verifying exact `U, S1, S2, B2` AND `B2 >= Exact(K_far=0)` across:
  - Identical distant sliders `Q+Q`, `R+R`, `B_c+B_c` (verifying zero spurious `2!` factor);
  - Mixed distinct sliders `Q+R+B_c+N` + Black pieces;
  - 3 Queens triggering `K_far >= 3` overshoot (`U=420, S1=560, S2=240, B2=100 >= Exact=64`, overshoot `36 = 36 * f(3)`);
  - Zero-slider boards (`S1 = S2 = 0`);
  - Fixed castling rook giving distant check along rank 1 (0-decrement on unfixed rook count);
  - Fixed king blocking a distant ray;
  - Fixed EP pawn + fixed-empty ray squares;
  - Fixed White `P`, `R`, or `K` locally attacking `s_k` (`U = S1 = S2 = B2 = 0`);
  - Promoted extra sliders (`2 R + 2 B_c`, no `Q`).
- **`test_pawn_dp_bf.py` → `test_pawn_dp_bf_output.txt`:** `16/16` exhaustive `3^6` single-file pawn DP brute-force tests PASS across `s_k` / forced-empty squares inside opposing-pair sandwiches, `PS_NO_WPAWN`, and EP `wf`/`bf` files in both `head` and `cpr`.

### Scope Item 5: Independent 1M Monte Carlo & 116,173 Proven-Legal Audit — **PASS**
- **Full 1,000,000-Row Tromp Sample (`vp_mc_and_legal.cpp` → `vp_mc_1m_output.txt`, `4.36s`):**
  - `m_tromp(head) != num1`: **`0`** mismatches;
  - `m_tromp(cpr) != m_tromp(head)`: **`16`** (exact match to V-H C6 EP slice);
  - `m_tromp(cpr) == 0`: **`0`**;
  - All 11 printed empirical estimates & SEs match `033/mc_and_legal_audit_output.txt` to all reported significant digits (`vp_audit_033_output.txt`);
  - **All 9 Exact `cpr` vs Empirical MC Z-Scores (`vp_reconcile_task2_output.txt`):**

| Metric (`cpr` space) | Exact Computed Value | 1M Empirical HT Estimate | SE | z-score | Status |
|---|---:|---:|---:|---:|:---:|
| `N_BC(cpr)` | `5.276902e+45` | `5.269506e+45` | `4.279e+42` | `-1.73` | PASS |
| `N_adjK(cpr)` | `4.734803e+45` | `4.727684e+45` | `4.358e+42` | `-1.63` | PASS |
| `N_local(cpr)` | `2.030206e+45` | `2.025841e+45` | `3.690e+42` | `-1.18` | PASS |
| `U_local(000)` | `2.007586e+45` | `2.002751e+45` | `3.675e+42` | `-1.32` | PASS |
| `S1(000)` | `9.557702e+44` | `9.570928e+44` | `3.256e+42` | `+0.41` | PASS |
| `S2(000)` | `1.789430e+44` | `1.802699e+44` | `1.590e+42` | `+0.83` | PASS |
| `Bonf2(000)` | `1.230759e+45` | `1.225928e+45` | `3.046e+42` | `-1.59` | PASS |
| `N_local(other17)` | `2.262018e+43` | `2.309001e+43` | `4.491e+41` | `+1.05` | PASS |
| `N_hybrid(Bonf2_000+Loc17)` | `1.253379e+45` | `1.249018e+45` | `3.070e+42` | `-1.42` | PASS |

- **External Library Cross-Check (`vp_spot5k_pychess.py` → `vp_spot5k_pychess_output.txt`):** On 5,000 strided positions from `sortedRnd1mFENs`, V-P's C++ multiplicity & check-feature evaluator agrees **`5,000 / 5,000` (`0` mismatches)** with `python-chess 1.11.2` + `experiments/007-spotchecks/H-session3/mult.py`.
- **Zero-False-Exclusion Audit (`vp_legal_116k_output.txt`, `0.82s`):** Across all **`116,173`** D1 proven-legal positions (`56,011` `Texel.out.94903`, `56,743` `Texel.out.95544`, `2,850` combined `pilot1e7/s2_results.txt.gz` + `022/pass1_no_nfi` resolved 23, `569` `009/texel_final_out.txt`): **`0` failures** across `BC(head)`, `adjK`, `localNTM`, and `farNTM`.

### Scope Item 6: Adversarial Line-by-Line Proof, Code & Manifest Audit — **PASS (`42/42`)**
V-P read every line of `033/soundness_proof.md` (290 lines), `033/bounds_counter.cpp` (2,349 lines), `033/mc_and_legal_audit.cpp` (513 lines), `033/verify_unit.py` (338 lines), `033/combine_and_report.py` (177 lines), and `033/README.md` (238 lines), plus programmatic checks in `vp_audit_033.py` → `vp_audit_033_output.txt`:

1. **Logical Soundness Audit of `soundness_proof.md` (`PROVEN`, zero gaps):**
   - **§1 (`flip` involution & C19 linkage):** Correctly avoids assuming $|L_{\text{WTM}}| = |L_{\text{BTM}}|$ (uses only injectivity of `flip` to embed $L_{\text{BTM}}$ into the WTM upper-bound space). Coordinate parity `light(f,r) <=> (f+r)%2 == 0` for `f in 0..7, r in 1..8` is verified (`a1` dark, `h1` light, `e1` dark, `e8` light). Condition (G) `maxuwp = (np - bp - B') + c - W' >= 0` and `minopp = fixp + wp - maxuwp = (wp + fixp + W') + (bp + fixp + B') - 8 - c` verified algebraically exact.
   - **§2 (`s_k` factoring & 8-file pawn DP bijection):** Exact 1-to-1 bijection verified; allowance of pawn-pair sandwich squares to overlap `fixed_mask` (including `s_k` and distant checking rays/sliders) is exact because Tromp's `mkOpps` forbids only pawns inside sandwiches, and no EP table entry places rank 5 inside a sandwich.
   - **§3 (Fixed castling/EP piece interactions & Theorem 3.1 5-zone $\Phi$):** All 32 subcases of fixed White `K` (`e1`), fixed White `R` (`h1`, `a1`), and fixed White EP `P` (`(wf,5)`) are handled exhaustively; 8-step constructive bijection for $\Phi(z_1,\dots,z_5)$ and contraction identities (`T1 → T1b → T2 → T3 → H → H2 → A1 → A2 → V`, plus Vandermonde closed form for `adjk`) verified exact with all boundary guards (`pool_r >= 0`, `U >= 0`, `m3pp_max = min(8, base_MN - nW)`).
   - **§4 (Lemmas 4.1–4.2, Theorems 4.3–4.4, L-R symmetry):** Disjoint `(d, T)` decomposition of each ray event $E_r$, pairwise ray disjointness via $\ell_\infty$ norm and $R_r \cap Z_3 = \emptyset$, indistinguishable fixed-slider reduction without spurious $2!$ factor for identical pairs (`Q+Q`, `R+R`, `B_c+B_c`) and exact ordered-pair multiplicity for distinct pairs (`Q+R`, `Q+B_c`, `R+B_c`), and multiset Bonferroni-2 validity ($f(k) = (k-1)(k-2)/2 \ge \mathbf{1}_{k=0} \ge 0$ for all $k \ge 0$, ensuring zero negative weights even for high-multiplicity illegal urpositions with $K_{\text{far}} \ge 3$) are all mathematically airtight.
   - **§5 (Overflow safety):** Independently recomputed every exact numeric upper bound in `vp_audit_033.py`:
     - $\binom{64}{32} = 1{,}832{,}624{,}140{,}942{,}590{,}534 < 2^{61}$ (PASS);
     - $20! = 2{,}432{,}902{,}008{,}176{,}640{,}000 < 2^{62}$ (PASS);
     - Pawn DP max single `(wp,bp,opp)` $= 122{,}773{,}081{,}626{,}795{,}600 < 2^{57}$ (exact match, PASS);
     - Pawn DP sum over all `(wp,bp,opp)` $= 508{,}086{,}987{,}324{,}117{,}942 < 2^{59}$ (exact match, PASS);
     - Black collapsed `beta` bound $3^{13}\binom{64}{13} = 20{,}944{,}396{,}152{,}081{,}404{,}352 < 2^{65} \ll 2^{128}$ (exact match, PASS);
     - $28 \times N_{\text{BC,head}}$ is 157 bits $\ll 2^{256}$ (PASS);
     - `safe_mul_u64` products in `build_table_v5` are $\le 770$ and $\le 291{,}720 \ll 2^{64}$, and `HARD_CHECK` aborts unconditionally on any carry/borrow/overflow.
2. **Code Audit (`bounds_counter.cpp` & `mc_and_legal_audit.cpp`):**
   - Verified `build_black_armies` `C0_nok = 31 - 2*fixp - fixwk - fixwr - fixbr` and `aB = proms + bpcs_nok` (excluding the 1 Black king from both 32 and Black men) is algebraically identical to `C0 - aB_full` for all `fixbr in {0,1,2}`.
   - Verified `16/16` SHA-256 checksums and exact byte counts in `033/README.md` §7, zero unlisted files, zero `.exe`/binary artifacts in both `033/` and `P-side2-bounds/`, and `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`) in all `.cpp`/`.py` files (`42/42` PASS in `vp_audit_033_output.txt`).
3. **Minor Non-Blocking Polish Observations (Zero Impact on Soundness or Any Number):**
   - *Wording slip in `033/soundness_proof.md` line 78:* Writes "total Black man count `fixbk + bpcs = 1 + (q_B + r_B + lb_B + db_B + n_B)`" — technically `fixbk + bpcs` is Black's king plus unfixed non-pawn pieces (total Black men also adds `fixbr + fixp + bp`). The code (`C0_nok` and `caps`) accounts for `fixbr + fixp + bp` accurately.
   - *Comment inaccuracy in `033/bounds_counter.cpp` line 1807:* Comment states `path_mask` excludes already-fixed empty squares, whereas line 1852 ORs all ray squares into `path_mask` (harmless because `fixed_mask | path_mask` is an idempotent bitwise OR, and `case 000` has no fixed-empty squares; ray disjointness `HARD_CHECK((g1[i].mask & g1[j].mask) == 0)` still holds unconditionally because distinct rays from $s_k$ never share squares).
   - *Defense-in-depth note in `033/mc_and_legal_audit.cpp` `calc_mult` (lines 125–208):* Unlike V-P's `vp_mc_and_legal.cpp`, `calc_mult` relies on upstream FEN invariants rather than explicitly checking that castling pieces occupy `e1/h1/a1/e8/h8/a8` or that pawns avoid ranks 1/8. Harmless on `sortedRnd1mFENs` and all legal corpora (0 mismatches against V-P's stricter evaluator across all 1,000,000 + 116,173 positions).
   - *Status note:* `033/README.md` line 158 and `033/soundness_proof.md` line 290 still say V-P Batch 2 is pending (expected prior to this report).

---

## 4. Environment, Commands & File Inventory

- **Tools:** `D:\tools\winlibs\mingw64\bin\g++.exe` (GCC 16.2.0, `-O3 -std=c++20 -static`), `D:\tools\venv\Scripts\python.exe -I` (Python 3.12.16, `python-chess 1.11.2`).
- **Out-of-tree binaries & scratch:** `D:\tools\tmp\vp_bounds\` (`clean_ie_counter.exe`, `vp_mc_and_legal.exe`, `mc_spot5k.tsv`, `pilot_s2_and_022.txt`; **0 `.exe` files in git repository**).
- **Priority & compute compliance:** All C++ binaries call `SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)` and all Python scripts call `SetPriorityClass(..., 0x00004000)`; strictly 1 thread; long runs executed under coordinator compute grants.

### Key Reproduction Commands
```powershell
# Compile clean-room verification binaries out-of-tree
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++20 -static experiments\007-spotchecks\P-side2-bounds\clean_ie_counter.cpp -o D:\tools\tmp\vp_bounds\clean_ie_counter.exe
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++20 -static experiments\007-spotchecks\P-side2-bounds\vp_mc_and_legal.cpp  -o D:\tools\tmp\vp_bounds\vp_mc_and_legal.exe

# Brute-force & unit tests
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\test_ie_formula.py   > experiments\007-spotchecks\P-side2-bounds\test_ie_formula_output.txt
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\test_toy_board_bf.py > experiments\007-spotchecks\P-side2-bounds\test_toy_board_bf_output.txt
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\test_pawn_dp_bf.py   > experiments\007-spotchecks\P-side2-bounds\test_pawn_dp_bf_output.txt

# Clean-room Task 1 & Task 2 runs
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode bc    --variant head > experiments\007-spotchecks\P-side2-bounds\vp_bc_head.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode bc    --variant cpr  > experiments\007-spotchecks\P-side2-bounds\vp_bc_cpr.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode adjk  --variant head --per-sk > experiments\007-spotchecks\P-side2-bounds\vp_adjk_head.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode adjk  --variant cpr           > experiments\007-spotchecks\P-side2-bounds\vp_adjk_cpr.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode local --variant head --per-sk > experiments\007-spotchecks\P-side2-bounds\vp_local_head.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode local --variant cpr           > experiments\007-spotchecks\P-side2-bounds\vp_local_cpr.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode bonf2 --full32                > experiments\007-spotchecks\P-side2-bounds\vp_bonf2_case000.txt
D:\tools\tmp\vp_bounds\clean_ie_counter.exe --mode bonf2 --sq h1,e4              > experiments\007-spotchecks\P-side2-bounds\vp_bonf2_mirrors.txt

# Pure-Python exact-int cross-checks, 1M MC + 5k python-chess + 116k legal audit, & programmatic reconciliation/audit
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\vp_reconcile_task1.py > experiments\007-spotchecks\P-side2-bounds\vp_reconcile_task1_output.txt
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\vp_reconcile_task2.py > experiments\007-spotchecks\P-side2-bounds\vp_reconcile_task2_output.txt
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\vp_audit_033.py       > experiments\007-spotchecks\P-side2-bounds\vp_audit_033_output.txt
D:\tools\venv\Scripts\python.exe -I experiments\007-spotchecks\P-side2-bounds\vp_spot5k_pychess.py  > experiments\007-spotchecks\P-side2-bounds\vp_spot5k_pychess_output.txt
```

### Complete Saved File Inventory (`experiments/007-spotchecks/P-side2-bounds/`)
- **Clean-room counters & verifiers:** `clean_ie_counter.cpp`, `clean_ie_py.py`, `vp_mc_and_legal.cpp`, `vp_spot5k_pychess.py`, `vp_reconcile_task1.py`, `vp_reconcile_task2.py`, `vp_audit_033.py`
- **Brute-force tests & logs:** `test_ie_formula.py`, `test_ie_formula_output.txt`, `test_toy_board_bf.py`, `test_toy_board_bf_output.txt`, `test_pawn_dp_bf.py`, `test_pawn_dp_bf_output.txt`
- **Task 1 & Task 2 clean-room raw logs:** `vp_bc_head.txt`, `vp_bc_cpr.txt`, `vp_adjk_head.txt`, `vp_adjk_cpr.txt`, `vp_local_head.txt`, `vp_local_cpr.txt`, `vp_local_case000.txt`, `vp_bonf2_5sq.txt`, `vp_bonf2_case000.txt`, `vp_bonf2_mirrors.txt`, `vp_py_crosscheck.txt`
- **Reconciliation, MC, legal & 033 audit logs:** `vp_reconcile_task1_output.txt`, `vp_reconcile_task2_output.txt`, `vp_mc_1m_output.txt`, `vp_spot5k_pychess_output.txt`, `vp_legal_116k_output.txt`, `vp_audit_033_output.txt`
- **This report:** `REPORT.md`
