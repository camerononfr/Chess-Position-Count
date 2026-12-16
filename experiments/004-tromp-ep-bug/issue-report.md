# Draft GitHub Issue Report (DO NOT SUBMIT — Local Reference Only)

> **Session 2b note (2026-12-03):** #927 and #928 are still open; Tromp already posted the new size on #927 and says the estimates are unaffected, and PR #929 already changes `Ranking.hs`. An issue would therefore add only the bias measurement below (confirm it against `experiments/007-spotchecks/A-tromp-delta/` first) and should be a comment on #927 rather than a new issue. The bounty sentence at the end over-reads the thread: Tromp congratulated the #927 reporter and called #928 the same issue. Also: `minOpp` range is 1..7, not 1..8. Not submitted.

**Title**: `Ranking.hs` (`cpr`), `README.md`, and `estimate.pl` are out of sync with `CountChess.hs` after commit `e7882b7` (#927 / #928)

## Summary

Commit `e7882b7` (*"fix incorrect ep counts bug"*, addressing `#927` / `#928`) updated `src/CountChess.hs` so that non-EP opposing pawn pairs on the two en-passant files are counted, increasing the total from:

- `cpr size` (`Ranking.hs`): `8726713169886222032347729969256422370854716254`
- `CountChess.hs` (`HEAD e7882b7`): `8727878536878208144190883427864082859392620550`
- Difference $\Delta N$: `1165366991986111843153458607660488537904296` (`+0.013354%`)

However, as of `HEAD e7882b7`, `src/Chess/Position/Ranking.hs` (`epOppRanking` / `opposeRanking` / `pawnRanking`), `README.md`, `src/estimate.pl`, and the comment block in `src/CountChess.hs` still reflect the pre-fix ranking and old count.

## Minimal Native Reproductions (`HEAD e7882b7`, GHC 9.8.4)

### 1. Count mismatch
```sh
./countChess | tail -n 1
# total positions: 8727878536878208144190883427864082859392620550

./cpr size
# 8726713169886222032347729969256422370854716254
```

### 2. Legal unrankable position (10 plies, independent of `#927`)
Game: `1. d4 e5 2. Nf3 Nc6 3. Ng1 e4 4. Nf3 Ne5 5. dxe5 d5`
Final FEN: `r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6 0 1` (`exd6` is legal; `minOpp = 7`, unique `e`-file opposing pair is `(e4, e2)` which does not involve `wep = e5`, so `m_full = 1`, `m_cpr = 0`).

```sh
echo "r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6 0 1" | ./cpr rank
# cpr: src/Chess/Position/Ranking.hs:(389,5)-(398,39): Non-exhaustive patterns in function unplaceOpp
```

### 3. Wrong multiplicity on a rankable position (also present in `sortedRnd1mFENs` line 495150 and `#928`)
```sh
# sortedRnd1mFENs:495150 — reports multiplicity 4, but k=2 crashes (only 3 ranks exist: k=0,1,3):
echo "2N1B1r1/p3Np2/1Nq1pQQK/p2pP1p1/2brpb2/3P4/2knPP2/b2n4 w - d6 2 4" | ./cpr rank
# cpr: src/Chess/Position/Ranking.hs:(389,5)-(398,39): Non-exhaustive patterns in function unplaceOpp

# #928 — ranks to 4363356584929715826103678165113065649322854083 and unranks reporting "2 7" (m_cpr=1, m_full=7):
echo "rnb1kbnr/pp2pppp/8/2Pp4/q2p4/8/PP1PPPPP/RNB1KB1R w KQkq d6 2 7" | ./cpr rank | ./cpr unrank
# rnb1kbnr/pp2pppp/8/2Pp4/q2p4/8/PP1PPPPP/RNB1KB1R w KQkq d6 2 7
```

## Root Cause & Exhaustive Scope

For White to move (and by rank-reflection for Black to move), `Ranking.hs` (`epRCase`, lines 364–367) only allows opposing pairs involving `wep` (`(7,5), (6,5)` on $w_f$) or `bep` (`(5,4), (5,3), (5,2)` on $b_f$). It omits the `4` non-EP pairs `{(7,6), (4,3), (3,2), (4,2)}` on $w_f$ and the `3` non-EP pairs `{(4,3), (3,2), (4,2)}` on $b_f$. Comparing `CountChess.hs` (`e7882b7`) against `Ranking.hs` confirms there are no other discrepancies between the two files; `CountChess.hs` (`e7882b7`) covers all omitted configurations exactly.

## Quantitative Impact on Published 1M / 2M Estimates

Because Tromp's published estimator uses `1/m_full` over `U_cpr`, its exact negative bias equals $B_{\text{total}} = \Delta N \cdot \mathbb{E}_{Z \sim \text{Unif}(\Delta U)}[\mathbf{1}_{P(Z)\text{ legal}} / m_{\text{full}}(P(Z))]$.

By building an exact unranker over $\Delta U = U_{\text{full}} \setminus U_{\text{cpr}}$, drawing `n = 10,000` uniform samples, and classifying all survivors with `texelutil proofgame -f -o` (plus independent `python-chess` verification of all `89 / 89` legal proof games, `0` unknown):

- $B_{\text{omit}} = L_{\text{omit}} = (6.64 \pm 1.72) \times 10^{39}$ (`57` legal with `m_cpr = 0`)
- $B_{\text{mult}} = (1.53 \pm 0.55) \times 10^{39}$ (`32` legal with `0 < m_cpr < m_full`)
- **$B_{\text{total}} = (8.18 \pm 1.80) \times 10^{39}$** (vs `+6.44e+40` from naive ratio rescaling, which overestimates the bias by ~7.9×).
- Combined 2M estimate shifts from `4.821929e+44 ± 2.749684e+42` to **`4.822011e+44 ± 2.749685e+42`** (`+0.00170%`, i.e., `0.30%` of the 95% CI half-width — completely negligible statistically).

## Suggested Fix

1. Update `src/Chess/Position/Ranking.hs` (`epOppRanking`, `opposeRanking`, `pawnRanking`, `fromPosition`) to match `src/CountChess.hs` (`e7882b7`) (encoding the 4 non-EP pairs on $w_f$ and 3 non-EP pairs on $b_f$, decrementing free pawn counts and `pspace` accordingly when a non-EP pair is selected).
2. Update the hardcoded constant `N` in `README.md`, `src/estimate.pl`, `Makefile`, and the comment header in `src/CountChess.hs` to `8727878536878208144190883427864082859392620550`.

*(Note: No bounty is claimed — `#927` already received the `$256` bounty and `#928` was declined as the same root cause.)*
