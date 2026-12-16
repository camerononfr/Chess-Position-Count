#!/usr/bin/env python3
"""
V-Q Clean-Room Move-Gen Spot-Check against python-chess 1.11.2 for 32-Man Pawns-at-Home.
Verifies that for 50,000 sampled visited states, the exact set of FIDE legal moves
preserving 32 men and all 16 home pawns matches our clean-room C++ BFS move generator.
"""
import ctypes
import sys
import time
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

HOME_WP_BB = chess.BB_RANK_2
HOME_BP_BB = chess.BB_RANK_7


def main() -> None:
    sample_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\tools\tmp\vq_exact\pawns32_movegen_50k.tsv")
    t0 = time.perf_counter()
    n_states = 0
    n_moves_total = 0
    n_mismatches = 0
    n_in_check = 0
    n_invalid_board = 0
    n_piece_types = {}

    with sample_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t")
            fen4 = parts[0]
            cpp_moves = sorted(parts[1].split()) if len(parts) > 1 and parts[1] else []

            board = chess.Board(fen4 + " 0 1")
            if not board.is_valid():
                n_invalid_board += 1
                print(f"INVALID BOARD: {fen4}")
                continue
            # Also confirm 4-field FEN roundtrip matches strict legal EP/castling
            rt = " ".join(board.fen(en_passant="legal").split()[:4])
            if rt != fen4:
                n_mismatches += 1
                print(f"FEN ROUNDTRIP MISMATCH: {fen4} vs {rt}")
                continue

            if board.is_check():
                n_in_check += 1

            py_moves = []
            for mv in board.legal_moves:
                if board.is_capture(mv):
                    continue
                if board.piece_type_at(mv.from_square) == chess.PAWN:
                    continue
                board.push(mv)
                ok = (
                    len(board.piece_map()) == 32
                    and board.pieces_mask(chess.PAWN, chess.WHITE) == HOME_WP_BB
                    and board.pieces_mask(chess.PAWN, chess.BLACK) == HOME_BP_BB
                )
                board.pop()
                if ok:
                    py_moves.append(mv.uci())
                    pt = chess.piece_name(board.piece_type_at(mv.from_square))
                    n_piece_types[pt] = n_piece_types.get(pt, 0) + 1

            py_moves.sort()
            if py_moves != cpp_moves:
                n_mismatches += 1
                if n_mismatches <= 10:
                    print(f"MISMATCH at {fen4}:\n  py ={py_moves}\n  cpp={cpp_moves}")
            n_states += 1
            n_moves_total += len(py_moves)

    dt = time.perf_counter() - t0
    print(f"=== V-Q python-chess Move-Gen Audit (32-Man Pawns-at-Home) ===")
    print(f"File: {sample_path}")
    print(f"States checked:    {n_states:,}")
    print(f"In-check states:   {n_in_check:,}")
    print(f"Total transitions: {n_moves_total:,}")
    print(f"Moves by piece:    {n_piece_types}")
    print(f"Invalid boards:    {n_invalid_board}")
    print(f"Mismatches:        {n_mismatches}")
    print(f"Elapsed:           {dt:.2f} s")
    assert n_states > 0 and n_invalid_board == 0 and n_mismatches == 0
    print("VERDICT: PASS")


if __name__ == "__main__":
    main()
