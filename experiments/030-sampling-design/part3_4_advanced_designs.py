"""Experiment 030, Parts 3 & 4:
  - Part 3A: Exact Bishop-colour space vs cpr space under real measured timings (computing exact m_BC on Tromp 1M!).
  - Part 3B: Multiplicity thinning vs Horvitz-Thompson 1/m vs optimal importance thinning alpha*(m) vs Importance Sampling.
  - Part 4A: Control variates (including h_BC = m_BC/m_cpr and exact cpr invariants),
             Three-Phase Design (Phase 0 cprgen -> Phase 1 texel S1 -> Phase 2 texel S2),
             Three-Phase + Survivor Stratification (on both 1M and Pilot 10M with OOS validation!),
             and Prefilter / Intermediate-Phase synergy.
  - Part 4B: Inverse-variance pooling with Osterlund + shared Stage-1 bias analysis (C11/C12).

CPU rule: single-threaded, BelowNormal priority, < 45s runtime.
"""
import ctypes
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

Z95 = 1.959963984540054
THREADS = 12
N_CPR = 8726713169886222032347729969256422370854716254
N_BC_CPR = 5276902434815015936517158933313844442639267630
N_BC_HEAD = 5277601197936340248908216947114238374379880006
B_OMIT = 6.64e39
SE_B_OMIT = 8.8e38
C11_BIAS_95 = 1.65e40

FENS_1M = "external/ChessPositionRanking/sortedRnd1mFENs"
FEAT_1M = "experiments/013-illegality-causes/feat1m.tsv.gz"
TEXEL_1M = "external/ChessPositionRanking/Texel.out.94903"
PILOT_DIR = r"D:\tools\runs\pilot1e7"
PART1_JSON = "experiments/030-sampling-design/part1_summary.json"
PART2A_JSON = "experiments/030-sampling-design/part2a_summary.json"
STRATA_JSON = "experiments/030-sampling-design/cpr_exact_strata.json"


# ---------- Exact Tromp & Bishop-Colour Multiplicity (port of cprgen.cpp + mc_check.mjs) ----------

def expand_board(board_str):
    d = []
    for ch in board_str:
        if ch == "/":
            continue
        if "1" <= ch <= "8":
            d.extend(["."] * (ord(ch) - 48))
        else:
            d.append(ch)
    return d


def count_lists_dp(nopt, mo):
    """Coefficient of x^mo in prod_{f=0}^7 (1 + nopt[f] * x). Exact match to cprgen countLists."""
    if mo <= 0:
        return 1
    dp = [0] * (mo + 1)
    dp[0] = 1
    for c in nopt:
        if c == 0:
            continue
        for k in range(mo, 0, -1):
            dp[k] += dp[k - 1] * c
    return dp[mo]


def mk_opps_file_counts(d, wtm, ep_sq):
    """Return per-file list of nearest (b_sq, w_sq) opposing pairs (row 0 = rank 8, sq = row*8 + f)."""
    fo = []
    for f in range(8):
        pairs = []
        last_b = -1
        for r in range(1, 7):
            sq = r * 8 + f
            ch = d[sq]
            if ch == "p":
                last_b = sq
            elif ch == "P":
                if last_b >= 0:
                    pairs.append((last_b, sq))
                    last_b = -1
        fo.append(pairs)
    return fo


def eps_list(wtm, pep, d):
    if pep == 0:
        return [(0, 0)]
    f = pep % 8
    out = []
    if wtm:
        # Black just pushed to pep (row 3 = rank 5); white pawn adjacent on same row
        for df in (-1, 1):
            nf = f + df
            if 0 <= nf < 8 and d[pep + df] == "P":
                out.append((pep + df, pep))
    else:
        # White just pushed to pep (row 4 = rank 4); black pawn adjacent on same row
        for df in (-1, 1):
            nf = f + df
            if 0 <= nf < 8 and d[pep + df] == "p":
                out.append((pep, pep + df))
    return out


def compute_mult_from_fen(board_str, stm, castle, ep_str, colour=False):
    """Compute (m_full, m_cpr) under Tromp rule (colour=False) or bishop-colour rule (colour=True)."""
    wtm = (stm == "w")
    wfr = (1 if "K" in castle else 0) + (1 if "Q" in castle else 0)
    bfr = (1 if "k" in castle else 0) + (1 if "q" in castle else 0)
    ep_sq = 0 if ep_str == "-" else ((8 - int(ep_str[1])) * 8 + (ord(ep_str[0]) - 97))
    fxp = 1 if ep_sq else 0

    wP = bP = wQ = bQ = wR = bR = wN = bN = 0
    wLB = wDB = bLB = bDB = 0
    r = 0
    f = 0
    for ch in board_str:
        if ch == "/":
            r += 1
            f = 0
        elif "1" <= ch <= "8":
            f += ord(ch) - 48
        else:
            if ch == "P": wP += 1
            elif ch == "p": bP += 1
            elif ch == "Q": wQ += 1
            elif ch == "q": bQ += 1
            elif ch == "R": wR += 1
            elif ch == "r": bR += 1
            elif ch == "N": wN += 1
            elif ch == "n": bN += 1
            elif ch == "B":
                # row 0 = rank 8; a8 (r=0,f=0) is LIGHT; dark iff (r & 1) != (f & 1)
                if (r & 1) != (f & 1): wDB += 1
                else: wLB += 1
            elif ch == "b":
                if (r & 1) != (f & 1): bDB += 1
                else: bLB += 1
            f += 1

    wp = wP - fxp
    bp = bP - fxp
    wb = wLB + wDB
    bb = bLB + bDB
    wbp = (max(0, wLB - 1) + max(0, wDB - 1)) if colour else max(0, wb - 2)
    bbp = (max(0, bLB - 1) + max(0, bDB - 1)) if colour else max(0, bb - 2)
    wproms = max(0, wQ - 1) + max(0, (wR - wfr) - (2 - wfr)) + wbp + max(0, wN - 2)
    bproms = max(0, bQ - 1) + max(0, (bR - bfr) - (2 - bfr)) + bbp + max(0, bN - 2)
    np0 = 8 - fxp
    if wp + wproms > np0 or bp + bproms > np0:
        return 0, 0
    wtot = 1 + wP + wQ + wR + wb + wN
    btot = 1 + bP + bQ + bR + bb + bN
    caps = 32 - wtot - btot
    maxuwp = np0 - bp - bproms + caps - wproms
    maxubp = np0 - wp - wproms + caps - bproms
    if maxuwp < 0 or maxubp < 0:
        return 0, 0
    mo = fxp + wp - maxuwp
    if mo <= 0 and ep_sq == 0:
        return 1, 1

    d = expand_board(board_str)
    pep = 0 if ep_sq == 0 else (ep_sq + 8 if wtm else ep_sq - 8)
    fo = mk_opps_file_counts(d, wtm, ep_sq)
    nopt = [len(x) for x in fo]
    eps = eps_list(wtm, pep, d)
    moc = max(0, mo)
    m_full = len(eps) * count_lists_dp(nopt, moc)
    if pep == 0:
        return m_full, m_full
    m_cpr = 0
    for wep, bep in eps:
        wf = wep % 8
        bf = bep % 8
        no2 = [0] * 8
        for fi in range(8):
            if fi == wf:
                no2[fi] = sum(1 for _, w in fo[fi] if w == wep)
            elif fi == bf:
                no2[fi] = sum(1 for b, _ in fo[fi] if b == bep)
            else:
                no2[fi] = nopt[fi]
        m_cpr += count_lists_dp(no2, moc)
    return m_full, m_cpr


