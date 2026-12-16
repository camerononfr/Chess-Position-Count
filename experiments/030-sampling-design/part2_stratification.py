"""Experiment 030, Part 2A: Phase-1 Stratified Sampling (Proportional, Cost-Blind Neyman, Cost-Weighted Neyman).

Uses exact integer stratum sizes N_h from cpr_exact_strata.json, and evaluates all candidate
a-priori partitions of Tromp's cpr space on TWO independent datasets:
  1. Tromp's 1,000,000 uniform sample (sortedRnd1mFENs + feat1m.tsv.gz + Texel.out.94903) —
     full raw draws with exact final legality on all 1,000,000 draws.
  2. Pilot 10,000,000 uniform sample (D:/tools/runs/pilot1e7, 100 chunks, 831,706 survivors,
     564,026 candidates) — using exact population N_h and out-of-sample cross-validation
     (Train = Tromp 1M -> Test = Pilot 10M; and Train = Pilot chunks 0..49 -> Test = Pilot chunks 50..99).

Also evaluates:
  - Infeasible/oracle multiplicity m_cpr partition on 1M (explaining why N_h is unknown a priori).
  - Bishop-colour `budColour` partition on 1M.
  - Sensitivity to heterogeneous stage-1 per-survivor cost c_s1 (e.g., if illegal survivors cost 2x legal survivors).

CPU rule: single-threaded, BelowNormal priority, < 30s runtime.
"""
import ctypes
import glob
import gzip
import json
import math
import os
import time
from collections import defaultdict

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
        )
    except Exception:
        pass

STRATA_JSON = "experiments/030-sampling-design/cpr_exact_strata.json"
FENS_1M = "external/ChessPositionRanking/sortedRnd1mFENs"
FEAT_1M = "experiments/013-illegality-causes/feat1m.tsv.gz"
TEXEL_1M = "external/ChessPositionRanking/Texel.out.94903"
PILOT_DIR = r"D:\tools\runs\pilot1e7"

# Cost regimes (thread-seconds):
#   Dry-run idle: c_gen = 9.473e-6, c_s1 = 0.0319685
#   Pilot central: c_gen = 9.473e-6, c_s1 = 0.040
#   Pilot loaded: c_gen = 20.865e-6, c_s1 = 0.040
COST_REGIMES = [
    ("Dry-run (9.5us, 32.0ms)", 9.473e-6, 0.0319685),
    ("Central (9.5us, 40.0ms)", 9.473e-6, 0.040),
    ("Pilot-loaded (20.9us, 40.0ms)", 20.865e-6, 0.040),
]


def parse_fen4_keys(board, castle, ep):
    """Fast pure-Python extractor matching cpr_tables.py stratum keys exactly."""
    fixwr = (1 if "K" in castle else 0) + (1 if "Q" in castle else 0)
    fixbr = (1 if "k" in castle else 0) + (1 if "q" in castle else 0)
    ep_f = 0 if ep == "-" else 1
    wQ = board.count("Q")
    wR = board.count("R")
    wB = board.count("B")
    wN = board.count("N")
    wP = board.count("P")
    bQ = board.count("q")
    bR = board.count("r")
    bB = board.count("b")
    bN = board.count("n")
    bP = board.count("p")

    tot = 2 + wQ + wR + wB + wN + wP + bQ + bR + bB + bN + bP
    caps = 32 - tot
    wproms = (wQ - 1 if wQ > 1 else 0) + (wR - 2 if wR > 2 else 0) + (wB - 2 if wB > 2 else 0) + (wN - 2 if wN > 2 else 0)
    bproms = (bQ - 1 if bQ > 1 else 0) + (bR - 2 if bR > 2 else 0) + (bB - 2 if bB > 2 else 0) + (bN - 2 if bN > 2 else 0)
    proms = wproms + bproms
    pawns = wP + bP
    np0 = 8 - ep_f
    wp = wP - ep_f
    bp = bP - ep_f
    bpx = np0 - bp - bproms
    maxuwp = bpx + caps - wproms
    mo = ep_f + wp - maxuwp
    minOpp = mo if mo > 0 else 0

    bishops = wB + bB
    queens = wQ + bQ
    sliders = wQ + bQ + wR + bR + wB + bB
    case18 = f"{fixwr}{fixbr}{ep_f}"
    case_castle = "none" if (fixwr == 0 and fixbr == 0) else "has_castle"

    return {
        "case18": case18,
        "case_ep": str(ep_f),
        "case_castle": case_castle,
        "caps": str(caps),
        "proms": str(proms),
        "pawns": str(pawns),
        "minOpp": str(minOpp),
        "bishops": str(bishops),
        "queens": str(queens),
        "sliders": str(sliders),
        "caps_proms": str((caps, proms)),
        "caps_pawns": str((caps, pawns)),
        "caps_bishops": str((caps, bishops)),
        "caps_queens": str((caps, queens)),
        "caps_sliders": str((caps, sliders)),
        "tot_proms_pawns": str((tot, proms, pawns)),
    }


