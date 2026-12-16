# 007-spotchecks / F-pilot-10k: independent re-check of experiment 009 (10,000-position pilot)

Verifier: independent agent, 2026-12-03. Scripts here were written fresh, except
`stage0_sample_copy.mjs` (009's script with only its two import paths changed; `stage0_sample_copy.diff`).
Nothing in 001..006, 008, 009, external/ or the project-level .md files was modified.

## Environment
Windows 11, Git Bash. Node v26 (check 1). Python + python-chess 1.11.2
(`D:\tools\venv\Scripts\python.exe -I`). texelutil `D:\tools\builds\texel\texelutil.exe` (original
build), PATH prefixed with `D:\tools\winlibs\mingw64\bin`, `-j 4`, work dir `D:\tools\tmp\spot-F\`.
Native Tromp `cpr.exe` (path below).

## Exact commands (from this folder unless noted; P = D:/tools/venv/Scripts/python.exe, X = ../../009-pilot-10k)
```
# 1 (from repo root)
node experiments/007-spotchecks/F-pilot-10k/stage0_sample_copy.mjs experiments/007-spotchecks/F-pilot-10k/stage0_rerun > .../check1_stage0_output.txt
cmp + sha256sum of stage0_rerun/{sample_10k_stage0.tsv,survivors.fen} vs X            > check1_cmp.txt
# 2
$P -I check2_sampler.py $X .                                                    > check2_sampler_output.txt   # selection seed 2026120361
cpr.exe unrank < cpr_ranks_sorted.txt > cpr_unrank_out.txt 2> cpr_unrank_stderr.txt   # exit/wall in cpr_unrank_exit.txt
$P -I check2_cpr_compare.py $X/sample_10k_stage0.tsv cpr_ranks_idx_sorted.txt cpr_unrank_out.txt > check2_cpr_compare_output.txt
# 3 (selection seed 2026120362)
$P -I check3_static.py $X .                                                     > check3_static_output.txt
texelutil.exe -j 4 proofgame -f -o 'D:\tools\tmp\spot-F\ill300\out' < check3_all300.fen   # -> texel_ill300_out01.txt (= out00)
$P -I check3_join.py check3_rows.tsv texel_ill300_out01.txt                     > check3_join_output.txt
$P -I check3_extra.py check3_rows.tsv                                           > check3_extra_output.txt
$P -I check3_extra2.py check3_rows.tsv                                          > check3_extra2_output.txt
#   supplement: all 9,158 static rejections
$P -I check3_sweep_all.py $X/sample_10k_stage0.tsv                              > check3_sweep_all_output.txt
$P -I check3_unsettled_list.py $X/sample_10k_stage0.tsv unsettled968.fen unsettled968_idx.tsv
texelutil.exe -j 4 proofgame -f -o 'D:\tools\tmp\spot-F\uns968\out' < unsettled968.fen   # -> texel_uns968_final_out01.txt; crosstab in check3_uns968_crosstab.txt
# 4
$P -I check4_replay.py $X                                                       > check4_replay_output.txt   # + check4_rows.tsv
texelutil.exe -j 4 proofgame -f -o 'D:\tools\tmp\spot-F\ill268\out' < ill268_input.fen   # -> texel_ill268_rerun_out01.txt, check4_ill268_rerun_cmp.txt
# 5
$P -I check5_estimate.py $X/sample_10k_stage0.tsv check4_rows.tsv               > check5_estimate_output.txt
```
cpr.exe = `D:/tools/builds/cpr/dist-newstyle/build/x86_64-windows/ghc-9.8.4/cpr-native-0.1.0.0/x/cpr/build/cpr/cpr.exe`

## Results (all COMPUTED here)
1. **Determinism: PASS.** Re-run (22.9 s) prints the same summary as 009's stage0_output.txt;
   `sample_10k_stage0.tsv` and `survivors.fen` are byte-identical to 009's (sha256 edeb1061… and
   ba5f5e10…).
2. **Sampler: PASS (ranks); cpr: PASS.** Independent Python sampler (hashlib, int.from_bytes,
   floor(2^160/N) = 167): 10,017 counters, 17 rejections, 10,000/10,000 ranks equal the tsv (all
   distinct). Native `cpr.exe unrank` on 150 ranks sorted ascending (30 texel-legal picks + 120
   random picks, seed 2026120361; the random part holds 10 more legal rows): exit 0, 703 s wall, 150 FENs, empty stderr; fields 1-4 and field 6 = tsv fen4 and mult in 150/150 (legal picks 30/30, random 120/120). Only 4 of the 150 have m > 1, so m > 1 is thinly tested.
3. **Static rejections, 300 random rows (seed 2026120362): PASS, 0 unconfirmed.**
   - 256 confirmed by python-chess rules: side not to move in check (Both Kings 151, Side Not To Move
     56, Adjacent Kings 36; the specific static reason reproduced in every case) and >= 3 checkers
     (Triple+ Check 13). No EP-reason row was drawn.
   - 9 more by independently coded counting rules (`check3_extra.py`): promotion count > 8 − pawns
     (8 of 8 Promotion Budget rows), corner bishop behind its home-rank pawn (1). 1 more by a
     pawn-capture lower bound (`check3_extra2.py`, idx 245).
   - **34 rest on texel only** (all called illegal by texelutil -f): 14 No Possible Last Move
     (texel: No possible last move 13 / Other 1), 14 Opposing Pawn Budget, 6 Capture-Promotion Budget.
     idx 119 684 799 1488 1769 1966 2022 2277 2315 2408 2440 2703 3002 3016 3092 4434 4773 5029 5204
     6383 6448 6489 6598 6825 6985 6991 7070 7292 7499 8887 9135 9139 9234 9860.
   - texelutil -f also calls all 300 illegal (0 disagreements with python-chess).
   - Supplement over all 9,158 static rejections: 8,190 settled by the elementary rules above
     (including all 25 No Strictly Legal EP rows, all 282 Triple+ Check, 162/165 Promotion Budget,
     17/17 Corner Bishop); the other 968 were all called illegal by texelutil -f (0 legal, 0 fail).
     So 968 static rejections (10.6%) rest on 009's classifier + texel only.
4. **Proofs: PASS.** survivors.fen = the 842 tsv `unknown` rows (same order); texel_final_out.txt
   has 842 lines, one verdict per survivor, same order, none extra. Split 569 legal / 268 illegal /
   5 unknown. Own python-chess replay: 569/569 games (107–248 plies, median 171) use only legal SAN
   moves, never pass a game-over state, and end on the target's exact 4-field FEN
   (`en_passant='legal'`); 1 target has castling rights, 1 has an EP square (idx 1216, c3).
   A corrupted-input negative test was caught (2/2). Re-running original texel (-j 4) on the 268
   illegal rows reproduces all 268 lines exactly (modulo CRLF).
5. **Estimate: PASS.** Exact rationals: Σ1/m = 3337/6 (m histogram 545×1, 19×2, 5×3).
   L = 4.8535070e44, SE = 1.9888969e43, 95% CI [4.4636903e44, 5.2433236e44] (z = 1.959963984540054).
   With the 5 unknowns (all m = 1; idx 274, 1086, 3238, 3632, 6314): 4.8971405e44, SE 1.9973827e43,
   CI [4.5056607e44, 5.2886204e44]. Matches 009 to all printed digits.

6. **009 README review** (wording issues, no numerical error found):
   - "3.3× tighter than the 1,000-position pilot, as expected from √10": the SE ratio is
     5.972962e43 / 1.988897e43 = 3.00; the relative half-width ratio is 27.1% / 8.03% = 3.37;
     √10 = 3.16. Say which is meant.
   - Counts, the "honest 95% interval" and the stage-1-caveat sentence carry no
     PROVEN/COMPUTED/ESTIMATED label (AGENTS.md asks for one on every claim).
   - It gives no independent check of the 9,158 static rejections (92% of all illegal verdicts);
     check 3 above supplies one. Classifier soundness ("112,754 known-legal") is quoted, not
     re-checked here.
   - The "honest interval" [4.46e44, 5.29e44] (the union of the two CIs) assumes every static and
     texel illegal verdict is right; worth saying next to it.
   - m = cpr's multiplicity is asserted; 009 itself ran only the JS port (check 2 covers 150 rows).
   - Confirmed as stated: seed and sampler scheme are those in 006 (commit 124212c); 006 imports a
     missing `../001-reproduce-tromp-count/unranker.mjs`; texel time 3133.6 s = 52 min 14 s;
     ill268.both.out and ill268.all3.out each have 268 `illegal:` lines (patched builds not re-run).

## Not checked
The 5 texel `unknown` rows were not re-run (009 needed ~52 min at -j 8); the 34 texel-only
rejections in check 3 and 968 population-wide have no independent proof; Tromp's corrected
4.822011e44 quoted in 009 was not re-derived.
