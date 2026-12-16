# 046: results of the big run (9 × 10^8 draws), as the run produced them (not yet verified)

The pre-registered big run (`experiments/018-big-run/`, `big_run.json`, outdir `D:\tools\runs\big9e8`) printed
"all phases complete" at 06:31:16 on 11 Dec 2026. This folder keeps a copy of its own outputs, so that the result
is in the repository. Nothing here was recomputed: that is the job of the post-run checklist (`experiments/040`).
(Numbered 046 because 042 is reserved for renaming `041-lower-bound`, and 043-045 are taken.)

## Files
- `estimate.txt`, `estimate.json`: copied from `D:\tools\runs\big9e8\results\` (the run's own estimate; the 63
  unresolved positions are listed in `estimate.json` → `unknowns`).
- `progress.log`, `console.txt`: copies of the run's logs (`console.txt` holds the 10 Dec traceback, see below).
- `SHA256SUMS_raw.txt`: SHA-256 of the raw result files that stay on D: (`replay.tsv` 3.7 MB, `s2_results.txt`
  37.9 MB, `selected.tsv`, logs), taken at 17:45 on 11 Dec, so later changes to them can be detected.
- `runerror_positions_outcome.txt`: what became of the 8 positions whose stage-2 run crashed in the 10 Dec memory
  incident (all 8 were proved legal by the retries).

## Result (counts COMPUTED by the run; estimates ESTIMATED; NOT yet independently verified)
- 900,000,000 draws; 74,872,441 survivors; 50,801,071 candidates; stage-2 sample 50,823 (π = 0.001).
- Stage 2 + six retry seeds + one-ply fallback: **50,760 legal** (every proof game replayed in python-chess,
  0 failures), **0 illegal** (by design stage 2 can only prove legality), **63 unresolved** (0.124%; m_cpr 1 × 55,
  2 × 5, 3 × 3). Unresolved after stage 2: 507; the retries left 140, 105, 90, 82, 75, then 70; the fallback found 7.
- Estimate (m_cpr convention, + B_omit 6.64e39):
  - unresolved counted illegal: **4.821954e44**, SE 9.84e40, 95% CI [4.820025e44, 4.823884e44]
  - unresolved counted legal: **4.827627e44**, SE 6.62e40, 95% CI [4.826330e44, 4.828924e44] (= U of C38)
  - **95% interval covering both: [4.820025e44, 4.828924e44]**, i.e. 4.8245e44 ± 0.092%.
- Österlund's 4.823692e44 (95% ± 0.080%) lies inside. Our interval is for now 1.15× **wider** than his, because 63
  positions are unresolved (the pilot suggested ~9-18): they make a band of 5.67e41 (0.118% of L). Each unresolved
  position settled by proof moves one end by about 9.7e39/m (0.002%). If all 63 are settled, the interval shrinks to
  the sampling part, about ±0.027% (3× narrower than Österlund's), plus a little phase-2 variance for each one proved
  illegal (ESTIMATED from the run's own SEs).
- Relative variance per draw 16.909 (pilot 16.92); Tromp convention (m_full): [4.820027e44, 4.828926e44].
- Compute: 1,580 thread-hours (gen 18,653 thread-s, stage 1 3,316,940, stage 2 1,986,561, retries 328,572,
  fallback 39,221). Wall time 5 Dec 03:21 to 11 Dec 06:31, including the 6 Dec shutdown (6 h 42 min off) and the
  10 Dec stop (18:06-19:19).

## Course of the run, in brief (details: `experiments/027-big-run-progress/`, `LOG.md`)
- Phase 1 ended 8 Dec 19:40; phase 2 selected 50,823 at 19:49; stage 2 ran 8 Dec 20:01 to 10 Dec ~18:06.
- 10 Dec 00:43: the PC ran out of virtual memory (an Antigravity verifier at 29.7 GB); 20 stage-2 batches failed to
  start and 2 crashed (`027/incident_20261210_0043.txt`). As predicted from the code, the runner finished its queue
  and then exited with that exception (`OSError: [WinError 1455] The paging file is too small`, in `console.txt`)
  after the last batch at ~18:06.
- 10 Dec 19:19:41: the run was resumed (pid 6948; not by the sign-in task, whose log has no entry; who started it
  is not recorded). Phase 3 redid the 20 batches (19:19-19:26), then retries 19:26 to 04:03, fallback 04:03 to 06:29,
  replay and estimate by 06:31 on 11 Dec. Same code and binary hashes throughout.
- The 8 crashed positions were all proved legal in the retries, so the incident did not change the result.

## Next (see `experiments/040-post-run-checklist/POST_RUN_CHECKLIST.md`)
Independent verification (own replay of all 50,760 proofs, own recomputation of the estimate from the raw files),
settlement of the 63 unresolved positions (more search for proofs; the hard-position certifier of `039` for
illegality; each verdict re-checked by a second agent), then the pre-registered secondary analysis (`038`).
