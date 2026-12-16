"""Own Python re-derivation of Tromp's counting formula (CountChess.hs at e7882b7), used to
(a) recompute N_HEAD, N_CPR(formula with only the cpr-representable EP-file cases) and DeltaN,
(b) get exact DeltaU marginals (by minOpp and by castling case) for a uniformity test of the
    004 sampler's 10k draws.
Usage: python -I exact_counts.py [all_draws.json]
"""
import json
import math
import sys
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from math import comb, factorial


def armies(fixr, fixp):
    ur = 2 - fixr
    k = ur // 2
    np0 = 8 - fixp
    for q in range(0, 2 + np0):
        np1 = np0 - max(q - 1, 0)
        for r in range(0, ur + np1 + 1):
            np2 = np1 - max(r - ur, 0)
            for b in range(0, 3 + np2):
                np3 = np2 - max(b - 2, 0)
                for n in range(0, 3 + np3):
                    np4 = np3 - max(n - 2, 0)
                    proms = np0 - np4
                    for p in range(0, np4 + 1):
                        yield (k + q + r + b + n, p, proms,
                               factorial(k) * factorial(q) * factorial(r) * factorial(b) * factorial(n))


def grouped(fixr, fixp):
    g = defaultdict(Fraction)  # (pcs, p, proms) -> sum 1/prod
    for pcs, p, proms, prod in armies(fixr, fixp):
        g[(pcs, p, proms)] += Fraction(1, prod)
    return g


MOPPS = {}


def mopps(p, s, n):
    if (p, s, n) in MOPPS:
        return MOPPS[(p, s, n)]
    if p == 0:
        v = 1 if s == 0 else 0
    elif n == 0 or s < 0:
        v = 0
    else:
        v = mopps(p, s, n - 1) + sum((5 - i) * mopps(p - 1, s - i, n - 1) for i in range(0, min(s, 4) + 1))
    MOPPS[(p, s, n)] = v
    return v


def tri(n, k1, k2):
    if k1 < 0 or k2 < 0 or k1 + k2 > n:
        return 0
    return comb(n, k1) * comb(n - k1, k2)


def ff(n, k):
    return math.perm(n, k) if n >= 0 else 0


# EP-file cases (dopp, dw, db, ds, is_cpr) for White to move; wfile holds the capturer wEP on rank 5,
# bfile holds the just-moved bEP on rank 5 with ranks 6,7 empty.  Pairs written (black rank, white rank).
WFILE = [(0, 0, 0, 0, True),          # none
         (1, 0, 1, 0, True),          # (6,5)  ends at wEP
         (1, 0, 1, 1, True),          # (7,5)  ends at wEP, rank 6 sandwiched
         (1, 1, 1, 0, False),         # (7,6)  above wEP
         (1, 1, 1, 0, False),         # (4,3)
         (1, 1, 1, 0, False),         # (3,2)
         (1, 1, 1, 1, False)]         # (4,2)
BFILE = [(0, 0, 0, 0, True),          # none
         (1, 1, 0, 0, True),          # (5,4) starts at bEP
         (1, 1, 0, 1, True),          # (5,3)
         (1, 1, 0, 2, True),          # (5,2)
         (1, 1, 1, 0, False),         # (4,3)
         (1, 1, 1, 0, False),         # (3,2)
         (1, 1, 1, 1, False)]         # (4,2)


@lru_cache(maxsize=None)
def pawns_noep(wp, bp, opp):
    return sum(mopps(opp, s, 8) * tri(48 - 2 * opp - s, wp - opp, bp - opp) for s in range(0, 4 * opp + 1))


@lru_cache(maxsize=None)
def pawns_ep(wp, bp, opp, which):
    """which: 'full', 'cpr' (both EP-file choices cpr-representable) or 'delta' (full minus cpr)."""
    tot = 0
    for o1, w1, b1, s1, c1 in WFILE:
        for o2, w2, b2, s2, c2 in BFILE:
            is_cpr = c1 and c2
            if which == "cpr" and not is_cpr:
                continue
            if which == "delta" and is_cpr:
                continue
            dop, dw, db, ds = o1 + o2, w1 + w2, b1 + b2, s1 + s2
            if dop > opp or dw > wp or db > bp:
                continue
            o = opp - dop
            tot += sum(mopps(o, s, 6) * tri(44 - dw - db - 2 * o - ds - s, wp - dw - o, bp - db - o)
                       for s in range(0, 4 * o + 1))
    return tot


def count(fixwr, fixbr, fixp, which, by=None):
    np_ = 8 - fixp
    fixwk = 1 if fixwr else 0
    fixbk = 1 if fixbr else 0
    W, B = grouped(fixwr, fixp), grouped(fixbr, fixp)
    total = Fraction(0)
    for (wpcs, wp, wproms), wf in W.items():
        wpx = np_ - wp - wproms
        for (bpcs, bp, bproms), bf in B.items():
            bpx = np_ - bp - bproms
            caps = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr - wp - bp - wpcs - bpcs
            maxuwp = bpx + caps - wproms
            maxubp = wpx + caps - bproms
            if maxuwp < 0 or maxubp < 0:
                continue
            minopp = max(0, fixp + wp - maxuwp)
            space = 64 - 4 * fixp - fixwk - fixbk - fixwr - fixbr - wp - bp
            pw = pawns_noep(wp, bp, minopp) if fixp == 0 else pawns_ep(wp, bp, minopp, which)
            if pw == 0:
                continue
            v = wf * bf * pw * ff(space, wpcs + bpcs)
            total += v
            if by is not None:
                by[("minopp", minopp)] += v
    assert total.denominator == 1
    return int(total)


