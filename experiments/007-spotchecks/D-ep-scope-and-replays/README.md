# 007-D: scope of the CountChess vs Ranking.hs en passant discrepancy (C6), and proof-game replays (C1-C6)

Independent spot check by a verifier agent (2026-12-03). The verifier read the sources itself and wrote and ran all code here.
Sources were read only: `external/ChessPositionRanking` at HEAD e7882b7 (`src/CountChess.hs`, `src/Chess/Position/Ranking.hs`,
`src/Chess/Position.hs`, `src/Data/Ranking.hs`, `src/Data/Ranking/Batched.hs`, `src/Main.hs`).
Note: the clone is shallow (`git rev-parse --is-shallow-repository` = true; the parent e6fc7cd is not present), so
`git show e7882b7` lists the whole tree as added. **The pre-fix CountChess.hs was not available as a diff.** The pre-fix state was
reconstructed from the stale header comment in CountChess.hs (lines 161-186), which our recomputation reproduces exactly.

Environment: Python 3.12, python-chess 1.11.2 (`D:\tools\venv\Scripts\python.exe -I`). Native `cpr.exe` from `D:\tools\builds\cpr`
(its `src/` is byte-identical to `external/ChessPositionRanking/src`, checked with `diff -r`).

## Files / commands (run from this folder)
| file | command | runtime |
|---|---|---|
| `count_compare.py` -> `count_compare_output.txt` | `python -I count_compare.py` | 59 s |
| `header_compare_output.txt` | inline script (compares the CountChess.hs header comment with `count_compare_output.txt`) | <1 s |
| `ep_multiplicity.py` -> `ep_multiplicity_output.txt` | `python -I ep_multiplicity.py` (seed 20261203, 200000 samples) | 8 s |
| `cpr_crash_test.txt` | `echo FEN \| timeout 60 cpr.exe rank` for 2 FENs predicted unrankable | 2 s |
| `replay_games.py` -> `replay_output.txt` | `python -I replay_games.py ../../003-hypotheses-verification/proof_games.json` | <1 s |

## Results
- COMPUTED: an exact Python re-implementation of CountChess.hs gives 8727878536878208144190883427864082859392620550.
  With the 7 non-EP pair types removed from `epWxBw`/`epWxBb` it gives 8726713169886222032347729969256422370854716254.
  A separate re-implementation of the cpr ranking's own structure (Ranking.hs) gives the same 8726713169886222032347729969256422370854716254,
  with all 18 per-case values equal, and they also equal the stale header comment. Other checks: BTM size = WTM size, with BTM case
  (fwr,fbr) = WTM case (fbr,fwr); every bindUR uniformity assumption holds (piece size is constant within each ArmyStat group, and the
  epRCase size is the same for all 14 EP choices).
- PROVEN (code reading): on the capturing file cpr allows only (7,5) and (6,5), and on the pushed file only (5,4), (5,3) and (5,2).
  The omitted pairs are exactly (7,6), (4,3), (3,2) and (4,2) on the capturing file, and (4,3), (3,2) and (4,2) on the pushed file.
  BTM is the rank-colour mirror. These pairs are the only difference.
- COMPUTED: m_full and m_cpr match the 004 README for the 10-ply game (1 and 0), #928 (7 and 1) and sortedRnd1mFENs:495150 (4 and 3, with omitted choice n0=2).
  A (7,6)-only example and a pushed-file (3,2) example both crash `cpr.exe rank` in `unplaceOpp`, as predicted.
- Correction to 004 README, Task 2(d): m_cpr < m_full is possible only for minOpp 1..7, not 1..8. **PROVEN**: an omitted pair leaves wep
  (or bep) unpaired, so minOpp <= wp <= 7 (or <= bp <= 7). **COMPUTED**: the random search found both kinds for every minOpp from 1 to 7,
  and none at 8. The m_cpr = 0 condition also needs m_full >= 1. "All 6 non-EP files" should read "those non-EP files that have at least one nearest pair".
- COMPUTED: all 6 games replay legally. The final positions match the stored FENs in the first 4 fields, and every intended property
  holds (see `replay_output.txt`). C6 writes move 4 as "Nce5". Standard SAN is "Ne5", since only the c6 knight can reach e5.
  C6 also gives the FEN counters as "0 1" where the real counters are "0 6". Neither difference changes the position as defined here.
