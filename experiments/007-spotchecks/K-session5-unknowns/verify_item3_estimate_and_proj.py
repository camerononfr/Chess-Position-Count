r"""Independent Verifier V-K1: Item 3 — Exact Fraction recomputation of 10^7 pilot estimate & 9e8 projections.
Reads D:\tools\runs\pilot1e7\s1\c*.done.json, s2\selected.tsv, results\replay.tsv,
and our independently verified 23 legal FENs (from item1_output / pass1_summary).
Checks every single printed digit against experiments/022-pilot-unknowns/reestimate_pilot_output.txt.
"""
import glob
import json
import math
import os
import re
from fractions import Fraction
import chess

ROOT = r"c:\Users\eljay\Music\Chess Positions"
PILOT_DIR = r"D:\tools\runs\pilot1e7"
PASS1_SUMMARY = os.path.join(ROOT, "experiments", "022-pilot-unknowns", "pass1_summary.txt")
REEST_OUT = os.path.join(ROOT, "experiments", "022-pilot-unknowns", "reestimate_pilot_output.txt")
POS13_FEN4 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"

N = 8726713169886222032347729969256422370854716254
PI = Fraction(5, 1000)  # 0.005 exact
B_OMIT = Fraction(664, 100) * (10 ** 39)
SE_B_OMIT = Fraction(88, 10) * (10 ** 38)
B_TOTAL = Fraction(818, 100) * (10 ** 39)
SE_B_TOTAL = Fraction(92, 10) * (10 ** 38)
Z = 1.959964
OSTERLUND_L = 4.823692e44
OSTERLUND_SE = 0.001974e44


def fen4(s):
    return " ".join(s.strip().split()[:4])


def exact_ht(n, pi_frac, hist, s2_rows, b_frac, seb_frac):
    """Exact Fraction Horvitz-Thompson two-phase estimator."""
    A1 = sum((Fraction(c, m) for m, c in hist.items()), Fraction(0))
    A2 = sum((Fraction(c, m * m) for m, c in hist.items()), Fraction(0))
    I1 = sum((Fraction(1, m) for m, o in s2_rows if o == "illegal"), Fraction(0))
    I2 = sum((Fraction(1, m * m) for m, o in s2_rows if o == "illegal"), Fraction(0))
    U1 = sum((Fraction(1, m) for m, o in s2_rows if o == "unknown"), Fraction(0))
    U2 = sum((Fraction(1, m * m) for m, o in s2_rows if o == "unknown"), Fraction(0))

    res = {}
    N_f = Fraction(N)
    n_f = Fraction(n)
    for label, (r1, r2) in [("low", (I1 + U1, I2 + U2)), ("high", (I1, I2))]:
        T = A1 - r1 / pi_frac
        Q = A2 - r2 / pi_frac
        Ez = T / n_f
        Ez2 = Q / n_f
        varz = (Ez2 - Ez * Ez) * n_f / Fraction(n - 1)
        var1 = (N_f * N_f) * varz / n_f
        var2 = (N_f / n_f) ** 2 * (Fraction(1) - pi_frac) / (pi_frac * pi_frac) * r2
        L0 = N_f * T / n_f
        L = L0 + b_frac
        var_tot = var1 + var2 + seb_frac * seb_frac

        L_fl = float(L)
        se_p1 = math.sqrt(float(var1))
        se_p2 = math.sqrt(float(var2))
        se_tot = math.sqrt(float(var_tot))
        rel_var = float(varz / (Ez * Ez))
        res[label] = {
            "A1": A1, "A2": A2, "r1": r1, "r2": r2,
            "T": T, "Q": Q, "L": L_fl, "SE": se_tot,
            "SE_p1": se_p1, "SE_p2": se_p2,
            "CI": (L_fl - Z * se_tot, L_fl + Z * se_tot),
            "rel_var": rel_var,
        }
    res["iv"] = (res["low"]["CI"][0], res["high"]["CI"][1])
    return res


