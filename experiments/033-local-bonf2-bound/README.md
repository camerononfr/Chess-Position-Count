# Experiment 033: Exact 5-Zone Local-Check and Bonferroni-2 Distant-Ray Upper Bounds on Legal Chess Positions

## 1. Executive Summary

This experiment implements, proves sound, and exhaustively verifies two tightened **exact** combinatorial upper bounds on $|L|$, the number of D1-legal chess positions (`DECISIONS.md` D1), following `notes/overlooked-ideas.md` §2.2 and §2.3:

1. **Task 1 (`local`, §2.2):** Exact unscaled 256-bit enumeration across all **32 `(wc, bc, ep)` subcases** (18 aggregated Tromp WTM cases), doubled via the injective colour-swap vertical-flip map `flip` (`PROVEN`, `soundness_proof.md` Lemma 1.1 & Theorem 3.1), enforcing:
   - Bishop square-colour promotion bounds (`C16 + C19`),
   - Non-adjacent kings (`adjK` milestone), and
   - All blocker-independent local checks on the non-mover's king $s_k$ (White pawns, knights, and adjacent orthogonal/diagonal sliders, including fixed castling rooks and fixed White EP pawns).
2. **Task 2 (`bonf2`, §2.3):** Exact order-2 Bonferroni distant-ray slider check exclusion ($d \ge 2$ along all 8 compass rays from $s_k$) on the dominant no-castling/no-EP slice (`case 000`, `98.87%` of $|U|$), combined with Task 1's exact `local` counts on the remaining 17 castling/EP slices (`PROVEN`, `soundness_proof.md` Theorems 4.3 & 4.4).

### Proven Upper-Bound Ladder on $|L|$ (`head` e7882b7 tables)

| Bound | Status | Exact Integer (`2 * WTM`) | Scientific | vs Tromp `head` | vs C16+C19 | vs Österlund Est. (`4.8237e44`) |
|---|---|---:|---:|---:|---:|---:|
| Tromp (`head` e7882b7, C19) | `PROVEN` / `COMPUTED` | `8727878536878208144190883427864082859392620550` | `8.727879e45` | `1.0000×` (0.00%) | `—` (+65.38%) | `18.094×` |
| C16 + C19 (`BC`, `head`) | `PROVEN` / `COMPUTED` | `5277601197936340248908216947114238374379880006` | `5.277601e45` | `1.6538×` (-39.53%) | `1.0000×` | `10.941×` |
| Task 1 Milestone (`BC + adjK`) | `PROVEN` / `COMPUTED` | `4735430525600860361070962444772954321814133520` | `4.735431e45` | `1.8431×` (-45.74%) | `1.1145×` (-10.27%) | `9.817×` |
| Task 1 Main (`BC + adjK + local`) | `PROVEN` / `COMPUTED` | `2030499442804832780088023891810912606375283274` | `2.030499e45` | `4.2984×` (-76.74%) | `2.5992×` (-61.53%) | `4.209×` |
| **Task 2 Main (`case 000` Bonf-2 + 17 `local`)** | **`PROVEN` / `COMPUTED`** | **`1253672175393175264176293409666205043346097466`** | **`1.253672e45`** | **`6.9619×` (-85.64%)** | **`4.2097×` (-76.25%)** | **`2.599×`** |

*Note on Österlund's estimate (`ESTIMATED`):* `4.823692e44` (`95% CI [4.819822e44, 4.827561e44]`, `texel/doc/numlegal.md`). The new proven exact upper bound **`1.253672e45`** is within a factor of **`~2.60×`** of the true legal count and shrinks Tromp's upper bound by **`85.64%`** (`6.96×`) and C16+C19 by **`76.25%`** (`4.21×`).

### Exact `cpr` Control-Variate Constants (`COMPUTED`, for `notes/overlooked-ideas.md` §1.1)

