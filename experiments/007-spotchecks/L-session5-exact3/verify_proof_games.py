#!/usr/bin/env python3
"""
Independent Verifier V-K2 — Step 1:
Replay ALL 274 proof games in experiments/023-exact-3man-count/proof_games_3man.jsonl
from the standard starting position using python-chess.
"""

import json
import sys
import time
from collections import Counter
from pathlib import Path
import chess

ROOT = Path(r"c:\Users\eljay\Music\Chess Positions")
JSONL_PATH = ROOT / "experiments" / "023-exact-3man-count" / "proof_games_3man.jsonl"
OUT_DIR = ROOT / "experiments" / "007-spotchecks" / "L-session5-exact3"
VERIFIED_SEEDS_PATH = OUT_DIR / "verified_seeds.json"


def d1_fen(board: chess.Board) -> str:
    return " ".join(board.fen(en_passant="legal").split()[:4])


def main() -> int:
    t0 = time.perf_counter()
    print(f"python-chess version: {chess.__version__}")
    print(f"Input file: {JSONL_PATH}")

    lines = JSONL_PATH.read_text(encoding="utf-8").splitlines()
    print(f"Total JSONL lines: {len(lines)}")

    kind_counts = Counter()
    seen_fens = {}
    seen_tags = set()
    verified_records = []
    errors = []
    min_plies = 10**9
    max_plies = 0
    total_plies = 0

    for idx, line in enumerate(lines, start=1):
        rec = json.loads(line)
        kind = rec["kind"]
        tag = rec["tag"]
        claimed_fen = rec["fen"]
        claimed_plies = rec["plies"]
        uci_moves = rec["uci"]

        kind_counts[kind] += 1
        if tag in seen_tags:
            errors.append(f"Line {idx}: duplicate tag {tag!r}")
        seen_tags.add(tag)

        if len(uci_moves) != claimed_plies:
            errors.append(
                f"Line {idx} ({tag}): len(uci)={len(uci_moves)} != plies={claimed_plies}"
            )

        board = chess.Board()
        move_ok = True
        for ply_i, uci in enumerate(uci_moves, start=1):
            try:
                mv = chess.Move.from_uci(uci)
            except ValueError as e:
                errors.append(f"Line {idx} ({tag}) ply {ply_i}: bad UCI {uci!r}: {e}")
                move_ok = False
                break
            if mv not in board.legal_moves:
                errors.append(
                    f"Line {idx} ({tag}) ply {ply_i}: illegal move {uci!r} in {board.fen()}"
                )
                move_ok = False
                break
            board.push(mv)

        if not move_ok:
            continue

        actual_fen = d1_fen(board)
        xfen_4 = " ".join(board.fen(en_passant="xfen").split()[:4])
        if actual_fen != xfen_4:
            errors.append(
                f"Line {idx} ({tag}): legal-ep FEN {actual_fen!r} != xfen {xfen_4!r}"
            )

        if not board.is_valid():
            errors.append(
                f"Line {idx} ({tag}): final board is_valid()=False, status={board.status()}"
            )

        if actual_fen != claimed_fen:
            errors.append(
                f"Line {idx} ({tag}): replayed FEN {actual_fen!r} != claimed {claimed_fen!r}"
            )

        n_pieces = len(board.piece_map())
        if kind == "castling_seed":
            if n_pieces != 4:
                errors.append(f"Line {idx} ({tag}): expected 4 pieces, got {n_pieces}")
            if board.castling_rights == 0:
                errors.append(f"Line {idx} ({tag}): expected castling right, got none")
        else:
            if n_pieces != 3:
                errors.append(f"Line {idx} ({tag}): expected 3 pieces, got {n_pieces}")
            if board.castling_rights != 0:
                errors.append(
                    f"Line {idx} ({tag}): expected no castling right, got {board.castling_rights}"
                )
        if board.has_legal_en_passant():
            errors.append(f"Line {idx} ({tag}): unexpected legal en passant right")

        if actual_fen in seen_fens:
            errors.append(
                f"Line {idx} ({tag}): duplicate target FEN {actual_fen!r} (first at line {seen_fens[actual_fen]})"
            )
        seen_fens[actual_fen] = idx

        min_plies = min(min_plies, len(uci_moves))
        max_plies = max(max_plies, len(uci_moves))
        total_plies += len(uci_moves)

        verified_records.append(
            {
                "kind": kind,
                "tag": tag,
                "fen": actual_fen,
                "plies": len(uci_moves),
            }
        )

    expected_kinds = {
        "castling_seed": 4,
        "nc_seed": 26,
        "gap_direct": 228,
        "gap_kpk_otm1": 16,
    }

    print("\nCounts by kind:")
    for k, v in sorted(kind_counts.items()):
        exp = expected_kinds.get(k, None)
        mark = "OK" if v == exp else f"MISMATCH (expected {exp})"
        print(f"  {k:16s}: {v:4d}  [{mark}]")
    if dict(kind_counts) != expected_kinds:
        errors.append(f"Kind counts mismatch: got {dict(kind_counts)}, expected {expected_kinds}")

    print(f"\nTotal games replayed : {len(verified_records)} / {len(lines)}")
    print(f"Distinct target FENs : {len(seen_fens)}")
    print(f"Plies min/max/total  : {min_plies} / {max_plies} / {total_plies}")
    print(f"Errors found         : {len(errors)}")
    for e in errors[:50]:
        print(f"  ERROR: {e}")

    VERIFIED_SEEDS_PATH.write_text(
        json.dumps(verified_records, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote verified seeds to: {VERIFIED_SEEDS_PATH}")
    print(f"Elapsed: {time.perf_counter() - t0:.2f} s")

    if errors or len(verified_records) != 274 or len(seen_fens) != 274:
        print("VERDICT: FAIL")
        return 1
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
