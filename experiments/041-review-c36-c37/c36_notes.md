# C36 review notes (control-variate pre-registration, experiment 038)

Own reading of `038/PREREGISTRATION.md` (sections 1-4), `prereg_params.json`, `apply_cv.py`
(`load_prereg_params`, `compute_feature_diagnostics`, `compute_two_phase_block`) and the per-draw loop of
`cv_scan.cpp` (`modeScan`, `drawRank`, `eval_cv4` call). No computation on any run data; the numbers below are
arithmetic on values printed in 038's own logs.

## 1. Unbiasedness with frozen beta_0 and exact means

The estimator is `L_CV = L_primary - N_cpr * beta_0 . (Zbar - mu)` (apply_cv.py: `delta_cv = -N_cpr * dot(beta_0,
diff)`, `L_cv = L_prim + delta_cv`). With beta_0 a constant fixed before the data and `E[Z(U)] = mu` for U uniform on
the cpr urposition space, `E[L_CV] = E[L_primary]`. The proof in PREREGISTRATION.md Thm 1 is correct as algebra.
What the code does matches it:

- every draw is a uniform rank: `drawRank` is plain rejection sampling below TOTAL = 2 * (WTM count); each chunk is
  an independent xoshiro jump stream; Z is evaluated on **every** draw, not only on survivors (`acc.add(z, w1)` for
  all i);
- cv_scan re-derives each survivor's FEN and `m_cpr` and dies on any mismatch with `surv.tsv` (so its stream is
  cprgen's stream);
- `mu` = exact `Fraction(numerator, N_cpr)` converted to float (relative error ~1e-16, bias ~1e28, negligible);
- `beta_0` is read from the hash-frozen `prereg_params.json`; the in-sample OLS beta is computed only as a labelled
  diagnostic and never enters `L_cv`.

**The premise that is not proven.** Lemma 2 needs `M_j = sum over the BC space of f_j`, where f_j is *the predicate
cv_scan evaluates per position* (case000, adjK, localNTM, K_far rays, Mode B fail with wM+bM <= 4). The M_j are
exact outputs of the 033/036 combinatorial counters. That the counters count exactly the set cv_scan tests is
assumed from matching names; the evidence for it is:
- V-R: an independent python-chess implementation of the *written* definitions matches cv_scan on 14,642 FENs
  (this checks cv_scan against the text, not against the counters);
- V-P (C31-C32): counter vs brute-force placement on small toy boards (60 + 16 tests) - local/adjK/ray terms only;
- 038's MC cross-check: cv_scan reproduces 036's own Monte-Carlo estimates on the same draws to 7 digits (same
  predicate code lineage);
- the pilot balance gate: z = [-0.087, +0.718, +0.893, +0.128] on 10^7 draws; Tromp 1M: z_0 = -1.806.

None of these is an exact identity over the space. How much bias could a parity defect hide?
- Pilot: Delta_CV = +2.1218e41 with z_diff = +0.498, so SE(Delta_CV) = 4.26e41 at n = 1e7. At 95% the pilot only
  bounds a parity bias to about (0.50 + 1.96) * 4.26e41 = 1.05e42 = 0.22% of L.
- Big run: SE(Delta_CV) = 4.26e41 / sqrt(90) = 4.5e40; the projected settled CV SE is 0.0228% * 4.82e44 / 1.96 =
  5.6e40. A parity defect along the direction of Sigma*beta_0 shows up as chi2_4 = z_diff^2, so the chi2 part of
  the PASS gate (p >= 0.005, chi2_4 <= 14.86) lets through |z_diff| up to 3.85; the marginal |z_j| <= 3 part binds
  somewhat earlier (how much depends on the feature correlations, not computed here). Roughly: a bias of about 3 *
  4.5e40 = 1.3e41 (about 2.4 SE of the CV estimate, 0.028% of L, larger than the claimed half-width
  0.023-0.026%) can PASS, and up to about 4 SE ends in WARN, where the CV is still reported "with a note".
So the big run cannot detect a parity defect at the size that matters, and the pilot evidence is ~10x too coarse.
No defect was found; the gap is that "finite-sample unbiased (PROVEN)" rests on an unproven link.

## 2. Could anything have been tuned on big-run data?

- beta_0 is the OLS fit on pilot1e7 settled; V-R recomputed it from pilot data to 2.8e-16. It is a deterministic
  function of pilot data.
- mu are exact combinatorial counts (033/036), independent of any sample.
- Model choice: 23 candidates compared on pilot1e7 and Tromp 1M only (`calibrate_cv_output.txt`); the frozen
  4-feature model has the same R^2 as the 18-feature model to 5 decimals, so the choice leaves little room to steer.
- Gates and reporting rules are in the frozen params/doc. The CV is pre-registered as secondary; the primary stays the
  headline.
- Everything in 038 is in one commit, bf91cf5 (2026-12-07 20:25 +11:00), before the run finishes (expected 10 Dec);
  hashes of prereg_params.json, apply_cv.py, cv_scan.cpp and cv_scan.exe on disk match the frozen values (checked
  here). No 038 code reads big9e8 except the post-run commands.
- Not checkable: whether anyone looked at partial big9e8 files before freezing (there is no technical blinding; the
  owner told this session not to touch big9e8, so access times were not inspected). Because of the point above (little
  freedom left), the practical risk is small.
