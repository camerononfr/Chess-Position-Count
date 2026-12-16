"""Experiment 035: Constructive Proof-Game Builder for ALL 594 Directed D1(4) Seeds
(488 No-Castling = 122 canonical x {id, Psi, Phi, PsiPhi} + 106 Castling = 53 canonical x {id, Phi}).

Every single seed game is built from the standard starting position S_0 and independently
replayed in python-chess 1.11.2 with strict null-move rejection and exact 4-field FEN check.

Usage:
  Smoke test (<2s, no token):
    D:\\tools\\venv\\Scripts\\python.exe -I experiments/035-exact-4man-count/build_seeds.py --smoke
  Full 594-seed build (request compute token first!):
    D:\\tools\\venv\\Scripts\\python.exe -I experiments/035-exact-4man-count/build_seeds.py
"""
from __future__ import annotations
import argparse
import ctypes
import gzip
import heapq
import json
import os
import random
import sys
import time
import chess

# Hard rule: BELOW_NORMAL_PRIORITY_CLASS on startup
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

OUT_GZ = "experiments/035-exact-4man-count/seeds_4man.jsonl.gz"
OUT_LIST = r"D:\tools\tmp\s2_solve4\verified_seeds_list.txt"
BAD_NULL_MOVES = {"--", "Z0", "0000", "@@@@"}


def fen4(b: chess.Board) -> str:
    f_leg = " ".join(b.fen(en_passant="legal").split()[:4])
    f_xf = " ".join(b.fen(en_passant="xfen").split()[:4])
    assert f_leg == f_xf, f"legal vs xfen mismatch: {f_leg} != {f_xf}"
    return f_leg


def replay_verify(uci_moves: list[str], want_fen4: str) -> bool:
    b = chess.Board()
    for u in uci_moves:
        if u in BAD_NULL_MOVES:
            return False
        m = chess.Move.from_uci(u)
        if m == chess.Move.null() or m not in b.legal_moves:
            return False
        b.push(m)
    return b.is_valid() and fen4(b) == want_fen4


def apply_psi_board(b: chess.Board) -> chess.Board:
    assert b.castling_rights == 0
    r = chess.Board.empty()
    r.turn = b.turn
    r.castling_rights = 0
    r.ep_square = (b.ep_square ^ 7) if b.ep_square is not None else None
    for sq, p in b.piece_map().items():
        r.set_piece_at(sq ^ 7, p)
    return r


def apply_phi_board(b: chess.Board) -> chess.Board:
    r = chess.Board.empty()
    r.turn = not b.turn
    cr = 0
    if b.castling_rights & chess.BB_H1: cr |= chess.BB_H8
    if b.castling_rights & chess.BB_A1: cr |= chess.BB_A8
    if b.castling_rights & chess.BB_H8: cr |= chess.BB_H1
    if b.castling_rights & chess.BB_A8: cr |= chess.BB_A1
    r.castling_rights = cr
    r.ep_square = (b.ep_square ^ 56) if b.ep_square is not None else None
    for sq, p in b.piece_map().items():
        r.set_piece_at(sq ^ 56, chess.Piece(p.piece_type, not p.color))
    return r


# Precompute knight distance table
KNIGHT_DIST = [[99] * 64 for _ in range(64)]
for _s in range(64):
    KNIGHT_DIST[_s][_s] = 0
    _q = [_s]
    for _u in _q:
        _uf, _ur = chess.square_file(_u), chess.square_rank(_u)
        for _df, _dr in ((-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)):
            _nf, _nr = _uf + _df, _ur + _dr
            if 0 <= _nf < 8 and 0 <= _nr < 8:
                _v = chess.square(_nf, _nr)
                if KNIGHT_DIST[_s][_v] == 99:
                    KNIGHT_DIST[_s][_v] = KNIGHT_DIST[_s][_u] + 1
                    _q.append(_v)


def piece_dist(pt: int, color: bool, s: int, t: int) -> int:
    if s == t:
        return 0
    sf, sr = chess.square_file(s), chess.square_rank(s)
    tf, tr = chess.square_file(t), chess.square_rank(t)
    if pt == chess.KING:
        return max(abs(sf - tf), abs(sr - tr))
    if pt == chess.KNIGHT:
        return KNIGHT_DIST[s][t]
    if pt == chess.ROOK:
        return 1 if (sf == tf or sr == tr) else 2
    if pt == chess.BISHOP:
        if (sf + sr) % 2 != (tf + tr) % 2:
            return 99
        return 1 if abs(sf - tf) == abs(sr - tr) else 2
    if pt == chess.QUEEN:
        return 1 if (sf == tf or sr == tr or abs(sf - tf) == abs(sr - tr)) else 2
    if pt == chess.PAWN:
        if sf != tf:
            return 99
        d = (tr - sr) if color == chess.WHITE else (sr - tr)
        return d if d >= 0 else 99
    return 1


def state_key(b: chess.Board):
    ep = b.ep_square if b.has_legal_en_passant() else None
    return (b.turn, b.castling_rights, ep, tuple(sorted((sq, p.symbol()) for sq, p in b.piece_map().items())))


