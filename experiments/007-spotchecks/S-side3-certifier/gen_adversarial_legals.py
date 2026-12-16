"""V-S (verifier-cert): Randomized adversarial legal game generator (Suite B).

Generates >= 2,500 distinct hard legal 4-field D1 FENs by replaying deterministic
seeded legal games from S_0 in python-chess 1.11.2 (explicitly checking every move
is legal and non-null). Five adversarial policies target potential unsound rules:
  P1_PROM_UNDERPROM: heavy pawn pushes/captures, uniform random {Q,R,B,N} promotions
  P2_CORNER_CAGES: preserve subsets of home pawns (a2,b2,d2,e2,g2,h2 / rank 7 mirrors)
                   while maneuvering bishops/rooks/knights and promoting on remaining files
  P3_CASTLING_PROMS: preserve KQkq castling rights while pushing/capturing/promoting
  P4_EP_AND_CHECKS: maximize strict EP occurrences, declined-EP successors (C9), and checks
  P5_TIGHT_MATERIAL: moderate captures + promotions producing 24-30 man positions
"""
import json
import random
import time
from collections import Counter
from pathlib import Path
import chess

OUT_DIR = Path(__file__).resolve().parent
SEED = 20261207

HOME_PAWN_SQS = {
    chess.A2, chess.B2, chess.D2, chess.E2, chess.G2, chess.H2,
    chess.A7, chess.B7, chess.D7, chess.E7, chess.G7, chess.H7,
}
CASTLE_SQS = {chess.E1, chess.A1, chess.H1, chess.E8, chess.A8, chess.H8}
CORNER_EDGE_SQS = {
    chess.A1, chess.B1, chess.G1, chess.H1, chess.A2, chess.H2, chess.H3, chess.A3,
    chess.A8, chess.B8, chess.G8, chess.H8, chess.A7, chess.H7, chess.H6, chess.A6,
}


def pick_move(board: chess.Board, rng: random.Random, policy: str, frozen_home: set[int]) -> chess.Move:
    moves = list(board.legal_moves)
    weights = []
    for m in moves:
        w = 1.0
        piece = board.piece_at(m.from_square)
        is_cap = board.is_capture(m)
        is_ep = board.is_en_passant(m)
        is_prom = m.promotion is not None
        is_castle = board.is_castling(m)

        if policy == "P1_PROM_UNDERPROM":
            if is_prom:
                # Equal high weight across Q, R, B, N (with extra boost for B/N underpromotions)
                w = 80.0 if m.promotion in (chess.BISHOP, chess.KNIGHT) else 50.0
                if is_cap:
                    w *= 1.8
            elif piece and piece.piece_type == chess.PAWN:
                r = chess.square_rank(m.to_square)
                adv = r if piece.color == chess.WHITE else (7 - r)
                w = 4.0 + 3.0 * adv
                if is_cap:
                    w *= 2.5
                if is_ep:
                    w *= 4.0
            elif is_cap:
                w = 2.0
            else:
                w = 0.6

        elif policy == "P2_CORNER_CAGES":
            if m.from_square in frozen_home and piece and piece.piece_type == chess.PAWN:
                w = 0.03  # strongly keep selected home pawns unmoved!
            elif is_prom:
                w = 70.0 if m.promotion == chess.BISHOP else 35.0
                if is_cap:
                    w *= 2.0
            elif piece and piece.piece_type == chess.PAWN:
                r = chess.square_rank(m.to_square)
                adv = r if piece.color == chess.WHITE else (7 - r)
                w = 3.0 + 2.0 * adv + (4.0 if is_cap else 0.0)
            elif piece and piece.piece_type in (chess.BISHOP, chess.ROOK, chess.KNIGHT):
                w = 5.0 if m.to_square in CORNER_EDGE_SQS else 1.5
                if is_cap:
                    w *= 1.5
            else:
                w = 0.8

        elif policy == "P3_CASTLING_PROMS":
            if m.from_square in CASTLE_SQS:
                w = 0.02  # preserve castling rights!
            elif is_prom:
                w = 90.0
            elif piece and piece.piece_type == chess.PAWN:
                r = chess.square_rank(m.to_square)
                adv = r if piece.color == chess.WHITE else (7 - r)
                w = 4.0 + 2.5 * adv + (5.0 if is_cap else 0.0)
            elif is_cap:
                w = 2.5
            else:
                w = 0.7

        elif policy == "P4_EP_AND_CHECKS":
            if is_ep:
                w = 40.0
            elif is_castle:
                w = 25.0
            elif is_prom:
                w = 50.0
            elif piece and piece.piece_type == chess.PAWN:
                if abs(chess.square_rank(m.to_square) - chess.square_rank(m.from_square)) == 2:
                    w = 18.0
                else:
                    w = 4.0 + (4.0 if is_cap else 0.0)
            else:
                w = 1.2 + (2.0 if board.gives_check(m) else 0.0)

        elif policy == "P5_TIGHT_MATERIAL":
            if is_prom:
                w = 90.0 if m.promotion in (chess.BISHOP, chess.KNIGHT, chess.ROOK) else 60.0
            elif piece and piece.piece_type == chess.PAWN:
                r = chess.square_rank(m.to_square)
                adv = r if piece.color == chess.WHITE else (7 - r)
                w = 5.0 + 3.0 * adv
                if is_cap:
                    w = 3.5  # moderate captures to keep material high
            elif is_cap:
                w = 0.4  # avoid gratuitous piece trades
            else:
                w = 1.0

        weights.append(w)

    total = sum(weights)
    r = rng.random() * total
    acc = 0.0
    for m, w in zip(moves, weights):
        acc += w
        if acc >= r:
            return m
    return moves[-1]


