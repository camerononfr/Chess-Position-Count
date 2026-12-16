# V-J: independent verification of session 4 (native generator 016, pipeline/estimator 018)

Verifier V-J (did not produce any of the checked work). Date 2026-12-04. Parts A, B and C done. Part B reviewed
`pipeline.py` `06455554…70aa` (17:5x); Part C re-reviews the current `pipeline.py` `efd7a591…5c04` (21:33) and
recomputes the finished 1e7-draw pilot (`D:\tools\runs\pilot1e7`).

Environment: Windows 11, Python 3.12.16 (`D:\tools\venv`, python-chess 1.11.2, run with `-I`, `-B` when importing
018's modules so no `__pycache__` is written there), Node v26.12.1, `cprgen.exe` SHA-256 `4ca56de3…8397` (source
`cprgen.cpp` `37843424…0aed`, the hashes the 016 README gives), Tromp's native `cpr.exe` (session-2 build),
`pipeline.py` `06455554…70aa`, `estimate.py` `3e87c0f5…58ad`. Scratch: `D:\tools\tmp\vj\`. The pilot was using all
cores throughout (Parts A/B; stage 2 and a dry run during Part C); at most 2 of my processes ran at a time.

## Verdicts

| item | verdict | numbers |
|---|---|---|
| A.1 sampler re-implemented in Python | **PASS** | 11 (seed, chunk) pairs incl. 20261204 / 0, 1, 99, identical ranks and rejection counts (1,092,000 ranks) |
| A.1b `jump()` = 2^128 steps | **PASS** | GF(2) matrix power T^(2^128) equals `jump()` for 4 seeds; reference test vectors reproduce |
| A.1c pilot gen files vs Python | **PASS** | chunks 0-2: 24,953 survivor rows, every rank equal to Python's at its draw index; rejection counts equal |
| A.1d rejection rate | **PASS** | 337,531 / 1,429,531 = 0.236113 vs 1 − N/2^153 = 0.235704 (z = +1.15) |
| A.1e case frequencies vs exact case sizes | **PASS** | 650,000 unranked draws over the 36 (side, castling rooks, e.p.) cases: χ² = 13.96, df 12 (small cells pooled), p = 0.30; side to move on 4e7 further draws: z = +1.57 |
| A.2 Tromp `cpr unrank` vs `cprgen unrank` | **PASS** | 2,212 sorted ranks of the pilot stream (107 e.p., 9 castling, num1 up to 6): all 6 fields identical, byte-identical after stripping CR; Node port identical too |
| A.3 `features` native vs Node | **PASS** | 50,000 fresh + 4,366 e.p. positions: 0 differing rows, all 17 columns, byte-identical |
| A.3b `gen` code path vs separate modes | **PASS** | 25,000 draws: ranks, FENs, first-match rule, 2,047 survivors, m_full/m_cpr all equal |
| A.4 m_full = num1; m_cpr ≠ m_full only on e.p. | **PASS** | 54,366 positions: m_full = num1 everywhere; m_cpr ≠ m_full on 0 of 50,000 fresh (367 e.p.), on 10 of 4,366 e.p. positions; Node round-trip count agrees on all 14,366 checked |
| B.1 estimator unbiased | **PASS** (PROVEN + simulated) | algebra below; Monte Carlo with the real `compute()`: bias within MC error in 8 configurations |
| B.2 variance formulas | **PASS** (correct, not conservative) | mean SE²/empirical Var 0.98-1.02 at pilot scale (0.98-1.06 in stress cases); CI coverage 0.945-0.960 |
| B.3 unknowns interval | **PASS**, with a design **NOTE** | valid bound (coverage 0.982-0.996 with unknowns); width does not shrink with n (≈ u·Σ_C(1/m)·N/n ≈ u·L) |
| B.4 m_cpr + B_omit | **PASS** | matches C6/C7 algebra and numbers |
| B.5 stale stage-2 selection after raising `n_chunks` | **FAIL** (latent) | demonstrated: `phase2_select` returns the old `selected.tsv` |
| B.6 other pipeline robustness items | **NOTE** ×8 | no silent drop found in normal operation; details below |

All A-items are COMPUTED (I ran them here). B.1's unbiasedness is PROVEN (short algebra); the simulations are COMPUTED.

---

## Part A: the native generator (experiment 016)

### A.1 Sampler (PASS)
`vj_sampler.py` re-implements splitmix64 seeding, xoshiro256** and its 2^128 jump from the published algorithm (not by
translating `cprgen.cpp`); a rank is `r0 | r1<<64 | (r2 & (2^25−1))<<128`, rejected if ≥ N.
`a1_ranks_check.py` compares it with `cprgen.exe ranks <seed> <chunk> <n>`:

| seed | chunks (n) | result |
|---|---|---|
| 20261204 | 0 (20,000), 1 (20,000), 99 (20,000), 57 (5,000), 1000 (2,000), 7 (1,000,000) | identical ranks and rejection counts |
| 777 | 0, 37 (5,000 each) | identical |
| 0 | 0 (5,000) | identical |
| 1 | 3 (5,000) | identical |
| 2^64−1 | 2 (5,000) | identical |

cprgen's output has LF line endings. Rejection rate: exact 1 − N/2^153 = 0.235704390; observed 0.235947 on the 1M run
(z = +0.65) and 0.236113 pooled over 1,429,531 attempts (z = +1.15). Raw: `raw/a1_ranks_check.txt`.

**A.1b** (`a1b_jump_check.py`): the 256×256 GF(2) matrix T of one state step was built by stepping unit states
(linearity checked), raised to 2^128 by 128 squarings; T^(2^128)·s equals `jump()`, and two jumps equal
T^(2^129)·s, for seeds 20261204, 777, 0, 1. So chunk c starts exactly c·2^128 steps into the stream of the seed, and
chunks cannot overlap for any practical length. Outputs from state {1,2,3,4} (11520, 0, 1509978240,
1215971899390074240, …) and splitmix64(1234567) (6457827717110365317, …) agree with the reference values as I
remember them (informative only). Raw: `raw/a1b_jump_check.txt`.

**A.1c** (`a2_prepare.py`, read-only on the pilot's files): for pilot chunks 0, 1, 2 every row of
`gen\cNNNNNN.surv.tsv` (8,307 + 8,236 + 8,410 rows) has the rank my sampler draws at that draw index, and
`rank_rejections` in `.stats` (30,946 / 31,160 / 30,772) equals my count. Also: all 40 `s1\*.done.json` files present
at the time of the check (17:47) are internally consistent (survivors = gen `rule_survivor` = illegal + unknown; rule counts sum to 100,000
draws; histogram totals = candidates).

**A.1e** (`a1e_case_chi2.py`): sampler + unrank end to end. The 650,000 unranked draws of the fresh and e.p. sets
(seed 31415926) fall into the 36 (side to move, white castling rooks, black castling rooks, e.p.) cases of `cprgen
size` with χ² = 13.96, df 12 after pooling cells with expected count < 5, p = 0.30 (`raw/a1e_case_chi2.txt`).
**A.1f** (side-to-move balance, a follow-up): the e.p. source set alone had 50.163% White to move (z = +2.52 on
600,000). A confirmatory test on 4 × 10,000,000 fresh `cprgen ranks` draws (seeds 555/0, 555/1, 8086/5,
20261204/200) gives 0.500097, 0.500331, 0.499881, 0.500088: pooled 0.500124, z = +1.57, p = 0.12, so no imbalance
(an effect of the first set's size would give z ≈ 20 here). The exact probability is 1/2 (N = 2·HALF).
Raw: `raw/a1f_stm_balance*.txt`.

### A.2 Tromp's own `cpr unrank` (PASS)
Ranks: draws 0-199 and 99,800-99,999 of chunks 0, 1, 2, 50, 99 of seed 20261204 (Python stream; 2,000), plus every
pilot survivor of chunks 0-2 with an e.p. square (90, one of them already in the stream set) and the first 60
survivors of each chunk: 2,212 unique ranks, sorted ascending (`raw/a2_selection.tsv`; file SHA-256 `b24d7146…69e6`).
One `cpr.exe unrank` run (56 min 36 s wall under full CPU load, exit 0, empty stderr); `cprgen.exe unrank` on the
same file; the session-1 Node unranker (`016/node_unrank.mjs`) too.
- Tromp vs cprgen: **0 of 2,212 lines differ in any of the 6 fields** (board, side, castling, e.p., num0, num1);
  Tromp's output has CRLF, and after stripping CR the two files are byte-identical. The set has 107 e.p. positions,
  9 with castling rights, 1,080 White / 1,132 Black to move, num1 from 1 to 6 (`raw/a2_tromp_vs_cprgen.txt`).
- Node vs cprgen: **byte-identical**, 2,212 lines.

### A.3 Rule features (PASS)
Fresh set: 50,000 ranks from my sampler (seed 31415926, chunks 0 and 12,345, 25,000 each), unranked by `cprgen
unrank`; plus an e.p.-enriched set, the 4,366 e.p. positions among 600,000 ranks of seed 31415926 chunk 777.
`cprgen features` vs `node experiments/013-illegality-causes/features.mjs <file> 0 <n>`: both LF; headers equal;
**0 differing rows over all 17 columns** in both sets; LF-normalised SHA-256 equal (`b76d4d9a…` and `53f5fb7e…`).
The e.p. set exercises `epBad` (3,201 ones) and `retro1` (687). Raw: `raw/a3_features_compare.txt`.

**A.3b** (`a3b_gen_consistency.py`): `cprgen gen 31415926 0 1 25000 1 <dir> --all` (the code path the pilot uses)
gives exactly the Python ranks, the `unrank` FENs, the `classify` first-match rules, and the 2,047 survivors equal
the rows of the feature table where none of the ten rules fires; `surv.tsv`'s m_full/m_cpr equal `cprgen mults`.
Raw: `raw/a3b_gen_consistency.txt`.

### A.4 Multiplicities (PASS)
`cprgen mults` on both sets (`raw/a4_mults.txt`):
- m_full = num1 (field 6 of `cprgen unrank`) on all 54,366 lines.
- Fresh 50,000: m_cpr ≠ m_full on **0** (of 367 e.p. positions, none needs an omitted pair). No m_cpr = 0 (as it
  must be for drawn positions).
- e.p.-enriched 4,366: m_cpr ≠ m_full on **10**, all e.p. by construction, all m_full = 2, m_cpr = 1.
- Independent count of m_cpr (`a4_mcpr_node.mjs`): for every num0 = 0..num1−1, rank the urposition with the
  session-1 Node port (`rankFEN`, which throws for urpositions outside `cpr`'s space as Tromp's `cpr rank` does) and
  require `unrankFEN(rank)` to return the identical 6-field FEN. The number of round trips equals cprgen's m_cpr on
  all 4,366 e.p. positions and the first 10,000 fresh positions; the only failures are `unplaceOpp failed` on the
  10 positions above, never at the drawn num0. This check does not use cprgen's `multiplicities()` code.

---

## Part B: `experiments/018-big-run/estimate.py` and `pipeline.py`

### B.1 Unbiasedness (PASS; PROVEN)
Let C be the candidates, a_i = 1/m_i, y_i ∈ {0,1}, and δ_i ~ Bernoulli(π) independent of everything (selection is a
SHA-256 hash of (s2_seed, seed, chunk, draw index), fixed before any stage-2 result). With T^ = Σ_C a_i −
(1/π) Σ_C δ_i (1−y_i) a_i: E[T^ | C] = Σ_C a_i − Σ_C (1−y_i) a_i = Σ_C y_i a_i = T. Since every non-candidate has
y = 0 (cheap rules and stage-1 `illegal:` trusted), T = Σ_draws y/m_cpr and E[(N/n)T] = Σ_{legal P, m_cpr(P)≥1} 1,
so (N/n)T^ + B_omit is unbiased for L under the stated trust assumptions. The selection threshold
`int(h[:8]) < pi·2^64` gives π exactly up to 1e-19.

### B.2 Variance (PASS: correct to first order, not conservative)
Total variance = Var(E[·|C]) + E[Var(·|C)].
- Phase 1: (N/n)T is N × the mean of n i.i.d. z = y/m (0 off C), variance N² Var(z)/n. Q^ = Σ_C a² − (1/π)Σ_{S2,ill} a²
  is unbiased for Σ y a² (y² = y); `varz = (Q^/n − (T^/n)²)·n/(n−1)`. The plug-in (T^/n)² carries the phase-2
  variance, an O(var2/n) bias: negligible.
- Phase 2: Var(T^ | C) = Σ_C (1−y)a² (1−π)/π, estimated without bias by Σ_{S2, illegal} a² (1−π)/π². The code's
  (N/n)²(1−π)/π² Σ_{S2 ill} 1/m² is that.

Monte Carlo with the real `compute()` imported (`b_sim.py`, exact binomial counts; raw `raw/b_sim*.txt`):

| configuration | bias (± MC SE) | mean SE² / empirical Var | CI95 coverage |
|---|---|---|---|
| pilot-like: n = 1e7, 5.6% candidates, 0.5% of them illegal, π = 0.005 (10,000 reps) | −0.0007% ± 0.0019% | 0.984 | 0.948 |
| same, 0.1% illegal (10,000 reps) | +0.0018% ± 0.0015% | 0.986 | 0.948 |
| stress: n = 1e5, 30% illegal at stage 2, π = 0.1 (12,000 reps) | +0.023% ± 0.029% | 1.019 | 0.952 |
| stress, π = 0.02 (12,000 reps) | −0.073% ± 0.061% | 1.004 | 0.947 |

(Two first runs gave +0.175% ± 0.058% (π = 0.1 stress, 3,000 reps) and −0.0054% ± 0.0023% (0.1% illegal, 4,000
reps); reruns with other seeds and more reps give the table's values, so those were chance; the exact algebra above
settles it. All runs are in `raw/b_sim*.txt`.)

NOTE (what stage 2 can say; code reading of `external/texel/lib/texelutillib/pg/proofgamefilter.cpp`): the
`illegal` token is set only in `computeExtProofKernel` (lines 259-331), which runs only for lines in the INITIAL
state, i.e. at stage 1 or after `-retry` has erased the old tokens. Stage-2 lines enter with a kernel, so the
stage-2 pass itself can only prove `legal` or give up; an S2 `illegal` can come only from the retry phase. So in
practice I2 ≈ 0, the phase-2 variance of the 'high' version is ≈ 0, 'high' ≈ (N/n)·Σ_C 1/m + B_omit, and the S2
sample's real job is to measure the unresolved share (B.3). Consistent with C13's 10k pilot: all 268 texel
rejections carry stage-1 reasons. (Had stage 2 produced illegal verdicts at 0.5% of candidates, the simulation shows
the phase-2 term would be half the variance at π = 0.005.)
NOTE (rare events): if S2 contains no illegal position, the phase-2 variance estimate is exactly 0; the HT estimator
stays unbiased and coverage held (0.948-0.951 at 0.1% illegal, ~2.8 expected events), but report the S2 illegal count.
NOTE (robustness): `compute()` raises `ValueError: math domain error` when Q^/n < (T^/n)² (negative variance
estimate); it happened in 67/3,000 replicates of a deliberately tiny case (n = 4,000, π = 0.02), never at pilot
scale (it would need nearly every S2 position illegal). Loud, not silent.

### B.3 Unknowns (PASS; design NOTE)
'low' subtracts every unknown (and every missing result or failed replay) as illegal, 'high' none; the true
T^ (if the unknowns' status were known) lies in [T_low, T_high] for every assignment, whether or not being unknown
correlates with legality. Envelope argument: flipping k unknowns (weights 1/m ≤ 1) moves the point estimate by
up to k·c with c = (N/n)/π, and the total variance by at most about k·c² (phase 2; the phase-1 change is ~1,500×
smaller at n = 1e7), so the total SE moves by ≤ k·c²/(2·SE), i.e. 1.96·ΔSE/Δmean ≤ 1.96·c/(2·SE). At pilot scale
c = 1.75e41 and SE ≈ 7e41-9e41, so this ratio is ≈ 0.2 < 1: [low − 1.96 SE_low, high + 1.96 SE_high] contains the
true scenario's own CI, a valid (conservative) 95% interval. (It would need care only if c approached SE, e.g. a
tiny n with a small π.) Simulated coverage: 0.982 (pilot-like, 1% unknown,
10,000 reps), 0.996 (stress, 5% unknown).

NOTE, important for the "3× narrower than Österlund" goal: the gap high − low = (N/n)(1/π) Σ_{S2 unknown} 1/m ≈
u · (N/n) Σ_C 1/m ≈ u·L (u = unresolved share of S2), independent of n and π. Each m = 1 unknown widens the pilot's
interval by (N/n)/π = 1.745e41 (0.036% of L), about half of Österlund's CI half-width (3.87e41). A 1% final unknown
share gives an interval ≈ 1.9% of L wide in the simulation (vs 0.74% without). Rough target: for the unknowns'
gap alone to stay below a third of Österlund's width 7.74e41, u ≲ 5e-4 (≈ 1 unresolved per 2,000 S2 positions, after
all retries); C.6 refines this with the pilot's numbers (for 9e8 draws the phase-1 CI alone already uses up the
"3× narrower" budget). In C13's 10k pilot the final share was 1/574 = 0.17%; in the 1e7 pilot 24/2,851 = 0.84% (C.6).

### B.4 m_cpr + B_omit (PASS)
E[y/m_cpr] over uniform urpositions = (1/N)·#{legal P with m_cpr ≥ 1}; adding B_omit = #{legal P with m_cpr = 0}
(C7: 6.64e39, SE 8.8e38) gives L. The Tromp-convention variant (m_full, + B = B_omit + B_mult = 8.18e39, SE 9.2e38)
matches C7's bias formula. Constants equal CLAIMS C7; SE_B is added in quadrature; Österlund's SE 1.974e41 matches
his CI. A.4 shows the generator's m_cpr is right on e.p. positions.

### B.5 Stale stage-2 selection when `n_chunks` grows (FAIL, latent)
`Ctx.__init__` explicitly accepts a larger `n_chunks` on resume, but `phase2_select` returns an existing
`s2/selected.tsv` without checking which chunks it covers. Demonstrated (`raw/b_stale_selection_demo.txt`, scratch
outdir): after raising `n_chunks` from 1 to 2 with π = 1, the selection still holds only chunk 0's 2 rows, not 5.
`estimate.main` then uses the new chunks' candidates in Σ_C 1/m but never subtracts their unknowns (or any
retry-illegal ones) at rate 1/π: the 'low' end and the interval are biased upward, silently. Existing `s2/batches/`
dirs would likewise keep old `in.txt` batching if the selection were rebuilt (positions missing from results then
count as unknown: wider, not biased). Not triggered by the pilot (single invocation). Fix: store `n_chunks` (or
the selected rows' recomputed hash) in `selected.tsv` and rebuild/refuse on mismatch; or simply recompute the
deterministic selection every run and compare.

### B.6 Pipeline robustness (NOTEs; no silent drop found in normal operation)
1. **Never drops a stage-2 position**: `estimate.main` iterates over `selected.tsv`, and any missing/failed/unreplayed
   result counts as unknown. Stage-1: each batch output must match its input line-for-line on the 4-field FEN, and
   `finalize_chunk` re-checks every survivor against `surv.tsv` and refuses any status but `illegal`/`unknown`. Good.
2. **Stage-2 error/timeout discards finished work**: on rc ≠ 0 or timeout, all lines of the batch become
   `unknown: fail: run-error-…`, even those already resolved in an earlier complete pass. The smoke run shows it:
   `smoke\s2\batches\b00000` ended with rc 4294967295 after 795 s with `out14` empty, while `out13` already had one
   `legal: proof:`; both positions went to retries (which resolved them). Conservative, but it raises u (B.3).
   Suggest salvaging from the last pass file that is complete (same line count and FENs).
3. **Stage-1 failure stops the whole run**: a texelutil rc ≠ 0 at stage 1 raises; `pool.shutdown(wait=True)` then
   waits for the queued batches and the run exits. A deterministic crash on one position would stop every resume
   (no timeout at stage 1 either). Fail-loud, but an unattended big run would stall; `run_big.cmd` does not restart.
4. **No durability before rename**: neither `atomic_write` nor cprgen's `writeAtomic` flushes to disk before
   renaming; after a power cut a renamed file could have lost content. Cheap guards would catch it: in
   `finalize_chunk` require `len(surv.tsv) == gen rule_survivor`; in `phase2_select` require
   `len(s1.txt) == len(surv.tsv)` and #unknown lines = `candidates` in `done.json`.
5. **Config check is partial**: `texel_env` (patch switches), `texelutil`/`cprgen` paths, `s1_batch`, `s2_batch`
   are not compared with the stored config, so a resume could silently mix texel builds/switches. A changed
   `s1_batch` is caught later (count/FEN mismatch, loud); a changed `s2_batch` only degrades (B.5 second half).
6. **`status` is not read-only**: it rewrites `config.json` and `progress.json` (same `.tmp` name as the running
   pipeline). A collision could make the running pipeline's `os.replace` fail on Windows (PermissionError) and stop
   it. Low probability.
7. **Big run and the pilot share chunk numbering**: chunks always start at 0, so a big run with seed 20261204
   would redraw the pilot's 1e7 draws. Use a new seed (or say explicitly that the pilot is included).
8. **A stage-1 `legal:` stops the run**: `computeExtProofKernel` (lines 271-289) first runs a 2-node proof search and
   writes `legal: proof: …` if it succeeds; `finalize_chunk` raises on any status but `illegal`/`unknown`, so such a
   line would stop the run on every resume. Only positions a few moves from the start can do this, so it is
   practically impossible for uniform draws (none in the pilot's 51 finished chunks: 136,455 illegal, 287,470
   unknown, 0 other). Stage-1 `unknown: … fail` lines (kernel search aborted) are counted as candidates and can only
   be resolved by the retry phase: 0 in the first 51 chunks; 2 in the whole pilot (C.7).

Minor: a crash while appending `replay.tsv` can leave a partial last line that makes the next resume fail on
`split('\t')` (loud).

## Part C: the finished 1e7-draw pilot (`D:\tools\runs\pilot1e7`, read-only)

| item | verdict | numbers |
|---|---|---|
| C.1 every chunk consistent | **PASS** | 100 chunks: rule counts sum to draws; survivors = `rule_survivor` = stage-1 lines = 831,706; every stage-1 FEN equals `surv.tsv`; statuses only illegal 267,680 / unknown 564,026 |
| C.2 ranks re-drawn | **PASS** | all 831,706 survivor ranks equal my Python sampler's at their draw index; rejections 3,082,682 = pilot (rate 0.235631 vs 0.235704, z = −0.62) |
| C.3 stage-2 selection | **PASS** | recomputed from its definition: 2,851 rows, identical (chunk, draw, m_full, m_cpr) to `selected.tsv` |
| C.4 stage-2 + retry verdicts | **PASS** | own merge of `s2\batches\*` and `s2\retry_seed1..6\*`: 2,827 legal, 0 illegal, 24 unknown; 0 legal-vs-illegal conflicts |
| C.5 proof replays | **PASS** | own python-chess replays: 2,827 / 2,827 reach the exact 4-field goal FEN |
| C.6 estimate | **PASS** | every printed digit of both versions, both SEs (with phase split) and the interval equal (exact fractions) |
| C.7 texel stage 1 re-run | **PASS** | 2,000 random survivors: 2,000 / 2,000 output lines identical token for token (661 illegal, 1,339 unknown); the batch that crashed once in the pilot (c000051 b00006): 200 / 200 identical |
| C.8 current `pipeline.py` | B.5 and all 8 B.6 items **FIXED** | details below; 2 small NOTEs |

All COMPUTED (run here) unless marked. Commands: `P -I c_recompute.py D:/tools/runs/pilot1e7 raw pilot1e7 --ranks`
(46 s; `raw/c_recompute_pilot1e7.txt`), `P -I c_s1_sample.py prepare D:/tools/runs/pilot1e7 S vj-s1-20261204 20`, then
`texelutil -j 1 proofgame -f < S/s1sample.in > S/s1sample.out` (patched build, `TEXEL_PATCH_EP=1`,
`TEXEL_PATCH_NFI=1`, no other `TEXEL_PATCH_*`, mingw `bin` on PATH; 73 s, rc 0), then `P -I c_s1_sample.py compare
D:/tools/runs/pilot1e7 S raw` (`raw/c_s1_sample_compare.txt`).

### C.6 The estimate (recomputed; ESTIMATED as a statement about L)
| version | L | SE (phase 1, phase 2) | 95% CI |
|---|---|---|---|
| unknowns illegal (low) | 4.784024e44 | 1.0316e42 (6.251e41, 8.207e41) | [4.763805e44, 4.804244e44] |
| unknowns legal (high) | 4.823586e44 | 6.2749e41 (6.27e41, 0) | [4.811287e44, 4.835884e44] |
| **interval covering both** | | | **[4.763805e44, 4.835884e44]** |
| Tromp convention (m_full + B) | low 4.784012e44, high 4.823573e44 | | [4.763792e44, 4.835872e44] |

Österlund's 4.823692e44 lies inside the 'high' CI (high − Österlund = −1.1e40, 0.02 SE). Stage 2 produced no illegal
verdict, as the texel code reading in B.2 predicts, so the 'high' SE is pure phase 1 (relative variance per draw
16.92, relative SE 0.13%).

**The interval is set by the 24 unknowns** (22 with m = 1, 2 with m = 3; all `unknown` after 6 retry seeds, texel
giving up, e.g. "fail: info: No possible last move, all moves rejected" in the proof-game search): high − low =
(N/n)(1/π)·Σ_unknown 1/m = 1.745e41 × 22.667 = 3.956e42, i.e. u = 24/2,851 = 0.84% of S2 gives a gap of 0.82% of L.
The interval is 7.21e42 wide (1.49% of L), 9.3× Österlund's CI width (7.74e41); without the unknowns it would be
2.46e42 wide.

Projection for `big_run.json` (ESTIMATED, my arithmetic; seed 20261205, 9e8 draws, π = 0.0005, ≈ 25,400 S2
positions): the phase-1 CI shrinks to ±0.027% (width ≈ 2.6e41, 3.0× narrower than Österlund's), but the unknown gap
does not shrink with n or π (B.3): at the pilot's u = 0.84% it stays ≈ 4.0e42, so the reported interval would be
≈ 5× **wider** than Österlund's. Each unresolved m = 1 S2 position adds (N/n)/π = 1.94e40 to the width at
9e8 draws, so 5 unknowns already bring "2.98× narrower" down to ≈ 2.2×, and "3× narrower" needs essentially zero
unresolved S2 positions (pilot rate: ≈ 213 expected). The lever is stronger proof effort on the unknowns, not
more draws; a larger π does not help either (the gap is ≈ u·L for any π).

### C.7 Texel stage 1 re-run
Sample: 20 random lines of each chunk's `gen\cNNNNNN.surv.fen` (`random.Random(f'vj-s1-20261204:{chunk}')`), 2,000
positions, one `texelutil` process. Every output line (status, reasons, kernel and extended-kernel tokens) is
identical to the pilot's `s1\*.s1.txt` line. Pilot status of the sample: 661 illegal, 1,339 unknown (shares 0.33 /
0.67, as in the whole pilot: 0.322 / 0.678).
The pilot log shows one stage-1 batch failing with rc 4294967295 (`tmp_c000051\b00006`, 18:09:59), 6 s before a
pipeline restart (18:10:05); after the restart the whole batch ran normally (chunk 51 took 1,102 thread-s, the
pilot's slowest). Re-run of that batch's 200 positions (lines 1201-1400 of `c000051.surv.fen`, one process): rc 0 after about
15 min, all 200 lines identical to the pilot's (52 illegal, 148 unknown; `raw/c_s1_c051_b00006.txt`). The time is
almost all one position (line 1269), whose kernel search ends `unknown: fail: info: aborted`; the pilot has two
such stage-1 lines (c000051, c000060), both candidates, neither in S2. So the rc 4294967295 was not reproducible
(most likely the restart killing texel, as in the smoke run's one stage-2 failure; not established).
NOTE for the big run: such a batch needs ≈ 15 min alone (more under load) against `s1_batch_timeout` = 1,200 s; a
timeout costs a 200-position one-by-one re-run but changes no verdict (the aborted position stays a candidate
either way). About 2 per 1e7 draws, so ≈ 180 in 9e8; raising the timeout to ~3,600 s would avoid the re-runs.

### C.8 Current `pipeline.py` (`efd7a591…5c04`) against B.5 and B.6
| item | status | how |
|---|---|---|
| B.5 stale selection | **FIXED** | `Ctx` refuses a larger `n_chunks` once `selected.tsv` exists; `selection_meta.json` (seed, n_chunks, draws, s2_seed, π) checked before reuse |
| B.6.1 no drop | still true | unchanged design; `estimate.py` unchanged (`3e87c0f5…`) |
| B.6.2 stage-2 error discards passes | **FIXED** | `s2_task` takes the latest *complete* pass file and, on rc ≠ 0 or timeout, keeps its `legal`/`illegal` lines (others → `unknown: fail: run-error-…`). Not exercised in the pilot: all 713 batches and all 169 retry runs had rc 0 |
| B.6.3 stage-1 failure stops the run | **FIXED** | batch timeout (`s1_batch_timeout`, default 1,200 s); on failure each position runs alone (`s1_one_timeout`); a position that still fails stays a candidate (`unknown: stage1-error-…`), which is the conservative side. 0 such lines in the pilot |
| B.6.4 durability | **FIXED** (Python) | `atomic_write` fsyncs before rename; `finalize_chunk` checks `surv.tsv` against `rule_survivor`; `phase2_select` checks line counts and candidate counts against `done.json`. cprgen's own `writeAtomic` still does not flush, but the new count check catches a damaged `surv.tsv` |
| B.6.5 partial config check | **FIXED** | now also `texel_env`, `texelutil`, `cprgen`, `s1_batch`, `s2_batch` |
| B.6.6 `status` writes files | **FIXED** | read-only context writes neither `config.json` nor `progress.json` |
| B.6.7 big run reuses pilot chunks | **FIXED** | `big_run.json` uses seed 20261205 and s2_seed 2 |
| B.6.8 stage-1 `legal:` stops the run | **FIXED** | `CANDIDATE_STATUSES = ('unknown', 'legal')` in `finalize_chunk` and `phase2_select` |
| minor: partial `replay.tsv` line | **FIXED** | malformed lines are ignored and redone |

NOTEs: (1) the config check compares binary *paths*, not hashes: a rebuilt `texelutil.exe`/`cprgen.exe` at the same
path would go unnoticed (record SHA-256 in `config.json`). (2) With `s1_batch_timeout` = 1,200 s, a batch like the
pilot's `c000051\b00006` (≈ 15 min under load) is near the limit; if it times out, its 200 positions are re-run one by
one, and a position slower than `s1_one_timeout` becomes a candidate instead of getting its true stage-1 verdict.
The estimator stays unbiased (such candidates enter S2 at rate π like any other, where texel restarts from the
INITIAL state and may prove them illegal); it only costs time and a little variance, so it is harmless if rare.

## Part C tooling
`c_recompute.py <outdir> <rawdir> <label> [--ranks]` recomputes a run's estimate from its raw files with independent
code: own parsing and consistency checks (rule counts = draws; survivors = `rule_survivor` = stage-1 lines; FEN
match), stage-2 selection recomputed from its definition and compared with `selected.tsv`, own merge of stage-2 and
retry verdicts (flags legal-vs-illegal conflicts), own python-chess replays, exact-fraction estimate; `--ranks`
re-draws every chunk with `vj_sampler.py`. On the finished smoke run (`D:\tools\runs\smoke`, 9,000 draws) it
reproduces `results/estimate.json` to every printed digit (L = 4.753701e44, SE 2.0760e43, interval
[4.346806e44, 5.160596e44]); selection identical (48); 48/48 replays; 0 problems (`raw/c_recompute_smoke.txt`).

## Files
- `vj_sampler.py`, `a1_ranks_check.py`, `a1b_jump_check.py`, `a2_prepare.py`, `a2_compare.py`,
  `a1e_case_chi2.py`, `a1f_stm_count.py`, `a3_compare_features.py`, `a3b_gen_consistency.py`, `a4_mcpr_node.mjs`, `b_sim.py`,
  `c_recompute.py`, `c_s1_sample.py`.
- `raw/`: every summary output named above; big intermediate files (rank lists, FEN lists, feature tables) are in
  `D:\tools\tmp\vj\`.

## Commands (from this folder; P = `D:\tools\venv\Scripts\python.exe`, scratch S = `D:/tools/tmp/vj`)
```
P -I a1_ranks_check.py D:/tools/builds/cprgen/cprgen.exe S raw
P -I a1b_jump_check.py raw
P -I a2_prepare.py D:/tools/runs/pilot1e7/gen S raw
cpr.exe unrank < S/a2_sortedRanks.txt > S/a2_tromp_fens.txt          (one run)
cprgen.exe unrank S/a2_sortedRanks.txt > S/a2_cprgen_fens.txt
node ../../016-native-generator/node_unrank.mjs S/a2_sortedRanks.txt > S/a2_node_fens.txt
P -I a2_compare.py S/a2_sortedRanks.txt S/a2_tromp_fens.txt S/a2_cprgen_fens.txt raw/a2_selection.tsv raw
P -I vj_sampler.py ranks 31415926 0 25000; ... 12345 25000; ... 777 600000     (fresh and e.p. sets)
cprgen.exe unrank|features|mults|classify <file>; node ../../013-illegality-causes/features.mjs <file> 0 <n>
P -I a3_compare_features.py <native> <node> <label>
cprgen.exe gen 31415926 0 1 25000 1 S/gen31415926 --all; P -I a3b_gen_consistency.py S
node a4_mcpr_node.mjs S/ep_fens.txt; node a4_mcpr_node.mjs S/fresh50k_fens.txt 10000
cprgen.exe ranks <seed> <chunk> 10000000 | P -I a1f_stm_count.py <label>     (seeds/chunks 555/0, 555/1, 8086/5, 20261204/200)
P -I a1e_case_chi2.py S/cprgen_size.txt S/fresh50k_fens.txt S/ep600k_fens.txt
P -I c_recompute.py D:/tools/runs/smoke raw smoke --ranks
P -I -B b_sim.py ../../018-big-run <seed> <reps> raw [config-substring outname]   (seeds 20261204, 777, 4242, 31337)
```
