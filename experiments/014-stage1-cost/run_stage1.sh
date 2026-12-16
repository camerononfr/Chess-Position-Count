#!/bin/bash
# Time texelutil stage 1 (proofgame -f, single pass, no -o) on a FEN list. Usage: run_stage1.sh <in.fen> <outdir> <threads>
IN="$1"; OUT="$2"; J="$3"; mkdir -p "$OUT"
export PATH="/d/tools/winlibs/mingw64/bin:$PATH"
t0=$(date +%s.%N)
/d/tools/builds/texel/texelutil.exe -j "$J" proofgame -f < "$IN" > "$OUT/stage1_out.txt" 2> "$OUT/stage1_debug.txt"
rc=$?
t1=$(date +%s.%N)
awk -v a="$t0" -v b="$t1" -v j="$J" -v rc="$rc" -v n="$(wc -l < "$IN")" 'BEGIN{printf "exit=%s positions=%d threads=%d wall=%.1fs wall*threads/pos=%.4fs\n", rc, n, j, b-a, (b-a)*j/n}' > "$OUT/timing.txt"
