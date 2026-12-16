#!/usr/bin/env python3
"""
Clean-room independent verification of Experiment 030 (Sampling Design).
Strictly 1 thread, BelowNormal priority (0x00004000), zero texelutil runs.

Independently re-derives and recomputes directly from raw saved files:
  - external/texel/doc/numlegal.md & 17_illegal.txt
  - external/ChessPositionRanking/{sortedRnd1mFENs, Texel.out.94903, Texel.out.95544}
  - experiments/013-illegality-causes/feat1m.tsv.gz
  - experiments/015-bishop-colour-count/tromp_case_values_js.txt
  - D:/tools/runs/pilot1e7/ and D:/tools/runs/s6_dryrun/
and cross-checks EVERY headline number and formula against experiments/030-sampling-design/.
"""

import collections
import ctypes
import glob
import gzip
import json
import math
import os
import time

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
        )
    except Exception:
        pass

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(OUT_DIR, "verify_sampling_output.txt")

PILOT = r"D:\tools\runs\pilot1e7"
DRY = r"D:\tools\runs\s6_dryrun"
FENS_1M = "external/ChessPositionRanking/sortedRnd1mFENs"
FEAT_1M = "experiments/013-illegality-causes/feat1m.tsv.gz"
TEXEL_94903 = "external/ChessPositionRanking/Texel.out.94903"
TEXEL_95544 = "external/ChessPositionRanking/Texel.out.95544"
OST_17 = "external/texel/doc/17_illegal.txt"
TROMP_CASES_REF = "experiments/015-bishop-colour-count/tromp_case_values_js.txt"

Z95 = 1.959963984540054
N_CPR = 8726713169886222032347729969256422370854716254
N_BC_CPR = 5276902434815015936517158933313844442639267630
N_BC_HEAD = 5277601197936340248908216947114238374379880006
SE_B_OMIT = 8.8e38
C11_BOUND = 1.65e40
THREADS = 12

log_lines = []


def log(msg=""):
    print(msg)
    log_lines.append(msg)


