# Post-Run Checklist: From `big9e8` Completion to Verified Level-2 Estimate

> **Purpose**: Comprehensive, operational, copy-paste-ready runbook covering every step after the pre-registered $9 \times 10^8$-draw big run (`D:\tools\runs\big9e8`, `experiments/018-big-run/big_run.json` v2, `CLAIMS.md` `C25`–`C26`) completes, through independent primary verification, Stage-2 unknown settlement, pre-registered secondary control-variate analysis, exploratory checks, independent sign-off, and project closure.
>
> **Standing Rules (`AGENTS.md`, `HANDOFF.md`, `DECISIONS.md`)**:
> - Label every claim `PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`.
> - **NEVER** edit any file inside `D:\tools\runs\big9e8\`, `experiments/018-big-run/`, `external/`, `D:\tools\src\`, or `D:\tools\builds\` until full independent verification is **PASS**.
> - **NEVER** trust a Stage-2 `texelutil` `illegal:` verdict (`C23`, `C25`). A Stage-2 position counts as `legal` **only** via a FIDE-legal proof game from `S_0` replayed in `python-chess` with **zero null moves** (`--`, `Z0`, `0000`, `@@@@`), and counts as `illegal` **only** via an explicit written proof or verified machine-checkable certificate signed off by an independent verifier subagent (`HANDOFF.md:89-90`).
> - Save **every** command output and verification log under `experiments/041-big-run-results/` (or the independent verifier's folder under `experiments/007-spotchecks/`). No saved log = not done.
> - Python executable: `D:\tools\venv\Scripts\python.exe -I` (`python-chess 1.11.2`). No third-party installs; nothing posted externally; do not edit `AGENTS.md` without explicit owner permission.
> - **Shell note**: All multi-line Python snippets below use PowerShell **single-quoted** here-strings (`@' ... '@`) piped to `python.exe -I -` (or saved to a `.py` file when using `ProcessPoolExecutor` under Windows `spawn`) so PowerShell 5.1 performs zero variable/quote mangling.

---

## Pre-Registered Reference Constants (Frozen Before `big9e8` Start, 2026-12-05)

All hashes below are `COMPUTED` directly from the workspace and `D:\tools\builds\` and match `LOG.md` (Session 6 launch record) and V-J / V-K1 / V-M reports:

| Artifact | Path | Expected SHA-256 (full 64 hex / `progress.log` 16-hex prefix) |
|---|---|---|
| Runner | `experiments/018-big-run/pipeline.py` | `10aba6507104c25c63ee93cce46d3e69cdcd6ab89f223e103395ef19a378fc92` (`10aba6507104c25c`) |
| Estimator | `experiments/018-big-run/estimate.py` | `ac5bbcfe53bc086b7d3d4180fc764bedb8e0ee375d0d8f64ced73eab427cd31f` (`ac5bbcfe53bc086b`) |
| 1-ply retro | `experiments/018-big-run/retro.py` | `cd2e0096dfde08cfd5214d1f9963d98982c025ae4ff6b247bc41cac11952d90b` (`cd2e0096dfde08cf`) |
| Config v2 | `experiments/018-big-run/big_run.json` | `2ffe073dc11d2b388ad890f6590ee4b2df93efee0cfc8b01ef0dbddb746dccc6` |
| Native generator | `D:\tools\builds\cprgen\cprgen.exe` | `4ca56de30780cc0a7151d87088dbeaaaa685fd864b64770cf25ba50282af8397` (`4ca56de30780cc0a`) |
| Patched Texel | `D:\tools\builds\texel-patched\texelutil.exe` | `462c48c896e792bdf5f61f8ebcb2a578178c18c26913e3ab7ba746dc3b069a02` (`462c48c896e792bd`) |

Pre-registered run settings (`big_run.json` v2):
- `seed = 20261205`, `n_chunks = 900`, `draws_per_chunk = 1,000,000` (total `n = 900,000,000`),
- `s2_seed = 2`, `s2_pi = 0.001`, `s1_batch = 200`, `s2_batch = 4`,
- `texel_env = {"TEXEL_PATCH_EP": "1", "TEXEL_PATCH_NFI": "1"}` (Stage 1),
- `texel_env_s2 = {"TEXEL_PATCH_EP": "1"}` (Stage 2, retries, fallback — `TEXEL_PATCH_NFI` **unset**),
- `retry_seeds = [1, 2, 3, 4, 5, 6]`, `fb_max_preds = 48`, `fb_timeout = 300`,
- Exact space size: `N_cpr = 8726713169886222032347729969256422370854716254`,
- C7 bias corrections: `B_omit = 6.64e39 ± 8.8e38` (primary `m_cpr`), `B_total = 8.18e39 ± 9.2e38` (Tromp `m_full` convention).

---

## Phase 1: Run Completion, Task Removal & Read-Only Freeze

Run all commands from the repository root (`C:\Users\eljay\Music\Chess Positions`) in PowerShell.

### 1.1 Confirm Clean Run Completion
Check (a) `"all phases complete"` in `progress.log`, (b) zero leftover runner / `texelutil` / `cprgen` processes, (c) clean `console.txt`, and (d) final `progress.json` counters.

```powershell
$RUN = "D:\tools\runs\big9e8"
$EXP = "experiments\041-big-run-results"
New-Item -ItemType Directory -Force -Path "$EXP\logs", "$EXP\frozen", "$EXP\triage", "$EXP\proofs", "$EXP\cv" | Out-Null

# 1. Confirm completion marker and phase milestones in progress.log
Select-String -Path "$RUN\progress.log" -Pattern "start/resume|code sha256|NOTE:|phase [1-5]|all phases complete|error|failed" |
  ForEach-Object { $_.Line } | Tee-Object "$EXP\logs\01_progress_milestones.txt"

# Inspect final 15 lines of progress.log
Get-Content "$RUN\progress.log" -Tail 15 | Tee-Object "$EXP\logs\01_progress_tail.txt"

# 2. Confirm ZERO stray runner / texelutil / cprgen processes
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -in @("python.exe","texelutil.exe","cprgen.exe") -and ($_.CommandLine -match "pipeline\.py|big_run\.json|big9e8|texelutil|cprgen") } |
  Select-Object ProcessId, ParentProcessId, Name, CommandLine |
  Format-Table -AutoSize | Out-String | Tee-Object "$EXP\logs\01_stray_pids.txt"

# 3. Inspect progress.json and verify console.txt has no tracebacks or unexpected lines beyond progress.log
Get-Content "$RUN\progress.json" | Tee-Object "$EXP\logs\01_progress_json.txt"
@'
import json
from pathlib import Path

run = Path(r"D:\tools\runs\big9e8")
plog = run.joinpath("progress.log").read_text(encoding="utf-8").splitlines()
clog = run.joinpath("console.txt").read_text(encoding="utf-8").splitlines() if run.joinpath("console.txt").exists() else []
plog_set = set(plog)
extra = [l for l in clog if l not in plog_set]
print(f"progress.log lines: {len(plog)}, console.txt lines: {len(clog)}, extra lines in console.txt: {len(extra)}")
for l in extra[:50]:
    print("  EXTRA:", l)
assert any("all phases complete" in l for l in plog[-5:]), "NOT COMPLETE!"
prog = json.loads(run.joinpath("progress.json").read_text(encoding="utf-8"))
assert prog["chunks_done"] == 900 and prog["draws_done"] == 900_000_000, prog
assert prog["s2_batches_done"] == prog["s2_batches_total"], prog
assert prog["fallback_done"] == prog["fallback_total"], prog
print("PASS 1.1: progress.log complete and progress.json counters consistent.")
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "$EXP\logs\01_console_check.txt"
```

**Gate 1.1 (MUST PASS before proceeding)**:
- `progress.log` ends with `all phases complete`.
- `01_stray_pids.txt` shows **zero** active `pipeline.py` / `texelutil.exe` / `cprgen.exe` processes.
- `console.txt` has **zero** Python tracebacks or unhandled exceptions (extra lines, if any, are solely `estimate.py`'s printed summary table at Phase 6; note `"stage 1: batch ... failed (rc=timeout); running its 200 positions one by one"` and `"position kept as candidate after error"` in `progress.log` are expected pre-registered timeout fallbacks — count and record them).
- `progress.json` reports `chunks_done == 900`, `draws_done == 900000000`, `s2_batches_done == s2_batches_total`, `fallback_done == fallback_total`.

### 1.2 Remove the Logon Auto-Resume Scheduled Task
Remove `"ChessPositions big run - resume at sign-in"` (installed in Session 6b):

```powershell
# Option A: double-click or run experiments\018-big-run\autostart_remove.cmd
# Option B: direct non-interactive command (no pause prompt)
schtasks /Delete /TN "ChessPositions big run - resume at sign-in" /F | Tee-Object "$EXP\logs\02_autostart_remove.txt"

# Confirm task is gone (expected: non-zero exit / "cannot find the file specified")
schtasks /Query /TN "ChessPositions big run - resume at sign-in" 2>&1 | Tee-Object "$EXP\logs\02_autostart_verify_gone.txt"
```

**Gate 1.2**: `schtasks /Query` confirms the scheduled task no longer exists.

### 1.3 Freeze & Archive Primary Results into `experiments/041-big-run-results/`
Copy (never move or alter) all primary outputs and build deterministic `.gz` archives (matching `experiments/017-pilot-1e7/results/` and `DECISIONS.md` D3) plus a complete SHA-256 manifest.

```powershell
$RUN = "D:\tools\runs\big9e8"
$FROZEN = "experiments\041-big-run-results\frozen"

# 1. Copy unmodified text/JSON outputs
foreach ($rel in @("results\estimate.txt", "results\estimate.json", "config.json", "progress.log", "progress.json", "console.txt", "s2\selection_meta.json")) {
    $src = Join-Path $RUN $rel
    if (Test-Path $src) { Copy-Item $src -Destination (Join-Path $FROZEN (Split-Path $rel -Leaf)) }
}
if (Test-Path "D:\tools\runs\big9e8_autostart.log") {
    Copy-Item "D:\tools\runs\big9e8_autostart.log" -Destination "$FROZEN\big9e8_autostart.log"
}

