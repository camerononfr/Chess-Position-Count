#!/bin/bash
# V-G extra: reproduce the EXACT+STATS counters on tromp_legal1k / tromp_illegal1k (+EP, NFI).
set -u
export PATH=/d/tools/winlibs/mingw64/bin:$PATH
PAT=/d/tools/builds/texel-patched/texelutil.exe
C12=../../008-texel-false-rejections/raw/c12
R=raw
unset TEXEL_PATCH_PROM TEXEL_PATCH_PROM_GOAL TEXEL_PATCH_PROM_GEN
export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_STATS=1
for b in legal1k illegal1k; do
  $PAT -j 6 proofgame -f < $C12/tromp_$b.fen > $R/$b.exact_stats.out 2> $R/$b.exact_stats.err
  grep PROM_STATS $R/$b.exact_stats.err > $R/$b.exact_stats.stats.txt; rm -f $R/$b.exact_stats.err
done
