"""Item 5: recompute B_omit, B_mult, B_total (+SE) from raw DeltaU data, Tromp's 1M/2M estimates
from raw Texel.out files, and the corrected estimates. Own code.

Usage: python -I item5_estimator.py <texel_delta_out> <survivors.json> <item2_final.json> <Texel.out.94903> <Texel.out.95544>
m_full / m_cpr per survivor are taken from item2_final.json (native cpr where available)."""
import json
import math
import sys
from fractions import Fraction

N_CPR = 8726713169886222032347729969256422370854716254
N_HEAD = 8727878536878208144190883427864082859392620550
DN = N_HEAD - N_CPR
N_DELTA = 10_000


def mean_se(weights, n):
    """weights: list of Fractions for nonzero draws; the other n-len draws are 0.
    Returns exact mean and SE (unbiased sample variance / n)."""
    s = sum(weights, Fraction(0))
    mu = s / n
    ss = (n - len(weights)) * mu * mu + sum(((w - mu) ** 2 for w in weights), Fraction(0))
    var = ss / (n - 1)
    return mu, math.sqrt(var / n)


def tromp(paths, n):
    w = []
    for p in paths:
        for line in open(p, encoding="utf-8"):
            a = line.split()
            if len(a) < 7 or a[6] not in ("legal:", "illegal:"):
                continue
            if a[6] == "legal:":
                w.append(Fraction(1, int(a[5])))
    mu, se = mean_se(w, n)
    return {"n": n, "legal": len(w), "est": float(mu * N_CPR), "se": se * N_CPR,
            "hw95_1.96": 1.96 * se * N_CPR}


def main():
    tout, survp, i2p, t1, t2 = sys.argv[1:6]
    surv = json.load(open(survp))
    fen2sid = {s["fen"]: i for i, s in enumerate(surv)}
    i2 = json.load(open(i2p))["per_survivor"]
    m = {int(k): v for k, v in i2.items()}
    w_tot, w_omit, w_mult = [], [], []
    seen = set()
    nl = ni = 0
    for line in open(tout, encoding="utf-8"):
        a = line.split()
        sid = fen2sid[" ".join(a[:6])]
        seen.add(sid)
        if a[6] == "legal:":
            nl += 1
            mf, mc = m[sid]["m_full"], m[sid]["m_cpr"]
            w = Fraction(1, mf)
            w_tot.append(w)
            (w_omit if mc == 0 else w_mult).append(w)
        else:
            assert a[6] == "illegal:", line
            ni += 1
    assert len(seen) == len(surv) == nl + ni
    out = {"n_delta": N_DELTA, "DeltaN": str(DN), "legal": nl, "illegal": ni,
           "legal_m_cpr_0": len(w_omit), "legal_m_cpr_gt0": len(w_mult)}
    for name, w in [("B_omit", w_omit), ("B_mult", w_mult), ("B_total", w_tot)]:
        mu, se = mean_se(w, N_DELTA)
        out[name] = {"sum_weights": str(sum(w, Fraction(0))), "est": float(mu * DN), "se": se * DN,
                     "hw95_1.96": 1.96 * se * DN}
    T1 = tromp([t1], 1_000_000)
    T2 = tromp([t2], 1_000_000)
    T12 = tromp([t1, t2], 2_000_000)
    B = out["B_total"]
    for name, T in [("1M#1", T1), ("1M#2", T2), ("2M", T12)]:
        est = T["est"] + B["est"]
        se = math.hypot(T["se"], B["se"])
        out[name] = {"tromp": T, "corrected_est": est, "corrected_se": se,
                     "corrected_hw95_1.96": 1.96 * se,
                     "corrected_ci95": [est - 1.96 * se, est + 1.96 * se],
                     "relative_shift_pct": 100 * B["est"] / T["est"]}
    json.dump(out, open("item5_estimator_result.json", "w"), indent=1)
    print(f"DeltaU sample: n={N_DELTA} legal={nl} (m_cpr=0: {len(w_omit)}, m_cpr>0: {len(w_mult)}) illegal={ni}")
    for k in ["B_omit", "B_mult", "B_total"]:
        print(f"  {k:8s} = {out[k]['est']:.4e}  SE {out[k]['se']:.4e}  +-1.96SE {out[k]['hw95_1.96']:.4e}")
    for k in ["1M#1", "1M#2", "2M"]:
        o = out[k]
        print(f"  {k}: Tromp {o['tromp']['est']:.6e} +- {o['tromp']['hw95_1.96']:.6e} (legal {o['tromp']['legal']})"
              f" -> corrected {o['corrected_est']:.6e} +- {o['corrected_hw95_1.96']:.6e}"
              f"  CI [{o['corrected_ci95'][0]:.6e}, {o['corrected_ci95'][1]:.6e}]  shift +{o['relative_shift_pct']:.5f}%")


if __name__ == "__main__":
    main()
