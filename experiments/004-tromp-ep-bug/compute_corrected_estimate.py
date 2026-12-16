"""Verify all 89 DeltaU proof games in python-chess and compute the exact unbiased two-stratum
corrected Tromp 1M/2M estimators (accounting for BOTH omitted positions L_omit AND wrong multiplicities)."""

import json
import math
from pathlib import Path
import chess

N_CPR = 8726713169886222032347729969256422370854716254
N_HEAD = 8727878536878208144190883427864082859392620550
DELTA_N = N_HEAD - N_CPR
Z95 = 1.959963984540054

DIR = Path("experiments/004-tromp-ep-bug")


def parse_texel_san(board: chess.Board, tok: str) -> chess.Move:
    clean = tok.rstrip("+#!?")
    if len(clean) >= 3 and clean[-1] in "QRBN" and clean[-2] in "18" and "=" not in clean:
        norm = clean[:-1] + "=" + clean[-1]
    else:
        norm = clean
    return board.parse_san(norm)


def ht_stats(weights, n, scale):
    mu = sum(weights) / n
    var = ((n - len(weights)) * (0.0 - mu) ** 2 + sum((w - mu) ** 2 for w in weights)) / (n - 1)
    se = math.sqrt(var / n)
    return {
        "n": n,
        "hits": len(weights),
        "est": mu * scale,
        "se": se * scale,
        "hw95": Z95 * se * scale,
    }


