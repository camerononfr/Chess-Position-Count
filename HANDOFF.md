# Handoff

Read first, update last, every session. Last updated: 2026-12-11 17:50, session 6b (Claude): **the big run finished**
(11 Dec 06:31; result C39, `experiments/046-big-run-results/`; not yet verified; 63 unresolved stage-2 positions).
Before that: 2026-12-07 22:50, review session 2 (Claude): C36/C37/040
reviewed (`experiments/041-review-c36-c37/`; C37 CONFIRMED by own tests, C36 one proof gap, checklist 7 gaps; see the
section at the end). Before that: 2026-12-07 20:25, side session 3 (Gemini swarm): blind CV
pre-registration (`experiments/038-cv-preregistration/`, C36, V-R PASS), hard-position illegality certifier
(`experiments/039-hard-pos-certifier/`, C37, 18/18 certified, 0/120,938 legal FP, V-S PASS), and post-run checklist +
settlement tool (`experiments/040-post-run-checklist/`, V-R PASS); big run `D:\tools\runs\big9e8` completely untouched
and unread. Before that: 2026-12-07 14:58 progress check-in (`027`) and review session (Claude, `037`). Before that:
2026-12-05 12:45, session 6b (big run stop/resume, `experiments/026`, `027`).
Session briefs: `sessions/session-2.md`, `-3.md`, `-4.md` (the session-5, 6 and 6b briefs were chat messages; their
standing rules are below). Reports: `sessions/session-2b-report.md`, `-3-report.md`, `-4-report.md`, `-5-report.md`,
`-6-report.md`; session 6b has no report: its record is `LOG.md` (three 6b entries), `experiments/026` and `027`.

**Git and GitHub (from 2026-12-14)**: public remote `origin` = https://github.com/camerononfr/Chess-Position-Count. The working branch is `main`, which starts with one fresh commit; commits are authored `camerononfr` with GitHub's no-reply address, set in this repository's own git config (not global). The older local branch `master` keeps the pre-publication history (41 commits) and must never be pushed. Push only with the owner's OK.

**Standing rules from the owner's briefs, beyond `AGENTS.md`** (any agent working here follows them): installs on D:
only; nothing posted or submitted; edit `AGENTS.md` only with the owner's permission; one lead agent edits HANDOFF, LOG
and CLAIMS, and a claim is "verified" only if a second agent (subagent) that did not produce it re-checked it
(`sessions/session-4.md`); no heavy computation or verification while the big run is going (session-6 brief); commits
go to branch `master` of this local repo (there is no remote).

---

## Where we stand (one screen)

| Quantity | Value | Status |
|---|---|---|
| Österlund (texel `numlegal.md`) | 4.823692e44, 95% CI [4.819822e44, 4.827561e44] (±0.0802%) | published; recomputed (session 1); bias from known texel bugs ≤ 1.65e40 (C11, C12) |
| Tromp 2M, corrected for `Ranking.hs` e.p. omission | 4.822011e44, 95% CI [4.794514e44, 4.849508e44] | ESTIMATED, VERIFIED (C7) |
| Our 10^7 pilot (settled, 0 unknowns) | 4.823004e44, 95% CI [4.810653e44, 4.835355e44] (±0.256%) | ESTIMATED, VERIFIED by V-K1 (C21, C23) |
| Tromp `cpr` space | 8726713169886222032347729969256422370854716254 | COMPUTED; not a bound (C6) |
| `CountChess.hs` e7882b7 | 8727878536878208144190883427864082859392620550 | COMPUTED; upper bound PROVEN (C19: V-I; session-5 cross-model review = step-by-step reading + search) |
| Bishop-colour refinement | 5277601197936340248908216947114238374379880006 ≈ 5.2776e45 | COMPUTED, VERIFIED; upper bound PROVEN (C16 + C19) |
| **Big run, 9 × 10^8 draws, π = 0.001, session-6 stage-2 rule** | projected (C26): automatic interval 1.7-2.2× narrower than Österlund; 2.55-2.75× once the ~9-18 unresolved positions are settled by hand; ~3.5-5 days | **FINISHED 2026-12-11 06:31** (C39, `046`): 50,760 legal, 0 illegal, 63 unresolved of 50,823; L ∈ [4.820025e44, 4.828924e44] (±0.092%, 1.15× wider than Österlund until the 63 are settled); NOT yet verified |
| Exact reachable 3-man positions `D1(3)` | `3,888,250` (`3,895,474` for ≤ 3 men) | PROVEN + COMPUTED, VERIFIED by V-K2 (C24); 4 of 10 no-castling cells recomputed in session 6: all match |
| Exact reachable 4-man positions `D1(4)` | `1,027,108,846` (`1,031,004,320` for ≤ 4 men) | PROVEN + COMPUTED, VERIFIED by V-Q (C34); cross-model reviewed (037): e.p., castling and the ten pawnless 1-v-1 families recomputed exactly; the other 20 families' unreachable lists checked position by position |
| Pawns-at-home 32-man subset `D1_home(32)` | `25,452,174` | PROVEN + COMPUTED, VERIFIED by V-Q (C33); cross-model reviewed (037): own full BFS, identical numbers and 51-trap set |
| Best proven upper bound on legal positions | `1003885674753729960546325643446745282484163558` ≈ 1.0039e45 (2.08× Österlund) | PROVEN + COMPUTED, VERIFIED by V-P (C35, on C31-C32); cross-model reviewed (037): proofs re-derived, slices recomputed exactly |
| Claimed newer bounds (Antigravity swarm, 044/045; **not yet in CLAIMS, not cross-model reviewed**) | `044`: exact explicit superset `|R_2|` = `985277214587862047462011545154379649487140090` ≈ 9.8528e44 (2.04× Österlund; distinct D1 positions, no Bonferroni); `045`: rule B2 (at most one contact/knight/pawn check on the side to move) gives `R_3 ⊂ R_2`, `|R_3|` ≈ 7.825e44 **ESTIMATED only** (1M-sample projection; the exact count needs `045/post_run_job`, ~6-11 h on 12 threads, not run yet) | PROVEN (containment) + COMPUTED per their `SUMMARY.md`; verified inside the swarm; draft claim numbers C39-C43 collide with our C39: renumber from C40 when folding in |

