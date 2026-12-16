"""Experiment 030: Exact Tromp cpr combinatorial tables for stratum sizes N_h (fast exact integer version).

Exact integer Python port of cprgen.cpp (Tromp Ranking.hs space, N = 8726713169886222032347729969256422370854716254).
Groups armies by (tot, p, proms) using scaled integer weights F15 // rf (exact, zero floating point),
which shrinks the (wl x bl) loop from ~34M to ~500k iterations (~1-2 seconds total!).

Computes exact integer stratum sizes N_h for:
  - 18 Tromp (fixwr, fixbr, ep) cases
  - total piece count `tot` (equivalently capture count `caps = 32 - tot`)
  - total Tromp promotion lower bound `proms = wproms + bproms`
  - total pawn count `pawns = wp + bp + 2*ep`
  - `minOpp` (clamped at 0, values 0..8)
  - total bishops `B = wb + bb`, total queens `Q = wq + bq`, total sliders `Q+R+B`
  - joint strata: (caps, proms), (caps, pawns), (tot, proms, pawns), (caps, queens), (caps, bishops), (caps, sliders), (queens, bishops).

Self-checks against Tromp's exact N and all 18 per-case values from experiments/015-bishop-colour-count/tromp_case_values_js.txt.
CPU rule: single-threaded, BelowNormal priority, < 5s runtime.
"""
import ctypes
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

N_CPR_EXPECTED = 8726713169886222032347729969256422370854716254
FAC = [math.factorial(i) for i in range(21)]
F15 = FAC[15]
F15_SQ = F15 * F15

FPT = [[0] * 33 for _ in range(65)]
for _n in range(65):
    FPT[_n][0] = 1
    for _k in range(32):
        FPT[_n][_k + 1] = FPT[_n][_k] * (_n - _k) if _n - _k > 0 else 0

MOPPS = [[[0] * 9 for _ in range(33)] for _ in range(9)]
for _n in range(9):
    MOPPS[0][0][_n] = 1
for _p in range(1, 9):
    for _s in range(33):
        for _n in range(1, 9):
            v = MOPPS[_p][_s][_n - 1]
            for _i in range(min(_s, 4) + 1):
                v += (5 - _i) * MOPPS[_p - 1][_s - _i][_n - 1]
            MOPPS[_p][_s][_n] = v


def mopps(p, s, n):
    if p < 0 or s < 0 or n < 0 or p > 8 or s > 32 or n > 8:
        return 0
    return MOPPS[p][s][n]


def ep_opptions(fixp, wp, bp, mo):
    if fixp == 0:
        return [(0, 0)]
    max_mo = max(0, mo)
    out = []
    for wopp in range(max(0, mo - wp), 2):
        for bopp in range(max(0, mo - bp), 2):
            if wopp + bopp <= max_mo:
                out.append((wopp, bopp))
    return out


def oppose_size(ep, wep, bep, wopp, bopp, mo, s):
    p = max(0, mo)
    if ep == 0:
        return mopps(p, s, 8)
    brow = bep // 8
    wrow = wep // 8
    if wopp == 0 and bopp == 0:
        return mopps(p, s, 6)
    if wopp == 0 and bopp == 1:
        return sum(mopps(p - 1, s - ds, 6) for ds in range(0, 5 - brow + 1) if ds <= s)
    if wopp == 1 and bopp == 0:
        return sum(mopps(p - 1, s - ds, 6) for ds in range(0, wrow - 2 + 1) if ds <= s)
    t = 0
    for dr1 in range(1, 6 - brow + 1):
        for dr2 in range(1, wrow - 1 + 1):
            ds = dr1 + dr2 - 2
            if ds <= s:
                t += mopps(p - 2, s - ds, 6)
    return t


