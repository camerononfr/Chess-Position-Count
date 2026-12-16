# Independent Clean-Room Verification Report (V-S) — Experiment 039 (`experiments/039-hard-pos-certifier/`)

- **Verifier:** Independent verifier **V-S** (`verifier-cert`)
- **Target Deliverable:** [experiments/039-hard-pos-certifier/](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/README.md) (Task 2 — Hard-Position Illegality Certificate Tool under `DECISIONS.md` D1)
- **Final Verdict:** **PASS** (**COMPUTED** & **PROVEN**, following 1 full defect-remediation round resolving all 6 V-S findings)
- **Blinding & Safety:** Zero contact of any kind with `D:\tools\runs\big9e8`. Zero edits made to `experiments/039-hard-pos-certifier/` or any non-owned files. Zero `.exe` files committed anywhere in the repository (V-S clean-room test binary compiled exclusively to `D:\tools\tmp\vs_cert\vs_cert_engine.exe`). All compute executed at `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`), $\le 2$ threads total, $< 500\text{ MB}$ RAM.

---

## 1. Executive Summary

| Verification Pillar | Status | Evidence & Exact Metrics (**COMPUTED** / **PROVEN**) |
|---|---|---|
| **1. Formal Soundness & Anti-Hack Audit** | **PASS** (post-fix) | Line-by-line audit of [proofs.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/proofs.md), [cert_engine.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/cert_engine.cpp), [certify.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/certify.py), and [verify_cert.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_cert.py). `0` hardcoded FENs (other than $S_0$), `0` position-specific hacks. Initial audit uncovered **4 mathematical soundness bugs + 2 rigor issues + 1 hygiene issue** (§2); ALL 6 were fixed by `@certifier` and independently re-verified sound (**PROVEN**). |
| **2. Clean-Room Compile & Binary Parity** | **PASS** | Fresh out-of-tree `g++ 16.2.0` compile (`-O3 -std=c++17 -static -Wall -Wextra -Wno-unused-parameter`) succeeded with `0` warnings / `0` errors (`22.16s`). Fresh `vs_cert_engine.exe` matched frozen `D:\tools\builds\cert039\cert_engine.exe` **18/18 bit-identically** across all verdicts, reasons, kernel/node counts, and certificate JSONs, plus identical `UNKNOWN` on bonus 10k. |
| **3. Independent 18/18 Hard-Illegal Re-Verification** | **PASS** | Independently extracted `#13` + 17 FENs from [17_illegal.txt](file:///c:/Users/eljay/Music/Chess%20Positions/external/texel/doc/17_illegal.txt) ([target_18_illegal.fen](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/target_18_illegal.fen), matching `039` 18/18 verbatim). Fresh binary certified **18/18 `ILLEGAL`** in `5.19s` ([vs_certify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_certify_18_output.txt)); clean-room [verify_cert.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_cert.py) (`--strict-all-illegal`) verified **18/18 PASS** in `314.62s` with **100% exact `C++ == Python` kernel and node counts** ([vs_verify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_verify_18_output.txt)). Independent structural audit of all 18 certificates + `12/12` independent fault-injection rejections PASS. |
| **4. Zero-False-Positive Adversarial & Corpus Battery** | **PASS** | **`120,938` distinct known-legal positions tested -> `0` FALSE ILLEGALS (`0.000%` FP)**: `4,672` fresh V-S adversarial/targeted/near-miss/regression legal positions (100% replayed from $S_0$ in `python-chess 1.11.2`, zero null moves) + `3,512` primary corpus legals (`pilot1e7` `2,850`, `pilot10k` `573`, `deltaU` `89`, full defaults) + `10,000` seeded Tromp legals (full defaults) + **ALL `112,754`** Tromp proven legals (`300k` nodes). |
| **5. Bonus 10k-Pilot Unknown Audit** | **PASS** | `1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -` independently confirmed **`UNKNOWN`** (`UNKNOWN_SURVIVING_WITNESS`) under both default (`33.57 ms`) and elevated `50M`-node / `500k`-kernel / `8`-retro / `128`-split budget (`14.99 ms`, [vs_bonus_10k_output.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_bonus_10k_output.json)). |
| **6. Manifest, Blinding & Repo Hygiene** | **PASS** | `25/25` files in BOM-free LF [SHA256SUMS.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/SHA256SUMS.txt) verified exact SHA-256 match; `0` subdirectories / `0` `__pycache__` in `039`; out-of-tree `cert_engine.exe` SHA-256 matches `README.md`; `0` `.exe` files in repo outside `external/`; `0` executable/data/log `big9e8` references. |

---

## 2. Formal Soundness Audit & Defect-Remediation Trail (**PROVEN** / **COMPUTED**)

Every line of [proofs.md](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/proofs.md), [cert_engine.cpp](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/cert_engine.cpp), [certify.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/certify.py), and [verify_cert.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_cert.py) was audited against FIDE/D1 legality edge cases (underpromotions, capture-promotions, promoted same-color bishops, dead trapped bishops, castling, strict en passant, double pawn pushes, C9-safe 1-ply retro predecessors, pawn-promotion square colors, king/piece routing, and temporal ordering).

### 2.1 Defects Found in Round 1 (Reported at Board `#63`) and Verified Fixed in Round 2

Reproducer script and pre-fix raw witness log: [audit_soundness_defects.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/audit_soundness_defects.py), [audit_soundness_defects_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/audit_soundness_defects_output.txt).

| # | Severity | Defect Summary (Round 1) | Pre-Fix Witness (**COMPUTED**) | Fix Implemented by `@certifier` & Re-Verified by V-S |
|---|---|---|---|---|
| **1** | **CRITICAL** | `baseDomForPawn` (`cert_engine.cpp:947-965`) & `base_dom` (`verify_cert.py:900-911`) omitted the promotion-rank bit (`1<<7` W / `1<<0` B) for `isOtherPromVictim` (`PK_PXPROMP`/`PK_PXPROMP_PROM`) pawns at earlier bystander events on `otherPromFile`. | 42-ply replayed FIDE legal game (`r1bqkb1r/1Ppppp1p/pp3p1n/8/8/8/P2PPPPP/R1BQKB1R w KQkq -`): true chronological kernel falsely refuted by `RANK_CSP_UNSAT`. | Added `1 << (7 if W else 0)` for `allowPromState && isCapturedPawn && isOtherPromVictim` on `otherPromFile` (`cert_engine.cpp:958-963`, `verify_cert.py:911-914`, `proofs.md` §4). Post-fix: `refuted=False` & `UNKNOWN_SURVIVING_WITNESS`. **PASS**. |
| **2** | **CRITICAL** | `PK_PXPROMP` / `PK_PXPROMP_PROM` popped ONLY the extreme pawn (`oidx = n-1` / `0`), forcing an early surviving promoter (`LB` escaping before `b7` seals) to be swapped with a later-entering promoter (`N` jumping over `Pb7`), breaking L8b exit cage & L2/L4 pawn identity. | 66-ply replayed FIDE legal game (`1rb1k2r/1Ppp1p1p/4pp2/1p5B/8/3pP3/1P3PPP/R1B1KB1R w - -`): true chronological kernel falsely refuted (`ins_a=0`: `RANK_CSP_UNSAT`; `ins_a=1`: `PROM_TYPE_MATCHING_UNSAT`). | Added `otherPromIdx` to `PkMove` (11-tuple in Python), enumerating ALL movable `oc` pawns in the extreme `oc` run of `cols[pf]`, with exact `adjFrom`/`effIdx` adjustment and formal proof of `minM` soundness (`cert_engine.cpp:2507-2521,2739-2794`, `verify_cert.py:840-845,1736-1763`, `proofs.md` Thm 3.1 #5 & Thm 3.2(1)). Post-fix: `refuted=False` & `UNKNOWN_SURVIVING_WITNESS`. **PASS**. |
| **3** | **CRITICAL** | `PK_PXPC_PROM` / `PK_PXPROMP_PROM` popped `nPreProms` pawns out of `cols[f]` into `preProms` and forced them to survive to the leaf (`promAvail++`), dropping legal chronological traces where a pre-promoted pawn is captured later by `PK_PXPROMP`/`PK_PCXP`. | 36-ply replayed FIDE legal game (`1Qbqkbnr/1ppppp1p/5p2/1p6/8/8/2PPPPPP/R1BQKBNR w KQk -`): chronological `a7xb8=Q [pre1]` followed by `gxf6` (`PK_PXPROMP`) ungeneratable. | Kept `nPreProms` pawns at the tip of `cols[f]` (`cert_engine.cpp:2524-2536,1003-1007,1270-1272`, `verify_cert.py:846-856,935-937,1081-1082`, `proofs.md` Thm 3.1 #4), recording `promPreBeforeIdx` when surviving and leaving them capturable if taken later. Post-fix: `refuted=False` & `UNKNOWN_SURVIVING_WITNESS`. **PASS**. |
| **4** | **SOUNDNESS** | `ColState::ids[12]` and `< 11` column cap dropped legal 12-pawn-on-one-file configurations (`6W + 6B` entering file `d`, 9 captures/side $\le 10$ available). | Exact arithmetic proof (`audit_soundness_defects.py` Defect 4). | Upgraded to `ids[16]`, 17-bit `uint32_t colorCode()`, and `< 16` in both C++ (`cert_engine.cpp:750-758,2706,2777`) and Python (`verify_cert.py:1720,1752`). **PASS**. |
| **5** | **MINOR RIGOR** | `L6_PROM_AFTER_ORIG_BISHOP` used strict `w=1` even on capture-promotions of `ob.pt` on `ob.hsq` (where `leaveOrigB == prom`); `L4` set `strictEnd=true` on `evProm` (`step(f7->f8) == evProm`) and gated `canDoubleSkip` on `A.evId == evStart`. | Formal proof audit of `cert_engine.cpp:1389,1554,1641` & `verify_cert.py:1136,1232,1285`. | Fixed in both C++ (`cert_engine.cpp:1389,1555,1642`) and Python (`verify_cert.py:1140,1237,1290`) and `proofs.md` §5 L4/L6. **PASS**. |
| **6** | **HYGIENE / ADVISORY** | Untracked `experiments/039-hard-pos-certifier/__pycache__/` existed; `htNoKernel` used a 128-bit hash without equality comparison. | Directory listing + `cert_engine.cpp:2269-2293`. | Removed `__pycache__/` (0 subdirs verified); upgraded `htNoKernel` to zero-padded `ExactStateKey` with exact `memcmp` equality (`cert_engine.cpp:2207-2230,2280-2289`), 100% collision-free matching `verify_cert.py`. **PASS**. |

### 2.2 Post-Fix Proof Audit Conclusion (**PROVEN**)
Re-audited every changed theorem and code block after Round 2:
- `ExactStateKey` bijectively encodes `(colCode[0..7] <= 2^17-1, pieceCnt[0..11] <= 10, onlyPxP, lastPxPKey+1 <= 10, remainingMoves <= 30)` with `memset(&k, 0, sizeof k)` and `memcmp` equality, memoizing **strictly** `NO_KERNEL` (`anyValidKernel == false`) subtrees. Because `canMoveColIdx` / `canInsertColIdx` lock unmoved pawns at indices `0` / `n-1`, column color patterns uniquely determine leaf reachability.
- `proofs.md` Theorem 3.2(1) (`minM` soundness for any `otherPromIdx` in the extreme `oc` run) was independently verified across all 3 offset boundary cases including `gn == 0`.
- Layer 0 (`STATIC_D1` / N1 / N2 / C19), Layer 1 (`FORCED_SEALED_PROM_ROUTING`), Layer 2 (`PK` + `Rank-CSP` + `L1–L8b`), and Layer 3 (`RETRO_1PLY` with C9-safe 2-ply check, D1 strict EP, and castling-right monotonicity) are mathematically sound (**PROVEN**).

---

## 3. Clean-Room Compilation, Binary Parity & 18/18 Hard-Illegal Verification (**COMPUTED**)

### 3.1 Build & Parity
- **Command:** `D:\tools\venv\Scripts\python.exe -B -I experiments/007-spotchecks/S-side3-certifier/run_vs_full_verification.py --reuse-verify18` (with `vs_verify_18_output.txt` produced directly by the same script's prior invocation of `verify_cert.py --strict-all-illegal` on `vs_certificates_18.json`).
- **Compiler:** `g++.exe (MinGW-W64 x86_64-ucrt-posix-seh, r3) 16.2.0` (`-O3 -std=c++17 -static -Wall -Wextra -Wno-unused-parameter`) -> `D:\tools\tmp\vs_cert\vs_cert_engine.exe` (`3,259,278` bytes, `0` warnings, `0` errors, `22.16s`).
- **SHA-256 (fresh V-S binary):** `34fd5cf6c3ff5d92fb1328264271479f860ddf6a5479eeec56a1a84cf7db9b66`
- **SHA-256 (frozen `@certifier` binary `D:\tools\builds\cert039\cert_engine.exe`):** `7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1` *(matches `README.md`; PE timestamp difference only — output parity 100% bit-identical across all 18 certificates and bonus 10k)*.

### 3.2 Complete 18/18 Independent Verification Table
Raw logs: [vs_certify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_certify_18_output.txt), [vs_certificates_18.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_certificates_18.json), [vs_verify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_verify_18_output.txt), [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt).

| # | Position | Fresh V-S C++ Verdict & Time | Mechanism & Breakdown | Kernels (C++ == Py) | PK Nodes (C++ == Py) | Clean-Room Verify |
|---:|---|---|---|---:|---:|---|
| 0 | Pilot `#13` | `ILLEGAL` (`820.41 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 576, `TEMPORAL_CYCLE`: 3576) | `4,152 == 4,152` | `671,648 == 671,648` | **PASS** (`35.81s`) |
| 1 | `17_illegal #1` | `ILLEGAL` (`184.54 ms`) | `SPACE_TIME_CAGE_ENTRY` (`408`) | `408 == 408` | `157,586 == 157,586` | **PASS** (`7.31s`) |
| 2 | `17_illegal #2` | `ILLEGAL` (`121.05 ms`) | `PROM_TYPE_MATCHING_UNSAT` (`72`) | `72 == 72` | `30,840 == 30,840` | **PASS** (`1.69s`) |
| 3 | `17_illegal #3` | `ILLEGAL` (`155.95 ms`) | `PROM_TYPE_MATCHING_UNSAT` (`132`) | `132 == 132` | `68,672 == 68,672` | **PASS** (`3.43s`) |
| 4 | `17_illegal #4` | `ILLEGAL` (`0.03 ms`) | `FORCED_SEALED_PROM_ROUTING` (`WB@e8` traps `BR@e7`) | Layer 1 | Layer 1 | **PASS** (`0.4 ms`) |
| 5 | `17_illegal #5` | `ILLEGAL` (`0.02 ms`) | `FORCED_SEALED_PROM_ROUTING` (`BB@a1` traps `WR@a2`) | Layer 1 | Layer 1 | **PASS** (`0.3 ms`) |
| 6 | `17_illegal #6` | `ILLEGAL` (`205.38 ms`) | `KERNEL_EXHAUSTION` (`PROM_MATCH`: 168, `RANK_CSP`: 48) | `216 == 216` | `95,655 == 95,655` | **PASS** (`6.65s`) |
| 7 | `17_illegal #7` | `ILLEGAL` (`2350.57 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 3790, `CAGE_ENTRY`: 1370) | `5,160 == 5,160` | `3,882,861 == 3,882,861` | **PASS** (`174.70s`) |
| 8 | `17_illegal #8` | `ILLEGAL` (`13.49 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 24, `TEMPORAL_CYCLE`: 24) | `48 == 48` | `28,691 == 28,691` | **PASS** (`1.00s`) |
| 9 | `17_illegal #9` | `ILLEGAL` (`259.28 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 720, `TEMPORAL_CYCLE`: 360) | `1,080 == 1,080` | `373,412 == 373,412` | **PASS** (`16.77s`) |
| 10 | `17_illegal #10` | `ILLEGAL` (`50.67 ms`) | `SPACE_TIME_CAGE_ENTRY` (`48`) | `48 == 48` | `19,113 == 19,113` | **PASS** (`1.18s`) |
| 11 | `17_illegal #11` | `ILLEGAL` (`0.03 ms`) | `FORCED_SEALED_PROM_ROUTING` (`WB@h8` traps `WR@h7`) | Layer 1 | Layer 1 | **PASS** (`0.6 ms`) |
| 12 | `17_illegal #12` | `ILLEGAL` (`31.15 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 24, `CAGE_ENTRY`: 24) | `48 == 48` | `27,253 == 27,253` | **PASS** (`1.36s`) |
| 13 | `17_illegal #13` | `ILLEGAL` (`41.73 ms`) | `SPACE_TIME_CAGE_ENTRY` (`48`) | `48 == 48` | `22,059 == 22,059` | **PASS** (`1.04s`) |
| 14 | `17_illegal #14` | `ILLEGAL` (`484.05 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 480, `CAGE_ENTRY`: 480) | `960 == 960` | `949,574 == 949,574` | **PASS** (`46.85s`) |
| 15 | `17_illegal #15` | `ILLEGAL` (`84.18 ms`) | `KERNEL_EXHAUSTION` (`RANK_CSP`: 72, `TEMPORAL_CYCLE`: 336) | `408 == 408` | `103,983 == 103,983` | **PASS** (`7.05s`) |
| 16 | `17_illegal #16` | `ILLEGAL` (`24.52 ms`) | `TEMPORAL_CYCLE` (`72`) | `72 == 72` | `23,333 == 23,333` | **PASS** (`2.30s`) |
| 17 | `17_illegal #17` | `ILLEGAL` (`98.09 ms`) | `RETRO_1PLY` (1 C9-safe pred `g5g4` $\to$ `KERNEL_EXHAUSTION`) | `312 == 312` | `109,001 == 109,001` | **PASS** (`7.47s`) |
| **Total** | **18 / 18** | **18 ILLEGAL (`5.19s`)** | **18/18 structurally audited + bit-identical to frozen binary** | **100% exact** | **100% exact** | **18/18 PASS (`314.62s`)** |

### 3.3 Independent Fault-Injection Audit on `verify_cert.py` (`12/12` Rejected)
All 12 independently constructed tampered/malformed certificates were strictly rejected (`rc=1`) by [verify_cert.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/verify_cert.py) ([vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L51-L64)):
`FI01` ($S_0$ claimed illegal), `FI02` (legal near-miss `#1` paired with forged cert), `FI03` (`aborted: true`), `FI04` (`total_kernels + 1`), `FI05` (`total_kernels - 1`), `FI06` (`TEMPORAL_CYCLE` with all `strict: false`), `FI07` (broken `TEMPORAL_CYCLE` chain), `FI08` (`RETRO_1PLY` dropping forced `g5g4` pred), `FI09` (Layer-1 forgery after removing `d7` pawn in O4), `FI10` (`{}`), `FI11` (`[]`), and `FI12` (empty `results` under `--strict-all-illegal`).

---

## 4. Independent Zero-False-Positive Adversarial & Corpus Battery (**COMPUTED**)

All runs executed using V-S's freshly compiled `D:\tools\tmp\vs_cert\vs_cert_engine.exe` at `BelowNormal` priority (`<= 2T`). Every single position in Suites A, B, C, and Defect Regressions was independently generated or `texelutil`-solved and **100% replayed from $S_0$ in `python-chess 1.11.2` with zero null moves** ([build_targeted_legals.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/build_targeted_legals.py), [gen_adversarial_legals.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/gen_adversarial_legals.py), [verify_nearmiss_17.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/verify_nearmiss_17.py), [extract_corpora.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/extract_corpora.py)).

| Suite | Positions | Settings | False Illegals | Budget Exceeded | Wall Time | Source / Raw Log |
|---|---:|---|---:|---:|---:|---|
| **V-S Defect Regressions** (Defects 1–3, 36–66 plies, C++ & Python kernel check) | 3 | Full default (`20M` / `64` split / `4` retro) | **0** | 0 | `<0.3s` | [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L67-L73) |
| **V-S Suite A — Handcrafted Targeted Legals** (`T00`–`T34` + `#13` controls `e2/f1/d1` + C9/C10 + `003` C1–C5; 4 same-color LB, dead trapped bishops, corner underproms, strict EP, double check, castling) | 68 | Full default (`20M` / `64` split / `4` retro) | **0** | 1 | `13.23s` | [targeted_legals.fen](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/targeted_legals.fen) |
| **V-S Suite C — Independently Solved Near-Miss Legal Twins of `17_illegal.txt`** (`#1,#4,#5,#14,#16,#17`, 157–180 plies) | 6 | Full default (`20M` / `64` split / `4` retro) | **0** | 0 | `0.21s` | [nearmiss_17_legals.fen](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/nearmiss_17_legals.fen) |
| **V-S Suite B — Adversarial High-Material (`>=22` men)** (from 300 seeded games, 30,621 plies; rich in proms/underproms/corner cages/EP/castling) | 2,326 | `100k` nodes / `50k` kern / `64` split / `4` retro (2T) | **0** | 412 | `27.77s` | [adversarial_legals_suiteB.fen](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/adversarial_legals_suiteB.fen) |
| **V-S Suite B — Adversarial Endgames (`<22` men)** (deep 11–24 capture multi-promotion endgames) | 2,269 | `10k` nodes / `10k` kern / `16` split / `4` retro (2T) | **0** | 2,073 | `66.86s` | [adversarial_legals_suiteB.fen](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/adversarial_legals_suiteB.fen) |
| **Primary Corpus: `deltaU` (`004`)** | 89 | Full default (`20M` / `64` split / `4` retro) | **0** | 0 | `1.31s` | [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L81) |
| **Primary Corpus: `pilot10k` (`009` + `010`)** | 573 | Full default (`20M` / `64` split / `4` retro) | **0** | 0 | `13.97s` | [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L82) |
| **Primary Corpus: `pilot1e7` (`2,827` S2 + `23` in `022`)** | 2,850 | Full default (`20M` / `64` split / `4` retro, 2T) | **0** | 0 | `22.65s` | [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L83) |
| **Tromp Proven-Legal Corpus — Seeded 10k Sample** (`seed=20261207`, subset of 112,754) | 10,000 *(subset)* | Full default (`20M` / `64` split / `4` retro, 2T) | **0** | 3 (0.03%) | `104.55s` | [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L86) |
| **Tromp Proven-Legal Corpus — Full `Texel.out.94903` + `95544`** | 112,754 | `300k` nodes / `0` split / `4` retro (2T) | **0** | 764 (0.68%) | `244.32s` | [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt#L87) |
| **Grand Total Distinct Known-Legal Positions** | **120,938** | — | **0** | — | — | **PASS (0% FP)** |

---

## 5. Bonus 10k-Pilot Unknown & Hygiene Verification (**COMPUTED**)

- **Bonus FEN:** `1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`
- **V-S Result:** `UNKNOWN` (`UNKNOWN_SURVIVING_WITNESS`, `33.57 ms` at defaults; `14.99 ms` at `50M` nodes / `500k` kernels / `8` retro / `128` rank splits; [vs_bonus_10k_output.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_bonus_10k_output.json)). Matches `@certifier`'s honest `UNKNOWN` verdict verbatim.
- **Manifest & Repo Hygiene:**
  - [SHA256SUMS.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/039-hard-pos-certifier/SHA256SUMS.txt): `2,234` bytes, BOM-free, LF-only, **`25/25` SHA-256 MATCH** (`0` unlisted files, `0` missing files, `0` subdirectories / `0` `__pycache__`).
  - Frozen hashes verified on disk:
    - `cert_engine.cpp`: `b9d4aca7319cd662252c7bc4a99767a13491a77b526825dd393ad43cbb7508ac`
    - `D:\tools\builds\cert039\cert_engine.exe`: `7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1`
    - `certify.py`: `35e9995cec55e8eadc01dfeeccdf8258c6350eb1436ff1f6b75ee6aa044a10bf`
    - `verify_cert.py`: `7f21a875bc8805d51b20503b8e9d4b08d0a7637524dfb3a0894012d95d950d09`
    - `proofs.md`: `4f37325b00f9a4273afe9550e965e562b49b8d0289020d049dc27d32903a3e14`
  - Repo `.exe` scan outside `external/`: `0` files.
  - Blinding check: `0` executable/data/log hits for `big9e8` in `039` (only a module docstring blinding note in `run_legal_sweeps.py`).
  - *Cross-deliverable note:* Since Round 2 updated `039`'s frozen hashes (`cert_engine.cpp`, `cert_engine.exe`, `verify_cert.py`, `proofs.md`), `experiments/040-post-run-checklist/POST_RUN_CHECKLIST.md` should have those 4 hashes synced with `@checklist` before final commit.

---

## 6. Saved Verification Artifacts (`experiments/007-spotchecks/S-side3-certifier/`)

- Verification driver & logs: [run_vs_full_verification.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/run_vs_full_verification.py), [vs_full_verification_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_output.txt), [vs_full_verification_summary.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_full_verification_summary.json)
- 18-illegal clean-room runs & bonus check: [target_18_illegal.fen](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/target_18_illegal.fen), [vs_certificates_18.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_certificates_18.json), [vs_certify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_certify_18_output.txt), [vs_verify_18_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_verify_18_output.txt), [vs_bonus_10k_output.json](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/vs_bonus_10k_output.json)
- Soundness defect reproducers (Round 1): [audit_soundness_defects.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/audit_soundness_defects.py), [audit_soundness_defects_output.txt](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/audit_soundness_defects_output.txt)
- Adversarial legal battery & corpora builders: [build_targeted_legals.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/build_targeted_legals.py) (`build_targeted_legals_output.txt`, `targeted_legals.fen`, `targeted_legals_manifest.json`), [gen_adversarial_legals.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/gen_adversarial_legals.py) (`gen_adversarial_legals_output.txt`, `adversarial_legals_suiteB.fen`, `adversarial_legals_suiteB_summary.json`), [verify_nearmiss_17.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/verify_nearmiss_17.py) (`verify_nearmiss_17_output.txt`, `nearmiss_17_legals.fen`, `nearmiss_17_legals_manifest.json`), [extract_corpora.py](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/007-spotchecks/S-side3-certifier/extract_corpora.py) (`extract_corpora_output.txt`)
