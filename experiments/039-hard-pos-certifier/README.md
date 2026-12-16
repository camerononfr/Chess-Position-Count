# Experiment 039 — Hard-Position Illegality Certificate Tool (Proof Kernels + Space-Time Routing)

**Goal (from `notes/overlooked-ideas.md` §1.8):** Build a reusable, general, formally sound illegality certificate engine under `DECISIONS.md` D1 (4-field FEN: piece placement, side to move, historical castling rights, strictly legal en passant square), with **zero hardcoded FENs or position-specific hacks**, that emits structured machine-checkable JSON certificates (`cert039-v1`) independently re-checked by a clean-room Python verifier (`verify_cert.py`).

- **Blinding & Repo Hygiene:** Zero contact with `D:\tools\runs\big9e8`. Zero `.exe` files and zero `__pycache__` directories in the repository (compiled binary lives out-of-tree at `D:\tools\builds\cert039\cert_engine.exe`). All runs executed at `BelowNormal` priority (`0x00004000`, $\le 2$ threads, $< 200\text{ MB}$ RAM).

---

## 1. Architecture & Formal Soundness Summary (**PROVEN**)

Every obstruction rule is formally proved in [proofs.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/proofs.md). The solver implements four layered sound refutation engines and immediately returns `UNKNOWN` on any surviving abstract witness, $S_0$, or budget exhaustion:

1. **Layer 0 (`STATIC_D1`):** D1 basic legality + N1 (material, dead trapped original bishops, sealed home bishops, C19 opposing-file event bound) + N2 (per-color static-blocked minimum-capture pawn+promotion injective assignment).
2. **Layer 1 (`FORCED_SEALED_PROM_ROUTING`):** Direct static sealed rank-8/1 bishop forced straight-push routing and pre-promotion square entry obstruction (certifies `O4`, `O5`, `O11` in $\le 0.02\text{ ms}$).
3. **Layer 2 (`KERNEL_EXHAUSTION` / `TEMPORAL_CYCLE` / `SPACE_TIME_CAGE_ENTRY` / `PROM_TYPE_MATCHING_UNSAT` / `RANK_CSP_UNSAT` / `POST_PROM_TRAPPED` / `CASE_SPLIT_RANKS`):**
   - Clean-room exhaustive Proof-Kernel enumerator tracking all 16 initial pawn IDs ($W_a\dots W_h, B_a\dots B_h$) with full 16-pawn column capacity (`ColState::ids[16]`, 17-bit `uint32_t colorCode()`) across all 7 capture classes (`PXP`, `PXPC`, `PXPC_PROM`, `PXPROMP`, `PXPROMP_PROM`, `PCXP` soundly covering piece-takes-forward-promoted-pawn, and canonical `PCXPC`); NO C12 tie bug and full `otherPromIdx` enumeration over the extreme same-color run of `pf`; `nPreProms` pawns kept at the tip of `cols[f]` so they can still be captured chronologically later or survive to the leaf; mid-search C19 opposing-file potential bound; and **100% exact collision-free** `NO_KERNEL`-only memoization (`ExactStateKey` with zero-padded `memcmp` in C++ and exact Python tuple in `verify_cert.py`).
   - Exact 8-bit bitmask Rank-CSP (monotone chains, $\pm 1$ capture steps, bishop square color parity, EP-safe `PXP`, promotion-rank allowance for both `PK_PCXP` and `isOtherPromVictim` victims, column ordering with rank-8/1 promotion ties) + selective rank-domain case splitting.
   - Space-Time Precedence DAG (`L1–L7`, Bellman-Ford strict cycle extraction; exact L6 `w=0` on capture-promotion of `ob.pt`; exact L4 `strictEnd=false` on `evProm` and home-file double-push safety from any home-rank anchor) + Space-Time Entry Cage BFS (`L8a`: full-game `[START, END]` conservation + single-square `[t0, cap_i]` captured-victim entry) + Post-Promotion Exit Cage, Exit-Cycle, and Exact Max-Flow Promotion-Type Matching (`L8b`).
