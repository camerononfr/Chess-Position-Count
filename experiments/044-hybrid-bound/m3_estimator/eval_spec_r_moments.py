"""Milestone 3 (experiments/044-hybrid-bound/m3_estimator):
Evaluate exact SPEC_R.md predicates (R_BC, R_0, R_0A, R_1, R_2) on saved read-only data:
  1. Tromp 1M (sortedRnd1mFENs + feat1m.tsv.gz + Texel.out.94903)
  2. Pilot 1e7 chunks 0..9 (83,053 cprgen static survivors: gen/c*.surv.tsv + s1/c*.s1.txt)
     -> measures EXACT overlap of SPEC_R.md's Mode A with cprgen static survivors and S1 candidates!

FORBIDDEN: Never reads or touches D:\\tools\\runs\\big9e8.
Usage: D:\\tools\\venv\\Scripts\\python.exe -B -I eval_spec_r_moments.py
"""
from __future__ import annotations

import collections
import gzip
import json
import math
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
OUT_DIR = REPO / "experiments" / "044-hybrid-bound" / "m3_estimator"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
FEAT1M_GZ = REPO / "experiments" / "013-illegality-causes" / "feat1m.tsv.gz"
FENS1M = REPO / "external" / "ChessPositionRanking" / "sortedRnd1mFENs"
TEXEL1M = REPO / "external" / "ChessPositionRanking" / "Texel.out.94903"

N_CPR = 8726713169886222032347729969256422370854716254

# SPEC_R.md Section 2.3: 7-role 5-bit masks
ROLE_MASK = {
    "": 30,
    "WB": 25,
    "W": 10,
    "B": 20,
    "WW": 8,
    "WWB": 8,
    "WBW": 8,
    "BB": 16,
    "WBB": 16,
    "BWB": 16,
}

# Precompute pair cost-1 compatibility over the 7 distinct masks
ALL_MASKS = (30, 25, 10, 20, 8, 16, 0)
PAIR_COST1 = {}
for ml in ALL_MASKS:
    for mr in ALL_MASKS:
        ok = (
            ((ml & 4) and (mr & 8))
            or ((mr & 4) and (ml & 8))
            or ((ml & 2) and (mr & 16))
            or ((mr & 2) and (ml & 16))
        )
        PAIR_COST1[(ml, mr)] = bool(ok)


def mode_a_mink(masks: tuple[int, ...]) -> int:
    """Exact SPEC_R.md Section 2.3 Mode A minK(rho_0..rho_7) in {0..6}."""
    dp = [99] * 9
    dp[0] = 0
    for i in range(1, 9):
        # l = 1
        m = masks[i - 1]
        if m & 1:
            v = dp[i - 1]
            if v < dp[i]:
                dp[i] = v
        elif m & 6:
            v = dp[i - 1] + 1
            if v < dp[i]:
                dp[i] = v
        # l = 2
        if i >= 2:
            c2 = 1 if PAIR_COST1[(masks[i - 2], m)] else 2
            v = dp[i - 2] + c2
            if v < dp[i]:
                dp[i] = v
        # l >= 3: cost = l - 1
        for l in range(3, i + 1):
            v = dp[i - l] + (l - 1)
            if v < dp[i]:
                dp[i] = v
    return dp[8]


# Direction vectors for 8 rays from s_k
ORTH_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAG_DIRS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KNIGHT_OFFS = ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1))
SWAP_CASE = str.maketrans("KQRBNPkqrbnp", "kqrbnpKQRBNP")


def parse_fen4_wtm_norm(fen4: str) -> tuple[list[str], str, str]:
    """Parse 4-field FEN and WTM-normalize via exact SPEC_R.md flip if stm == 'b'.
    Returns (board[64] indexed r*8+f with r=0..7 for rank 1..8, castle_str, ep_str).
    """
    parts = fen4.split()
    placement, stm, castle, ep = parts[0], parts[1], parts[2], parts[3]
    board = ["."] * 64
    r = 7
    f = 0
    for ch in placement:
        if ch == "/":
            r -= 1
            f = 0
        elif "1" <= ch <= "8":
            f += ord(ch) - 48
        else:
            board[r * 8 + f] = ch
            f += 1
    if stm == "w":
        return board, castle, ep

    # Apply exact SPEC_R.md flip involution
    nb = ["."] * 64
    for rr in range(8):
        nr = 7 - rr
        base_o = rr * 8
        base_n = nr * 8
        for ff in range(8):
            ch = board[base_o + ff]
            if ch != ".":
                nb[base_n + ff] = ch.translate(SWAP_CASE)
    if castle == "-":
        nc = "-"
    else:
        cs = ""
        if "k" in castle:
            cs += "K"
        if "q" in castle:
            cs += "Q"
        if "K" in castle:
            cs += "k"
        if "Q" in castle:
            cs += "q"
        nc = cs if cs else "-"
    if ep == "-":
        nep = "-"
    else:
        nep = ep[0] + str(9 - int(ep[1]))
    return nb, nc, nep


