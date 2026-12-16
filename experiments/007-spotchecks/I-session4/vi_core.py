"""V-I (session 4) core: opposing-file count O, per-ply check of Lemma 1, and Tromp's coverage test.

Written independently of experiments/019-condition-p/invariant_test.py (not read before writing this).

Definitions (from proof.md / Chess/Position.hs mkOpps):
  opposing pair on a file = two pawns consecutive among the pawns of that file, black on the higher rank.
  O(x) = number of files holding at least one opposing pair.
Implementation: scan each file upwards from rank 1 to rank 8 and remember the colour of the nearest pawn
below; a black pawn whose nearest pawn below is white closes an opposing pair.
"""
import chess

FILES = range(8)

def file_pairs(wbb, bbb, f):
    """List of (black_rank, white_rank) consecutive opposing pairs on file f (ranks 1..8)."""
    pairs = []
    below = None  # (colour, rank)
    for r in range(8):
        sq = r * 8 + f
        if (wbb >> sq) & 1:
            below = ('W', r + 1)
        elif (bbb >> sq) & 1:
            if below is not None and below[0] == 'W':
                pairs.append((r + 1, below[1]))
            below = ('B', r + 1)
    return pairs

def opp_count(board):
    wbb = board.pieces_mask(chess.PAWN, chess.WHITE)
    bbb = board.pieces_mask(chess.PAWN, chess.BLACK)
    n = 0
    for f in FILES:
        below = 0  # 0 none, 1 white, 2 black
        hit = False
        for r in range(8):
            sq = r * 8 + f
            if (wbb >> sq) & 1:
                below = 1
            elif (bbb >> sq) & 1:
                if below == 1:
                    hit = True
                    break
                below = 2
        n += hit
    return n

def classify(board, move):
    """(category, is_capture, victim_is_pawn, promoting_colour or None). Board is BEFORE the move."""
    pt = board.piece_type_at(move.from_square)
    if board.is_castling(move):
        return 'castle', False, False, None
    ep = board.is_en_passant(move)
    cap = ep or board.is_capture(move)
    victim_pawn = ep or (cap and board.piece_type_at(move.to_square) == chess.PAWN)
    prom = board.turn if move.promotion else None
    if pt == chess.PAWN:
        if ep:
            cat = 'ep'
        elif cap and move.promotion:
            cat = 'PxPiece=prom'
        elif cap and victim_pawn:
            cat = 'PxP'
        elif cap:
            cat = 'PxPiece'
        elif move.promotion:
            cat = 'push=prom'
        elif abs(move.to_square - move.from_square) == 16:
            cat = 'push2'
        else:
            cat = 'push1'
    else:
        if cap and victim_pawn:
            cat = 'piecexP'
        elif cap:
            cat = 'piecexPiece'
        else:
            cat = 'piece'
    if move.promotion and move.promotion != chess.QUEEN:
        cat += '(under)'
    return cat, cap, victim_pawn, prom

def allowed_decrease(cap, victim_pawn):
    return (1 + (1 if victim_pawn else 0)) if cap else 0

# ---------------- material lower bounds on promotions ----------------
def fixed_rooks(board, colour):
    if colour == chess.WHITE:
        return int(bool(board.castling_rights & chess.BB_H1)) + int(bool(board.castling_rights & chess.BB_A1))
    return int(bool(board.castling_rights & chess.BB_H8)) + int(bool(board.castling_rights & chess.BB_A8))

def prom_lb(board, colour, rule):
    """Tromp's ('tromp') or the bishop-colour ('colour') lower bound on promotions of `colour`."""
    q = len(board.pieces(chess.QUEEN, colour))
    r = len(board.pieces(chess.ROOK, colour))
    n = len(board.pieces(chess.KNIGHT, colour))
    bb = board.pieces_mask(chess.BISHOP, colour)
    fr = fixed_rooks(board, colour)
    ur = 2 - fr
    rr = r - fr  # unfixed rooks
    base = max(q - 1, 0) + max(rr - ur, 0) + max(n - 2, 0)
    if rule == 'tromp':
        return base + max(chess.popcount(bb) - 2, 0)
    lb = chess.popcount(bb & chess.BB_LIGHT_SQUARES)
    db = chess.popcount(bb & chess.BB_DARK_SQUARES)
    return base + max(lb - 1, 0) + max(db - 1, 0)