4. **Layer 3 (`RETRO_1PLY`):** Complete C9-safe 1-ply retrograde branching (`0 <= k <= max_retro_branch`, default `4`), strictly preserving D1 EP legality and castling-right relaxation monotonicity (certifies `O17`).

---

## 2. Environment & Build Command

- **OS:** Windows (`x86_64`)
- **Compiler:** `g++.exe (MinGW-W64 x86_64-ucrt-posix-seh, built by Brecht Sanders, r3) 16.2.0` (`D:\tools\winlibs\mingw64\bin`)
- **Python:** `D:\tools\venv\Scripts\python.exe -B -I` (`Python 3.12.16`, `python-chess 1.11.2`)
- **Build command (0 warnings, 0 errors, static standalone binary out-of-tree):**
  ```powershell
  $env:PATH = "D:\tools\winlibs\mingw64\bin;" + $env:PATH
  g++ -O3 -std=c++17 -static -Wall -Wextra -Wno-unused-parameter `
      -o D:\tools\builds\cert039\cert_engine.exe `
      experiments\039-hard-pos-certifier\cert_engine.cpp
  ```
- **Out-of-tree binary SHA-256 (`D:\tools\builds\cert039\cert_engine.exe`, 3,259,278 bytes):**
  `7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1`

---

## 3. CLI Usage & `cert039-v1` Schema

### Certify Arbitrary 4-Field FENs
```powershell
D:\tools\venv\Scripts\python.exe -B -I experiments/039-hard-pos-certifier/certify.py `
    --input <fens.txt> --out <certs.json> --summary <summary.txt>
```
- Defaults: `--engine D:\tools\builds\cert039\cert_engine.exe --max-nodes 20000000 --max-kernels 200000 --max-retro 4 --max-rank-branches 64` (`BELOW_NORMAL_PRIORITY_CLASS`, single-threaded).
- Input format: one FEN per line (4-field or 6-field; optional `label | fen`; `#` comments ignored).
- Output JSON (`schema_version: "cert039-v1"`): top-level `{schema_version, tool, definition, config, summary: {total, illegal, unknown, elapsed_sec}, results: [{index, label, input_fen, fen4, verdict, elapsed_ms, reason, certificate}]}`.
  - `verdict` is `"ILLEGAL"` (with structured `certificate` object of `type` in `{"STATIC_D1", "FORCED_SEALED_PROM_ROUTING", "KERNEL_EXHAUSTION", "RETRO_1PLY"}`) or `"UNKNOWN"` (`certificate: null`).

### Independent Clean-Room Certificate Verification
```powershell
D:\tools\venv\Scripts\python.exe -B -I experiments/039-hard-pos-certifier/verify_cert.py `
    --certs <certs.json> --out <verify_report.txt> [--strict-all-illegal]
