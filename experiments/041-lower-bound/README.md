# Experiment 041: Lower Bound on D1-Legal Chess Positions

Directory index and reproduction guide for `experiments/041-lower-bound/`.
See [`SUMMARY.md`](SUMMARY.md) for the plain-English overview, headline results, epistemic scopes, Carbon verification record, and proposed `CLAIMS.md` entries, and [`PROOFS.md`](PROOFS.md) for full mathematical proofs.

---

## 1. Directory Index

### Top-Level Documentation & Manifest
- `SUMMARY.md` — Plain-English summary, headline bounds & non-summation contract, family breakdowns, reproduction record, independent Gemini 4 Carbon verification table, and proposed `CLAIMS.md` entries (`C39`–`C42`).
- `PROOFS.md` — Complete mathematical proofs for Sections 0–7 (`F_0`, `F_2`, `F_{2+}`, `Track A`, and 100%-unconditional `F_{uncond}`).
- `README.md` — This directory index and step-by-step reproduction guide.
- `SHA256SUMS.txt` — Lexicographically sorted SHA-256 manifest (UTF-8 without BOM, `\n` line endings) covering every file under `experiments/041-lower-bound/` (excluding `SHA256SUMS.txt`).

### C++ Engines (`src/`, compiled out-of-tree to `D:\tools\builds\041-lower-bound\`)
- `src/count_dp.cpp` — 192-bit exact profile-DP counter across `342` $D_4$ (`185` $D_4 \times \mathbb{Z}_2$) orbits for `Tier 2` (`U_relaxed`) and `Tier 2+` (`U_+valid`), plus `--test-small`, `--validate-unapply`, and `--validate-orbits`.
- `src/count_trackA.cpp` — 192-bit exact DP counter (`raw`, `\Sigma_{ok}^A`, `B_{move}^A`), `--check-traps` (exhaustive all-`k` half-board trap DFS across `411` orbits), and `--sample-trackA` uniform sampler.
- `src/sample_positions.cpp` — Out-of-tree backward-DP uniform sampler (`--self-test`, `--sample-f2`, `--sample-f2p`) for M2 verification.

### Python Scripts (`scripts/`)
- `scripts/uncond_bound.py` — Self-contained `F_{uncond}` exact 12-variable BigInt DP + Bonferroni bound (`--dp`), exhaustive lemma checks (`--lemmas`: Z/wiggle safety, `680` Rank-Peel, `16,840` worst-case `nbr1+nbr1_alt`, `1,910,952` Part B slot-reachability), and `93`-target `python-chess` replay (`--replay`; `--all` runs all three).
- `scripts/run_trackA.py` — `Track A` & `Tier 0` structural invariant checker (`--invariants`), exact count cross-checker (`--counts`: 5-orbit Python DP, `4x4` brute force, `200k` MC), and `230`-target deterministic `python-chess` replay (`--replay`; `--all` runs all three).
- `scripts/phase1_reachability_check.py` — Verifies `K_conn` (`2,684` pairs, `342` $D_4$ / `185` $D_4 \times \mathbb{Z}_2$ orbits), safe king routing (`min >= 12`), `build_hub` across all `342` orbits, `0`-hole closed-set `min |T| >= 12`, and `c=4..16` promotion parity / `tail_b`.
- `scripts/tier0_count.py` — Exact BigInt DP for `Tier 0` (`F_0`, `<= 1` man per `2x2` subgrid) and 4-way bishop / `p_W >= 13` parity tails.
- `scripts/run_exact_counts.py` — Master M1 runner: compiles `src/count_dp.cpp`, runs 4-way validation (`small_board`, `unapply_square`, `orbits`, `1M` MC), runs `tier0_count.py` and `count_dp.exe --run-all`, and emits `data/exact_counts.json`.
- `scripts/bound_ub.py` — Single-threaded exact BigInt / ceil-Chernoff upper bound engine computing `U_{B,move}(F_0)` and `Tier 2` / `Tier 2+` `U_{parity_extra}`, `U_{B,move}`, `U_{B,frag}`, `U_{B,trap}` (`k=0..4`), emitting `data/ub_bounds.json`.
- `scripts/proof_game_solver.py` — Constructive `S_0 -> H(\sigma, stm_H) -> X` proof-game solver (`solve_phase1`, `Design1BEngine`, `expand_sanctuary`, `assemble_hub`, `solve_position`) for `F_0`, `F_2`, and `F_{2+}`.
- `scripts/run_m2_replay.py` — Runs `21` Phase 1 unit tests (`--phase1-only` option), draws `250` uniform samples per family (`F_0`, `F_2`, `F_{2+}`), builds `95` adversarial cases (`25+40+30`), and replays all `845` proof games in `python-chess`.

