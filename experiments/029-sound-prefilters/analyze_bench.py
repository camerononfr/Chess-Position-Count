# analyze_bench.py -- Computes detailed subgroup timing statistics from bench_stage1_1500.tsv
# and records exact environment & file SHA-256 hashes for Experiment 029.

import collections
import ctypes
import hashlib
import math
import os
import platform
import subprocess
import sys

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TSV_PATH = os.path.join(OUT_DIR, "bench_stage1_1500.tsv")


def qtl(vals, q):
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = q * (len(s) - 1)
    lo, hi = int(math.floor(idx)), int(math.ceil(idx))
    return s[lo] if lo == hi else s[lo] + (idx - lo) * (s[hi] - s[lo])


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


rows = []
with open(TSV_PATH) as f:
    hdr = f.readline().strip().split("\t")
    for line in f:
        parts = line.strip().split("\t")
        d = dict(zip(hdr, parts))
        d["texel_ms"] = float(d["texel_ms"])
        d["pf_us"] = float(d["pf_us"])
        for k in ("pf_rule_id", "f_N1", "f_N2", "f_N3a", "f_N3b", "f_N4a", "f_union"):
            d[k] = int(d[k])
        rows.append(d)

tot_ms = sum(r["texel_ms"] for r in rows)
n = len(rows)

lines = []
def p(s=""):
    print(s)
    lines.append(s)

p(f"=== DETAILED SUBGROUP ANALYSIS OF bench_stage1_1500.tsv (n={n}, total={tot_ms/1000:.3f}s) ===")

# 1. Caught vs Missed breakdown within each stage-1 illegal reason
p("\n--- Caught vs Missed within Each Stage-1 Reason ---")
groups = collections.defaultdict(list)
for r in rows:
    key = (r["s1_reason"], "CAUGHT" if r["f_union"] else "MISSED/PASS")
    groups[key].append(r["texel_ms"])
for (rsn, tag), vals in sorted(groups.items(), key=lambda kv: -sum(kv[1])):
    p(f"  {rsn:42s} [{tag:11s}]: n={len(vals):4d} ({100*len(vals)/n:5.2f}%) | "
      f"sum={sum(vals)/1000:6.3f}s ({100*sum(vals)/tot_ms:5.2f}% time) | "
      f"mean={sum(vals)/len(vals):6.2f}ms  med={qtl(vals,0.5):6.2f}ms  p90={qtl(vals,0.9):6.2f}ms  max={max(vals):7.2f}ms")

# 2. Complexity ladder: N1|N2 -> N3a-only -> N3b-beyond-N3a -> N4-only -> Missed No-proof-kernel -> Missed other ill -> unknown
p("\n--- Texel Stage-1 Cost Ladder Across Filter Tiers ---")
def tier(r):
    if r["f_N1"] or r["f_N2"]:
        return "1. N1|N2 (sealed/pawn-prom)"
    if r["f_N3a"]:
        return "2. N3a-only (Chain DP K1)"
    if r["f_N3b"]:
        return "3. N3b-beyond-N3a (Chain DP K2)"
    if r["f_union"]:
        return "4. N4-only (Enhanced Retro)"
    if r["s1_reason"] == "No proof kernel":
        return "5. PASS: Missed No proof kernel"
    if r["s1_status"] == "illegal":
        return "6. PASS: Missed other illegal"
    return "7. PASS: Stage-1 unknown (legal)"

by_t = collections.defaultdict(list)
for r in rows:
    by_t[tier(r)].append(r["texel_ms"])
for k in sorted(by_t.keys()):
    vals = by_t[k]
    p(f"  {k:36s}: n={len(vals):4d} ({100*len(vals)/n:5.2f}%) | "
      f"sum={sum(vals)/1000:6.3f}s ({100*sum(vals)/tot_ms:5.2f}% time) | "
      f"mean={sum(vals)/len(vals):6.2f}ms  med={qtl(vals,0.5):6.2f}ms  max={max(vals):7.2f}ms")

# 3. K1-fast tier vs Full K2 tier net timing
# Prefilter runtime for K1-fast was measured on 10 chunks: N1(1.21) + N2(32.77) + N3a(21.95) + N4a(20.46) <= ~76 us/pos (~0.30% of texel)
# Full union measured directly on these 1500 pos: 267.11 us/pos (1.06% of texel)
pf_pass = [r["pf_us"] for r in rows if not r["f_union"]]
pf_rej = [r["pf_us"] for r in rows if r["f_union"]]
p(f"\n--- Prefilter Runtime Breakdown on n={n} ---")
p(f"  All {n:4d}: mean={sum(r['pf_us'] for r in rows)/n:.2f} us, med={qtl([r['pf_us'] for r in rows],0.5):.2f} us, p90={qtl([r['pf_us'] for r in rows],0.9):.2f} us, max={max(r['pf_us'] for r in rows):.2f} us")
p(f"  Rej {len(pf_rej):4d}: mean={sum(pf_rej)/len(pf_rej):.2f} us, med={qtl(pf_rej,0.5):.2f} us")
p(f"  Pas {len(pf_pass):4d}: mean={sum(pf_pass)/len(pf_pass):.2f} us, med={qtl(pf_pass,0.5):.2f} us")

# 4. Environment & hashes
p("\n=== ENVIRONMENT & ARTIFACT HASHES ===")
p(f"OS: {platform.platform()}")
p(f"Python: {sys.version.splitlines()[0]}")
env = os.environ.copy()
env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
gpp_v = subprocess.run([r"D:\tools\winlibs\mingw64\bin\g++.exe", "--version"], capture_output=True, text=True, env=env, creationflags=0x00004000).stdout.splitlines()[0]
p(f"Compiler: {gpp_v}")
for fn in ["prefilters.cpp", "bench_stage1_time.py", "bench_sample_1500.fen", "bench_stage1_1500.tsv",
           "eval_pilot_10chunks.txt", "verify_100k_games.txt"]:
    fp = os.path.join(OUT_DIR, fn)
    if os.path.exists(fp):
        p(f"SHA256 {fn:28s}: {sha256_file(fp)}")
p(f"SHA256 {'texelutil.exe (patched)':28s}: {sha256_file(r'D:\tools\builds\texel-patched\texelutil.exe')}")

with open(os.path.join(OUT_DIR, "analyze_bench_output.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