def count_proms_lb(board: chess.Board) -> int:
    # Lower bound on promotions visible in material + bishop square colors
    tot = 0
    for color in (chess.WHITE, chess.BLACK):
        q = len(board.pieces(chess.QUEEN, color))
        r = len(board.pieces(chess.ROOK, color))
        n = len(board.pieces(chess.KNIGHT, color))
        bs = board.pieces(chess.BISHOP, color)
        lb = sum(1 for sq in bs if (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1)
        db = len(bs) - lb
        tot += max(0, q - 1) + max(0, r - 2) + max(0, n - 2) + max(0, lb - 1) + max(0, db - 1)
    return tot


def is_interesting(board: chess.Board, policy: str, prev_had_ep: bool, just_prom: bool, just_castle: bool) -> bool:
    if just_prom or just_castle:
        return True
    if board.has_legal_en_passant():
        return True
    if prev_had_ep:
        return True  # C9-style declined-EP or post-EP position!
    if board.is_check():
        if len(board.checkers()) >= 2:
            return True
        if board.is_checkmate():
            return True
    if count_proms_lb(board) >= 1:
        return True
    if policy == "P2_CORNER_CAGES":
        # Any bishop/rook/knight in corner/edge near home pawns
        for sq in CORNER_EDGE_SQS:
            p = board.piece_at(sq)
            if p and p.piece_type in (chess.BISHOP, chess.ROOK, chess.KNIGHT):
                return True
    return False


def main():
    t0 = time.time()
    rng = random.Random(SEED)
    policies = [
        ("P1_PROM_UNDERPROM", 75),
        ("P2_CORNER_CAGES", 75),
        ("P3_CASTLING_PROMS", 45),
        ("P4_EP_AND_CHECKS", 55),
        ("P5_TIGHT_MATERIAL", 50),
    ]

    seen: set[str] = set()
    fens: list[str] = []
    stats = Counter()
    total_games = 0
    total_plies = 0

    for policy, n_games in policies:
        for g in range(n_games):
            total_games += 1
            board = chess.Board()
            frozen_home = set(rng.sample(sorted(HOME_PAWN_SQS), k=rng.randint(4, 8))) if policy == "P2_CORNER_CAGES" else set()
            max_plies = rng.randint(60, 150)
            prev_had_ep = False
            proms_in_game = 0
            for ply in range(1, max_plies + 1):
                if board.is_game_over():
                    break
                m = pick_move(board, rng, policy, frozen_home)
                assert m and bool(m) and m in board.legal_moves
                just_prom = m.promotion is not None
                just_castle = board.is_castling(m)
                if just_prom:
                    proms_in_game += 1
                board.push(m)
                total_plies += 1

                # Harvest interesting positions (and also sample periodic plies after promotions)
                want = False
                if is_interesting(board, policy, prev_had_ep, just_prom, just_castle):
                    if just_prom or just_castle or board.has_legal_en_passant() or prev_had_ep or board.is_checkmate() or len(board.checkers()) >= 2:
                        want = True
                    elif rng.random() < 0.18:
                        want = True
                elif ply >= 15 and rng.random() < 0.04:
                    want = True

                if want:
                    fen4 = " ".join(board.fen(en_passant="legal").split()[:4])
                    if fen4 not in seen:
                        seen.add(fen4)
                        fens.append(fen4)
                        stats[f"policy:{policy}"] += 1
                        if board.has_legal_en_passant():
                            stats["has_strict_ep"] += 1
                        if prev_had_ep:
                            stats["post_ep_or_declined_ep"] += 1
                        if board.castling_rights:
                            stats["has_castling_rights"] += 1
                        if board.is_check():
                            stats["in_check"] += 1
                        if len(board.checkers()) >= 2:
                            stats["double_check"] += 1
                        if board.is_checkmate():
                            stats["checkmate"] += 1
                        if proms_in_game >= 1:
                            stats["game_had_prom"] += 1
                        if proms_in_game >= 2:
                            stats["game_had_2plus_prom"] += 1
                        if count_proms_lb(board) >= 1:
                            stats["visible_extra_piece_or_samecol_B"] += 1
                        if len(board.piece_map()) >= 24:
                            stats["high_material_24plus"] += 1
                        if just_prom:
                            stats[f"just_prom_{chess.piece_symbol(m.promotion)}"] += 1

                prev_had_ep = board.has_legal_en_passant()

    fen_out = OUT_DIR / "adversarial_legals_suiteB.fen"
    meta_out = OUT_DIR / "adversarial_legals_suiteB_summary.json"
    with fen_out.open("w", encoding="utf-8", newline="\n") as f:
        for fen4 in fens:
            f.write(fen4 + "\n")
    summary = {
        "seed": SEED,
        "total_games": total_games,
        "total_plies": total_plies,
        "distinct_legal_positions": len(fens),
        "elapsed_sec": round(time.time() - t0, 2),
        "stats": dict(sorted(stats.items())),
    }
    with meta_out.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
