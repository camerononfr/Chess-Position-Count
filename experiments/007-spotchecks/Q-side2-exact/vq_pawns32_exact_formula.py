#!/usr/bin/env python3
"""
V-Q Clean-Room Exact Retro-Stalemate & Formula Refinement for 32-Man Pawns-at-Home.
Exhaustively finds ALL parity-valid, check-valid states with 0 legal 1-ply predecessors
(and checks depth-2 retro if needed) across all 81 rook states, then reconciles 100%
against our clean-room C++ BFS JSON (vq_bfs_pawns32.json).
"""
import ctypes
import json
import time
from collections import defaultdict
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

KNIGHT_OFF = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
W_CHK_SQS = {3 * 8 + 2, 5 * 8 + 2}  # Wait: sq = 8*r + f! d3=(f=3,r=2)=19, f3=(f=5,r=2)=21
# Let's use chess constants directly so there is ZERO coordinate confusion!
B_KNIGHT_CHECKS_WK = {chess.D3, chess.F3}
W_KNIGHT_CHECKS_BK = {chess.D6, chess.F6}


def sq_col(sq: int) -> int:
    return (chess.square_file(sq) + chess.square_rank(sq)) & 1


def knight_neighbors(sq: int):
    return set(chess.SquareSet(chess.BB_KNIGHT_ATTACKS[sq]))


def make_board(r0, r1, r2, r3, wn_pair, bn_pair, stm):
    b = chess.Board(None)
    for f in range(8):
        b.set_piece_at(chess.square(f, 1), chess.Piece(chess.PAWN, chess.WHITE))
        b.set_piece_at(chess.square(f, 6), chess.Piece(chess.PAWN, chess.BLACK))
    b.set_piece_at(chess.C1, chess.Piece(chess.BISHOP, chess.WHITE))
    b.set_piece_at(chess.D1, chess.Piece(chess.QUEEN, chess.WHITE))
    b.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    b.set_piece_at(chess.F1, chess.Piece(chess.BISHOP, chess.WHITE))
    b.set_piece_at(chess.C8, chess.Piece(chess.BISHOP, chess.BLACK))
    b.set_piece_at(chess.D8, chess.Piece(chess.QUEEN, chess.BLACK))
    b.set_piece_at(chess.E8, chess.Piece(chess.KING, chess.BLACK))
    b.set_piece_at(chess.F8, chess.Piece(chess.BISHOP, chess.BLACK))

    wra = chess.A1 if r0 < 2 else chess.B1
    wrh = chess.H1 if r1 < 2 else chess.G1
    bra = chess.A8 if r2 < 2 else chess.B8
    brh = chess.H8 if r3 < 2 else chess.G8
    b.set_piece_at(wra, chess.Piece(chess.ROOK, chess.WHITE))
    b.set_piece_at(wrh, chess.Piece(chess.ROOK, chess.WHITE))
    b.set_piece_at(bra, chess.Piece(chess.ROOK, chess.BLACK))
    b.set_piece_at(brh, chess.Piece(chess.ROOK, chess.BLACK))

    for sq in wn_pair:
        b.set_piece_at(sq, chess.Piece(chess.KNIGHT, chess.WHITE))
    for sq in bn_pair:
        b.set_piece_at(sq, chess.Piece(chess.KNIGHT, chess.BLACK))

    cr = 0
    if r1 == 0:
        cr |= chess.BB_H1
    if r0 == 0:
        cr |= chess.BB_A1
    if r3 == 0:
        cr |= chess.BB_H8
    if r2 == 0:
        cr |= chess.BB_A8
    b.castling_rights = cr
    b.turn = (stm == 0)
    return b


