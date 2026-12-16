#!/usr/bin/env python3
"""verify_cert.py -- Experiment 039: Independent Clean-Room Certificate Verifier.

Pure-Python + python-chess verifier (ZERO code shared with cert_engine.cpp).
Reads a `cert039-v1` JSON file produced by `certify.py` and independently re-verifies
EVERY `"verdict": "ILLEGAL"` certificate from first principles under DECISIONS.md D1:
  - STATIC_D1                  : independently re-checks the exact D1/N1/N2 rule in python-chess.
  - FORCED_SEALED_PROM_ROUTING : independently re-checks BLOCKED, forced straight sealed promotion,
                                 and every move-neighbor of the trapped pre-promotion piece.
  - RETRO_1PLY                 : independently generates ALL C9-safe legal 1-ply predecessors
                                 (verified by forward push in python-chess + D1 strict EP + C9 2-ply check)
                                 and recursively verifies every predecessor's sub-certificate.
  - KERNEL_EXHAUSTION          : independently re-enumerates ALL valid ProofKernels in pure Python
                                 (with zero C12 tie bug), confirms stats.aborted == False, confirms
                                 0 surviving kernels using its own clean-room Rank-CSP + Space-Time DAG +
                                 Cage BFS + Max-Flow checker, AND validates every witness in refuted_classes.

Exits 0 iff ALL ILLEGAL certificates pass independent verification (strictly rejecting tampered,
incomplete, or aborted certificates with exit code 1).

Usage:
    python -I verify_cert.py --certs <certs.json> [--out <verify_report.txt>] [--strict-all-illegal]
"""

import argparse
import collections
import json
import sys
import time
from pathlib import Path

import chess

WHITE, BLACK = 0, 1
PT_Q, PT_R, PT_DB, PT_LB, PT_N, PT_P, PT_K, PT_NONE = range(8)
PT_NAMES = ["Q", "R", "DB", "LB", "N", "P", "K", "-"]
PT_BY_NAME = {n: i for i, n in enumerate(PT_NAMES)}

DN = ((2, 1), (1, 2), (-1, 2), (-2, 1), (-2, -1), (-1, -2), (1, -2), (2, -1))
DBQ = ((1, 1), (-1, 1), (-1, -1), (1, -1))
DRQ = ((1, 0), (0, 1), (-1, 0), (0, -1))
DKQ = DRQ + DBQ


def is_light(sq: int) -> bool:
    return ((chess.square_file(sq) + chess.square_rank(sq)) & 1) == 1


def is_dark(sq: int) -> bool:
    return not is_light(sq)


def move_neighbors(pt: int, sq: int):
    x, y = chess.square_file(sq), chess.square_rank(sq)
    if pt == PT_N:
        dirs = DN
    elif pt in (PT_DB, PT_LB):
        dirs = DBQ
    elif pt == PT_R:
        dirs = DRQ
    elif pt in (PT_Q, PT_K):
        dirs = DKQ
    else:
        return []
    out = []
    for dx, dy in dirs:
        nx, ny = x + dx, y + dy
        if 0 <= nx < 8 and 0 <= ny < 8:
            out.append(chess.square(nx, ny))
    return out


def piece_to_pt(piece: chess.Piece, sq: int) -> int:
    t = piece.piece_type
    if t == chess.QUEEN:
        return PT_Q
    if t == chess.ROOK:
        return PT_R
    if t == chess.BISHOP:
        return PT_LB if is_light(sq) else PT_DB
    if t == chess.KNIGHT:
        return PT_N
    if t == chess.PAWN:
        return PT_P
    if t == chess.KING:
        return PT_K
    return PT_NONE


def is_orig_square(color: int, pt: int, sq: int) -> bool:
    if color == WHITE:
        tbl = {
            PT_K: (chess.E1,),
            PT_Q: (chess.D1,),
            PT_R: (chess.A1, chess.H1),
            PT_DB: (chess.C1,),
            PT_LB: (chess.F1,),
            PT_N: (chess.B1, chess.G1),
        }
    else:
        tbl = {
            PT_K: (chess.E8,),
            PT_Q: (chess.D8,),
            PT_R: (chess.A8, chess.H8),
            PT_LB: (chess.C8,),
            PT_DB: (chess.F8,),
            PT_N: (chess.B8, chess.G8),
        }
    return sq in tbl.get(pt, ())


def parse_fen4(fen4: str) -> chess.Board:
    toks = fen4.strip().split()
    if len(toks) != 4:
        raise ValueError(f"Expected 4-field FEN, got {fen4!r}")
    b = chess.Board(None)
    b.set_board_fen(toks[0])
    if toks[1] == "w":
        b.turn = chess.WHITE
    elif toks[1] == "b":
        b.turn = chess.BLACK
    else:
        raise ValueError(f"Bad side to move: {toks[1]!r}")
    b.set_castling_fen(toks[2])
    if toks[3] == "-":
        b.ep_square = None
    else:
        b.ep_square = chess.parse_square(toks[3])
    b.halfmove_clock = 0
    b.fullmove_number = 1
    return b


def board_fen4(b: chess.Board) -> str:
    return " ".join(b.fen(en_passant="fen").split()[:4])


def is_start_pos(b: chess.Board) -> bool:
    return (
        b.turn == chess.WHITE
        and b.castling_xfen() == "KQkq"
        and b.ep_square is None
        and b.board_fen() == chess.STARTING_BOARD_FEN
    )


def analyze_board(b: chess.Board) -> dict:
    """Independently compute BLOCKED, material, dead trapped bishops, goal columns."""
    cnt = [[0] * 7, [0] * 7]
    for sq, p in b.piece_map().items():
        c = WHITE if p.color == chess.WHITE else BLACK
        cnt[c][piece_to_pt(p, sq)] += 1
    tot = [sum(cnt[0]), sum(cnt[1])]
    miss = [16 - tot[0], 16 - tot[1]]

    blocked = set()
    unmoved = [[False] * 8, [False] * 8]
    for f in range(8):
        pw = b.piece_at(chess.square(f, 1))
        if pw and pw.color == chess.WHITE and pw.piece_type == chess.PAWN:
            blocked.add(chess.square(f, 1))
            unmoved[WHITE][f] = True
        pb = b.piece_at(chess.square(f, 6))
        if pb and pb.color == chess.BLACK and pb.piece_type == chess.PAWN:
            blocked.add(chess.square(f, 6))
            unmoved[BLACK][f] = True

    min_rooks = [0, 0]
    cx = b.castling_xfen()
    if "K" in cx:
        blocked.update((chess.E1, chess.H1)); min_rooks[WHITE] += 1
    if "Q" in cx:
        blocked.update((chess.E1, chess.A1)); min_rooks[WHITE] += 1
    if "k" in cx:
        blocked.update((chess.E8, chess.H8)); min_rooks[BLACK] += 1
    if "q" in cx:
        blocked.update((chess.E8, chess.A8)); min_rooks[BLACK] += 1

    dead_trap = [[False, False], [False, False]]  # [color][0=DB, 1=LB]
    dead_cnt = [0, 0]
    for c, bcol, sq, f1, f2 in (
        (WHITE, 0, chess.C1, 1, 3),
        (WHITE, 1, chess.F1, 4, 6),
        (BLACK, 1, chess.C8, 1, 3),
        (BLACK, 0, chess.F8, 4, 6),
    ):
        if unmoved[c][f1] and unmoved[c][f2]:
            p = b.piece_at(sq)
            if p and (WHITE if p.color == chess.WHITE else BLACK) == c and p.piece_type == chess.BISHOP:
                blocked.add(sq)
            else:
                dead_trap[c][bcol] = True
                dead_cnt[c] += 1

    max_caps_pawn = [miss[0] - dead_cnt[0], miss[1] - dead_cnt[1]]

    sealed_prom = [[False] * 8, [False] * 8]
    req_sealed = [[0, 0], [0, 0]]
    for f in range(8):
        sealed_prom[WHITE][f] = (f == 0 or unmoved[BLACK][f - 1]) and (f == 7 or unmoved[BLACK][f + 1])
        sealed_prom[BLACK][f] = (f == 0 or unmoved[WHITE][f - 1]) and (f == 7 or unmoved[WHITE][f + 1])
        pw = b.piece_at(chess.square(f, 7))
        if sealed_prom[WHITE][f] and pw and pw.color == chess.WHITE and pw.piece_type == chess.BISHOP:
            req_sealed[WHITE][1 if is_light(chess.square(f, 7)) else 0] += 1
        pb = b.piece_at(chess.square(f, 0))
        if sealed_prom[BLACK][f] and pb and pb.color == chess.BLACK and pb.piece_type == chess.BISHOP:
            req_sealed[BLACK][1 if is_light(chess.square(f, 0)) else 0] += 1

    min_prom_b = [[0, 0], [0, 0]]
    min_prom_other = [0, 0]
    min_prom_tot = [0, 0]
    px = [0, 0]
    for c in (WHITE, BLACK):
        o_db = 0 if dead_trap[c][0] else 1
        o_lb = 0 if dead_trap[c][1] else 1
        min_prom_b[c][0] = max(req_sealed[c][0], max(0, cnt[c][PT_DB] - o_db))
        min_prom_b[c][1] = max(req_sealed[c][1], max(0, cnt[c][PT_LB] - o_lb))
        min_prom_other[c] = max(0, cnt[c][PT_Q] - 1) + max(0, cnt[c][PT_R] - 2) + max(0, cnt[c][PT_N] - 2)
        min_prom_tot[c] = min_prom_b[c][0] + min_prom_b[c][1] + min_prom_other[c]
        px[c] = 8 - cnt[c][PT_P] - min_prom_tot[c]

    g_cols = []
    g_has_opp = []
    n_opp = 0
    for f in range(8):
        col = []
        for y in range(1, 7):
            p = b.piece_at(chess.square(f, y))
            if p and p.piece_type == chess.PAWN:
                col.append((WHITE if p.color == chess.WHITE else BLACK, y))
        g_cols.append(col)
        opp = any(col[i][0] == WHITE and col[i + 1][0] == BLACK for i in range(len(col) - 1))
        g_has_opp.append(opp)
        if opp:
            n_opp += 1

    return {
        "cnt": cnt, "tot": tot, "miss": miss, "caps": miss[0] + miss[1],
        "blocked": blocked, "unmoved": unmoved, "min_rooks": min_rooks,
        "dead_trap": dead_trap, "dead_cnt": dead_cnt, "max_caps_pawn": max_caps_pawn,
        "sealed_prom": sealed_prom, "req_sealed": req_sealed,
        "min_prom_b": min_prom_b, "min_prom_other": min_prom_other, "min_prom_tot": min_prom_tot,
        "px": px, "g_cols": g_cols, "g_has_opp": g_has_opp, "n_opp": n_opp,
    }


