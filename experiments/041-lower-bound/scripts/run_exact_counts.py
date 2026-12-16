"""Master Runner & 4-Way Validation Suite for Exact BigInt Profile-DP Counts.

Compiles src/count_dp.cpp -> D:\\tools\\builds\\041-lower-bound\\count_dp.exe,
runs all 4 validation checks (small-board brute-force, unapply_square round-trip
& ray-removal, D4 / D4xZ2 orbit consistency, and independent N=1,000,000
importance-sampling Monte Carlo), runs tier0_count.py and count_dp.exe --run-all,
and writes:
  - logs/count_dp_validation.txt
  - logs/count_dp_output.txt
  - logs/tier0_output.txt
  - data/exact_counts.json

Enforces BELOW_NORMAL_PRIORITY_CLASS (0x00004000) and 1 CPU thread max.
"""
import ctypes
import json
import math
import os
import platform
import random
import subprocess
import sys
import time
from itertools import product

# Enforce BELOW_NORMAL_PRIORITY_CLASS on Windows
if os.name == "nt":
    BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS
    )

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
EXP_DIR = os.path.join(REPO_ROOT, "experiments", "041-lower-bound")
SRC_CPP = os.path.join(EXP_DIR, "src", "count_dp.cpp")
BUILD_DIR = r"D:\tools\builds\041-lower-bound"
EXE_PATH = os.path.join(BUILD_DIR, "count_dp.exe")
GPP_PATH = r"D:\tools\winlibs\mingw64\bin\g++.exe"
PY_PATH = r"D:\tools\venv\Scripts\python.exe"

LOG_VAL = os.path.join(EXP_DIR, "logs", "count_dp_validation.txt")
LOG_DP = os.path.join(EXP_DIR, "logs", "count_dp_output.txt")
LOG_T0 = os.path.join(EXP_DIR, "logs", "tier0_output.txt")
OUT_JSON = os.path.join(EXP_DIR, "data", "exact_counts.json")

ORIG = (1, 2, 1, 1, 2)
DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
KNIGHT_DIRS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]


def is_light(sq: int) -> int:
    r, f = divmod(sq, 8)
    return (r + f) & 1


def attacks_pt(pt: int, u: int, v: int) -> bool:
    if u == v:
        return False
    ru, fu = divmod(u, 8)
    rv, fv = divmod(v, 8)
    dr, df = abs(ru - rv), abs(fu - fv)
    if pt == 0:
        return dr == 0 or df == 0 or dr == df
    if pt == 1:
        return dr == 0 or df == 0
    if pt in (2, 3):
        return dr == df
    return (dr == 1 and df == 2) or (dr == 2 and df == 1)


def is_connected_pt(sw: int, sb: int, pt: int, own_is_w: bool) -> bool:
    k_opp = sb if own_is_w else sw
    allowed = 0
    for sq in range(64):
        if sq == sw or sq == sb:
            continue
        if pt == 2 and not is_light(sq):
            continue
        if pt == 3 and is_light(sq):
            continue
        if not attacks_pt(pt, sq, k_opp):
            allowed |= 1 << sq
    if not allowed:
        return False
    start = (allowed & -allowed).bit_length() - 1
    vis = 1 << start
    q = [start]
    head = 0
    while head < len(q):
        u = q[head]
        head += 1
        r, f = divmod(u, 8)
        if pt == 4:
            for dr, df in KNIGHT_DIRS:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    bit = 1 << v
                    if (allowed & bit) and not (vis & bit):
                        vis |= bit
                        q.append(v)
        else:
            d_start = 4 if pt in (2, 3) else 0
            d_end = 4 if pt == 1 else 8
            for dr, df in DIRS[d_start:d_end]:
                nr, nf = r + dr, f + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if v == sw or v == sb:
                        break
                    bit = 1 << v
                    if (allowed & bit) and not (vis & bit):
                        vis |= bit
                        q.append(v)
                    nr += dr
                    nf += df
    return vis == allowed


