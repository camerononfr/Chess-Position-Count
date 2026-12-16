# Milestone 2: Exact Multiplicity-1 Explicit Superset Counts ($R_1$ and $R_2$)

**Experiment:** `experiments/044-hybrid-bound/m2_exact/`  
**Role:** Exact explicit superset counting (ZERO Bonferroni inequalities, multiplicity identically $m_R(x) = 1$, uniformly DP-walk samplable) containing every D1-legal chess position $L \subseteq R_2 \subseteq R_1 \subseteq R_0 \subseteq R_{\text{BC}} \subset \mathcal{D}_1$.

Every claim below carries an explicit epistemic label (`PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`).

---

## 1. Headline Results (`PROVEN` containment + `COMPUTED` exact 46-digit integers)

We establish two new flagship **explicit, zero-Bonferroni, multiplicity-1 (`m_R(x) = 1`), uniformly samplable** supersets of distinct 4-field FEN D1 chess positions ($R = R^{\text{WTM}} \sqcup \text{flip}(R^{\text{WTM}})$, $|R| = 2|R^{\text{WTM}}|$), together with the exact intermediate ladder and exact baseline toggle reproductions:

| Set / Benchmark | Mode / Multiplicity | Exact 46-Digit Size (`|R| = 2 * WTM`) | Scientific | vs `033` `local` | vs C35 Bonf-2 (`1.003886e45`) | Status |
|---|---|---:|---:|---:|---:|---|
| **C16 toggle (`head`)** | `--urpositions --mode bc` | `5277601197936340248908216947114238374379880006` | `5.277601e45` | `+159.92%` | `+425.72%` | `COMPUTED` (exact 46-digit C16 match) |
| **`R_BC` (D1 BC)** | `--d1 --mode bc` (`m = 1`) | `5199514917152395474130778019660126160708328314` | `5.199515e45` | `+156.07%` | `+417.94%` | `COMPUTED` (clean-room matched `#49`) |
| **`033` `local` toggle** | `--urpositions --mode local` | `2030499442804832780088023891810912606375283274` | `2.030499e45` | `0.00%` | `+102.26%` | `COMPUTED` (exact 46-digit `033` match) |
| **`R_0` (D1 local)** | `--d1 --mode local` (`m = 1`) | `1998301650993032394156371050629626045833816398` | `1.998302e45` | `-1.59%` | `+99.06%` | `COMPUTED` (clean-room matched `#49`) |
| **`R_0A` (D1 local + Mode A)** | `--d1 --mode local_modea` (`m = 1`) | `1634300578981094429826791054758765077875748618` | `1.634301e45` | `-19.51%` | `+62.80%` | `COMPUTED` (M3 proposal; matched `#49`) |
| **Flagship `R_1` (D1 exact NTM)** | `--d1 --mode exact_ntm` (`m = 1`) | **`1215562875469655780634318851823800906663725238`** | **`1.215563e45`** | **`-40.13%`** | `+21.09%` | `COMPUTED` (`PROVEN` $|L| \le |R_1|$) |
| **Flagship `R_2` (D1 exact NTM + Mode A)** | `--d1 --mode exact_ntm_modea` (`m = 1`) | **`985277214587862047462011545154379649487140090`** | **`9.852772e44`** | **`-51.48%`** | **`-1.85%`** | `COMPUTED` (**beats C35 & `< 10^45`!**) |

Key milestones achieved (`PROVEN` + `COMPUTED`):
1. **Breaks both C35 (`1.003886e45`) and $10^{45}$ with an EXPLICIT, ZERO-BONFERRONI, MULTIPLICITY-1 (`m_R = 1`) D1 position set:**
   $$|L| \le |R_2| = 985{,}277{,}214{,}587{,}862{,}047{,}462{,}011{,}545{,}154{,}379{,}649{,}487{,}140{,}090 \approx 9.852772 \times 10^{44},$$
   strictly below C35's Bonferroni-2 bound (`1003885674753729960546325643446745282484163558`, `036/combine_and_verify_5b_output.txt:27`) by `18,608,460,165,867,913,084,314,098,292,365,632,997,023,468` (`-1.8536%`) and strictly below $10^{45}$ by `1.4723%` (`-51.48%` below `033` `local`, the previous tightest explicit countable set).