def eval_spec_r(fen4: str) -> tuple[bool, bool, bool, bool, bool, bool]:
    """Evaluate (in_RBC, in_R0, in_R0A, in_R1, in_R2, modea_pass) exactly per SPEC_R.md."""
    b, castle, ep = parse_fen4_wtm_norm(fen4)

    wk = bk = -1
    wP = wQ = wR = wLB = wDB = wN = 0
    bP = bQ = bR = bLB = bDB = bN = 0

    for sq, ch in enumerate(b):
        if ch == ".":
            continue
        r = sq >> 3
        f = sq & 7
        # SPEC_R.md 1.1: light iff (f + r_1based) % 2 == 0 -> (f + r + 1) % 2 == 0 -> ((f + r) & 1) == 1
        light = ((f + r) & 1) == 1
        if ch == "K":
            if wk != -1:
                return (False, False, False, False, False, False)
            wk = sq
        elif ch == "k":
            if bk != -1:
                return (False, False, False, False, False, False)
            bk = sq
        elif ch == "P":
            if r == 0 or r == 7:
                return (False, False, False, False, False, False)
            wP += 1
        elif ch == "p":
            if r == 0 or r == 7:
                return (False, False, False, False, False, False)
            bP += 1
        elif ch == "Q":
            wQ += 1
        elif ch == "q":
            bQ += 1
        elif ch == "R":
            wR += 1
        elif ch == "r":
            bR += 1
        elif ch == "B":
            if light:
                wLB += 1
            else:
                wDB += 1
        elif ch == "b":
            if light:
                bLB += 1
            else:
                bDB += 1
        elif ch == "N":
            wN += 1
        elif ch == "n":
            bN += 1

    if wk == -1 or bk == -1:
        return (False, False, False, False, False, False)

    # Castling fixed squares
    if ("K" in castle or "Q" in castle) and b[4] != "K":
        return (False, False, False, False, False, False)
    if "K" in castle and b[7] != "R":
        return (False, False, False, False, False, False)
    if "Q" in castle and b[0] != "R":
        return (False, False, False, False, False, False)
    if ("k" in castle or "q" in castle) and b[60] != "k":
        return (False, False, False, False, False, False)
    if "k" in castle and b[63] != "r":
        return (False, False, False, False, False, False)
    if "q" in castle and b[56] != "r":
        return (False, False, False, False, False, False)

    # EP structure (WTM -> rank 6 -> r=5)
    if ep != "-":
        bf = ord(ep[0]) - 97
        if ep[1] != "6":
            return (False, False, False, False, False, False)
        if b[4 * 8 + bf] != "p" or b[5 * 8 + bf] != "." or b[6 * 8 + bf] != ".":
            return (False, False, False, False, False, False)
        has_cap = (bf > 0 and b[4 * 8 + bf - 1] == "P") or (bf < 7 and b[4 * 8 + bf + 1] == "P")
        if not has_cap:
            return (False, False, False, False, False, False)

    # C19 bishop-colour army feasibility (F), (G), (O)
    wTot = 1 + wP + wQ + wR + wLB + wDB + wN
    bTot = 1 + bP + bQ + bR + bLB + bDB + bN
    c = 32 - wTot - bTot
    Wp = max(0, wQ - 1) + max(0, wR - 2) + max(0, wLB - 1) + max(0, wDB - 1) + max(0, wN - 2)
    Bp = max(0, bQ - 1) + max(0, bR - 2) + max(0, bLB - 1) + max(0, bDB - 1) + max(0, bN - 2)
    if wP + Wp > 8 or bP + Bp > 8:
        return (False, False, False, False, False, False)
    maxuwp = (8 - bP - Bp) + c - Wp
    maxubp = (8 - wP - Wp) + c - Bp
    if maxuwp < 0 or maxubp < 0:
        return (False, False, False, False, False, False)
    minopp = max(0, (wP + Wp) + (bP + Bp) - 8 - c)

    # Per-file pawn columns (rank 2..7 -> r=1..6) for O(x) and Mode A masks
    O_files = 0
    masks = []
    for f in range(8):
        col_chars = []
        seen_w = False
        has_opp = False
        for r in range(1, 7):
            ch = b[r * 8 + f]
            if ch == "P":
                col_chars.append("W")
                seen_w = True
            elif ch == "p":
                col_chars.append("B")
                if seen_w:
                    has_opp = True
        if has_opp:
            O_files += 1
        masks.append(ROLE_MASK.get("".join(col_chars), 0))

    if O_files < minopp:
        return (False, False, False, False, False, False)

    # Passed R_BC!
    modea_pass = mode_a_mink(tuple(masks)) <= c

    # Local checks on Black king bk
    fk, rk = bk & 7, bk >> 3
    fK, rK = wk & 7, wk >> 3
    if max(abs(fK - fk), abs(rK - rk)) <= 1:
        return (True, False, False, False, False, modea_pass)
    # Local White pawn check
    if rk >= 2:
        if fk > 0 and b[(rk - 1) * 8 + (fk - 1)] == "P":
            return (True, False, False, False, False, modea_pass)
        if fk < 7 and b[(rk - 1) * 8 + (fk + 1)] == "P":
            return (True, False, False, False, False, modea_pass)
    # Local White knight check
    for df, dr in KNIGHT_OFFS:
        nf, nr = fk + df, rk + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and b[nr * 8 + nf] == "N":
            return (True, False, False, False, False, modea_pass)
    # Local adjacent White slider checks
    for df, dr in ORTH_DIRS:
        nf, nr = fk + df, rk + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and b[nr * 8 + nf] in ("Q", "R"):
            return (True, False, False, False, False, modea_pass)
    for df, dr in DIAG_DIRS:
        nf, nr = fk + df, rk + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and b[nr * 8 + nf] in ("Q", "B"):
            return (True, False, False, False, False, modea_pass)

    # Passed R_0!
    in_R0A = modea_pass

    # Distant checks on case 000 only (per SPEC_R.md Sections 2.4 & 2.5)
    is_case000 = (castle == "-" and ep == "-")
    k_far_zero = True
    if is_case000:
        for df, dr in ORTH_DIRS:
            nf, nr = fk + df, rk + dr
            d = 1
            while 0 <= nf < 8 and 0 <= nr < 8:
                ch = b[nr * 8 + nf]
                if ch != ".":
                    if d >= 2 and ch in ("Q", "R"):
                        k_far_zero = False
                    break
                nf += df
                nr += dr
                d += 1
            if not k_far_zero:
                break
        if k_far_zero:
            for df, dr in DIAG_DIRS:
                nf, nr = fk + df, rk + dr
                d = 1
                while 0 <= nf < 8 and 0 <= nr < 8:
                    ch = b[nr * 8 + nf]
                    if ch != ".":
                        if d >= 2 and ch in ("Q", "B"):
                            k_far_zero = False
                        break
                    nf += df
                    nr += dr
                    d += 1
                if not k_far_zero:
                    break

    in_R1 = k_far_zero
    in_R2 = in_R1 and in_R0A
    return (True, True, in_R0A, in_R1, in_R2, modea_pass)


