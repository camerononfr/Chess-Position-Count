"""Experiment 030, Part 2B: Stage-2 (Phase-2) Stratification Analysis.

Evaluates whether subsampling Stage-1 candidates with unequal pi_h by observable candidate features
(multiplicity m_cpr, capture/piece count, pawn count, bishop count, check status, stage-1 kernel/extKernel
length & piece captures, edge/trapped bishops) significantly reduces Stage-2 CPU for a fixed Phase-2 variance.

Data sources (all read-only):
  - All 564,026 Pilot 10M Stage-1 candidates (D:/tools/runs/pilot1e7/gen/ + s1/)
  - Pilot Stage-2 batches (713 batches, 2,851 positions; meta.json + in.txt + final.txt)
  - Dry-run Stage-2 batches (69 batches, 276 positions; D:/tools/runs/s6_dryrun/s2/)
  - 41 real Stage-1-surviving illegal positions:
      * 23 Tromp manual illegals (external/ChessPositionRanking/Texel.out.94903 [12] + Texel.out.95544 [11])
      * 1 Pilot proven illegal (#13)
      * 17 Osterlund manual illegals (external/texel/doc/17_illegal.txt)
  - Tromp's 112,754 proven-legal positions (Texel.out.94903 + Texel.out.95544) for baseline comparison.

CPU rule: single-threaded, BelowNormal priority, < 30s runtime.
"""
import ctypes
import glob
import json
import math
import os
import time
from collections import Counter, defaultdict
import chess

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
        )
    except Exception:
        pass

PILOT_DIR = r"D:\tools\runs\pilot1e7"
DRY_DIR = r"D:\tools\runs\s6_dryrun"
OST_ILL_PATH = "external/texel/doc/17_illegal.txt"
TROMP_TEXEL = [
    "external/ChessPositionRanking/Texel.out.94903",
    "external/ChessPositionRanking/Texel.out.95544",
]
POS13_FEN4 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"


def quick_board_feats(board_str, castle, ep):
    """Fast pure-string feature extraction (works on 564k candidates in ~1.5s)."""
    wQ = board_str.count("Q"); wR = board_str.count("R"); wB = board_str.count("B")
    wN = board_str.count("N"); wP = board_str.count("P")
    bQ = board_str.count("q"); bR = board_str.count("r"); bB = board_str.count("b")
    bN = board_str.count("n"); bP = board_str.count("p")
    tot = 2 + wQ + wR + wB + wN + wP + bQ + bR + bB + bN + bP
    caps = 32 - tot
    pawns = wP + bP
    bishops = wB + bB
    queens = wQ + bQ
    wproms = max(0, wQ - 1) + max(0, wR - 2) + max(0, wB - 2) + max(0, wN - 2)
    bproms = max(0, bQ - 1) + max(0, bR - 2) + max(0, bB - 2) + max(0, bN - 2)
    proms = wproms + bproms
    ep_f = 0 if ep == "-" else 1
    np0 = 8 - ep_f
    wp = wP - ep_f; bp = bP - ep_f
    bpx = np0 - bp - bproms
    mo = ep_f + wp - (bpx + caps - wproms)
    minOpp = max(0, mo)
    # Count bishops on rank 1 or 8 or file a or h (rim bishops) & exact corner/rim-near-pawn
    ranks = board_str.split("/")
    rim_b = 0
    for r_idx, rk in enumerate(ranks):
        f_idx = 0
        for ch in rk:
            if "1" <= ch <= "8":
                f_idx += ord(ch) - ord("0")
            else:
                if ch in ("B", "b") and (r_idx in (0, 7) or f_idx in (0, 7)):
                    rim_b += 1
                f_idx += 1
    return {
        "tot": tot,
        "caps": caps,
        "pawns": pawns,
        "bishops": bishops,
        "queens": queens,
        "proms": proms,
        "minOpp": minOpp,
        "rim_b": rim_b,
        "has_castle": 0 if castle == "-" else 1,
        "has_ep": ep_f,
    }


def check_status_fen4(fen4):
    b = chess.Board(fen4 + " 0 1")
    ch = len(b.checkers())
    return ch


def parse_s1_kernel(line):
    """Extract kernel token count, extKernel token count, and whether kernel has piece-capture (xQ/xR/xN/xLB/xDB)."""
    ki = line.find("kernel:")
    ei = line.find("extKernel:")
    if ki < 0:
        return 0, 0, 0
    k_str = line[ki + 7 : ei].strip() if ei > ki else line[ki + 7 :].strip()
    e_str = line[ei + 10 :].strip() if ei >= 0 else ""
    ktoks = k_str.split() if k_str else []
    etoks = e_str.split() if e_str else []
    has_pcap = 1 if any(
        ("xR" in t or "xQ" in t or "xN" in t or "xLB" in t or "xDB" in t or "xB" in t)
        for t in ktoks
    ) else 0
    return len(ktoks), len(etoks), has_pcap


