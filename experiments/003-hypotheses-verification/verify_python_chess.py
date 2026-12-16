"""Independent verification of all 5 Session 1 hypothesis proof games and the 10-ply C6 EP counterexample
using python-chess (completely independent of our JS engine)."""

import json
from pathlib import Path
import chess

PROOF_FILE = Path("experiments/003-hypotheses-verification/proof_games.json")
OUT_FILE = Path("experiments/003-hypotheses-verification/python_chess_verification.json")


def replay_uci(uci_moves, expected_fen4=None):
    board = chess.Board()
    san_tokens = []
    move_num = 1
    for ply, uci in enumerate(uci_moves):
        mv = chess.Move.from_uci(uci)
        if mv not in board.legal_moves:
            raise ValueError(f"Illegal move at ply {ply} ({uci}) in FEN {board.fen()}")
        san = board.san(mv)
        if board.turn == chess.WHITE:
            san_tokens.append(f"{move_num}. {san}")
        else:
            san_tokens.append(san)
            move_num += 1
        board.push(mv)
    full_fen = board.fen()
    fen4_xfen = " ".join(board.fen(en_passant="xfen").split()[:4])
    fen4_legal = " ".join(board.fen(en_passant="legal").split()[:4])
    if expected_fen4 is not None and fen4_legal != expected_fen4:
        raise ValueError(f"4-field FEN mismatch: got {fen4_legal!r}, expected {expected_fen4!r}")
    return {
        "plies": len(uci_moves),
        "san": " ".join(san_tokens),
        "final_fen_full": full_fen,
        "final_fen4_legal_ep": fen4_legal,
        "final_fen4_xfen": fen4_xfen,
        "board": board,
    }


def main():
    data = json.loads(PROOF_FILE.read_text(encoding="utf-8"))
    results = {}

    print("=== TASK 5: REPLAYING ALL 5 SESSION 1 HYPOTHESIS PROOF GAMES IN python-chess ===")
    for name, entry in data.items():
        exp_fen4 = " ".join(entry["fen"].split()[:4])
        r = replay_uci(entry["moves"], expected_fen4=exp_fen4)
        b = r["board"]
        checks = {}

        if name == "contrast_5a_wBh8_bPg7":
            checks["h8_is_white_bishop"] = b.piece_at(chess.H8) == chess.Piece(chess.BISHOP, chess.WHITE)
            checks["g7_is_black_pawn"] = b.piece_at(chess.G7) == chess.Piece(chess.PAWN, chess.BLACK)
        elif name == "counterexample_5b_all8_rank7_rank2":
            checks["white_pawns_on_rank7"] = sum(
                1 for f in range(8) if b.piece_at(chess.square(f, 6)) == chess.Piece(chess.PAWN, chess.WHITE)
            )
            checks["black_pawns_on_rank2"] = sum(
                1 for f in range(8) if b.piece_at(chess.square(f, 1)) == chess.Piece(chess.PAWN, chess.BLACK)
            )
        elif name == "sharpness_5b_0cap_4perColour":
            checks["total_pieces"] = len(b.piece_map())
            checks["white_pawns_ranks_5_to_7"] = sum(
                1 for sq, pc in b.piece_map().items()
                if pc == chess.Piece(chess.PAWN, chess.WHITE) and chess.square_rank(sq) >= 4
            )
            checks["black_pawns_ranks_2_to_4"] = sum(
                1 for sq, pc in b.piece_map().items()
                if pc == chess.Piece(chess.PAWN, chess.BLACK) and chess.square_rank(sq) <= 3
            )
        elif name == "counterexample_5b_6white_dfile":
            checks["white_pawns_on_d2_to_d7"] = sum(
                1 for rk in range(1, 7) if b.piece_at(chess.square(3, rk)) == chess.Piece(chess.PAWN, chess.WHITE)
            )
        elif name == "counterexample_5b_7perColour_queenside":
            checks["white_pawns_in_a_to_d"] = sum(
                1 for sq, pc in b.piece_map().items()
                if pc == chess.Piece(chess.PAWN, chess.WHITE) and chess.square_file(sq) <= 3
            )
            checks["black_pawns_in_a_to_d"] = sum(
                1 for sq, pc in b.piece_map().items()
                if pc == chess.Piece(chess.PAWN, chess.BLACK) and chess.square_file(sq) <= 3
            )

        print(f"\n[{name}] PASS ({r['plies']} plies)")
        print(f"  SAN: {r['san']}")
        print(f"  FEN (full): {r['final_fen_full']}")
        print(f"  FEN (4-field legal EP): {r['final_fen4_legal_ep']}")
        print(f"  Checks: {checks}")
        results[name] = {
            "plies": r["plies"],
            "san": r["san"],
            "final_fen_full": r["final_fen_full"],
            "final_fen4_legal_ep": r["final_fen4_legal_ep"],
            "checks": checks,
        }

    print("\n=== TASK 2(c): REPLAYING 10-PLY C6 UNRANKABLE EP COUNTEREXAMPLE IN python-chess ===")
    c6_uci = ["d2d4", "e7e5", "g1f3", "b8c6", "f3g1", "e5e4", "g1f3", "c6e5", "d4e5", "d7d5"]
    r_c6 = replay_uci(c6_uci, expected_fen4="r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6")
    b_c6 = r_c6["board"]
    legal_ep_moves = [b_c6.san(m) for m in b_c6.legal_moves if b_c6.is_en_passant(m)]
    c6_checks = {
        "has_legal_en_passant": b_c6.has_legal_en_passant(),
        "ep_square": chess.square_name(b_c6.ep_square) if b_c6.ep_square is not None else None,
        "legal_ep_moves_san": legal_ep_moves,
        "total_pieces": len(b_c6.piece_map()),
        "white_pawns": len(b_c6.pieces(chess.PAWN, chess.WHITE)),
        "black_pawns": len(b_c6.pieces(chess.PAWN, chess.BLACK)),
    }
    print(f"[c6_10ply_ep_counterexample] PASS ({r_c6['plies']} plies)")
    print(f"  SAN: {r_c6['san']}")
    print(f"  FEN (full): {r_c6['final_fen_full']}")
    print(f"  FEN (4-field legal EP): {r_c6['final_fen4_legal_ep']}")
    print(f"  Checks: {c6_checks}")
    results["c6_10ply_ep_counterexample"] = {
        "plies": r_c6["plies"],
        "uci": c6_uci,
        "san": r_c6["san"],
        "final_fen_full": r_c6["final_fen_full"],
        "final_fen4_legal_ep": r_c6["final_fen4_legal_ep"],
        "checks": c6_checks,
    }

    OUT_FILE.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved full python-chess verification to {OUT_FILE}")


if __name__ == "__main__":
    main()
