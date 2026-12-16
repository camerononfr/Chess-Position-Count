# Experiment 040: Post-Run Checklist & Settlement Reconciliation Tooling

Operational runbook and verified standalone reconciliation tooling taking the pre-registered $9 \times 10^8$-draw big run (`D:\tools\runs\big9e8`, `experiments/018-big-run/big_run.json` v2, `CLAIMS.md` `C25`–`C26`) from `"all phases complete"` to the final independently verified Level-2 estimate (Primary + Settled + Pre-Registered Secondary Control-Variate + Exploratory checks).

> **Blinding & Integrity**: Produced with **zero** reads, listings, or contact of any kind with `D:\tools\runs\big9e8`. All tests run strictly read-only against `D:\tools\runs\pilot1e7` (`C21`/`C23`) and synthetic temp directories.

## Files

| File | Purpose |
|---|---|
| `POST_RUN_CHECKLIST.md` | Complete 5-phase operational runbook with exact copy-paste PowerShell/Python commands, pre-registered SHA-256 gates, triage & verification protocol, Primary + Secondary CV + Exploratory analysis specs, and project closure checklist. |
| `estimate_settled.py` | Standalone, strictly read-only settlement-reconciliation script implementing `HANDOFF.md:89-90` and `C23`/`C25`. Reads an unmodified run outdir + `settled_unknowns.json`, replays 100% of newly settled legal proof games in `python-chess` from `S_0` (rejecting `--`, `Z0`, `0000`, `@@@@` null moves and custom `[FEN]` PGN cheats), refuses any unverified or self-verified illegal entry, refuses writing into `--outdir`, and computes BOTH automatic-only and settled exact-`Fraction` HT estimates (`m_cpr + B_omit` & `m_full + B_total`), SE variance splits, 95% CIs, and benchmark comparisons. |
| `settled_unknowns_schema.json` | JSON Schema (Draft 2020-12) for `settled_unknowns.json` (shared between `estimate_settled.py --settled` and `experiments/038-cv-preregistration/apply_cv.py --settled`). |
| `build_pilot1e7_manifest.py` | Deterministically constructs `pilot1e7_settled_unknowns.json` (all 24 C23 settlements) and `pilot1e7_settled_23legal_1unk.json` (partial 23-legal / 1-unknown settlement) from saved `017`/`022`/`K-session5-unknowns` artifacts. |
| `pilot1e7_settled_unknowns.json` | Reference manifest for `D:\tools\runs\pilot1e7` (`23` legal proofs + `#13` verified illegal by V-K1). |
| `pilot1e7_settled_23legal_1unk.json` | Partial-settlement manifest (`23` legal + `#13` kept `unknown`, reproducing C23 automatic-only interval). |
| `test_estimate_settled.py` | End-to-end C21/C23 verification + live `cert039-v1` interop + 33-case fault-injection battery + read-only audit on `D:\tools\runs\pilot1e7`. |
| `test_estimate_settled_output.txt` | Raw saved output of `test_estimate_settled.py` (all checks PASS). |
| `test_pilot1e7_settled_output.{txt,json}` | Raw CLI outputs of `estimate_settled.py` on `D:\tools\runs\pilot1e7` with `pilot1e7_settled_unknowns.json`. |
| `checklist_syntax_check_output.txt` | Raw AST-validation output verifying all 19 PowerShell blocks (0 parser errors) and all 11 embedded Python scripts (`ast.parse` OK) in `POST_RUN_CHECKLIST.md`. |
| `SHA256SUMS.txt` | Frozen BOM-free LF UTF-8 SHA-256 manifest of all 12 files in this folder. |

## Verified Test Results (`COMPUTED`)

- **End-to-end reproduction of `C21` & `C23` on unmodified `D:\tools\runs\pilot1e7`** (`test_estimate_settled_output.txt`, `test_pilot1e7_settled_output.txt`):
  - Automatic baseline (`2,827` legal, `0` illegal, `24` unknown): `low = 4.784024e+44` (`SE 1.0316e+42`), `high = 4.823586e+44` (`SE 6.2749e+41`), interval **`[4.763805e+44, 4.835884e+44]`** — matches `C21` to every printed digit.
  - Fully settled (`2,850` legal, `1` verified illegal `#13`, `0` unknown): **`L = 4.823004e+44`**, `SE = 6.3016e+41` (`p1 = 6.275e+41`, `p2 = 5.803e+40`), **95% CI `[4.810653e+44, 4.835355e+44]`** (`±0.2561%`; Tromp convention `4.822992e+44`, `[4.810641e+44, 4.835342e+44]`), exact rationals `A1 = 66327641/120`, `A2 = 7885162333/14400`, `I1 = 1/3`, `I2 = 1/9` — matches `C23` and V-K1 `REPORT.md` to every printed digit.
  - Partial settlement (`2,850` legal, `0` illegal, `1` unknown): **`[4.810653e+44, 4.835884e+44]`** (`0.5231%` wide) — matches `C23` automatic-only to every printed digit.
  - Proof-format & `cert039-v1` coverage: SAN, UCI, and PGN replays all reproduce identical results; live `cert039-v1` JSON certificate (`experiments/039-hard-pos-certifier/certificates_18.json`) accepted for `#13`; invalid JSON certs (`UNKNOWN`, wrong FEN, `{}`, `[]`, missing FEN) strictly refused.
  - C25 + `--replay-all` synthetic check: untrusted Stage-2 `illegal:` line ignored (`raw_s2_illegal_count = 1`), tampered `-- e5` proof in `s2_results.txt` downgraded to `unknown`.
  - Fault-injection battery (33 cases, incl. CLI exit-code checks): all unverified/self-verified/missing-cert/whitespace-only/SHA-mismatch/raw-dir-cert/self-referential/`cert==report` illegal entries, all null moves (`--`, `Z0`, `0000`, `@@@@` across SAN/UCI/PGN), wrong target FEN, custom `[FEN]` PGN cheat, out-of-scope/duplicate/already-legal FENs, seed mismatch, and writing inside `--outdir` are strictly refused.
  - Checklist syntax validation (`checklist_syntax_check_output.txt`): 19/19 PowerShell blocks (0 parser errors) and 11/11 embedded Python scripts (`ast.parse` OK), 0 `SYNC-PENDING` markers.
  - Read-only audit: `D:\tools\runs\pilot1e7` 100% untouched.

## Integration Status

- `experiments/038-cv-preregistration/` (`@cv-prereg`, **VERIFIED PASS** by V-R `#43`): **SYNCED** (Section 4.2 verbatim: model `C3_p0_3f_B2o17_4f`, `cv_scan.exe` + `apply_cv.py` CLIs, shared `settled_unknowns_schema.json`, diagnostic gates, and all 5 frozen SHA-256 hashes verified on disk).
- `experiments/039-hard-pos-certifier/` (`@certifier`, **VERIFIED PASS** by V-S `#75`/`#76`): **SYNCED** (Section 3.2 Step B1 verbatim: `certify.py` + `verify_cert.py` CLIs, `cert039-v1` JSON schema, live interoperability verified against `experiments/039-hard-pos-certifier/certificates_18.json`, and all 5 post-fix frozen SHA-256 hashes verified on disk).
- Independent verification (`V-R` / `@verifier-cv`): **VERIFIED PASS** (`#60`/`#61`, post-039-hash-sync re-checked).