def check_static_d1_independent(b: chess.Board, info: dict) -> str | None:
    """Return rule_id if statically D1/N1/N2 illegal, else None."""
    if info["cnt"][WHITE][PT_K] != 1 or info["cnt"][BLACK][PT_K] != 1:
        return "D1_KING_COUNT"
    for f in range(8):
        for y in (0, 7):
            p = b.piece_at(chess.square(f, y))
            if p and p.piece_type == chess.PAWN:
                return "D1_PAWN_BACK_RANK"
    cx = b.castling_xfen()
    if "K" in cx and (b.piece_at(chess.E1) != chess.Piece(chess.KING, True) or b.piece_at(chess.H1) != chess.Piece(chess.ROOK, True)):
        return "D1_CASTLE_PIECE"
    if "Q" in cx and (b.piece_at(chess.E1) != chess.Piece(chess.KING, True) or b.piece_at(chess.A1) != chess.Piece(chess.ROOK, True)):
        return "D1_CASTLE_PIECE"
    if "k" in cx and (b.piece_at(chess.E8) != chess.Piece(chess.KING, False) or b.piece_at(chess.H8) != chess.Piece(chess.ROOK, False)):
        return "D1_CASTLE_PIECE"
    if "q" in cx and (b.piece_at(chess.E8) != chess.Piece(chess.KING, False) or b.piece_at(chess.A8) != chess.Piece(chess.ROOK, False)):
        return "D1_CASTLE_PIECE"
    wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
    if chess.square_distance(wk, bk) <= 1:
        return "D1_ADJACENT_KINGS"
    kntm = bk if b.turn == chess.WHITE else wk
    ktm = wk if b.turn == chess.WHITE else bk
    if b.is_attacked_by(b.turn, kntm):
        return "D1_NTM_IN_CHECK"
    if len(b.attackers(not b.turn, ktm)) >= 3:
        return "D1_TRIPLE_CHECK"
    if b.ep_square is not None:
        ep = b.ep_square
        ey = chess.square_rank(ep)
        ex = chess.square_file(ep)
        if b.turn == chess.WHITE:
            if ey != 5 or b.piece_at(ep) is not None or b.piece_at(chess.square(ex, 6)) is not None or b.piece_at(chess.square(ex, 4)) != chess.Piece(chess.PAWN, False):
                return "D1_ILLEGAL_EP"
        else:
            if ey != 2 or b.piece_at(ep) is not None or b.piece_at(chess.square(ex, 1)) is not None or b.piece_at(chess.square(ex, 3)) != chess.Piece(chess.PAWN, True):
                return "D1_ILLEGAL_EP"
        if not b.has_legal_en_passant():
            return "D1_ILLEGAL_EP"
    if any(t > 16 for t in info["tot"]) or any(x < 0 for x in info["px"]) or any(x < 0 for x in info["max_caps_pawn"]):
        return "N1_MATERIAL_BUDGET"
    for f in range(8):
        if f not in (2, 5):
            if info["sealed_prom"][BLACK][f] and b.piece_at(chess.square(f, 0)) == chess.Piece(chess.BISHOP, True):
                return "N1_SEALED_HOME_BISHOP"
            if info["sealed_prom"][WHITE][f] and b.piece_at(chess.square(f, 7)) == chess.Piece(chess.BISHOP, False):
                return "N1_SEALED_HOME_BISHOP"
    max_ev = (
        min(info["px"][0], info["max_caps_pawn"][0])
        + min(info["px"][1], info["max_caps_pawn"][1])
        + info["max_caps_pawn"][0]
        + info["max_caps_pawn"][1]
    )
    if 8 - info["n_opp"] > max_ev:
        return "N1_OPPOSING_EVENT_BOUND"

    # N2 check
    INF = 100
    for c in (WHITE, BLACK):
        max_c = info["max_caps_pawn"][1 - c]
        dist = [[[INF] * 8 for _ in range(8)] for _ in range(8)]
        for s in range(8):
            if c == WHITE:
                dist[s][1][s] = 0
                for y in range(2, 8):
                    for x in range(8):
                        if chess.square(x, y) in info["blocked"]:
                            continue
                        best = dist[s][y - 1][x]
                        if x > 0: best = min(best, dist[s][y - 1][x - 1] + 1)
                        if x < 7: best = min(best, dist[s][y - 1][x + 1] + 1)
                        dist[s][y][x] = best
            else:
                dist[s][6][s] = 0
                for y in range(5, -1, -1):
                    for x in range(8):
                        if chess.square(x, y) in info["blocked"]:
                            continue
                        best = dist[s][y + 1][x]
                        if x > 0: best = min(best, dist[s][y + 1][x - 1] + 1)
                        if x < 7: best = min(best, dist[s][y + 1][x + 1] + 1)
                        dist[s][y][x] = best
        prom_y = 7 if c == WHITE else 0
        start_y = 1 if c == WHITE else 6
        ch_col = chess.WHITE if c == WHITE else chess.BLACK
        items = []
        for sq in b.pieces(chess.PAWN, ch_col):
            x, y = chess.square_file(sq), chess.square_rank(sq)
            items.append([0 if s == x else INF for s in range(8)] if y == start_y else [dist[s][y][x] for s in range(8)])
        for f in range(8):
            psq = chess.square(f, prom_y)
            if info["sealed_prom"][c][f] and b.piece_at(psq) == chess.Piece(chess.BISHOP, ch_col):
                items.append([dist[s][prom_y][f] for s in range(8)])
        cost_lb = [INF] * 8; cost_db = [INF] * 8; cost_any = [INF] * 8
        for s in range(8):
            for f in range(8):
                psq = chess.square(f, prom_y)
                if psq in info["blocked"]:
                    continue
                v = dist[s][prom_y][f]
                if v < cost_any[s]: cost_any[s] = v
                if not info["sealed_prom"][c][f]:
                    if is_light(psq):
                        if v < cost_lb[s]: cost_lb[s] = v
                    else:
                        if v < cost_db[s]: cost_db[s] = v
        for _ in range(info["min_prom_b"][c][0] - info["req_sealed"][c][0]):
            items.append(cost_db)
        for _ in range(info["min_prom_b"][c][1] - info["req_sealed"][c][1]):
            items.append(cost_lb)
        for _ in range(info["min_prom_other"][c]):
            items.append(cost_any)
        dp = [INF] * 256
        dp[0] = 0
        for row in items:
            ndp = [INF] * 256
            for mask in range(256):
                cur = dp[mask]
                if cur > max_c:
                    continue
                for s in range(8):
                    if not (mask & (1 << s)):
                        nv = cur + row[s]
                        if nv < ndp[mask | (1 << s)]:
                            ndp[mask | (1 << s)] = nv
            dp = ndp
        if min(dp) > max_c:
            return "N2_PAWN_PROM_ASSIGN"
    return None


def verify_layer1_cert(b: chess.Board, info: dict, cert: dict) -> tuple[bool, str]:
    sp = cert["sealed_prom"]
    tp = cert["trapped_piece"]
    psq = chess.parse_square(sp["square"])
    pre_sq = chess.parse_square(sp["pre_square"])
    c = WHITE if sp["color"] == "W" else BLACK
    prom_y = 7 if c == WHITE else 0
    pre_y = 6 if c == WHITE else 1
    step_y = 5 if c == WHITE else 2
    ch_col = chess.WHITE if c == WHITE else chess.BLACK

    if chess.square_rank(psq) != prom_y or chess.square_file(psq) != chess.square_file(pre_sq) or chess.square_rank(pre_sq) != pre_y:
        return False, "Invalid sealed_prom geometry"
    f = chess.square_file(psq)
    if not info["sealed_prom"][c][f] or b.piece_at(psq) != chess.Piece(chess.BISHOP, ch_col):
        return False, f"Square {sp['square']} is not a sealed promoted bishop"
    xp = b.piece_at(pre_sq)
    if xp is None or xp.piece_type == chess.PAWN:
        return False, f"No non-pawn piece on {sp['pre_square']}"
    x_pt = piece_to_pt(xp, pre_sq)
    if PT_NAMES[x_pt] != tp["piece"] or ("W" if xp.color else "B") != tp["color"]:
        return False, "trapped_piece mismatch"

    opp = 1 - c
    opp_col = not ch_col
    for v in move_neighbors(x_pt, pre_sq):
        if v in info["blocked"] or v == psq:
            continue
        vp = b.piece_at(v)
        if chess.square_rank(v) == step_y and vp == chess.Piece(chess.PAWN, opp_col):
            vx = chess.square_file(v)
            preds = [chess.square(ux, pre_y) for ux in (vx - 1, vx, vx + 1) if 0 <= ux < 8 and not info["unmoved"][opp][ux]]
            if preds == [pre_sq]:
                continue
        return False, f"Neighbor {chess.square_name(v)} of {sp['pre_square']} is NOT provably sealed after promotion"
    return True, f"Layer 1 verified: sealed {sp['color']}B@{sp['square']} traps {tp['color']}{tp['piece']}@{sp['pre_square']}"


# ============================================================================
# Clean-Room Pure-Python C9-Safe 1-Ply Retrograde Generator (for RETRO_1PLY)
# ============================================================================
def has_simple_last_move_py(b: chess.Board, ep_unknown: bool) -> bool:
    if is_start_pos(b):
        return True
    last_col = not b.turn
    stm_col = b.turn
    stm_king = b.king(stm_col)
    if stm_king is None:
        return False
    stm_tot = len(b.occupied_co[stm_col]) if hasattr(b.occupied_co[stm_col], "__len__") else b.occupied_co[stm_col].bit_count()
    stm_p = len(b.pieces(chess.PAWN, stm_col))
    last_p = len(b.pieces(chess.PAWN, last_col))
    can_uncap = stm_tot < 16
    can_uncap_p = can_uncap and stm_p < 8
    can_unprom = last_p < 8

    locked = set()
    cx = b.castling_xfen()
    if "K" in cx: locked.update((chess.E1, chess.H1))
    if "Q" in cx: locked.update((chess.E1, chess.A1))
    if "k" in cx: locked.update((chess.E8, chess.H8))
    if "q" in cx: locked.update((chess.E8, chess.A8))
    last_king_locked = (("K" in cx or "Q" in cx) if last_col else ("k" in cx or "q" in cx))

    if not ep_unknown and b.ep_square is not None:
        ep = b.ep_square
        to_sq = ep + (8 if last_col else -8)
        fr_sq = ep + (-8 if last_col else 8)
        if b.piece_at(to_sq) != chess.Piece(chess.PAWN, last_col) or b.piece_at(ep) is not None or b.piece_at(fr_sq) is not None:
            return False
        nb = b.copy(stack=False)
        nb.remove_piece_at(to_sq)
        nb.set_piece_at(fr_sq, chess.Piece(chess.PAWN, last_col))
        return not nb.is_attacked_by(last_col, stm_king)

    dummy = chess.Piece(chess.KNIGHT, stm_col)

    def try_unmove(fr_sq, to_sq, pc):
        if fr_sq in locked:
            return False
        nb = b.copy(stack=False)
        nb.remove_piece_at(to_sq)
        nb.set_piece_at(fr_sq, pc)
        if not nb.is_attacked_by(last_col, stm_king):
            return True
        if can_uncap:
            nb.set_piece_at(to_sq, dummy)
            if not nb.is_attacked_by(last_col, stm_king):
                return True
        return False

    prom_y = 7 if last_col else 0
    pre_y = 6 if last_col else 1
    back = -1 if last_col else 1
    my_p = chess.Piece(chess.PAWN, last_col)

    for to_sq, pc in b.piece_map().items():
        if pc.color != last_col or to_sq in locked:
            continue
        tx, ty = chess.square_file(to_sq), chess.square_rank(to_sq)
        if can_unprom and ty == prom_y and pc.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            qf = chess.square(tx, pre_y)
            if b.piece_at(qf) is None and qf not in locked:
                nb = b.copy(stack=False); nb.remove_piece_at(to_sq); nb.set_piece_at(qf, my_p)
                if not nb.is_attacked_by(last_col, stm_king): return True
            if can_uncap:
                for df in (-1, 1):
                    if 0 <= tx + df < 8:
                        cf = chess.square(tx + df, pre_y)
                        if b.piece_at(cf) is None and cf not in locked:
                            nb = b.copy(stack=False); nb.set_piece_at(to_sq, dummy); nb.set_piece_at(cf, my_p)
                            if not nb.is_attacked_by(last_col, stm_king): return True
        if pc.piece_type == chess.PAWN:
            fy1 = ty + back
            if 1 <= fy1 <= 6:
                f1 = chess.square(tx, fy1)
                if b.piece_at(f1) is None and f1 not in locked:
                    nb = b.copy(stack=False); nb.remove_piece_at(to_sq); nb.set_piece_at(f1, my_p)
                    if not nb.is_attacked_by(last_col, stm_king): return True
            if ty == (3 if last_col else 4):
                mid = chess.square(tx, ty + back); orig = chess.square(tx, ty + 2 * back)
                if b.piece_at(mid) is None and b.piece_at(orig) is None and orig not in locked:
                    nb = b.copy(stack=False); nb.remove_piece_at(to_sq); nb.set_piece_at(orig, my_p)
                    if not nb.is_attacked_by(last_col, stm_king): return True
            if can_uncap and 1 <= fy1 <= 6:
                for df in (-1, 1):
                    if 0 <= tx + df < 8:
                        fc = chess.square(tx + df, fy1)
                        if b.piece_at(fc) is None and fc not in locked:
                            nb = b.copy(stack=False); nb.set_piece_at(to_sq, dummy); nb.set_piece_at(fc, my_p)
                            if not nb.is_attacked_by(last_col, stm_king): return True
                            if can_uncap_p and ty == (5 if last_col else 2):
                                cp = chess.square(tx, ty + back); co = chess.square(tx, ty - back)
                                if b.piece_at(cp) is None and b.piece_at(co) is None:
                                    ne = b.copy(stack=False); ne.remove_piece_at(to_sq); ne.set_piece_at(fc, my_p); ne.set_piece_at(cp, chess.Piece(chess.PAWN, stm_col))
                                    if not ne.is_attacked_by(last_col, stm_king): return True
        elif pc.piece_type == chess.KNIGHT:
            for dx, dy in DN:
                if 0 <= tx + dx < 8 and 0 <= ty + dy < 8:
                    fr = chess.square(tx + dx, ty + dy)
                    if b.piece_at(fr) is None and try_unmove(fr, to_sq, pc): return True
        elif pc.piece_type == chess.KING:
            if last_king_locked:
                continue
            for dx, dy in DKQ:
                if 0 <= tx + dx < 8 and 0 <= ty + dy < 8:
                    fr = chess.square(tx + dx, ty + dy)
                    if b.piece_at(fr) is None and try_unmove(fr, to_sq, pc): return True
            hy = 0 if last_col else 7
            my_r = chess.Piece(chess.ROOK, last_col)
            if ty == hy and tx == 6 and b.piece_at(chess.square(5, hy)) == my_r and b.piece_at(chess.square(4, hy)) is None and b.piece_at(chess.square(7, hy)) is None:
                nb = b.copy(stack=False)
                nb.remove_piece_at(chess.square(6, hy)); nb.remove_piece_at(chess.square(5, hy))
                nb.set_piece_at(chess.square(4, hy), pc); nb.set_piece_at(chess.square(7, hy), my_r)
                if not nb.is_attacked_by(last_col, stm_king) and not any(nb.is_attacked_by(stm_col, chess.square(x, hy)) for x in (4, 5, 6)):
                    return True
            if ty == hy and tx == 2 and b.piece_at(chess.square(3, hy)) == my_r and b.piece_at(chess.square(4, hy)) is None and b.piece_at(chess.square(0, hy)) is None and b.piece_at(chess.square(1, hy)) is None:
                nb = b.copy(stack=False)
                nb.remove_piece_at(chess.square(2, hy)); nb.remove_piece_at(chess.square(3, hy))
                nb.set_piece_at(chess.square(4, hy), pc); nb.set_piece_at(chess.square(0, hy), my_r)
                if not nb.is_attacked_by(last_col, stm_king) and not any(nb.is_attacked_by(stm_col, chess.square(x, hy)) for x in (4, 3, 2)):
                    return True
        else:
            dirs = (DBQ if pc.piece_type in (chess.BISHOP, chess.QUEEN) else ()) + (DRQ if pc.piece_type in (chess.ROOK, chess.QUEEN) else ())
            for dx, dy in dirs:
                for step in range(1, 8):
                    fx, fy = tx + step * dx, ty + step * dy
                    if not (0 <= fx < 8 and 0 <= fy < 8): break
                    fr = chess.square(fx, fy)
                    if b.piece_at(fr) is not None: break
                    if try_unmove(fr, to_sq, pc): return True
    return False


