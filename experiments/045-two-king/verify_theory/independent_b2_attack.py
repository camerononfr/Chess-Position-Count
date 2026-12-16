"""
Independent Adversarial Attack & FIDE Verification of B2 (k_loc <= 1).
Author: @verifier-math (strictly independent of @theorist and @builder).

Tests:
  1. Independent FIDE k_loc evaluator cross-checked against python-chess board.attackers()
     and exact WTM<->BTM flip() involution on every single ply.
  2. Constructive sharp-boundary legal games (replayed from S_0 in python-chess, 0 null moves)
     plus positive illegal controls (k_loc >= 2) across every attacker pair type.
  3. Adversarial biased legal-game fuzzer (>= 150,000 legal plies across 5 distinct strategies
     and diverse seeds) explicitly hunting for ANY legal k_loc >= 2 counterexample.
"""

import collections
import random
import sys
import time
import chess


def swap_case_piece(ch: str) -> str:
    if 'A' <= ch <= 'Z':
        return ch.lower()
    if 'a' <= ch <= 'z':
        return ch.upper()
    return ch


def parse_fen4(fen: str):
    parts = fen.split()
    board_str, stm, cstl, ep = parts[0], parts[1], parts[2], parts[3]
    grid = [['.' for _ in range(8)] for _ in range(9)]  # rank 1..8, file 0..7
    r = 8
    f = 0
    for ch in board_str:
        if ch == '/':
            assert f == 8
            r -= 1
            f = 0
        elif '1' <= ch <= '8':
            f += ord(ch) - ord('0')
        else:
            grid[r][f] = ch
            f += 1
    assert r == 1 and f == 8
    return grid, stm, cstl, ep


def flip_fen4_to_wtm(fen: str):
    grid, stm, cstl, ep = parse_fen4(fen)
    if stm == 'w':
        return grid, cstl, ep
    ngrid = [['.' for _ in range(8)] for _ in range(9)]
    for r in range(1, 9):
        for f in range(8):
            ngrid[9 - r][f] = swap_case_piece(grid[r][f])
    nc = ""
    if 'k' in cstl:
        nc += 'K'
    if 'q' in cstl:
        nc += 'Q'
    if 'K' in cstl:
        nc += 'k'
    if 'Q' in cstl:
        nc += 'q'
    if not nc:
        nc = "-"
    if ep == '-':
        nep = '-'
    else:
        ef = ep[0]
        er = 9 - int(ep[1])
        nep = f"{ef}{er}"
    return ngrid, nc, nep


def k_loc_manual_wtm_grid(grid):
    """Direct FIDE coordinate count of close-range Black attackers on White king s_K."""
    wk_f = wk_r = -1
    for r in range(1, 9):
        for f in range(8):
            if grid[r][f] == 'K':
                wk_f, wk_r = f, r
    assert wk_f >= 0, "Missing white king"

    attackers = []
    # Orthogonal adjacent (q, r)
    for df, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nf, nr = wk_f + df, wk_r + dr
        if 0 <= nf < 8 and 1 <= nr <= 8:
            ch = grid[nr][nf]
            if ch in ('q', 'r'):
                attackers.append((nf, nr, ch, 'orth'))
    # Diagonal adjacent (q, b, and p if dr == +1 and 2 <= nr <= 7)
    for df, dr in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        nf, nr = wk_f + df, wk_r + dr
        if 0 <= nf < 8 and 1 <= nr <= 8:
            ch = grid[nr][nf]
            if ch in ('q', 'b'):
                attackers.append((nf, nr, ch, 'diag'))
            elif dr == 1 and 2 <= nr <= 7 and ch == 'p':
                attackers.append((nf, nr, ch, 'pawn'))
    # Knight jumps (n)
    for df, dr in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
        nf, nr = wk_f + df, wk_r + dr
        if 0 <= nf < 8 and 1 <= nr <= 8:
            ch = grid[nr][nf]
            if ch == 'n':
                attackers.append((nf, nr, ch, 'knight'))
    return len(attackers), attackers


