# Experiment 045 Post-Run Job (`post_run_job/`)

Resumable, multi-threaded exact 256-bit post-run job to compute the full all-32 exact two-king upper bounds **`|R_0B|`**, **`|R_0AB|`**, **`|R_1B|`**, **`|R_3|`**, and **`|R_{3,000only}|`** (and the full-45-digit automated Milestone 2 `--b2 off == |R_2|` reproduction gate) once `big9e8` completes and all 12 CPU threads are available.

> [!CAUTION]
> **DO NOT launch with `-Threads 12` while `texelutil` (`big9e8`) is active!**
> While `big9e8` is running, only `-Threads 1 -UseCappedSlot A` is permitted (which routes every invocation through `experiments/045-two-king/run_capped.ps1 -Slot A`).

---

## 1. Exact Zero-Gap, Zero-Overlap Shard Manifest (`manifest.json`)

Generated deterministically by [`build_manifest.py`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/build_manifest.py) matching `SPEC_R3.md` §4.1 & §4.5:

| Group | Subcases | Evaluated Pairs | Symmetry Weight | Full Pairs | Shards | CLI Command |
|---|---:|---:|---:|---:|---:|---|
| **`case 000` (`-, -, noEP`)** | `1` | `1,806` | `2` (`fk ∈ 0..3`) | `3,612` | **`64`** (strided, 28–29 pairs/shard) | `--shard <id> 64 --ray on --b2 <on\|off> --ma on` |
| **`(-, -, EP)`** | `1` | `21,893` | `2` (`bf ∈ 0..3` union) | `43,786` | **`64`** (strided, 342–343 pairs/shard) | `--subcase-shard - - 1 <id> 64 --b2 <on\|off> --ma on` |
| **6 one-side-castling EP** | `6` | `4,294` | `1` (direct) | `4,294` | **`24`** (`4` strided shards/subcase) | `--subcase-shard <wc> <bc> 1 <id> 4 --b2 <on\|off> --ma on` |
| **6 one-side-castling noEP** | `6` | `348` | `1` (direct) | `348` | **`6`** (`1` shard/subcase) | `--subcase-shard <wc> <bc> 0 0 1 --b2 <on\|off> --ma on` |
| **18 both-sides-castling (9 noEP + 9 EP)** | `18` | `119` | `1` (direct) | `119` | **`18`** (`1` shard/subcase) | `--subcase-shard <wc> <bc> <fp> 0 1 --b2 <on\|off> --ma on` |
| **TOTAL (All 32 Subcases)** | **`32`** | **`28,460`** | — | **`52,159`** | **`176`** | Atomic `.tmp -> rename` JSON checkpoint per shard |

Every shard checkpoint records `n_eval_pairs`, `wtm_raw_{no,with}_ma`, `wtm_weighted_{no,with}_ma`, `S_raw_{no,with}_ma[0..8]` (for `case 000` 8-ray shards), wall time, and exact `GetProcessTimes` CPU time. Because `S_0` of every 8-ray shard is the exact non-ray (`K_far` unconstrained) count, a single `r3_full` run yields **`|R_0B|`, `|R_0AB|`, `|R_1B|`, `|R_3|`, AND `|R_{3,000only}|`** simultaneously across all 32 subcases and all 18 cases!

---

## 2. Build Binary Out-of-Tree (No Repo Binaries)

```powershell
New-Item -ItemType Directory -Force -Path D:\tools\builds\twoking045, D:\tools\tmp\045, D:\tools\runs\twoking045_ckpt | Out-Null
& D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -static `
    "experiments\045-two-king\counter\twoking_counter.cpp" `
    -o "D:\tools\builds\twoking045\twoking_counter.exe"
```

Verify self-tests first (~15s):
```powershell
& D:\tools\venv\Scripts\python.exe -B -I "experiments\045-two-king\counter\verify_unit_045.py"
```

---

## 3. Post-`big9e8` Copy-Paste Launch Commands (`12` Threads)

