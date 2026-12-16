#!/usr/bin/env python3
r"""
Independent Verifier V-K2 — Step 4:
Exhaustive ZERO-FILTER python-chess brute-force verification of ALL 3,112 unreached
no-castling 3-man positions (U_nc = Static_nc \ Reached_nc):
  - First runs explicit POSITIVE CONTROLS for EVERY move type (quiet, captures of
    Q/R/B/N/P, quiet promotion, capture promotion, en passant capture, O-O, O-O-O,
    o-o, o-o-o) AND checks all 244 reachable GAP positions have >= 1 predecessor.
  - Then, for EVERY SINGLE ONE of the 3,112 x in U_nc, runs ZERO-FILTER (all empty
    squares in 0..63!) 1-ply predecessor enumeration in python-chess testing ALL move
    types under pure static validity (strictly more permissive than board.is_valid()).
  - Confirms EXACTLY 3,100 have ZERO valid 1-ply predecessors.
  - Confirms the remaining 12 each have 5 valid 1-ply predecessors (60 boards Y total),
    and runs ZERO-FILTER all-64-empty-squares 2nd-ply enumeration with relaxed
    post-condition (matching only piece_map and turn) confirming ZERO valid 2nd-ply
    predecessors Z for ALL 60 boards Y!
"""

import sys
import time
from collections import Counter
from pathlib import Path
import chess

ROOT = Path(r"c:\Users\eljay\Music\Chess Positions")
OUT_DIR = ROOT / "experiments" / "007-spotchecks" / "L-session5-exact3"
UNREACH_PATH = OUT_DIR / "unreached_nc_3112.txt"
NEWLY_REACHED_PATH = OUT_DIR / "pass2_newly_reached.txt"

CAP_TYPES = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN)
PROM_TYPES = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)


def d1_fen(b: chess.Board) -> str:
    return " ".join(b.fen(en_passant="legal").split()[:4])


def pure_static_valid(b: chess.Board) -> bool:
    st = b.status()
    return (st & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)) == chess.STATUS_VALID


