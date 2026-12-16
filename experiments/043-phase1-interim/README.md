# 043: what phase 1 of the big run already tells us (interim, 8 Dec 2026)

Phase 1 of the big run (`experiments/018-big-run/`, outdir `D:\tools\runs\big9e8`) finished at 19:40:47 on 8 Dec; stage 2
started at 20:01. The owner asked what can be learned before stage 2 ends. This folder computes it from phase 1 alone.
(Numbered 043, not 042: 042 was suggested to the owner as the new number for the untracked `041-lower-bound` folder,
whose number collides with the committed `041-review-c36-c37`.)

## Files
- `phase1_interim.py`: read-only; reads the 900 `s1\c*.done.json` files (each holds the chunk's counts and the m_cpr
  histogram of its candidates) and the pilot's saved `estimate.json`; writes nothing. Light (seconds), so safe while
  stage 2 runs. Imports `018-big-run/estimate.py` read-only with `python -B` (no bytecode written) to cross-check.
- `phase1_interim_output.txt`: its output. Command (from this folder):
  `D:\tools\venv\Scripts\python.exe -B -I phase1_interim.py > phase1_interim_output.txt`

## What phase 1 alone gives
Every legal position that Tromp's space can draw (m_cpr ≥ 1) passes the sound cheap rules and texel stage 1 (whose
known caveats are bounded by CLAIMS C11: ≤ 1.65e40 at 95%), so it is a candidate. Therefore

    L ≤ U := (N/n) · Σ_candidates 1/m + B_omit      (up to sampling error and the C11 caveat).

U is exactly `estimate.py`'s formula with no stage-2 illegal found (its "high" version with an empty stage-2 list).
Stage 2 then subtracts the candidates that are illegal: the final estimate is U − (N/n)(1/π) Σ_{S2 illegal} 1/m, and
its low end also subtracts the unresolved ones.

## Results (`phase1_interim_output.txt`; counts COMPUTED by the run, U ESTIMATED; not yet verified by a second agent)
- 900,000,000 draws; 74,872,441 survivors (8.31916%); 50,801,071 candidates (5.64456%); mean 1/m over candidates
  0.980046 (pilot 0.97997).
- **U = 4.827627e44, SE 6.62e40 (0.0137%), 95% CI [4.826330e44, 4.828924e44] (±0.0269%)**. The sampling half-width is
  as projected (C22, C36: ±0.0269%), 2.98× narrower than Österlund's ±0.0802%. Relative variance per draw 16.909
  (pilot 16.92, C17 model 17.05). One-sided 95% upper limit on L: U + 1.645 SE + C11 bound = 4.828880e44.
- Cross-check: `estimate.py`'s own `compute` gives the same U and SE (MATCH; same formula, not an independent check).
- Health of the data: the spread of the 900 chunk estimates gives an SE 0.988× the draw-level one; lag-1
  autocorrelation −0.077 (|r| < 0.10 expected); no shift across the 5 Dec stop (z = −0.70) or the 6 Dec shutdown
  (z = +0.63). Survivor and candidate rates agree with the pilot's (z = +0.24 and +0.59); U agrees with the pilot's
  same quantity, 4.823586e44 ± 0.13% (z = +0.64).
- **Österlund's 4.823692e44 is 0.0816% below U (z = +1.89).** Expected, since U counts every candidate as legal: if
  his estimate were exact, 0.0815% (SE 0.043%) of our candidates would be illegal. The pilot found 1 illegal in 2,851
  (0.035%) and Österlund 17 in 100,000 of his candidates (0.017%, a different space, quoted for scale).
- ESTIMATED projection, not a result: with an illegal share of 0.017-0.035% the final point estimate would be about
  4.8259e44-4.8268e44, 0.047-0.065% above Österlund's and inside his CI [4.819822e44, 4.827561e44]; the unresolved
  stage-2 positions widen the final interval on the low side.

## What only stage 2 can tell
How many candidates are illegal (it proves the sampled ones legal by replayed proof games, or leaves them unresolved),
so the point estimate itself, the width of the unresolved band, and whether the result moves toward Österlund's or
stays near U. Without stage 2, U is only an estimate of an upper limit.
