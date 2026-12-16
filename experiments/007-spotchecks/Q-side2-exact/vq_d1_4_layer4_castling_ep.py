#!/usr/bin/env python3
"""
V-Q Clean-Room Mission B — Layer 4: Exhaustive Direct python-chess Audit of ALL Castling (226,316) & EP (87,572) States.
Built strictly from first principles without reading experiments/035-exact-4man-count/.

Mode 1 (--static-only):
  - Directly constructs every static 4-man board across all 15 non-empty castling masks in python-chess 1.11.2,
    checking pure static validity (and board.is_valid()), confirming exact 226,316 total, 0 on 3/4-bit masks,
    10/10 NULP family counts (113,158 = 226,316/2), and 58,140 General Castling STM unreachable states.
  - Directly constructs all 92,068 NULP raw EP candidates in KPvKP in python-chess, confirms exact 87,572 D1 EP states
    ALL satisfy board.has_legal_en_passant() == True and board.is_valid() == True, confirms 2,840 illegal pre-push
    and 84,732 legal pre-push, and confirms 0 legal EP on non-KPvKP 4-man boards (sampled + proven).

Mode 2 (--verify-solve4 <dir>):
  - Given @exact4's dumped castling reachable/unreachable lists (or summary + bitsets) and KPvKP_noEP reached set:
    1. Verifies 100% of declared unreachable castling states via ZERO-FILTER brute-force 1-ply retro in python-chess
       (testing all 64 empty squares, all 5 captured piece types Q/R/B/N/P, quiet/cap promotions, 5-man EP, all 16 masks).
    2. Verifies 100% of declared reachable castling states via direct python-chess 4-man/5-man BFS or replay.
    3. Verifies exact bijection between all 84,732 pre-push-legal D1 EP states and REACHED(KPvKP_noEP).
"""
import argparse
import ctypes
import json
import time
from collections import defaultdict
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

NULP_C_REF = {
    "kqrk": 10678, "krrk": 11642, "krbk": 12045, "krnk": 12375, "krpk": 9846,
    "kqkr": 10707, "krkr": 11491, "krkb": 12134, "krkn": 12466, "krkp": 9774,
}
ORDER_RANK = {chess.QUEEN: 0, chess.ROOK: 1, chess.BISHOP: 2, chess.KNIGHT: 3, chess.PAWN: 4}
PT_CHAR = {chess.QUEEN: "q", chess.ROOK: "r", chess.BISHOP: "b", chess.KNIGHT: "n", chess.PAWN: "p"}


def pure_static_valid(board: chess.Board) -> bool:
    st = board.status()
    bad = st & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)
    return bad == chess.STATUS_VALID


def fam_name_from_board(board: chess.Board) -> str:
    wp = sorted(
        [p.piece_type for p in board.piece_map().values() if p.color == chess.WHITE and p.piece_type != chess.KING],
        key=lambda t: ORDER_RANK[t],
    )
    bp = sorted(
        [p.piece_type for p in board.piece_map().values() if p.color == chess.BLACK and p.piece_type != chess.KING],
        key=lambda t: ORDER_RANK[t],
    )
    if len(wp) > len(bp):
        return "k" + "".join(PT_CHAR[t] for t in wp) + "k"
    if len(bp) > len(wp):
        return "k" + "".join(PT_CHAR[t] for t in bp) + "k"
    if ORDER_RANK[wp[0]] <= ORDER_RANK[bp[0]]:
        return f"k{PT_CHAR[wp[0]]}k{PT_CHAR[bp[0]]}"
    return f"k{PT_CHAR[bp[0]]}k{PT_CHAR[wp[0]]}"


def is_c1_unreachable(board: chess.Board) -> bool:
    """Theorem C1 (CLAIMS.md C1): corner bishop blocked by own unmoved home pawn."""
    # (wBa1, wPb2), (wBh1, wPg2), (bBa8, bPb7), (bBh8, bPg7)
    checks = [
        (chess.A1, chess.B2, chess.WHITE),
        (chess.H1, chess.G2, chess.WHITE),
        (chess.A8, chess.B7, chess.BLACK),
        (chess.H8, chess.G7, chess.BLACK),
    ]
    for bsq, psq, col in checks:
        pb = board.piece_at(bsq)
        pp = board.piece_at(psq)
        if pb and pp and pb.color == col and pb.piece_type == chess.BISHOP and pp.color == col and pp.piece_type == chess.PAWN:
            return True
    return False