# 2. Create deterministic gzip archives (mtime=0) + SHA-256 manifest
@'
import glob, gzip, hashlib, io, json
from pathlib import Path

run = Path(r"D:\tools\runs\big9e8")
frozen = Path(r"experiments\041-big-run-results\frozen")

def gz_copy(src: Path, dst: Path):
    with src.open("rb") as fin, dst.open("wb") as raw_out:
        with gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw_out, mtime=0) as fout:
            while chunk := fin.read(1 << 20):
                fout.write(chunk)

gz_copy(run / "s2" / "selected.tsv", frozen / "selected.tsv.gz")
gz_copy(run / "results" / "s2_results.txt", frozen / "s2_results.txt.gz")
gz_copy(run / "results" / "replay.tsv", frozen / "replay.tsv.gz")

done_files = sorted(glob.glob(str(run / "s1" / "c*.done.json")))
assert len(done_files) == 900, f"Expected 900 done.json files, found {len(done_files)}"
with (frozen / "chunks_done.jsonl.gz").open("wb") as raw_f:
    with gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw_f, mtime=0) as gzf:
        with io.TextIOWrapper(gzf, encoding="utf-8", newline="\n") as fout:
            for p in done_files:
                fout.write(json.dumps(json.loads(Path(p).read_text(encoding="utf-8")), separators=(",", ":")) + "\n")

def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

lines = ["# Frozen copies in experiments/041-big-run-results/frozen/"]
for p in sorted(frozen.iterdir()):
    if p.is_file() and p.name != "SHA256SUMS.txt":
        lines.append(f"{sha256(p)}  {p.name}")

lines.append("")
lines.append("# Key raw files in D:\\tools\\runs\\big9e8 (read-only anchor)")
for rel in ["config.json", "progress.log", "s2/selected.tsv", "results/s2_results.txt",
            "results/replay.tsv", "results/estimate.json", "results/estimate.txt",
            "gen/c000000.surv.tsv", "s1/c000000.s1.txt", "gen/c000899.surv.tsv", "s1/c000899.s1.txt"]:
    p = run / rel
    lines.append(f"{sha256(p)}  D:/tools/runs/big9e8/{rel}")

