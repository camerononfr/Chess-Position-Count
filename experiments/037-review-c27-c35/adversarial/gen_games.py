"""Adversarial legal-game generator for counterexample searches (cross-model review, 2026-12-07).

Plays random legal games with python-chess under several biased move policies chosen to stress the
C27 pre-filters (sealed/dead-trapped bishops, underpromotions, e.p., castling, few captures) and the
C35 Mode B pawn-column predicate (few captures, many pawn captures and promotions).
Every position reached is written as a 4-field FEN with D1 e.p. (python-chess en_passant='legal':
the e.p. square is shown only if a legal e.p. capture exists).

usage: python -I gen_games.py SEED NGAMES out.fen
"""
import sys, random
import chess

HOME_KEEP = {
    # pawns that a policy may refuse to move, to create sealed / dead-trapped bishops
    "sealW_c1": [chess.B2, chess.D2], "sealW_f1": [chess.E2, chess.G2],
    "sealB_c8": [chess.B7, chess.D7], "sealB_f8": [chess.E7, chess.G7],
}

def fen4(b):
    return " ".join(b.fen(en_passant="legal").split()[:4])

def score_move(b, m, pol, rng):
    s = rng.random()
    pc = b.piece_at(m.from_square)
    cap = b.is_capture(m)
    if pol["pawny"]:
        if pc.piece_type == chess.PAWN:
            s += 1.5
            if cap: s += 3.0
            if b.is_en_passant(m): s += 6.0
            if m.promotion: s += 5.0
    if pol["prom"] and m.promotion:
        s += 8.0
    if pol["castle"] and b.is_castling(m):
        s += 6.0
    if pol["kill_home_bishops"] and cap:
        to = m.to_square
        if to in (chess.C1, chess.F1, chess.C8, chess.F8): s += 8.0
    if cap and pol["cap_budget"] is not None and pol["caps"] >= pol["cap_budget"]:
        s -= 100.0
    if pc.piece_type == chess.PAWN and m.from_square in pol["frozen"]:
        s -= 100.0
    if pol["piece_hunt_pawns"] and cap and b.piece_at(m.to_square) is not None and \
            b.piece_at(m.to_square).piece_type == chess.PAWN and pc.piece_type != chess.PAWN:
        s += 3.0
    return s

def play(rng, out):
    b = chess.Board()
    pol = {
        "pawny": rng.random() < 0.7,
        "prom": rng.random() < 0.6,
        "castle": rng.random() < 0.5,
        "kill_home_bishops": rng.random() < 0.3,
        "piece_hunt_pawns": rng.random() < 0.3,
        "cap_budget": rng.choice([0, 1, 2, 3, 4, 5, 6, 8, None]),
        "caps": 0,
        "frozen": set(),
    }
    for k, sqs in HOME_KEEP.items():
        if rng.random() < 0.35:
            pol["frozen"].update(sqs)
    maxply = rng.choice([40, 80, 120, 200, 300])
    n = 0
    out.write(fen4(b) + "\n"); n += 1
    for ply in range(maxply):
        moves = list(b.legal_moves)
        if not moves: break
        # underpromotion variety: python-chess lists all promotion pieces; scoring picks randomly among them
        m = max(moves, key=lambda mv: score_move(b, mv, pol, rng))
        if b.is_capture(m): pol["caps"] += 1
        b.push(m)
        out.write(fen4(b) + "\n"); n += 1
    return n

if __name__ == "__main__":
    seed, ng, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    rng = random.Random(seed)
    tot = 0
    with open(path, "w") as out:
        for g in range(ng):
            tot += play(rng, out)
    print(f"seed={seed} games={ng} positions={tot}")