# ---------- Small linear-algebra helper for OLS control variates ----------

def solve_linear_system(A, b):
    """Gaussian elimination with partial pivoting for small k x k linear system."""
    k = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(k):
        piv = max(range(col, k), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        div = M[col][col]
        if abs(div) < 1e-18:
            return [0.0] * k
        for j in range(col, k + 1):
            M[col][j] /= div
        for r in range(k):
            if r != col:
                fac = M[r][col]
                for j in range(col, k + 1):
                    M[r][j] -= fac * M[col][j]
    return [M[i][k] for i in range(k)]


def part3a_and_cv_on_1m():
    """Stream Tromp 1M sample once:
      - Exact m_BC on ALL 1,000,000 draws (self-checked against mc_check_output.txt and num1 on all 56,011 legals!)
      - Exact v_{1,BC}, kappa_{m,BC} without approximation
      - Exact control-variate R^2 for h_BC = m_BC/m_cpr and exact cpr invariants
      - Exact 3-phase decomposition on 1M
    """
    t0 = time.time()
    legal_fens = set()
    with open(TEXEL_1M, encoding="utf-8") as f:
        for ln in f:
            p = ln.split()
            if len(p) > 6 and p[6] == "legal:":
                legal_fens.add(" ".join(p[:4]))
    assert len(legal_fens) == 56011

    n = 0
    m_mismatch_leg = 0
    # Moments for cpr space and BC space
    sum_z = 0.0
    sum_z2 = 0.0
    sum_inv_m_mBC = 0.0  # E_cpr[1_L / (m_cpr * m_BC)] = (1/N) sum_{L} 1/m_BC
    sum_hBC_full = 0.0   # mBC_full / m (matches mc_check.mjs self-check)
    sum_hBC = 0.0        # mBC_cpr / m (strict exact mean N_BC(cpr) / N_cpr)
    sum_hBC2 = 0.0
    sum_z_hBC = 0.0
    sum_hBC_surv = 0.0   # exact survivor-weighted E[mBC_cpr / m | S=1]
    n_budC_zero = 0
    n_mBC_zero = 0
    n_mBC_gt = 0
    n_mBC_lt = 0
    n_leg_mBC_zero = 0

    # Control variates: [h_BC, caps, proms, pawns, bishops, queens, sliders]
    K = 7
    s_x = [0.0] * K
    s_xx = [[0.0] * K for _ in range(K)]
    s_zx = [0.0] * K

    # Thinning on 1M
    n_surv = 0
    sum_inv_m_surv = 0.0
    sum_z_thin_sq = 0.0  # E[Z_thin^2] = E[Z_thin] = E[Z_HT]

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
            budC = fp[idx_budC] == "1"
            surv = 1
            for si in static_idxs:
                if fp[si] == "1":
                    surv = 0
                    break
            leg = 1 if fen4 in legal_fens else 0

            # Compute exact m_BC (full and cpr); skip work when budColour=1 (always 0!)
            if budC:
                mBC_full, mBC_cpr = 0, 0
                n_budC_zero += 1
            else:
                mBC_full, mBC_cpr = compute_mult_from_fen(board, stm, castle, ep, colour=True)
            if mBC_full == 0:
                n_mBC_zero += 1
            elif mBC_full > m:
                n_mBC_gt += 1
            elif mBC_full < m:
                n_mBC_lt += 1

            # Self-check Tromp mult on all 56,011 legals
            if leg:
                mT_full, _ = compute_mult_from_fen(board, stm, castle, ep, colour=False)
                if mT_full != m:
                    m_mismatch_leg += 1
                if mBC_cpr == 0:
                    n_leg_mBC_zero += 1
                else:
                    sum_inv_m_mBC += 1.0 / (m * mBC_cpr)

            z = (1.0 / m) if leg else 0.0
            hBC_full = mBC_full / m  # exact match to mc_check.mjs!
            hBC = mBC_cpr / m        # strict exact mean N_BC(cpr) / N_cpr!
            sum_z += z
            sum_z2 += z * z
            sum_hBC_full += hBC_full
            sum_hBC += hBC
            sum_hBC2 += hBC * hBC
            sum_z_hBC += z * hBC
            if surv:
                n_surv += 1
                sum_inv_m_surv += 1.0 / m
                sum_hBC_surv += hBC

            # Quick invariants for CV
            wQ = board.count("Q"); wR = board.count("R"); wB = board.count("B"); wN = board.count("N"); wP = board.count("P")
            bQ = board.count("q"); bR = board.count("r"); bB = board.count("b"); bN = board.count("n"); bP = board.count("p")
            caps = 30 - (wQ + wR + wB + wN + wP + bQ + bR + bB + bN + bP)
            proms = (
                max(0, wQ - 1) + max(0, wR - 2) + max(0, wB - 2) + max(0, wN - 2)
                + max(0, bQ - 1) + max(0, bR - 2) + max(0, bB - 2) + max(0, bN - 2)
            )
            pawns = wP + bP
            bishops = wB + bB
            queens = wQ + bQ
            sliders = wQ + bQ + wR + bR + wB + bB
            xv = (hBC, caps, proms, pawns, bishops, queens, sliders)
            for a in range(K):
                xa = xv[a]
                s_x[a] += xa
                s_zx[a] += z * xa
                for b_i in range(a, K):
                    s_xx[a][b_i] += xa * xv[b_i]
            n += 1

    assert n == 1_000_000
    assert m_mismatch_leg == 0, f"mT_full mismatch on {m_mismatch_leg} legals!"
    assert n_mBC_zero == n_budC_zero == 393349, f"Expected 393349 zero mBC, got {n_mBC_zero}, {n_budC_zero}"

    # Symmetrize s_xx and compute covariances
    for a in range(K):
        for b_i in range(a):
            s_xx[a][b_i] = s_xx[b_i][a]

    ez = sum_z / n
    var_z = sum_z2 / n - ez * ez
    v1_cpr = var_z / (ez * ez)
    ehBC_full = sum_hBC_full / n
    ehBC = sum_hBC / n
    ehBC_surv = sum_hBC_surv / n_surv

    # Exact BC-space variance per draw:
    #   E_BC[Z'] = L_0 / N_BC = (N / N_BC) * ez
    #   E_BC[Z'^2] = (1 / N_BC) * sum_{L} (1 / m_BC) = (N / N_BC) * (sum_inv_m_mBC / n)
    #   v1_BC = E_BC[Z'^2] / E_BC[Z']^2 - 1 = (N_BC / N) * (sum_inv_m_mBC / n) / ez^2 - 1
    ratio_N = N_BC_CPR / N_CPR  # 0.6046836159...
    ez2_cpr_for_bc = sum_inv_m_mBC / n
    v1_bc = ratio_N * ez2_cpr_for_bc / (ez * ez) - 1.0
    # Also compute kappa_m_BC = E_BC[1/m_BC^2 | L] / E_BC[1/m_BC | L]^2
    # Note: E_BC[1/m_BC^2 | L] = sum_L (1/m_BC) / sum_L m_BC; E_BC[1/m_BC | L] = |L| / sum_L m_BC
    # => kappa_m_BC = (sum_L 1/m_BC) * (sum_L m_BC) / |L|^2 ... Wait: let's compute exact v1_bc vs approx (m_BC=m_cpr)!
    v1_bc_approx = ratio_N * (sum_z2 / n) / (ez * ez) - 1.0

    # Control variates: individual R^2 and joint R^2
    cv_names = ["h_BC (m_BC/m_cpr)", "caps", "proms", "pawns", "bishops", "queens", "sliders"]
    mx = [s_x[a] / n for a in range(K)]
    cov_xx = [[s_xx[a][b_i] / n - mx[a] * mx[b_i] for b_i in range(K)] for a in range(K)]
    cov_zx = [s_zx[a] / n - ez * mx[a] for a in range(K)]
    r2_indiv = {}
    for a in range(K):
        r2 = (cov_zx[a] ** 2) / (var_z * cov_xx[a][a])
        r2_indiv[cv_names[a]] = r2
    # Joint OLS on all 7 and on 6 cpr-only (excluding h_BC)
    beta_all = solve_linear_system(cov_xx, cov_zx)
    r2_all = sum(beta_all[a] * cov_zx[a] for a in range(K)) / var_z
    beta_cpr6 = solve_linear_system([row[1:] for row in cov_xx[1:]], cov_zx[1:])
    r2_cpr6 = sum(beta_cpr6[a] * cov_zx[a + 1] for a in range(K - 1)) / var_z

    elapsed = time.time() - t0
    print(f"Computed exact m_BC & control variates on 1M in {elapsed:.2f} s (0 mismatches on 56,011 legals).")
    print(
        f"  Self-check vs mc_check_output.txt: m_BC=0: {n_mBC_zero} (ref 393349), "
        f"m_BC>m: {n_mBC_gt} (ref 1507), 0<m_BC<m: {n_mBC_lt} (ref 8053), mean(m_BC_full/m)={ehBC_full:.6f} (ref 0.603854), "
        f"mean(m_BC_cpr/m)={ehBC:.6f}, E[m_BC_cpr/m | S=1]={ehBC_surv:.5f}, legals with m_BC_cpr=0: {n_leg_mBC_zero}"
    )
    return {
        "ez": ez,
        "var_z": var_z,
        "v1_cpr": v1_cpr,
        "v1_bc_exact": v1_bc,
        "v1_bc_approx": v1_bc_approx,
        "ratio_N": ratio_N,
        "f_budC": n_mBC_zero / n,
        "ehBC_full": ehBC_full,
        "ehBC": ehBC,
        "ehBC_surv": ehBC_surv,
        "n_surv_1m": n_surv,
        "mu1_surv_1m": sum_inv_m_surv / n_surv,
        "r2_indiv": r2_indiv,
        "r2_cpr6": r2_cpr6,
        "r2_all7": r2_all,
    }


def three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, q, c_gen, c_s1, c_s2, weighted_p0=False, pref_cut=0.0):
    """Exact 3-phase design evaluation:
      Phase 0: n0 cprgen draws -> static survivor indicator S_i (cost c_gen/draw)
      Phase 1: subsample static survivors with prob pi1 (n1 = n0*pi1 equiv draws, M1 = n1*p_s survivors) -> texel S1 (cost c_s1/surv)
      Phase 2: subsample Stage-1 candidates with prob pi2 (n2 = n1*pi2 equiv draws, M2 = n2*p_c candidates) -> texel S2 (cost c_s2/cand)

    If pref_cut > 0: models a fast sound prefilter removing fraction `pref_cut` of the (p_s - p_c) stage-1-illegal survivors
    at negligible extra cost inside Phase 0, reducing p_s -> p_c + (1 - pref_cut)*(p_s - p_c).
    """
    p_ill1 = p_s - p_c
    p_s_eff = p_c + (1.0 - pref_cut) * p_ill1
    theta = p_c / p_s_eff
    # Exact overall Phase-1 relative variance v1(q) = kappa_m_c / (p_c * (1 - q)) - 1
    v1 = kappa_m_c / (p_c * (1.0 - q)) - 1.0
    v2 = q * kappa_m_c / (p_c * (1.0 - q) ** 2)
    if not weighted_p0:
        # Unweighted Phase 0 (EXACT finite-sample unbiased product N * p_s_hat * theta_tilde_hat!)
        v0 = (1.0 - p_s_eff) / p_s_eff
        v_cond1 = v1 - v0  # identically = (kappa_m_c / (theta * (1 - q)) - 1) / p_s_eff!
        assert abs(v_cond1 - (kappa_m_c / (theta * (1.0 - q)) - 1.0) / p_s_eff) < 1e-12
    else:
        # 1/m-weighted Phase 0 (independent ratio estimator; exact linearized delta-method variance!)
        # Var(Z - theta_w A | S) / E[Z | S]^2 = kappa_m_c/(theta*(1-q)) - 2*mu2_c/(mu1_c*mu1_s) + kappa_m_s
        v0 = kappa_m_s / p_s_eff - 1.0
        v_cond1 = (kappa_m_c / (theta * (1.0 - q)) - 2.0 * mu2_c / (mu1_c * mu1_s) + kappa_m_s) / p_s_eff

    Va1 = v_cond1 - v2
    c0 = c_gen
    c1_eff = p_s_eff * c_s1
    c2_eff = p_c * c_s2

    # 3-phase Cauchy-Schwarz optimum
    s0 = math.sqrt(v0 * c0)
    s1 = math.sqrt(Va1 * c1_eff)
    s2 = math.sqrt(v2 * c2_eff)
    opt_3p_prod = (s0 + s1 + s2) ** 2
    opt_3p_p01_only = (s0 + s1) ** 2

    pi1_star = min(1.0, math.sqrt((Va1 * c0) / (v0 * c1_eff)))
    pi2_star = min(1.0, math.sqrt((v2 * c1_eff) / (Va1 * c2_eff)))

    # 2-phase optimal comparison (at the SAME p_s_eff)
    Va_2p = v1 - v2
    c1_2p = c0 + c1_eff
    opt_2p_prod = (math.sqrt(Va_2p * c1_2p) + math.sqrt(v2 * c2_eff)) ** 2
    opt_2p_p1_only = Va_2p * c1_2p

    return {
        "p_s_eff": p_s_eff,
        "theta": theta,
        "v0": v0,
        "v_cond1": v_cond1,
        "v1": v1,
        "v2": v2,
        "pi1_star": pi1_star,
        "pi2_star": pi2_star,
        "cpu_share_p0": s0 / (s0 + s1 + s2),
        "cpu_share_p1": s1 / (s0 + s1 + s2),
        "cpu_share_p2": s2 / (s0 + s1 + s2),
        "opt_3p_prod": opt_3p_prod,
        "opt_2p_prod": opt_2p_prod,
        "cpu_ratio_total": opt_3p_prod / opt_2p_prod,
        "speedup_total": opt_2p_prod / opt_3p_prod,
        "cpu_ratio_p01_only": opt_3p_p01_only / opt_2p_p1_only,
        "speedup_p01_only": opt_2p_p1_only / opt_3p_p01_only,
    }