def load_41_illegals():
    ost = []
    with open(OST_ILL_PATH, encoding="utf-8") as f:
        for ln in f:
            p = ln.split()
            if len(p) >= 6:
                fen4 = " ".join(p[:4])
                fdict = quick_board_feats(p[0], p[2], p[3])
                fdict["checks"] = check_status_fen4(fen4)
                fdict["m"] = None
                fdict["fen4"] = fen4
                fdict["src"] = "osterlund"
                ost.append(fdict)

    tromp_man = []
    tromp_leg_feats = defaultdict(Counter)
    tromp_leg_n = 0
    for path in TROMP_TEXEL:
        with open(path, encoding="utf-8") as f:
            for ln in f:
                p = ln.split()
                if len(p) < 7:
                    continue
                if p[6] == "legal:":
                    tromp_leg_n += 1
                    fd = quick_board_feats(p[0], p[2], p[3])
                    for k in ("caps", "pawns", "bishops", "proms", "minOpp", "rim_b"):
                        tromp_leg_feats[k][fd[k]] += 1
                    tromp_leg_feats["m"][int(p[5])] += 1
                elif p[6] == "illegal:" and len(p) > 7 and p[7].startswith("manual"):
                    fen4 = " ".join(p[:4])
                    fd = quick_board_feats(p[0], p[2], p[3])
                    fd["checks"] = check_status_fen4(fen4)
                    fd["m"] = int(p[5])
                    fd["fen4"] = fen4
                    fd["src"] = "tromp_manual"
                    tromp_man.append(fd)

    # Pilot #13
    p13_parts = POS13_FEN4.split()
    p13 = quick_board_feats(p13_parts[0], p13_parts[2], p13_parts[3])
    p13["checks"] = check_status_fen4(POS13_FEN4)
    p13["m"] = 3
    p13["fen4"] = POS13_FEN4
    p13["src"] = "pilot13"

    return ost, tromp_man, [p13], tromp_leg_feats, tromp_leg_n


def load_pilot_candidates_and_s2():
    """Load feature distributions over all 564,026 pilot candidates + batch timings for s2 (pilot & dryrun)."""
    t0 = time.time()
    cand_cnt = defaultdict(Counter)
    cand_m2_sum = defaultdict(lambda: defaultdict(float))
    n_cand = 0
    for c in range(100):
        surv_path = os.path.join(PILOT_DIR, "gen", f"c{c:06d}.surv.tsv")
        s1_path = os.path.join(PILOT_DIR, "s1", f"c{c:06d}.s1.txt")
        with open(surv_path, encoding="utf-8") as fs, open(s1_path, encoding="utf-8") as f1:
            for ls, l1 in zip(fs, f1):
                if " unknown: " not in l1:
                    continue
                n_cand += 1
                sp = ls.rstrip("\n").split("\t")
                m_cpr = int(sp[4])
                fp = sp[2].split()
                fd = quick_board_feats(fp[0], fp[2], fp[3])
                nk, ne, hp = parse_s1_kernel(l1)
                fd["n_kernel"] = nk
                fd["n_ext"] = ne
                fd["has_pcap"] = hp
                fd["m"] = m_cpr
                w2 = 1.0 / (m_cpr * m_cpr)
                for k in ("caps", "pawns", "bishops", "proms", "minOpp", "rim_b", "m", "n_kernel", "has_pcap"):
                    cand_cnt[k][fd[k]] += 1
                    cand_m2_sum[k][fd[k]] += w2

    assert n_cand == 564026
    print(f"Loaded {n_cand:,} pilot candidates in {time.time()-t0:.2f} s.")

    # Pilot s2 selected.tsv (2,851 positions with checks + kernel)
    s2_sel = {}
    s2_checks = Counter()
    pos13_kernel = None
    with open(os.path.join(PILOT_DIR, "s2", "selected.tsv"), encoding="utf-8") as f:
        for ln in f:
            p = ln.rstrip("\n").split("\t", 4)
            m_cpr = int(p[3])
            s1_line = p[4]
            fp = s1_line.split()
            fen4 = " ".join(fp[:4])
            fd = quick_board_feats(fp[0], fp[2], fp[3])
            fd["checks"] = check_status_fen4(fen4)
            nk, ne, hp = parse_s1_kernel(s1_line)
            fd["n_kernel"] = nk
            fd["n_ext"] = ne
            fd["has_pcap"] = hp
            fd["m"] = m_cpr
            s2_sel[fen4] = fd
            s2_checks[fd["checks"]] += 1
            if fen4 == POS13_FEN4:
                pos13_kernel = (nk, ne, hp)

    # Pilot s2 clean batches (all 4 legal on pass 1) for runtime correlation
    p_batches = []
    for bd in sorted(glob.glob(os.path.join(PILOT_DIR, "s2", "batches", "b*"))):
        meta = json.load(open(os.path.join(bd, "meta.json")))
        with open(os.path.join(bd, "final.txt")) as f:
            flines = [ln.strip() for ln in f if ln.strip()]
        if any(" legal: " not in ln for ln in flines):
            continue  # clean batches only
        fens = [" ".join(ln.split()[:4]) for ln in flines]
        fds = [s2_sel[f4] for f4 in fens if f4 in s2_sel]
        if len(fds) == meta["n"] and meta["n"] > 0:
            p_batches.append((meta["seconds"] / meta["n"], fds))

    # Dry-run s2 batches (all 69 batches, 276 positions, all clean!)
    d_batches = []
    for bd in sorted(glob.glob(os.path.join(DRY_DIR, "s2", "batches", "b*"))):
        meta = json.load(open(os.path.join(bd, "meta.json")))
        with open(os.path.join(bd, "in.txt")) as f:
            ilines = [ln.strip() for ln in f if ln.strip()]
        fds = []
        for ln in ilines:
            fp = ln.split()
            fen4 = " ".join(fp[:4])
            fd = quick_board_feats(fp[0], fp[2], fp[3])
            fd["checks"] = check_status_fen4(fen4)
            fds.append(fd)
        if len(fds) == meta["n"] and meta["n"] > 0:
            d_batches.append((meta["seconds"] / meta["n"], fds))

    return n_cand, cand_cnt, cand_m2_sum, s2_checks, pos13_kernel, p_batches, d_batches