Because `head` and `cpr` differ **only** on EP (`fixp = 1`) opposing-pair tables, they are **identically equal** on all 16 `noEP` subcases (including `case 000`). The exact `cpr` constants for Tromp-sampler Monte Carlo checks and zero-ranker 3-feature control variates are:

| Quantity (`2 * WTM`, `cpr` tables) | Exact Integer | Scientific | Log Source |
|---|---:|---:|---|
| `N_BC(cpr)` | `5276902434815015936517158933313844442639267630` | `5.276902e45` | `out_bc_cpr.txt` |
| `N_adjK(cpr)` | `4734803279496699838487390515357006068209063700` | `4.734803e45` | `out_adjk_cpr.txt` |
| `N_local(cpr)` | `2030206093365164933341088805820901679608775234` | `2.030206e45` | `out_local_cpr.txt` |
| `N_local(case 000)` (`head == cpr`) | `2007585918234998994867487959484634144918836016` | `2.007586e45` | `out_bonf2_case000.txt` |
| `S_1(case 000)` (`head == cpr`) | `955770230568919759444158245443831221356517552` | `9.557702e44` | `out_bonf2_case000.txt` |
| `S_2(case 000)` (`head == cpr`) | `178942963157262243532427763299123658327331744` | `1.789430e44` | `out_bonf2_case000.txt` |
| `B_2(case 000) = U - S_1 + S_2` | `1230758650823341478955757477339926581889650208` | `1.230759e45` | `out_bonf2_case000.txt` |
| `N_bonf2_000_comb(cpr)` | `1253378825953507417429358323676194116579589426` | `1.253379e45` | `combine_output.txt` |

---

## 2. Task 1 Results: Exact 18-Case Breakdown (`head`, `COMPUTED`)

### Mandatory C16 Baseline Check
- `--mode bc --tables head` reproduces `experiments/015-bishop-colour-count/count_output_colour_head.txt` (`5277601197936340248908216947114238374379880006`) **digit-for-digit** across all 32 subcases, all 18 aggregated cases, and the grand total (`out_bc_head.txt`, `26.741 s`).
- `--mode bc --tables cpr` reproduces `experiments/015-bishop-colour-count/count_output_colour_cpr.txt` (`5276902434815015936517158933313844442639267630`) **digit-for-digit** across all 32 subcases, all 18 aggregated cases, and the grand total (`out_bc_cpr.txt`, `16.839 s`).

### Exact 18 Aggregated WTM Cases (`fixwr, fixbr, fixp`, `head`)

Full 32-subcase breakdowns and all 64 `case 000` per-$s_k$ counts (plus fixed-`e8` castling slices) are saved in `out_bc_head.txt`, `out_bc_cpr.txt`, `out_adjk_head.txt`, `out_adjk_cpr.txt`, `out_local_head.txt`, and `out_local_cpr.txt`.

