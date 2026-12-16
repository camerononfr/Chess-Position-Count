# bench_stage1_time.py -- Experiment 029: Direct per-position Stage-1 CPU timing benchmark.
# Measures exact texelutil -j 1 proofgame -f (TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1) time per position
# on a seeded uniform random subsample of saved pilot1e7 cprgen survivors, paired with prefilters.exe.
# Strictly 1 thread, BELOW_NORMAL_PRIORITY_CLASS (0x00004000).

import argparse
import collections
import ctypes
import math
import os
import random
import subprocess
import sys
import time

BELOW_NORMAL = 0x00004000
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TEXEL_EXE = r"D:\tools\builds\texel-patched\texelutil.exe"
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"
PREFILTERS_EXE = os.path.join(OUT_DIR, "prefilters.exe")
SENTINEL_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def load_pilot_chunks(n_chunks=10):
    rows = []
    for ci in range(n_chunks):
        gen_path = rf"D:\tools\runs\pilot1e7\gen\c{ci:06d}.surv.fen"
        s1_path = rf"D:\tools\runs\pilot1e7\s1\c{ci:06d}.s1.txt"
        with open(gen_path, "r") as fg, open(s1_path, "r") as fs:
            g_lines = [l.strip() for l in fg if l.strip()]
            s_lines = [l.strip() for l in fs if l.strip()]
        assert len(g_lines) == len(s_lines), f"Mismatch len in chunk {ci}: {len(g_lines)} vs {len(s_lines)}"
        for idx, (gf, sl) in enumerate(zip(g_lines, s_lines)):
            if " illegal: " in sl:
                sfen, rest = sl.split(" illegal: ", 1)
                status = "illegal"
                reason = rest.split(" forced:")[0].strip() + (" [forced]" if " forced:" in rest else "")
            elif " unknown: " in sl:
                sfen, _ = sl.split(" unknown: ", 1)
                status = "unknown"
                reason = "unknown"
            elif " legal: " in sl:
                sfen, _ = sl.split(" legal: ", 1)
                status = "legal"
                reason = "legal"
            else:
                raise RuntimeError(f"Unrecognized s1 line: {sl[:80]}")
            assert gf == sfen, f"FEN mismatch chunk {ci} idx {idx}: {gf} != {sfen}"
            rows.append((ci, idx, gf, status, reason))
    return rows


def run_prefilters_classify(fen_path):
    res = subprocess.run(
        [PREFILTERS_EXE, "classify-file", fen_path],
        capture_output=True,
        text=True,
        check=True,
        creationflags=BELOW_NORMAL,
    )
    out = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        out.append({
            "idx": int(parts[0]),
            "rule_id": int(parts[1]),
            "rule_name": parts[2],
            "pf_us": float(parts[3]),
            "f_N1": int(parts[4]),
            "f_N2": int(parts[5]),
            "f_N3a": int(parts[6]),
            "f_N3b": int(parts[7]),
            "f_N4a": int(parts[8]),
            "f_union": int(parts[9]),
        })
    return out


