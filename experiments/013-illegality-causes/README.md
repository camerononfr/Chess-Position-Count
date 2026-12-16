# Experiment 013: why are positions in Tromp's space illegal, and what would excluding them buy?

Session 3 (2026-12-03/04, Claude). Task 2(a)-(c) of the session-3 brief.

## Data
- **Tromp's uniform 1M sample** `external/ChessPositionRanking/sortedRnd1mFENs` (1,000,000 urpositions drawn
  uniformly from `cpr`'s space with random-1.1; field 6 = multiplicity m) and **`Texel.out.94903`**, texel's
  and Tromp's verdicts on its 94,903 `Legality.hs` survivors (56,011 legal with proof games, 38,892 illegal,
  12 of them by hand). Every one of the 1M draws therefore has a final status. Uniform draws mean the
  fraction of draws where a rule fires estimates the fraction of the space it removes.
- The 10k pilot (009) and Tromp's 2M are consistent with this but were not re-run here; the 1M sample is
  10× larger than our pilot and fully classified.

## Method
`features.mjs` computes, for each position and **independently of each other** (not first-match):
adjacent kings; side not to move in check (and whether a pawn/knight or an adjacent piece gives it);
number of checks on the side to move and triple+ check; Tromp's double-check rules; e.p. square without a
strictly legal e.p. capture; corner bishop behind an unmoved pawn (C1); the promotion / capture /
opposing-pawn budgets with bishop **colours** (`budColour`) and also with trapped original bishops
(`budTrapped`); the pawn-file capture budget (`pawnCap`); no possible last move (`retro1`, only where the
three check/adjacency rules are silent). All rule code is the session-1 classifier's (`002…/classifier.mjs`,
`001…/tromp_cpr.mjs`), split into separate tests. `analyze.py` joins with texel's verdicts. 
`value_of_constraints.py` turns the shares into variance and CPU ratios (task 2(c)).

## Results (COMPUTED from the 1M sample; shares have 95% half-width ≤ 0.001)
- Our JS port of `Legality.hs` reproduces Tromp's published reason table on the 1M exactly
  (492,045 / 173,401 / 102,541 / 79,019 / 53,063 / 35,584 / 29,962 / 27,415 / 6,256 / 714).
- **Soundness**: no rule fires on any of the 56,011 legal positions (`analyze_output.txt`).
- **Marginal share of the space removed by each rule**:

| rule | share of space | only this rule |
|---|---|---|
| side not to move in check (attacked by a piece other than the king) | **0.7394** | 0.338 |
|  ... of which by a pawn/knight or an adjacent piece ("local") | 0.5726 | |
|  ... of which only by distant sliders | 0.1668 | |
| bishop-colour budgets (`budColour`) | **0.3933** | 0 (with `budTrapped` counted separately) |
| bishop colours + trapped original bishops (`budTrapped`) | 0.3968 | 0.053 |
| triple+ check on the side to move | 0.1232 | 0.017 |
| adjacent kings | 0.1025 | 0.015 |
| no possible last move (1-ply retro) | 0.0591 | 0.007 |
| pawn-file capture budget | 0.0333 | 0.003 |
| Tromp's illegal double checks | 0.0281 | 0.0002 |
| corner bishop (C1) | 0.0084 | 0.0008 |
| e.p. without a legal e.p. capture | 0.0054 | 0.00001 |

- **Greedy cumulative**: check on the side not to move (73.9%) → + bishop budgets (−10.3%) → + 1-ply retro
  (−3.6%) → + triple check (−2.0%) → + adjacent kings (−1.5%) → the rest < 0.5%. **8.26% of the space survives
  all rules**: 5.60% legal and **2.66% "hard illegal"** that only texel rejects (2.06% "No proof kernel",
  0.53% "No possible last move", rest small). The legal fraction (1/m-weighted) rises from 0.0549 to 0.665.
- Of the 38,892 texel-illegal positions, our rules catch 31.6% (mostly 1-ply retro and the pawn-file
  budget); they catch 282 of 20,887 "No proof kernel" cases: the hard residue is pawn/capture structure
  that only texel's kernel search resolves.

## Countability (task 2(b))
A rule shrinks the sampled space only if the reduced space can be counted exactly (and, to sample it
directly, ranked). Tromp's count is a product of choices: case → armies → opposing pawn pairs → free pawns
→ a multinomial placement of all pieces (kings included) on the remaining squares.
- **Bishop colours (39%)**: countable. The only new state needed is how many light squares the pawns use;
  done in experiment 015 (exact count, C16).
- **Adjacent kings (10%)**: countable in principle (condition on the two king squares, exclude those
  squares from the pawn stages per file), but it touches every stage; Tromp's README already rejects it as
  "not worth the complications" for 10%. Tromp's unverified 7.729e45 bound is probably this (L1).