| Case (`fixwr,fixbr,fixp`) | `BC` (WTM, `head`) | `BC + adjK` (WTM, `head`) | `BC + adjK + local` (WTM, `head`) |
|---|---:|---:|---:|
| `000` (`- - noEP`) | `2610966945794750691140840737142399476692199488` | `2342560223078771975457438580733279480629107764` | `1003792959117499497433743979742317072459418008` |
| `001` (`- - EP`) | `19367695853252124241124601190882271351186152` | `17381909828035402578041502980858993986721096` | `7940535107994485402042043141798771173633314` |
| `010` (`- k/q noEP`) | `4116774873135463377135872510561493761616336` | `3779751207194807278381280816883271202472215` | `1843581433634575110849379657251805380451012` |
| `011` (`- k/q EP`) | `32494462793160851213129720283627725649708` | `29894697936316829664030812144246493057564` | `16084236276395329439130274089368531143779` |
| `020` (`- kq noEP`) | `79543301626908496113451428326314078215909` | `72921194552093396232222991372563505831276` | `35471934397464682658511441975604863174483` |
| `021` (`- kq EP`) | `606370505397903564206212735134177491002` | `556967824132706948327275574246398202758` | `298947932587753751093432161859125038205` |
| `100` (`K/Q - noEP`) | `4116774873135463377135872510561493761616336` | `3779751207194807278381280816883271202472215` | `1573862668489268742947412039436156113337044` |
| `101` (`K/Q - EP`) | `32407661244127317435162322609255569208124` | `29574548104021306869868219380869356946254` | `13191593885976851821055561093253291416013` |
| `110` (`K/Q k/q noEP`) | `6876803528180050093740470405182245470928` | `6876803528180050093740470405182245470928` | `3488629800093371440423533733504780301965` |
| `111` (`K/Q k/q EP`) | `57860563523697663131206380401367601408` | `57860563523697663131206380401367601408` | `32361582836960688016943876776792614628` |
| `120` (`K/Q kq noEP`) | `135414816499807558224004421380551714324` | `135414816499807558224004421380551714324` | `68557491085686241868276631682425655394` |
| `121` (`K/Q kq EP`) | `1101960718645943755528981426372002236` | `1101960718645943755528981426372002236` | `615290343383878790322535762730710073` |
| `200` (`KQ - noEP`) | `79543301626908496113451428326314078215909` | `72921194552093396232222991372563505831276` | `29832478053404862044311980363224570546527` |
| `201` (`KQ - EP`) | `602099226093468580818631888166598161006` | `548499390744522440734290182015230044309` | `240130462783977836527682044197795048400` |
| `210` (`KQ k/q noEP`) | `135414816499807558224004421380551714324` | `135414816499807558224004421380551714324` | `71534163009284755853982730585788508513` |
| `211` (`KQ k/q EP`) | `1097068226174166854181456395190882960` | `1097068226174166854181456395190882960` | `638395935080392653030406267472087541` |
| `220` (`KQ kq noEP`) | `2663260738661684546479524631950635111` | `2663260738661684546479524631950635111` | `1404940234513616989619213818710335001` |
| `221` (`KQ kq EP`) | `20859398940182694582954841166358742` | `20859398940182694582954841166358742` | `12126411615863905243796591184221737` |
| **WTM Total** | `2638800598968170124454108473557119187189940003` | `2367715262800430180535481222386477160907066760` | `1015249721402416390044011945905456303187641637` |
| **Grand Total (`2×WTM`)** | `5277601197936340248908216947114238374379880006` | `4735430525600860361070962444772954321814133520` | `2030499442804832780088023891810912606375283274` |

Notable structural cross-checks verified in Task 1:
- Under `adjk`, whenever both sides have castling rights (`fixwr > 0` and `fixbr > 0`), `K` is fixed on `e1` and `k` is fixed on `e8` (distance 7, never adjacent), so `adjk` matches `bc` identically on cases `110, 111, 120, 121, 210, 211, 220, 221`.
- Under `adjk`, `(-, k, noEP)` (single-square `s_k = e8`, `k_W = 1` via Vandermonde closed form) and `(K, -, noEP)` (sum over 56 valid $s_k$ avoiding `d1..f2`, `k_W = 0` via `bc` codepath) agree across **all 43 digits**: `1891316894838892733875081195416503610096156` (and likewise `(-, q, noEP) == (Q, -, noEP) == 1888434312355914544506199621466767592376059` and `(-, kq, noEP) == (KQ, -, noEP) == 72921194552093396232222991372563505831276`).
- Under `local`, `K` vs `Q` (and `k` vs `q`) differ slightly because `e1`/`e8` is file 4 (not left-right symmetric) and `a1` (dark) vs `h1` (light) have opposite colours.

---

## 3. Task 2 Results: Exact Bonferroni-2 Distant-Ray Bound (`COMPUTED`)

### Exact `case 000` Totals and Combined Bound (`out_bonf2_case000.txt`, `combine_output.txt`)

