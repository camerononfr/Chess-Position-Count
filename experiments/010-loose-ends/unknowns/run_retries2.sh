#!/bin/bash
# Second round: 8 more seeds (-retry -rndkernel) on the 2 positions still unknown after round 1.
EXP="$1"; SCR="$2"
export PATH="/d/tools/winlibs/mingw64/bin:$PATH"
TEXEL=/d/tools/builds/texel/texelutil.exe
for seed in 5 6 7 8 9 10 11 12; do
  mkdir -p "$SCR/seed$seed"
  ( cd "$SCR/seed$seed" && "$TEXEL" -j 1 proofgame -f -o "$SCR/seed$seed/out" -retry -rnd $seed -rndkernel < "$EXP/remaining2_state.txt" > "$SCR/seed$seed/status.txt" 2> "$SCR/seed$seed/debug.txt"; echo "exit $?" >> "$SCR/seed$seed/status.txt" ) &
done
wait
echo ALLDONE