def steer_no_capture(start_board: chess.Board, goal_board: chess.Board,
                     fixed_squares: set[int] = frozenset(), max_nodes: int = 8000) -> list[str] | None:
    """Weighted A* steering with NO captures/promotions, handling duplicate piece types cleanly."""
    want_k = state_key(goal_board)
    start_k = state_key(start_board)
    if start_k == want_k:
        return []
    want_cr = goal_board.castling_rights

    # Group target squares by (color, piece_type)
    targets: dict[tuple[bool, int], list[int]] = {}
    for sq, p in goal_board.piece_map().items():
        targets.setdefault((p.color, p.piece_type), []).append(sq)

    def heur(b: chess.Board) -> int:
        cur: dict[tuple[bool, int], list[int]] = {}
        for sq, p in b.piece_map().items():
            cur.setdefault((p.color, p.piece_type), []).append(sq)
        h = 0
        for key, tsqs in targets.items():
            csqs = cur.get(key)
            if csqs is None or len(csqs) != len(tsqs):
                return 999
            col, pt = key
            w = 3 if pt in (chess.KNIGHT, chess.PAWN) else (2 if pt == chess.KING else 1)
            if len(csqs) == 1:
                d = piece_dist(pt, col, csqs[0], tsqs[0])
                if d >= 99:
                    return 999
                h += w * d
            elif len(csqs) == 2:
                d0 = piece_dist(pt, col, csqs[0], tsqs[0]) + piece_dist(pt, col, csqs[1], tsqs[1])
                d1 = piece_dist(pt, col, csqs[0], tsqs[1]) + piece_dist(pt, col, csqs[1], tsqs[0])
                d = min(d0, d1)
                if d >= 99:
                    return 999
                h += w * d
            else:
                # Up to 3 identical pieces (rare)
                best = 999
                for a in range(len(tsqs)):
                    for b_i in range(len(tsqs)):
                        if b_i == a: continue
                        c_i = 3 - a - b_i
                        dd = (piece_dist(pt, col, csqs[0], tsqs[a]) +
                              piece_dist(pt, col, csqs[1], tsqs[b_i]) +
                              piece_dist(pt, col, csqs[2], tsqs[c_i]))
                        if dd < best: best = dd
                if best >= 99:
                    return 999
                h += w * best
        if b.castling_rights != want_cr:
            h += 2
        if h == 0 and (b.turn != goal_board.turn or (b.has_legal_en_passant() != goal_board.has_legal_en_passant())):
            h = 1
        return h

    h0 = heur(start_board)
    if h0 >= 900:
        return None
    pq = [(2 * h0, 0, 0, start_k, start_board.copy())]
    parent = {start_k: None}
    g_best = {start_k: 0}
    counter = 0

    while pq and counter < max_nodes:
        _, g, _, k, b = heapq.heappop(pq)
        if g > g_best.get(k, 999999):
            continue
        if k == want_k:
            path = []
            cur = k
            while parent[cur] is not None:
                prev_k, uci = parent[cur]
                path.append(uci)
                cur = prev_k
            path.reverse()
            return path

        for m in b.legal_moves:
            if b.is_capture(m) or m.promotion is not None:
                continue
            if m.from_square in fixed_squares:
                continue
            b.push(m)
            if (b.castling_rights & want_cr) != want_cr:
                b.pop()
                continue
            nk = state_key(b)
            ng = g + 1
            if ng < g_best.get(nk, 999999):
                h = heur(b)
                if h < 900:
                    g_best[nk] = ng
                    parent[nk] = (k, m.uci())
                    counter += 1
                    heapq.heappush(pq, (ng + 3 * h, ng, counter, nk, b.copy()))
            b.pop()
    return None


def clear_board_to(keep_w: list[tuple[int, int]], keep_b: list[tuple[int, int]],
                   keep_cr: int = 0, seed: int = 0,
                   init_board: chess.Board | None = None,
                   init_moves: list[str] | None = None,
                   init_sq_to_orig: dict[int, int] | None = None,
                   immobile_extra: set[int] = frozenset()) -> tuple[chess.Board, list[str]]:
    """Construct a legal game from S_0 (or optional init_board) clearing all pieces EXCEPT
    both kings and the specified piece IDs (initial squares) in keep_w and keep_b."""
    for attempt in range(60):
        rng = random.Random(seed * 1000 + attempt)
        if init_board is None:
            b = chess.Board()
            sq_to_orig = {sq: sq for sq in b.piece_map()}
            moves = []
        else:
            b = init_board.copy()
            sq_to_orig = dict(init_sq_to_orig)
            moves = list(init_moves)

        prot_w = {chess.E1} | {oid for oid, _ in keep_w}
        prot_b = {chess.E8} | {oid for oid, _ in keep_b}
        prot = prot_w | prot_b

        immobile = set(immobile_extra)
        if keep_cr & (chess.BB_H1 | chess.BB_A1): immobile.add(chess.E1)
        if keep_cr & chess.BB_H1: immobile.add(chess.H1)
        if keep_cr & chess.BB_A1: immobile.add(chess.A1)
        if keep_cr & (chess.BB_H8 | chess.BB_A8): immobile.add(chess.E8)
        if keep_cr & chess.BB_H8: immobile.add(chess.H8)
        if keep_cr & chess.BB_A8: immobile.add(chess.A8)
        for oid, pt in keep_w + keep_b:
            if pt == chess.PAWN:
                immobile.add(oid)

        target_men = len(prot)
        for ply in range(280):
            if len(b.piece_map()) == target_men:
                cur_origs = set(sq_to_orig.values())
                if cur_origs == prot and (b.castling_rights & keep_cr) == keep_cr:
                    return b, moves
                break

            legal = []
            for m in b.legal_moves:
                if m.promotion is not None and m.promotion != chess.QUEEN:
                    continue
                mover_orig = sq_to_orig[m.from_square]
                if mover_orig in immobile:
                    continue
                if b.is_castling(m):
                    continue
                cap_orig = None
                if b.is_en_passant(m):
                    ep_sq = chess.square(chess.square_file(m.to_square), chess.square_rank(m.from_square))
                    cap_orig = sq_to_orig[ep_sq]
                elif b.is_capture(m):
                    cap_orig = sq_to_orig[m.to_square]
                if cap_orig is not None and cap_orig in prot:
                    continue
                b.push(m)
                if (b.castling_rights & keep_cr) != keep_cr:
                    b.pop()
                    continue
                if len(b.piece_map()) > target_men and (b.is_checkmate() or b.is_stalemate()):
                    b.pop()
                    continue
                # CRITICAL: never give check to an IMMOBILE (castling-locked) king!
                if b.is_check() and sq_to_orig.get(b.king(b.turn)) in immobile:
                    b.pop()
                    continue
                # CRITICAL: never capture a side's LAST mobile piece before reaching target_men!
                if cap_orig is not None and len(b.piece_map()) > target_men:
                    opp_has_mobile = any(
                        o2 not in immobile
                        for sq2, o2 in sq_to_orig.items()
                        if o2 != cap_orig and b.piece_at(sq2) and b.piece_at(sq2).color == b.turn
                    )
                    if not opp_has_mobile:
                        b.pop()
                        continue
                sc = 0
                if cap_orig is not None:
                    sc += 500
                    my_junk = sum(1 for sq2, o2 in sq_to_orig.items()
                                  if o2 not in prot and b.piece_at(sq2) and b.piece_at(sq2).color == (not b.turn))
                    if cap_orig in (chess.D1, chess.D8) and my_junk > 0:
                        sc -= 350
                else:
                    opp_k = b.king(b.turn)
                    if mover_orig not in prot:
                        if b.is_attacked_by(b.turn, m.to_square):
                            sc += 220
                        d_before = chess.square_distance(m.from_square, opp_k)
                        d_after = chess.square_distance(m.to_square, opp_k)
                        sc += (d_before - d_after) * 35
                        f, r = chess.square_file(m.to_square), chess.square_rank(m.to_square)
                        sc += 15 - (abs(f - 3.5) + abs(r - 3.5)) * 2
                        if b.piece_at(m.to_square).piece_type == chess.PAWN:
                            sc += 15
                    else:
                        p_now = b.piece_at(m.to_square)
                        opp_junk = [sq2 for sq2, o2 in sq_to_orig.items()
                                    if o2 not in prot and sq2 != m.to_square
                                    and b.piece_at(sq2) and b.piece_at(sq2).color == b.turn]
                        if opp_junk:
                            d0 = min(chess.square_distance(m.from_square, sq2) for sq2 in opp_junk)
                            d1 = min(chess.square_distance(m.to_square, sq2) for sq2 in opp_junk)
                            sc += (d0 - d1) * 40
                            atk = b.attacks(m.to_square)
                            cnt_atk = sum(1 for sq2 in opp_junk if (atk & (1 << sq2)))
                            sc += 80 * cnt_atk
                            if b.is_check():
                                sc -= 60
                        else:
                            sc -= 15
                            if b.is_check():
                                sc -= 60
                sc += rng.uniform(0, 35)
                b.pop()
                legal.append((sc, m, mover_orig, cap_orig))

            if not legal:
                break
            legal.sort(key=lambda x: x[0], reverse=True)
            _, chosen, mover_orig, cap_orig = legal[0]
            if b.is_en_passant(chosen):
                ep_sq = chess.square(chess.square_file(chosen.to_square), chess.square_rank(chosen.from_square))
                del sq_to_orig[ep_sq]
            elif b.is_capture(chosen):
                del sq_to_orig[chosen.to_square]
            del sq_to_orig[chosen.from_square]
            sq_to_orig[chosen.to_square] = mover_orig
            b.push(chosen)
            moves.append(chosen.uci())

    raise RuntimeError(f"Failed clear_board_to keep_w={keep_w}, keep_b={keep_b}, keep_cr={keep_cr}")