- **`case 000` (`- - noEP`, `head == cpr`, `446.369 s` 1-thread `BelowNormal`):**
  - `WTM_U  = 1003792959117499497433743979742317072459418008` (matches Task 1 `local` on **all 64 squares** digit-for-digit)
  - `WTM_S1 =  477885115284459879722079122721915610678258776`
  - `WTM_S2 =   89471481578631121766213881649561829163665872`
  - `WTM_B2 =  615379325411670739477878738669963290944825104` (`-38.69%` below `WTM_U`)
- **Remaining 17 Castling/EP Slices (exact Task 1 `local`, `1.13%` of WTM `local`):**
  - `head`: `11456762284916892610267966163139230728223629`
  - `cpr` : `11310087565082969236800423168133767344969609`
- **Exact Combined WTM Bound (`head`):** `626836087696587632088146704833102521673048733`
- **Exact Combined Proven Upper Bound (`2 × WTM`, `head`):**
  **`1253672175393175264176293409666205043346097466`** (`1.253672e45`)
- **Exact Combined `cpr` Space (`2 × WTM`, `cpr`):**
  `1253378825953507417429358323676194116579589426` (`1.253379e45`)

*Scope note on the 17 castling/EP slices:* Per the 1M Monte Carlo diagnostic (`mc_and_legal_audit_output.txt`), extending Bonferroni-2 to all 17 castling/EP slices would reduce the bound by only `~0.69%` further (`ESTIMATED`: `1.2404e45` vs `1.2490e45` on `cpr`). Applying Theorem 4.4 strictly to `case 000` (`fixed_mask = {s_k}`, zero fixed castling/EP pieces) captures `~98.9%` of the total Bonferroni-2 reduction (within `~0.7%` of the full-18-case Bonf-2 bound) with maximally clean proof structure.

### Representative Per-$s_k$ Exact Breakdown (`case 000`, WTM)

All 64 squares are saved in `out_bonf2_case000.txt`. Direct non-mirrored `--single-sq` spot-checks (`out_bonf2_mirror_check.txt`) confirm `h1 == a1` and `e4 == d4` identically across all 44 digits for `U`, `S1`, `S2`, and `B2`.

| $s_k$ | Exact `U(s_k)` | Exact `S1(s_k)` | Exact `S2(s_k)` | Exact `B2(s_k) = U - S1 + S2` | Cut (`1 - B2/U`) |
|---|---:|---:|---:|---:|---:|
| `a1` | `28923324877690286394847351354957169813914020` | `10987919011612103868472744629475349654195601` | `1308099174808886517999896576784307153433937` | `19243505040887069044374503302266127313152356` | `33.47%` |
| `b2` | `13815271383134887132873001139378218495677926` | `4735261166712495467736815239646900587195110` | `515579669520695847622926648933652490836117` | `9595589885943087512759112548664970399318933` | `30.54%` |
| `a4` | `18793263899022718129698195256150890668818937` | `9233959936741594947524640891834698804020539` | `1718049514504627116943843705509075623806387` | `11277353476785750299117398069825267488604785` | `39.99%` |
| `d4` | `10629544999248686465572550885644507826350322` | `7918235158627759474944688792382860879622201` | `2427231871172645002380877196711544601026793` | `5138541711793571993008739289973191547754914` | `51.66%` |
| `d7` | `11473096472755150509230648443959600492638095` | `5651595029145056541148794688868466124667990` | `1050777565508656766348903040336565576656703` | `6872279009118750734430756795427699944626808` | `40.10%` |
| `a8` | `27832616562363387136732004688491967438880925` | `10707243817597863952173684497625031328884680` | `1292137528747375611091933354115325207387018` | `18417510273512898795650253544982261317383263` | `33.83%` |
| `e8` | `19579513087199431060336079266817203447904754` | `10403053754303440608473274299623239996237912` | `2081974171758141516488662702855051418646227` | `11258433504654131968351467670049014870313069` | `42.50%` |

---

## 4. Verification & Integrity Suite (`COMPUTED`)