def gen_all_retro_predecessors_py(b: chess.Board) -> tuple[list[tuple[str, chess.Board]], bool]:
    """Independent C9-safe 1-ply predecessor generator verified by forward push in python-chess."""
    if is_start_pos(b):
        return [], True
    last_col = not b.turn
    stm_col = b.turn
    stm_tot = b.occupied_co[stm_col].bit_count()
    stm_p = len(b.pieces(chess.PAWN, stm_col))
    last_p = len(b.pieces(chess.PAWN, last_col))
    can_uncap = stm_tot < 16
    can_uncap_p = can_uncap and stm_p < 8
    can_unprom = last_p < 8
    locked = set()
    cx = b.castling_xfen()
    if "K" in cx: locked.update((chess.E1, chess.H1))
    if "Q" in cx: locked.update((chess.E1, chess.A1))
    if "k" in cx: locked.update((chess.E8, chess.H8))
    if "q" in cx: locked.update((chess.E8, chess.A8))
    last_king_locked = (("K" in cx or "Q" in cx) if last_col else ("k" in cx or "q" in cx))

    target_board_fen = b.board_fen()
    target_ep = b.ep_square
    preds = []
    seen = set()

    def check_and_add(pred: chess.Board, mv: chess.Move, ep_known: bool) -> bool:
        pred.turn = last_col
        # Forward replay verification in python-chess!
        # (Allow temporary castling bit for un-castling verification)
        if mv not in pred.legal_moves:
            return False
        chk = pred.copy(stack=False)
        chk.push(mv)
        if chk.board_fen() != target_board_fen or chk.turn != b.turn:
            return False
        # Verify exact D1 strict EP match after forward move!
        chk_ep = chk.ep_square if chk.has_legal_en_passant() else None
        if chk_ep != target_ep:
            return False
        # Monotone relaxation of castling rights back to target's rights
        pred.set_castling_fen(cx)
        if is_start_pos(pred):
            return True  # hit start pos!
        pinfo = analyze_board(pred)
        if check_static_d1_independent(pred, pinfo) is not None:
            return False
        if not has_simple_last_move_py(pred, ep_unknown=not ep_known):
            return False
        pf = board_fen4(pred)
        if pf not in seen:
            seen.add(pf)
            preds.append((pf, pred))
        return False

    if b.ep_square is not None:
        ep = b.ep_square
        to_sq = ep + (8 if last_col else -8)
        fr_sq = ep + (-8 if last_col else 8)
        if b.piece_at(to_sq) == chess.Piece(chess.PAWN, last_col) and b.piece_at(ep) is None and b.piece_at(fr_sq) is None and fr_sq not in locked and to_sq not in locked:
            pred = b.copy(stack=False); pred.ep_square = None
            pred.remove_piece_at(to_sq); pred.set_piece_at(fr_sq, chess.Piece(chess.PAWN, last_col))
            if check_and_add(pred, chess.Move(fr_sq, to_sq), False):
                return [], True
        return preds, False

    cap_types_all = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
    prom_y = 7 if last_col else 0
    pre_y = 6 if last_col else 1
    back = -1 if last_col else 1
    my_p = chess.Piece(chess.PAWN, last_col)

    def try_normal_unmove(fr_sq, to_sq, pc):
        if fr_sq in locked:
            return False
        pred = b.copy(stack=False); pred.ep_square = None
        pred.remove_piece_at(to_sq); pred.set_piece_at(fr_sq, pc)
        if check_and_add(pred, chess.Move(fr_sq, to_sq), False):
            return True
        if can_uncap:
            ty = chess.square_rank(to_sq)
            ctypes = cap_types_all if (1 <= ty <= 6 and can_uncap_p) else cap_types_all[:4]
            for ct in ctypes:
                p2 = pred.copy(stack=False); p2.set_piece_at(to_sq, chess.Piece(ct, stm_col))
                if check_and_add(p2, chess.Move(fr_sq, to_sq), False):
                    return True
        return False

    for to_sq, pc in b.piece_map().items():
        if pc.color != last_col or to_sq in locked:
            continue
        tx, ty = chess.square_file(to_sq), chess.square_rank(to_sq)
        if can_unprom and ty == prom_y and pc.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            qf = chess.square(tx, pre_y)
            if b.piece_at(qf) is None and qf not in locked:
                pred = b.copy(stack=False); pred.ep_square = None
                pred.remove_piece_at(to_sq); pred.set_piece_at(qf, my_p)
                if check_and_add(pred, chess.Move(qf, to_sq, promotion=pc.piece_type), False): return [], True
            if can_uncap:
                for df in (-1, 1):
                    if 0 <= tx + df < 8:
                        cf = chess.square(tx + df, pre_y)
                        if b.piece_at(cf) is None and cf not in locked:
                            for ct in cap_types_all[:4]:
                                pred = b.copy(stack=False); pred.ep_square = None
                                pred.set_piece_at(to_sq, chess.Piece(ct, stm_col)); pred.set_piece_at(cf, my_p)
                                if check_and_add(pred, chess.Move(cf, to_sq, promotion=pc.piece_type), False): return [], True
        if pc.piece_type == chess.PAWN:
            fy1 = ty + back
            if 1 <= fy1 <= 6:
                f1 = chess.square(tx, fy1)
                if b.piece_at(f1) is None and f1 not in locked:
                    pred = b.copy(stack=False); pred.ep_square = None
                    pred.remove_piece_at(to_sq); pred.set_piece_at(f1, my_p)
                    if check_and_add(pred, chess.Move(f1, to_sq), False): return [], True
            if ty == (3 if last_col else 4):
                mid = chess.square(tx, ty + back); orig = chess.square(tx, ty + 2 * back)
                if b.piece_at(mid) is None and b.piece_at(orig) is None and orig not in locked:
                    pred = b.copy(stack=False); pred.ep_square = None
                    pred.remove_piece_at(to_sq); pred.set_piece_at(orig, my_p)
                    if check_and_add(pred, chess.Move(orig, to_sq), False): return [], True
            if can_uncap and 1 <= fy1 <= 6:
                for df in (-1, 1):
                    if 0 <= tx + df < 8:
                        fc = chess.square(tx + df, fy1)
                        if b.piece_at(fc) is None and fc not in locked:
                            ctypes = cap_types_all if can_uncap_p else cap_types_all[:4]
                            for ct in ctypes:
                                pred = b.copy(stack=False); pred.ep_square = None
                                pred.set_piece_at(to_sq, chess.Piece(ct, stm_col)); pred.set_piece_at(fc, my_p)
                                if check_and_add(pred, chess.Move(fc, to_sq), False): return [], True
                            if can_uncap_p and ty == (5 if last_col else 2):
                                cp = chess.square(tx, ty + back); co = chess.square(tx, ty - back)
                                if b.piece_at(cp) is None and b.piece_at(co) is None:
                                    pe = b.copy(stack=False); pe.ep_square = to_sq
                                    pe.remove_piece_at(to_sq); pe.set_piece_at(fc, my_p); pe.set_piece_at(cp, chess.Piece(chess.PAWN, stm_col))
                                    if check_and_add(pe, chess.Move(fc, to_sq), True): return [], True
        elif pc.piece_type == chess.KNIGHT:
            for dx, dy in DN:
                if 0 <= tx + dx < 8 and 0 <= ty + dy < 8:
                    fr = chess.square(tx + dx, ty + dy)
                    if b.piece_at(fr) is None and try_normal_unmove(fr, to_sq, pc): return [], True
        elif pc.piece_type == chess.KING:
            if last_king_locked:
                continue
            for dx, dy in DKQ:
                if 0 <= tx + dx < 8 and 0 <= ty + dy < 8:
                    fr = chess.square(tx + dx, ty + dy)
                    if b.piece_at(fr) is None and try_normal_unmove(fr, to_sq, pc): return [], True
            hy = 0 if last_col else 7
            my_r = chess.Piece(chess.ROOK, last_col)
            if ty == hy and tx == 6 and b.piece_at(chess.square(5, hy)) == my_r and b.piece_at(chess.square(4, hy)) is None and b.piece_at(chess.square(7, hy)) is None:
                pred = b.copy(stack=False); pred.ep_square = None
                pred.remove_piece_at(chess.square(6, hy)); pred.remove_piece_at(chess.square(5, hy))
                pred.set_piece_at(chess.square(4, hy), pc); pred.set_piece_at(chess.square(7, hy), my_r)
                pred.set_castling_fen(("K" if last_col else "k") + ("" if cx == "-" else cx))
                if check_and_add(pred, chess.Move(chess.square(4, hy), chess.square(6, hy)), False): return [], True
            if ty == hy and tx == 2 and b.piece_at(chess.square(3, hy)) == my_r and b.piece_at(chess.square(4, hy)) is None and b.piece_at(chess.square(0, hy)) is None and b.piece_at(chess.square(1, hy)) is None:
                pred = b.copy(stack=False); pred.ep_square = None
                pred.remove_piece_at(chess.square(2, hy)); pred.remove_piece_at(chess.square(3, hy))
                pred.set_piece_at(chess.square(4, hy), pc); pred.set_piece_at(chess.square(0, hy), my_r)
                pred.set_castling_fen(("Q" if last_col else "q") + ("" if cx == "-" else cx))
                if check_and_add(pred, chess.Move(chess.square(4, hy), chess.square(2, hy)), False): return [], True
        else:
            dirs = (DBQ if pc.piece_type in (chess.BISHOP, chess.QUEEN) else ()) + (DRQ if pc.piece_type in (chess.ROOK, chess.QUEEN) else ())
            for dx, dy in dirs:
                for step in range(1, 8):
                    fx, fy = tx + step * dx, ty + step * dy
                    if not (0 <= fx < 8 and 0 <= fy < 8): break
                    fr = chess.square(fx, fy)
                    if b.piece_at(fr) is not None: break
                    if try_normal_unmove(fr, to_sq, pc): return [], True
    return preds, False


# ============================================================================
# Clean-Room Pure-Python ProofKernel + Rank-CSP + Space-Time Verifier
# ============================================================================
def _dom_lo(m: int) -> int:
    return (m & -m).bit_length() - 1


def _dom_hi(m: int) -> int:
    return m.bit_length() - 1