(frozen / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print("\n".join(lines))
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\03_freeze_manifest.txt"
```

### 1.4 Protect `D:\tools\runs\big9e8` Read-Only
Prevent accidental modification of any raw run file during verification and settlement:

```powershell
# Mark all files under D:\tools\runs\big9e8 read-only until Phase 5 sign-off completes
attrib +R "D:\tools\runs\big9e8\*.*" /S
```
*(Remember: `estimate_settled.py` and all verification scripts are strictly read-only on `D:\tools\runs\big9e8` and write all outputs under `experiments/041-big-run-results/` or `experiments/007-spotchecks/`.)*

---

## Phase 2: Independent Primary Verification (V-J & V-M Rigor)

All Phase-2 checks MUST be run by (or replicated verbatim by) an independent verifier subagent who did not run settlement or post-processing. Save all logs under `experiments/041-big-run-results/logs/` (lead) and `experiments/007-spotchecks/<new-verifier>/` (independent verifier).

### 2.1 Verify Pre-Registered Code, Config & Binary Hashes Across ALL Starts/Resumes

```powershell
@'
import hashlib, json
from pathlib import Path

EXPECTED_CODE = {
    "pipeline.py": "10aba6507104c25c63ee93cce46d3e69cdcd6ab89f223e103395ef19a378fc92",
    "estimate.py": "ac5bbcfe53bc086b7d3d4180fc764bedb8e0ee375d0d8f64ced73eab427cd31f",
    "retro.py":    "cd2e0096dfde08cfd5214d1f9963d98982c025ae4ff6b247bc41cac11952d90b",
}
EXPECTED_BIN = {
    "cprgen":    "4ca56de30780cc0a7151d87088dbeaaaa685fd864b64770cf25ba50282af8397",
    "texelutil": "462c48c896e792bdf5f61f8ebcb2a578178c18c26913e3ab7ba746dc3b069a02",
}
EXPECTED_BIG_RUN_JSON = "2ffe073dc11d2b388ad890f6590ee4b2df93efee0cfc8b01ef0dbddb746dccc6"

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

# 1. Workspace files & binaries on disk
for k, h in EXPECTED_CODE.items():
    got = sha(Path("experiments/018-big-run") / k)
    assert got == h, f"Workspace {k} hash mismatch: {got} != {h}"
assert sha("experiments/018-big-run/big_run.json") == EXPECTED_BIG_RUN_JSON
assert sha(r"D:\tools\builds\cprgen\cprgen.exe") == EXPECTED_BIN["cprgen"]
assert sha(r"D:\tools\builds\texel-patched\texelutil.exe") == EXPECTED_BIN["texelutil"]

# 2. Run config.json matches big_run.json and expected hashes
run = Path(r"D:\tools\runs\big9e8")
cfg = json.loads((run / "config.json").read_text(encoding="utf-8"))
pre = json.loads(Path("experiments/018-big-run/big_run.json").read_text(encoding="utf-8"))
for k in ("seed","n_chunks","draws_per_chunk","s2_seed","s2_pi","retry_seeds",
          "texel_env","texel_env_s2","texelutil","cprgen","s1_batch","s2_batch","fb_max_preds","fb_timeout"):
    assert cfg.get(k) == pre.get(k), f"config mismatch for {k}: {cfg.get(k)} != {pre.get(k)}"
assert "TEXEL_PATCH_NFI" not in cfg["texel_env_s2"], "C23 VIOLATION: NFI in Stage 2!"
assert cfg["_code_sha256"] == EXPECTED_CODE, f"config _code_sha256 mismatch: {cfg['_code_sha256']}"
assert cfg["_binaries_sha256"] == EXPECTED_BIN, f"config _binaries_sha256 mismatch: {cfg['_binaries_sha256']}"

# 3. Every start/resume line in progress.log has identical 16-hex prefixes and ZERO 'NOTE: code changed'
plog = (run / "progress.log").read_text(encoding="utf-8").splitlines()
note_lines = [l for l in plog if "NOTE: code changed" in l]
assert not note_lines, f"Code changed mid-run: {note_lines}"
hash_lines = [l for l in plog if "code sha256:" in l]
starts = [l for l in plog if "start/resume:" in l]
expected_fragment = (
    "code sha256: "
    + " ".join(f"{k} {v[:16]}" for k, v in EXPECTED_CODE.items())
    + "; binaries: "
    + " ".join(f"{k} {v[:16]}" for k, v in EXPECTED_BIN.items())
)
assert len(hash_lines) == len(starts) and len(starts) >= 1, f"starts={len(starts)} hash_lines={len(hash_lines)}"
for hl in hash_lines:
    assert expected_fragment in hl, f"Unexpected hash line: {hl}"
print(f"PASS 2.1: {len(starts)} start/resume entries, all code/config/binary hashes identical and pre-registered.")
for s in starts:
    print("  START/RESUME:", s)
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\04_hash_audit.txt"
```

### 2.2 Verify All 900 Chunks (`c000000..c000899`) & Stop-Boundary Stationarity
Checks all 900 chunks (`draws == 10^6`, rule counts sum to `10^6`, `surv.tsv == surv.fen == s1.txt == rule_survivor`, row-for-row FEN order alignment, valid Stage-1 statuses, single completion in `progress.log`, zero leftover `tmp_*` dirs, exact rank-rejection rate, and statistical stationarity around the **5 Dec stop [`c000068–70`]** and **6 Dec power-off [`c000332`]** plus any later resume boundaries).

```powershell
@'
import collections, json, math, re, statistics
from pathlib import Path

run = Path(r"D:\tools\runs\big9e8")
N_CPR = 8726713169886222032347729969256422370854716254
EXACT_REJ = 1.0 - N_CPR / (1 << 153)

tmp_dirs = list((run / "s1").glob("tmp_*"))
assert not tmp_dirs, f"Leftover tmp dirs: {tmp_dirs}"

plog = (run / "progress.log").read_text(encoding="utf-8").splitlines()
s1_logged = collections.Counter()
for l in plog:
    m = re.match(r"\S+ \S+ s1 c(\d{6}):", l)
    if m:
        s1_logged[int(m.group(1))] += 1

problems = []
draws_tot = rej_tot = surv_tot = cand_tot = 0
s1_status_tot = collections.Counter()
rules_tot = collections.Counter()
chunk_stats = []  # (c, surv, cand, ill, cand_frac, mean_inv_m, finished)

for c in range(900):
    base = f"c{c:06d}"
    if s1_logged[c] != 1:
        problems.append(f"{base}: logged {s1_logged[c]} times in progress.log")
    done = json.loads((run / "s1" / f"{base}.done.json").read_text(encoding="utf-8"))
    st = dict(l.split() for l in (run / "gen" / f"{base}.stats").read_text(encoding="utf-8").splitlines() if l.strip())
    draws = int(st["draws"])
    if draws != 1_000_000 or done["draws"] != 1_000_000:
        problems.append(f"{base}: draws={draws}, done={done['draws']}")
    rules = {k: int(v) for k, v in st.items() if k.startswith("rule_")}
    if sum(rules.values()) != draws:
        problems.append(f"{base}: rule sum {sum(rules.values())} != {draws}")
    rules_tot.update(rules)
    draws_tot += draws
    rej_tot += int(st["rank_rejections"])

    with (run / "gen" / f"{base}.surv.tsv").open(encoding="utf-8") as f_tsv, \
         (run / "gen" / f"{base}.surv.fen").open(encoding="utf-8") as f_fen, \
         (run / "s1" / f"{base}.s1.txt").open(encoding="utf-8") as f_s1:
        n_rows = 0
        c_status = collections.Counter()
        c_m_cpr = collections.Counter()
        c_m_full = collections.Counter()
        for l_tsv, l_fen, l_s1 in zip(f_tsv, f_fen, f_s1):
            n_rows += 1
            rt = l_tsv.rstrip("\r\n").split("\t")
            tf = " ".join(l_fen.split()[:4])
            ts = l_s1.split()
            sf = " ".join(ts[:4])
            if rt[2] != tf or rt[2] != sf:
                problems.append(f"{base} row {n_rows}: FEN mismatch ({rt[2]} / {tf} / {sf})")
                break
            status = ts[6].rstrip(":") if len(ts) > 6 else "missing"
            c_status[status] += 1
            if status in ("unknown", "legal"):
                c_m_full[int(rt[3])] += 1
                c_m_cpr[int(rt[4])] += 1
            elif status != "illegal":
                problems.append(f"{base} row {n_rows}: unexpected s1 status {status!r}")
        extra = f_tsv.readline() or f_fen.readline() or f_s1.readline()
        if extra or n_rows != rules["rule_survivor"] or n_rows != done["survivors"]:
            problems.append(f"{base}: line count mismatch rows={n_rows} rule_survivor={rules['rule_survivor']} done={done['survivors']}")

    c_cand = c_status["unknown"] + c_status["legal"]
    if c_cand != done["candidates"]:
        problems.append(f"{base}: candidates {c_cand} != done {done['candidates']}")
    if {str(k): v for k, v in c_m_cpr.items()} != done["m_cpr_hist"]:
        problems.append(f"{base}: m_cpr_hist mismatch vs done.json")
    if {str(k): v for k, v in c_m_full.items()} != done["m_full_hist"]:
        problems.append(f"{base}: m_full_hist mismatch vs done.json")

    surv_tot += n_rows
    cand_tot += c_cand
    s1_status_tot.update(c_status)
    w_sum = sum(cnt / m for m, cnt in c_m_cpr.items())
    chunk_stats.append((c, n_rows, c_cand, c_status["illegal"], c_cand / n_rows, w_sum / 1_000_000.0, done["finished"]))

obs_rej = rej_tot / (draws_tot + rej_tot)
se_rej = math.sqrt(EXACT_REJ * (1 - EXACT_REJ) / (draws_tot + rej_tot))
z_rej = (obs_rej - EXACT_REJ) / se_rej
print(f"900 chunks checked: draws={draws_tot:,}, survivors={surv_tot:,} ({surv_tot/draws_tot:.6f}), candidates={cand_tot:,} ({cand_tot/draws_tot:.6f})")
print(f"stage-1 statuses: {dict(s1_status_tot)}")
print(f"rank rejections: {rej_tot:,}, obs rate={obs_rej:.8f}, exact={EXACT_REJ:.8f}, z={z_rej:+.2f}")
print(f"first-match rules: {dict(rules_tot)}")

def seg_summary(label, lo, hi):
    sub = [x for x in chunk_stats if lo <= x[0] <= hi]
    ms = statistics.mean(x[1] for x in sub)
    mc = statistics.mean(x[2] for x in sub)
    mw = statistics.mean(x[5] for x in sub)
    print(f"  Segment {label:24s} (c{lo:03d}..c{hi:03d}, k={len(sub):3d}): mean_surv={ms:8.1f}, mean_cand={mc:8.1f}, mean_w={mw:.6f}")

print("\nBoundary stationarity across run regimes:")
seg_summary("Pre-stop 1 (5 Dec)", 0, 67)
seg_summary("Straddling stop 1", 68, 70)
seg_summary("Between stop 1 & 2", 71, 331)
seg_summary("Shutdown chunk c332", 332, 332)
seg_summary("Post-resume 2 (6 Dec+)", 333, 899)

all_w = [x[5] for x in chunk_stats]
mean_w, sd_w = statistics.mean(all_w), statistics.stdev(all_w)
outliers = [(x[0], round((x[5] - mean_w) / sd_w, 2)) for x in chunk_stats if abs((x[5] - mean_w) / sd_w) > 4.0]
print(f"Chunk-level w=sum(1/m)/1e6: mean={mean_w:.7f}, sd={sd_w:.7f}, |z|>4 outliers: {outliers}")
for c_check in (67, 68, 69, 70, 71, 331, 332, 333):
    z = (chunk_stats[c_check][5] - mean_w) / sd_w
    print(f"  Boundary chunk c{c_check:06d}: surv={chunk_stats[c_check][1]}, cand={chunk_stats[c_check][2]}, z_w={z:+.2f}")

print(f"\nProblems found: {len(problems)}")
for p in problems[:30]:
    print("  PROBLEM:", p)
assert not problems, "CHUNK INTEGRITY FAILED!"
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\05_chunks_900_audit.txt"
```

### 2.3 Independent Rank Re-Draw (`vj_sampler.py`) & Native `cpr.exe` / `cprgen.exe` Unrank Spot Check
Re-draw full `10^6`-draw rank streams for 6 boundary/spread chunks (`0, 68, 70, 332, 450, 899`) using V-J's independent Python `xoshiro256**` implementation (`experiments/007-spotchecks/J-session4/vj_sampler.py`), verify all `~1,200` sampled sorted ranks (including EP, castling, and `m_full > 1`) via `D:\tools\builds\cprgen\cprgen.exe unrank`, and cross-check a stratified subset of `150` sorted ranks (random + EP + castling + `m_full > 1`) against Tromp's native GHC `D:\tools\builds\cpr\dist-newstyle\build\x86_64-windows\ghc-9.8.4\cpr-native-0.1.0.0\x\cpr\build\cpr\cpr.exe unrank` *(note per V-J `J-session4/README.md:81`: GHC `cpr.exe unrank` averages ~1.5 s/rank, so `150` ranks take ~3–4 min wall time, whereas `1,200` ranks take ~30 min)*.

```powershell
@'
import random, subprocess, sys
from pathlib import Path
sys.path.insert(0, "experiments/007-spotchecks/J-session4")
from vj_sampler import draw_ranks

CPR_EXE = r"D:\tools\builds\cpr\dist-newstyle\build\x86_64-windows\ghc-9.8.4\cpr-native-0.1.0.0\x\cpr\build\cpr\cpr.exe"
CPRGEN_EXE = r"D:\tools\builds\cprgen\cprgen.exe"

run = Path(r"D:\tools\runs\big9e8")
scratch = Path(r"D:\tools\tmp\postrun_verify")
scratch.mkdir(parents=True, exist_ok=True)
spot_chunks = [0, 68, 70, 332, 450, 899]
rng = random.Random(20261210)
sample_rows = []  # (rank, expected_fen4, expected_m_full)
ghc_rows = []     # stratified ~150-rank subset for Tromp's native GHC cpr.exe (~3-4 min)

for c in spot_chunks:
    base = f"c{c:06d}"
    st = dict(l.split() for l in (run / "gen" / f"{base}.stats").read_text(encoding="utf-8").splitlines() if l.strip())
    ranks, r_rej = draw_ranks(20261205, c, 1_000_000)
    assert r_rej == int(st["rank_rejections"]), f"{base}: rej {r_rej} != {st['rank_rejections']}"
    tsv = [l.split("\t") for l in (run / "gen" / f"{base}.surv.tsv").read_text(encoding="utf-8").splitlines() if l.strip()]
    bad = sum(1 for row in tsv if ranks[int(row[0])] != int(row[1]))
    assert bad == 0, f"{base}: {bad} rank mismatches!"
    print(f"PASS {base}: {len(tsv):,} survivor ranks & {r_rej:,} rejections match independent xoshiro256** identically")
    special = [r for r in tsv if r[2].split()[3] != "-" or r[2].split()[2] != "-" or int(r[3]) > 1]
    chosen = rng.sample(tsv, min(150, len(tsv))) + rng.sample(special, min(50, len(special)))
    for row in chosen:
        sample_rows.append((int(row[1]), row[2], int(row[3])))
    ghc_chosen = rng.sample(tsv, min(15, len(tsv))) + rng.sample(special, min(10, len(special)))
    for row in ghc_chosen:
        ghc_rows.append((int(row[1]), row[2], int(row[3])))

# 1. Verify all ~1,200 sorted ranks against cprgen.exe unrank
unique_all = sorted({r[0]: (r[1], r[2]) for r in sample_rows}.items())
ranks_all = scratch / "spot_ranks_all.txt"
ranks_all.write_text("".join(f"{r}\n" for r, _ in unique_all), encoding="utf-8", newline="\n")
proc_gen = subprocess.run([CPRGEN_EXE, "unrank", str(ranks_all)], capture_output=True, check=True)
gen_lines = [l.strip() for l in proc_gen.stdout.decode("utf-8").splitlines() if l.strip()]
assert len(gen_lines) == len(unique_all)
mm_gen = sum(1 for (rk, (ef, em)), l in zip(unique_all, gen_lines) if " ".join(l.split()[:4]) != ef or int(l.split()[5]) != em)
assert mm_gen == 0, f"cprgen unrank mismatches: {mm_gen}"
print(f"PASS cprgen.exe unrank: {len(unique_all)}/{len(unique_all)} sorted ranks match FEN4 and m_full with 0 mismatches.")

# 2. Verify stratified ~150 sorted ranks against Tromp's native GHC cpr.exe unrank
unique_ghc = sorted({r[0]: (r[1], r[2]) for r in ghc_rows}.items())
ranks_ghc = scratch / "spot_ranks_ghc.txt"
ranks_ghc.write_text("".join(f"{r}\n" for r, _ in unique_ghc), encoding="utf-8", newline="\n")
with ranks_ghc.open("rb") as fin:
    proc_cpr = subprocess.run([CPR_EXE, "unrank"], stdin=fin, capture_output=True, check=True)
cpr_lines = [l.strip() for l in proc_cpr.stdout.decode("utf-8").splitlines() if l.strip()]
assert len(cpr_lines) == len(unique_ghc)
mm_cpr = 0
for (rk, (exp_fen4, exp_mf)), line in zip(unique_ghc, cpr_lines):
    toks = line.split()
    got_fen4 = " ".join(toks[:4])
    got_mf = int(toks[5])
    if got_fen4 != exp_fen4 or got_mf != exp_mf:
        mm_cpr += 1
        print(f"MISMATCH rank={rk}: got ({got_fen4}, {got_mf}) vs expected ({exp_fen4}, {exp_mf})")
assert mm_cpr == 0
print(f"PASS native GHC cpr.exe unrank: {len(unique_ghc)}/{len(unique_ghc)} stratified sorted ranks match FEN4 and m_full with 0 mismatches.")
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\06_ranks_and_cpr_spot.txt"
```

### 2.4 Recompute Stage-2 `π = 0.001` Selection, Independently Merge Stage-2 Outputs, Assert ZERO Stage-2 `illegal:`, & Replay 100% of Proofs (Zero Null Moves!)
Saved to a `.py` file first so Windows `spawn` `ProcessPoolExecutor` works cleanly:

```powershell
@'
import glob, hashlib, json, math
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path
import chess

NULL_TOKS = {"--", "z0", "0000", "@@@@"}

def replay_check(args):
    goal, proof_tokens = args
    b = chess.Board()
    for i, tok in enumerate(proof_tokens, 1):
        if tok.lower() in NULL_TOKS:
            return goal, False, f"null move token {tok!r} at ply {i}"
        try:
            mv = b.parse_san(tok)
        except Exception as e:
            return goal, False, f"bad san {tok!r} at ply {i}: {e}"
        if not mv or mv == chess.Move.null() or not b.is_legal(mv):
            return goal, False, f"illegal/null move {tok!r} at ply {i}"
        b.push(mv)
    got = " ".join(b.fen(en_passant="legal").split()[:4])
    return (goal, True, f"{len(proof_tokens)} plies") if got == goal else (goal, False, f"reached {got}")

def main():
    run = Path(r"D:\tools\runs\big9e8")
    cfg = json.loads((run / "config.json").read_text(encoding="utf-8"))
    thresh = Fraction(str(cfg["s2_pi"])) * (1 << 64)
    seed, s2_seed = cfg["seed"], cfg["s2_seed"]

    # 1. Recompute Stage-2 selection from raw gen/ and s1/ files across all 900 chunks
    recomputed = []
    n_cand = 0
    for c in range(cfg["n_chunks"]):
        base = f"c{c:06d}"
        with (run / "gen" / f"{base}.surv.tsv").open(encoding="utf-8") as ft, \
             (run / "s1" / f"{base}.s1.txt").open(encoding="utf-8") as fs:
            for lt, ls in zip(ft, fs):
                toks = ls.split()
                st = toks[6].rstrip(":") if len(toks) > 6 else "missing"
                if st in ("unknown", "legal"):
                    n_cand += 1
                    rt = lt.rstrip("\r\n").split("\t")
                    idx = int(rt[0])
                    h = hashlib.sha256(f"{s2_seed}:{seed}:{c}:{idx}".encode()).digest()
                    if int.from_bytes(h[:8], "big") < thresh:
                        recomputed.append((c, idx, int(rt[3]), int(rt[4]), rt[2]))

    theirs = []
    for l in (run / "s2" / "selected.tsv").read_text(encoding="utf-8").splitlines():
        if l.strip():
            c_s, i_s, mf_s, mc_s, line = l.split("\t", 4)
            theirs.append((int(c_s), int(i_s), int(mf_s), int(mc_s), " ".join(line.split()[:4])))
    assert recomputed == theirs, f"selected.tsv mismatch: {len(recomputed)} vs {len(theirs)}"
    exp_sel = n_cand * float(cfg["s2_pi"])
    z_sel = (len(theirs) - exp_sel) / math.sqrt(exp_sel * (1 - float(cfg["s2_pi"])))
    print(f"PASS selection: {len(theirs):,} / {n_cand:,} candidates (expected {exp_sel:.1f}, z={z_sel:+.2f}), 100% row-identical.")

    # 2. Assert ZERO raw Stage-2 illegal: verdicts & independently merge batches/retry/fallback
    batch_files = sorted(glob.glob(str(run / "s2" / "batches" / "b*" / "final.txt")))
    retry_files = sorted(glob.glob(str(run / "s2" / "retry_seed*" / "*" / "final.txt")))
    fb_files    = sorted(glob.glob(str(run / "s2" / "fallback" / "*" / "final.txt")))
    all_s2_files = batch_files + retry_files + fb_files + [str(run / "results" / "s2_results.txt")]

    raw_illegal_hits = []
    untrusted_rewrites = 0
    merged = {}
    for fp in batch_files:
        for l in Path(fp).read_text(encoding="utf-8").splitlines():
            if l.strip():
                merged[" ".join(l.split()[:4])] = l
    for fp in retry_files + fb_files:
        for l in Path(fp).read_text(encoding="utf-8").splitlines():
            if l.strip():
                toks = l.split()
                if len(toks) > 6 and toks[6].rstrip(":") == "legal":
                    merged[" ".join(toks[:4])] = l

    for fp in all_s2_files:
        for l in Path(fp).read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            toks = l.split()
            st = toks[6].rstrip(":") if len(toks) > 6 else "missing"
            if st == "illegal":
                raw_illegal_hits.append((fp, " ".join(toks[:4])))
            if "untrusted-stage2-illegal" in l:
                untrusted_rewrites += 1
    assert not raw_illegal_hits, f"C25 VIOLATION: Stage-2 illegal found: {raw_illegal_hits[:10]}"
    print(f"PASS C25 guard: 0 raw Stage-2 illegal lines across {len(all_s2_files):,} files ({untrusted_rewrites} sanitized untrusted-stage2-illegal lines).")

    s2_res = {}
    for l in (run / "results" / "s2_results.txt").read_text(encoding="utf-8").splitlines():
        if l.strip():
            s2_res[" ".join(l.split()[:4])] = l
    assert set(merged.keys()) == set(s2_res.keys()), f"Merged key mismatch: {len(merged)} vs {len(s2_res)}"
    for k in s2_res:
        st_m = merged[k].split()[6].rstrip(":")
        st_r = s2_res[k].split()[6].rstrip(":")
        assert st_m == st_r, f"Merge status mismatch on {k}: {st_m} vs {st_r}"
    print(f"PASS independent merge: all {len(s2_res):,} statuses match results/s2_results.txt.")

    # 3. Replay 100% of legal proof games from results/s2_results.txt in python-chess (rejecting null moves)
    jobs = []
    legal_status_rows = 0
    for _, _, _, _, f4 in theirs:
        line = s2_res.get(f4, "")
        toks = line.split()
        if toks[6:7] == ["legal:"]:
            legal_status_rows += 1
            assert len(toks) >= 8 and toks[7] == "proof:", f"Malformed legal line lacking proof token: {f4}"
            jobs.append((f4, toks[8:]))
    assert len(jobs) == legal_status_rows, f"jobs={len(jobs)} != legal_status_rows={legal_status_rows}"

    with ProcessPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(replay_check, jobs, chunksize=64))
    bad = [r for r in results if not r[1]]
    assert not bad, f"Replay failures ({len(bad)}): {bad[:5]}"

    rep_tsv = {}
    for l in (run / "results" / "replay.tsv").read_text(encoding="utf-8").splitlines():
        if l.strip():
            g, ok, _ = l.split("\t")
            rep_tsv[g] = (ok == "OK")
    assert all(rep_tsv.get(g) is True for g, _, _ in results)
    print(f"PASS 100% independent replay: {len(results):,}/{len(results):,} legal proof games strictly FIDE-legal with 0 null moves.")

