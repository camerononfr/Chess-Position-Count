#!/usr/bin/env python3
"""
V-Q Clean-Room Mission B — Layer 5 (python-chess tier):
  5b. Zero-filter python-chess 1-ply retro on 50,000 stratified random U_1 states.
  5c. Zero-filter python-chess depth-d retro (relaxed post-condition + C1 + Castling-STM) on 100% of U_2+.
  5d. Exact pattern verification of 100% of U_C1 (exact 26,612 KBPvK C1 positions).
Built strictly from first principles.
"""
import argparse
import ctypes
import random
import time
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)


def pure_static_valid(b: chess.Board) -> bool:
    st = b.status()
    bad = st & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)
    return bad == chess.STATUS_VALID


def is_c1(b: chess.Board) -> bool:
    for bsq, psq, col in (
        (chess.A1, chess.B2, chess.WHITE),
        (chess.H1, chess.G2, chess.WHITE),
        (chess.A8, chess.B7, chess.BLACK),
        (chess.H8, chess.G7, chess.BLACK),
    ):
        pb, pp = b.piece_at(bsq), b.piece_at(psq)
        if pb and pp and pb.color == col and pb.piece_type == chess.BISHOP and pp.color == col and pp.piece_type == chess.PAWN:
            return True
    return False


def violates_castling_stm(b: chess.Board) -> bool:
    cr = b.castling_rights
    if cr & (chess.BB_H1 | chess.BB_A1):
        unm = chess.BB_E1 | (cr & (chess.BB_H1 | chess.BB_A1)) | (b.pieces_mask(chess.PAWN, chess.WHITE) & chess.BB_RANK_2)
        if (b.occupied_co[chess.WHITE] & ~unm) == 0 and b.turn == chess.BLACK:
            return True
    if cr & (chess.BB_H8 | chess.BB_A8):
        unm = chess.BB_E8 | (cr & (chess.BB_H8 | chess.BB_A8)) | (b.pieces_mask(chess.PAWN, chess.BLACK) & chess.BB_RANK_7)
        if (b.occupied_co[chess.BLACK] & ~unm) == 0 and b.turn == chess.WHITE:
            return True
    return False


def valid_superset_cr(b: chess.Board, base_cr: int):
    elig = 0
    if b.king(chess.WHITE) == chess.E1:
        if b.piece_at(chess.H1) == chess.Piece(chess.ROOK, chess.WHITE):
            elig |= chess.BB_H1
        if b.piece_at(chess.A1) == chess.Piece(chess.ROOK, chess.WHITE):
            elig |= chess.BB_A1
    if b.king(chess.BLACK) == chess.E8:
        if b.piece_at(chess.H8) == chess.Piece(chess.ROOK, chess.BLACK):
            elig |= chess.BB_H8
        if b.piece_at(chess.A8) == chess.Piece(chess.ROOK, chess.BLACK):
            elig |= chess.BB_A8
    if (elig & base_cr) != base_cr:
        return []
    extra = elig & ~base_cr
    bits = [bit for bit in (chess.BB_H1, chess.BB_A1, chess.BB_H8, chess.BB_A8) if extra & bit]
    out = []
    for sub in range(1 << len(bits)):
        m = base_cr
        for i, bit in enumerate(bits):
            if (sub >> i) & 1:
                m |= bit
        out.append(m)
    return out