**Level 1**: done. **Level 2**: the big run has finished (C39); verification and settlement of its 63 unresolved
positions are next. **Level 3**: `D1(3)`, `D1(4)` and the
pawns-at-home subset done (side session 2; cross-model reviewed). **Opportunity 3 (bounds)**: 1.0039e45 proven (C35).

---

## The big run (finished 2026-12-11 06:31; result in `experiments/046-big-run-results/`, C39)
- Started 2026-12-05 03:21:27 (+11:00, local time) by session 6 as a process outside the Claude session (WMI `Win32_Process.Create`):
  `cmd.exe /c ""C:\Users\eljay\Music\Chess Positions\experiments\018-big-run\run_big.cmd" detached"`, working
  directory `experiments\018-big-run`. Outdir `D:\tools\runs\big9e8`; config `experiments/018-big-run/big_run.json`
  (v2, pre-registered); code SHA-256 in `D:\tools\runs\big9e8\config.json` and in `progress.log`.
- **Session 6b**: at 08:52:28 the run stopped because the Windows Terminal window that Windows 11 had opened for its
  console (empty, since output goes to `console.txt`) was closed; nothing was lost. Resumed 09:05:38 with
  `start_big_background.ps1` (WMI, hidden console: no window) → cmd pid 712, interpreter pid 29436; code hashes
  unchanged. Details: `experiments/026-big-run-stop/README.md`, LOG session 6b.
- **Watch**: `experiments/018-big-run/status.cmd` (read-only) or `D:\tools\runs\big9e8\progress.log`; errors go to
  `D:\tools\runs\big9e8\console.txt`. **Stop**: `stop_big.cmd`. **Resume**: `start_big_background.cmd` (no window;
  refuses if a runner is already running; the lock also refuses a second runner). Owner instructions:
  `experiments/018-big-run/RUN.md`.
- **Risk**: Windows Update had a restart pending on 2026-12-05 (active hours 11:00-02:00), so Windows may restart the
  PC overnight; a restart stops the run. Only the owner changes that setting. **Auto-resume**: at the owner's request a
  scheduled task "ChessPositions big run - resume at sign-in" (since 09:33) runs `start_big_background.ps1` one minute
  after each sign-in; it does nothing if the run is going or finished; log `D:\tools\runs\big9e8_autostart.log`;
  remove with `autostart_remove.cmd` (do so after the run finishes). `stop_big.cmd` stops the run only until the next
  sign-in unless the task is removed. Tested on demand (`experiments/026-big-run-stop/test_autostart_output.txt`); the
  logon trigger worked for real on 6 Dec after a shutdown (resumed 16:05:40, one minute after sign-in).