def enumerate_1ply_predecessors_zero_filter(
    target_board: chess.Board,
    exact_d1_match: bool = True,
):
    """
    ZERO-FILTER brute-force 1-ply predecessor enumerator in python-chess.
    Tests EVERY empty square on the board (0..63) as origin for EVERY mover piece,
    ALL 6 capture possibilities (None, Q, R, B, N, P), ALL quiet & capture promotions,
    ALL en passant captures, and ALL castling moves (O-O, O-O-O).
    Uses pure_static_valid() (more permissive than is_valid()).
    """
    target_fen = d1_fen(target_board)
    target_pmap = target_board.piece_map()
    target_turn = target_board.turn
    mover = not target_turn
    opp = target_turn

    mover_items = [(sq, pc) for sq, pc in target_pmap.items() if pc.color == mover]
    empty_squares = [sq for sq in range(64) if sq not in target_pmap]
    results = []

    def check_candidate(b: chess.Board, mv: chess.Move, label: str):
        if not pure_static_valid(b):
            return
        if mv not in b.legal_moves:
            return
        b2 = b.copy(stack=False)
        b2.push(mv)
        if exact_d1_match:
            if d1_fen(b2) != target_fen:
                return
        else:
            if b2.turn != target_turn or b2.piece_map() != target_pmap:
                return
        results.append((d1_fen(b), mv.uci(), label, b.is_valid(), b.copy(stack=False)))

    # 1. Normal moves (quiet + capture) from EVERY empty square on the board
    for to_sq, pc in mover_items:
        tr = chess.square_rank(to_sq)
        caps = (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT) + (
            (chess.PAWN,) if 1 <= tr <= 6 else ()
        )
        base = target_board.copy(stack=False)
        base.turn = mover
        base.castling_rights = 0
        base.ep_square = None
        base.remove_piece_at(to_sq)

        for from_sq in empty_squares:
            if pc.piece_type == chess.PAWN and chess.square_rank(from_sq) in (0, 7):
                continue
            base.set_piece_at(from_sq, pc)
            mv = chess.Move(from_sq, to_sq)
            for cap in caps:
                if cap is None:
                    base.remove_piece_at(to_sq)
                    check_candidate(base, mv, "quiet")
                else:
                    base.set_piece_at(to_sq, chess.Piece(cap, opp))
                    check_candidate(base, mv, f"cap_{chess.piece_symbol(cap)}")
            base.remove_piece_at(from_sq)
            base.remove_piece_at(to_sq)

    # 2. Quiet and capture promotions
    prom_rank = 7 if mover == chess.WHITE else 0
    orig_rank = 6 if mover == chess.WHITE else 1
    for to_sq, pc in mover_items:
        if pc.piece_type in PROM_TYPES and chess.square_rank(to_sq) == prom_rank:
            tf = chess.square_file(to_sq)
            for df in (-1, 0, 1):
                ff = tf + df
                if not (0 <= ff < 8):
                    continue
                from_sq = chess.square(ff, orig_rank)
                if from_sq in target_pmap:
                    continue
                base = target_board.copy(stack=False)
                base.turn = mover
                base.castling_rights = 0
                base.ep_square = None
                base.remove_piece_at(to_sq)
                base.set_piece_at(from_sq, chess.Piece(chess.PAWN, mover))
                mv = chess.Move(from_sq, to_sq, promotion=pc.piece_type)
                if df == 0:
                    check_candidate(base, mv, f"prom_quiet_{chess.piece_symbol(pc.piece_type)}")
                else:
                    for cap in CAP_TYPES:
                        base.set_piece_at(to_sq, chess.Piece(cap, opp))
                        check_candidate(
                            base,
                            mv,
                            f"prom_cap_{chess.piece_symbol(cap)}_to_{chess.piece_symbol(pc.piece_type)}",
                        )

    # 3. En passant captures
    ep_land_rank = 5 if mover == chess.WHITE else 2
    ep_from_rank = 4 if mover == chess.WHITE else 3
    ep_behind_rank = 6 if mover == chess.WHITE else 1
    for to_sq, pc in mover_items:
        if pc.piece_type == chess.PAWN and chess.square_rank(to_sq) == ep_land_rank:
            tf = chess.square_file(to_sq)
            cap_sq = chess.square(tf, ep_from_rank)
            behind_sq = chess.square(tf, ep_behind_rank)
            if cap_sq in target_pmap or behind_sq in target_pmap:
                continue
            for df in (-1, 1):
                ff = tf + df
                if not (0 <= ff < 8):
                    continue
                from_sq = chess.square(ff, ep_from_rank)
                if from_sq in target_pmap:
                    continue
                base = target_board.copy(stack=False)
                base.turn = mover
                base.castling_rights = 0
                base.remove_piece_at(to_sq)
                base.set_piece_at(from_sq, chess.Piece(chess.PAWN, mover))
                base.set_piece_at(cap_sq, chess.Piece(chess.PAWN, opp))
                base.ep_square = to_sq
                check_candidate(base, chess.Move(from_sq, to_sq), "ep_capture")

    # 4. Castling moves (O-O and O-O-O)
    if mover == chess.WHITE:
        castling_trials = [
            (chess.G1, chess.F1, chess.E1, chess.H1, (chess.E1, chess.H1), chess.BB_H1, chess.BB_A1, chess.A1, "O-O"),
            (chess.C1, chess.D1, chess.E1, chess.A1, (chess.E1, chess.A1, chess.B1), chess.BB_A1, chess.BB_H1, chess.H1, "O-O-O"),
        ]
    else:
        castling_trials = [
            (chess.G8, chess.F8, chess.E8, chess.H8, (chess.E8, chess.H8), chess.BB_H8, chess.BB_A8, chess.A8, "o-o"),
            (chess.C8, chess.D8, chess.E8, chess.A8, (chess.E8, chess.A8, chess.B8), chess.BB_A8, chess.BB_H8, chess.H8, "o-o-o"),
        ]
    for k_dst, r_dst, k_src, r_src, empties, cr_main, cr_other, other_rook_sq, lbl in castling_trials:
        if (
            target_pmap.get(k_dst) == chess.Piece(chess.KING, mover)
            and target_pmap.get(r_dst) == chess.Piece(chess.ROOK, mover)
            and all(sq not in target_pmap for sq in empties)
        ):
            cr_options = [cr_main]
            if target_pmap.get(other_rook_sq) == chess.Piece(chess.ROOK, mover):
                cr_options.append(cr_main | cr_other)
            for cr_bb in cr_options:
                base = target_board.copy(stack=False)
                base.turn = mover
                base.ep_square = None
                base.remove_piece_at(k_dst)
                base.remove_piece_at(r_dst)
                base.set_piece_at(k_src, chess.Piece(chess.KING, mover))
                base.set_piece_at(r_src, chess.Piece(chess.ROOK, mover))
                base.castling_rights = cr_bb
                check_candidate(base, chess.Move(k_src, k_dst), f"castle_{lbl}")

    return results