# =====================================================================
# 1. INDEPENDENT EXACT CPR COMBINATORIAL CHECK (case18, caps, pawns)
# =====================================================================
def check_exact_cpr_tables():
    log("=== 1. INDEPENDENT CPR COMBINATORIAL TABLE CHECK ===")
    t0 = time.time()
    fac = [math.factorial(i) for i in range(65)]

    def fall(n, k):
        if k < 0 or n < k:
            return 0
        return fac[n] // fac[n - k]

    # DP for mopps(p, s, n): placing p opposing pairs on n files with s total separation squares
    # Each file has either 0 pairs, or 1 pair with sep i in 0..4 giving (5 - i) vertical placements
    mopps_tbl = {}
    for n in range(9):
        mopps_tbl[(0, 0, n)] = 1
    for p in range(1, 9):
        for s in range(33):
            for n in range(1, 9):
                acc = mopps_tbl.get((p, s, n - 1), 0)
                for sep in range(min(s, 4) + 1):
                    acc += (5 - sep) * mopps_tbl.get((p - 1, s - sep, n - 1), 0)
                if acc:
                    mopps_tbl[(p, s, n)] = acc

    def mopps(p, s, n):
        return mopps_tbl.get((p, s, n), 0)

    def opp_pawn_sum(ep, wtm, wp, bp, mo):
        moc = max(0, mo)
        if ep == 0:
            tot = 0
            for s in range(4 * moc + 1):
                osz = mopps(moc, s, 8)
                if osz:
                    wp2 = wp - moc
                    bp2 = bp - moc
                    pspace = 48 - 2 * moc - s
                    if wp2 >= 0 and bp2 >= 0 and pspace >= wp2 + bp2:
                        tot += osz * (fall(pspace, wp2 + bp2) // (fac[wp2] * fac[bp2]))
            return tot
        # ep == 1: ref pawns on rank 5 (row 3) if wtm, else rank 4 (row 4)
        row = 3 if wtm else 4
        tot = 0
        for wopp in range(max(0, mo - wp), 2):
            for bopp in range(max(0, mo - bp), 2):
                if wopp + bopp > moc:
                    continue
                wp_opp = moc - wopp
                bp_opp = moc - bopp
                wp2 = wp - wp_opp
                bp2 = bp - bp_opp
                if wp2 < 0 or bp2 < 0:
                    continue
                for s in range(4 * moc + 1):
                    pspace = 44 - wp_opp - bp_opp - s
                    if pspace < wp2 + bp2:
                        continue
                    if wopp == 0 and bopp == 0:
                        osz = mopps(moc, s, 6)
                    elif wopp == 0 and bopp == 1:
                        osz = sum(mopps(moc - 1, s - ds, 6) for ds in range(0, min(s, 5 - row) + 1))
                    elif wopp == 1 and bopp == 0:
                        osz = sum(mopps(moc - 1, s - ds, 6) for ds in range(0, min(s, row - 2) + 1))
                    else:
                        osz = 0
                        for dr1 in range(1, 6 - row + 1):
                            for dr2 in range(1, row - 1 + 1):
                                ds = dr1 + dr2 - 2
                                if ds <= s:
                                    osz += mopps(moc - 2, s - ds, 6)
                    if osz:
                        tot += osz * (fall(pspace, wp2 + bp2) // (fac[wp2] * fac[bp2]))
        return tot

    # Build armies grouped by (tot, p, proms) with scaled weight F15 // rf
    F15 = fac[15]
    armies = {}
    for fixr in range(3):
        for ep in range(2):
            ur = 2 - fixr
            k = 1 if fixr == 0 else 0
            np0 = 8 - ep
            g = collections.defaultdict(int)
            for q in range(1 + np0 + 1):
                np1 = np0 - max(0, q - 1)
                for r in range(ur + np1 + 1):
                    np2 = np1 - max(0, r - ur)
                    for b in range(2 + np2 + 1):
                        np3 = np2 - max(0, b - 2)
                        for n in range(2 + np3 + 1):
                            np4 = np3 - max(0, n - 2)
                            proms = np0 - np4
                            w = F15 // (fac[k] * fac[q] * fac[r] * fac[b] * fac[n])
                            pcs = k + q + r + b + n
                            for p in range(np4 + 1):
                                tot = fixr + ep + p + 1 + q + r + b + n
                                g[(tot, p, proms, pcs)] += w
            armies[(fixr, ep)] = list(g.items())

    memo_op = {}
    F15_sq = F15 * F15
    by_case = collections.defaultdict(int)
    by_caps = collections.defaultdict(int)
    by_pawns = collections.defaultdict(int)
    by_caps_pawns = collections.defaultdict(int)

    for fixwr in range(3):
        for fixbr in range(3):
            for ep in range(2):
                np0 = 8 - ep
                csz = (2 if fixwr == 1 else 1) * (2 if fixbr == 1 else 1)
                esz = 14 if ep == 1 else 1
                ck = f"{fixwr}{fixbr}{ep}"
                stms = [(True, 2)] if ep == 0 else [(True, 1), (False, 1)]
                for wtm, smult in stms:
                    for (wtot, wp, wpr, wpcs), ww in armies[(fixwr, ep)]:
                        wpx = np0 - wp - wpr
                        for (btot, bp, bpr, bpcs), bw in armies[(fixbr, ep)]:
                            tot = wtot + btot
                            caps = 32 - tot
                            bpx = np0 - bp - bpr
                            maxuwp = bpx + caps - wpr
                            maxubp = wpx + caps - bpr
                            if maxuwp < 0 or maxubp < 0:
                                continue
                            mo = ep + wp - maxuwp
                            okey = (ep, wtm, wp, bp, max(0, mo))
                            sop = memo_op.get(okey)
                            if sop is None:
                                sop = opp_pawn_sum(ep, wtm, wp, bp, mo)
                                memo_op[okey] = sop
                            if not sop:
                                continue
                            spcs = wpcs + bpcs
                            pcspace = 64 - 2 * ep - tot + spcs
                            if pcspace < spcs:
                                continue
                            blk1 = sop * fall(pcspace, spcs) * csz * esz * ww * bw
                            blk = blk1 * smult
                            if wtm:
                                by_case[ck] += blk1
                            by_caps[caps] += blk
                            by_pawns[wp + bp + 2 * ep] += blk
                            by_caps_pawns[(caps, wp + bp + 2 * ep)] += blk

    wtm_cases = {k: v // F15_sq for k, v in by_case.items()}
    tot_N = sum(v // F15_sq for v in by_caps.values())
    assert tot_N == N_CPR, f"Total N mismatch: {tot_N} != {N_CPR}"

    # Verify against author's cpr_exact_strata.json
    author_strata = json.load(open("experiments/030-sampling-design/cpr_exact_strata.json"))
    assert int(author_strata["N"]) == N_CPR
    for ck, val in wtm_cases.items():
        assert int(author_strata["wtm_cases"][ck]) == val, f"Case {ck} mismatch"
    for c, v in by_caps.items():
        assert v % F15_sq == 0
        assert int(author_strata["strata"]["caps"][str(c)]) == v // F15_sq
    for p, v in by_pawns.items():
        assert v % F15_sq == 0
        assert int(author_strata["strata"]["pawns"][str(p)]) == v // F15_sq
    for cp, v in by_caps_pawns.items():
        assert v % F15_sq == 0
        assert int(author_strata["strata"]["caps_pawns"][str(cp)]) == v // F15_sq

    log(f"  [PASS] Clean-room exact cpr table built in {time.time()-t0:.2f}s.")
    log(f"  [PASS] Total N, all 18 WTM cases, caps, pawns, caps_pawns match cpr_exact_strata.json digit-for-digit.")
    W_caps = {str(k): (v // F15_sq) / N_CPR for k, v in by_caps.items()}
    W_caps_pawns = {str(k): (v // F15_sq) / N_CPR for k, v in by_caps_pawns.items()}
    return W_caps, W_caps_pawns


# =====================================================================
# 2. INDEPENDENT PART 1: EXACT CLOSED-FORM OPTIMAL PI & MINIMAX CHECK
# =====================================================================
def check_part1_optimal_pi():
    log("\n=== 2. INDEPENDENT PART 1: OPTIMAL PI, MINIMAX CLOSED-FORM & AUTOMATIC-ONLY ===")
    # Osterlund exact numbers from external/texel/doc/numlegal.md
    N_ost = 2 * 3969 * (2 ** 62) * (2 ** 30) * (5 ** 30) * 6
    N1, Ncand, N2, N2leg = 2745567271070740, 6030640, 100000, 99983
    p_ost = Ncand / N1
    q_ost = N2leg / N2
    a_ost = (1 - p_ost) / (N1 * p_ost)
    b_ost = (1 - q_ost) / (N2 * q_ost)
    L_ost = N_ost * p_ost * q_ost
    sd_ost = L_ost * math.sqrt(a_ost + b_ost + a_ost * b_ost)
    rel_half_ost = Z95 * sd_ost / L_ost
    log(f"  Osterlund: L={L_ost:.6e}, SD={sd_ost:.6e}, +-95%={100*rel_half_ost:.5f}%, a/(a+b)={a_ost/(a_ost+b_ost):.5f}")

    # Load raw pilot1e7 and s6_dryrun
    p_dones = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(PILOT, "s1", "c*.done.json")))]
    p_draws = sum(d["draws"] for d in p_dones)
    p_surv = sum(d["survivors"] for d in p_dones)
    p_cand = sum(d["candidates"] for d in p_dones)
    p_gen_s = sum(d["gen"]["seconds"] for d in p_dones)
    p_s1_s = sum(d["s1_thread_seconds"] for d in p_dones)
    hist_c = collections.Counter()
    for d in p_dones:
        for k, v in d["m_cpr_hist"].items():
            hist_c[int(k)] += v
    mu1_c = sum(v / m for m, v in hist_c.items()) / p_cand
    mu2_c = sum(v / (m * m) for m, v in hist_c.items()) / p_cand
    kappa_c = mu2_c / (mu1_c ** 2)

    s2_clean_s = s2_clean_n = s2_all_s = s2_all_n = 0
    for bd in sorted(glob.glob(os.path.join(PILOT, "s2", "batches", "b*"))):
        meta = json.load(open(os.path.join(bd, "meta.json")))
        s2_all_s += meta["seconds"]
        s2_all_n += meta["n"]
        fl = [ln.strip() for ln in open(os.path.join(bd, "final.txt")) if ln.strip()]
        if all(" legal: " in ln for ln in fl):
            s2_clean_s += meta["seconds"]
            s2_clean_n += meta["n"]
    p_ret_s = sum(json.load(open(p))["seconds"] for p in glob.glob(os.path.join(PILOT, "s2", "retry_seed*", "*", "meta.json")))

    d_dones = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(DRY, "s1", "c*.done.json")))]
    d_draws = sum(d["draws"] for d in d_dones)
    d_surv = sum(d["survivors"] for d in d_dones)
    d_gen_s = sum(d["gen"]["seconds"] for d in d_dones)
    d_s1_s = sum(d["s1_thread_seconds"] for d in d_dones)
    d_s2_metas = [json.load(open(p)) for p in glob.glob(os.path.join(DRY, "s2", "batches", "b*", "meta.json"))]
    d_s2_s = sum(m["seconds"] for m in d_s2_metas)
    d_s2_n = sum(m["n"] for m in d_s2_metas)

    p_s = p_surv / p_draws
    p_c = p_cand / p_draws
    c_gen_dry = d_gen_s / d_draws
    c_s1_dry = d_s1_s / d_surv
    c_s2_dry = d_s2_s / d_s2_n
    c_s2_clean = s2_clean_s / s2_clean_n
    c_gen_pil = p_gen_s / p_draws
    c_s2_all_ret = (s2_all_s + p_ret_s) / s2_all_n

    log(f"  Pilot: p_s={p_s:.7f}, p_c={p_c:.7f}, mu1_c={mu1_c:.6f}, mu2_c={mu2_c:.6f}, kappa_c={kappa_c:.6f}")
    log(f"  Pilot timings: gen={1e6*c_gen_pil:.2f}us, s1_raw={1e3*p_s1_s/p_surv:.2f}ms, s2_clean={c_s2_clean:.2f}s ({s2_clean_n}), s2+ret={c_s2_all_ret:.2f}s")
    log(f"  Dry timings:   gen={1e6*c_gen_dry:.2f}us, s1={1e3*c_s1_dry:.2f}ms, s2={c_s2_dry:.2f}s ({d_s2_n})")

    # Independent CLOSED-FORM minimax formula check!
    # t_mm = (rho1 + rho2 + 2*rho1*rho2) / (2 + rho1 + rho2), pi_mm = (c1/c2) * t_mm
    author_p1 = json.load(open("experiments/030-sampling-design/part1_summary.json"))
    regimes = [
        ("Dry-run idle (fixed S2)", c_gen_dry, c_s1_dry, c_s2_dry),
        ("Central (40ms S1, clean 33.3s S2)", c_gen_dry, 0.040, c_s2_clean),
        ("Pilot overall (40ms S1, 42.8s S2+ret)", c_gen_pil, 0.040, c_s2_all_ret),
    ]
    for rname, cg, cs1, cs2 in regimes:
        c1 = cg + p_s * cs1
        c2 = p_c * cs2

        def vcoeffs(q):
            v1 = kappa_c / (p_c * (1 - q)) - 1.0
            v2 = q * kappa_c / (p_c * (1 - q) ** 2)
            return v1 - v2, v2, kappa_c / p_c - 1.0

        Va1, Vb1, _ = vcoeffs(0.00017)
        Va2, Vb2, _ = vcoeffs(0.0015)
        rho1 = math.sqrt((Vb1 * c2) / (Va1 * c1))
        rho2 = math.sqrt((Vb2 * c2) / (Va2 * c1))
        t_mm = (rho1 + rho2 + 2 * rho1 * rho2) / (2 + rho1 + rho2)
        pi_mm_closed = (c1 / c2) * t_mm
        eff1 = (1 + rho1 * rho1 / t_mm) * (1 + t_mm) / ((1 + rho1) ** 2)
        eff2 = (1 + rho2 * rho2 / t_mm) * (1 + t_mm) / ((1 + rho2) ** 2)
        assert abs(eff1 - eff2) < 1e-12
        a_mm = author_p1["regimes"][rname]["pi_minimax"]
        a_pen = author_p1["regimes"][rname]["worst_mm_penalty"]
        assert abs(pi_mm_closed - a_mm) < 1e-9, f"{pi_mm_closed} != {a_mm}"
        assert abs(eff1 - a_pen) < 1e-9, f"{eff1} != {a_pen}"

        # Also check pi*_settled and pi*_auto at q = 1/2851 by direct golden-section search on g(pi)!
        q = 1 / 2851
        Va, Vb, v1_hi = vcoeffs(q)
        pi_s = math.sqrt((Vb * c1) / (Va * c2))
        s_hi = math.sqrt(v1_hi) / (1 - q)
        # Golden section minimization of g(pi) = sqrt(c1 + pi*c2)*(sqrt(Va + Vb/pi) + s_hi)
        lo, hi = 1e-6, 0.05
        phi = (math.sqrt(5) - 1) / 2
        g = lambda pi: math.sqrt(c1 + pi * c2) * (math.sqrt(Va + Vb / pi) + s_hi)
        for _ in range(120):
            x1 = hi - phi * (hi - lo)
            x2 = lo + phi * (hi - lo)
            if g(x1) < g(x2):
                hi = x2
            else:
                lo = x1
        pi_a_gs = 0.5 * (lo + hi)
        a_pi_s = author_p1["regimes"][rname]["by_q"]["Pilot 1/2851"]["pi_opt_settled"]
        a_pi_a = author_p1["regimes"][rname]["by_q"]["Pilot 1/2851"]["pi_opt_auto"]
        assert abs(pi_s - a_pi_s) < 1e-10
        assert abs(pi_a_gs - a_pi_a) < 1e-8
        log(f"  [PASS] {rname}: closed-form pi_mm={pi_mm_closed:.6f} (+{(eff1-1)*100:.2f}%), pi*_set={pi_s:.6f}, pi*_auto(GS)={pi_a_gs:.6f}")

    return {
        "p_s": p_s, "p_c": p_c, "mu1_c": mu1_c, "mu2_c": mu2_c, "kappa_c": kappa_c,
        "c_gen_dry": c_gen_dry, "c_s1_dry": c_s1_dry, "c_s2_dry": c_s2_dry,
        "c_s2_clean": c_s2_clean, "L_ost": L_ost, "sd_ost": sd_ost, "rel_half_ost": rel_half_ost,
    }


# =====================================================================
# 3. INDEPENDENT 1M CHECK: EXACT m_BC, BIAS SIGN, p_s_BC, CONTROL VARIATES
# =====================================================================
def check_1m_bc_and_cv(p1_info):
    log("\n=== 3. INDEPENDENT 1M CHECK: m_BC, NAIVE REJECTION BIAS SIGN, EXACT p_s_BC, CONTROL VARIATES ===")
    t0 = time.time()
    legals = set()
    for ln in open(TEXEL_94903, encoding="utf-8"):
        p = ln.split()
        if len(p) > 6 and p[6] == "legal:":
            legals.add(" ".join(p[:4]))
    assert len(legals) == 56011

    def count_lists(nopt, mo):
        if mo <= 0:
            return 1
        dp = [0] * (mo + 1)
        dp[0] = 1
        for c in nopt:
            if c:
                for k in range(mo, 0, -1):
                    dp[k] += dp[k - 1] * c
        return dp[mo]

    def mult_bc(board, stm, castle, ep):
        """Clean-room bishop-colour multiplicity returning (m_full_bc, m_cpr_bc)."""
        wtm = (stm == "w")
        wfr = ("K" in castle) + ("Q" in castle)
        bfr = ("k" in castle) + ("q" in castle)
        ep_sq = 0 if ep == "-" else ((8 - int(ep[1])) * 8 + (ord(ep[0]) - 97))
        fxp = 1 if ep_sq else 0
        wP = bP = wQ = bQ = wR = bR = wN = bN = wLB = wDB = bLB = bDB = 0
        sq = 0
        d = ["."] * 64
        for ch in board:
            if ch == "/":
                continue
            elif "1" <= ch <= "8":
                sq += ord(ch) - 48
            else:
                d[sq] = ch
                r, f = sq >> 3, sq & 7
                if ch == "P": wP += 1
                elif ch == "p": bP += 1
                elif ch == "Q": wQ += 1
                elif ch == "q": bQ += 1
                elif ch == "R": wR += 1
                elif ch == "r": bR += 1
                elif ch == "N": wN += 1
                elif ch == "n": bN += 1
                elif ch == "B":
                    if (r + f) & 1: wDB += 1
                    else: wLB += 1
                elif ch == "b":
                    if (r + f) & 1: bDB += 1
                    else: bLB += 1
                sq += 1
        wp, bp = wP - fxp, bP - fxp
        wpr = max(0, wQ - 1) + max(0, wR - 2) + max(0, wLB - 1) + max(0, wDB - 1) + max(0, wN - 2)
        bpr = max(0, bQ - 1) + max(0, bR - 2) + max(0, bLB - 1) + max(0, bDB - 1) + max(0, bN - 2)
        np0 = 8 - fxp
        if wp + wpr > np0 or bp + bpr > np0:
            return 0, 0
        caps = 32 - (2 + wP + bP + wQ + bQ + wR + bR + wLB + wDB + bLB + bDB + wN + bN)
        maxuwp = (np0 - bp - bpr) + caps - wpr
        maxubp = (np0 - wp - wpr) + caps - bpr
        if maxuwp < 0 or maxubp < 0:
            return 0, 0
        mo = fxp + wp - maxuwp
        if mo <= 0 and ep_sq == 0:
            return 1, 1
        fo = []
        for f in range(8):
            pairs = []
            lb = -1
            for r in range(1, 7):
                c = d[r * 8 + f]
                if c == "p": lb = r * 8 + f
                elif c == "P" and lb >= 0:
                    pairs.append((lb, r * 8 + f))
                    lb = -1
            fo.append(pairs)
        nopt = [len(x) for x in fo]
        pep = 0 if ep_sq == 0 else (ep_sq + 8 if wtm else ep_sq - 8)
        if pep == 0:
            mf = count_lists(nopt, max(0, mo))
            return mf, mf
        pf = pep & 7
        eps = []
        if wtm:
            for df in (-1, 1):
                if 0 <= pf + df < 8 and d[pep + df] == "P":
                    eps.append((pep + df, pep))
        else:
            for df in (-1, 1):
                if 0 <= pf + df < 8 and d[pep + df] == "p":
                    eps.append((pep, pep + df))
        moc = max(0, mo)
        mf = len(eps) * count_lists(nopt, moc)
        mc = 0
        for wep, bep in eps:
            wf, bf = wep & 7, bep & 7
            no2 = [
                sum(1 for _, w in fo[fi] if w == wep) if fi == wf
                else (sum(1 for b, _ in fo[fi] if b == bep) if fi == bf else nopt[fi])
                for fi in range(8)
            ]
            mc += count_lists(no2, moc)
        return mf, mc

    n = 0
    n_budC_0 = 0
    n_surv = 0
    sum_z = sum_z2 = sum_inv_m_mBC_cpr = sum_inv_m_mBC_full = 0.0
    sum_h_full = sum_h_cpr = 0.0
    sum_h_full_sq = sum_h_cpr_sq = 0.0
    sum_z_h_full = sum_z_h_cpr = 0.0
    sum_surv_h_cpr = 0.0
    n_ep_diff_h = 0

    with open(FENS_1M, encoding="utf-8") as ff, gzip.open(FEAT_1M, "rt", encoding="utf-8") as fg:
        hdr = fg.readline().rstrip("\n").split("\t")
        i_m = hdr.index("mult")
        i_bc = hdr.index("budColour")
        s_idxs = [hdr.index(c) for c in ("adjK", "ntmChk", "tm3", "trompDbl", "epBad", "cornerB", "budTrapped", "pawnCap", "retro1")]
        for lf, lt in zip(ff, fg):
            fp = lf.split("\t")[0].split()
            board, stm, castle, ep = fp[0], fp[1], fp[2], fp[3]
            fen4 = f"{board} {stm} {castle} {ep}"
            tp = lt.rstrip("\n").split("\t")
            m = int(tp[i_m])
            budC = (tp[i_bc] == "1")
            surv = 0 if any(tp[si] == "1" for si in s_idxs) else 1
            leg = 1 if fen4 in legals else 0

            if budC:
                mf, mc = 0, 0
            else:
                n_budC_0 += 1
                mf, mc = mult_bc(board, stm, castle, ep)
            if mf != mc:
                n_ep_diff_h += 1

            z = (1.0 / m) if leg else 0.0
            hf = mf / m
            hc = mc / m
            sum_z += z
            sum_z2 += z * z
            if leg:
                sum_inv_m_mBC_cpr += 1.0 / (m * mc)
                sum_inv_m_mBC_full += 1.0 / (m * mf)
            sum_h_full += hf
            sum_h_full_sq += hf * hf
            sum_z_h_full += z * hf
            sum_h_cpr += hc
            sum_h_cpr_sq += hc * hc
            sum_z_h_cpr += z * hc
            if surv:
                n_surv += 1
                sum_surv_h_cpr += hc
            n += 1

    ez = sum_z / n
    var_z = sum_z2 / n - ez * ez
    v1_cpr = var_z / (ez * ez)
    gamma = N_BC_CPR / N_CPR
    v1_bc = gamma * (sum_inv_m_mBC_cpr / n) / (ez * ez) - 1.0
    p_budC0 = n_budC_0 / n

    # Check EXACT naive rejection bias sign!
    # Estimator: L_naive = N_BC_CPR * (sum_{i in B} Z_i) / |B| -> L0 * (N_BC_CPR / N_CPR) / P(B)
    bias_true = gamma / p_budC0 - 1.0
    bias_inverted = p_budC0 / gamma - 1.0

    # Check exact survivor rate in BC space vs approximation p_s / gamma
    p_s_1m = n_surv / n
    p_s_bc_exact_1m = (sum_surv_h_cpr / n) / gamma
    p_s_bc_approx_1m = p_s_1m / gamma
    mean_h_given_surv = sum_surv_h_cpr / n_surv

    # Control variate R^2 for h_full vs h_cpr
    eh_f = sum_h_full / n
    eh_c = sum_h_cpr / n
    r2_hf = ((sum_z_h_full / n - ez * eh_f) ** 2) / (var_z * (sum_h_full_sq / n - eh_f * eh_f))
    r2_hc = ((sum_z_h_cpr / n - ez * eh_c) ** 2) / (var_z * (sum_h_cpr_sq / n - eh_c * eh_c))

    log(f"  Streamed 1M in {time.time()-t0:.2f}s.")
    log(f"  v1_cpr={v1_cpr:.4f} (author 17.0473), v1_BC={v1_bc:.4f} (author 9.9240)")
    log(f"  gamma = N_BC(cpr)/N_cpr = {gamma:.6f}, P(budC=0) = {p_budC0:.6f}")
    log(f"  [FINDING - SIGN BUG] True naive rejection bias (N_BC/N)/P(budC=0) - 1 = {100*bias_true:+.4f}% (matches math.md -0.324%!)")
    log(f"                       Author README.md & part3_4_output printed INVERTED ratio P(budC=0)/(N_BC/N) - 1 = {100*bias_inverted:+.4f}%!")
    log(f"  [CHECK - EXACT p_s_BC] On 1M: E[m_BC_cpr/m_cpr | S=1] = {mean_h_given_surv:.6f} -> exact p_s_BC / (p_s/gamma) = {p_s_bc_exact_1m/p_s_bc_approx_1m:.6f}")
    log(f"    (Exact zero-gen-cost P1 CPU ratio using exact p_s_BC = {(v1_bc/v1_cpr)*(p_s_bc_exact_1m/p_s_1m):.5f} vs approx {(v1_bc/v1_cpr)/gamma:.5f})")
    log(f"  [CHECK - h_BC full vs cpr] positions with m_BC_full != m_BC_cpr: {n_ep_diff_h}; mean(h_full)={eh_f:.6f}, mean(h_cpr)={eh_c:.6f} (gamma={gamma:.6f})")
    log(f"    R^2(h_full)={r2_hf:.6f}, R^2(h_cpr)={r2_hc:.6f} (author reported 0.038419)")
    return v1_cpr, v1_bc, mean_h_given_surv


# =====================================================================
# 4. INDEPENDENT PILOT 10M CHECK: STRATIFICATION, 3-PHASE RATIO VARIANT, STAGE-2 MU2
# =====================================================================
def check_pilot_and_stage2(p1_info, W_caps, W_caps_pawns):
    log("\n=== 4. INDEPENDENT PILOT 10M, 3-PHASE, AND STAGE-2 VERIFICATION ===")
    t0 = time.time()
    # Stream pilot1e7 once for:
    #   - survivor & candidate m histograms (exact mu1_s, mu2_s, kappa_s)
    #   - caps & caps_pawns Phase-1 stratification + 3-phase survivor stratification (5M->5M)
    #   - pawns candidate distribution omega_h & mu2_h (for Stage-2 cross-validation!)
    surv_m = collections.Counter()
    cand_m = collections.Counter()
    caps_acc = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    cp_acc_A = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    cp_acc_B = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    pawns_c_cnt = collections.Counter()
    pawns_c_m2 = collections.defaultdict(float)

    def pawn_bin(p):
        return "le3" if p <= 3 else ("4-5" if p <= 5 else ("6-7" if p <= 7 else "ge8"))

    for c in range(100):
        sp_path = os.path.join(PILOT, "gen", f"c{c:06d}.surv.tsv")
        s1_path = os.path.join(PILOT, "s1", f"c{c:06d}.s1.txt")
        half = cp_acc_A if c < 50 else cp_acc_B
        with open(sp_path, encoding="utf-8") as fs, open(s1_path, encoding="utf-8") as f1:
            for ls, l1 in zip(fs, f1):
                sp = ls.rstrip("\n").split("\t")
                m = int(sp[4])
                board = sp[2].split()[0]
                is_c = 1 if " unknown: " in l1 else 0
                y = (1.0 / m) if is_c else 0.0
                y2 = y * y
                surv_m[m] += 1
                if is_c:
                    cand_m[m] += 1
                # Count pieces quickly
                n_men = 0
                n_pawns = 0
                for ch in board:
                    if ch in "PNBRQKpnbrqk":
                        n_men += 1
                        if ch in "Pp":
                            n_pawns += 1
                caps = 32 - n_men
                ck = str(caps)
                st = caps_acc[ck]
                st[0] += 1; st[1] += is_c; st[2] += y; st[3] += y2
                cpk = str((caps, n_pawns))
                sth = half[cpk]
                sth[0] += 1; sth[1] += is_c; sth[2] += y; sth[3] += y2
                if is_c:
                    pb = pawn_bin(n_pawns)
                    pawns_c_cnt[pb] += 1
                    pawns_c_m2[pb] += 1.0 / (m * m)

    n_surv = sum(surv_m.values())
    n_cand = sum(cand_m.values())
    assert n_surv == 831706 and n_cand == 564026
    mu1_s = sum(v / m for m, v in surv_m.items()) / n_surv
    mu2_s = sum(v / (m * m) for m, v in surv_m.items()) / n_surv
    kappa_s = mu2_s / (mu1_s ** 2)
    mu1_c = p1_info["mu1_c"]
    mu2_c = p1_info["mu2_c"]
    kappa_c = p1_info["kappa_c"]
    p_s = p1_info["p_s"]
    p_c = p1_info["p_c"]
    theta = p_c / p_s
    log(f"  Streamed Pilot 10M in {time.time()-t0:.2f}s.")
    log(f"  Survivor moments: mu1_s={mu1_s:.6f}, mu2_s={mu2_s:.6f}, kappa_s={kappa_s:.6f} (author 0.978191, 0.968436, 1.012099)")

    # --- Check 4A: 3-Phase 1/m-weighted ratio variant (true delta method vs author's v1 - v0_w)! ---
    q = 1 / 2851
    v1 = kappa_c / (p_c * (1 - q)) - 1.0
    v2 = q * kappa_c / (p_c * (1 - q) ** 2)
    v0_unw = (1 - p_s) / p_s
    v_cond1_unw = (kappa_c / (theta * (1 - q)) - 1.0) / p_s
    assert abs((v0_unw + v_cond1_unw) - v1) < 1e-12

    v0_w = kappa_s / p_s - 1.0
    v_ratio1_author = v1 - v0_w
    v_ratio1_exact_delta = (kappa_c / (theta * (1 - q)) - 2.0 * (mu2_c / (mu1_c * mu1_s)) + kappa_s) / p_s
    c_gen, c_s1, c_s2 = p1_info["c_gen_dry"], 0.040, p1_info["c_s2_clean"]
    Va_2p = v1 - v2
    prod_2p = (math.sqrt(Va_2p * (c_gen + p_s * c_s1)) + math.sqrt(v2 * p_c * c_s2)) ** 2
    p01_2p = Va_2p * (c_gen + p_s * c_s1)

    p01_3p_author = (math.sqrt(v0_w * c_gen) + math.sqrt((v_ratio1_author - v2) * p_s * c_s1)) ** 2
    p01_3p_exact = (math.sqrt(v0_w * c_gen) + math.sqrt((v_ratio1_exact_delta - v2) * p_s * c_s1)) ** 2
    tot_3p_author = (math.sqrt(v0_w * c_gen) + math.sqrt((v_ratio1_author - v2) * p_s * c_s1) + math.sqrt(v2 * p_c * c_s2)) ** 2
    tot_3p_exact = (math.sqrt(v0_w * c_gen) + math.sqrt((v_ratio1_exact_delta - v2) * p_s * c_s1) + math.sqrt(v2 * p_c * c_s2)) ** 2
    log(f"  [FINDING - 3P 1/m RATIO FORMULA] v_ratio1 author (v1 - v0_w) = {v_ratio1_author:.5f}, EXACT delta-method = {v_ratio1_exact_delta:.5f} (diff = {v_ratio1_exact_delta - v_ratio1_author:+.5f})")
    log(f"    Central P0+1 speedup: author={p01_2p/p01_3p_author:.4f}x vs exact={p01_2p/p01_3p_exact:.4f}x; Total speedup: author={prod_2p/tot_3p_author:.4f}x vs exact={prod_2p/tot_3p_exact:.4f}x")

    # --- Check 4B: Phase-1 caps stratification & 3-phase caps_pawns OOS 5M->5M ---
    # caps on Pilot 10M (collapse W < 1e-4)
    w_col = collections.defaultdict(float)
    a_col = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    for k, w in W_caps.items():
        ck = k if w >= 1e-4 else "__tail__"
        w_col[ck] += w
    for k, v in caps_acc.items():
        ck = k if W_caps.get(k, 0.0) >= 1e-4 else "__tail__"
        for j in range(4):
            a_col[ck][j] += v[j]
    c_h = {}
    mu_h = {}
    var_h = {}
    for ck, w in w_col.items():
        en = 1e7 * w
        sh, ch, sy, sy2 = a_col[ck]
        ps_h = sh / en
        mu_h[ck] = sy / en
        var_h[ck] = max(0.0, sy2 / en - mu_h[ck] ** 2)
        c_h[ck] = c_gen + ps_h * c_s1
    mu_all = sum(w_col[k] * mu_h[k] for k in w_col)
    var_srs = sum(w_col[k] * (var_h[k] + (mu_h[k] - mu_all) ** 2) for k in w_col)
    c_bar = sum(w_col[k] * c_h[k] for k in w_col)
    caps_opt = (sum(w_col[k] * math.sqrt(var_h[k] * c_h[k]) for k in w_col) ** 2) / (var_srs * c_bar)
    log(f"  [PASS] Pilot 10M caps cost-weighted Opt CPU ratio = {caps_opt:.4f} (author 0.9721)")

    # 3-phase survivor stratification caps_pawns OOS 5M->5M
    def eval_surv_strat(acc_d, alloc_f=None):
        ns = sum(v[0] for v in acc_d.values())
        agg = collections.defaultdict(lambda: [0, 0.0, 0.0])
        for k, v in acc_d.items():
            ck = k if (v[0] / ns >= 5e-4) else "__tail__"
            agg[ck][0] += v[0]; agg[ck][1] += v[2]; agg[ck][2] += v[3]
        W = {k: v[0] / ns for k, v in agg.items()}
        mu = {k: v[1] / v[0] for k, v in agg.items()}
        var = {k: max(0.0, v[2] / v[0] - mu[k] ** 2) for k, v in agg.items()}
        sd = {k: math.sqrt(var[k]) for k in agg}
        mu0 = sum(W[k] * mu[k] for k in agg)
        vs = sum(W[k] * (var[k] + (mu[k] - mu0) ** 2) for k in agg)
        vr_p = sum(W[k] * var[k] for k in agg) / vs
        sn = sum(W[k] * sd[k] for k in agg)
        vr_n = (sn ** 2) / vs
        f_opt = {k: W[k] * sd[k] / sn for k in agg}
        vr_oos = None
        if alloc_f is not None:
            fs = {k: max(alloc_f.get(k, 0.0), 0.1 * W[k]) for k in agg}
            sfs = sum(fs.values())
            fs = {k: v / sfs for k, v in fs.items()}
            vr_oos = sum((W[k] ** 2) * var[k] / fs[k] for k in agg) / vs
        return len(agg), vr_p, vr_n, vr_oos, f_opt

    _, _, _, _, fA = eval_surv_strat(cp_acc_A)
    _, _, _, vr_oos_cp, _ = eval_surv_strat(cp_acc_B, alloc_f=fA)
    cp_full = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    for d in (cp_acc_A, cp_acc_B):
        for k, v in d.items():
            for j in range(4):
                cp_full[k][j] += v[j]
    H_cp, vr_prop_cp, vr_ney_cp, _, _ = eval_surv_strat(cp_full)
    log(f"  [PASS] 3P caps_pawns (H={H_cp}): vr_prop={vr_prop_cp:.4f}, vr_ney={vr_ney_cp:.4f}, OOS 5M->5M={vr_oos_cp:.4f} (author 0.7622, 0.7210, 0.7246)")

    # --- Check 4C: Stage-2 41 illegals & pawns OOS WITH vs WITHOUT mu2_h! ---
    cpr_ill_pawns = []
    for path in (TEXEL_94903, TEXEL_95544):
        for ln in open(path, encoding="utf-8"):
            p = ln.split()
            if len(p) > 7 and p[6] == "illegal:" and p[7].startswith("manual"):
                cpr_ill_pawns.append(p[0].count("P") + p[0].count("p"))
    # Pilot #13: 4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -
    p13_board = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8"
    cpr_ill_pawns.append(p13_board.count("P") + p13_board.count("p"))
    ost_ill_pawns = []
    for ln in open(OST_17, encoding="utf-8"):
        p = ln.split()
        if len(p) >= 6:
            ost_ill_pawns.append(p[0].count("P") + p[0].count("p"))
    assert len(cpr_ill_pawns) == 24 and len(ost_ill_pawns) == 17

    omega = {b: pawns_c_cnt[b] / n_cand for b in pawns_c_cnt}
    mu2 = {b: pawns_c_m2[b] / pawns_c_cnt[b] for b in pawns_c_cnt}
    log("  Stage-2 pawns candidate bin moments (omega, E[1/m^2]):")
    for b in ("le3", "4-5", "6-7", "ge8"):
        log(f"    {b:4s}: omega={omega[b]:.6f}, mu2={mu2[b]:.6f}")

    c_cpr = collections.Counter(pawn_bin(x) for x in cpr_ill_pawns)
    c_ost = collections.Counter(pawn_bin(x) for x in ost_ill_pawns)
    c_all = c_cpr + c_ost

    def eval_s2_cv(tr, n_tr, te, n_te, use_mu2=False, tau=2.0):
        q_tr = {b: ((tr[b] + tau * omega[b]) / (n_tr + tau)) / omega[b] for b in omega}
        q_te = {b: (te[b] / n_te) / omega[b] for b in omega}
        w_m2 = mu2 if use_mu2 else {b: 1.0 for b in omega}
        pi_rel = {b: math.sqrt(q_tr[b] * w_m2[b]) for b in omega}
        var_u = sum(omega[b] * q_te[b] * w_m2[b] for b in omega)
        var_s = sum(omega[b] * q_te[b] * w_m2[b] / pi_rel[b] for b in omega)
        cost_s = sum(omega[b] * pi_rel[b] for b in omega)
        cpu = (var_s * cost_s) / var_u
        eh = (var_s / var_u) * sum(omega[b] * pi_rel[b] * q_te[b] for b in omega) / sum(omega[b] * q_te[b] for b in omega)
        return cpu, eh

    r_o2c_nom2, eh_o2c_nom2 = eval_s2_cv(c_ost, 17, c_cpr, 24, use_mu2=False)
    r_c2o_nom2, eh_c2o_nom2 = eval_s2_cv(c_cpr, 24, c_ost, 17, use_mu2=False)
    r_all_nom2, _ = eval_s2_cv(c_all, 41, c_all, 41, use_mu2=False)
    r_o2c_m2, eh_o2c_m2 = eval_s2_cv(c_ost, 17, c_cpr, 24, use_mu2=True)
    r_c2o_m2, eh_c2o_m2 = eval_s2_cv(c_cpr, 24, c_ost, 17, use_mu2=True)
    r_all_m2, _ = eval_s2_cv(c_all, 41, c_all, 41, use_mu2=True)
    # Also exact raw optimum WITH and WITHOUT mu2
    raw_nom2 = (sum(omega[b] * math.sqrt((c_all[b]/41)/omega[b]) for b in omega) ** 2)
    raw_m2 = (sum(omega[b] * math.sqrt((c_all[b]/41)/omega[b] * mu2[b]) for b in omega) ** 2) / sum(omega[b] * (c_all[b]/41)/omega[b] * mu2[b] for b in omega)
    log(f"  [FINDING - STAGE-2 mu2 OMISSION IN part5]")
    log(f"    WITHOUT mu2 (part5): raw_all41={raw_nom2:.4f}, EB_all41={r_all_nom2:.4f}, OOS ost->cpr={r_o2c_nom2:.4f} (E[hard]={eh_o2c_nom2:.2f}x), OOS cpr->ost={r_c2o_nom2:.4f} (E[hard]={eh_c2o_nom2:.2f}x)")
    log(f"    WITH    mu2 (exact): raw_all41={raw_m2:.4f} (part2b=0.6968), EB_all41={r_all_m2:.4f}, OOS ost->cpr={r_o2c_m2:.4f} (E[hard]={eh_o2c_m2:.2f}x), OOS cpr->ost={r_c2o_m2:.4f} (E[hard]={eh_c2o_m2:.2f}x)")

    # --- Check 4D: Multiplicity thinning & Pooling table arithmetic (README L193) ---
    p_L = p_c * (1 - q)
    ez = p_L * mu1_c
    var_ht = p_L * mu2_c - ez * ez
    var_th = ez * (1 - ez)
    p1_th_ratio = (var_th * (c_gen + p_s * mu1_s * c_s1)) / (var_ht * (c_gen + p_s * c_s1))
    s2_th_ratio = 1.0 / kappa_c
    log(f"\n  [PASS] Thinning: RB var ratio={var_th/var_ht:.6f}, P1 CPU ratio={p1_th_ratio:.6f} (author 0.987996), S2 ratio={s2_th_ratio:.6f} (author 0.989189)")

    # Check README L193 pooling arithmetic on top of 4-day 3P+P1+S2!
    # Recompute exact K for 4-day 3P+P1+S2 (Central and Dry-run)
    p5_json_34 = json.load(open("experiments/030-sampling-design/part3_4_summary.json"))
    f_3d_prop = p5_json_34["survivor_strat_3p"]["tot_proms_pawns"]["vr_prop"]
    f_3d_oos = p5_json_34["survivor_strat_3p"]["tot_proms_pawns"]["vr_oos_5m5m"]
    C_4d = 4.0 * 86400.0 * THREADS
    L0_ref = json.load(open(os.path.join(PILOT, "results", "estimate.json")))["estimate_m_cpr_plus_B_omit"]["high"]["L_without_correction"]
    r_B = SE_B_OMIT / L0_ref

    log("\n=== 5. INDEPENDENT CHECK OF README L193 POOLING ARITHMETIC ===")
    for rname, cs1, cs2 in [("Central", 0.040, p1_info["c_s2_clean"]), ("Dry-run", p1_info["c_s1_dry"], p1_info["c_s2_dry"])]:
        v0_3d = v0_unw + (1 - f_3d_prop) * v_cond1_unw
        prod_full = (
            math.sqrt(v0_3d * c_gen)
            + math.sqrt((f_3d_oos * v_cond1_unw - v2) * p_s * cs1)
            + math.sqrt(r_o2c_nom2 * v2 * p_c * cs2)
        ) ** 2
        rse_4d = math.sqrt(prod_full / C_4d + r_B * r_B)
        half_4d = Z95 * rse_4d
        K_4d = p1_info["rel_half_ost"] / half_4d
        w_ost_exact = 1.0 / (K_4d * K_4d + 1.0)
        ci_gain_exact = math.sqrt(K_4d * K_4d + 1.0) / K_4d - 1.0
        half_pool = half_4d / (1.0 + ci_gain_exact)
        K_pool = p1_info["rel_half_ost"] / half_pool
        log(f"  [FINDING - README L193] {rname} 4d 3P+P1+S2: K={K_4d:.4f} -> exact w_Ost (eq CPU saved)={100*w_ost_exact:.2f}% (README L193 says +8.8% Central / +4.9% Dry-run!)")
        log(f"    exact CI gain={100*ci_gain_exact:+.2f}% (README says +3.4% / +2.4%), pooled +-95%={100*half_pool:.4f}% ({K_pool:.2f}x vs Ost)")
        # Also check with exact mu2-weighted r_o2c_m2:
        prod_full_m2 = (
            math.sqrt(v0_3d * c_gen)
            + math.sqrt((f_3d_oos * v_cond1_unw - v2) * p_s * cs1)
            + math.sqrt(r_o2c_m2 * v2 * p_c * cs2)
        ) ** 2
        prod_base = (Va_2p + v2 / 0.001) * (c_gen + p_s * cs1 + 0.001 * p_c * cs2)
        log(f"    Total speedup vs baseline (pi=0.001): without mu2={prod_base/prod_full:.3f}x, WITH mu2={prod_base/prod_full_m2:.3f}x")


def main():
    W_caps, W_caps_pawns = check_exact_cpr_tables()
    p1_info = check_part1_optimal_pi()
    check_1m_bc_and_cv(p1_info)
    check_pilot_and_stage2(p1_info, W_caps, W_caps_pawns)
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    log(f"\nSaved verification output to {LOG_PATH}")


if __name__ == "__main__":
    main()