def build_base_hub_for_board(goal: chess.Board, hub_cache: dict) -> tuple[chess.Board, list[str]]:
    """Build or fetch a hub board with the exact same material, bishop colours, pawn files
    (including doubled/swapped pawns and extra promoted Q/B!), and castling rights as `goal`."""
    cr = goal.castling_rights
    # Classify non-king pieces of White and Black
    w_pcs = []
    b_pcs = []
    for sq, p in goal.piece_map().items():
        if p.piece_type == chess.KING:
            continue
        item = (p.piece_type, sq)
        if p.color == chess.WHITE:
            w_pcs.append(item)
        else:
            b_pcs.append(item)
    w_pcs.sort()
    b_pcs.sort()

    # Check special configurations:
    # 1. Doubled same-colour pawns
    w_pfiles = sorted(chess.square_file(sq) for pt, sq in w_pcs if pt == chess.PAWN)
    b_pfiles = sorted(chess.square_file(sq) for pt, sq in b_pcs if pt == chess.PAWN)
    w_doubled = (len(w_pfiles) == 2 and w_pfiles[0] == w_pfiles[1])
    b_doubled = (len(b_pfiles) == 2 and b_pfiles[0] == b_pfiles[1])

    # 2. Swapped opposite-colour pawns on same file
    swapped_info = None
    if len(w_pfiles) == 1 and len(b_pfiles) == 1 and w_pfiles[0] == b_pfiles[0]:
        wp_sq = [sq for pt, sq in w_pcs if pt == chess.PAWN][0]
        bp_sq = [sq for pt, sq in b_pcs if pt == chess.PAWN][0]
        if chess.square_rank(wp_sq) > chess.square_rank(bp_sq):
            swapped_info = (w_pfiles[0], chess.square_rank(bp_sq)) # file f, min b_rank

    # 3. Extra promoted piece (2 Queens, or 2 same-colour Bishops)
    w_qs = [sq for pt, sq in w_pcs if pt == chess.QUEEN]
    b_qs = [sq for pt, sq in b_pcs if pt == chess.QUEEN]
    w_bs = [(chess.square_file(sq) + chess.square_rank(sq)) % 2 for pt, sq in w_pcs if pt == chess.BISHOP]
    b_bs = [(chess.square_file(sq) + chess.square_rank(sq)) % 2 for pt, sq in b_pcs if pt == chess.BISHOP]
    w_same_b = (len(w_bs) == 2 and w_bs[0] == w_bs[1])
    b_same_b = (len(b_bs) == 2 and b_bs[0] == b_bs[1])

    # Build a canonical cache key for the hub
    def pc_sig(pcs, color):
        out = []
        for pt, sq in pcs:
            if pt == chess.BISHOP:
                out.append((pt, (chess.square_file(sq) + chess.square_rank(sq)) % 2))
            elif pt == chess.PAWN:
                out.append((pt, chess.square_file(sq)))
            elif pt == chess.ROOK and cr:
                # Preserve exact castling rook square if applicable
                if color == chess.WHITE and ((cr & chess.BB_H1 and sq == chess.H1) or (cr & chess.BB_A1 and sq == chess.A1)):
                    out.append((pt, sq))
                elif color == chess.BLACK and ((cr & chess.BB_H8 and sq == chess.H8) or (cr & chess.BB_A8 and sq == chess.A8)):
                    out.append((pt, sq))
                else:
                    out.append((pt, -1))
            else:
                out.append((pt, -1))
        return tuple(sorted(out))

    hkey = (pc_sig(w_pcs, True), pc_sig(b_pcs, False), cr, w_doubled, b_doubled, swapped_info)
    if hkey in hub_cache:
        return hub_cache[hkey]

    seed_id = len(hub_cache) + 101

    # Case A: Doubled pawns (e.g. KPPvK doubled)
    if w_doubled or b_doubled:
        assert cr == 0 and len(w_pcs) + len(b_pcs) == 2
        white_d = w_doubled
        f = w_pfiles[0] if white_d else b_pfiles[0]
        f_adj = (f + 1) if f < 7 else (f - 1)
        hr = 1 if white_d else 6
        tr = 2 if white_d else 5
        # Keep (f, hr), (f_adj, hr), and an enemy Knight to sacrifice on (f, tr)!
        p1 = chess.square(f, hr)
        p2 = chess.square(f_adj, hr)
        cap_n = chess.B8 if white_d else chess.B1
        kw = [(p1, chess.PAWN), (p2, chess.PAWN)] if white_d else [(cap_n, chess.KNIGHT)]
        kb = [(cap_n, chess.KNIGHT)] if white_d else [(p1, chess.PAWN), (p2, chess.PAWN)]
        hb, hm = clear_board_to(kw, kb, keep_cr=0, seed=seed_id)
        # Steer enemy knight to (f, tr), kings away, with mover=white_d to capture!
        g5 = chess.Board.empty()
        g5.turn = white_d
        g5.set_piece_at(p1, chess.Piece(chess.PAWN, white_d))
        g5.set_piece_at(p2, chess.Piece(chess.PAWN, white_d))
        g5.set_piece_at(chess.square(f, tr), chess.Piece(chess.KNIGHT, not white_d))
        wk_s = chess.H1 if f < 4 else chess.A1
        bk_s = chess.H8 if f < 4 else chess.A8
        g5.set_piece_at(wk_s, chess.Piece(chess.KING, chess.WHITE))
        g5.set_piece_at(bk_s, chess.Piece(chess.KING, chess.BLACK))
        assert g5.is_valid()
        st = steer_no_capture(hb, g5, fixed_squares={p1, p2}, max_nodes=12000)
        assert st is not None, f"Doubled steer failed f={f} white={white_d}"
        cap_mv = chess.Move(p2, chess.square(f, tr))
        assert cap_mv in g5.legal_moves
        g5.push(cap_mv)
        full_m = hm + st + [cap_mv.uci()]
        assert replay_verify(full_m, fen4(g5))
        hub_cache[hkey] = (g5, full_m)
        return hub_cache[hkey]

    # Case B: Swapped KPvKP on file f with min b_rank r (wP on (f, r+1), bP on (f, r))
    if swapped_info is not None:
        assert cr == 0 and len(w_pcs) == 1 and len(b_pcs) == 1
        f, br = swapped_info
        f_adj = (f + 1) if f < 7 else (f - 1)
        # Keep wP on (f_adj, 1), bP on (f, 6), and Black Knight on b8 to sacrifice on (f, br+1)!
        wp0 = chess.square(f_adj, 1)
        bp0 = chess.square(f, 6)
        hb, hm = clear_board_to([(wp0, chess.PAWN)], [(bp0, chess.PAWN), (chess.B8, chess.KNIGHT)], keep_cr=0, seed=seed_id)
        # Steer: bP down to (f, br), wP up to (f_adj, br), bN to (f, br+1), kings safely far away, WTM!
        g5 = chess.Board.empty()
        g5.turn = chess.WHITE
        g5.set_piece_at(chess.square(f_adj, br), chess.Piece(chess.PAWN, chess.WHITE))
        g5.set_piece_at(chess.square(f, br), chess.Piece(chess.PAWN, chess.BLACK))
        g5.set_piece_at(chess.square(f, br + 1), chess.Piece(chess.KNIGHT, chess.BLACK))
        wk_s = chess.H1 if f < 4 else chess.A1
        bk_s = chess.H8 if f < 4 else chess.A8
        g5.set_piece_at(wk_s, chess.Piece(chess.KING, chess.WHITE))
        g5.set_piece_at(bk_s, chess.Piece(chess.KING, chess.BLACK))
        assert g5.is_valid()
        st = steer_no_capture(hb, g5, max_nodes=15000)
        assert st is not None, f"Swapped steer failed f={f} br={br}"
        cap_mv = chess.Move(chess.square(f_adj, br), chess.square(f, br + 1))
        assert cap_mv in g5.legal_moves
        g5.push(cap_mv)
        full_m = hm + st + [cap_mv.uci()]
        assert replay_verify(full_m, fen4(g5))
        hub_cache[hkey] = (g5, full_m)
        return hub_cache[hkey]

    # Case C: Extra promoted piece (2 Queens or 2 same-colour Bishops)
    if len(w_qs) == 2 or len(b_qs) == 2 or w_same_b or b_same_b:
        assert cr == 0 and len(w_pcs) + len(b_pcs) == 2
        is_w = (len(w_qs) == 2 or w_same_b)
        prom_pt = chess.QUEEN if (len(w_qs) == 2 or len(b_qs) == 2) else chess.BISHOP
        if prom_pt == chess.QUEEN:
            keep_orig = (chess.D1 if is_w else chess.D8, chess.QUEEN)
            pawn_f = 0  # promote a-pawn on a8/a1
        else:
            bcol = w_bs[0] if is_w else b_bs[0] # 0=dark, 1=light
            if is_w:
                keep_orig = (chess.F1 if bcol == 1 else chess.C1, chess.BISHOP)
                # White promotes on rank 8 (r=7): (f+7)%2 == bcol -> f=0(a8,light) or f=1(b8,dark)
                pawn_f = 0 if bcol == 1 else 1
            else:
                keep_orig = (chess.C8 if bcol == 1 else chess.F8, chess.BISHOP)
                # Black promotes on rank 1 (r=0): (f+0)%2 == bcol -> f=1(b1,light) or f=0(a1,dark)
                pawn_f = 1 if bcol == 1 else 0
        psq0 = chess.square(pawn_f, 1 if is_w else 6)
        kw = [keep_orig, (psq0, chess.PAWN)] if is_w else []
        kb = [] if is_w else [keep_orig, (psq0, chess.PAWN)]
        hb, hm = clear_board_to(kw, kb, keep_cr=0, seed=seed_id)
        # Steer pawn to rank 7/2, kings out of the way, and promote quietly!
        pre_p = chess.square(pawn_f, 6 if is_w else 1)
        prom_sq = chess.square(pawn_f, 7 if is_w else 0)
        other_sq = chess.D4 if (prom_pt == chess.QUEEN or (3 + 3) % 2 == (w_bs[0] if is_w else b_bs[0])) else chess.C4
        pcs_tmp = {
            pre_p: chess.Piece(chess.PAWN, is_w),
            other_sq: chess.Piece(prom_pt, is_w),
        }
        # Pick kings avoiding prom_sq and any check!
        wk_c = bk_c = None
        for wk_t in (chess.H1, chess.G1, chess.F1, chess.H2, chess.G2, chess.E1):
            if wk_t in pcs_tmp or wk_t == prom_sq: continue
            for bk_t in (chess.G8, chess.H8, chess.F8, chess.H7, chess.G7, chess.E8):
                if bk_t in pcs_tmp or bk_t == prom_sq or chess.square_distance(wk_t, bk_t) <= 1: continue
                bt = chess.Board.empty()
                bt.turn = is_w
                bt.set_piece_at(wk_t, chess.Piece(chess.KING, chess.WHITE))
                bt.set_piece_at(bk_t, chess.Piece(chess.KING, chess.BLACK))
                for s_, p_ in pcs_tmp.items(): bt.set_piece_at(s_, p_)
                if bt.is_valid() and chess.Move(pre_p, prom_sq, promotion=prom_pt) in bt.legal_moves:
                    wk_c, bk_c = wk_t, bk_t
                    break
            if wk_c is not None: break
        assert wk_c is not None
        g4 = chess.Board.empty()
        g4.turn = is_w
        g4.set_piece_at(pre_p, chess.Piece(chess.PAWN, is_w))
        g4.set_piece_at(other_sq, chess.Piece(prom_pt, is_w))
        g4.set_piece_at(wk_c, chess.Piece(chess.KING, chess.WHITE))
        g4.set_piece_at(bk_c, chess.Piece(chess.KING, chess.BLACK))
        assert g4.is_valid()
        st = steer_no_capture(hb, g4, max_nodes=12000)
        assert st is not None, f"Prom hub steer failed"
        pmv = chess.Move(pre_p, prom_sq, promotion=prom_pt)
        assert pmv in g4.legal_moves
        g4.push(pmv)
        full_m = hm + st + [pmv.uci()]
        assert replay_verify(full_m, fen4(g4))
        hub_cache[hkey] = (g4, full_m)
        return hub_cache[hkey]

    # Case D: Standard original-piece hub (100% of all remaining NC & Castling seeds!)
    def pick_origs(pcs, color):
        avail = {
            chess.QUEEN:  [chess.D1] if color else [chess.D8],
            chess.ROOK:   [chess.A1, chess.H1] if color else [chess.A8, chess.H8],
            chess.KNIGHT: [chess.B1, chess.G1] if color else [chess.B8, chess.G8],
            chess.BISHOP: [chess.C1, chess.F1] if color else [chess.F8, chess.C8], # [dark, light]
        }
        chosen = []
        # First assign any castling-fixed rooks!
        rem = []
        for pt, sq in pcs:
            if pt == chess.ROOK and cr:
                if color and (cr & chess.BB_H1) and sq == chess.H1:
                    chosen.append((chess.H1, chess.ROOK)); avail[chess.ROOK].remove(chess.H1); continue
                if color and (cr & chess.BB_A1) and sq == chess.A1:
                    chosen.append((chess.A1, chess.ROOK)); avail[chess.ROOK].remove(chess.A1); continue
                if (not color) and (cr & chess.BB_H8) and sq == chess.H8:
                    chosen.append((chess.H8, chess.ROOK)); avail[chess.ROOK].remove(chess.H8); continue
                if (not color) and (cr & chess.BB_A8) and sq == chess.A8:
                    chosen.append((chess.A8, chess.ROOK)); avail[chess.ROOK].remove(chess.A8); continue
            rem.append((pt, sq))
        for pt, sq in rem:
            if pt == chess.PAWN:
                chosen.append((chess.square(chess.square_file(sq), 1 if color else 6), chess.PAWN))
            elif pt == chess.BISHOP:
                is_light = (chess.square_file(sq) + chess.square_rank(sq)) % 2
                osq = avail[chess.BISHOP][is_light]
                chosen.append((osq, chess.BISHOP))
            else:
                osq = avail[pt].pop(0)
                chosen.append((osq, pt))
        return chosen

    kw = pick_origs(w_pcs, True)
    kb = pick_origs(b_pcs, False)
    hb, hm = clear_board_to(kw, kb, keep_cr=cr, seed=seed_id)
    assert replay_verify(hm, fen4(hb))
    hub_cache[hkey] = (hb, hm)
    return hub_cache[hkey]