### 4.1 Brute-Force & Pure-Python Exact `int` Cross-Checks (`verify_unit_output.txt`)
- **Test 1 (Small-board brute-force enumeration, `16/16` PASS):** Exhaustively enumerates all valid piece placements on tiny test boards and verifies exact agreement with Theorem 3.1 / Theorem 4.3 for:
  - 1-ray `Q` (`d=2, d=3`), `R` (`d=2`), `B_c` (`d=2`);
  - 2-ray **identical sliders** (`Q+Q` with `q=2`, `q=3 & kW=1`, `q=3 & kW=0`, insufficient `q=1 -> 0`; `R+R` with `r=2, 3`; `B_c+B_c` with `bc=2, 3`) confirming **no** spurious $2!$ factor;
  - 2-ray **distinct sliders** (`Q+R`, `Q+B_c`, `R+B_c`) and fixed castling rook (`0`-decrement) + `Q`.
- **Test 2 (C++ factored `TableV5` vs unfactored Python `formula_place`, `36/36` PASS):** Digit-for-digit matches across 30-digit exact integers covering 12 distinct `(fixwr, fixbr, fixp, dq, dr, dbc, n_fixed)` configurations (`0` discrepancies, `134.73 s`).

### 4.2 Monte Carlo Validation on Tromp's 1M Sample (`mc_and_legal_audit_output.txt`)
Evaluated on all `1,000,000` draws of `external/ChessPositionRanking/sortedRnd1mFENs` (`0` `m_tromp_head != num1` mismatches; exact `16` C6 EP-slice diffs; `0` zeros):

| Metric (`2 × WTM`, `cpr`) | Empirical 1M HT Est. | SE | 95% CI | Exact `cpr` Count | $z$-score |
|---|---:|---:|---|---:|---:|
| `N_bc_cpr` | `5.269506e45` | `4.279e42` | `[5.261119e45, 5.277893e45]` | `5.276902e45` | `-1.73` |
| `N_adjk_cpr` | `4.727684e45` | `4.358e42` | `[4.719143e45, 4.736225e45]` | `4.734803e45` | `-1.63` |
| `N_local_cpr` | `2.025841e45` | `3.690e42` | `[2.018610e45, 2.033073e45]` | `2.030206e45` | `-1.18` |
| `N_local_000` | `2.002751e45` | `3.675e42` | `[1.995549e45, 2.009954e45]` | `2.007586e45` | `-1.32` |
| `S1_000` | `9.570928e44` | `3.256e42` | `[9.507115e44, 9.634741e44]` | `9.557702e44` | `+0.41` |
| `S2_000` | `1.802699e44` | `1.590e42` | `[1.771536e44, 1.833862e44]` | `1.789430e44` | `+0.83` |
| `B2_000` | `1.225928e45` | `3.046e42` | `[1.219958e45, 1.231899e45]` | `1.230759e45` | `-1.59` |
| `N_bonf2_000_comb` | `1.249018e45` | `3.070e42` | `[1.243001e45, 1.255035e45]` | `1.253379e45` | `-1.42` |

All 8 exact counts lie well within `[-1.73, +0.83]` standard errors of the independent 1M Horvitz–Thompson estimates.

### 4.3 Zero-False-Exclusion Audit on Legal Corpora (`mc_and_legal_audit_output.txt`)

| Corpus | Positions | `bc_head` fails | `adjK` fails | `local` fails | `far` fails |
|---|---:|---:|---:|---:|---:|
| Tromp 1M #1 (`Texel.out.94903`, `legal:`) | `56,011` | `0` | `0` | `0` | `0` |
| Tromp 1M #2 (`Texel.out.95544`, `legal:`) | `56,743` | `0` | `0` | `0` | `0` |
| Pilot 1e7 Stage-2 (`s2_results.txt`, `legal:`) | `2,827` | `0` | `0` | `0` | `0` |
| Pilot 1e7 Resolved 23 (`022/pass1_summary.txt`) | `23` | `0` | `0` | `0` | `0` |
| Pilot 10k Legal (`009/texel_final_out.txt`, `legal:`) | `569` | `0` | `0` | `0` | `0` |
| **Subtotal: D1 Proven-Legal Corpora** | **`116,173`** | **`0`** | **`0`** | **`0`** | **`0`** |
| Tromp 100k Random Legal Games (`sortedRnd100kLegalFENs`) | `100,000` | `0` | `0` | `0` | `0` |
| **Grand Total Audited** | **`216,173`** | **`0`** | **`0`** | **`0`** | **`0`** |