- **Progress** (snapshot 2026-12-05 12:35, `experiments/027-big-run-progress/snapshot_20261205_1235.txt`): running,
  103 of 900 chunks, no errors. Slower than before the stop: 12.3 chunks/h (03:21-08:52) vs 8.8-9.3 since 09:45;
  median stage-1 thread-s per chunk 2,865 before, 3,620 after; several 24-82-min gaps behind a slow head batch. Cause
  not established (CPU competition fits the higher thread-s; not recorded between 09:30 and 12:35). ESTIMATED: phase 1
  ends Tue 8 Dec ~05:00 at the pre-stop rate, Wed 9 Dec ~02:00-07:00 at today's; whole run finished Wed 9 to Fri 11 Dec.
  **Latest (18:11, `snapshot_20261205_1811.txt`)**: 166 of 900, healthy, rate back to 11.7-12.5 chunks/h over the last
  3-6 h; phase 1 ends Tue 8 Dec ~05:00-16:40 (~09:00 likely); whole run most likely Wed 9 Dec evening (ESTIMATED).
  **22:18** (`snapshot_20261205_2218.txt`): 203 of 900, healthy; slower in the evening (8.7-9.7 chunks/h; other
  programs, mostly games, took 41% of the CPU); whole run most likely late Wed 9 to Thu 10 Dec morning (ESTIMATED).
  **6 Dec 08:42** (`snapshot_20261206_0842.txt`): 332 of 900, healthy; 12.3 chunks/h overnight with texel on ~11.5 of
  12 threads; phase 1 ends Tue 8 Dec ~07:00-15:40; whole run most likely Wed 9 Dec evening (ESTIMATED).
  **6 Dec 09:23-16:05: the owner turned the PC off; the sign-in task resumed the run at 16:05:40** (first real firing
  of the logon trigger; `experiments/027-big-run-progress/shutdown_20261206_output.txt`); runner pids now 29404/36688
  (cmd 10244). Cost ~8 h (6 h 42 min off, plus ~1 h 20 min with one worker while c000332's slow batch is redone).
  ESTIMATED: phase 1 ends ~Tue 8 Dec 19:30; whole run most likely Thu 10 Dec early morning.
  **7 Dec 07:28** (`snapshot_20261207_0728.txt`): 493 of 900, healthy, no further stop; 13 chunks/h overnight (the
  fastest so far); phase 1 ends ~Tue 8 Dec 14:00-16:30; whole run most likely around midnight Wed 9 / Thu 10
  (ESTIMATED).
  **7 Dec 14:58** (`snapshot_20261207_1458.txt`): 588 of 900, healthy, no further stop, no batch capped today; 12.7
  chunks/h since 07:28 (13 over the last 6 h); phase 1 ends ~Tue 8 Dec 12:00-16:00; whole run still most likely
  around midnight Wed 9 / Thu 10 (ESTIMATED).
  **7 Dec 20:30** (`snapshot_20261207_2030.txt`, `windows_20261207_2030.txt`): 645 of 900, healthy, no stop; slower
  from 16:10 to 20:25 (7.8 chunks/h: one capped batch, c000637, gave a 79-min head gap, and side session 3 used up to
  2 threads in that window; share of each not established); phase 1 ends ~Tue 8 Dec 16:00-20:30; whole run most
  likely Thu 10 Dec early morning (ESTIMATED).
  **7 Dec 23:51** (`snapshot_20261207_2351.txt`, `others_20261207_2351.txt`): 685 of 900, healthy, no stop, no new
  capped batch; 11.9 chunks/h since 20:30. An Antigravity agent session started two Python jobs for
  `experiments/041-lower-bound/` at 23:50 that run at Normal priority (above texel's BelowNormal) and take ~2 threads;
  that folder's number collides with the committed `041-review-c36-c37`. Phase 1 ends ~Tue 8 Dec 16:30-20:00; whole
  run most likely Thu 10 Dec early morning (ESTIMATED).
  **8 Dec 07:23** (`snapshot_20261208_0723.txt`, `others_20261208_0725.txt`): 771 of 900, healthy, no stop, no new
  capped batch; 11.4 chunks/h overnight (13 the night before). The Antigravity session worked through the night on
  `041-lower-bound` (latest job `bound_ub.py`, started 07:13 at Normal priority); at 07:24 other programs used 31% of
  the CPU and texel only ~8.3 of 12 threads. Phase 1 ends ~Tue 8 Dec 17:30-20:30; whole run most likely Thu 10 Dec
  morning (ESTIMATED).
  **8 Dec 16:15** (`snapshot_20261208_1615.txt`): 860 of 900, healthy, no stop; 10.0 chunks/h since 07:23; three more
  capped batches and one more position kept as candidate (normal); texel back to ~10.2 of 12 threads, no other Python
  job running. ~51,000 stage-2 positions expected. Phase 1 ends ~Tue 8 Dec 20:00-21:00; whole run most likely Thu 10
  Dec morning (ESTIMATED).
  **8 Dec 20:31-20:34** (`snapshot_20261208_2031.txt`, `s2_20261208_2034.txt`): **phase 1 complete at 19:40:47**
  (900,000,000 draws, 74,872,441 survivors, 50,801,071 candidates); phase 2 selected 50,823 (π = 0.001) at 19:49:11;
  **stage 2 started 20:01:36**, 12,706 batches of 4 positions; 165 finished by 20:34 (all rc 0, 26.8 s per position on
  finished batches). At that first-33-min rate stage 2 takes ~42 h (above the planned 22-39 h; other programs used
  ~17% of the CPU): ends ~Thu 10 Dec 10:00-16:00; whole run most likely Thu 10 Dec evening, range Thu morning to Fri
  11 Dec (ESTIMATED).
  **9 Dec 07:43** (`s2_20261209_0743.txt`, `snapshot_20261209_0743.txt`, `others_20261209_0746.txt`): stage 2 at
  2,832 of 12,706 batches (22.3%), all rc 0, longest batch 3,924 s; 267-288 batches/h over the last 1-6 h; 44.3 s
  per position on finished batches. The Antigravity session of `experiments/044-hybrid-bound/` (untracked) runs two
  jobs at BelowNormal, one CPU each. Stage 2 ends ~Thu 10 Dec 18:00-21:00; whole run most likely in the night Thu 10 /
  Fri 11 Dec (ESTIMATED).
  **9 Dec 16:16** (`s2_20261209_1616.txt`, `snapshot_20261209_1616.txt`): stage 2 at 5,087 of 12,706 batches (40.0%),
  all rc 0; 264 batches/h since 07:43; texel ~10.4 of 12 threads. Stage 2 ends ~Thu 10 Dec 20:30-22:30; whole run most
  likely early Fri 11 Dec (ESTIMATED).
  **9 Dec 21:22** (`s2_20261209_2122.txt`, `snapshot_20261209_2122.txt`): stage 2 at 6,584 of 12,706 (51.8%), all rc 0;
  293 batches/h since 16:16, the fastest so far. Stage 2 ends ~Thu 10 Dec 17:00-21:00; whole run most likely in the
  night Thu 10 / Fri 11 Dec (ESTIMATED).
  **9 Dec 23:46** (`s2_20261209_2346.txt`, `snapshot_20261209_2346.txt`, `memory_20261209_2350.txt`): 7,178 of
  12,706 (56.5%), all rc 0; longest batch now 6,411 s (cap 7,200). Free RAM 9.9 GB: an Antigravity verifier for the
  untracked `045-two-king` (`clean_twoking_fast.exe`) holds 9.6 GB and grows ~0.5 GB/h; watch it if it keeps running.
  Stage 2 ends ~Thu 10 Dec 18:30-21:00 (ESTIMATED).
  **10 Dec 07:49** (`s2_20261210_0749.txt`, `snapshot_20261210_0749.txt`, `memory_20261210_0749.txt`,
  `incident_20261210_0043.txt`): 9,594 of 12,706 batches (75.5%), ~300 batches/h. **Incident at 00:43: the PC ran
  out of virtual memory** (Antigravity's `clean_twoking_fast.exe` at 29.7 GB) and 22 stage-2 batches failed: 20 with
  no output (b07475-b07502), 2 with run errors (b07496, b07497; 8 positions recorded as unknown, which phase 4 retries).
  The rest of stage 2 continues. EXPECTED from the code: the runner exits with a traceback once its queue is done
  (~Thu 10 Dec 18:00), before phases 4-6.
  For a fresh check-in run `experiments/027-big-run-progress/snapshot.ps1` (read-only, ~1 min; saves a new file) and,
  during stage 2, `experiments/027-big-run-progress/s2_rate.ps1` (read-only, seconds).
- **Done (10-11 Dec)**: the runner finished its queue at ~18:06 on 10 Dec and exited with the stored exception
  (`OSError: [WinError 1455]`, in `console.txt`), as predicted. The run was resumed at 19:19:41 (pid 6948; not by the
  sign-in task, whose log has no entry; who started it is not recorded), redid the 20 batches, ran retries (507 → 70
  unresolved), the fallback (7 proofs), the replay (50,760 proofs, 0 failed) and the estimate: "all phases complete"
  at 06:31:16 on 11 Dec. The 8 crashed positions were all proved legal by the retries. Result: C39, `046`. The sign-in
  task still exists (harmless: it does nothing once the run is finished); remove it with `autostart_remove.cmd` when
  the owner agrees.
- **Interim from phase 1 (CLAIMS C38, `experiments/043-phase1-interim/`, 8 Dec 21:00, not yet verified)**: U =
  4.827627e44 ± 0.0269% (95%), the estimate if every candidate were legal, hence an estimate of an upper limit on L;
  the final estimate is U minus the candidates stage 2 finds illegal. Phase 1 is internally consistent (chunk spread,
  no shift across the stop or the shutdown, rates match the pilot); Österlund's 4.823692e44 is 0.08% below U
  (z = +1.89), i.e. consistent with ~0.08% illegal candidates (pilot: 0.035%). Folder numbered 043 because 042 was
  suggested to the owner for renaming the untracked `041-lower-bound`.
- **Do not edit `pipeline.py`, `estimate.py`, `retro.py`, `big_run.json` or rebuild `cprgen`/`texelutil`** until the
  results are verified: the config guard refuses changed config or binaries, but changed Python code is only noted in
  `progress.log` and would run from the next resume on, breaking the pre-registration.
- **Do not run heavy verification while it runs** (it slows the run and inflates its timings). Light reading, writing
  and proofs by hand are fine.
- When `progress.log` says "all phases complete": copy `results/estimate.txt` and `estimate.json` into a new
  experiment folder, verify (own replay of all proofs, own recomputation of the estimate from the raw files, as V-J/V-M
  did), and work on the unresolved positions (list in `estimate.json` → `unknowns`; each worth ≈ (N/n)/(π m) of L).
  A stage-2 position can count as illegal only by a written proof verified by a subagent (as #13); `estimate.py` has
  no input for that yet: add an explicit, separately proved list rather than editing results.

## Environment (unchanged since session 2b)
- Windows 11 Home 10.0.26300; i5-12400F (6 cores / 12 threads); 31.8 GB RAM. Free disk: C: ~13 GB, D: ~1.7 TB.
- Git 2.56.1 (+ Git Bash), Node v26.12.1, PowerShell 5.1. GitHub API reachable (read-only use only; no `gh`).
- Project folder is a git repo (branch `master`); `external/` is git-ignored (D3); both clones are shallow.

## Installs (all on D:; remove everything by deleting `D:\tools`)
| What | Where | Size |
|---|---|---|
| WinLibs GCC 16.2.0 (UCRT, posix, seh) with CMake 4.4.4, Ninja 1.13.2 | `D:\tools\winlibs\mingw64` (add `bin` to PATH for texel binaries) | 924 MB |
| GHC 9.8.4 | `D:\tools\ghc\ghc-9.8.4-x86_64-unknown-mingw32` | 3.2 GB |
| cabal-install 3.10.2.0 + store (split, splitmix, **random-1.3.1**) | `D:\tools\cabal`, `D:\tools\cabal-store` | 68 MB + 1.2 GB |
| uv 0.13.12, CPython 3.12.16, venv with python-chess 1.11.2 | `D:\tools\uv`, `D:\tools\uv-cache`, `D:\tools\python`, `D:\tools\venv` | ~120 MB |
| texel build (texelutil, texelutiltest) from `external/texel` b1883f8 | `D:\tools\builds\texel` | 41 MB |
| Tromp native build (countChess, noproms, cpr, legal, randomRs) | `D:\tools\builds\cpr` | 80 MB |
| (2b) patched texel, switches `TEXEL_PATCH_EP`, `_NFI`, `_PROM*` (D4) — unchanged since 2b | `D:\tools\src\texel-patched`, `D:\tools\builds\texel-patched` | 50 MB |
| (4) our generator `cprgen.exe` (built from `experiments/016…/cprgen.cpp`) | `D:\tools\builds\cprgen` | 0.8 MB |
| (5) exact 3-man solver `solve3.exe` (built from `experiments/023…/solve3.cpp`) | `D:\tools\builds\solve3` | 0.1 MB |
| (4) PyMuPDF in a separate scratch venv | `D:\tools\tmp\pdfvenv` | small |
| (4-6) run outputs: pilot (331 MB), session-4 and session-6 test runs (`s6_*`), **big run `big9e8` (~30 GB when done)** | `D:\tools\runs\` | |
| scratch | `D:\tools\tmp` (`s3\`, `s4\`, `vh\`, `vi\`, `vj\`, `vk2\`, `s6\`, `vm\`) | ~1.5 GB |

Tool notes: `cprgen` builds its tables in 1.6 s and uses ~1 GB RAM. Use single-thread texel processes (`-j 1`) fed with
small batches; texel's own `-j N` stalls on one slow position (`proofgamefilter.cpp:187`). Python:
`D:\tools\venv\Scripts\python.exe -I`; scripts that use multiprocessing on Windows need an `if __name__ == '__main__':`
guard (spawn re-imports the script). In this environment the shell turns `\\` into `\` inside heredocs: write Python
edit scripts with backslashes via the file tools. A process started from the Claude shell lives in the session's job
object; start long runs with WMI `Win32_Process.Create` (outside any job) **with a hidden window**
(`Win32_ProcessStartup.ShowWindow = 0`, as `start_big_background.ps1` does): without it Windows 11 hands the console to
a Windows Terminal window, and closing that window kills every process in it (session 6b).
**Stage-2 rule (C23, C25)**: stage 1 with `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`; stage 2, retries, fallback from bare
FENs with `TEXEL_PATCH_EP=1` only; a stage-2 `illegal:` is never trusted; only replayed proofs (no null moves) count.

---

## Done in session 6 (details: `LOG.md`, CLAIMS C19/C23/C24 notes, C25, C26, `sessions/session-6-report.md`)
- Spot checks of session 5 (`experiments/024-session6-review/`): (a) the "never trust stage-2 illegal" rule was not in
  the code; now it is (C25). (b) #13 proof: no gap; positive controls (bishop moved off h3 → legal, replayed).
  (c) C24: 4 of 10 no-castling cells recomputed with own code, all match; 3 new unreachables hand-checked.
  (d) C19's session-5 review was a step-by-step reading plus a counterexample search (recorded).
- Stage-2 fix in `experiments/018-big-run/` (+ `retro.py`, one-ply predecessor fallback, runner lock, null-move check),
  tested (`experiments/025-stage2-fix/`: path test, fallback resume, smoke, crash killed twice, lock test, 10^6-draw dry
  run 276/276 proved), reviewed by V-M (`experiments/007-spotchecks/M-session6-stage2-fix/`: PASS WITH NOTES, all notes
  handled, follow-up PASS). RUN.md, run_big.cmd, stop_big.cmd, big_run.json (π = 0.001) updated. Big run started.

## Open problems / caveats to remember
- Every texel stage-1 `illegal:` verdict is trusted, not independently proved (C11/C12 bound the known caveats).
- `Legality.hs`, `classifier.mjs`, and `cprgen.cpp` cheap rules are assumed sound (large empirical checks, no formal proof).
- C9-type positions (legal, true last move a double push with a usable e.p.) stay unresolved under the new stage 2
  (the C9 witness: stage 2 with and without NFI, and fallback, all fail). They only widen the interval.
- The fallback tries ≤ 48 predecessors in square order (efficiency, V-M note 5).
- Phase 1 finalizes chunks in order with ≤ 12 in flight, so one slow stage-1 batch at the head (up to the 40-min cap,
  then position by position) can leave the other workers idle once the 11 chunks behind it are done (c000064 took 27
  min at the head; the idle time this caused was not measured). Costs time only; the pre-registered code is not
  changed mid-run.
- The last 10k-pilot unknown (`1Q2B3/P1B3p1/qr1PPrNb/Nr4p1/4nQ2/1B2RBP1/1k3b2/nb1K2rb w - -`) is still unknown.
- The texel issue draft (`experiments/012`) remains unsubmitted (owner's call).

---

## Single next task (session 7)
0. **The big run has finished (11 Dec 06:31)**: items 1-2 below are done or obsolete. Next, with the owner's go-ahead:
   remove the sign-in task; run the `040` checklist (independent replay and recomputation by an agent that did not build
   the pipeline); settle the 63 unresolved positions (more proof search; `039` certifier for illegality; each verdict
   re-checked by a second agent); then the `038` secondary analysis and the Level-2 write-up.
1. **Check on the big run**: save a snapshot (`experiments/027-big-run-progress/snapshot.ps1`, read-only) and add its
   finding to that README; it covers `status`, `progress.log`, `console.txt`, the rate and the sign-in task's log
   (`D:\tools\runs\big9e8_autostart.log` shows whether the task restarted the run). If it stopped (restart, update, crash), resume it with
   `start_big_background.cmd` (a stopped run loses at most the work in flight). Do no heavy computation while it runs.
   When it has finished, remove the sign-in task (`autostart_remove.cmd`).
2. While it runs (light work only): prepare the post-run analysis: a script that verifies the results independently
   (replays, estimate from raw files) and a format for hand-proved stage-2 illegal positions (with subagent
   verification), so the ~9-18 unresolved positions can be settled and the estimate recomputed.
3. When it finishes: verify, settle the unresolved positions, write up the Level-2 result.
4. *(After the run, or if the owner allows it during the run at low priority)*: `D1(4)` (Level 3). (Since done by
   side session 2: C34, verified by V-Q and the review session within stated limits.)

## Research direction after the run (owner's choice, 2026-12-08; NOT started: start only when the owner says so)
The owner wants a new method rather than more compute: the original idea "formula for every combination of pieces,
minus what is not legal", taken as far as it goes, then a small sampled correction. Status: CONJECTURED (an idea,
untested). Where each kind of subtraction gets to (shares of Tromp's space from C15, ESTIMATED; shares are of cpr's
urposition multiset, so the counts are approximate; legal ≈ 5.5%):

| what is subtracted | count left | vs the true count (≈ 4.82e44) |
|---|---|---|
| nothing (Tromp's rankable space) | 8.73e45 | 18× |
| proven so far (C16, C19, C35) | 1.004e45 | 2.1× |
| every simple static rule of C15, exactly (8.26% of the space survives them) | ≈ 7.2e44 | ≈ 1.5× |
| plus texel stage 1 (mostly the pawn/capture "proof kernel"; 2.06% of the space is illegal only by "No proof kernel") | 4.83e44 (U, C38) | ≈ 0.05-0.08% too many |

Plan, each step a result of its own:
1. **Exact count** (not a Bonferroni bound) of the positions passing all simple static rules. Every exact intermediate
   count is a new proven upper bound. Start from the ray decomposition of distant checks in
   `experiments/036-further-exclusions/soundness_proof_5b.md` (Lemma 2.1) and the pawn-column DFA of C35; the obstacle
   is that the rules interact, which is why 033/036 used Bonferroni inequalities.
2. **Make the pawn/capture feasibility countable.** Check first which inputs texel's ProofKernel really uses
   (CONJECTURED: pawn structure and material, perhaps bishop colours and castling, not the other pieces' squares). If
   so, a DP over files and pawn structures might count it exactly; that would bring the formula to within ~0.1%.
3. **Hybrid estimate.** Sample uniformly from the formula's set (a counting DP gives an exact uniform sampler: walk it
   choosing each branch with probability proportional to its count), classify the draws, estimate the small illegal
   share q left over, and report L = S·(1 − q̂) with S exact. The error then scales with q, not with Tromp's 5.5%
   legal share, so far fewer draws give the same precision.
Limit: the last ~0.05-0.08% (about 2-4e41 positions) are illegal for reasons only a per-position search finds, so this
gives a near-exact count, not an exact one. Proven lower bounds are separate work (`experiments/041-lower-bound`, an
untracked Antigravity session's folder). The owner may try the idea personally first; do not act on it without the owner.

---

## Side session (2026-12-06, Gemini swarm — background research while big run runs)

Completed without touching `experiments/018-big-run/`, `D:\tools\runs\big9e8/`, or `AGENTS.md` (strictly `<= 2` threads
at `BelowNormal` priority; zero third-party installs; nothing posted). All outputs independently verified **PASS** by
`V-N` (`experiments/007-spotchecks/N-side-session-exp/REPORT.md`) and `V-O` (`O-side-session-docs/REPORT.md`).

- **Upstream confirmation of C9/C10 (`experiments/028-side-research/upstream_github_20261206.txt`, V-N PASS)**: On
  `peterosterlund2/texel#10` (opened 2026-12-04), Peter Österlund confirmed both bugs on `2026-12-05T13:10:27Z`
  (comment `#7438524486`, 2M unaffected, checking `rndfen` before pushing fixes; `master` still `b1883f8ddf`). Recorded
  in `CLAIMS.md` C9/C10.
- **Overlooked ideas & 2025–2026 literature (`notes/overlooked-ideas.md`, `experiments/028-side-research/`, C29, V-O PASS)**:
  None of Österlund (`4.8237e44`), C16+C19 (`5.2776e45`), or C24 (`D1(3) = 3,888,250`) has been superseded in
  2025–2026. Ranked 20 overlooked ideas, led by: (1) **Exact 5-zone local-check (`~2.03e45`) + Bonferroni-2 distant-ray
  proven upper bound (`~1.245e45`, 4.2× below C16+C19, ~2.6× above $L$)** whose exact `cpr` counts also yield a
  zero-ranker 3-feature control variate (`R^2 = 35.57%` = `1.552×` free Stage-1 speedup); (2) **Proof-Kernel +
  Local-Routing CP-SAT/DFS certificate tool** for settling the ~9–18 post-big-run unknowns (all `18/18` of `17_illegal`
  + `#13` fit this pattern); (3) **Stage-1 `8 * 2^30` node-cap tuning** (`proofgamefilter.cpp:299`, provably sound);
  (4) **2-second exact 32-man pawns-at-home count** (`28,627,830` parity cap) and **first no-promotion CI estimate**.
- **Next-run sound pre-filters (`experiments/029-sound-prefilters/`, C27, V-N PASS)**: Four formally proven C++ rules
  (`N1–N4`, `252–267 µs/pos`; compiled binary at `D:\tools\builds\prefilters\prefilters.exe`, V-N fresh binary at
  `D:\tools\tmp\vn\prefilters_fresh.exe`) achieve **`0 / 216,173`** false rejections across all legal corpora +
  `0 / 2,020` adversarial proof games, reject **`93.21%`** of Stage-1 illegals (`92.97%` pure OOS chunks `10..19`,
  `30.0%` of `cprgen` survivors), and save **`23.79%` NET** Texel Stage-1 CPU time (`1.312×` speedup; OOS `21.80%`,
  `1.279×`), exposing the `1.40%` missed `No proof kernel` tail consuming `23.39%` of Stage-1 CPU.
- **Next-run sampling design (`experiments/030-sampling-design/`, C28, V-N PASS)**: Confirmed `big_run.json` `π = 0.001`
  is near minimax-optimal (`π_mm = 0.00102–0.00124`). Discovered **Three-Phase Sampling** (`cprgen` P0 → `texel` S1 P1
  at `π_1* ≈ 4%` → `texel` S2 P2: **`1.79–1.84×`** total CPU speedup standalone; **`2.41–2.45×`** adding Phase-1
  survivor stratification + Stage-2 pawn stratification, giving `3.71–4.45×` vs Österlund in 4 days), which
  multiplicatively amplifies C27's 93%-illegal pre-filter (`3.22×` already at 75% S1-illegal removal). Confirmed BC
  unranker should be skipped (`<= 3.2%` total gain); pre-S1 `1/m` thinning saves `+1.16%`.
- **Exact `D1(4)` design (`experiments/031-exact-4man-design/`, C30, V-O PASS)**: Complete verified blueprint (not run):
  exact static `S_4 = 1,035,488,528` matching NULP `A318266(4) = 125,246,598`, Syzygy, and `28/28` Lippold cells;
  proved $D_4$ invalid ($\Psi \times \Phi$ `4×` $\implies$ `Arch A-LR` `83.3 MB` @ 2b / `333.3 MB` @ 1B); calibrated
  **`~1.5–4.5 min`** on 10–12 threads (`< 1 GB` RAM) + 7-layer V-K2 verification plan.
- **Short-paper draft (`notes/writeup-draft.md`, `experiments/032-writeup-checks/`, V-O PASS)**: Publication-grade
  outline grounded strictly in `CLAIMS.md` (`C1–C26`) + `texel#10`, with epistemic labels and a `[PENDING]` placeholder
  slot for the running `9e8` big run (`C26`).

### Side session 2 (2026-12-06/07, Gemini swarm — exact bounds, 32-man pawns-at-home, exact D1(4), Task 5b)

Completed while `experiments/018-big-run/` and `D:\tools\runs\big9e8\` ran untouched (verified still running on PIDs
`29404`/`36688` with 12 `texelutil` workers at session end; strictly `<= 2` shared threads at `BelowNormal` via
serialized compute tokens; zero third-party installs; zero `.exe` in repo; nothing posted; `AGENTS.md` untouched). All
outputs independently clean-room verified **PASS** by **V-P** (`experiments/007-spotchecks/P-side2-bounds/REPORT.md` &
`task5b/REPORT_5b.md`) and **V-Q** (`experiments/007-spotchecks/Q-side2-exact/REPORT.md`):

- **Tasks 1–3 — Exact Local 5-Zone & Bonferroni-2 Proven Upper Bounds (`experiments/033-local-bonf2-bound/`, C31–C32, V-P PASS)**:
  - Reproduces C16+C19 (`5277601197936340248908216947114238374379880006` `head`) digit-for-digit with exclusions off.
  - **Local 5-zone (`BC + adjK + local`, all 18 cases, `head`)**: **`2030499442804832780088023891810912606375283274`**
    (`2.030499e45`, `-61.53%` vs C16+C19; milestone `adjK`: `4735430525600860361070962444772954321814133520`).
  - **Bonferroni-2 (`case 000` Bonf-2 + 17 `local`, `head`)**: **`1253672175393175264176293409666205043346097466`**
    (`1.253672e45`, `4.2097×` below C16+C19, `6.9619×` below Tromp `head`, `2.599×` Österlund).
  - Clean-room Signed-IE C++ + pure-Python `int` verification: `506/506` Task 1 + `170/170` Task 2 exact matches,
    `98/98` brute-force, 1M MC `[-1.73, +1.05]` SE, `0/216,173` legal fails, line-by-line `soundness_proof.md` audit PASS.
- **Task 4 — Exact 32-Man "Pawns-at-Home" Count (`experiments/034-pawns-at-home-32man/`, C33, V-Q Mission A PASS)**:
  - **`D1_home(32) = 25,452,174`** (`12,727,457` WTM + `12,724,717` BTM; `22,709,838` non-check + `1,371,168`
    `w_in_check` + `1,371,168` `b_in_check`; `25,452,225` candidates minus **`51`** exact 1-ply retro-blocked traps;
    BFS max depth `29`, `202,339,241` directed edges). Closed-form formula (`formula_count.py`) and exhaustive FIDE BFS
    (`bfs_pawns32.cpp`) match byte-for-byte across all `648` rook-state and `64` castling cells; V-Q clean-room PASS.
- **Task 5 — Exact 4-Piece Reachable Count `D1(4)` (`experiments/035-exact-4man-count/`, C34 + C30 correction, V-Q Mission B PASS)**:
  - **`D1(4) = 1,027,108,846`** (`WTM = BTM = 513,554,423`; `1,026,864,320` NC + `159,794` C + `84,732` EP; `U_4 =
    8,379,682`, `GAP_FINAL = 0`, `|R_4| + |U_4| = 1,035,488,528 = S_4`); cumulative **`D1(<= 4) = 1,031,004,320`**.
  - **Critical V-Q clean-room catch**: Layer 3 Arch A ($\Phi$-only, `3,612` kk) discovered & proved the **40-position
    $\Psi$-asymmetry theorem** (`KRPvK, KRRvK, KQRvK, KRvKN`, `10` full each, unreachable $\Psi$-mirrors of `O-O+`/`O-O-O+`
    landings), refuting C30's `4×` symmetry claim and correcting `035` from `1,027,108,886` → `1,027,108,846` under full
    Arch A. Also found `4` unique depth-3 `KBPvK` unreachables (`8/8/1Pk5/8/B7/1K6/8/8 b - -` + mirrors) and `30` six-man
    double-capture positions. All 7 verification layers PASS with `100%` Arch A state-by-state set identity across all
    `1,035,488,528` states (`|VQ \ 035| = 0, |035 \ VQ| = 0`).
- **Task 5b — Further Countable Exclusions (`experiments/036-further-exclusions/`, C35, V-P Task 5b PASS)**:
  - Surveyed 45 candidates (`survey_report.md`), then proved, computed, and clean-room verified (`200/200` exact integers)
    **Module 1 (`A2` all-18 Bonf-2: `1.245134e45`)** + **Module 2 (`Mode B` 7-role Pawn-Column Chain DFA, $w_M+b_M \le 4$
    on `case 000`: `9.895107e44`, sub-$10^{45}$ on `case 000`)**, establishing the new best proven upper bound on $|L|$:
    **`1003885674753729960546325643446745282484163558`** (**`1.003886e45`**, **`-19.92%`** vs C32, **`5.257×`** below
    C16+C19, **`8.694×`** below Tromp `head`, **`2.081×`** Österlund!) and lifting the zero-ranker 5-feature CV to
    **`R² = 0.4546` (`1.834×` VR)**. Survey also identifies 2-king `B2` (*no local double+ STM check*, `-20.3%`) + `Mode B`
    ($w_M+b_M = 5$) as a future path to `~7.8e44` (`~1.62×` Österlund).

---

## Review session (2026-12-07, Claude) — cross-model review of C27-C35

Full report: `experiments/037-review-c27-c35/README.md` (own code throughout; raw outputs in its sub-folders).
- **C35** (1.0039e45): CONFIRMED. Proof read line by line, Mode B re-derived (no gap); own counter reproduces 036's
  logged per-square slices: 12 exact integers (a1 (0,1) U/S1/S2/B2_fail, ...) and all 14 a1 U_fail slices modulo
  three ~62-bit primes, incl. the wM+bM = 4 slices (82% of the subtraction); own Mode B predicate passes 594,147
  legal low-capture positions. Minor doc note: rule B2 is argued in `survey_report.md`, not in
  `soundness_proof_5b.md` (not used in the bound).
- **C31-C32**: CONFIRMED (exclusions are contact checks on the non-mover's king; Bonferroni direction right).
- **C34** (D1(4)): CONFIRMED for everything checked (38/38 integers: e.p., castling, ten pawnless 1-v-1 families
  incl. depth 2, 120 certificate replays; the other 20 families' saved 1-ply-unreachable lists checked position by
  position: only label differences in KBPvK — C1-descendants, and 4 positions C34 calls 1-ply that are depth 2).
  Not counted exhaustively: the 20 other families' totals (66% of positions).
- **C33** (25,452,174): CONFIRMED by an own full BFS (identical numbers and trap set).
- **C27** (N1-N4): CONFIRMED (proofs + code read; 0 rejections on 791,413 legal positions from own biased games).
- Possible follow-up (not started): exhaustive independent counts for the 20 remaining 4-man families (C1, depth ≥ 2),
  and S1/S2 recounts of C35's larger Mode B slices (needs a faster event counter than mine).

---

## Side session 3 (2026-12-07, Gemini swarm — blind CV pre-registration, hard-position certifier, post-run checklist)

Completed with **zero** reads, listings, or contact of any kind with `D:\tools\runs\big9e8` and zero edits to
`experiments/018-big-run/` or `AGENTS.md` (strictly `<= 2` shared threads at `BelowNormal` priority via compute tokens;
RAM `< 2 GB`; zero third-party installs; zero `.exe` in repo; nothing posted). Out-of-tree static binaries live at
`D:\tools\builds\cv038\cv_scan.exe` (`b60b80b2...`) and `D:\tools\builds\cert039\cert_engine.exe` (`7bf3c18f...`). All
three deliverables independently clean-room verified **PASS** by **V-R** (`experiments/007-spotchecks/R-side3-cv-checklist/REPORT.md`)
and **V-S** (`experiments/007-spotchecks/S-side3-certifier/REPORT.md`):

- **Task 1 — Blind Pre-Registered Secondary Control-Variate Analysis (`experiments/038-cv-preregistration/`, C36, V-R PASS)**:
  - Frozen `PREREGISTRATION.md` (`c4848e0b...`), `prereg_params.json` (`c975cdf3...`), `cv_scan.cpp` (`9bb22a69...`),
    `apply_cv.py` (`7b41533e...`), BOM-free `SHA256SUMS.txt` (`13/13`).
  - 4-feature exact-`cpr` model **`C3_p0_3f_B2o17_4f`** (`Z_U_pass_000`, `Z_S1_pass_000`, `Z_S2_pass_000`, `Z_B2_o17`,
    exact integer numerators from C31/C32/C35 `cpr` counts; $\beta_0$ fixed solely on `pilot1e7` settled): `pilot1e7`
    10-fold OOS **`R² = 0.46117`** (**`1.8559×`** Phase-1 VR; settled `4.825126e44 ± 4.6429e41`, $\chi^2_4 = 1.048, p = 0.902$);
    Tromp 1M external OOS **`R² = 0.45959`** (**`1.8505×`** VR; `4.813188e44 ± 1.4541e42`, $\chi^2_4 = 6.476, p = 0.166$).
    Projects `big9e8` settled 95% CI half-width **`±0.0228%–0.0256%`** (**`3.13×–3.52×`** narrower than Österlund).
  - V-R caught 3 Round-1 items (Lemma 3 Condition (i) missing cross-term for $|\mathcal{U}| \ge 2$, empty `{}`/`[]` JSON
    cert hole, BOM in `SHA256SUMS.txt`), all fixed and re-verified (`14,642`-FEN clean-room `python-chess` parity `0.000e+00`).
- **Task 2 — General Hard-Position Illegality Certifier (`experiments/039-hard-pos-certifier/`, C37, V-S PASS)**:
  - Formally proved (`proofs.md` `4f37325b...`), zero-hardcoding 4-layer solver (`cert_engine.cpp` `b9d4aca7...`, `certify.py`
    `35e9995c...`, clean-room pure-Python/`python-chess` `verify_cert.py` `7f21a875...`, BOM-free `SHA256SUMS.txt` `25/25`).
  - Certifies **`18 / 18`** target hard illegals (Pilot `#13` + ALL 17 in `external/texel/doc/17_illegal.txt`) in
    **`4.616 s`** with **100% bit-exact `C++ == Python` kernel and node counts** in `verify_cert.py` (`18/18 PASS`;
    `10/10` own + `12/12` V-S fault injections rejected), **`0 / 116,287`** own + **`0 / 120,938`** independent V-S false
    illegals across all known-legal corpora and adversarial games, and honest **`UNKNOWN`** on the 10k-pilot unknown.
  - V-S Round-1 audit caught **4 real mathematical soundness bugs** (3 witnessed by freshly replayed 36–66 ply legal games)
    + 2 L6/L4 rigor items + exact `ExactStateKey` hygiene; all 6 fixed and re-verified PASS.
- **Task 3 — Complete Post-Run Checklist & Standalone Settlement Tooling (`experiments/040-post-run-checklist/`, V-R PASS)**:
  - Copy-paste-ready 5-phase `POST_RUN_CHECKLIST.md` (`cfdcd202...`) synced verbatim with `018`, `038`, and post-V-S `039`
    (`16/16` cross-repo hashes verified on disk, `19/19` PowerShell blocks, `12/12` Python ASTs, `90/90` paths).
  - Strictly read-only `estimate_settled.py` (`66385751...`) + shared `settled_unknowns_schema.json` (`1fcd875c...`, shared
    with `038/apply_cv.py`): reproduces C21 & C23 bit-for-bit on unmodified `D:\tools\runs\pilot1e7`, verifies live
    `cert039-v1` interop on `039/certificates_18.json`, and rejects `33/33` own + `30/30` V-R fault injections.
  - Ready to execute verbatim as soon as `big9e8`'s `progress.log` reports `"all phases complete"`.

---

## Review session 2 (2026-12-07, Claude) — cross-model review of C36, C37, 040

Full report: `experiments/041-review-c36-c37/README.md`.
- **C37 certifier: CONFIRMED** within the tests: 0 ILLEGAL on 7,300 known-legal near-miss positions (17 of 18
  targets); texel found no proof for any of 290 certifier-ILLEGAL perturbations, but did for 50 of 72
  certifier-UNKNOWN ones. Not done: exhaustive 3-man check (infeasible with this engine), few-capture bug-class games
  (`c37/tight_games.py`, ready to run).
- **C36 CV: ISSUE (gap)** — unbiasedness holds only if the 033/036 exact counts are counts of exactly the predicate
  cv_scan evaluates; this is checked only statistically, ~10x too coarsely for the big run's claimed precision, and
  the gates would pass a bias of ~2-3 SE. Before quoting the CV result as "3.1-3.5x narrower", either prove/check
  that parity exactly (e.g. on a countable sub-family) or report it as conditional.
- **040 checklist: 7 gaps** (`checklist_notes.md`). Apply before using it: run Track A on certified unknowns too and
  HALT on any A/B conflict; positive controls for certifier verdicts; wrap Track A1 in a timeout; use the next free
  experiment number (not 041) for the results folder.
