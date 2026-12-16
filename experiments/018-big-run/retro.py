"""Session 6: complete one-ply predecessor generator (python-chess), used by the pipeline's stage-2 fallback and by
the session-6 spot checks (experiments/024-session6-review).

predecessors(P) returns every (Y, move) such that
  * Y has the side that just moved (not P.turn) to move,
  * `move` is legal in Y (python-chess), and pushing it gives P exactly (4-field FEN, D1 e.p. convention),
  * Y passes a weak static check: one king per side, no pawn on rank 1 or 8, and the side not to move in Y is not
    in check.
Y's castling rights are P's rights, plus the right a castling move used; Y's e.p. square is set only when the move is
an e.p. capture. (A predecessor that differs from one of these only by extra castling rights or an unused e.p. square
has the same placement, and the same move is legal in it, so existence of a predecessor is decided correctly.)
Covered move types: piece moves, pawn pushes (single/double), pawn captures, e.p. captures, promotions (by push or
capture), castling (both sides), captures of any non-king piece (pawns only off ranks 1/8).

Nothing here is trusted for a "legal" verdict: the pipeline replays every proof game it builds from the start
position. For the spot checks, "no predecessor" is a proof that P is unreachable only if this generator is complete;
completeness is argued above and tested in experiments/024-session6-review against brute force.
"""
import chess

NON_KING = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN)
PROMO = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)


def fen4(board):
    return ' '.join(board.fen(en_passant='legal').split()[:4])


def weak_ok(y):
    """One king per side, no pawns on ranks 1/8, side not to move not in check."""
    if len(y.pieces(chess.KING, chess.WHITE)) != 1 or len(y.pieces(chess.KING, chess.BLACK)) != 1:
        return False
    if y.pawns & (chess.BB_RANK_1 | chess.BB_RANK_8):
        return False
    ksq = y.king(not y.turn)
    return not y.is_attacked_by(y.turn, ksq)


def _slide_or_step_origins(P, t, ptype, mover):
    """Squares f, empty in P, from which a ptype of `mover` could have moved to t (P's other men unchanged)."""
    b = P.copy(stack=False)
    b.remove_piece_at(t)
    b.set_piece_at(t, chess.Piece(ptype, mover))
    # attacks are symmetric for non-pawn pieces: f attacks t iff t attacks f (rays stop at the first occupied square)
    return [f for f in b.attacks(t) if P.piece_at(f) is None]