### 4.4 Independent Clean-Room Verification (`@verifier-bounds`, V-P)
- **Overall Verdict: PASS (`0` discrepancies across all 6 scope items; full report in `experiments/007-spotchecks/P-side2-bounds/REPORT.md`):**
  - **Task 1 (`bc`, `adjk`, `local`):** **PASS** (`506/506` exact digit-for-digit matches via independent clean-room Signed-IE C++ `Int384` across all 6 modes×variants, 192 subcases, 108 cases, and 128 `case 000` per-$s_k$ values, plus pure-Python exact-`int` matches on 6 `case 000` squares and full `(-, k, noEP)`).
  - **Task 2 (`bonf2` & Combined Bound):** **PASS** (`170/170` exact matches across all 64 `case 000` squares, direct non-mirrored `h1, e4`, all 46 digits of `U/S1/S2/B2`, and both combined `head` and `cpr` bounds).
  - **Brute-Force, MC, `python-chess`, Legal, & Proof/Manifest Audits:** **PASS** (`98/98` brute-force tests; 9/9 1M MC metrics within `[-1.73, +1.05]` SE; `5,000/5,000` `python-chess` + `mult.py`; `0/116,173` legal failures; `42/42` proof/code/SHA-256 manifest checks).

---

## 5. Formal Soundness Proof

The complete publication-grade mathematical proof is in [`soundness_proof.md`](soundness_proof.md), covering:
- **§1 (`PROVEN`):** D1 state space, `flip` involution & injective embedding of $L_{\text{BTM}}$ (explicitly avoiding $|L_{\text{WTM}}| = |L_{\text{BTM}}|$), and linkage to C19.
- **§2 (`PROVEN`):** Exact 1-to-1 factoring of $s_k$ and 8-file pawn DP bijection (including why pawn-pair sandwich squares may overlap `fixed_mask`).
- **§3 (`PROVEN`):** All fixed castling/EP piece interactions across all 32 subcases, the 5-zone partition $(Z_1,\dots,Z_5)$, Theorem 3.1 exact placement formula $\Phi$, and fast contraction identities.
- **§4 (`PROVEN`):** Disjoint $(d, T)$ decomposition of $E_r$ (Lemma 4.1), pairwise ray disjointness and $R_r \cap Z_3 = \emptyset$ (Lemma 4.2), Theorem 4.3 indistinguishable fixed-slider reduction (with zero spurious factorial multiplier for `Q+Q`, `R+R`, `B_c+B_c`), Theorem 4.4 multiset Bonferroni-2 inequality ($f(k) = (k-1)(k-2)/2 \ge \mathbf{1}_{k=0} \ge 0$ for all $k \ge 0$), and exact L-R reflection symmetry on `case 000`.
- **§5 (`PROVEN` + `COMPUTED`):** Unscaled exact arithmetic bounds (`uint64_t` DP $\le 5.08 \times 10^{17} < 2^{59}$; `__uint128_t` `beta` $\le 2.095 \times 10^{19} < 2^{65}$; `u256` contractions $\le 1.5 \times 10^{47} < 2^{157} \ll 2^{256}$) plus non-removable `HARD_CHECK` overflow/underflow assertions.

---

## 6. Environment & Exact Reproduction Commands