def _dom_fixed(m: int) -> bool:
    return m != 0 and (m & (m - 1)) == 0


def _max_flow(n: int, s: int, t: int, arcs: list[tuple[int, int, int]]) -> int:
    cap = [[0] * n for _ in range(n)]
    adj = [[] for _ in range(n)]
    for u, v, c in arcs:
        if cap[u][v] == 0 and cap[v][u] == 0:
            adj[u].append(v); adj[v].append(u)
        cap[u][v] += c
    flow = 0
    while True:
        par = [-1] * n
        par[s] = s
        q = collections.deque([s])
        while q and par[t] < 0:
            u = q.popleft()
            for v in adj[u]:
                if par[v] < 0 and cap[u][v] > 0:
                    par[v] = u
                    q.append(v)
        if par[t] < 0:
            break
        aug = 10**9
        v = t
        while v != s:
            aug = min(aug, cap[par[v]][v]); v = par[v]
        v = t
        while v != s:
            cap[par[v]][v] -= aug; cap[v][par[v]] += aug; v = par[v]
        flow += aug
    return flow


class PyKernelVerifier:
    """100% independent pure-Python ProofKernel + Rank-CSP + Space-Time verifier."""

    def __init__(self, b: chess.Board, info: dict):
        self.b = b
        self.info = info
        self.can_prom_cap = [
            [chess.square(f, 7) not in info["blocked"] for f in range(8)],
            [chess.square(f, 0) not in info["blocked"] for f in range(8)],
        ]
        self.can_prom_fwd = [
            [chess.square(f, 7) not in info["blocked"] and chess.square(f, 6) not in info["blocked"] for f in range(8)],
            [chess.square(f, 0) not in info["blocked"] and chess.square(f, 1) not in info["blocked"] for f in range(8)],
        ]
        self.g_colors = [[x[0] for x in info["g_cols"][f]] for f in range(8)]
        self.g_ys = [[x[1] for x in info["g_cols"][f]] for f in range(8)]
        self.g_cnt_c = [
            [sum(1 for c in self.g_colors[f] if c == WHITE) for f in range(8)],
            [sum(1 for c in self.g_colors[f] if c == BLACK) for f in range(8)],
        ]

    def complete_offset(self, col: tuple[int, ...], f: int) -> int:
        n = len(col)
        gc = self.g_colors[f]
        gn = len(gc)
        if gn > n:
            return -1
        for o in range(n - gn + 1):
            if [0 if pid < 8 else 1 for pid in col[o:o + gn]] != gc:
                continue
            if o > 0 and (not self.can_prom_fwd[BLACK][f] or any(pid < 8 for pid in col[:o])):
                continue
            if n - o - gn > 0 and (not self.can_prom_fwd[WHITE][f] or any(pid >= 8 for pid in col[o + gn:])):
                continue
            if o > 0 and self.info["unmoved"][BLACK][f] and (8 + f) in col[:o]:
                continue
            if n - o - gn > 0 and self.info["unmoved"][WHITE][f] and f in col[o + gn:]:
                continue
            return o
        return -1

    def check_leaf_refuted(self, non_pxp_moves, pxp_counts, final_pcnt, cols_end, offs, pre_proms=None) -> tuple[bool, str]:
        """Independently run Rank-CSP + Space-Time DAG + Cage BFS + Max-Flow on one leaf."""
        b = self.b
        info = self.info
        E = len(non_pxp_moves)

        # Replay moves on initial columns to get exact pawn IDs & snapshots
        sim = [[f, 8 + f] for f in range(8)]
        cols_before = []
        cols_after = []
        mover_id = [None] * E
        victim_id = [None] * E
        other_prom_id = [None] * E
        goal_sq = [-1] * 16
        is_prom = [False] * 16
        prom_file = [-1] * 16
        prom_fixed = [PT_NONE] * 16
        prom_ev_idx = [-1] * 16
        prom_pre_before = [-1] * 16
        is_cap = [False] * 16
        cap_ev_idx = [-1] * 16
        is_oth_vic = [False] * 16
        pawn_evs = [[] for _ in range(16)]

        for i, m in enumerate(non_pxp_moves):
            cols_before.append([tuple(c) for c in sim])
            kind, color, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
            if opf >= 0:
                opid = sim[opf].pop(opi)
                other_prom_id[i] = opid
                is_cap[opid] = True; is_oth_vic[opid] = True; cap_ev_idx[opid] = i
            if ff >= 0:
                adj = fi - (1 if (opf == ff and opi < fi) else 0)
                if npre > 0:
                    if color == WHITE:
                        for k in range(adj + 1, len(sim[ff])):
                            ppid = sim[ff][k]
                            if prom_pre_before[ppid] < 0:
                                prom_pre_before[ppid] = i
                    else:
                        for k in range(adj):
                            ppid = sim[ff][k]
                            if prom_pre_before[ppid] < 0:
                                prom_pre_before[ppid] = i
                mpid = sim[ff].pop(adj)
                mover_id[i] = mpid
                pawn_evs[mpid].append(i)
                if kind in ("PXPC_PROM", "PXPROMP_PROM"):
                    is_prom[mpid] = True; prom_file[mpid] = tf; prom_fixed[mpid] = prom; prom_ev_idx[mpid] = i
                elif kind == "PXP":
                    vpid = sim[tf][ti]
                    victim_id[i] = vpid; is_cap[vpid] = True; cap_ev_idx[vpid] = i
                    sim[tf][ti] = mpid
                else:
                    sim[tf].insert(ti, mpid)
            elif kind == "PCXP":
                vpid = sim[tf].pop(ti)
                victim_id[i] = vpid; is_cap[vpid] = True; cap_ev_idx[vpid] = i
            cols_after.append([tuple(c) for c in sim])

        for f in range(8):
            o = offs[f]; gn = len(self.g_colors[f])
            for k in range(o):
                pid = sim[f][k]; is_prom[pid] = True; prom_file[pid] = f; prom_ev_idx[pid] = -1
            for k in range(gn):
                pid = sim[f][o + k]; goal_sq[pid] = chess.square(f, self.g_ys[f][k])
            for k in range(o + gn, len(sim[f])):
                pid = sim[f][k]; is_prom[pid] = True; prom_file[pid] = f; prom_ev_idx[pid] = -1

        # Build Rank-CSP
        dom = []
        chain = [[] for _ in range(16)]
        pre_var = [[-1] * 16 for _ in range(E)]
        post_var = [[-1] * 16 for _ in range(E)]
        mono_c, eq_c, pxp_c, col_c = [], [], [], []

        def add_v(d):
            vid = len(dom); dom.append(d); return vid

        for pid in range(16):
            v = add_v(1 << (1 if pid < 8 else 6))
            chain[pid].append((-1, v))

        def link_v(pid, evi, v):
            mono_c.append((chain[pid][-1][1], v, WHITE if pid < 8 else BLACK))
            chain[pid].append((evi, v))

        def base_dom(pid, fnow, allow_prom):
            c = WHITE if pid < 8 else BLACK
            if info["unmoved"][c][pid & 7]:
                return 1 << (1 if c == WHITE else 6)
            mask = 0x7E
            if allow_prom and is_prom[pid] and prom_ev_idx[pid] < 0 and prom_file[pid] == fnow and self.can_prom_fwd[c][fnow]:
                mask |= 1 << (7 if c == WHITE else 0)
            if allow_prom and is_cap[pid] and not is_oth_vic[pid]:
                ce = cap_ev_idx[pid]
                if ce >= 0 and non_pxp_moves[ce][0] == "PCXP" and non_pxp_moves[ce][4] == fnow and self.can_prom_fwd[c][fnow]:
                    mask |= 1 << (7 if c == WHITE else 0)
            if allow_prom and is_cap[pid] and is_oth_vic[pid]:
                ce = cap_ev_idx[pid]
                if ce >= 0 and non_pxp_moves[ce][8] == fnow and self.can_prom_fwd[c][fnow]:
                    mask |= 1 << (7 if c == WHITE else 0)
            return mask

        prior_caps = [0] * 16
        for i, m in enumerate(non_pxp_moves):
            kind, color, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
            touched = {x for x in (ff, tf, opf) if x >= 0}
            for f in sorted(touched):
                col = cols_before[i][f]
                for k, pid in enumerate(col):
                    is_m = (pid == mover_id[i])
                    is_v = (pid == victim_id[i])
                    is_o = (pid == other_prom_id[i])
                    allow_p = (not is_m) and not (is_v and kind != "PCXP")
                    dm = base_dom(pid, f, allow_p)
                    if is_o:
                        dm = 1 << (7 if pid < 8 else 0)
                    elif is_m and kind in ("PXPC_PROM", "PXPROMP_PROM"):
                        dm = 1 << (6 if color == WHITE else 1)
                    elif is_m:
                        dm &= 0x3E if color == WHITE else 0x7C
                    if f == ff and npre > 0 and pid != other_prom_id[i]:
                        if (color == WHITE and k > fi) or (color == BLACK and k < fi):
                            dm = 1 << (7 if color == WHITE else 0)
                    v = add_v(dm)
                    pre_var[i][pid] = v
                    link_v(pid, i, v)
                for k in range(len(col) - 1):
                    p1, p2 = col[k], col[k + 1]
                    col_c.append((pre_var[i][p1], pre_var[i][p2], WHITE if p1 < 8 else BLACK, WHITE if p2 < 8 else BLACK))
            if ff >= 0:
                pm = mover_id[i]
                vf = pre_var[i][pm]
                if kind in ("PXPC_PROM", "PXPROMP_PROM"):
                    vt = add_v(1 << (7 if color == WHITE else 0))
                    post_var[i][pm] = vt
                    eq_c.append((vf, vt, 1 if color == WHITE else -1))
                    link_v(pm, i, vt)
                else:
                    tdm = 0x7C if color == WHITE else 0x3E
                    if kind == "PXPC" and taken in (PT_DB, PT_LB):
                        cm = 0
                        for y in range(1, 7):
                            lt = is_light(chess.square(tf, y))
                            if (taken == PT_LB and lt) or (taken == PT_DB and not lt):
                                cm |= 1 << y
                        tdm &= cm
                    for y in range(1, 7):
                        if chess.square(tf, y) in info["blocked"]:
                            tdm &= ~(1 << y)
                    vt = add_v(tdm)
                    post_var[i][pm] = vt
                    eq_c.append((vf, vt, 1 if color == WHITE else -1))
                    link_v(pm, i, vt)
                    if kind == "PXP":
                        pv = victim_id[i]
                        pxp_c.append((vt, pre_var[i][pv], color, prior_caps[pv] == 0))
                prior_caps[pm] += 1
            if tf >= 0 and kind not in ("PXPC_PROM", "PXPROMP_PROM", "PCXP"):
                cola = cols_after[i][tf]
                for k in range(len(cola) - 1):
                    p1, p2 = cola[k], cola[k + 1]
                    v1 = post_var[i][p1] if p1 == mover_id[i] else pre_var[i][p1]
                    v2 = post_var[i][p2] if p2 == mover_id[i] else pre_var[i][p2]
                    col_c.append((v1, v2, WHITE if p1 < 8 else BLACK, WHITE if p2 < 8 else BLACK))

        for pid in range(16):
            if goal_sq[pid] >= 0:
                link_v(pid, E, add_v(1 << chess.square_rank(goal_sq[pid])))
            elif is_prom[pid] and prom_ev_idx[pid] < 0:
                link_v(pid, E, add_v(1 << (7 if pid < 8 else 0)))

        def propagate(d):
            changed = True
            it = 0
            while changed and it < 64:
                changed = False; it += 1
                for vp, vn, col in mono_c:
                    a, b2 = d[vp], d[vn]
                    if not a or not b2: return False
                    na = nb = 0
                    for y1 in range(8):
                        if a & (1 << y1):
                            for y2 in range(8):
                                if (b2 & (1 << y2)) and (y1 <= y2 if col == WHITE else y1 >= y2):
                                    na |= 1 << y1; nb |= 1 << y2
                    if na != a: d[vp] = na; changed = True
                    if nb != b2: d[vn] = nb; changed = True
                    if not na or not nb: return False
                for vf, vt, dl in eq_c:
                    a, b2 = d[vf], d[vt]
                    na = nb = 0
                    for y1 in range(8):
                        y2 = y1 + dl
                        if (a & (1 << y1)) and 0 <= y2 < 8 and (b2 & (1 << y2)):
                            na |= 1 << y1; nb |= 1 << y2
                    if na != a: d[vf] = na; changed = True
                    if nb != b2: d[vt] = nb; changed = True
                    if not na or not nb: return False
                for vt, vv, cc, epok in pxp_c:
                    a, b2 = d[vt], d[vv]
                    na = nb = 0
                    for yt in range(8):
                        if a & (1 << yt):
                            for yv in range(8):
                                if b2 & (1 << yv):
                                    ok = (yv == yt) or (epok and ((cc == WHITE and yt == 5 and yv == 4) or (cc == BLACK and yt == 2 and yv == 3)))
                                    if ok: na |= 1 << yt; nb |= 1 << yv
                    if na != a: d[vt] = na; changed = True
                    if nb != b2: d[vv] = nb; changed = True
                    if not na or not nb: return False
                for vl, vh, cl, ch in col_c:
                    a, b2 = d[vl], d[vh]
                    na = nb = 0
                    for y1 in range(8):
                        if a & (1 << y1):
                            for y2 in range(8):
                                if b2 & (1 << y2):
                                    if (y1 < y2) or (y1 == 7 and y2 == 7 and cl == WHITE and ch == WHITE) or (y1 == 0 and y2 == 0 and cl == BLACK and ch == BLACK):
                                        na |= 1 << y1; nb |= 1 << y2
                    if na != a: d[vl] = na; changed = True
                    if nb != b2: d[vh] = nb; changed = True
                    if not na or not nb: return False
            return True

        need_fwd = [[info["cnt"][c][t] - final_pcnt[c][t] for t in range(5)] for c in (WHITE, BLACK)]

        def check_spacetime(d) -> tuple[bool, str]:
            # Build Space-Time DAG
            edges = []
            n_ev = 2 + E
            ev_start, ev_end = 0, 1
            ev_cap = [2 + i for i in range(E)]
            edges.append((ev_start, ev_end, 0))
            for i in range(E):
                edges.append((ev_start, ev_cap[i], 1))
                edges.append((ev_cap[i], ev_end, 0))
                if i > 0:
                    edges.append((ev_cap[i - 1], ev_cap[i], 1))

            def new_ev():
                nonlocal n_ev
                eid = n_ev; n_ev += 1; return eid

            ev_leave = [-1] * 16
            ev_arrive = [-1] * 16
            ev_prom = [-1] * 16
            occ_until = [[] for _ in range(64)]
            occ_from = [[] for _ in range(64)]

            for pid in range(16):
                c = WHITE if pid < 8 else BLACK
                f0 = pid & 7; hy = 1 if c == WHITE else 6; dr = 1 if c == WHITE else -1
                if not info["unmoved"][c][f0]:
                    ev_leave[pid] = new_ev()
                    edges.append((ev_start, ev_leave[pid], 1)); edges.append((ev_leave[pid], ev_end, 0))
                    occ_until[chess.square(f0, hy)].append((ev_leave[pid], pid))
                if goal_sq[pid] >= 0 and not info["unmoved"][c][f0]:
                    ev_arrive[pid] = new_ev()
                    edges.append((ev_start, ev_arrive[pid], 1)); edges.append((ev_arrive[pid], ev_end, 0))
                    occ_from[goal_sq[pid]].append((ev_arrive[pid], pid))
                if is_prom[pid]:
                    if prom_ev_idx[pid] >= 0:
                        ev_prom[pid] = ev_cap[prom_ev_idx[pid]]
                    else:
                        ev_prom[pid] = new_ev()
                        edges.append((ev_start, ev_prom[pid], 1)); edges.append((ev_prom[pid], ev_end, 0))
                        if prom_pre_before[pid] >= 0:
                            edges.append((ev_prom[pid], ev_cap[prom_pre_before[pid]], 1))

                if ev_leave[pid] >= 0:
                    fev = min([x for x in (pawn_evs[pid][:1] + ([cap_ev_idx[pid]] if is_cap[pid] and cap_ev_idx[pid] >= 0 else []))], default=-1)
                    if fev >= 0 and pre_var[fev][pid] >= 0:
                        dm = d[pre_var[fev][pid]]
                        if _dom_fixed(dm) and _dom_lo(dm) == hy:
                            edges.append((ev_leave[pid], ev_cap[fev], 0)); edges.append((ev_cap[fev], ev_leave[pid], 0))
                        elif (c == WHITE and _dom_lo(dm) > hy) or (c == BLACK and _dom_hi(dm) < hy):
                            edges.append((ev_leave[pid], ev_cap[fev], 1))
                        else:
                            edges.append((ev_leave[pid], ev_cap[fev], 0))
                    if ev_arrive[pid] >= 0:
                        disty = (chess.square_rank(goal_sq[pid]) - hy) * dr
                        if disty == 1:
                            edges.append((ev_leave[pid], ev_arrive[pid], 0)); edges.append((ev_arrive[pid], ev_leave[pid], 0))
                        elif disty == 2 and not pawn_evs[pid]:
                            edges.append((ev_leave[pid], ev_arrive[pid], 0))
                        else:
                            edges.append((ev_leave[pid], ev_arrive[pid], 1))
                    if ev_prom[pid] >= 0:
                        edges.append((ev_leave[pid], ev_prom[pid], 1))
                        if prom_ev_idx[pid] < 0:
                            for ei in pawn_evs[pid]:
                                edges.append((ev_cap[ei], ev_prom[pid], 1))
                if ev_arrive[pid] >= 0 and pawn_evs[pid]:
                    lev = pawn_evs[pid][-1]
                    vp = post_var[lev][pid]
                    gy = chess.square_rank(goal_sq[pid])
                    if vp >= 0:
                        dm = d[vp]
                        if _dom_fixed(dm) and _dom_lo(dm) == gy:
                            edges.append((ev_cap[lev], ev_arrive[pid], 0)); edges.append((ev_arrive[pid], ev_cap[lev], 0))
                        elif (c == WHITE and _dom_hi(dm) < gy) or (c == BLACK and _dom_lo(dm) > gy):
                            edges.append((ev_cap[lev], ev_arrive[pid], 1))
                        else:
                            edges.append((ev_cap[lev], ev_arrive[pid], 0))

            # L6: Orig bishops with 0 PxP
            for oc_b, opt, hsq, d1, d2, p1, p2 in (
                (WHITE, PT_DB, chess.C1, chess.B2, chess.D2, 1, 3),
                (WHITE, PT_LB, chess.F1, chess.E2, chess.G2, 4, 6),
                (BLACK, PT_LB, chess.C8, chess.B7, chess.D7, 9, 11),
                (BLACK, PT_DB, chess.F8, chess.E7, chess.G7, 12, 14),
            ):
                if pxp_counts[1 - oc_b][opt] > 0:
                    continue
                b1, b2_blk = d1 in info["blocked"], d2 in info["blocked"]
                if b1 ^ b2_blk:
                    opid = p2 if b1 else p1
                    if ev_leave[opid] >= 0:
                        el = new_ev()
                        edges.append((ev_leave[opid], el, 1)); edges.append((el, ev_end, 0))
                        occ_until[hsq].append((el, 200))
                        for pid in range(16):
                            if is_prom[pid] and ev_prom[pid] >= 0:
                                psq = chess.square(prom_file[pid], 7 if pid < 8 else 0)
                                if psq == hsq:
                                    w_l6 = 0 if (prom_ev_idx[pid] >= 0 and non_pxp_moves[prom_ev_idx[pid]][6] == opt) else 1
                                    edges.append((el, ev_prom[pid], w_l6))

            # L3
            for i in range(E):
                for pid in range(16):
                    vp = pre_var[i][pid]
                    if vp < 0 or pid in (mover_id[i], victim_id[i], other_prom_id[i]):
                        continue
                    c = WHITE if pid < 8 else BLACK
                    hy = 1 if c == WHITE else 6; py = 7 if c == WHITE else 0
                    dm = d[vp]
                    has_bef = any(ei < i for ei in pawn_evs[pid])
                    has_aft = any(ei > i for ei in pawn_evs[pid])
                    if not has_bef and ev_leave[pid] >= 0 and _dom_fixed(dm) and _dom_lo(dm) == hy:
                        edges.append((ev_cap[i], ev_leave[pid], 1))
                    if not has_aft and ev_arrive[pid] >= 0 and _dom_fixed(dm) and _dom_lo(dm) == chess.square_rank(goal_sq[pid]):
                        edges.append((ev_arrive[pid], ev_cap[i], 1))
                    if is_prom[pid] and prom_ev_idx[pid] < 0 and ev_prom[pid] >= 0 and not has_aft:
                        if _dom_fixed(dm) and _dom_lo(dm) == py:
                            edges.append((ev_prom[pid], ev_cap[i], 1))
                        elif (c == WHITE and _dom_hi(dm) < 7) or (c == BLACK and _dom_lo(dm) > 0):
                            edges.append((ev_cap[i], ev_prom[pid], 1))

            # Surviving piece arrivals
            ev_arr = [-1] * 64
            can_orig = [False] * 64
            can_prom_here = [False] * 64
            for sq, pc in b.piece_map().items():
                if pc.piece_type == chess.PAWN or sq in info["blocked"]:
                    continue
                c = WHITE if pc.color == chess.WHITE else BLACK
                pt = piece_to_pt(pc, sq)
                ev_arr[sq] = new_ev()
                edges.append((ev_start, ev_arr[sq], 0)); edges.append((ev_arr[sq], ev_end, 0))
                occ_from[sq].append((ev_arr[sq], 100 + sq))
                can_orig[sq] = is_orig_square(c, pt, sq)
                if pt != PT_K and chess.square_rank(sq) == (7 if c == WHITE else 0):
                    f = chess.square_file(sq)
                    for pid in range(16):
                        if is_prom[pid] and (WHITE if pid < 8 else BLACK) == c and prom_file[pid] == f:
                            if prom_fixed[pid] in (PT_NONE, pt):
                                can_prom_here[sq] = True; break

            # L5
            for i, m in enumerate(non_pxp_moves):
                kind, color, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
                if ff >= 0:
                    pm = mover_id[i]
                    vf = pre_var[i][pm]
                    if vf >= 0 and _dom_fixed(d[vf]):
                        fsq = chess.square(ff, _dom_lo(d[vf]))
                        if ev_arr[fsq] >= 0:
                            edges.append((ev_cap[i], ev_arr[fsq], 1)); can_orig[fsq] = False
                    vt = post_var[i][pm]
                    if vt >= 0 and _dom_fixed(d[vt]):
                        tsq = chess.square(tf, _dom_lo(d[vt]))
                        if ev_arr[tsq] >= 0:
                            pc = b.piece_at(tsq)
                            created = (prom != PT_NONE and (WHITE if pc.color else BLACK) == color and piece_to_pt(pc, tsq) == prom)
                            if not created:
                                edges.append((ev_cap[i], ev_arr[tsq], 1)); can_orig[tsq] = False
            for pid in range(16):
                if is_prom[pid] and prom_ev_idx[pid] < 0 and ev_prom[pid] >= 0:
                    c = WHITE if pid < 8 else BLACK
                    pf = prom_file[pid]
                    psq = chess.square(pf, 7 if c == WHITE else 0)
                    presq = chess.square(pf, 6 if c == WHITE else 1)
                    if ev_arr[presq] >= 0:
                        edges.append((ev_prom[pid], ev_arr[presq], 1)); can_orig[presq] = False
                    if ev_arr[psq] >= 0:
                        pc = b.piece_at(psq)
                        if (WHITE if pc.color else BLACK) != c or pc.piece_type == chess.KING:
                            edges.append((ev_prom[pid], ev_arr[psq], 1)); can_orig[psq] = False

            # L4: Pawn passage
            for pid in range(16):
                c = WHITE if pid < 8 else BLACK
                dr = 1 if c == WHITE else -1
                skip_y = 2 if c == WHITE else 5
                cur_f = pid & 7
                hy = 1 if c == WHITE else 6
                seg = [(ev_start, hy, hy, False, cur_f)]

                def flush_seg():
                    for s_i in range(len(seg) - 1):
                        A, B = seg[s_i], seg[s_i + 1]
                        if A[4] != B[4]: continue
                        f = A[4]
                        y1 = A[2] + 1 if c == WHITE else A[1] - 1
                        y2 = B[1] - 1 if c == WHITE else B[2] + 1
                        if (c == WHITE and y1 > y2) or (c == BLACK and y1 < y2): continue
                        y = y1
                        while (y <= y2) if c == WHITE else (y >= y2):
                            sq = chess.square(f, y)
                            ny = y + dr
                            nsq = chess.square(f, ny) if 0 <= ny < 8 else -1
                            can_skip = (y == skip_y and f == (pid & 7) and (A[1] == 1 if c == WHITE else A[2] == 6))
                            has_obs = bool(occ_until[sq] or occ_from[sq] or ev_arr[sq] >= 0)
                            has_nobs = (not can_skip and nsq >= 0 and bool(occ_until[nsq]))
                            if has_obs or has_nobs:
                                if not can_skip and nsq >= 0:
                                    sev = new_ev()
                                    edges.append((A[0], sev, 1))
                                    exact_end = (ny == (B[1] if c == WHITE else B[2])) and not B[3]
                                    edges.append((sev, B[0], 0 if exact_end else 1))
                                    for ev_o, oid in occ_from[sq]:
                                        if oid != pid: edges.append((sev, ev_o, 1))
                                    for ev_o, oid in occ_until[sq]:
                                        if oid != pid: edges.append((ev_o, sev, 1))
                                    for ev_o, oid in occ_until[nsq]:
                                        if oid != pid: edges.append((ev_o, sev, 1))
                                else:
                                    pev = new_ev()
                                    edges.append((A[0], pev, 1 if A[0] != ev_start else 0))
                                    edges.append((pev, B[0], 1 if (B[3] or (B[1] > 3 if c == WHITE else B[2] < 4)) else 0))
                                    for ev_o, oid in occ_from[sq]:
                                        if oid != pid: edges.append((pev, ev_o, 1))
                                    for ev_o, oid in occ_until[sq]:
                                        if oid != pid: edges.append((ev_o, pev, 1))
                            y += dr
                    seg.clear()

                for i in range(E):
                    vp = pre_var[i][pid]
                    if vp >= 0 and pid not in (mover_id[i], victim_id[i], other_prom_id[i]):
                        dm = d[vp]
                        if (c == WHITE and _dom_hi(dm) < 7) or (c == BLACK and _dom_lo(dm) > 0):
                            seg.append((ev_cap[i], _dom_lo(dm), _dom_hi(dm), True, cur_f))
                    if pid == mover_id[i]:
                        dmf = d[pre_var[i][pid]]
                        seg.append((ev_cap[i], _dom_lo(dmf), _dom_hi(dmf), True, cur_f))
                        flush_seg()
                        cur_f = non_pxp_moves[i][4]
                        if non_pxp_moves[i][7] == PT_NONE:
                            dmt = d[post_var[i][pid]]
                            seg.append((ev_cap[i], _dom_lo(dmt), _dom_hi(dmt), True, cur_f))
                    elif pid == victim_id[i]:
                        dmv = d[pre_var[i][pid]]
                        seg.append((ev_cap[i], _dom_lo(dmv), _dom_hi(dmv), True, cur_f))
                        flush_seg()
                    elif pid == other_prom_id[i]:
                        py = 7 if c == WHITE else 0
                        seg.append((ev_cap[i], py, py, True, cur_f))
                        flush_seg()
                if goal_sq[pid] >= 0 and ev_arrive[pid] >= 0:
                    gy = chess.square_rank(goal_sq[pid])
                    seg.append((ev_arrive[pid], gy, gy, False, cur_f)); flush_seg()
                elif is_prom[pid] and prom_ev_idx[pid] < 0 and ev_prom[pid] >= 0:
                    py = 7 if c == WHITE else 0
                    seg.append((ev_prom[pid], py, py, False, cur_f)); flush_seg()

            # L7 pass 1
            for sq in range(64):
                if ev_arr[sq] < 0 or can_orig[sq] or can_prom_here[sq]:
                    continue
                pt = piece_to_pt(b.piece_at(sq), sq)
                open_n = [v for v in move_neighbors(pt, sq) if v not in info["blocked"]]
                if not open_n:
                    return True, "SPACE_TIME_CAGE_ENTRY"
                if len(open_n) == 1:
                    for ev_o, oid in occ_from[open_n[0]]:
                        if oid < 16:
                            edges.append((ev_arr[sq], ev_o, 1))

            def compute_closure():
                # Bellman-Ford positive-weight cycle check + transitive reachability via BFS/Floyd
                dist = [0] * n_ev
                for _ in range(n_ev):
                    upd = False
                    for u, v, w in edges:
                        if dist[u] + w > dist[v]:
                            dist[v] = dist[u] + w; upd = True
                    if not upd:
                        break
                else:
                    return None, None  # cycle!
                # Also one extra check
                for u, v, w in edges:
                    if dist[u] + w > dist[v]:
                        return None, None
                # Build adjacency and compute bitmask reach / strict_reach
                adj = [[] for _ in range(n_ev)]
                for u, v, w in edges:
                    adj[u].append((v, w))
                reach = [0] * n_ev
                sreach = [0] * n_ev
                for src in range(n_ev):
                    r = 1 << src
                    sr = 0
                    # Small BFS tracking state (node, has_strict)
                    q = collections.deque([(src, 0)])
                    while q:
                        u, st = q.popleft()
                        for v, w in adj[u]:
                            nst = 1 if (st or w) else 0
                            bit = 1 << v
                            if nst:
                                if not (sr & bit):
                                    sr |= bit; r |= bit; q.append((v, 1))
                            else:
                                if not (r & bit):
                                    r |= bit; q.append((v, 0))
                    reach[src] = r
                    sreach[src] = sr
                return reach, sreach

            reach, sreach = compute_closure()
            if reach is None:
                return True, "TEMPORAL_CYCLE"

            # L7 pass 2
            added = False
            for sq in range(64):
                if ev_arr[sq] < 0 or can_orig[sq] or can_prom_here[sq]:
                    continue
                pt = piece_to_pt(b.piece_at(sq), sq)
                noccs = []
                ok_all = True
                for v in move_neighbors(pt, sq):
                    if v in info["blocked"]:
                        noccs.append(ev_start)
                    else:
                        pe = next((ev_o for ev_o, oid in occ_from[v] if oid < 16), -1)
                        if pe < 0:
                            ok_all = False; break
                        noccs.append(pe)
                if ok_all and noccs:
                    dom_ev = next((cand for cand in noccs if all((reach[oth] >> cand) & 1 for oth in noccs)), -1)
                    if dom_ev >= 0 and not ((sreach[ev_arr[sq]] >> dom_ev) & 1):
                        edges.append((ev_arr[sq], dom_ev, 1)); added = True
            if added:
                reach, sreach = compute_closure()
                if reach is None:
                    return True, "TEMPORAL_CYCLE"

            def edge_blocked(a, b2, t0, t1, self_oid, allow_orig_a):
                if b2 in info["blocked"] or (a in info["blocked"] and not allow_orig_a):
                    return True
                for ev_o, oid in occ_from[b2]:
                    if oid != self_oid and not (100 <= oid < 200) and ((reach[ev_o] >> t0) & 1):
                        return True
                for ev_o, oid in occ_until[b2]:
                    if oid != self_oid and ((sreach[t1] >> ev_o) & 1):
                        return True
                for eva, oa in occ_until[a]:
                    if oa == self_oid: continue
                    for evb, ob in occ_from[b2]:
                        if ob != self_oid and not (100 <= ob < 200) and ((reach[evb] >> eva) & 1):
                            return True
                for evb, ob in occ_until[b2]:
                    if ob == self_oid: continue
                    for eva, oa in occ_from[a]:
                        if oa != self_oid and not (100 <= oa < 200) and ((reach[eva] >> evb) & 1):
                            return True
                return False

            def bfs_cage(start_sq, pt, t0, t1, self_oid):
                seen_r = {start_sq}
                q = collections.deque([start_sq])
                while q:
                    u = q.popleft()
                    for v in move_neighbors(pt, u):
                        if v not in seen_r and not edge_blocked(u, v, t0, t1, self_oid, u == start_sq):
                            seen_r.add(v); q.append(v)
                return seen_r

            # L8a part 1: Surviving piece entry cage
            for sq in range(64):
                if ev_arr[sq] < 0: continue
                pc = b.piece_at(sq)
                c = WHITE if pc.color else BLACK
                pt = piece_to_pt(pc, sq)
                comp = bfs_cage(sq, pt, ev_start, ev_end, 100 + sq)
                if len(comp) >= 20: continue
                goal_in = sum(1 for s in comp if (p2 := b.piece_at(s)) is not None and (WHITE if p2.color else BLACK) == c and piece_to_pt(p2, s) == pt)
                orig_in = sum(1 for s in comp if is_orig_square(c, pt, s))
                prom_in = 0
                if pt != PT_K:
                    py = 7 if c == WHITE else 0
                    for pid in range(16):
                        if is_prom[pid] and (WHITE if pid < 8 else BLACK) == c:
                            psq = chess.square(prom_file[pid], py)
                            if psq in comp and prom_fixed[pid] in (PT_NONE, pt):
                                if (pt == PT_LB and not is_light(psq)) or (pt == PT_DB and not is_dark(psq)):
                                    continue
                                prom_in += 1
                if goal_in > orig_in + prom_in:
                    return True, "SPACE_TIME_CAGE_ENTRY"

            # L8a part 2: Captured non-pawn victim single-square sealed entry
            for i, m in enumerate(non_pxp_moves):
                kind, color, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
                if kind not in ("PXPC", "PXPC_PROM"): continue
                vc, vpt = 1 - color, taken
                vt = post_var[i][mover_id[i]]
                if vt < 0 or not _dom_fixed(d[vt]): continue
                tsq = chess.square(tf, _dom_lo(d[vt]))
                if not is_orig_square(vc, vpt, tsq) and chess.square_rank(tsq) != (7 if vc == WHITE else 0):
                    nbrs = move_neighbors(vpt, tsq)
                    for ev_u, _ in occ_until[tsq]:
                        if ((reach[ev_u] >> ev_cap[i]) & 1) and nbrs and all(edge_blocked(tsq, v, ev_u, ev_cap[i], -1, True) for v in nbrs):
                            return True, "SPACE_TIME_CAGE_ENTRY"

            # L8b part 1: Capture-promotion exit cage
            for i, m in enumerate(non_pxp_moves):
                kind, color, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
                if kind not in ("PXPC_PROM", "PXPROMP_PROM"): continue
                psq = chess.square(tf, 7 if color == WHITE else 0)
                rem_caps = pxp_counts[1 - color][prom] + sum(
                    1 for j in range(i + 1, E)
                    if non_pxp_moves[j][1] == 1 - color and non_pxp_moves[j][0] in ("PXPC", "PXPC_PROM") and non_pxp_moves[j][6] == prom
                )
                comp = bfs_cage(psq, prom, ev_cap[i], ev_end, -1)
                goal_in = sum(1 for s in comp if (p2 := b.piece_at(s)) is not None and (WHITE if p2.color else BLACK) == color and piece_to_pt(p2, s) == prom)
                if goal_in + rem_caps < 1:
                    return True, "POST_PROM_TRAPPED"

            # L8b part 2: Forward promotions exact max-flow matching
            for c in (WHITE, BLACK):
                mslots = sum(need_fwd[c])
                if mslots <= 0: continue
                slots = [pid for pid in range(16) if is_prom[pid] and prom_ev_idx[pid] < 0 and (WHITE if pid < 8 else BLACK) == c]
                if len(slots) < mslots:
                    return True, "PROM_TYPE_MATCHING_UNSAT"
                ch_col = chess.WHITE if c == WHITE else chess.BLACK
                gsqs = [[] for _ in range(5)]
                for sq, pc in b.piece_map().items():
                    if pc.color == ch_col:
                        pt = piece_to_pt(pc, sq)
                        if 0 <= pt < 5: gsqs[pt].append(sq)
                S = 0; base_s = 1; cur = base_s + len(slots)
                gnode = [[0] * len(gsqs[t]) for t in range(5)]
                for t in range(5):
                    for k in range(len(gsqs[t])):
                        gnode[t][k] = cur; cur += 1
                base_t = cur; cur += 5; T = cur; cur += 1
                arcs = [(S, base_s + j, 1) for j in range(len(slots))]
                for t in range(5):
                    if need_fwd[c][t] > 0:
                        arcs.append((base_t + t, T, need_fwd[c][t]))
                    for k in range(len(gsqs[t])):
                        arcs.append((gnode[t][k], base_t + t, 1))
                py = 7 if c == WHITE else 0
                for j, pid in enumerate(slots):
                    psq = chess.square(prom_file[pid], py)
                    tprom = ev_prom[pid]
                    for t in range(5):
                        if need_fwd[c][t] <= 0: continue
                        if t == PT_LB and not is_light(psq): continue
                        if t == PT_DB and not is_dark(psq): continue
                        pc_here = b.piece_at(psq)
                        stays = (pc_here is not None and (WHITE if pc_here.color else BLACK) == c and piece_to_pt(pc_here, psq) == t)
                        if not stays and ev_arr[psq] >= 0:
                            nbrs = move_neighbors(t, psq)
                            vac_evs = []; free = False
                            for v in nbrs:
                                if v in info["blocked"]: continue
                                ve = next((evo for evo, oid in occ_until[v] if oid != pid), -1)
                                if ve < 0: free = True; break
                                vac_evs.append(ve)
                            if not free and (len(vac_evs) == 0 or (len(vac_evs) == 1 and ((reach[ev_arr[psq]] >> vac_evs[0]) & 1))):
                                continue
                        comp = bfs_cage(psq, t, tprom, ev_end, -1)
                        for k, gsq in enumerate(gsqs[t]):
                            if gsq in comp:
                                arcs.append((base_s + j, gnode[t][k], 1))
                if _max_flow(cur, S, T, arcs) < mslots:
                    return True, "PROM_TYPE_MATCHING_UNSAT"
            return False, ""

        d0 = list(dom)
        if not propagate(d0):
            return True, "RANK_CSP_UNSAT"
        ref, rsn = check_spacetime(d0)
        if ref:
            return True, rsn

        split_vars = []
        for i in range(E):
            pm = mover_id[i]
            if non_pxp_moves[i][2] >= 0 and post_var[i][pm] >= 0 and not _dom_fixed(d0[post_var[i][pm]]):
                split_vars.append(post_var[i][pm])
            pv = victim_id[i]
            if pv is not None and pre_var[i][pv] >= 0 and not _dom_fixed(d0[pre_var[i][pv]]):
                split_vars.append(pre_var[i][pv])
        if not split_vars:
            return False, ""

        budget = [64]
        def rec_split(idx, curd):
            while idx < len(split_vars) and _dom_fixed(curd[split_vars[idx]]):
                idx += 1
            if idx >= len(split_vars):
                return check_spacetime(curd)[0]
            if budget[0] <= 0:
                return False
            v = split_vars[idx]
            m = curd[v]
            for y in range(8):
                if not (m & (1 << y)): continue
                if budget[0] <= 0: return False
                budget[0] -= 1
                nd = list(curd); nd[v] = 1 << y
                if not propagate(nd): continue
                if check_spacetime(nd)[0]: continue
                if not rec_split(idx + 1, nd): return False
            return True

        if rec_split(0, d0):
            return True, "CASE_SPLIT_RANKS"
        return False, ""

    def verify_all_kernels_exhausted(self, max_nodes=2000000, max_kernels=50000) -> tuple[bool, int, int, str]:
        """Independently enumerate ALL valid ProofKernels and prove every one illegal."""
        info = self.info
        cols = [(f, 8 + f) for f in range(8)]
        pcnt = [[1, 2, 1, 1, 2, 8], [1, 2, 1, 1, 2, 8]]
        gcnt = [info["cnt"][0][:6], info["cnt"][1][:6]]
        rem_caps = [info["miss"][0], info["miss"][1]]
        rem_moves = info["caps"]
        forced_pxp = [[0] * 5, [0] * 5]
        for c in (WHITE, BLACK):
            for bi_i, pt in ((0, PT_DB), (1, PT_LB)):
                if info["dead_trap"][c][bi_i]:
                    forced_pxp[1 - c][pt] += 1
                    pcnt[c][pt] -= 1; rem_caps[c] -= 1; rem_moves -= 1

        ht_no_kernel = set()
        nodes = 0
        total_kernels = 0
        aborted = False
        survivor = False

        def can_move(col, f, idx):
            if idx == 0 and info["unmoved"][WHITE][f] and col[0] == f: return False
            if idx == len(col) - 1 and info["unmoved"][BLACK][f] and col[-1] == 8 + f: return False
            return True

        def can_ins(col, f, idx):
            if idx == 0 and info["unmoved"][WHITE][f]: return False
            if idx == len(col) and info["unmoved"][BLACK][f]: return False
            return True

        def dfs(cols_cur, pcnt_cur, rc_cur, rm_cur, only_pxp, last_pxp, non_pxp_path, pxp_cur):
            nonlocal nodes, total_kernels, aborted, survivor
            nodes += 1
            if nodes > max_nodes:
                aborted = True; return 2
            if rm_cur == 0:
                for c in (WHITE, BLACK):
                    for t in range(5):
                        if pcnt_cur[c][t] > gcnt[c][t]: return 0
                offs = [self.complete_offset(cols_cur[f], f) for f in range(8)]
                if any(o < 0 for o in offs): return 0
                pa = [0, 0]; pdb = [0, 0]; plb = [0, 0]
                for f in range(8):
                    o = offs[f]; gn = len(self.g_colors[f])
                    nb = o; nw = len(cols_cur[f]) - o - gn
                    pa[WHITE] += nw; pa[BLACK] += nb
                    if nw > 0:
                        psq = chess.square(f, 7)
                        bm = (1 if self.b.piece_at(psq) == chess.Piece(chess.BISHOP, True) else 0) if info["sealed_prom"][WHITE][f] else nw
                        if is_light(psq): plb[WHITE] += bm
                        else: pdb[WHITE] += bm
                    if nb > 0:
                        psq = chess.square(f, 0)
                        bm = (1 if self.b.piece_at(psq) == chess.Piece(chess.BISHOP, False) else 0) if info["sealed_prom"][BLACK][f] else nb
                        if is_light(psq): plb[BLACK] += bm
                        else: pdb[BLACK] += bm
                for c in (WHITE, BLACK):
                    nt = sum(gcnt[c][t] - pcnt_cur[c][t] for t in range(5))
                    if pa[c] != nt or pdb[c] < gcnt[c][PT_DB] - pcnt_cur[c][PT_DB] or plb[c] < gcnt[c][PT_LB] - pcnt_cur[c][PT_LB]:
                        return 0
                    py = 7 if c == WHITE else 0
                    for f in range(8):
                        if info["sealed_prom"][c][f] and self.b.piece_at(chess.square(f, py)) == chess.Piece(chess.BISHOP, c == WHITE):
                            nfwd = (len(cols_cur[f]) - offs[f] - len(self.g_colors[f])) if c == WHITE else offs[f]
                            if nfwd == 0:
                                return 0
                total_kernels += 1
                if total_kernels > max_kernels:
                    aborted = True; return 2
                ref, _ = self.check_leaf_refuted(non_pxp_path, pxp_cur, pcnt_cur, cols_cur, offs)
                if not ref:
                    survivor = True; return 2
                return 1

            # goalPossible (sound)
            if rm_cur < 0 or rc_cur[0] < 0 or rc_cur[1] < 0: return 0
            inc = [self.complete_offset(cols_cur[f], f) < 0 for f in range(8)]
            min_m = 0; fi = 0
            while fi < 8:
                if inc[fi]: min_m += 1; fi += 2
                else: fi += 1
            if only_pxp and min_m > 0: return 0
            if min_m > rm_cur: return 0
            spare = [0, 0]; drem = [0, 0]
            for c in (WHITE, BLACK):
                sp = pcnt_cur[c][PT_P] - gcnt[c][PT_P]
                exc = 0
                for t in range(5):
                    if pcnt_cur[c][t] < gcnt[c][t]: sp -= (gcnt[c][t] - pcnt_cur[c][t])
                    elif pcnt_cur[c][t] > gcnt[c][t]: exc += (pcnt_cur[c][t] - gcnt[c][t])
                if sp < 0 or exc > rc_cur[c]: return 0
                spare[c] = sp; drem[c] = min(sp, rc_cur[c] - exc)
            omust = 0
            for f in range(8):
                if info["g_has_opp"][f]: continue
                sw = False
                for pid in cols_cur[f]:
                    if pid < 8: sw = True
                    elif sw: omust += 1; break
            if only_pxp and omust > 0: return 0
            if omust > rm_cur + drem[0] + drem[1]: return 0

            for c in (WHITE, BLACK):
                needed = [0] * 8; mind = [0] * 8; av = -100; maxb = [0, 0]; py = 7 if c == WHITE else 0
                for f in range(8):
                    cc_f = sum(1 for pid in cols_cur[f] if (WHITE if pid < 8 else BLACK) == c)
                    df = self.g_cnt_c[c][f] - cc_f
                    needed[f] = df
                    if df < 0:
                        av = f
                        if self.can_prom_fwd[c][f]:
                            psq = chess.square(f, py)
                            bc = 1 if is_light(psq) else 0
                            cap = (1 if self.b.piece_at(psq) == chess.Piece(chess.BISHOP, c == WHITE) else 0) if info["sealed_prom"][c][f] else -df
                            maxb[bc] += min(-df, cap)
                    mind[f] = f - av
                av = 100; mco = 0
                for f in range(7, -1, -1):
                    if needed[f] < 0: av = f
                    elif needed[f] > 0: mco += needed[f] * min(mind[f], av - f)
                mco = max(mco, max(0, gcnt[c][PT_DB] - pcnt_cur[c][PT_DB]) - maxb[0])
                mco = max(mco, max(0, gcnt[c][PT_LB] - pcnt_cur[c][PT_LB]) - maxb[1])
                if mco > rc_cur[1 - c]: return 0

            # Exact collision-free memoization key (valid strictly for NO_KERNEL!)
            ckey = (
                tuple(tuple(0 if pid < 8 else 1 for pid in col) for col in cols_cur),
                tuple(pcnt_cur[0]), tuple(pcnt_cur[1]), only_pxp, last_pxp, rm_cur
            )
            if ckey in ht_no_kernel:
                return 0

            any_valid = False
            moves = []
            if not only_pxp:
                for f in range(8):
                    col = cols_cur[f]
                    for idx, pid in enumerate(col):
                        if not can_move(col, f, idx): continue
                        c = WHITE if pid < 8 else BLACK; oc = 1 - c
                        if rc_cur[oc] <= 0: continue
                        # PXP
                        if spare[oc] > 0:
                            for df in (-1, 1):
                                nf = f + df
                                if not (0 <= nf < 8): continue
                                ncol = cols_cur[nf]
                                for tidx, tpid in enumerate(ncol):
                                    if (WHITE if tpid < 8 else BLACK) == oc and can_move(ncol, nf, tidx):
                                        moves.append(("PXP", c, f, idx, nf, tidx, PT_P, PT_NONE, -1, -1, 0))
                        # PXPC & PXPC_PROM
                        can_rp = chess.square(f, 6 if c == WHITE else 1) not in info["blocked"]
                        npre = (len(col) - 1 - idx) if c == WHITE else idx
                        if can_rp and npre > 0:
                            if not self.can_prom_fwd[c][f]: can_rp = False
                            elif c == WHITE and any(col[k] >= 8 for k in range(idx + 1, len(col))): can_rp = False
                            elif c == BLACK and any(col[k] < 8 for k in range(idx)): can_rp = False
                        for df in (-1, 1):
                            nf = f + df
                            if not (0 <= nf < 8): continue
                            ncol = cols_cur[nf]
                            psq = chess.square(nf, 7 if c == WHITE else 0)
                            plt = is_light(psq)
                            for t in range(5):
                                if pcnt_cur[oc][t] <= (info["min_rooks"][oc] if t == PT_R else 0): continue
                                if pcnt_cur[oc][t] <= gcnt[oc][t] and spare[oc] <= 0: continue
                                if len(ncol) < 16:
                                    for ins in range(len(ncol) + 1):
                                        if can_ins(ncol, nf, ins):
                                            moves.append(("PXPC", c, f, idx, nf, ins, t, PT_NONE, -1, -1, 0))
                                if can_rp and self.can_prom_cap[c][nf]:
                                    if (t == PT_LB and not plt) or (t == PT_DB and plt): continue
                                    for pr in range(5):
                                        if (pr == PT_LB and not plt) or (pr == PT_DB and plt): continue
                                        if pcnt_cur[c][pr] >= gcnt[c][pr] and spare[c] <= 0: continue
                                        moves.append(("PXPC_PROM", c, f, idx, nf, -1, t, pr, -1, -1, npre))
                        # PXPROMP & PXPROMP_PROM (pop ANY movable oc pawn in extreme oc run of pf!)
                        if spare[oc] > 0:
                            for pf in range(8):
                                if not self.can_prom_fwd[oc][pf]: continue
                                pcol = cols_cur[pf]
                                if not pcol: continue
                                o_iter = range(len(pcol) - 1, -1, -1) if oc == WHITE else range(len(pcol))
                                for oidx in o_iter:
                                    if (WHITE if pcol[oidx] < 8 else BLACK) != oc: break
                                    if not can_move(pcol, pf, oidx): continue
                                    eff_i = idx - (1 if pf == f and oidx < idx else 0)
                                    eff_n = len(col) - (1 if pf == f else 0)
                                    crp2 = chess.square(f, 6 if c == WHITE else 1) not in info["blocked"]
                                    npre2 = (eff_n - 1 - eff_i) if c == WHITE else eff_i
                                    if crp2 and npre2 > 0:
                                        if not self.can_prom_fwd[c][f]: crp2 = False
                                        elif c == WHITE and any(col[k] >= 8 for k in range(idx + 1, len(col)) if not (pf == f and k == oidx)): crp2 = False
                                        elif c == BLACK and any(col[k] < 8 for k in range(idx) if not (pf == f and k == oidx)): crp2 = False
                                    for df in (-1, 1):
                                        nf = f + df
                                        if not (0 <= nf < 8): continue
                                        eff_nn = len(cols_cur[nf]) - (1 if pf == nf else 0)
                                        if eff_nn < 16:
                                            for ins in range(eff_nn + 1):
                                                if ins == 0 and info["unmoved"][WHITE][nf]: continue
                                                if ins == eff_nn and info["unmoved"][BLACK][nf]: continue
                                                moves.append(("PXPROMP", c, f, idx, nf, ins, PT_P, PT_NONE, pf, oidx, 0))
                                        psq = chess.square(nf, 7 if c == WHITE else 0); plt = is_light(psq)
                                        if crp2 and self.can_prom_cap[c][nf]:
                                            for pr in range(5):
                                                if (pr == PT_LB and not plt) or (pr == PT_DB and plt): continue
                                                if pcnt_cur[c][pr] >= gcnt[c][pr] and spare[c] <= 0: continue
                                                moves.append(("PXPROMP_PROM", c, f, idx, nf, -1, PT_P, pr, pf, oidx, npre2))
                for f in range(8):
                    col = cols_cur[f]
                    for idx, pid in enumerate(col):
                        if not can_move(col, f, idx): continue
                        oc = WHITE if pid < 8 else BLACK; c = 1 - oc
                        if rc_cur[oc] > 0 and spare[oc] > 0:
                            moves.append(("PCXP", c, -1, -1, f, idx, PT_P, PT_NONE, -1, -1, 0))
            if not any(inc):
                for c in (WHITE, BLACK):
                    oc = 1 - c
                    if rc_cur[oc] <= 0: continue
                    for t in range(5):
                        key = c * 5 + t
                        if only_pxp and key < last_pxp: continue
                        if pcnt_cur[oc][t] <= (info["min_rooks"][oc] if t == PT_R else 0): continue
                        if pcnt_cur[oc][t] <= gcnt[oc][t] and spare[oc] <= 0: continue
                        moves.append(("PCXPC", c, -1, -1, -1, -1, t, PT_NONE, -1, -1, 0))

            for m in moves:
                kind, color, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
                oc = 1 - color
                nc = [list(x) for x in cols_cur]
                np = [list(pcnt_cur[0]), list(pcnt_cur[1])]
                nrc = [rc_cur[0], rc_cur[1]]
                npxp = [list(pxp_cur[0]), list(pxp_cur[1])]
                n_only = only_pxp; n_lpxp = last_pxp

                if opf >= 0:
                    nc[opf].pop(opi)
                    np[oc][PT_P] -= 1
                else:
                    np[oc][taken] -= 1
                nrc[oc] -= 1

                if ff >= 0:
                    adj = fi - (1 if opf == ff and opi < fi else 0)
                    mpid = nc[ff].pop(adj)
                    if prom != PT_NONE:
                        np[color][prom] += 1; np[color][PT_P] -= 1
                    elif kind == "PXP":
                        nc[tf][ti] = mpid
                    else:
                        nc[tf].insert(ti, mpid)
                elif kind == "PCXP":
                    nc[tf].pop(ti)
                elif kind == "PCXPC":
                    n_only = True; n_lpxp = color * 5 + taken; npxp[color][taken] += 1

                npath = non_pxp_path if kind == "PCXPC" else (non_pxp_path + [m])
                r = dfs([tuple(x) for x in nc], np, nrc, rm_cur - 1, n_only, n_lpxp, npath, npxp)
                if r == 2: return 2
                if r == 1: any_valid = True

            if not any_valid:
                if len(ht_no_kernel) < 2000000:
                    ht_no_kernel.add(ckey)
                return 0
            return 1

        dfs(cols, pcnt, rem_caps, rem_moves, False, -1, [], forced_pxp)
        if aborted:
            return False, nodes, total_kernels, f"Independent Python verifier hit budget (nodes={nodes}, kernels={total_kernels})"
        if survivor:
            return False, nodes, total_kernels, "COUNTEREXAMPLE: Independent Python verifier found a SURVIVING kernel!"
        return True, nodes, total_kernels, f"Independently exhausted {total_kernels} kernels ({nodes} nodes), 0 survivors"


