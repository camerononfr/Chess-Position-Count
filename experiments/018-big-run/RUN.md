# The big run (9 × 10^8 draws): how to watch it, stop it, resume it

Prepared in session 4; **updated in session 6** (stage-2 fix, π = 0.001, detached start) and **6b** (start with no
window, after the first start was stopped by closing its window). Session 6 started the run; the exact start time and
command are in `LOG.md` (session 6 entry) and in the first line of `D:\tools\runs\big9e8\progress.log`; every resume
adds a `start/resume` line there.

## What it does
It draws 900 million random positions from Tromp's space, throws out the impossible ones with fast proven rules,
runs texel's quick illegality check (stage 1) on the ~75 million survivors, then runs texel's full proof search
(stage 2) on a random 1-in-1,000 sample of the ~51 million remaining candidates (~51,000 positions), retries the ones
texel cannot settle with six random seeds, tries a one-move-back search on what is still open, replays every proof
game, and writes an estimate with a 95% interval. Everything is fixed in advance in `big_run.json` (seed 20261205;
draw seed and stage-2 seed cannot change once the run has started).

Session-6 rule (CLAIMS C23, C25): stage 1 runs with texel's two bug fixes on (`TEXEL_PATCH_EP`, `TEXEL_PATCH_NFI`);
stage 2, retries and the one-move-back search run from the bare position with `TEXEL_PATCH_NFI` off. In that mode a
stage-2 "illegal" from texel is not reliable, so the run never counts it: a stage-2 position counts as legal only with
a proof game that replays in python-chess, otherwise it stays "unresolved" and the interval allows for both outcomes.

## How long and how much (session-6 measurements, `experiments/025-stage2-fix/`)
| part | estimate (this PC, 12 threads) |
|---|---|
| generating + stage 1 (900 chunks of 1 million draws) | **2.3-2.9 days** (32 ms per survivor measured on an idle PC; 40 ms in the busier pilot) |
| stage 2 (~51,000 positions) | **0.9-1.6 days** (18 s per position in the dry run, 33 s in the pilot's batches without unresolved positions; up to 2 days at the pilot's overall 40 s) |
| retries + one-move-back search + replays + estimate | usually a few hours (pilot retries averaged under a minute per position); worst case ~20 h with 18 unresolved positions, ~3 days if unresolved positions were 4× more common than expected |
| **total** | **about 3.5-5 days** of continuous running (more if the PC is used heavily or many positions stay unresolved) |
| disk | ~30-40 GB on D: (in `D:\tools\runs\big9e8`) |

The texel processes run at below-normal priority, so the PC stays usable, but heavy use of the PC slows the run.
Keep the PC from sleeping (Settings → System → Power → Screen and sleep → "Never" for sleep when plugged in); sleep only
pauses the run, but a restart or a Windows update stops it (see "Stop and resume"). On 2026-12-05 Windows Update had a
restart pending and active hours were 11:00-02:00, so Windows may restart the PC between 02:00 and 11:00: in Settings →
Windows Update you can pick the restart time. **Since 09:33 on 2026-12-05 a scheduled task resumes the run by itself**
after a restart (see "Automatic resume after a restart").

## Watch progress
- Double-click `status.cmd` in this folder (read-only; safe at any time). It shows chunks done (of 900), draws,
  survivors, candidates, stage-2 batches done, retry and fallback counters, an hours-left estimate for phase 1, and the
  last log lines.
- Or open `D:\tools\runs\big9e8\progress.log` (one line per finished chunk, every ~4-5 minutes in phase 1).
- Since 09:05 on 2026-12-05 the run has no window at all (started with `start_big_background.cmd`); errors, if any,
  go to `D:\tools\runs\big9e8\console.txt`. (The first start at 03:21 did get a window: Windows 11 opened a Windows
  Terminal window for it, showing nothing, and closing that window at 08:52 stopped the run. See
  `experiments/026-big-run-stop/`.)

## Stop and resume
- To stop: double-click `stop_big.cmd` (stops the runner and all its texel processes). Nothing finished is lost. The
  sign-in task (below) starts it again at your next sign-in or restart; to keep it stopped, also run
  `autostart_remove.cmd`.
- To resume (after stopping, a crash, a power cut, a Windows update or a restart): double-click
  **`start_big_background.cmd`**. It starts the run in the background with no window (nothing to close by mistake),
  prints the start time, and says so if the run is already going. The run then continues where it stopped.
- Alternative: `run_big.cmd` runs it in a visible window that prints one line per finished chunk; **closing that window
  stops the run**. If the run is in fact still going, `run_big.cmd` only prints "another runner is already working …"
  and changes nothing (a lock file prevents two runners; tested), so it is safe to try.
- Finished work is never redone. Every result is written to a temporary file and renamed only when complete; at most
  the chunks or batches that were in progress are redone (minutes in phase 1; at most 2 hours for one stage-2 batch).
