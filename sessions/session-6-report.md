# Session 6 report (2026-12-05, Claude)

## Plain-English summary
1. **The big run is running** (started 2026-12-05 03:21:27, ~3.5-5 days). Check it: double-click `experiments\018-big-run\status.cmd`.
2. Session 5 holds up: no gap in the #13 proof; 4 of 10 groups of the 3-piece count match exactly with my own code.
3. Its "never trust a stage-2 illegal" rule was only on paper; it is now in the pipeline, tested, and independently reviewed (pass).
4. The reviewer also found a proof-checking hole (null moves) and a double-start risk; both were fixed before the start.
5. Expect an interval 1.7-2.2× narrower than Österlund's, 2.5-2.75× once ~10-20 hard positions are settled by hand.

Rules followed: nothing installed; nothing posted; AGENTS.md not edited; only the lead edited HANDOFF/LOG/CLAIMS; no
heavy verification while the big run runs (the reviewer finished before the start). Every check below has its output
saved under `experiments/`.

## Task 1: spot checks of session 5 (`experiments/024-session6-review/README.md`)
| item | result |
|---|---|
| (a) can stage 2 without NFI give false results? | texel's stage 2 says `illegal:` only from its internal stage-1 step, which without NFI has the C10 bug (shown on the C10 witness). The code as committed after session 5 **did not** enforce "never trust a stage-2 illegal" (`estimate.py`, `s2_task`, retries all trusted it); "legal only with a replayed proof" was enforced. Now both are enforced and tested (C25). Separately V-M found that python-chess's replay accepts null moves (`--`); no past proof contains one; fixed. |
| (b) #13's illegality proof | Read line by line; every step holds; Case B re-derived independently; only presentation remarks. Tried to break it: with the h3 bishop moved to e2, f1 or d1, texel proves the position legal (replayed), each time through exactly the proof's configuration (*), so the proof does not over-prune and the bishop is the real obstruction. **No break.** |
| (c) C24, `D1(3)` = 3,888,250 | Own code recomputed 4 of 10 no-castling cells (1,577,132 positions): **all entries match**, 0 unsettled. My predecessor generator: 0 misses on 62,542 random-game transitions. Hand-checked 3 of the 344 new unreachables (edge-blocked bishop check, KNK corner retro-stalemate, two-ply KBK): all correct. COMPUTED corroboration of 41% of the no-castling count, not a full re-verification. |
| (d) C19's cross-model review | **Both**: a step-by-step reading of the written proof (prose, by session 5's Gemini lead, not a subagent; per-file facts machine-checked) and a counterexample search. Recorded in C19. |

## Task 2: the fix and its tests (`experiments/025-stage2-fix/README.md`)
- Code (`experiments/018-big-run/`): stage 1 unchanged (EP + NFI); stage 2, retries and a new one-move-back fallback
  (`retro.py`) from bare FENs with EP only; stage-2 `illegal:` rewritten to unknown and refused three times; only
  replayed proofs (no null moves) count; runner lock; config guard for the new settings.
- Tests, all PASS: targeted path test (C10 witness: texel's false "illegal" rewritten, then proved by the fallback),
  fallback resume, smoke, crash test (killed in stage 1 and in stage 2; 35 files byte-identical), lock/stop/resume test,
  and the **10^6-draw dry run** of the exact big-run settings (other seed, π = 0.005): 276 of 276 stage-2 positions
  proved and replayed, 0 unresolved; 32 ms per survivor, 18 s per stage-2 position.
- Independent review **V-M** (`experiments/007-spotchecks/M-session6-stage2-fix/REPORT.md`): PASS WITH NOTES (no
  blocker); its two should-fix findings (two runners crash each other; null moves accepted) and the useful notes were
  fixed; follow-up on the final code: **PASS**. V-M also found that texel's stage-2 first step without NFI rejected 0 of
  the dry run's 56,678 candidates, so C10-type traps are rare.

## Task 3: RUN.md, run_big.cmd, run time, precision, π
- `RUN.md` rewritten for the owner (watch/stop/resume, what to expect); `run_big.cmd` has a `detached` mode;
  `stop_big.cmd` is new; `big_run.json` v2.
- **π = 0.001**, as the owner asked unless the tests gave a reason not to: they gave none (stage 2 is about half as
  expensive as session 5 assumed). Projection (C26): ≈ 3.5-5 days; sampling ±0.027%; automatic interval 0.073%-0.093%
  wide (1.7-2.2× narrower than Österlund's ±0.080%); 2.55-2.75× narrower once the ~9-18 unresolved positions are
  settled; worst plausible case (0.15% unresolved) 1.4× wider until settled.

## Task 4: the start
All checks in tasks 1-3 passed, so the run was started at **2026-12-05 03:21:27 (+11:00)** with
`cmd.exe /c ""…\experiments\018-big-run\run_big.cmd" detached"`, created through WMI (`Win32_Process.Create`) so that it
is not tied to the Claude session. Confirmed: chunk 0 finished at 03:28:21 (83,316 survivors; identical to session 4's
dry run of the same chunk), `progress.log`, `progress.json` and `s1/c000000.done.json` written, 12 texel processes at
below-normal priority, `status` works, no errors in `console.txt`. Exact command and process ids: `LOG.md`.

## Choices made without the owner (also in LOG.md)
- Implemented the fallback with our own predecessor generator instead of session 5's `texelutil revmoves` script
  (that script mishandled e.p. and castling predecessors).
- Dry run with another seed (so no big-run data were seen before its settings were fixed) and π = 0.005 (276 stage-2
  positions for timing, instead of ~56).
- Kept π = 0.001; launched through WMI; added the runner lock and `stop_big.cmd` after the review.
- Did not edit AGENTS.md.

## What the next session should do
See HANDOFF "Single next task": check the run (`status.cmd`); prepare, with light work only, the post-run verification
and a way to record hand-proved stage-2 illegal positions; after the run, verify, settle the unresolved positions and
write up the Level-2 result.