- **Side not to move in check (74%)**: not countable at Tromp's level of structure with known methods.
  Attacks depend on blockers along rays; pawns block and give checks, and pawns are counted file by file.
  A route exists for the "local" part (57%: pawn/knight/adjacent checkers, a 17-square neighbourhood), but
  it needs pawn counts conditioned on specific squares, i.e. a rewrite of Tromp's pawn stages.
- **Triple check, 1-ply retro, pawn-file budget, hard illegals**: per-position only (or a major research
  project); they cannot shrink the space with current tools.

## What exclusion would buy (task 2(c), `value_of_constraints_output.txt`, ESTIMATED)
Per raw draw from Tromp's space the relative variance is 17.0, so **matching Österlund's CI needs
1.02e8 draws and a 3× narrower CI 9.2e8**. A sound cheap rule never needs to be counted to be *used*: it
just discards draws. Counting it exactly changes the variance per raw draw by (1−f)·Var(w|S')/Var(w):

| excluded exactly | f | p'(weighted) | variance per raw draw | variance per draw of the smaller space | CPU for a given CI, sampler at 0.01 / 2.2 / 6.3 ms per draw |
|---|---|---|---|---|---|
| bishop colours | 0.393 | 0.091 | 0.962 | 0.584 | 0.95 / 0.75 / 0.67 |
| side not to move in check | 0.739 | 0.211 | 0.834 | 0.217 | 0.82 / 0.49 / 0.35 |
| check + bishops + adjacency + triple | 0.877 | 0.446 | 0.582 | 0.072 | 0.57 / 0.29 / 0.18 |
| all static rules (hypothetical) | 0.917 | 0.665 | 0.349 | 0.029 | 0.34 / 0.17 / 0.10 |

Cost model: per draw c_u (sampler) + 0.03 ms (static rules) + 0.0826 × 20.9 ms (texel stage 1 on survivors,
experiment 014). **Conclusion**: with a fast sampler (c_u ≈ 0.01 ms) even an exact count of the check rule
would save only 18% CPU, and the bishop-colour count 5%. The big lever is the sampler: our Node unranker
costs 2-6 ms per draw, more than texel stage 1 (1.7 ms per draw). A microsecond sampler cuts total CPU 2.2-4.6×.
Exact counts matter more for **rigorous upper bounds** (AGENTS.md opportunity 3): f is the bound reduction.

## Files and commands (from the repo root)
```
for c in 0 1 2 3; do node experiments/013-illegality-causes/features.mjs external/ChessPositionRanking/sortedRnd1mFENs $((c*250000)) $(((c+1)*250000)) > D:/tools/tmp/s3/feat1m_$c.tsv & done; wait   # 7 s
# concatenate the four chunks (one header) -> feat1m.tsv (gzipped here: feat1m.tsv.gz, sha256.txt)
D:\tools\venv\Scripts\python.exe -I experiments/013-illegality-causes/analyze.py feat1m.tsv external/ChessPositionRanking/sortedRnd1mFENs external/ChessPositionRanking/Texel.out.94903 > analyze_output.txt
D:\tools\venv\Scripts\python.exe -I experiments/013-illegality-causes/value_of_constraints.py feat1m.tsv external/ChessPositionRanking/sortedRnd1mFENs external/ChessPositionRanking/Texel.out.94903 20.9 > value_of_constraints_output.txt
```
Environment: Node v26.12.1, CPython 3.12.16 (venv), Windows 11, i5-12400F. No randomness.

## Cross-checks on the other sets named in the brief (`other_sets.py`, `other_sets_output.txt`, COMPUTED)
- **Our 10k pilot** (independent uniform sample, our own seed): every share agrees with the 1M sample within
  its 95% error (side not to move in check 0.7410 vs 0.7394; bishop colours 0.3901 vs 0.3933; triple check 0.1208
  vs 0.1232; adjacent kings 0.1007 vs 0.1025; all-rules survivors 0.0839 vs 0.0826). Survivors: 573 legal,
  265 illegal, 1 unknown. (Session 1's classifier passed 268 illegal ones to texel; the 3 difference are caught
  here only by Tromp's `Legality.hs` double-check rule, which that classifier lacks; texel also rejects all 3.)
  No rule fires on a legal position.
- **Tromp's 77,693 texel-illegal positions** (both 1M samples): our rules catch 24,500 (31.5%, as in session 1):
  14,410 of 25,753 "No possible last move", 8,533 of 9,117 "Other", all 988 "Lossy FEN" (e.p.), but only 569 of
  41,050 "No proof kernel" and none of the 762 "No extended proof kernel" or 23 manual cases. The hard residue is
  pawn/capture/promotion structure that only texel's kernel search settles.
- **ΔU slice** (10k draws, C6/C7): 3.23% survive all rules = exactly the 323 positions session 2 sent to texel.
