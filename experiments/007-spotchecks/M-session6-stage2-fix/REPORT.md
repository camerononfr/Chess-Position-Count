# V-M report: independent review of the session-6 stage-2 fix (session 6)

Transcribed by the session-6 lead, verbatim, from V-M's final message: V-M's tool refused to let the subagent write
this file. V-M's scripts and their outputs (`vm_*.py`, `vm_*_output.txt`) in this folder are V-M's own files.

---

**Verdict: PASS WITH NOTES.** There is nothing that must be fixed before starting the run. I found no way for stage 2, the retries or the new fallback (phase 4b) to make a candidate count as illegal, and no way for a proof to be credited to the wrong position. I could not write `REPORT.md`: the tool refused it for a subagent, so this message is the report. Every script and output I mention is saved in `C:\Users\eljay\Music\Chess Positions\experiments\007-spotchecks\M-session6-stage2-fix\`; scratch files are in `D:\tools\tmp\vm\`.

`pipeline.py` changed during my review (03:07). The tests and the dry run used the earlier version; the only difference is a null-move check (finding 2), which I re-checked.

## Findings

1. **SHOULD-FIX: nothing stops a second runner on the same outdir.** There is no lock in `pipeline.py` (`Ctx.__init__` lines 48-104, `main` 602-625); `LOCK` only coordinates threads inside one process.
   - **What happened in my test:** I started a second runner 3 s after the first. Both crashed within seconds with `PermissionError` at `os.replace` (pipeline.py:213).
   - **No corruption:** a clean resume afterwards gave files byte-identical to a single-runner reference.
   - **Why it matters:** the big run will have no window. If the owner double-clicks `run_big.cmd` to "resume" it while it is still going, the run stops and nobody notices. `RUN.md` says to run `stop_big.cmd` first only "after a crash".
   - **Fix:** an exclusive lock file in the outdir, or at least a line in `RUN.md`: always run `stop_big.cmd` before `run_big.cmd`.
2. **SHOULD-FIX, already fixed by the lead during my review: proofs containing null moves passed the replay check.**
   - python-chess's `parse_san` accepts `--`, `Z0`, `0000` and `@@@@` as null moves. In the tested code, `replay_one` accepted the proof `-- e5` for an unreachable position, and `fallback_one` built such a proof from a fake texel answer.
   - texel never prints these tokens, and none of the 3,213 real proofs I replayed contain one.
   - The lead's fix (pipeline.py:469-473 and 526-530) rejects all four tokens, and the fixed `replay_one` still accepts all 326 real proofs from the dry run, smoke run and path test.
3. **NOTE: the saved tests used the earlier `pipeline.py`.** The test runs record SHA-256 `dfbea3a3…`; the final file is `d156838c…`. Re-run the 80 s smoke test, or say this in `025-stage2-fix/README.md`.
4. **NOTE: `fallback_one` has no exception guard** (pipeline.py:447-451). If python-chess or `retro.py` raised on one odd position, phase 4b would fail on every resume until the code is changed. I found no input that triggers it.
5. **NOTE: the fallback tries only part of the predecessors.** It stops at 48, in square order (pipeline.py:454). On 60 random-game positions, `retro.py` always listed the true predecessor, but in 26 of them it came after position 48 (median 100 predecessors). This costs efficiency only, and the fallback will rarely be needed (see the 0/56,678 result below).
6. **NOTE: record-keeping gaps.**
   - `estimate.py` leaves fallback time out of its timing line (lines 129-134 and 162).
   - The code hashes go into `config.json`, which is overwritten at every start; `progress.log` records them only when they change.
7. **NOTE: `stop_big.cmd` prints a harmless error.** The venv's `python.exe` starts a second Python process; the filter matches both. `taskkill /T` on the first kills the whole tree (tested on copies), and the second `taskkill` then prints "ERROR: The process … not found".
8. **NOTE: projection and RUN.md.** The arithmetic in `projection_s6.py` reproduces exactly. Three adjustments:
   - **Stage-2 time:** the pilot's batches without unknowns averaged 33.3 s per position, against 18.4 s in the dry run. That gives 0.9-1.6 days at π = 0.001, inside the stated 0.9-2.0.
   - **Worst-case tail:** retries plus fallback could take up to 20 h with 18 unresolved positions and 70 h at the upper-limit rate (77 positions). RUN.md says "at most ~16 h"; the pilot's retries averaged 45 s, so the usual tail is short.
   - **RUN.md wording:** at the 0.15% upper-limit rate the automatic interval is 0.222% wide, 1.4× wider than Österlund's. RUN.md's "about as wide as Österlund's" understates that.
9. **NOTE: π = 0.001 is reasonable.** It costs about 0.45-0.8 extra days. In return the "settled" interval is 11% narrower (21% if the unresolved rate is at its upper limit) and the automatic interval 4% narrower. It also doubles the positions to settle by hand, from about 9 to about 18.

Items 1-6 of your brief otherwise check out:
- **Environments:** stage 1 gets `TEXEL_PATCH_EP=1` and `TEXEL_PATCH_NFI=1`. Stage 2, retries and fallback get only `TEXEL_PATCH_EP=1`, even when the parent environment sets every switch in any letter case. I checked this on real child processes.
- **Config guard:** it refuses a missing `texel_env_s2`, NFI set for stage 2, a pre-session-6 outdir, and changed pinned keys. A code change is allowed and flagged.
- **Run scripts:** the detached start works with the planned quoting and a path with spaces, tested on a copy of `run_big.cmd`.
- **Disk:** about 28 GB for 900 chunks, with 1.7 TB free.

## What I re-ran
| check | result |
|---|---|
| Own replay of every `legal:` line in the dry run, s6_paths, smoke run and crash runs A and B (null moves rejected, own castling-rights tracking, e.p. only if a legal capture exists, attribution checked against `selected.tsv`) | **PASS**: dry run 276/276, agreeing with `replay.tsv`; smoke 41/41; A and B 41/41 each; s6_paths 7 proofs plus 1 fallback proof and 1 predecessor proof. No `illegal` status in any stage-2, retry or fallback file |
| Dry-run estimate recomputed from the raw files with exact `Fraction` arithmetic | **PASS**: selection identical (276), largest difference from `estimate.json` 1.7e-16; L = 4.845306e44, interval [4.806337e44, 4.884276e44] |
| Same recomputation on the 1e7 pilot (24 unknowns) | **PASS** (differences ≤ 3.3e-16) |
| New `estimate.py` on a copy of the pilot data, also with 3 unknowns rewritten as texel `illegal:` lines | 0 of 41 numbers differ in both cases, so a stage-2 `illegal:` is never counted |
| Crash test A vs B, all 231 files | **PASS**: no real differences; all 118 stage-2 pass files byte-identical |
| texel's first stage-2 step with NFI unset (4 processes) | `illegal:` on **0 of 2,850** known-legal pilot positions and **0 of 56,678** dry-run candidates |
| Fake-texel fault injection into the fallback (wrong predecessor, wrong last move, false proof) | 0 wrong proofs accepted |
| Null-move re-check on the final code | **PASS** |
| Two concurrent runners, then one resume | Both runners crash; the resumed outdir matches a single run byte for byte |

I did not run `run_big.cmd` or `stop_big.cmd` themselves, did not create `D:\tools\runs\big9e8`, and changed nothing under `D:\tools\runs`.

Files (each script `vm_*.py` has its output in `vm_*_output.txt`): vm_replay.py, vm_estimate.py,
vm_new_estimator_on_pilot.py, vm_crash_compare.py, vm_kernel_rate.py, vm_env_guard_check.py, vm_fallback_inject.py,
vm_fallback_s1_diagnose.py, vm_null_move_recheck.py, vm_double_runner.py, vm_double_runner_resume.py, vm_cmd_test.py,
vm_projection_check.py.

---

## Lead's response (session 6)
- Finding 1: fixed: OS-level lock `runner.lock` in the outdir (`acquire_runner_lock`, held for the process's life,
  released by the OS on exit or kill). Tested: `experiments/025-stage2-fix/lock_test.py` → `lock_test_output.txt`.
- Finding 2: fixed during the review (null moves rejected in `replay_one` and `fallback_one`).
- Finding 3: re-ran on the final code: targeted path test, fallback resume test, smoke test (`smoke_final_*`), lock test.
- Finding 4: fixed (`fallback_one_guarded`: an error leaves the position unresolved and is logged).
- Finding 5: kept (efficiency only); noted in 025 README.
- Finding 6: fixed (fallback seconds in `estimate.py`'s timing line and json; code and binary hashes logged at every start).
- Finding 7: fixed (`stop_big.cmd` targets only the top-level runner; errors suppressed).
- Finding 8: RUN.md and 025 README wording corrected (stage 2 0.9-1.6 days typical; worst-case tail; 1.4× wider).
- Finding 9: π = 0.001 kept.
- These post-review changes were re-checked by V-M in a follow-up (below).

---

## V-M follow-up (same session, after the lead's post-review changes; transcribed verbatim in substance)

**Verdict: PASS.** Re-checked the final code (`pipeline.py` `10aba650…`, `estimate.py` `ac5bbcfe…`, `stop_big.cmd`
`8e0bb57c…`; `retro.py`, `big_run.json`, `run_big.cmd` unchanged). Nothing needs fixing before the big run starts.
- Lock (`vm_followup_lock_output.txt`, real `acquire_runner_lock` on a scratch outdir): a second runner exits rc 1 with
  the lock message before writing `config.json`; `status` works while the lock is held (read-only Ctx has no lock); the
  handle is not inheritable, and even an inherited handle did not keep the lock after the locking interpreter died; no
  stale lock after killing the interpreter, the venv launcher, or using a copy of `stop_big.cmd`; `stop_big.cmd` (copy
  with an extended filter) stopped only the top-level runner, took launcher, interpreter and grandchild with it, and
  printed one line, no error.
- Fallback guard (`vm_followup_guard_estimate_output.txt`): an injected `retro.predecessors` failure was logged, left
  that position unresolved with an `error` in its `meta.json`, and the run went on; another position was still proved
  (own replay confirms); re-running phase 4b changed nothing; no `illegal` status. Fallback seconds appear in the
  estimate's JSON and timing line (133.5 s); outcomes unchanged. Hash line written at every start.
- Re-runs (`vm_followup_reruns_output.txt`): all three outdirs recorded the final hashes; path test, fallback resume and
  lock test PASS; final smoke estimate identical to the first; own replay of s6_smoke_final 41/41, s6_lock 41/41,
  s6_paths 8/8, agreeing with each `replay.tsv`.
- Notes (no action needed before the start): (1) killing only `python.exe` (e.g. Task Manager "End task") leaves its
  texel children running while the lock is freed, so a resume could overlap them; `stop_big.cmd` kills the whole tree
  and RUN.md says to check for leftover `texelutil.exe`. (2) A fallback error is recorded as a finished "unresolved"
  result and not retried on resume (sound; delete `fallback/<hash>/final.txt` to retry). (3) `open(runner.lock)` is
  outside the `try`, so a permissions problem would give a traceback instead of the friendly message (harmless).
