#!/bin/bash
# V-G extra run: max at the move-generation site only (PROM_GEN), plus the exact goal test with
# counters (PROM_EXACT + PROM_STATS), plus the C9/C10 fixes (EP, NFI), on all 77,693 positions
# Tromp's texel run called illegal. If exactAccept stays 0, the goal test behaves exactly like the
# original on every leaf visited, so this run equals a GEN-only run.
set -u
export PATH=/d/tools/winlibs/mingw64/bin:$PATH
PAT=/d/tools/builds/texel-patched/texelutil.exe
R=raw
unset TEXEL_PATCH_PROM TEXEL_PATCH_PROM_GOAL
echo "$(date '+%Y-%m-%dT%H:%M:%S') full EXACT+GEN start" >> $R/times.log
export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_GEN=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_STATS=1
$PAT -j 6 proofgame -f < $R/tromp_illegal.fen > $R/tromp_illegal.exact_gen.out 2> $R/tromp_illegal.exact_gen.err
echo "$(date '+%Y-%m-%dT%H:%M:%S') full EXACT+GEN done rc=$?" >> $R/times.log
grep PROM_STATS $R/tromp_illegal.exact_gen.err > $R/tromp_illegal.exact_gen.stats.txt
gzip -f $R/tromp_illegal.exact_gen.err