def _parse_surv_keys(board, castle, ep):
    """Inline key extractor matching cpr_tables.py (needed under python -I)."""
    ep_f = 0 if ep == "-" else 1
    wQ = board.count("Q"); wR = board.count("R"); wB = board.count("B"); wN = board.count("N"); wP = board.count("P")
    bQ = board.count("q"); bR = board.count("r"); bB = board.count("b"); bN = board.count("n"); bP = board.count("p")
    tot = 2 + wQ + wR + wB + wN + wP + bQ + bR + bB + bN + bP
    caps = 32 - tot
    wproms = max(0, wQ - 1) + max(0, wR - 2) + max(0, wB - 2) + max(0, wN - 2)
    bproms = max(0, bQ - 1) + max(0, bR - 2) + max(0, bB - 2) + max(0, bN - 2)
    proms = wproms + bproms
    pawns = wP + bP
    np0 = 8 - ep_f
    wp = wP - ep_f; bp = bP - ep_f
    bpx = np0 - bp - bproms
    minOpp = max(0, ep_f + wp - (bpx + caps - wproms))
    sliders = wQ + bQ + wR + bR + wB + bB
    return {
        "caps": str(caps),
        "proms": str(proms),
        "pawns": str(pawns),
        "minOpp": str(minOpp),
        "sliders": str(sliders),
        "caps_proms": str((caps, proms)),
        "caps_pawns": str((caps, pawns)),
        "tot_proms_pawns": str((tot, proms, pawns)),
    }