2. **Exact elimination of Bonferroni-2 overshoot on `case 000` (`K_far >= 3`):** Summing all 9 inclusion-exclusion orders $S_0 \dots S_8$ exactly removes `16,581,240,746,898,215,727,026,983,875,601,003,782,671,104` (`1.658124e43`) of Bonferroni-2 overshoot on `R_1` (and `1.430e43` on `R_2`).
3. **Exact Multiplicity-1 (`m_R(x) = 1`) collapse:** Replacing Tromp's $\binom{O}{\text{minopp}}$ opposing-pair witnesses and double-counted two-capturer EP urpositions by exact file-by-file distinct pawn enumeration (`V^D1` prefix sum) and disjoint EP `Branch L ⊔ Branch R` removes `1.480%` (`R_BC`) and `1.586%` (`R_0`) of urposition duplicates, eliminating all `1/m` variance in Milestone 3 AND closing `Ranking.hs`'s C6 EP omission (`0/89` false exclusions on `deltaU`).
4. **Exact Milestone 3 DP-walk proposal-rejection acceptance rates:**
   - $p_{\text{acc}}(R_2 \mid R_{0A}) = |R_2| / |R_{0A}| = 0.60287393$ (`1.658722` proposals per exact uniform draw from $R_2$),
   - $p_{\text{acc}}(R_1 \mid R_0) = |R_1| / |R_0| = 0.60829799$ (`1.643931` proposals per exact uniform draw from $R_1$).

---

## 2. Exact Inclusion-Exclusion Orders ($S_0 \dots S_8$) on `case 000` (`COMPUTED`, WTM)

| Order $k$ | $S_k(R_1^{\text{WTM}}; 000)$ | $S_k(R_2^{\text{WTM}}; 000)$ |
|---:|---:|---:|
| `0` | `988222722460385155577665862496193436571783508` | `808631956196964814224157452653478855949215078` |
| `1` | `471574282583918327402320733430436375647440276` | `392311484165794974310864937814981970093107040` |
| `2` | `88495515195679128504808125965324307953730248` | `74949496901736896577636841915147238472422796` |
| `3` | `8812930476854149488026644536383797720839840` | `7609770763788583378797377680981153008554106` |
| `4` | `544265931591296596788558614146658266961996` | `479831633724327787596569395555482854652096` |
| `5` | `22546947144007776178755732047278307319410` | `20298335275914491748112073840541335921142` |
| `6` | `600168861864037394633827281628979667694` | `550982884174790848100502085330363647224` |
| `7` | `9103350511446112981554754750645150012` | `8500751119565000900131606280225654328` |
| `8` | `53446400212621697443957037535344020` | `50649001407940061086429178778210236` |
| **Exact $\sum (-1)^k S_k$** | **`596853334698696848816639763093280866986737928`** | **`484120274000348623041767697851286141754910814`** |
| **Other 31 subcases** | `10928103036131041500519662818619586345124691` | `8518333293582400689238074725903682988659231` |
| **WTM Total** | `607781437734827890317159425911900453331862619` | `492638607293931023731005772577189824743570045` |
| **Grand Total (`2 × WTM`)** | **`1215562875469655780634318851823800906663725238`** | **`985277214587862047462011545154379649487140090`** |

Full 32-subcase, 18-case, 64-square (`case 000`), 7-representative-square (`a1, b2, a4, d4, d7, a8, d8`), and `caps = 1..5` Mode-A failure breakdowns are saved in `out_*.txt` and `m2_reconciliation_output.txt`.

---

## 3. Complete Verification & Integrity Evidence (`COMPUTED`)

All verification outputs are saved in this folder, and every compute run was executed on 1 thread (`BelowNormal`, `/affinity 1`) with live `Get-Process` verification logged in `cpu_cap_verification.log`:

1. **Built-in C++ Unit Tests (`out_unit_tests.txt`, `5/5 PASS`):**
   - `u256` 3-limb `add_mul_u128` & `add_mul_u128_u128` arithmetic;
   - All 5 minimized Mode A DFAs (`caps = 1..5`) vs naive $O(8^2)$ interval DP + L-R reversal on `10,000` random 8-file strings;
   - Mode A `PASS + FAIL == ALL` exact conservation on `a1` and `d4` for all `caps = 1..5`;
   - Exact D1 EP disjoint `Branch L + R` mirror symmetry (`bf = 0 == 7` and `bf = 1 == 6`);
   - Exact `033` `a1` `U / S1 / S2 / B2` digit-for-digit reproduction + direct right-half mirror `a1 == h1` for exact 8-ray (`urpos` & `D1`) and `Mode A (caps=4)`.