def time_texel_batch(fens, batch_timeout=180.0):
    env = os.environ.copy()
    env["PATH"] = MINGW_BIN + ";" + env.get("PATH", "")
    env["TEXEL_PATCH_EP"] = "1"
    env["TEXEL_PATCH_NFI"] = "1"

    # Write stdin & stdout via temp files to eliminate ANY Windows 4KB pipe deadlock!
    # Keep ONLY stderr piped so we timestamp every flushed "Finding proof kernel for <fen>" line!
    tmp_in = os.path.join(OUT_DIR, "_tmp_texel_in.fen")
    tmp_out = os.path.join(OUT_DIR, "_tmp_texel_out.txt")
    with open(tmp_in, "w") as fi:
        for fen in fens:
            fi.write(fen + "\n")
        fi.write(SENTINEL_FEN + "\n")

    with open(tmp_in, "r") as fin, open(tmp_out, "w") as fout:
        proc = subprocess.Popen(
            [TEXEL_EXE, "-j", "1", "proofgame", "-f"],
            stdin=fin,
            stdout=fout,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
            creationflags=BELOW_NORMAL,
        )
        starts = []
        t_batch0 = time.perf_counter()
        for line in proc.stderr:
            if line.startswith("Finding proof kernel for "):
                t_now = time.perf_counter()
                fen_seen = line[len("Finding proof kernel for "):].strip()
                starts.append((t_now, fen_seen))
            if time.perf_counter() - t_batch0 > batch_timeout:
                proc.kill()
                raise TimeoutError(f"Batch timed out after {batch_timeout}s at pos {len(starts)}")
        ret = proc.wait(timeout=10)
    assert ret == 0, f"texelutil exited with code {ret}"

    with open(tmp_out, "r") as fo:
        out_lines = [l.strip() for l in fo if l.strip()]
    for p in (tmp_in, tmp_out):
        if os.path.exists(p):
            os.remove(p)

    assert len(starts) == len(fens) + 1, f"Expected {len(fens)+1} stderr markers, got {len(starts)}"
    assert len(out_lines) == len(fens) + 1, f"Expected {len(fens)+1} stdout lines, got {len(out_lines)}"

    per_pos = []
    for i, fen in enumerate(fens):
        assert starts[i][1] == fen, f"Stderr FEN mismatch at {i}: {starts[i][1]} != {fen}"
        dt_ms = (starts[i + 1][0] - starts[i][0]) * 1000.0
        ol = out_lines[i]
        if " illegal: " in ol:
            st = "illegal"
        elif " unknown: " in ol:
            st = "unknown"
        elif " legal: " in ol:
            st = "legal"
        else:
            st = "other"
        per_pos.append((dt_ms, st))
    return per_pos


def quantile(vals, q):
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = q * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    return s[lo] + (idx - lo) * (s[hi] - s[lo])


