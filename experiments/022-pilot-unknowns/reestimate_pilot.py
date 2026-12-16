"""Session 5, experiment 022: Re-estimate the 10^7 pilot (experiments/017) with all 24 unknowns settled,
and update the 9e8 big-run projection under the fixed Stage-2 pipeline.

Reads pilot chunk summaries and selected.tsv from D:/tools/runs/pilot1e7 (read-only),
merges the 2,827 session-4 verified proofs + our 23 new verified proofs (from pass1_summary.txt)
+ our 1 proven illegal (#13: 4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -),
independently replays ALL 2,850 proofs (or checks the 23 new + session-4 replay.tsv),
and computes exact Horvitz-Thompson estimates and 9e8 projections.
"""
import glob
import json
import math
import os
import sys
from fractions import Fraction
import chess

PILOT_DIR = r"D:\tools\runs\pilot1e7"
PASS1_SUMMARY = "experiments/022-pilot-unknowns/pass1_summary.txt"
POS13_FEN4 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"

N = 8726713169886222032347729969256422370854716254
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38
B_TOTAL, SE_B_TOTAL = 8.18e39, 9.2e38
Z = 1.959964
OSTERLUND_L, OSTERLUND_SE = 4.823692e44, 0.001974e44  # half-width = 3.87e41 = 0.0802%


def fen4(line):
    return " ".join(line.split()[:4])


def compute(n, pi, hist, s2rows, b, seb):
    A1 = sum(Fraction(c, m) for m, c in hist.items())
    A2 = sum(Fraction(c, m * m) for m, c in hist.items())
    I1 = sum(Fraction(1, m) for m, o in s2rows if o == "illegal")
    I2 = sum(Fraction(1, m * m) for m, o in s2rows if o == "illegal")
    U1 = sum(Fraction(1, m) for m, o in s2rows if o == "unknown")
    U2 = sum(Fraction(1, m * m) for m, o in s2rows if o == "unknown")
    out = {}
    for ver, (r1, r2) in (("low", (I1 + U1, I2 + U2)), ("high", (I1, I2))):
        T = float(A1) - float(r1) / pi
        Q = float(A2) - float(r2) / pi
        Ez, Ez2 = T / n, Q / n
        varz = (Ez2 - Ez * Ez) * n / (n - 1)
        var1 = N * N * varz / n
        var2 = (N / n) ** 2 * (1 - pi) / (pi ** 2) * float(r2)
        L0 = N * T / n
        se = math.sqrt(var1 + var2 + seb * seb)
        out[ver] = {
            "L": L0 + b, "SE": se, "SE_phase1": math.sqrt(var1), "SE_phase2": math.sqrt(var2),
            "CI95": [L0 + b - Z * se, L0 + b + Z * se],
            "rel_var_per_draw": varz / (Ez * Ez),
        }
    out["interval95"] = [out["low"]["CI95"][0], out["high"]["CI95"][1]]
    return out