def build_pair_tables():
    """Independent Python geometry builder for all 2,684 connected pairs."""
    conn_pairs = []
    pair_data = {}
    for sw in range(64):
        rw, fw = divmod(sw, 8)
        for sb in range(64):
            rb, fb = divmod(sb, 8)
            if max(abs(rw - rb), abs(fw - fb)) < 2:
                continue
            if not all(
                is_connected_pt(sw, sb, pt, True) and is_connected_pt(sw, sb, pt, False)
                for pt in range(5)
            ):
                continue
            conn_pairs.append((sw, sb))
    # Precompute opts and tier2+ configs for a given (sw, sb) lazily or on demand
    return conn_pairs


def get_sq_opts(sw: int, sb: int):
    """Returns list of 64 tuples; entry sq has integers 0..4 (W Q..N), 5..9 (B Q..N)."""
    opts = []
    for sq in range(64):
        if sq == sw or sq == sb:
            opts.append(())
            continue
        light = is_light(sq)
        lst = []
        for pt in range(5):
            if pt == 2 and not light:
                continue
            if pt == 3 and light:
                continue
            if not attacks_pt(pt, sq, sb):
                lst.append(pt)
        for pt in range(5):
            if pt == 2 and not light:
                continue
            if pt == 3 and light:
                continue
            if not attacks_pt(pt, sq, sw):
                lst.append(5 + pt)
        opts.append(tuple(lst))
    return opts


def get_tier2plus_cfgs(sw: int, sb: int):
    """Returns list of (sq_chk, pt_chk, ray_set, v1step_tuple) for stm=b (W checking sb)."""
    aw_masks = []
    for pt in range(5):
        s = set()
        for sq in range(64):
            if sq == sw or sq == sb:
                continue
            if pt == 2 and not is_light(sq):
                continue
            if pt == 3 and is_light(sq):
                continue
            if not attacks_pt(pt, sq, sb):
                s.add(sq)
        aw_masks.append(s)

    rb, fb = divmod(sb, 8)
    cfgs = []
    for d_idx, (dr, df) in enumerate(DIRS):
        nr, nf = rb + dr, fb + df
        ray = []
        while 0 <= nr < 8 and 0 <= nf < 8:
            sq = nr * 8 + nf
            if sq == sw:
                break
            for pt in range(4):
                if pt == 1 and d_idx >= 4:
                    continue
                if pt in (2, 3) and d_idx < 4:
                    continue
                if pt == 2 and not is_light(sq):
                    continue
                if pt == 3 and is_light(sq):
                    continue
                d_s = 4 if pt in (2, 3) else 0
                d_e = 4 if pt == 1 else 8
                v1 = []
                for pdr, pdf in DIRS[d_s:d_e]:
                    pr, pf = nr + pdr, nf + pdf
                    if 0 <= pr < 8 and 0 <= pf < 8:
                        v = pr * 8 + pf
                        if v in aw_masks[pt]:
                            v1.append(v)
                if v1:
                    cfgs.append((sq, pt, frozenset(ray) | {sq}, tuple(v1)))
            ray.append(sq)
            nr += dr
            nf += df

    for kdr, kdf in KNIGHT_DIRS:
        nr, nf = rb + kdr, fb + kdf
        if 0 <= nr < 8 and 0 <= nf < 8:
            sq = nr * 8 + nf
            if sq == sw:
                continue
            v1 = []
            for pdr, pdf in KNIGHT_DIRS:
                pr, pf = nr + pdr, nf + pdf
                if 0 <= pr < 8 and 0 <= pf < 8:
                    v = pr * 8 + pf
                    if v in aw_masks[4]:
                        v1.append(v)
            if v1:
                cfgs.append((sq, 4, frozenset({sq}), tuple(v1)))
    return cfgs


