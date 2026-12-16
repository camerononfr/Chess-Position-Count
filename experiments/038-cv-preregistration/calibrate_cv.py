#!/usr/bin/env python3
"""Experiment 038: Feature Selection, Out-of-Sample Cross-Validation, Diagnostic Z-Scores,
and Coefficient Calibration for Pre-Registered Control Variates.

Uses ONLY:
  - exact_cpr_constants.json (exact integer cpr counts from 033/036 raw logs)
  - D:/tools/tmp/s3_cv/calib_1m.json (Tromp 1M: sortedRnd1mFENs + Texel.out.94903)
  - D:/tools/tmp/s3_cv/calib_pilot1e7.json + calib_pilot1e7_s2.tsv (pilot1e7 + settled #13 from 022)
Zero contact with big9e8! Pure Python stdlib (no third-party packages).
"""
import ctypes
import json
import math
import os
from fractions import Fraction

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR038 = os.path.join(ROOT, "experiments", "038-cv-preregistration")
SCRATCH = r"D:\tools\tmp\s3_cv"

N_CPR = 8726713169886222032347729969256422370854716254
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38
Z_95 = 1.959964
POS13_FEN4 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"
OSTERLUND_L, OSTERLUND_SE = 4.823692e44, 0.001974e44


# --- Pure-Python linear algebra helpers ---
def mat_vec(A, x):
    return [math.fsum(a * xi for a, xi in zip(row, x)) for row in A]


def mat_mul(A, B):
    m, k, n = len(A), len(B), len(B[0])
    Bt = [[B[r][c] for r in range(k)] for c in range(n)]
    return [[math.fsum(A[i][t] * Bt[j][t] for t in range(k)) for j in range(n)] for i in range(m)]


def mat_T(A):
    return [[A[r][c] for r in range(len(A))] for c in range(len(A[0]))]


def dot(x, y):
    return math.fsum(a * b for a, b in zip(x, y))