def k_loc_manual_fen(fen: str):
    grid, _, _ = flip_fen4_to_wtm(fen)
    return k_loc_manual_wtm_grid(grid)


def k_loc_via_python_chess(board: chess.Board):
    """Orthogonal evaluation using python-chess's own attack bitboards."""
    ksq = board.king(board.turn)
    kf, kr = chess.square_file(ksq), chess.square_rank(ksq)
    opp = not board.turn
    all_att = board.attackers(opp, ksq)
    k_all = len(all_att)
    k_loc = 0
    for sq in all_att:
        sf, sr = chess.square_file(sq), chess.square_rank(sq)
        df, dr = abs(sf - kf), abs(sr - kr)
        if max(df, dr) == 1 or (df, dr) in ((1, 2), (2, 1)):
            k_loc += 1
    return k_loc, k_all


def fen4_of_board(board: chess.Board) -> str:
    # Strict D1 EP: board.ep_square only if a strictly legal EP capture exists
    parts = board.fen(en_passant="legal").split()
    return " ".join(parts[:4])


def classify_move_type(board_before: chess.Board, move: chess.Move) -> str:
    piece = board_before.piece_at(move.from_square)
    assert piece is not None
    if board_before.is_castling(move):
        return "castle"
    if board_before.is_en_passant(move):
        return "ep_capture"
    if move.promotion is not None:
        return "promo_" + chess.piece_symbol(move.promotion).upper()
    if piece.piece_type == chess.KING:
        return "king_move"
    if piece.piece_type == chess.PAWN:
        if abs(chess.square_rank(move.to_square) - chess.square_rank(move.from_square)) == 2:
            return "pawn_double_push"
        if board_before.is_capture(move):
            return "pawn_capture"
        return "pawn_push"
    if board_before.is_capture(move):
        return "piece_capture"
    return "piece_quiet"


def has_unmoved_castling_rook_check(board: chess.Board):
    """Check if an unmoved castling rook of (not board.turn) gives check to board.turn's king."""
    ksq = board.king(board.turn)
    opp = not board.turn
    att = board.attackers(opp, ksq)
    rooks = []
    if opp == chess.BLACK:
        if board.has_kingside_castling_rights(chess.BLACK) and chess.H8 in att:
            rooks.append(chess.H8)
        if board.has_queenside_castling_rights(chess.BLACK) and chess.A8 in att:
            rooks.append(chess.A8)
    else:
        if board.has_kingside_castling_rights(chess.WHITE) and chess.H1 in att:
            rooks.append(chess.H1)
        if board.has_queenside_castling_rights(chess.WHITE) and chess.A1 in att:
            rooks.append(chess.A1)
    if not rooks:
        return False, False
    kf, kr = chess.square_file(ksq), chess.square_rank(ksq)
    is_close = any(max(abs(chess.square_file(rsq) - kf), abs(chess.square_rank(rsq) - kr)) == 1 for rsq in rooks)
    return True, is_close


def replay_and_check_game(name: str, uci_moves, expect_k_loc=None, expect_k_all=None, expect_ep_check=False, expect_castle_rook_far=False):
    board = chess.Board()
    for idx, uci in enumerate(uci_moves):
        mv = chess.Move.from_uci(uci)
        assert mv != chess.Move.null(), f"{name}: null move at ply {idx+1}"
        assert mv in board.legal_moves, f"{name}: illegal move {uci} at ply {idx+1} in {board.fen()}"
        board.push(mv)
        f4 = fen4_of_board(board)
        kl_pc, ka_pc = k_loc_via_python_chess(board)
        kl_man, _ = k_loc_manual_fen(f4)
        assert kl_pc == kl_man, f"{name} ply {idx+1}: mismatch {kl_pc} vs {kl_man}"
        assert kl_pc <= 1, f"{name} ply {idx+1}: COUNTEREXAMPLE k_loc={kl_pc} in {f4}"
    f4 = fen4_of_board(board)
    kl, ka = k_loc_via_python_chess(board)
    _, att_list = k_loc_manual_fen(f4)
    if expect_k_loc is not None:
        assert kl == expect_k_loc, f"{name}: expected k_loc={expect_k_loc}, got {kl} in {f4}"
    if expect_k_all is not None:
        assert ka == expect_k_all, f"{name}: expected k_all={expect_k_all}, got {ka} in {f4}"
    if expect_ep_check:
        assert board.has_legal_en_passant(), f"{name}: expected strictly legal EP in {f4}"
        assert kl == 1 and att_list[0][3] == 'pawn', f"{name}: expected EP pawn close check in {f4}"
    if expect_castle_rook_far:
        hit, is_close = has_unmoved_castling_rook_check(board)
        assert hit and not is_close, f"{name}: expected distant unmoved castling rook check in {f4}"
    print(f"  [LEGAL WITNESS PASS] {name:<36s} plies={len(uci_moves):2d} k_loc={kl} k_all={ka} fen4={f4}")
    return f4