- Tested in session 6: a run killed twice (once in stage 1, once in stage 2) and resumed produced byte-identical files
  and estimate to an undisturbed run (`experiments/025-stage2-fix/crash_test_output.txt`).
- Before restarting after a crash, make sure no `texelutil.exe` is left over (Task Manager → Details), or run
  `stop_big.cmd` first.

## Automatic resume after a restart (session 6b, at the owner's request)
- A Windows scheduled task, **"ChessPositions big run - resume at sign-in"** (Task Scheduler → Task Scheduler Library),
  runs `start_big_background.ps1` one minute after you sign in, with no window. After a restart the run therefore
  continues by itself: right after a Windows Update restart if Windows signs you in automatically ("use my sign-in info
  to automatically finish setting up after an update"), otherwise as soon as you sign in.
- If the run is already going, or has finished ("all phases complete" in `progress.log`), the task does nothing. Each
  firing adds one line to `D:\tools\runs\big9e8_autostart.log`.
- The task only starts the run; the run is not part of the task, so the task's 10-minute limit never stops it.
- Remove the task: double-click `autostart_remove.cmd` (it does not stop a run that is going). Re-install:
  `powershell -NoProfile -ExecutionPolicy Bypass -File autostart_install.ps1`. Tests:
  `experiments/026-big-run-stop/test_autostart_output.txt`, `test_finished_guard_output.txt`.
- Remove it once the run has finished (not urgent: it starts nothing then).
- It has worked for real: on 2026-12-06 the PC was turned off at 09:23 and the task resumed the run at 16:05, one
  minute after sign-in (`experiments/027-big-run-progress/shutdown_20261206_output.txt`). Each shutdown still costs the
  time the PC is off, plus up to about an hour and a half if a slow batch was in progress (it is redone from scratch).

## When it finishes
`progress.log` ends with "all phases complete". Results: `D:\tools\runs\big9e8\results\estimate.txt` (summary) and
`estimate.json` (all numbers, including the list of unresolved positions). Nothing is sent anywhere. Start the next
Claude session and point it at that folder; it will copy the results into the repo, verify them and write them up.

## What the result will and will not show (projection, `experiments/025-stage2-fix/projection_s6_output.txt`)
- Sampling error after 9 × 10^8 draws: ±0.027% (95%), three times smaller than Österlund's ±0.080%.
- Expected unresolved stage-2 positions: ~9-18 (rate 0.017%-0.035%). Left unresolved, the 95% interval is about
  0.07%-0.09% wide, **1.7-2.2× narrower than Österlund's**. If those few positions are afterwards proved illegal by
  hand (as session 5 did for pilot #13), ±0.029%-0.032%, **2.5-2.75× narrower**. The run's data stay valid: settling
  them later needs only `estimate.py`-level arithmetic, nothing is re-run.
- If unresolved positions turned out much more common (worst plausible case ~0.15%), the automatic interval would be
  about 0.22% wide, 1.4× wider than Österlund's, until they are settled (1.85× narrower once settled).

## If something goes wrong
- `console.txt` shows a Python error and `progress.log` stops: run `start_big_background.cmd`. If it stops at the same
  place every time, leave it stopped and tell the next session (the message and `progress.log` are enough).
- `progress.log` stops with no error anywhere and no `python.exe`/`texelutil.exe` running: the processes were ended from
  outside (a closed window, a restart, a sign-out). Run `start_big_background.cmd` (after a restart the sign-in task
  should already have done so; `D:\tools\runs\big9e8_autostart.log` shows whether it fired).
- A line "stage 1: batch … failed (rc=timeout); running its 200 positions one by one" is normal: a batch hit its
  40-minute cap and is redone position by position; a position that still times out is kept as a candidate.
- "config mismatch …" or "refusing to mix runs": `big_run.json` was edited after the start; undo the edit.
- A texel problem with one position never stops the run: the position is kept (as a candidate or an unresolved one)
  and logged.

## Fixed settings (pre-registered in `big_run.json`, version 2 of session 6)
draws: seed 20261205, 900 chunks × 1,000,000 draws (chunk c uses its own random stream, so chunks are independent);
stage 1: patched texel with the C9/C10 fixes (`TEXEL_PATCH_EP=1`, `TEXEL_PATCH_NFI=1`), single-thread processes in
batches of 200, 40-min caps; stage 2: each candidate selected with probability **0.001**, decided by SHA-256 of
(stage-2 seed 2, seed, chunk, draw), bare FENs, `TEXEL_PATCH_EP=1` only, batches of 4, 2-hour cap; retries: seeds 1-6,
one hour each; one-move-back search: up to 48 predecessors × 5 min per position; only proof games that replay in
python-chess count as legal; a stage-2 "illegal" is never counted; unresolved positions are bounded both ways, never
dropped. (Session 4's version had π = 0.0005 and passed stage 1's settings to stage 2; it was never started.)