### Saved Data (`data/`)
- `data/uncond_counts.json` — Exact `F_{uncond}` DP counts (`195,717,858,908,759,120,720`), `BASE_4` & 16-pair tables, `4`-flag DP, `3x3` brute force, and `50k` MC results.
- `data/uncond_replay_summary.json` — Summary JSON for `93/93` `F_{uncond}` `python-chess` proof-game replays (`36,747` plies).
- `data/trackA_counts.json` — Exact `Track A` counts (`34,832,458,909,835,004,067,867,112,128`), 5-orbit Python cross-check, `4x4` brute force, and `200k` MC.
- `data/trackA_replay_summary.json` — Summary JSON for `230/230` `Track A` `python-chess` replays (`239,490` plies).
- `data/trackA_sampled_positions.jsonl.gz` — All `230` verified `Track A` sampled/adversarial target records.
- `data/exact_counts.json` — Exact `Tier 0`, `Tier 2`, and `Tier 2+` DP universe counts and 4-way validation JSON.
- `data/ub_bounds.json` — Exact BigInt / ceil-Chernoff `U_B` bounds and net residuals for `Tier 0`, `Tier 2`, `Tier 2+`, and Combined (`k<=3` and `k<=4`).
- `data/m2_replay_summary.json` — Summary JSON for `21/21` Phase 1 unit tests and `845/845` `M2` (`F_0`, `F_2`, `F_{2+}`) replays (`755,411` plies).
- `data/m2_sampled_positions.jsonl.gz` — All `845` verified `M2` sampled/adversarial target records (`275 F_0 + 290 F_2 + 280 F_{2+}`).

### Raw Logs (`logs/`)
- `logs/uncond_counts_output.txt` — Raw stdout log for `uncond_bound.py --dp`.
- `logs/uncond_lemmas_check.txt` — Exhaustive lemma check log (`Z/Wiggle`, `680` Rank-Peel, `16,840` `nbr1+nbr1_alt`, `1,910,952` Part B).
- `logs/uncond_replay_output.txt` — Per-trial replay log for `93/93` `F_{uncond}` proof games.
- `logs/uncond_replay_games_sample.txt` — Full UCI move lists for representative `F_{uncond}` trials.
- `logs/trackA_invariants_check.txt` — Structural invariant check log (`411` orbits, `0` all-`k` half-board traps, `1,644` hubs, `10,275` banks, `Tier 0` `T_max` & `3,078` `active-strict` checks).
- `logs/trackA_counts_output.txt` — Raw log for `Track A` counts and cross-checks.
- `logs/trackA_replay_output.txt` — Summary log for `230/230` `Track A` replays.
- `logs/trackA_replay_games_sample.txt` — Full UCI move lists for `10` representative `Track A` games.
- `logs/phase1_reachability_check.txt` — Raw log for `K_conn`, safe king routing, `build_hub`, `min |T| >= 12`, and promotion parity checks.
- `logs/count_dp_validation.txt` — 4-way validation log for `count_dp.cpp` and `tier0_count.py`.
- `logs/count_dp_output.txt` — Raw JSON output from `count_dp.exe --run-all`.
- `logs/tier0_output.txt` — Raw JSON output from `tier0_count.py`.
- `logs/bound_ub_output.txt` — Progress & summary log for `bound_ub.py` (`8035.75s`).
- `logs/m2_phase1_unit_test.txt` — Raw output for `21/21` Phase 1 constructive unit tests.
- `logs/m2_replay_output.txt` — Summary log for `845/845` M2 replays (`328.13s`).
- `logs/m2_replay_games_sample.txt` — Full UCI move lists for `12` representative M2 games (`4` per family).

---