if __name__ == "__main__":
    main()
'@ | Set-Content -Encoding UTF8 "experiments\041-big-run-results\verify_selection_and_replay.py"

D:\tools\venv\Scripts\python.exe -I "experiments\041-big-run-results\verify_selection_and_replay.py" |
  Tee-Object "experiments\041-big-run-results\logs\07_selection_c25_replay.txt"
```

### 2.5 Stage-1 Spot Re-Runs (V-J C.7) & Exact-`Fraction` Automatic Estimate Recomputation

```powershell
# 1. Stage-1 spot re-run: 2,000 random survivors across 200 random chunks (seeded) with exact Stage-1 env
@'
import os, random, subprocess
from pathlib import Path

run = Path(r"D:\tools\runs\big9e8")
scratch = Path(r"D:\tools\tmp\postrun_verify")
scratch.mkdir(parents=True, exist_ok=True)
rng = random.Random("big9e8-s1-spot-20261210")

chosen_fens, expected_lines = [], []
for c in rng.sample(range(900), 200):  # 200 chunks x 10 survivors = 2,000 positions
    base = f"c{c:06d}"
    fens = (run / "gen" / f"{base}.surv.fen").read_text(encoding="utf-8").splitlines()
    s1s  = (run / "s1"  / f"{base}.s1.txt").read_text(encoding="utf-8").splitlines()
    for idx in rng.sample(range(len(fens)), 10):
        chosen_fens.append(fens[idx])
        expected_lines.append(s1s[idx])

in_p, out_p = scratch / "s1_spot2000.in", scratch / "s1_spot2000.out"
in_p.write_text("\n".join(chosen_fens) + "\n", encoding="utf-8", newline="\n")
env = dict(os.environ)
env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
for k in list(env):
    if k.startswith("TEXEL_PATCH_"):
        env.pop(k)
env["TEXEL_PATCH_EP"] = "1"
env["TEXEL_PATCH_NFI"] = "1"

with in_p.open("rb") as fin, out_p.open("wb") as fout:
    subprocess.run(
        [r"D:\tools\builds\texel-patched\texelutil.exe", "-j", "1", "proofgame", "-f"],
        stdin=fin, stdout=fout, env=env, check=True
    )
got_lines = [l.rstrip("\r\n") for l in out_p.read_text(encoding="utf-8").splitlines() if l.strip()]
diffs = [(i, e, g) for i, (e, g) in enumerate(zip(expected_lines, got_lines)) if e != g]
assert len(got_lines) == len(expected_lines) and not diffs, f"Stage-1 spot diffs: {len(diffs)} {diffs[:3]}"
print(f"PASS Stage-1 spot re-run: {len(got_lines)}/{len(got_lines)} output lines identical token-for-token.")
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\08_stage1_spot2000.txt"