def pearson_r(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return 0.0, 0.0
    r = sxy / math.sqrt(sxx * syy)
    # Approximate two-sided z-score via Fisher/t
    t_stat = r * math.sqrt((n - 2) / max(1e-12, 1.0 - r * r))
    return r, t_stat


def stage2_cpu_ratio(omega_h, q_h, mu2_h, c_h):
    """Exact Cauchy-Schwarz Stage-2 CPU ratio:
      (sum omega_h * sqrt(q_h * mu2_h * c_h))^2 / ((sum omega_h * q_h * mu2_h) * (sum omega_h * c_h))
    """
    num = sum(omega_h[k] * math.sqrt(max(0.0, q_h[k] * mu2_h[k] * c_h[k])) for k in omega_h) ** 2
    den1 = sum(omega_h[k] * q_h[k] * mu2_h[k] for k in omega_h)
    den2 = sum(omega_h[k] * c_h[k] for k in omega_h)
    return num / (den1 * den2) if (den1 > 0 and den2 > 0) else 1.0


def main():
    ost, tromp_man, p13_list, tromp_leg_feats, tromp_leg_n = load_41_illegals()
    n_cand, cand_cnt, cand_m2_sum, s2_checks, pos13_kernel, p_batches, d_batches = load_pilot_candidates_and_s2()
    all_ill = tromp_man + p13_list + ost
    cpr_ill = tromp_man + p13_list

    print(f"\n=== 1. STAGE-1-SURVIVING ILLEGAL CORPUS (COMPUTED) ===")
    print(f"  Tromp manual illegals: {len(tromp_man)} (12 in 94903 + 11 in 95544); Pilot #13: {len(p13_list)}; Osterlund: {len(ost)}; Total: {len(all_ill)}")
    print(f"  Tromp proven-legal baseline: {tromp_leg_n:,}; Pilot candidate baseline: {n_cand:,}")
    print(f"  Pilot #13 stage-1 kernel: n_kernel={pos13_kernel[0]}, n_ext={pos13_kernel[1]}, has_pcap={pos13_kernel[2]}")

    # Exact Stage-2 CPU ratio from multiplicity m alone (PROVEN/COMPUTED, zero overfitting!)
    omega_m = {m: c / n_cand for m, c in cand_cnt["m"].items()}
    mu2_m = {m: 1.0 / (m * m) for m in omega_m}
    q_unif = {m: 1.0 for m in omega_m}
    c_unif = {m: 1.0 for m in omega_m}
    r_mult = stage2_cpu_ratio(omega_m, q_unif, mu2_m, c_unif)
    print(f"\n=== 2. EXACT MULTIPLICITY STRATIFICATION OF STAGE 2 (pi_m proportional to 1/m) ===")
    print(f"  Exact Stage-2 CPU ratio = (E[1/m])^2 / E[1/m^2] = 1/kappa_m = {r_mult:.6f}  (saving = {(1-r_mult)*100:.3f}%)")

    # Feature enrichment table: 41 illegals vs 564,026 pilot candidates!
    print(f"\n=== 3. FEATURE DISTRIBUTION: 41 STAGE-1-SURVIVING ILLEGALS VS 564,026 PILOT CANDIDATES ===")
    feats_check = [
        ("caps", "Captures (32 - men)"),
        ("pawns", "Total pawns"),
        ("bishops", "Total bishops"),
        ("proms", "Tromp promotions"),
        ("minOpp", "minOpp"),
        ("rim_b", "Bishops on rim (a/h/1/8)"),
    ]
    summary = {"n_illegals": {"tromp": len(tromp_man), "pilot13": len(p13_list), "osterlund": len(ost)}, "mult_s2_cpu_ratio": r_mult, "feature_enrichment": {}, "batch_timing_corr": {}}

    for fname, desc in feats_check:
        base_mean = sum(k * c for k, c in cand_cnt[fname].items()) / n_cand
        base_var = sum(((k - base_mean) ** 2) * c for k, c in cand_cnt[fname].items()) / n_cand
        base_sd = math.sqrt(base_var)
        all_vals = [x[fname] for x in all_ill]
        cpr_vals = [x[fname] for x in cpr_ill]
        ost_vals = [x[fname] for x in ost]
        m_all = sum(all_vals) / len(all_vals)
        m_cpr = sum(cpr_vals) / len(cpr_vals)
        m_ost = sum(ost_vals) / len(ost_vals)
        z_all = (m_all - base_mean) / (base_sd / math.sqrt(len(all_vals)))
        z_cpr = (m_cpr - base_mean) / (base_sd / math.sqrt(len(cpr_vals)))
        print(
            f"  {desc:28s}: base={base_mean:6.3f} (sd={base_sd:5.3f}) | "
            f"all41={m_all:6.3f} (z={z_all:+5.2f}) | cpr24={m_cpr:6.3f} (z={z_cpr:+5.2f}) | ost17={m_ost:6.3f}"
        )
        summary["feature_enrichment"][fname] = {
            "base_mean": base_mean, "base_sd": base_sd,
            "all41_mean": m_all, "z_all41": z_all,
            "cpr24_mean": m_cpr, "z_cpr24": z_cpr,
            "ost17_mean": m_ost,
        }

    # Check status (using 2,851 pilot s2 baseline!)
    n_s2 = sum(s2_checks.values())
    base_chk_rate = (n_s2 - s2_checks[0]) / n_s2
    ill_chk_all = sum(1 for x in all_ill if x["checks"] > 0) / len(all_ill)
    ill_chk_cpr = sum(1 for x in cpr_ill if x["checks"] > 0) / len(cpr_ill)
    z_chk = (ill_chk_all - base_chk_rate) / math.sqrt(base_chk_rate * (1 - base_chk_rate) / len(all_ill))
    print(
        f"  {'In check (tmChecks > 0)':28s}: base={base_chk_rate:6.3f} (n=2851) | "
        f"all41={ill_chk_all:6.3f} (z={z_chk:+5.2f}) | cpr24={ill_chk_cpr:6.3f}"
    )

    # Multiplicity m > 1 among Tromp 23 + Pilot #13 (24 cpr-drawn illegals!) vs Pilot candidates
    base_mgt1 = sum(c for m, c in cand_cnt["m"].items() if m > 1) / n_cand
    cpr_mgt1 = sum(1 for x in cpr_ill if x["m"] > 1) / len(cpr_ill)
    z_m = (cpr_mgt1 - base_mgt1) / math.sqrt(base_mgt1 * (1 - base_mgt1) / len(cpr_ill))
    print(
        f"  {'Multiplicity m > 1':28s}: base={base_mgt1:6.3f} (n=564k) | "
        f"cpr24={cpr_mgt1:6.3f} ({sum(1 for x in cpr_ill if x['m']>1)}/24, z={z_m:+5.2f})"
    )

    # Print detailed bin distributions for pawns, caps, bishops, rim_b, and compute empirical (in-sample) Stage-2 CPU ratio!
    print(f"\n=== 4. BINNED ENRICHMENT & IN-SAMPLE STAGE-2 CPU RATIO (CAUTION: small k=41 / k=24 -> optimistic upper bound!) ===")
    bin_defs = [
        ("caps", lambda x: "le3" if x <= 3 else ("4" if x == 4 else "ge5")),
        ("pawns", lambda x: "le3" if x <= 3 else ("4-5" if x <= 5 else ("6-7" if x <= 7 else "ge8"))),
        ("bishops", lambda x: "le3" if x <= 3 else ("4-5" if x <= 5 else "ge6")),
        ("proms", lambda x: "le6" if x <= 6 else ("7-8" if x <= 8 else "ge9")),
        ("minOpp", lambda x: "0" if x == 0 else ("1" if x == 1 else "ge2")),
        ("rim_b", lambda x: "0" if x == 0 else ("1" if x == 1 else ("2" if x == 2 else "ge3"))),
    ]
    summary["s2_strat_insample"] = {}
    for fname, bfn in bin_defs:
        w_bin = Counter()
        m2_bin = defaultdict(float)
        for val, cnt in cand_cnt[fname].items():
            b = bfn(val)
            w_bin[b] += cnt
            m2_bin[b] += cand_m2_sum[fname][val]
        omega = {b: c / n_cand for b, c in w_bin.items()}
        mu2 = {b: m2_bin[b] / w_bin[b] for b in w_bin}

        for label, ill_set in [("all41", all_ill), ("cpr24", cpr_ill)]:
            ic = Counter(bfn(x[fname]) for x in ill_set)
            # Relative rate q_h proportional to (ic[b] / len(ill_set)) / omega[b]
            # Add tiny Laplace check and raw check
            q_raw = {b: (ic[b] / len(ill_set)) / omega[b] for b in omega}
            r_raw = stage2_cpu_ratio(omega, q_raw, mu2, {b: 1.0 for b in omega})
            # Smoothed empirical Bayes (prior = 1 pseudo-count distributed as omega)
            q_sm = {b: ((ic[b] + 2.0 * omega[b]) / (len(ill_set) + 2.0)) / omega[b] for b in omega}
            r_sm = stage2_cpu_ratio(omega, q_sm, mu2, {b: 1.0 for b in omega})
            if label == "all41":
                bins_str = ", ".join(f"{b}:w={omega[b]:.2f}/ill={ic[b]}/RR={q_raw[b]:.2f}" for b in sorted(omega.keys()))
                print(f"  {fname:8s} (all41): raw CPU ratio={r_raw:.3f}, EB-smoothed={r_sm:.3f}  | {bins_str}")
            else:
                print(f"  {fname:8s} (cpr24): raw CPU ratio={r_raw:.3f}, EB-smoothed={r_sm:.3f}")
            summary["s2_strat_insample"][f"{fname}_{label}"] = {
                "raw": r_raw, "eb_smoothed": r_sm, "counts": dict(ic), "omega": omega, "mu2": mu2
            }

    # Check Stage-2 batch runtime correlation with batch-averaged features!
    print(f"\n=== 5. STAGE-2 RUNTIME CORRELATION WITH CANDIDATE FEATURES ===")
    for dname, batches, fkeys in [
        ("Pilot clean batches (n_b=" + str(len(p_batches)) + ", 4 pos/batch)", p_batches, ("caps", "pawns", "bishops", "proms", "checks", "n_kernel", "n_ext", "has_pcap", "m")),
        ("Dry-run batches (n_b=" + str(len(d_batches)) + ", 4 pos/batch)", d_batches, ("caps", "pawns", "bishops", "proms", "checks")),
    ]:
        ys = [b[0] for b in batches]
        ym = sum(ys) / len(ys)
        ysd = math.sqrt(sum((y - ym) ** 2 for y in ys) / len(ys))
        print(f"  {dname}: mean={ym:.2f} s/pos, batch-mean sd={ysd:.2f} s/pos (implied single-pos CV ~ {2*ysd/ym:.2f})")
        summary["batch_timing_corr"][dname] = {"mean_s": ym, "batch_sd": ysd, "corrs": {}}
        for fk in fkeys:
            xs = [sum(d[fk] for d in b[1]) / len(b[1]) for b in batches]
            r, t_stat = pearson_r(xs, ys)
            print(f"    {fk:12s}: batch-mean Pearson r = {r:+.4f}  (t = {t_stat:+.2f})")
            summary["batch_timing_corr"][dname]["corrs"][fk] = {"r": r, "t": t_stat}

    with open("experiments/030-sampling-design/part2b_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("\nSaved part2b_summary.json")


if __name__ == "__main__":
    main()