def check_sigma_relaxed(c0, c1, c2, c3, c4, c5, c6, c7, c8, c9) -> bool:
    nw = c0 + c1 + c2 + c3 + c4
    nb = c5 + c6 + c7 + c8 + c9
    if nw > 15 or nb > 15 or nw + nb > 26:
        return False
    sw_c = (1 if c0 else 0) + (2 if c1 >= 2 else c1) + (1 if c2 else 0) + (1 if c3 else 0) + (2 if c4 >= 2 else c4)
    sb_c = (1 if c5 else 0) + (2 if c6 >= 2 else c6) + (1 if c7 else 0) + (1 if c8 else 0) + (2 if c9 >= 2 else c9)
    if nw - sw_c > 8 or nb - sb_c > 8:
        return False
    return 2 * (nw + nb) - (sw_c + sb_c) <= 38


def python_bruteforce_small():
    """Check 1: independent exhaustive Cartesian brute-force on 6-sq & 8-sq subsets."""
    opts = get_sq_opts(0, 63)
    sqs8 = [9, 10, 11, 17, 19, 25, 28, 36]
    # 6-square exact Cartesian product
    c6_small = 0
    c6_full = 0
    choices6 = [(-1,) + opts[sq] for sq in sqs8[:6]]
    for comb in product(*choices6):
        cnt = [0] * 10
        for p in comb:
            if p >= 0:
                cnt[p] += 1
        if check_sigma_relaxed(*cnt):
            c6_full += 1
            nw = cnt[0] + cnt[1] + cnt[2] + cnt[3] + cnt[4]
            nb = cnt[5] + cnt[6] + cnt[7] + cnt[8] + cnt[9]
            if nw <= 3 and nb <= 3 and nw + nb <= 4:
                c6_small += 1

    # 8-square exact enumeration via polynomial / DFS with nw<=3, nb<=3, S<=4
    dp = {(0,) * 10: 1}
    for sq in sqs8:
        ndp = {}
        sq_o = opts[sq]
        for k, v in dp.items():
            ndp[k] = ndp.get(k, 0) + v
            nw = k[0] + k[1] + k[2] + k[3] + k[4]
            nb = k[5] + k[6] + k[7] + k[8] + k[9]
            if nw + nb >= 4:
                continue
            for p in sq_o:
                if p < 5 and nw >= 3:
                    continue
                if p >= 5 and nb >= 3:
                    continue
                nk = list(k)
                nk[p] += 1
                nk_t = tuple(nk)
                ndp[nk_t] = ndp.get(nk_t, 0) + v
        dp = ndp
    c8_small = sum(v for k, v in dp.items() if check_sigma_relaxed(*k))
    return {"sqs6_small": c6_small, "sqs6_full": c6_full, "sqs8_small": c8_small}


def run_mc_u_relaxed(rng: random.Random, pair_list, n_draws: int, sq_cache: dict):
    """Independent importance sampler for |U_relaxed| (1x placements) over pair_list."""
    # Proposal distribution over m in 0..26 concentrated on m=24..26
    probs = [0.0] * 27
    probs[26] = 0.980
    probs[25] = 0.017
    probs[24] = 0.0025
    probs[23] = 0.0003
    rem = 1.0 - sum(probs)
    for m in range(23):
        probs[m] = rem / 23.0
    cdf = []
    acc = 0.0
    for p in probs:
        acc += p
        cdf.append(acc)
    cdf[-1] = 1.0

    comb62 = [math.comb(62, m) for m in range(27)]
    m_weights = [comb62[m] / probs[m] for m in range(27)]
    n_pairs = len(pair_list)

    # Pre-build fast sample pools for each pair in pair_list
    for sw, sb in pair_list:
        if (sw, sb) not in sq_cache:
            opts = get_sq_opts(sw, sb)
            nk = tuple(sq for sq in range(64) if sq != sw and sq != sb)
            degs = tuple(len(opts[sq]) for sq in range(64))
            sq_cache[(sw, sb)] = (nk, opts, degs)

    import bisect
    rnd = rng.random
    rr = rng.randrange
    samp = rng.sample

    s1 = 0.0
    s2 = 0.0
    hits = 0
    for _ in range(n_draws):
        sw, sb = pair_list[rr(n_pairs)]
        nk, opts, degs = sq_cache[(sw, sb)]
        m = bisect.bisect_left(cdf, rnd())
        chosen = samp(nk, m)
        c0 = c1 = c2 = c3 = c4 = c5 = c6 = c7 = c8 = c9 = 0
        w_deg = 1.0
        for sq in chosen:
            d = degs[sq]
            w_deg *= d
            p = opts[sq][rr(d)]
            if p == 0: c0 += 1
            elif p == 1: c1 += 1
            elif p == 2: c2 += 1
            elif p == 3: c3 += 1
            elif p == 4: c4 += 1
            elif p == 5: c5 += 1
            elif p == 6: c6 += 1
            elif p == 7: c7 += 1
            elif p == 8: c8 += 1
            else: c9 += 1
        if check_sigma_relaxed(c0, c1, c2, c3, c4, c5, c6, c7, c8, c9):
            hits += 1
            val = n_pairs * m_weights[m] * w_deg
            s1 += val
            s2 += val * val

    mean = s1 / n_draws
    var = max(0.0, (s2 / n_draws) - mean * mean)
    se = math.sqrt(var / n_draws)
    return {"mean": mean, "se": se, "hits": hits, "n_draws": n_draws}


