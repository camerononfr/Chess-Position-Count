# Experiment 002: 1,000-Position Fixed-Seed Pilot Pipeline

## Objective
Build a working, end-to-end, scientifically honest sampling and classification pipeline (`unrank -> sound illegality filter -> proof-game prover/verifier -> Horvitz-Thompson partial-identification 95% CI`) over 1,000 fresh fixed-seed positions from Tromp's rankable space (`N = 8726713169886222032347729969256422370854716254`).

## Environment & Reproducibility
- **OS / Hardware**: Windows 11 Home 10.0.26300, Intel i5-12400F (6 cores / 12 logical), 31.83 GB RAM
- **Runtime**: Node.js `v26.12.1`
- **Sampling PRNG & Seed**: Unbiased SHA-256 counter-mode rejection sampling (`val < floor(2^160 / N) * N`) with fixed seed string:
  `chess-positions-session1-pilot-1000-v1`
- **Files**:
  - `classifier.mjs`: Sound static + 1-ply retrograde illegality classifier.
  - `chess_rules.mjs`: FIDE legal move generator, `perft`, SAN/UCI proof-game replayer, and bounded heuristic beam prover (`beamWidth=32, maxPlies=60, maxMs=100`).
  - `run_pilot.mjs`: End-to-end driver.
  - `sample_1000.tsv`: All 1,000 sampled ranks, FENs, multiplicities, verdicts, and reasons.
  - `raw_output.txt`: Captured console output.
- **Exact Command**:
  ```powershell
  node experiments/002-pilot-pipeline/run_pilot.mjs | Tee-Object -FilePath experiments/002-pilot-pipeline/raw_output.txt
  ```

## Independent Pre-Validation of Pipeline Components (`COMPUTED` here)
1. **FIDE move generator (`chess_rules.mjs`)**:
   - `perft(1..4)` from standard starting position = `[20, 400, 8902, 197281]` (**EXACT MATCH**).
   - Replayed all `3/3` multi-promotion proof games in `external/ChessPositionRanking/Texel.out.5` to exact 4-field FEN match.
   - `boundedBeamProofSearch` smoke test solved a 5-ply target (`e2e4 b8c6 d1f3 e7e5 f1c4`) and independently verified it via `verifyUCIProofGame`.
2. **Sound illegality classifier (`classifier.mjs`) tested on `Texel.out.94903` + `Texel.out.95544`**:
   - **False negatives on proven legal positions**: **`0 / 112,754`** (`0.000%`).
   - **True positives on `Legality.hs`-surviving illegals**: **`24,500 / 77,693`** (`31.53%`), including `14,000` via 1-ply retrograde (`No Possible Last Move`), `6,485` via exact pawn-capture assignment budget, `1,824` via corner-bishop rules (Hypothesis 5a + symmetries), `1,203` via LB/DB + trapped-bishop promotion/opposition budgets, and `988` via strict EP legality (exact match to Texel's `491 + 497 = 988` `Lossy FEN conversion` rejections).

## Pilot Sample Results (`n = 1,000`, `COMPUTED` / `ESTIMATED`)
- **Classification counts**:
  - `legal`: `0` (`0.0%`) — bounded 100ms beam search cannot reach typical ~60–100-ply multi-promotion random positions; `texelutil proofgame` (blocked pending C++17+CMake installation) is needed to resolve legal positions at scale.
  - `illegal`: `921` (`92.1%`) — proved illegal by sound rules (487 Both Kings in Check, 196 Side Not To Move in Check, 97 Adjacent Kings, 35 Opposing Pawn Budget, 34 No Possible Last Move, 32 Triple+ Check, 29 Capture-Promotion Budget, 7 Promotion Budget Exceeded, 3 Pawn Capture Budget, 1 Corner Bishop `bBa8` with `bPb7`).
  - `unknown`: `79` (`7.9%`).
- **Honest Partial-Identification Horvitz–Thompson Bounds (`ESTIMATED`)**:
  - Lower scenario (only proven `legal` counted): `0.0000e+0` (`SE = 0`).
  - Upper scenario (`legal + unknown` counted — an **estimated upper bound**, not a point estimate of $L$): `6.8505e+44` (`SE = 7.4131e+43`, upper 95% confidence bound `8.3034e+44`).
  - **Honest 95% partial-identification interval for $L$ (Session 1, pre-`texelutil`)**: **`[0, 8.3034e+44]`**.

---

## Session 2 Resolution (Complete `n = 1,000`, `0` Unknowns)

After installing GCC 16.2.0 / CMake / Ninja and building `texelutil.exe` natively (`D:\tools\builds\texel\texelutil.exe`), we extracted all `79` Session 1 `unknown` FENs to `unknown_79.fen` and ran native `texelutil` proof-game search:

- **Exact Commands**:
  ```powershell
  cmd /c "set PATH=D:\tools\winlibs\mingw64\bin;%PATH% && D:\tools\builds\texel\texelutil.exe -j 12 proofgame -f -o D:\tools\tmp\pilot79\out < experiments\002-pilot-pipeline\unknown_79.fen 2> D:\tools\tmp\pilot79\stderr.log"
  # Completed at pass out08 in 162.3 s; copied out08 -> experiments/002-pilot-pipeline/texel_79_out.txt
  D:\tools\venv\Scripts\python.exe experiments/002-pilot-pipeline/finalize_pilot_1k.py | Tee-Object -FilePath experiments/002-pilot-pipeline/pilot_1k_resolved_output.txt
  ```
- **Resolved Classification Counts (`COMPUTED`)**:
  - `legal`: **`50`** (`5.0%`) — all **`50 / 50`** proof games independently replayed from the starting position and verified to exact 4-field FEN match in `python-chess 1.11.2` (`0` EP legal; multiplicities: `49 × m=1`, `1 × m=2`, average `1/m = 0.990000`).
  - `illegal`: **`950`** (`95.0%`) — `921` via `classifier.mjs` + `29` via `texelutil` (`20 No proof kernel`, `8 No possible last move, all moves rejected`, `1 Other`).
  - `unknown`: **`0`** (`0.0%`).
- **Complete Horvitz–Thompson Estimate (`ESTIMATED`, over `N_CPR`)**:
  - Point estimate: **`4.319723e+44`**
  - Standard error: **`5.972962e+43`**
  - 95% confidence interval: **`[3.149044e+44, 5.490402e+44]`** (`± 1.170679e+44`)
  - Benchmark check: Österlund's `4.823692e+44` and Tromp's `4.822011e+44` both lie comfortably within `0.85 SE` of this estimate.
- **Additional Files**: `unknown_79.fen`, `texel_79_out.txt`, `finalize_pilot_1k.py`, `sample_1000_resolved.tsv`, `pilot_1k_summary.json`, `pilot_1k_resolved_output.txt`.
- **Caveat inherited from `Ranking.hs`**: As quantified in Experiment 004, `Ranking.hs` omits a slice $\Delta U$ contributing bias $B_{\text{total}} \approx 8.18 \times 10^{39}$ (`+0.0017%`), four orders of magnitude smaller than this `n = 1,000` pilot's `SE = 5.97e+43`.
