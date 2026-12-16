# Experiment 012: are texel's stage-1 bugs (C9, C10) known upstream? Draft issue report

Session 3 (2026-12-03/04). Task 1 of the session-3 brief.

- `upstream_check.md`: written by a research subagent (read-only GitHub REST API, raw responses in `raw/`).
  Verdict: **neither C9 nor C10 is reported, discussed or fixed upstream.** texel has 8 issues in total
  (#1-#8, none about proof-game legality), master is identical to b1883f8 (last push 2026-09-26), and no
  newer commit touches the two behaviours. `doc/proofgame.md` describes the arbitrary choice of an
  irreversible last move (C10) only as a search heuristic; `numlegal.md` and `estimator.tex` assume
  stage-1 rejections are correct. The flag behind C9 dates from 2021-10, the one behind C10 from 2022-01.
  A related, already fixed bug (265c55f, 2026-08-25) was in the `rndfen` sampler, not in stage 1.
- Lead's spot check (2026-12-04, independent of the subagent): `compare/b1883f8…master` returns
  `identical`, 0 ahead / 0 behind; the issue list has exactly #1-#8 with unrelated titles.
- `issue-report.md`: draft GitHub issue (FENs, legal games, cause with file:line, reproduction command,
  measured impact). **Not submitted**; nothing was posted anywhere.
- `witnesses.fen`, `repro_original_stage1.out`, `repro_original_stage1.debug.txt`,
  `repro_patched_both_stage1.out`: fresh session-3 re-run of both witnesses. Original build: both
  `illegal:` (C9: "No possible last move, all moves rejected"; C10: "No proof kernel forced: wxLB", debug log
  line "Only irreversible moves possible, assuming move: e6f7 (Q, kq, -, 0)"). Patched build with
  `TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1`: both `unknown:`.

Commands (Git Bash, repo root):
```
export PATH="/d/tools/winlibs/mingw64/bin:$PATH"
/d/tools/builds/texel/texelutil.exe -j 1 proofgame -f < experiments/012-texel-issue-report/witnesses.fen > repro_original_stage1.out 2> repro_original_stage1.debug.txt
TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 /d/tools/builds/texel-patched/texelutil.exe -j 1 proofgame -f < experiments/012-texel-issue-report/witnesses.fen > repro_patched_both_stage1.out
```