def eval_on_tromp_1m() -> dict:
    texel = {}
    with open(TEXEL1M, "r", encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) >= 7:
                fen6 = " ".join(p[:6])
                texel[fen6] = "legal" if p[6] == "legal:" else "texel:" + " ".join(p[7:10]).split(":")[0]

    names = ("R_BC", "R_0", "R_0A", "R_1", "R_2")
    # Track: raw count, sum(1/m_cpr), sum(1/m_cpr^2), legal fails, static_surv overlap
    raw = {k: 0 for k in names}
    sw = {k: 0.0 for k in names}
    sw2 = {k: 0.0 for k in names}
    leg_fail = {k: 0 for k in names}
    stat_raw = {k: 0 for k in names}
    stat_w = {k: 0.0 for k in names}
    s6_tot_raw = 0
    s6_tot_w = 0.0
    s6_modea_fail_raw = 0
    s6_modea_fail_w = 0.0
    s6_modea_fail_reasons = collections.Counter()
    n_legal = 0

    with open(FENS1M, "r", encoding="utf-8") as ff, gzip.open(FEAT1M_GZ, "rt", encoding="utf-8") as gf:
        hdr = gf.readline().rstrip("\n").split("\t")
        H = {h: i for i, h in enumerate(hdr)}
        i_mult = H["mult"]
        i_tromp = H["tromp"]
        rule_cols = [H[c] for c in ("adjK", "ntmChk", "tm3", "trompDbl", "epBad", "cornerB", "budTrapped", "pawnCap", "retro1")]

        for f_line, g_line in zip(ff, gf):
            fen6 = f_line.split("\t")[0].strip()
            r = g_line.rstrip("\n").split("\t")
            m = int(r[i_mult])
            w = 1.0 / m
            w2 = w * w
            tr = r[i_tromp]
            st = "static" if tr.startswith("Illegal") else texel[fen6]
            is_legal = (st == "legal")
            if is_legal:
                n_legal += 1
            is_s6 = all(int(r[c]) != 1 for c in rule_cols)

            fen4 = " ".join(fen6.split()[:4])
            in_RBC, in_R0, in_R0A, in_R1, in_R2, ma_pass = eval_spec_r(fen4)
            flags = (in_RBC, in_R0, in_R0A, in_R1, in_R2)
            for name, fl in zip(names, flags):
                if fl:
                    raw[name] += 1
                    sw[name] += w
                    sw2[name] += w2
                    if is_s6:
                        stat_raw[name] += 1
                        stat_w[name] += w
                elif is_legal:
                    leg_fail[name] += 1

            if is_s6:
                s6_tot_raw += 1
                s6_tot_w += w
                if not ma_pass:
                    s6_modea_fail_raw += 1
                    s6_modea_fail_w += w
                    s6_modea_fail_reasons[st] += 1

    out = {"n": 1_000_000, "n_legal": n_legal, "sets": {}}
    for name in names:
        d1_est = N_CPR * (sw[name] / 1e6)
        se = N_CPR * math.sqrt((sw2[name] / 1e6 - (sw[name] / 1e6) ** 2) / 1e6)
        out["sets"][name] = {
            "raw_1m": raw[name],
            "sum_inv_m": sw[name],
            "d1_est": d1_est,
            "d1_se": se,
            "legal_fails": leg_fail[name],
            "s6_overlap_raw": stat_raw[name],
            "s6_overlap_w": stat_w[name],
            "p_s6_in_R": stat_w[name] / sw[name],
        }
    out["p_acc_R2_from_R0A_1m"] = sw["R_2"] / sw["R_0A"]
    out["p_acc_R1_from_R0_1m"] = sw["R_1"] / sw["R_0"]
    out["s6_tot_raw"] = s6_tot_raw
    out["s6_tot_w"] = s6_tot_w
    out["s6_modea_fail_raw"] = s6_modea_fail_raw
    out["s6_modea_fail_w"] = s6_modea_fail_w
    out["s6_modea_fail_frac_d1"] = s6_modea_fail_w / s6_tot_w
    out["s6_modea_fail_reasons"] = dict(s6_modea_fail_reasons)
    return out