def load_exact_weights():
    raw = json.load(open(STRATA_JSON, encoding="utf-8"))
    N = int(raw["N"])
    W = {}
    for pname, d in raw["strata"].items():
        W[pname] = {k: int(v) / N for k, v in d.items()}
    return N, W


def load_1m_stats(W_exact):
    """Stream Tromp 1M sample + feat1m.tsv.gz + Texel.out.94903 and accumulate per-stratum moments."""
    t0 = time.time()
    legal_fens = set()
    with open(TEXEL_1M, encoding="utf-8") as f:
        for ln in f:
            p = ln.split()
            if len(p) > 6 and p[6] == "legal:":
                legal_fens.add(" ".join(p[:4]))
    assert len(legal_fens) == 56011, f"Expected 56011 legals, got {len(legal_fens)}"

    pnames = list(W_exact.keys())
    # Exclude "tot" duplicate of "caps" to save time
    pnames = [p for p in pnames if p != "tot"]
    # Also track oracle partitions: mult, budColour
    extra = ["oracle_mult", "oracle_budColour"]

    # Each entry: [n_draws, n_surv, n_leg, sum_z, sum_z2]
    acc = {p: defaultdict(lambda: [0, 0, 0, 0.0, 0.0]) for p in pnames + extra}
    tot_n = 0
    tot_surv = 0
    tot_leg = 0
    tot_z = 0.0
    tot_z2 = 0.0

    with open(FENS_1M, encoding="utf-8") as ff, gzip.open(FEAT_1M, "rt", encoding="utf-8") as fg:
        hdr = fg.readline().rstrip("\n").split("\t")
        idx_mult = hdr.index("mult")
        idx_budC = hdr.index("budColour")
        static_idxs = [
            hdr.index(c)
            for c in ("adjK", "ntmChk", "tm3", "trompDbl", "epBad", "cornerB", "budTrapped", "pawnCap", "retro1")
        ]
        for l_fen, l_feat in zip(ff, fg):
            fparts = l_fen.split("\t")[0].split()
            board, stm, castle, ep = fparts[0], fparts[1], fparts[2], fparts[3]
            fen4 = f"{board} {stm} {castle} {ep}"
            fp = l_feat.rstrip("\n").split("\t")
            m = int(fp[idx_mult])
            surv = 1
            for si in static_idxs:
                if fp[si] == "1":
                    surv = 0
                    break
            leg = 1 if fen4 in legal_fens else 0
            z = (1.0 / m) if leg else 0.0
            z2 = z * z

            tot_n += 1
            tot_surv += surv
            tot_leg += leg
            tot_z += z
            tot_z2 += z2

            keys = parse_fen4_keys(board, castle, ep)
            for pname, k in keys.items():
                st = acc[pname][k]
                st[0] += 1
                st[1] += surv
                st[2] += leg
                st[3] += z
                st[4] += z2

            # Oracle partitions
            mk = str(m) if m <= 6 else "7+"
            st = acc["oracle_mult"][mk]
            st[0] += 1; st[1] += surv; st[2] += leg; st[3] += z; st[4] += z2

            bc = fp[idx_budC]
            st = acc["oracle_budColour"][bc]
            st[0] += 1; st[1] += surv; st[2] += leg; st[3] += z; st[4] += z2

    assert tot_n == 1_000_000
    assert tot_leg == 56011
    print(
        f"Loaded Tromp 1M in {time.time()-t0:.2f} s: n={tot_n:,}, surv={tot_surv:,} ({tot_surv/tot_n:.6f}), "
        f"leg={tot_leg:,}, E[Z]={tot_z/tot_n:.6f}, Var(Z)={tot_z2/tot_n - (tot_z/tot_n)**2:.6f}"
    )
    return acc, (tot_n, tot_surv, tot_leg, tot_z, tot_z2)