def main():
    survivors = json.loads((DIR / "delta_10k_survivors.json").read_text(encoding="utf-8"))
    by_fen = {s["fen"]: s for s in survivors}

    verified = 0
    legal_total_weights = []   # 1 / m_full for every legal P in DeltaU -> unbiased for B_total = B_omit + B_mult
    legal_omit_weights = []    # 1 / m_delta (= 1 / m_full) for legal P with m_cpr == 0 -> unbiased for L_omit
    legal_mult_weights = []    # 1 / m_full for legal P with m_cpr > 0 -> unbiased for B_mult = sum (1 - m_cpr/m_full)
    legal_details = []
    illegal_reasons = {}

    for line in (DIR / "delta_10k_texel_out.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        fen6 = " ".join(parts[:6])
        fen4 = " ".join(parts[:4])
        verdict = parts[6]
        meta = by_fen[fen6]
        if verdict == "legal:":
            assert parts[7] == "proof:"
            moves = parts[8:]
            board = chess.Board()
            for tok in moves:
                mv = parse_texel_san(board, tok)
                assert mv in board.legal_moves
                board.push(mv)
            got_fen4 = " ".join(board.fen(en_passant="legal").split()[:4])
            assert got_fen4 == fen4, f"FEN mismatch: {got_fen4} vs {fen4}"
            assert board.has_legal_en_passant(), f"Expected legal EP on {fen4}"
            verified += 1

            m_full = meta["m_full"]
            m_cpr = meta["m_cpr"]
            m_delta = meta["m_delta"]
            assert m_delta == m_full - m_cpr and m_delta >= 1

            legal_total_weights.append(1.0 / m_full)
            if m_cpr == 0:
                legal_omit_weights.append(1.0 / m_delta)
            else:
                legal_mult_weights.append(1.0 / m_full)
            legal_details.append({
                "fen": fen6,
                "plies": len(moves),
                "minOpp": meta["minOpp"],
                "m_full": m_full,
                "m_cpr": m_cpr,
                "m_delta": m_delta,
            })
        elif verdict == "illegal:":
            reason = " ".join(parts[7:])
            illegal_reasons[reason] = illegal_reasons.get(reason, 0) + 1
        else:
            raise RuntimeError(f"Unexpected unknown line: {line}")

    n_delta = 10_000
    b_total = ht_stats(legal_total_weights, n_delta, float(DELTA_N))
    b_omit = ht_stats(legal_omit_weights, n_delta, float(DELTA_N))
    b_mult = ht_stats(legal_mult_weights, n_delta, float(DELTA_N))

    audit = json.loads((DIR / "tromp_2m_audit.json").read_text(encoding="utf-8"))

    def combine(label, orig_obj, cpr_obj):
        # Exact two-stratum estimator: L_corr = L_Tromp + B_total (exact unbiased for L = L_rank + L_omit)
        # Variance adds because U_cpr sample and DeltaU sample are independent!
        est_corr = orig_obj["est"] + b_total["est"]
        se_corr = math.hypot(orig_obj["seN"], b_total["se"])
        hw_corr = Z95 * se_corr
        # Also compute L_rank + L_omit (since 0 legal hits had m_cpr != m_full in 2M, cpr_obj == orig_obj here)
        est_rank_plus_omit = cpr_obj["est"] + b_omit["est"]
        se_rank_plus_omit = math.hypot(cpr_obj["seN"], b_omit["se"])
        return {
            "label": label,
            "orig_est": orig_obj["est"],
            "orig_se": orig_obj["seN"],
            "orig_hw95": orig_obj["hw95"],
            "corrected_two_stratum_est": est_corr,
            "corrected_two_stratum_se": se_corr,
            "corrected_two_stratum_hw95": hw_corr,
            "corrected_two_stratum_ci95": [est_corr - hw_corr, est_corr + hw_corr],
            "rank_plus_omit_est": est_rank_plus_omit,
            "rank_plus_omit_se": se_rank_plus_omit,
            "relative_shift_pct": (b_total["est"] / orig_obj["est"]) * 100.0,
            "bias_to_ci_halfwidth_ratio": b_total["est"] / orig_obj["hw95"],
        }

    c_1m1 = combine("Tromp 1M #1 (Texel.out.94903)", audit["sample1m_1"]["orig"], audit["sample1m_1"]["cprCorrected"])
    c_1m2 = combine("Tromp 1M #2 (Texel.out.95544)", audit["sample1m_2"]["orig"], audit["sample1m_2"]["cprCorrected"])
    c_2m  = combine("Tromp Combined 2M",             audit["combined_2m"]["orig"], audit["combined_2m"]["cprCorrected"])

    out = {
        "n_delta": n_delta,
        "DELTA_N": str(DELTA_N),
        "python_chess_verified_legal": verified,
        "legal_omitted_m_cpr_0": len(legal_omit_weights),
        "legal_wrong_mult_m_cpr_gt_0": len(legal_mult_weights),
        "illegal_reasons_texel": illegal_reasons,
        "B_total": b_total,
        "B_omit_L_omit": b_omit,
        "B_mult": b_mult,
        "corrected_estimates": [c_1m1, c_1m2, c_2m],
        "sample_verified_legal_omitted": [d for d in legal_details if d["m_cpr"] == 0][:5],
        "sample_verified_legal_wrong_mult": [d for d in legal_details if d["m_cpr"] > 0][:5],
    }
    (DIR / "corrected_estimate.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"=== DELTA_U (n={n_delta}) VERIFICATION & EXACT BIAS DECOMPOSITION ===")
    print(f"python-chess verified legal proof games: {verified} / {verified}")
    print(f"  of which m_cpr == 0 (genuinely omitted from cpr):       {len(legal_omit_weights)}")
    print(f"  of which m_cpr >  0 (rankable with wrong multiplicity): {len(legal_mult_weights)}")
    print(f"texelutil illegal reasons (234): {illegal_reasons}")
    print(f"\nUnbiased bias estimates (DeltaN = {float(DELTA_N):.6e}):")
    print(f"  B_omit  (= L_omit):     {b_omit['est']:.4e} +- {b_omit['hw95']:.4e} (SE {b_omit['se']:.4e})")
    print(f"  B_mult  (wrong mult):   {b_mult['est']:.4e} +- {b_mult['hw95']:.4e} (SE {b_mult['se']:.4e})")
    print(f"  B_total (B_omit+B_mult):{b_total['est']:.4e} +- {b_total['hw95']:.4e} (SE {b_total['se']:.4e})")
    print(f"  Rigorous deterministic bound: 0 <= B_total <= {float(DELTA_N):.6e}")
    print("\n=== CORRECTED TROMP 1M & 2M ESTIMATES (EXACT TWO-STRATUM UNBIASED ESTIMATOR) ===")
    for c in [c_1m1, c_1m2, c_2m]:
        print(f"\n[{c['label']}]")
        print(f"  Published (biased):  {c['orig_est']:.6e} +- {c['orig_hw95']:.6e}")
        print(f"  Corrected (unbiased):{c['corrected_two_stratum_est']:.6e} +- {c['corrected_two_stratum_hw95']:.6e}")
        print(f"  Corrected 95% CI:    [{c['corrected_two_stratum_ci95'][0]:.6e}, {c['corrected_two_stratum_ci95'][1]:.6e}]")
        print(f"  Shift: +{c['relative_shift_pct']:.5f}% ({c['bias_to_ci_halfwidth_ratio']*100:.3f}% of 95% CI half-width)")


if __name__ == "__main__":
    main()
