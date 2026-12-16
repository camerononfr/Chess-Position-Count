# Experiment 017: 10^7-draw pilot in Tromp's space (session 4, task 1b-c)

## Set-up (fixed before the run: `pilot.json`, SHA-256 85c738ae…7df2, written 17:18 on 2026-12-04)
Runner `experiments/018-big-run/pipeline.py` (estimator `estimate.py`), generator `cprgen` (experiment 016).
Seed 20261204, 100 chunks × 100,000 draws; texel b1883f8 patched build with `TEXEL_PATCH_EP=1`, `TEXEL_PATCH_NFI=1`
(the C9/C10 fixes); stage 1 = `texelutil -j 1 proofgame -f` in batches of 200 over 12 processes; stage-2 sample:
each candidate independently with probability π = 0.005 (SHA-256 of `1:20261204:chunk:draw`); stage 2 =
`proofgame -f -o` in batches of 4 (2 h cap); retries `-retry -rnd s -rndkernel` for s = 1..6 (1 h cap); every proof
replayed in python-chess 1.11.2. The runner was restarted twice during phase 1 (17:25 and 18:10; fixes in LOG); a
restart only redoes the batches in flight, and the crash test shows restarts do not change any output.

## Results (counts COMPUTED; estimates ESTIMATED; `results/`)
| quantity | value |
|---|---|
| draws | 10,000,000 (rank rejections 3,082,682 = 0.3083 per draw; expected 0.3084) |
| rejected by the sound rules (first match) | ntmChk 6,648,071; adjK 1,026,789; budTrapped 798,766; tm3 299,733; trompDbl 266,665; retro1 70,199; pawnCap 39,976; cornerB 11,107; epBad 6,988 |
| survivors → texel stage 1 | 831,706 (8.317%) |
| stage-1 `illegal:` | 267,680 |
| candidates (stage-1 `unknown:`) | 564,026 (5.640% of draws) |
| stage-2 sample | 2,851 (π = 0.005; expected 2,820) |
| after stage 2 | 2,808 legal, 0 illegal, 43 unresolved |
| after 6 retry seeds | **2,827 legal** (all 2,827 proofs replay), **0 illegal, 24 unknown** (seed 1 resolved 15, seed 2 two, seed 3 two, seeds 4-6 none) |

