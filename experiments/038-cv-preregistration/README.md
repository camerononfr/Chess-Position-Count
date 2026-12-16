# Experiment 038: Pre-Registered Secondary Control-Variate Analysis for `big9e8`

Blindly pre-registered, frozen, SHA-256 hashed secondary control-variate estimator (`C3_p0_3f_B2o17_4f`, $k = 4$ exact-mean `cpr` features from `C31`/`C32`/`C35`) designed to cut the Phase-1 variance of the $9 \times 10^8$-draw `big9e8` estimate by **$1.856\times$** (`SE` factor `0.7341`, tightening the settled 95% half-width from $\sim 2.55\times$–$2.75\times$ narrower than Österlund to $\sim 3.13\times$–$3.52\times$ narrower — `ESTIMATED`) with **zero** extra Texel calls and exact finite-sample unbiasedness (`PROVEN`).

> **Blinding**: 100% blind to `D:\tools\runs\big9e8` (zero reads, listings, or contact of any kind). Calibration used ONLY `D:\tools\runs\pilot1e7` (`C21`/`C23`) and external OOS validation on Tromp's 1M sample (`sortedRnd1mFENs` + `Texel.out.94903`). All tests are strictly read-only on `D:\tools\runs\pilot1e7`. Zero `.exe` files are committed in this repo (compiled binary is out-of-tree at `D:\tools\builds\cv038\cv_scan.exe`).

## Frozen Deliverable Summary

See [PREREGISTRATION.md](PREREGISTRATION.md) for full formal proofs (support inclusion, exact multiplicity weighting, two-phase orthogonality, draw-level & $C$-chunk variance estimators, deterministic unknowns-interval conservativeness), exact 44–46 digit integer numerators, calibration & OOS cross-validation tables, diagnostic gates, SHA-256 manifest, and copy-paste post-run commands for `big9e8`.

## Files in `experiments/038-cv-preregistration/`

| File | Role |
|---|---|
| `PREREGISTRATION.md` | Frozen mathematical specification, proofs, calibration results, SHA-256 manifest, and post-run `big9e8` commands. |
| `prereg_params.json` | Frozen machine-readable model parameters (`N_cpr`, exact integer numerators, exact $\mu_Z$, frozen $\beta_0$, diagnostic gate thresholds). |
| `cv_scan.cpp` | Frozen production C++17 scanner (`scan`, `scan-fens`, `eval-fens`), compiles with 0 warnings to `D:\tools\builds\cv038\cv_scan.exe`. |
| `apply_cv.py` | Frozen post-run analyzer (`--mode run` with optional `--settled` matching `experiments/040-post-run-checklist/settled_unknowns_schema.json`, plus `--mode 1m`). |
| `extract_exact_means.py` | Deterministically extracts & reconciles all 18 exact `cpr` integer numerators directly from raw `033`/`036` logs. |
| `exact_cpr_constants.json` + `extract_exact_means_output.txt` | Reconciled exact `cpr` constants and raw extraction log. |
| `calib_scan.cpp` + `calib_scan_output.txt` | 18-feature calibration scanner (compiled out-of-tree to `D:\tools\builds\cv038\calib_scan.exe`) and raw scan log on Tromp 1M + `pilot1e7`. |
| `calibrate_cv.py` + `calibrate_cv_output.txt` + `calibration_summary.json` | 23-model selection & OOS cross-validation (`1M <-> pilot1e7`, 10-fold, 50/50 splits, 100-chunk SE, `big9e8` projections) and raw outputs. |
| `freeze_params.py` | Deterministically generates `prereg_params.json` from `exact_cpr_constants.json` and `calibration_summary.json`. |
| `verify_parity.py` + `verify_parity_output.txt` | 5-part verification suite: Student-$t$/$\chi^2_4$ math checks, 15,655-FEN C++/Python 0-ULP parity, 100-chunk `calib_scan` & `036` exact cross-check, end-to-end `apply_cv.py`, 15-case fault-injection battery + Lemma 3 Cond(i) test, and 10,359-file read-only audit on `pilot1e7`. |
| `test_pilot1e7_scan_output.txt`, `test_pilot1e7_cv_output.txt`, `test_pilot1e7_cv.json` | Raw end-to-end scan (incl. resume check) and CV analysis logs on `D:\tools\runs\pilot1e7` (automatic + C23 settled). |
| `test_1m_scan_output.txt`, `test_1m_cv_output.txt`, `test_1m_cv.json` | Raw end-to-end external OOS scan and CV analysis logs on Tromp 1M. |
| `SHA256SUMS.txt` | Complete frozen SHA-256 digest file for all frozen code, parameters, docs, and out-of-tree `cv_scan.exe`. |

## Key Verified Results (`COMPUTED`)

- **Frozen model `C3_p0_3f_B2o17_4f` ($k=4$, $\kappa = 132.4$)**:
  - `pilot1e7` settled (`10M` draws): Primary `4.823004e+44 ± 6.3016e+41` (`C23`) $\to$ Secondary CV **`4.825126e+44 ± 4.6429e+41`** (`95% CI [4.816026e+44, 4.834225e+44]`, $\pm 0.1886\%$; Phase-1 $R^2 = 0.46107$, VR $= 1.8555\times$, 10-fold OOS $R^2 = 0.46117$ / VR $= 1.8559\times$, empirical 100-chunk VR $= 1.9092\times$; balance gate $\chi^2_4 = 1.0482, p = 0.9024$ `PASS`).
  - Tromp 1M external OOS (`1M` draws): Primary `4.790885e+44 ± 1.9781e+42` (`-1.66 SE` vs Österlund) $\to$ Secondary CV **`4.813188e+44 ± 1.4541e+42`** (`-0.72 SE` vs Österlund; OOS $R^2 = 0.45959$ vs IS OLS `0.45960`, VR $= 1.8505\times$; balance gate $\chi^2_4 = 6.4761, p = 0.1663$ `PASS`).
  - Parity & safety: `0.000e+00` max diff across `15,655` FENs (C++ vs Python), `2.211e-16` max rel diff across all 100 `pilot1e7` chunks vs `calib_scan`, 7-digit match to `036/mc_and_legal_5b_output.txt`, `15/15` fault-injection tests refused + `cert039-v1` positive test + Lemma 3 Cond(i) test PASS, `10,359` files in `D:\tools\runs\pilot1e7` untouched.