def solve_spd(A, b):
    """Gaussian elimination with partial pivoting (exact enough for small <= 18x18 systems)."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        d = M[i][i]
        if abs(d) < 1e-30:
            raise ValueError(f"Singular/near-singular matrix at pivot {i}: {d}")
        for j in range(i, n + 1):
            M[i][j] /= d
        for r in range(n):
            if r == i:
                continue
            f = M[r][i]
            if f != 0.0:
                for j in range(i, n + 1):
                    M[r][j] -= f * M[i][j]
    return [M[i][n] for i in range(n)]


def inv_mat(A):
    n = len(A)
    cols = [solve_spd(A, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def cond_frobenius(A):
    """Estimate spectral condition number via Jacobi eigenvalues of symmetric matrix A."""
    n = len(A)
    M = [list(row) for row in A]
    for _ in range(100 * n * n):
        p, q, mx = 0, 1 if n > 1 else 0, 0.0
        for i in range(n):
            for j in range(i + 1, n):
                if abs(M[i][j]) > mx:
                    mx = abs(M[i][j])
                    p, q = i, j
        if mx < 1e-15 or n == 1:
            break
        diff = M[q][q] - M[p][p]
        if abs(M[p][q]) < 1e-30:
            break
        theta = 0.5 * diff / M[p][q]
        t = (1.0 / (abs(theta) + math.sqrt(1.0 + theta * theta))) * (1.0 if theta >= 0 else -1.0)
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        tau = s / (1.0 + c)
        h = t * M[p][q]
        M[p][p] -= h
        M[q][q] += h
        M[p][q] = M[q][p] = 0.0
        for r in range(n):
            if r != p and r != q:
                rp, rq = M[r][p], M[r][q]
                M[r][p] = M[p][r] = rp - s * (rq + tau * rp)
                M[r][q] = M[q][r] = rq + s * (rp - tau * rq)
    eigs = sorted(M[i][i] for i in range(n))
    if eigs[0] <= 0:
        return float("inf"), eigs[0], eigs[-1]
    return eigs[-1] / eigs[0], eigs[0], eigs[-1]


def agg_chunks(chunks):
    nf = len(chunks[0]["sum_z"])
    n = sum(c["draws"] for c in chunks)
    sw = math.fsum(c["sum_w"] for c in chunks)
    sw2 = math.fsum(c["sum_w2"] for c in chunks)
    sz = [math.fsum(c["sum_z"][i] for c in chunks) for i in range(nf)]
    szw = [math.fsum(c["sum_zw"][i] for c in chunks) for i in range(nf)]
    szz = [[math.fsum(c["sum_zz"][i][j] for c in chunks) for j in range(nf)] for i in range(nf)]
    return {"n": n, "sw": sw, "sw2": sw2, "sz": sz, "szw": szw, "szz": szz}


def moments_from_agg(agg, defect_corr=None):
    """Compute exact sample mean, var_w, cov_zw, cov_zz.
    defect_corr: optional dict {'r1': sum(1/m)/pi, 'r2': sum(1/m^2)/pi, 'rz': [sum(z_i/m)/pi]}
    """
    n = agg["n"]
    nf = len(agg["sz"])
    sw = agg["sw"] - (defect_corr["r1"] if defect_corr else 0.0)
    sw2 = agg["sw2"] - (defect_corr["r2"] if defect_corr else 0.0)
    szw = [agg["szw"][i] - (defect_corr["rz"][i] if defect_corr else 0.0) for i in range(nf)]
    mw = sw / n
    mz = [x / n for x in agg["sz"]]
    scale = n / (n - 1)
    var_w = (sw2 / n - mw * mw) * scale
    cov_zw = [(szw[i] / n - mz[i] * mw) * scale for i in range(nf)]
    cov_zz = [[(agg["szz"][i][j] / n - mz[i] * mz[j]) * scale for j in range(nf)] for i in range(nf)]
    return {"n": n, "mw": mw, "mz": mz, "var_w": var_w, "cov_zw": cov_zw, "cov_zz": cov_zz}


def project_moments(mom, A, mu_basis):
    """Transform basis-18 moments through linear map Z_M = A @ Z_basis."""
    mz = mat_vec(A, mom["mz"])
    mu = mat_vec(A, mu_basis)
    cov_zw = mat_vec(A, mom["cov_zw"])
    cov_zz = mat_mul(mat_mul(A, mom["cov_zz"]), mat_T(A))
    return {
        "n": mom["n"], "mw": mom["mw"], "var_w": mom["var_w"],
        "mz": mz, "mu": mu, "cov_zw": cov_zw, "cov_zz": cov_zz,
    }


def eval_beta(pm, beta):
    """Evaluate R^2, VR, SE_ratio, and CV shift on projected moments pm using given beta."""
    cov_zw = pm["cov_zw"]
    cov_zz = pm["cov_zz"]
    var_w = pm["var_w"]
    v_cv = var_w - 2.0 * dot(beta, cov_zw) + dot(beta, mat_vec(cov_zz, beta))
    r2 = 1.0 - v_cv / var_w
    vr = var_w / v_cv
    se_ratio = math.sqrt(v_cv / var_w)
    diff = [pm["mz"][i] - pm["mu"][i] for i in range(len(beta))]
    adj = -N_CPR * dot(beta, diff)
    return {"r2": r2, "vr": vr, "se_ratio": se_ratio, "var_cv": v_cv, "adj": adj}


def build_models(names):
    idx = {name: i for i, name in enumerate(names)}
    nf = len(names)

    def vec(spec):
        v = [0.0] * nf
        for k, coef in spec.items():
            v[idx[k]] += coef
        return v

    # Named derived linear combinations of the 18 basis features
    F = {
        "Z_BC": vec({"Z_BC": 1}),
        "Z_adjK": vec({"Z_adjK": 1}),
        "Z_loc_all18": vec({"Z_loc_000": 1, "Z_loc_o17": 1}),
        "Z_loc_000": vec({"Z_loc_000": 1}),
        "Z_loc_o17": vec({"Z_loc_o17": 1}),
        "Z_S1_000": vec({"Z_S1_000": 1}),
        "Z_S2_000": vec({"Z_S2_000": 1}),
        "Z_S1_all18": vec({"Z_S1_000": 1, "Z_S1_o17": 1}),
        "Z_S2_all18": vec({"Z_S2_000": 1, "Z_S2_o17": 1}),
        "Z_S1_o17": vec({"Z_S1_o17": 1}),
        "Z_S2_o17": vec({"Z_S2_o17": 1}),
        "Z_o17_S1mS2": vec({"Z_S1_o17": 1, "Z_S2_o17": -1}),
        "Z_MB_U": vec({"Z_MB_U": 1}),
        "Z_MB_S1": vec({"Z_MB_S1": 1}),
        "Z_MB_S2": vec({"Z_MB_S2": 1}),
        "Z_MB_B2": vec({"Z_MB_U": 1, "Z_MB_S1": -1, "Z_MB_S2": 1}),
        "Z_MB_le3_B2": vec({"Z_MB_le3_B2": 1}),
        "Z_loc_ep": vec({"Z_loc_ep": 1}),
        "Z_B2_ep": vec({"Z_B2_ep": 1}),
        "Z_B2_pass_corner": vec({"Z_B2_pass_corner": 1}),
        "Z_B2_pass_edge": vec({"Z_B2_pass_edge": 1}),
        "Z_B2_pass_rank18": vec({"Z_B2_pass_rank18": 1}),
        "Z_B2_pass_inner": vec({"Z_B2_pass_inner": 1}),
        "Z_B2_comb_036": vec({
            "Z_loc_000": 1, "Z_S1_000": -1, "Z_S2_000": 1,
            "Z_loc_o17": 1, "Z_S1_o17": -1, "Z_S2_o17": 1,
            "Z_MB_U": -1, "Z_MB_S1": 1, "Z_MB_S2": -1,
        }),
        "Z_U_pass_000": vec({"Z_loc_000": 1, "Z_MB_U": -1}),
        "Z_S1_pass_000": vec({"Z_S1_000": 1, "Z_MB_S1": -1}),
        "Z_S2_pass_000": vec({"Z_S2_000": 1, "Z_MB_S2": -1}),
        "Z_B2_pass_000": vec({"Z_loc_000": 1, "Z_S1_000": -1, "Z_S2_000": 1, "Z_MB_U": -1, "Z_MB_S1": 1, "Z_MB_S2": -1}),
        "Z_B2_o17": vec({"Z_loc_o17": 1, "Z_S1_o17": -1, "Z_S2_o17": 1}),
        "Z_B2_c15": vec({"Z_loc_o17": 1, "Z_S1_o17": -1, "Z_S2_o17": 1, "Z_B2_ep": -1}),
    }

    model_specs = [
        ("M01_BC_1f", ["Z_BC"]),
        ("M02_adjK_1f", ["Z_adjK"]),
        ("M03_loc_1f", ["Z_loc_all18"]),
        ("M04_036comb_1f", ["Z_B2_comb_036"]),
        ("M05_033_3f", ["Z_loc_all18", "Z_S1_000", "Z_S2_000"]),
        ("M06_A2_3f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18"]),
        ("M07_036_4f", ["Z_loc_all18", "Z_S1_000", "Z_S2_000", "Z_MB_B2"]),
        ("M08_A2_MB_4f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18", "Z_MB_B2"]),
        ("M09_036_5f", ["Z_loc_all18", "Z_S1_000", "Z_S2_000", "Z_MB_B2", "Z_o17_S1mS2"]),
        ("M10_A2_MB_sep_6f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18", "Z_MB_U", "Z_MB_S1", "Z_MB_S2"]),
        ("M11_000_o17_MB_7f", ["Z_loc_000", "Z_S1_all18", "Z_S2_all18", "Z_loc_o17", "Z_MB_U", "Z_MB_S1", "Z_MB_S2"]),
        ("M12_000_o17_MB_9f", ["Z_loc_000", "Z_S1_000", "Z_S2_000", "Z_loc_o17", "Z_S1_o17", "Z_S2_o17", "Z_MB_U", "Z_MB_S1", "Z_MB_S2"]),
        ("M13_M10_plus_BC_adjK_8f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18", "Z_MB_U", "Z_MB_S1", "Z_MB_S2", "Z_BC", "Z_adjK"]),
        ("M14_M10_plus_MBle3_7f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18", "Z_MB_U", "Z_MB_S1", "Z_MB_S2", "Z_MB_le3_B2"]),
        ("M15_M11_plus_EP_9f", ["Z_loc_000", "Z_S1_all18", "Z_S2_all18", "Z_loc_o17", "Z_MB_U", "Z_MB_S1", "Z_MB_S2", "Z_loc_ep", "Z_B2_ep"]),
        ("M16_M10_plus_king4_10f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18", "Z_MB_U", "Z_MB_S1", "Z_MB_S2",
                                     "Z_B2_pass_corner", "Z_B2_pass_edge", "Z_B2_pass_rank18", "Z_B2_pass_inner"]),
        ("M17_M08_plus_king4_8f", ["Z_loc_all18", "Z_S1_all18", "Z_S2_all18", "Z_MB_B2",
                                    "Z_B2_pass_corner", "Z_B2_pass_edge", "Z_B2_pass_rank18", "Z_B2_pass_inner"]),
        ("M18_all18", list(names)),
        ("C1_B2p0_B2o17_2f", ["Z_B2_pass_000", "Z_B2_o17"]),
        ("C2_B2p0_c15_ep_3f", ["Z_B2_pass_000", "Z_B2_c15", "Z_B2_ep"]),
        ("C3_p0_3f_B2o17_4f", ["Z_U_pass_000", "Z_S1_pass_000", "Z_S2_pass_000", "Z_B2_o17"]),
        ("C4_p0_3f_c15_ep_5f", ["Z_U_pass_000", "Z_S1_pass_000", "Z_S2_pass_000", "Z_B2_c15", "Z_B2_ep"]),
        ("C5_p0_3f_o17_3f_6f", ["Z_U_pass_000", "Z_S1_pass_000", "Z_S2_pass_000", "Z_loc_o17", "Z_S1_o17", "Z_S2_o17"]),
    ]
    out = []
    for mname, flist in model_specs:
        A = [F[fn] if fn in F else vec({fn: 1}) for fn in flist]
        out.append((mname, flist, A))
    return out


def main():
    with open(os.path.join(DIR038, "exact_cpr_constants.json"), encoding="utf-8") as f:
        consts = json.load(f)
    with open(os.path.join(SCRATCH, "calib_1m.json"), encoding="utf-8") as f:
        d1m = json.load(f)
    with open(os.path.join(SCRATCH, "calib_pilot1e7.json"), encoding="utf-8") as f:
        dpil = json.load(f)

    names = [x["name"] for x in consts["basis_features"]]
    assert names == d1m["feature_names"] == dpil["feature_names"]
    mu_exact = [float(Fraction(int(x["numerator_int_str"]), N_CPR)) for x in consts["basis_features"]]

    # Parse pilot Stage-2 TSV to extract Pos #13 exact feature vector
    pos13_row = None
    with open(os.path.join(SCRATCH, "calib_pilot1e7_s2.tsv"), encoding="utf-8") as f:
        hdr = f.readline().strip().split("\t")
        assert hdr[5:] == names
        for ln in f:
            parts = ln.strip().split("\t")
            if parts[4] == POS13_FEN4:
                pos13_row = {
                    "chunk": int(parts[0]), "draw": int(parts[1]),
                    "m_full": int(parts[2]), "m_cpr": int(parts[3]),
                    "z": [float(x) for x in parts[5:]],
                }
    assert pos13_row is not None and pos13_row["m_cpr"] == 3 and pos13_row["chunk"] == 91
    pi_pil = 0.005
    defect_13 = {
        "r1": (1.0 / pos13_row["m_cpr"]) / pi_pil,
        "r2": (1.0 / (pos13_row["m_cpr"] ** 2)) / pi_pil,
        "rz": [(zi / pos13_row["m_cpr"]) / pi_pil for zi in pos13_row["z"]],
    }

    agg_1m = agg_chunks(d1m["chunks"])
    agg_pil = agg_chunks(dpil["chunks"])
    mom_1m = moments_from_agg(agg_1m)
    mom_pil_w1 = moments_from_agg(agg_pil)
    mom_pil_set = moments_from_agg(agg_pil, defect_13)

    # Pooled (10M settled pilot + 1M Tromp = 11M draws)
    agg_pool = {
        "n": agg_pil["n"] + agg_1m["n"],
        "sw": agg_pil["sw"] + agg_1m["sw"],
        "sw2": agg_pil["sw2"] + agg_1m["sw2"],
        "sz": [agg_pil["sz"][i] + agg_1m["sz"][i] for i in range(len(names))],
        "szw": [agg_pil["szw"][i] + agg_1m["szw"][i] for i in range(len(names))],
        "szz": [[agg_pil["szz"][i][j] + agg_1m["szz"][i][j] for j in range(len(names))] for i in range(len(names))],
    }
    mom_pool = moments_from_agg(agg_pool, defect_13)

    print("=" * 105)
    print("PART 1: DIAGNOSTIC Z-SCORES OF ALL 18 BASIS EXACT-MEAN FEATURES (1M vs PILOT 10M)")
    print("=" * 105)
    print(f"  Pilot parity: draws={dpil['draws']:,}, surv={dpil['survivors']:,}, cand={dpil['candidates']:,}, "
          f"m_mm={dpil['m_tc_mismatches']}, sum_w1={agg_pil['sw']:.10f}")
    L_pil_high = N_CPR * mom_pil_w1["mw"] + B_OMIT
    L_pil_set = N_CPR * mom_pil_set["mw"] + B_OMIT
    L_1m = N_CPR * mom_1m["mw"] + B_OMIT
    print(f"  Primary estimates: 1M={L_1m:.6e} (SE1={N_CPR*math.sqrt(mom_1m['var_w']/mom_1m['n']):.4e}), "
          f"Pilot high={L_pil_high:.6e}, Pilot settled={L_pil_set:.6e}")
    print(f"  Pos #13 (#{pos13_row['chunk']}:{pos13_row['draw']}, m_cpr={pos13_row['m_cpr']}): "
          f"z_loc_000={pos13_row['z'][2]:.4f}, z_S1={pos13_row['z'][3]:.4f}, z_MB_U={pos13_row['z'][8]:.4f}, "
          f"z_corner={pos13_row['z'][14]:.4f}, z_edge={pos13_row['z'][15]:.4f}, z_r18={pos13_row['z'][16]:.4f}, z_inner={pos13_row['z'][17]:.4f}")
    print()
    print(f"  {'Feature':18s} {'Exact_mu':>13s} | {'1M_mean':>13s} {'1M_z':>7s} | {'Pil_mean':>13s} {'Pil_z':>7s} {'Chk_z':>7s}")
    n_chk = len(dpil["chunks"])
    for i, nm in enumerate(names):
        m1 = mom_1m["mz"][i]
        se1 = math.sqrt(max(0.0, mom_1m["cov_zz"][i][i]) / mom_1m["n"])
        z1 = (m1 - mu_exact[i]) / se1
        mp = mom_pil_w1["mz"][i]
        sep = math.sqrt(max(0.0, mom_pil_w1["cov_zz"][i][i]) / mom_pil_w1["n"])
        zp = (mp - mu_exact[i]) / sep
        # Chunk-level SE on 100 chunks
        cmeans = [c["sum_z"][i] / c["draws"] for c in dpil["chunks"]]
        cm = math.fsum(cmeans) / n_chk
        cv = math.fsum((x - cm) ** 2 for x in cmeans) / (n_chk - 1)
        sec = math.sqrt(cv / n_chk)
        zc = (cm - mu_exact[i]) / sec
        print(f"  {nm:18s} {mu_exact[i]:13.8f} | {m1:13.8f} {z1:+7.2f} | {mp:13.8f} {zp:+7.2f} {zc:+7.2f}")

    # Also check key derived sums z-scores
    print("\n  Key derived totals z-scores:")
    derived_checks = [
        ("Z_loc_all18", [0, 0, 1, 0, 0, 1] + [0] * 12),
        ("Z_S1_all18",  [0, 0, 0, 1, 0, 0, 1] + [0] * 11),
        ("Z_S2_all18",  [0, 0, 0, 0, 1, 0, 0, 1] + [0] * 10),
        ("Z_MB_B2",     [0] * 8 + [1, -1, 1] + [0] * 7),
        ("Z_B2_036_comb", [0, 0, 1, -1, 1, 1, -1, 1, -1, 1, -1] + [0] * 7),
    ]
    for nm, vec_w in derived_checks:
        A1 = [vec_w]
        p1 = project_moments(mom_1m, A1, mu_exact)
        pp = project_moments(mom_pil_w1, A1, mu_exact)
        z1 = (p1["mz"][0] - p1["mu"][0]) / math.sqrt(p1["cov_zz"][0][0] / p1["n"])
        zp = (pp["mz"][0] - pp["mu"][0]) / math.sqrt(pp["cov_zz"][0][0] / pp["n"])
        print(f"  {nm:18s} {p1['mu'][0]:13.8f} | {p1['mz'][0]:13.8f} {z1:+7.2f} | {pp['mz'][0]:13.8f} {zp:+7.2f}")

    print("\n" + "=" * 105)
    print("PART 2: MODEL SELECTION & OOS CROSS-VALIDATION (1M <-> PILOT 10M, 10-FOLD PILOT CV)")
    print("=" * 105)
    models = build_models(names)

    # Pre-aggregate 10 folds of pilot1e7 (10 chunks = 1M draws each)
    folds = [dpil["chunks"][10 * k: 10 * (k + 1)] for k in range(10)]
    fold_aggs = [agg_chunks(fl) for fl in folds]

    print(f"  {'Model':24s} {'k':>2s} {'cond':>8s} | {'1M_IS':>7s} {'Pil_IS':>7s} | {'1M->Pil':>7s} {'Pil->1M':>7s} {'10f_Pil':>7s} | {'VR_10f':>7s} {'SE_rat':>7s}")
    model_results = {}
    for mname, flist, A in models:
        pm_1m = project_moments(mom_1m, A, mu_exact)
        pm_pil_w1 = project_moments(mom_pil_w1, A, mu_exact)
        pm_pil_set = project_moments(mom_pil_set, A, mu_exact)
        pm_pool = project_moments(mom_pool, A, mu_exact)

        cond, emin, emax = cond_frobenius(pm_pil_set["cov_zz"])
        b_1m = solve_spd(pm_1m["cov_zz"], pm_1m["cov_zw"])
        b_pil_w1 = solve_spd(pm_pil_w1["cov_zz"], pm_pil_w1["cov_zw"])
        b_pil_set = solve_spd(pm_pil_set["cov_zz"], pm_pil_set["cov_zw"])
        b_pool = solve_spd(pm_pool["cov_zz"], pm_pool["cov_zw"])

        e_1m_is = eval_beta(pm_1m, b_1m)
        e_pil_is = eval_beta(pm_pil_set, b_pil_set)
        e_1m_to_pil = eval_beta(pm_pil_set, b_1m)
        e_pil_to_1m = eval_beta(pm_1m, b_pil_set)
        e_pilw1_to_1m = eval_beta(pm_1m, b_pil_w1)

        # 10-fold CV on pilot1e7 (evaluate against w1 across 10 folds; also check settled)
        fold_var_cv = 0.0
        fold_var_raw = 0.0
        for fk in range(10):
            tr_chunks = [c for j, fl in enumerate(folds) if j != fk for c in fl]
            tr_mom = moments_from_agg(agg_chunks(tr_chunks))
            te_mom = moments_from_agg(fold_aggs[fk])
            tr_pm = project_moments(tr_mom, A, mu_exact)
            te_pm = project_moments(te_mom, A, mu_exact)
            b_tr = solve_spd(tr_pm["cov_zz"], tr_pm["cov_zw"])
            ev = eval_beta(te_pm, b_tr)
            fold_var_cv += ev["var_cv"]
            fold_var_raw += te_pm["var_w"]
        r2_10f = 1.0 - fold_var_cv / fold_var_raw
        vr_10f = fold_var_raw / fold_var_cv
        se_10f = math.sqrt(fold_var_cv / fold_var_raw)

        print(f"  {mname:24s} {len(flist):2d} {cond:8.1f} | {e_1m_is['r2']:7.5f} {e_pil_is['r2']:7.5f} | "
              f"{e_1m_to_pil['r2']:7.5f} {e_pil_to_1m['r2']:7.5f} {r2_10f:7.5f} | {vr_10f:6.4f}x {se_10f:7.5f}")

        model_results[mname] = {
            "features": flist, "A": A, "cond": cond,
            "b_1m": b_1m, "b_pil_w1": b_pil_w1, "b_pil_set": b_pil_set, "b_pool": b_pool,
            "r2_1m_is": e_1m_is["r2"], "r2_pil_is": e_pil_is["r2"],
            "r2_1m_to_pil": e_1m_to_pil["r2"], "r2_pil_to_1m": e_pil_to_1m["r2"],
            "r2_pilw1_to_1m": e_pilw1_to_1m["r2"], "r2_10f_pil": r2_10f,
            "vr_10f_pil": vr_10f, "se_ratio_10f_pil": se_10f,
            "L_pil_set_with_b1m": L_pil_set + e_1m_to_pil["adj"],
            "L_1m_with_bpil": L_1m + e_pil_to_1m["adj"],
        }

    print("\n" + "=" * 105)
    print("PART 3: DETAILED INSPECTION OF TOP CANDIDATE MODELS (COEFFICIENTS, CHUNK SE, OOS ESTIMATES)")
    print("=" * 105)
    for mname in ("M06_A2_3f", "M08_A2_MB_4f", "M09_036_5f", "M10_A2_MB_sep_6f", "C3_p0_3f_B2o17_4f", "C5_p0_3f_o17_3f_6f", "M12_000_o17_MB_9f"):
        mr = model_results[mname]
        A = mr["A"]
        pm_pil_set = project_moments(mom_pil_set, A, mu_exact)
        pm_1m = project_moments(mom_1m, A, mu_exact)
        print(f"\n--- {mname} (k={len(mr['features'])}, cond={mr['cond']:.1f}) ---")
        print(f"  {'Feature':18s} {'beta_1M':>12s} {'beta_Pil_w1':>12s} {'beta_Pil_set':>12s} {'beta_Pool':>12s} {'SE(b_Pil)':>10s}")
        inv_szz = inv_mat(pm_pil_set["cov_zz"])
        v_res = pm_pil_set["var_w"] * (1.0 - mr["r2_pil_is"])
        for i, fn in enumerate(mr["features"]):
            se_bi = math.sqrt(max(0.0, v_res * inv_szz[i][i] / pm_pil_set["n"]))
            print(f"  {fn:18s} {mr['b_1m'][i]:+12.7f} {mr['b_pil_w1'][i]:+12.7f} {mr['b_pil_set'][i]:+12.7f} "
                  f"{mr['b_pool'][i]:+12.7f} {se_bi:10.7f}")

        # Empirical 100-chunk SE on pilot1e7 (using b_1m = strictly OOS!)
        mu_m = pm_pil_set["mu"]
        raw_c = []
        cv_c = []
        for ch in dpil["chunks"]:
            w_c = ch["sum_w"] / ch["draws"]
            if ch["chunk"] == pos13_row["chunk"]:
                w_c -= defect_13["r1"] / ch["draws"]
            z_c = mat_vec(A, [x / ch["draws"] for x in ch["sum_z"]])
            raw_c.append(N_CPR * w_c + B_OMIT)
            cv_c.append(N_CPR * (w_c - dot(mr["b_1m"], [z_c[j] - mu_m[j] for j in range(len(mu_m))])) + B_OMIT)
        rm = math.fsum(raw_c) / n_chk
        cm = math.fsum(cv_c) / n_chk
        se_raw_chk = math.sqrt(math.fsum((x - rm) ** 2 for x in raw_c) / (n_chk * (n_chk - 1)))
        se_cv_chk = math.sqrt(math.fsum((x - cm) ** 2 for x in cv_c) / (n_chk * (n_chk - 1)))
        # Draw-level SE on pilot1e7 with b_1m
        ev_pil = eval_beta(pm_pil_set, mr["b_1m"])
        var1_cv = N_CPR * N_CPR * ev_pil["var_cv"] / pm_pil_set["n"]
        var2_pil = (N_CPR / pm_pil_set["n"]) ** 2 * (1.0 - pi_pil) / (pi_pil ** 2) * (1.0 / (pos13_row["m_cpr"] ** 2))
        se_cv_draw = math.sqrt(var1_cv + var2_pil + SE_B_OMIT ** 2)
        ev_1m = eval_beta(pm_1m, mr["b_pil_set"])
        se_1m_cv = N_CPR * math.sqrt(ev_1m["var_cv"] / pm_1m["n"])
        print(f"  OOS 1M->Pilot: L_CV={mr['L_pil_set_with_b1m']:.6e} (vs raw {L_pil_set:.6e}, Ost {OSTERLUND_L:.6e})")
        print(f"    SE_draw={se_cv_draw:.4e} (SE1={math.sqrt(var1_cv):.4e}, SE2={math.sqrt(var2_pil):.4e}), "
              f"SE_100chunk={se_cv_chk:.4e} (raw_100chunk={se_raw_chk:.4e}, chunk_VR={(se_raw_chk/se_cv_chk)**2:.3f}x)")
        print(f"  OOS Pilot->1M: L_CV={mr['L_1m_with_bpil']:.6e} (vs raw {L_1m:.6e}, SE_CV={se_1m_cv:.4e}, z_vs_Ost={(mr['L_1m_with_bpil']-OSTERLUND_L)/se_1m_cv:+.2f})")

    # Part 4: Selected Frozen Model C3_p0_3f_B2o17_4f — 50/50 Split, Mahalanobis chi2_4, and big9e8 Projection
    print("\n" + "=" * 105)
    print("PART 4: SELECTED MODEL C3_p0_3f_B2o17_4f — 50/50 SPLITS, MAHALANOBIS CHI2_4, AND big9e8 PROJECTION")
    print("=" * 105)
    sel = model_results["C3_p0_3f_B2o17_4f"]
    A = sel["A"]
    pm_1m = project_moments(mom_1m, A, mu_exact)
    pm_pil_set = project_moments(mom_pil_set, A, mu_exact)
    # 50/50 chunk splits on pilot1e7
    hA_mom = moments_from_agg(agg_chunks(dpil["chunks"][:50]))
    hB_mom = moments_from_agg(agg_chunks(dpil["chunks"][50:]), defect_13)
    pm_A = project_moments(hA_mom, A, mu_exact)
    pm_B = project_moments(hB_mom, A, mu_exact)
    b_A = solve_spd(pm_A["cov_zz"], pm_A["cov_zw"])
    b_B = solve_spd(pm_B["cov_zz"], pm_B["cov_zw"])
    ev_AB = eval_beta(pm_B, b_A)
    ev_BA = eval_beta(pm_A, b_B)
    print(f"  50/50 Pilot split: A(0..49)->B(50..99) R2={ev_AB['r2']:.5f} (VR={ev_AB['vr']:.4f}x), "
          f"B(50..99)->A(0..49) R2={ev_BA['r2']:.5f} (VR={ev_BA['vr']:.4f}x)")
    # Mahalanobis chi^2_4 diagnostic on both 1M and pilot1e7
    for lbl, pm in (("Tromp 1M (n=1e6)", pm_1m), ("Pilot 1e7 (n=1e7)", pm_pil_set)):
        dvec = [pm["mz"][i] - pm["mu"][i] for i in range(4)]
        inv_s = inv_mat(pm["cov_zz"])
        chi2 = pm["n"] * dot(dvec, mat_vec(inv_s, dvec))
        # Exact chi^2_4 survival function: P(Chi2_4 >= x) = (1 + x/2) * exp(-x/2)
        pval = (1.0 + 0.5 * chi2) * math.exp(-0.5 * chi2)
        z_marg = [dvec[i] / math.sqrt(pm["cov_zz"][i][i] / pm["n"]) for i in range(4)]
        print(f"  Diagnostic {lbl:18s}: chi2_4={chi2:.3f} (p={pval:.4f}), "
              f"marginal z=[{', '.join(f'{z:+.2f}' for z in z_marg)}]")
    # big9e8 projection (n = 9e8, pi = 0.001, settled & automatic)
    n_big, pi_big = 900_000_000, 0.001
    rel_v1_raw = pm_pil_set["var_w"] / (pm_pil_set["mw"] ** 2)
    r2_pred = sel["r2_10f_pil"]
    rel_v1_cv = rel_v1_raw * (1.0 - r2_pred)
    cand_rate = dpil["candidates"] / dpil["draws"]
    n_s2_exp = n_big * cand_rate * pi_big
    m_ratio = 1.010929  # E[1/m^2]/E[1/m]^2 from pilot candidates (030/022)
    ost_half = Z_95 * OSTERLUND_SE / OSTERLUND_L * 100.0
    print(f"\n  big9e8 projection (n={n_big:,}, pi={pi_big}, E[n_s2]={n_s2_exp:,.0f}, "
          f"rel_var1 raw={rel_v1_raw:.4f} -> CV={rel_v1_cv:.4f}, R2_10f={r2_pred:.5f}, VR={1/(1-r2_pred):.4f}x):")
    p1_raw_pct = Z_95 * math.sqrt(rel_v1_raw / n_big) * 100.0
    p1_cv_pct = Z_95 * math.sqrt(rel_v1_cv / n_big) * 100.0
    print(f"    Phase-1 only 95% half-width: raw +- {p1_raw_pct:.4f}% ({ost_half/p1_raw_pct:.2f}x Ost) -> "
          f"CV +- {p1_cv_pct:.4f}% ({ost_half/p1_cv_pct:.2f}x Ost)")
    for q_lbl, q in (("Osterlund q=0.017%", 0.00017), ("Pooled q=0.032%", 1.0/3127.0), ("Pilot q=0.035%", 1.0/2851.0)):
        rv2 = (1.0 - pi_big) / n_s2_exp * q * m_ratio
        hw_raw = Z_95 * math.sqrt(rel_v1_raw / n_big + rv2) * 100.0
        hw_cv = Z_95 * math.sqrt(rel_v1_cv / n_big + rv2) * 100.0
        auto_raw = q * 100.0 + Z_95 * (math.sqrt(rel_v1_raw / n_big + rv2) + math.sqrt(rel_v1_raw / n_big)) * 100.0
        auto_cv = q * 100.0 + Z_95 * (math.sqrt(rel_v1_cv / n_big + rv2) + math.sqrt(rel_v1_cv / n_big)) * 100.0
        print(f"    {q_lbl:20s}: settled raw +- {hw_raw:.4f}% ({ost_half/hw_raw:.2f}x) -> CV +- {hw_cv:.4f}% ({ost_half/hw_cv:.2f}x) | "
              f"auto width raw {auto_raw:.4f}% ({2*ost_half/auto_raw:.2f}x) -> CV {auto_cv:.4f}% ({2*ost_half/auto_cv:.2f}x)")

    # Save JSON summary for reference
    save_summary = {
        k: {kk: vv for kk, vv in v.items() if kk != "A"}
        for k, v in model_results.items()
    }
    with open(os.path.join(DIR038, "calibration_summary.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(save_summary, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