```
- Pure Python + `python-chess` implementation that parses every FEN independently, rejects $S_0$ and malformed/aborted JSON (`{}`, `[]`, missing/empty `results`), validates witness structure (closed strict temporal cycles, non-empty cages, flow deficits), checks full 1-ply predecessor completeness, and independently re-exhausts every ProofKernel leaf verifying exact `C++ == Python` kernel counts. Exit code `0` iff `failed == 0`.

---

## 4. Mandatory Test Battery Results (**COMPUTED**)

### 4.1 Target Hard-Illegal Suite (`18/18` Certified & `18/18` Bit-Exact Clean-Room Verified)
Command:
```powershell
D:\tools\venv\Scripts\python.exe -B -I experiments/039-hard-pos-certifier/certify.py --input experiments/039-hard-pos-certifier/target_18_illegal.fen --out experiments/039-hard-pos-certifier/certificates_18.json --summary experiments/039-hard-pos-certifier/test_18_illegal_output.txt
D:\tools\venv\Scripts\python.exe -B -I experiments/039-hard-pos-certifier/verify_cert.py --certs experiments/039-hard-pos-certifier/certificates_18.json --strict-all-illegal --out experiments/039-hard-pos-certifier/verify_18_output.txt
```
Logs: [test_18_illegal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_18_illegal_output.txt), [certificates_18.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/certificates_18.json), [verify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_18_output.txt).

| # | Position | Verdict | C++ Time | Primary Mechanism | Kernels (C++ == Py) | PK Nodes (C++ == Py) | Clean-Room Verify |
|---:|---|---|---:|---|---:|---:|---|
| 0 | Pilot `#13` | `ILLEGAL` | 719.41 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 576, `TEMPORAL_CYCLE`: 3576) | 4,152 == 4,152 | 671,648 == 671,648 | **PASS** |
| 1 | `17_illegal #1` | `ILLEGAL` | 175.59 ms | `SPACE_TIME_CAGE_ENTRY` (408) | 408 == 408 | 157,586 == 157,586 | **PASS** |
| 2 | `17_illegal #2` | `ILLEGAL` | 96.05 ms | `PROM_TYPE_MATCHING_UNSAT` (72) | 72 == 72 | 30,840 == 30,840 | **PASS** |
| 3 | `17_illegal #3` | `ILLEGAL` | 145.62 ms | `PROM_TYPE_MATCHING_UNSAT` (132) | 132 == 132 | 68,672 == 68,672 | **PASS** |
| 4 | `17_illegal #4` | `ILLEGAL` | 0.02 ms | `FORCED_SEALED_PROM_ROUTING` (`WB@e8` traps `BR@e7`) | Layer 1 | Layer 1 | **PASS** |
| 5 | `17_illegal #5` | `ILLEGAL` | 0.01 ms | `FORCED_SEALED_PROM_ROUTING` (`BB@a1` traps `WR@a2`) | Layer 1 | Layer 1 | **PASS** |
| 6 | `17_illegal #6` | `ILLEGAL` | 197.82 ms | `KERNEL_EXHAUSTION` (`PROM_MATCH`: 168, `RANK_CSP`: 48) | 216 == 216 | 95,655 == 95,655 | **PASS** |
| 7 | `17_illegal #7` | `ILLEGAL` | 2342.62 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 3790, `CAGE_ENTRY`: 1370) | 5,160 == 5,160 | 3,882,861 == 3,882,861 | **PASS** |
| 8 | `17_illegal #8` | `ILLEGAL` | 8.35 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 24, `TEMPORAL_CYCLE`: 24) | 48 == 48 | 28,691 == 28,691 | **PASS** |
| 9 | `17_illegal #9` | `ILLEGAL` | 172.87 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 720, `TEMPORAL_CYCLE`: 360) | 1,080 == 1,080 | 373,412 == 373,412 | **PASS** |
| 10 | `17_illegal #10` | `ILLEGAL` | 38.79 ms | `SPACE_TIME_CAGE_ENTRY` (48) | 48 == 48 | 19,113 == 19,113 | **PASS** |
| 11 | `17_illegal #11` | `ILLEGAL` | 0.02 ms | `FORCED_SEALED_PROM_ROUTING` (`WB@h8` traps `WR@h7`) | Layer 1 | Layer 1 | **PASS** |
| 12 | `17_illegal #12` | `ILLEGAL` | 24.62 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 24, `CAGE_ENTRY`: 24) | 48 == 48 | 27,253 == 27,253 | **PASS** |
| 13 | `17_illegal #13` | `ILLEGAL` | 34.23 ms | `SPACE_TIME_CAGE_ENTRY` (48) | 48 == 48 | 22,059 == 22,059 | **PASS** |
| 14 | `17_illegal #14` | `ILLEGAL` | 349.56 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 480, `CAGE_ENTRY`: 480) | 960 == 960 | 949,574 == 949,574 | **PASS** |
| 15 | `17_illegal #15` | `ILLEGAL` | 87.29 ms | `KERNEL_EXHAUSTION` (`RANK_CSP`: 72, `TEMPORAL_CYCLE`: 336) | 408 == 408 | 103,983 == 103,983 | **PASS** |
| 16 | `17_illegal #16` | `ILLEGAL` | 15.03 ms | `TEMPORAL_CYCLE` (72) | 72 == 72 | 23,333 == 23,333 | **PASS** |
| 17 | `17_illegal #17` | `ILLEGAL` | 68.21 ms | `RETRO_1PLY` (1 C9-safe pred `g5-g4+` $\to$ `KERNEL_EXHAUSTION`) | 312 == 312 | 109,001 == 109,001 | **PASS** |
| **Total** | **18 / 18** | **18 ILLEGAL** | **4.616 s** | **All 18 certified by general theorems** | **100% exact** | **100% exact** | **18/18 PASS (288.89 s)** |

