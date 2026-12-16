# Verifier V-R Independent Verification Report (Side-Session 3: Tasks 1 & 3)

- **Verifier**: Independent verifier **V-R** (`verifier-cv`, did not author any file in `038` or `040`)
- **Date**: 2026-12-07
- **Deliverables audited**:
  1. **Task 1**: `experiments/038-cv-preregistration/` (Pre-Registered Control-Variate Estimator; author `@cv-prereg`)
  2. **Task 3**: `experiments/040-post-run-checklist/` (Post-Run Checklist & Standalone `estimate_settled.py`; author `@checklist`)
- **Overall Verdict**:
  - **Task 1 (`experiments/038-cv-preregistration/`)**: **PASS** (after 3 V-R findings fixed & independently re-verified)
  - **Task 3 (`experiments/040-post-run-checklist/`)**: **PASS** (after 3 V-R findings fixed & independently re-verified)
- **Environment**: Windows 11, Python 3.12 (`D:\tools\venv\Scripts\python.exe -I`, `python-chess 1.11.2`), WinLibs GCC (`D:\tools\winlibs\mingw64\bin\g++.exe`), scratch `D:\tools\tmp\vr_cv\`, strict compute compliance (`<= 1T` `BELOW_NORMAL_PRIORITY_CLASS`, RAM `< 2 GB`).
- **Blinding & Read-Only Guarantee**: Zero reads, listings, or filesystem contact of any kind with `D:\tools\runs\big9e8` by `038`, `040`, or V-R. `D:\tools\runs\pilot1e7` (`10,359` files) verified byte- and mtime-identical before and after every test (`COMPUTED`). Zero `.exe` files exist inside the repository outside `external/` (`COMPUTED`).

---

## Saved Verification Scripts & Raw Logs

All V-R verification scripts and raw logs are saved in `experiments/007-spotchecks/R-side3-cv-checklist/`:

| File | Purpose | Status |
|---|---|---|
| `audit_038_part1.py` | Blinding, raw `033`/`036` exact `cpr` means, BOM-free manifest, independent $\beta_0$ / 10-fold OOS / Tromp 1M / `pilot1e7` recomputation, Lemma 3 Cond(i) counterexample | `COMPUTED` — PASS (post-fix re-run) |
| `audit_038_part1_output.txt` | Raw stdout of `audit_038_part1.py` (post-fix `038`) | Saved log |
| `audit_038_part2.py` | Clean-room compile of `cv_scan.cpp`, clean-room Python `xoshiro256**` + `python-chess` feature evaluator on `14,642` FENs, independent 3-chunk `pilot1e7` scan | `COMPUTED` — Parts 1–3 PASS |
| `audit_038_part2_output.txt` | Raw stdout of `audit_038_part2.py` (Parts 1–3 complete) | Saved log |
| `audit_038_part2_e2e.py` | Post-fix `apply_cv.py` end-to-end parity vs `test_pilot1e7_cv.json`, `{}`/`[]` JSON certificate fault injection, `pilot1e7` read-only check | `COMPUTED` — PASS (post-fix re-run) |
| `audit_038_part2_e2e_output.txt` | Raw stdout of `audit_038_part2_e2e.py` | Saved log |
| `audit_040.py` | Blinding, BOM-free manifest, 16/16 cross-repo SHA-256 hashes (incl. post-V-S `039` sync, 0 stale hashes), 90/90 path audit, 19 PS blocks, 12 Python ASTs, strict schema check, clean-room exact-`Fraction` `pilot1e7` recomputation, 30 fault-injection tests + synthetic C25/`--replay-all`, read-only check | `COMPUTED` — PASS (post-V-S `039` sync re-run) |
| `audit_040_output.txt` | Raw stdout of `audit_040.py` (`ALL V-R AUDIT 040 CHECKS PASSED in 11.26s!`) | Saved log |

---

## Part 1: Independent Audit of `experiments/038-cv-preregistration/` (Task 1)

### 1.1 Summary Table

| Audit Item | Epistemic Label | Result | Evidence / Key Numbers |
|---|---|---|---|
| Blinding audit (zero contact with `D:\tools\runs\big9e8`) | `COMPUTED` | **PASS** | `0` non-comment/non-projection executable code or JSON/log references to `big9e8` (`audit_038_part1_output.txt`). |
| Exact `cpr` means vs raw `033`/`036` outputs (`cpr` ≠ `head`) | `COMPUTED` | **PASS** | All `4/4` frozen feature numerators (and all `18/18` candidate constants in `exact_cpr_constants.json`) match raw `033`/`036` `cpr` integer outputs digit-for-digit against $N_{\text{cpr}} = 8726713169886222032347729969256422370854716254$; confirmed `cpr != head` on EP features (`audit_038_part1_output.txt`). |
| Two-phase math, unbiasedness, multiplicity weighting, variance, unknowns envelope | `PROVEN` | **PASS** | Unbiasedness ($\mathbb{E}[Z_j] = \mu_j$ via $w_{\text{BC}} = m_{\text{BC,cpr}}/m_{\text{cpr}}$), Phase-1/Phase-2 conditional orthogonality ($\operatorname{Cov}(\hat{T} - T, \bar{Z} - \mu_Z \mid \mathcal{F}_1) = 0$), draw-level SE & chunk Student-$t$ CI, and corrected Lemma 3 deterministic variance envelope (`c_i^{low} = c_i - 2 U_1 / (n\pi)`) all verified line-by-line. |
| Fresh independent build of `cv_scan.cpp` | `COMPUTED` | **PASS** | Compiled cleanly with `-O3 -std=c++17 -Wall -Wextra -static` to `D:\tools\tmp\vr_cv\cv_scan_vr.exe` (`3,051,646` bytes, `0` warnings); byte-identical `eval-fens` output vs frozen `D:\tools\builds\cv038\cv_scan.exe` on `14,642` FENs (`audit_038_part2_output.txt`). |
| Clean-room Python RNG + `python-chess` feature parity (`>= 5,000` draws) | `COMPUTED` | **PASS** | Independent Python `xoshiro256**` + `cprgen unrank` matched `235/235` chunk-0 survivors in draws `0..2499`. Independent clean-room `python-chess` evaluator on **`14,642` distinct FENs** (from `pilot1e7` + Tromp 1M + edge-case enrichment: `ep=1,281`, `cstl=631`, `m_cpr>1=486`, `m_bc>m_cpr=30`, `m_bc==0=4,587`, `nz(Z0..Z3)=[4740, 746, 162, 336]`): **`0` `m_cpr` mismatches, `0` `m_bc_cpr` mismatches, `max |Z_cpp - Z_cleanroom| = 0.000e+00`** (`audit_038_part2_output.txt`). |
| Independent `cv_scan` chunk replay (`pilot1e7` chunks `0, 1, 91`) | `COMPUTED` | **PASS** | `cv_scan_vr.exe scan` matched `038`'s saved chunk JSONs 100% bit-exact across all `15` JSON fields (`audit_038_part2_output.txt`). |
| Independent recomputation of $\beta_0$, 10-fold OOS, `pilot1e7`, Tromp 1M | `COMPUTED` | **PASS** | $\max |\beta_{\text{recomp}} - \beta_0| = 2.776 \times 10^{-16}$; 10-fold OOS $R^2 = 0.461165595847$ (diff $1.11 \times 10^{-16}$, VR $= 1.855858\times$); `pilot1e7` settled CV $= 4.825126\times 10^{44} \pm 4.6429\times 10^{41}$ ($\chi^2_4 = 1.0482, p = 0.9024$); Tromp 1M OOS CV $= 4.813188\times 10^{44} \pm 1.4541\times 10^{42}$ ($R^2 = 0.45959, \chi^2_4 = 6.4761, p = 0.1663$) (`audit_038_part1_output.txt`). |
| End-to-end `apply_cv.py` + fault injection + read-only `pilot1e7` | `COMPUTED` | **PASS** | Bit-exact match to `test_pilot1e7_cv.json`; `--replay-all` verified all `2,827` auto proof games (`0` failures); `{}` and `[]` JSON certificates both refused (`rc=2`); all `10,359` `pilot1e7` files untouched (`audit_038_part2_e2e_output.txt`). |
| Manifest & repo hygiene | `COMPUTED` | **PASS** | `SHA256SUMS.txt` BOM-free UTF-8 LF (`13/13` files match); `11/11` `PREREGISTRATION.md` table hashes match; `0` `.exe` in repo (`audit_038_part1_output.txt`). |

### 1.2 Exact `cpr` Feature Numerators Verified (`COMPUTED`)

| Feature | Raw Source (`cpr` variant) | Exact Integer Numerator (Verified Bit-Exact) | $\mu_j = \text{num} / N_{\text{cpr}}$ |
|---|---|---|---|
| `Z_U_pass_000` | `033` `U_pass` (`cpr`) | `1627575682522443056726284719288336598675229176` | `0.18650500490136576` |
| `Z_S1_pass_000` | `033` `S1_pass` (`cpr`) | `788403279363047624523985893904632669601059104` | `0.09034366823051280` |
| `Z_S2_pass_000` | `033` `S2_pass` (`cpr`) | `150338265847711896828145711242981575470259752` | `0.017227364177213125` |
| `Z_B2_o17` | `036` `B2_o17` (`cpr`) | `14180549449819990136849927053263798140528814` | `0.0016249588102372424` |

### 1.3 Findings Caught in `038` & Verified Resolved

1. **Lemma 3 Condition (i) missing quadratic cross-term for $|U| \ge 2$ (`PREREGISTRATION.md:101,105`, `apply_cv.py:1376`) — RESOLVED & RE-VERIFIED**:
   - *Finding*: Original Lemma 3 checked `c_i - 1/(n*pi*m_i) > 0`, which omitted the cross-term $-(r_1(U) + r_1(S))/(n\pi)$ in $V(U) - V(S)$ when $|U| \ge 2$. V-R constructed an explicit counterexample (`n=100, pi=0.999, |U|=10, m_i=1, c_i=0.02`: stated condition `+1.110e-6 > 0` passed while exact $V(U) - V(|S|=9) = -1.711 \times 10^{-5} < 0$; `audit_038_part1_output.txt`).
   - *Fix & verification*: `@cv-prereg` updated Lemma 3 and `apply_cv.py` to use the exact sufficient lower bound $c_i^{\text{low}} = -1/m_i + 2\hat{T}(U)/n + 2\beta_0^\top(Z_i - \bar{Z}) = c_i - 2 U_1/(n\pi) > 0$, which rigorously guarantees $V(U) \ge V(S)$ for every subset $S \subseteq U$ (`PROVEN`). Re-checked in both `PREREGISTRATION.md:99-108` and `apply_cv.py:1384-1413`; `test_pilot1e7_cv.json` bit-exact (`min_unknown_delta_var_over_dv2 = 0.999871`, `deterministic_envelope_proven = true`).
2. **`_validate_json_certificate` fallthrough accepted `{}` and `[]` (`apply_cv.py:674-696`) — RESOLVED & RE-VERIFIED**:
   - *Finding*: An empty JSON object `{}` or list `[]` bypassed schema checks and exited `rc=0`.
   - *Fix & verification*: `@cv-prereg` tightened `_validate_json_certificate` (`apply_cv.py:682-712`) to raise `SettlementError` unless an explicit matching `ILLEGAL` verdict is present. Re-tested both `{}` and `[]` -> both refused with `rc=2` (`audit_038_part2_e2e_output.txt`).
3. **UTF-8 BOM in `SHA256SUMS.txt` & Lemma 1 notation (`w_P, b_P`) — RESOLVED & RE-VERIFIED**:
   - *Fix & verification*: `SHA256SUMS.txt` rewritten BOM-free UTF-8 LF (`13/13` verified); Lemma 1 clarified `w_P, b_P` denote unfixed pawns (`total - fixp`). Core binary/params (`cv_scan.cpp`, `cv_scan.exe`, `prereg_params.json`) remained unchanged.

### 1.4 Final Frozen `038` SHA-256 Anchors Verified on Disk (`COMPUTED`)

- `experiments/038-cv-preregistration/PREREGISTRATION.md`: `c4848e0be980341d72b7640d94a852dd9e19e5eb397f77f61a320cafb118a1de`
- `experiments/038-cv-preregistration/prereg_params.json`: `c975cdf38ed998e8c4186493117ef7e9150a742ae6faa816426db999d61f4a29`
- `experiments/038-cv-preregistration/cv_scan.cpp`: `9bb22a69368878eaa37156140b04bb9ef546772d5bf772c2c5e7b834aed5d75a`
- `experiments/038-cv-preregistration/apply_cv.py`: `7b41533e25c96e901ca4fdd58c3f02c7d97a612e3ac38d45105cb89db1602a3d`
- `D:\tools\builds\cv038\cv_scan.exe`: `b60b80b25136147a4c275acb434029844b9924e2c97124497bf778f5c1c3be83`

---

## Part 2: Independent Audit of `experiments/040-post-run-checklist/` (Task 3)

### 2.1 Summary Table

| Audit Item | Epistemic Label | Result | Evidence / Key Numbers |
|---|---|---|---|
| Blinding audit (zero contact with `D:\tools\runs\big9e8`) | `COMPUTED` | **PASS** | `0` occurrences of `big9e8` in any `040` code, JSON, or saved log (`audit_040_output.txt`). |
| Manifest & repo hygiene | `COMPUTED` | **PASS** | `SHA256SUMS.txt` BOM-free UTF-8 LF (`12/12` files match); `0` `.exe` in repo (`audit_040_output.txt`). |
| Cross-repo SHA-256 hashes (`018` ×6, `038` ×5, `039` ×5) | `COMPUTED` | **PASS** | All `16/16` frozen hashes cited in `POST_RUN_CHECKLIST.md` match actual files/binaries on disk verbatim (`audit_040_output.txt`). |
| Path, flag, schema, PowerShell & Python AST checks | `COMPUTED` | **PASS** | `90/90` pre-existing paths verified on disk (`0` missing); `19/19` PowerShell blocks parse cleanly (`Language.Parser`, 0 errors); `12/12` embedded Python blocks pass `ast.parse`; `settled_unknowns_schema.json` strictly matches `pilot1e7_settled_unknowns.json`; `big_run.json` parameters, `pipeline.py` progress/log/merge formats, `estimate.py` keys, `texelutil` flags, `039` `certify.py`/`verify_cert.py` flags, and `038` `cv_scan.exe`/`apply_cv.py` flags all verified. |
| Stage-2 selection threshold parity (`Fraction` vs `float`) | `COMPUTED` | **PASS** | For `big9e8` (`s2_pi = 0.001`), `Fraction("0.001") * 2^64` and IEEE-754 `0.001 * 2**64` yield the exact same integer cutoff `max_int = 18446744073709551` (`equal = True`; note: for `pi = 0.005` they differ by 1 out of $2^{64}$, irrelevant to `big9e8`). |
| Live binary & helper spot checks | `COMPUTED` | **PASS** | `cprgen.exe unrank` verified `5/5` on sorted `pilot1e7` chunk-0 ranks (statically linked, no `PATH` dependency); GHC `cpr.exe` path verified on disk; `retro.predecessors` verified on Pos #13 (`140` predecessors); live positive interop of `estimate_settled.py` with `experiments/039-hard-pos-certifier/certificates_18.json` accepted cleanly (`audit_040_output.txt`). |
| Clean-room exact-`Fraction` check on `pilot1e7` (vs C23) | `COMPUTED` | **PASS** | Independent `Fraction` recomputation directly from raw `pilot1e7` + `022/pass1_summary.txt` (all `23` proofs independently replayed in `python-chess`, `0` null moves): $A_1 = 66327641/120$, $A_2 = 7885162333/14400$, $I_1 = 1/3$, $I_2 = 1/9$, $L = 4.823004\times 10^{44}$, $\text{SE} = 6.3016\times 10^{41}$ ($\text{p1} = 6.275\times 10^{41}, \text{p2} = 5.803\times 10^{40}$), 95% CI $[4.810653\times 10^{44}, 4.835355\times 10^{44}]$ — **100% bit-exact** match to `estimate_settled.py` CLI and saved `040` outputs! Partial manifest (`23` legal, `1` unknown) reproduces C23 automatic-only interval $[4.810653\times 10^{44}, 4.835884\times 10^{44}]$ verbatim (`audit_040_output.txt`). |
| Independent fault-injection suite (`30` adversarial tests) + synthetic C25/`--replay-all` | `COMPUTED` | **PASS** | **30/30** adversarial cases refused (`verified=false`, missing verifier, self-verification, bad verifier verdict, missing/0-byte/whitespace-only cert & verifier report, SHA-256 mismatch, cert inside raw outdir, report==cert, `{}`/`[]`/UNKNOWN/wrong-FEN JSON certs, null moves `--`/`Z0`/`0000`/`@@@@` in SAN/UCI/PGN, wrong target FEN, custom `[FEN]`/`[SetUp]` PGN cheat, out-of-scope/duplicate/already-auto-legal FEN, missing proof on legal, `--require-complete` on partial manifest, wrong `run_seed`, CLI `--out-txt`/`--out-json` inside `--outdir`). Synthetic mini-run confirmed raw Stage-2 `illegal:` is ignored per C25 and `--replay-all` downgrades mocked `--` proofs even when `replay.tsv` claims `OK`. |
| Read-only preservation of `D:\tools\runs\pilot1e7` | `COMPUTED` | **PASS** | All `10,359` files verified byte-size and mtime-ns identical before and after entire suite (`audit_040_output.txt`). |

### 2.2 Findings Caught in `040` & Verified Resolved

1. **Nonexistent binary path in `POST_RUN_CHECKLIST.md` Phase 2.3 (`lines 372, 406`) — RESOLVED & RE-VERIFIED**:
   - *Finding*: Original Phase 2.3 invoked `D:\tools\builds\cpr\cpr.exe unrank`, which does not exist on disk (`FileNotFoundError`), and ran `~1,200` ranks through GHC `cpr.exe` without noting its `~1.5 s/rank` runtime (~30 min).
   - *Fix & verification*: `@checklist` updated Phase 2.3 to the verified on-disk GHC path `D:\tools\builds\cpr\dist-newstyle\build\x86_64-windows\ghc-9.8.4\cpr-native-0.1.0.0\x\cpr\build\cpr\cpr.exe` (`17,299,456` bytes), checks all `~1,200` sorted ranks with `D:\tools\builds\cprgen\cprgen.exe unrank`, and cross-checks a stratified `~150`-rank subset (random + EP + castling + `m_full > 1`) with GHC `cpr.exe unrank` with explicit timing notes. Verified `0` missing paths across all `90` checklist paths (`audit_040_output.txt`).
2. **Whitespace-only certificate / report files accepted (`estimate_settled.py:698,751,784`) — RESOLVED & RE-VERIFIED**:
   - *Finding*: Original check only tested `st_size == 0`, allowing a 4-byte whitespace-only file (`"   \n"`) as `certificate_path` or `verifier_report_path`.
   - *Fix & verification*: `@checklist` added `_require_nonempty_text_file()` checking both `st_size > 0` and `.strip() != ""` for `certificate_path`, `verifier_report_path`, and `proof_pgn_path`. V-R independently confirmed refusal on `illegal_ws_md_cert`, `illegal_ws_verifier_report`, and `legal_ws_verifier_report` (`audit_040_output.txt`).
3. **Minor checklist precision in Phases 2.4 & 4.2 (`POST_RUN_CHECKLIST.md:534,898`) — RESOLVED & RE-VERIFIED**:
   - *Fix & verification*: Phase 2.4 now explicitly counts `legal_status_rows` and asserts `len(toks) >= 8 and toks[7] == "proof:"` and `len(jobs) == legal_status_rows` (no silent skips of malformed `legal:` lines); Phase 4.2 now cites `conservativeness_check.deterministic_envelope_proven == true` matching `apply_cv.py` JSON output. All `19/19` PowerShell blocks and `12/12` embedded Python ASTs re-verified clean.

### 2.3 Final Frozen `040` SHA-256 Anchors Verified on Disk (`COMPUTED`, post-V-S `039` hash sync)

- `experiments/040-post-run-checklist/POST_RUN_CHECKLIST.md`: `cfdcd202108b779d58d96e18fdb23b0f76e534f54dff5260ef2424bdcb8dad28` *(embeds all 5 post-V-S PASS `039` hashes: `cert_engine.cpp` `b9d4aca7...`, `cert_engine.exe` `7bf3c18f...`, `certify.py` `35e9995c...`, `verify_cert.py` `7f21a875...`, `proofs.md` `4f37325b...`; 0 stale pre-V-S prefixes)*
- `experiments/040-post-run-checklist/README.md`: `2021aeb995f90e480adac89cd82b44e8eb584a2dcdf87ceafa4b1deedc1287ce`
- `experiments/040-post-run-checklist/estimate_settled.py`: `663857518c70fe53330790fd620e1975d206728dfc4b05760d15cdf8f313db40`
- `experiments/040-post-run-checklist/settled_unknowns_schema.json`: `1fcd875c8fe38edce9dbbd494bb82ceb868ecb96f37633fa7b3800f849e3f712`
- `experiments/040-post-run-checklist/pilot1e7_settled_unknowns.json`: `915f213540b20a575d0afa8e0c9947e68d774c90ef83656d638835cd4fad9074`
- `experiments/040-post-run-checklist/test_estimate_settled.py`: `94d5db3e99973576cedb595e12967cdb08da41575d10f7c3a7d0eef31a67b09e`

---

## Final Verdicts

- **Task 1 (`experiments/038-cv-preregistration/`)**: **PASS**
- **Task 3 (`experiments/040-post-run-checklist/`)**: **PASS**
- **Blinding (`D:\tools\runs\big9e8`)**: **PASS** (zero contact)
- **Read-only (`D:\tools\runs\pilot1e7`)**: **PASS** (`10,359` files untouched)
- **Repo hygiene (`.exe` count)**: **PASS** (`0` `.exe` files in repo outside `external/`)
