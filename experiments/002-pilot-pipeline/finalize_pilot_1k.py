"""Verify all 50 texelutil proof games from Experiment 002 in python-chess and compute the complete
1,000-position Horvitz-Thompson estimate and 95% confidence interval."""

import csv
import json
import math
from pathlib import Path
import chess

N_CPR = 8726713169886222032347729969256422370854716254
N_HEAD = 8727878536878208144190883427864082859392620550
Z95 = 1.959963984540054

PILOT_DIR = Path("experiments/002-pilot-pipeline")


def parse_texel_san(board: chess.Board, tok: str) -> chess.Move:
    # Texel writes promotions without '=' (e.g. d8R, gxf1Q); normalize to standard SAN if needed
    clean = tok.rstrip("+#!?")
    if len(clean) >= 3 and clean[-1] in "QRBN" and clean[-2] in "18" and "=" not in clean:
        norm = clean[:-1] + "=" + clean[-1]
    else:
        norm = clean
    return board.parse_san(norm)


def main():
    # Load original 1,000 sampled rows
    rows = []
    with (PILOT_DIR / "sample_1000.tsv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            rows.append(row)
    assert len(rows) == 1000

    # Parse texel_79_out.txt
    texel_map = {}
    verified_legal = 0
    texel_illegal_reasons = {}
    ep_legal_count = 0

    for line in (PILOT_DIR / "texel_79_out.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        fen6 = " ".join(parts[:6])
        fen4 = " ".join(parts[:4])
        verdict = parts[6]
        if verdict == "legal:":
            assert parts[7] == "proof:", f"Unexpected legal format: {line}"
            moves = parts[8:]
            board = chess.Board()
            for ply, tok in enumerate(moves):
                mv = parse_texel_san(board, tok)
                assert mv in board.legal_moves, f"Illegal move {tok} at ply {ply}"
                board.push(mv)
            got_fen4 = " ".join(board.fen(en_passant="legal").split()[:4])
            assert got_fen4 == fen4, f"FEN mismatch: got {got_fen4!r}, expected {fen4!r}"
            verified_legal += 1
            if parts[3] != "-":
                ep_legal_count += 1
            texel_map[fen6] = ("legal", f"texelutil proof verified in python-chess ({len(moves)} plies)")
        elif verdict == "illegal:":
            reason = " ".join(parts[7:])
            texel_illegal_reasons[reason] = texel_illegal_reasons.get(reason, 0) + 1
            texel_map[fen6] = ("illegal", f"texelutil: {reason}")
        else:
            texel_map[fen6] = ("unknown", " ".join(parts[6:]))

    # Merge into final 1,000 classifications
    n_legal = 0
    n_illegal = 0
    n_unknown = 0
    legal_mults = {}
    weights = []
    final_rows = []
    reason_counts = {}

    for row in rows:
        fen6 = row["fen"]
        mult = int(row["mult"])
        status = row["status"]
        reason = row["reason"]
        if status == "unknown":
            assert fen6 in texel_map, f"Missing texel result for {fen6}"
            status, reason = texel_map[fen6]
        final_rows.append({**row, "status": status, "reason": reason})
        key = f"{status}: {reason.split(' (')[0]}"
        reason_counts[key] = reason_counts.get(key, 0) + 1
        if status == "legal":
            n_legal += 1
            legal_mults[mult] = legal_mults.get(mult, 0) + 1
            weights.append(1.0 / mult)
        elif status == "illegal":
            n_illegal += 1
        else:
            n_unknown += 1

    # Write final merged TSV
    with (PILOT_DIR / "sample_1000_resolved.tsv").open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=["idx", "rank", "fen", "mult", "status", "reason"], delimiter="\t")
        w.writeheader()
        w.writerows(final_rows)

    # Horvitz-Thompson estimator (exact sample variance matching Tromp estimate.pl)
    n = len(rows)
    mu = sum(weights) / n
    var = ((n - n_legal) * (0.0 - mu) ** 2 + sum((w - mu) ** 2 for w in weights)) / (n - 1)
    se = math.sqrt(var / n)

    est = mu * N_CPR
    sd_est = se * N_CPR
    hw = Z95 * sd_est
    ci_lo = est - hw
    ci_hi = est + hw
    avg_inv_mult = (sum(weights) / n_legal) if n_legal else 0.0

    summary = {
        "n": n,
        "legal": n_legal,
        "python_chess_verified_legal": verified_legal,
        "illegal": n_illegal,
        "unknown": n_unknown,
        "ep_legal_count": ep_legal_count,
        "legal_mults": legal_mults,
        "avg_inv_mult": avg_inv_mult,
        "texel_illegal_reasons": texel_illegal_reasons,
        "mu_over_N": mu,
        "se_over_N": se,
        "estimate_L_rank": est,
        "se_L_rank": sd_est,
        "ci95_halfwidth": hw,
        "ci95_lo": ci_lo,
        "ci95_hi": ci_hi,
        "max_omitted_EP_upper_bound": N_HEAD - N_CPR,
    }
    (PILOT_DIR / "pilot_1k_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=== EXPERIMENT 002 COMPLETE 1,000-POSITION PILOT (RESOLVED WITH texelutil + python-chess) ===")
    print(f"Total sampled: {n} | legal: {n_legal} (python-chess verified: {verified_legal}/{n_legal}) | illegal: {n_illegal} | unknown: {n_unknown}")
    print(f"Legal EP positions: {ep_legal_count} | Multiplicity histogram: {legal_mults} | avg(1/m) = {avg_inv_mult:.6f}")
    print(f"texelutil illegal breakdown (29): {texel_illegal_reasons}")
    print(f"\nHorvitz-Thompson estimate (L_rank on N_cpr):")
    print(f"  Estimate : {est:.6e}")
    print(f"  Std Err  : {sd_est:.6e}")
    print(f"  95% CI   : [{ci_lo:.6e}, {ci_hi:.6e}]  (+- {hw:.6e})")
    print(f"  Osterlund benchmark 4.823692e+44 inside CI? {ci_lo <= 4.823692e44 <= ci_hi}")


if __name__ == "__main__":
    main()