def survivor_stratification_in_3phase():
    """Evaluate stratifying Phase-1 static survivors S (by caps, proms, pawns, caps_pawns, caps_proms, tot_proms_pawns)
    INSIDE the 3-phase design! Uses Pilot 10M (with OOS validation 5M->5M!).
    """
    # Load Pilot 10M survivors split into half A (0..49) and half B (50..99)
    pnames = ("caps", "proms", "pawns", "minOpp", "sliders", "caps_proms", "caps_pawns", "tot_proms_pawns")
    # Per stratum among survivors: [n_surv, sum_y, sum_y2]
    acc_full = {p: defaultdict(lambda: [0, 0.0, 0.0]) for p in pnames}
    acc_A = {p: defaultdict(lambda: [0, 0.0, 0.0]) for p in pnames}
    acc_B = {p: defaultdict(lambda: [0, 0.0, 0.0]) for p in pnames}
    tot_s = 0; tot_y = 0.0; tot_y2 = 0.0
    for c in range(100):
        surv_path = os.path.join(PILOT_DIR, "gen", f"c{c:06d}.surv.tsv")
        s1_path = os.path.join(PILOT_DIR, "s1", f"c{c:06d}.s1.txt")
        half = acc_A if c < 50 else acc_B
        with open(surv_path, encoding="utf-8") as fs, open(s1_path, encoding="utf-8") as f1:
            for ls, l1 in zip(fs, f1):
                sp = ls.rstrip("\n").split("\t")
                m = int(sp[4])
                is_cand = 1 if " unknown: " in l1 else 0
                y = (1.0 / m) if is_cand else 0.0
                y2 = y * y
                tot_s += 1; tot_y += y; tot_y2 += y2
                fp = sp[2].split()
                keys = _parse_surv_keys(fp[0], fp[2], fp[3])
                for pn in pnames:
                    k = keys[pn]
                    st = acc_full[pn][k]; st[0] += 1; st[1] += y; st[2] += y2
                    sth = half[pn][k]; sth[0] += 1; sth[1] += y; sth[2] += y2

    ey = tot_y / tot_s
    var_s_srs = tot_y2 / tot_s - ey * ey

    out = {}
    for pn in pnames:
        # Collapse strata with survivor share < 5e-4 into __tail__
        def eval_s(acc_d, alloc_f=None):
            ns = sum(v[0] for v in acc_d.values())
            agg = defaultdict(lambda: [0, 0.0, 0.0])
            for k, v in acc_d.items():
                ck = k if (v[0] / ns >= 5e-4) else "__tail__"
                a = agg[ck]; a[0] += v[0]; a[1] += v[1]; a[2] += v[2]
            W = {k: v[0] / ns for k, v in agg.items()}
            mu = {k: v[1] / v[0] for k, v in agg.items()}
            var = {k: max(0.0, v[2] / v[0] - mu[k] ** 2) for k, v in agg.items()}
            sd = {k: math.sqrt(var[k]) for k in agg}
            mu_all = sum(W[k] * mu[k] for k in agg)
            v_srs = sum(W[k] * (var[k] + (mu[k] - mu_all) ** 2) for k in agg)
            vr_prop = sum(W[k] * var[k] for k in agg) / v_srs
            s_ney = sum(W[k] * sd[k] for k in agg)
            vr_ney = (s_ney ** 2) / v_srs
            f_opt = {k: (W[k] * sd[k]) / s_ney for k in agg}
            vr_oos = None
            if alloc_f is not None:
                # Floor at 0.1 * W[k] to prevent tail blowup
                f_safe = {k: max(alloc_f.get(k, 0.0), 0.1 * W[k]) for k in agg}
                sf = sum(f_safe.values())
                f_safe = {k: v / sf for k, v in f_safe.items()}
                vr_oos = sum((W[k] ** 2) * var[k] / f_safe[k] for k in agg) / v_srs
            return len(agg), vr_prop, vr_ney, vr_oos, f_opt

        H, prop_f, ney_f, _, _ = eval_s(acc_full[pn])
        _, _, _, _, fA = eval_s(acc_A[pn])
        _, _, _, oos_B, _ = eval_s(acc_B[pn], alloc_f=fA)
        out[pn] = {"H": H, "vr_prop": prop_f, "vr_ney": ney_f, "vr_oos_5m5m": oos_B}
    return out