def ratio_stats(num_arr, den_arr, seed=20261206, n_boot=10000):
    n = len(num_arr)
    tot_num = sum(num_arr)
    tot_den = sum(den_arr)
    r_hat = tot_num / tot_den if tot_den > 0 else 0.0
    # Delta-method SE for ratio sum(Y)/sum(X)
    mx = tot_den / n
    var_d = sum((y - r_hat * x) ** 2 for y, x in zip(num_arr, den_arr)) / (n - 1)
    se_delta = math.sqrt(var_d / n) / mx if mx > 0 else 0.0

    # Seeded bootstrap
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sn = 0.0
        sd = 0.0
        for _ in range(n):
            j = rng.randrange(n)
            sn += num_arr[j]
            sd += den_arr[j]
        boots.append(sn / sd if sd > 0 else 0.0)
    boots.sort()
    se_boot = math.sqrt(sum((b - r_hat) ** 2 for b in boots) / (n_boot - 1))
    ci_lo = boots[int(0.025 * n_boot)]
    ci_hi = boots[int(0.975 * n_boot)]
    return r_hat, se_delta, se_boot, ci_lo, ci_hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--chunks", type=int, default=10)
    ap.add_argument("--tag", type=str, default="1500")
    args = ap.parse_args()

    t0 = time.perf_counter()
    all_rows = load_pilot_chunks(args.chunks)
    rng = random.Random(args.seed)
    indices = rng.sample(range(len(all_rows)), args.n)
    indices.sort()
    sample = [all_rows[i] for i in indices]

    fen_path = os.path.join(OUT_DIR, f"bench_sample_{args.tag}.fen")
    with open(fen_path, "w") as f:
        for r in sample:
            f.write(r[2] + "\n")

    pf_res = run_prefilters_classify(fen_path)
    assert len(pf_res) == args.n

    # Run texelutil in batches of args.batch (50 keeps stdout pipe ~8 KB, zero deadlock risk!)
    texel_times = []
    texel_statuses = []
    t_tex0 = time.perf_counter()
    for b0 in range(0, args.n, args.batch):
        sub_fens = [r[2] for r in sample[b0:b0 + args.batch]]
        res = time_texel_batch(sub_fens)
        for dt_ms, st in res:
            texel_times.append(dt_ms)
            texel_statuses.append(st)
    t_tex_wall = time.perf_counter() - t_tex0

    # Verify 100% verdict match against saved pilot1e7/s1/!
    mismatches = 0
    for i in range(args.n):
        if texel_statuses[i] != sample[i][3]:
            mismatches += 1

    # Write per-position TSV
    tsv_path = os.path.join(OUT_DIR, f"bench_stage1_{args.tag}.tsv")
    with open(tsv_path, "w") as f:
        f.write("sample_idx\tchunk\tchunk_idx\tfen\ts1_status\ts1_reason\ttexel_ms\tpf_rule_id\tpf_rule\tpf_us\tf_N1\tf_N2\tf_N3a\tf_N3b\tf_N4a\tf_union\n")
        for i in range(args.n):
            ci, cidx, fen, st, reason = sample[i]
            pf = pf_res[i]
            f.write(f"{i}\t{ci}\t{cidx}\t{fen}\t{st}\t{reason}\t{texel_times[i]:.4f}\t"
                    f"{pf['rule_id']}\t{pf['rule_name']}\t{pf['pf_us']:.2f}\t"
                    f"{pf['f_N1']}\t{pf['f_N2']}\t{pf['f_N3a']}\t{pf['f_N3b']}\t{pf['f_N4a']}\t{pf['f_union']}\n")

    # Summary analysis
    lines = []
    def out(s=""):
        print(s)
        lines.append(s)

    tot_ms = sum(texel_times)
    tot_pf_ms = sum(p["pf_us"] for p in pf_res) / 1000.0
    out(f"=== DIRECT TEXEL STAGE-1 TIMING BENCHMARK (n={args.n}, seed={args.seed}, chunks=0..{args.chunks-1}, batch={args.batch}) ===")
    out(f"Verdict agreement with saved pilot1e7/s1: {args.n - mismatches}/{args.n} (mismatches={mismatches})")
    out(f"Total texel stage-1 time (sum of per-pos): {tot_ms/1000.0:.3f} s  (batch wall: {t_tex_wall:.3f} s)")
    out(f"Per-position texel time (ms): mean={tot_ms/args.n:.2f}, median={quantile(texel_times,0.5):.2f}, "
        f"p90={quantile(texel_times,0.9):.2f}, p95={quantile(texel_times,0.95):.2f}, "
        f"p99={quantile(texel_times,0.99):.2f}, max={max(texel_times):.2f}")
    out(f"Total prefilter time (all {args.n} pos): {tot_pf_ms:.3f} ms ({1000.0*tot_pf_ms/args.n:.2f} us/pos, "
        f"{100.0*tot_pf_ms/tot_ms:.3f}% of texel stage-1 time)")

    # Count vs time share for each rule & union!
    out("\n--- Count Share vs Measured Stage-1 CPU Time Share (with 10,000-resample Bootstrap 95% CI) ---")
    specs = [
        ("N1_SEALED_CAP (marginal)", lambda p: p["f_N1"] == 1),
        ("N2_PAWN_PROM (marginal)", lambda p: p["f_N2"] == 1),
        ("N3a_CHAIN_K1 (marginal)", lambda p: p["f_N3a"] == 1),
        ("N3b_CHAIN_K2 (marginal)", lambda p: p["f_N3b"] == 1),
        ("N4a_RETRO_NO_CHAIN (marg)", lambda p: p["f_N4a"] == 1),
        ("K1-fast union (N1|N2|N3a|N4a)", lambda p: (p["f_N1"] or p["f_N2"] or p["f_N3a"] or p["f_N4a"]) == 1),
        ("FULL UNION (N1|N2|N3b|N4)", lambda p: p["f_union"] == 1),
    ]
    for name, pred in specs:
        mask = [1 if pred(p) else 0 for p in pf_res]
        cnt = sum(mask)
        num = [t if m else 0.0 for t, m in zip(texel_times, mask)]
        r_hat, se_d, se_b, lo, hi = ratio_stats(num, texel_times, seed=args.seed)
        mean_rej = (sum(num) / cnt) if cnt else 0.0
        mean_pass = ((tot_ms - sum(num)) / (args.n - cnt)) if cnt < args.n else 0.0
        out(f"  {name:30s}: count={cnt:4d}/{args.n} ({100*cnt/args.n:5.2f}%) | "
            f"time_share={100*r_hat:5.2f}% +- {100*1.96*se_d:4.2f}% (delta SE={100*se_d:.2f}%, boot 95% CI [{100*lo:.2f}%, {100*hi:.2f}%]) | "
            f"mean_rej={mean_rej:6.2f}ms vs mean_pass={mean_pass:6.2f}ms")

    # Net saving after subtracting prefilter overhead
    mask_u = [p["f_union"] for p in pf_res]
    net_num = [(t if m else 0.0) - (p["pf_us"] / 1000.0) for t, m, p in zip(texel_times, mask_u, pf_res)]
    rn, sed, seb, lon, hin = ratio_stats(net_num, texel_times, seed=args.seed)
    out(f"\n  NET Stage-1 time saved (Full Union minus prefilter runtime):")
    out(f"    {100*rn:.2f}% (delta SE={100*sed:.2f}%, boot 95% CI [{100*lon:.2f}%, {100*hin:.2f}%])  -> speedup = {1.0/(1.0-rn):.3f}x")

    # Breakdown by Stage-1 reason
    out("\n--- Per Stage-1 Verdict/Reason Timing Breakdown ---")
    by_r = collections.defaultdict(list)
    by_r_rej = collections.defaultdict(int)
    for i in range(args.n):
        r = sample[i][4]
        by_r[r].append(texel_times[i])
        if pf_res[i]["f_union"]:
            by_r_rej[r] += 1
    for r, ts in sorted(by_r.items(), key=lambda kv: -sum(kv[1])):
        out(f"  {r:42s}: n={len(ts):4d} (rej={by_r_rej[r]:4d}) | sum={sum(ts)/1000:6.2f}s ({100*sum(ts)/tot_ms:5.2f}% time) | "
            f"mean={sum(ts)/len(ts):6.2f}ms  med={quantile(ts,0.5):6.2f}ms  p90={quantile(ts,0.9):6.2f}ms  max={max(ts):7.2f}ms")

    # Breakdown by First-Match Rule
    out("\n--- Per First-Match Pre-filter Bucket Timing Breakdown ---")
    by_fm = collections.defaultdict(list)
    for i in range(args.n):
        by_fm[pf_res[i]["rule_name"]].append(texel_times[i])
    for rn_name in ["N1_SEALED_CAP", "N2_PAWN_PROM", "N3_CHAIN_DP", "N4_RETRO_ENH", "PASS"]:
        ts = by_fm[rn_name]
        if not ts:
            continue
        out(f"  {rn_name:16s}: n={len(ts):4d} ({100*len(ts)/args.n:5.2f}%) | sum={sum(ts)/1000:6.2f}s ({100*sum(ts)/tot_ms:5.2f}% time) | "
            f"mean={sum(ts)/len(ts):6.2f}ms  med={quantile(ts,0.5):6.2f}ms  p90={quantile(ts,0.9):6.2f}ms  max={max(ts):7.2f}ms")

    # Check sensitivity if max outlier(s) > 1000ms exist
    outliers = [(i, texel_times[i], sample[i][4], pf_res[i]["rule_name"], sample[i][2]) for i in range(args.n) if texel_times[i] > 1000.0]
    out(f"\n--- Slow positions (> 1000 ms in texel stage 1): count={len(outliers)} ---")
    for idx_i, tm, rsn, pfr, fen in sorted(outliers, key=lambda x: -x[1]):
        out(f"  idx={idx_i:4d}  {tm:8.2f}ms  s1={rsn:38s}  pf={pfr:14s}  {fen}")
    if outliers:
        keep = [i for i in range(args.n) if texel_times[i] <= 1000.0]
        kt = [texel_times[i] for i in keep]
        kn = [texel_times[i] if pf_res[i]["f_union"] else 0.0 for i in keep]
        rt, sedt, sebt, lot, hit = ratio_stats(kn, kt, seed=args.seed)
        out(f"  Trimmed (excluding >1000ms, n={len(keep)}): time_share={100*rt:.2f}% (delta SE={100*sedt:.2f}%, boot 95% CI [{100*lot:.2f}%, {100*hit:.2f}%])")

    sum_path = os.path.join(OUT_DIR, f"bench_stage1_summary_{args.tag}.txt")
    with open(sum_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    out(f"\nSaved {tsv_path} and {sum_path} (total script time {time.perf_counter()-t0:.2f}s)")


if __name__ == "__main__":
    main()