# 2. Exact-Fraction recomputation of automatic estimate (read-only) & cross-check against results/estimate.json
D:\tools\venv\Scripts\python.exe -I experiments/040-post-run-checklist/estimate_settled.py `
  --outdir D:\tools\runs\big9e8 `
  --out-txt experiments\041-big-run-results\automatic_recomputed.txt `
  --out-json experiments\041-big-run-results\automatic_recomputed.json |
  Tee-Object "experiments\041-big-run-results\logs\09_auto_estimate_exact.txt"

@'
import json
from pathlib import Path
orig = json.loads(Path(r"D:\tools\runs\big9e8\results\estimate.json").read_text(encoding="utf-8"))
reco = json.loads(Path(r"experiments\041-big-run-results\automatic_recomputed.json").read_text(encoding="utf-8"))
assert orig["stage2_outcomes"] == reco["automatic"]["stage2_outcomes"]
for conv in ("estimate_m_cpr_plus_B_omit", "estimate_tromp_convention_m_full_plus_B"):
    for ver in ("low", "high"):
        for field in ("L", "SE", "SE_phase1", "SE_phase2"):
            a = orig[conv][ver][field]
            b = reco["automatic"][conv][ver][field]
            rel = abs(a - b) / max(abs(a), 1.0)
            assert rel < 1e-14, f"{conv}.{ver}.{field}: {a} vs {b} (rel={rel})"
print("PASS exact-Fraction recomputation matches pipeline estimate.json across all conventions and SE components (rel diff < 1e-14).")
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\09_auto_estimate_diff.txt"
```

---

## Phase 3: Settling Stage-2 Unknowns (`estimate.json -> unknowns`, ~9–18 Expected)

### 3.1 Inventory & Prioritize Unknowns
Extract all unresolved Stage-2 positions with multiplicity weight impact (`(N_cpr / 9e8) / (0.001 * m_cpr) ≈ 9.696e39 / m_cpr`):

```powershell
@'
import json, sys
from pathlib import Path
import chess
sys.path.insert(0, "experiments/018-big-run")
import retro

est = json.loads(Path(r"D:\tools\runs\big9e8\results\estimate.json").read_text(encoding="utf-8"))
unks = est["unknowns"]
N_CPR = 8726713169886222032347729969256422370854716254
lines = ["id\tchunk\tdraw\tm_cpr\tweight_delta\tin_check\tn_men\tn_pawns\tn_retro1\ttexel_status\ttexel_info\tfen"]
fens_out, bare_out = [], []
for i, u in enumerate(unks, 1):
    b = chess.Board(u["fen"] + " 0 1")
    n_men = len(b.piece_map())
    n_pawns = len(b.pieces(chess.PAWN, chess.WHITE)) + len(b.pieces(chess.PAWN, chess.BLACK))
    n_preds = len(retro.predecessors(b))
    w_delta = (N_CPR / est["draws"]) / (est["pi"] * u["m_cpr"])
    lines.append(f"{i}\t{u['chunk']}\t{u['draw']}\t{u['m_cpr']}\t{w_delta:.3e}\t{int(b.is_check())}\t{n_men}\t{n_pawns}\t{n_preds}\t{u.get('texel_status','')}\t{u.get('texel_info','')}\t{u['fen']}")
    fens_out.append(u["fen"])
    bare_out.append(u["fen"] + " 0 1")

Path(r"experiments\041-big-run-results\triage\unknowns_inventory.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
Path(r"experiments\041-big-run-results\triage\unknowns_fens.txt").write_text("\n".join(fens_out) + "\n", encoding="utf-8", newline="\n")
Path(r"experiments\041-big-run-results\triage\remaining_bare.in").write_text("\n".join(bare_out) + "\n", encoding="utf-8", newline="\n")
print(f"Extracted {len(unks)} Stage-2 unknowns.")
for l in lines:
    print(l)
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\10_unknowns_inventory.txt"
```

### 3.2 Triage Decision Tree: Track A (Legality Proofs) vs Track B (Illegality Proofs)

> **Non-negotiable evidentiary rules**:
> - **Track A (`legal`)**: MUST yield a complete FIDE-legal move sequence from standard `S_0` (`rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -`) replayed in `python-chess` with **zero null moves** (`--`, `Z0`, `0000`, `@@@@`) matching the exact 4-field D1 FEN.
> - **Track B (`illegal`)**: NEVER accept a `texelutil` Stage-2 `illegal:` verdict (`C25`). MUST yield either (i) a verified machine-checkable certificate from `experiments/039-hard-pos-certifier/` or (ii) a complete written formal proof (matching `experiments/022-pilot-unknowns/pos13_illegality_proof.md`, corroborated by an exhaustive solver + positive controls), **AND** independent verification by a fresh subagent.
> - **Honest residual (`unknown`)**: Any position that resists both Track A and Track B remains `"verdict": "unknown"` and is conservatively bounded both ways (never guessed, never dropped).

#### Track A — Proving Legality (Run on Remaining Unknowns, Prioritize `m_cpr = 1` and `untrusted-stage2-illegal`)
All `texelutil` calls below MUST put `D:\tools\winlibs\mingw64\bin` on `PATH`, set `TEXEL_PATCH_EP=1`, and leave **`TEXEL_PATCH_NFI` UNSET**, feeding **bare 6-field FENs** (`<fen4> 0 1`).

1. **Step A1 — Extended `-rndkernel` Retry Seeds & Weighted/Greedy Direct A\* Search**:
   - Extra randomized-kernel retries (seeds `7..20`, `3600 s` cap each; note PowerShell uses `Start-Process -RedirectStandardInput`, NOT `<`):
     ```powershell
     $env:PATH = "D:\tools\winlibs\mingw64\bin;$env:PATH"
     Remove-Item Env:TEXEL_PATCH_* -ErrorAction SilentlyContinue
     $env:TEXEL_PATCH_EP = "1"
     foreach ($s in 7..20) {
         $dir = "D:\tools\tmp\big9e8_triage\retry_s$s"
         New-Item -ItemType Directory -Force -Path $dir | Out-Null
         Start-Process -FilePath "D:\tools\builds\texel-patched\texelutil.exe" `
           -ArgumentList @("-j","1","proofgame","-f","-o","$dir\out","-retry","-rnd","$s","-rndkernel") `
           -RedirectStandardInput "experiments\041-big-run-results\triage\remaining_bare.in" `
           -RedirectStandardOutput "$dir\progress.txt" `
           -RedirectStandardError "$dir\stderr.txt" `
           -NoNewWindow -Wait
     }
     ```
   - Direct single-position A\* / weighted A\* / greedy search (`texelutil.cpp:174-176`: `proofgame [-w a:b] [-d] [-m maxNodes] [-v] [-na] [-nokernel] [-i "initFen"] [-ipgn "initPgnFile"] "goalFen"`):
     ```powershell
     # Replace <fen4> with the 4-field FEN of the unknown being probed:
     D:\tools\builds\texel-patched\texelutil.exe proofgame -w 1:5  -na -m 2000000 "<fen4> 0 1"
     D:\tools\builds\texel-patched\texelutil.exe proofgame -w 1:10 -na -m 2000000 "<fen4> 0 1"
     D:\tools\builds\texel-patched\texelutil.exe proofgame -w 0:1  -na -m 2000000 "<fen4> 0 1"
     D:\tools\builds\texel-patched\texelutil.exe proofgame -w 0:1  -na -nokernel -m 2000000 "<fen4> 0 1"
     ```
2. **Step A2 — Full 1-Ply `retro.py` Predecessor Search (Beyond `fb_max_preds = 48`)**:
   - Recall V-M Finding 5: Phase 4b stopped at 48 predecessors in square order (missing the true predecessor in 26/60 random games when median predecessor count was ~100).
   - For any position whose `n_retro1 > 48` (especially any tagged `untrusted-stage2-illegal` or capture-only check), enumerate ALL predecessors with `experiments/018-big-run/retro.py`, prioritize quiet moves, lower check complexity, or unused EP squares, run bare-FEN `texelutil -j 1 proofgame -f -o` (`TEXEL_PATCH_EP=1`, no NFI), append the final move `m`, and replay from `S_0` in `python-chess` rejecting null moves.
3. **Step A3 — 2-Ply `retro.py` Predecessor Search (C9 EP-Predecessor Escape)**:
   - Recall `HANDOFF.md:139-140` & `C9`: if a legal position's true last move followed an opponent double pawn push leaving a strictly legal EP capture (`C9` witness pattern), even the true 1-ply predecessor `Y` (which carries an EP square) can stay unresolved in Stage 2.
   - Generate 1-ply predecessors `Y` that carry an EP square (`y.ep_square is not None`), step back 1 additional ply via `retro.predecessors(Y)` (specifically undoing the double pawn push to `Z`), run `texelutil proofgame -f -o` on `Z`, append `(double_push, last_move)`, and replay the full proof from `S_0` in `python-chess`.
4. **Step A4 — Manual / Waypoint Proof Construction**:
   - If a position shows valid proof kernels (no structural obstruction found by Track B) yet automated A\* stalls on a tricky piece-unblocking or cage-evacuation maneuver, decompose via an intermediate waypoint `W` (`S_0 -> W -> target`), solve each leg with `texelutil proofgame -i "<start_fen>" "<goal_fen>"` (or `-ipgn` / hand play), concatenate, and replay end-to-end from `S_0` in `python-chess`.

#### Track B — Proving Illegality (General Certifier + Formal Manual Proof)
Run Track B in parallel with Track A1–A4 on all remaining unknowns!

1. **Step B1 — Run the Automated Hard-Position Certifier (`experiments/039-hard-pos-certifier/`)**:
   - **Pre-check frozen `039` SHA-256 hashes** before certifying:
     - `experiments/039-hard-pos-certifier/cert_engine.cpp`: `b9d4aca7319cd662252c7bc4a99767a13491a77b526825dd393ad43cbb7508ac`
     - `D:\tools\builds\cert039\cert_engine.exe`: `7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1`
     - `experiments/039-hard-pos-certifier/certify.py`: `35e9995cec55e8eadc01dfeeccdf8258c6350eb1436ff1f6b75ee6aa044a10bf`
     - `experiments/039-hard-pos-certifier/verify_cert.py`: `7f21a875bc8805d51b20503b8e9d4b08d0a7637524dfb3a0894012d95d950d09`
     - `experiments/039-hard-pos-certifier/proofs.md`: `4f37325b00f9a4273afe9550e965e562b49b8d0289020d049dc27d32903a3e14`
   - **Certify unknowns & run clean-room `verify_cert.py`** (single-threaded, `BELOW_NORMAL_PRIORITY_CLASS`, defaults `--max-nodes 20000000 --max-kernels 200000 --max-retro 4 --max-rank-branches 64`; emits `schema_version: "cert039-v1"` JSON directly accepted by both `estimate_settled.py` and `apply_cv.py`!):

```powershell
# 1. Verify frozen 039 certifier SHA-256 hashes
@'
import hashlib
from pathlib import Path