## 2. Step-by-Step Reproduction Guide

### Prerequisites & Resource Rules
- **Python**: `D:\tools\venv\Scripts\python.exe -B -I` (`Python 3.12.16`, `python-chess 1.11.2`; `-B` prevents `__pycache__` creation).
- **C++ Compiler**: `D:\tools\winlibs\mingw64\bin\g++.exe` (`g++ 16.2.0`).
- **Thread & Priority Limits**: Run with `<= 2` threads total (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`) and `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`, enforced automatically inside the scripts).
- **Out-of-Tree Build Directory**: `D:\tools\builds\041-lower-bound\` (never place `.exe` or `.pyc` inside `experiments/041-lower-bound/`).

### Step 1: Compile C++ Binaries Out-of-Tree
From repository root `c:\Users\eljay\Music\Chess Positions`:
```powershell
New-Item -ItemType Directory -Force "D:\tools\builds\041-lower-bound" | Out-Null
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++17 -march=native -static -Wall -Wextra "experiments/041-lower-bound/src/count_dp.cpp" -o "D:\tools\builds\041-lower-bound\count_dp.exe"
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++17 -march=native -static -Wall -Wextra "experiments/041-lower-bound/src/count_trackA.cpp" -o "D:\tools\builds\041-lower-bound\count_trackA.exe"
D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++17 -march=native -static -Wall -Wextra "experiments/041-lower-bound/src/sample_positions.cpp" -o "D:\tools\builds\041-lower-bound\sample_positions.exe"
```

### Step 2: Reproduce 100%-Unconditional `F_{uncond}` (`~6 min` total)
```powershell
$env:OMP_NUM_THREADS="1"; $env:OPENBLAS_NUM_THREADS="1"; $env:MKL_NUM_THREADS="1"
D:\tools\venv\Scripts\python.exe -B -I "experiments/041-lower-bound/scripts/uncond_bound.py" --all
```
(Or run individually with `--dp` [`~104s`], `--lemmas` [`~68s`], `--replay` [`~197s`].)

### Step 3: Reproduce `Track A` & `Tier 0` Invariants, Counts, and Replays (`~37 min` total)
```powershell
D:\tools\builds\041-lower-bound\count_trackA.exe --check-traps --out "D:\tools\builds\041-lower-bound\trackA_traps_check.json"
D:\tools\venv\Scripts\python.exe -B -I "experiments/041-lower-bound/scripts/run_trackA.py" --all
```
(Individual flags: `--invariants` [`~14 min`], `--counts` [`~15 min`], `--replay` [`~9 min`].)

### Step 4: Reproduce `Phase 1`, `Track B` Exact DP, `U_B` Bounds, and `845` M2 Replays
```powershell
D:\tools\venv\Scripts\python.exe -B -I "experiments/041-lower-bound/scripts/phase1_reachability_check.py"
D:\tools\venv\Scripts\python.exe -B -I "experiments/041-lower-bound/scripts/run_exact_counts.py"
D:\tools\venv\Scripts\python.exe -B -I "experiments/041-lower-bound/scripts/bound_ub.py"
D:\tools\venv\Scripts\python.exe -B -I "experiments/041-lower-bound/scripts/run_m2_replay.py"
```
(Fast C++ / unit-test smoke checks: `count_dp.exe --test-small`, `count_dp.exe --validate-unapply`, `count_dp.exe --validate-orbits`, `sample_positions.exe --self-test`, and `run_m2_replay.py --phase1-only`.)

### Step 5: Verify `SHA256SUMS.txt` Integrity
```powershell
D:\tools\venv\Scripts\python.exe -B -I -c "import hashlib, pathlib; root=pathlib.Path(r'experiments/041-lower-bound'); raw=(root/'SHA256SUMS.txt').read_bytes(); assert not raw.startswith(b'\xef\xbb\xbf') and b'\r' not in raw; lines=raw.decode('utf-8').splitlines(); checks=[line.split('  ',1) for line in lines]; actual={p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'}; expected={rel:h for h,rel in checks}; assert actual==expected, f'Mismatch: {len(actual)} vs {len(expected)}'; print(f'SHA256SUMS OK: {len(actual)}/{len(expected)} files matched')"
```
