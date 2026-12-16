# Experiment 025: the session-6 stage-2 fix to the big-run pipeline, and its tests

Lead: Claude (session 6). The code is in `experiments/018-big-run/` (`pipeline.py`, `estimate.py`, new `retro.py`);
this folder holds the tests and their saved outputs. Why the fix is needed and why it is sound:
`experiments/024-session6-review/README.md`, section 1(a); CLAIMS C25.

## What changed in `experiments/018-big-run/`
- **Stage 1 unchanged**: `texelutil -j 1 proofgame -f` with `texel_env` = `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`.
- **Stage 2, retries and fallback** run with a second environment, `texel_env_s2` (required config key; the runner
  refuses to start if it sets `TEXEL_PATCH_NFI`), and get **bare FENs** (6-field FEN only; stage 1's kernel is not
  passed on), as session 5 proposed (C23).
- **A stage-2 `illegal:` is never trusted**: `s2_task` rewrites it to `unknown: info: untrusted-stage2-illegal <reason>`
  and asserts that no stage-2 line is `illegal`; `main` asserts it again; `estimate.py` counts anything that is not a
  replayed `legal` as unknown. Retries replace a line only by a `legal:` line.
- **New phase 4b, one-ply predecessor fallback** (session 5 proposed it for C10-type traps; implemented here with our
  own predecessor generator `retro.py` instead of session 5's `texelutil revmoves` construction, which listed no
  un-castling moves in my test and, in session 5's script, put an e.p. victim on the destination square and left a
  castled rook in place; retro.py also adds the predecessors that differ only by an unused e.p. square or by castling
  rights the last move removed, which the C9 witness needs): for each position still unresolved after the retries, every predecessor Y
  (in retro.py's deterministic order, at most `fb_max_preds` = 48) gets its own stage-2 run (`fb_timeout` = 300 s);
  the first Y whose proof, extended by the last move, replays to the position gives a `legal:` line, which phase 5
  replays again like every other proof. Resumable per predecessor.
- Config guard: new keys `texel_env_s2`, `fb_max_preds`, `fb_timeout` are pinned on resume; an outdir started by the
  pre-session-6 pipeline is refused; SHA-256 of `pipeline.py`, `estimate.py`, `retro.py` is recorded in `config.json`
  and a change on resume is logged (not refused).
- `big_run.json` v2: `texel_env_s2`, `s2_pi` 0.0005 → **0.001**, fallback caps; seed, chunks, stage-1 settings unchanged.
  `run_big.cmd` gained a `detached` mode (output to `D:\tools\runs\big9e8\console.txt`); new `stop_big.cmd`.

## Tests (all outputs saved here)
| test | what it checks | result |
|---|---|---|
| `test_stage2_paths.py` → `test_stage2_paths_output.txt` | the real phase functions on hand-picked positions: 5 of the 23 NFI-artifact pilot unknowns fed as their real stage-1 lines (with NFI kernel), pilot #13, the C10 and C9 witnesses, 2 ordinary candidates; and the estimator on a fabricated texel `illegal` line | **PASS**: inputs to stage 2 are bare 6-field FENs; the 5 pilot positions and 2 ordinary ones legal + replayed; texel says `illegal: No proof kernel forced: wxLB` on the (legal) C10 witness in every pass, the pipeline records it as `unknown: … untrusted-stage2-illegal …`, the fallback then proves it (predecessor 4 of 5, `exf7` capturing a knight) and phase 5 replays it; #13 stays unknown (140 predecessors, 48 tried); the C9 witness stays unknown (2 predecessors incl. the one with e.p. square d6, both unproved; also unproved with NFI=1); the estimator counts (texel illegal, unknown, legal with failed replay) as 3 unknowns |
| `fallback_resume_test.py` → `fallback_resume_test_output.txt` | phase 4b resumes after a crash inside a position (final and the running predecessor's files deleted) | **PASS**: same final line for all 3 fallback positions |
| `smoke.json` → `smoke_console.txt`, `smoke_progress.log`, `smoke_estimate.txt`, `smoke_status.txt` | all phases end to end (3 × 3,000 draws, π = 0.1), and the read-only `status` command | **PASS**: 41 selected, 41 legal, 41/41 replayed, estimate written; `status` prints the new retry/fallback counters |
| `crash_test.py`, `crash_cfgA/B.json` → `crash_test_output.txt`, `crash_{A,B}_progress.log`, `crash_B_console.txt` | run A undisturbed; run B killed twice (`taskkill /F /T`: runner, texel, replay workers), once in phase 1 (1 chunk done, 5 stage-1 batch outputs of unfinished chunks on disk) and once in phase 3 (3 of 21 stage-2 batches done), then resumed | **PASS**: 35 files byte-identical (`gen/*.surv.*`, `s1/*.s1.txt`, `s2/selected.tsv`, every `s2/batches/*/final.txt`, `results/s2_results.txt`), `estimate.txt` identical (timing line excluded), `replay.tsv` identical as a set. No unknowns arose, so retries/fallback were not under a kill here (covered by the fallback resume test) |
| dry run (`dryrun.json` = `big_run.json` with seed 20261206, 1 chunk, π = 0.005) → see below | the exact big-run settings at scale, timing for the projection | see below |
| `lock_test.py` → `lock_test_output.txt` (after V-M's finding 1; first attempt `lock_test_output_attempt1.txt` failed only because the test called `stop_big.cmd` with a forward-slash working directory) | on copies of the files: a second runner on the same outdir; `stop_big.cmd`; resume | **PASS**: the second runner exits at once with "another runner is already working …" while the first keeps running; `stop_big.cmd` stops the runner and every texel process; the resumed run matches the final-code smoke run in all 19 files and the estimate |

**Code versions.** The first targeted test, smoke, crash and dry runs used the code as of the dry run (SHA-256 of
`pipeline.py` `dfbea3a3…`). After V-M's review (`experiments/007-spotchecks/M-session6-stage2-fix/REPORT.md`: PASS WITH
NOTES, no blocker) the final code adds: null moves rejected in both replays (finding 2), the runner lock (1), an
exception guard in the fallback (4), hashes logged at every start and fallback time in the estimate (6), and a tidier
`stop_big.cmd` (7). On the final code I re-ran the targeted path test (`test_stage2_paths_output.txt`; the first run is
kept as `test_stage2_paths_output_v1.txt`), the fallback resume test, the smoke test (`smoke_final_console.txt`,
`smoke_final_progress.log`; estimate identical to the first smoke run) and the lock test: all PASS. The crash test and
the dry run were not repeated: the later changes do not touch the resume logic or the timing.
Known limitation (V-M finding 5): the fallback tries at most 48 predecessors in square order; on random-game positions
the true predecessor was beyond the 48th in 26 of 60 cases. Efficiency only; texel's stage-2 first step said `illegal:`
on 0 of the dry run's 56,678 candidates (V-M), so the fallback should rarely be needed.

## Dry run (10^6 draws) and projection
**Dry run** (`dryrun_console.txt`, `dryrun_progress.log`, `dryrun_estimate.txt`; raw `D:\tools\runs\s6_dryrun`): the
exact big-run settings (12 workers, batch sizes, caps, retries, fallback) on one chunk of 10^6 draws with another seed
(20261206; the big run's seed 20261205 was not used, so no big-run data were seen before the run's settings were fixed)
and π = 0.005 instead of 0.001 (276 stage-2 positions instead of ~56, for a usable timing sample). Started as a process
outside the session (WMI), like the big run. The machine was otherwise idle. **PASS**: all phases, 12.6 min wall;
83,435 survivors (0.0834/draw), 56,678 candidates; stage 1 **32.0 ms per survivor** (thread time; pilot 40 ms under
load); stage 2 **276 positions, all 276 legal and replayed, 0 unresolved**, **18.4 s per position** (pilot with the
old stage 2: 40.1 s), batch times median 58 s, max 380 s; estimate 4.845306e44, 95% CI [4.806337e44, 4.884276e44]
(±0.80% from 10^6 draws; Österlund's 4.823692e44 inside); relative variance per draw 16.84 (pilot 16.92).

**Projection** (`projection_s6.py` → `projection_s6_output.txt`; ESTIMATED; model as C22/C23, inputs from the dry run
and the pilot; it reproduces session 5's numbers when given session 5's inputs) for 9 × 10^8 draws, 12 threads:
- stage 1: 2.3 days (32 ms/survivor, idle PC) to 2.9 days (40 ms, pilot); stage 2 at π = 0.001 (E[n] = 50,762):
  0.9 days (18.4 s/position) to 1.6 days (33.3 s, the pilot's batches without unresolved positions, V-M) or 2.0 days
  (40.1 s, pilot overall); retries and fallback on the ~10-20 expected unresolved positions: usually a few hours (pilot
  retries averaged 45 s per position), worst case ~20 h with 18 unresolved positions (each: ≤ 2 h stage-2 batch,
  ≤ 6 × 1 h retries, ≤ 48 × 5 min fallback, 12 in parallel; V-M: ~70 h at the upper-limit rate). **Total ≈ 3.5-5
  days** on an otherwise idle PC; more if the PC is used heavily.
- precision at π = 0.001: sampling alone ±0.0269% (2.98× narrower than Österlund's ±0.0802%). With the unresolved rate
  between Österlund's 0.017% and our pilot's 0.035% (pooled pilot + dry run: 1/3,127 = 0.032%), the automatic result
  (unresolved left unknown, bounded both ways) has full width 0.073%-0.093%, **1.7-2.2× narrower than Österlund**; if
  those ~9-18 positions are afterwards proved illegal by hand (as #13 was), ±0.029%-0.032%, **2.55-2.75× narrower**.
  If the unresolved rate were at the pooled 95% upper limit (0.15%), the automatic interval would be 0.22% wide (1.4×
  wider than Österlund's) and 1.85× narrower once settled.
- **π choice: 0.001** (as the owner asked unless the tests gave a reason not to). The tests give none: stage 2 is
  cheaper than projected in session 5, so π = 0.001 costs ~1-2 days of stage 2 and leaves the total within ~4-5.5
  days. Doubling to 0.002 would add ~1-2 days for 2.58× → 2.76× (settled) and 1.78× → 1.82× (automatic); not worth it.

## Commands
- Targeted test: `D:\tools\venv\Scripts\python.exe -I test_stage2_paths.py D:/tools/runs/s6_paths`, then
  `... -I fallback_resume_test.py D:/tools/runs/s6_paths`.
- Smoke: from `experiments/018-big-run`: `... -I pipeline.py run ../025-stage2-fix/smoke.json`; `... pipeline.py status ../025-stage2-fix/smoke.json`.
- Crash: `... -I crash_test.py` (outdirs `D:\tools\runs\s6_crash\{A,B}`).
- Dry run: started like the big run, as a process outside the session (WMI `Win32_Process.Create`) running
  `python -I pipeline.py run …\025-stage2-fix\dryrun.json` in `experiments/018-big-run`, console
  `D:\tools\runs\s6_dryrun_console.txt`, outdir `D:\tools\runs\s6_dryrun`.
- Projection: `... -I projection_s6.py > projection_s6_output.txt`.
- Environment: Windows 11, i5-12400F (6 cores / 12 threads), python-chess 1.11.2 (`D:\tools\venv`), texel-patched
  (b1883f8 + session-2b patch v3, `D:\tools\builds\texel-patched\texelutil.exe`), cprgen (session 4).
