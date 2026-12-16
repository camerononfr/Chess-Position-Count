"""C37 review, part D: every statically legal position with exactly 3 men (S_3 of experiments/023, C24).

Static legality as in 023: one king each, kings not adjacent, side not to move not in check, no pawn on rank 1/8,
castling right only with king and rook on their home squares (one rook only with 3 men), no e.p. (impossible with
3 men). Expected |S_3| = 3,891,590 (3,891,168 without castling + 422 with one right).

Ground truth for reachability (023, VERIFIED by V-K2): unreachable = the 3,100 positions in
023/retro1_unreachable.txt + 12 two-ply KBK positions in 023/gap_positions.txt (the 12 not reached) + the 228
castling-right positions with the opponent of the rook owner to move. Everything else in S_3 is reachable.
Writes <out>.fen (4-field FENs) and <out>_unreach.txt (the 3,340 unreachable FENs as derived here).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402

REPO = r"C:\Users\eljay\Music\Chess Positions"


def main():
    out = sys.argv[1]
    pieces = [chess.Piece(t, c) for c in (chess.WHITE, chess.BLACK)
              for t in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN)]
    n = 0
    n_c = 0
    cast_unreach = []
    with open(out + ".fen", "w", encoding="utf-8", newline="\n") as fo:
        for wk in chess.SQUARES:
            for bk in chess.SQUARES:
                if bk == wk or chess.square_distance(wk, bk) <= 1:
                    continue
                for p in pieces:
                    for s in chess.SQUARES:
                        if s in (wk, bk):
                            continue
                        if p.piece_type == chess.PAWN and chess.square_rank(s) in (0, 7):
                            continue
                        b = chess.Board(None)
                        b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                        b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                        b.set_piece_at(s, p)
                        rights = [""]
                        if p.piece_type == chess.ROOK:
                            if p.color == chess.WHITE and wk == chess.E1 and s == chess.H1:
                                rights.append("K")
                            if p.color == chess.WHITE and wk == chess.E1 and s == chess.A1:
                                rights.append("Q")
                            if p.color == chess.BLACK and bk == chess.E8 and s == chess.H8:
                                rights.append("k")
                            if p.color == chess.BLACK and bk == chess.E8 and s == chess.A8:
                                rights.append("q")
                        for turn in (chess.WHITE, chess.BLACK):
                            b.turn = turn
                            if b.is_attacked_by(turn, b.king(not turn)):
                                continue
                            for r in rights:
                                f = b.board_fen() + (" w " if turn else " b ") + (r or "-") + " -"
                                fo.write(f + "\n")
                                n += 1
                                if r:
                                    n_c += 1
                                    if turn != p.color:
                                        cast_unreach.append(f)
    u = set()
    for line in open(os.path.join(REPO, r"experiments\023-exact-3man-count\retro1_unreachable.txt"), encoding="utf-8"):
        if line.strip():
            u.add(" ".join(line.split()[:4]))
    gap = [" ".join(l.split("\t")[0].split()[:4]) for l in open(
        os.path.join(REPO, r"experiments\023-exact-3man-count\gap_positions.txt"), encoding="utf-8") if l.strip()]
    print(f"S_3 = {n} (castling {n_c}); retro1 list {len(u)}; gap list {len(gap)}; castling opp-to-move {len(cast_unreach)}")
    with open(out + "_unreach.txt", "w", encoding="utf-8", newline="\n") as fo:
        for f in sorted(u | set(cast_unreach)):
            fo.write(f + "\n")
    with open(out + "_gap256.txt", "w", encoding="utf-8", newline="\n") as fo:
        for f in gap:
            fo.write(f + "\n")


if __name__ == "__main__":
    main()