def run_mc_tier2plus(rng: random.Random, conn_pairs, n_draws: int, sq_cache: dict):
    """Independent importance sampler for |U_+valid| (2x positions) over all 2,684 pairs."""
    # Precompute cfgs for all 2,684 pairs (fast: ~0.3s)
    t2p_cache = {}
    for sw, sb in conn_pairs:
        if (sw, sb) not in sq_cache:
            opts = get_sq_opts(sw, sb)
            nk = tuple(sq for sq in range(64) if sq != sw and sq != sb)
            degs = tuple(len(opts[sq]) for sq in range(64))
            sq_cache[(sw, sb)] = (nk, opts, degs)
        cfgs = get_tier2plus_cfgs(sw, sb)
        nk = sq_cache[(sw, sb)][0]
        # Store (pt, rem_sqs_tuple, v1_tuple)
        packed = []
        for sq_chk, pt_chk, ray_set, v1 in cfgs:
            rem_sqs = tuple(s for s in nk if s not in ray_set)
            packed.append((pt_chk, rem_sqs, v1))
        t2p_cache[(sw, sb)] = packed

    # Proposal over m_rem in 0..25
    probs = [0.0] * 26
    probs[25] = 0.980
    probs[24] = 0.017
    probs[23] = 0.0025
    probs[22] = 0.0003
    rem = 1.0 - sum(probs)
    for m in range(22):
        probs[m] = rem / 22.0
    cdf = []
    acc = 0.0
    for p in probs:
        acc += p
        cdf.append(acc)
    cdf[-1] = 1.0

    import bisect
    rnd = rng.random
    rr = rng.randrange
    samp = rng.sample
    comb = math.comb
    n_pairs = len(conn_pairs)

    s1 = 0.0
    s2 = 0.0
    hits = 0
    for _ in range(n_draws):
        sw, sb = conn_pairs[rr(n_pairs)]
        _, opts, degs = sq_cache[(sw, sb)]
        cfgs = t2p_cache[(sw, sb)]
        ncfg = len(cfgs)
        pt_chk, rem_sqs, v1 = cfgs[rr(ncfg)]
        n_rem = len(rem_sqs)
        m_rem = bisect.bisect_left(cdf, rnd())
        if m_rem > n_rem:
            continue
        chosen = samp(rem_sqs, m_rem)
        # Check >= 1 square in v1 is empty (i.e. NOT all v1 in chosen)
        chosen_set = set(chosen)
        if all(v in chosen_set for v in v1):
            continue

        cnt = [0] * 10
        cnt[pt_chk] = 1
        w_deg = 1.0
        for sq in chosen:
            d = degs[sq]
            w_deg *= d
            cnt[opts[sq][rr(d)]] += 1
        if check_sigma_relaxed(*cnt):
            hits += 1
            # Factor 2.0 for stm in {w, b} (by symmetry across conn_pairs)
            val = 2.0 * n_pairs * ncfg * (comb(n_rem, m_rem) / probs[m_rem]) * w_deg
            s1 += val
            s2 += val * val

    mean = s1 / n_draws
    var = max(0.0, (s2 / n_draws) - mean * mean)
    se = math.sqrt(var / n_draws)
    return {"mean": mean, "se": se, "hits": hits, "n_draws": n_draws}


