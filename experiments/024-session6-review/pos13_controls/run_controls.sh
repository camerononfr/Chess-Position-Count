#!/bin/bash
# Session 6: positive controls for the pos-13 proof. The proof says the ONLY obstruction is the black bishop on h3
# (Claim 4.1: with bh3 the 42 pawn histories that satisfy all capture/promotion budgets all hit a time cycle).
# If that is right, the same position with that bishop on another light square should be legal. texel stage 2 from
# the bare FEN, TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI unset, 600 s cap; proofs replayed in python-chess afterwards.
export PATH="/d/tools/winlibs/mingw64/bin:$PATH"; export TEXEL_PATCH_EP=1; unset TEXEL_PATCH_NFI
T=/d/tools/builds/texel-patched/texelutil.exe
declare -A F
F[orig_h3]="4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1"
F[bish_e2]="4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K3b1Pq/8 w - - 0 1"
F[bish_f1]="4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K5Pq/5b2 w - - 0 1"
F[bish_d1]="4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K5Pq/3b4 w - - 0 1"
for k in orig_h3 bish_e2 bish_f1 bish_d1; do
  ( mkdir -p $k && cd $k && echo "${F[$k]}" > in.txt && timeout 600 $T -j 1 proofgame -f -o out < in.txt > progress.txt 2> stderr.txt; echo "rc=$?" > rc.txt ) &
done
wait