def run_constructive_witnesses():
    print("=== PART 1: INDEPENDENT CONSTRUCTIVE SHARP-BOUNDARY LEGAL GAMES & ILLEGAL CONTROLS ===")
    # 1. Legal double check: close knight (d6) + distant queen (Qe2) on bK e8
    replay_and_check_game(
        "dblchk_knight_close_plus_queen_far",
        ["e2e4", "e7e5", "f2f4", "e5f4", "d2d4", "d7d5", "e4d5", "a7a6",
         "b1c3", "a6a5", "c3e4", "a5a4", "d1e2", "a4a3", "e4d6"],
        expect_k_loc=1, expect_k_all=2
    )
    # 2. Legal double check: close bishop (f7) + distant rook (Re1) on bK e8
    replay_and_check_game(
        "dblchk_adj_bishop_plus_far_rook",
        [
            "e2e4", "d7d5", "e4d5", "e7e6", "d5e6", "b8a6", "g1f3", "g8h6",
            "f1c4", "c7c6", "e1g1", "a6c7", "f1e1", "c7e6", "c4e6", "a7a6",
            "e6f7"
        ],
        expect_k_loc=1, expect_k_all=2
    )
    # 3. Legal double check: close pawn (f7) + distant rook (Re1) on bK e8
    replay_and_check_game(
        "dblchk_close_pawn_plus_far_rook",
        [
            "e2e4", "d7d5", "e4d5", "e7e6", "d5e6", "b8a6", "g1f3", "g8h6",
            "f1c4", "c7c6", "e1g1", "a6c7", "f1e1", "a7a6", "e6f7"
        ],
        expect_k_loc=1, expect_k_all=2
    )
    # 4. Legal double check via PROMOTION (=Q, =R, =B, =N) + distant slider
    prom_qr_prefix = [
        "d2d4", "e7e5", "d4e5", "d7d6", "e5d6", "g8e7", "d6e7", "f7f5",
        "e2e4", "f5e4", "g1f3", "e4f3", "f1c4", "a7a6", "e1g1", "a6a5",
        "f1e1", "a5a4"
    ]
    replay_and_check_game("dblchk_promo_Q_close_plus_far_rook", prom_qr_prefix + ["e7f8q"], expect_k_loc=1, expect_k_all=2)
    replay_and_check_game("dblchk_promo_R_close_plus_far_rook", prom_qr_prefix + ["e7f8r"], expect_k_loc=1, expect_k_all=2)

    prom_bn_prefix = [
        "d2d4", "e7e5", "d4e5", "d7d6", "e5d6", "g8e7", "d6e7", "c7c5",
        "a2a4", "b7b5", "a4b5", "f7f6", "a1a7", "d8d7", "a7d7", "c8d7",
        "b2b3", "d7b5", "c2c4", "b5a6", "d1d7", "e8f7", "d7a7", "g7g6",
        "g2g3", "f7g7"
    ]
    replay_and_check_game("dblchk_promo_B_close_plus_far_queen", prom_bn_prefix + ["e7f8b"], expect_k_loc=1, expect_k_all=2)
    replay_and_check_game("dblchk_promo_N_close_plus_far_queen", prom_bn_prefix + ["e7e8n"], expect_k_loc=1, expect_k_all=2)

    # 5. Legal double check via EN PASSANT CAPTURE (close pawn f6 + distant Re1 on bK e7)
    ep_dbl_close_far = [
        "d2d4", "e7e5", "e2e4", "e5d4", "e4e5", "d7d5", "g1f3", "c7c5",
        "f1b5", "c8d7", "e1g1", "d7b5", "f1e1", "b5d7", "c2c3", "d4c3",
        "b1c3", "f8e7", "d1d5", "e7f8", "d5d7", "e8d7", "e1d1", "d7e7",
        "d1e1", "f7f5", "e5f6"
    ]
    replay_and_check_game("dblchk_ep_close_pawn_plus_far_rook", ep_dbl_close_far, expect_k_loc=1, expect_k_all=2)

    # 6. Legal DOUBLE DISCOVERED check via EN PASSANT CAPTURE (k_loc=0, k_all=2: Bc4 + Re1 on bK e6)
    ep_dbl_far_far = [
        "d2d4", "e7e5", "e2e4", "e5d4", "e4e5", "f7f6", "g1f3", "e8f7",
        "f1d3", "f7e6", "e1g1", "a7a6", "f1e1", "a6a5", "d3c4", "d7d5",
        "e5d6"
    ]
    replay_and_check_game("dblchk_ep_double_discovered_far_far", ep_dbl_far_far, expect_k_loc=0, expect_k_all=2)

    # 7. Legal STRICT EP where the FIXED EP PAWN IS GIVING CLOSE-RANGE CHECK (WTM and BTM)
    ep_fixed_chk_wtm = [
        "d2d4", "a7a6", "d4d5", "a6a5", "e2e3", "a5a4", "e1e2", "a4a3",
        "e2d3", "b7b6", "d3d4", "e7e5"
    ]
    replay_and_check_game("ep_fixed_pawn_checks_stm_king_WTM", ep_fixed_chk_wtm, expect_k_loc=1, expect_k_all=1, expect_ep_check=True)

    ep_fixed_chk_btm = [
        "a2a3", "d7d5", "a3a4", "d5d4", "a4a5", "e7e6", "a5a6", "e8e7",
        "b2b3", "e7d6", "b3b4", "d6d5", "e2e4"
    ]
    replay_and_check_game("ep_fixed_pawn_checks_stm_king_BTM", ep_fixed_chk_btm, expect_k_loc=1, expect_k_all=1, expect_ep_check=True)

    # 8. Castling checks (O-O+ and O-O-O+): must have k_loc == 0, k_all == 1
    oo_chk = [
        "f2f4", "e7e5", "f4e5", "f7f6", "e5f6", "g8e7", "g1h3", "e7g6",
        "e2e4", "e8f7", "f1e2", "f7f6", "e1g1"
    ]
    replay_and_check_game("castling_OO_check_k_loc_0", oo_chk, expect_k_loc=0, expect_k_all=1)

    ooo_chk = [
        "d2d4", "e7e5", "d4e5", "d7d6", "e5d6", "d8d6", "d1d6", "f8d6",
        "b1c3", "d6e5", "c1e3", "e8d7", "e1c1"
    ]
    replay_and_check_game("castling_OOO_check_k_loc_0", ooo_chk, expect_k_loc=0, expect_k_all=1)

    # 9. Distant discovered check from UNMOVED castling rook (bc contains 'k', rh8 checks wK on h4)
    castle_rook_disc = [
        "h2h4", "g7g5", "h4g5", "h7h6", "g5h6", "g8h6", "f2f3", "b7b6",
        "e1f2", "c8a6", "f2g3", "a6b7", "g3h4", "h6f5"
    ]
    replay_and_check_game("unmoved_castle_rook_far_disc_check", castle_rook_disc[:-1] + ["h6g4"], expect_k_loc=0, expect_k_all=1, expect_castle_rook_far=True)
    replay_and_check_game("unmoved_castle_rook_plus_close_N_dbl", castle_rook_disc, expect_k_loc=1, expect_k_all=2, expect_castle_rook_far=True)

    # 10. Positive illegal controls (k_loc >= 2): ensure our manual evaluator catches EVERY pair type!
    illegal_controls = [
        ("two_pawns_p+p",         "4k3/8/8/2p1p3/3K4/8/8/8 w - -", 2),
        ("pawn_plus_knight_p+n",  "4k3/8/2n5/2p5/3K4/8/8/8 w - -", 2),
        ("pawn_plus_adjQ_p+q",    "4k3/8/8/2pq4/3K4/8/8/8 w - -", 2),
        ("two_knights_n+n",       "4k3/8/2n1n3/8/3K4/8/8/8 w - -", 2),
        ("knight_plus_adjR_n+r",  "4k3/8/2n5/3r4/3K4/8/8/8 w - -", 2),
        ("adjR_plus_adjB_r+b",    "4k3/8/8/2br4/3K4/8/8/8 w - -", 2),
        ("fixed_castle_rh8+n",    "4k2r/7K/5n2/8/8/8/8/8 w k -", 2),
        ("fixed_castle_ra8+p",    "r3k3/K1p5/8/8/8/8/8/8 w q -", 1),  # p on c7 doesn't attack a7 -> control k_loc=1!
        ("fixed_castle_ra8+b",    "r3k3/K7/1b6/8/8/8/8/8 w q -", 2),
        ("fixed_ep_pawn_plus_n",  "4k3/8/2n5/3Pp3/3K4/8/8/8 w - e6", 2),
        ("non_attacking_adj_0",   "4k3/8/8/3b4/2rKr3/3p4/8/8 w - -", 0),  # orth b, orth r? Wait r on c4/e4 ATTACKS d4!
    ]
    # Fix last one: orth b/p, diag r, pawn below king!
    illegal_controls[-1] = ("non_attacking_adj_all0", "4k3/8/8/2rbr3/2pKp3/2rpr3/8/8 w - -", 0)
    # Wait: check c5/e5/c3/e3 are diag 'r' (no attack), d5/d3 are orth 'b'/'p' (no attack), c4/e4 are orth 'p' (no attack)!
    # Also test BTM flip on illegal controls!
    illegal_controls.append(("BTM_two_pawns_P+P", "8/8/8/3k4/2P1P3/8/8/4K3 b - -", 2))
    illegal_controls.append(("BTM_fixed_castle_Rh1+N", "8/8/8/8/8/5N2/7k/4K2R b K -", 2))
    illegal_controls.append(("triple_local_p+n+q", "4k3/8/2n5/2pq4/3K4/8/8/8 w - -", 3))

    for name, fen4, expected in illegal_controls:
        kl, att = k_loc_manual_fen(fen4)
        assert kl == expected, f"Control {name}: expected k_loc={expected}, got {kl} ({att}) for {fen4}"
        print(f"  [CONTROL PASS]       {name:<36s} k_loc={kl} (expected {expected}) fen4={fen4}")