def make_safe_kings(occupied: dict[int, chess.Piece], left_wk: bool = True) -> tuple[int, int]:
    """Find non-adjacent (wk, bk) with file(wk) < 4 (if left_wk) and neither king in check."""
    wk_cands = [sq for sq in (chess.C1, chess.B1, chess.A1, chess.D1, chess.A2, chess.C2, chess.B2, chess.D2,
                              chess.A3, chess.B3, chess.C3, chess.D3, chess.A8, chess.B8, chess.C8, chess.D8)
                if sq not in occupied and (not left_wk or chess.square_file(sq) < 4)]
    bk_cands = [sq for sq in (chess.H8, chess.G8, chess.F8, chess.E8, chess.H7, chess.G7, chess.H6, chess.G6,
                              chess.H1, chess.G1, chess.F1, chess.E1, chess.A8, chess.B8)
                if sq not in occupied]
    for wk in wk_cands:
        for bk in bk_cands:
            if wk == bk or chess.square_distance(wk, bk) <= 1:
                continue
            b = chess.Board.empty()
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            for s, p in occupied.items():
                b.set_piece_at(s, p)
            b.turn = chess.WHITE
            if not b.is_valid(): continue
            if b.is_check(): continue
            b.turn = chess.BLACK
            if not b.is_valid(): continue
            return wk, bk
    raise RuntimeError(f"Could not place safe kings for {occupied}")