**Estimate** (multiplicity m_cpr; + B_omit = 6.64e39 ± 8.8e38 for legal positions outside cpr's space, C7):
- unknowns counted illegal: **4.784024e44**, SE 1.0316e42 (phase 1 6.25e41, phase 2 8.21e41), 95% CI [4.763805e44, 4.804244e44]
- unknowns counted legal: **4.823586e44**, SE 6.2749e41, 95% CI [4.811287e44, 4.835884e44]
- **95% interval covering both: [4.763805e44, 4.835884e44]** (width 1.50% of L). Österlund's 4.823692e44 lies inside;
  the "unknowns legal" estimate differs from his by 0.002% (0.02 of our SE).
- Tromp convention (m_full + B = 8.18e39): [4.763792e44, 4.835872e44] (same to 5 digits).
- Relative variance per draw 16.92 (session 3 predicted 17.05 from Tromp's 1M sample).

**How the unknowns enter.** They are never dropped. Each is counted as illegal for the lower end and as legal for the
upper end, and the reported interval runs from the lower end's 95% CI low to the upper end's 95% CI high. Each m = 1
unknown moves the estimate by (N/n)/π = 1.745e41 (0.036% of L); the 24 unknowns (22 with m = 1, 2 with m = 3) make the
two ends differ by 3.96e42 (0.82%). Why they stay unknown: texel's stage 2 can only prove legality; an `illegal`
verdict can only come from stage 1 or from the first pass of a retry (V-J). 23 of the 24 end with "No possible last
move, all moves rejected", which in stage 2 refers to the end of texel's chosen *path*, not to the start position
(`proofgamefilter.cpp` `computeProofGame` builds the ProofGame from start + path), so it does not show the position
is illegal; 1 ends with "No solution exists". The original (unpatched) texel stage 1 also passes all 24, so the
patches are not involved. List: `results/unknown24.txt`.

**Interim (before retries)**: 43 unknowns, lower end 4.750863e44, interval [4.725781e44, 4.835884e44] (2.28% wide).

## Cost (COMPUTED; thread-seconds = wall time of each texel process; 12 processes on 6 cores / 12 threads)
| stage | thread-seconds | per unit | notes |
|---|---|---|---|
| generation (cprgen, 1 thread per chunk) | 209 | 20.9 µs per draw | ran beside the 12 texel workers |
| stage 1 | 40,522 | 48.7 ms per survivor | inflated: two verifier subagents loaded the machine from ~17:30; first 10 chunks (lightly loaded) 33.0 ms; clean benchmark (6 × 10^5 draws, `D:\tools\runs\bench_clean`) 38.4 ms without its one slow position, 52.7 ms with it |
| stage 2 | 114,403 | 40.1 s per position | 2,851 positions; slowest batch 50 min |
| retries | 7,656 | 178 s per position unresolved after stage 2 | 43 positions, 6 rounds |
| wall time | phase 1 17:18-19:02 (1 h 43 min incl. a stall of ~8 min on one slow stage-1 position and two restarts); stage 2 19:02-21:48 (2 h 46 min); retries 21:48-22:31 | | |

A single stage-1 position (`qNK3N1/Pp4Pb/p4NPk/1NQb4/2Q5/n2b1N2/q1b3n1/3qB3 b - -`) ran > 10 min and ended
`unknown: fail: info: aborted` (kept as a candidate). Slow positions like it are why the runner now keeps 6-12 chunks
in flight and caps a stage-1 batch (20 min by default; 40 min in the big-run config, after V-J noted that this batch took ~15 min).

## Projection to 9 × 10^8 draws (`projection.py`, `timing.json`, `projection_output.txt`; ESTIMATED)
- **Time**: phase 1 ≈ 69 h at 40 ms per survivor (57 h at the cleanest measured pace, ~100 h with other load);
  stage 2 with π = 0.0005 (~25,400 positions) ≈ 23 h; retries ≈ 1.5-6 h. **Total ≈ 4-5 days.**
- **Precision**: sampling (phase 1) relative SE √(16.92/9e8) = 1.37e-4, i.e. ±0.027% at 95%: **2.98× narrower
  than Österlund's ±0.080%**. But with the pilot's unknown rate (0.82% of the weight; one-sided 95% upper bound
  1.16%) the honest interval is ≈ 0.88% wide, **5.5× wider than Österlund's**, at any number of draws.
- **Plainly: "3× narrower than Österlund" does not hold up as things stand.** It holds for the sampling error alone.
  For the reported interval it needs (a) 9 × 10^8 draws **and** (b) nearly every stage-2 unknown resolved (≲ 0.03% left,
  i.e. ≲ 8 of ~25,000) **and** (c) the resolved ones mostly legal. If every pilot unknown were legal, 9 × 10^8 draws give
  0.054% (2.98×). If all were illegal, the illegal share among candidates (0.8%) adds sampling error in stage 2:
  0.23% with 25,000 positions (0.69×), 0.13% with 100,000 (1.28×). The pilot's "unknowns legal" estimate matching
  Österlund's to 0.002% suggests most are legal, but that is not a proof.

## Files
`pilot.json`, `projection.py`, `timing.json`, `projection_output.txt`, `results/` (estimate.txt/.json, progress.log,
unknown24.txt, replay.tsv, selected.tsv.gz, s2_results.txt.gz, chunks_done.jsonl.gz). Raw outputs (331 MB) stay in
`D:\tools\runs\pilot1e7\` (SHA-256: gen/c000000.surv.tsv 171b6dbc…, s1/c000000.s1.txt b962ee02…, s2/selected.tsv
8d70331f…, results/s2_results.txt 837d5999…).

## Verification
V-J (`experiments/007-spotchecks/J-session4/`), Part C: **PASS** on every item. All chunks are consistent, and all 831,706 survivor ranks were re-drawn by its own sampler. The selection was recomputed, the verdicts merged independently and all 2,827 proofs replayed. The estimate matches every printed digit, and a texel stage-1 re-run of 2,000 random survivors is identical token for token (CLAIMS C21).