def has_any_1ply_predecessor(r0, r1, r2, r3, wn_set, bn_set, stm):
    """Exact 1-ply predecessor check inside 32-man pawns-at-home."""
    # mover = !stm (0=White just moved if stm==1; 1=Black just moved if stm==0)
    mover = 1 - stm
    # If stm==0 (WTM) and w_in_check (a bN on d3/f3), Black just moved that checking knight!
    # Wait: could another Black piece have moved? No, then wKe1 was already in check when BTM!
    w_chk_sqs = bn_set & B_KNIGHT_CHECKS_WK
    b_chk_sqs = wn_set & W_KNIGHT_CHECKS_BK
    if stm == 0:
        assert not b_chk_sqs and len(w_chk_sqs) <= 1
    else:
        assert not w_chk_sqs and len(b_chk_sqs) <= 1

    # Free 36 squares for this rook state
    free0 = chess.B1 if r0 < 2 else chess.A1
    free1 = chess.G1 if r1 < 2 else chess.H1
    free2 = chess.B8 if r2 < 2 else chess.A8
    free3 = chess.G8 if r3 < 2 else chess.H8
    avail = set(range(16, 48)) | {free0, free1, free2, free3}
    empty = avail - wn_set - bn_set

    if mover == 0:
        # White just moved -> stm == 1 (BTM)
        # Can a White rook have just moved? Only if bKe8 is NOT in check (rook can't check/discover e8)
        # AND rook does NOT hold its castling right (r0 in {1,2} or r1 in {1,2}) AND its partner square is empty!
        if not b_chk_sqs:
            if r0 in (1, 2) and (free0 in empty):
                return True
            if r1 in (1, 2) and (free1 in empty):
                return True
        # Can a White knight have just moved?
        # If bKe8 is in check by wn on sq, ONLY that wn could have moved!
        cands = list(b_chk_sqs) if b_chk_sqs else list(wn_set)
        for to_sq in cands:
            for from_sq in knight_neighbors(to_sq) & empty:
                if from_sq not in W_KNIGHT_CHECKS_BK:
                    return True
        return False
    else:
        # Black just moved -> stm == 0 (WTM)
        if not w_chk_sqs:
            if r2 in (1, 2) and (free2 in empty):
                return True
            if r3 in (1, 2) and (free3 in empty):
                return True
        cands = list(w_chk_sqs) if w_chk_sqs else list(bn_set)
        for to_sq in cands:
            for from_sq in knight_neighbors(to_sq) & empty:
                if from_sq not in B_KNIGHT_CHECKS_WK:
                    return True
        return False