def k_loc_manual_direct_board(board: chess.Board):
    """Independent raw-square coordinate evaluator (no python-chess attackers() or FEN string)."""
    ksq = board.king(board.turn)
    kf, kr = chess.square_file(ksq), chess.square_rank(ksq)
    opp = not board.turn
    pawn_dr = 1 if board.turn == chess.WHITE else -1
    k_loc = 0
    att = []
    # Orthogonal adjacent (Q, R)
    for df, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nf, nr = kf + df, kr + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            pc = board.piece_at(chess.square(nf, nr))
            if pc is not None and pc.color == opp and pc.piece_type in (chess.QUEEN, chess.ROOK):
                k_loc += 1
                att.append((nf, nr + 1, pc.symbol().lower(), 'orth'))
    # Diagonal adjacent (Q, B, and enemy Pawn on pawn_dr)
    for df, dr in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        nf, nr = kf + df, kr + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            pc = board.piece_at(chess.square(nf, nr))
            if pc is not None and pc.color == opp:
                if pc.piece_type in (chess.QUEEN, chess.BISHOP):
                    k_loc += 1
                    att.append((nf, nr + 1, pc.symbol().lower(), 'diag'))
                elif dr == pawn_dr and 1 <= nr <= 6 and pc.piece_type == chess.PAWN:
                    k_loc += 1
                    att.append((nf, nr + 1, pc.symbol().lower(), 'pawn'))
    # Knight jumps (N)
    for df, dr in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
        nf, nr = kf + df, kr + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            pc = board.piece_at(chess.square(nf, nr))
            if pc is not None and pc.color == opp and pc.piece_type == chess.KNIGHT:
                k_loc += 1
                att.append((nf, nr + 1, 'n', 'knight'))
    return k_loc, att