def load_pilot_10m_stats(W_exact):
    """Stream Pilot 1e7 (all 100 chunks, 831,706 survivors + stage-1 verdicts).
    Splits into half A (chunks 0..49, 5e6 draws) and half B (chunks 50..99, 5e6 draws), plus full 10e6.
    """
    t0 = time.time()
    pnames = [p for p in W_exact.keys() if p != "tot"]
    # Each entry: [n_surv, n_cand, sum_y, sum_y2] (using exact m_cpr!)
    acc_full = {p: defaultdict(lambda: [0, 0, 0.0, 0.0]) for p in pnames}
    acc_A = {p: defaultdict(lambda: [0, 0, 0.0, 0.0]) for p in pnames}
    acc_B = {p: defaultdict(lambda: [0, 0, 0.0, 0.0]) for p in pnames}

    tot_surv = 0
    tot_cand = 0
    tot_y = 0.0
    tot_y2 = 0.0
    # Also track survivor m_cpr moments for Part 3 thinning check!
    surv_m_hist = defaultdict(int)
    cand_m_hist = defaultdict(int)

    for c in range(100):
        surv_path = os.path.join(PILOT_DIR, "gen", f"c{c:06d}.surv.tsv")
        s1_path = os.path.join(PILOT_DIR, "s1", f"c{c:06d}.s1.txt")
        half = acc_A if c < 50 else acc_B
        with open(surv_path, encoding="utf-8") as fs, open(s1_path, encoding="utf-8") as f1:
            for ls, l1 in zip(fs, f1):
                sp = ls.rstrip("\n").split("\t")
                fen4 = sp[2]
                m_cpr = int(sp[4])
                # s1 status: field index 6 is 'unknown:' or 'illegal:'
                is_cand = 1 if " unknown: " in l1 else 0
                y = (1.0 / m_cpr) if is_cand else 0.0
                y2 = y * y
                tot_surv += 1
                tot_cand += is_cand
                tot_y += y
                tot_y2 += y2
                surv_m_hist[m_cpr] += 1
                if is_cand:
                    cand_m_hist[m_cpr] += 1

                fp = fen4.split()
                keys = parse_fen4_keys(fp[0], fp[2], fp[3])
                for pname, k in keys.items():
                    st = acc_full[pname][k]
                    st[0] += 1; st[1] += is_cand; st[2] += y; st[3] += y2
                    sth = half[pname][k]
                    sth[0] += 1; sth[1] += is_cand; sth[2] += y; sth[3] += y2

    assert tot_surv == 831706, f"Expected 831706 survivors, got {tot_surv}"
    assert tot_cand == 564026, f"Expected 564026 candidates, got {tot_cand}"
    print(
        f"Loaded Pilot 10M in {time.time()-t0:.2f} s: surv={tot_surv:,}, cand={tot_cand:,}, "
        f"E[Y]={tot_y/1e7:.6f}, Var(Y)={tot_y2/1e7 - (tot_y/1e7)**2:.6f}"
    )
    return acc_full, acc_A, acc_B, surv_m_hist, cand_m_hist


def collapse_strata(W_dict, min_w=1e-4):
    """Map keys with W_h < min_w into a single '__tail__' stratum for numerical stability."""
    mapping = {}
    W_col = defaultdict(float)
    for k, w in W_dict.items():
        ck = k if w >= min_w else "__tail__"
        mapping[k] = ck
        W_col[ck] += w
    return mapping, dict(W_col)


