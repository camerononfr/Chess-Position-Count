"""C37 review, part B: single-step perturbations of the 18 hard illegal targets (039/target_18_illegal.fen).

For each target: move one unit to any empty square (pawns only to ranks 2-7), swap two different units, change the
type of one non-king unit (Q/R/B/N/P, pawns only on ranks 2-7), change the colour of one non-king unit, remove one
non-king unit, flip the side to move. Basic filter only: one king per side, no pawns on ranks 1/8, at most 16 units
and 8 pawns per side. Castling and e.p. fields stay '-' (the targets have none).

Output: <out>.fen and <out>.jsonl (fen4, target index, description). These positions are of unknown status; the
certifier's ILLEGAL verdicts on them are then attacked with texel proof-game search (attack.py).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402

REPO = r"C:\Users\eljay\Music\Chess Positions"


def ok(b: chess.Board) -> bool:
    for c in (chess.WHITE, chess.BLACK):
        if len(b.pieces(chess.KING, c)) != 1:
            return False
        if len(b.pieces(chess.PAWN, c)) > 8:
            return False
        if bin(b.occupied_co[c]).count("1") > 16:
            return False
    if b.pawns & (chess.BB_RANK_1 | chess.BB_RANK_8):
        return False
    return True


def f4(b):
    return " ".join(b.fen().split()[:4])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    targets = [l.strip() for l in open(os.path.join(REPO, r"experiments\039-hard-pos-certifier\target_18_illegal.fen"),
                                        encoding="utf-8") if l.strip() and not l.startswith("#")]
    assert len(targets) == 18
    seen = {}
    tset = set(targets)

    def add(b, ti, desc):
        if not ok(b):
            return
        f = f4(b)
        if f in tset or f in seen:
            return
        seen[f] = {"fen4": f, "target": ti, "desc": desc}

    for ti, t in enumerate(targets):
        base = chess.Board(t + " 0 1")
        occ = [(s, base.piece_at(s)) for s in chess.SQUARES if base.piece_at(s)]
        empty = [s for s in chess.SQUARES if not base.piece_at(s)]
        # stm flip
        b = base.copy()
        b.turn = not b.turn
        add(b, ti, "stm")
        for s, p in occ:
            sn = chess.square_name(s)
            for e in empty:
                b = base.copy()
                b.remove_piece_at(s)
                b.set_piece_at(e, p)
                add(b, ti, f"move {p.symbol()}{sn}-{chess.square_name(e)}")
            if p.piece_type != chess.KING:
                b = base.copy()
                b.remove_piece_at(s)
                add(b, ti, f"remove {p.symbol()}{sn}")
                for pt in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                    if pt == p.piece_type:
                        continue
                    b = base.copy()
                    b.set_piece_at(s, chess.Piece(pt, p.color))
                    add(b, ti, f"retype {p.symbol()}{sn}->{chess.Piece(pt, p.color).symbol()}")
                b = base.copy()
                b.set_piece_at(s, chess.Piece(p.piece_type, not p.color))
                add(b, ti, f"recolor {p.symbol()}{sn}")
        for i in range(len(occ)):
            for j in range(i + 1, len(occ)):
                (s1, p1), (s2, p2) = occ[i], occ[j]
                if p1 == p2:
                    continue
                b = base.copy()
                b.set_piece_at(s1, p2)
                b.set_piece_at(s2, p1)
                add(b, ti, f"swap {p1.symbol()}{chess.square_name(s1)}<->{p2.symbol()}{chess.square_name(s2)}")
    recs = list(seen.values())
    with open(args.out + ".fen", "w", encoding="utf-8", newline="\n") as f:
        for r in recs:
            f.write(r["fen4"] + "\n")
    with open(args.out + ".jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    print(f"perturbations: {len(recs)}")


if __name__ == "__main__":
    main()