### Step A — Automated Full-45-Digit Milestone 2 Gate (`--b2 off == |R_2|`)
Reproduces Experiment `044`'s `|R_0|, |R_0A|, |R_1|, |R_2|` (`985277214587862047462011545154379649487140090`) digit-for-digit across all 176 shards (`0`-digit assertion inside `merge_045.py`):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "experiments\045-two-king\post_run_job\run_full_045.ps1" `
    -Mode b2off_gate -Threads 12 `
    -CkptDir "D:\tools\runs\twoking045_ckpt" `
    -OutJson "experiments\045-two-king\post_run_job\final_b2off_gate.json"
```
- **Calibrated 12-thread ETA (`ESTIMATED`):** ~`30–45` minutes wall (~`6–9` CPU-hours across all `176` shards).

### Step B — Full Exact Non-Ray 2-King Bound (`|R_0B|` & `|R_0AB|` across all 32 subcases)
(Optional fast intermediate milestone; `other31_b2on` checkpoints produced here are automatically reused by Step C!)
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "experiments\045-two-king\post_run_job\run_full_045.ps1" `
    -Mode r0b_full -Threads 12 `
    -CkptDir "D:\tools\runs\twoking045_ckpt" `
    -OutJson "experiments\045-two-king\post_run_job\final_r0b_exact_counts.json"
```
- **Calibrated 12-thread ETA (`ESTIMATED`):** ~`2–3` hours wall (~`20–35` CPU-hours).

### Step C — Flagship Full Exact `|R_3|` (plus `|R_0B|, |R_0AB|, |R_1B|, |R_{3,000only}|`)
Resumes automatically if interrupted (every completed shard is an atomic `.json` file under `D:\tools\runs\twoking045_ckpt\`):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "experiments\045-two-king\post_run_job\run_full_045.ps1" `
    -Mode r3_full -Threads 12 `
    -CkptDir "D:\tools\runs\twoking045_ckpt" `
    -OutJson "experiments\045-two-king\post_run_job\final_r3_exact_counts.json"
```
- **Calibrated 12-thread ETA (`ESTIMATED`):** ~`6–11` hours wall (~`70–130` CPU-hours with 64-shard Stage 2 pooling and `< 1.2 GB` RSS/worker via 15M-cell watermark flushing; safe overnight run with full atomic resume!).

---

## 4. Independent Post-Run Verification & Clean-Room Spot Check

1. Re-run `merge_045.py` standalone to re-verify all 176 shard checksums, exact pair totals, alternating 8-ray `S_0..S_8` sums, inclusion lattice (`R_3 <= R_1B <= R_0B`, `R_3 <= R_0AB <= R_0B`, `R_3 < R_2`), and z-score agreement against Milestone 1's 1M Tromp HT projections:
   ```powershell
   & D:\tools\venv\Scripts\python.exe -B -I "experiments\045-two-king\post_run_job\merge_045.py" `
       --manifest "experiments\045-two-king\post_run_job\manifest.json" `
       --ckpt-dir "D:\tools\runs\twoking045_ckpt" `
       --mode r3_full `
       --out "experiments\045-two-king\post_run_job\final_r3_exact_counts.json"
   ```
2. Cross-check single-pair & single-shard outputs against the clean-room engine (`experiments/045-two-king/verify_exact/`): e.g. compare `sub_KQ_kq_noEP_s000of001.json`, `sub_K_k_noEP_s000of001.json == sub_Q_q_noEP_s000of001.json`, and spot-check individual `case 000` shards.
3. Verify zero binaries/caches inside the repository (`Get-ChildItem -Recurse experiments\045-two-king -Include *.exe,*.o,*.pyc,__pycache__`).

---

## 5. Smoke Test Evidence
See [`smoke_test_output.txt`](file:///c:/Users/eljay/Music/Chess%20Positions/experiments/045-two-king/post_run_job/smoke_test_output.txt) for the end-to-end `-Threads 1 -UseCappedSlot A` smoke test proving atomic checkpointing, resume-skip behavior, exact pair-count validation, and exact 256-bit `merge_045.py` reconciliation on real shards.