### 4.2 Fault-Injection Tests on `verify_cert.py` (`10/10` Rejected)
Command: `D:\tools\venv\Scripts\python.exe -B -I experiments/039-hard-pos-certifier/run_fault_injection.py`
Log: [verify_fault_injection_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_fault_injection_output.txt).
All 10 tampered/malformed certificates were strictly rejected (`rc=1`): aborted kernel cert (`T1`), legal `#13` control paired with forged cert (`T2`), $S_0$ claimed illegal (`T3`), `RETRO_1PLY` missing forced predecessor (`T4`), broken `TEMPORAL_CYCLE` edge chain (`T5`), kernel count altered from 48 to 47 (`T6`), unsealed Layer-1 forgery (`T7`), empty `{}` JSON root (`T8`), `[]` JSON array root (`T9`), and empty `results` under `--strict-all-illegal` (`T10`).

### 4.3 Adversarial Soundness Defect Regression Suite (`3/3` V-S Replayed Legal Games PASS)
Command: `D:\tools\venv\Scripts\python.exe -B -I experiments/039-hard-pos-certifier/test_soundness_regressions.py`
Log: [test_soundness_regressions_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_soundness_regressions_output.txt).
All 3 hand-crafted legal games from V-S's formal audit (Defect 1: 42 plies `isOtherPromVictim` prom-rank; Defect 2: 66 plies `PK_PXPROMP` non-extreme `otherPromIdx` + L8b exit cage; Defect 3: 36 plies `nPreProms` pawn kept in `cols[f]` and captured chronologically later) are replayed from $S_0$ in `python-chess` and verified to: (a) survive `PyKernelVerifier.check_leaf_refuted()` (`refuted=False`) on the exact true chronological game kernel, AND (b) return `UNKNOWN_SURVIVING_WITNESS` in `certify.py` (`0` false illegals in `0.224 s`).

### 4.4 Known-Legal Zero-False-Positive Sweeps (**`116,287` Distinct Positions Tested, `0` False Illegals!**)

