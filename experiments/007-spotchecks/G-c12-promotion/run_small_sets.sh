#!/bin/bash
# V-G extra: the 234 Delta-U and 29 pilot texel-illegal positions (FENs = fields 1-6 of the
# session's *.orig.out), under (a) max at both sites (PROM) and (b) EXACT+GEN with counters; +EP,NFI.
set -u
export PATH=/d/tools/winlibs/mingw64/bin:$PATH
PAT=/d/tools/builds/texel-patched/texelutil.exe
S=../../008-texel-false-rejections/raw
R=raw
unset TEXEL_PATCH_PROM TEXEL_PATCH_PROM_GOAL TEXEL_PATCH_PROM_GEN TEXEL_PATCH_PROM_EXACT TEXEL_PATCH_PROM_STATS
for b in delta_illegal234 pilot_illegal29; do
  cut -d' ' -f1-6 $S/$b.orig.out > $R/$b.fen
  ( export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM=1
    $PAT -j 6 proofgame -f < $R/$b.fen > $R/$b.all3.out 2> /dev/null )
  ( export TEXEL_PATCH_EP=1 TEXEL_PATCH_NFI=1 TEXEL_PATCH_PROM_EXACT=1 TEXEL_PATCH_PROM_GEN=1 TEXEL_PATCH_PROM_STATS=1
    $PAT -j 6 proofgame -f < $R/$b.fen > $R/$b.exact_gen.out 2> $R/$b.exact_gen.err
    grep PROM_STATS $R/$b.exact_gen.err > $R/$b.exact_gen.stats.txt; rm -f $R/$b.exact_gen.err )
done