def validate_witness_structure(cert: dict) -> tuple[bool, str]:
    """Validate structural integrity of emitted obstruction witnesses."""
    for rc in cert.get("refuted_classes", []):
        ob = rc.get("obstruction", {})
        rsn = ob.get("reason")
        if rsn == "TEMPORAL_CYCLE":
            cyc = ob.get("cycle", [])
            if not cyc:
                return False, "Empty TEMPORAL_CYCLE witness"
            if not any(e.get("strict") for e in cyc):
                return False, "TEMPORAL_CYCLE has no strict edge"
            for i in range(len(cyc)):
                if cyc[i]["to"] != cyc[(i + 1) % len(cyc)]["from"]:
                    return False, f"Broken TEMPORAL_CYCLE chain at edge {i}"
        elif rsn == "SPACE_TIME_CAGE_ENTRY":
            if not ob.get("component") and not ob.get("detail"):
                return False, "Empty SPACE_TIME_CAGE_ENTRY witness"
        elif rsn == "PROM_TYPE_MATCHING_UNSAT":
            if ob.get("max_flow", 0) >= ob.get("required_flow", 1) and "detail" not in ob:
                return False, "Invalid PROM_TYPE_MATCHING_UNSAT flow counts"
    return True, "witness structure OK"


def verify_single_cert(fen4: str, cert: dict, max_py_nodes: int, max_py_kernels: int, depth: int = 0) -> tuple[bool, str]:
    if cert is None or not isinstance(cert, dict):
        return False, "Missing certificate object"
    if depth > 2:
        return False, "Excessive recursion depth"
    try:
        b = parse_fen4(fen4)
    except Exception as e:
        return False, f"Invalid FEN4: {e}"
    if is_start_pos(b):
        return False, "REJECTED: starting position S0 cannot be illegal!"

    info = analyze_board(b)
    ctype = cert.get("type")

    if ctype == "STATIC_D1":
        rule = check_static_d1_independent(b, info)
        if rule is None:
            return False, f"REJECTED: position passed independent D1/N1/N2 check (claimed {cert.get('rule_id')})"
        return True, f"STATIC_D1 verified ({rule})"

    if ctype == "FORCED_SEALED_PROM_ROUTING":
        return verify_layer1_cert(b, info, cert)

    if ctype == "RETRO_1PLY":
        preds, hit_start = gen_all_retro_predecessors_py(b)
        if hit_start:
            return False, "REJECTED: S0 is a legal 1-ply predecessor!"
        children = cert.get("children", [])
        if cert.get("predecessor_count") != len(children):
            return False, "predecessor_count mismatch"
        child_map = {ch["pred_fen4"]: ch for ch in children}
        missing = [pf for pf, _ in preds if pf not in child_map]
        if missing:
            return False, f"REJECTED: {len(missing)} legal 1-ply predecessor(s) missing from certificate: {missing[:3]}"
        sub_notes = []
        for pf, _ in preds:
            ch = child_map[pf]
            if ch.get("verdict") != "ILLEGAL":
                return False, f"Child {pf} is not ILLEGAL"
            ok, msg = verify_single_cert(pf, ch.get("certificate"), max_py_nodes, max_py_kernels, depth + 1)
            if not ok:
                return False, f"Child {pf} failed verification: {msg}"
            sub_notes.append(f"{pf} -> {msg}")
        return True, f"RETRO_1PLY verified ({len(preds)}/complete C9-safe preds: " + "; ".join(sub_notes) + ")"

    if ctype == "KERNEL_EXHAUSTION":
        st = cert.get("stats", {})
        if st.get("aborted", True) is not False:
            return False, "REJECTED: aborted certificate cannot prove illegality!"
        # Verify blocked squares & material match python-chess independently
        exp_blk = sorted(chess.square_name(s) for s in info["blocked"])
        got_blk = sorted(cert.get("blocked_squares", []))
        if exp_blk != got_blk:
            return False, f"BLOCKED mismatch: expected {exp_blk}, got {got_blk}"
        mat = cert.get("material", {})
        if mat.get("w_tot") != info["tot"][WHITE] or mat.get("b_tot") != info["tot"][BLACK]:
            return False, "Material total mismatch"
        ok_w, msg_w = validate_witness_structure(cert)
        if not ok_w:
            return False, msg_w
        # Independent clean-room kernel exhaustion + refutation in pure Python!
        kv = PyKernelVerifier(b, info)
        ok_k, py_nodes, py_kernels, msg_k = kv.verify_all_kernels_exhausted(max_py_nodes, max_py_kernels)
        if not ok_k:
            return False, msg_k
        if py_kernels != st.get("total_kernels"):
            return False, f"Kernel count mismatch: C++={st.get('total_kernels')} vs clean-room Python={py_kernels}"
        return True, f"KERNEL_EXHAUSTION verified ({msg_k}; C++==Python={py_kernels} kernels exact match)"

    return False, f"Unknown certificate type: {ctype!r}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Independent clean-room verifier for cert039-v1 certificates.")
    ap.add_argument("--certs", required=True, help="Path to certs.json emitted by certify.py.")
    ap.add_argument("--out", default=None, help="Optional verification report output text file.")
    ap.add_argument("--strict-all-illegal", action="store_true", help="Fail if any entry has verdict != ILLEGAL.")
    ap.add_argument("--max-py-nodes", type=int, default=10000000, help="Node limit for clean-room Python re-verification.")
    ap.add_argument("--max-py-kernels", type=int, default=50000, help="Kernel limit for clean-room Python re-verification.")
    args = ap.parse_args()

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
        except Exception:
            pass

    t0 = time.perf_counter()
    try:
        doc = json.loads(Path(args.certs).read_text(encoding="utf-8-sig"))
    except Exception as e:
        print(f"ERROR: invalid JSON in {args.certs}: {e}", file=sys.stderr)
        return 1
    if not isinstance(doc, dict) or doc.get("schema_version") != "cert039-v1":
        print(f"ERROR: unsupported or malformed cert039-v1 root object", file=sys.stderr)
        return 1
    results = doc.get("results")
    if not isinstance(results, list):
        print("ERROR: missing or non-list 'results' field", file=sys.stderr)
        return 1
    if args.strict_all_illegal and len(results) == 0:
        print("ERROR: --strict-all-illegal requires at least one result entry", file=sys.stderr)
        return 1
    n_pass = 0
    n_fail = 0
    n_unknown = 0
    lines = []

    for item in results:
        idx = item.get("index")
        tag = item.get("label") or f"#{idx}"
        fen4 = item.get("fen4", "")
        verdict = item.get("verdict")
        t1 = time.perf_counter()
        if verdict == "UNKNOWN":
            n_unknown += 1
            if args.strict_all_illegal:
                n_fail += 1
                lines.append(f"[{tag:>6}] FAIL | expected ILLEGAL, got UNKNOWN ({item.get('reason')}) | {fen4}")
            else:
                lines.append(f"[{tag:>6}] SKIP | UNKNOWN ({item.get('reason')}) | {fen4}")
            continue
        if verdict != "ILLEGAL":
            n_fail += 1
            lines.append(f"[{tag:>6}] FAIL | invalid verdict {verdict!r} | {fen4}")
            continue

        ok, msg = verify_single_cert(fen4, item.get("certificate"), args.max_py_nodes, args.max_py_kernels)
        dt = (time.perf_counter() - t1) * 1000.0
        if ok:
            n_pass += 1
            lines.append(f"[{tag:>6}] PASS | {dt:8.1f} ms | {msg} | {fen4}")
        else:
            n_fail += 1
            lines.append(f"[{tag:>6}] FAIL | {dt:8.1f} ms | {msg} | {fen4}")

    elapsed = time.perf_counter() - t0
    header = f"verify_cert.py: total={len(results)} verified_illegal={n_pass} unknown={n_unknown} failed={n_fail} elapsed={elapsed:.3f}s"
    report = header + "\n" + "-" * 110 + "\n" + "\n".join(lines) + "\n"
    sys.stdout.write(report)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