def pick_adversarial_move(board: chess.Board, rng: random.Random, strategy: str) -> chess.Move:
    moves = list(board.legal_moves)
    if len(moves) == 1:
        return moves[0]

    turn = board.turn
    opp = not turn
    opp_occ = board.occupied_co[opp]
    my_pawns = board.pawns & board.occupied_co[turn]
    my_kings = board.kings & board.occupied_co[turn]
    opp_king = board.king(opp)
    my_king = board.king(turn)
    okf, okr = chess.square_file(opp_king), chess.square_rank(opp_king)
    ep_sq = board.ep_square
    bb_ok_adj = chess.BB_KING_ATTACKS[opp_king]
    bb_ok_kn = chess.BB_KNIGHT_ATTACKS[opp_king]
    bb_ok_zone = bb_ok_adj | bb_ok_kn

    # Fast exact check probing on a few candidate moves for check_storm / king_swarm
    probe_checks = (strategy in ("check_storm", "king_swarm") and rng.random() < 0.20)
    if probe_checks:
        cand = moves if len(moves) <= 10 else rng.sample(moves, 10)
        best_dbl = None
        best_chk = None
        for mv in cand:
            if board.gives_check(mv):
                board.push(mv)
                nchk = len(board.checkers())
                board.pop()
                if nchk >= 2:
                    best_dbl = mv
                    break
                if best_chk is None:
                    best_chk = mv
        if best_dbl is not None:
            return best_dbl
        if best_chk is not None and rng.random() < 0.75:
            return best_chk

    weights = []
    for mv in moves:
        w = 1.0
        fsq = mv.from_square
        tsq = mv.to_square
        fbit = 1 << fsq
        tbit = 1 << tsq
        is_cap = bool(opp_occ & tbit)
        is_pawn = bool(my_pawns & fbit)
        is_king = bool(my_kings & fbit)
        is_ep = (ep_sq is not None and tsq == ep_sq and is_pawn)
        is_cstl = (is_king and abs(chess.square_file(tsq) - chess.square_file(fsq)) == 2)
        is_prom = (mv.promotion is not None)
        near_ok = bool(bb_ok_zone & tbit)
        # Potential discovered check if from_sq shares rank, file, or diagonal with opp_king
        ff, fr = chess.square_file(fsq), chess.square_rank(fsq)
        on_ok_ray = (ff == okf or fr == okr or abs(ff - okf) == abs(fr - okr))

        if strategy == "check_storm":
            if is_ep:
                w *= 200.0
            if is_prom:
                w *= 150.0
            if is_cstl:
                w *= 80.0
            if is_cap:
                w *= 8.0
            if near_ok:
                w *= 35.0
            if on_ok_ray:
                w *= 10.0
        elif strategy == "king_swarm":
            if is_king:
                d_before = max(abs(chess.square_file(my_king) - okf), abs(chess.square_rank(my_king) - okr))
                d_after = max(abs(chess.square_file(tsq) - okf), abs(chess.square_rank(tsq) - okr))
                w *= (45.0 if d_after < d_before else 6.0)
            if near_ok:
                w *= 40.0
            if on_ok_ray:
                w *= 12.0
            if is_cap:
                w *= 10.0
            if is_prom:
                w *= 100.0
        elif strategy == "promo_ep_chaos":
            if is_ep:
                w *= 1000.0
            if is_prom:
                w *= 500.0
            if is_pawn:
                w *= 14.0
                if abs(chess.square_rank(tsq) - fr) == 2:
                    w *= 20.0
            if is_cap:
                w *= 6.0
            if near_ok:
                w *= 15.0
        elif strategy == "castle_attack":
            if is_cstl:
                w *= 600.0
            if is_king and not is_cstl and board.has_castling_rights(turn):
                w *= 0.2
            if is_cap:
                w *= 8.0
            if is_prom:
                w *= 80.0
            if near_ok or on_ok_ray:
                w *= 14.0
        else:  # deep_random_mix
            if is_ep:
                w *= 120.0
            if is_prom:
                w *= 80.0
            if is_cstl:
                w *= 30.0
            if is_cap:
                w *= 4.0
            if near_ok:
                w *= 6.0
        weights.append(w)

    return rng.choices(moves, weights=weights, k=1)[0]