def multFR(fr):
    return 2 if fr == 1 else 1


def main():
    res = {}
    halves = {"full": 0, "cpr": 0}
    delta_by_castle = {}
    delta_by_minopp = defaultdict(int)
    delta_half = 0
    for fwr in range(3):
        for fbr in range(3):
            for ep in range(2):
                mul = multFR(fwr) * multFR(fbr) * (14 if ep else 1)
                if ep == 0:
                    c = count(fwr, fbr, 0, "full") * mul
                    halves["full"] += c
                    halves["cpr"] += c
                else:
                    cf = count(fwr, fbr, 1, "full") * mul
                    cc = count(fwr, fbr, 1, "cpr") * mul
                    by = defaultdict(Fraction)
                    cd = count(fwr, fbr, 1, "delta", by) * mul
                    assert cd == cf - cc
                    halves["full"] += cf
                    halves["cpr"] += cc
                    delta_half += cd
                    delta_by_castle[(fwr, fbr)] = cd
                    for k, v in by.items():
                        delta_by_minopp[k[1]] += int(v) * mul
    N_full, N_cpr = 2 * halves["full"], 2 * halves["cpr"]
    res["N_full_formula"] = str(N_full)
    res["N_cpr_formula"] = str(N_cpr)
    res["DeltaN_formula"] = str(N_full - N_cpr)
    res["DeltaN_check_2xdelta_half"] = str(2 * delta_half)
    res["delta_half_by_castle_case"] = {f"{k[0]},{k[1]}": str(v) for k, v in delta_by_castle.items()}
    res["delta_half_by_minopp"] = {str(k): str(v) for k, v in sorted(delta_by_minopp.items())}
    print("N_full (my formula)  =", N_full)
    print("N_cpr  (my formula)  =", N_cpr)
    print("DeltaN (my formula)  =", N_full - N_cpr)
    assert sum(delta_by_minopp.values()) == delta_half
    if len(sys.argv) > 1:
        draws = json.load(open(sys.argv[1]))
        sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
        from tromp_model import parse_fen, from_position_stats
        obs_mo, obs_c, obs_w = defaultdict(int), defaultdict(int), 0
        for d in draws:
            diag, stm, cm, ep, _, _ = parse_fen(d["fen"])
            st = from_position_stats(diag, stm, cm, ep)
            obs_mo[st["minopp"]] += 1
            fw, fb = (st["wfr"], st["bfr"]) if stm == "w" else (st["bfr"], st["wfr"])
            obs_c[(fw, fb)] += 1
            obs_w += stm == "w"
        n = len(draws)

        def chi2(obs, exp_frac, label):
            keys = sorted(set(obs) | set(exp_frac))
            # pool cells with expected < 5 into one
            stat, df, pooled_o, pooled_e = 0.0, -1, 0, 0.0
            rows = []
            for k in keys:
                e = n * float(exp_frac.get(k, 0))
                o = obs.get(k, 0)
                rows.append((k, o, round(e, 2)))
                if e < 5:
                    pooled_o += o
                    pooled_e += e
                    continue
                stat += (o - e) ** 2 / e
                df += 1
            if pooled_e > 0:
                stat += (pooled_o - pooled_e) ** 2 / pooled_e
                df += 1
            # p-value via regularized upper gamma (series), df>=1
            from math import exp, lgamma, log
            a, x = df / 2, stat / 2

            def gammainc_upper(a, x):
                if x < a + 1:
                    s, t, k = 1 / a, 1 / a, 1
                    while t > 1e-15 * s:
                        t *= x / (a + k)
                        s += t
                        k += 1
                    return 1 - s * exp(-x + a * log(x) - lgamma(a))
                # continued fraction
                b, c, d = x + 1 - a, 1e300, 1 / (x + 1 - a)
                h = d
                for i in range(1, 500):
                    an = -i * (i - a)
                    b += 2
                    d = an * d + b
                    d = 1 / d
                    c = b + an / c
                    h *= d * c
                return exp(-x + a * log(x) - lgamma(a)) * h
            p = gammainc_upper(a, x) if df > 0 else float("nan")
            print(f"{label}: chi2={stat:.3f} df={df} p={p:.4f}")
            for r in rows:
                print("   ", r)
            return {"chi2": stat, "df": df, "p": p, "rows": [[str(r[0]), r[1], r[2]] for r in rows]}

        exp_mo = {k: Fraction(v, delta_half) for k, v in delta_by_minopp.items()}
        exp_c = {k: Fraction(v, delta_half) for k, v in delta_by_castle.items()}
        res["uniformity_minopp"] = chi2(obs_mo, exp_mo, "minOpp distribution of draws vs exact DeltaU")
        res["uniformity_castle"] = chi2(obs_c, exp_c, "castling case (stm-side,other) of draws vs exact DeltaU")
        z = (obs_w - n / 2) / math.sqrt(n / 4)
        print(f"white-to-move draws: {obs_w}/{n} (z={z:.2f})")
        res["wtm"] = {"obs": obs_w, "n": n, "z": z}
    json.dump(res, open("exact_counts_result.json", "w"), indent=1)


if __name__ == "__main__":
    main()