2. **Small-Board Brute-Force Unit Tests (`verify_unit_m2.py` -> `verify_unit_m2_output.txt`, `5/5 PASS`):**
   - `4×3` exhaustive D1 `m=1` opposing-file collapse (`1,684,451,543` exact match vs urpos `1,692,686,903`);
   - `4×3` exhaustive disjoint EP `L + R` partition (`L ∩ R = ∅`, confirming double-capturer overcount eliminated);
   - Exact combined-ray $W_{k_o,k_d}$ all-ray IE vs brute force across 4 multi-slider 9-square armies (`2Q+1R+1B+1wP`, `3Q+1wP`, `1Q+2R+2B`, crowded), matching $S_0 \dots S_4$ and `|{K_far == 0}|` identically while demonstrating strict Bonferroni-2 overshoot (`+80`, `+14`, `+45`) eliminated;
   - Exact 7-role Mode A automaton across all $7^8 = 5,764,801$ tuples (`max(minK) = 6`, all 5 DFAs exact + `50,000` random checks) AND direct ordered-pawn capture/bypass/promotion BFS soundness over `6,686` reachable states on $F=4, c \le 3$ (`0` violations);
   - Exact D1 `flip` involution check.
3. **Cross-File & Algebraic Reconciliation (`reconcile_m2.py` -> `m2_reconciliation_output.txt`, `0-digit error`):**
   - Verifies exact C16 and `033 local` toggle reproductions, `S_0(R_1 case000) == CASE18 D1_LOCAL 000`, `S_0(R_2 case000) == CASE18 D1_LOCAL_MODEA 000`, `U_fail` conservation across `caps = 1..5`, all 7 representative square `U` cross-checks, direct `h1 == a1` & `e4 == d4` mirror checks for `R_1` and ALL `caps = 1..5`, and `h4` `rev=false == rev=true` sweep invariance.
   - Emits flat exact integer JSON [`m2_exact_counts.json`](m2_exact_counts.json) ready for Milestone 3 `project_hybrid.py --m2-exact-json`.
4. **Zero-False-Exclusion Audit Across ALL 9 Known-Legal Corpora (`mc_and_legal_m2.cpp` -> `mc_and_legal_m2_output.txt`):**
   - **`216,271` legal positions checked** (`Tromp 1M #1` `56,011`, `Tromp 1M #2` `56,743`, `pilot1e7` `2,827`, `022 pass1` `23`, `pilot10k` `569`, `010` newly solved `4`, **`deltaU` `89` C6-EP legals**, `Tromp 100kLegalFENs` `100,000`, `003` edge proof games `5`): **`0` false exclusions across `R_BC`, `R_0`, `R_0A`, `R_1`, `R_2` (and `R_1_all32`, `R_2_all32`)**, `0` parse errors.
5. **1,000,000-Draw Tromp Horvitz-Thompson Validation (`mc_and_legal_m2_output.txt`):**
   - All `1,000,000` draws of `sortedRnd1mFENs` (`bad_m_cpr = 0`) match all 10 exact computed totals (`UR_BC_HEAD`, `UR_LOCAL_HEAD`, `R_BC`, `R_0`, `R_0A`, `R_1`, `R_2`, and `case 000` slices) within `z ∈ [-1.94, -1.24]`.
6. **Targeted Edge-Game Counterexample & Boundary Suite (`edge_games_m2.py` -> `edge_games_m2_output.txt`, `27/27 PASS`):**
   - Constructive legal games replayed strictly from $S_0$ in `python-chess` (0 null moves) sitting right on the boundary of every rule (WTM & BTM double-capturer EP, `deltaU` line-1 C6-EP proof game, 2-light-bishop underpromotion, exact `minK == c` for ALL `c = 1, 2, 3, 4, 5`, blocked `case 000` WTM & BTM slider rays, active `KQkq` castling): `0` false exclusions, AND 100% exclusion of minimal 1-step illegal tweaks isolating each constraint layer.