def eval_on_pilot_10chunks() -> dict:
    """Evaluate SPEC_R.md Mode A directly on all 83,053 cprgen static survivors of pilot1e7 chunks 0..9."""
    tot_surv = 0
    tot_cand = 0
    tot_s1_ill = 0
    modea_rej_surv = 0
    modea_rej_cand = 0
    modea_rej_ill = 0
    w_surv = 0.0
    w_cand = 0.0
    w_modea_pass_surv = 0.0
    r2_rej_cand = 0
    reasons_rej = collections.Counter()

    for c in range(10):
        surv_p = PILOT_DIR / "gen" / f"c{c:06d}.surv.tsv"
        s1_p = PILOT_DIR / "s1" / f"c{c:06d}.s1.txt"
        with open(surv_p, "r", encoding="utf-8") as fs, open(s1_p, "r", encoding="utf-8") as f1:
            for ls, l1 in zip(fs, f1):
                ps = ls.rstrip("\r\n").split("\t")
                fen4 = ps[2]
                m_cpr = int(ps[4])
                w = 1.0 / m_cpr
                p1 = l1.split()
                st = p1[6].rstrip(":")
                is_cand = (st != "illegal")
                reason = "cand" if is_cand else " ".join(p1[7:11])

                in_RBC, in_R0, in_R0A, in_R1, in_R2, ma_pass = eval_spec_r(fen4)
                tot_surv += 1
                w_surv += w
                if is_cand:
                    tot_cand += 1
                    w_cand += w
                    if not in_R2:
                        r2_rej_cand += 1
                else:
                    tot_s1_ill += 1

                if ma_pass:
                    w_modea_pass_surv += w
                else:
                    modea_rej_surv += 1
                    if is_cand:
                        modea_rej_cand += 1
                    else:
                        modea_rej_ill += 1
                        reasons_rej[reason] += 1

    return {
        "chunks": "0..9",
        "tot_surv": tot_surv,
        "tot_cand": tot_cand,
        "tot_s1_ill": tot_s1_ill,
        "modea_rej_surv": modea_rej_surv,
        "modea_rej_surv_pct": 100.0 * modea_rej_surv / tot_surv,
        "modea_rej_s1_ill": modea_rej_ill,
        "modea_rej_s1_ill_pct": 100.0 * modea_rej_ill / tot_s1_ill,
        "modea_rej_cand": modea_rej_cand,
        "r2_rej_cand": r2_rej_cand,
        "d1_surv_remaining_frac": w_modea_pass_surv / w_surv,
        "d1_theta_in_R2_before_N1N4": w_cand / w_modea_pass_surv,
        "top_reasons_rej": dict(reasons_rej.most_common(10)),
    }


