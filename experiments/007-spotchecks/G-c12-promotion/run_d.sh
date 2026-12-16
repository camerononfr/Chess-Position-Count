#!/bin/bash
# V-G item D runs. Run from this directory in Git Bash. At most 6 threads total.
set -u
export PATH=/d/tools/winlibs/mingw64/bin:$PATH
ORIG=/d/tools/builds/texel/texelutil.exe
PAT=/d/tools/builds/texel-patched/texelutil.exe
C12=../../008-texel-false-rejections/raw/c12
R=raw
stamp() { date '+%Y-%m-%dT%H:%M:%S'; }
# Make sure no switch leaks in from the environment
unset TEXEL_PATCH_EP TEXEL_PATCH_NFI TEXEL_PATCH_PROM TEXEL_PATCH_PROM_GOAL TEXEL_PATCH_PROM_GEN TEXEL_PATCH_PROM_EXACT TEXEL_PATCH_PROM_STATS

echo "$(stamp) D(i) start" >> $R/times.log
# D(i): original vs patched with no switch, 3+3 threads in parallel
( $ORIG -j 3 proofgame -f < $R/vg300.fen > $R/vg300.orig.out 2> $R/vg300.orig.err ) &
( $PAT  -j 3 proofgame -f < $R/vg300.fen > $R/vg300.noswitch.out 2> $R/vg300.noswitch.err ) &
wait
echo "$(stamp) D(i) done" >> $R/times.log

# D(ii): EXACT + STATS (+EP, NFI) on prom222
( export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_STATS=1
  $PAT -j 6 proofgame -f < $C12/prom222.fen > $R/prom222.exact_stats.out 2> $R/prom222.exact_stats.err )
echo "$(stamp) D(ii) done" >> $R/times.log

# D(iii): GOAL-only and GEN-only (+EP, NFI) on prom222, 3+3 threads
( export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_GOAL=1
  $PAT -j 3 proofgame -f < $C12/prom222.fen > $R/prom222.goal.out 2> $R/prom222.goal.err ) &
( export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_GEN=1
  $PAT -j 3 proofgame -f < $C12/prom222.fen > $R/prom222.gen.out 2> $R/prom222.gen.err ) &
wait
echo "$(stamp) D(iii) done" >> $R/times.log