def run_positive_controls():
    """Verify enumerate_1ply_predecessors_zero_filter detects EVERY FIDE move type."""
    tests = [
        ("quiet + all 5 caps", "8/8/4k3/8/3Q4/8/8/4K3 b - -", {"quiet", "cap_q", "cap_r", "cap_b", "cap_n", "cap_p"}),
        ("prom_quiet + prom_cap (W)", "B7/8/2k5/8/8/8/8/4K3 b - -", {"prom_quiet_b", "prom_cap_q_to_b", "prom_cap_r_to_b", "prom_cap_b_to_b", "prom_cap_n_to_b"}),
        ("prom_quiet + prom_cap (B)", "4k3/8/8/8/8/2K5/8/b7 w - -", {"prom_quiet_b", "prom_cap_q_to_b", "prom_cap_r_to_b", "prom_cap_b_to_b", "prom_cap_n_to_b"}),
        ("ep_capture (W)", "4k3/8/3P4/8/8/8/8/4K3 b - -", {"ep_capture"}),
        ("ep_capture (B)", "4k3/8/8/8/8/3p4/8/4K3 w - -", {"ep_capture"}),
        ("castle O-O", "4k3/8/8/8/8/8/8/5RK1 b - -", {"castle_O-O"}),
        ("castle O-O-O", "4k3/8/8/8/8/8/8/2KR4 b - -", {"castle_O-O-O"}),
        ("castle o-o", "5rk1/8/8/8/8/8/8/4K3 w - -", {"castle_o-o"}),
        ("castle o-o-o", "2kr4/8/8/8/8/8/8/4K3 w - -", {"castle_o-o-o"}),
    ]
    print("=== POSITIVE CONTROLS FOR PREDECESSOR ENUMERATOR ===")
    for name, fen, expected_labels in tests:
        b = chess.Board(fen + " 0 1")
        preds = enumerate_1ply_predecessors_zero_filter(b, exact_d1_match=True)
        got_labels = {p[2] for p in preds}
        missing = expected_labels - got_labels
        assert not missing, f"Positive control {name!r} missed labels {missing} (got {got_labels})"
        print(f"  [PASS] {name:24s}: found {len(preds):4d} preds, all required labels present {sorted(expected_labels)}")

    # Also test all 244 reachable GAP positions (every single one must have >= 1 valid 1-ply pred!)
    gap_fens = [ln.strip() for ln in NEWLY_REACHED_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(gap_fens) == 244, f"Expected 244 newly reached gap FENs, got {len(gap_fens)}"
    min_gap_preds = 10**9
    for gf in gap_fens:
        b = chess.Board(gf + " 0 1")
        preds = enumerate_1ply_predecessors_zero_filter(b, exact_d1_match=True)
        min_gap_preds = min(min_gap_preds, len(preds))
        assert len(preds) >= 1, f"Reachable GAP position {gf} had 0 predecessors!"
    print(f"  [PASS] All 244 reachable GAP positions have >= 1 valid 1-ply predecessor (min={min_gap_preds})\n")


def classify_unreach_3man(b: chess.Board, n_preds: int) -> str:
    pmap = b.piece_map()
    non_king = [(sq, pc) for sq, pc in pmap.items() if pc.piece_type != chess.KING]
    psq, pc = non_king[0]
    owner = pc.color
    pt = pc.piece_type
    opp_k = b.king(not owner)
    otm = (b.turn == owner)

    if n_preds > 0:
        return f"2ply_{chess.piece_symbol(pt).upper()}_{'W' if owner else 'B'}_{'otm' if otm else 'opp'}"
    if otm:
        assert opp_k in (chess.A1, chess.H1, chess.A8, chess.H8)
        return f"1ply_opp_king_retro_stalemate_{chess.piece_symbol(pt).upper()}"
    if pt == chess.PAWN:
        home_r = 1 if owner == chess.WHITE else 6
        assert chess.square_rank(psq) == home_r
        return "1ply_home_pawn_check" if b.is_check() else "1ply_owner_king_retro_stalemate"
    if pt == chess.BISHOP:
        assert b.is_check()
        non_prom_corners = (chess.A1, chess.H1) if owner == chess.WHITE else (chess.A8, chess.H8)
        return "1ply_corner_bishop_check" if psq in non_prom_corners else "1ply_edge_blocked_bishop_check"
    if pt == chess.ROOK:
        assert b.is_check()
        return "1ply_corner_rook_check"
    return f"1ply_OTHER_{chess.piece_symbol(pt).upper()}"


def main() -> int:
    t0 = time.perf_counter()
    run_positive_controls()

    fens = [ln.strip() for ln in UNREACH_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    print(f"=== STEP 4: ZERO-FILTER EXHAUSTIVE PYTHON-CHESS CHECK OF ALL {len(fens)} UNREACHED NC POSITIONS ===")
    assert len(fens) == 3112

    zero_pred_fens = []
    nonzero_pred_cases = []
    per_class_1ply = Counter()
    per_class_2ply = Counter()
    taxonomy = Counter()

    for fen in fens:
        b = chess.Board(fen + " 0 1")
        assert b.is_valid(), f"Position not valid: {fen}"
        preds = enumerate_1ply_predecessors_zero_filter(b, exact_d1_match=True)

        pmap = b.piece_map()
        psq, pc = [(sq, p) for sq, p in pmap.items() if p.piece_type != chess.KING][0]
        key = (
            chess.piece_symbol(pc.piece_type).upper(),
            "W" if pc.color == chess.WHITE else "B",
            "otm" if b.turn == pc.color else "opp",
        )
        taxonomy[classify_unreach_3man(b, len(preds))] += 1

        if len(preds) == 0:
            zero_pred_fens.append(fen)
            per_class_1ply[key] += 1
        else:
            nonzero_pred_cases.append((fen, preds))
            per_class_2ply[key] += 1

    t1 = time.perf_counter()
    print(f"\nZero-filter 1-ply scan of ALL 3,112 positions completed in {t1 - t0:.2f} s:")
    print(f"  Strictly 0 valid 1-ply predecessors (1-ply unreachable): {len(zero_pred_fens)}")
    print(f"  >= 1 valid 1-ply predecessors (candidates for 2-ply)   : {len(nonzero_pred_cases)}")

    print("\nTaxonomy breakdown (all 3,112 no-castling unreachable):")
    for k, v in sorted(taxonomy.items()):
        print(f"  {k:40s}: {v:5d}")

    print("\nPer-class 1-ply and 2-ply unreachable (otm / opp):")
    for pt in ("Q", "R", "B", "N", "P"):
        for col in ("W", "B"):
            otm = per_class_1ply[(pt, col, "otm")]
            opp = per_class_1ply[(pt, col, "opp")]
            otm2 = per_class_2ply[(pt, col, "otm")]
            opp2 = per_class_2ply[(pt, col, "opp")]
            print(f"  K{pt} ({col}) vs K: 1-ply = {otm:3d} / {opp:4d}   |   2-ply = {otm2:2d} / {opp2:2d}")

    print("\n=== 2-PLY EXHAUSTIVE ZERO-FILTER BRUTE-FORCE CHECK (ALL 64 EMPTY SQUARES) ===")
    total_y_boards = 0
    total_z_found = 0
    for idx, (fen, preds) in enumerate(nonzero_pred_cases, start=1):
        print(f"\n  [{idx:2d}] X = {fen}  (1-ply predecessors: {len(preds)})")
        for y_fen, y_mv, y_lbl, y_strict, y_board in preds:
            total_y_boards += 1
            z_preds = enumerate_1ply_predecessors_zero_filter(y_board, exact_d1_match=False)
            total_z_found += len(z_preds)
            print(f"       Y = {y_fen:38s} --({y_mv}, {y_lbl:7s}, strict={y_strict})--> X  |  2nd-ply preds Z: {len(z_preds)}")
            if z_preds:
                for zp in z_preds[:5]:
                    print(f"         UNEXPECTED Z: {zp[:4]}")

    print(f"\n2-ply summary: checked {len(nonzero_pred_cases)} X positions, {total_y_boards} Y predecessors -> {total_z_found} Z predecessors found!")
    print(f"Total elapsed: {time.perf_counter() - t0:.2f} s")

    ok = (
        len(zero_pred_fens) == 3100
        and len(nonzero_pred_cases) == 12
        and total_y_boards == 60
        and total_z_found == 0
    )
    print(f"VERDICT: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