def generate_seed_specs():
    """Return (canon_nc_seeds, canon_castling_seeds), each item = (tag, fam, chess.Board)."""
    nc = []

    def add_nc(tag: str, fam: str, pcs: dict[int, chess.Piece], stm: bool = chess.WHITE):
        wk, bk = make_safe_kings(pcs, left_wk=True)
        b = chess.Board.empty()
        b.turn = stm
        b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
        b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
        for s, p in pcs.items():
            b.set_piece_at(s, p)
        assert b.is_valid() and not b.is_check()
        nc.append((tag, fam, b))

    # 1. Level 2: KPPvK (20 canonical: 16 distinct + 4 doubled)
    for f1 in range(8):
        for f2 in range(f1 + 1, 8):
            if f1 + f2 <= 7:
                add_nc(f"KPPvK_d_{f1}_{f2}", "KPPvK", {
                    chess.square(f1, 1): chess.Piece(chess.PAWN, chess.WHITE),
                    chess.square(f2, 1): chess.Piece(chess.PAWN, chess.WHITE),
                })
    for f in range(4):
        add_nc(f"KPPvK_dbl_{f}", "KPPvK", {
            chess.square(f, 1): chess.Piece(chess.PAWN, chess.WHITE),
            chess.square(f, 2): chess.Piece(chess.PAWN, chess.WHITE),
        })

    # 2. Level 2: KPvKP (40 canonical: 16 distinct + 4 normal + 20 swapped)
    for wf in range(8):
        for bf in range(wf + 1, 8):
            if wf + bf <= 7:
                add_nc(f"KPvKP_d_{wf}_{bf}", "KPvKP", {
                    chess.square(wf, 1): chess.Piece(chess.PAWN, chess.WHITE),
                    chess.square(bf, 6): chess.Piece(chess.PAWN, chess.BLACK),
                })
    for f in range(4):
        add_nc(f"KPvKP_n_{f}", "KPvKP", {
            chess.square(f, 1): chess.Piece(chess.PAWN, chess.WHITE),
            chess.square(f, 6): chess.Piece(chess.PAWN, chess.BLACK),
        })
    for f in range(4):
        for r in range(1, 6):
            add_nc(f"KPvKP_sw_{f}_{r}", "KPvKP", {
                chess.square(f, r + 1): chess.Piece(chess.PAWN, chess.WHITE),
                chess.square(f, r): chess.Piece(chess.PAWN, chess.BLACK),
            })

    # 3. Level 1: 8 one-pawn families (24 non-B + 16 B = 40 canonical)
    for fam, pt, is_k2 in (
        ("KQPvK", chess.QUEEN, True), ("KRPvK", chess.ROOK, True), ("KNPvK", chess.KNIGHT, True),
        ("KQvKP", chess.QUEEN, False), ("KRvKP", chess.ROOK, False), ("KNvKP", chess.KNIGHT, False),
    ):
        for f in range(4):
            psq = chess.square(f, 1 if is_k2 else 6)
            xsq = chess.D4 if psq != chess.D4 else chess.E4
            add_nc(f"{fam}_f{f}", fam, {
                xsq: chess.Piece(pt, chess.WHITE),
                psq: chess.Piece(chess.PAWN, chess.WHITE if is_k2 else chess.BLACK),
            })
    for fam, is_k2 in (("KBPvK", True), ("KBvKP", False)):
        for f in range(4):
            psq = chess.square(f, 1 if is_k2 else 6)
            for bcol_name, bsq in (("D", chess.D4), ("L", chess.C4)):
                add_nc(f"{fam}_f{f}_{bcol_name}", fam, {
                    bsq: chess.Piece(chess.BISHOP, chess.WHITE),
                    psq: chess.Piece(chess.PAWN, chess.WHITE if is_k2 else chess.BLACK),
                })

    # 4. Level 0: 20 pawnless families (22 canonical)
    for fam, pt1, pt2, is_k2 in (
        ("KQQvK", chess.QUEEN, chess.QUEEN, True),
        ("KRRvK", chess.ROOK, chess.ROOK, True),
        ("KNNvK", chess.KNIGHT, chess.KNIGHT, True),
        ("KQRvK", chess.QUEEN, chess.ROOK, True),
        ("KQNvK", chess.QUEEN, chess.KNIGHT, True),
        ("KRNvK", chess.ROOK, chess.KNIGHT, True),
        ("KQvKQ", chess.QUEEN, chess.QUEEN, False),
        ("KRvKR", chess.ROOK, chess.ROOK, False),
        ("KNvKN", chess.KNIGHT, chess.KNIGHT, False),
        ("KQvKR", chess.QUEEN, chess.ROOK, False),
        ("KQvKN", chess.QUEEN, chess.KNIGHT, False),
        ("KRvKN", chess.ROOK, chess.KNIGHT, False),
    ):
        add_nc(f"{fam}_0", fam, {
            chess.D4: chess.Piece(pt1, chess.WHITE),
            chess.E5: chess.Piece(pt2, chess.WHITE if is_k2 else chess.BLACK),
        })
    for fam, pt1, pt2, is_k2 in (
        ("KQBvK", chess.QUEEN, chess.BISHOP, True),
        ("KRBvK", chess.ROOK, chess.BISHOP, True),
        ("KBNvK", chess.BISHOP, chess.KNIGHT, True),
        ("KQvKB", chess.QUEEN, chess.BISHOP, False),
        ("KRvKB", chess.ROOK, chess.BISHOP, False),
        ("KBvKN", chess.BISHOP, chess.KNIGHT, False),
    ):
        # Put bishop on C4 (light) so {id, Psi} gives BOTH Light and Dark!
        s1 = chess.C4 if pt1 == chess.BISHOP else chess.D4
        s2 = chess.C4 if pt2 == chess.BISHOP else chess.E5
        add_nc(f"{fam}_L", fam, {
            s1: chess.Piece(pt1, chess.WHITE),
            s2: chess.Piece(pt2, chess.WHITE if is_k2 else chess.BLACK),
        })
    # KBBvK: LL (C4, E4) and LD (C4, D4) -> {id, Psi} gives LL, DD, LD!
    add_nc("KBBvK_LL", "KBBvK", {
        chess.C4: chess.Piece(chess.BISHOP, chess.WHITE),
        chess.E4: chess.Piece(chess.BISHOP, chess.WHITE),
    })
    add_nc("KBBvK_LD", "KBBvK", {
        chess.C4: chess.Piece(chess.BISHOP, chess.WHITE),
        chess.D4: chess.Piece(chess.BISHOP, chess.WHITE),
    })
    # KBvKB: wL-bL (C4, E4) and wL-bD (C4, D4) -> {id, Psi} gives all 4 combos!
    add_nc("KBvKB_LL", "KBvKB", {
        chess.C4: chess.Piece(chess.BISHOP, chess.WHITE),
        chess.E4: chess.Piece(chess.BISHOP, chess.BLACK),
    })
    add_nc("KBvKB_LD", "KBvKB", {
        chess.C4: chess.Piece(chess.BISHOP, chess.WHITE),
        chess.D4: chess.Piece(chess.BISHOP, chess.BLACK),
    })
    assert len(nc) == 122, f"Expected 122 canon NC seeds, got {len(nc)}"

    # 5. Castling seeds (53 canonical with White castling rights; Phi gives Black mirrors -> 106!)
    cas = []
    # 5a. KRRvK (KQ) 5-man seed: Ke1, Ra1, Rh1, wQa8, bk=c6, wtm
    b_kq = chess.Board.empty()
    b_kq.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    b_kq.set_piece_at(chess.A1, chess.Piece(chess.ROOK, chess.WHITE))
    b_kq.set_piece_at(chess.H1, chess.Piece(chess.ROOK, chess.WHITE))
    b_kq.set_piece_at(chess.D5, chess.Piece(chess.QUEEN, chess.WHITE))
    b_kq.set_piece_at(chess.G7, chess.Piece(chess.KING, chess.BLACK))
    b_kq.castling_rights = chess.BB_H1 | chess.BB_A1
    b_kq.turn = chess.WHITE
    assert b_kq.is_valid()
    cas.append(("cas_KRRQ_KQ", "KRRvK_KQ", b_kq))

    # 5b. K+R+X vs K (cr=K and cr=Q, 13 each = 26)
    def pick_safe_bk(b_base: chess.Board) -> int:
        for bk in (chess.G7, chess.B7, chess.F7, chess.C7, chess.G6, chess.B6, chess.F6, chess.C6, chess.A7, chess.H7):
            if b_base.piece_at(bk) is not None or chess.square_distance(bk, chess.E1) <= 1:
                continue
            b_base.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            ok = b_base.is_valid()
            b_base.remove_piece_at(bk)
            if ok:
                return bk
        raise RuntimeError(f"No safe bk for {b_base.fen()}")

    for mname, rsq, cr_bit in (("K", chess.H1, chess.BB_H1), ("Q", chess.A1, chess.BB_A1)):
        for xtag, fam, xpt, xsq in (
            ("Q",  "kqrk", chess.QUEEN,  chess.D4),
            ("R",  "krrk", chess.ROOK,   chess.D4),
            ("N",  "krnk", chess.KNIGHT, chess.D4),
            ("BD", "krbk", chess.BISHOP, chess.D4),
            ("BL", "krbk", chess.BISHOP, chess.C4),
        ):
            b = chess.Board.empty()
            b.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(rsq, chess.Piece(chess.ROOK, chess.WHITE))
            b.set_piece_at(xsq, chess.Piece(xpt, chess.WHITE))
            b.castling_rights = cr_bit
            b.turn = chess.WHITE
            b.set_piece_at(pick_safe_bk(b), chess.Piece(chess.KING, chess.BLACK))
            assert b.is_valid()
            cas.append((f"cas_KRX_{mname}_{xtag}", f"{fam}_{mname}", b))
        for f in range(8):
            # 5-man KR+P+Q vs K seed so bk walks freely while wP advances (replaces 4-man KRPvK seed!)
            bp = chess.Board.empty()
            bp.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
            bp.set_piece_at(rsq, chess.Piece(chess.ROOK, chess.WHITE))
            bp.set_piece_at(chess.square(f, 1), chess.Piece(chess.PAWN, chess.WHITE))
            bp.castling_rights = cr_bit
            bp.turn = chess.WHITE
            q_placed = False
            for cand_q in (chess.D4, chess.E4, chess.C4, chess.F4):
                if bp.piece_at(cand_q) is not None: continue
                bp.set_piece_at(cand_q, chess.Piece(chess.QUEEN, chess.WHITE))
                try:
                    bk_s = pick_safe_bk(bp)
                    bp.set_piece_at(bk_s, chess.Piece(chess.KING, chess.BLACK))
                    q_placed = True
                    break
                except RuntimeError:
                    bp.remove_piece_at(cand_q)
            assert q_placed and bp.is_valid()
            cas.append((f"cas_KRPQ_{mname}_P{f}", f"krpq_{mname}", bp))

    # 5c. KR+Q vs KY (cr=K and cr=Q, 13 each = 26)
    for mname, rsq, cr_bit in (("K", chess.H1, chess.BB_H1), ("Q", chess.A1, chess.BB_A1)):
        for ytag, fam, ypt, ysq in (
            ("Q",  "kqkr", chess.QUEEN,  chess.A4),
            ("R",  "krkr", chess.ROOK,   chess.A4),
            ("N",  "krkn", chess.KNIGHT, chess.A4),
            ("BD", "krkb", chess.BISHOP, chess.C5),  # (2+4)=6 even dark, safe from e1
            ("BL", "krkb", chess.BISHOP, chess.A4),  # (0+3)=3 odd light, safe from e1
        ):
            b = chess.Board.empty()
            b.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(rsq, chess.Piece(chess.ROOK, chess.WHITE))
            b.set_piece_at(ysq, chess.Piece(ypt, chess.BLACK))
            b.castling_rights = cr_bit
            b.turn = chess.WHITE
            placed = False
            for cand_q in (chess.C5, chess.F5, chess.D4, chess.E4, chess.C6, chess.F6):
                if b.piece_at(cand_q) is not None: continue
                b.set_piece_at(cand_q, chess.Piece(chess.QUEEN, chess.WHITE))
                for cand_bk in (chess.G7, chess.B7, chess.G6, chess.B6, chess.F7, chess.C7):
                    if b.piece_at(cand_bk) is not None or chess.square_distance(cand_bk, chess.E1) <= 1: continue
                    b.set_piece_at(cand_bk, chess.Piece(chess.KING, chess.BLACK))
                    if b.is_valid() and not b.is_check():
                        placed = True
                        break
                    b.remove_piece_at(cand_bk)
                if placed: break
                b.remove_piece_at(cand_q)
            assert placed and b.is_valid(), f"Invalid seed {mname} {ytag}"
            cas.append((f"cas_KRQ_KY_{mname}_{ytag}", f"{fam}_{mname}", b))
        for f in range(8):
            psq = chess.square(f, 6)
            b = chess.Board.empty()
            b.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(rsq, chess.Piece(chess.ROOK, chess.WHITE))
            b.set_piece_at(psq, chess.Piece(chess.PAWN, chess.BLACK))
            b.castling_rights = cr_bit
            b.turn = chess.WHITE
            placed = False
            for cand_q in (chess.D4, chess.E4, chess.C4, chess.F4, chess.D3, chess.E3, chess.C3, chess.F3):
                if b.piece_at(cand_q) is not None: continue
                b.set_piece_at(cand_q, chess.Piece(chess.QUEEN, chess.WHITE))
                for cand_bk in (chess.G7, chess.B7, chess.G6, chess.B6, chess.F7, chess.C7, chess.A6, chess.H6):
                    if b.piece_at(cand_bk) is not None or chess.square_distance(cand_bk, chess.E1) <= 1: continue
                    b.set_piece_at(cand_bk, chess.Piece(chess.KING, chess.BLACK))
                    if b.is_valid() and not b.is_check():
                        placed = True
                        break
                    b.remove_piece_at(cand_bk)
                if placed: break
                b.remove_piece_at(cand_q)
            assert placed and b.is_valid(), f"Invalid KRQ_KP seed {mname} P{f}"
            cas.append((f"cas_KRQ_KY_{mname}_P{f}", f"krkp_{mname}", b))

    assert len(cas) == 53, f"Expected 53 canon castling seeds, got {len(cas)}"
    return nc, cas


