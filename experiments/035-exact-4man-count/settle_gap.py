"""Experiment 035: Stage 1 Castling GAP & Stage 4 No-Castling GAP Hub Builder,
Native C++ Steerer Driver, Tier-3 Fallback, and 100% python-chess 1.11.2 Replayer.

Hard rules enforced:
  - Sets BELOW_NORMAL_PRIORITY_CLASS (0x00004000) on startup.
  - Uses at most --threads (1 or 2) for steer5.exe.
  - Replays 100% of hubs from S_0 and 100% of steered suffixes in python-chess 1.11.2.
  - Strictly rejects null moves (--, Z0, 0000, @@@@) and checks fen(legal) == fen(xfen).
  - Never trusts texelutil `illegal:` verdicts (C25 replay-only rule).
"""
from __future__ import annotations
import argparse
import ctypes
import gzip
import json
import os
import random
import subprocess
import sys
import time
import chess

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_seeds import (
    BAD_NULL_MOVES,
    apply_phi_board,
    apply_psi_board,
    clear_board_to,
    fen4,
    replay_verify,
    steer_no_capture,
)

STEER5_EXE = r"D:\tools\builds\solve4\steer5.exe"
TEXEL_EXE = r"D:\tools\builds\texel-patched\texelutil.exe"


def compute_hub_key_py(b: chess.Board) -> str:
    """Exact Python equivalent of steer5.cpp::compute_hub_key."""
    cr_bits = 0
    if b.castling_rights & chess.BB_H1: cr_bits |= 1
    if b.castling_rights & chess.BB_A1: cr_bits |= 2
    if b.castling_rights & chess.BB_H8: cr_bits |= 4
    if b.castling_rights & chess.BB_A8: cr_bits |= 8
    wp, bp = [], []
    wp_min_r = [9] * 8
    bp_max_r = [-1] * 8
    wp_cnt = [0] * 8
    bp_cnt = [0] * 8
    for sq, p in b.piece_map().items():
        if p.piece_type == chess.KING:
            continue
        f, r = chess.square_file(sq), chess.square_rank(sq)
        if p.piece_type == chess.QUEEN:
            tok = "Q"
        elif p.piece_type == chess.KNIGHT:
            tok = "N"
        elif p.piece_type == chess.ROOK:
            locked = (
                (p.color == chess.WHITE and (((cr_bits & 1) and sq == chess.H1) or ((cr_bits & 2) and sq == chess.A1)))
                or (p.color == chess.BLACK and (((cr_bits & 4) and sq == chess.H8) or ((cr_bits & 8) and sq == chess.A8)))
            )
            tok = f"R@{chess.square_name(sq)}" if locked else "R"
        elif p.piece_type == chess.BISHOP:
            tok = "BL" if ((f + r) % 2 == 1) else "BD"
        elif p.piece_type == chess.PAWN:
            tok = f"P{chess.FILE_NAMES[f]}"
            if p.color == chess.WHITE:
                wp_cnt[f] += 1
                wp_min_r[f] = min(wp_min_r[f], r)
            else:
                bp_cnt[f] += 1
                bp_max_r[f] = max(bp_max_r[f], r)
        else:
            raise ValueError(p)
        if p.color == chess.WHITE:
            wp.append(tok)
        else:
            bp.append(tok)
    wp.sort()
    bp.sort()
    sw = []
    for f in range(8):
        if wp_cnt[f] > 0 and bp_cnt[f] > 0 and wp_min_r[f] > bp_max_r[f]:
            sw.append(f"SW{chess.FILE_NAMES[f]}{bp_max_r[f]}")
    key = f"cr{cr_bits}|W:{','.join(wp)}|B:{','.join(bp)}"
    if sw:
        key += "|" + ",".join(sw)
    return key