def pawn_size(ep, mo, wopp, bopp, s, wp, bp):
    p = max(0, mo)
    wp_opp = p - wopp
    bp_opp = p - bopp
    wp2 = wp - wp_opp
    bp2 = bp - bp_opp
    pspace = 48 - 4 * ep - wp_opp - bp_opp - s
    if wp2 < 0 or bp2 < 0 or pspace < wp2 + bp2:
        return 0
    num = FPT[pspace][wp2 + bp2]
    den = FAC[wp2] * FAC[bp2]
    return num // den


_SUM_OPP_MEMO = {}


def sum_opp_pawn(ep, wtm, wp, bp, mo):
    moc = max(0, mo)
    key = (ep, wtm, wp, bp, moc)
    if key in _SUM_OPP_MEMO:
        return _SUM_OPP_MEMO[key]
    row = 24 if wtm else 32
    ref_wep, ref_bep = row, row + 1
    tot = 0
    for wopp, bopp in ep_opptions(ep, wp, bp, mo):
        for s in range(0, 4 * moc + 1):
            osz = oppose_size(ep, ref_wep, ref_bep, wopp, bopp, mo, s)
            if osz:
                tot += pawn_size(ep, mo, wopp, bopp, s, wp, bp) * osz
    _SUM_OPP_MEMO[key] = tot
    return tot


def build_army_tables():
    """Group armies by (tot, p, proms) using scaled integer weights w = F15 // rf.
    Because k = (2 - fixr) // 2 is fixed by fixr, wpcs = tot - fixr - fixp - p - (1 - k) is
    uniquely determined by (tot, p, fixr, fixp).
    """
    army = {}
    for fixr in range(3):
        for fixp in range(2):
            ur = 2 - fixr
            k = ur // 2
            np0 = 8 - fixp
            groups = {}
            for q in range(0, 1 + np0 + 1):
                np1 = np0 - max(q - 1, 0)
                for r in range(0, ur + np1 + 1):
                    np2 = np1 - max(r - ur, 0)
                    for b in range(0, 2 + np2 + 1):
                        np3 = np2 - max(b - 2, 0)
                        for n in range(0, 2 + np3 + 1):
                            np4 = np3 - max(n - 2, 0)
                            proms = np0 - np4
                            rf = FAC[k] * FAC[q] * FAC[r] * FAC[b] * FAC[n]
                            assert F15 % rf == 0
                            w = F15 // rf
                            wpcs = k + q + r + b + n
                            sliders = q + r + b + fixr
                            for p in range(0, np4 + 1):
                                tot = fixr + fixp + p + 1 + q + r + b + n
                                gkey = (tot, p, proms)
                                g = groups.get(gkey)
                                if g is None:
                                    g = {
                                        "tot": tot,
                                        "p": p,
                                        "proms": proms,
                                        "wpcs": wpcs,
                                        "w": 0,
                                        "by_q": defaultdict(int),
                                        "by_b": defaultdict(int),
                                        "by_sl": defaultdict(int),
                                    }
                                    groups[gkey] = g
                                else:
                                    assert g["wpcs"] == wpcs
                                g["w"] += w
                                g["by_q"][q] += w
                                g["by_b"][b] += w
                                g["by_sl"][sliders] += w
            # Convert sub-dicts to lists of tuples for fast iteration
            out = []
            for g in groups.values():
                g["by_q"] = list(g["by_q"].items())
                g["by_b"] = list(g["by_b"].items())
                g["by_sl"] = list(g["by_sl"].items())
                out.append(g)
            army[(fixr, fixp)] = out
    return army