EXPECTED_039 = {
    "experiments/039-hard-pos-certifier/cert_engine.cpp": "b9d4aca7319cd662252c7bc4a99767a13491a77b526825dd393ad43cbb7508ac",
    r"D:\tools\builds\cert039\cert_engine.exe":           "7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1",
    "experiments/039-hard-pos-certifier/certify.py":      "35e9995cec55e8eadc01dfeeccdf8258c6350eb1436ff1f6b75ee6aa044a10bf",
    "experiments/039-hard-pos-certifier/verify_cert.py":  "7f21a875bc8805d51b20503b8e9d4b08d0a7637524dfb3a0894012d95d950d09",
    "experiments/039-hard-pos-certifier/proofs.md":       "4f37325b00f9a4273afe9550e965e562b49b8d0289020d049dc27d32903a3e14",
}
for p, h in EXPECTED_039.items():
    got = hashlib.sha256(Path(p).read_bytes()).hexdigest()
    assert got == h, f"039 SHA-256 mismatch for {p}: {got} != {h}"
    print(f"OK  {got}  {p}")
print("PASS B1 hash audit: all frozen 039 certifier files match.")
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\10b_cert039_hash_audit.txt"

# 2. Run certifier on all Stage-2 unknowns (outputs cert039-v1 JSON + summary)
D:\tools\venv\Scripts\python.exe -I experiments/039-hard-pos-certifier/certify.py `
  --input experiments\041-big-run-results\triage\unknowns_fens.txt `
  --out experiments\041-big-run-results\proofs\cert039_unknowns.json `
  --summary experiments\041-big-run-results\proofs\cert039_unknowns_summary.txt `
  | Tee-Object "experiments\041-big-run-results\logs\10c_cert039_run.txt"