# ---------------- Tromp's coverage test (CountChess.hs e7882b7), White-to-move orientation ----------------
EP_W_PAIRS = {(7, 6), (7, 5), (6, 5), (4, 3), (4, 2), (3, 2)}   # epWxBw: (black rank, white rank) on the capturer's file
EP_B_PAIRS = {(5, 4), (5, 3), (5, 2), (4, 3), (4, 2), (3, 2)}   # epWxBb: on the just-pushed pawn's file

def esym(vals, k):
    """elementary symmetric polynomial e_k(vals)."""
    e = [1] + [0] * k
    for v in vals:
        for j in range(k, 0, -1):
            e[j] += e[j - 1] * v
    return e[k]

def tromp_cover(board, W, B):
    """Literal re-reading of CountChess.hs `count` for the position `board` with promotion counts W (White),
    B (Black) in place of the army's proms. Returns dict with feasibility, guards, minopp, O, and m' =
    number of Tromp representations (max over admissible e.p. capturer choices).
    Black-to-move positions are colour-flipped first (CountChess counts White to move and doubles)."""
    if board.turn == chess.BLACK:
        b = board.copy(stack=False)   # board.mirror() would also copy the move stack (slow)
        b.apply_mirror()
        W, B = B, W
    else:
        b = board
    fixwr, fixbr = fixed_rooks(b, chess.WHITE), fixed_rooks(b, chess.BLACK)
    fixwk, fixbk = int(fixwr > 0), int(fixbr > 0)
    wbb = b.pieces_mask(chess.PAWN, chess.WHITE)
    bbb = b.pieces_mask(chess.PAWN, chess.BLACK)
    wp_all, bp_all = chess.popcount(wbb), chess.popcount(bbb)
    wmen = chess.popcount(b.occupied_co[chess.WHITE])
    bmen = chess.popcount(b.occupied_co[chess.BLACK])
    ep_choices = [None]
    fixp = 0
    if b.ep_square is not None and b.has_legal_en_passant():
        fixp = 1
        bf = chess.square_file(b.ep_square)
        ep_choices = [wf for wf in (bf - 1, bf + 1) if 0 <= wf < 8 and (wbb >> (4 * 8 + wf)) & 1]
        # structure required by Tromp: black pawn on (bf,5), (bf,6),(bf,7) empty
        assert (bbb >> (4 * 8 + bf)) & 1 and not b.piece_at(5 * 8 + bf) and not b.piece_at(6 * 8 + bf)
        assert ep_choices
    np_ = 8 - fixp
    wp, bp = wp_all - fixp, bp_all - fixp
    wpcs = wmen - wp_all - fixwk - fixwr      # unfixed white pieces (incl. unfixed king)
    bpcs = bmen - bp_all - fixbk - fixbr
    feasible = (wp <= np_ - W) and (bp <= np_ - B)
    wpx = np_ - wp - W
    bpx = np_ - bp - B
    caps = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr - wp - bp - wpcs - bpcs
    assert caps == 32 - chess.popcount(b.occupied)
    maxuwp = bpx + caps - W
    maxubp = wpx + caps - B
    guards = maxuwp >= 0 and maxubp >= 0
    minopp = max(0, fixp + wp - maxuwp)
    out = {'feasible': feasible, 'guards': guards, 'minopp': minopp, 'O': opp_count(b), 'fixp': fixp,
           'maxuwp': maxuwp, 'maxubp': maxubp, 'caps': caps}
    best = 0
    filtered_any = False
    for wf in ep_choices:
        cps = []
        for f in FILES:
            pr = file_pairs(wbb, bbb, f)
            if wf is not None and f == wf:
                pr2 = [p for p in pr if p in EP_W_PAIRS]
            elif wf is not None and f == chess.square_file(b.ep_square):
                pr2 = [p for p in pr if p in EP_B_PAIRS]
            else:
                pr2 = pr
            if len(pr2) != len(pr):
                filtered_any = True
            cps.append(len(pr2))
        m = esym(cps, minopp) if minopp <= 8 else 0
        best = max(best, m)
    out['m'] = best if (feasible and guards) else 0
    out['table_filtered'] = filtered_any
    return out
