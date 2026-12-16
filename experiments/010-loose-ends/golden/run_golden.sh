#!/bin/bash
# Tromp golden-file tests with the native GHC 9.8.4 build (session 3).
# Usage: bash run_golden.sh <out-dir-abs>   (writes logs + outputs there)
OUT="$1"; mkdir -p "$OUT"
REPO="/c/Users/eljay/Music/Chess Positions/external/ChessPositionRanking"
B=/d/tools/builds/cpr/dist-newstyle/build/x86_64-windows/ghc-9.8.4/cpr-native-0.1.0.0/x
CPR=$B/cpr/build/cpr/cpr.exe; LEGAL=$B/legal/build/legal/legal.exe; RR=$B/randomRs/build/randomRs/randomRs.exe
N=8726713169886222032347729969256422370854716254
LOG="$OUT/golden_log.txt"
run() { # name, cmd...  ; logs timing + exit
  local name="$1"; shift
  local t0=$(date +%s.%N)
  "$@"; local rc=$?
  local t1=$(date +%s.%N)
  awk -v n="$name" -v r="$rc" -v a="$t0" -v b="$t1" 'BEGIN{printf "%-28s exit=%s  %.1fs\n", n, r, b-a}' >> "$LOG"
}
cmp_files() { # name, got, expected
  if diff -q --strip-trailing-cr "$2" "$3" > /dev/null; then echo "DIFF $1: IDENTICAL ($(wc -l < "$2") lines)" >> "$LOG";
  else echo "DIFF $1: DIFFERENT ($(diff --strip-trailing-cr "$2" "$3" | grep -c '^[<>]') differing lines)" >> "$LOG"; fi
}
echo "start $(date -Is)  cpr=$(sha256sum $CPR | cut -c1-16) legal=$(sha256sum $LEGAL | cut -c1-16)" > "$LOG"
for s in 100 1k 10k; do
  n=${s/k/000}
  run "randomRs $s" bash -c "$RR $N $n | sort -n > '$OUT/testRnd${s}Ranks'"
  cmp_files "randomRs $s (needs random-1.1)" "$OUT/testRnd${s}Ranks" "$REPO/sortedRnd${s}Ranks"
  run "unrank $s" bash -c "$CPR unrank < '$REPO/sortedRnd${s}Ranks' > '$OUT/testRnd${s}FENs'"
  cmp_files "unrank $s" "$OUT/testRnd${s}FENs" "$REPO/sortedRnd${s}FENs"
  run "rank $s" bash -c "$CPR rank < '$REPO/sortedRnd${s}FENs' > '$OUT/testRnd${s}FENsRanked'"
  cmp_files "rank $s" "$OUT/testRnd${s}FENsRanked" "$REPO/sortedRnd${s}Ranks"
  run "legal $s" bash -c "$LEGAL < '$REPO/sortedRnd${s}FENs' > '$OUT/testRnd${s}Research'"
  cmp_files "legal $s" "$OUT/testRnd${s}Research" "$REPO/sortedRnd${s}Research"
done
# 100k: unrank + rank
run "unrank 100k" bash -c "$CPR unrank < '$REPO/sortedRnd100kRanks' > '$OUT/testRnd100kFENs'"
cmp_files "unrank 100k" "$OUT/testRnd100kFENs" "$REPO/sortedRnd100kFENs"
run "rank 100k" bash -c "$CPR rank < '$REPO/sortedRnd100kFENs' > '$OUT/testRnd100kFENsRanked'"
cmp_files "rank 100k" "$OUT/testRnd100kFENsRanked" "$REPO/sortedRnd100kRanks"
# legal-FEN round trips (Makefile testRnd100kLegalFENs / testRnd1mLegalFENs)
run "rank 100kLegal" bash -c "$CPR rank < '$REPO/sortedRnd100kLegalFENs' > '$OUT/sortedRnd100kLegalRanks'"
run "unrank 100kLegal" bash -c "$CPR unrank < '$OUT/sortedRnd100kLegalRanks' > '$OUT/testRnd100kLegalFEN'"
cmp_files "roundtrip 100kLegal" "$OUT/testRnd100kLegalFEN" "$REPO/sortedRnd100kLegalFENs"
run "rank 1mLegal" bash -c "$CPR rank < '$REPO/sortedRnd1mLegalFENs' > '$OUT/sortedRnd1mLegalRanks'"
run "unrank 1mLegal" bash -c "$CPR unrank < '$OUT/sortedRnd1mLegalRanks' > '$OUT/testRnd1mLegalFEN'"
cmp_files "roundtrip 1mLegal" "$OUT/testRnd1mLegalFEN" "$REPO/sortedRnd1mLegalFENs"
# 1m random: unrank + rank
run "unrank 1m" bash -c "$CPR unrank < '$REPO/sortedRnd1mRanks' > '$OUT/testRnd1mFENs'"
cmp_files "unrank 1m" "$OUT/testRnd1mFENs" "$REPO/sortedRnd1mFENs"
run "rank 1m" bash -c "$CPR rank < '$REPO/sortedRnd1mFENs' > '$OUT/testRnd1mFENsRanked'"
cmp_files "rank 1m" "$OUT/testRnd1mFENsRanked" "$REPO/sortedRnd1mRanks"
echo "end $(date -Is)" >> "$LOG"