# 3. Clean-room pure-Python verification of every emitted ILLEGAL certificate (exits 0 iff failed == 0)
#    (Add --strict-all-illegal only if every position in the file was certified ILLEGAL.)
D:\tools\venv\Scripts\python.exe -I experiments/039-hard-pos-certifier/verify_cert.py `
  --certs experiments\041-big-run-results\proofs\cert039_unknowns.json `
  --out experiments\041-big-run-results\proofs\cert039_verify_report.txt `
  | Tee-Object "experiments\041-big-run-results\logs\10d_cert039_verify.txt"
```
   *(Output schema `cert039-v1`: `results[]` entries carry `{index, label, input_fen, fen4, verdict: "ILLEGAL"|"UNKNOWN", elapsed_ms, reason, certificate: null | {type: "STATIC_D1"|"FORCED_SEALED_PROM_ROUTING"|"KERNEL_EXHAUSTION"|"RETRO_1PLY", ...}}`. In `settled_unknowns.json`, set `"certificate_path": "experiments/041-big-run-results/proofs/cert039_unknowns.json"` plus `"certificate_sha256"`, `"verified": true`, `"verifier"`, `"verifier_verdict"`, and `"verifier_report_path"` pointing to the independent subagent's report from Section 3.3 — NEVER cite `cert039_verify_report.txt` alone without independent subagent sign-off!)*
2. **Step B2 — Manual Formal Proof + Clean-Room Exhaustive Corroboration (for any position still `UNKNOWN` after A1–A4 & B1)**:
   - Inspect proof kernels (`texelutil proofkernel "<fen4> 0 1"` and randomized Stage-2 kernels) to diagnose whether A\* hits `No solution exists` vs node exhaustion.
   - Write a rigorous, self-contained proof in `experiments/041-big-run-results/proofs/pos_<id>_illegality_proof.md` following `experiments/022-pilot-unknowns/pos13_illegality_proof.md`:
     1. Material, square-colour, promotion (`W >= W'`, `B >= B'`), and capture (`c_W`, `c_B`, `q_w`, `q_b`) accounting.
     2. Fixed/unmoved pawns, castling-pinned kings/rooks, dead/sealed bishops, and piece-entry/exit inequalities.
     3. Local opposing-file potential $O_S(t)$ bounds (`C19` Lemma 1 restricted to file subset $S$) and exhaustive pawn-history case analysis.
     4. Temporal precedence cycle or capture/promotion/routing contradiction closing every case.
     5. Independent exhaustive Python/C++ script corroborating `0` surviving histories **plus positive controls** (perturbing the claimed obstruction produces a replayed legal proof game, confirming the pawn/capture analysis does not over-prune, as in `experiments/024-session6-review/` §1(b)).

### 3.3 Mandatory Independent Subagent Verification of ALL Settled Unknowns
Before ANY settled unknown is entered into `settled_unknowns.json` as final:
- Spawn a fresh independent verifier subagent (who did **NOT** run Track A/B triage or author the proofs).
- For **every** newly settled `legal` position: independent `python-chess` replay from `S_0` (strictly rejecting `--`, `Z0`, `0000`, `@@@@`), exact 4-field D1 FEN match to `D:\tools\runs\big9e8\s2\selected.tsv`, and check against raw triage logs.
- For **every** `illegal` position:
  - If certified by `039-hard-pos-certifier`: independent re-run of `certify.py` and `verify_cert.py` + manual audit of the emitted certificate's logical steps and theorem preconditions.
  - If manually proved: line-by-line adversarial proof audit + independent clean-room solver + positive controls (matching V-K1's verification of `#13` in `experiments/007-spotchecks/K-session5-unknowns/REPORT.md`).
- Save the verifier's report to `experiments/007-spotchecks/<verifier-folder>/REPORT.md` and record its exact path and SHA-256 hash in `settled_unknowns.json`.

### 3.4 Author `settled_unknowns.json` & Reconcile via `estimate_settled.py`
Write `experiments/041-big-run-results/settled_unknowns.json` conforming strictly to `experiments/040-post-run-checklist/settled_unknowns_schema.json` (never editing anything inside `D:\tools\runs\big9e8\`!).

Run the standalone reconciliation tool (`estimate_settled.py`), which replays every newly legal proof in `python-chess` (rejecting null moves), refuses any unverified or self-verified illegal entry, verifies SHA-256 digests of certificates and verifier reports, and computes BOTH the automatic-only baseline and the settled primary estimate in exact `Fraction` arithmetic:

```powershell
# Reconcile settled primary estimate (strictly read-only on D:\tools\runs\big9e8)
# Add --require-complete if 0 unknowns remain; omit if any position stays honestly 'unknown'.
D:\tools\venv\Scripts\python.exe -I experiments/040-post-run-checklist/estimate_settled.py `
  --outdir D:\tools\runs\big9e8 `
  --settled experiments\041-big-run-results\settled_unknowns.json `
  --out-txt experiments\041-big-run-results\settled_estimate.txt `
  --out-json experiments\041-big-run-results\settled_estimate.json `
  --require-verified-legal `
  --require-complete |
  Tee-Object "experiments\041-big-run-results\logs\11_settled_primary_estimate.txt"
```

---

## Phase 4: Both Analyses (Primary + Pre-Registered Secondary CV + Exploratory)

### 4.1 Primary Analysis (Pre-Registered Two-Phase Horvitz–Thompson Estimator)
Report all quantities from `experiments/041-big-run-results/settled_estimate.{txt,json}` with explicit epistemic labels (`COMPUTED` for counts/replays, `PROVEN` for verified proofs, `ESTIMATED` for `L`, `SE`, `CI95`):

1. **Headline Numbers (BOTH Automatic-Only and Settled)**:
   - **Automatic-only primary** (zero manual settlement): `[L_low - 1.96 SE_low, L_high + 1.96 SE_high]` (full width `%`, narrowing factor vs Österlund's `0.1604%`; projected `1.7–2.2×`, C26).
   - **Settled primary (`m_cpr + B_omit`)**: exact point estimate `L` (or narrow interval if any unknown remains), `SE`, `95% CI`, half-width `±%`, narrowing factor vs Österlund (projected `2.55–2.75×`, C26).
   - **Tromp-convention sensitivity (`m_full + B_total`)**: confirm agreement to ~5–6 significant digits.
2. **Variance Decomposition**:
   - Report `SE_phase1` (`var_share_phase1`), `SE_phase2` (`var_share_phase2`), and `SE_correction = 8.8e38` (`var_share_correction`), plus observed Phase-1 `rel_var_per_draw` (vs pilot `16.92`, C17 model `17.05`) and observed Stage-2 hard-illegal rate `n_illegal / n_selected` (with exact binomial/Poisson comparison to Österlund `17/100,000 = 0.017%` and pilot `1/2,851 = 0.035%`).
3. **Benchmark Consistency Table**:
   - Compare settled `L` against:
     - **Österlund (`numlegal.md`)**: `4.823692e44`, SE `1.974e41`, 95% CI `[4.819822e44, 4.827561e44]` (`±0.0802%`).
     - **Tromp 2M (`C7` corrected)**: `4.822011e44`, SE `1.4029e42`, 95% CI `[4.794514e44, 4.849508e44]` (`±0.570%`).
     - **Settled `pilot1e7` (`C23`)**: `4.823004e44`, SE `6.3016e41`, 95% CI `[4.810653e44, 4.835355e44]` (`±0.256%`).
   - Report `% difference`, `z_indep = (L_big - L_bm) / sqrt(SE_big^2 + SE_bm^2)`, and CI overlap.
4. **Mandatory Stage-1 Bias Caveat (`CLAIMS.md` `C11`, `C12`)**:
   - Explicitly report alongside every headline figure: *"Stage-1 `texelutil` `illegal:` verdicts are trusted without independent proof. `big9e8` ran Stage 1 with both known Stage-1 bug fixes enabled (`TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`, `C9`/`C10`); the joint 95% upper bound on false-rejection bias from `C9`, `C10`, and `C12(b)` is `<= 1.65e40` (`<= 0.0034%` of `L`; point estimate `0`)."*

### 4.2 Pre-Registered Secondary Control-Variate Analysis (`experiments/038-cv-preregistration/`)

> **Pre-Registration Status**: Frozen & 100% blind to `big9e8` (`experiments/038-cv-preregistration/PREREGISTRATION.md`). Always report alongside — **never** instead of — the Primary HT estimate (Section 4.1).
> - **Frozen Model**: `C3_p0_3f_B2o17_4f` ($k = 4$ exact-mean `cpr` features: `Z_U_pass_000`, `Z_S1_pass_000`, `Z_S2_pass_000`, `Z_B2_o17`, multiplicity-weighted by $w_{\text{BC}} = m_{\text{BC,cpr}} / m_{\text{cpr}}$; exact integer numerators from `C31`/`C32`/`C35` `cpr` tables, **never** `head`; frozen $\beta_0$ fit on `pilot1e7` settled).
> - **Predicted Performance (`ESTIMATED`, 10-fold `pilot1e7` OOS / Tromp 1M external OOS)**: $R^2 = 0.46117$ (`1M` OOS `0.45959`), Phase-1 VR $= 1.8559\times$ (SE multiplier `0.7341`); projected `big9e8` settled 95% HW `±0.0228%–0.0256%` (`3.13×–3.52×` narrower than Österlund; automatic full width `0.0595%–0.0804%`, `1.99×–2.70×` narrower).
> - **Manifest Interoperability**: `apply_cv.py --settled` accepts the **exact same** `settled_unknowns.json` file (`experiments/040-post-run-checklist/settled_unknowns_schema.json`) used by `estimate_settled.py`.

#### Step 4.2.1 — Verify Frozen `038` Artifact SHA-256 Hashes Before Running
Every hash MUST match `experiments/038-cv-preregistration/SHA256SUMS.txt` verbatim:

| Artifact | Path | Frozen SHA-256 |
|---|---|---|
| Pre-registered params | `experiments/038-cv-preregistration/prereg_params.json` | `c975cdf38ed998e8c4186493117ef7e9150a742ae6faa816426db999d61f4a29` |
| C++ scanner source | `experiments/038-cv-preregistration/cv_scan.cpp` | `9bb22a69368878eaa37156140b04bb9ef546772d5bf772c2c5e7b834aed5d75a` |
| Analyzer script | `experiments/038-cv-preregistration/apply_cv.py` | `7b41533e25c96e901ca4fdd58c3f02c7d97a612e3ac38d45105cb89db1602a3d` |
| Pre-registration doc | `experiments/038-cv-preregistration/PREREGISTRATION.md` | `c4848e0be980341d72b7640d94a852dd9e19e5eb397f77f61a320cafb118a1de` |
| Out-of-tree binary | `D:\tools\builds\cv038\cv_scan.exe` | `b60b80b25136147a4c275acb434029844b9924e2c97124497bf778f5c1c3be83` |

```powershell
@'
import hashlib
from pathlib import Path

EXPECTED_038 = {
    "experiments/038-cv-preregistration/prereg_params.json": "c975cdf38ed998e8c4186493117ef7e9150a742ae6faa816426db999d61f4a29",
    "experiments/038-cv-preregistration/cv_scan.cpp":        "9bb22a69368878eaa37156140b04bb9ef546772d5bf772c2c5e7b834aed5d75a",
    "experiments/038-cv-preregistration/apply_cv.py":        "7b41533e25c96e901ca4fdd58c3f02c7d97a612e3ac38d45105cb89db1602a3d",
    "experiments/038-cv-preregistration/PREREGISTRATION.md": "c4848e0be980341d72b7640d94a852dd9e19e5eb397f77f61a320cafb118a1de",
    r"D:\tools\builds\cv038\cv_scan.exe":                    "b60b80b25136147a4c275acb434029844b9924e2c97124497bf778f5c1c3be83",
}
for p, h in EXPECTED_038.items():
    got = hashlib.sha256(Path(p).read_bytes()).hexdigest()
    assert got == h, f"038 SHA-256 mismatch for {p}: {got} != {h}"
    print(f"OK  {got}  {p}")
print("PASS 4.2.1: all frozen 038 CV artifacts match pre-registered SHA-256 hashes.")
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\12a_cv_hash_audit.txt"
```
*(If `cv_scan.exe` must be rebuilt from `cv_scan.cpp`: `$env:PATH = "D:\tools\winlibs\mingw64\bin;" + $env:PATH; g++ -O3 -std=c++17 -Wall -Wextra -static experiments\038-cv-preregistration\cv_scan.cpp -o D:\tools\builds\cv038\cv_scan.exe`.)*

#### Step 4.2.2 — Replay `big9e8` Phase-1 Stream & Extract Per-Chunk CV Sufficient Statistics
Strictly read-only on `D:\tools\runs\big9e8`; resumable per chunk (`c000000.cv.json`..`c000899.cv.json`, atomic `.tmp` rename). Estimated runtime after `big9e8` completes: **~2.5–3.5 hours** at `--threads 12` (`RAM < 200 MB`):

```powershell
New-Item -ItemType Directory -Force -Path "D:\tools\tmp\big9e8_cv_chunks" | Out-Null
& D:\tools\builds\cv038\cv_scan.exe scan `
    --outdir D:\tools\runs\big9e8 `
    --cv-chunks D:\tools\tmp\big9e8_cv_chunks `
    --threads 12 `
    --priority below_normal `
    | Tee-Object -FilePath "experiments\041-big-run-results\logs\12b_cv_scan_big9e8.txt"
```
Each chunk JSON (`schema_version: "1.0"`) records `model_id`, `seed`, `chunk`, `draws`, `rank_rejections`, `survivors`, `candidates`, `m_cpr_mismatches`, `feature_names[4]`, `sum_w1`, `sum_w1_sq`, `sum_z[4]`, `sum_zw1[4]`, `sum_zz[4][4]`, and `seconds`.

#### Step 4.2.3 — Run Frozen `apply_cv.py` (Automatic + Settled) & Check Diagnostic Gates
Strictly read-only on `D:\tools\runs\big9e8` (refuses writing inside `--outdir`):

```powershell
# (A) Automatic-only CV (can run immediately after Step 4.2.2, before manual settlement):
& D:\tools\venv\Scripts\python.exe -I experiments\038-cv-preregistration\apply_cv.py `
    --outdir D:\tools\runs\big9e8 `
    --cv-chunks D:\tools\tmp\big9e8_cv_chunks `
    --params experiments\038-cv-preregistration\prereg_params.json `
    --out-json experiments\041-big-run-results\cv\big9e8_cv_auto.json `
    --out-txt experiments\041-big-run-results\cv\big9e8_cv_auto.txt `
    | Tee-Object -FilePath "experiments\041-big-run-results\logs\12c_cv_apply_auto.txt"

# (B) Settled CV (after Phase 3.4 settled_unknowns.json is independently verified):
& D:\tools\venv\Scripts\python.exe -I experiments\038-cv-preregistration\apply_cv.py `
    --outdir D:\tools\runs\big9e8 `
    --cv-chunks D:\tools\tmp\big9e8_cv_chunks `
    --params experiments\038-cv-preregistration\prereg_params.json `
    --settled experiments\041-big-run-results\settled_unknowns.json `
    --require-verified-legal `
    --out-json experiments\041-big-run-results\cv\big9e8_cv_settled.json `
    --out-txt experiments\041-big-run-results\cv\big9e8_cv_settled.txt `
    | Tee-Object -FilePath "experiments\041-big-run-results\logs\12d_cv_apply_settled.txt"
```

**Mandatory Pre-Registered Diagnostic Gates (`big9e8_cv_settled.json -> diagnostics`, `parity`)**:
1. **Per-chunk parity (hard fail)**: `900/900` chunks verified, `m_cpr_mismatches == 0`, exact match on `draws`, `survivors`, `candidates`, `rank_rejections` vs `s1/c*.done.json`, `sum_w1`/`sum_w1_sq` matching exact rational `A1`/`A2` within `1e-11`.
2. **Feature-balance gate on $(\bar{Z} - \mu_Z)$**:
   - **`PASS`**: $\max_{j \in \{0..3\}} |z_j| \le 3.0$ **and** Mahalanobis $\chi^2_4$ $p \ge 0.005$ $\implies$ report Secondary CV cleanly.
   - **`WARN`**: $3.0 < \max_j |z_j| \le 4.0$ **or** $10^{-4} \le p < 0.005$ $\implies$ inspect per-chunk feature means for drift, then report Secondary CV with explicit note.
   - **`FAIL`**: $\max_j |z_j| > 4.0$ **or** $p < 10^{-4}$ $\implies$ **HALT** and diagnose RNG/unranking/feature-evaluator bug before reporting CV!
3. **Required Secondary CV Outputs to Report**:
   - Automatic-only CV interval (`draw-level` + `900-chunk` Student-$t_{899}$ CI + `conservativeness_check.deterministic_envelope_proven == true`),
   - Settled CV point estimate $\hat{L}_{\text{CV}}$, `SE` (`p1`, `p2`, `corr`), draw-level 95% CI, and model-free 900-chunk Student-$t_{899}$ 95% CI,
   - Achieved vs predicted Phase-1 $R^2$ (`0.46117` predicted), Phase-1 VR (`1.8559×` predicted), total VR, and empirical 900-chunk VR,
   - Paired consistency vs Primary: $\Delta_{\text{CV}} = \hat{L}_{\text{CV}} - \hat{L}_{\text{primary}}$, $\mathrm{SE}(\Delta_{\text{CV}})$, and $z_{\text{diff}}$ (report symmetrically regardless of sign!),
   - Archive all 900 `c*.cv.json` files as a single deterministic `experiments/041-big-run-results/cv/cv_chunks_900.jsonl.gz` alongside `big9e8_cv_{auto,settled}.{json,txt}`!
   *(Note: `exploratory_in_sample_ols` in the summary JSON is an exploratory diagnostic only and MUST NEVER replace frozen $\beta_0$.)*

### 4.3 Clearly Labeled Secondary / Exploratory Checks
Every item in this subsection MUST be labeled **`EXPLORATORY / SECONDARY`** (never conflated with the pre-registered Primary or Secondary CV headline results):

1. **Exploratory Inverse-Variance Pooling with Österlund** *(already computed in `settled_estimate.json` when 0 unknowns remain)*:
   - Only report if primary settled estimate is statistically consistent with Österlund (`|z_indep| < 2.0`).
   - Formula: $w_i = 1/\mathrm{SE}_i^2$, $\hat{L}_{\text{pool}} = \frac{w_{\text{ours}}\hat{L}_{\text{ours}} + w_{\text{Ost}}\hat{L}_{\text{Ost}}}{w_{\text{ours}} + w_{\text{Ost}}}$, $\mathrm{SE}_{\text{pool}} = (w_{\text{ours}} + w_{\text{Ost}})^{-1/2}$.
   - **Mandatory caveat**: Assumes independent sampling noise (true: independent `cprgen` vs `rndfen` streams), **but** both estimators share `texelutil` Stage-1 code lineage, so systematic Stage-1 bias (bounded for known bugs at `<= 1.65e40`, `C11`/`C12`) does **not** reduce under pooling.
2. **900-Chunk Stationarity & Chunk-Level Empirical SE Cross-Check + Multiplicity Distribution Audit**:
   - Compute empirical standard deviation across the 900 independent chunks (`c000000..c000899`) of chunk HT weight $W_c = (N_{\text{cpr}}/10^6)\sum_{i \in C_c} 1/m_i$: verify `SD(W_c)/sqrt(900)` agrees closely with the draw-level Phase-1 SE (`SE_phase1`), test lag-1 autocorrelation (`|r_1| < 3/sqrt(900) = 0.10`), check two-sample z-tests across stop boundaries (`c000000..067` vs `c000068..899`, and `c000000..331` vs `c000332..899`), and compare `E[1/m_cpr]`, `E[1/m_cpr^2]`, and `E[1/m_cpr^2]/E[1/m_cpr]^2` against `pilot1e7` (`0.97997`, `0.97084`, `1.01093`).

```powershell
@'
import glob, json, math, statistics
from pathlib import Path

run = Path(r"D:\tools\runs\big9e8")
N_CPR = 8726713169886222032347729969256422370854716254
dones = [json.loads(Path(p).read_text(encoding="utf-8")) for p in sorted(glob.glob(str(run / "s1" / "c*.done.json")))]
hc, hf, ws = {}, {}, []
for d in dones:
    w = 0.0
    for m, c in d["m_cpr_hist"].items():
        m_i = int(m); hc[m_i] = hc.get(m_i, 0) + c; w += c / m_i
    for m, c in d["m_full_hist"].items():
        m_i = int(m); hf[m_i] = hf.get(m_i, 0) + c
    ws.append(N_CPR * w / d["draws"])

tot = sum(hc.values())
e1 = sum(c / m for m, c in hc.items()) / tot
e2 = sum(c / (m * m) for m, c in hc.items()) / tot
mean_w = statistics.mean(ws)
se_chunks = statistics.stdev(ws) / math.sqrt(len(ws))
num = sum((ws[i] - mean_w) * (ws[i+1] - mean_w) for i in range(len(ws) - 1))
den = sum((x - mean_w) ** 2 for x in ws)
r1 = num / den

def two_sample_z(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    va, vb = statistics.variance(a), statistics.variance(b)
    return (ma - mb) / math.sqrt(va / len(a) + vb / len(b))

print(f"Candidates={tot:,}; E[1/m_cpr]={e1:.6f}, E[1/m_cpr^2]={e2:.6f}, ratio={e2/(e1*e1):.6f}")
print(f"900-chunk empirical Phase-1 candidate mean={mean_w:.6e}, chunk-level SE={se_chunks:.4e}, lag-1 r1={r1:+.4f}")
print(f"Regime z-test (5 Dec stop: c0..67 vs c68..899): z={two_sample_z(ws[:68], ws[68:]):+.2f}")
print(f"Regime z-test (6 Dec power-off: c0..331 vs c332..899): z={two_sample_z(ws[:332], ws[332:]):+.2f}")
print("m_cpr histogram:", dict(sorted(hc.items())))
print("m_full histogram:", dict(sorted(hf.items())))
'@ | D:\tools\venv\Scripts\python.exe -I - | Tee-Object "experiments\041-big-run-results\logs\12_exploratory_stationarity_mults.txt"
```
3. **Update `notes/writeup-draft.md`**:
   - Replace the `[PENDING / PLACEHOLDER]` slot in Section 4.5 (and Abstract item 3 / summary tables) with the verified `big9e8` counts, automatic + settled primary estimate, Secondary CV result, and consistency comparison against Österlund.
   - Update paper sections/tables to also incorporate verified Side-Session-2 claims (`C31`–`C35`: `1.0039e45` proven bound, `D1_home(32) = 25,452,174`, `D1(4) = 1,027,108,846`) if preparing the combined manuscript, and re-run `experiments/032-writeup-checks/` arithmetic checks.

---

## Phase 5: Final Independent Sign-Off & Project Closure

### 5.1 Final Independent Verifier Pass (`experiments/007-spotchecks/T-big-run-verification/`)
Assign a fresh independent verifier subagent (separate from the lead who ran settlement and analysis) to execute and log a clean-room end-to-end audit in `experiments/007-spotchecks/T-big-run-verification/REPORT.md`:
- [ ] Pre-registered code, config, and binary SHA-256 verification across all `progress.log` starts/resumes (0 code changes).
- [ ] All 900 chunks integrity & stop-boundary stationarity (`c000068–70`, `c000332`, and any later stops).
- [ ] Independent `vj_sampler.py` rank re-draws + native `cpr.exe unrank` spot check.
- [ ] Independent `selected.tsv` recomputation + independent Stage-2 merge + assertion of 0 untrusted Stage-2 `illegal:` lines.
- [ ] 100% independent `python-chess` replay of ALL automatic AND newly settled legal proof games (rejecting null moves `--`, `Z0`, `0000`, `@@@@`).
- [ ] Stage-1 spot re-runs (`>= 2,000` survivors) matching token-for-token.
- [ ] 100% independent audit of EVERY illegality certificate / proof in `settled_unknowns.json` (plus `verify_cert.py` or clean-room solver + positive controls).
- [ ] Exact-`Fraction` independent recomputation of automatic-only and settled primary estimates matching `settled_estimate.{txt,json}` to every printed digit.
- [ ] Independent verification of Secondary CV run (`038` frozen artifact SHA-256 match, `Z_bar - mu_Z` diagnostic z-scores, `apply_cv.py` recomputation).
- [ ] Confirmation that `D:\tools\runs\big9e8\` remained 100% unmodified throughout.
- [ ] Overall Verifier Verdict: **PASS**.

### 5.2 Update Project Ledgers (Lead Agent Only, per `HANDOFF.md:11`)
Only **after** Phase 5.1 reaches **PASS**:
- [ ] **`CLAIMS.md`**:
  - Add new verified claim for the completed `9 × 10^8`-draw Primary Level-2 estimate (automatic-only + settled, variance split, Österlund comparison, C11/C12 caveat; `COMPUTED` + `ESTIMATED` + `PROVEN` for settled unknowns; `VERIFIED` by `V-T`).
  - Add new verified claim for the Pre-Registered Secondary Control-Variate estimate (`038` applied to `big9e8`; achieved VR, z-score diagnostics, consistency with Primary; `VERIFIED` by `V-T`).
  - Append completion cross-reference to `C26`.
- [ ] **`LOG.md`**: Append dated entry recording completion timestamp, total wall/thread-time, stop/resume history, verification results, unknown settlement summary, primary + secondary CV results, and commit SHA.
- [ ] **`HANDOFF.md`**:
  - Update `"Where we stand"` table: move `big9e8` from `RUNNING` to `COMPLETED & VERIFIED` with exact headline numbers; mark **Level 2: DONE**.
  - Update `"The big run"` and `"Single next task"` sections.
- [ ] **`AGENTS.md`**: **DO NOT EDIT** unless the owner explicitly grants permission!

### 5.3 Retention Policy for `D:\tools\runs\big9e8` (~30–40 GB)
- **Keep `D:\tools\runs\big9e8` intact and read-only** until:
  1. `experiments/041-big-run-results/` frozen archive + `SHA256SUMS.txt` is committed to git,
  2. Independent verifier `REPORT.md` is **PASS**,
  3. Secondary CV scan (`cv_scan.exe`) has completed and been verified, and
  4. The owner explicitly approves reclaiming disk space on `D:`.
- **What is permanently archived in git** (`experiments/041-big-run-results/frozen/`): `config.json`, `progress.log`, `progress.json`, `console.txt`, `big9e8_autostart.log`, `estimate.{txt,json}`, `selection_meta.json`, `selected.tsv.gz`, `s2_results.txt.gz`, `replay.tsv.gz`, `chunks_done.jsonl.gz`, `settled_unknowns.json`, `settled_estimate.{txt,json}`, CV chunk summary output, all triage/proof artifacts, and `SHA256SUMS.txt`.
- **What can later be pruned (only with owner approval)**: `D:\tools\runs\big9e8\gen\` and `s1\*.s1.txt` (~28–35 GB, 100% deterministically reproducible from `seed=20261205` + pinned `cprgen.exe` + pinned `texelutil.exe`) and `s2\batches\` / `retry_seed*\` / `fallback\` scratch pass files (all final proofs already preserved in `s2_results.txt.gz`).

### 5.4 Final Repo Hygiene Check & Git Commit
```powershell
# Confirm ZERO .exe files tracked or untracked in the repo, and zero unintended edits
git status --short
Get-ChildItem -Recurse -Filter "*.exe" | Select-Object FullName

# Stage only new results, verifier report, and updated ledgers
git add experiments/041-big-run-results/ experiments/007-spotchecks/T-big-run-verification/ CLAIMS.md LOG.md HANDOFF.md notes/writeup-draft.md
git status
git commit -m "Complete and verify 9e8 big-run Level-2 estimate (primary + settled + pre-registered CV)"
```
