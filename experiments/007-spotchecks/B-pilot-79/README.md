# 007-spotchecks / B-pilot-79: independent re-check of the experiment-002 1,000-position pilot

Verifier: independent agent, 2026-12-03. All code in this folder was written fresh; the
experiment-002 scripts were read only to learn file formats. Nothing in experiments/001..006,
external/, or the project-level .md files was modified.

## Environment
- Windows 11, Git Bash. Python 3.12 + python-chess 1.11.2 (`D:\tools\venv\Scripts\python.exe -I`).
- texelutil: `D:\tools\builds\texel\texelutil.exe` (unmodified build), PATH prefixed with
  `D:\tools\winlibs\mingw64\bin`, `-j 3`. Raw texel outputs under `D:\tools\tmp\spot-B\`.
- Tromp native `cpr.exe` (path in the commands below).

## Exact commands (run from this folder; E=../../002-pilot-pipeline, P=D:/tools/venv/Scripts/python.exe)
```
$P -I check1_unknowns.py $E                     > check1_output.txt
$P -I select_spotchecks.py $E .                 > select_output.txt   # seeds 202612031 (ranks), 202612032 (illegal150)
# check 2 (run in D:\tools\tmp\spot-B, 13 min wall, finished at pass out08):
texelutil.exe -j 3 proofgame -f -o 'D:\tools\tmp\spot-B\out' < $E/unknown_79.fen > stdout.log 2> stderr.log
cp D:/tools/tmp/spot-B/out08 texel_79_rerun_out08.txt
$P -I compare_texel.py $E/sample_1000.tsv $E/texel_79_out.txt texel_79_rerun_out08.txt > compare_texel_output.txt
# check 3
$P -I replay_proofs.py $E/texel_79_out.txt      > replay_old_output.txt
$P -I replay_proofs.py texel_79_rerun_out08.txt > replay_new_output.txt
# check 4
$P -I check4_tally_ht.py $E/sample_1000.tsv $E/unknown_79.fen $E/texel_79_out.txt   $E/sample_1000_resolved.tsv > check4_with_old_texel_output.txt
$P -I check4_tally_ht.py $E/sample_1000.tsv $E/unknown_79.fen texel_79_rerun_out08.txt $E/sample_1000_resolved.tsv > check4_with_rerun_texel_output.txt
D:/tools/builds/cpr/dist-newstyle/build/x86_64-windows/ghc-9.8.4/cpr-native-0.1.0.0/x/cpr/build/cpr/cpr.exe unrank < cpr_ranks.txt                # 1st attempt, unsorted: crashed (see 4b), kept as cpr_unrank_UNSORTED_crash_*
#   cpr_ranks_sorted.txt / cpr_ranks_idx_sorted.txt = same 97 ranks sorted ascending (inline python, see 4b)
D:/tools/builds/cpr/dist-newstyle/build/x86_64-windows/ghc-9.8.4/cpr-native-0.1.0.0/x/cpr/build/cpr/cpr.exe unrank < cpr_ranks_sorted.txt > cpr_unrank_out.txt   # 16m45s wall, exit 0
$P -I check4_cpr_compare.py $E/sample_1000.tsv cpr_ranks_idx_sorted.txt cpr_unrank_out.txt > check4_cpr_output.txt
# check 5
$P -I check5_pychess.py illegal150.tsv check5_pychess.tsv illegal150_all.fen illegal150_other.fen > check5_pychess_output.txt
texelutil.exe -j 3 proofgame -f -o 'D:\tools\tmp\spot-B\ill150\out' < illegal150_all.fen   # final pass out01 (= out00)
cp D:/tools/tmp/spot-B/ill150/out01 texel_ill150_out01.txt
$P -I check5_join.py check5_pychess.tsv texel_ill150_out01.txt > check5_join_output.txt
```

## Results (all COMPUTED here unless labelled otherwise)
1. **unknown_79.fen**: 79 non-blank lines, all distinct; identical (same multiset and same order)
   to the 79 `unknown` rows of sample_1000.tsv (921 illegal + 79 unknown). PASS.
2. **texelutil re-run** (-j 3, 13 min wall, 9 passes out00..out08): final file out08 is
   byte-identical to texel_79_out.txt (md5 713b92fa06deea948000213a6c85254d). 0 verdict/reason
   differences; all 50 proof move lists identical. 50 legal, 20 `No proof kernel`,
   8 `No possible last move, all moves rejected`, 1 `Other` (idx 606). PASS.
3. **python-chess replay**: old file 50/50 PASS, re-run file 50/50 PASS (same 50 games). Every
   token resolved to a strictly legal move; final `fen(en_passant='legal')` first 4 fields equal
   the target. All 50 targets have EP field `-`. No token differs from python-chess SAN (modulo
   `=`/check marks); no game passes a fivefold/75-move automatic draw state. PASS.
4. **Tally + HT** (exact rationals): 50 legal / 950 illegal / 0 unknown; legal mults 49x1, 1x2;
   sum 1/m = 99/2. L = 4.319723e44, SE = 5.972962e43 (sample variance, n-1),
   95% CI (z=1.959963984540054) = [3.149044e44, 5.490402e44]. Matches pilot_1k_summary.json.
   sample_1000_resolved.tsv agrees with this merge row-by-row; mult column = FEN field 6 in all
   1000 rows. cpr spot-check: see 4b below.
5. **150 static-classifier rejections** (seed 202612032): 125 (Both Kings in Check 73, Side Not
   To Move in Check 38, Adjacent Kings 14) confirmed by python-chess (side not to move in check;
   specific condition also confirmed). Remaining 25 confirmed illegal by texelutil -f; texelutil
   also calls all 150 illegal. 150/150 confirmed, 0 unconfirmed. Caveat: 8 of the 25
   (idx 263, 444, 541, 799, 810, 902, 949, 966; old reasons Opposing Pawn / Capture-Promotion
   budget) are confirmed only by texel `No proof kernel`. No sampled row had an EP-only reason.
6. **Texel suspect verdicts in the pilot** (identical in old and re-run): see
   compare_texel_output.txt. `No proof kernel` (20): idx 17, 27, 67, 110, 128, 218, 223, 330,
   366, 420, 445, 522, 544, 547, 600, 731, 776, 790, 924, 957. `No possible last move, all moves
   rejected` (8): idx 18, 112, 133, 176 (EP square g6), 219, 378, 393, 441. Not resolved here.

### 4b. cpr unrank
- First attempt (cpr_unrank_UNSORTED_crash_*): ranks in idx order (not ascending) crashed after
  2 lines with `Ranking.hs:(375,5)-(383,37): Non-exhaustive patterns in function placeOpp`.
  Our reading of src/Data/Ranking/Batched.hs (`sizeRanking.unrank` walks its item list
  monotonically) is that batched unrank needs ascending input (Tromp's own files are
  `sorted...Ranks`); the sorted re-run below succeeded, consistent with that (CONJECTURED cause,
  not a cpr bug in the ranks themselves). The 2 lines produced (idx 13, 21) matched the tsv.
- Re-run with the same 97 ranks sorted ascending: exit 0, 97 FENs. 97/97 match the tsv FEN
  string exactly (all 6 fields; field 6 = mult): random-50 subset (seed 202612031) 50/50,
  all 50 legal rows 50/50. PASS.

### Sensitivity note (COMPUTED arithmetic only)
Each of the 28 suspect-verdict rows (check 6) has mult 1, so each would add N/n = 8.7267e42 to L
if it were actually legal; all 28 together would add at most 2.4435e44.
