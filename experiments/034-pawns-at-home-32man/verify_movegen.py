"""Independent python-chess 1.11.2 cross-check of bfs_pawns32.cpp move generation.

Verifies every sampled visited state (4-field FEN + sorted UCI move list) against
genuine python-chess FIDE legal move generation filtered solely by:
  - 32 men remain on the board (non-capturing)
  - all 16 pawns remain on a2..h2 and a7..h7.
"""
import ctypes
import sys
import time
import chess

# Rule 2: BELOW_NORMAL_PRIORITY_CLASS (0x00004000)
ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

HOME_WP_MASK = 0x000000000000FF00
HOME_BP_MASK = 0x00FF000000000000


def main():
    if len(sys.argv) != 2:
        print("Usage: verify_movegen.py <dump_tsv_path>", file=sys.stderr)
        sys.exit(2)

    dump_path = sys.argv[1]
    t0 = time.perf_counter()

    checked = 0
    mismatches = 0
    total_moves_checked = 0
    in_check_states = 0
    in_check_with_moves = 0
    wtm_cnt = 0
    btm_cnt = 0

    with open(dump_path, "r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, 1):
            line = raw.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t")
            fen4 = parts[0]
            cpp_pairs = []
            if len(parts) > 1 and parts[1]:
                for item in parts[1].split("|"):
                    u, nf = item.split("=", 1)
                    cpp_pairs.append((u, nf))

            board = chess.Board(fen4 + " 0 1")
            if board.status() != chess.STATUS_VALID:
                print(f"MISMATCH line {line_no}: invalid board status {board.status()} for {fen4}")
                mismatches += 1
                continue

            if " ".join(board.fen().split()[:4]) != fen4:
                print(f"MISMATCH line {line_no}: FEN normalization mismatch for {fen4}")
                mismatches += 1
                continue

            if len(board.piece_map()) != 32:
                print(f"MISMATCH line {line_no}: piece count != 32 for {fen4}")
                mismatches += 1
                continue

            wp = int(board.pieces_mask(chess.PAWN, chess.WHITE))
            bp = int(board.pieces_mask(chess.PAWN, chess.BLACK))
            if wp != HOME_WP_MASK or bp != HOME_BP_MASK:
                print(f"MISMATCH line {line_no}: pawns not at home for {fen4}")
                mismatches += 1
                continue

            if board.turn == chess.WHITE:
                wtm_cnt += 1
            else:
                btm_cnt += 1

            py_pairs = []
            for m in board.legal_moves:
                if board.is_capture(m):
                    continue
                if board.piece_type_at(m.from_square) == chess.PAWN:
                    continue
                board.push(m)
                # Double-check post-move state truly has 32 men & 16 pawns at home & no EP
                assert len(board.piece_map()) == 32
                assert int(board.pieces_mask(chess.PAWN, chess.WHITE)) == HOME_WP_MASK
                assert int(board.pieces_mask(chess.PAWN, chess.BLACK)) == HOME_BP_MASK
                assert board.ep_square is None
                nfen4 = " ".join(board.fen().split()[:4])
                board.pop()
                py_pairs.append((m.uci(), nfen4))

            py_pairs.sort()
            if board.is_check():
                in_check_states += 1
                if py_pairs:
                    in_check_with_moves += 1

            if py_pairs != cpp_pairs:
                mismatches += 1
                if mismatches <= 10:
                    print(f"MISMATCH line {line_no}: {fen4}")
                    print(f"  cpp ({len(cpp_pairs)}): {cpp_pairs[:5]}")
                    print(f"  py  ({len(py_pairs)}): {py_pairs[:5]}")
            else:
                total_moves_checked += len(py_pairs)
            checked += 1

    elapsed = time.perf_counter() - t0
    print(f"=== python-chess {chess.__version__} Move-Gen Cross-Check ===")
    print(f"file: {dump_path}")
    print(f"states_checked: {checked} (WTM={wtm_cnt}, BTM={btm_cnt})")
    print(f"in_check_states: {in_check_states} (with_staying_moves={in_check_with_moves})")
    print(f"total_legal_staying_moves_verified: {total_moves_checked}")
    print(f"mismatches: {mismatches}")
    print(f"elapsed_sec: {elapsed:.3f}")
    if mismatches != 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