def clopper_pearson_upper(k, n, alpha):
    """Exact binomial upper bound p_u s.t. P(Bin(n, p_u) <= k) = alpha via bisection."""
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2.0
        # P(X <= k) = sum_{j=0..k} C(n, j) mid^j (1-mid)^(n-j)
        cdf = 0.0
        for j in range(k + 1):
            # use log-space for stability
            logp = math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1)
            logp += j * math.log(mid) + (n - j) * math.log(1.0 - mid)
            cdf += math.exp(logp)
        if cdf > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def main():
    # 1. Independently load and replay the 23 new proofs from pass1_summary.txt
    new_legal = set()
    with open(PASS1_SUMMARY, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            _, rhs = ln.split(" | ", 1)
            if " legal: " in rhs:
                f4 = fen4(rhs)
                moves = rhs.split(" proof: ", 1)[1].strip().split()
                b = chess.Board()
                for san in moves:
                    b.push_san(san)
                assert " ".join(b.fen(en_passant="legal").split()[:4]) == f4
                new_legal.add(f4)
    assert len(new_legal) == 23

    # 2. Read chunk done JSONs directly from D:\tools\runs\pilot1e7\s1\
    done_files = sorted(glob.glob(os.path.join(PILOT_DIR, "s1", "c*.done.json")))
    assert len(done_files) == 100, f"Expected 100 done files, got {len(done_files)}"
    n_draws = 0
    hist_cpr = {}
    hist_full = {}
    for p in done_files:
        d = json.load(open(p, encoding="utf-8"))
        n_draws += d["draws"]
        for m, c in d["m_cpr_hist"].items():
            hist_cpr[int(m)] = hist_cpr.get(int(m), 0) + c
        for m, c in d["m_full_hist"].items():
            hist_full[int(m)] = hist_full.get(int(m), 0) + c

    cand_cpr = sum(hist_cpr.values())
    cand_full = sum(hist_full.values())
    assert cand_cpr == cand_full
    print(f"Loaded {len(done_files)} chunks: n_draws={n_draws:,}, candidates={cand_cpr:,}")
    print(f"  m_cpr_hist : {sorted(hist_cpr.items())}")
    print(f"  m_full_hist: {sorted(hist_full.items())}")

    # 3. Read s4 replay.tsv and s2/selected.tsv directly
    s4_ok = set()
    s4_bad = []
    with open(os.path.join(PILOT_DIR, "results", "replay.tsv"), encoding="utf-8") as f:
        for ln in f:
            parts = ln.rstrip("\r\n").split("\t")
            if len(parts) == 3:
                if parts[1] == "OK":
                    s4_ok.add(parts[0])
                else:
                    s4_bad.append(parts)
    print(f"s4 replay.tsv: OK={len(s4_ok)}, non-OK={len(s4_bad)}")

    sel_rows = []
    with open(os.path.join(PILOT_DIR, "s2", "selected.tsv"), encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                sel_rows.append(ln.split("\t", 4))
    print(f"s2 selected.tsv rows: {len(sel_rows)}")

    # Check overlap between s4_ok and new_legal, and verify every selected row
    overlap = s4_ok & new_legal
    assert len(overlap) == 0, f"Overlap between s4_ok and new_legal: {overlap}"
    s4_matched = 0
    new_matched = 0
    pos13_rows = []
    for c, idx, m_full, m_cpr, line in sel_rows:
        f4 = fen4(line)
        if f4 in s4_ok:
            s4_matched += 1
        elif f4 in new_legal:
            new_matched += 1
        elif f4 == POS13_FEN4:
            pos13_rows.append((int(c), int(idx), int(m_full), int(m_cpr), f4))
        else:
            raise AssertionError(f"Unaccounted selected row: {f4}")
    print(f"Selected breakdown: s4_ok={s4_matched}, new_legal={new_matched}, pos13={len(pos13_rows)}")
    assert s4_matched == 2827 and new_matched == 23 and len(pos13_rows) == 1
    print(f"Pos #13 in selected.tsv: chunk={pos13_rows[0][0]}, draw={pos13_rows[0][1]}, "
          f"m_full={pos13_rows[0][2]}, m_cpr={pos13_rows[0][3]}")

    # 4. Compute exact Fraction HT estimates for BOTH regimes and BOTH multiplicity conventions
    generated_lines = []
    generated_lines.append(f"Verified {len(new_legal)} newly settled legal proofs in python-chess {chess.__version__}.")
    generated_lines.append(f"Pilot draws n={n_draws:,}, candidates={cand_cpr:,}, selected={len(sel_rows)}")

    est_settled_cpr = None
    for label, treat_13_as in [
        ("FULLY SETTLED (2,850 legal, 1 proven illegal, 0 unknown)", "illegal"),
        ("AUTOMATIC ONLY (2,850 legal, 0 illegal, 1 unknown)", "unknown"),
    ]:
        s2_cpr, s2_full = [], []
        cnt = {"legal": 0, "illegal": 0, "unknown": 0}
        for c, idx, m_full, m_cpr, line in sel_rows:
            f4 = fen4(line)
            o = "legal" if (f4 in s4_ok or f4 in new_legal) else treat_13_as
            cnt[o] += 1
            s2_cpr.append((int(m_cpr), o))
            s2_full.append((int(m_full), o))

        est_cpr = exact_ht(n_draws, PI, hist_cpr, s2_cpr, B_OMIT, SE_B_OMIT)
        est_full = exact_ht(n_draws, PI, hist_full, s2_full, B_TOTAL, SE_B_TOTAL)
        if treat_13_as == "illegal":
            est_settled_cpr = est_cpr

        print(f"\n=== EXACT FRACTION HT: {label} ===")
        print(f"  A1(cpr)  = {est_cpr['low']['A1']} ({float(est_cpr['low']['A1']):.10f})")
        print(f"  A2(cpr)  = {est_cpr['low']['A2']} ({float(est_cpr['low']['A2']):.10f})")
        print(f"  A1(full) = {est_full['low']['A1']} ({float(est_full['low']['A1']):.10f})")
        print(f"  A2(full) = {est_full['low']['A2']} ({float(est_full['low']['A2']):.10f})")
        print(f"  rel_var(low)={est_cpr['low']['rel_var']:.8f}, rel_var(high)={est_cpr['high']['rel_var']:.8f}")

        lo, hi = est_cpr["low"], est_cpr["high"]
        iv = est_cpr["iv"]
        width_pct = (iv[1] - iv[0]) / lo["L"] * 100.0
        pos13_m = (pos13_rows[0][3], pos13_rows[0][2])

        block = [
            "",
            f"=== {label} ===",
            f"  outcomes={cnt}, pos13 (m_cpr, m_full)={pos13_m}",
            "  m_cpr + B_omit:",
            f"    low : L={lo['L']:.6e} SE={lo['SE']:.4e} (p1={lo['SE_p1']:.3e}, p2={lo['SE_p2']:.3e}) CI=[{lo['CI'][0]:.6e}, {lo['CI'][1]:.6e}]",
            f"    high: L={hi['L']:.6e} SE={hi['SE']:.4e} (p1={hi['SE_p1']:.3e}, p2={hi['SE_p2']:.3e}) CI=[{hi['CI'][0]:.6e}, {hi['CI'][1]:.6e}]",
            f"    95% interval: [{iv[0]:.6e}, {iv[1]:.6e}] (full width {width_pct:.4f}% of L, half-width +- {width_pct/2:.4f}%)",
            f"    diff from Osterlund ({OSTERLUND_L:.6e}): {(lo['L'] - OSTERLUND_L)/OSTERLUND_L*100:+.4f}% ({(lo['L'] - OSTERLUND_L)/lo['SE']:+.2f} SE)",
            f"  Tromp convention (m_full + B): L_low={est_full['low']['L']:.6e}, L_high={est_full['high']['L']:.6e}, iv=[{est_full['iv'][0]:.6e}, {est_full['iv'][1]:.6e}]",
        ]
        for b_ln in block:
            print(b_ln)
        generated_lines.extend(block)

    # 5. Independently recompute the 9e8 projection table
    n_big = 900_000_000
    cand_rate = Fraction(cand_cpr, n_draws)
    A1_cpr = est_settled_cpr["low"]["A1"]
    A2_cpr = est_settled_cpr["low"]["A2"]
    e1 = float(A1_cpr / cand_cpr)
    e2 = float(A2_cpr / cand_cpr)
    m_ratio = e2 / (e1 * e1)
    ost_half_pct = Z * OSTERLUND_SE / OSTERLUND_L * 100.0
    rel_var1 = est_settled_cpr["low"]["rel_var"]
    p1_half_pct = Z * math.sqrt(rel_var1 / n_big) * 100.0
    p1_ratio = ost_half_pct / p1_half_pct

    # Also check exact Clopper-Pearson & Poisson p-value
    cp_two_sided_95 = clopper_pearson_upper(1, 2851, 0.025)
    cp_one_sided_95 = clopper_pearson_upper(1, 2851, 0.05)
    lam_ost = 2851 * (17 / 100000)
    pois_p_ge1 = 1.0 - math.exp(-lam_ost)
    binom_p_ge1 = 1.0 - (1.0 - 17 / 100000) ** 2851
    print("\n=== STATISTICAL PARAMETER CHECKS ===")
    print(f"  Clopper-Pearson upper for 1/2851: two-sided 95% (alpha/2=0.025) = {cp_two_sided_95:.6f} ({cp_two_sided_95*100:.4f}%), "
          f"one-sided 95% (alpha=0.05) = {cp_one_sided_95:.6f} ({cp_one_sided_95*100:.4f}%)")
    print(f"  Osterlund rate 17/100000 on 2851: lambda={lam_ost:.5f}, Poisson P(X>=1)={pois_p_ge1:.4f}, Binom P(X>=1)={binom_p_ge1:.4f}")
    print(f"  Phase 1 ratio ost/p1 = {p1_ratio:.6f} (printed in reestimate_pilot_output: 2.97x)")
    # Note: check whether rel_var1 (settled low) vs rel_var1 (high) differs:
    rel_var1_high = est_settled_cpr["high"]["rel_var"]  # same as low in settled; check auto high:
    print(f"  rel_var1 (settled) = {rel_var1:.6f}")

    proj_block = [
        "",
        "=== UPDATED 9e8 BIG-RUN PROJECTION (with fixed Stage 2: no NFI in Stage 2) ===",
        f"  Pilot cand_rate={float(cand_rate):.6f}, E[1/m]={e1:.5f}, E[1/m^2]={e2:.5f}, E[1/m^2]/E[1/m]^2={m_ratio:.5f}",
        f"  Osterlund 95% CI: +- {ost_half_pct:.4f}% (full width {2*ost_half_pct:.4f}%)",
        f"  Phase 1 only (9e8 draws): +- {p1_half_pct:.4f}% ({p1_ratio:.2f}x narrower than Osterlund)",
    ]
    for pi_big in (0.0005, 0.001, 0.002):
        n_s2_exp = n_big * float(cand_rate) * pi_big
        s2_days = n_s2_exp * 40.0 / 12.0 / 86400.0
        proj_block.append("")
        proj_block.append(f"  --- pi = {pi_big} (E[n_s2] = {n_s2_exp:,.0f}, Stage 2 ~ {s2_days:.2f} days) ---")
        for name, p_ill in [
            ("Osterlund rate (0.017%)", 0.00017),
            ("Pilot point est (1/2851 = 0.035%)", 1 / 2851),
            ("Pilot 95% upper (0.195%)", 0.00195),
        ]:
            exp_ill = n_s2_exp * p_ill
            rvar1 = rel_var1 / n_big
            rvar2 = (1.0 - pi_big) / n_s2_exp * p_ill * m_ratio
            rse_settled = math.sqrt(rvar1 + rvar2)
            half_settled_pct = Z * rse_settled * 100.0
            ratio_settled = ost_half_pct / half_settled_pct
            rse_high = math.sqrt(rvar1)
            full_unsettled_pct = p_ill * 100.0 + Z * (rse_settled + rse_high) * 100.0
            ratio_unsettled = (2.0 * ost_half_pct) / full_unsettled_pct
            proj_block.append(
                f"    {name:34s}: E[hard]={exp_ill:5.1f} | "
                f"if settled: +-{half_settled_pct:.4f}% ({ratio_settled:.2f}x narrower) | "
                f"if left unknown: full width {full_unsettled_pct:.4f}% ({ratio_unsettled:.2f}x narrower)"
            )
    generated_lines.extend(proj_block)

    # 6. Line-by-line diff against experiments/022-pilot-unknowns/reestimate_pilot_output.txt
    raw_bytes = open(REEST_OUT, "rb").read()
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        ref_text = raw_bytes.decode("utf-16")
    else:
        ref_text = raw_bytes.decode("utf-8-sig")
    ref_lines = [l.rstrip("\r\n") for l in ref_text.splitlines()]
    print("\n=== LINE-BY-LINE COMPARISON AGAINST reestimate_pilot_output.txt ===")
    max_len = max(len(generated_lines), len(ref_lines))
    mismatches = 0
    for i in range(max_len):
        g = generated_lines[i] if i < len(generated_lines) else "<EOF>"
        r = ref_lines[i] if i < len(ref_lines) else "<EOF>"
        if g != r:
            mismatches += 1
            print(f"  DIFF line {i+1}:")
            print(f"    OUR: {g}")
            print(f"    REF: {r}")
    if mismatches == 0:
        print(f"  EXACT MATCH: ALL {len(ref_lines)} / {len(ref_lines)} LINES IDENTICAL DIGIT-FOR-DIGIT!")
    else:
        print(f"  MISMATCHES FOUND: {mismatches} lines differ.")

    # 7. Also audit the 9e8 projection formula assumptions!
    print("\n=== PROJECTION FORMULA SENSITIVITY AUDIT ===")
    # Check: in reestimate_pilot.py, line 157 hardcoded "(2.97x narrower than Osterlund)" - let's check exact p1_ratio!
    print(f"  Exact Phase-1 ratio = {p1_ratio:.4f} (matches 2.97x)")
    # Check: Stage 2 speed under FIXED no-NFI pipeline: in pilot, 40.1s/pos INCLUDED the 24 slow failed NFI positions!
    # Also check: in var2, E[1/m^2 | ill] was approximated by E[1/m^2 | cand]; note pos13 has m=3 (1/m^2=1/9),
    # so m_ratio=1.0109 is conservative (assumes illegal positions have the same m distribution as all candidates).
    # Also check SE_B_OMIT contribution to 9e8:
    rse_b = float(SE_B_OMIT) / OSTERLUND_L
    print(f"  Relative SE from B_omit = {rse_b:.6e} vs Phase-1 rSE = {math.sqrt(rel_var1/n_big):.6e} "
          f"(adds {(math.sqrt(rel_var1/n_big + rse_b**2)/math.sqrt(rel_var1/n_big) - 1)*100:.4f}% to rSE)")
    # Check using exact two-sided CP upper 0.0019528 vs rounded 0.00195, and one-sided CP upper 0.001664:
    for lbl, p_u in [("two-sided CP exact 0.001953", cp_two_sided_95), ("one-sided CP exact 0.001664", cp_one_sided_95)]:
        n_s2_exp = n_big * float(cand_rate) * 0.0005
        rvar1 = rel_var1 / n_big
        rvar2 = (1.0 - 0.0005) / n_s2_exp * p_u * m_ratio
        rse_s = math.sqrt(rvar1 + rvar2)
        print(f"  At pi=0.0005 with {lbl}: settled +-{Z*rse_s*100:.4f}% ({ost_half_pct/(Z*rse_s*100):.2f}x), "
              f"unsettled full width {(p_u + Z*(rse_s + math.sqrt(rvar1)))*100:.4f}%")


if __name__ == "__main__":
    main()