def build_stratum_params_1m(acc_p, W_dict, min_w=1e-4, use_exact_W=True):
    """Compute per-stratum (W_h, p_s_h, mu_h, sigma_h, theta_h) from 1M sample."""
    if use_exact_W:
        mapping, W_col = collapse_strata(W_dict, min_w=min_w)
    else:
        tot_n = sum(v[0] for v in acc_p.values())
        W_emp = {k: v[0] / tot_n for k, v in acc_p.items()}
        mapping, W_col = collapse_strata(W_emp, min_w=min_w)

    agg = defaultdict(lambda: [0, 0, 0, 0.0, 0.0])
    for k, v in acc_p.items():
        ck = mapping.get(k, "__tail__")
        a = agg[ck]
        for j in range(5):
            a[j] += v[j]

    params = {}
    for ck, w in W_col.items():
        n_h, surv_h, leg_h, sz, sz2 = agg[ck]
        if n_h == 0:
            params[ck] = {"W": w, "n": 0, "p_s": 0.0, "mu": 0.0, "var": 0.0, "sd": 0.0, "theta": 0.0}
            continue
        p_s = surv_h / n_h
        mu = sz / n_h
        var = max(0.0, sz2 / n_h - mu * mu)
        theta = (leg_h / surv_h) if surv_h > 0 else 0.0
        params[ck] = {"W": w, "n": n_h, "p_s": p_s, "mu": mu, "var": var, "sd": math.sqrt(var), "theta": theta}
    return params


def build_stratum_params_pilot(acc_p, W_dict, n_total, min_w=1e-4):
    """Compute per-stratum (W_h, p_s_h, mu_h, sigma_h, theta_h) from Pilot survivors using exact W_h."""
    mapping, W_col = collapse_strata(W_dict, min_w=min_w)
    agg = defaultdict(lambda: [0, 0, 0.0, 0.0])
    for k, v in acc_p.items():
        ck = mapping.get(k, "__tail__")
        a = agg[ck]
        a[0] += v[0]; a[1] += v[1]; a[2] += v[2]; a[3] += v[3]

    params = {}
    for ck, w in W_col.items():
        exp_n = n_total * w
        surv_h, cand_h, sy, sy2 = agg[ck]
        p_s = min(1.0, surv_h / exp_n) if exp_n > 0 else 0.0
        mu = sy / exp_n if exp_n > 0 else 0.0
        var = max(0.0, sy2 / exp_n - mu * mu) if exp_n > 0 else 0.0
        theta = (cand_h / surv_h) if surv_h > 0 else 0.0
        params[ck] = {"W": w, "n": exp_n, "surv": surv_h, "p_s": p_s, "mu": mu, "var": var, "sd": math.sqrt(var), "theta": theta}
    return params


def evaluate_stratification(params_eval, c_gen, c_s1, alloc_weights=None, s1_ill_mult=1.0):
    """Evaluate SRS, Proportional, Cost-blind Neyman, and Cost-weighted Neyman (in-sample or out-of-sample).

    If s1_ill_mult != 1.0, models stage-1 cost per survivor as:
      c_s1_h = c_s1 * (theta_h * 1.0 + (1 - theta_h) * s1_ill_mult) / norm
    so average stage-1 cost per survivor across the whole space equals c_s1.
    """
    # Compute overall SRS mean, var, and mean cost from the strata
    mu_tot = sum(d["W"] * d["mu"] for d in params_eval.values())
    var_within = sum(d["W"] * d["var"] for d in params_eval.values())
    var_between = sum(d["W"] * (d["mu"] - mu_tot) ** 2 for d in params_eval.values())
    var_srs = var_within + var_between

    # Normalization factor for s1_ill_mult
    tot_ps = sum(d["W"] * d["p_s"] for d in params_eval.values())
    tot_ps_w = sum(d["W"] * d["p_s"] * (d["theta"] + (1.0 - d["theta"]) * s1_ill_mult) for d in params_eval.values())
    norm_s1 = tot_ps_w / tot_ps if tot_ps > 0 else 1.0

    c_h = {}
    for k, d in params_eval.items():
        c_s1_h = c_s1 * (d["theta"] + (1.0 - d["theta"]) * s1_ill_mult) / norm_s1
        c_h[k] = c_gen + d["p_s"] * c_s1_h
    c_bar = sum(d["W"] * c_h[k] for k, d in params_eval.items())

    # 1. Proportional: f_h = W_h
    vr_prop = var_within / var_srs
    cpu_prop = vr_prop  # cost per draw equals c_bar

    # 2. Cost-blind Neyman: f_h proportional to W_h * sd_h
    s_ney = sum(d["W"] * d["sd"] for d in params_eval.values())
    vr_ney = (s_ney ** 2) / var_srs
    c_ney = sum((d["W"] * d["sd"] / s_ney) * c_h[k] for k, d in params_eval.items())
    cpu_ney = vr_ney * (c_ney / c_bar)

    # 3. Cost-weighted Neyman (in-sample oracle optimal): f_h proportional to W_h * sd_h / sqrt(c_h)
    s_opt = sum(d["W"] * d["sd"] * math.sqrt(c_h[k]) for k, d in params_eval.items())
    cpu_opt = (s_opt ** 2) / (var_srs * c_bar)

    # Optimal allocation weights f_h = n_h / n (for out-of-sample transfer)
    raw_f = {k: d["W"] * d["sd"] / math.sqrt(c_h[k]) for k, d in params_eval.items()}
    sum_f = sum(raw_f.values())
    f_opt = {k: v / sum_f for k, v in raw_f.items()}

    # 4. Out-of-sample evaluation if external alloc_weights provided
    cpu_oos = None
    if alloc_weights is not None:
        # Guard against zero allocation on any stratum with nonzero test variance by a tiny floor 1e-6 * W_h
        f_safe = {}
        for k, d in params_eval.items():
            f_safe[k] = max(alloc_weights.get(k, 0.0), 1e-4 * d["W"])
        sf = sum(f_safe.values())
        f_safe = {k: v / sf for k, v in f_safe.items()}
        var_oos = sum((d["W"] ** 2) * d["var"] / f_safe[k] for k, d in params_eval.items())
        c_oos = sum(f_safe[k] * c_h[k] for k, d in params_eval.items())
        cpu_oos = (var_oos * c_oos) / (var_srs * c_bar)

    return {
        "H": len(params_eval),
        "var_srs": var_srs,
        "c_bar": c_bar,
        "vr_prop": vr_prop,
        "cpu_prop": cpu_prop,
        "vr_ney": vr_ney,
        "c_ratio_ney": c_ney / c_bar,
        "cpu_ney": cpu_ney,
        "cpu_opt": cpu_opt,
        "cpu_oos": cpu_oos,
        "f_opt": f_opt,
    }