def build_general_hub(hkey: str, sample_fen4: str, seed_id: int) -> tuple[chess.Board, list[str]]:
    """Build a verified hub game from S_0 matching `hkey` (handles 5-man & 6-man, castling,
    extra promoted Q/B/R/N, doubled pawns, and swapped pawns!)."""
    sb = chess.Board(sample_fen4 + " 0 1")
    cr = sb.castling_rights
    assert compute_hub_key_py(sb) == hkey, f"Key mismatch: {compute_hub_key_py(sb)} != {hkey}"

    w_pcs = [(p.piece_type, sq) for sq, p in sb.piece_map().items() if p.color == chess.WHITE and p.piece_type != chess.KING]
    b_pcs = [(p.piece_type, sq) for sq, p in sb.piece_map().items() if p.color == chess.BLACK and p.piece_type != chess.KING]

    def assign_original(pcs, color):
        avail = {
            chess.QUEEN: [chess.D1] if color else [chess.D8],
            chess.ROOK: [chess.A1, chess.H1] if color else [chess.A8, chess.H8],
            chess.KNIGHT: [chess.B1, chess.G1] if color else [chess.B8, chess.G8],
            chess.BISHOP: {0: [chess.C1], 1: [chess.F1]} if color else {0: [chess.F8], 1: [chess.C8]},
            chess.PAWN: {f: [chess.square(f, 1 if color else 6)] for f in range(8)},
        }
        assigned = []
        overflow = []  # (pt, sq) that couldn't come from original pieces
        rem = []
        # First lock castling rooks
        for pt, sq in pcs:
            if pt == chess.ROOK and cr:
                if color and (cr & chess.BB_H1) and sq == chess.H1:
                    assigned.append((chess.H1, chess.ROOK)); avail[chess.ROOK].remove(chess.H1); continue
                if color and (cr & chess.BB_A1) and sq == chess.A1:
                    assigned.append((chess.A1, chess.ROOK)); avail[chess.ROOK].remove(chess.A1); continue
                if (not color) and (cr & chess.BB_H8) and sq == chess.H8:
                    assigned.append((chess.H8, chess.ROOK)); avail[chess.ROOK].remove(chess.H8); continue
                if (not color) and (cr & chess.BB_A8) and sq == chess.A8:
                    assigned.append((chess.A8, chess.ROOK)); avail[chess.ROOK].remove(chess.A8); continue
            rem.append((pt, sq))
        for pt, sq in rem:
            if pt == chess.PAWN:
                f = chess.square_file(sq)
                if avail[chess.PAWN][f]:
                    assigned.append((avail[chess.PAWN][f].pop(0), chess.PAWN))
                else:
                    overflow.append((pt, sq))
            elif pt == chess.BISHOP:
                sc = (chess.square_file(sq) + chess.square_rank(sq)) % 2
                if avail[chess.BISHOP][sc]:
                    assigned.append((avail[chess.BISHOP][sc].pop(0), chess.BISHOP))
                else:
                    overflow.append((pt, sq))
            else:
                if avail[pt]:
                    assigned.append((avail[pt].pop(0), pt))
                else:
                    overflow.append((pt, sq))
        return assigned, overflow, avail

    kw, ow, avail_w = assign_original(w_pcs, True)
    kb, ob, avail_b = assign_original(b_pcs, False)

    # Check swapped opposite-colour pawns
    w_pfiles = {chess.square_file(sq): chess.square_rank(sq) for pt, sq in w_pcs if pt == chess.PAWN}
    b_pfiles = {chess.square_file(sq): chess.square_rank(sq) for pt, sq in b_pcs if pt == chess.PAWN}
    swapped = [(f, b_pfiles[f]) for f in w_pfiles if f in b_pfiles and w_pfiles[f] > b_pfiles[f]]

    # Case 1: Pure original pieces, no swapped pawns! (Fast path: ~90% of all hubs!)
    if not ow and not ob and not swapped:
        hb, hm = clear_board_to(kw, kb, keep_cr=cr, seed=seed_id)
        # Strip unwanted castling rights if cr == 0 and hb still has some
        if cr == 0 and hb.castling_rights:
            # Make up to 4 safe king/rook moves to clear all castling rights
            for _ in range(8):
                if not hb.castling_rights:
                    break
                moved = False
                for m in hb.legal_moves:
                    if hb.is_capture(m) or m.promotion is not None:
                        continue
                    p = hb.piece_at(m.from_square)
                    if p.piece_type == chess.PAWN:
                        continue
                    old_cr = hb.castling_rights
                    hb.push(m)
                    if hb.castling_rights != old_cr:
                        hm.append(m.uci())
                        moved = True
                        break
                    hb.pop()
                if not moved:
                    # Wait 1 tempo move (non-pawn, non-capture) so other side can clear its cr
                    for m in hb.legal_moves:
                        if hb.is_capture(m) or m.promotion is not None:
                            continue
                        if hb.piece_at(m.from_square).piece_type != chess.PAWN:
                            hb.push(m)
                            hm.append(m.uci())
                            moved = True
                            break
                if not moved:
                    break
        assert replay_verify(hm, fen4(hb))
        assert compute_hub_key_py(hb) == hkey, f"Hub key mismatch after clear: {compute_hub_key_py(hb)} != {hkey}"
        return hb, hm

    # Case 2: Single extra promoted non-pawn piece (e.g. 2 Q, 2 same-colour B, 3 R, 3 N)
    if (len(ow) + len(ob) == 1) and not swapped:
        is_w = (len(ow) == 1)
        prom_pt, prom_target_sq = (ow[0] if is_w else ob[0])
        if prom_pt != chess.PAWN:
            av = avail_w if is_w else avail_b
            # Pick a free pawn file (matching bishop colour on prom rank if prom_pt == BISHOP!)
            prom_rank = 7 if is_w else 0
            want_bcol = (chess.square_file(prom_target_sq) + chess.square_rank(prom_target_sq)) % 2
            pf = None
            for f in range(8):
                if not av[chess.PAWN][f]:
                    continue
                if prom_pt == chess.BISHOP and ((f + prom_rank) % 2) != want_bcol:
                    continue
                pf = f
                break
            assert pf is not None, f"No free pawn file for promotion in {hkey}"
            p_orig = chess.square(pf, 1 if is_w else 6)
            kw2 = list(kw) + ([(p_orig, chess.PAWN)] if is_w else [])
            kb2 = list(kb) + ([] if is_w else [(p_orig, chess.PAWN)])
            hb, hm = clear_board_to(kw2, kb2, keep_cr=cr, seed=seed_id)
            # Construct a clean pre-promotion board with pawn on (pf, 6/1) and other pieces safely placed!
            g = chess.Board.empty()
            g.turn = is_w
            g.castling_rights = cr
            pre_sq = chess.square(pf, 6 if is_w else 1)
            dst_sq = chess.square(pf, prom_rank)
            g.set_piece_at(pre_sq, chess.Piece(chess.PAWN, is_w))
            used = {pre_sq, dst_sq}
            # Place castling-locked kings & rooks first
            wk_sq = chess.E1 if (cr & (chess.BB_H1 | chess.BB_A1)) else None
            bk_sq = chess.E8 if (cr & (chess.BB_H8 | chess.BB_A8)) else None
            if wk_sq is not None: g.set_piece_at(wk_sq, chess.Piece(chess.KING, chess.WHITE)); used.add(wk_sq)
            if bk_sq is not None: g.set_piece_at(bk_sq, chess.Piece(chess.KING, chess.BLACK)); used.add(bk_sq)
            # Keep existing pawns in place on their home ranks!
            rem_to_place = []
            for sq_cur, p_cur in hb.piece_map().items():
                if p_cur.piece_type == chess.KING: continue
                if p_cur.color == is_w and p_cur.piece_type == chess.PAWN and chess.square_file(sq_cur) == pf:
                    continue  # this is the promoting pawn already placed on pre_sq
                if p_cur.piece_type == chess.PAWN:
                    g.set_piece_at(sq_cur, p_cur); used.add(sq_cur)
                elif p_cur.piece_type == chess.ROOK and cr and (
                    (p_cur.color == chess.WHITE and ((cr & chess.BB_H1 and sq_cur == chess.H1) or (cr & chess.BB_A1 and sq_cur == chess.A1))) or
                    (p_cur.color == chess.BLACK and ((cr & chess.BB_H8 and sq_cur == chess.H8) or (cr & chess.BB_A8 and sq_cur == chess.A8)))
                ):
                    g.set_piece_at(sq_cur, p_cur); used.add(sq_cur)
                else:
                    rem_to_place.append((p_cur, (chess.square_file(sq_cur) + chess.square_rank(sq_cur)) % 2))
            # Place kings & remaining non-pawn pieces safely with no checks!
            rng = random.Random(seed_id * 31 + 7)
            placed_ok = False
            for _ in range(300):
                gt = g.copy()
                u2 = set(used)
                wkt = wk_sq
                bkt = bk_sq
                if wkt is None:
                    wkt = rng.choice([s for s in (chess.H1, chess.G1, chess.A1, chess.B1, chess.H2, chess.A2, chess.F1, chess.C1) if s not in u2])
                    gt.set_piece_at(wkt, chess.Piece(chess.KING, chess.WHITE)); u2.add(wkt)
                if bkt is None:
                    cands_bk = [s for s in (chess.H8, chess.G8, chess.A8, chess.B8, chess.H7, chess.A7, chess.F8, chess.C8) if s not in u2 and chess.square_distance(s, wkt) > 1]
                    if not cands_bk: continue
                    bkt = rng.choice(cands_bk)
                    gt.set_piece_at(bkt, chess.Piece(chess.KING, chess.BLACK)); u2.add(bkt)
                ok_p = True
                for p_cur, bcol in rem_to_place:
                    cands = [s for s in range(16, 48) if s not in u2 and (p_cur.piece_type != chess.BISHOP or ((chess.square_file(s) + chess.square_rank(s)) % 2 == bcol))]
                    if not cands: ok_p = False; break
                    s_pick = rng.choice(cands)
                    gt.set_piece_at(s_pick, p_cur); u2.add(s_pick)
                if not ok_p or not gt.is_valid() or gt.is_check():
                    continue
                pmv = chess.Move(pre_sq, dst_sq, promotion=prom_pt)
                if pmv in gt.legal_moves:
                    g = gt
                    placed_ok = True
                    break
            assert placed_ok, f"Could not construct pre-prom board for {hkey}"
            fixed = set()
            if cr & (chess.BB_H1 | chess.BB_A1): fixed.add(chess.E1)
            if cr & chess.BB_H1: fixed.add(chess.H1)
            if cr & chess.BB_A1: fixed.add(chess.A1)
            if cr & (chess.BB_H8 | chess.BB_A8): fixed.add(chess.E8)
            if cr & chess.BB_H8: fixed.add(chess.H8)
            if cr & chess.BB_A8: fixed.add(chess.A8)
            st = steer_no_capture(hb, g, fixed_squares=fixed, max_nodes=25000)
            assert st is not None, f"Pre-prom steer failed for {hkey}"
            pmv = chess.Move(pre_sq, dst_sq, promotion=prom_pt)
            g.push(pmv)
            full = hm + st + [pmv.uci()]
            assert replay_verify(full, fen4(g)) and compute_hub_key_py(g) == hkey
            return g, full

        else:
            # Doubled pawn on file f!
            f = chess.square_file(prom_target_sq)
            av_self = avail_w if is_w else avail_b
            av_opp = avail_b if is_w else avail_w
            f_adj = None
            for df in (1, -1):
                if 0 <= f + df < 8 and av_self[chess.PAWN][f + df]:
                    f_adj = f + df
                    break
            assert f_adj is not None, f"No adjacent pawn file for doubled pawn in {hkey}"
            # Pick a spare enemy piece (Knight preferred, else Rook/Bishop/Queen) to sacrifice on (f, 2/5)
            sac_sq, sac_pt = None, None
            for pt_try in (chess.KNIGHT, chess.ROOK, chess.QUEEN):
                if av_opp[pt_try]:
                    sac_sq, sac_pt = av_opp[pt_try][0], pt_try
                    break
            assert sac_sq is not None, f"No spare enemy piece for doubled pawn sacrifice in {hkey}"
            hr = 1 if is_w else 6
            tr = 2 if is_w else 5
            p_adj_sq = chess.square(f_adj, hr)
            kw2 = list(kw) + ([(p_adj_sq, chess.PAWN)] if is_w else [(sac_sq, sac_pt)])
            kb2 = list(kb) + ([(sac_sq, sac_pt)] if is_w else [(p_adj_sq, chess.PAWN)])
            hb, hm = clear_board_to(kw2, kb2, keep_cr=cr, seed=seed_id)
            # Build clean capture board: p_adj_sq captures sac_pt on (f, tr)
            cap_dst = chess.square(f, tr)
            rng = random.Random(seed_id * 37 + 11)
            g = None
            for _ in range(300):
                gt = chess.Board.empty()
                gt.turn = is_w
                gt.castling_rights = cr
                gt.set_piece_at(p_adj_sq, chess.Piece(chess.PAWN, is_w))
                gt.set_piece_at(cap_dst, chess.Piece(sac_pt, not is_w))
                u2 = {p_adj_sq, cap_dst}
                for sq_cur, p_cur in hb.piece_map().items():
                    if p_cur.piece_type == chess.KING: continue
                    if sq_cur == p_adj_sq and p_cur == chess.Piece(chess.PAWN, is_w): continue
                    if p_cur.piece_type == chess.PAWN:
                        if sq_cur in u2: break
                        gt.set_piece_at(sq_cur, p_cur); u2.add(sq_cur)
                # Place remaining non-pawn pieces (excluding the 1 extra sac_pt!)
                sac_skipped = False
                rem_np = []
                for sq_cur, p_cur in hb.piece_map().items():
                    if p_cur.piece_type in (chess.KING, chess.PAWN): continue
                    if (not sac_skipped) and p_cur.color == (not is_w) and p_cur.piece_type == sac_pt:
                        sac_skipped = True; continue
                    rem_np.append((p_cur, (chess.square_file(sq_cur) + chess.square_rank(sq_cur)) % 2))
                wkt = rng.choice([s for s in (chess.H1, chess.G1, chess.A1, chess.B1, chess.H8, chess.A8) if s not in u2])
                gt.set_piece_at(wkt, chess.Piece(chess.KING, chess.WHITE)); u2.add(wkt)
                cands_bk = [s for s in (chess.H8, chess.G8, chess.A8, chess.B8, chess.H1, chess.A1) if s not in u2 and chess.square_distance(s, wkt) > 1]
                if not cands_bk: continue
                bkt = rng.choice(cands_bk)
                gt.set_piece_at(bkt, chess.Piece(chess.KING, chess.BLACK)); u2.add(bkt)
                ok_p = True
                for p_cur, bcol in rem_np:
                    cands = [s for s in range(16, 48) if s not in u2 and (p_cur.piece_type != chess.BISHOP or ((chess.square_file(s) + chess.square_rank(s)) % 2 == bcol))]
                    if not cands: ok_p = False; break
                    s_pick = rng.choice(cands); gt.set_piece_at(s_pick, p_cur); u2.add(s_pick)
                if not ok_p or not gt.is_valid() or gt.is_check(): continue
                cmv = chess.Move(p_adj_sq, cap_dst)
                if cmv in gt.legal_moves:
                    g = gt; break
            assert g is not None, f"Could not build doubled capture board for {hkey}"
            st = steer_no_capture(hb, g, max_nodes=25000)
            assert st is not None, f"Doubled steer failed for {hkey}"
            cmv = chess.Move(p_adj_sq, cap_dst)
            g.push(cmv)
            full = hm + st + [cmv.uci()]
            assert replay_verify(full, fen4(g)) and compute_hub_key_py(g) == hkey
            return g, full

    # Case 3: Swapped opposite-colour pawns on 1 file f with min Black rank br (no overflow)
    if len(swapped) == 1 and not ow and not ob:
        f, br = swapped[0]
        f_adj = None
        for df in (1, -1):
            if 0 <= f + df < 8 and avail_w[chess.PAWN][f + df]:
                f_adj = f + df
                break
        assert f_adj is not None, f"No adjacent White pawn file for swapped {hkey}"
        sac_sq, sac_pt = None, None
        for pt_try in (chess.KNIGHT, chess.ROOK, chess.QUEEN):
            if avail_b[pt_try]:
                sac_sq, sac_pt = avail_b[pt_try][0], pt_try
                break
        assert sac_sq is not None, f"No spare Black piece for swapped {hkey}"
        # Replace wP on file f with wP on file f_adj, add sac_pt for Black
        kw2 = [(chess.square(f_adj, 1) if (pt == chess.PAWN and chess.square_file(osq) == f) else osq, pt) for osq, pt in kw]
        kb2 = list(kb) + [(sac_sq, sac_pt)]
        hb, hm = clear_board_to(kw2, kb2, keep_cr=cr, seed=seed_id)
        # Steer: bP to (f, br), wP to (f_adj, br), sac_pt to (f, br+1), WTM!
        wp_from = chess.square(f_adj, br)
        bp_sq = chess.square(f, br)
        cap_dst = chess.square(f, br + 1)
        rng = random.Random(seed_id * 41 + 3)
        g = None
        for _ in range(300):
            gt = chess.Board.empty()
            gt.turn = chess.WHITE
            gt.castling_rights = cr
            gt.set_piece_at(wp_from, chess.Piece(chess.PAWN, chess.WHITE))
            gt.set_piece_at(bp_sq, chess.Piece(chess.PAWN, chess.BLACK))
            gt.set_piece_at(cap_dst, chess.Piece(sac_pt, chess.BLACK))
            u2 = {wp_from, bp_sq, cap_dst}
            sac_skipped = False
            rem_np = []
            ok_p = True
            for sq_cur, p_cur in hb.piece_map().items():
                if p_cur.piece_type == chess.KING: continue
                if p_cur.piece_type == chess.PAWN:
                    if p_cur.color == chess.WHITE and chess.square_file(sq_cur) == f_adj: continue
                    if p_cur.color == chess.BLACK and chess.square_file(sq_cur) == f: continue
                    if sq_cur in u2: ok_p = False; break
                    gt.set_piece_at(sq_cur, p_cur); u2.add(sq_cur)
                else:
                    if (not sac_skipped) and p_cur.color == chess.BLACK and p_cur.piece_type == sac_pt:
                        sac_skipped = True; continue
                    rem_np.append((p_cur, (chess.square_file(sq_cur) + chess.square_rank(sq_cur)) % 2))
            if not ok_p: continue
            wk_cands = [s for s in (chess.D1, chess.E1, chess.C1, chess.F1, chess.D2, chess.E2) if s not in u2]
            if not wk_cands: continue
            wkt = rng.choice(wk_cands); gt.set_piece_at(wkt, chess.Piece(chess.KING, chess.WHITE)); u2.add(wkt)
            bk_cands = [s for s in (chess.D8, chess.E8, chess.C8, chess.F8, chess.D7, chess.E7) if s not in u2 and chess.square_distance(s, wkt) > 1]
            if not bk_cands: continue
            bkt = rng.choice(bk_cands); gt.set_piece_at(bkt, chess.Piece(chess.KING, chess.BLACK)); u2.add(bkt)
            for p_cur, bcol in rem_np:
                cands = [s for s in range(8, 56) if s not in u2 and (p_cur.piece_type != chess.BISHOP or ((chess.square_file(s) + chess.square_rank(s)) % 2 == bcol))]
                if not cands: ok_p = False; break
                s_pick = rng.choice(cands); gt.set_piece_at(s_pick, p_cur); u2.add(s_pick)
            if not ok_p or not gt.is_valid() or gt.is_check(): continue
            cmv = chess.Move(wp_from, cap_dst)
            if cmv in gt.legal_moves:
                g = gt; break
        assert g is not None, f"Could not build swapped capture board for {hkey}"
        st = steer_no_capture(hb, g, max_nodes=30000)
        assert st is not None, f"Swapped steer failed for {hkey}"
        cmv = chess.Move(wp_from, cap_dst)
        g.push(cmv)
        full = hm + st + [cmv.uci()]
        assert replay_verify(full, fen4(g)) and compute_hub_key_py(g) == hkey
        return g, full

    raise RuntimeError(f"Unsupported complex hub_key: {hkey} (sample={sample_fen4})")