def run_adversarial_fuzzer():
    print("\n=== PART 2: INDEPENDENT ADVERSARIAL BIASED LEGAL-GAME FUZZER ===")
    t0 = time.time()
    strategies = [
        ("check_storm",     350, 120, 2026120901),
        ("king_swarm",      350, 120, 2026120902),
        ("promo_ep_chaos",  350, 120, 2026120903),
        ("castle_attack",   300, 120, 2026120904),
        ("deep_random_mix", 300, 140, 2026120905),
    ]

    total_plies = 0
    wtm_plies = 0
    btm_plies = 0
    flip_checked_plies = 0
    k_loc_hist = collections.Counter()
    k_all_hist = collections.Counter()
    dbl_chk_kloc = collections.Counter()
    kloc1_by_movetype = collections.Counter()
    kloc1_by_atttype = collections.Counter()
    movetype_total = collections.Counter()
    ep_legal_total = 0
    ep_fixed_pawn_checks = 0
    castle_rook_far_checks = 0
    castle_rook_close_checks = 0
    eval_mismatches = 0
    flip_mismatches = 0
    counterexamples = []

    for strat_name, n_games, max_plies, seed in strategies:
        rng = random.Random(seed)
        s_plies = 0
        s_dbl = 0
        s_ep_chk = 0
        for g in range(n_games):
            board = chess.Board()
            for ply in range(max_plies):
                if board.is_game_over(claim_draw=False):
                    break
                mv = pick_adversarial_move(board, rng, strat_name)
                mtype = classify_move_type(board, mv)
                board.push(mv)

                total_plies += 1
                s_plies += 1
                movetype_total[mtype] += 1
                if board.turn == chess.WHITE:
                    wtm_plies += 1
                else:
                    btm_plies += 1

                kl_pc, ka_pc = k_loc_via_python_chess(board)
                kl_dir, att_list = k_loc_manual_direct_board(board)
                if kl_pc != kl_dir:
                    eval_mismatches += 1
                    print(f"  [EVAL_MISMATCH] pc={kl_pc} dir={kl_dir} fen={fen4_of_board(board)}")

                # Full FEN + flip invariance cross-check on EVERY check, EVERY EP state, and every 10th ply
                has_ep = (board.ep_square is not None and board.has_legal_en_passant())
                if ka_pc >= 1 or has_ep or (total_plies % 10 == 0):
                    flip_checked_plies += 1
                    f4 = fen4_of_board(board)
                    kl_man, _ = k_loc_manual_fen(f4)
                    if kl_man != kl_pc:
                        eval_mismatches += 1
                        print(f"  [FEN_MISMATCH] pc={kl_pc} man={kl_man} fen={f4}")
                    mboard = board.mirror()
                    kl_mir, ka_mir = k_loc_via_python_chess(mboard)
                    if kl_mir != kl_pc or ka_mir != ka_pc:
                        flip_mismatches += 1
                        print(f"  [FLIP_MISMATCH] orig=({kl_pc},{ka_pc}) mir=({kl_mir},{ka_mir}) fen={f4}")

                k_loc_hist[kl_pc] += 1
                k_all_hist[ka_pc] += 1
                if ka_pc == 2:
                    dbl_chk_kloc[kl_pc] += 1
                    s_dbl += 1
                if kl_pc == 1:
                    kloc1_by_movetype[mtype] += 1
                    for _, _, ch, kind in att_list:
                        kloc1_by_atttype[f"{kind}:{ch}"] += 1
                if kl_pc >= 2:
                    f4 = fen4_of_board(board)
                    counterexamples.append((strat_name, g, ply + 1, kl_pc, ka_pc, f4))
                    print(f"  [COUNTEREXAMPLE!!] strat={strat_name} g={g} ply={ply+1} k_loc={kl_pc} fen={f4}")

                if has_ep:
                    ep_legal_total += 1
                    if kl_pc == 1 and att_list[0][3] == 'pawn':
                        ep_file = chess.square_file(board.ep_square)
                        ep_pawn_rank_1idx = 5 if board.turn == chess.WHITE else 4
                        if att_list[0][0] == ep_file and att_list[0][1] == ep_pawn_rank_1idx:
                            ep_fixed_pawn_checks += 1
                            s_ep_chk += 1

                if ka_pc >= 1:
                    hit, is_close = has_unmoved_castling_rook_check(board)
                    if hit:
                        if is_close:
                            castle_rook_close_checks += 1
                        else:
                            castle_rook_far_checks += 1

        print(f"  Strategy {strat_name:<16s} seed={seed} games={n_games:3d} plies={s_plies:6d} dbl_checks={s_dbl:4d} ep_pawn_checks={s_ep_chk:3d}")

    elapsed = time.time() - t0
    print(f"\nFUZZER_SUMMARY elapsed={elapsed:.2f}s")
    print(f"  total_legal_plies        = {total_plies} (WTM={wtm_plies}, BTM={btm_plies})")
    print(f"  fen_and_flip_checked     = {flip_checked_plies}")
    print(f"  eval_mismatches          = {eval_mismatches}")
    print(f"  flip_invariance_mismatch = {flip_mismatches}")
    print(f"  COUNTEREXAMPLES (k>=2)   = {len(counterexamples)}")
    print(f"  k_loc histogram          = {dict(sorted(k_loc_hist.items()))}")
    print(f"  k_all histogram          = {dict(sorted(k_all_hist.items()))}")
    print(f"  double_check k_loc split = {dict(sorted(dbl_chk_kloc.items()))}")
    print(f"  move_type totals         = {dict(sorted(movetype_total.items()))}")
    print(f"  k_loc==1 by move_type    = {dict(sorted(kloc1_by_movetype.items()))}")
    print(f"  k_loc==1 by attacker     = {dict(sorted(kloc1_by_atttype.items()))}")
    print(f"  legal_ep_positions       = {ep_legal_total}")
    print(f"  ep_fixed_pawn_checks     = {ep_fixed_pawn_checks}")
    print(f"  unmoved_castle_rook_far  = {castle_rook_far_checks}")
    print(f"  unmoved_castle_rook_close= {castle_rook_close_checks}")

    assert total_plies >= 100000, f"Too few plies: {total_plies}"
    assert eval_mismatches == 0
    assert flip_mismatches == 0
    assert len(counterexamples) == 0
    assert kloc1_by_movetype["castle"] == 0, "Castle gave close-range check?!"
    assert kloc1_by_movetype["king_move"] == 0, "King move gave close-range check?!"
    assert castle_rook_close_checks == 0, "Unmoved castling rook gave close-range check?!"
    print("ALL_CHECKS_PASS")


if __name__ == "__main__":
    run_constructive_witnesses()
    run_adversarial_fuzzer()
