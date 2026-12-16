#!/bin/bash
# Retry texelutil on the 5 unknowns of the 10k pilot with -retry -rndkernel and several seeds, in parallel.
# Usage: bash run_retries.sh <expdir-abs> <scratch-abs>
EXP="$1"; SCR="$2"
export PATH="/d/tools/winlibs/mingw64/bin:$PATH"
TEXEL=/d/tools/builds/texel/texelutil.exe
for seed in 1 2 3 4; do
  mkdir -p "$SCR/seed$seed"
  ( cd "$SCR/seed$seed" && "$TEXEL" -j 2 proofgame -f -o "$SCR/seed$seed/out" -retry -rnd $seed -rndkernel < "$EXP/unknown5_texel_state.txt" > "$SCR/seed$seed/status.txt" 2> "$SCR/seed$seed/debug.txt"; echo "exit $?" >> "$SCR/seed$seed/status.txt" ) &
done
wait
echo ALLDONE