- **OS:** `Windows-11-10.0.26300-SP0`
- **C++ Compiler:** `D:\tools\winlibs\mingw64\bin\g++.exe` (`GCC 16.2.0`, MinGW-W64 x86_64-ucrt-posix-seh)
- **Python:** `D:\tools\venv\Scripts\python.exe -I` (`Python 3.12.16`)
- **Out-of-tree binaries:** `D:\tools\builds\bounds033\` (0 `.exe` files in repository)
- **Priority hygiene:** Both C++ binaries call `SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)` on startup; both Python scripts call `ctypes.windll.kernel32.SetPriorityClass(..., 0x00004000)`; all runs strictly 1 thread.

```powershell
# 1. Compile out-of-tree binaries (0 warnings)
New-Item -ItemType Directory -Force D:\tools\builds\bounds033 | Out-Null
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++17 -Wall -Wextra -static `
  experiments\033-local-bonf2-bound\bounds_counter.cpp `
  -o D:\tools\builds\bounds033\bounds_counter.exe
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++17 -Wall -Wextra -static `
  experiments\033-local-bonf2-bound\mc_and_legal_audit.cpp `
  -o D:\tools\builds\bounds033\mc_and_legal_audit.exe

# 2. Unit tests: u256 arithmetic, 16/16 brute-force small boards, 36/36 TableV5 vs Python int
D:\tools\builds\bounds033\bounds_counter.exe --test-u256
D:\tools\venv\Scripts\python.exe -I experiments\033-local-bonf2-bound\verify_unit.py |
  Out-File -Encoding utf8 experiments\033-local-bonf2-bound\verify_unit_output.txt

# 3. Task 1 exact runs (all 32 subcases, 18 cases, 64 case000 s_k squares, head & cpr)
D:\tools\builds\bounds033\bounds_counter.exe --mode bc    --tables head --no-sk --out-head experiments\033-local-bonf2-bound\out_bc_head.txt
D:\tools\builds\bounds033\bounds_counter.exe --mode bc    --tables cpr  --no-sk --out-cpr  experiments\033-local-bonf2-bound\out_bc_cpr.txt
D:\tools\builds\bounds033\bounds_counter.exe --mode adjk  --tables both --out-head experiments\033-local-bonf2-bound\out_adjk_head.txt --out-cpr experiments\033-local-bonf2-bound\out_adjk_cpr.txt
D:\tools\builds\bounds033\bounds_counter.exe --mode local --tables both --out-head experiments\033-local-bonf2-bound\out_local_head.txt --out-cpr experiments\033-local-bonf2-bound\out_local_cpr.txt

# 4. Task 2 exact Bonferroni-2 run (case 000, head == cpr) + direct mirror spot-checks
D:\tools\builds\bounds033\bounds_counter.exe --mode bonf2 --tables head --scope case000 --lr-sym > experiments\033-local-bonf2-bound\out_bonf2_case000.txt
D:\tools\builds\bounds033\bounds_counter.exe --single-sq - - 0 -1 -1 h1 bonf2 head >  experiments\033-local-bonf2-bound\out_bonf2_mirror_check.txt
D:\tools\builds\bounds033\bounds_counter.exe --single-sq - - 0 -1 -1 e4 bonf2 head >> experiments\033-local-bonf2-bound\out_bonf2_mirror_check.txt

# 5. Exact integer reconciliation + combined bound report
D:\tools\venv\Scripts\python.exe -I experiments\033-local-bonf2-bound\combine_and_report.py > experiments\033-local-bonf2-bound\combine_output.txt

