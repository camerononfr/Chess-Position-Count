# Experiment 009: 10,000-position pilot in Tromp's space (session 2b)

Finishes session-2 task 3's optional scale-up. `experiments/006-pilot-10k/` (session 2) only holds a
sampler script that was never run and imports a file that does not exist
(`../001-reproduce-tromp-count/unranker.mjs`); it is superseded by this experiment. The seed below is
the one 006 pre-declared, so it was fixed before any result was seen.

## Method
1. **Sample** 10,000 uniform ranks in [0, N), N = 8726713169886222032347729969256422370854716254
   (`cpr` size), seed `chess-positions-session2-pilot-10k-v1`, SHA-256 counter-mode rejection
   sampling (17 rejections); unrank with the session-1 port `experiments/001…/tromp_cpr.mjs`
   (multiplicity m = `num1` = what `cpr` reports).
2. **Static filter**: session-1 `classifyStaticSound` (`experiments/002…/classifier.mjs`; sound on
   112,754 known-legal positions). 9,158 rejected, 842 survive.
3. **texelutil** (original build, b1883f8) `-j 8 proofgame -f -o` on the 842 survivors: 20 passes
   (out00..out19), 52 min 14 s.
4. **Verify** every texel proof game in python-chess 1.11.2 from the start position (final 4-field
   FEN must match), then the Horvitz–Thompson estimate L = N/n · Σ_legal 1/m with sample SE (n−1).

## Results (counts COMPUTED; estimates ESTIMATED)
| | count |
|---|---|
| legal (texel proof, replayed OK in python-chess) | **569** (569/569 replays pass; m = 1: 545, 2: 19, 3: 5) |
| illegal (static) | 9,158 |
| illegal (texel) | 268 (197 No proof kernel, 61 No possible last move all moves rejected, 4 Other, 4 No extended proof kernel, 1 No possible last move, 1 No proof kernel forced) |
| unknown (texel gave up: `fail`) | 5 |

- **Estimate (legal only)**: L = **4.853507e44**, SE 1.988897e43, 95% CI **[4.463690e44, 5.243324e44]**
  (ESTIMATED).
- **Counting the 5 unknowns as legal**: 4.897141e44, 95% CI [4.505661e44, 5.288620e44].
- **95% interval for L covering both cases**: **[4.46e44, 5.29e44]** (ESTIMATED). It assumes every
  illegal verdict (static or texel) is correct. Österlund's 4.823692e44 and Tromp's corrected
  4.822011e44 both lie inside. Half-width ±8%; the SE is 3.0× smaller than the 1,000-position pilot's
  (C8), close to the √10 ≈ 3.16 expected from 10× the sample.

## Checks on the texel illegal verdicts
The patched texel of experiment 008 (C9/C10 switches, plus the permissive-promotion switch for C12)
still rejects all 268 at stage 1 (`ill268.both.out`, `ill268.all3.out`) (COMPUTED). So none of the
three known stage-1 caveats affects this sample. The verdicts still rest on texel alone; no independent
proof.

## Caveats
- The space omits ΔU (C6); correction +8.2e39 (C7), negligible at this precision.
- 5 unknowns handled by partial identification, not by assumption.
- This is a check of our pipeline, not a competitor to the 2M-sample estimates (±0.6%) or Österlund's
  (±0.08%).

## Files and exact commands (from the repo root)
```
node experiments/009-pilot-10k/stage0_sample.mjs experiments/009-pilot-10k          # -> sample_10k_stage0.tsv, survivors.fen, stage0_output.txt (22 s)
D:\tools\builds\texel\texelutil.exe -j 8 proofgame -f -o D:\tools\tmp\pilot10k\out < experiments\009-pilot-10k\survivors.fen
#   final pass out19 copied to texel_final_out.txt; progress in texel_progress.log; stderr in texel_stderr.log.gz
D:\tools\venv\Scripts\python.exe -I experiments/009-pilot-10k/finalize.py experiments/009-pilot-10k experiments/009-pilot-10k/texel_final_out.txt   # -> finalize_output.txt
```
Environment: Windows 11, i5-12400F (12 threads), Node v26.12.1, GCC 16.2.0, texel b1883f8 (POPCNT+CTZ,
no AVX2), python-chess 1.11.2.

## Verification
Independently re-checked by a subagent that did not produce it (`experiments/007-spotchecks/F-pilot-10k/`):
stage 0 re-run byte-identical; its own sampler reproduces all 10,000 ranks; native `cpr.exe unrank` matches
FEN and multiplicity on 150/150 sampled ranks (so m is what `cpr` reports; only 4 had m > 1); 300/300 random
static rejections confirmed illegal (266 by python-chess or simple counting rules, 34 only by texel); of all
9,158 static rejections, 8,190 are settled by simple rules and the other 968 are also rejected by texelutil -f;
569/569 proofs replayed; the 268 texel rejections reproduce line for line; the estimate matches to every
printed digit (Σ1/m = 3337/6). Not re-checked: the 5 unknowns and the patched-texel runs.