def main():
    N, W_exact = load_exact_weights()
    acc_1m, totals_1m = load_1m_stats(W_exact)
    acc_p_full, acc_p_A, acc_p_B, surv_m_hist, cand_m_hist = load_pilot_10m_stats(W_exact)

    # 1. Cross-check 1M empirical stratum shares vs exact W_h (sanity check on key extraction!)
    print("\n=== 1. SANITY CHECK: 1M EMPIRICAL STRATUM SHARES VS EXACT cpr W_h ===")
    for pname in ("case18", "caps", "proms", "pawns", "minOpp", "bishops", "queens", "sliders"):
        chi2 = 0.0
        df = 0
        max_z = 0.0
        for k, w in W_exact[pname].items():
            exp = 1_000_000 * w
            if exp >= 20:
                obs = acc_1m[pname][k][0]
                z = (obs - exp) / math.sqrt(exp * (1.0 - w))
                chi2 += (obs - exp) ** 2 / exp
                df += 1
                max_z = max(max_z, abs(z))
        print(f"  {pname:12s}: checked {df:2d} bins (exp>=20), chi2={chi2:6.2f}, max|z|={max_z:.2f}")

    # 2. Main comparison table across all partitions (Central cost regime: 9.5us, 40ms)
    c_gen, c_s1 = COST_REGIMES[1][1], COST_REGIMES[1][2]
    print(f"\n=== 2. PHASE-1 STRATIFICATION COMPARISON (Central regime: c_gen=9.5us, c_s1=40.0ms, min_W=1e-4) ===")
    print("  CPU ratio < 1 means LESS CPU than SRS for the same CI width (speedup = 1 / CPU ratio).")
    print("  OOS (1M->10M) = allocation trained on Tromp 1M, evaluated on independent Pilot 10M.")
    print("  OOS (5M->5M)  = allocation trained on Pilot chunks 0..49, evaluated on chunks 50..99.")
    hdr = (
        f"  {'Partition':18s} {'H':>3s} | {'1M Prop':>8s} {'1M Ney*':>8s} {'1M Opt':>8s} | "
        f"{'10M Prop':>8s} {'10M Ney*':>8s} {'10M Opt':>8s} | {'OOS 1M->10M':>11s} {'OOS 5M->5M':>10s} {'Speedup':>7s}"
    )
    print(hdr)

    partitions = [
        "case_ep",
        "case_castle",
        "case18",
        "minOpp",
        "caps",
        "proms",
        "pawns",
        "bishops",
        "queens",
        "sliders",
        "caps_proms",
        "caps_pawns",
        "caps_bishops",
        "caps_queens",
        "caps_sliders",
        "tot_proms_pawns",
    ]
    results_json = {"partitions": {}, "oracles": {}, "multiplicity_moments": {}}

    for pname in partitions:
        p1m = build_stratum_params_1m(acc_1m[pname], W_exact[pname], min_w=1e-4, use_exact_W=True)
        p10m = build_stratum_params_pilot(acc_p_full[pname], W_exact[pname], 10_000_000, min_w=1e-4)
        pA = build_stratum_params_pilot(acc_p_A[pname], W_exact[pname], 5_000_000, min_w=1e-4)
        pB = build_stratum_params_pilot(acc_p_B[pname], W_exact[pname], 5_000_000, min_w=1e-4)

        e1m = evaluate_stratification(p1m, c_gen, c_s1)
        eA = evaluate_stratification(pA, c_gen, c_s1)
        e10m = evaluate_stratification(p10m, c_gen, c_s1, alloc_weights=e1m["f_opt"])
        eB = evaluate_stratification(pB, c_gen, c_s1, alloc_weights=eA["f_opt"])

        sp = 1.0 / e10m["cpu_oos"]
        print(
            f"  {pname:18s} {e10m['H']:3d} | {e1m['cpu_prop']:8.4f} {e1m['cpu_ney']:8.4f} {e1m['cpu_opt']:8.4f} | "
            f"{e10m['cpu_prop']:8.4f} {e10m['cpu_ney']:8.4f} {e10m['cpu_opt']:8.4f} | "
            f"{e10m['cpu_oos']:11.4f} {eB['cpu_oos']:10.4f} {sp:6.3f}x"
        )
        results_json["partitions"][pname] = {
            "H": e10m["H"],
            "1m_prop": e1m["cpu_prop"],
            "1m_ney_costblind": e1m["cpu_ney"],
            "1m_ney_vr": e1m["vr_ney"],
            "1m_ney_cratio": e1m["c_ratio_ney"],
            "1m_opt": e1m["cpu_opt"],
            "10m_prop": e10m["cpu_prop"],
            "10m_ney_costblind": e10m["cpu_ney"],
            "10m_opt": e10m["cpu_opt"],
            "oos_1m_to_10m": e10m["cpu_oos"],
            "oos_5m_to_5m": eB["cpu_oos"],
        }

    # Oracle partitions on 1M (unknown N_h a priori)
    print("\n  --- Reference / Oracle partitions on 1M (NOTE: exact N_h unknown for mult; known for budColour via C16 up to m'!=m) ---")
    for op in ("oracle_mult", "oracle_budColour"):
        po = build_stratum_params_1m(acc_1m[op], None, min_w=1e-4, use_exact_W=False)
        eo = evaluate_stratification(po, c_gen, c_s1)
        print(
            f"  {op:18s} {eo['H']:3d} | {eo['cpu_prop']:8.4f} {eo['cpu_ney']:8.4f} {eo['cpu_opt']:8.4f}   "
            f"(Neyman VR={eo['vr_ney']:.4f}, cost_ratio={eo['c_ratio_ney']:.4f})"
        )
        results_json["oracles"][op] = {
            "H": eo["H"],
            "prop": eo["cpu_prop"],
            "ney_costblind": eo["cpu_ney"],
            "opt": eo["cpu_opt"],
        }

    # 3. Detailed per-stratum breakdown for the top 1D partitions (caps, proms, bishops, sliders, case18) on Pilot 10M
    for pname in ("caps", "proms", "bishops", "sliders", "minOpp", "case18"):
        print(f"\n=== 3. PER-STRATUM BREAKDOWN ON PILOT 10M: '{pname}' ===")
        p10m = build_stratum_params_pilot(acc_p_full[pname], W_exact[pname], 10_000_000, min_w=1e-4)
        e10m = evaluate_stratification(p10m, c_gen, c_s1)
        print(f"  {'stratum':>10s} {'W_h':>8s} {'p_s,h':>8s} {'theta_h':>8s} {'mu_h':>8s} {'sd_h':>8s} {'c_h(ms)':>8s} {'f_opt/W_h':>9s}")
        for k in sorted(p10m.keys(), key=lambda x: (x == "__tail__", int(x) if x.isdigit() else 999, x)):
            d = p10m[k]
            ch = c_gen + d["p_s"] * c_s1
            ratio = e10m["f_opt"][k] / d["W"] if d["W"] > 0 else 0.0
            print(
                f"  {k:>10s} {d['W']:8.5f} {d['p_s']:8.5f} {d['theta']:8.4f} {d['mu']:8.5f} {d['sd']:8.5f} {1e3*ch:8.3f} {ratio:9.3f}"
            )

    # 4. Sensitivity to cost regime and heterogeneous s1 cost (if illegal survivors cost 2x or 0.5x legal survivors)
    print("\n=== 4. SENSITIVITY TO COST REGIME & STAGE-1 HETEROGENEOUS COST (Pilot 10M, top partitions) ===")
    for pname in ("caps", "proms", "sliders", "caps_proms", "caps_sliders", "tot_proms_pawns"):
        p10m = build_stratum_params_pilot(acc_p_full[pname], W_exact[pname], 10_000_000, min_w=1e-4)
        row = []
        for rname, cg, cs1 in COST_REGIMES:
            ev = evaluate_stratification(p10m, cg, cs1)
            row.append(f"{rname.split()[0]}:{ev['cpu_opt']:.4f}")
        ev_ill2 = evaluate_stratification(p10m, c_gen, c_s1, s1_ill_mult=2.0)
        ev_ill05 = evaluate_stratification(p10m, c_gen, c_s1, s1_ill_mult=0.5)
        print(
            f"  {pname:18s}: " + "  ".join(row) +
            f"  | ill=2x:{ev_ill2['cpu_opt']:.4f}  ill=0.5x:{ev_ill05['cpu_opt']:.4f}"
        )

    # 5. Save exact survivor & candidate multiplicity moments from Pilot 10M (for Part 3 thinning proof!)
    n_surv_tot = sum(surv_m_hist.values())
    n_cand_tot = sum(cand_m_hist.values())
    mu1_s = sum(c / m for m, c in surv_m_hist.items()) / n_surv_tot
    mu2_s = sum(c / (m * m) for m, c in surv_m_hist.items()) / n_surv_tot
    mu1_c = sum(c / m for m, c in cand_m_hist.items()) / n_cand_tot
    mu2_c = sum(c / (m * m) for m, c in cand_m_hist.items()) / n_cand_tot
    print("\n=== 5. PILOT 10M MULTIPLICITY MOMENTS (SURVIVORS VS CANDIDATES) ===")
    print(f"  Survivors  (n={n_surv_tot:,}): E[1/m]={mu1_s:.6f}, E[1/m^2]={mu2_s:.6f}, kappa={mu2_s/mu1_s**2:.6f}")
    print(f"  Candidates (n={n_cand_tot:,}): E[1/m]={mu1_c:.6f}, E[1/m^2]={mu2_c:.6f}, kappa={mu2_c/mu1_c**2:.6f}")
    print("  By m_cpr: stage-1 pass rate theta(m) = cand(m) / surv(m):")
    for m in sorted(surv_m_hist.keys()):
        if surv_m_hist[m] >= 10:
            s_m = surv_m_hist[m]
            c_m = cand_m_hist.get(m, 0)
            print(f"    m={m:3d}: surv={s_m:7d}, cand={c_m:7d}, theta(m)={c_m/s_m:.5f}")

    results_json["multiplicity_moments"] = {
        "surv_hist": {str(k): v for k, v in sorted(surv_m_hist.items())},
        "cand_hist": {str(k): v for k, v in sorted(cand_m_hist.items())},
        "mu1_s": mu1_s,
        "mu2_s": mu2_s,
        "mu1_c": mu1_c,
        "mu2_c": mu2_c,
    }
    with open("experiments/030-sampling-design/part2a_summary.json", "w", encoding="utf-8") as f:
        json.dump(results_json, f, indent=2)
    print("\nSaved part2a_summary.json")


if __name__ == "__main__":
    main()