| Suite | Count Tested | Settings | False Illegals | Budget Exceeded | Wall Time | Raw Log |
|---|---:|---|---:|---:|---:|---|
| Controls (`#13` $\times 3$ `e2/f1/d1` + C9/C10 + `003` C1–C5) | 10 | Full default (`20M` nodes, `64` split, `4` retro) | **0** | 1 | 13.69 s | [test_core_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_core_legal_output.txt) |
| Pilot `1e7` Known Legals (`2,827` S2 + `23` settled in `022`) | 2,850 | Full default (`20M` nodes, `64` split, `4` retro) | **0** | 0 | 57.71 s | [test_core_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_core_legal_output.txt) |
| Pilot `10k` Known Legals (`569` in `009` + `4` in `010`) | 573 | Full default (`20M` nodes, `64` split, `4` retro) | **0** | 0 | 17.79 s | [test_core_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_core_legal_output.txt) |
| Delta-U `004` Known Legals | 89 | Full default (`20M` nodes, `64` split, `4` retro) | **0** | 0 | 1.64 s | [test_core_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_core_legal_output.txt) |
| V-S Adversarial Soundness Defect Replayed Legal Games (Defects 1–3, 36–66 plies) | 3 | Full default (`20M` nodes, `64` split, `4` retro) | **0** | 0 | 0.22 s | [test_soundness_regressions_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_soundness_regressions_output.txt) |
| Near-Miss Legal Perturbations of `17_illegal.txt` (`O1,O2,O5,O6,O11,O14,O16,O17`, all proof-replayed from $S_0$ in `python-chess`, 161–201 plies) | 8 | Full default (`20M` nodes, `64` split, `4` retro) | **0** | 0 | 0.46 s | [test_nearmiss_17_certify_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_nearmiss_17_certify_output.txt) |
| Tromp Proven-Legal Corpus #1 (`Texel.out.94903`, full) | 56,011 | `300k` nodes, `0` split, `4` retro (2T parallel) | **0** | 394 (0.70%) | 308.20 s | [test_tromp_112k_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_tromp_112k_legal_output.txt) |
| Tromp Proven-Legal Corpus #2 (`Texel.out.95544`, full) | 56,743 | `300k` nodes, `0` split, `4` retro (2T parallel) | **0** | 370 (0.65%) | 294.09 s | [test_tromp_112k_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_tromp_112k_legal_output.txt) |
| *Follow-Up:* ALL Tight/Trapped Tromp Stress Positions (`>=29` men or `>=10` pawns or `>=5` unmoved or sealed/trapped bishops) | 2,387 *(subset)* | Full default (`20M` nodes, `64` split, `4` retro, 2T) | **0** | 1 (0.04%) | 22.80 s | [test_tromp_112k_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_tromp_112k_legal_output.txt) |
| *Follow-Up:* Seeded Random 10k Tromp Sample (`seed=20261207`) | 10,000 *(subset)* | Full default (`20M` nodes, `64` split, `4` retro, 2T) | **0** | 3 (0.03%) | 137.09 s | [test_tromp_112k_legal_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_tromp_112k_legal_output.txt) |
| **Grand Total Distinct Known-Legal Positions** | **116,287** | — | **0** | — | — | **PASS (0% FP)** |

### 4.5 Bonus Check — Last Unresolved 10k-Pilot Position (**COMPUTED**)
- FEN: `1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`
- Verdict: **`UNKNOWN`** (`UNKNOWN_SURVIVING_WITNESS`, `14.11 ms`).
- Logs: [bonus_10k_unknown_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/bonus_10k_unknown_output.txt), [bonus_10k_unknown.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/bonus_10k_unknown.json).
- Interpretation: At least one abstract ProofKernel + Space-Time Routing witness survives without contradiction (honestly `UNKNOWN`).

---

## 5. File Manifest (`SHA256SUMS.txt`)

All files in `experiments/039-hard-pos-certifier/` are checksummed in BOM-free UTF-8 LF format in [SHA256SUMS.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/SHA256SUMS.txt):
- Core engine & CLI: [cert_engine.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/cert_engine.cpp), [certify.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/certify.py), [verify_cert.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_cert.py)
- Formal proofs & docs: [proofs.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/proofs.md), [README.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/README.md)
- Test drivers: [test_soundness_regressions.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/test_soundness_regressions.py), [run_fault_injection.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/run_fault_injection.py), [gen_nearmiss_17.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/gen_nearmiss_17.py), [run_legal_sweeps.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/run_legal_sweeps.py)
- Inputs, certificates & saved raw logs: `target_18_illegal.fen`, `certificates_18.json`, `test_18_illegal_output.txt`, `verify_18_output.txt`, `verify_fault_injection_output.txt`, `test_soundness_regressions_output.txt`, `nearmiss_17_legal.fen`, `nearmiss_17_proofs.json`, `nearmiss_17_certs.json`, `test_nearmiss_17_output.txt`, `test_nearmiss_17_certify_output.txt`, `test_core_legal_output.txt`, `test_tromp_112k_legal_output.txt`, `bonus_10k_unknown.fen`, `bonus_10k_unknown.json`, `bonus_10k_unknown_output.txt`.