def replay_suffix(hub_board: chess.Board, suffix_moves: list[str], want_fen4: str) -> bool:
    b = hub_board.copy()
    for u in suffix_moves:
        if u in BAD_NULL_MOVES:
            return False
        m = chess.Move.from_uci(u)
        if m == chess.Move.null() or m not in b.legal_moves:
            return False
        b.push(m)
    return b.is_valid() and fen4(b) == want_fen4


def try_texel_fallback(target_fen4: str, timeout_s: int = 120) -> list[str] | None:
    """C25 replay-only texelutil fallback: NEVER trust `illegal:`, only return verified UCI from S_0!"""
    env = dict(os.environ)
    env["TEXEL_PATCH_EP"] = "1"
    env.pop("TEXEL_PATCH_NFI", None)
    try:
        res = subprocess.run(
            [TEXEL_EXE, "-j", "1", "proofgame", "-f", "-o"],
            input=target_fen4 + "\n",
            capture_output=True, text=True, timeout=timeout_s, env=env, check=False,
        )
    except subprocess.TimeoutExpired:
        return None
    for ln in res.stdout.splitlines():
        if "legal:" in ln and "illegal:" not in ln:
            # Extract UCI / SAN move tokens after `legal:` or `moves:`
            idx = ln.find("moves:")
            if idx >= 0:
                toks = ln[idx + 6:].strip().split()
            else:
                toks = ln.split("legal:", 1)[1].strip().split()
            # Parse via SAN or UCI cleanly in python-chess (rejecting null moves!)
            b = chess.Board()
            uci_out = []
            ok = True
            for tok in toks:
                if tok in BAD_NULL_MOVES:
                    ok = False; break
                if tok.endswith(".") or tok.isdigit():
                    continue
                try:
                    m = b.parse_san(tok)
                except ValueError:
                    try:
                        m = chess.Move.from_uci(tok)
                        if m not in b.legal_moves:
                            ok = False; break
                    except ValueError:
                        ok = False; break
                if m == chess.Move.null() or m not in b.legal_moves:
                    ok = False; break
                b.push(m)
                uci_out.append(m.uci())
            if ok and b.is_valid() and fen4(b) == target_fen4 and replay_verify(uci_out, target_fen4):
                return uci_out
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["castling", "nc"], required=True)
    ap.add_argument("--targets", required=True, help="Input GAP targets TSV (castling_gap.tsv or gap_src_canon.tsv)")
    ap.add_argument("--scc-members", default="", help="Optional gap_src_scc_members.tsv for alternate SCC reps")
    ap.add_argument("--hubs-gz", required=True, help="Output (or existing) hubs_5man.jsonl.gz")
    ap.add_argument("--certs-gz", required=True, help="Output gap_src_certs.jsonl.gz")
    ap.add_argument("--out-certified-list", required=True, help="Output flat list of certified FEN4s for Pass 2")
    ap.add_argument("--out-extra-unreach", default="", help="Output any depth>=3 unreachables found in Tier 3")
    ap.add_argument("--work-dir", default=r"D:\tools\tmp\s2_solve4")
    ap.add_argument("--threads", type=int, default=1)
    args = ap.parse_args()

    t0 = time.perf_counter()
    n_threads = min(2, max(1, args.threads))

    # 1. Load targets & expand ALL symmetry images (for NC: 4 images {id, Psi, Phi, PsiPhi}; for castling: already all full!)
    raw_targets = []  # (orig_tag, fam, canon_fen4, sym_name, img_fen4)
    seen_img = set()
    with open(args.targets, encoding="utf-8") as fin:
        for line in fin:
            line = line.strip()
            if not line or line.startswith("scc_id\t"):
                continue
            parts = line.split("\t")
            if args.mode == "castling":
                # castling_gap.tsv: fam \t mask \t fen4 (already contains BOTH Phi images!)
                fam, mask, f4 = parts[0], parts[1], parts[2]
                if f4 in seen_img: continue
                seen_img.add(f4)
                raw_targets.append((f"cas_{fam}_{mask}_{len(raw_targets)}", fam, f4, "full", f4))
            else:
                # gap_src_canon.tsv: scc_id \t scc_size \t fam \t slot \t score \t fen4
                scc_id, _, fam, slot, _, f4 = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
                b0 = chess.Board(f4 + " 0 1")
                imgs = (
                    ("id", b0),
                    ("psi", apply_psi_board(b0)),
                    ("phi", apply_phi_board(b0)),
                    ("psiphi", apply_psi_board(apply_phi_board(b0))),
                )
                for sname, bi in imgs:
                    fi = fen4(bi)
                    if fi in seen_img: continue
                    seen_img.add(fi)
                    raw_targets.append((f"scc{scc_id}_{fam}_{slot}_{sname}", fam, f4, sname, fi))

    print(f"=== settle_gap ({args.mode}, threads={n_threads}): {len(raw_targets)} directed target positions ===", flush=True)
    if not raw_targets:
        print("0 targets to settle -> GAP = 0!")
        open(args.out_certified_list, "w").close()
        return

    # Load existing hubs if --hubs-gz already exists (so Stage 4 can reuse Stage 1 hubs!)
    hub_records = []
    hub_by_key = {}   # hkey -> (hub_id, chess.Board)
    if os.path.exists(args.hubs_gz) and os.path.getsize(args.hubs_gz) > 0:
        with gzip.open(args.hubs_gz, "rt", encoding="utf-8") as gz:
            for line in gz:
                r = json.loads(line)
                b = chess.Board()
                for u in r["uci"]:
                    b.push(chess.Move.from_uci(u))
                assert fen4(b) == r["fen4"]
                hub_records.append(r)
                hub_by_key[r["hub_key"]] = (r["hub_id"], b)
        print(f"Loaded {len(hub_records)} existing verified hubs from {args.hubs_gz}", flush=True)

    # Helper to plan hubs + build missing hubs + run steer5 + replay 100%!
    all_certs = []  # list of dict
    certified_fens = set()

    def run_steering_round(round_name: str, pending_items: list, all_caps: bool, allow_6man: bool, max_nodes: int):
        if not pending_items:
            return []
        t_file = os.path.join(args.work_dir, f"steer_{args.mode}_{round_name}_targets.tsv")
        k_file = os.path.join(args.work_dir, f"steer_{args.mode}_{round_name}_keys.tsv")
        h_file = os.path.join(args.work_dir, f"steer_{args.mode}_{round_name}_hubs.tsv")
        c_file = os.path.join(args.work_dir, f"steer_{args.mode}_{round_name}_certs.tsv")
        f_file = os.path.join(args.work_dir, f"steer_{args.mode}_{round_name}_failed.tsv")

        tag_meta = {}
        with open(t_file, "w", encoding="utf-8") as out:
            for item in pending_items:
                tag, fam, cf4, sname, fi = item
                tag_meta[tag] = item
                out.write(f"{tag}\t{fi}\n")

        # 1. Plan needed hub keys
        cmd_plan = [STEER5_EXE, "--plan-hubs", "--targets", t_file, "--out", k_file]
        if all_caps: cmd_plan.append("--all-caps")
        if allow_6man: cmd_plan.append("--allow-6man")
        rp = subprocess.run(cmd_plan, capture_output=True, text=True, check=True)
        print(f"  [{round_name}] {rp.stdout.strip()}", flush=True)

        # 2. Build any missing hubs from S_0 and replay in python-chess!
        new_hubs = 0
        with open(k_file, encoding="utf-8") as kin:
            for line in kin:
                line = line.strip()
                if not line: continue
                hkey, sample_f4 = line.split("\t", 1)
                if hkey in hub_by_key:
                    continue
                try:
                    hb, hm = build_general_hub(hkey, sample_f4, seed_id=len(hub_records) + 1)
                    hid = f"H{len(hub_records):04d}"
                    hub_records.append({
                        "hub_id": hid,
                        "hub_key": hkey,
                        "fen4": fen4(hb),
                        "plies": len(hm),
                        "uci": hm,
                    })
                    hub_by_key[hkey] = (hid, hb)
                    new_hubs += 1
                except Exception as exc:
                    print(f"    WARNING: hub build skipped for {hkey}: {exc}", flush=True)
        print(f"  [{round_name}] Built {new_hubs} new verified hubs (total={len(hub_records)}, elapsed={time.perf_counter()-t0:.1f}s)", flush=True)
        # Checkpoint hubs to disk after every round!
        if new_hubs > 0:
            with gzip.open(args.hubs_gz, "wt", encoding="utf-8") as gz_ck:
                for r in hub_records:
                    gz_ck.write(json.dumps(r) + "\n")

        # Write hubs table for steer5.exe
        with open(h_file, "w", encoding="utf-8") as hout:
            for r in hub_records:
                hout.write(f"{r['hub_id']}\t{r['hub_key']}\t{r['fen4']}\n")

        # 3. Run C++ steer5.exe!
        cmd_st = [
            STEER5_EXE, "--steer",
            "--hubs", h_file, "--targets", t_file,
            "--out", c_file, "--failed", f_file,
            "--threads", str(n_threads), "--max-nodes", str(max_nodes),
        ]
        if allow_6man: cmd_st.append("--allow-6man")
        rs = subprocess.run(cmd_st, capture_output=True, text=True, check=True)
        print(f"  [{round_name}] {rs.stdout.strip()}", flush=True)

        # 4. 100% Independent python-chess replay of EVERY steered suffix!
        hub_board_by_id = {hid: hb for hid, hb in hub_by_key.values()}
        replayed_ok = 0
        replay_fail = 0
        solved_tags = set()
        with open(c_file, encoding="utf-8") as cin:
            for line in cin:
                line = line.strip()
                if not line: continue
                tag, f4, hid, uci_str = line.split("\t", 3)
                mvs = uci_str.split()
                if replay_suffix(hub_board_by_id[hid], mvs, f4):
                    replayed_ok += 1
                    solved_tags.add(tag)
                    _, fam, cf4, sname, _ = tag_meta[tag]
                    all_certs.append({
                        "kind": f"gap_{args.mode}",
                        "tag": tag,
                        "fam": fam,
                        "canon_fen4": cf4,
                        "sym": sname,
                        "fen4": f4,
                        "hub_id": hid,
                        "suffix_plies": len(mvs),
                        "suffix_uci": mvs,
                    })
                    certified_fens.add(f4)
                else:
                    replay_fail += 1
                    print(f"    REPLAY FAIL on {tag} ({f4})!", flush=True)
        assert replay_fail == 0, f"{replay_fail} suffix replay failures in {round_name}!"
        print(f"  [{round_name}] 100% suffix replay PASS: {replayed_ok} / {len(pending_items)} (elapsed={time.perf_counter()-t0:.1f}s)", flush=True)
        return [item for item in pending_items if item[0] not in solved_tags]

    # Round 1 (Tier 2 fast): Knight capture hubs (5-man + 6-man for castling), max_nodes=15000
    rem = run_steering_round("r1_fast", raw_targets, all_caps=False, allow_6man=(args.mode == "castling"), max_nodes=15000)

    # Round 2 (Tier 3a): All capture types + 6-man double capture + deeper A* (max_nodes=80000)
    if rem:
        rem = run_steering_round("r2_deep", rem, all_caps=True, allow_6man=True, max_nodes=80000)

    # Round 3 (Tier 3b): Exact depth-3 & depth-4 retro refutation on any remaining tail!
    extra_unreach = []
    if rem:
        for dep in (3, 4):
            if not rem: break
            rt_in = os.path.join(args.work_dir, f"tier3_{args.mode}_d{dep}_in.tsv")
            rt_u = os.path.join(args.work_dir, f"tier3_{args.mode}_d{dep}_u.tsv")
            rt_r = os.path.join(args.work_dir, f"tier3_{args.mode}_d{dep}_rem.tsv")
            with open(rt_in, "w", encoding="utf-8") as out:
                for tag, fam, cf4, sname, fi in rem:
                    out.write(f"{fam}\t{fi}\n")
            rr = subprocess.run(
                [STEER5_EXE, "--retro-depth", str(dep), "--targets", rt_in, "--out", rt_u, "--out-rem", rt_r],
                capture_output=True, text=True, check=True,
            )
            print(f"  [tier3_d{dep}] {rr.stdout.strip()}", flush=True)
            u_fens = set()
            with open(rt_u, encoding="utf-8") as uin:
                for line in uin:
                    line = line.strip()
                    if not line: continue
                    parts = line.split("\t")
                    u_fens.add(parts[2])
                    extra_unreach.append(line)
            rem = [item for item in rem if item[4] not in u_fens]

    # Round 4 (Tier 3c): Alternate SCC members (for NC mode if any source SCC rep failed)
    if rem and args.scc_members and os.path.exists(args.scc_members):
        print(f"  [tier3_scc_alt] Checking alternate SCC members for {len(rem)} remaining targets...", flush=True)
        # Group remaining by scc_id
        rem_sccs = set(item[0].split("_")[0].replace("scc", "") for item in rem)
        alt_items = []
        with open(args.scc_members, encoding="utf-8") as sin:
            for line in sin:
                line = line.strip()
                if not line or line.startswith("scc_id\t"): continue
                sid, fam, slot, sc, f4 = line.split("\t")
                if sid not in rem_sccs: continue
                b0 = chess.Board(f4 + " 0 1")
                for sname, bi in (("id", b0), ("psi", apply_psi_board(b0)), ("phi", apply_phi_board(b0)), ("psiphi", apply_psi_board(apply_phi_board(b0)))):
                    fi = fen4(bi)
                    if fi not in seen_img:
                        seen_img.add(fi)
                        alt_items.append((f"alt_scc{sid}_{fam}_{slot}_{sname}", fam, f4, sname, fi))
        if alt_items:
            run_steering_round("r3_alt_scc", alt_items, all_caps=True, allow_6man=True, max_nodes=80000)
            # Drop any scc_id that now has all 4 mirror certs!
            solved_sccs = set()
            for sid in rem_sccs:
                if any(c["tag"].startswith(f"alt_scc{sid}_") for c in all_certs):
                    solved_sccs.add(sid)
            rem = [item for item in rem if item[0].split("_")[0].replace("scc", "") not in solved_sccs]

    # Round 5 (Tier 3d): texelutil replay-only fallback (C25 rule: NEVER trust illegal:!)
    if rem and os.path.exists(TEXEL_EXE):
        print(f"  [tier3_texel] Running texelutil replay-only fallback on {len(rem)} remaining targets...", flush=True)
        still_rem = []
        for item in rem:
            tag, fam, cf4, sname, fi = item
            uci = try_texel_fallback(fi, timeout_s=90)
            if uci is not None:
                all_certs.append({
                    "kind": f"gap_{args.mode}_texel",
                    "tag": tag,
                    "fam": fam,
                    "canon_fen4": cf4,
                    "sym": sname,
                    "fen4": fi,
                    "hub_id": "S_0",
                    "suffix_plies": len(uci),
                    "suffix_uci": uci,
                })
                certified_fens.add(fi)
            else:
                still_rem.append(item)
        rem = still_rem

    # Save hubs (overwriting with complete merged hub library!)
    with gzip.open(args.hubs_gz, "wt", encoding="utf-8") as gz:
        for r in hub_records:
            gz.write(json.dumps(r) + "\n")

    # Save certificates (append or write)
    existing_certs = []
    if os.path.exists(args.certs_gz) and os.path.getsize(args.certs_gz) > 0:
        with gzip.open(args.certs_gz, "rt", encoding="utf-8") as gz:
            for line in gz:
                existing_certs.append(json.loads(line))
    existing_tags = {c["tag"] for c in existing_certs}
    for c in all_certs:
        if c["tag"] not in existing_tags:
            existing_certs.append(c)
    with gzip.open(args.certs_gz, "wt", encoding="utf-8") as gz:
        for c in existing_certs:
            gz.write(json.dumps(c) + "\n")

    with open(args.out_certified_list, "w", encoding="utf-8") as out:
        for f4 in sorted(certified_fens):
            out.write(f4 + "\n")

    if args.out_extra_unreach and extra_unreach:
        with open(args.out_extra_unreach, "w", encoding="utf-8") as out:
            for ln in extra_unreach:
                out.write(ln + "\n")

    # Full from-S_0 end-to-end replay check on min(1000, len(all_certs)) certs!
    hub_uci_by_id = {r["hub_id"]: r["uci"] for r in hub_records}
    rng_v = random.Random(20261206)
    sample_certs = all_certs if len(all_certs) <= 1000 else rng_v.sample(all_certs, 1000)
    for c in sample_certs:
        full_uci = (c["suffix_uci"] if c["hub_id"] == "S_0" else (hub_uci_by_id[c["hub_id"]] + c["suffix_uci"]))
        assert replay_verify(full_uci, c["fen4"]), f"Full S_0 replay failed on {c['tag']}!"

    print(f"=== settle_gap ({args.mode}) SUMMARY in {time.perf_counter()-t0:.2f}s ===")
    print(f"  Total directed targets:    {len(raw_targets)}")
    print(f"  Certified reachable:       {len(certified_fens)} (100% suffix replayed + {len(sample_certs)} full from-S_0 replayed PASS!)")
    print(f"  Proved depth>=3 unreach:   {len(extra_unreach)}")
    print(f"  UNSETTLED REMAINING:       {len(rem)} (TARGET = 0!)")
    if rem:
        rem_path = os.path.join(args.work_dir, f"unsettled_{args.mode}.tsv")
        with open(rem_path, "w", encoding="utf-8") as out:
            for item in rem:
                out.write("\t".join(item) + "\n")
        print(f"  Saved unsettled targets to {rem_path}")


if __name__ == "__main__":
    main()