def zero_filter_1ply_preds_py(target: chess.Board, relaxed_post: bool = False, stop_on_first: bool = True):
    """
    Exhaustive ZERO-FILTER 1-ply predecessor enumeration in python-chess 1.11.2.
    - If relaxed_post == False: checks exact 4-field D1 FEN equality (en_passant='legal').
    - If relaxed_post == True (for depth >= 2 ancestors, per V-K2 gold standard!): checks ONLY
      piece_map() and turn equality (ignoring castling_rights and ep_square on Z -> Y, strictly more permissive!).
    """
    target_fen4 = " ".join(target.fen(en_passant="legal").split()[:4])
    target_pm = target.piece_map()
    target_turn = target.turn
    mover = not target.turn
    victim = target.turn
    mover_sqs = [sq for sq, p in target_pm.items() if p.color == mover]
    empty_sqs = [sq for sq in range(64) if sq not in target_pm]
    base_cr = 0 if relaxed_post else target.castling_rights
    preds = []

    def try_move(b: chess.Board, mv: chess.Move):
        if not b.is_pseudo_legal(mv):
            return False
        if not pure_static_valid(b):
            return False
        if is_c1(b) or violates_castling_stm(b):
            return False
        if not b.is_legal(mv):
            return False
        b.push(mv)
        if relaxed_post:
            ok = (
                b.turn == target_turn
                and b.piece_map() == target_pm
                and (target.ep_square is None or b.ep_square == target.ep_square)
            )
        else:
            ok = (" ".join(b.fen(en_passant="legal").split()[:4]) == target_fen4)
        b.pop()
        return ok

    # 1. Normal moves (all 64 empty squares, all 5 capture types + quiet, quiet & capture promotions)
    prom_r = 7 if mover == chess.WHITE else 0
    for to_sq in mover_sqs:
        pc = target_pm[to_sq]
        orig_pts = [pc.piece_type]
        if chess.square_rank(to_sq) == prom_r and pc.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            orig_pts.append(chess.PAWN)
        cap_pts = [None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
        if 1 <= chess.square_rank(to_sq) <= 6:
            cap_pts.append(chess.PAWN)
        for orig_pt in orig_pts:
            prom_arg = pc.piece_type if (orig_pt == chess.PAWN and pc.piece_type != chess.PAWN) else None
            for from_sq in empty_sqs:
                if orig_pt == chess.PAWN and chess.square_rank(from_sq) in (0, 7):
                    continue
                if orig_pt == chess.KNIGHT and not ((chess.BB_KNIGHT_ATTACKS[from_sq] >> to_sq) & 1):
                    continue
                if orig_pt == chess.KING and not ((chess.BB_KING_ATTACKS[from_sq] >> to_sq) & 1):
                    continue
                if orig_pt == chess.BISHOP and not ((chess.BB_DIAG_ATTACKS[from_sq][0] >> to_sq) & 1):
                    continue
                if orig_pt == chess.ROOK and not (((chess.BB_RANK_ATTACKS[from_sq][0] | chess.BB_FILE_ATTACKS[from_sq][0]) >> to_sq) & 1):
                    continue
                if orig_pt == chess.QUEEN and not (((chess.BB_DIAG_ATTACKS[from_sq][0] | chess.BB_RANK_ATTACKS[from_sq][0] | chess.BB_FILE_ATTACKS[from_sq][0]) >> to_sq) & 1):
                    continue
                if orig_pt == chess.PAWN:
                    df = abs(chess.square_file(to_sq) - chess.square_file(from_sq))
                    dr = chess.square_rank(to_sq) - chess.square_rank(from_sq)
                    if mover == chess.WHITE:
                        if not ((df == 0 and dr in (1, 2)) or (df == 1 and dr == 1)):
                            continue
                    else:
                        if not ((df == 0 and dr in (-1, -2)) or (df == 1 and dr == -1)):
                            continue
                mv = chess.Move(from_sq, to_sq, promotion=prom_arg)
                b = target.copy(stack=False)
                b.turn = mover
                b.ep_square = None
                b.remove_piece_at(to_sq)
                b.set_piece_at(from_sq, chess.Piece(orig_pt, mover))
                for cap_pt in cap_pts:
                    if cap_pt is None:
                        b.remove_piece_at(to_sq)
                    else:
                        b.set_piece_at(to_sq, chess.Piece(cap_pt, victim))
                    masks = [0] if relaxed_post else valid_superset_cr(b, base_cr)
                    for m in masks:
                        b.castling_rights = m
                        if try_move(b, mv):
                            preds.append(b.copy(stack=False))
                            if stop_on_first:
                                return preds

    # 2. En Passant un-capture (only if target.ep_square is None or relaxed_post)
    if relaxed_post or target.ep_square is None:
        ep_to_r = 5 if mover == chess.WHITE else 2
        ep_from_r = 4 if mover == chess.WHITE else 3
        ep_orig_r = 6 if mover == chess.WHITE else 1
        for to_sq in mover_sqs:
            if target_pm[to_sq].piece_type != chess.PAWN or chess.square_rank(to_sq) != ep_to_r:
                continue
            ef = chess.square_file(to_sq)
            cap_sq = chess.square(ef, ep_from_r)
            orig_sq = chess.square(ef, ep_orig_r)
            if cap_sq in target_pm or orig_sq in target_pm:
                continue
            for df in (-1, 1):
                wf = ef + df
                if not (0 <= wf < 8):
                    continue
                from_sq = chess.square(wf, ep_from_r)
                if from_sq in target_pm:
                    continue
                b = target.copy(stack=False)
                b.turn = mover
                b.remove_piece_at(to_sq)
                b.set_piece_at(from_sq, chess.Piece(chess.PAWN, mover))
                b.set_piece_at(cap_sq, chess.Piece(chess.PAWN, victim))
                b.ep_square = to_sq
                mv = chess.Move(from_sq, to_sq)
                masks = [0] if relaxed_post else valid_superset_cr(b, base_cr)
                for m in masks:
                    b.castling_rights = m
                    if not (pure_static_valid(b) and b.has_legal_en_passant()):
                        continue
                    z = b.copy(stack=False)
                    z.turn = victim
                    z.ep_square = None
                    z.remove_piece_at(cap_sq)
                    z.set_piece_at(orig_sq, chess.Piece(chess.PAWN, victim))
                    if pure_static_valid(z) and not is_c1(z) and not violates_castling_stm(z) and try_move(b, mv):
                        preds.append(b.copy(stack=False))
                        if stop_on_first:
                            return preds

    # 3. Un-castling
    if relaxed_post or target.ep_square is None:
        specs = (
            [(chess.G1, chess.F1, chess.E1, chess.H1, chess.BB_H1),
             (chess.C1, chess.D1, chess.E1, chess.A1, chess.BB_A1)]
            if mover == chess.WHITE else
            [(chess.G8, chess.F8, chess.E8, chess.H8, chess.BB_H8),
             (chess.C8, chess.D8, chess.E8, chess.A8, chess.BB_A8)]
        )
        for k_to, r_to, k_from, r_from, need_bit in specs:
            if (
                target_pm.get(k_to) == chess.Piece(chess.KING, mover)
                and target_pm.get(r_to) == chess.Piece(chess.ROOK, mover)
                and k_from not in target_pm
                and r_from not in target_pm
            ):
                b = target.copy(stack=False)
                b.turn = mover
                b.ep_square = None
                b.remove_piece_at(k_to)
                b.remove_piece_at(r_to)
                b.set_piece_at(k_from, chess.Piece(chess.KING, mover))
                b.set_piece_at(r_from, chess.Piece(chess.ROOK, mover))
                mv = chess.Move(k_from, k_to)
                for m in valid_superset_cr(b, base_cr):
                    if not (m & need_bit):
                        continue
                    b.castling_rights = m
                    if try_move(b, mv):
                        preds.append(b.copy(stack=False))
                        if stop_on_first:
                            return preds

    return preds


def refute_depth_d(board: chess.Board, max_depth: int) -> int:
    """
    Returns exact refutation depth d <= max_depth if EVERY backward path dies within d plies
    (under zero-filter python-chess + relaxed_post for plies >= 2 + C1 + Castling-STM), or 0 if not refuted!
    """
    # Depth 1 (exact 4-field post)
    p1 = zero_filter_1ply_preds_py(board, relaxed_post=False, stop_on_first=False)
    if not p1:
        return 1
    if max_depth <= 1:
        return 0
    # Deduplicate by (piece_map_fen, turn, ep_square) for relaxed deeper search
    def key(b: chess.Board):
        parts = b.fen().split()
        return (parts[0], parts[1], b.ep_square)

    frontier = {key(b): b for b in p1}
    for d in range(2, max_depth + 1):
        next_frontier = {}
        for b in frontier.values():
            preds = zero_filter_1ply_preds_py(b, relaxed_post=True, stop_on_first=(d == max_depth))
            if preds:
                if d == max_depth:
                    return 0  # survived to max_depth!
                for nb in preds:
                    next_frontier[key(nb)] = nb
        if not next_frontier:
            return d
        frontier = next_frontier
    return 0


def audit_c1_exact():
    """Verify exact 26,612 C1 static positions in KBPvK directly in python-chess."""
    t0 = time.perf_counter()
    tot = 0
    by_corner = {}
    corners = [
        ("wBa1_wPb2", chess.A1, chess.B2, chess.WHITE),
        ("wBh1_wPg2", chess.H1, chess.G2, chess.WHITE),
        ("bBa8_bPb7", chess.A8, chess.B7, chess.BLACK),
        ("bBh8_bPg7", chess.H8, chess.G7, chess.BLACK),
    ]
    for name, bsq, psq, col in corners:
        otm = opp = 0
        for wk in range(64):
            if wk in (bsq, psq):
                continue
            for bk in range(64):
                if bk in (bsq, psq, wk) or chess.square_distance(wk, bk) <= 1:
                    continue
                b = chess.Board(None)
                b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                b.set_piece_at(bsq, chess.Piece(chess.BISHOP, col))
                b.set_piece_at(psq, chess.Piece(chess.PAWN, col))
                for turn in (chess.WHITE, chess.BLACK):
                    b.turn = turn
                    if pure_static_valid(b):
                        assert is_c1(b)
                        if turn == col:
                            otm += 1
                        else:
                            opp += 1
        by_corner[name] = (otm, opp, otm + opp)
        tot += otm + opp
    dt = time.perf_counter() - t0
    print(f"=== V-Q Layer 5d: Exhaustive python-chess U_C1 Audit ({dt:.2f} s) ===")
    for k, (otm, opp, s) in by_corner.items():
        print(f"  {k}: otm={otm:,}, opp={opp:,}, total={s:,}")
    print(f"  GRAND TOTAL U_C1 = {tot:,} (expected 26,612)")
    assert tot == 26_612
    print("LAYER 5d VERDICT: PASS")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-c1", action="store_true")
    ap.add_argument("--audit-u1", type=str, help="Path to U_1 FENs file")
    ap.add_argument("--sample-u1", type=int, default=50000)
    ap.add_argument("--audit-u2", type=str, help="Path to U_2+ FENs file")
    ap.add_argument("--max-depth", type=int, default=4)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        print("=== V-Q Layer 5 Python Self-Test ===")
        w2 = chess.Board("8/8/8/8/8/1k6/bP6/K7 b - - 0 1")
        d = refute_depth_d(w2, max_depth=3)
        print(f"  W2 (2-ply KPvKB): refuted at depth d={d} (expected 2)")
        assert d == 2
        w1c = chess.Board("8/8/8/8/3k4/P7/8/B3K3 b - - 0 1")
        d1 = refute_depth_d(w1c, max_depth=2)
        print(f"  W1c (C1-descendant): refuted at depth d={d1} (expected 1)")
        assert d1 == 1
        w5 = chess.Board("2Rk4/8/8/8/8/8/8/3R1K2 b - - 0 1")
        p5 = zero_filter_1ply_preds_py(w5, relaxed_post=False, stop_on_first=True)
        print(f"  W5 (reachable KRRvK prom dbl-chk): preds={len(p5)} (expected >= 1)")
        assert len(p5) >= 1
        print("SELF-TEST PASS")
        return

    if args.audit_c1:
        audit_c1_exact()

    if args.audit_u1:
        t0 = time.perf_counter()
        lines = [ln.strip() for ln in Path(args.audit_u1).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
        rng = random.Random(2026120651)
        if len(lines) > args.sample_u1:
            sample = rng.sample(lines, args.sample_u1)
        else:
            sample = lines
        failures = 0
        for i, fen in enumerate(sample):
            fen4 = " ".join(fen.split()[:4])
            b = chess.Board(fen4 + " 0 1")
            preds = zero_filter_1ply_preds_py(b, relaxed_post=False, stop_on_first=True)
            if preds:
                failures += 1
                if failures <= 10:
                    print(f"U1 FAILURE #{failures}: {fen4} -> pred {preds[0].fen()}")
        dt = time.perf_counter() - t0
        print(f"=== V-Q Layer 5b: python-chess Zero-Filter U_1 Sample Audit ===")
        print(f"Sampled {len(sample):,} / {len(lines):,} | Failures: {failures} | Elapsed: {dt:.2f} s")
        assert failures == 0
        print("LAYER 5b VERDICT: PASS")

    if args.audit_u2:
        t0 = time.perf_counter()
        lines = [ln.strip() for ln in Path(args.audit_u2).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
        depth_counts = {}
        failures = 0
        for fen in lines:
            fen4 = " ".join(fen.split()[:4])
            b = chess.Board(fen4 + " 0 1")
            d = refute_depth_d(b, max_depth=args.max_depth)
            if d == 0:
                failures += 1
                if failures <= 10:
                    print(f"U2+ FAILURE #{failures}: {fen4} survived depth {args.max_depth}")
            else:
                depth_counts[d] = depth_counts.get(d, 0) + 1
        dt = time.perf_counter() - t0
        print(f"=== V-Q Layer 5c: python-chess Zero-Filter 100% U_2+ Depth-d Audit ===")
        print(f"Checked: {len(lines):,} | Depth histogram: {sorted(depth_counts.items())} | Failures: {failures} | Elapsed: {dt:.2f} s")
        assert failures == 0
        print("LAYER 5c VERDICT: PASS")


if __name__ == "__main__":
    main()