def prove_seed_board(g: chess.Board, hub_cache: dict) -> list[str]:
    hb, hm = build_base_hub_for_board(g, hub_cache)
    fixed = set()
    if g.castling_rights & (chess.BB_H1 | chess.BB_A1): fixed.add(chess.E1)
    if g.castling_rights & chess.BB_H1: fixed.add(chess.H1)
    if g.castling_rights & chess.BB_A1: fixed.add(chess.A1)
    if g.castling_rights & (chess.BB_H8 | chess.BB_A8): fixed.add(chess.E8)
    if g.castling_rights & chess.BB_H8: fixed.add(chess.H8)
    if g.castling_rights & chess.BB_A8: fixed.add(chess.A8)
    st = steer_no_capture(hb, g, fixed_squares=fixed, max_nodes=12000)
    if st is None:
        # Retry with a fresh hub (different random clear)
        hb2, hm2 = clear_board_to(
            [], [], keep_cr=0, seed=999
        ) if False else (hb, hm)
        # Try stripping castling rights or larger node budget
        st = steer_no_capture(hb, g, fixed_squares=fixed, max_nodes=40000)
    assert st is not None, f"Failed to steer seed {fen4(g)} from hub {fen4(hb)}"
    full = hm + st
    assert replay_verify(full, fen4(g)), f"Replay failed for {fen4(g)}"
    return full


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="Fast smoke test on 12 diverse seeds (< 2s)")
    args = ap.parse_args()

    t0 = time.perf_counter()
    canon_nc, canon_cas = generate_seed_specs()
    print(f"Generated specs: {len(canon_nc)} canon NC ({4*len(canon_nc)} directed) + {len(canon_cas)} canon Castling ({2*len(canon_cas)} directed) = {4*len(canon_nc)+2*len(canon_cas)} total")

    if args.smoke:
        # Pick 12 representative seeds spanning all special cases (KPPvK doubled, KPvKP swapped, KQQvK, KBBvK LL, castling KQ/K/KRQ_KY)
        picks = [
            canon_nc[16],   # KPPvK doubled
            canon_nc[40],   # KPvKP swapped r=1
            canon_nc[44],   # KPvKP swapped r=5
            canon_nc[100],  # KQQvK
            canon_nc[118],  # KBBvK LL
            canon_nc[120],  # KBvKB LL
            canon_cas[0],   # KRRQ KQ
            canon_cas[1],   # KRX K Q
            canon_cas[27],  # KRQ KY K Q
        ]
        hub_cache = {}
        ok = 0
        for tag, fam, b in picks:
            mvs = prove_seed_board(b, hub_cache)
            ok += 1
            if b.castling_rights == 0:
                mvs_psi = prove_seed_board(apply_psi_board(b), hub_cache)
                mvs_phi = prove_seed_board(apply_phi_board(b), hub_cache)
                ok += 2
            else:
                mvs_phi = prove_seed_board(apply_phi_board(b), hub_cache)
                ok += 1
        print(f"SMOKE TEST PASS: {ok} diverse seed proof games built & replayed in {time.perf_counter()-t0:.2f}s (hubs={len(hub_cache)})!")
        return

    hub_cache = {}
    records = []
    seen_fens = set()

    # 1. Castling seeds (106 directed)
    for idx, (tag, fam, b) in enumerate(canon_cas, 1):
        for sym_name, b_img in (("id", b), ("phi", apply_phi_board(b))):
            f4 = fen4(b_img)
            assert f4 not in seen_fens, f"Duplicate seed FEN: {f4}"
            seen_fens.add(f4)
            mvs = prove_seed_board(b_img, hub_cache)
            records.append({
                "kind": "castling_seed",
                "tag": f"{tag}_{sym_name}",
                "fam": fam,
                "sym": sym_name,
                "fen4": f4,
                "plies": len(mvs),
                "uci": mvs,
            })
        if idx % 15 == 0 or idx == len(canon_cas):
            print(f"  Castling seeds: {idx}/{len(canon_cas)} canon ({2*idx} dir) in {time.perf_counter()-t0:.1f}s (hubs={len(hub_cache)})", flush=True)

    # 2. No-Castling seeds (488 directed)
    for idx, (tag, fam, b) in enumerate(canon_nc, 1):
        imgs = (
            ("id", b),
            ("psi", apply_psi_board(b)),
            ("phi", apply_phi_board(b)),
            ("psiphi", apply_psi_board(apply_phi_board(b))),
        )
        for sym_name, b_img in imgs:
            f4 = fen4(b_img)
            assert f4 not in seen_fens, f"Duplicate seed FEN: {f4}"
            seen_fens.add(f4)
            mvs = prove_seed_board(b_img, hub_cache)
            records.append({
                "kind": "nc_seed",
                "tag": f"{tag}_{sym_name}",
                "fam": fam,
                "sym": sym_name,
                "fen4": f4,
                "plies": len(mvs),
                "uci": mvs,
            })
        if idx % 20 == 0 or idx == len(canon_nc):
            print(f"  NC seeds: {idx}/{len(canon_nc)} canon ({4*idx} dir) in {time.perf_counter()-t0:.1f}s (hubs={len(hub_cache)})", flush=True)

    # Save gzipped JSONL and flat seed list
    with gzip.open(OUT_GZ, "wt", encoding="utf-8") as gz:
        for r in records:
            gz.write(json.dumps(r) + "\n")
    with open(OUT_LIST, "w", encoding="utf-8") as out:
        for r in records:
            out.write(f"{r['kind']}\t{r['fam']}\t{r['sym']}\t{r['fen4']}\n")

    tot_plies = sum(r["plies"] for r in records)
    print(f"ALL {len(records)} DIRECTED SEEDS BUILT & REPLAYED in {time.perf_counter()-t0:.2f}s! "
          f"(total plies={tot_plies:,d}, hubs={len(hub_cache)}, saved to {OUT_GZ})")


if __name__ == "__main__":
    main()