# 6. 1M Monte Carlo validation + 116,173 (+100,000) zero-false-exclusion legal audit
D:\tools\builds\bounds033\mc_and_legal_audit.exe > experiments\033-local-bonf2-bound\mc_and_legal_audit_output.txt
```

---

## 7. File Inventory & SHA-256 Checksums

All files reside in `experiments/033-local-bonf2-bound/` (UTF-8, zero `.exe` binaries):

| File | Bytes | SHA-256 | Role |
|---|---:|---|---|
| `bounds_counter.cpp` | `99,812` | `9fe3e9a2e31956809ff465b8cc9e1f556edd37673d4703f106881619346e10de` | Exact 256-bit C++ counter (Tasks 1 & 2, `bc`/`adjk`/`local`/`bonf2`) |
| `mc_and_legal_audit.cpp` | `18,597` | `9013d699a4152c85443a44ca5dfad4563f7384e45f6b6601b8d12618b27dbddf` | 1M Tromp MC validator & 216,173-position legal audit |
| `verify_unit.py` | `14,890` | `f01f505fd256514be97d8e596dbebeef9d1db91c90185eb3696de1dd7c586d8c` | 16 brute-force small-board tests + 36 `TableV5` vs Python `int` tests |
| `combine_and_report.py` | `8,673` | `7f0c85060611b393e33e275e242812e579667f9c5b5a0c4258fc7aff31c6da6e` | Exact C16/Task 1/Task 2 reconciliation & combined bound combiner |
| `soundness_proof.md` | `44,251` | `0f1b479df183a8fe9838231abebcf8bd7f6dc2beecf748506b670c4aa092430e` | Formal mathematical soundness proof (Theorems 3.1, 4.3, 4.4) |
| `out_bc_head.txt` | `3,102` | `32970223a57eeafa9414fdb8f997cbd3239c7bc5bcfdb6d8b61348c90f641244` | Task 1 baseline `bc` (`head`, exact C16 reproduction) |
| `out_bc_cpr.txt` | `3,101` | `9cae6dad214f545334d8f573354458c4c0d262bad5ea8f4f479d4a98de50a1de` | Task 1 baseline `bc` (`cpr`, exact C16 reproduction) |
| `out_adjk_head.txt` | `7,682` | `33d436f4986ffcb4ec1cf68d66e0a586d74eb553c039be5e998bb163c97d44b5` | Task 1 milestone `adjk` (`head`, all 32 subcases + 64 `case000` $s_k$) |
| `out_adjk_cpr.txt` | `7,681` | `1fadaec21a2b3bb345089c7c327aa42e9287e3c449851797657253b0bb108db4` | Task 1 milestone `adjk` (`cpr`, all 32 subcases + 64 `case000` $s_k$) |
| `out_local_head.txt` | `7,656` | `0ce9f887d04186f84620c30cb2f41eafeace5d0bfcecfdb88eeaebea63fb3607` | Task 1 main `local` (`head`, all 32 subcases + 64 `case000` $s_k$) |
| `out_local_cpr.txt` | `7,655` | `11ed3076cc952c60de5401485e77f4e92a46000f49f7877687e878de51d9866b` | Task 1 main `local` (`cpr`, all 32 subcases + 64 `case000` $s_k$) |
| `out_bonf2_case000.txt` | `13,615` | `2eb9e236710d53315a8122f61f8473f404e2b176fd911eeaf5cbb5101130d790` | Task 2 exact `bonf2` (`case 000`, all 64 $s_k$ `U, S1, S2, B2`) |
| `out_bonf2_mirror_check.txt` | `452` | `876e417262639082f79cf01d6e206a4f950b36971412d2d1e8b94c55a6f4d33c` | Direct non-mirrored `h1 == a1` and `e4 == d4` Task 2 spot-checks |
| `verify_unit_output.txt` | `2,222` | `728cdb86ca8d9d2d1a9b8f05f5c01c55e2960874a0f22a64c1edfcf4ebc82aa4` | Saved output of `verify_unit.py` (`16/16` + `36/36` PASS) |
| `combine_output.txt` | `2,160` | `4d752e29e0e5e6281aea456869cb2d88fa2e51ab73293bc40f0129aa979cb8d0` | Saved output of `combine_and_report.py` (all reconciliations PASS) |
| `mc_and_legal_audit_output.txt` | `2,539` | `0ac954b52284f7b81cb07150e538f9022c575f6b58b973680c5e1b27677aa3ff` | Saved output of 1M MC check & 216,173 legal audit (`0` failures) |
| `README.md` | — | *(this file)* | Complete summary, tables, reproduction commands, and manifest |