def run_cmd(cmd, env=None):
    return subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)


def main():
    t_all = time.time()
    os.makedirs(BUILD_DIR, exist_ok=True)
    os.makedirs(os.path.join(EXP_DIR, "logs"), exist_ok=True)
    os.makedirs(os.path.join(EXP_DIR, "data"), exist_ok=True)

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"

    # Environment details
    gpp_ver = run_cmd([GPP_PATH, "--version"], env=env).stdout.splitlines()[0]
    py_ver = sys.version.replace("\n", " ")
    cpu_info = platform.processor()

    val_lines = []
    def log_v(s):
        print(s, flush=True)
        val_lines.append(s)

    log_v("=== M1 EXACT COUNTING & 4-WAY VALIDATION SUITE ===")
    log_v(f"Timestamp UTC: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
    log_v(f"Python: {py_ver}")
    log_v(f"g++: {gpp_ver}")
    log_v(f"OS/CPU: {platform.platform()} | {cpu_info}")
    log_v("Priority: BELOW_NORMAL_PRIORITY_CLASS (0x00004000) | Threads: 1 | Seed: 42041")

    # Compile count_dp.cpp
    compile_cmd = [
        GPP_PATH, "-O3", "-std=c++17", "-march=native", "-static", "-Wall", "-Wextra",
        SRC_CPP, "-o", EXE_PATH
    ]
    log_v(f"\n[Build] {' '.join(compile_cmd)}")
    comp = run_cmd(compile_cmd, env=env)
    if comp.returncode != 0:
        log_v(f"BUILD FAILED:\n{comp.stderr}")
        sys.exit(1)
    log_v("[Build] OK (0 errors)")

    # ------------------------------------------------------------------
    # Validation 1: Small-board brute-force exact match
    # ------------------------------------------------------------------
    log_v("\n[Check 1] Small-Board Brute-Force Exact Match...")
    cpp_small = json.loads(run_cmd([EXE_PATH, "--test-small"], env=env).stdout)
    py_small = python_bruteforce_small()
    assert int(cpp_small["sqs6_small_nw3_nb3_S4"]) == py_small["sqs6_small"]
    assert int(cpp_small["sqs6_full_sigma"]) == py_small["sqs6_full"]
    assert int(cpp_small["sqs8_small_nw3_nb3_S4"]) == py_small["sqs8_small"]
    log_v(f"  6-sq (nw<=3,nb<=3,S<=4): C++={cpp_small['sqs6_small_nw3_nb3_S4']} == Py={py_small['sqs6_small']} (DIFF=0)")
    log_v(f"  6-sq (full Sigma):       C++={cpp_small['sqs6_full_sigma']} == Py={py_small['sqs6_full']} (DIFF=0)")
    log_v(f"  8-sq (nw<=3,nb<=3,S<=4): C++={cpp_small['sqs8_small_nw3_nb3_S4']} == Py={py_small['sqs8_small']} (DIFF=0)")
    log_v(f"  Active monotone-pruned DP states: {cpp_small['active_states']}")

    # ------------------------------------------------------------------
    # Validation 2: unapply_square round-trip & ray-removal match
    # ------------------------------------------------------------------
    log_v("\n[Check 2] unapply_square Round-Trip & Ray-Removal Forward-DP Match...")
    res_un = run_cmd([EXE_PATH, "--validate-unapply"], env=env)
    un_json = json.loads(res_un.stdout)
    assert res_un.returncode == 0
    assert un_json["roundtrip_bit_diffs"] == 0 and un_json["ray_fwd_bit_diffs"] == 0
    log_v(f"  {json.dumps(un_json)} -> PASS (0 bit diffs)")

    # ------------------------------------------------------------------
    # Validation 3: D4 & D4xZ2 orbit consistency
    # ------------------------------------------------------------------
    log_v("\n[Check 3] D4 & D4xZ2 Orbit Symmetry Consistency (10 random orbits each + sum=2684)...")
    res_orb = run_cmd([EXE_PATH, "--validate-orbits"], env=env)
    orb_json = json.loads(res_orb.stdout)
    assert res_orb.returncode == 0
    assert orb_json["sum_d4"] == 2684 and orb_json["sum_d4z2"] == 2684
    assert orb_json["d4_mismatches"] == 0 and orb_json["d4z2_mismatches"] == 0
    log_v(f"  {json.dumps(orb_json)} -> PASS (0 mismatches)")

    # ------------------------------------------------------------------
    # Run Tier 0
    # ------------------------------------------------------------------
    log_v("\n[Tier 0] Running tier0_count.py...")
    res_t0 = run_cmd([PY_PATH, "-B", "-I", os.path.join(EXP_DIR, "scripts", "tier0_count.py")], env=env)
    if res_t0.returncode != 0:
        log_v(f"TIER 0 FAILED:\n{res_t0.stderr}")
        sys.exit(1)
    with open(LOG_T0, "w", encoding="utf-8") as f:
        f.write(res_t0.stdout)
    t0_json = json.loads(res_t0.stdout)
    log_v(f"  Tier 0 proven D1 positions: {t0_json['tier0_proven_positions_2x']} ({t0_json['tier0_proven_positions_sci']}) in {t0_json['elapsed_seconds']}s")

    # ------------------------------------------------------------------
    # Run full C++ DP (--run-all)
    # ------------------------------------------------------------------
    log_v("\n[DP Run] Running count_dp.exe --run-all (streaming stderr progress)...")
    proc = subprocess.Popen(
        [EXE_PATH, "--run-all"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env
    )
    stderr_lines = []
    for line in proc.stderr:
        line_s = line.rstrip("\r\n")
        stderr_lines.append(line_s)
        print(f"  {line_s}", flush=True)
    stdout_txt = proc.stdout.read()
    proc.wait()
    if proc.returncode != 0:
        log_v(f"count_dp --run-all FAILED (code {proc.returncode})")
        sys.exit(1)

    with open(LOG_DP, "w", encoding="utf-8") as f:
        f.write("# Command: " + EXE_PATH + " --run-all\n")
        for s in stderr_lines:
            f.write("# " + s + "\n")
        f.write(stdout_txt)
    dp_json = json.loads(stdout_txt)
    log_v(f"  [DP Run] Completed in {dp_json['elapsed_seconds']:.2f}s")

    # ------------------------------------------------------------------
    # Validation 4: Independent Python Importance-Sampling MC (N=1,000,000)
    # ------------------------------------------------------------------
    log_v("\n[Check 4] Independent Python Importance-Sampling MC (N=1,000,000 draws, seed=42041)...")
    conn_pairs = build_pair_tables()
    assert len(conn_pairs) == 2684
    rng = random.Random(42041)
    sq_cache = {}

    mc_u_rel = run_mc_u_relaxed(rng, conn_pairs, 1_000_000, sq_cache)
    mc_t2p = run_mc_tier2plus(rng, conn_pairs, 1_000_000, sq_cache)
    mc_a1h8 = run_mc_u_relaxed(rng, [(0, 63)], 1_000_000, sq_cache)
    mc_e1e8 = run_mc_u_relaxed(rng, [(4, 60)], 1_000_000, sq_cache)
    mc_b1d1 = run_mc_u_relaxed(rng, [(1, 3)], 1_000_000, sq_cache)

    mc_checks = [
        ("U_relaxed (1x)", int(dp_json["tier2_placements"]["U_relaxed"]), mc_u_rel),
        ("U_+valid (2x)", int(dp_json["tier2plus_positions"]["U_plus_valid"]), mc_t2p),
        ("Orbit (a1, h8) 1x", int(dp_json["key_orbits"]["a1_h8"]["U_relaxed_1x"]), mc_a1h8),
        ("Orbit (e1, e8) 1x", int(dp_json["key_orbits"]["e1_e8"]["U_relaxed_1x"]), mc_e1e8),
        ("Orbit (b1, d1) 1x", int(dp_json["key_orbits"]["b1_d1"]["U_relaxed_1x"]), mc_b1d1),
    ]
    mc_summary = {}
    for label, exact_val, mc_res in mc_checks:
        z = (mc_res["mean"] - float(exact_val)) / mc_res["se"]
        rel_err = (mc_res["mean"] - float(exact_val)) / float(exact_val) * 100.0
        log_v(
            f"  {label:20s}: Exact={exact_val:.6e} | MC={mc_res['mean']:.6e} +/- {mc_res['se']:.3e} "
            f"(hits={mc_res['hits']}/{mc_res['n_draws']}, z={z:+.2f}, diff={rel_err:+.3f}%)"
        )
        assert abs(z) < 3.0, f"MC z-score outlier on {label}: z={z}"
        mc_summary[label] = {
            "exact": str(exact_val),
            "mc_mean": mc_res["mean"],
            "mc_se": mc_res["se"],
            "hits": mc_res["hits"],
            "n_draws": mc_res["n_draws"],
            "z_score": round(z, 4),
        }

    # Write validation log
    log_v(f"\nTotal pipeline elapsed: {time.time() - t_all:.2f}s")
    with open(LOG_VAL, "w", encoding="utf-8") as f:
        f.write("\n".join(val_lines) + "\n")

    # Assemble exact_counts.json
    t2_u_rel_2x = int(dp_json["tier2_positions_2x"]["U_relaxed"])
    t2_bad_a_2x = int(dp_json["tier2_positions_2x"]["U_parity_bad_a"])
    t2_bad_b_2x = int(dp_json["tier2_positions_2x"]["U_parity_bad_b"])
    t2p_val = int(dp_json["tier2plus_positions"]["U_plus_valid"])
    t2p_bad_a = int(dp_json["tier2plus_positions"]["U_plus_parity_bad_a"])
    t2p_bad_b = int(dp_json["tier2plus_positions"]["U_plus_parity_bad_b"])

    exact_counts = {
        "metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python_version": py_ver,
            "gpp_version": gpp_ver,
            "os_cpu": f"{platform.platform()} | {cpu_info}",
            "priority_class": "BELOW_NORMAL_PRIORITY_CLASS (0x00004000)",
            "threads": 1,
            "mc_seed": 42041,
            "commands": {
                "compile": " ".join(compile_cmd),
                "tier0": f"{PY_PATH} -B -I scripts/tier0_count.py",
                "dp_run_all": f"{EXE_PATH} --run-all",
            },
        },
        "tier0": t0_json,
        "tier1_and_tier2": dp_json["tier2_placements"],
        "tier2_positions_2x": dp_json["tier2_positions_2x"],
        "tier2plus_positions": dp_json["tier2plus_positions"],
        "key_orbits": dp_json["key_orbits"],
        "derived_net_universes_before_UB": {
            "tier2_after_parity_a_2x": str(t2_u_rel_2x - t2_bad_a_2x),
            "tier2_after_parity_b_2x": str(t2_u_rel_2x - t2_bad_b_2x),
            "tier2plus_after_parity_a": str(t2p_val - t2p_bad_a),
            "tier2plus_after_parity_b": str(t2p_val - t2p_bad_b),
            "combined_t2_plus_t2p_after_parity_b": str((t2_u_rel_2x - t2_bad_b_2x) + (t2p_val - t2p_bad_b)),
        },
        "validation": {
            "small_board": {"cpp": cpp_small, "python": py_small, "status": "PASS"},
            "unapply_square": {**un_json, "status": "PASS"},
            "orbits": {**orb_json, "status": "PASS"},
            "monte_carlo": mc_summary,
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(exact_counts, f, indent=2)

    print(f"\nSaved:\n  {LOG_VAL}\n  {LOG_DP}\n  {LOG_T0}\n  {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