---

## 4. File Inventory & Reproduction Commands

All binaries live strictly out-of-tree under `D:\tools\builds\hybrid044\` (zero `.exe`, `.o`, or `__pycache__` inside `experiments/`):

- [`SPEC_R.md`](SPEC_R.md) — Complete formal specification of $R_{\text{BC}}, R_0, R_{0A}, R_1, R_2$ and all toggles.
- [`SOUNDNESS_PROOF.md`](SOUNDNESS_PROOF.md) — Formal proofs of $L \subseteq R_2$, $m_R = 1$, exact DP/IE/Mode-A/toggles/overflow.
- [`hybrid_counter.cpp`](hybrid_counter.cpp) — Exact 256-bit C++ counter (compiles with 0 warnings under `-O3 -std=c++17 -Wall -Wextra -static`).
- [`out_unit_tests.txt`](out_unit_tests.txt), [`out_ur_bc_head.txt`](out_ur_bc_head.txt), [`out_ur_local_head.txt`](out_ur_local_head.txt), [`out_d1_bc.txt`](out_d1_bc.txt), [`out_d1_local.txt`](out_d1_local.txt), [`out_d1_local_modea.txt`](out_d1_local_modea.txt), [`out_d1_r1_r2_case000.txt`](out_d1_r1_r2_case000.txt) — Raw exact integer outputs.
- [`reconcile_m2.py`](reconcile_m2.py) -> [`m2_reconciliation_output.txt`](m2_reconciliation_output.txt) & [`m2_exact_counts.json`](m2_exact_counts.json) — Exact integer reconciliation & flat JSON for M3.
- [`verify_unit_m2.py`](verify_unit_m2.py) -> [`verify_unit_m2_output.txt`](verify_unit_m2_output.txt) — Small-board brute-force unit tests.
- [`edge_games_m2.py`](edge_games_m2.py) -> [`edge_games_m2_output.txt`](edge_games_m2_output.txt) — Constructive `python-chess` edge games & 1-step illegal tweaks.
- [`mc_and_legal_m2.cpp`](mc_and_legal_m2.cpp) -> [`mc_and_legal_m2_output.txt`](mc_and_legal_m2_output.txt) — `216,271` legal corpus audit & 1M Tromp HT validation.
- [`run_capped.ps1`](run_capped.ps1) & [`cpu_cap_verification.log`](cpu_cap_verification.log) — Process cap launcher & live `Get-Process` verification (`BelowNormal`, `/affinity 1`).

### Exact Reproduction Commands (Out-of-Tree Build, Capped via `run_capped.ps1`)
```powershell
# Compile (0 warnings, out-of-tree)
powershell -NoProfile -ExecutionPolicy Bypass -File experiments\044-hybrid-bound\m2_exact\run_capped.ps1 `
  -Exe D:\tools\winlibs\mingw64\bin\g++.exe `
  -CmdArgs "-O3 -std=c++17 -Wall -Wextra -static experiments\044-hybrid-bound\m2_exact\hybrid_counter.cpp -o D:\tools\builds\hybrid044\hybrid_counter.exe"

# Run unit tests, toggle reproductions, and exact D1 counts
D:\tools\builds\hybrid044\hybrid_counter.exe --test-unit
D:\tools\builds\hybrid044\hybrid_counter.exe --urpositions --mode bc --tables head
D:\tools\builds\hybrid044\hybrid_counter.exe --urpositions --mode local --tables head
D:\tools\builds\hybrid044\hybrid_counter.exe --d1 --mode bc
D:\tools\builds\hybrid044\hybrid_counter.exe --d1 --mode local
D:\tools\builds\hybrid044\hybrid_counter.exe --d1 --mode local_modea
D:\tools\builds\hybrid044\hybrid_counter.exe --d1 --mode exact_ntm_modea --scope case000

# Reconcile & run all 3 verification suites
D:\tools\venv\Scripts\python.exe -B -I experiments\044-hybrid-bound\m2_exact\reconcile_m2.py
D:\tools\venv\Scripts\python.exe -B -I experiments\044-hybrid-bound\m2_exact\verify_unit_m2.py
D:\tools\venv\Scripts\python.exe -B -I experiments\044-hybrid-bound\m2_exact\edge_games_m2.py
```