def compute_exact_strata():
    t0 = time.time()
    army = build_army_tables()
    # Accumulate scaled by F15_SQ, divide exactly at the end!
    strata_scaled = {
        "case18": defaultdict(int),
        "case_ep": defaultdict(int),
        "case_castle": defaultdict(int),
        "tot": defaultdict(int),
        "caps": defaultdict(int),
        "proms": defaultdict(int),
        "pawns": defaultdict(int),
        "minOpp": defaultdict(int),
        "bishops": defaultdict(int),
        "queens": defaultdict(int),
        "sliders": defaultdict(int),
        "caps_proms": defaultdict(int),
        "caps_pawns": defaultdict(int),
        "tot_proms_pawns": defaultdict(int),
        "caps_queens": defaultdict(int),
        "caps_bishops": defaultdict(int),
        "caps_sliders": defaultdict(int),
    }
    wtm_cases_scaled = {}

    # Note: for ep == 0, BTM is IDENTICAL to WTM (double all counts);
    # for ep == 1, compute both si=0 and si=1 explicitly (and verify WTM == BTM).
    stm_scaled = [0, 0]
    for ci in range(18):
        fixwr = ci // 6
        fixbr = (ci // 2) % 3
        ep = ci % 2
        np = 8 - ep
        castle_sz = (2 if fixwr == 1 else 1) * (2 if fixbr == 1 else 1)
        ep_sz = 14 if ep == 1 else 1
        wl = army[(fixwr, ep)]
        bl = army[(fixbr, ep)]
        case_key = f"{fixwr}{fixbr}{ep}"
        castle_bin = "none" if (fixwr == 0 and fixbr == 0) else "has_castle"

        si_list = [(0, 2)] if ep == 0 else [(0, 1), (1, 1)]
        for si, mult_stm in si_list:
            wtm = (si == 0)
            case_tot_s = 0
            for ws in wl:
                wtot = ws["tot"]
                wp = ws["p"]
                wproms = ws["proms"]
                wwpcs = ws["wpcs"]
                ww = ws["w"]
                wpx = np - wp - wproms
                w_by_q = ws["by_q"]
                w_by_b = ws["by_b"]
                w_by_sl = ws["by_sl"]
                for bs in bl:
                    btot = bs["tot"]
                    bp = bs["p"]
                    bproms = bs["proms"]
                    tot = wtot + btot
                    caps = 32 - tot
                    bpx = np - bp - bproms
                    maxuwp = bpx + caps - wproms
                    maxubp = wpx + caps - bproms
                    if maxuwp < 0 or maxubp < 0:
                        continue
                    mo = ep + wp - maxuwp
                    sop = sum_opp_pawn(ep, wtm, wp, bp, mo)
                    if sop == 0:
                        continue
                    sum_pcs = wwpcs + bs["wpcs"]
                    pcspace = 64 - 2 * ep - tot + sum_pcs
                    if pcspace < 0:
                        continue
                    fp = FPT[pcspace][sum_pcs]
                    # coeff excludes ww * bw (already includes F15_SQ via ww*bw)
                    coeff_1 = sop * fp * castle_sz * ep_sz
                    blk_1 = coeff_1 * ww * bs["w"]
                    case_tot_s += blk_1

                    coeff = coeff_1 * mult_stm
                    blk = blk_1 * mult_stm
                    proms = wproms + bproms
                    pawns = wp + bp + 2 * ep
                    moc = max(0, mo)

                    strata_scaled["case18"][case_key] += blk
                    strata_scaled["case_ep"][ep] += blk
                    strata_scaled["case_castle"][castle_bin] += blk
                    strata_scaled["tot"][tot] += blk
                    strata_scaled["caps"][caps] += blk
                    strata_scaled["proms"][proms] += blk
                    strata_scaled["pawns"][pawns] += blk
                    strata_scaled["minOpp"][moc] += blk
                    strata_scaled["caps_proms"][(caps, proms)] += blk
                    strata_scaled["caps_pawns"][(caps, pawns)] += blk
                    strata_scaled["tot_proms_pawns"][(tot, proms, pawns)] += blk

                    for b1, wb1 in w_by_b:
                        c_b1 = coeff * wb1
                        for b2, wb2 in bs["by_b"]:
                            v = c_b1 * wb2
                            strata_scaled["bishops"][b1 + b2] += v
                            strata_scaled["caps_bishops"][(caps, b1 + b2)] += v
                    for q1, wq1 in w_by_q:
                        c_q1 = coeff * wq1
                        for q2, wq2 in bs["by_q"]:
                            v = c_q1 * wq2
                            strata_scaled["queens"][q1 + q2] += v
                            strata_scaled["caps_queens"][(caps, q1 + q2)] += v
                    for s1, ws1 in w_by_sl:
                        c_s1 = coeff * ws1
                        for s2, ws2 in bs["by_sl"]:
                            v = c_s1 * ws2
                            strata_scaled["sliders"][s1 + s2] += v
                            strata_scaled["caps_sliders"][(caps, s1 + s2)] += v

            if ep == 0:
                wtm_cases_scaled[case_key] = case_tot_s
                stm_scaled[0] += case_tot_s
                stm_scaled[1] += case_tot_s
            else:
                if wtm:
                    wtm_cases_scaled[case_key] = case_tot_s
                stm_scaled[si] += case_tot_s

    assert stm_scaled[0] == stm_scaled[1], "WTM != BTM mismatch"
    assert stm_scaled[0] % F15_SQ == 0
    btm_total = stm_scaled[1] // F15_SQ
    wtm_cases = {}
    for k, v in wtm_cases_scaled.items():
        assert v % F15_SQ == 0, f"Case {k} not exact multiple of F15^2"
        wtm_cases[k] = v // F15_SQ

    strata = {}
    for name, d in strata_scaled.items():
        sd = {}
        for k, v in d.items():
            assert v % F15_SQ == 0, f"{name}[{k}] not exact multiple of F15^2"
            sd[k] = v // F15_SQ
        strata[name] = sd

    total_N = sum(wtm_cases.values()) + btm_total
    elapsed = time.time() - t0
    return total_N, wtm_cases, btm_total, strata, elapsed


def verify_against_tromp(total_N, wtm_cases, btm_total):
    assert total_N == N_CPR_EXPECTED, f"Total mismatch: {total_N} != {N_CPR_EXPECTED}"
    assert sum(wtm_cases.values()) == btm_total, "WTM != BTM mismatch"
    ref_path = "experiments/015-bishop-colour-count/tromp_case_values_js.txt"
    with open(ref_path, encoding="utf-8") as f:
        line = f.readline().strip()
    parts = line.split()[1:]
    ref = {}
    for p in parts:
        k, v = p.split(":")
        ref[k] = int(v)
    assert len(ref) == 18
    for k, v in ref.items():
        assert wtm_cases[k] == v, f"Case {k} mismatch: {wtm_cases[k]} != {v}"
    return True


def main():
    total_N, wtm_cases, btm_total, strata, elapsed = compute_exact_strata()
    verify_against_tromp(total_N, wtm_cases, btm_total)
    print(f"COMPUTED exact Tromp cpr tables in {elapsed:.2f} s.")
    print(f"Total N = {total_N} (exact match to cpr: {total_N == N_CPR_EXPECTED})")
    print(f"WTM = BTM = {btm_total}; all 18 WTM case values match tromp_case_values_js.txt digit-for-digit.")
    for name, d in strata.items():
        assert sum(d.values()) == total_N, f"Sum mismatch in {name}"
        print(f"  partition {name:16s}: {len(d):4d} strata, exact sum verified.")

    for name in ("case18", "caps", "proms", "pawns", "minOpp", "bishops", "queens", "sliders"):
        print(f"\n--- Exact stratum weights W_h = N_h / N for '{name}' ---")
        for k in sorted(strata[name].keys()):
            v = strata[name][k]
            w = v / total_N
            if w >= 1e-4 or name in ("case18", "minOpp"):
                print(f"  {str(k):>6s}: W_h = {w:10.6f}  (N_h = {v:.6e})")

    out_json = {
        "N": str(total_N),
        "wtm_cases": {k: str(v) for k, v in wtm_cases.items()},
        "strata": {
            name: {str(k): str(v) for k, v in sorted(d.items(), key=lambda kv: str(kv[0]))}
            for name, d in strata.items()
        },
    }
    out_path = "experiments/030-sampling-design/cpr_exact_strata.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_json, f, indent=1)
    print(f"\nSaved exact integer stratum sizes to {out_path}")


if __name__ == "__main__":
    main()