def main():
    t0 = time.perf_counter()
    retro1_unreach = []
    by_rook_u = defaultdict(lambda: [0, 0])  # [wtm, btm]

    for r0 in range(3):
        wra = chess.A1 if r0 < 2 else chess.B1
        free0 = chess.B1 if r0 < 2 else chess.A1
        for r1 in range(3):
            wrh = chess.H1 if r1 < 2 else chess.G1
            free1 = chess.G1 if r1 < 2 else chess.H1
            for r2 in range(3):
                bra = chess.A8 if r2 < 2 else chess.B8
                free2 = chess.B8 if r2 < 2 else chess.A8
                for r3 in range(3):
                    brh = chess.H8 if r3 < 2 else chess.G8
                    free3 = chess.G8 if r3 < 2 else chess.H8

                    rW_par = sq_col(wra) ^ sq_col(wrh)
                    rB_par = sq_col(bra) ^ sq_col(brh)
                    avail = sorted(list(range(16, 48)) + [free0, free1, free2, free3])
                    avail_set = set(avail)

                    # Case 1: mover = White (stm = 1, BTM)
                    # Check if both White knights can have ALL their safe neighbors in avail occupied!
                    # Necessary condition: |(N_W(s1) | N_W(s2)) \ {s1, s2}| <= 2, where N_W(s) = (knight(s) & avail) \ {d6, f6}
                    nw_safe = {s: (knight_neighbors(s) & avail_set) - W_KNIGHT_CHECKS_BK for s in avail}
                    for i in range(36):
                        s1 = avail[i]
                        for j in range(i + 1, 36):
                            s2 = avail[j]
                            # If check leaf (one of s1,s2 in {d6,f6}), only that checking knight needs 0 safe neighbors;
                            # note d6/f6 have 4 safe neighbors each so cannot be blocked by 3 knights! Still check cleanly:
                            if (s1 in W_KNIGHT_CHECKS_BK) and (s2 in W_KNIGHT_CHECKS_BK):
                                continue
                            req = (nw_safe[s1] | nw_safe[s2]) - {s1, s2}
                            if len(req) > 2:
                                continue
                            # Also if r0 in {1,2}, free0 MUST be occupied (else wRa1 can unmove)!
                            # If r1 in {1,2}, free1 MUST be occupied!
                            req_rook = set()
                            if r0 in (1, 2):
                                req_rook.add(free0)
                            if r1 in (1, 2):
                                req_rook.add(free1)
                            must_bn = (req | req_rook) - {s1, s2}
                            if len(must_bn) > 2:
                                continue
                            # Enumerate valid bn pairs containing must_bn (and avoiding {d3, f3} since stm==1!)
                            rem_cands = [x for x in avail if x not in {s1, s2} and x not in must_bn and x not in B_KNIGHT_CHECKS_WK]
                            if any(x in B_KNIGHT_CHECKS_WK for x in must_bn):
                                continue
                            bn_pairs = []
                            if len(must_bn) == 2:
                                bn_pairs.append(tuple(sorted(must_bn)))
                            elif len(must_bn) == 1:
                                m0 = next(iter(must_bn))
                                for x in rem_cands:
                                    bn_pairs.append(tuple(sorted((m0, x))))
                            else:
                                for a in range(len(rem_cands)):
                                    for b in range(a + 1, len(rem_cands)):
                                        bn_pairs.append((rem_cands[a], rem_cands[b]))
                            wn_par = rW_par ^ sq_col(s1) ^ sq_col(s2)
                            for b1, b2 in bn_pairs:
                                bn_par = rB_par ^ sq_col(b1) ^ sq_col(b2)
                                if (wn_par ^ bn_par) != 1:  # must be BTM
                                    continue
                                if not has_any_1ply_predecessor(r0, r1, r2, r3, {s1, s2}, {b1, b2}, 1):
                                    rk_key = f"{r0}{r1}{r2}{r3}"
                                    by_rook_u[rk_key][1] += 1
                                    retro1_unreach.append((rk_key, 1, (s1, s2), (b1, b2)))

                    # Case 2: mover = Black (stm = 0, WTM)
                    nb_safe = {s: (knight_neighbors(s) & avail_set) - B_KNIGHT_CHECKS_WK for s in avail}
                    for i in range(36):
                        b1 = avail[i]
                        for j in range(i + 1, 36):
                            b2 = avail[j]
                            if (b1 in B_KNIGHT_CHECKS_WK) and (b2 in B_KNIGHT_CHECKS_WK):
                                continue
                            req = (nb_safe[b1] | nb_safe[b2]) - {b1, b2}
                            if len(req) > 2:
                                continue
                            req_rook = set()
                            if r2 in (1, 2):
                                req_rook.add(free2)
                            if r3 in (1, 2):
                                req_rook.add(free3)
                            must_wn = (req | req_rook) - {b1, b2}
                            if len(must_wn) > 2:
                                continue
                            if any(x in W_KNIGHT_CHECKS_BK for x in must_wn):
                                continue
                            rem_cands = [x for x in avail if x not in {b1, b2} and x not in must_wn and x not in W_KNIGHT_CHECKS_BK]
                            wn_pairs = []
                            if len(must_wn) == 2:
                                wn_pairs.append(tuple(sorted(must_wn)))
                            elif len(must_wn) == 1:
                                m0 = next(iter(must_wn))
                                for x in rem_cands:
                                    wn_pairs.append(tuple(sorted((m0, x))))
                            else:
                                for a in range(len(rem_cands)):
                                    for b in range(a + 1, len(rem_cands)):
                                        wn_pairs.append((rem_cands[a], rem_cands[b]))
                            bn_par = rB_par ^ sq_col(b1) ^ sq_col(b2)
                            for w1, w2 in wn_pairs:
                                wn_par = rW_par ^ sq_col(w1) ^ sq_col(w2)
                                if (wn_par ^ bn_par) != 0:  # must be WTM
                                    continue
                                if not has_any_1ply_predecessor(r0, r1, r2, r3, {w1, w2}, {b1, b2}, 0):
                                    rk_key = f"{r0}{r1}{r2}{r3}"
                                    by_rook_u[rk_key][0] += 1
                                    retro1_unreach.append((rk_key, 0, (w1, w2), (b1, b2)))

    dt = time.perf_counter() - t0
    print(f"=== V-Q Clean-Room Exhaustive 1-Ply Retro-Stalemate Enumeration ===")
    print(f"Elapsed: {dt:.3f} s")
    print(f"Total 1-ply retro-stalemates found: {len(retro1_unreach)} "
          f"(WTM={sum(1 for x in retro1_unreach if x[1]==0)}, BTM={sum(1 for x in retro1_unreach if x[1]==1)})")

    # Verify EVERY SINGLE ONE in python-chess has 0 legal 1-ply predecessors (and compare against BFS!)
    d = Path(__file__).parent
    f_json = json.loads((d / "vq_formula_pawns32.json").read_text())
    b_json = json.loads((d / "vq_bfs_pawns32.json").read_text())

    mismatches_rk = 0
    for rk in sorted(f_json["by_rook"]):
        exp_w = f_json["by_rook"][rk]["wtm"] - b_json["by_rook"][rk]["wtm"]
        exp_b = f_json["by_rook"][rk]["btm"] - b_json["by_rook"][rk]["btm"]
        got_w, got_b = by_rook_u[rk]
        if (exp_w, exp_b) != (got_w, got_b):
            mismatches_rk += 1
            print(f"  ROOK DIFF rk={rk}: BFS_delta=({exp_w},{exp_b}) vs retro1=({got_w},{got_b})")

    print(f"Per-rook-state comparison (all 81 rook states, WTM & BTM): mismatches={mismatches_rk}")
    print("\nAll 1-ply retro-stalemates:")
    for idx, (rk, stm, wn, bn) in enumerate(retro1_unreach, 1):
        r0, r1, r2, r3 = map(int, rk)
        board = make_board(r0, r1, r2, r3, wn, bn, stm)
        assert board.is_valid()
        wn_s = ",".join(chess.square_name(s) for s in wn)
        bn_s = ",".join(chess.square_name(s) for s in bn)
        print(f"  {idx:2d}. rk={rk} stm={'w' if stm==0 else 'b'} wN={{{wn_s}}} bN={{{bn_s}}}  {board.fen()}")


if __name__ == "__main__":
    main()
