# 026: why the big run stopped at 08:52 on 2026-12-05, the fix, and the resume (session 6b)

The owner found the big run stopped: no `python.exe` or `texelutil.exe`, last `progress.log` line 08:49:25 (`gen
c000079`). This folder holds the diagnosis, the test of the fix, the resume, and the consistency check of the resumed
chunks. All times are local (+11:00).

## Files
| file | what |
|---|---|
| `diagnose.ps1` → `diagnose_output.txt` | read-only evidence: processes, disk, memory, run files, event logs (System, Application, crash events, resource exhaustion, Defender, AppModel-Runtime), pending-restart indicators |
| `other_apps_check.py` → `other_apps_check_output.txt` | did another agent act at 08:52? (Codex agent log, Antigravity files, this Claude session's tool calls; times and categories only) |
| `test_hidden_launch.ps1` → `test_hidden_launch_output.txt` | test of the fixed launch with a harmless stand-in (cmd → venv python → console child `ping`) |
| `resume_launch_output.txt` | output of `experiments/018-big-run/start_big_background.ps1` when it resumed the run |
| `consistency_check.py` → `consistency_check_output.txt` | resumed chunks vs the 68 chunks finished before the stop |
| `post_resume_status.txt` | processes, per-worker CPU and log tail after the resumed chunks finished |
| `test_autostart.ps1` → `test_autostart_output.txt` (`_v1`: same test on the launcher before its last edit) | the sign-in task: temporary stand-in copy end to end, then the real task on demand while the run goes |
| `test_finished_guard.ps1` → `test_finished_guard_output.txt` | the launcher starts nothing once a run has finished; real task re-run with the final launcher |

## Cause (COMPUTED from the saved logs; the closing itself is inferred, see below)
- The run was started at 03:21:27 by session 6 through WMI (`Win32_Process.Create`) with no startup information. On this
  Windows 11 PC a new console is handed to **Windows Terminal** (default terminal): at **03:21:27.274** (the second of the
  start) the AppModel-Runtime log shows a new Windows Terminal container (= a Windows Terminal window). Because all output
  went to `console.txt`, that window showed nothing. Session 6 checked that the run was outside the Claude session's job
  object, but not whether it had a window.
- The texel workers inherit that console (the pipeline starts them with `BELOW_NORMAL_PRIORITY_CLASS` only).
- The last write of any worker: **08:52:28.572** (`s1/tmp_c000070/b00392.out.tmp`; eleven partial outputs written in the
  same 0.3 s). The Windows Terminal container was **destroyed at 08:52:28.614**, 42 ms later (another process had been
  added to it at 08:50:30, e.g. a new tab). Closing a console window sends `CTRL_CLOSE_EVENT` to every process attached
  to it; the default handler ends each one at once with no Python traceback. That explains the observed pattern: cmd,
  both python processes and all 12 texel workers gone at the same instant, `console.txt` identical to `progress.log`
  (no error), no crash event.
- Ruled out by the same logs: reboot (last boot 2026-12-03 16:16), crash (no Application events 1000/1001/1002/1026
  today), memory (no Resource-Exhaustion events; 15.5 GB RAM free), disk (D: 1.7 TB free), Defender (no events),
  sleep (only a display-on transition at 08:47:21), and the other agents (`other_apps_check_output.txt`): the Claude
  session's last tool call before the stop was at 03:31:13 (a wait that ended 03:37:41) and its next at 08:57:30; Codex's
  agent log between 08:40 and 08:56 has only model-list requests and config reads, no command; Antigravity wrote no
  file between 08:40 and 08:53:33 (window state, after the stop).
- Who or what closed the window is not recorded; most likely it was closed by hand as an empty-looking terminal window
  (the PC came back into use at 08:47:21). A new Windows Terminal window opened at 08:52:31 and closed at 08:56:16.
- Data: nothing lost or damaged. Finished batch outputs are written to `.tmp` and renamed when complete, so at the stop
  68 chunks were done, chunks 68-70 had 415, 415 and 391 finished batches (1, 0 and 11 partial), chunks 71-79 had their
  generator files and inputs only.

## Fix
- `experiments/018-big-run/start_big_background.ps1` / `.cmd` (new): start or resume `run_big.cmd detached` through WMI
  **with a hidden console window** (`Win32_ProcessStartup.ShowWindow = 0`); refuses to start if a runner is already
  running. With a hidden window the console stays with the classic console host and is not handed to Windows Terminal,
  so there is no window to close.
- Test (`test_hidden_launch_output.txt`): stand-in chain cmd → python → python → `ping`; the console host (`conhost.exe`)
  has no visible window, no Windows Terminal process or container appeared, the console child ran in the same hidden
  console, the processes are in session 1 and outside the Claude session's job object.
- No change to `pipeline.py`, `estimate.py`, `retro.py`, `big_run.json` (code hashes unchanged, so the pre-registration
  stands). `run_big.cmd` gained two comment lines; `RUN.md` now says to resume with `start_big_background.cmd`, explains
  this stop, and notes the pending Windows Update restart.
- A restart or sign-out still stops the run. `diagnose_output.txt` shows Windows Update has a restart pending
  (`RebootRequired` present; notification "Reboot_Engaged_Important" at 08:47:01) and active hours are 11:00-02:00, so
  Windows may restart the PC between 02:00 and 11:00. The Windows setting was left alone (the owner's); instead, at the
  owner's request, a sign-in task now resumes the run (next section).

## Automatic resume at sign-in (added at the owner's request: "Yes, add it")
- `experiments/018-big-run/autostart_install.ps1` registers the per-user task **"ChessPositions big run - resume at
  sign-in"** (no admin rights needed or used): trigger at logon of JAMES\eljay, 1-minute delay; action
  `conhost.exe --headless powershell.exe … start_big_background.ps1 -LogFile D:\tools\runs\big9e8_autostart.log`
  (headless console host, so the task opens no window); interactive, limited rights; 10-minute limit; one instance;
  runs on battery too. `autostart_remove.cmd` deletes it.
- `start_big_background.ps1` gained `-LogFile`, a "finished" guard (starts nothing if `progress.log` contains "all phases
  complete"), `-OutDir` (only for testing that guard) and `-StandIn` (test mode: a harmless cmd + ping started the same
  way). `stop_big.cmd` now says that the task restarts the run at the next sign-in.
- Tests (all passed): `test_autostart_output.txt`: a temporary copy of the task in stand-in mode, started on demand, made
  the stand-in through WMI (parent WmiPrvSE) in session 1, in no job object, without a window and without any Windows
  Terminal event; the stand-in outlived the task (so the task's limit cannot stop the run); task result 0; temporary
  task deleted. The real task, started on demand while the run was going, logged "already running", started nothing,
  result 0, the run's python pids unchanged, no Windows Terminal event. `test_finished_guard_output.txt`: a fake
  finished output folder → "finished, nothing started"; an unfinished one → falls through to "already running"; the
  real task with the final launcher → "already running".
- Not tested: the logon trigger itself (it needs a sign-out or restart, which would stop the run). Windows' automatic
  sign-in after an update restart is not disabled by policy and the per-user opt-out key is absent; whether it is
  actually on was not determined, so after an update restart the run resumes either at that automatic sign-in or at the
  owner's next sign-in.
- Later (2026-12-06): the logon trigger worked in practice. The owner turned the PC off at 09:23:37; after sign-in at
  16:04:37 the task resumed the run at 16:05:37-40 with a hidden console and no Windows Terminal window
  (`experiments/027-big-run-progress/shutdown_20261206_output.txt`).

## Resume
- 09:05:38: `start_big_background.ps1` (run from the Claude session's PowerShell) → cmd pid 712 → venv launcher 24480 →
  interpreter 29436; `progress.log`: `start/resume … (pid 29436)`, code and binary hashes identical to the 03:21:27
  start, `phase 1: 832 of 900 chunks to do`; config guard passed; no Windows Terminal event; 12 texel workers at
  below-normal priority (priority 6), CPU load 100%.
- Consistency (`consistency_check_output.txt`, exit 0, "problems: none"): the 68 chunks finished before the stop are
  exactly 0..67; each chunk is logged as finished once; the five chunks finished after the resume (68-72; 68-70
  straddle the stop, mixing batches finished before and after it) each have 10^6 draws, stage-1 lines = survivors =
  generator count with the same FENs in the same order, statuses summing to the survivors, and survivors, candidates,
  illegal count and candidate fraction within 2.3 sd of the 68 earlier chunks (largest |z| 2.24).
- `post_resume_status.txt` (09:27:49): process chain 712 → 24480 → 29436 alive, console host with no visible window, no
  Windows Terminal event since the resume, 12 texel workers at BelowNormal, CPU load 100%; `status`: 73 of 900 chunks,
  12.0 chunks/hour (including the stop), about 68.7 h of phase 1 left; `console.txt` has nothing beyond `progress.log`.
- Side effect (timing statistics only): a chunk's `s1_thread_seconds` counts only the time after the last start, so
  c000068-c000070 record 1,124, 0 and 198 thread-s although they cost about as much as the others (~2,700); the total
  in `estimate.json` will be low by roughly 6,000-8,000 thread-s (~0.3% of the ~2.7 million expected for phase 1).
  The estimate itself does not use it.
- Work lost: the batches in progress at 08:52:28 (12 partial outputs, including c000068's slow batch b00164, which then
  took 09:05:38-~09:24 after the resume) plus the 13-minute gap.