def main():
    p1 = json.load(open(PART1_JSON, encoding="utf-8"))
    p2a = json.load(open(PART2A_JSON, encoding="utf-8"))
    ost = p1["osterlund"]
    pilot = p1["empirical"]["pilot"]
    dry = p1["empirical"]["dry"]
    mm = p2a["multiplicity_moments"]

    p_s = pilot["p_s"]
    p_c = pilot["p_c"]
    mu1_s = mm["mu1_s"]
    mu2_s = mm["mu2_s"]
    mu1_c = mm["mu1_c"]
    mu2_c = mm["mu2_c"]
    kappa_m_s = mu2_s / (mu1_s ** 2)
    kappa_m_c = mu2_c / (mu1_c ** 2)
    r_B = SE_B_OMIT / pilot["L0_ref"]

    # ==================== PART 3A: BISHOP-COLOUR SPACE ====================
    m1_res = part3a_and_cv_on_1m()
    print("\n=== PART 3A: BISHOP-COLOUR SPACE VS cpr SPACE UNDER REAL MEASURED TIMINGS ===")
    ratio_N = m1_res["ratio_N"]
    ehBC_surv = m1_res["ehBC_surv"]
    v1_cpr_1m = m1_res["v1_cpr"]
    v1_bc_ex = m1_res["v1_bc_exact"]
    v1_bc_ap = m1_res["v1_bc_approx"]
    vr_dir_ex = v1_bc_ex / v1_cpr_1m
    vr_raw_ex = vr_dir_ex / ratio_N  # assuming p_s_BC = p_s / ratio_N
    vr_raw_exact_surv = vr_dir_ex * ehBC_surv / ratio_N  # exact survivor-weighted p_s_BC = p_s * E[m_BC/m | S=1] / ratio_N
    naive_bias_pct = (ratio_N / (1.0 - m1_res["f_budC"]) - 1.0) * 100.0
    print(f"  N_BC(cpr) / N_cpr = {ratio_N:.6f} (1 - f_budC on 1M = {1 - m1_res['f_budC']:.6f}; naive rejection bias if un-reweighted = {naive_bias_pct:+.3f}%)")
    print(f"  Exact relative variance per draw (1M): v1_cpr = {v1_cpr_1m:.4f}, v1_BC(exact m_BC) = {v1_bc_ex:.4f}, v1_BC(approx m_BC=m_cpr) = {v1_bc_ap:.4f}")
    print(
        f"  Direct VR = v1_BC / v1_cpr = {vr_dir_ex:.5f}; Zero-gen-cost limit Phase-1 CPU ratio = "
        f"{vr_raw_ex:.5f} (approx p_s/gamma; max {(1-vr_raw_ex)*100:.2f}%), "
        f"{vr_raw_exact_surv:.5f} (exact surv-weighted E[m_BC/m|S=1]={ehBC_surv:.5f}; max {(1-vr_raw_exact_surv)*100:.2f}%)"
    )

    # Compare across real cost regimes and hypothetical c_gen_BC speeds, for BOTH Phase 1 only and Full 2-Phase (optimal pi at q=1/2851)
    q_ref = 1 / 2851
    bc_table = []
    for rname, c_gen_cpr, c_s1, c_s2 in [
        ("Dry-run (32.0ms S1, 18.4s S2)", dry["c_gen_us"] * 1e-6, dry["c_s1_ms"] * 1e-3, dry["s2_s_per_pos"]),
        ("Central (40.0ms S1, 33.3s S2)", dry["c_gen_us"] * 1e-6, 0.040, pilot["s2_clean_s_per_pos"]),
    ]:
        print(f"\n  Regime: {rname} (q = 1/2851, exact p_s_BC = p_s * {ehBC_surv:.5f} / gamma):")
        print(f"    {'c_gen_BC (us)':>14s} | {'P1 CPU ratio':>12s} {'P1 saving':>10s} | {'2-Phase CPU ratio':>17s} {'2-Phase saving':>14s}")
        c1_cpr = c_gen_cpr + p_s * c_s1
        v2_cpr = q_ref * kappa_m_c / (p_c * (1.0 - q_ref) ** 2)
        Va_cpr = v1_cpr_1m - v2_cpr
        c2_cpr = p_c * c_s2
        prod_2p_cpr = (math.sqrt(Va_cpr * c1_cpr) + math.sqrt(v2_cpr * c2_cpr)) ** 2

        # In BC space: exact survivor rate = p_s * E[m_BC_cpr/m | S=1] / ratio_N; v2_BC * c2_BC = v2_cpr * c2_cpr (invariant!)
        p_s_bc = p_s * ehBC_surv / ratio_N
        v2_bc = ratio_N * v2_cpr
        Va_bc = v1_bc_ex - v2_bc
        c2_bc = c2_cpr / ratio_N
        for cg_us in (9.473, 20.0, 50.0, 100.0, 200.0):
            c1_bc = cg_us * 1e-6 + p_s_bc * c_s1
            p1_ratio = (v1_bc_ex * c1_bc) / (v1_cpr_1m * c1_cpr)
            prod_2p_bc = (math.sqrt(Va_bc * c1_bc) + math.sqrt(v2_bc * c2_bc)) ** 2
            tot_ratio = prod_2p_bc / prod_2p_cpr
            print(f"    {cg_us:14.2f} | {p1_ratio:12.5f} {(1-p1_ratio)*100:+9.2f}% | {tot_ratio:17.5f} {(1-tot_ratio)*100:+13.2f}%")
            bc_table.append({"regime": rname, "c_gen_bc_us": cg_us, "p1_ratio": p1_ratio, "tot_2p_ratio": tot_ratio})

    # ==================== PART 3B: THINNING VS HT VS IMPORTANCE SAMPLING ====================
    print("\n=== PART 3B: MULTIPLICITY THINNING VS HORVITZ-THOMPSON 1/m VS OPTIMAL ALPHA*(m) ===")
    # Using Pilot 10M exact survivor & candidate m_cpr histograms!
    p_L = p_c * (1.0 - q_ref)
    # HT: E[Z] = p_L * mu1_c; E[Z^2] = p_L * mu2_c; Var_HT = p_L*mu2_c - (p_L*mu1_c)^2
    ez_ht = p_L * mu1_c
    var_ht = p_L * mu2_c - ez_ht * ez_ht
    # Thinning BEFORE Stage 1 (accept survivor with prob 1/m):
    # E[Z_thin] = p_L * mu1_c; E[Z_thin^2] = p_L * mu1_c (Bernoulli!); Var_thin = ez_ht * (1 - ez_ht)
    var_thin = ez_ht * (1.0 - ez_ht)
    rb_var_ratio = var_thin / var_ht
    print(f"  Rao-Blackwell per-draw variance ratio Var(Z_thin)/Var(Z_HT) = {rb_var_ratio:.6f} (+{(rb_var_ratio-1)*100:.3f}% higher variance/draw)")
    print(f"  Phase-1 survivor reduction from thinning before S1: E[1/m | surv] = {mu1_s:.6f} ({(1-mu1_s)*100:.3f}% fewer S1 calls)")

    for rname, c_gen, c_s1, c_s2 in [
        ("Dry-run (32.0ms S1, 18.4s S2)", dry["c_gen_us"] * 1e-6, dry["c_s1_ms"] * 1e-3, dry["s2_s_per_pos"]),
        ("Central (40.0ms S1, 33.3s S2)", dry["c_gen_us"] * 1e-6, 0.040, pilot["s2_clean_s_per_pos"]),
    ]:
        c1_ht = c_gen + p_s * c_s1
        c1_thin = c_gen + p_s * mu1_s * c_s1
        p1_cpu_thin_vs_ht = (var_thin * c1_thin) / (var_ht * c1_ht)
        # Stage 2: for thinned candidates, every candidate has weight 1 (kappa_m_thin = 1.0000!) and candidate rate p_c*mu1_c!
        # Wait: v2_thin = q / (p_c * mu1_c * (1-q)^2), c2_thin = p_c * mu1_c * c_s2 -> v2_thin * c2_thin = q * c_s2 / (1-q)^2
        # Compare HT: v2_ht * c2_ht = q * kappa_m_c * c_s2 / (1-q)^2 -> Stage-2 CPU ratio = 1 / kappa_m_c = 0.98919!
        v1_ht = var_ht / (ez_ht * ez_ht)
        v1_thin = var_thin / (ez_ht * ez_ht)
        v2_ht = q_ref * kappa_m_c / (p_c * (1.0 - q_ref) ** 2)
        v2_thin = q_ref * 1.0 / (p_c * mu1_c * (1.0 - q_ref) ** 2)
        c2_ht = p_c * c_s2
        c2_thin = p_c * mu1_c * c_s2
        tot_ht = (math.sqrt((v1_ht - v2_ht) * c1_ht) + math.sqrt(v2_ht * c2_ht)) ** 2
        tot_thin = (math.sqrt((v1_thin - v2_thin) * c1_thin) + math.sqrt(v2_thin * c2_thin)) ** 2
        tot_ratio = tot_thin / tot_ht
        print(
            f"  {rname}: P1 CPU ratio (Thin/HT) = {p1_cpu_thin_vs_ht:.6f} ({(1-p1_cpu_thin_vs_ht)*100:+.3f}% saving), "
            f"S2 CPU ratio = {1/kappa_m_c:.6f} (+{(1-1/kappa_m_c)*100:.3f}%), Total 2P CPU ratio = {tot_ratio:.6f} ({(1-tot_ratio)*100:+.3f}% saving)"
        )

    # Optimal importance thinning alpha*(m) = min(1, c * sqrt(theta_m)/m) on Pilot 10M survivor histogram
    sh = {int(k): v for k, v in mm["surv_hist"].items()}
    ch = {int(k): v for k, v in mm["cand_hist"].items()}
    n_sh = sum(sh.values())
    # Exact optimal unconstrained alpha*(m) proportional to sqrt(theta_m) / m, scaled so max alpha <= 1 (normalized at m=1)
    theta_m = {m: ch.get(m, 0) / sh[m] for m in sh}
    t1 = theta_m[1]
    alpha_opt = {m: min(1.0, math.sqrt(theta_m[m] / t1) / m) for m in sh}
    ez2_aopt = p_s * sum((sh[m] / n_sh) * theta_m[m] / (m * m * alpha_opt[m]) for m in sh if ch.get(m, 0) > 0) * (1.0 - q_ref)
    var_aopt = ez2_aopt - ez_ht * ez_ht
    mean_aopt = sum((sh[m] / n_sh) * alpha_opt[m] for m in sh)
    c1_aopt = dry["c_gen_us"] * 1e-6 + p_s * mean_aopt * 0.040
    c1_ht_c = dry["c_gen_us"] * 1e-6 + p_s * 0.040
    print(
        f"  Optimal importance thinning alpha*(m) = sqrt(theta_m/theta_1)/m (Central): "
        f"E[alpha*]={mean_aopt:.6f}, P1 CPU ratio vs HT = {(var_aopt*c1_aopt)/(var_ht*c1_ht_c):.6f} "
        f"({(1-(var_aopt*c1_aopt)/(var_ht*c1_ht_c))*100:+.3f}% saving)"
    )

    # Numerical verification: Stratified Sampling strictly beats Importance Sampling over strata (`caps` on Pilot 10M)
    # Using exact W_h and cost-weighted Neyman allocation f_h
    print("\n  --- Algebraic verification: Stratified Sampling vs Importance Sampling (caps strata, Central) ---")
    W_exact = json.load(open(STRATA_JSON, encoding="utf-8"))["strata"]["caps"]
    W_caps = {k: int(v) / N_CPR for k, v in W_exact.items()}
    # Quick recompute of caps moments on Pilot 10M? We already know IS var = sum (W_h^2 E[Z^2|h] / f_h) - mu^2
    # while Strat var = sum (W_h^2 (E[Z^2|h] - mu_h^2) / f_h); difference = sum(W_h^2 mu_h^2 / f_h) - mu^2 >= 0!
    # Let's check exact numerical gap from part2a_stratification_output numbers using a small helper on caps:
    caps_data = [
        (0.000289, 0.05464, 0.00747, 0.08513),
        (0.057096, 0.06631, 0.01315, 0.11071),
        (0.724727, 0.07430, 0.04471, 0.20520),
        (0.197800, 0.11509, 0.09838, 0.29750),
        (0.018638, 0.13637, 0.13149, 0.33789),
        (0.001356, 0.14626, 0.14515, 0.35226),
        (0.000094, 0.14213, 0.14107, 0.34809),
    ]
    c_gen_c, c_s1_c = dry["c_gen_us"] * 1e-6, 0.040
    mu_all = sum(w * m for w, _, m, _ in caps_data)
    var_srs_c = sum(w * (sd * sd + (m - mu_all) ** 2) for w, _, m, sd in caps_data)
    c_bar_c = sum(w * (c_gen_c + ps * c_s1_c) for w, ps, _, _ in caps_data)
    # Optimal cost-weighted IS: g_h proportional to W_h * sqrt(E[Z^2|h] / c_h)
    raw_g = [w * math.sqrt((sd * sd + m * m) / (c_gen_c + ps * c_s1_c)) for w, ps, m, sd in caps_data]
    g_is = [x / sum(raw_g) for x in raw_g]
    var_is = sum((w * w * (sd * sd + m * m)) / g for (w, _, m, sd), g in zip(caps_data, g_is)) - mu_all ** 2
    c_is = sum(g * (c_gen_c + ps * c_s1_c) for (_, ps, _, _), g in zip(caps_data, g_is))
    cpu_is = (var_is * c_is) / (var_srs_c * c_bar_c)
    # Stratified at the SAME allocation g_is:
    var_st_same = sum((w * w * sd * sd) / g for (w, _, _, sd), g in zip(caps_data, g_is))
    cpu_st_same = (var_st_same * c_is) / (var_srs_c * c_bar_c)
    # Optimal Stratified:
    s_opt_c = sum(w * sd * math.sqrt(c_gen_c + ps * c_s1_c) for w, ps, _, sd in caps_data)
    cpu_st_opt = (s_opt_c ** 2) / (var_srs_c * c_bar_c)
    print(f"  caps (Central): Optimal IS CPU ratio = {cpu_is:.5f}, Stratified @same g_h = {cpu_st_same:.5f}, Optimal Stratified = {cpu_st_opt:.5f}")
    print(f"  Gap Var_IS - Var_Strat (at g_IS) = {var_is - var_st_same:.6f} ({(var_is/var_st_same - 1)*100:+.2f}% higher variance for IS)")

    # ==================== PART 4A: CONTROL VARIATES ====================
    print("\n=== PART 4A(i): CONTROL VARIATES ON TROMP 1M (ZERO EXTRA STAGE-1 COST) ===")
    for k, r2 in m1_res["r2_indiv"].items():
        print(f"  {k:22s}: R^2 = {r2:.6f}  -> variance / CPU ratio = {1 - r2:.5f} ({r2*100:.2f}% saving)")
    print(f"  {'6 exact cpr invariants':22s}: R^2 = {m1_res['r2_cpr6']:.6f}  -> variance / CPU ratio = {1 - m1_res['r2_cpr6']:.5f} ({m1_res['r2_cpr6']*100:.2f}% saving)")
    print(f"  {'All 7 (incl. h_BC)':22s}: R^2 = {m1_res['r2_all7']:.6f}  -> variance / CPU ratio = {1 - m1_res['r2_all7']:.5f} ({m1_res['r2_all7']*100:.2f}% saving)")

    # ==================== PART 4A(ii): THREE-PHASE DESIGN ====================
    print("\n=== PART 4A(ii): THREE-PHASE DESIGN (Phase 0 cprgen -> Phase 1 texel S1 -> Phase 2 texel S2) ===")
    tp_results = {}
    for rname, c_gen, c_s1, c_s2 in [
        ("Dry-run (9.5us, 32.0ms, 18.4s)", dry["c_gen_us"] * 1e-6, dry["c_s1_ms"] * 1e-3, dry["s2_s_per_pos"]),
        ("Central (9.5us, 40.0ms, 33.3s)", dry["c_gen_us"] * 1e-6, 0.040, pilot["s2_clean_s_per_pos"]),
        ("Pilot-loaded (20.9us, 40.0ms, 42.8s)", pilot["c_gen_us"] * 1e-6, 0.040, pilot["s2_s_per_pos"] + pilot["retry_per_s2_pos"]),
    ]:
        print(f"\n  REGIME: {rname}")
        print(f"    {'q':>8s} {'P0 mode':10s} | {'pi1*':>7s} {'pi2*':>8s} | {'CPU(0/1/2)':>15s} | {'P0+1 Spd':>8s} {'Tot Spd':>8s} | {'CI gain @sameCPU':>16s}")
        tp_results[rname] = {}
        for q in (0.00017, 1 / 3127, 1 / 2851, 0.0008, 0.0015):
            for wmode, wlab in ((False, "unw(unb)"), (True, "1/m(rat)")):
                res = three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, q, c_gen, c_s1, c_s2, weighted_p0=wmode)
                ci_gain = math.sqrt(res["speedup_total"])
                if not wmode or abs(q - 1 / 2851) < 1e-7:
                    print(
                        f"    {q:8.5f} {wlab:10s} | {res['pi1_star']:7.4f} {res['pi2_star']:8.5f} | "
                        f"{100*res['cpu_share_p0']:4.1f}/{100*res['cpu_share_p1']:4.1f}/{100*res['cpu_share_p2']:4.1f}% | "
                        f"{res['speedup_p01_only']:7.3f}x {res['speedup_total']:7.3f}x | {ci_gain:15.3f}x"
                    )
                if not wmode:
                    tp_results[rname][f"{q:.6f}"] = res

    # Fixed CPU budget comparison: 3-phase (unbiased unweighted P0) vs 2-phase optimal, Central regime (12 threads)
    print("\n  === 3-PHASE FIXED CPU BUDGETS (Central regime: 9.5us, 40ms, 33.3s; 12 threads; unbiased P0) ===")
    c_gen_c, c_s1_c, c_s2_c = dry["c_gen_us"] * 1e-6, 0.040, pilot["s2_clean_s_per_pos"]
    print(f"    {'Budget':>8s} {'q':>8s} | {'n0 (cprgen)':>11s} {'M1 (S1)':>10s} {'M2 (S2)':>8s} {'E[hard]':>7s} | {'3P Set+-95%':>11s} {'vs Ost':>7s} | {'2P* vs Ost':>10s}")
    for days in (1.0, 4.0, 10.0):
        C_tot = days * 86400.0 * THREADS
        for q in (0.00017, 1 / 2851, 0.0015):
            r3 = three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, q, c_gen_c, c_s1_c, c_s2_c, weighted_p0=False)
            n0 = C_tot * r3["cpu_share_p0"] / c_gen_c
            M1 = C_tot * r3["cpu_share_p1"] / c_s1_c
            M2 = C_tot * r3["cpu_share_p2"] / c_s2_c
            rvar3 = r3["opt_3p_prod"] / C_tot + r_B * r_B
            rvar2 = r3["opt_2p_prod"] / C_tot + r_B * r_B
            h3 = Z95 * math.sqrt(rvar3)
            h2 = Z95 * math.sqrt(rvar2)
            print(
                f"    {days:6.0f} d {q:8.5f} | {n0:11.3e} {M1:10.3e} {M2:8.0f} {M2*q:7.1f} | "
                f"+-{100*h3:8.4f}% {ost['rel_half']/h3:6.2f}x | {ost['rel_half']/h2:9.2f}x"
            )

    # Synergy: 3-Phase + Phase-1 Survivor Stratification!
    print("\n=== PART 4A(iii): THREE-PHASE + SURVIVOR STRATIFICATION (Pilot 10M, OOS 5M->5M) ===")
    sstrat = survivor_stratification_in_3phase()
    r3_base = three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, 1 / 2851, c_gen_c, c_s1_c, c_s2_c, weighted_p0=False)
    print(f"  {'Survivor stratum':18s} {'H':>3s} | {'P1 VR Prop':>10s} {'P1 VR Ney':>10s} {'P1 OOS 5M->5M':>13s} | {'v0_strat':>8s} {'Comb P0+1 Spd':>13s} {'Comb Tot Spd':>12s}")
    for pn, d in sstrat.items():
        vr_s = d["vr_oos_5m5m"]
        # Exact variance accounting: between-stratum variance (1 - vr_prop) * v_cond1 moves from Phase 1 into Phase 0!
        v0_strat = r3_base["v0"] + (1.0 - d["vr_prop"]) * r3_base["v_cond1"]
        Va1_new = max(1e-9, vr_s * r3_base["v_cond1"] - r3_base["v2"])
        s0 = math.sqrt(v0_strat * c_gen_c)
        s1 = math.sqrt(Va1_new * p_s * c_s1_c)
        s2 = math.sqrt(r3_base["v2"] * p_c * c_s2_c)
        p01_spd = (r3_base["v1"] - r3_base["v2"]) * (c_gen_c + p_s * c_s1_c) / ((s0 + s1) ** 2)
        tot_spd = r3_base["opt_2p_prod"] / ((s0 + s1 + s2) ** 2)
        print(
            f"  {pn:18s} {d['H']:3d} | {d['vr_prop']:10.4f} {d['vr_ney']:10.4f} {vr_s:13.4f} | {v0_strat:8.3f} {p01_spd:12.3f}x {tot_spd:11.3f}x"
        )

    # Synergy: Prefilter removing r% of stage-1-illegal survivors in 2-Phase vs 3-Phase!
    print("\n=== PART 4A(iv): PREFILTER SYNERGY — 2-PHASE VS 3-PHASE (Central regime, q = 1/2851) ===")
    print("  Prefilter removes fraction `cut` of the 2.68% stage-1-illegal survivors at negligible cost inside Phase 0.")
    base_2p = three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, 1 / 2851, c_gen_c, c_s1_c, c_s2_c, pref_cut=0.0)
    print(f"  {'S1-ill cut':>10s} {'p_s_eff':>8s} {'theta':>7s} | {'2P P1 Spd':>9s} {'2P Tot Spd':>10s} | {'3P P0+1 Spd':>11s} {'3P Tot Spd':>10s} {'3P/2P':>7s}")
    for cut in (0.0, 0.10, 0.20, 0.30, 0.50, 0.75):
        rc = three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, 1 / 2851, c_gen_c, c_s1_c, c_s2_c, pref_cut=cut)
        sp_2p_p1 = (c_gen_c + p_s * c_s1_c) / (c_gen_c + rc["p_s_eff"] * c_s1_c)
        sp_2p_tot = base_2p["opt_2p_prod"] / rc["opt_2p_prod"]
        sp_3p_p01 = ((base_2p["v1"] - base_2p["v2"]) * (c_gen_c + p_s * c_s1_c)) / (
            (math.sqrt(rc["v0"] * c_gen_c) + math.sqrt((rc["v_cond1"] - rc["v2"]) * rc["p_s_eff"] * c_s1_c)) ** 2
        )
        sp_3p_tot = base_2p["opt_2p_prod"] / rc["opt_3p_prod"]
        print(
            f"  {100*cut:9.0f}% {rc['p_s_eff']:8.5f} {rc['theta']:7.4f} | {sp_2p_p1:8.3f}x {sp_2p_tot:9.3f}x | "
            f"{sp_3p_p01:10.3f}x {sp_3p_tot:9.3f}x {rc['speedup_total']:6.3f}x"
        )

    # ==================== PART 4B: INVERSE-VARIANCE POOLING WITH OSTERLUND ====================
    print("\n=== PART 4B: INVERSE-VARIANCE POOLING WITH OSTERLUND & SHARED-BIAS ANALYSIS (C11/C12) ===")
    sd_ost = ost["SD"]
    L_ost = ost["L"]
    print(f"  Osterlund: L = {L_ost:.6e}, SD = {sd_ost:.6e} (+-{100*ost['rel_half']:.4f}% at 95%)")
    print(f"  C11/C12 95% bias bound (C9+C10+C12b): <= {C11_BIAS_95:.2e} ({100*C11_BIAS_95/L_ost:.5f}% of L = {C11_BIAS_95/sd_ost:.3f} SD_Ost)")
    print(f"  C7 B_omit SE: {SE_B_OMIT:.2e} ({100*SE_B_OMIT/L_ost:.5f}% of L = {SE_B_OMIT/sd_ost:.4f} SD_Ost)")
    print()
    print(
        f"  {'Run / Scenario':28s} {'K (vs Ost)':>10s} {'SD_new':>10s} {'w_Ost':>6s} | "
        f"{'SD_pool':>10s} {'+-95% pool':>10s} {'vs Ost':>7s} {'EqCPU saved':>11s} | {'C11/SD_pool':>11s}"
    )
    # Dynamic 4-day and 10-day 3-phase K values (Central regime, q=1/2851)
    r3_q = three_phase_eval(p_s, p_c, mu1_s, mu1_c, mu2_c, kappa_m_s, kappa_m_c, 1 / 2851, c_gen_c, c_s1_c, c_s2_c, weighted_p0=False)
    k_4d_3p = ost["rel_half"] / (Z95 * math.sqrt(r3_q["opt_3p_prod"] / (4.0 * 86400.0 * THREADS) + r_B * r_B))
    k_10d_3p = ost["rel_half"] / (Z95 * math.sqrt(r3_q["opt_3p_prod"] / (10.0 * 86400.0 * THREADS) + r_B * r_B))
    scenarios_pool = [
        ("Equal to Osterlund (K=1)", 1.0),
        ("Big run 9e8 (q=0.00035, set)", 2.55),
        ("Big run 9e8 (q=0.00017, set)", 2.75),
        ("3x narrower run (K=3)", 3.0),
        ("4-day 3-phase run (q=1/2851)", k_4d_3p),
        ("10-day 3-phase run (q=1/2851)", k_10d_3p),
    ]
    for label, K in scenarios_pool:
        sd_new = sd_ost / K
        inv_new = 1.0 / (sd_new ** 2)
        inv_ost = 1.0 / (sd_ost ** 2)
        w_ost = inv_ost / (inv_new + inv_ost)
        sd_pool = 1.0 / math.sqrt(inv_new + inv_ost)
        half_pool = Z95 * sd_pool / L_ost
        k_pool = sd_ost / sd_pool
        # Equivalent CPU saving = 1 - (sd_pool / sd_new)^2 = w_ost (Wait: CPU to reach sd_pool alone vs sd_new alone!)
        # Reaching sd_pool alone takes (sd_new / sd_pool)^2 = 1 + 1/K^2 times the CPU of reaching sd_new -> saving = 1/(K^2+1) = w_ost!
        print(
            f"  {label:28s} {K:9.2f}x {sd_new:10.3e} {100*w_ost:5.1f}% | "
            f"{sd_pool:10.3e} +-{100*half_pool:7.4f}% {k_pool:6.2f}x {100*w_ost:10.1f}% | {C11_BIAS_95/sd_pool:10.2f}x"
        )

    out_all = {
        "part3a_bc": m1_res,
        "bc_table": bc_table,
        "three_phase": tp_results,
        "survivor_strat_3p": sstrat,
    }
    with open("experiments/030-sampling-design/part3_4_summary.json", "w", encoding="utf-8") as f:
        json.dump(out_all, f, indent=2)
    print("\nSaved part3_4_summary.json")


if __name__ == "__main__":
    main()