def main():
    # 1. Load 23 new verified proofs from pass1_summary.txt and re-verify in python-chess
    new_legal = {}
    with open(PASS1_SUMMARY) as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            _, rhs = ln.split(" | ", 1)
            if " legal: " in rhs:
                f4 = fen4(rhs)
                pidx = rhs.find("proof:")
                moves = rhs[pidx + 6:].strip().split()
                b = chess.Board()
                for san in moves:
                    b.push_san(san)
                got = " ".join(b.fen(en_passant="legal").split()[:4])
                assert got == f4, f"Replay mismatch: {got} != {f4}"
                new_legal[f4] = len(moves)
    print(f"Verified {len(new_legal)} newly settled legal proofs in python-chess 1.11.2.")
    assert len(new_legal) == 23

    # 2. Load pilot1e7 chunk histograms & selected.tsv & session-4 replay.tsv
    dones = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(PILOT_DIR, "s1", "c*.done.json")))]
    assert len(dones) == 100
    n = sum(d["draws"] for d in dones)
    hist_cpr, hist_full = {}, {}
    for d in dones:
        for m, c in d["m_cpr_hist"].items():
            hist_cpr[int(m)] = hist_cpr.get(int(m), 0) + c
        for m, c in d["m_full_hist"].items():
            hist_full[int(m)] = hist_full.get(int(m), 0) + c

    s4_replay = {}
    with open(os.path.join(PILOT_DIR, "results", "replay.tsv")) as f:
        for ln in f:
            parts = ln.strip().split("\t")
            if len(parts) == 3 and parts[1] == "OK":
                s4_replay[parts[0]] = True

    sel = [ln.strip().split("\t", 4) for ln in open(os.path.join(PILOT_DIR, "s2", "selected.tsv")) if ln.strip()]
    print(f"Pilot draws n={n:,}, candidates={sum(hist_cpr.values()):,}, selected={len(sel)}")

    # Compute TWO versions:
    # (A) Fully settled: 2,850 legal, 1 illegal (#13), 0 unknown
    # (B) Automatic-only (no manual proof of #13): 2,850 legal, 0 illegal, 1 unknown (#13)
    for label, treat_13_as in [("FULLY SETTLED (2,850 legal, 1 proven illegal, 0 unknown)", "illegal"),
                               ("AUTOMATIC ONLY (2,850 legal, 0 illegal, 1 unknown)", "unknown")]:
        s2_cpr, s2_full = [], []
        cnt = {"legal": 0, "illegal": 0, "unknown": 0}
        pos13_m = None
        for c, idx, m_full, m_cpr, line in sel:
            f4 = fen4(line)
            if f4 in s4_replay or f4 in new_legal:
                o = "legal"
            elif f4 == POS13_FEN4:
                o = treat_13_as
                pos13_m = (int(m_cpr), int(m_full))
            else:
                raise RuntimeError(f"Unexpected unsettled position: {f4}")
            cnt[o] += 1
            s2_cpr.append((int(m_cpr), o))
            s2_full.append((int(m_full), o))
        est = compute(n, 0.005, hist_cpr, s2_cpr, B_OMIT, SE_B_OMIT)
        est_t = compute(n, 0.005, hist_full, s2_full, B_TOTAL, SE_B_TOTAL)
        print(f"\n=== {label} ===")
        print(f"  outcomes={cnt}, pos13 (m_cpr, m_full)={pos13_m}")
        lo, hi = est["low"], est["high"]
        iv = est["interval95"]
        width_pct = (iv[1] - iv[0]) / lo["L"] * 100
        print(f"  m_cpr + B_omit:")
        print(f"    low : L={lo['L']:.6e} SE={lo['SE']:.4e} (p1={lo['SE_phase1']:.3e}, p2={lo['SE_phase2']:.3e}) CI=[{lo['CI95'][0]:.6e}, {lo['CI95'][1]:.6e}]")
        print(f"    high: L={hi['L']:.6e} SE={hi['SE']:.4e} (p1={hi['SE_phase1']:.3e}, p2={hi['SE_phase2']:.3e}) CI=[{hi['CI95'][0]:.6e}, {hi['CI95'][1]:.6e}]")
        print(f"    95% interval: [{iv[0]:.6e}, {iv[1]:.6e}] (full width {width_pct:.4f}% of L, half-width +- {width_pct/2:.4f}%)")
        print(f"    diff from Osterlund ({OSTERLUND_L:.6e}): {(lo['L'] - OSTERLUND_L)/OSTERLUND_L*100:+.4f}% ({(lo['L'] - OSTERLUND_L)/lo['SE']:+.2f} SE)")
        print(f"  Tromp convention (m_full + B): L_low={est_t['low']['L']:.6e}, L_high={est_t['high']['L']:.6e}, iv=[{est_t['interval95'][0]:.6e}, {est_t['interval95'][1]:.6e}]")

    # 3. Updated projection for 9e8 big run!
    print("\n=== UPDATED 9e8 BIG-RUN PROJECTION (with fixed Stage 2: no NFI in Stage 2) ===")
    n_big = 900_000_000
    cand_rate = sum(hist_cpr.values()) / n  # 0.0564026
    L_ref = 4.822e44
    ost_half_pct = Z * OSTERLUND_SE / OSTERLUND_L * 100  # 0.0802%
    # Phase-1 relative variance per draw from settled pilot:
    rel_var1 = est["low"]["rel_var_per_draw"]
    # Wait: use the FULLY SETTLED rel_var1 (~16.95)
    # Stage-1-surviving illegal rate p_ill = 1 / 2851 = 0.00035075 (95% upper bound by Clopper-Pearson for 1/2851 is 0.00195)
    # Wait: let's also compute for Osterlund's rate 17/100000 = 0.00017 and for 1/2851 = 0.000351 and 95% upper 0.00195!
    # In our estimator, var2 = (N/n)^2 * (1-pi)/pi^2 * sum_{S2 ill} 1/m^2.
    # For expected value: E[sum_{S2 ill} 1/m^2] = pi * n_cand * p_ill * E[1/m^2 | ill]
    # Note: N/n * n_cand * E[1/m] ~= L, so relative var2 ~= (1-pi)/(pi * n_cand) * p_ill * (E[1/m^2]/E[1/m]^2)
    # From pilot: E[1/m] over candidates ~ 0.980, E[1/m^2] ~ 0.973 -> ratio ~ 1.013. Let's compute exact ratio!
    cand_tot = sum(hist_cpr.values())
    e1 = sum(c / m for m, c in hist_cpr.items()) / cand_tot
    e2 = sum(c / (m * m) for m, c in hist_cpr.items()) / cand_tot
    m_ratio = e2 / (e1 * e1)
    print(f"  Pilot cand_rate={cand_rate:.6f}, E[1/m]={e1:.5f}, E[1/m^2]={e2:.5f}, E[1/m^2]/E[1/m]^2={m_ratio:.5f}")
    print(f"  Osterlund 95% CI: +- {ost_half_pct:.4f}% (full width {2*ost_half_pct:.4f}%)")
    p1_half_pct = Z * math.sqrt(rel_var1 / n_big) * 100
    print(f"  Phase 1 only (9e8 draws): +- {p1_half_pct:.4f}% ({ost_half_pct / p1_half_pct:.2f}x narrower than Osterlund)")

    for pi_big in (0.0005, 0.001, 0.002):
        n_s2_exp = n_big * cand_rate * pi_big
        s2_days = n_s2_exp * 40.0 / 12.0 / 86400.0  # 40s thread-time per pos / 12 threads
        print(f"\n  --- pi = {pi_big} (E[n_s2] = {n_s2_exp:,.0f}, Stage 2 ~ {s2_days:.2f} days) ---")
        for name, p_ill in [("Osterlund rate (0.017%)", 0.00017),
                            ("Pilot point est (1/2851 = 0.035%)", 1 / 2851),
                            ("Pilot 95% upper (0.195%)", 0.00195)]:
            exp_ill = n_s2_exp * p_ill
            # Relative SE if all stage-2 illegals ARE settled (proved illegal):
            rvar1 = rel_var1 / n_big
            rvar2 = (1 - pi_big) / n_s2_exp * p_ill * m_ratio
            rse_settled = math.sqrt(rvar1 + rvar2)
            half_settled_pct = Z * rse_settled * 100
            ratio_settled = ost_half_pct / half_settled_pct
            # If those exp_ill are NOT manually settled (stay unknown, bounded both ways):
            # Full width = (p_ill) + 1.96*(rse_low + rse_high)
            rse_high = math.sqrt(rvar1)
            full_unsettled_pct = p_ill * 100 + Z * (rse_settled + rse_high) * 100
            ratio_unsettled = (2 * ost_half_pct) / full_unsettled_pct
            print(f"    {name:34s}: E[hard]={exp_ill:5.1f} | "
                  f"if settled: +-{half_settled_pct:.4f}% ({ratio_settled:.2f}x narrower) | "
                  f"if left unknown: full width {full_unsettled_pct:.4f}% ({ratio_unsettled:.2f}x narrower)")


if __name__ == "__main__":
    main()