def predecessors(P):
    target = fen4(P)
    mover = not P.turn
    opp = P.turn
    up = 8 if mover == chess.WHITE else -8
    last_rank = 7 if mover == chess.WHITE else 0
    start_rank = 1 if mover == chess.WHITE else 6
    ep_rank = 5 if mover == chess.WHITE else 2           # rank of t after an e.p. capture by mover
    out = []
    seen = set()

    def attempt(f, t, origin_type, promo, capt_type, capt_sq, ep_sq, extra_rights, castle_rook=None):
        y = P.copy(stack=False)
        y.remove_piece_at(t)
        if castle_rook is not None:
            rf, rt = castle_rook                       # rook went rf -> rt; put it back on rf
            y.remove_piece_at(rt)
            y.set_piece_at(rf, chess.Piece(chess.ROOK, mover))
        y.set_piece_at(f, chess.Piece(origin_type, mover))
        if capt_type is not None:
            y.set_piece_at(capt_sq, chess.Piece(capt_type, opp))
        y.turn = mover
        y.castling_rights = P.castling_rights | extra_rights
        y.ep_square = ep_sq
        y.halfmove_clock = 0
        y.fullmove_number = 1
        if not weak_ok(y):
            return
        mv = chess.Move(f, t, promotion=promo)
        # variants: castling rights this move removes, and an unused e.p. square (the opponent's last move was a
        # double push) -- each is a different D1 position with the same placement
        removable = 0
        if origin_type == chess.KING and f == chess.square(4, 0 if mover == chess.WHITE else 7):
            removable |= chess.BB_SQUARES[chess.square(0, chess.square_rank(f))] | \
                chess.BB_SQUARES[chess.square(7, chess.square_rank(f))]
        if origin_type == chess.ROOK and f in (chess.A1, chess.H1, chess.A8, chess.H8):
            removable |= chess.BB_SQUARES[f]
        if capt_type == chess.ROOK and capt_sq in (chess.A1, chess.H1, chess.A8, chess.H8):
            removable |= chess.BB_SQUARES[capt_sq]
        subsets = [0]
        for sq in chess.SquareSet(removable):
            subsets += [s | chess.BB_SQUARES[sq] for s in subsets]
        for extra in subsets:
            y1 = y.copy(stack=False)
            y1.castling_rights = y.castling_rights | extra
            if extra and y1.clean_castling_rights() != y1.castling_rights:
                continue                                   # right not possible with this placement
            cands = [y1]
            if ep_sq is None:
                # opponent (side not to move in y1) may have just double-pushed: e.p. square behind its pawn
                r5 = 4 if mover == chess.WHITE else 3        # rank of the double-pushed pawn
                for file_ in range(8):
                    psq = chess.square(file_, r5)
                    if y1.piece_at(psq) != chess.Piece(chess.PAWN, opp):
                        continue
                    e = psq + (8 if mover == chess.WHITE else -8)
                    origin = psq + (16 if mover == chess.WHITE else -16)
                    if y1.piece_at(e) is not None or y1.piece_at(origin) is not None:
                        continue                               # the pawn could not have come from there
                    y2 = y1.copy(stack=False)
                    y2.ep_square = e
                    if y2.has_legal_en_passant():
                        cands.append(y2)
            for yy in cands:
                if not yy.is_legal(mv):
                    continue
                z = yy.copy(stack=False)
                z.push(mv)
                if fen4(z) != target:
                    continue
                key = (fen4(yy), mv.uci())
                if key in seen:
                    continue
                seen.add(key)
                out.append((yy, mv))

    for t in chess.SquareSet(P.occupied_co[mover]):
        p = P.piece_at(t)
        tr = chess.square_rank(t)
        tf = chess.square_file(t)
        # ---- the man on t moved there as itself (non-pawn piece)
        if p.piece_type != chess.PAWN:
            for f in _slide_or_step_origins(P, t, p.piece_type, mover):
                attempt(f, t, p.piece_type, None, None, None, None, 0)
                for ct in NON_KING:                    # it captured something on t (kings capture too)
                    if ct == chess.PAWN and tr in (0, 7):
                        continue
                    attempt(f, t, p.piece_type, None, ct, t, None, 0)
        # ---- pawn origins: the man on t is a pawn, or a promoted piece on the last rank
        pawn_origin = p.piece_type == chess.PAWN or (p.piece_type in PROMO and tr == last_rank)
        if pawn_origin:
            promo = None if p.piece_type == chess.PAWN else p.piece_type
            # push
            f = t - up
            if 0 <= f < 64 and P.piece_at(f) is None:
                attempt(f, t, chess.PAWN, promo, None, None, None, 0)
                # double push (never a promotion)
                f2 = f - up
                if promo is None and 0 <= f2 < 64 and chess.square_rank(f2) == start_rank and P.piece_at(f2) is None:
                    attempt(f2, t, chess.PAWN, None, None, None, None, 0)
            # captures (diagonal)
            for df in (-1, 1):
                ff = tf + df
                if not 0 <= ff < 8:
                    continue
                f = chess.square(ff, tr) - up
                if not 0 <= f < 64 or P.piece_at(f) is not None:
                    continue
                for ct in NON_KING:
                    if ct == chess.PAWN and tr in (0, 7):
                        continue
                    attempt(f, t, chess.PAWN, promo, ct, t, None, 0)
                # en passant: captured pawn stood behind t
                if promo is None and tr == ep_rank:
                    cs = t - up
                    if P.piece_at(cs) is None:
                        attempt(f, t, chess.PAWN, None, chess.PAWN, cs, t, 0)
        # ---- castling: king on g/c of its home rank with the rook beside it
        if p.piece_type == chess.KING:
            home = 0 if mover == chess.WHITE else 7
            if tr == home:
                e = chess.square(4, home)
                if tf == 6:
                    rf, rt = chess.square(7, home), chess.square(5, home)
                elif tf == 2:
                    rf, rt = chess.square(0, home), chess.square(3, home)
                else:
                    rf = rt = None
                if rf is not None and P.piece_at(rt) == chess.Piece(chess.ROOK, mover) \
                        and P.piece_at(e) is None and P.piece_at(rf) is None:
                    attempt(e, t, chess.KING, None, None, None, None, chess.BB_SQUARES[rf], castle_rook=(rf, rt))
    return out


def predecessor_fens(P):
    return sorted({fen4(y) for y, _ in predecessors(P)})
