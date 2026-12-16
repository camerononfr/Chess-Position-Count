# Experiment 014: how expensive is texel's stage 1 per position?

Session 3 (2026-12-03). Supports task 2(c) (cost model in experiment 013).

- Input: 4,000 positions drawn at random (Python `random.seed(20261203)`, `random.sample`) from Tromp's
  `Texel.in.94903` (the `Legality.hs` survivors of his 1M sample): `tromp94903_sample4000.fen`.
- Command: `run_stage1.sh <in.fen> <outdir> 4`, i.e. `texelutil -j 4 proofgame -f` (single pass, no `-o`,
  exactly Österlund's stage 1), original build b1883f8.
- Result (`timing.txt`, `stage1_verdicts.txt`, `stage1_out.txt.gz`): 20.9 s wall for 4,000 positions with 4
  threads = **20.9 ms thread-time per position** (ESTIMATED: the machine was also running other jobs, so this
  is pessimistic). Verdicts: 1,658 `illegal:`, 2,342 `unknown:` (58.6%, matching the 59% legal share of
  Tromp's survivors).
- Use: per draw from Tromp's space, 8.26% of draws reach stage 1 after our static rules (013), so stage 1
  costs ≈ 1.7 ms per draw. Our Node unranker costs 2.2 ms (009, including static rules) to 6.3 ms (3,000
  random ranks, this session) per draw; native `cpr unrank` batches cost ~20 minutes fixed plus ~2 ms per
  rank (experiment 010 golden-test timings).
