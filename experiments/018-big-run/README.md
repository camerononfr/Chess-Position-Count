# Experiment 018: the resumable estimation pipeline and the big-run package (session 4, task 1d)

For the owner: **`RUN.md`** says how to start, watch, stop and resume the big run. This file describes the code.

## Files
- `pipeline.py`: the runner (`run` and `status` commands). Phases: (1) per chunk, generate with `cprgen` and run
  texel stage 1 on the survivors in small batches over a pool of single-thread texel processes; (2) select the
  stage-2 sample; (3) stage 2 (`proofgame -f -o`); (4) retries with random seeds; (5) replay every proof game in
  python-chess; (6) estimate.
- `estimate.py`: the estimator (also runnable alone). Formulas in its docstring.
- `big_run.json`: the pre-registered configuration of the big run. `run_big.cmd`, `status.cmd`: one-command
  launchers (Windows).
- Added in session 6: `retro.py` (one-ply predecessor generator for phase 4b), `stop_big.cmd`. Added in session 6b:
  `start_big_background.ps1` / `.cmd` (start or resume with no window), `autostart_install.ps1` /
  `autostart_remove.cmd` (the sign-in task). `crashtest_*`: the session-4 crash test.

## Session 6 and 6b: the version that is running (read this before the session-4 text below)
The big run started on 2026-12-05 runs this folder as of session 6, which changed the session-4 design here:
- **Stage 2 rule (CLAIMS C23, C25).** Stage 1 keeps `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`; stage 2, the retries and
  the fallback run texel from the bare FEN with `TEXEL_PATCH_EP=1` only. A stage-2 `illegal:` is never counted; a
  position counts as legal only with a proof game that replays in python-chess without null moves; everything else
  stays unresolved and is bounded both ways in the estimate.
- **Phase 4b (new):** a one-move-back fallback (`retro.py`) for positions still unresolved after the retries: up to 48
  predecessors × 5 min each; a proof of a predecessor plus the move is replayed again in phase 5.
- **Runner lock:** `outdir/runner.lock` (an OS lock held for the life of the process) refuses a second runner.
- **π = 0.001** (session 4 had 0.0005); `big_run.json` is version 2.
- Tests: `experiments/025-stage2-fix/`; independent review V-M (`experiments/007-spotchecks/M-session6-stage2-fix/`).
- **Session 6b:** the run stopped once when the console window Windows 11 had opened for it was closed; it is now
  started with `start_big_background.cmd` (hidden console) and a sign-in task resumes it after a restart
  (`experiments/026-big-run-stop/`). Progress check-ins: `experiments/027-big-run-progress/`.
- **Do not edit `pipeline.py`, `estimate.py`, `retro.py` or `big_run.json`, and do not rebuild `cprgen`/`texelutil`,
  while the run is going or before its results are verified.** The config guard refuses a changed configuration or
  binary, but changed Python code is only noted (`NOTE: code changed …` in `progress.log`) and would be used from
  the next resume on, which breaks the pre-registration.

The sections below are from session 4; they still hold except where the section above says otherwise.

## Design choices (and why)
- **Single-thread texel processes, small batches.** texel's own `-j N` keeps at most 2N positions in flight past the
  oldest unfinished one (`proofgamefilter.cpp:187`), so one slow position stalls every worker; on 12,000 survivors
  `-j 12` took as long as 12 separate `-j 1` processes on fixed shards, both dominated by the slowest part (LOG).
  A pool of 12 workers taking 200-position batches from a queue balances the heavy tail.
- **Chunks of fixed size with independent random streams** (xoshiro256** jump per chunk): a chunk's draws depend only
  on (seed, chunk), so any chunk can be redone alone after a crash and gives the same positions.
- **Atomic outputs.** Every file is written under a temporary name and renamed when complete; a chunk counts as done
  only when its `s1/cNNNNNN.done.json` exists. On restart the runner skips finished chunks and batches and redoes
  only what was in flight. Tested: a run killed twice and resumed gives byte-identical outputs to an undisturbed run
  (`crashtest_compare.txt`).
- **Stage-2 sample = independent Bernoulli(pi) selection** decided by SHA-256(s2_seed:seed:chunk:draw), fixed before
  any stage-2 result is seen; it needs no global shuffle and does not depend on timing.
- **Nothing is dropped.** A stage-1 batch that fails or times out is re-run position by position, and a position that
  still fails stays a candidate (`unknown: stage1-error`). A stage-2 batch that fails or times out keeps the results
  of its last complete pass; its unresolved positions become `unknown` and go to the retries; anything still
  unresolved at the end is an unknown in the estimate, bounded both ways.
- **Only replayed proofs count.** A `legal:` verdict whose proof does not replay in python-chess counts as unknown.
- **Priority.** `"priority": "below_normal"` runs texel at below-normal priority so the PC stays usable.
- **Config guard.** The runner refuses to resume with a different seed, chunk size, pi, stage-2 seed, retry seeds,
  texel switches, binary paths, binary SHA-256, or batch sizes. It may only increase `n_chunks`, which extends the run,
  and only before the stage-2 sample has been drawn.
- **Several chunks in flight** (`max_inflight_chunks`, 12 in the big-run config) and a cap per stage-1 batch (20 min by default, 40 min in the big-run config), so
  a single slow position (the pilot met one that ran > 10 min) never leaves the other workers idle for long.

## Verification
- Smoke test (3 × 3,000 draws, pi = 0.1): all phases ran; a deliberately killed stage-2 batch went through the
  retry path and was resolved; 48/48 proofs replayed; relative variance per draw 17.17 (session 3's model: 17.05).
- Crash test (4 × 15,000 draws): see `crashtest_compare.txt`.
- The 1e7-draw pilot (experiment 017) is a full run of this code.
- Independent review of `estimate.py`/`pipeline.py`: V-J (`experiments/007-spotchecks/J-session4/`). The estimator is unbiased, its variance formulas are correct and the unknowns interval is valid; all of its runner notes (stale selection, partial config check, read-only status, fsync, stage-1 `legal:`, replay parsing) are fixed. Its last note (compare binary hashes, not only paths) is fixed too: `config.json` records the SHA-256 of `cprgen` and `texelutil`, and a resume with a different build is refused.