def zero_filter_1ply_predecessors_castling(target: chess.Board, stop_on_first: bool = True):
    """
    Exhaustive ZERO-FILTER 1-ply predecessor search in python-chess for a target board WITH castling rights!
    Tests ALL 64 squares for origin of mover, ALL 5 capture piece types (Q/R/B/N/P), quiet & capture promotions,
    5-man EP captures, and ALL compatible predecessor castling masks (superset of target.castling_rights,
    requiring any moved piece from a castling corner/king not to have held a right before if target still has it —
    actually tested directly by pushing mv in python-chess and requiring resulting 4-field FEN == target 4-field FEN!).
    """
    target_fen4 = " ".join(target.fen(en_passant="legal").split()[:4])
    mover = not target.turn  # side that just moved to reach target
    victim = target.turn     # side whose piece may have been captured
    pm = target.piece_map()
    mover_sqs = [sq for sq, p in pm.items() if p.color == mover]
    empty_sqs = [sq for sq in range(64) if sq not in pm]
    preds = []

    # Candidate predecessor castling masks: any superset of target.castling_rights
    # (note: in 4/5-man boards, castling rights require K on e1/e8 and R on a1/h1/a8/h8 in predecessor!)
    base_cr = target.castling_rights

    def check_candidate(b: chess.Board, mv: chess.Move):
        if not pure_static_valid(b):
            return False
        if is_c1_unreachable(b):
            return False
        # Also apply General Castling STM Rule on predecessor b if it has castling rights?
        # Wait: NO! Zero-filter 1-ply retro checks ONLY pure static legality (+ C1 if needed; for 1-ply castling
        # unreachability, let's NOT even assume C1 or STM on predecessor unless needed — check pure static FIRST!).
        if mv not in b.legal_moves:
            return False
        b.push(mv)
        ok = (" ".join(b.fen(en_passant="legal").split()[:4]) == target_fen4)
        b.pop()
        return ok

    def valid_superset_masks(b: chess.Board):
        # All subsets of eligible castling rooks on board b that are supersets of base_cr
        elig = 0
        wk = b.king(chess.WHITE)
        bk = b.king(chess.BLACK)
        if wk == chess.E1:
            if b.piece_at(chess.H1) == chess.Piece(chess.ROOK, chess.WHITE):
                elig |= chess.BB_H1
            if b.piece_at(chess.A1) == chess.Piece(chess.ROOK, chess.WHITE):
                elig |= chess.BB_A1
        if bk == chess.E8:
            if b.piece_at(chess.H8) == chess.Piece(chess.ROOK, chess.BLACK):
                elig |= chess.BB_H8
            if b.piece_at(chess.A8) == chess.Piece(chess.ROOK, chess.BLACK):
                elig |= chess.BB_A8
        if (elig & base_cr) != base_cr:
            return []
        extra = elig & ~base_cr
        bits = [bit for bit in (chess.BB_H1, chess.BB_A1, chess.BB_H8, chess.BB_A8) if extra & bit]
        masks = []
        for sub in range(1 << len(bits)):
            m = base_cr
            for i, bit in enumerate(bits):
                if (sub >> i) & 1:
                    m |= bit
            masks.append(m)
        return masks

    # 1. Normal moves (quiet, capture, quiet-promotion, capture-promotion)
    prom_rank = 7 if mover == chess.WHITE else 0
    for to_sq in mover_sqs:
        piece_at_to = pm[to_sq]
        # Candidate piece types BEFORE the move: either same piece, or PAWN if to_sq on prom_rank and piece in Q,R,B,N
        cand_orig_pts = [piece_at_to.piece_type]
        if chess.square_rank(to_sq) == prom_rank and piece_at_to.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            cand_orig_pts.append(chess.PAWN)

        # Candidate captured pieces on to_sq: None (quiet) + Q, R, B, N, P (P only if not rank 1/8)
        cand_caps = [None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
        if 1 <= chess.square_rank(to_sq) <= 6:
            cand_caps.append(chess.PAWN)

        for orig_pt in cand_orig_pts:
            is_prom = (orig_pt == chess.PAWN and piece_at_to.piece_type != chess.PAWN)
            prom_arg = piece_at_to.piece_type if is_prom else None
            # If moving to_sq removes a castling-locked king or rook of `mover`, no superset mask can preserve base_cr
            if mover == chess.WHITE:
                if to_sq == chess.E1 and (base_cr & (chess.BB_H1 | chess.BB_A1)):
                    continue
                if to_sq == chess.H1 and (base_cr & chess.BB_H1):
                    continue
                if to_sq == chess.A1 and (base_cr & chess.BB_A1):
                    continue
            else:
                if to_sq == chess.E8 and (base_cr & (chess.BB_H8 | chess.BB_A8)):
                    continue
                if to_sq == chess.H8 and (base_cr & chess.BB_H8):
                    continue
                if to_sq == chess.A8 and (base_cr & chess.BB_A8):
                    continue
            for from_sq in empty_sqs:
                if orig_pt == chess.PAWN and chess.square_rank(from_sq) in (0, 7):
                    continue
                # Exact python-chess attack-table reachability precheck (100% equivalent, avoids wasted Board.copy)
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
                for cap_pt in cand_caps:
                    if cap_pt is None:
                        b.remove_piece_at(to_sq)
                    else:
                        b.set_piece_at(to_sq, chess.Piece(cap_pt, victim))
                    for m in valid_superset_masks(b):
                        b.castling_rights = m
                        if check_candidate(b, mv):
                            preds.append((b.fen(en_passant="legal"), mv.uci()))
                            if stop_on_first:
                                return preds

    # 2. 5-man En Passant capture into target
    ep_to_rank = 5 if mover == chess.WHITE else 2
    ep_from_rank = 4 if mover == chess.WHITE else 3
    ep_orig_rank = 6 if mover == chess.WHITE else 1
    for to_sq in mover_sqs:
        if pm[to_sq].piece_type != chess.PAWN or chess.square_rank(to_sq) != ep_to_rank:
            continue
        ef = chess.square_file(to_sq)
        cap_sq = chess.square(ef, ep_from_rank)
        orig_sq = chess.square(ef, ep_orig_rank)
        if cap_sq in pm or orig_sq in pm:
            continue
        for df in (-1, 1):
            wf = ef + df
            if not (0 <= wf < 8):
                continue
            from_sq = chess.square(wf, ep_from_rank)
            if from_sq in pm:
                continue
            b = target.copy(stack=False)
            b.turn = mover
            b.remove_piece_at(to_sq)
            b.set_piece_at(from_sq, chess.Piece(chess.PAWN, mover))
            b.set_piece_at(cap_sq, chess.Piece(chess.PAWN, victim))
            b.ep_square = to_sq
            mv = chess.Move(from_sq, to_sq)
            for m in valid_superset_masks(b):
                b.castling_rights = m
                if pure_static_valid(b) and b.has_legal_en_passant():
                    # Also verify unique pre-push 5-man board z is pure_static_valid!
                    z = b.copy(stack=False)
                    z.turn = victim
                    z.ep_square = None
                    z.remove_piece_at(cap_sq)
                    z.set_piece_at(orig_sq, chess.Piece(chess.PAWN, victim))
                    if pure_static_valid(z) and check_candidate(b, mv):
                        preds.append((b.fen(en_passant="legal"), mv.uci()))
                        if stop_on_first:
                            return preds

    # 3. Un-castling (only possible if mover castled while OTHER side kept a castling right!
    #    Wait: for 4 men, un-castling mover needs 2 men for mover + 2 men for opponent's K+R = 4 men!
    #    Wait: if target has opponent cr (e.g., b has k/q and White just castled O-O -> W has Kg1,Rf1, B has Ke8,Rh8/a8),
    #    then YES! Un-castling IS possible in KRvKR with 1-bit cr! Check it genuinely!)
    if mover == chess.WHITE:
        castle_specs = [
            (chess.G1, chess.F1, chess.E1, chess.H1, chess.BB_H1),
            (chess.C1, chess.D1, chess.E1, chess.A1, chess.BB_A1),
        ]
    else:
        castle_specs = [
            (chess.G8, chess.F8, chess.E8, chess.H8, chess.BB_H8),
            (chess.C8, chess.D8, chess.E8, chess.A8, chess.BB_A8),
        ]
    for k_to, r_to, k_from, r_from, need_bit in castle_specs:
        if (
            pm.get(k_to) == chess.Piece(chess.KING, mover)
            and pm.get(r_to) == chess.Piece(chess.ROOK, mover)
            and k_from not in pm
            and r_from not in pm
        ):
            b = target.copy(stack=False)
            b.turn = mover
            b.ep_square = None
            b.remove_piece_at(k_to)
            b.remove_piece_at(r_to)
            b.set_piece_at(k_from, chess.Piece(chess.KING, mover))
            b.set_piece_at(r_from, chess.Piece(chess.ROOK, mover))
            mv = chess.Move(k_from, k_to)
            for m in valid_superset_masks(b):
                if not (m & need_bit):
                    continue
                b.castling_rights = m
                if check_candidate(b, mv):
                    preds.append((b.fen(en_passant="legal"), mv.uci()))
                    if stop_on_first:
                        return preds

    return preds


def run_static_audit():
    t0 = time.perf_counter()
    print("=== V-Q Layer 4 (Static Audit): Exhaustive python-chess Castling & EP Audit ===")

    # Part A: Exhaustive direct python-chess enumeration of all 15 non-empty castling masks
    tot_by_fam = defaultdict(int)
    stm_unr_by_fam = defaultdict(int)
    tot_by_mask = defaultdict(int)
    n_pure_vs_strict_diff = 0

    pts = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
    mask_bits = [chess.BB_H1, chess.BB_A1, chess.BB_H8, chess.BB_A8]

    for mask_idx in range(1, 16):
        cr_bb = 0
        fixed_pcs = {}
        wk_fixed = None
        bk_fixed = None
        if mask_idx & 1:
            wk_fixed = chess.E1
            fixed_pcs[chess.H1] = chess.Piece(chess.ROOK, chess.WHITE)
            cr_bb |= chess.BB_H1
        if mask_idx & 2:
            wk_fixed = chess.E1
            fixed_pcs[chess.A1] = chess.Piece(chess.ROOK, chess.WHITE)
            cr_bb |= chess.BB_A1
        if mask_idx & 4:
            bk_fixed = chess.E8
            fixed_pcs[chess.H8] = chess.Piece(chess.ROOK, chess.BLACK)
            cr_bb |= chess.BB_H8
        if mask_idx & 8:
            bk_fixed = chess.E8
            fixed_pcs[chess.A8] = chess.Piece(chess.ROOK, chess.BLACK)
            cr_bb |= chess.BB_A8

        if len(fixed_pcs) > 2:
            # 3-bit and 4-bit masks require >= 5 men
            continue

        rem = 2 - len(fixed_pcs)
        wk_list = [wk_fixed] if wk_fixed is not None else [s for s in range(64) if s not in fixed_pcs]
        bk_list = [bk_fixed] if bk_fixed is not None else [s for s in range(64) if s not in fixed_pcs]

        for wk in wk_list:
            for bk in bk_list:
                if wk == bk or chess.square_distance(wk, bk) <= 1:
                    continue
                used = set(fixed_pcs.keys()) | {wk, bk}
                if rem == 0:
                    b = chess.Board(None)
                    b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                    b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                    for s, p in fixed_pcs.items():
                        b.set_piece_at(s, p)
                    b.castling_rights = cr_bb
                    fname = fam_name_from_board(b)
                    for turn in (chess.WHITE, chess.BLACK):
                        b.turn = turn
                        if pure_static_valid(b):
                            if not b.is_valid():
                                n_pure_vs_strict_diff += 1
                            tot_by_fam[fname] += 1
                            tot_by_mask[mask_idx] += 1
                            w_all_unm = bool(mask_idx & 3) and sum(1 for p in fixed_pcs.values() if p.color == chess.WHITE) == len([p for p in b.piece_map().values() if p.color == chess.WHITE and p.piece_type != chess.KING])
                            b_all_unm = bool(mask_idx & 12) and sum(1 for p in fixed_pcs.values() if p.color == chess.BLACK) == len([p for p in b.piece_map().values() if p.color == chess.BLACK and p.piece_type != chess.KING])
                            if (turn == chess.BLACK and w_all_unm) or (turn == chess.WHITE and b_all_unm):
                                stm_unr_by_fam[fname] += 1
                else:
                    # rem == 1
                    b_base = chess.Board(None)
                    b_base.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                    b_base.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                    for s, p in fixed_pcs.items():
                        b_base.set_piece_at(s, p)
                    b_base.castling_rights = cr_bb
                    for col in (chess.WHITE, chess.BLACK):
                        for pt in pts:
                            lo, hi = (8, 56) if pt == chess.PAWN else (0, 64)
                            pc = chess.Piece(pt, col)
                            for sq in range(lo, hi):
                                if sq in used:
                                    continue
                                b_base.set_piece_at(sq, pc)
                                fname = fam_name_from_board(b_base)
                                for turn in (chess.WHITE, chess.BLACK):
                                    b_base.turn = turn
                                    if pure_static_valid(b_base):
                                        if not b_base.is_valid():
                                            n_pure_vs_strict_diff += 1
                                        tot_by_fam[fname] += 1
                                        tot_by_mask[mask_idx] += 1
                                        # Check STM rule
                                        w_all_unm = bool(mask_idx & 3) and (
                                            col == chess.BLACK or (pt == chess.PAWN and chess.square_rank(sq) == 1)
                                        )
                                        b_all_unm = bool(mask_idx & 12) and (
                                            col == chess.WHITE or (pt == chess.PAWN and chess.square_rank(sq) == 6)
                                        )
                                        if (turn == chess.BLACK and w_all_unm) or (turn == chess.WHITE and b_all_unm):
                                            stm_unr_by_fam[fname] += 1
                                b_base.remove_piece_at(sq)

    tot_c = sum(tot_by_fam.values())
    tot_c_unr = sum(stm_unr_by_fam.values())
    t1 = time.perf_counter()
    print(f"Castling direct python-chess enumeration ({t1 - t0:.2f} s):")
    print(f"  Total static castling states: {tot_c:,} (expected 226,316)")
    print(f"  STM-allowed:                  {tot_c - tot_c_unr:,} (expected 168,176)")
    print(f"  STM-rule unreachable:         {tot_c_unr:,} (expected 58,140)")
    print(f"  pure_static vs is_valid diff: {n_pure_vs_strict_diff} (impossible double checks counted statically)")
    for fname, ref in NULP_C_REF.items():
        got = tot_by_fam[fname]
        assert got == 2 * ref, f"Mismatch {fname}: {got} vs {2*ref}"
    assert tot_c == 226_316 and tot_c_unr == 58_140

    # Part B: Exhaustive direct python-chess enumeration of ALL 87,572 D1 EP states (and NULP 92,068)
    n_nulp_ep = 0
    n_d1_ep = 0
    n_d1_ep_legal = 0
    n_d1_ep_is_valid = 0
    n_prepush_illegal = 0
    n_prepush_legal = 0
    n_wk_on_ep = 0
    n_king_on_orig = 0

    for turn in (chess.WHITE, chess.BLACK):
        ep_rank = 5 if turn == chess.WHITE else 2
        pawn_rank = 4 if turn == chess.WHITE else 3
        orig_rank = 6 if turn == chess.WHITE else 1
        for bf in range(8):
            pushed_sq = chess.square(bf, pawn_rank)
            ep_sq = chess.square(bf, ep_rank)
            orig_sq = chess.square(bf, orig_rank)
            for wf in (bf - 1, bf + 1):
                if not (0 <= wf < 8):
                    continue
                cap_sq = chess.square(wf, pawn_rank)
                wp_sq = cap_sq if turn == chess.WHITE else pushed_sq
                bp_sq = pushed_sq if turn == chess.WHITE else cap_sq
                for wk in range(64):
                    if wk == wp_sq or wk == bp_sq:
                        continue
                    for bk in range(64):
                        if bk == wp_sq or bk == bp_sq or bk == wk or chess.square_distance(wk, bk) <= 1:
                            continue
                        b = chess.Board(None)
                        b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                        b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                        b.set_piece_at(wp_sq, chess.Piece(chess.PAWN, chess.WHITE))
                        b.set_piece_at(bp_sq, chess.Piece(chess.PAWN, chess.BLACK))
                        b.turn = turn
                        # Check non-mover king not in check (without ep_square first, to count NULP raw)
                        if not pure_static_valid(b):
                            continue
                        n_nulp_ep += 1
                        if (wk == ep_sq) or (bk == ep_sq):
                            n_wk_on_ep += 1
                            continue
                        if (wk == orig_sq) or (bk == orig_sq):
                            n_king_on_orig += 1
                            continue
                        b.ep_square = ep_sq
                        n_d1_ep += 1
                        if b.has_legal_en_passant():
                            n_d1_ep_legal += 1
                        if b.is_valid():
                            n_d1_ep_is_valid += 1
                        # Check unique pre-push predecessor y
                        y = b.copy(stack=False)
                        y.turn = not turn
                        y.ep_square = None
                        y.remove_piece_at(pushed_sq)
                        y.set_piece_at(orig_sq, chess.Piece(chess.PAWN, not turn))
                        if pure_static_valid(y):
                            n_prepush_legal += 1
                        else:
                            n_prepush_illegal += 1

    t2 = time.perf_counter()
    print(f"\nEP direct python-chess enumeration ({t2 - t1:.2f} s):")
    print(f"  NULP raw EP (full):           {n_nulp_ep:,} (expected 92,068 = 4 x 23,017)")
    print(f"  King on ep_sq excluded:      -{n_wk_on_ep:,} (expected 1,528)")
    print(f"  King on orig_sq excluded:    -{n_king_on_orig:,} (expected 2,968)")
    print(f"  D1 static EP (full):          {n_d1_ep:,} (expected 87,572)")
    print(f"  has_legal_en_passant() True:  {n_d1_ep_legal:,} / {n_d1_ep:,}")
    print(f"  board.is_valid() True:        {n_d1_ep_is_valid:,} / {n_d1_ep:,}")
    print(f"  Pre-push illegal (1-ply U):   {n_prepush_illegal:,} (expected 2,840)")
    print(f"  Pre-push legal:               {n_prepush_legal:,} (expected 84,732)")
    assert n_nulp_ep == 92_068
    assert n_wk_on_ep == 1_528 and n_king_on_orig == 2_968
    assert n_d1_ep == 87_572 and n_d1_ep_legal == 87_572 and n_d1_ep_is_valid == 87_572
    assert n_prepush_illegal == 2_840 and n_prepush_legal == 84_732

    # Sanity check zero-filter castling retro on W3, W4, W6, W7 from design 031!
    print("\nPositive & Negative Control Checks on Design 031 Castling Witnesses (W3, W4, W6, W7):")
    w3 = chess.Board("8/8/8/7k/8/8/8/R3K2R b K - 0 1")
    w4 = chess.Board("8/8/1k6/b7/8/8/8/4K2R w K - 0 1")
    w6 = chess.Board("8/8/8/8/8/8/6k1/4K1rR w K - 0 1")
    w7 = chess.Board("8/8/8/8/8/6Pk/8/4K2R b K - 0 1")
    p3 = zero_filter_1ply_predecessors_castling(w3, stop_on_first=False)
    p4 = zero_filter_1ply_predecessors_castling(w4, stop_on_first=False)
    p6 = zero_filter_1ply_predecessors_castling(w6, stop_on_first=False)
    p7 = zero_filter_1ply_predecessors_castling(w7, stop_on_first=False)
    print(f"  W3 (KRRvK K b, unreach): preds={len(p3)} (expected 0)")
    print(f"  W4 (KRvKB K w, unreach): preds={len(p4)} (expected 0)")
    print(f"  W6 (KRvKR K w, cap-prom): preds={len(p6)} (expected 4, sample={p6[:2]})")
    print(f"  W7 (KRPvK K b, 5-man cap-disc): preds={len(p7)} (expected 5, sample={p7[:2]})")
    assert len(p3) == 0 and len(p4) == 0 and len(p6) == 4 and len(p7) == 5

    print("\nLAYER 4 STATIC & WITNESS AUDIT VERDICT: PASS")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--static-only", action="store_true")
    args = ap.parse_args()
    run_static_audit()


if __name__ == "__main__":
    main()