def main() -> None:
    r1m = eval_on_tromp_1m()
    rp10 = eval_on_pilot_10chunks()
    out = {"tromp1m_spec_r": r1m, "pilot10_spec_r": rp10}
    (OUT_DIR / "spec_r_moments.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print("=== SPEC_R.md EXACT PREDICATE EVALUATION ON TROMP 1M & PILOT1e7 CHUNKS 0..9 (COMPUTED) ===")
    print()
    print("1. TROMP 1M (1,000,000 draws; 56,011 proven legal):")
    print(f"   {'Set':<8s} {'Raw1M':>8s} {'Sum(1/m)':>10s} {'D1_Est':>12s} {'SE':>10s} {'LegFail':>8s} {'p(S6|R)':>9s}")
    for name in ("R_BC", "R_0", "R_0A", "R_1", "R_2"):
        d = r1m["sets"][name]
        print(
            f"   {name:<8s} {d['raw_1m']:8d} {d['sum_inv_m']:10.2f} {d['d1_est']:12.5e} "
            f"{d['d1_se']:10.3e} {d['legal_fails']:8d} {d['p_s6_in_R']:9.5f}"
        )
    print(f"   Acceptance rate p_acc(R_2 | R_0A) = {r1m['p_acc_R2_from_R0A_1m']:.5f} "
          f"(expected walks/draw = {1.0/r1m['p_acc_R2_from_R0A_1m']:.4f})")
    print(f"   Acceptance rate p_acc(R_1 | R_0)  = {r1m['p_acc_R1_from_R0_1m']:.5f} "
          f"(expected walks/draw = {1.0/r1m['p_acc_R1_from_R0_1m']:.4f})")
    print(f"   Mode A rejections among 1M S6_all_static ({r1m['s6_tot_raw']:,}): "
          f"{r1m['s6_modea_fail_raw']:,} ({100*r1m['s6_modea_fail_frac_d1']:.2f}% D1 mass); "
          f"by status: {r1m['s6_modea_fail_reasons']}")

    print()
    print("2. PILOT 1e7 CHUNKS 0..9 (83,053 cprgen static survivors, 56,321 S1 candidates, 26,732 S1 illegals):")
    print(f"   R_2 false exclusions on S1 candidates : {rp10['r2_rej_cand']} / {rp10['tot_cand']:,} (Mode A: {rp10['modea_rej_cand']})")
    print(f"   Mode A rejects {rp10['modea_rej_surv']:,} / {rp10['tot_surv']:,} ({rp10['modea_rej_surv_pct']:.2f}%) of cprgen survivors "
          f"= {rp10['modea_rej_s1_ill']:,} / {rp10['tot_s1_ill']:,} ({rp10['modea_rej_s1_ill_pct']:.2f}%) of S1 illegals!")
    print(f"   Distinct-D1 static survivors remaining inside R_2: {100*rp10['d1_surv_remaining_frac']:.2f}% "
          f"(raises pre-N1N4 theta from 67.94% -> {100*rp10['d1_theta_in_R2_before_N1N4']:.2f}%!)")
    print(f"   Mode A rejected S1 reasons: {rp10['top_reasons_rej']}")
    assert rp10["r2_rej_cand"] == 0
    assert all(r1m["sets"][k]["legal_fails"] == 0 for k in ("R_BC", "R_0", "R_0A", "R_1", "R_2"))
    print("ALL SPEC_R.md ZERO-FALSE-EXCLUSION CHECKS PASSED.")


if __name__ == "__main__":
    main()
