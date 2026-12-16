# 040 post-run checklist: gaps found (review notes)

Read: `040/POST_RUN_CHECKLIST.md` (all five phases; Phase 2 skimmed for structure, Phases 1, 3, 4, 5 read in full),
`038/PREREGISTRATION.md` section 7 (its own post-run commands). The checklist is thorough on hashes, replays, the
never-trust-stage-2-illegal rule and subagent sign-off. Gaps, most important first:

1. **No rule for a contradiction between Track A and Track B (Phase 3.2).** If texel (Track A) finds a replayed proof
   game for a position the 039 certifier called ILLEGAL, the certifier is unsound and every settlement that rests on
   it must be withdrawn. The checklist neither says this nor requires Track A to keep running (with its fixed budget)
   on positions the certifier has already settled, which is the cheapest live cross-check. Add: "run Track A on every
   unknown regardless of Track B; any A/B conflict = HALT, withdraw all cert039-based verdicts, report."
2. **No positive controls for certifier verdicts (Phase 3.3).** Manual illegality proofs must come with positive
   controls (perturb the obstruction, get a replayed legal proof, as for #13 in 024). Certifier verdicts only get a
   re-run, verify_cert.py (same author, same lemmas) and a "manual audit". Add the same positive-control requirement:
   for each certified unknown, a few perturbations of the obstruction that texel proves legal must come out UNKNOWN.
   `experiments/041-review-c36-c37/c37/` has the scripts for this (perturb.py + attack.py style).
3. **The CV gates cannot see a feature-definition mismatch at the size that matters (Phase 4.2).** See
   `c36_notes.md`: a parity defect between cv_scan's features and the 033/036 counted sets could bias L_CV by up to
   about 3 of its own SEs and still PASS. The checklist should say the CV result is conditional on that parity (until
   it is proven or checked exactly) and should report z_diff with that reading; ideally an exact parity check on a
   countable sub-family is added before the run ends.
4. **Track A1 has no enforced time limit.** The text says "3600 s cap each" but the command is
   `Start-Process ... -Wait` with no timeout and texel's `-retry -rnd -rndkernel` has no per-position limit; on 9-18
   hard positions times 14 seeds this can run for days. Add a wrapper with a timeout (the pipeline uses fb_timeout
   = 300 s).
5. **Experiment number 041 is used three ways.** The checklist writes to `experiments/041-big-run-results/`, 038's
   PREREGISTRATION section 7 writes to `experiments/041-big9e8-analysis/`, and this review is
   `experiments/041-review-c36-c37/` (this review; renaming it was blocked by a file lock). Both frozen documents
   (hash-listed) cannot be edited without re-verification, so: use the checklist's folder name with the next free
   number (e.g. `042-big-run-results`), and treat 038 section 7's output paths as superseded by the checklist.
6. **`--require-complete` is in the Phase 3.4 command unconditionally** while the comment says to omit it if any
   unknown remains. It fails loudly (no silent error), but the copy-paste runbook should show both variants.
7. **`attrib +R` on big9e8 (Phase 1.4) is never undone.** Phase 5.3 (retention/pruning) should say to clear the
   read-only attribute first, or pruning will fail.
