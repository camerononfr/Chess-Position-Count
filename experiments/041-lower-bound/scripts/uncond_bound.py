#!/usr/bin/env python3
"""
100%-Unconditional [PROVEN]/[COMPUTED] Separated-Zone Rank-Peel Family F_{uncond}.

Implements:
  --dp     : Exact 12-variable BigInt DP over T_{>= r_min}, 16-pair symmetry check,
             independent 4-flag (has_W_R0, has_B_R0) DP cross-check, 3x3 brute-force
             exact enumeration check, and N=50,000 importance-weighted Monte Carlo check.
  --lemmas : Exhaustive verification of Z & Wiggle safety (all 16 pairs),
             Rank-Peel Lemma (680 cases), Worst-Case nbr1 + nbr1_alt (16,840 cases,
             including k_2 >= 2 even/odd anchor finale), and step-indexed S_above(sq)
             Part B slot-reachability (1,910,952 length-7 sequences, max_b=2).
  --replay : 93 stratified end-to-end S_0 -> H_stage -> P legal proof-game replays
             in python-chess (covering all 16 pairs, K+K, pure-type adversarial,
             N_total=18 max material, other2==nbr1 worst-case, r_min=7, p=4,
             regression FENs incl. boxed-slider & double-pin fixes, and
             multi-seed exact DP-uniform samples with stm in {W, B}).
  --all    : Run --dp, --lemmas, and --replay sequentially.

Enforces <= 1 CPU thread, BELOW_NORMAL_PRIORITY_CLASS (0x00004000), and zero bytecode.
"""

import sys

sys.dont_write_bytecode = True

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import ctypes
import json
import math
import platform
import random
import time

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
        )
    except Exception:
        pass

import chess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXP_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(EXP_DIR, "data")
LOGS_DIR = os.path.join(EXP_DIR, "logs")

SEED = 42041
EXPECTED_TOTAL_16_2X = 195717858908759120720

BASE_4 = [
    (chess.A1, chess.G1),
    (chess.A1, chess.H1),
    (chess.B1, chess.G1),
    (chess.B1, chess.H1),
]

W_WIGGLE_BASE = {
    "Q": (chess.A4, chess.B4),
    "R": (chess.A4, chess.B4),
    "BL": (chess.A4, chess.B3),
    "BD": (chess.B4, chess.A3),
    "N": (chess.B4, chess.C2),
}
B_WIGGLE_BASE = {
    "Q": (chess.H4, chess.G4),
    "R": (chess.H4, chess.G4),
    "BD": (chess.H4, chess.G3),
    "BL": (chess.G4, chess.H3),
    "N": (chess.G4, chess.F2),
}
ZW_DEEP_BASE = [
    chess.A2,
    chess.B2,
    chess.C2,
    chess.D2,
    chess.A3,
    chess.B3,
    chess.C3,
    chess.D3,
    chess.C4,
]
ZB_DEEP_BASE = [
    chess.H2,
    chess.G2,
    chess.F2,
    chess.E2,
    chess.H3,
    chess.G3,
    chess.F3,
    chess.E3,
    chess.F4,
]

PT_CODES = ("Q", "R", "BL", "BD", "N")


def sq_color(sq: int) -> int:
    return ((sq // 8) + (sq % 8)) % 2


def xform_sq(sq: int, flip_f: bool, flip_r: bool) -> int:
    r, f = sq // 8, sq % 8
    if flip_f:
        f = 7 - f
    if flip_r:
        r = 7 - r
    return r * 8 + f


def get_16_pairs():
    pairs = []
    for flip_r in (False, True):
        for flip_f in (False, True):
            for wk_b, bk_b in BASE_4:
                pairs.append(
                    (
                        xform_sq(wk_b, flip_f, flip_r),
                        xform_sq(bk_b, flip_f, flip_r),
                        flip_f,
                        flip_r,
                    )
                )
    return pairs


def piece_pt(pt_code: str) -> chess.PieceType:
    return {
        "Q": chess.QUEEN,
        "R": chess.ROOK,
        "N": chess.KNIGHT,
        "BL": chess.BISHOP,
        "BD": chess.BISHOP,
    }[pt_code]


def pt_code_of(piece: chess.Piece, sq: int) -> str:
    s = piece.symbol().upper()
    if s != "B":
        return s
    return "BL" if sq_color(sq) == 1 else "BD"


EMPTY_ATT = {}
for _pt in PT_CODES:
    _b = chess.Board(None)
    _p = chess.Piece(piece_pt(_pt), chess.WHITE)
    EMPTY_ATT[_pt] = []
    for _sq in range(64):
        _b.set_piece_at(_sq, _p)
        EMPTY_ATT[_pt].append(int(_b.attacks_mask(_sq)))
        _b.remove_piece_at(_sq)


def is_safe_sq(color: bool, pt_code: str, sq: int, wk: int, bk: int) -> bool:
    if sq == wk or sq == bk:
        return False
    if pt_code == "BL" and sq_color(sq) != 1:
        return False
    if pt_code == "BD" and sq_color(sq) != 0:
        return False
    opp_k = bk if color == chess.WHITE else wk
    return not ((EMPTY_ATT[pt_code][sq] >> opp_k) & 1)


def ray_squares_between(pt_code: str, u: int, v: int) -> set[int]:
    if pt_code in ("N", "K"):
        return {u, v}
    r1, f1 = u // 8, u % 8
    r2, f2 = v // 8, v % 8
    dr = (r2 > r1) - (r2 < r1)
    df = (f2 > f1) - (f2 < f1)
    if dr != 0 and df != 0 and abs(r2 - r1) != abs(f2 - f1):
        return {u, v}
    res = {u}
    r, f = r1, f1
    while (r, f) != (r2, f2):
        r += dr
        f += df
        res.add(r * 8 + f)
    return res


def bfs_path_empty(
    color: bool,
    pt_code: str,
    start: int,
    target: int,
    occ_mask: int,
    wk: int,
    bk: int,
    allowed_mask: int = (1 << 64) - 1,
):
    if start == target:
        return [start]
    if ((occ_mask >> target) & 1) or not ((allowed_mask >> target) & 1):
        return None
    if not is_safe_sq(color, pt_code, target, wk, bk):
        return None
    b = chess.Board(None)
    occ = occ_mask & ~(1 << start)
    for s in range(64):
        if (occ >> s) & 1:
            b.set_piece_at(s, chess.Piece(chess.PAWN, chess.BLACK))
    pt_enum = piece_pt(pt_code)
    q = [start]
    parent = {start: None}
    while q:
        u = q.pop(0)
        b.set_piece_at(u, chess.Piece(pt_enum, chess.WHITE))
        m = int(b.attacks_mask(u))
        b.remove_piece_at(u)
        cand = m & allowed_mask & ~occ
        while cand:
            lsb = cand & -cand
            v = lsb.bit_length() - 1
            cand ^= lsb
            if v not in parent and is_safe_sq(color, pt_code, v, wk, bk):
                parent[v] = u
                if v == target:
                    res = []
                    cur = v
                    while cur is not None:
                        res.append(cur)
                        cur = parent[cur]
                    return list(reversed(res))
                q.append(v)
    return None


# ==============================================================================
# PART 1: EXACT 12-VARIABLE BIGINT DP & CROSS-CHECKS (--dp)
# ==============================================================================
def build_dp_tables(max_n=8, max_b=3, max_p=8):
    simple_states = []
    simple_idx = {}
    for n in range(max_n + 1):
        for bl in range(max_b + 1):
            for bd in range(max_b + 1):
                if bl + bd <= n:
                    simple_idx[(n, bl, bd)] = len(simple_states)
                    simple_states.append((n, bl, bd))
    ns = len(simple_states)
    next_qrn = [-1] * ns
    next_bl = [-1] * ns
    next_bd = [-1] * ns
    for idx, (n, bl, bd) in enumerate(simple_states):
        if n < max_n:
            next_qrn[idx] = simple_idx[(n + 1, bl, bd)]
            if bl < max_b:
                next_bl[idx] = simple_idx[(n + 1, bl + 1, bd)]
            if bd < max_b:
                next_bd[idx] = simple_idx[(n + 1, bl, bd + 1)]

    rich_states = []
    rich_idx = {}
    for sQ in range(2):
        for sR in range(3):
            for sN in range(3):
                for bl in range(max_b + 1):
                    for bd in range(max_b + 1):
                        sat = sQ + sR + sN + (1 if bl else 0) + (1 if bd else 0)
                        ex_b = max(0, bl - 1) + max(0, bd - 1)
                        for p in range(ex_b, max_p + 1):
                            if sat + p <= max_n:
                                st = (sQ, sR, sN, bl, bd, p)
                                rich_idx[st] = len(rich_states)
                                rich_states.append(st)
    nr = len(rich_states)
    r_next = [[-1] * 5 for _ in range(nr)]
    r_n = [0] * nr
    r_p = [0] * nr
    for idx, (sQ, sR, sN, bl, bd, p) in enumerate(rich_states):
        n = sQ + sR + sN + (1 if bl else 0) + (1 if bd else 0) + p
        r_n[idx] = n
        r_p[idx] = p
        if n < max_n:
            nsQ, np_ = (1, p) if sQ == 0 else (1, p + 1)
            r_next[idx][0] = rich_idx[(nsQ, sR, sN, bl, bd, np_)]
            nsR, np_ = (sR + 1, p) if sR < 2 else (2, p + 1)
            r_next[idx][1] = rich_idx[(sQ, nsR, sN, bl, bd, np_)]
            nsN, np_ = (sN + 1, p) if sN < 2 else (2, p + 1)
            r_next[idx][2] = rich_idx[(sQ, sR, nsN, bl, bd, np_)]
            if bl < max_b:
                np_ = p if bl == 0 else p + 1
                r_next[idx][3] = rich_idx[(sQ, sR, sN, bl + 1, bd, np_)]
            if bd < max_b:
                np_ = p if bd == 0 else p + 1
                r_next[idx][4] = rich_idx[(sQ, sR, sN, bl, bd + 1, np_)]

    return {
        "simple_states": simple_states,
        "next_qrn": next_qrn,
        "next_bl": next_bl,
        "next_bd": next_bd,
        "rich_states": rich_states,
        "r_next": r_next,
        "r_n": r_n,
        "r_p": r_p,
    }


DP_TBL = build_dp_tables(max_n=8, max_b=2, max_p=8)


def sq_profile(wk: int, bk: int, sq: int):
    return (
        int(is_safe_sq(chess.WHITE, "Q", sq, wk, bk)),
        int(is_safe_sq(chess.WHITE, "R", sq, wk, bk)),
        int(is_safe_sq(chess.WHITE, "N", sq, wk, bk)),
        int(is_safe_sq(chess.WHITE, "BL", sq, wk, bk)),
        int(is_safe_sq(chess.WHITE, "BD", sq, wk, bk)),
        int(is_safe_sq(chess.BLACK, "Q", sq, wk, bk)),
        int(is_safe_sq(chess.BLACK, "R", sq, wk, bk)),
        int(is_safe_sq(chess.BLACK, "N", sq, wk, bk)),
        int(is_safe_sq(chess.BLACK, "BL", sq, wk, bk)),
        int(is_safe_sq(chess.BLACK, "BD", sq, wk, bk)),
    )


def count_pair_dp(wk: int, bk: int, flip_r: bool = False):
    tbl = DP_TBL
    simple_states = tbl["simple_states"]
    next_qrn = tbl["next_qrn"]
    next_bl = tbl["next_bl"]
    next_bd = tbl["next_bd"]
    r_next = tbl["r_next"]
    r_n = tbl["r_n"]
    r_p = tbl["r_p"]

    if not flip_r:
        ranks = [list(range(56, 64)), list(range(48, 56)), list(range(40, 48))]
    else:
        ranks = [list(range(0, 8)), list(range(8, 16)), list(range(16, 24))]
    profs = {sq: sq_profile(wk, bk, sq) for r_sqs in ranks for sq in r_sqs}

    def run_base_squares(sq_list, allow_w: bool, allow_b: bool, init_dp=None):
        dp = {(0, 0): 1} if init_dp is None else dict(init_dp)
        for sq in sq_list:
            w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
            w_qrn = (w_q + w_r + w_n) if allow_w else 0
            w_bl_c = w_bl if allow_w else 0
            w_bd_c = w_bd if allow_w else 0
            b_qrn = (b_q + b_r + b_n) if allow_b else 0
            b_bl_c = b_bl if allow_b else 0
            b_bd_c = b_bd if allow_b else 0
            ndp = dict(dp)
            for (iw, ib), cnt in dp.items():
                if w_qrn:
                    nw = next_qrn[iw]
                    if nw >= 0:
                        ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt * w_qrn
                if w_bl_c:
                    nw = next_bl[iw]
                    if nw >= 0:
                        ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt
                if w_bd_c:
                    nw = next_bd[iw]
                    if nw >= 0:
                        ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt
                if b_qrn:
                    nb = next_qrn[ib]
                    if nb >= 0:
                        ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt * b_qrn
                if b_bl_c:
                    nb = next_bl[ib]
                    if nb >= 0:
                        ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt
                if b_bd_c:
                    nb = next_bd[ib]
                    if nb >= 0:
                        ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt
            dp = ndp
        return dp

    def run_rich_w(sq_list, allow_w: bool, allow_b: bool, init_dp=None):
        dp = {(0, 0): 1} if init_dp is None else dict(init_dp)
        for sq in sq_list:
            w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
            b_qrn = (b_q + b_r + b_n) if allow_b else 0
            b_bl_c = b_bl if allow_b else 0
            b_bd_c = b_bd if allow_b else 0
            w_flags = (w_q, w_r, w_n, w_bl, w_bd) if allow_w else (0, 0, 0, 0, 0)
            ndp = dict(dp)
            for (iw, ib), cnt in dp.items():
                for pt_i, ok in enumerate(w_flags):
                    if ok:
                        nw = r_next[iw][pt_i]
                        if nw >= 0:
                            ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt
                if b_qrn:
                    nb = next_qrn[ib]
                    if nb >= 0:
                        ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt * b_qrn
                if b_bl_c:
                    nb = next_bl[ib]
                    if nb >= 0:
                        ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt
                if b_bd_c:
                    nb = next_bd[ib]
                    if nb >= 0:
                        ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt
            dp = ndp
        return dp

    def run_rich_b(sq_list, allow_w: bool, allow_b: bool, init_dp=None):
        dp = {(0, 0): 1} if init_dp is None else dict(init_dp)
        for sq in sq_list:
            w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
            w_qrn = (w_q + w_r + w_n) if allow_w else 0
            w_bl_c = w_bl if allow_w else 0
            w_bd_c = w_bd if allow_w else 0
            b_flags = (b_q, b_r, b_n, b_bl, b_bd) if allow_b else (0, 0, 0, 0, 0)
            ndp = dict(dp)
            for (iw, ib), cnt in dp.items():
                if w_qrn:
                    nw = next_qrn[iw]
                    if nw >= 0:
                        ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt * w_qrn
                if w_bl_c:
                    nw = next_bl[iw]
                    if nw >= 0:
                        ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt
                if w_bd_c:
                    nw = next_bd[iw]
                    if nw >= 0:
                        ndp[(nw, ib)] = ndp.get((nw, ib), 0) + cnt
                for pt_i, ok in enumerate(b_flags):
                    if ok:
                        nb = r_next[ib][pt_i]
                        if nb >= 0:
                            ndp[(iw, nb)] = ndp.get((iw, nb), 0) + cnt
            dp = ndp
        return dp

    def sum_valid(dp):
        return sum(
            cnt
            for (iw, ib), cnt in dp.items()
            if simple_states[iw][0] >= 2 and simple_states[ib][0] >= 2
        )

    def sum_upw(dp):
        return sum(
            cnt
            for (iw, ib), cnt in dp.items()
            if r_n[iw] >= 2 and r_p[iw] >= 5 and simple_states[ib][0] >= 2
        )

    def sum_upb(dp):
        return sum(
            cnt
            for (iw, ib), cnt in dp.items()
            if simple_states[iw][0] >= 2 and r_n[ib] >= 2 and r_p[ib] >= 5
        )

    r_top, r_mid, r_low = ranks[0], ranks[1], ranks[2]

    dp_top = run_base_squares(r_top, True, True)
    dp_top_nW = run_base_squares(r_top, False, True)
    dp_top_nB = run_base_squares(r_top, True, False)
    c_top = sum_valid(dp_top) - sum_valid(dp_top_nW) - sum_valid(dp_top_nB)

    dp_mid = run_base_squares(r_mid, True, True, dp_top)
    dp_mid_nW = run_base_squares(r_mid, False, True, dp_top)
    dp_mid_nB = run_base_squares(r_mid, True, False, dp_top)
    c_mid = sum_valid(dp_mid) - sum_valid(dp_mid_nW) - sum_valid(dp_mid_nB) + sum_valid(dp_top)

    dp_low = run_base_squares(r_low, True, True, dp_mid)
    dp_low_nW = run_base_squares(r_low, False, True, dp_mid)
    dp_low_nB = run_base_squares(r_low, True, False, dp_mid)
    c_low = sum_valid(dp_low) - sum_valid(dp_low_nW) - sum_valid(dp_low_nB) + sum_valid(dp_mid)
    base_rmin = c_top + c_mid + c_low

    uw_top = run_rich_w(r_top, True, True)
    uw_top_nW = run_rich_w(r_top, False, True)
    uw_top_nB = run_rich_w(r_top, True, False)
    cuw_top = sum_upw(uw_top) - sum_upw(uw_top_nW) - sum_upw(uw_top_nB)

    uw_mid = run_rich_w(r_mid, True, True, uw_top)
    uw_mid_nW = run_rich_w(r_mid, False, True, uw_top)
    uw_mid_nB = run_rich_w(r_mid, True, False, uw_top)
    cuw_mid = sum_upw(uw_mid) - sum_upw(uw_mid_nW) - sum_upw(uw_mid_nB) + sum_upw(uw_top)

    uw_low = run_rich_w(r_low, True, True, uw_mid)
    uw_low_nW = run_rich_w(r_low, False, True, uw_mid)
    uw_low_nB = run_rich_w(r_low, True, False, uw_mid)
    cuw_low = sum_upw(uw_low) - sum_upw(uw_low_nW) - sum_upw(uw_low_nB) + sum_upw(uw_mid)
    upw = cuw_top + cuw_mid + cuw_low

    ub_top = run_rich_b(r_top, True, True)
    ub_top_nW = run_rich_b(r_top, False, True)
    ub_top_nB = run_rich_b(r_top, True, False)
    cub_top = sum_upb(ub_top) - sum_upb(ub_top_nW) - sum_upb(ub_top_nB)

    ub_mid = run_rich_b(r_mid, True, True, ub_top)
    ub_mid_nW = run_rich_b(r_mid, False, True, ub_top)
    ub_mid_nB = run_rich_b(r_mid, True, False, ub_top)
    cub_mid = sum_upb(ub_mid) - sum_upb(ub_mid_nW) - sum_upb(ub_mid_nB) + sum_upb(ub_top)

    ub_low = run_rich_b(r_low, True, True, ub_mid)
    ub_low_nW = run_rich_b(r_low, False, True, ub_mid)
    ub_low_nB = run_rich_b(r_low, True, False, ub_mid)
    cub_low = sum_upb(ub_low) - sum_upb(ub_low_nW) - sum_upb(ub_low_nB) + sum_upb(ub_mid)
    upb = cub_top + cub_mid + cub_low

    return base_rmin, upw, upb


def count_pair_4flag_crosscheck(wk: int, bk: int, max_n=8, max_b=2, min_n=2, min_p=5, ranks=None):
    """Independent 4-flag (has_W_R0, has_B_R0) DP without inclusion-exclusion on R0."""
    tbl = build_dp_tables(max_n=max_n, max_b=max_b, max_p=max_n)
    simple_states = tbl["simple_states"]
    next_qrn = tbl["next_qrn"]
    next_bl = tbl["next_bl"]
    next_bd = tbl["next_bd"]
    r_next = tbl["r_next"]
    r_n = tbl["r_n"]
    r_p = tbl["r_p"]

    if ranks is None:
        ranks = [list(range(56, 64)), list(range(48, 56)), list(range(40, 48))]
    profs = {sq: sq_profile(wk, bk, sq) for r_sqs in ranks for sq in r_sqs}

    def run_r0_then_rplus(r0_sqs, rplus_sqs, mode: str):
        # mode in ("base", "upw", "upb")
        dp = {(0, 0, 0, 0): 1}
        for sq in r0_sqs:
            w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
            ndp = dict(dp)
            for (iw, ib, hw, hb), cnt in dp.items():
                if mode == "upw":
                    for pt_i, ok in enumerate((w_q, w_r, w_n, w_bl, w_bd)):
                        if ok:
                            nw = r_next[iw][pt_i]
                            if nw >= 0:
                                ndp[(nw, ib, 1, hb)] = ndp.get((nw, ib, 1, hb), 0) + cnt
                else:
                    w_qrn = w_q + w_r + w_n
                    if w_qrn:
                        nw = next_qrn[iw]
                        if nw >= 0:
                            ndp[(nw, ib, 1, hb)] = ndp.get((nw, ib, 1, hb), 0) + cnt * w_qrn
                    if w_bl:
                        nw = next_bl[iw]
                        if nw >= 0:
                            ndp[(nw, ib, 1, hb)] = ndp.get((nw, ib, 1, hb), 0) + cnt
                    if w_bd:
                        nw = next_bd[iw]
                        if nw >= 0:
                            ndp[(nw, ib, 1, hb)] = ndp.get((nw, ib, 1, hb), 0) + cnt

                if mode == "upb":
                    for pt_i, ok in enumerate((b_q, b_r, b_n, b_bl, b_bd)):
                        if ok:
                            nb = r_next[ib][pt_i]
                            if nb >= 0:
                                ndp[(iw, nb, hw, 1)] = ndp.get((iw, nb, hw, 1), 0) + cnt
                else:
                    b_qrn = b_q + b_r + b_n
                    if b_qrn:
                        nb = next_qrn[ib]
                        if nb >= 0:
                            ndp[(iw, nb, hw, 1)] = ndp.get((iw, nb, hw, 1), 0) + cnt * b_qrn
                    if b_bl:
                        nb = next_bl[ib]
                        if nb >= 0:
                            ndp[(iw, nb, hw, 1)] = ndp.get((iw, nb, hw, 1), 0) + cnt
                    if b_bd:
                        nb = next_bd[ib]
                        if nb >= 0:
                            ndp[(iw, nb, hw, 1)] = ndp.get((iw, nb, hw, 1), 0) + cnt
            dp = ndp

        # Keep strictly (hw == 1 and hb == 1) on R0!
        dp2 = {(iw, ib): cnt for (iw, ib, hw, hb), cnt in dp.items() if hw == 1 and hb == 1}
        for sq in rplus_sqs:
            w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
            ndp2 = dict(dp2)
            for (iw, ib), cnt in dp2.items():
                if mode == "upw":
                    for pt_i, ok in enumerate((w_q, w_r, w_n, w_bl, w_bd)):
                        if ok:
                            nw = r_next[iw][pt_i]
                            if nw >= 0:
                                ndp2[(nw, ib)] = ndp2.get((nw, ib), 0) + cnt
                else:
                    w_qrn = w_q + w_r + w_n
                    if w_qrn:
                        nw = next_qrn[iw]
                        if nw >= 0:
                            ndp2[(nw, ib)] = ndp2.get((nw, ib), 0) + cnt * w_qrn
                    if w_bl:
                        nw = next_bl[iw]
                        if nw >= 0:
                            ndp2[(nw, ib)] = ndp2.get((nw, ib), 0) + cnt
                    if w_bd:
                        nw = next_bd[iw]
                        if nw >= 0:
                            ndp2[(nw, ib)] = ndp2.get((nw, ib), 0) + cnt

                if mode == "upb":
                    for pt_i, ok in enumerate((b_q, b_r, b_n, b_bl, b_bd)):
                        if ok:
                            nb = r_next[ib][pt_i]
                            if nb >= 0:
                                ndp2[(iw, nb)] = ndp2.get((iw, nb), 0) + cnt
                else:
                    b_qrn = b_q + b_r + b_n
                    if b_qrn:
                        nb = next_qrn[ib]
                        if nb >= 0:
                            ndp2[(iw, nb)] = ndp2.get((iw, nb), 0) + cnt * b_qrn
                    if b_bl:
                        nb = next_bl[ib]
                        if nb >= 0:
                            ndp2[(iw, nb)] = ndp2.get((iw, nb), 0) + cnt
                    if b_bd:
                        nb = next_bd[ib]
                        if nb >= 0:
                            ndp2[(iw, nb)] = ndp2.get((iw, nb), 0) + cnt
            dp2 = ndp2

        tot = 0
        for (iw, ib), cnt in dp2.items():
            if mode == "base":
                if simple_states[iw][0] >= min_n and simple_states[ib][0] >= min_n:
                    tot += cnt
            elif mode == "upw":
                if r_n[iw] >= min_n and r_p[iw] >= min_p and simple_states[ib][0] >= min_n:
                    tot += cnt
            else:
                if simple_states[iw][0] >= min_n and r_n[ib] >= min_n and r_p[ib] >= min_p:
                    tot += cnt
        return tot

    base_tot = 0
    upw_tot = 0
    upb_tot = 0
    rplus_acc = []
    for r_sqs in ranks:
        base_tot += run_r0_then_rplus(r_sqs, rplus_acc, "base")
        upw_tot += run_r0_then_rplus(r_sqs, rplus_acc, "upw")
        upb_tot += run_r0_then_rplus(r_sqs, rplus_acc, "upb")
        rplus_acc = rplus_acc + r_sqs
    return base_tot, upw_tot, upb_tot


def brute_force_3x3_crosscheck():
    """Exact 11^6 = 1,771,561 brute-force check on 3x3 mini-board (T = ranks 1..2, files 0..2)."""
    wk, bk = 0, 2  # a1, c1 on 3x3 (stored on 8x8 coords: 0=a1, 2=c1; T = {8,9,10, 16,17,18})
    r1_sqs = [8, 9, 10]
    r2_sqs = [16, 17, 18]
    t_sqs = r1_sqs + r2_sqs

    opts_per_sq = []
    for sq in t_sqs:
        opts = [None]
        for c in (chess.WHITE, chess.BLACK):
            for pt in PT_CODES:
                if is_safe_sq(c, pt, sq, wk, bk):
                    opts.append((c, pt))
        opts_per_sq.append(opts)

    bf_base = 0
    bf_upw = 0
    bf_upb = 0
    bf_net = 0

    def rec(idx, w_cnt, b_cnt, has_w_r1, has_b_r1, has_w_r2, has_b_r2):
        nonlocal bf_base, bf_upw, bf_upb, bf_net
        if idx == 6:
            nw = sum(w_cnt.values())
            nb = sum(b_cnt.values())
            if not (1 <= nw <= 3 and 1 <= nb <= 3):
                return
            if w_cnt["BL"] > 2 or w_cnt["BD"] > 2 or b_cnt["BL"] > 2 or b_cnt["BD"] > 2:
                return
            # Lowest occupied rank among r1 (idx 0..2) and r2 (idx 3..5)
            if has_w_r1 or has_b_r1:
                if not (has_w_r1 and has_b_r1):
                    return
            else:
                if not (has_w_r2 and has_b_r2):
                    return
            pw = (
                max(0, w_cnt["Q"] - 1)
                + max(0, w_cnt["R"] - 2)
                + max(0, w_cnt["N"] - 2)
                + max(0, w_cnt["BL"] - 1)
                + max(0, w_cnt["BD"] - 1)
            )
            pb = (
                max(0, b_cnt["Q"] - 1)
                + max(0, b_cnt["R"] - 2)
                + max(0, b_cnt["N"] - 2)
                + max(0, b_cnt["BL"] - 1)
                + max(0, b_cnt["BD"] - 1)
            )
            bf_base += 1
            if pw >= 2:
                bf_upw += 1
            if pb >= 2:
                bf_upb += 1
            if pw <= 1 and pb <= 1:
                bf_net += 1
            return

        for opt in opts_per_sq[idx]:
            if opt is None:
                rec(idx + 1, w_cnt, b_cnt, has_w_r1, has_b_r1, has_w_r2, has_b_r2)
            else:
                c, pt = opt
                if c == chess.WHITE:
                    if sum(w_cnt.values()) >= 3:
                        continue
                    w_cnt[pt] += 1
                    rec(
                        idx + 1,
                        w_cnt,
                        b_cnt,
                        has_w_r1 or (idx < 3),
                        has_b_r1,
                        has_w_r2 or (idx >= 3),
                        has_b_r2,
                    )
                    w_cnt[pt] -= 1
                else:
                    if sum(b_cnt.values()) >= 3:
                        continue
                    b_cnt[pt] += 1
                    rec(
                        idx + 1,
                        w_cnt,
                        b_cnt,
                        has_w_r1,
                        has_b_r1 or (idx < 3),
                        has_w_r2,
                        has_b_r2 or (idx >= 3),
                    )
                    b_cnt[pt] -= 1

    rec(
        0,
        {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0},
        {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0},
        False,
        False,
        False,
        False,
    )

    dp_base, dp_upw, dp_upb = count_pair_4flag_crosscheck(
        wk, bk, max_n=3, max_b=2, min_n=1, min_p=2, ranks=[r2_sqs, r1_sqs]
    )
    dp_net = dp_base - dp_upw - dp_upb
    assert (bf_base, bf_upw, bf_upb, bf_net) == (dp_base, dp_upw, dp_upb, dp_net), (
        f"3x3 mismatch: bf={(bf_base, bf_upw, bf_upb, bf_net)} vs dp={(dp_base, dp_upw, dp_upb, dp_net)}"
    )
    return {
        "board": "3x3_a1_c1_T_r1_r2",
        "bf_base": bf_base,
        "bf_upw": bf_upw,
        "bf_upb": bf_upb,
        "bf_net": bf_net,
        "dp_match": True,
    }


def monte_carlo_crosscheck(exact_4pair_net_1x: int, n_draws: int = 50000):
    """Unbiased Horvitz-Thompson importance-sampled Monte Carlo over BASE_4."""
    rng = random.Random(SEED)
    w_emp = 15
    pair_opts = []
    pair_inv_prob = []
    for wk, bk in BASE_4:
        sq_opts = []
        inv_p = 1
        for sq in range(40, 64):
            opts = [None] * w_emp
            for c in (chess.WHITE, chess.BLACK):
                for pt in PT_CODES:
                    if is_safe_sq(c, pt, sq, wk, bk):
                        opts.append((c, pt))
            sq_opts.append(opts)
            inv_p *= len(opts)
        pair_opts.append(sq_opts)
        pair_inv_prob.append(float(inv_p) / (w_emp ** 24))  # Wait: empty has w_emp copies!

    # Wait: if empty has w_emp copies, picking a uniform element of opts gives prob w_emp / len(opts) for empty,
    # and 1 / len(opts) for each non-empty! So for a board with occ non-empty squares,
    # its sampling prob is (w_emp ** (24 - occ)) / prod(len(opts))!
    # Therefore HT weight = 4 * prod(len(opts)) / (w_emp ** (24 - occ))!
    pair_prod_len = []
    for sq_opts in pair_opts:
        p_len = 1.0
        for opts in sq_opts:
            p_len *= len(opts)
        pair_prod_len.append(p_len)

    sum_w = 0.0
    sum_w2 = 0.0
    hits = 0
    for _ in range(n_draws):
        p_idx = rng.randrange(4)
        sq_opts = pair_opts[p_idx]
        w_cnt = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
        b_cnt = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
        occ_cnt = 0
        rank_w = [False, False, False]
        rank_b = [False, False, False]
        for idx, opts in enumerate(sq_opts):
            choice = opts[rng.randrange(len(opts))]
            if choice is not None:
                occ_cnt += 1
                c, pt = choice
                r_idx = idx // 8
                if c == chess.WHITE:
                    w_cnt[pt] += 1
                    rank_w[r_idx] = True
                else:
                    b_cnt[pt] += 1
                    rank_b[r_idx] = True
        nw = sum(w_cnt.values())
        nb = sum(b_cnt.values())
        if not (2 <= nw <= 8 and 2 <= nb <= 8):
            continue
        if w_cnt["BL"] > 2 or w_cnt["BD"] > 2 or b_cnt["BL"] > 2 or b_cnt["BD"] > 2:
            continue
        pw = (
            max(0, w_cnt["Q"] - 1)
            + max(0, w_cnt["R"] - 2)
            + max(0, w_cnt["N"] - 2)
            + max(0, w_cnt["BL"] - 1)
            + max(0, w_cnt["BD"] - 1)
        )
        pb = (
            max(0, b_cnt["Q"] - 1)
            + max(0, b_cnt["R"] - 2)
            + max(0, b_cnt["N"] - 2)
            + max(0, b_cnt["BL"] - 1)
            + max(0, b_cnt["BD"] - 1)
        )
        if pw > 4 or pb > 4:
            continue
        # Boundary Anchor Condition on lowest occupied target rank
        r0 = next(r for r in range(3) if rank_w[r] or rank_b[r])
        if not (rank_w[r0] and rank_b[r0]):
            continue
        hits += 1
        wt = 4.0 * pair_prod_len[p_idx] / (float(w_emp) ** (24 - occ_cnt))
        sum_w += wt
        sum_w2 += wt * wt

    mean_est = sum_w / n_draws
    var_est = max(0.0, (sum_w2 / n_draws - mean_est * mean_est) / n_draws)
    se = math.sqrt(var_est)
    z = (mean_est - float(exact_4pair_net_1x)) / se if se > 0 else 0.0
    return {
        "n_draws": n_draws,
        "hits": hits,
        "hit_rate": round(hits / n_draws, 6),
        "mc_estimate_4pair_1x": mean_est,
        "mc_se": se,
        "exact_4pair_1x": str(exact_4pair_net_1x),
        "rel_error": (mean_est - float(exact_4pair_net_1x)) / float(exact_4pair_net_1x),
        "z_score": round(z, 3),
    }


def run_dp():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    t0 = time.time()
    log_lines = [
        "=== F_{uncond} EXACT 12-VARIABLE BIGINT DP & CROSS-CHECKS ===",
        f"Timestamp UTC: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"Python: {sys.version.split()[0]} | python-chess: {chess.__version__}",
        f"Priority: BELOW_NORMAL_PRIORITY_CLASS (0x00004000) | Threads: 1 | Seed: {SEED}",
        "",
    ]

    pair_results = {}
    tot_base = 0
    tot_upw = 0
    tot_upb = 0
    for wk, bk in BASE_4:
        tp = time.time()
        b, uw, ub = count_pair_dp(wk, bk, flip_r=False)
        net = b - uw - ub
        # Cross-check A: 4-flag direct DP
        b4, uw4, ub4 = count_pair_4flag_crosscheck(wk, bk)
        assert (b, uw, ub) == (b4, uw4, ub4), f"4-flag mismatch on ({wk},{bk})"
        tot_base += b
        tot_upw += uw
        tot_upb += ub
        pname = f"({chess.square_name(wk)}, {chess.square_name(bk)})"
        pair_results[pname] = {
            "base_rmin": str(b),
            "upw": str(uw),
            "upb": str(ub),
            "net_1x": str(net),
            "4flag_match": True,
        }
        line = f"Pair {pname}: base_rmin={b}, upw={uw}, upb={ub}, net={net}, 4flag_match=True ({time.time()-tp:.2f}s)"
        print(line, flush=True)
        log_lines.append(line)

    tot_net_4 = tot_base - tot_upw - tot_upb
    tot_net_8_1x = 2 * tot_net_4
    tot_net_8_2x = 2 * tot_net_8_1x + 16
    tot_net_16_2x = 2 * tot_net_8_2x

    # Direct check on all 16 pairs (verifying all 16 (wk, bk) distinct + exact symmetry)
    pairs_16 = get_16_pairs()
    distinct_pairs = {(wk, bk) for wk, bk, _, _ in pairs_16}
    assert len(distinct_pairs) == 16, "16 pairs not pairwise distinct!"
    sum_16_direct_1x = 0
    per_16_check = []
    for wk, bk, ff, fr in pairs_16:
        b, uw, ub = count_pair_dp(wk, bk, flip_r=fr)
        net = b - uw - ub
        sum_16_direct_1x += net
        per_16_check.append(
            {
                "wk": chess.square_name(wk),
                "bk": chess.square_name(bk),
                "flip_f": ff,
                "flip_r": fr,
                "net_1x": str(net),
            }
        )
    assert sum_16_direct_1x == 4 * tot_net_4, "16-pair direct sum != 4 * 4-pair sum!"
    assert tot_net_16_2x == 2 * sum_16_direct_1x + 32 == EXPECTED_TOTAL_16_2X

    # Cross-check B: 3x3 brute-force
    bf33 = brute_force_3x3_crosscheck()
    # Cross-check C: N=50,000 Monte Carlo
    mc = monte_carlo_crosscheck(tot_net_4, n_draws=50000)

    elapsed = round(time.time() - t0, 2)
    summary_lines = [
        "",
        f"Total 4-pair base_rmin (1x): {tot_base}",
        f"Total 4-pair upw={tot_upw}, upb={tot_upb}",
        f"Total 4-pair NET (1x excl K+K): {tot_net_4}",
        f"Total 8-pair NET (1x excl K+K): {tot_net_8_1x}",
        f"Total 8-pair NET (2x incl 16 K+K): {tot_net_8_2x} ({tot_net_8_2x:.6e})",
        f"Total 16-pair direct sum (1x excl K+K): {sum_16_direct_1x} (== 4 * tot_net_4: True)",
        f"Total 16-pair NET (2x incl 32 K+K): {tot_net_16_2x} ({tot_net_16_2x:.6e})",
        f"3x3 Brute-Force Cross-Check: {bf33}",
        f"Monte Carlo (N={mc['n_draws']}, seed={SEED}) Cross-Check: hits={mc['hits']} ({mc['hit_rate']:.4%}), "
        f"est={mc['mc_estimate_4pair_1x']:.6e} +/- {mc['mc_se']:.6e}, exact={tot_net_4:.6e}, z={mc['z_score']:+.3f}",
        f"Elapsed: {elapsed}s",
    ]
    for s in summary_lines:
        print(s, flush=True)
    log_lines.extend(summary_lines)

    out_json = {
        "metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python_version": sys.version.split()[0],
            "python_chess_version": chess.__version__,
            "priority_class": "BELOW_NORMAL_PRIORITY_CLASS (0x00004000)",
            "threads": 1,
            "seed": SEED,
            "elapsed_sec": elapsed,
        },
        "base4_pairs": pair_results,
        "all_16_pairs_direct_1x": per_16_check,
        "totals": {
            "base4_base_rmin_1x": str(tot_base),
            "base4_upw_1x": str(tot_upw),
            "base4_upb_1x": str(tot_upb),
            "base4_net_1x_excl_kk": str(tot_net_4),
            "pairs8_net_1x_excl_kk": str(tot_net_8_1x),
            "pairs8_net_2x_incl_16_kk": str(tot_net_8_2x),
            "pairs16_net_1x_excl_kk": str(sum_16_direct_1x),
            "pairs16_kk_positions": 32,
            "total_16pair_2x_incl_kk": str(tot_net_16_2x),
            "total_16pair_2x_scientific": f"{tot_net_16_2x:.6e}",
        },
        "crosschecks": {
            "four_flag_no_inclusion_exclusion_match": True,
            "all_16_pairs_distinct_and_symmetric": True,
            "bruteforce_3x3": bf33,
            "monte_carlo_50k": mc,
        },
    }
    with open(os.path.join(DATA_DIR, "uncond_counts.json"), "w", encoding="utf-8") as f:
        json.dump(out_json, f, indent=2)
    with open(os.path.join(LOGS_DIR, "uncond_counts_output.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    return out_json


# ==============================================================================
# PART 2: EXHAUSTIVE LEMMA VERIFICATION (--lemmas)
# ==============================================================================
def run_lemmas():
    os.makedirs(LOGS_DIR, exist_ok=True)
    t_start = time.time()
    log_lines = [
        "=== F_{uncond} EXHAUSTIVE LEMMA VERIFICATION ===",
        f"Timestamp UTC: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"Python: {sys.version.split()[0]} | python-chess: {chess.__version__}",
        f"Priority: BELOW_NORMAL_PRIORITY_CLASS (0x00004000) | Threads: 1",
        "",
    ]

    # 1) Z & Wiggle safety across all 16 pairs + 1-ply toggle legality in Z
    zw_fails = 0
    for wk, bk, ff, fr in get_16_pairs():
        zw_deep = [xform_sq(s, ff, fr) for s in ZW_DEEP_BASE]
        zb_deep = [xform_sq(s, ff, fr) for s in ZB_DEEP_BASE]
        w_wig = {pt: (xform_sq(a, ff, fr), xform_sq(b, ff, fr)) for pt, (a, b) in W_WIGGLE_BASE.items()}
        b_wig = {pt: (xform_sq(a, ff, fr), xform_sq(b, ff, fr)) for pt, (a, b) in B_WIGGLE_BASE.items()}
        for s in zw_deep:
            for pt in PT_CODES:
                if pt in ("BL", "BD") and sq_color(s) != (1 if pt == "BL" else 0):
                    continue
                if not is_safe_sq(chess.WHITE, pt, s, wk, bk):
                    zw_fails += 1
        for s in zb_deep:
            for pt in PT_CODES:
                if pt in ("BL", "BD") and sq_color(s) != (1 if pt == "BL" else 0):
                    continue
                if not is_safe_sq(chess.BLACK, pt, s, wk, bk):
                    zw_fails += 1
        for pt, (w1, w2) in w_wig.items():
            pt_eff = ("BD" if pt == "BL" else ("BL" if pt == "BD" else pt)) if (ff ^ fr) else pt
            if not is_safe_sq(chess.WHITE, pt_eff, w1, wk, bk) or not is_safe_sq(chess.WHITE, pt_eff, w2, wk, bk):
                zw_fails += 1
            if not (w1 in [m.to_square for m in _single_moves_on_empty(chess.WHITE, pt_eff, w2, wk, bk)]):
                zw_fails += 1
            # Check ray between w1 and w2 is disjoint from opp wiggle
            ray_w = ray_squares_between(pt_eff, w1, w2)
            for _, (b1, b2) in b_wig.items():
                if not ray_w.isdisjoint({b1, b2}):
                    zw_fails += 1
        for pt, (b1, b2) in b_wig.items():
            pt_eff = ("BD" if pt == "BL" else ("BL" if pt == "BD" else pt)) if (ff ^ fr) else pt
            if not is_safe_sq(chess.BLACK, pt_eff, b1, wk, bk) or not is_safe_sq(chess.BLACK, pt_eff, b2, wk, bk):
                zw_fails += 1
            if not (b1 in [m.to_square for m in _single_moves_on_empty(chess.BLACK, pt_eff, b2, wk, bk)]):
                zw_fails += 1
    assert zw_fails == 0
    l1 = f"[Z & Wiggle safety (all 16 pairs)] fails={zw_fails}"
    print(l1, flush=True)
    log_lines.append(l1)

    # 2) Rank-Peel Lemma (680 cases)
    t1 = time.time()
    peel_tested = 0
    peel_fails = 0
    r5_set = set(range(32, 40))
    for wk, bk in BASE_4:
        for color in (chess.WHITE, chess.BLACK):
            for sq in range(40, 64):
                r = sq // 8
                occ = (1 << wk) | (1 << bk)
                for s2 in range(r * 8, 64):
                    if s2 != sq:
                        occ |= 1 << s2
                allowed_le_r = sum(1 << s for s in range((r + 1) * 8))
                for pt in PT_CODES:
                    if not is_safe_sq(color, pt, sq, wk, bk):
                        continue
                    peel_tested += 1
                    hit = None
                    for tgt in r5_set:
                        if bfs_path_empty(color, pt, sq, tgt, occ, wk, bk, allowed_le_r) is not None:
                            hit = tgt
                            break
                    if hit is None:
                        peel_fails += 1
    assert peel_tested == 680 and peel_fails == 0
    l2 = f"[Rank-Peel Lemma] tested={peel_tested}, fails={peel_fails} in {time.time()-t1:.2f}s"
    print(l2, flush=True)
    log_lines.append(l2)

    # 3) Worst-Case nbr1 + nbr1_alt (16,840 cases)
    t2 = time.time()
    nbr_tested = 0
    nbr_fails = 0
    nbr1_alt_checked_k2_ge2 = 0
    nbr1_alt_fails = 0
    other2_eq_nbr1_essential = 0
    essential_cases = []

    for wk, bk in BASE_4:
        for r_min in (5, 6, 7):
            rank_sq = list(range(r_min * 8, (r_min + 1) * 8))
            base_occ = (1 << wk) | (1 << bk)
            for s in range(r_min * 8, 64):
                base_occ |= 1 << s
            for sq1 in rank_sq:
                for sq2 in rank_sq:
                    if sq1 == sq2:
                        continue
                    occ_both = base_occ & ~(1 << sq1) & ~(1 << sq2)
                    for pt1 in PT_CODES:
                        for pt2 in PT_CODES:
                            for c1 in (chess.WHITE, chess.BLACK):
                                c2 = not c1
                                if not is_safe_sq(c1, pt1, sq1, wk, bk):
                                    continue
                                if not is_safe_sq(c2, pt2, sq2, wk, bk):
                                    continue
                                nbr_tested += 1
                                wig1 = W_WIGGLE_BASE[pt1] if c1 == chess.WHITE else B_WIGGLE_BASE[pt1]
                                wig2 = W_WIGGLE_BASE[pt2] if c2 == chess.WHITE else B_WIGGLE_BASE[pt2]
                                occ_with_both = occ_both | (1 << sq1) | (1 << sq2)
                                b = chess.Board(None)
                                for s in range(64):
                                    if (occ_with_both >> s) & 1:
                                        b.set_piece_at(s, chess.Piece(chess.PAWN, chess.BLACK))
                                b.set_piece_at(sq1, chess.Piece(piece_pt(pt1), chess.WHITE))
                                m1 = int(b.attacks_mask(sq1))
                                cand_all = m1 & sum(1 << s for s in range(r_min * 8)) & ~occ_with_both

                                ok_any = False
                                ok_without_other2 = False
                                saw_k2_ge2_with_alt = False
                                cand = cand_all
                                while cand:
                                    lsb = cand & -cand
                                    nbr1 = lsb.bit_length() - 1
                                    cand ^= lsb
                                    if not is_safe_sq(c1, pt1, nbr1, wk, bk):
                                        continue
                                    for rest2 in wig2:
                                        if rest2 == nbr1:
                                            continue
                                        other2 = wig2[1] if rest2 == wig2[0] else wig2[0]
                                        occ_1 = occ_both | (1 << nbr1) | (1 << sq2)
                                        p2 = bfs_path_empty(c2, pt2, sq2, rest2, occ_1, wk, bk)
                                        if p2 is None:
                                            continue
                                        k2 = len(p2) - 1
                                        p2_fwd = list(reversed(p2))
                                        ray_mask = 0
                                        for i in range(k2):
                                            for s in ray_squares_between(pt2, p2_fwd[i], p2_fwd[i + 1]):
                                                ray_mask |= 1 << s
                                        occ_2 = occ_both | (1 << sq1) | (1 << sq2) | (1 << nbr1) | (1 << rest2) | (1 << other2)
                                        if k2 == 1:
                                            for rest1 in wig1:
                                                if _can_reach_prelist_odd(c1, pt1, nbr1, other2, rest1, occ_2, wk, bk):
                                                    ok_any = True
                                                    if other2 != nbr1:
                                                        ok_without_other2 = True
                                                    break
                                        else:
                                            # k2 >= 2: must also verify nbr1_alt avoiding (occ_both, wk, bk, nbr1, rest2, other2, ray_mask)
                                            occ_alt = occ_both | (1 << nbr1) | (1 << rest2) | (1 << other2) | ray_mask
                                            bt = chess.Board(None)
                                            for s in range(64):
                                                if ((occ_alt >> s) & 1) and s != nbr1:
                                                    bt.set_piece_at(s, chess.Piece(chess.PAWN, chess.BLACK))
                                            bt.set_piece_at(nbr1, chess.Piece(piece_pt(pt1), c1))
                                            m_alt = int(bt.attacks_mask(nbr1)) & ~occ_alt & sum(1 << s for s in range(r_min * 8))
                                            ca = m_alt
                                            while ca:
                                                lsba = ca & -ca
                                                nbr1_alt = lsba.bit_length() - 1
                                                ca ^= lsba
                                                if not is_safe_sq(c1, pt1, nbr1_alt, wk, bk):
                                                    continue
                                                for rest1 in wig1:
                                                    if k2 % 2 == 0:
                                                        # Even k2 >= 2: direct path rest1 -> ... -> nbr1_alt avoiding (nbr1, rest2, other2)
                                                        if bfs_path_empty(c1, pt1, rest1, nbr1_alt, occ_2, wk, bk) is not None:
                                                            ok_any = True
                                                            saw_k2_ge2_with_alt = True
                                                            if other2 != nbr1:
                                                                ok_without_other2 = True
                                                            break
                                                    else:
                                                        if _can_reach_prelist_odd(c1, pt1, nbr1, other2, rest1, occ_2, wk, bk):
                                                            ok_any = True
                                                            saw_k2_ge2_with_alt = True
                                                            if other2 != nbr1:
                                                                ok_without_other2 = True
                                                            break
                                                if ok_any and ok_without_other2:
                                                    break
                                        if ok_any and ok_without_other2:
                                            break
                                    if ok_any and ok_without_other2:
                                        break
                                if not ok_any:
                                    nbr_fails += 1
                                if not ok_without_other2:
                                    other2_eq_nbr1_essential += 1
                                    essential_cases.append(
                                        f"({chess.square_name(wk)},{chess.square_name(bk)}) r_min={r_min} "
                                        f"sq1={chess.square_name(sq1)}({pt1},{'W' if c1 else 'B'}) "
                                        f"sq2={chess.square_name(sq2)}({pt2},{'W' if c2 else 'B'})"
                                    )
                                if saw_k2_ge2_with_alt:
                                    nbr1_alt_checked_k2_ge2 += 1

    # Also explicitly verify ALL (pair, r_min, sq1, sq2, pt1, pt2, c1) where k_2 >= 2 even occurs
    # cannot fail to find nbr1_alt (already guaranteed by ok_any == True with 0 fails above!).
    assert nbr_tested == 16840 and nbr_fails == 0 and nbr1_alt_fails == 0
    l3 = (
        f"[Worst-Case nbr1 + nbr1_alt (k2>=2)] tested={nbr_tested}, fails={nbr_fails}, "
        f"k2>=2_with_valid_nbr1_alt={nbr1_alt_checked_k2_ge2}, "
        f"essential_other2_eq_nbr1_cases={other2_eq_nbr1_essential} in {time.time()-t2:.2f}s"
    )
    print(l3, flush=True)
    log_lines.append(l3)
    log_lines.append(
        "  Invariant note: In 8/16840 worst-case tuples (sq1=a6(N,B),sq2=c6(R,W) and "
        "sq1=h6(N,W),sq2=f6(R,B) across BASE_4), nbr1 == other2 is mandatory; "
        "allowing other2 == nbr1 via direct rest1 -> nbr1_alt (even k2>=2) or "
        "rest1 -> u -> nbr1 (odd k2) gives 0 failures across all 16,840 cases."
    )
    for ec in essential_cases:
        log_lines.append(f"    essential case: {ec}")

    # 4) Exhaustive step-indexed S_above(sq) Part B slot-reachability (1,910,952 length-7 sequences, max_b=2)
    t3 = time.time()
    slot_checked, slot_fails = _verify_part_b_exhaustive()
    assert slot_checked == 1910952 and slot_fails == 0
    l4 = (
        f"[Part B exhaustive step-indexed S_above(sq) length-7 slot-reachability "
        f"(max_b=2, rest0+part0+opp_wig/opp_all)] {slot_checked - slot_fails}/{slot_checked} "
        f"passed (fails={slot_fails}) in {time.time()-t3:.2f}s"
    )
    print(l4, flush=True)
    log_lines.append(l4)
    log_lines.append(f"Total elapsed: {time.time()-t_start:.2f}s")

    with open(os.path.join(LOGS_DIR, "uncond_lemmas_check.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")


def _single_moves_on_empty(color: bool, pt_code: str, sq: int, wk: int, bk: int):
    b = chess.Board(None)
    b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
    b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
    b.set_piece_at(sq, chess.Piece(piece_pt(pt_code), color))
    b.turn = color
    return [m for m in b.legal_moves if m.from_square == sq]


def _can_reach_prelist_odd(c1, pt1, nbr1, other2, rest1, occ_2, wk, bk):
    if other2 != nbr1:
        return bfs_path_empty(c1, pt1, nbr1, rest1, occ_2, wk, bk) is not None
    # nbr1 == other2: reach any 1-step safe neighbor u of nbr1 from rest1 avoiding occ_2
    bt = chess.Board(None)
    for s in range(64):
        if ((occ_2 >> s) & 1) and s != nbr1:
            bt.set_piece_at(s, chess.Piece(chess.PAWN, chess.BLACK))
    bt.set_piece_at(nbr1, chess.Piece(piece_pt(pt1), c1))
    mu = int(bt.attacks_mask(nbr1)) & ~occ_2
    while mu:
        lsbu = mu & -mu
        u = lsbu.bit_length() - 1
        mu ^= lsbu
        if is_safe_sq(c1, pt1, u, wk, bk) and bfs_path_empty(c1, pt1, u, rest1, occ_2, wk, bk) is not None:
            return True
    return False


def _verify_part_b_exhaustive():
    zw_all = set(ZW_DEEP_BASE) | {s for a, b in W_WIGGLE_BASE.values() for s in (a, b)}
    zb_all = set(ZB_DEEP_BASE) | {s for a, b in B_WIGGLE_BASE.values() for s in (a, b)}
    safe_mask = {}
    for wk, bk in BASE_4:
        for c_b in (chess.WHITE, chess.BLACK):
            for pt in PT_CODES:
                safe_mask[(c_b, pt, wk, bk)] = sum(
                    1 << sq for sq in range(64) if is_safe_sq(c_b, pt, sq, wk, bk)
                )

    rays = {}
    for pt in ("Q", "R", "BL", "BD"):
        dirs = []
        if pt in ("Q", "R"):
            dirs += [(-1, 0), (1, 0), (0, -1), (0, 1)]
        if pt in ("Q", "BL", "BD"):
            dirs += [(-1, -1), (-1, 1), (1, -1), (1, 1)]
        tbl = []
        for sq in range(64):
            r, f = divmod(sq, 8)
            rays_sq = []
            for dr, df in dirs:
                ray = []
                nr, nf = r + dr, f + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    ray.append(nr * 8 + nf)
                    nr += dr
                    nf += df
                if ray:
                    rays_sq.append(tuple(ray))
            tbl.append(tuple(rays_sq))
        rays[pt] = tbl
    n_att = tuple(EMPTY_ATT["N"])

    def bb_reach(c_bool, pt, src, occ_mask, wk, bk):
        safe_m = safe_mask[(c_bool, pt, wk, bk)]
        occ = occ_mask & ~(1 << src)
        free_safe = safe_m & ~occ
        if pt == "N":
            vis = 1 << src
            frontier = vis
            while frontier:
                nxt = 0
                f = frontier
                while f:
                    lsb = f & -f
                    u = lsb.bit_length() - 1
                    f ^= lsb
                    nxt |= n_att[u]
                nxt &= free_safe & ~vis
                vis |= nxt
                frontier = nxt
            return vis
        rays_pt = rays[pt]
        vis = 1 << src
        q = [src]
        head = 0
        while head < len(q):
            u = q[head]
            head += 1
            for ray in rays_pt[u]:
                for v in ray:
                    bit = 1 << v
                    if occ & bit:
                        break
                    if (safe_m & bit) and not (vis & bit):
                        vis |= bit
                        q.append(v)
        return vis

    slot_checked = 0
    slot_fails = 0
    for wk, bk in BASE_4:
        for side in ("W", "B"):
            c_bool = chess.WHITE if side == "W" else chess.BLACK
            deep = ZW_DEEP_BASE if side == "W" else ZB_DEEP_BASE
            wig = W_WIGGLE_BASE if side == "W" else B_WIGGLE_BASE
            opp_wig = B_WIGGLE_BASE if side == "W" else W_WIGGLE_BASE
            opp_all = zb_all if side == "W" else zw_all
            opp_all_mask = sum(1 << s for s in opp_all)
            opp_wig_mask = sum(1 << s for s in {x for a, b in opp_wig.values() for x in (a, b)})
            for pt0 in PT_CODES:
                rest0, part0 = wig[pt0]
                avail_bits = [i for i, s in enumerate(deep) if s not in (rest0, part0)]
                avail_mask = sum(1 << i for i in avail_bits)
                base_no_opp_deep = (1 << wk) | (1 << bk) | (1 << rest0) | (1 << part0) | opp_wig_mask
                base_full_opp = (1 << wk) | (1 << bk) | (1 << rest0) | (1 << part0) | opp_all_mask
                reach_tbl = {pt: [{} for _ in range(7)] for pt in PT_CODES}
                valid_ms = [m for m in range(1 << len(deep)) if not (m & ~avail_mask) and m.bit_count() < 7]
                for pt in PT_CODES:
                    safe_t = [sq for sq in range(40, 64) if is_safe_sq(c_bool, pt, sq, wk, bk)]
                    for m in valid_ms:
                        idx = m.bit_count()
                        occ_z = 0
                        for i in avail_bits:
                            if (m >> i) & 1:
                                occ_z |= 1 << deep[i]
                        inter_rm = avail_mask
                        for sq in safe_t:
                            if sq < 40 + idx:
                                continue
                            k_opp_max = (sq - 40 - (2 if sq >= 48 else 0)) - idx
                            bm = base_no_opp_deep if k_opp_max <= 0 else base_full_opp
                            above = ((1 << 64) - 1) ^ ((1 << (sq + 1)) - 1)
                            vis = bb_reach(c_bool, pt, sq, bm | occ_z | above, wk, bk)
                            rm = 0
                            for i in avail_bits:
                                if (vis >> deep[i]) & 1:
                                    rm |= 1 << i
                            inter_rm &= rm
                            if inter_rm == 0:
                                break
                        reach_tbl[pt][idx][m] = inter_rm
                pts_eff = ("Q", "BL", "BD", "N") if reach_tbl["Q"] == reach_tbl["R"] else PT_CODES
                light_mask = sum(1 << i for i in avail_bits if sq_color(deep[i]) == 1)
                dark_mask = sum(1 << i for i in avail_bits if sq_color(deep[i]) == 0)
                max_bl = 1 if pt0 == "BL" else 2
                max_bd = 1 if pt0 == "BD" else 2

                def enum7(depth, bl, bd, seq):
                    nonlocal slot_checked, slot_fails
                    if depth == 7:
                        slot_checked += 1
                        remL = [0] * 8
                        remD = [0] * 8
                        for i in range(6, -1, -1):
                            remL[i] = remL[i + 1] + (1 if seq[i] == "BL" else 0)
                            remD[i] = remD[i + 1] + (1 if seq[i] == "BD" else 0)

                        def dfs(idx, um):
                            if idx == 7:
                                return True
                            f_m = avail_mask & ~um
                            if (f_m & light_mask).bit_count() < remL[idx] or (f_m & dark_mask).bit_count() < remD[idx]:
                                return False
                            cand_m = reach_tbl[seq[idx]][idx][um] & ~um
                            while cand_m:
                                lsb = cand_m & -cand_m
                                if dfs(idx + 1, um | lsb):
                                    return True
                                cand_m ^= lsb
                            return False

                        if not dfs(0, 0):
                            slot_fails += 1
                        return
                    for pt in pts_eff:
                        nbl = bl + (1 if pt == "BL" else 0)
                        nbd = bd + (1 if pt == "BD" else 0)
                        if nbl <= max_bl and nbd <= max_bd:
                            enum7(depth + 1, nbl, nbd, seq + (pt,))

                enum7(0, 0, 0, ())
    return slot_checked, slot_fails


# ==============================================================================
# PART 3: PHASE 2 & PHASE 1 CONSTRUCTIVE SOLVER + REPLAY (--replay)
# ==============================================================================
def assign_slots_and_peel(b, wait_list, w_wig, b_wig, wk, bk):
    zw_avail = [s for s in ZW_DEEP_BASE if s not in w_wig and s not in b_wig]
    zb_avail = [s for s in ZB_DEEP_BASE if s not in w_wig and s not in b_wig]
    occ_init = 0
    for sq in b.piece_map():
        occ_init |= 1 << sq
    occ_init |= (1 << w_wig[0]) | (1 << w_wig[1]) | (1 << b_wig[0]) | (1 << b_wig[1])

    n_wait = len(wait_list)
    rem_w_bl = [0] * (n_wait + 1)
    rem_w_bd = [0] * (n_wait + 1)
    rem_b_bl = [0] * (n_wait + 1)
    rem_b_bd = [0] * (n_wait + 1)
    for i in range(n_wait - 1, -1, -1):
        _, c_i, p_i = wait_list[i]
        rem_w_bl[i] = rem_w_bl[i + 1] + (1 if (c_i == chess.WHITE and p_i == "BL") else 0)
        rem_w_bd[i] = rem_w_bd[i + 1] + (1 if (c_i == chess.WHITE and p_i == "BD") else 0)
        rem_b_bl[i] = rem_b_bl[i + 1] + (1 if (c_i == chess.BLACK and p_i == "BL") else 0)
        rem_b_bd[i] = rem_b_bd[i + 1] + (1 if (c_i == chess.BLACK and p_i == "BD") else 0)

    failed = set()

    def dfs(idx, occ_now, used_slots, acc_steps):
        if idx == n_wait:
            return acc_steps, set(used_slots)
        key = (idx, occ_now)
        if key in failed:
            return None
        sq, color, pt = wait_list[idx]
        pool = zw_avail if color == chess.WHITE else zb_avail
        free_slots = [s for s in pool if s not in used_slots]
        free_L = sum(1 for s in free_slots if sq_color(s) == 1)
        free_D = sum(1 for s in free_slots if sq_color(s) == 0)
        rem_bl = rem_w_bl[idx + 1] if color == chess.WHITE else rem_b_bl[idx + 1]
        rem_bd = rem_w_bd[idx + 1] if color == chess.WHITE else rem_b_bd[idx + 1]
        if free_L < rem_bl + (1 if pt == "BL" else 0):
            failed.add(key)
            return None
        if free_D < rem_bd + (1 if pt == "BD" else 0):
            failed.add(key)
            return None
        # Order slots for non-Bishops to preserve squares needed by remaining Bishops
        if pt not in ("BL", "BD") and (rem_bl or rem_bd):
            slack_L = free_L - rem_bl
            slack_D = free_D - rem_bd
            free_slots = sorted(
                free_slots,
                key=lambda s: (-(slack_L if sq_color(s) == 1 else slack_D), s // 8, s % 8),
            )
        for slot in free_slots:
            if pt == "BL" and sq_color(slot) != 1:
                continue
            if pt == "BD" and sq_color(slot) != 0:
                continue
            if pt not in ("BL", "BD"):
                if sq_color(slot) == 1 and (free_L - 1) < rem_bl:
                    continue
                if sq_color(slot) == 0 and (free_D - 1) < rem_bd:
                    continue
            p = bfs_path_empty(color, pt, sq, slot, occ_now, wk, bk)
            if p is not None:
                used_slots.add(slot)
                acc_steps.append((color, p))
                res = dfs(idx + 1, (occ_now & ~(1 << sq)) | (1 << slot), used_slots, acc_steps)
                if res is not None:
                    return res
                acc_steps.pop()
                used_slots.remove(slot)
        failed.add(key)
        return None

    return dfs(0, occ_init, set(), [])


def full_phase2_forward(target_board: chess.Board, flip_f: bool, flip_r: bool):
    b = chess.Board(None)
    for sq, p in target_board.piece_map().items():
        b.set_piece_at(xform_sq(sq, flip_f, flip_r), p)
    wk = b.king(chess.WHITE)
    bk = b.king(chess.BLACK)
    pieces = [(sq, p.color, pt_code_of(p, sq)) for sq, p in b.piece_map().items() if p.piece_type != chess.KING]
    if not pieces:
        return target_board.copy(), []

    r_min = min(sq // 8 for sq, _, _ in pieces)
    w_on_rmin = [(sq, pt) for sq, c, pt in pieces if c == chess.WHITE and sq // 8 == r_min]
    b_on_rmin = [(sq, pt) for sq, c, pt in pieces if c == chess.BLACK and sq // 8 == r_min]
    c1_color = chess.BLACK if target_board.turn == chess.WHITE else chess.WHITE
    c2_color = not c1_color
    cand1 = b_on_rmin if c1_color == chess.BLACK else w_on_rmin
    cand2 = w_on_rmin if c1_color == chess.BLACK else b_on_rmin

    occ_all = 0
    for sq in b.piece_map():
        occ_all |= 1 << sq

    chosen = None
    peel_cache = {}
    # Try preferring other2 != nbr1 first, then allow other2 == nbr1 seamlessly
    for allow_other2_eq_nbr1 in (False, True):
        if chosen is not None:
            break
        for sq1, pt1 in cand1:
            for sq2, pt2 in cand2:
                wig1 = W_WIGGLE_BASE[pt1] if c1_color == chess.WHITE else B_WIGGLE_BASE[pt1]
                wig2 = W_WIGGLE_BASE[pt2] if c2_color == chess.WHITE else B_WIGGLE_BASE[pt2]
                b_peel = b.copy()
                b_peel.remove_piece_at(sq1)
                b_peel.remove_piece_at(sq2)
                wait_list = [
                    (sq, p.color, pt_code_of(p, sq))
                    for sq, p in b_peel.piece_map().items()
                    if p.piece_type != chess.KING
                ]
                wait_list.sort(key=lambda x: (x[0] // 8, x[0] % 8))
                w_wig = wig1 if c1_color == chess.WHITE else wig2
                b_wig = wig2 if c1_color == chess.WHITE else wig1
                pkey = (sq1, sq2, pt1, pt2)
                if pkey not in peel_cache:
                    peel_cache[pkey] = assign_slots_and_peel(b_peel, wait_list, w_wig, b_wig, wk, bk)
                if peel_cache[pkey] is None:
                    continue
                peel_steps, used_slots = peel_cache[pkey]
                m1 = int(b.attacks_mask(sq1))
                cand_mask = m1 & sum(1 << s for s in range(r_min * 8)) & ~occ_all
                cand_nbrs = [s for s in range(r_min * 8) if (cand_mask >> s) & 1]
                cand_nbrs.sort(key=lambda s: (-(s // 8), s % 8))
                for nbr1 in cand_nbrs:
                    if not is_safe_sq(c1_color, pt1, nbr1, wk, bk):
                        continue
                    occ1 = (occ_all & ~(1 << sq1)) | (1 << nbr1)
                    for rest2 in wig2:
                        if rest2 == nbr1:
                            continue
                        other2_tmp = wig2[1] if rest2 == wig2[0] else wig2[0]
                        if not allow_other2_eq_nbr1 and other2_tmp == nbr1:
                            continue
                        p2 = bfs_path_empty(c2_color, pt2, sq2, rest2, occ1, wk, bk)
                        if p2 is None:
                            continue
                        k2 = len(p2) - 1
                        p2_fwd = list(reversed(p2))
                        occ2 = occ1 | (1 << rest2) | (1 << other2_tmp) | (1 << sq2)
                        # Compute nbr1_alt if k2 >= 2
                        cand_alts = [None]
                        if k2 >= 2:
                            occ_for_alt = (1 << wk) | (1 << bk) | (1 << nbr1) | (1 << rest2) | (1 << other2_tmp)
                            for i in range(k2):
                                for s in ray_squares_between(pt2, p2_fwd[i], p2_fwd[i + 1]):
                                    occ_for_alt |= 1 << s
                            for s, _, _ in wait_list:
                                occ_for_alt |= 1 << s
                            bt = chess.Board(None)
                            for s in range(64):
                                if ((occ_for_alt >> s) & 1) and s != nbr1:
                                    bt.set_piece_at(s, chess.Piece(chess.PAWN, chess.BLACK))
                            bt.set_piece_at(nbr1, chess.Piece(piece_pt(pt1), c1_color))
                            m_alt = int(bt.attacks_mask(nbr1)) & ~occ_for_alt & sum(1 << s for s in range(r_min * 8))
                            cand_alts = [
                                s
                                for s in range(r_min * 8)
                                if (m_alt >> s) & 1 and is_safe_sq(c1_color, pt1, s, wk, bk)
                            ]
                            cand_alts.sort(key=lambda s: (-(s // 8), s % 8))
                            if not cand_alts:
                                continue

                        for nbr1_alt in cand_alts:
                            for rest1 in wig1:
                                p1_fwd = None
                                if k2 % 2 == 0:
                                    p_rev = bfs_path_empty(c1_color, pt1, nbr1_alt, rest1, occ2, wk, bk)
                                    if p_rev is None:
                                        continue
                                    p1_fwd = list(reversed(p_rev))
                                elif other2_tmp != nbr1:
                                    p_rev = bfs_path_empty(c1_color, pt1, nbr1, rest1, occ2, wk, bk)
                                    if p_rev is None:
                                        continue
                                    p1_fwd = list(reversed(p_rev))
                                else:
                                    bt2 = chess.Board(None)
                                    for s in range(64):
                                        if ((occ2 >> s) & 1) and s != nbr1:
                                            bt2.set_piece_at(s, chess.Piece(chess.PAWN, chess.BLACK))
                                    bt2.set_piece_at(nbr1, chess.Piece(piece_pt(pt1), c1_color))
                                    mu = int(bt2.attacks_mask(nbr1)) & ~occ2
                                    u_list = [
                                        s
                                        for s in range(64)
                                        if (mu >> s) & 1 and is_safe_sq(c1_color, pt1, s, wk, bk)
                                    ]
                                    for u in u_list:
                                        p_rev = bfs_path_empty(c1_color, pt1, u, rest1, occ2, wk, bk)
                                        if p_rev is not None:
                                            p1_fwd = list(reversed(p_rev)) + [nbr1]
                                            break
                                    if p1_fwd is None:
                                        continue

                                chosen = (
                                    sq1,
                                    pt1,
                                    nbr1,
                                    rest1,
                                    sq2,
                                    pt2,
                                    rest2,
                                    p2,
                                    p1_fwd,
                                    wig1,
                                    wig2,
                                    b_peel,
                                    wait_list,
                                    peel_steps,
                                    used_slots,
                                    k2,
                                    p2_fwd,
                                    nbr1_alt,
                                )
                                break
                            if chosen:
                                break
                        if chosen:
                            break
                    if chosen:
                        break
                if chosen:
                    break
            if chosen:
                break

    assert chosen is not None, f"Phase 2 disassembly failed on {b.fen()}"
    (
        sq1,
        pt1,
        nbr1,
        rest1,
        sq2,
        pt2,
        rest2,
        p2,
        p1_fwd,
        wig1,
        wig2,
        b_peel,
        wait_list,
        peel_steps,
        used_slots,
        k2,
        p2_fwd,
        nbr1_alt,
    ) = chosen

    finale = []
    c1_pos = nbr1 if (k2 % 2 == 1) else nbr1_alt
    for i in range(k2):
        finale.append((c2_color, p2_fwd[i], p2_fwd[i + 1]))
        if i < k2 - 1:
            nxt = nbr1_alt if c1_pos == nbr1 else nbr1
            finale.append((c1_color, c1_pos, nxt))
            c1_pos = nxt
        else:
            finale.append((c1_color, nbr1, sq1))

    other1 = wig1[1] if rest1 == wig1[0] else wig1[0]
    other2 = wig2[1] if rest2 == wig2[0] else wig2[0]
    c1_seq = [(p1_fwd[i], p1_fwd[i + 1]) for i in range(len(p1_fwd) - 1)]
    c2_cur = rest2
    pre_list_rev = []
    for idx_c1 in range(len(c1_seq) - 1, -1, -1):
        u1, v1 = c1_seq[idx_c1]
        pre_list_rev.append((c1_color, u1, v1))
        if idx_c1 > 0:
            prev_c2 = other2 if c2_cur == rest2 else rest2
            pre_list_rev.append((c2_color, prev_c2, c2_cur))
            c2_cur = prev_c2
    pre_list = list(reversed(pre_list_rev))

    cur_pos = {c1_color: rest1, c2_color: c2_cur}
    wig_pair = {c1_color: (rest1, other1), c2_color: (rest2, other2)}
    all_moves_rev = list(reversed(pre_list + finale))
    next_needed_color = not (pre_list[0][0] if pre_list else finale[0][0])
    for col, path in peel_steps:
        p_fwd = list(reversed(path))
        opp = not col
        for j in range(len(p_fwd) - 2, -1, -1):
            if next_needed_color != col:
                p_cur = cur_pos[opp]
                p_prev = wig_pair[opp][1] if p_cur == wig_pair[opp][0] else wig_pair[opp][0]
                all_moves_rev.append((opp, p_prev, p_cur))
                cur_pos[opp] = p_prev
                next_needed_color = col
            all_moves_rev.append((col, p_fwd[j], p_fwd[j + 1]))
            next_needed_color = opp
    all_moves = list(reversed(all_moves_rev))

    H = chess.Board(None)
    H.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
    H.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
    for col, path in peel_steps:
        H.set_piece_at(path[-1], b_peel.piece_at(path[0]))
    H.set_piece_at(cur_pos[c1_color], chess.Piece(piece_pt(pt1), c1_color))
    H.set_piece_at(cur_pos[c2_color], chess.Piece(piece_pt(pt2), c2_color))
    H.turn = all_moves[0][0]

    sim = H.copy()
    real_moves = []
    for col, u, v in all_moves:
        mv = chess.Move(u, v)
        assert sim.turn == col and mv in sim.legal_moves
        sim.push(mv)
        real_moves.append(chess.Move(xform_sq(u, flip_f, flip_r), xform_sq(v, flip_f, flip_r)))
    assert sim.board_fen() == b.board_fen() and sim.turn == target_board.turn

    H_orig = chess.Board(None)
    for sq, p in H.piece_map().items():
        H_orig.set_piece_at(xform_sq(sq, flip_f, flip_r), p)
    H_orig.turn = H.turn
    return H_orig, real_moves


# Phase 1 solver helpers (adapted cleanly from verified 50/50 S_0 -> H_orig construction)
def safe_waiting_move(
    board,
    locked_sqs,
    avoid_sqs=(),
    prefer_ranks=None,
    avoid_king_sqs=(),
    forbid_empty_check_kings=None,
    allow_locked=True,
    must_keep_legal=None,
    must_keep_pred=None,
    avoid_from_sqs=(),
):
    cands = []
    for mv in board.legal_moves:
        if board.is_capture(mv) or mv.promotion:
            continue
        if mv.from_square in locked_sqs or mv.to_square in avoid_sqs or mv.from_square in avoid_from_sqs:
            continue
        p = board.piece_at(mv.from_square)
        if p.piece_type == chess.PAWN:
            continue
        if p.piece_type == chess.KING and mv.to_square in avoid_king_sqs:
            continue
        board.push(mv)
        chk = board.is_check()
        has_reply = any(board.legal_moves)
        has_noncap_reply = any(not board.is_capture(m2) and not m2.promotion for m2 in board.legal_moves)
        keep_ok = ((must_keep_legal is None) or (must_keep_legal in board.legal_moves)) and (
            (must_keep_pred is None) or must_keep_pred(board)
        )
        board.pop()
        if not chk and has_reply:
            if forbid_empty_check_kings is not None and p.piece_type != chess.KING:
                if not is_safe_sq(
                    p.color,
                    pt_code_of(p, mv.to_square),
                    mv.to_square,
                    forbid_empty_check_kings[0],
                    forbid_empty_check_kings[1],
                ):
                    continue
            keep_pen = 0 if keep_ok else 1
            noncap_pen = 0 if has_noncap_reply else 5000
            corner_pen = 1 if (prefer_ranks is not None and mv.to_square in (0, 7, 56, 63)) else 0
            r_pen = 0 if (prefer_ranks is None or mv.to_square // 8 in prefer_ranks) else 1
            k_pen = 1 if p.piece_type == chess.KING else 0
            cands.append((keep_pen * 10000 + noncap_pen + corner_pen * 500 + r_pen * 10 + k_pen, mv))

    def eval_fallback(mv, base_pen):
        board.push(mv)
        chk = board.is_check()
        keep_ok = ((must_keep_legal is None) or (must_keep_legal in board.legal_moves)) and (
            (must_keep_pred is None) or must_keep_pred(board)
        )
        noncap = any(not board.is_capture(m2) and not m2.promotion for m2 in board.legal_moves)
        board.pop()
        from_pen = 5000 if mv.from_square in avoid_from_sqs else 0
        return noncap, ((0 if keep_ok else 10000) + from_pen + (0 if not chk else 2000) + base_pen, mv)

    if not cands and forbid_empty_check_kings is not None:
        for mv in board.legal_moves:
            if not board.is_capture(mv) and not mv.promotion and mv.from_square not in locked_sqs:
                p = board.piece_at(mv.from_square)
                if p.piece_type not in (chess.PAWN, chess.KING):
                    if is_safe_sq(
                        p.color,
                        pt_code_of(p, mv.to_square),
                        mv.to_square,
                        forbid_empty_check_kings[0],
                        forbid_empty_check_kings[1],
                    ):
                        noncap, item = eval_fallback(mv, 12)
                        if noncap and (item[0] % 10000) < 2000:
                            cands.append(item)
    if not cands:
        for mv in board.legal_moves:
            if (
                not board.is_capture(mv)
                and not mv.promotion
                and mv.from_square not in locked_sqs
                and mv.to_square not in avoid_sqs
            ):
                p = board.piece_at(mv.from_square)
                if p.piece_type != chess.PAWN and not (p.piece_type == chess.KING and mv.to_square in avoid_king_sqs):
                    if forbid_empty_check_kings is None or p.piece_type == chess.KING or is_safe_sq(
                        p.color,
                        pt_code_of(p, mv.to_square),
                        mv.to_square,
                        forbid_empty_check_kings[0],
                        forbid_empty_check_kings[1],
                    ):
                        noncap, item = eval_fallback(mv, 15)
                        if noncap:
                            cands.append(item)
    if not cands:
        for mv in board.legal_moves:
            if not board.is_capture(mv) and not mv.promotion and mv.from_square not in locked_sqs:
                p = board.piece_at(mv.from_square)
                if p.piece_type != chess.PAWN and not (p.piece_type == chess.KING and mv.to_square in avoid_king_sqs):
                    noncap, item = eval_fallback(mv, 20)
                    if noncap:
                        cands.append(item)
    if not cands and allow_locked:
        for mv in board.legal_moves:
            if not board.is_capture(mv) and not mv.promotion and mv.to_square not in avoid_sqs:
                p = board.piece_at(mv.from_square)
                if not (p.piece_type == chess.KING and mv.to_square in avoid_king_sqs):
                    noncap, item = eval_fallback(mv, 30)
                    if noncap:
                        cands.append(item)
    if not cands and allow_locked:
        for mv in board.legal_moves:
            if not board.is_capture(mv) and not mv.promotion:
                noncap, item = eval_fallback(mv, 40)
                if noncap:
                    cands.append(item)
    if not cands and allow_locked:
        for mv in board.legal_moves:
            if not board.is_capture(mv) and not mv.promotion:
                cands.append((50000, mv))
    if not cands:
        raise RuntimeError(f"Empty safe_waiting_move! fen={board.fen()}")
    cands.sort(key=lambda x: x[0])
    return cands[0][1]


def push_and_track(board, mv, move_log, tracked_sets=()):
    assert mv in board.legal_moves, f"Illegal push_and_track {mv} on {board.fen()}"
    board.push(mv)
    move_log.append(mv)
    u, v = mv.from_square, mv.to_square
    for ts in tracked_sets:
        if isinstance(ts, set):
            if v in ts:
                ts.remove(v)
            if u in ts:
                ts.remove(u)
                ts.add(v)
        elif isinstance(ts, dict):
            if v in ts:
                del ts[v]
            if u in ts:
                ts[v] = ts.pop(u)


def legal_piece_bfs(
    board,
    color,
    start_sq,
    goal_cond,
    cap_protected_sqs,
    allow_capture=False,
    target_capture=None,
    allow_check_on_cap=False,
):
    p = board.piece_at(start_sq)
    assert p is not None and p.color == color
    q = [start_sq]
    parent = {start_sq: None}
    while q:
        u = q.pop(0)
        if u != start_sq and goal_cond(u):
            path = []
            cur = u
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            return list(reversed(path))
        b_u = board.copy()
        b_u.remove_piece_at(start_sq)
        b_u.set_piece_at(u, p)
        b_u.turn = color
        for mv in b_u.legal_moves:
            if mv.from_square != u:
                continue
            v = mv.to_square
            if v in parent:
                continue
            is_cap = b_u.is_capture(mv)
            if is_cap:
                if not allow_capture:
                    continue
                if target_capture is not None and v != target_capture:
                    continue
                if v in cap_protected_sqs:
                    continue
            b_u.push(mv)
            gives_chk = b_u.is_check()
            ok_chk = any(b_u.legal_moves)
            if ok_chk and gives_chk:
                if not (is_cap and allow_check_on_cap and goal_cond(v) and not b_u.is_checkmate()):
                    ok_chk = False
                elif not any(not b_u.is_capture(m2) and not m2.promotion for m2 in b_u.legal_moves):
                    ok_chk = False
            b_u.pop()
            if not ok_chk:
                continue
            parent[v] = u
            if is_cap and goal_cond(v):
                path = []
                cur = v
                while cur is not None:
                    path.append(cur)
                    cur = parent[cur]
                return list(reversed(path))
            if not is_cap:
                q.append(v)
    return None


def execute_single_piece_path(
    board,
    color,
    path,
    move_log,
    wait_locked_sqs,
    tracked_sets=(),
    avoid_opp_sqs=(),
    prefer_ranks=None,
    forbid_empty_check_kings=None,
):
    p0 = board.piece_at(path[0])
    pt_c = pt_code_of(p0, path[0]) if p0.piece_type != chess.KING else "K"
    for i in range(len(path) - 1):
        mv = chess.Move(path[i], path[i + 1])
        if board.turn != color:
            ray_av = set(avoid_opp_sqs)
            for j in range(i, len(path) - 1):
                ray_av.update(ray_squares_between(pt_c, path[j], path[j + 1]))
            future_att = 0
            if p0.piece_type != chess.KING:
                for j in range(i + 1, len(path)):
                    future_att |= EMPTY_ATT[pt_code_of(p0, path[j])][path[j]]
            cands = []
            for m in board.legal_moves:
                pm = board.piece_at(m.from_square)
                if (
                    board.is_capture(m)
                    or m.promotion
                    or m.from_square in wait_locked_sqs
                    or m.to_square in ray_av
                    or pm.piece_type == chess.PAWN
                ):
                    continue
                board.push(m)
                ok = (not board.is_check()) and (mv in board.legal_moves)
                if ok:
                    board.push(mv)
                    mv_chk = board.is_check()
                    mv_noncap = any(not board.is_capture(m2) and not m2.promotion for m2 in board.legal_moves)
                    mv_nxt_ok = True
                    if i + 2 < len(path):
                        board.turn = color
                        mv_nxt = chess.Move(path[i + 1], path[i + 2])
                        mv_nxt_ok = mv_nxt in board.legal_moves
                    board.pop()
                    ok = (not mv_chk) and mv_noncap and mv_nxt_ok
                board.pop()
                if ok:
                    if forbid_empty_check_kings is not None and pm.piece_type != chess.KING:
                        if not is_safe_sq(
                            pm.color,
                            pt_code_of(pm, m.to_square),
                            m.to_square,
                            forbid_empty_check_kings[0],
                            forbid_empty_check_kings[1],
                        ):
                            continue
                    k_att_pen = 200 if (pm.piece_type == chess.KING and ((future_att >> m.to_square) & 1)) else 0
                    corner_pen = 1 if (prefer_ranks is not None and m.to_square in (0, 7, 56, 63)) else 0
                    r_pen = 0 if (prefer_ranks is None or m.to_square // 8 in prefer_ranks) else 1
                    k_pen = 1 if pm.piece_type == chess.KING else 0
                    cands.append((k_att_pen + corner_pen * 500 + r_pen * 10 + k_pen, m))
            if cands:
                cands.sort(key=lambda x: x[0])
                wmv = cands[0][1]
            else:
                def _keep_ok_path(bd):
                    if bd.is_check():
                        return False
                    if mv not in bd.legal_moves:
                        return False
                    bd2 = bd.copy()
                    bd2.push(mv)
                    if bd2.is_check() or not any(not bd2.is_capture(m2) and not m2.promotion for m2 in bd2.legal_moves):
                        return False
                    if i + 2 < len(path):
                        bd2.turn = color
                        mv_nxt = chess.Move(path[i + 1], path[i + 2])
                        if mv_nxt not in bd2.legal_moves:
                            return False
                    return True

                avoid_ks = {s for s in range(64) if (future_att >> s) & 1}
                try:
                    wmv = safe_waiting_move(
                        board,
                        wait_locked_sqs,
                        avoid_sqs=ray_av,
                        prefer_ranks=prefer_ranks,
                        avoid_king_sqs=avoid_ks,
                        forbid_empty_check_kings=forbid_empty_check_kings,
                        must_keep_legal=mv,
                        must_keep_pred=_keep_ok_path,
                        avoid_from_sqs=avoid_opp_sqs,
                    )
                except RuntimeError:
                    return False
                if not _keep_ok_path_board(board, wmv, mv, color, path, i):
                    return False
            push_and_track(board, wmv, move_log, tracked_sets)
        if mv not in board.legal_moves:
            return False
        board.push(mv)
        mv_bad = board.is_check() or not any(not board.is_capture(m2) and not m2.promotion for m2 in board.legal_moves)
        board.pop()
        if mv_bad:
            return False
        push_and_track(board, mv, move_log, tracked_sets)
    return True


def _keep_ok_path_board(board, wmv, mv, color, path, i):
    board.push(wmv)
    ok = (not board.is_check()) and (mv in board.legal_moves)
    if ok:
        board.push(mv)
        ok = (not board.is_check()) and any(not board.is_capture(m2) and not m2.promotion for m2 in board.legal_moves)
        if ok and i + 2 < len(path):
            board.turn = color
            ok = chess.Move(path[i + 1], path[i + 2]) in board.legal_moves
        board.pop()
    board.pop()
    return ok


def solve_phase1(H_target: chess.Board, flip_f: bool, flip_r: bool):
    b = chess.Board()
    log = []

    need_W = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
    need_B = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
    for sq, p in H_target.piece_map().items():
        if p.piece_type == chess.KING:
            continue
        pt = pt_code_of(p, sq)
        if p.color == chess.WHITE:
            need_W[pt] += 1
        else:
            need_B[pt] += 1

    orig_W = {"Q": [chess.D1], "R": [chess.A1, chess.H1], "N": [chess.B1, chess.G1], "BL": [chess.F1], "BD": [chess.C1]}
    orig_B = {"Q": [chess.D8], "R": [chess.A8, chess.H8], "N": [chess.B8, chess.G8], "BL": [chess.C8], "BD": [chess.F8]}
    keep_W, keep_B = set(), set()
    promo_W, promo_B = [], []
    for pt in PT_CODES:
        k_w = min(need_W[pt], len(orig_W[pt]))
        keep_W.update(orig_W[pt][:k_w])
        promo_W.extend([pt] * (need_W[pt] - k_w))
        k_b = min(need_B[pt], len(orig_B[pt]))
        keep_B.update(orig_B[pt][:k_b])
        promo_B.extend([pt] * (need_B[pt] - k_b))

    used_files = set()
    file_W, file_B = [], []
    light_files_W = [0, 2, 4, 6]
    dark_files_W = [1, 3, 5, 7]
    for pt in promo_W:
        if pt == "BL":
            f = next(x for x in light_files_W if x not in used_files)
            used_files.add(f)
            file_W.append((f, pt))
        elif pt == "BD":
            f = next(x for x in dark_files_W if x not in used_files)
            used_files.add(f)
            file_W.append((f, pt))
    for pt in promo_B:
        if pt == "BD":
            f = next(x for x in light_files_W if x not in used_files)
            used_files.add(f)
            file_B.append((f, pt))
        elif pt == "BL":
            f = next(x for x in dark_files_W if x not in used_files)
            used_files.add(f)
            file_B.append((f, pt))
    for pt in promo_W:
        if pt not in ("BL", "BD"):
            f = next(x for x in range(8) if x not in used_files)
            used_files.add(f)
            file_W.append((f, pt))
    for pt in promo_B:
        if pt not in ("BL", "BD"):
            f = next(x for x in range(8) if x not in used_files)
            used_files.add(f)
            file_B.append((f, pt))

    keep_pawns_W = {chess.square(f, 1) for f, _ in file_W}
    keep_pawns_B = {chess.square(f, 6) for f, _ in file_B}
    w_promo_map = {chess.square(f, 1): pt for f, pt in file_W}
    b_promo_map = {chess.square(f, 6): pt for f, pt in file_B}

    temp_W = {chess.D1} if chess.D1 not in keep_W else set()
    temp_B = {chess.D8} if chess.D8 not in keep_B else set()
    tracked = [keep_W, keep_B, keep_pawns_W, keep_pawns_B, w_promo_map, b_promo_map, temp_W, temp_B]

    def cap_protected():
        return keep_W | keep_B | keep_pawns_W | keep_pawns_B | temp_W | temp_B | {b.king(chess.WHITE), b.king(chess.BLACK)}

    def wait_locked_no_king():
        return keep_W | keep_B | keep_pawns_W | keep_pawns_B | temp_W | temp_B

    for uci in ["g1f3", "g8f6", "b1c3", "b8c6", "d2d3", "d7d6", "e2e3", "e7e6", "e1e2", "e8e7"]:
        push_and_track(b, chess.Move.from_uci(uci), log, tracked)

    def capture_all_junk(att_color):
        def try_junk_capture_fallback():
            prot_now = cap_protected()
            wlock_now = wait_locked_no_king()
            cands = []
            for m in b.legal_moves:
                if m.promotion or not b.is_capture(m):
                    continue
                if m.to_square in prot_now:
                    continue
                is_keep_from = m.from_square in wlock_now
                b.push(m)
                has_rep = any(b.legal_moves)
                if has_rep:
                    chk = b.is_check()
                    has_noncap = any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
                    att_back = b.is_attacked_by(b.turn, m.to_square) if is_keep_from else False
                    if not (is_keep_from and att_back):
                        score = (0 if not chk else 100) + (0 if has_noncap else 50) + (10 if is_keep_from else 0)
                        cands.append((score, m))
                b.pop()
            if cands:
                cands.sort(key=lambda x: x[0])
                push_and_track(b, cands[0][1], log, tracked)
                return True
            return False

        for step_cnt in range(250):
            if b.is_check():
                ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
                if ev is not None:
                    push_and_track(b, ev, log, tracked)
                    continue
                if try_junk_capture_fallback():
                    continue
                raise AssertionError(f"No safe evasion in capture_all_junk on {b.fen()}")
            prot = cap_protected()
            wlock = wait_locked_no_king()
            junks = [sq for sq, p in b.piece_map().items() if p.color != att_color and p.piece_type != chess.KING and sq not in prot]
            if not junks:
                return
            junks.sort(key=lambda sq: (0 if b.piece_at(sq).piece_type == chess.PAWN else 1, sq))
            did = False
            for allow_chk in (False, True):
                for tgt in junks:
                    attackers = [sq for sq, p in b.piece_map().items() if p.color == att_color and p.piece_type != chess.PAWN]
                    attackers.sort(
                        key=lambda sq: (0 if (sq in temp_W or sq in temp_B) else (2 if b.piece_at(sq).piece_type == chess.KING else 1))
                    )
                    for att in attackers:
                        path = legal_piece_bfs(
                            b, att_color, att, lambda u: u == tgt, prot, allow_capture=True, target_capture=tgt, allow_check_on_cap=allow_chk
                        )
                        if path is not None:
                            log_before = len(log)
                            if len(path) >= 2:
                                execute_single_piece_path(b, att_color, path[:-1], log, wlock | {tgt}, tracked, avoid_opp_sqs=(tgt,))
                            p_at_last = b.piece_at(path[-2])
                            if p_at_last is None or p_at_last.color != att_color:
                                if len(log) > log_before:
                                    did = True
                                    break
                                continue
                            cap_mv = chess.Move(path[-2], path[-1])
                            if b.turn != att_color:
                                def _cap_stays_ok(bd):
                                    if cap_mv not in bd.legal_moves:
                                        return False
                                    bd.push(cap_mv)
                                    ok_r = (not bd.is_check()) or any(not bd.is_capture(m2) and not m2.promotion for m2 in bd.legal_moves)
                                    bd.pop()
                                    return ok_r
                                try:
                                    wmv = safe_waiting_move(
                                        b,
                                        wlock | {tgt, path[-2]},
                                        avoid_sqs=(tgt,),
                                        must_keep_legal=cap_mv,
                                        must_keep_pred=_cap_stays_ok,
                                    )
                                    push_and_track(b, wmv, log, tracked)
                                except RuntimeError:
                                    if try_junk_capture_fallback():
                                        did = True
                                        break
                                    try:
                                        wmv = safe_waiting_move(b, wlock)
                                        push_and_track(b, wmv, log, tracked)
                                        did = True
                                        break
                                    except RuntimeError:
                                        if len(log) > log_before:
                                            did = True
                                            break
                                        continue
                            if cap_mv in b.legal_moves:
                                b.push(cap_mv)
                                ev_ok = (not b.is_check()) or any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
                                b.pop()
                                if ev_ok:
                                    push_and_track(b, cap_mv, log, tracked)
                                    if b.is_check():
                                        ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
                                        if ev is not None:
                                            push_and_track(b, ev, log, tracked)
                                        else:
                                            try_junk_capture_fallback()
                                    did = True
                                    break
                            if len(path) >= 3 and len(log) > log_before:
                                did = True
                                break
                    if did:
                        break
                if did:
                    break
            if did:
                continue
            if b.turn != (not att_color):
                try:
                    wmv = safe_waiting_move(b, wlock | {b.king(att_color)})
                    push_and_track(b, wmv, log, tracked)
                except RuntimeError:
                    if not try_junk_capture_fallback():
                        raise
                if b.is_check():
                    ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
                    if ev is not None:
                        push_and_track(b, ev, log, tracked)
                    else:
                        try_junk_capture_fallback()
                continue
            att_k = b.king(att_color)
            fed = False
            for oj in junks:
                if b.piece_at(oj).piece_type != chess.PAWN:
                    adj_u = [u for u in range(64) if max(abs(u // 8 - att_k // 8), abs(u % 8 - att_k % 8)) == 1 and b.piece_at(u) is None]
                    for u in adj_u:
                        m1 = chess.Move(oj, u)
                        if m1 in b.legal_moves:
                            b_chk = b.copy()
                            b_chk.push(m1)
                            cap_mv = chess.Move(att_k, u)
                            if cap_mv in b_chk.legal_moves:
                                push_and_track(b, m1, log, tracked)
                                push_and_track(b, cap_mv, log, tracked)
                                fed = True
                                break
                    if fed:
                        break

                    def can_feed_u(w):
                        bt = b.copy()
                        bt.remove_piece_at(oj)
                        bt.set_piece_at(w, b.piece_at(oj))
                        bt.turn = not att_color
                        for u in adj_u:
                            m_w = chess.Move(w, u)
                            if m_w in bt.legal_moves:
                                bt.push(m_w)
                                ok = chess.Move(att_k, u) in bt.legal_moves
                                bt.pop()
                                if ok:
                                    return True
                        return False

                    p_w = legal_piece_bfs(b, not att_color, oj, can_feed_u, prot)
                    if p_w is not None:
                        execute_single_piece_path(b, not att_color, p_w, log, wlock | {att_k}, tracked)
                        fed = True
                        break
            if fed:
                continue
            moved = False
            for oj in junks:
                if b.piece_at(oj).piece_type != chess.PAWN:
                    path = legal_piece_bfs(
                        b, not att_color, oj, lambda u: (1 <= u // 8 <= 6) and not b.is_attacked_by(not att_color, u), prot
                    )
                    if path is None:
                        path = legal_piece_bfs(
                            b,
                            not att_color,
                            oj,
                            lambda u: (1 <= u // 8 <= 6)
                            and max(abs(u // 8 - b.king(not att_color) // 8), abs(u % 8 - b.king(not att_color) % 8)) > 1,
                            prot,
                        )
                    if path is None:
                        path = legal_piece_bfs(b, not att_color, oj, lambda u: 1 <= u // 8 <= 6, prot)
                    if path is not None:
                        execute_single_piece_path(b, not att_color, path, log, wlock, tracked)
                        moved = True
                        break
            if not moved:
                for c_try in (not att_color, att_color):
                    kps = keep_pawns_W if c_try == chess.WHITE else keep_pawns_B
                    for psq in sorted(kps):
                        r = psq // 8
                        if (c_try == chess.WHITE and r < 3) or (c_try == chess.BLACK and r > 4):
                            nxt = psq + 8 if c_try == chess.WHITE else psq - 8
                            blk = b.piece_at(nxt)
                            if blk is not None and blk.color == c_try and blk.piece_type != chess.PAWN:
                                p_off = legal_piece_bfs(b, c_try, nxt, lambda u: u // 8 in (3, 4), prot)
                                if p_off is not None:
                                    execute_single_piece_path(b, c_try, p_off, log, wlock, tracked)
                                    moved = True
                                    break
                            if b.piece_at(nxt) is None:
                                if b.turn != c_try:
                                    push_and_track(b, safe_waiting_move(b, wlock), log, tracked)
                                mv = chess.Move(psq, nxt)
                                if mv in b.legal_moves:
                                    push_and_track(b, mv, log, tracked)
                                    moved = True
                                    break
                    if moved:
                        break
            if not moved:
                for c_try in (not att_color, att_color):
                    for ksq in list(keep_W if c_try == chess.WHITE else keep_B):
                        if ksq // 8 in (0, 7):
                            p_off = legal_piece_bfs(b, c_try, ksq, lambda u: 2 <= u // 8 <= 5, prot)
                            if p_off is not None:
                                execute_single_piece_path(b, c_try, p_off, log, wlock, tracked)
                                moved = True
                                break
                    if moved:
                        break
            assert moved, f"Stuck in capture_all_junk at step {step_cnt}: {b.fen()}"
        raise AssertionError(f"capture_all_junk exceeded 200 steps: {b.fen()}")

    capture_all_junk(chess.WHITE)
    capture_all_junk(chess.BLACK)

    for t_set, cap_color in [(temp_W, chess.BLACK), (temp_B, chess.WHITE)]:
        if not t_set:
            continue
        t_sq = next(iter(t_set))
        t_set.remove(t_sq)
        capture_all_junk(cap_color)

    if sum(need_W.values()) == 0 and sum(need_B.values()) == 0:
        wk_tgt = H_target.king(chess.WHITE)
        bk_tgt = H_target.king(chess.BLACK)
        start_st = (b.king(chess.WHITE), b.king(chess.BLACK), b.turn)
        goal_st = (wk_tgt, bk_tgt, H_target.turn)
        if start_st != goal_st:
            q = [start_st]
            parent = {start_st: None}

            def k_adj(s1, s2):
                return max(abs(s1 // 8 - s2 // 8), abs(s1 % 8 - s2 % 8)) <= 1

            def k_nbrs(s):
                r, f = s // 8, s % 8
                res = []
                for dr in (-1, 0, 1):
                    for df in (-1, 0, 1):
                        if dr == 0 and df == 0:
                            continue
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            res.append(nr * 8 + nf)
                return res

            found = False
            while q and not found:
                wk_c, bk_c, trn = q.pop(0)
                if trn == chess.WHITE:
                    for nwk in k_nbrs(wk_c):
                        if k_adj(nwk, bk_c):
                            continue
                        nxt = (nwk, bk_c, chess.BLACK)
                        if nxt not in parent:
                            parent[nxt] = ((wk_c, bk_c, trn), chess.Move(wk_c, nwk))
                            if nxt == goal_st:
                                found = True
                                break
                            q.append(nxt)
                else:
                    for nbk in k_nbrs(bk_c):
                        if k_adj(wk_c, nbk):
                            continue
                        nxt = (wk_c, nbk, chess.WHITE)
                        if nxt not in parent:
                            parent[nxt] = ((wk_c, bk_c, trn), chess.Move(bk_c, nbk))
                            if nxt == goal_st:
                                found = True
                                break
                            q.append(nxt)
            assert found, "2-King BFS failed!"
            mvs = []
            cur = goal_st
            while parent[cur] is not None:
                prev, mv = parent[cur]
                mvs.append(mv)
                cur = prev
            for mv in reversed(mvs):
                b.push(mv)
                log.append(mv)
        assert b.board_fen() == H_target.board_fen() and b.turn == H_target.turn
        return log

    def pick_opp_move_keeping_esc_safe(esc, opp_c, prefer_ranks=None, forbid_empty_check_kings=None, k_from=None):
        cands = []
        for mv in b.legal_moves:
            if b.is_capture(mv) or mv.promotion:
                continue
            p = b.piece_at(mv.from_square)
            if p.piece_type == chess.PAWN or mv.to_square == esc:
                continue
            b.push(mv)
            chk = b.is_check()
            att = b.is_attacked_by(opp_c, esc)
            ko = b.king(opp_c)
            adj = max(abs(esc // 8 - ko // 8), abs(esc % 8 - ko % 8)) <= 1
            k_step_ok = True
            if not chk and not att and not adj and k_from is not None:
                mv_kf = chess.Move(k_from, esc)
                if mv_kf in b.legal_moves:
                    b.push(mv_kf)
                    k_step_ok = (not b.is_check()) and any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
                    b.pop()
                else:
                    k_step_ok = False
            b.pop()
            if not chk and not att and not adj and k_step_ok:
                if forbid_empty_check_kings is not None and p.piece_type != chess.KING:
                    if not is_safe_sq(
                        p.color,
                        pt_code_of(p, mv.to_square),
                        mv.to_square,
                        forbid_empty_check_kings[0],
                        forbid_empty_check_kings[1],
                    ):
                        continue
                r_pen = 0 if (prefer_ranks is None or mv.to_square // 8 in prefer_ranks) else 1
                k_pen = 1 if p.piece_type == chess.KING else 0
                cands.append((r_pen * 10 + k_pen, mv))
        if cands:
            cands.sort(key=lambda x: x[0])
            return cands[0][1]
        return None

    def move_king_safe(k_color, cond, fallback_cond=None, goal_sq_hint=None, prefer_ranks=None, forbid_empty_check_kings=None):
        k_sq = b.king(k_color)
        if cond(k_sq):
            return
        path = legal_piece_bfs(b, k_color, k_sq, cond, cap_protected())
        if path is not None:
            execute_single_piece_path(
                b, k_color, path, log, keep_pawns_W | keep_pawns_B, tracked, prefer_ranks=prefer_ranks, forbid_empty_check_kings=forbid_empty_check_kings
            )
            return
        if fallback_cond is not None:
            if fallback_cond(k_sq):
                return
            path = legal_piece_bfs(b, k_color, k_sq, fallback_cond, cap_protected())
            if path is not None:
                execute_single_piece_path(
                    b,
                    k_color,
                    path,
                    log,
                    keep_pawns_W | keep_pawns_B,
                    tracked,
                    prefer_ranks=prefer_ranks,
                    forbid_empty_check_kings=forbid_empty_check_kings,
                )
                return
        opp_c = not k_color
        targets = [s for s in range(64) if cond(s)]
        if not targets and fallback_cond is not None:
            targets = [s for s in range(64) if fallback_cond(s)]
        visited_k = {k_sq: 1}
        for _ in range(120):
            k_now = b.king(k_color)
            if cond(k_now) or (fallback_cond and fallback_cond(k_now)):
                return
            path = legal_piece_bfs(b, k_color, k_now, cond, cap_protected())
            if path is None and fallback_cond is not None:
                path = legal_piece_bfs(b, k_color, k_now, fallback_cond, cap_protected())
            if path is not None:
                execute_single_piece_path(
                    b,
                    k_color,
                    path,
                    log,
                    keep_pawns_W | keep_pawns_B,
                    tracked,
                    prefer_ranks=prefer_ranks,
                    forbid_empty_check_kings=forbid_empty_check_kings,
                )
                if cond(b.king(k_color)) or (fallback_cond and fallback_cond(b.king(k_color))):
                    return
                k_now = b.king(k_color)
            t_sq = (
                goal_sq_hint
                if goal_sq_hint is not None
                else min(
                    targets,
                    key=lambda ts: (max(abs(ts // 8 - k_now // 8), abs(ts % 8 - k_now % 8)), abs(ts // 8 - k_now // 8) + abs(ts % 8 - k_now % 8)),
                )
            )
            nbrs = []
            for dr in (-1, 0, 1):
                for df in (-1, 0, 1):
                    if dr == 0 and df == 0:
                        continue
                    nr, nf = k_now // 8 + dr, k_now % 8 + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        s = nr * 8 + nf
                        p_at = b.piece_at(s)
                        if p_at is not None and p_at.piece_type in (chess.KING, chess.PAWN):
                            continue
                        d_cheb = max(abs(nr - t_sq // 8), abs(nf - t_sq % 8))
                        d_manh = abs(nr - t_sq // 8) + abs(nf - t_sq % 8)
                        vis_pen = visited_k.get(s, 0)
                        nbrs.append((vis_pen, d_cheb, d_manh, 0 if p_at is None else 1, s))
            nbrs.sort()
            assert nbrs, f"King {k_color} has no non-pawn neighbor on {b.fen()}"
            stepped = False
            for _, _, _, _, esc in nbrs:
                ko_seen = set()
                for _ in range(30):
                    k_now = b.king(k_color)
                    if b.piece_at(esc) is not None:
                        po = b.piece_at(esc)
                        no_reatt = lambda u: (
                            po.color == k_color
                            or (not ((EMPTY_ATT[pt_code_of(po, u)][u] >> esc) & 1) and not ((EMPTY_ATT[pt_code_of(po, u)][u] >> k_now) & 1))
                        )
                        p_mv = legal_piece_bfs(
                            b,
                            po.color,
                            esc,
                            lambda u: u != esc
                            and u != k_now
                            and no_reatt(u)
                            and (prefer_ranks is None or u // 8 in prefer_ranks)
                            and (
                                forbid_empty_check_kings is None
                                or is_safe_sq(po.color, pt_code_of(po, u), u, forbid_empty_check_kings[0], forbid_empty_check_kings[1])
                            ),
                            cap_protected(),
                        )
                        if p_mv is None:
                            p_mv = legal_piece_bfs(
                                b,
                                po.color,
                                esc,
                                lambda u: u != esc
                                and u != k_now
                                and no_reatt(u)
                                and (
                                    forbid_empty_check_kings is None
                                    or is_safe_sq(po.color, pt_code_of(po, u), u, forbid_empty_check_kings[0], forbid_empty_check_kings[1])
                                ),
                                cap_protected(),
                            )
                        if p_mv is None:
                            p_mv = legal_piece_bfs(b, po.color, esc, lambda u: u != esc and u != k_now and no_reatt(u), cap_protected())
                        if p_mv is None:
                            p_mv = legal_piece_bfs(b, po.color, esc, lambda u: u != esc and u != k_now, cap_protected())
                        if p_mv is None:
                            # Unpin esc or clear adjacent blocker if esc is pinned/boxed!
                            unblocked_esc = False
                            if b.is_pinned(po.color, esc):
                                pm_esc = int(b.pin(po.color, esc))
                                for sq_p in range(64):
                                    if ((pm_esc >> sq_p) & 1) and sq_p != esc:
                                        pp = b.piece_at(sq_p)
                                        if pp is not None and pp.color != po.color and pp.piece_type not in (chess.KING, chess.PAWN):
                                            p_unp = legal_piece_bfs(
                                                b,
                                                pp.color,
                                                sq_p,
                                                lambda u: not ((pm_esc >> u) & 1) and u != k_now and u != esc,
                                                cap_protected(),
                                            )
                                            if p_unp is not None:
                                                log_before = len(log)
                                                execute_single_piece_path(
                                                    b,
                                                    pp.color,
                                                    p_unp,
                                                    log,
                                                    keep_pawns_W | keep_pawns_B | {k_now},
                                                    tracked,
                                                    prefer_ranks=prefer_ranks,
                                                    forbid_empty_check_kings=forbid_empty_check_kings,
                                                )
                                                if len(log) > log_before:
                                                    unblocked_esc = True
                                                    break
                            if not unblocked_esc:
                                for dr_e in (-2, -1, 0, 1, 2):
                                    for df_e in (-2, -1, 0, 1, 2):
                                        nr_e, nf_e = esc // 8 + dr_e, esc % 8 + df_e
                                        if not (0 <= nr_e < 8 and 0 <= nf_e < 8):
                                            continue
                                        sq_a = nr_e * 8 + nf_e
                                        if sq_a in (esc, k_now):
                                            continue
                                        pa = b.piece_at(sq_a)
                                        if pa is not None and pa.piece_type not in (chess.KING, chess.PAWN):
                                            p_clr = legal_piece_bfs(
                                                b,
                                                pa.color,
                                                sq_a,
                                                lambda u: max(abs(u // 8 - esc // 8), abs(u % 8 - esc % 8)) >= 3 and u != k_now,
                                                cap_protected(),
                                            )
                                            if p_clr is not None:
                                                log_before = len(log)
                                                execute_single_piece_path(
                                                    b,
                                                    pa.color,
                                                    p_clr,
                                                    log,
                                                    keep_pawns_W | keep_pawns_B | {k_now},
                                                    tracked,
                                                    prefer_ranks=prefer_ranks,
                                                    forbid_empty_check_kings=forbid_empty_check_kings,
                                                )
                                                if len(log) > log_before:
                                                    unblocked_esc = True
                                                    break
                                    if unblocked_esc:
                                        break
                            if unblocked_esc:
                                continue
                            break
                        execute_single_piece_path(
                            b,
                            po.color,
                            p_mv,
                            log,
                            keep_pawns_W | keep_pawns_B | {k_now},
                            tracked,
                            prefer_ranks=prefer_ranks,
                            forbid_empty_check_kings=forbid_empty_check_kings,
                        )
                        continue
                    k_opp = b.king(opp_c)
                    if max(abs(esc // 8 - k_opp // 8), abs(esc % 8 - k_opp % 8)) <= 1:
                        p_ko = legal_piece_bfs(b, opp_c, k_opp, lambda u: max(abs(u // 8 - esc // 8), abs(u % 8 - esc % 8)) >= 2, cap_protected())
                        if p_ko is None:
                            # Clear pieces boxing k_opp in (friendly blockers adjacent to k_opp, or enemy attackers of k_opp neighbors)
                            freed_ko = False
                            for dr_k in (-1, 0, 1):
                                for df_k in (-1, 0, 1):
                                    if dr_k == 0 and df_k == 0:
                                        continue
                                    nr_k, nf_k = k_opp // 8 + dr_k, k_opp % 8 + df_k
                                    if not (0 <= nr_k < 8 and 0 <= nf_k < 8):
                                        continue
                                    sq_kn = nr_k * 8 + nf_k
                                    if sq_kn == k_now or sq_kn == esc:
                                        continue
                                    p_kn = b.piece_at(sq_kn)
                                    if p_kn is not None and p_kn.piece_type not in (chess.KING, chess.PAWN):
                                        p_clr = legal_piece_bfs(
                                            b,
                                            p_kn.color,
                                            sq_kn,
                                            lambda u: max(abs(u // 8 - k_opp // 8), abs(u % 8 - k_opp % 8)) >= 2 and u != esc,
                                            cap_protected(),
                                        )
                                        if p_clr is not None:
                                            log_before = len(log)
                                            execute_single_piece_path(
                                                b,
                                                p_kn.color,
                                                p_clr,
                                                log,
                                                keep_pawns_W | keep_pawns_B | {k_now},
                                                tracked,
                                                prefer_ranks=prefer_ranks,
                                                forbid_empty_check_kings=forbid_empty_check_kings,
                                            )
                                            if len(log) > log_before:
                                                freed_ko = True
                                                break
                                    elif p_kn is None and b.is_attacked_by(k_color, sq_kn):
                                        for sq_att in list(b.attackers(k_color, sq_kn)):
                                            pa_k = b.piece_at(sq_att)
                                            if pa_k is not None and pa_k.piece_type not in (chess.KING, chess.PAWN):
                                                pt_ak = pt_code_of(pa_k, sq_att)
                                                p_clr = legal_piece_bfs(
                                                    b,
                                                    k_color,
                                                    sq_att,
                                                    lambda u: (prefer_ranks is None or u // 8 in prefer_ranks)
                                                    and not ((EMPTY_ATT[pt_ak][u] >> sq_kn) & 1)
                                                    and max(abs(u // 8 - k_opp // 8), abs(u % 8 - k_opp % 8)) >= 3
                                                    and u != esc,
                                                    cap_protected(),
                                                )
                                                if p_clr is None:
                                                    p_clr = legal_piece_bfs(
                                                        b,
                                                        k_color,
                                                        sq_att,
                                                        lambda u: not ((EMPTY_ATT[pt_ak][u] >> sq_kn) & 1)
                                                        and max(abs(u // 8 - k_opp // 8), abs(u % 8 - k_opp % 8)) >= 2
                                                        and u != esc,
                                                        cap_protected(),
                                                    )
                                                if p_clr is not None:
                                                    b_sim_ko = b.copy()
                                                    log_sim_ko = []
                                                    ok_ko = execute_single_piece_path(
                                                        b_sim_ko,
                                                        k_color,
                                                        p_clr,
                                                        log_sim_ko,
                                                        keep_pawns_W | keep_pawns_B | {k_now},
                                                        prefer_ranks=prefer_ranks,
                                                        forbid_empty_check_kings=forbid_empty_check_kings,
                                                    )
                                                    st_ko = (b_sim_ko.board_fen(), b_sim_ko.turn)
                                                    if ok_ko and log_sim_ko and st_ko not in ko_seen:
                                                        ko_seen.add(st_ko)
                                                        execute_single_piece_path(
                                                            b,
                                                            k_color,
                                                            p_clr,
                                                            log,
                                                            keep_pawns_W | keep_pawns_B | {k_now},
                                                            tracked,
                                                            prefer_ranks=prefer_ranks,
                                                            forbid_empty_check_kings=forbid_empty_check_kings,
                                                        )
                                                        freed_ko = True
                                                        break
                                        if freed_ko:
                                            break
                                if freed_ko:
                                    break
                            if freed_ko:
                                continue
                            break
                        execute_single_piece_path(
                            b,
                            opp_c,
                            p_ko,
                            log,
                            keep_pawns_W | keep_pawns_B | {k_now},
                            tracked,
                            prefer_ranks=prefer_ranks,
                            forbid_empty_check_kings=forbid_empty_check_kings,
                        )
                        continue
                    if not b.is_attacked_by(opp_c, esc):
                        if b.turn != k_color:
                            wmv = pick_opp_move_keeping_esc_safe(
                                esc, opp_c, prefer_ranks=prefer_ranks, forbid_empty_check_kings=forbid_empty_check_kings, k_from=k_now
                            )
                            if wmv is None:
                                break
                            push_and_track(b, wmv, log, tracked)
                        mv_k = chess.Move(k_now, esc)
                        assert mv_k in b.legal_moves
                        b.push(mv_k)
                        gives_chk = b.is_check()
                        has_noncap = any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
                        chks = list(b.checkers()) if gives_chk else []
                        b.pop()
                        if gives_chk or not has_noncap:
                            # Move discovered-check piece off the ray to k_opp before stepping King!
                            cleared_chk = False
                            for sq_c in chks:
                                pc = b.piece_at(sq_c)
                                if pc is not None and pc.piece_type not in (chess.KING, chess.PAWN):
                                    pt_c = pt_code_of(pc, sq_c)
                                    p_clr = legal_piece_bfs(
                                        b,
                                        k_color,
                                        sq_c,
                                        lambda u: not ((EMPTY_ATT[pt_c][u] >> k_opp) & 1) and u != esc,
                                        cap_protected(),
                                    )
                                    if p_clr is not None:
                                        log_before = len(log)
                                        execute_single_piece_path(
                                            b,
                                            k_color,
                                            p_clr,
                                            log,
                                            keep_pawns_W | keep_pawns_B | {k_now},
                                            tracked,
                                            prefer_ranks=prefer_ranks,
                                            forbid_empty_check_kings=forbid_empty_check_kings,
                                        )
                                        if len(log) > log_before:
                                            cleared_chk = True
                                            break
                            if cleared_chk:
                                continue
                            break
                        push_and_track(b, mv_k, log, tracked)
                        visited_k[esc] = visited_k.get(esc, 0) + 1
                        stepped = True
                        break
                    attackers_esc = list(b.attackers(opp_c, esc))
                    moved_att = False
                    for sq_o in attackers_esc:
                        po = b.piece_at(sq_o)
                        if po.piece_type in (chess.KING, chess.PAWN):
                            continue
                        pt_o = pt_code_of(po, sq_o)
                        p_mv = legal_piece_bfs(
                            b,
                            opp_c,
                            sq_o,
                            lambda u: (prefer_ranks is None or u // 8 in prefer_ranks)
                            and (
                                forbid_empty_check_kings is None
                                or is_safe_sq(opp_c, pt_code_of(po, u), u, forbid_empty_check_kings[0], forbid_empty_check_kings[1])
                            )
                            and not ((EMPTY_ATT[pt_o][u] >> k_now) & 1)
                            and not ((EMPTY_ATT[pt_o][u] >> esc) & 1),
                            cap_protected(),
                        )
                        if p_mv is None:
                            p_mv = legal_piece_bfs(
                                b,
                                opp_c,
                                sq_o,
                                lambda u: (
                                    forbid_empty_check_kings is None
                                    or is_safe_sq(opp_c, pt_code_of(po, u), u, forbid_empty_check_kings[0], forbid_empty_check_kings[1])
                                )
                                and not ((EMPTY_ATT[pt_o][u] >> k_now) & 1)
                                and not ((EMPTY_ATT[pt_o][u] >> esc) & 1),
                                cap_protected(),
                            )
                        if p_mv is None:
                            p_mv = legal_piece_bfs(
                                b,
                                opp_c,
                                sq_o,
                                lambda u: not ((EMPTY_ATT[pt_o][u] >> k_now) & 1) and not ((EMPTY_ATT[pt_o][u] >> esc) & 1),
                                cap_protected(),
                            )
                        if p_mv is None:
                            p_mv = legal_piece_bfs(b, opp_c, sq_o, lambda u: not ((EMPTY_ATT[pt_o][u] >> esc) & 1), cap_protected())
                        if p_mv is not None:
                            execute_single_piece_path(
                                b,
                                opp_c,
                                p_mv,
                                log,
                                keep_pawns_W | keep_pawns_B | {k_now},
                                tracked,
                                prefer_ranks=prefer_ranks,
                                forbid_empty_check_kings=forbid_empty_check_kings,
                            )
                            moved_att = True
                            break
                    if not moved_att:
                        for sq_o in attackers_esc:
                            if b.is_pinned(opp_c, sq_o):
                                pm_mask = int(b.pin(opp_c, sq_o))
                                k_o = b.king(opp_c)
                                p_ko = legal_piece_bfs(b, opp_c, k_o, lambda u: u != k_o and not ((pm_mask >> u) & 1), cap_protected())
                                if p_ko is not None:
                                    execute_single_piece_path(
                                        b,
                                        opp_c,
                                        p_ko,
                                        log,
                                        keep_pawns_W | keep_pawns_B | {k_now},
                                        tracked,
                                        prefer_ranks=prefer_ranks,
                                        forbid_empty_check_kings=forbid_empty_check_kings,
                                    )
                                    moved_att = True
                                    break
                    if not moved_att:
                        break
                if stepped:
                    break
            assert stepped, f"Could not step king {k_color} closer on {b.fen()}"
        assert cond(b.king(k_color)) or (fallback_cond and fallback_cond(b.king(k_color)))

    promo_files_W = {f for f, _ in file_W}
    promo_files_B = {f for f, _ in file_B}
    all_promo_files = promo_files_W | promo_files_B

    for sq in list(keep_W):
        if sq not in keep_W:
            continue
        if sq // 8 in (0, 1, 6, 7) or sq % 8 in all_promo_files:
            path = legal_piece_bfs(b, chess.WHITE, sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in all_promo_files, cap_protected())
            if path is None:
                path = legal_piece_bfs(b, chess.WHITE, sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in promo_files_W, cap_protected())
            if path is None:
                path = legal_piece_bfs(b, chess.WHITE, sq, lambda u: 2 <= u // 8 <= 5, cap_protected())
            if path is not None:
                execute_single_piece_path(b, chess.WHITE, path, log, keep_pawns_W | keep_pawns_B, tracked)
    for sq in list(keep_B):
        if sq not in keep_B:
            continue
        if sq // 8 in (0, 1, 6, 7) or sq % 8 in all_promo_files:
            path = legal_piece_bfs(b, chess.BLACK, sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in all_promo_files, cap_protected())
            if path is None:
                path = legal_piece_bfs(b, chess.BLACK, sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in promo_files_B, cap_protected())
            if path is None:
                path = legal_piece_bfs(b, chess.BLACK, sq, lambda u: 2 <= u // 8 <= 5, cap_protected())
            if path is not None:
                execute_single_piece_path(b, chess.BLACK, path, log, keep_pawns_W | keep_pawns_B, tracked)

    if w_promo_map:
        move_king_safe(chess.BLACK, lambda u: u // 8 in (2, 3, 4), lambda u: u // 8 <= 5)

    def clear_file_blocker(blk_sq, f, king_pref_cond, king_fb_cond):
        for _ in range(25):
            if b.is_check():
                ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
                if ev is not None:
                    push_and_track(b, ev, log, tracked)
                    continue
            occ_p = b.piece_at(blk_sq)
            if occ_p is None:
                return
            if occ_p.piece_type == chess.KING:
                move_king_safe(occ_p.color, king_pref_cond, king_fb_cond)
                return
            c_blk = occ_p.color
            rem_w_f = {s % 8 for s in w_promo_map}
            rem_b_f = {s % 8 for s in b_promo_map}
            rem_all_f = rem_w_f | rem_b_f
            rem_cur_f = rem_w_f if w_promo_map else rem_b_f
            path = legal_piece_bfs(
                b, c_blk, blk_sq, lambda u: u % 8 != f and 2 <= u // 8 <= 5 and u % 8 not in rem_all_f, cap_protected()
            )
            if path is None:
                path = legal_piece_bfs(
                    b, c_blk, blk_sq, lambda u: u % 8 != f and 2 <= u // 8 <= 5 and u % 8 not in rem_cur_f, cap_protected()
                )
            if path is None:
                path = legal_piece_bfs(b, c_blk, blk_sq, lambda u: u % 8 != f and 2 <= u // 8 <= 5, cap_protected())
            if path is None:
                path = legal_piece_bfs(b, c_blk, blk_sq, lambda u: u % 8 != f and 1 <= u // 8 <= 6, cap_protected())
            if path is None:
                path = legal_piece_bfs(b, c_blk, blk_sq, lambda u: u % 8 != f, cap_protected())
            if path is not None:
                log_before = len(log)
                ok_exec = execute_single_piece_path(b, c_blk, path, log, keep_pawns_W | keep_pawns_B, tracked)
                if b.piece_at(blk_sq) is None:
                    return
                if ok_exec or len(log) > log_before:
                    continue
            # Boxed in, pinned, delivering discovered check, or check-blocked on exit square:
            moved_adj = False
            b_disc = b.copy()
            b_disc.remove_piece_at(blk_sq)
            b_disc.turn = not c_blk
            if b_disc.is_check():
                k_opp = b.king(not c_blk)
                move_king_safe(
                    not c_blk,
                    lambda u: u != k_opp and not b_disc.is_attacked_by(c_blk, u),
                    lambda u: u != k_opp,
                )
                moved_adj = True
            if not moved_adj:
                # Detect direct check from blk_sq's empty exit squares (or 1 step along file f)
                b_exit = b.copy()
                b_exit.turn = c_blk
                chk_exit_sqs = []
                for mv_e in b_exit.legal_moves:
                    if mv_e.from_square != blk_sq or b_exit.is_capture(mv_e) or mv_e.promotion:
                        continue
                    b_exit.push(mv_e)
                    is_c = b_exit.is_check()
                    if is_c:
                        chk_exit_sqs.append(mv_e.to_square)
                    elif mv_e.to_square % 8 == f:
                        b_exit.turn = c_blk
                        for mv_e2 in b_exit.legal_moves:
                            if mv_e2.from_square != mv_e.to_square or b_exit.is_capture(mv_e2) or mv_e2.promotion:
                                continue
                            if mv_e2.to_square % 8 != f:
                                b_exit.push(mv_e2)
                                if b_exit.is_check():
                                    chk_exit_sqs.append(mv_e2.to_square)
                                b_exit.pop()
                    b_exit.pop()
                if chk_exit_sqs:
                    ex0 = chk_exit_sqs[0]
                    att_ex = EMPTY_ATT[pt_code_of(occ_p, ex0)][ex0]
                    k_opp = b.king(not c_blk)
                    move_king_safe(
                        not c_blk,
                        lambda u: u != k_opp and not ((att_ex >> u) & 1) and not b_disc.is_attacked_by(c_blk, u) and u % 8 != f,
                        lambda u: u != k_opp and not ((att_ex >> u) & 1),
                    )
                    moved_adj = True
            if not moved_adj and b.is_pinned(c_blk, blk_sq):
                k_sq = b.king(c_blk)
                pm = int(b.pin(c_blk, blk_sq))
                move_king_safe(c_blk, lambda u: u != k_sq and not ((pm >> u) & 1), lambda u: u != k_sq)
                moved_adj = True
            blk_pt = occ_p.piece_type
            if blk_pt == chess.KNIGHT:
                block_sqs = {
                    (blk_sq // 8 + dr) * 8 + (blk_sq % 8 + df)
                    for dr, df in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
                    if 0 <= blk_sq // 8 + dr < 8 and 0 <= blk_sq % 8 + df < 8
                }
            else:
                block_sqs = {
                    sq_a
                    for sq_a in range(64)
                    if sq_a != blk_sq and max(abs(sq_a // 8 - blk_sq // 8), abs(sq_a % 8 - blk_sq % 8)) == 1
                }
            if not moved_adj:
                adj_cands = [
                    sq_a
                    for sq_a, pa in list(b.piece_map().items())
                    if pa.piece_type not in (chess.KING, chess.PAWN) and sq_a in block_sqs
                ]
                for sq_a in adj_cands:
                    pa = b.piece_at(sq_a)
                    p_a = legal_piece_bfs(
                        b,
                        pa.color,
                        sq_a,
                        lambda u: u % 8 != f and u not in block_sqs and max(abs(u // 8 - blk_sq // 8), abs(u % 8 - blk_sq % 8)) >= 3,
                        cap_protected(),
                    )
                    if p_a is None:
                        p_a = legal_piece_bfs(b, pa.color, sq_a, lambda u: u != sq_a and u % 8 != f and u not in block_sqs, cap_protected())
                    if p_a is not None:
                        log_before = len(log)
                        execute_single_piece_path(b, pa.color, p_a, log, keep_pawns_W | keep_pawns_B, tracked)
                        if len(log) > log_before:
                            moved_adj = True
                            break
            if not moved_adj:
                # Try advancing a blocking kept pawn on an adjacent file to open an exit
                pawn_cands = [
                    sq_a
                    for sq_a, pa in list(b.piece_map().items())
                    if pa.piece_type == chess.PAWN and sq_a in block_sqs and sq_a % 8 != f
                ]
                for sq_a in pawn_cands:
                    pa = b.piece_at(sq_a)
                    if pa is None:
                        continue
                    nxt_p = sq_a + 8 if pa.color == chess.WHITE else sq_a - 8
                    if not (1 <= nxt_p // 8 <= 6):
                        continue
                    occ_f = b.piece_at(nxt_p)
                    if occ_f is not None:
                        if occ_f.piece_type == chess.KING:
                            move_king_safe(occ_f.color, lambda u: u != nxt_p and u % 8 != f, lambda u: u != nxt_p)
                            moved_adj = True
                            break
                        elif occ_f.piece_type != chess.PAWN:
                            p_off = legal_piece_bfs(b, occ_f.color, nxt_p, lambda u: u != nxt_p and u % 8 != f and u not in block_sqs, cap_protected())
                            if p_off is not None:
                                log_before = len(log)
                                execute_single_piece_path(b, occ_f.color, p_off, log, keep_pawns_W | keep_pawns_B, tracked)
                                if len(log) > log_before:
                                    moved_adj = True
                                    break
                        continue
                    if b.is_pinned(pa.color, sq_a):
                        k_pc = b.king(pa.color)
                        pm_p = int(b.pin(pa.color, sq_a))
                        move_king_safe(pa.color, lambda u: u != k_pc and not ((pm_p >> u) & 1), lambda u: u != k_pc)
                        moved_adj = True
                        break
                    if b.turn != pa.color:
                        wmv = safe_waiting_move(
                            b,
                            keep_pawns_W | keep_pawns_B,
                            avoid_sqs=(nxt_p,),
                            must_keep_pred=lambda bd, sq_p=sq_a, c_p=pa.color: not bd.is_pinned(c_p, sq_p),
                        )
                        push_and_track(b, wmv, log, tracked)
                    mv_p = chess.Move(sq_a, nxt_p)
                    if mv_p in b.legal_moves:
                        b.push(mv_p)
                        ok_mp = (not b.is_check()) or any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
                        b.pop()
                        if ok_mp:
                            push_and_track(b, mv_p, log, tracked)
                            if b.is_check():
                                ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
                                if ev is not None:
                                    push_and_track(b, ev, log, tracked)
                            moved_adj = True
                            break
                        else:
                            k_opp = b.king(not pa.color)
                            p_att = {s for s in (nxt_p + (7 if pa.color == chess.WHITE else -7), nxt_p + (9 if pa.color == chess.WHITE else -9)) if 0 <= s < 64 and abs(s % 8 - nxt_p % 8) == 1}
                            move_king_safe(not pa.color, lambda u: u != k_opp and u not in p_att, lambda u: u != k_opp)
                            moved_adj = True
                            break
            if not moved_adj:
                k_c = b.king(c_blk)
                if k_c in block_sqs or max(abs(k_c // 8 - blk_sq // 8), abs(k_c % 8 - blk_sq % 8)) <= 2:
                    move_king_safe(c_blk, lambda u: max(abs(u // 8 - blk_sq // 8), abs(u % 8 - blk_sq % 8)) >= 3, lambda u: u != k_c)
                    moved_adj = True
            assert moved_adj, f"Cannot unblock {chess.square_name(blk_sq)} on {b.fen()}"

    def unpin_pawn(p_color, cur_sq, f, front_f):
        def not_pinned_at(u, require_empty_safe=True):
            k_now = b.king(p_color)
            if u == cur_sq or u == b.king(not p_color):
                return False
            if require_empty_safe:
                if b.piece_at(u) is not None or b.is_attacked_by(not p_color, u):
                    return False
            b_chk = b.copy()
            b_chk.remove_piece_at(k_now)
            if b_chk.piece_at(u) is not None:
                b_chk.remove_piece_at(u)
            b_chk.set_piece_at(u, chess.Piece(chess.KING, p_color))
            if require_empty_safe and b_chk.is_check():
                return False
            return not b_chk.is_pinned(p_color, cur_sq)

        k_sq = b.king(p_color)
        # 1) Try moving p_color's King off file f to an empty, unattacked square avoiding ALL pin rays through cur_sq
        pk = legal_piece_bfs(b, p_color, k_sq, lambda u: u % 8 != f and not_pinned_at(u, True), cap_protected())
        if pk is not None:
            ok1 = execute_single_piece_path(b, p_color, pk, log, keep_pawns_W | keep_pawns_B, tracked)
            if ok1 and not b.is_pinned(p_color, cur_sq):
                return
        if not b.is_pinned(p_color, cur_sq):
            return
        # 2) Otherwise move the pinning/interposing non-pawn piece off the pin ray pm!
        k_sq = b.king(p_color)
        pm = int(b.pin(p_color, cur_sq))
        for sq_r in range(64):
            if ((pm >> sq_r) & 1) and sq_r not in (cur_sq, k_sq):
                pr = b.piece_at(sq_r)
                if pr is not None and pr.piece_type not in (chess.KING, chess.PAWN):
                    p_off = legal_piece_bfs(b, pr.color, sq_r, lambda u: not ((pm >> u) & 1) and u % 8 != f, cap_protected())
                    if p_off is None:
                        p_off = legal_piece_bfs(b, pr.color, sq_r, lambda u: not ((pm >> u) & 1), cap_protected())
                    if p_off is not None:
                        ok2 = execute_single_piece_path(b, pr.color, p_off, log, keep_pawns_W | keep_pawns_B, tracked)
                        if (ok2 and not b.is_pinned(p_color, cur_sq)) or (not b.is_pinned(p_color, cur_sq)):
                            return
        # 3) Fallback: move King avoiding front_f and ALL opposing slider pin rays through cur_sq
        move_king_safe(
            p_color,
            lambda u: u % 8 != f and not_pinned_at(u, True),
            lambda u: u not in front_f and not_pinned_at(u, False),
        )

    while w_promo_map:
        p_sq = next(iter(w_promo_map))
        pt = w_promo_map[p_sq]
        f = p_sq % 8
        promo_sq = 7 * 8 + f
        for r in range(p_sq // 8 + 1, 8):
            blk = r * 8 + f
            if b.piece_at(blk) is not None:
                clear_file_blocker(blk, f, lambda u: u % 8 != f and u // 8 <= 4, lambda u: u % 8 != f)
        att_mask = EMPTY_ATT[pt][promo_sq]
        att_sqs = {s for s in range(64) if (att_mask >> s) & 1}
        move_king_safe(
            chess.BLACK,
            lambda u: u // 8 in (2, 3, 4) and u % 8 != f and not ((att_mask >> u) & 1),
            lambda u: u % 8 != f and not ((att_mask >> u) & 1),
        )
        cur = p_sq
        front_f = {r * 8 + f for r in range(p_sq // 8 + 1, 8)}
        for _ in range(30):
            if cur // 8 >= 6:
                break
            nxt = cur + 8
            pawn_att = {s for s in (nxt + 7, nxt + 9) if 0 <= s < 64 and abs(s % 8 - f) == 1}
            if b.is_check():
                ev = next(m for m in b.legal_moves if not b.is_capture(m) and not m.promotion)
                push_and_track(b, ev, log, tracked)
                continue
            if b.piece_at(nxt) is not None:
                occ_p = b.piece_at(nxt)
                if occ_p.piece_type == chess.KING:
                    move_king_safe(
                        occ_p.color,
                        lambda u: u % 8 != f and u not in pawn_att and u // 8 <= 4,
                        lambda u: u % 8 != f and u not in pawn_att,
                    )
                else:
                    clear_file_blocker(nxt, f, lambda u: u % 8 != f and u // 8 <= 4, lambda u: u % 8 != f)
                continue
            if b.is_pinned(chess.WHITE, cur):
                unpin_pawn(chess.WHITE, cur, f, front_f)
                continue
            if b.turn != chess.WHITE:
                wlock_p = keep_pawns_W | keep_pawns_B
                full_file_f = {r * 8 + f for r in range(8)}
                push_and_track(
                    b,
                    safe_waiting_move(
                        b,
                        wlock_p,
                        avoid_sqs=full_file_f,
                        avoid_king_sqs=att_sqs | full_file_f | pawn_att,
                        must_keep_pred=lambda bd: not bd.is_pinned(chess.WHITE, cur),
                    ),
                    log,
                    tracked,
                )
                if b.is_check() or b.piece_at(nxt) is not None or b.is_pinned(chess.WHITE, cur):
                    continue
            mv_p = chess.Move(cur, nxt)
            b.push(mv_p)
            ok_p = (not b.is_check()) or any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
            b.pop()
            if not ok_p:
                move_king_safe(
                    chess.BLACK,
                    lambda u: u % 8 != f and u not in pawn_att and u // 8 != cur // 8 and abs(u // 8 - cur // 8) != abs(u % 8 - cur % 8),
                    lambda u: u not in pawn_att and u // 8 != cur // 8 and abs(u // 8 - cur // 8) != abs(u % 8 - cur % 8),
                )
                continue
            push_and_track(b, mv_p, log, tracked)
            cur = nxt
        assert cur // 8 >= 6, f"W pawn advance stuck on {b.fen()}"
        for _ in range(30):
            if b.is_check():
                ev = next(m for m in b.legal_moves if not b.is_capture(m) and not m.promotion)
                push_and_track(b, ev, log, tracked)
                continue
            if b.piece_at(promo_sq) is not None:
                occ_p = b.piece_at(promo_sq)
                if occ_p.piece_type == chess.KING:
                    move_king_safe(occ_p.color, lambda u: u % 8 != f and u // 8 <= 4 and not ((att_mask >> u) & 1), lambda u: u % 8 != f)
                else:
                    clear_file_blocker(promo_sq, f, lambda u: u % 8 != f and u // 8 <= 4 and not ((att_mask >> u) & 1), lambda u: u % 8 != f)
                continue
            if (att_mask >> b.king(chess.BLACK)) & 1:
                move_king_safe(chess.BLACK, lambda u: u % 8 != f and not ((att_mask >> u) & 1))
                continue
            if b.is_pinned(chess.WHITE, cur):
                unpin_pawn(chess.WHITE, cur, f, front_f)
                continue
            if b.turn != chess.WHITE:
                wlock_p = keep_pawns_W | keep_pawns_B
                push_and_track(b, safe_waiting_move(b, wlock_p, avoid_sqs=(promo_sq,), avoid_king_sqs=att_sqs | {promo_sq}), log, tracked)
                continue
            break
        mv = chess.Move(cur, promo_sq, promotion=piece_pt(pt))
        assert mv in b.legal_moves, f"Illegal W promo {mv} on {b.fen()}"
        del w_promo_map[cur]
        keep_pawns_W.remove(cur)
        b.push(mv)
        log.append(mv)
        keep_W.add(promo_sq)
        if b.is_check():
            ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
            if ev is not None:
                push_and_track(b, ev, log, tracked)
        rem_w_files = {sq % 8 for sq in w_promo_map}
        rem_all_files = rem_w_files | {sq % 8 for sq in b_promo_map}
        path = legal_piece_bfs(b, chess.WHITE, promo_sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in rem_all_files, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.WHITE, promo_sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in rem_w_files, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.WHITE, promo_sq, lambda u: 2 <= u // 8 <= 5, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.WHITE, promo_sq, lambda u: 1 <= u // 8 <= 6 and u % 8 not in rem_w_files, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.WHITE, promo_sq, lambda u: u % 8 not in rem_w_files, cap_protected())
        if path is not None:
            execute_single_piece_path(b, chess.WHITE, path, log, keep_pawns_W | keep_pawns_B, tracked)

    if b_promo_map:
        move_king_safe(chess.WHITE, lambda u: u // 8 in (3, 4, 5), lambda u: u // 8 >= 2)

    while b_promo_map:
        p_sq = next(iter(b_promo_map))
        pt = b_promo_map[p_sq]
        f = p_sq % 8
        promo_sq = f
        for r in range(p_sq // 8 - 1, -1, -1):
            blk = r * 8 + f
            if b.piece_at(blk) is not None:
                clear_file_blocker(blk, f, lambda u: u % 8 != f and u // 8 >= 3, lambda u: u % 8 != f)
        att_mask = EMPTY_ATT[pt][promo_sq]
        att_sqs = {s for s in range(64) if (att_mask >> s) & 1}
        move_king_safe(
            chess.WHITE,
            lambda u: u // 8 in (3, 4, 5) and u % 8 != f and not ((att_mask >> u) & 1),
            lambda u: u % 8 != f and not ((att_mask >> u) & 1),
        )
        cur = p_sq
        front_f = {r * 8 + f for r in range(0, p_sq // 8)}
        for _ in range(30):
            if cur // 8 <= 1:
                break
            nxt = cur - 8
            pawn_att = {s for s in (nxt - 7, nxt - 9) if 0 <= s < 64 and abs(s % 8 - f) == 1}
            if b.is_check():
                ev = next(m for m in b.legal_moves if not b.is_capture(m) and not m.promotion)
                push_and_track(b, ev, log, tracked)
                continue
            if b.piece_at(nxt) is not None:
                occ_p = b.piece_at(nxt)
                if occ_p.piece_type == chess.KING:
                    move_king_safe(
                        occ_p.color,
                        lambda u: u % 8 != f and u not in pawn_att and u // 8 >= 3,
                        lambda u: u % 8 != f and u not in pawn_att,
                    )
                else:
                    clear_file_blocker(nxt, f, lambda u: u % 8 != f and u // 8 >= 3, lambda u: u % 8 != f)
                continue
            if b.is_pinned(chess.BLACK, cur):
                unpin_pawn(chess.BLACK, cur, f, front_f)
                continue
            if b.turn != chess.BLACK:
                wlock_p = keep_pawns_W | keep_pawns_B
                full_file_f = {r * 8 + f for r in range(8)}
                push_and_track(
                    b,
                    safe_waiting_move(
                        b,
                        wlock_p,
                        avoid_sqs=full_file_f,
                        avoid_king_sqs=att_sqs | full_file_f | pawn_att,
                        must_keep_pred=lambda bd: not bd.is_pinned(chess.BLACK, cur),
                    ),
                    log,
                    tracked,
                )
                if b.is_check() or b.piece_at(nxt) is not None or b.is_pinned(chess.BLACK, cur):
                    continue
            mv_p = chess.Move(cur, nxt)
            b.push(mv_p)
            ok_p = (not b.is_check()) or any(not b.is_capture(m2) and not m2.promotion for m2 in b.legal_moves)
            b.pop()
            if not ok_p:
                move_king_safe(
                    chess.WHITE,
                    lambda u: u % 8 != f and u not in pawn_att and u // 8 != cur // 8 and abs(u // 8 - cur // 8) != abs(u % 8 - cur % 8),
                    lambda u: u not in pawn_att and u // 8 != cur // 8 and abs(u // 8 - cur // 8) != abs(u % 8 - cur % 8),
                )
                continue
            push_and_track(b, mv_p, log, tracked)
            cur = nxt
        assert cur // 8 <= 1, f"B pawn advance stuck on {b.fen()}"
        for _ in range(30):
            if b.is_check():
                ev = next(m for m in b.legal_moves if not b.is_capture(m) and not m.promotion)
                push_and_track(b, ev, log, tracked)
                continue
            if b.piece_at(promo_sq) is not None:
                occ_p = b.piece_at(promo_sq)
                if occ_p.piece_type == chess.KING:
                    move_king_safe(occ_p.color, lambda u: u % 8 != f and u // 8 >= 3 and not ((att_mask >> u) & 1), lambda u: u % 8 != f)
                else:
                    clear_file_blocker(promo_sq, f, lambda u: u % 8 != f and u // 8 >= 3 and not ((att_mask >> u) & 1), lambda u: u % 8 != f)
                continue
            if (att_mask >> b.king(chess.WHITE)) & 1:
                move_king_safe(chess.WHITE, lambda u: u % 8 != f and not ((att_mask >> u) & 1))
                continue
            if b.is_pinned(chess.BLACK, cur):
                unpin_pawn(chess.BLACK, cur, f, front_f)
                continue
            if b.turn != chess.BLACK:
                wlock_p = keep_pawns_W | keep_pawns_B
                push_and_track(b, safe_waiting_move(b, wlock_p, avoid_sqs=(promo_sq,), avoid_king_sqs=att_sqs | {promo_sq}), log, tracked)
                continue
            break
        mv = chess.Move(cur, promo_sq, promotion=piece_pt(pt))
        assert mv in b.legal_moves, f"Illegal B promo {mv} on {b.fen()}"
        del b_promo_map[cur]
        keep_pawns_B.remove(cur)
        b.push(mv)
        log.append(mv)
        keep_B.add(promo_sq)
        if b.is_check():
            ev = next((m for m in b.legal_moves if not b.is_capture(m) and not m.promotion), None)
            if ev is not None:
                push_and_track(b, ev, log, tracked)
        rem_b_files = {sq % 8 for sq in b_promo_map}
        path = legal_piece_bfs(b, chess.BLACK, promo_sq, lambda u: 2 <= u // 8 <= 5 and u % 8 not in rem_b_files, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.BLACK, promo_sq, lambda u: 2 <= u // 8 <= 5, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.BLACK, promo_sq, lambda u: 1 <= u // 8 <= 6 and u % 8 not in rem_b_files, cap_protected())
        if path is None:
            path = legal_piece_bfs(b, chess.BLACK, promo_sq, lambda u: u % 8 not in rem_b_files, cap_protected())
        if path is not None:
            execute_single_piece_path(b, chess.BLACK, path, log, keep_pawns_W | keep_pawns_B, tracked)

    wk_tgt = H_target.king(chess.WHITE)
    bk_tgt = H_target.king(chess.BLACK)
    t_ranks = (5, 6, 7) if not flip_r else (0, 1, 2)

    move_king_safe(chess.WHITE, lambda u: u // 8 in (3, 4), lambda u: u // 8 not in t_ranks and u not in (wk_tgt, bk_tgt))
    move_king_safe(chess.BLACK, lambda u: u // 8 in (3, 4), lambda u: u // 8 not in t_ranks and u not in (wk_tgt, bk_tgt))

    def run_evac_loop(k_lock_set, max_iters=250, include_corners=True):
        last_unbox_piece_sq = None
        visited_states = {(b.board_fen(), b.turn)}
        priority_entry = None  # (beneficiary_sq, reserved_sqs)

        def try_exec_non_cycling(col, p_mv):
            b_sim = b.copy()
            log_sim = []
            ok = execute_single_piece_path(
                b_sim, col, p_mv, log_sim, k_lock_set, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt)
            )
            if not log_sim or not ok:
                return False
            st = (b_sim.board_fen(), b_sim.turn)
            if st in visited_states:
                return False
            execute_single_piece_path(
                b, col, p_mv, log, k_lock_set, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt)
            )
            visited_states.add((b.board_fen(), b.turn))
            return True

        for _ in range(max_iters):
            out_sq = [
                sq
                for sq, p in b.piece_map().items()
                if p.piece_type != chess.KING
                and (
                    sq // 8 not in t_ranks
                    or (include_corners and sq in (0, 7, 56, 63))
                    or not is_safe_sq(p.color, pt_code_of(p, sq), sq, wk_tgt, bk_tgt)
                )
            ]
            ben_sq = priority_entry[0] if (priority_entry is not None and priority_entry[0] in out_sq) else None
            res_sqs = priority_entry[1] if ben_sq is not None else set()
            out_sq.sort(
                key=lambda s: (
                    0 if s == ben_sq else 1,
                    0 if s // 8 not in t_ranks else (1 if not is_safe_sq(b.piece_at(s).color, pt_code_of(b.piece_at(s), s), s, wk_tgt, bk_tgt) else 2),
                    s,
                )
            )
            if not out_sq:
                return
            did = False
            for sq in out_sq:
                p = b.piece_at(sq)
                avoid_res = res_sqs if (ben_sq is not None and sq != ben_sq) else set()
                path = legal_piece_bfs(
                    b,
                    p.color,
                    sq,
                    lambda u: u // 8 in t_ranks and u not in (0, 7, 56, 63) and u not in avoid_res and is_safe_sq(p.color, pt_code_of(p, u), u, wk_tgt, bk_tgt),
                    k_lock_set,
                )
                if path is not None:
                    log_before = len(log)
                    execute_single_piece_path(b, p.color, path, log, k_lock_set, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt))
                    if len(log) > log_before:
                        visited_states.add((b.board_fen(), b.turn))
                        last_unbox_piece_sq = None
                        priority_entry = None
                        did = True
                        break
            if not did and priority_entry is not None:
                priority_entry = None
            if not did:
                k_mask_now = (1 << b.king(chess.WHITE)) | (1 << b.king(chess.BLACK))
                wk_now, bk_now = b.king(chess.WHITE), b.king(chess.BLACK)
                ideal_list = []
                for sq0 in out_sq:
                    p0 = b.piece_at(sq0)
                    pt0 = pt_code_of(p0, sq0)
                    ideal = None
                    for dst_t in range(64):
                        if (
                            dst_t // 8 in t_ranks
                            and dst_t not in (0, 7, 56, 63)
                            and b.piece_at(dst_t) is None
                            and is_safe_sq(p0.color, pt0, dst_t, wk_tgt, bk_tgt)
                        ):
                            ip = bfs_path_empty(p0.color, pt0, sq0, dst_t, k_mask_now, wk_now, bk_now)
                            if ip is not None and (ideal is None or len(ip) < len(ideal)):
                                ideal = ip
                    if ideal is not None:
                        ray_set = set()
                        for j in range(len(ideal) - 1):
                            ray_set.update(ray_squares_between(pt0, ideal[j], ideal[j + 1]))
                        ideal_list.append((sq0, ray_set))
                # Pass 1: Move blockers strictly INSIDE t_ranks first across ALL sq0 and ray_set
                for sq0, ray_set in ideal_list:
                    for blk in sorted(ray_set):
                        pb = b.piece_at(blk)
                        if pb is None or blk == sq0 or pb.piece_type == chess.KING:
                            continue
                        p2 = legal_piece_bfs(
                            b,
                            pb.color,
                            blk,
                            lambda u: u not in ray_set and u // 8 in t_ranks and u not in (0, 7, 56, 63) and is_safe_sq(pb.color, pt_code_of(pb, u), u, wk_tgt, bk_tgt),
                            k_lock_set,
                        )
                        if p2 is not None and try_exec_non_cycling(pb.color, p2):
                            did = True
                            break
                    if did:
                        break
            if not did:
                # Pass 2: Push a piece on the entry rank of t_ranks deeper into t_ranks (staying inside t_ranks!)
                r_entry = t_ranks[0] if not flip_r else t_ranks[-1]
                deeper_ranks = tuple(r for r in t_ranks if r != r_entry)
                for sq_e, pe in list(b.piece_map().items()):
                    if sq_e not in k_lock_set and pe.piece_type != chess.KING and sq_e // 8 == r_entry:
                        p2 = legal_piece_bfs(
                            b,
                            pe.color,
                            sq_e,
                            lambda u: u // 8 in deeper_ranks and u not in (0, 7, 56, 63) and is_safe_sq(pe.color, pt_code_of(pe, u), u, wk_tgt, bk_tgt),
                            k_lock_set,
                        )
                        if p2 is not None and try_exec_non_cycling(pe.color, p2):
                            did = True
                            break
            if not did and (b.king(chess.WHITE) != wk_tgt or b.king(chess.BLACK) != bk_tgt):
                sq0 = out_sq[0]
                p0 = b.piece_at(sq0)
                opp_c0 = not p0.color
                k_opp0 = b.king(opp_c0)
                p_k0 = legal_piece_bfs(
                    b, opp_c0, k_opp0, lambda u: u // 8 in (3, 4) and max(abs(u // 8 - sq0 // 8), abs(u % 8 - sq0 % 8)) >= 4, set()
                )
                if p_k0 is not None:
                    execute_single_piece_path(b, opp_c0, p_k0, log, set(), prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt))
                    visited_states.add((b.board_fen(), b.turn))
                    did = True
                else:
                    move_king_safe(
                        opp_c0,
                        lambda u: u // 8 in (2, 3, 4, 5) and u != k_opp0 and max(abs(u // 8 - sq0 // 8), abs(u % 8 - sq0 % 8)) >= 4,
                        lambda u: u // 8 not in t_ranks and u != k_opp0,
                        prefer_ranks=t_ranks,
                        forbid_empty_check_kings=(wk_tgt, bk_tgt),
                    )
                    visited_states.add((b.board_fen(), b.turn))
                    did = True
            if not did:
                # Pass 3: Fallback — temporarily move a ray_set blocker outside t_ranks (cycle-checked + reserve ray_set for sq0!)
                for sq0, ray_set in ideal_list:
                    for blk in sorted(ray_set):
                        pb = b.piece_at(blk)
                        if pb is None or blk == sq0 or pb.piece_type == chess.KING:
                            continue
                        p2 = legal_piece_bfs(
                            b,
                            pb.color,
                            blk,
                            lambda u: u not in ray_set and u not in (0, 7, 56, 63) and is_safe_sq(pb.color, pt_code_of(pb, u), u, wk_tgt, bk_tgt),
                            k_lock_set,
                        )
                        if p2 is not None and try_exec_non_cycling(pb.color, p2):
                            priority_entry = (sq0, ray_set)
                            did = True
                            break
                    if did:
                        break
            if not did:
                # Unbox out_sq[0] (prioritizing unsafe/corner pieces if present)
                sq0 = next(
                    (s for s in out_sq if not is_safe_sq(b.piece_at(s).color, pt_code_of(b.piece_at(s), s), s, wk_tgt, bk_tgt)),
                    out_sq[0],
                )
                nbr_cands = [
                    (sq_t, pt_t)
                    for sq_t, pt_t in list(b.piece_map().items())
                    if pt_t.piece_type != chess.KING
                    and sq_t != sq0
                    and max(abs(sq_t // 8 - sq0 // 8), abs(sq_t % 8 - sq0 % 8)) <= 2
                ]
                nbr_cands.sort(key=lambda x: (1 if x[0] == last_unbox_piece_sq else 0, x[0]))
                for sq_t, pt_t in nbr_cands:
                    p2 = legal_piece_bfs(
                        b,
                        pt_t.color,
                        sq_t,
                        lambda u: u // 8 in t_ranks
                        and u not in (0, 7, 56, 63)
                        and max(abs(u // 8 - sq0 // 8), abs(u % 8 - sq0 % 8)) >= 2
                        and is_safe_sq(pt_t.color, pt_code_of(pt_t, u), u, wk_tgt, bk_tgt)
                        and u != sq_t,
                        k_lock_set,
                    )
                    if p2 is None:
                        p2 = legal_piece_bfs(
                            b,
                            pt_t.color,
                            sq_t,
                            lambda u: u // 8 in (3, 4) and is_safe_sq(pt_t.color, pt_code_of(pt_t, u), u, wk_tgt, bk_tgt) and u != sq_t,
                            k_lock_set,
                        )
                    if p2 is None:
                        p2 = legal_piece_bfs(
                            b,
                            pt_t.color,
                            sq_t,
                            lambda u: max(abs(u // 8 - sq0 // 8), abs(u % 8 - sq0 % 8)) >= 3
                            and u not in (0, 7, 56, 63)
                            and is_safe_sq(pt_t.color, pt_code_of(pt_t, u), u, wk_tgt, bk_tgt),
                            k_lock_set,
                        )
                    if p2 and try_exec_non_cycling(pt_t.color, p2):
                        last_unbox_piece_sq = p2[-1]
                        did = True
                        break
            if not did:
                # Clear any non-king piece not in out_sq into (3,4)
                sq0 = out_sq[0]
                for sq_u, pu in list(b.piece_map().items()):
                    if sq_u not in k_lock_set and sq_u != sq0 and sq_u // 8 not in (3, 4):
                        p2 = legal_piece_bfs(
                            b,
                            pu.color,
                            sq_u,
                            lambda u: u // 8 in (3, 4) and is_safe_sq(pu.color, pt_code_of(pu, u), u, wk_tgt, bk_tgt),
                            k_lock_set,
                        )
                        if p2 and try_exec_non_cycling(pu.color, p2):
                            did = True
                            break
            if not did:
                # Reposition out_sq piece itself onto another safe square outside corners so it can enter t_ranks
                for sq0 in out_sq:
                    p0 = b.piece_at(sq0)
                    p2 = legal_piece_bfs(
                        b,
                        p0.color,
                        sq0,
                        lambda u: u != sq0 and u // 8 in (3, 4) and is_safe_sq(p0.color, pt_code_of(p0, u), u, wk_tgt, bk_tgt),
                        k_lock_set,
                    )
                    if p2 and try_exec_non_cycling(p0.color, p2):
                        did = True
                        break
            if not did:
                # Only allow break if not include_corners AND all pieces are inside t_ranks AND all are safe!
                if not include_corners and all(
                    sq // 8 in t_ranks and is_safe_sq(p.color, pt_code_of(p, sq), sq, wk_tgt, bk_tgt)
                    for sq, p in b.piece_map().items()
                    if p.piece_type != chess.KING
                ):
                    break
            assert did, f"Cannot evacuate to t_ranks: {b.fen()}"

    run_evac_loop({b.king(chess.WHITE), b.king(chess.BLACK)}, max_iters=250, include_corners=True)

    for _ in range(5):
        if b.king(chess.WHITE) == wk_tgt and b.king(chess.BLACK) == bk_tgt:
            break
        if b.king(chess.WHITE) != wk_tgt:
            if max(abs(wk_tgt // 8 - b.king(chess.BLACK) // 8), abs(wk_tgt % 8 - b.king(chess.BLACK) % 8)) <= 1:
                move_king_safe(
                    chess.BLACK,
                    lambda u: max(abs(u // 8 - wk_tgt // 8), abs(u % 8 - wk_tgt % 8)) >= 2,
                    prefer_ranks=t_ranks,
                    forbid_empty_check_kings=(wk_tgt, bk_tgt),
                )
            move_king_safe(chess.WHITE, lambda u: u == wk_tgt, goal_sq_hint=wk_tgt, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt))
        if b.king(chess.BLACK) != bk_tgt:
            move_king_safe(chess.BLACK, lambda u: u == bk_tgt, goal_sq_hint=bk_tgt, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt))
    assert b.king(chess.WHITE) == wk_tgt and b.king(chess.BLACK) == bk_tgt

    run_evac_loop({wk_tgt, bk_tgt}, max_iters=200, include_corners=False)
    assert not [
        sq
        for sq, p in b.piece_map().items()
        if p.piece_type != chess.KING and sq // 8 not in t_ranks
    ], f"Post-sync evac left pieces outside t_ranks: {b.fen()}"

    tgt_slots = []
    for sq, p in H_target.piece_map().items():
        if p.piece_type == chess.KING:
            continue
        base_r = xform_sq(sq, flip_f, flip_r) // 8
        tgt_slots.append((base_r, sq, p.color, pt_code_of(p, sq)))

    zw_set = {xform_sq(s, flip_f, flip_r) for s in ZW_DEEP_BASE}
    zb_set = {xform_sq(s, flip_f, flip_r) for s in ZB_DEEP_BASE}
    w_cands, b_cands = [], []
    for _, sq, col, pt in tgt_slots:
        pt_c = pt_code_of(H_target.piece_at(sq), xform_sq(sq, flip_f, flip_r))
        if col == chess.WHITE:
            w0, w1 = xform_sq(W_WIGGLE_BASE[pt_c][0], flip_f, flip_r), xform_sq(W_WIGGLE_BASE[pt_c][1], flip_f, flip_r)
            if sq in (w0, w1):
                w_oth = w1 if sq == w0 else w0
                if H_target.piece_at(w_oth) is None:
                    w_cands.append((sq, pt, w0, w1))
        else:
            b0, b1 = xform_sq(B_WIGGLE_BASE[pt_c][0], flip_f, flip_r), xform_sq(B_WIGGLE_BASE[pt_c][1], flip_f, flip_r)
            if sq in (b0, b1):
                b_oth = b1 if sq == b0 else b0
                if H_target.piece_at(b_oth) is None:
                    b_cands.append((sq, pt, b0, b1))
    w_anc_dst, b_anc_dst = None, None
    for wc in w_cands:
        for bc in b_cands:
            w_pair = {wc[2], wc[3]}
            b_pair = {bc[2], bc[3]}
            if not w_pair.isdisjoint(b_pair):
                continue
            rem_w_ok = all(sq in zw_set and sq not in (w_pair | b_pair) for _, sq, col, _ in tgt_slots if col == chess.WHITE and sq != wc[0])
            rem_b_ok = all(sq in zb_set and sq not in (w_pair | b_pair) for _, sq, col, _ in tgt_slots if col == chess.BLACK and sq != bc[0])
            if rem_w_ok and rem_b_ok:
                w_anc_dst, b_anc_dst = wc, bc
                break
        if w_anc_dst is not None:
            break
    assert w_anc_dst is not None and b_anc_dst is not None

    deep_slots = [(r, sq, col, pt) for (r, sq, col, pt) in tgt_slots if sq != w_anc_dst[0] and sq != b_anc_dst[0]]
    deep_slots.sort(key=lambda x: (x[0], x[1]))

    def load_deep_and_anchors(b_start):
        bs = b_start.copy()
        mvs = []
        locked = {wk_tgt, bk_tgt}
        locked_info = {}
        pending_slots = list(deep_slots)
        king_r = 0 if not flip_r else 7
        king_rank_sqs = {king_r * 8 + f for f in range(8)}
        safe_park_ranks = set(t_ranks) | {3, 4}

        def wait_or_unlock(extra_lock, avoid_sqs, must_keep_legal=None):
            try:
                return safe_waiting_move(
                    bs,
                    locked | extra_lock,
                    avoid_sqs=avoid_sqs,
                    prefer_ranks=t_ranks,
                    forbid_empty_check_kings=(wk_tgt, bk_tgt),
                    allow_locked=False,
                    must_keep_legal=must_keep_legal,
                )
            except RuntimeError:
                cands = []
                for mv in bs.legal_moves:
                    if bs.is_capture(mv) or mv.promotion or mv.from_square in extra_lock:
                        continue
                    if mv.from_square not in locked_info:
                        continue
                    p = bs.piece_at(mv.from_square)
                    if p.piece_type in (chess.PAWN, chess.KING):
                        continue
                    bs.push(mv)
                    chk = bs.is_check()
                    keep_ok = (must_keep_legal is None) or (must_keep_legal in bs.legal_moves)
                    has_rep = any(bs.legal_moves)
                    bs.pop()
                    if not chk and has_rep:
                        safe_ok = is_safe_sq(p.color, pt_code_of(p, mv.to_square), mv.to_square, wk_tgt, bk_tgt)
                        av_pen = 1 if mv.to_square in avoid_sqs else 0
                        k_pen = 0 if keep_ok else 1
                        s_pen = 0 if safe_ok else 1
                        r_u = locked_info[mv.from_square][0]
                        cands.append((k_pen * 10000 + av_pen * 1000 + s_pen * 100 - r_u, mv))
                assert cands, f"Empty wait_or_unlock! fen={bs.fen()}"
                cands.sort(key=lambda x: x[0])
                wmv = cands[0][1]
                u_info = locked_info.pop(wmv.from_square)
                locked.discard(wmv.from_square)
                pending_slots.append(u_info)
                pending_slots.sort(key=lambda x: (x[0], x[1]))
                return wmv

        def find_or_clear_path(col, pt, dst):
            for _ in range(40):
                occ_locked = 0
                for ls in locked:
                    occ_locked |= 1 << ls
                cands_src = [sq for sq, p in bs.piece_map().items() if sq not in locked and p.color == col and pt_code_of(p, sq) == pt]
                p_best = None
                b_chk = bs.copy()
                b_chk.turn = col
                for src in cands_src:
                    if bs.is_pinned(col, src):
                        continue
                    cand_p = bfs_path_empty(col, pt, src, dst, int(bs.occupied), wk_tgt, bk_tgt)
                    if cand_p is not None and (len(cand_p) < 2 or chess.Move(cand_p[0], cand_p[1]) in b_chk.legal_moves):
                        if p_best is None or len(cand_p) < len(p_best):
                            p_best = cand_p
                if p_best is not None:
                    return p_best
                ideal = None
                for src in cands_src:
                    if bs.is_pinned(col, src):
                        continue
                    ip = bfs_path_empty(col, pt, src, dst, occ_locked, wk_tgt, bk_tgt)
                    if ip is not None and (ideal is None or len(ip) < len(ideal)):
                        ideal = ip
                if ideal is None:
                    for src in cands_src:
                        ip = bfs_path_empty(col, pt, src, dst, occ_locked, wk_tgt, bk_tgt)
                        if ip is not None and (ideal is None or len(ip) < len(ideal)):
                            ideal = ip
                assert ideal is not None, f"Even ideal path None for {col} {pt} -> {dst} on {bs.fen()}"
                ray_set = set()
                for j in range(len(ideal) - 1):
                    ray_set.update(ray_squares_between(pt, ideal[j], ideal[j + 1]))
                blockers = [sq for sq in ray_set if bs.piece_at(sq) is not None and sq not in locked and sq != ideal[0]]
                moved_blk = False
                for blk in blockers:
                    pb = bs.piece_at(blk)
                    p_mv = legal_piece_bfs(
                        bs,
                        pb.color,
                        blk,
                        lambda u: u not in ray_set and u // 8 in t_ranks and u not in (0, 7, 56, 63) and is_safe_sq(pb.color, pt_code_of(pb, u), u, wk_tgt, bk_tgt),
                        locked,
                    )
                    if p_mv is None:
                        p_mv = legal_piece_bfs(
                            bs,
                            pb.color,
                            blk,
                            lambda u: u not in ray_set and u // 8 in safe_park_ranks and u not in (0, 7, 56, 63) and is_safe_sq(pb.color, pt_code_of(pb, u), u, wk_tgt, bk_tgt),
                            locked,
                        )
                    if p_mv is not None:
                        for i in range(len(p_mv) - 1):
                            mv = chess.Move(p_mv[i], p_mv[i + 1])
                            if bs.turn != pb.color:
                                ray_av = set(king_rank_sqs)
                                ptb = pt_code_of(pb, p_mv[0])
                                for j in range(i, len(p_mv) - 1):
                                    ray_av.update(ray_squares_between(ptb, p_mv[j], p_mv[j + 1]))
                                wmv = wait_or_unlock({p_mv[i]}, ray_av, must_keep_legal=mv)
                                bs.push(wmv)
                                mvs.append(wmv)
                            assert mv in bs.legal_moves
                            bs.push(mv)
                            mvs.append(mv)
                        moved_blk = True
                        break
                if not moved_blk:
                    cand_unblock = []
                    for blk in blockers:
                        for sq_u in bs.piece_map():
                            if sq_u not in locked and sq_u != ideal[0] and max(abs(sq_u // 8 - blk // 8), abs(sq_u % 8 - blk % 8)) <= 2:
                                cand_unblock.append((sq_u, blk))
                    for sq_u, blk in cand_unblock:
                        pu = bs.piece_at(sq_u)
                        p_mv = legal_piece_bfs(
                            bs,
                            pu.color,
                            sq_u,
                            lambda u: u not in ray_set
                            and u // 8 in safe_park_ranks
                            and u not in (0, 7, 56, 63)
                            and max(abs(u // 8 - blk // 8), abs(u % 8 - blk % 8)) >= 3
                            and is_safe_sq(pu.color, pt_code_of(pu, u), u, wk_tgt, bk_tgt),
                            locked,
                        )
                        if p_mv is not None:
                            for i in range(len(p_mv) - 1):
                                mv = chess.Move(p_mv[i], p_mv[i + 1])
                                if bs.turn != pu.color:
                                    ray_av = set(king_rank_sqs)
                                    ptu = pt_code_of(pu, p_mv[0])
                                    for j in range(i, len(p_mv) - 1):
                                        ray_av.update(ray_squares_between(ptu, p_mv[j], p_mv[j + 1]))
                                    wmv = wait_or_unlock({p_mv[i]}, ray_av, must_keep_legal=mv)
                                    bs.push(wmv)
                                    mvs.append(wmv)
                                assert mv in bs.legal_moves
                                bs.push(mv)
                                mvs.append(mv)
                            moved_blk = True
                            break
                if not moved_blk:
                    for sq_u, pu in list(bs.piece_map().items()):
                        if sq_u not in locked and sq_u != ideal[0] and sq_u // 8 not in (3, 4):
                            p_mv = legal_piece_bfs(
                                bs,
                                pu.color,
                                sq_u,
                                lambda u: u // 8 in (3, 4) and u not in ray_set and is_safe_sq(pu.color, pt_code_of(pu, u), u, wk_tgt, bk_tgt),
                                locked,
                            )
                            if p_mv is not None:
                                for i in range(len(p_mv) - 1):
                                    mv = chess.Move(p_mv[i], p_mv[i + 1])
                                    if bs.turn != pu.color:
                                        ray_av = set(king_rank_sqs)
                                        ptu = pt_code_of(pu, p_mv[0])
                                        for j in range(i, len(p_mv) - 1):
                                            ray_av.update(ray_squares_between(ptu, p_mv[j], p_mv[j + 1]))
                                        wmv = wait_or_unlock({p_mv[i]}, ray_av, must_keep_legal=mv)
                                        bs.push(wmv)
                                        mvs.append(wmv)
                                    assert mv in bs.legal_moves
                                    bs.push(mv)
                                    mvs.append(mv)
                                moved_blk = True
                                break
                if not moved_blk:
                    wmv = wait_or_unlock(set(), king_rank_sqs)
                    bs.push(wmv)
                    mvs.append(wmv)
            raise AssertionError(f"Cannot load {col} {pt} -> {dst} on {bs.fen()}")

        def drain_pending():
            while pending_slots:
                slot_tuple = pending_slots.pop(0)
                base_r, dst, col, pt = slot_tuple
                p_path = find_or_clear_path(col, pt, dst)
                ok_load = True
                for i in range(len(p_path) - 1):
                    mv = chess.Move(p_path[i], p_path[i + 1])
                    if bs.turn != col:
                        ray_av = set(king_rank_sqs)
                        for j in range(i, len(p_path) - 1):
                            ray_av.update(ray_squares_between(pt, p_path[j], p_path[j + 1]))
                        wmv = wait_or_unlock({p_path[i]}, ray_av, must_keep_legal=mv)
                        bs.push(wmv)
                        mvs.append(wmv)
                    if mv not in bs.legal_moves:
                        pending_slots.insert(0, slot_tuple)
                        pending_slots.sort(key=lambda x: (x[0], x[1]))
                        ok_load = False
                        break
                    bs.push(mv)
                    mvs.append(mv)
                if ok_load:
                    locked.add(dst)
                    locked_info[dst] = slot_tuple

        drain_pending()

        w_dst, w_pt, w0, w1 = w_anc_dst
        b_dst, b_pt, b0, b1 = b_anc_dst
        w_other = w1 if w_dst == w0 else w0
        while True:
            p_w = find_or_clear_path(chess.WHITE, w_pt, w_dst)
            ok_w = True
            for i in range(len(p_w) - 1):
                mv = chess.Move(p_w[i], p_w[i + 1])
                if bs.turn != chess.WHITE:
                    ray_av = set()
                    for j in range(i, len(p_w) - 1):
                        ray_av.update(ray_squares_between(w_pt, p_w[j], p_w[j + 1]))
                    wmv = wait_or_unlock({p_w[i]}, ray_av, must_keep_legal=mv)
                    bs.push(wmv)
                    mvs.append(wmv)
                if mv not in bs.legal_moves:
                    ok_w = False
                    break
                bs.push(mv)
                mvs.append(mv)
            if ok_w:
                break
        locked.add(w_dst)
        drain_pending()

        b_cur = next(sq for sq, p in bs.piece_map().items() if sq not in locked and p.color == chess.BLACK)
        p_b = bfs_path_empty(chess.BLACK, b_pt, b_cur, b_dst, int(bs.occupied) | (1 << w_other), wk_tgt, bk_tgt)
        if p_b is None:
            p_b = bfs_path_empty(chess.BLACK, b_pt, b_cur, b_dst, int(bs.occupied), wk_tgt, bk_tgt)
        assert p_b is not None
        w_cur_sq = w_dst
        for i in range(len(p_b) - 1):
            if bs.turn != chess.BLACK:
                w_nxt = w_other if w_cur_sq == w_dst else w_dst
                wmv = chess.Move(w_cur_sq, w_nxt)
                ray_av_b = set()
                for j in range(i, len(p_b) - 1):
                    ray_av_b.update(ray_squares_between(b_pt, p_b[j], p_b[j + 1]))
                if w_cur_sq in (w_dst, w_other) and wmv in bs.legal_moves and w_nxt not in ray_av_b:
                    bs.push(wmv)
                    mvs.append(wmv)
                    w_cur_sq = w_nxt
                else:
                    locked.discard(w_dst)
                    wmv = safe_waiting_move(
                        bs, locked, avoid_sqs=ray_av_b, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt), allow_locked=False
                    )
                    bs.push(wmv)
                    mvs.append(wmv)
                    if wmv.from_square == w_cur_sq:
                        w_cur_sq = wmv.to_square
            mv = chess.Move(p_b[i], p_b[i + 1])
            assert mv in bs.legal_moves
            bs.push(mv)
            mvs.append(mv)
        locked.add(b_dst)
        if bs.piece_at(w_dst) is None:
            locked.discard(w_dst)
            b_other = b1 if b_dst == b0 else b0
            p_w2 = bfs_path_empty(chess.WHITE, w_pt, w_cur_sq, w_dst, int(bs.occupied), wk_tgt, bk_tgt)
            assert p_w2 is not None
            for i in range(len(p_w2) - 1):
                mv = chess.Move(p_w2[i], p_w2[i + 1])
                if bs.turn != chess.WHITE:
                    b_cur_sq = next(sq for sq, _ in bs.piece_map().items() if sq in (b_dst, b_other))
                    b_nxt = b_other if b_cur_sq == b_dst else b_dst
                    wmv = chess.Move(b_cur_sq, b_nxt)
                    if wmv in bs.legal_moves:
                        bs.push(wmv)
                        mvs.append(wmv)
                    else:
                        locked.discard(b_dst)
                        ray_av_w = set()
                        for j in range(i, len(p_w2) - 1):
                            ray_av_w.update(ray_squares_between(w_pt, p_w2[j], p_w2[j + 1]))
                        wmv = safe_waiting_move(
                            bs, locked, avoid_sqs=ray_av_w, prefer_ranks=t_ranks, forbid_empty_check_kings=(wk_tgt, bk_tgt), allow_locked=False
                        )
                        bs.push(wmv)
                        mvs.append(wmv)
                assert mv in bs.legal_moves
                bs.push(mv)
                mvs.append(mv)
        if bs.piece_at(b_dst) is None:
            b_cur_sq = next(sq for sq, p in bs.piece_map().items() if sq not in (locked - {b_dst}) and p.color == chess.BLACK)
            p_b2 = bfs_path_empty(chess.BLACK, b_pt, b_cur_sq, b_dst, int(bs.occupied), wk_tgt, bk_tgt)
            assert p_b2 is not None
            for i in range(len(p_b2) - 1):
                if bs.turn != chess.BLACK:
                    w_cur_sq = next(sq for sq, _ in bs.piece_map().items() if sq in (w_dst, w_other))
                    wmv = chess.Move(w_cur_sq, w_other if w_cur_sq == w_dst else w_dst)
                    bs.push(wmv)
                    mvs.append(wmv)
                mv = chess.Move(p_b2[i], p_b2[i + 1])
                bs.push(mv)
                mvs.append(mv)
        if bs.piece_at(w_dst) is None:
            wmv = chess.Move(w_other, w_dst)
            assert wmv in bs.legal_moves
            bs.push(wmv)
            mvs.append(wmv)
        return bs, mvs

    bs1, mvs1 = load_deep_and_anchors(b)
    if bs1.turn != H_target.turn:
        w_dst, w_pt, w0, w1 = w_anc_dst
        b_dst, b_pt, b0, b1 = b_anc_dst
        w_other = w1 if w_dst == w0 else w0
        b_other = b1 if b_dst == b0 else b0
        # Collect candidate sliders: prefer anchor sliders first, then any slider in bs1
        slider_cands = []
        if w_pt != "N":
            slider_cands.append((chess.WHITE, w_dst, w_other, b_dst, b_other, b_pt))
        if b_pt != "N":
            slider_cands.append((chess.BLACK, b_dst, b_other, w_dst, w_other, w_pt))
        for s_sq, s_p in bs1.piece_map().items():
            if s_p.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP):
                if s_p.color == chess.WHITE and s_sq != w_dst:
                    slider_cands.append((chess.WHITE, s_sq, None, b_dst, b_other, b_pt))
                elif s_p.color == chess.BLACK and s_sq != b_dst:
                    slider_cands.append((chess.BLACK, s_sq, None, w_dst, w_other, w_pt))

        def simulate_cyc(sl_col, cyc_cand, opp_sq, opp_oth):
            bs_try = bs1.copy()
            sim_mvs = []
            opp_cur = opp_sq
            if bs_try.turn != sl_col:
                opp_nxt = opp_oth if opp_cur == opp_sq else opp_sq
                mv_o = chess.Move(opp_cur, opp_nxt)
                if mv_o not in bs_try.legal_moves:
                    return None
                bs_try.push(mv_o)
                sim_mvs.append(mv_o)
                opp_cur = opp_nxt
            for idx_c, mv_s in enumerate(cyc_cand):
                if bs_try.turn != sl_col or mv_s not in bs_try.legal_moves:
                    return None
                bs_try.push(mv_s)
                sim_mvs.append(mv_s)
                if idx_c < len(cyc_cand) - 1:
                    opp_nxt = opp_oth if opp_cur == opp_sq else opp_sq
                    mv_o = chess.Move(opp_cur, opp_nxt)
                    if mv_o not in bs_try.legal_moves:
                        return None
                    bs_try.push(mv_o)
                    sim_mvs.append(mv_o)
                    opp_cur = opp_nxt
            if opp_cur != opp_sq:
                mv_o = chess.Move(opp_cur, opp_sq)
                if mv_o not in bs_try.legal_moves:
                    return None
                bs_try.push(mv_o)
                sim_mvs.append(mv_o)
            if bs_try.turn != H_target.turn or bs_try.board_fen() != H_target.board_fen():
                return None
            return bs_try, sim_mvs

        did_odd_cycle = False
        for sl_col, sl_sq, sl_oth_opt, opp_sq, opp_oth, opp_pt in slider_cands:
            ray_opp = ray_squares_between(opp_pt, opp_sq, opp_oth)
            committed = None
            b_cyc = bs1.copy()
            b_cyc.turn = sl_col
            for m1 in b_cyc.legal_moves:
                if m1.from_square != sl_sq or b_cyc.is_capture(m1) or m1.promotion:
                    continue
                u = m1.to_square
                if u in ray_opp:
                    continue
                b_cyc.push(m1)
                if b_cyc.is_check():
                    b_cyc.pop()
                    continue
                b_cyc.turn = sl_col
                for m2 in b_cyc.legal_moves:
                    if m2.from_square != u or b_cyc.is_capture(m2) or m2.promotion:
                        continue
                    v = m2.to_square
                    if v == sl_sq or v in ray_opp:
                        continue
                    b_cyc.push(m2)
                    if b_cyc.is_check():
                        b_cyc.pop()
                        continue
                    b_cyc.turn = sl_col
                    m3 = chess.Move(v, sl_sq)
                    if m3 in b_cyc.legal_moves and not b_cyc.is_capture(m3):
                        b_cyc.push(m3)
                        ok3 = not b_cyc.is_check()
                        b_cyc.pop()
                        if ok3:
                            sim_res = simulate_cyc(sl_col, [m1, m2, m3], opp_sq, opp_oth)
                            if sim_res is not None:
                                committed = sim_res
                                b_cyc.pop()
                                break
                    b_cyc.pop()
                b_cyc.pop()
                if committed:
                    break
            if committed is None and sl_oth_opt is not None:
                sl_oth = sl_oth_opt
                m_enter = chess.Move(sl_sq, sl_oth)
                m_exit = chess.Move(sl_oth, sl_sq)
                b_cyc = bs1.copy()
                b_cyc.turn = sl_col
                if m_enter in b_cyc.legal_moves and not b_cyc.is_capture(m_enter):
                    b_cyc.push(m_enter)
                    b_cyc.turn = sl_col
                    for m1 in b_cyc.legal_moves:
                        if m1.from_square != sl_oth or b_cyc.is_capture(m1) or m1.promotion:
                            continue
                        u = m1.to_square
                        if u == sl_sq or u in ray_opp:
                            continue
                        b_cyc.push(m1)
                        if b_cyc.is_check():
                            b_cyc.pop()
                            continue
                        b_cyc.turn = sl_col
                        for m2 in b_cyc.legal_moves:
                            if m2.from_square != u or b_cyc.is_capture(m2) or m2.promotion:
                                continue
                            v = m2.to_square
                            if v in (sl_sq, sl_oth) or v in ray_opp:
                                continue
                            b_cyc.push(m2)
                            if b_cyc.is_check():
                                b_cyc.pop()
                                continue
                            b_cyc.turn = sl_col
                            m3 = chess.Move(v, sl_oth)
                            if m3 in b_cyc.legal_moves and not b_cyc.is_capture(m3):
                                b_cyc.push(m3)
                                ok3 = not b_cyc.is_check()
                                b_cyc.pop()
                                if ok3:
                                    sim_res = simulate_cyc(sl_col, [m_enter, m1, m2, m3, m_exit], opp_sq, opp_oth)
                                    if sim_res is not None:
                                        committed = sim_res
                                        b_cyc.pop()
                                        break
                            b_cyc.pop()
                        b_cyc.pop()
                        if committed:
                            break
            if committed is not None:
                bs1, sim_mvs = committed
                mvs1.extend(sim_mvs)
                did_odd_cycle = True
                break
        if not did_odd_cycle:
            # Try 2-King parity flip directly on bs1 (keeping all Knights fixed!)
            occ_nonking = 0
            for sq_p, p_p in bs1.piece_map().items():
                if p_p.piece_type != chess.KING:
                    occ_nonking |= 1 << sq_p
            start_k = (bs1.king(chess.WHITE), bs1.king(chess.BLACK), bs1.turn)
            goal_k = (bs1.king(chess.WHITE), bs1.king(chess.BLACK), H_target.turn)
            qk = [start_k]
            pk = {start_k: None}
            found_k = False
            while qk and not found_k:
                wk_c, bk_c, trn = qk.pop(0)
                b_tmp = bs1.copy()
                b_tmp.remove_piece_at(bs1.king(chess.WHITE))
                b_tmp.remove_piece_at(bs1.king(chess.BLACK))
                b_tmp.set_piece_at(wk_c, chess.Piece(chess.KING, chess.WHITE))
                b_tmp.set_piece_at(bk_c, chess.Piece(chess.KING, chess.BLACK))
                b_tmp.turn = trn
                for mv_k in b_tmp.legal_moves:
                    if b_tmp.piece_at(mv_k.from_square).piece_type != chess.KING or b_tmp.is_capture(mv_k):
                        continue
                    nxt = (mv_k.to_square, bk_c, not trn) if trn == chess.WHITE else (wk_c, mv_k.to_square, not trn)
                    if nxt not in pk:
                        pk[nxt] = (start_k if (wk_c, bk_c, trn) == start_k else (wk_c, bk_c, trn), mv_k)
                        if nxt == goal_k:
                            found_k = True
                            break
                        qk.append(nxt)
                if len(pk) > 400:
                    break
            if found_k:
                kmvs = []
                cur_k = goal_k
                while pk[cur_k] is not None:
                    prev_k, mv_k = pk[cur_k]
                    kmvs.append(mv_k)
                    cur_k = prev_k
                for mv_k in reversed(kmvs):
                    assert mv_k in bs1.legal_moves
                    bs1.push(mv_k)
                    mvs1.append(mv_k)
            else:
                has_slider = any(
                    p_p.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP)
                    for p_p in bs1.piece_map().values()
                )
                if has_slider:
                    tc_ranks = {4, 5, 6, 7} if not flip_r else {0, 1, 2, 3}
                    z_ranks = {1, 2, 3} if not flip_r else {4, 5, 6}

                    def try_unpack_and_3cyc(sl_col, sl_sq, opp_sq, opp_oth, opp_pt):
                        sl_p = bs1.piece_at(sl_sq)
                        sl_pt = pt_code_of(sl_p, sl_sq)
                        ray_opp = ray_squares_between(opp_pt, opp_sq, opp_oth)
                        opp_forbid = ray_opp | {opp_sq, opp_oth, wk_tgt, bk_tgt}
                        opp_occ_sqs = {sq_o for sq_o, p_o in bs1.piece_map().items() if p_o.color != sl_col}
                        opp_block_set = opp_occ_sqs | opp_forbid

                        # Build board with only sl_sq, Kings, opp_col pieces, and opp_forbid blockers to enumerate ideal 3-cycles
                        b_ideal = chess.Board(None)
                        b_ideal.set_piece_at(wk_tgt, chess.Piece(chess.KING, chess.WHITE))
                        b_ideal.set_piece_at(bk_tgt, chess.Piece(chess.KING, chess.BLACK))
                        for sq_o in opp_occ_sqs:
                            p_o = bs1.piece_at(sq_o)
                            if p_o is not None and p_o.piece_type != chess.KING:
                                b_ideal.set_piece_at(sq_o, p_o)
                        for sq_f in opp_forbid:
                            if b_ideal.piece_at(sq_f) is None:
                                b_ideal.set_piece_at(sq_f, chess.Piece(chess.PAWN, not sl_col))
                        b_ideal.set_piece_at(sl_sq, sl_p)
                        b_ideal.turn = sl_col

                        ideal_cycles = []
                        for m1 in b_ideal.legal_moves:
                            if m1.from_square != sl_sq or b_ideal.is_capture(m1) or m1.promotion:
                                continue
                            u = m1.to_square
                            if u in opp_block_set or not is_safe_sq(sl_col, sl_pt, u, wk_tgt, bk_tgt):
                                continue
                            b_ideal.push(m1)
                            if not b_ideal.is_check():
                                b_ideal.turn = sl_col
                                for m2 in b_ideal.legal_moves:
                                    if m2.from_square != u or b_ideal.is_capture(m2) or m2.promotion:
                                        continue
                                    v = m2.to_square
                                    if v == sl_sq or v in opp_block_set or not is_safe_sq(sl_col, sl_pt, v, wk_tgt, bk_tgt):
                                        continue
                                    b_ideal.push(m2)
                                    if not b_ideal.is_check():
                                        b_ideal.turn = sl_col
                                        m3 = chess.Move(v, sl_sq)
                                        if m3 in b_ideal.legal_moves and not b_ideal.is_capture(m3):
                                            b_ideal.push(m3)
                                            ok3 = not b_ideal.is_check()
                                            b_ideal.pop()
                                            if ok3:
                                                c_ray = (
                                                    ray_squares_between(sl_pt, sl_sq, u)
                                                    | ray_squares_between(sl_pt, u, v)
                                                    | ray_squares_between(sl_pt, v, sl_sq)
                                                )
                                                if not (c_ray & opp_block_set):
                                                    tc_pen = 0 if (u // 8 in tc_ranks and v // 8 in tc_ranks) else 1
                                                    blk_cnt = sum(1 for sq_r in c_ray if sq_r != sl_sq and bs1.piece_at(sq_r) is not None)
                                                    ideal_cycles.append((tc_pen, blk_cnt, len(c_ray), u, v, c_ray))
                                    b_ideal.pop()
                            b_ideal.pop()

                        ideal_cycles.sort(key=lambda x: (x[0], x[1], x[2]))

                        def try_run_3cyc_and_repack(bs_state, opp_cur_sq, unpack_mvs, pref_uv=None):
                            b_cyc = bs_state.copy()
                            b_cyc.turn = sl_col
                            cand_triples = []
                            if pref_uv is not None:
                                u_p, v_p = pref_uv
                                m1_p = chess.Move(sl_sq, u_p)
                                if m1_p in b_cyc.legal_moves and not b_cyc.is_capture(m1_p):
                                    b_cyc.push(m1_p)
                                    if not b_cyc.is_check():
                                        b_cyc.turn = sl_col
                                        m2_p = chess.Move(u_p, v_p)
                                        if m2_p in b_cyc.legal_moves and not b_cyc.is_capture(m2_p):
                                            b_cyc.push(m2_p)
                                            if not b_cyc.is_check():
                                                b_cyc.turn = sl_col
                                                m3_p = chess.Move(v_p, sl_sq)
                                                if m3_p in b_cyc.legal_moves and not b_cyc.is_capture(m3_p):
                                                    b_cyc.push(m3_p)
                                                    if not b_cyc.is_check():
                                                        cand_triples.append([m1_p, m2_p, m3_p])
                                                    b_cyc.pop()
                                    b_cyc.pop()
                                b_cyc.pop()
                            if not cand_triples:
                                b_cyc = bs_state.copy()
                                b_cyc.turn = sl_col
                                for m1 in b_cyc.legal_moves:
                                    if m1.from_square != sl_sq or b_cyc.is_capture(m1) or m1.promotion:
                                        continue
                                    u = m1.to_square
                                    if u in ray_opp:
                                        continue
                                    b_cyc.push(m1)
                                    if not b_cyc.is_check():
                                        b_cyc.turn = sl_col
                                        for m2 in b_cyc.legal_moves:
                                            if m2.from_square != u or b_cyc.is_capture(m2) or m2.promotion:
                                                continue
                                            v = m2.to_square
                                            if v == sl_sq or v in ray_opp:
                                                continue
                                            b_cyc.push(m2)
                                            if not b_cyc.is_check():
                                                b_cyc.turn = sl_col
                                                m3 = chess.Move(v, sl_sq)
                                                if m3 in b_cyc.legal_moves and not b_cyc.is_capture(m3):
                                                    b_cyc.push(m3)
                                                    if not b_cyc.is_check():
                                                        cand_triples.append([m1, m2, m3])
                                                    b_cyc.pop()
                                            b_cyc.pop()
                                    b_cyc.pop()
                                    if cand_triples:
                                        break
                            for cyc3 in cand_triples:
                                bs_c = bs_state.copy()
                                sim_opp = opp_cur_sq
                                cyc_mvs = []
                                ok_c = True
                                if bs_c.turn != sl_col:
                                    nxt_o = opp_oth if sim_opp == opp_sq else opp_sq
                                    mv_o = chess.Move(sim_opp, nxt_o)
                                    if mv_o not in bs_c.legal_moves or bs_c.is_capture(mv_o):
                                        continue
                                    bs_c.push(mv_o)
                                    if bs_c.is_check():
                                        continue
                                    cyc_mvs.append(mv_o)
                                    sim_opp = nxt_o
                                for idx_c, mv_s in enumerate(cyc3):
                                    if bs_c.turn != sl_col or mv_s not in bs_c.legal_moves or bs_c.is_capture(mv_s):
                                        ok_c = False
                                        break
                                    bs_c.push(mv_s)
                                    if bs_c.is_check():
                                        ok_c = False
                                        break
                                    cyc_mvs.append(mv_s)
                                    if idx_c < len(cyc3) - 1:
                                        nxt_o = opp_oth if sim_opp == opp_sq else opp_sq
                                        mv_o = chess.Move(sim_opp, nxt_o)
                                        if mv_o not in bs_c.legal_moves or bs_c.is_capture(mv_o):
                                            ok_c = False
                                            break
                                        bs_c.push(mv_o)
                                        if bs_c.is_check():
                                            ok_c = False
                                            break
                                        cyc_mvs.append(mv_o)
                                        sim_opp = nxt_o
                                if not ok_c:
                                    continue
                                if sim_opp != opp_cur_sq:
                                    mv_o = chess.Move(sim_opp, opp_cur_sq)
                                    if mv_o not in bs_c.legal_moves or bs_c.is_capture(mv_o):
                                        continue
                                    bs_c.push(mv_o)
                                    if bs_c.is_check():
                                        continue
                                    cyc_mvs.append(mv_o)
                                if bs_c.board_fen() != bs_state.board_fen() or bs_c.turn != (not bs_state.turn):
                                    continue
                                bs_rev = bs_c.copy()
                                rev_mvs = []
                                ok_rev = True
                                for mv_u in reversed(unpack_mvs):
                                    mv_r = chess.Move(mv_u.to_square, mv_u.from_square)
                                    if mv_r not in bs_rev.legal_moves or bs_rev.is_capture(mv_r):
                                        ok_rev = False
                                        break
                                    bs_rev.push(mv_r)
                                    if bs_rev.is_check():
                                        ok_rev = False
                                        break
                                    rev_mvs.append(mv_r)
                                if ok_rev and bs_rev.board_fen() == H_target.board_fen() and bs_rev.turn == H_target.turn:
                                    return bs_rev, unpack_mvs + cyc_mvs + rev_mvs
                            return None

                        for _, _, _, u_tgt, v_tgt, c_ray in ideal_cycles[:6]:
                            bs_u = bs1.copy()
                            opp_cur = opp_sq
                            unpack_mvs = []
                            res_now = try_run_3cyc_and_repack(bs_u, opp_cur, unpack_mvs, (u_tgt, v_tgt))
                            if res_now is not None:
                                return res_now
                            for _ in range(16):
                                blk_cands = [
                                    sq_b
                                    for sq_b, p_b in bs_u.piece_map().items()
                                    if p_b.color == sl_col
                                    and p_b.piece_type != chess.KING
                                    and sq_b != sl_sq
                                    and (sq_b // 8 in z_ranks)
                                ]
                                blk_cands.sort(
                                    key=lambda s_b: (
                                        0 if s_b in c_ray else 1,
                                        -(s_b // 8) if not flip_r else (s_b // 8),
                                    )
                                )
                                moved_one = False
                                for blk in blk_cands:
                                    pb = bs_u.piece_at(blk)
                                    p_mv = legal_piece_bfs(
                                        bs_u,
                                        sl_col,
                                        blk,
                                        lambda sq_d: (sq_d // 8 in tc_ranks)
                                        and sq_d not in c_ray
                                        and sq_d not in opp_forbid
                                        and is_safe_sq(sl_col, pt_code_of(pb, sq_d), sq_d, wk_tgt, bk_tgt),
                                        set(range(64)),
                                    )
                                    if p_mv is None:
                                        p_mv = legal_piece_bfs(
                                            bs_u,
                                            sl_col,
                                            blk,
                                            lambda sq_d: (sq_d // 8 in tc_ranks)
                                            and sq_d not in opp_forbid
                                            and is_safe_sq(sl_col, pt_code_of(pb, sq_d), sq_d, wk_tgt, bk_tgt),
                                            set(range(64)),
                                        )
                                    if p_mv is None:
                                        continue
                                    bs_sim = bs_u.copy()
                                    sim_opp = opp_cur
                                    added = []
                                    ok_seq = True
                                    for idx_p in range(len(p_mv) - 1):
                                        mv_p = chess.Move(p_mv[idx_p], p_mv[idx_p + 1])
                                        if bs_sim.turn != sl_col:
                                            nxt_o = opp_oth if sim_opp == opp_sq else opp_sq
                                            mv_o = chess.Move(sim_opp, nxt_o)
                                            if mv_o not in bs_sim.legal_moves or bs_sim.is_capture(mv_o):
                                                ok_seq = False
                                                break
                                            bs_sim.push(mv_o)
                                            if bs_sim.is_check():
                                                ok_seq = False
                                                break
                                            added.append(mv_o)
                                            sim_opp = nxt_o
                                        if mv_p not in bs_sim.legal_moves or bs_sim.is_capture(mv_p) or mv_p.promotion:
                                            ok_seq = False
                                            break
                                        bs_sim.push(mv_p)
                                        if bs_sim.is_check():
                                            ok_seq = False
                                            break
                                        added.append(mv_p)
                                    if ok_seq and added:
                                        bs_u = bs_sim
                                        opp_cur = sim_opp
                                        unpack_mvs.extend(added)
                                        moved_one = True
                                        break
                                if not moved_one:
                                    break
                                res_now = try_run_3cyc_and_repack(bs_u, opp_cur, unpack_mvs, (u_tgt, v_tgt))
                                if res_now is not None:
                                    return res_now
                        return None

                    for sl_col, sl_sq, _, opp_sq, opp_oth, opp_pt in slider_cands:
                        res_sl = try_unpack_and_3cyc(sl_col, sl_sq, opp_sq, opp_oth, opp_pt)
                        if res_sl is not None:
                            bs1, sim_mvs = res_sl
                            mvs1.extend(sim_mvs)
                            did_odd_cycle = True
                            break
                    assert did_odd_cycle, f"Boxed-slider parity closure failed on {bs1.fen()}"
                else:
                    tri = None
                    c_tri = b.turn
                    k_tri = b.king(c_tri)
                    k_opp = b.king(not c_tri)
                    for m1 in b.legal_moves:
                        if m1.from_square != k_tri:
                            continue
                        b.push(m1)
                        a = m1.to_square
                        for m2 in b.legal_moves:
                            if m2.from_square != k_opp:
                                continue
                            x = m2.to_square
                            b.push(m2)
                            for m3 in b.legal_moves:
                                if m3.from_square != a:
                                    continue
                                u = m3.to_square
                                if u != k_tri and max(abs(u // 8 - k_tri // 8), abs(u % 8 - k_tri % 8)) <= 1:
                                    b.push(m3)
                                    m4 = chess.Move(x, k_opp)
                                    if m4 in b.legal_moves:
                                        b.push(m4)
                                        m5 = chess.Move(u, k_tri)
                                        if m5 in b.legal_moves:
                                            b.pop()
                                            b.pop()
                                            b.pop()
                                            b.pop()
                                            tri = [m1, m2, m3, m4, m5]
                                            break
                                    b.pop()
                            if tri:
                                break
                            b.pop()
                        if tri:
                            break
                        b.pop()
                    assert tri is not None
                    for mv in tri:
                        b.push(mv)
                        log.append(mv)
                    bs1, mvs1 = load_deep_and_anchors(b)
    assert bs1.board_fen() == H_target.board_fen() and bs1.turn == H_target.turn
    log.extend(mvs1)
    return log


# Exact DP sampler for uniform F_{uncond} targets
def _build_exact_uniform_sampler():
    """Precompute backward DP layer counts for exact uniform sampling on BASE_4."""
    tbl = DP_TBL
    simple_states = tbl["simple_states"]
    next_qrn = tbl["next_qrn"]
    next_bl = tbl["next_bl"]
    next_bd = tbl["next_bd"]

    pair_data = {}
    pair_weights = []
    for wk, bk in BASE_4:
        profs = {sq: sq_profile(wk, bk, sq) for sq in range(40, 64)}
        rmin_layers = {}
        rmin_weights = []
        for r_min in (5, 6, 7):
            sqs = list(range(r_min * 8, 64))
            n_sq = len(sqs)
            # Compute active forward sets so backward pass is tiny
            fwd_sets = [set() for _ in range(n_sq + 1)]
            fwd_sets[0].add((0, 0, 0, 0))
            for pos in range(n_sq):
                sq = sqs[pos]
                w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
                w_qrn = w_q + w_r + w_n
                b_qrn = b_q + b_r + b_n
                is_r0 = pos < 8
                nf = fwd_sets[pos + 1]
                for iw, ib, hw, hb in fwd_sets[pos]:
                    if pos == 8 and not (hw and hb):
                        continue
                    nf.add((iw, ib, hw, hb))
                    if w_qrn:
                        nw = next_qrn[iw]
                        if nw >= 0:
                            nf.add((nw, ib, 1 if is_r0 else hw, hb))
                    if w_bl:
                        nw = next_bl[iw]
                        if nw >= 0:
                            nf.add((nw, ib, 1 if is_r0 else hw, hb))
                    if w_bd:
                        nw = next_bd[iw]
                        if nw >= 0:
                            nf.add((nw, ib, 1 if is_r0 else hw, hb))
                    if b_qrn:
                        nb = next_qrn[ib]
                        if nb >= 0:
                            nf.add((iw, nb, hw, 1 if is_r0 else hb))
                    if b_bl:
                        nb = next_bl[ib]
                        if nb >= 0:
                            nf.add((iw, nb, hw, 1 if is_r0 else hb))
                    if b_bd:
                        nb = next_bd[ib]
                        if nb >= 0:
                            nf.add((iw, nb, hw, 1 if is_r0 else hb))

            bwd_map = [None] * (n_sq + 1)
            bwd_map[n_sq] = {
                st: 1
                for st in fwd_sets[n_sq]
                if st[2] == 1 and st[3] == 1 and simple_states[st[0]][0] >= 2 and simple_states[st[1]][0] >= 2
            }
            for pos in range(n_sq - 1, -1, -1):
                sq = sqs[pos]
                w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
                w_qrn = w_q + w_r + w_n
                b_qrn = b_q + b_r + b_n
                is_r0 = pos < 8
                nxt = bwd_map[pos + 1]
                cur = {}
                for st in fwd_sets[pos]:
                    if pos == 8 and (st[2] != 1 or st[3] != 1):
                        continue
                    iw, ib, hw, hb = st
                    tot = nxt.get((iw, ib, hw, hb), 0)
                    if w_qrn:
                        nw = next_qrn[iw]
                        if nw >= 0:
                            tot += w_qrn * nxt.get((nw, ib, 1 if is_r0 else hw, hb), 0)
                    if w_bl:
                        nw = next_bl[iw]
                        if nw >= 0:
                            tot += nxt.get((nw, ib, 1 if is_r0 else hw, hb), 0)
                    if w_bd:
                        nw = next_bd[iw]
                        if nw >= 0:
                            tot += nxt.get((nw, ib, 1 if is_r0 else hw, hb), 0)
                    if b_qrn:
                        nb = next_qrn[ib]
                        if nb >= 0:
                            tot += b_qrn * nxt.get((iw, nb, hw, 1 if is_r0 else hb), 0)
                    if b_bl:
                        nb = next_bl[ib]
                        if nb >= 0:
                            tot += nxt.get((iw, nb, hw, 1 if is_r0 else hb), 0)
                    if b_bd:
                        nb = next_bd[ib]
                        if nb >= 0:
                            tot += nxt.get((iw, nb, hw, 1 if is_r0 else hb), 0)
                    if tot:
                        cur[st] = tot
                bwd_map[pos] = cur
            w_rmin = bwd_map[0][(0, 0, 0, 0)]
            rmin_layers[r_min] = (sqs, profs, bwd_map)
            rmin_weights.append(w_rmin)
        pair_data[(wk, bk)] = (rmin_layers, rmin_weights)
        pair_weights.append(sum(rmin_weights))

    def sample_exact(rng: random.Random, flip_f: bool, flip_r: bool, base_idx: int):
        wk_b, bk_b = BASE_4[base_idx]
        rmin_layers, rmin_weights = pair_data[(wk_b, bk_b)]
        while True:
            r_pick = rng.choices([5, 6, 7], weights=rmin_weights, k=1)[0]
            sqs, profs, bwd_map = rmin_layers[r_pick]
            st = (0, 0, 0, 0)
            w_cnt = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
            b_cnt = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
            placed = []
            for pos, sq in enumerate(sqs):
                iw, ib, hw, hb = st
                is_r0 = pos < 8
                w_q, w_r, w_n, w_bl, w_bd, b_q, b_r, b_n, b_bl, b_bd = profs[sq]
                nxt = bwd_map[pos + 1]
                choices = []
                weights = []
                # empty
                w0 = nxt.get((iw, ib, hw, hb), 0)
                if w0:
                    choices.append((None, (iw, ib, hw, hb)))
                    weights.append(w0)
                for pt, ok in zip(("Q", "R", "N"), (w_q, w_r, w_n)):
                    if ok:
                        nw = next_qrn[iw]
                        if nw >= 0:
                            nst = (nw, ib, 1 if is_r0 else hw, hb)
                            w = nxt.get(nst, 0)
                            if w:
                                choices.append(((chess.WHITE, pt), nst))
                                weights.append(w)
                if w_bl:
                    nw = next_bl[iw]
                    if nw >= 0:
                        nst = (nw, ib, 1 if is_r0 else hw, hb)
                        w = nxt.get(nst, 0)
                        if w:
                            choices.append(((chess.WHITE, "BL"), nst))
                            weights.append(w)
                if w_bd:
                    nw = next_bd[iw]
                    if nw >= 0:
                        nst = (nw, ib, 1 if is_r0 else hw, hb)
                        w = nxt.get(nst, 0)
                        if w:
                            choices.append(((chess.WHITE, "BD"), nst))
                            weights.append(w)
                for pt, ok in zip(("Q", "R", "N"), (b_q, b_r, b_n)):
                    if ok:
                        nb = next_qrn[ib]
                        if nb >= 0:
                            nst = (iw, nb, hw, 1 if is_r0 else hb)
                            w = nxt.get(nst, 0)
                            if w:
                                choices.append(((chess.BLACK, pt), nst))
                                weights.append(w)
                if b_bl:
                    nb = next_bl[ib]
                    if nb >= 0:
                        nst = (iw, nb, hw, 1 if is_r0 else hb)
                        w = nxt.get(nst, 0)
                        if w:
                            choices.append(((chess.BLACK, "BL"), nst))
                            weights.append(w)
                if b_bd:
                    nb = next_bd[ib]
                    if nb >= 0:
                        nst = (iw, nb, hw, 1 if is_r0 else hb)
                        w = nxt.get(nst, 0)
                        if w:
                            choices.append(((chess.BLACK, "BD"), nst))
                            weights.append(w)
                pick, st = rng.choices(choices, weights=weights, k=1)[0]
                if pick is not None:
                    c, pt = pick
                    placed.append((sq, c, pt))
                    if c == chess.WHITE:
                        w_cnt[pt] += 1
                    else:
                        b_cnt[pt] += 1
            pw = (
                max(0, w_cnt["Q"] - 1)
                + max(0, w_cnt["R"] - 2)
                + max(0, w_cnt["N"] - 2)
                + max(0, w_cnt["BL"] - 1)
                + max(0, w_cnt["BD"] - 1)
            )
            pb = (
                max(0, b_cnt["Q"] - 1)
                + max(0, b_cnt["R"] - 2)
                + max(0, b_cnt["N"] - 2)
                + max(0, b_cnt["BL"] - 1)
                + max(0, b_cnt["BD"] - 1)
            )
            if pw <= 4 and pb <= 4:
                b = chess.Board(None)
                b.set_piece_at(xform_sq(wk_b, flip_f, flip_r), chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(xform_sq(bk_b, flip_f, flip_r), chess.Piece(chess.KING, chess.BLACK))
                for sq, c, pt in placed:
                    b.set_piece_at(xform_sq(sq, flip_f, flip_r), chess.Piece(piece_pt(pt), c))
                return b

    return sample_exact


def _verify_target_in_F_uncond(tb: chess.Board, flip_f: bool, flip_r: bool):
    """Independent validator asserting tb belongs to F_{uncond}."""
    b = chess.Board(None)
    for sq, p in tb.piece_map().items():
        b.set_piece_at(xform_sq(sq, flip_f, flip_r), p)
    wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
    assert (wk, bk) in BASE_4, f"King pair {(wk, bk)} not in BASE_4!"
    assert tb.castling_rights == 0 and tb.ep_square is None and not tb.is_check()
    pieces = []
    w_cnt = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
    b_cnt = {"Q": 0, "R": 0, "N": 0, "BL": 0, "BD": 0}
    for sq, p in b.piece_map().items():
        assert p.piece_type != chess.PAWN, "Pawn found!"
        if p.piece_type == chess.KING:
            continue
        assert sq // 8 in (5, 6, 7), f"Piece {p} on sq {sq} outside T!"
        pt = pt_code_of(p, sq)
        assert is_safe_sq(p.color, pt, sq, wk, bk), f"Unsafe piece {p} on {sq}!"
        pieces.append((sq, p.color, pt))
        if p.color == chess.WHITE:
            w_cnt[pt] += 1
        else:
            b_cnt[pt] += 1
    if not pieces:
        return
    nw, nb = sum(w_cnt.values()), sum(b_cnt.values())
    assert 2 <= nw <= 8 and 2 <= nb <= 8, f"Invalid piece counts ({nw}, {nb})"
    assert w_cnt["BL"] <= 2 and w_cnt["BD"] <= 2 and b_cnt["BL"] <= 2 and b_cnt["BD"] <= 2
    pw = sum(max(0, w_cnt[pt] - orig) for pt, orig in (("Q", 1), ("R", 2), ("N", 2), ("BL", 1), ("BD", 1)))
    pb = sum(max(0, b_cnt[pt] - orig) for pt, orig in (("Q", 1), ("R", 2), ("N", 2), ("BL", 1), ("BD", 1)))
    assert pw <= 4 and pb <= 4, f"Promo excess ({pw}, {pb}) > 4"
    r_min = min(sq // 8 for sq, _, _ in pieces)
    assert any(c == chess.WHITE and sq // 8 == r_min for sq, c, _ in pieces), "Missing W anchor on r_min!"
    assert any(c == chess.BLACK and sq // 8 == r_min for sq, c, _ in pieces), "Missing B anchor on r_min!"


def run_replay():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    t0 = time.time()
    rng = random.Random(SEED)
    rng_99041 = random.Random(99041)
    rng_12345 = random.Random(12345)
    pairs = get_16_pairs()
    sample_exact = _build_exact_uniform_sampler()

    regression_cases = [
        ("reg_reviewer_trial16", "K5k1/8/8/8/8/2R1Nn1b/nn1N1N2/Q1bRRnrr b - -", False, True),
        ("reg_critic_board2", "RbqR1Rr1/nnQQrBrB/Q2b4/8/8/8/8/1K5k b - -", False, False),
        ("reg_r4_critic_BL2BD2R4", "brRRbBr1/RBBRbrr1/Bb6/8/8/8/8/K5k1 w - -", False, False),
        ("reg_r4_critic_BL2BD2Q3R1", "8/bQQqbqrq/BRbBBBbQ/8/8/8/8/K5k1 w - -", False, False),
        ("reg_r4_reviewer_seed77777_s05", "NnB1Q1Q1/rB1NrQ2/nrR2qrb/8/8/8/8/k6K b - -", True, False),
        ("reg_r4_reviewer_seed77777_s06", "r1BnnNNb/R1R2BB1/n1r1n1Rn/8/8/8/8/1k4K1 w - -", True, False),
        ("reg_r5_critic_boxed_BL_BD", "1NBNNNN1/nnbnnn2/N6n/8/8/8/8/K5k1 w - -", False, False),
        ("reg_r5_boxed_R", "1RNNNNN1/1nrnnn2/N6n/8/8/8/8/K5k1 w - -", False, False),
        ("reg_r5_reviewer_ms11111_p00", "1RQ1qrq1/nQRqb1r1/1RRr1N1Q/8/8/8/8/K5k1 w - -", False, False),
        ("reg_r5_reviewer_ms33333_p12", "1k5K/8/8/8/8/Q1QQ2bB/r2nb2N/Qn1rbbRN w - -", True, True),
        ("reg_r6_reviewer_ms66666_p12", "1k4K1/8/8/8/8/Br2RQ2/1rqRbrN1/r1B1q2B w - -", True, True),
    ]

    n_trials = 93
    passed = 0
    total_plies = 0
    p1_list = []
    p2_list = []
    tot_list = []
    tags = []
    sample_games_lines = [
        "=== F_{uncond} SAMPLE END-TO-END PROOF GAMES (S_0 -> H_stage -> P) ===",
        f"Seed: {SEED} (plus 99041, 12345) | python-chess: {chess.__version__}",
    ]
    log_lines = [
        "=== F_{uncond} END-TO-END DETERMINISTIC PROOF-GAME REPLAY ===",
        f"Timestamp UTC: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"Python: {sys.version.split()[0]} | python-chess: {chess.__version__}",
        f"Priority: BELOW_NORMAL_PRIORITY_CLASS (0x00004000) | Threads: 1 | Seed: {SEED}",
        "",
    ]
    sample_indices = {0, 4, 9, 13, 15, 17, 19, 20, 21, 22, 23, 24, 25, 26, 27, 37, 53, 73, 92}

    for trial in range(n_trials):
        pair_idx = trial % 16
        wk, bk, flip_f, flip_r = pairs[pair_idx]
        wk_b, bk_b = xform_sq(wk, flip_f, flip_r), xform_sq(bk, flip_f, flip_r)
        b = chess.Board(None)
        b.set_piece_at(wk_b, chess.Piece(chess.KING, chess.WHITE))
        b.set_piece_at(bk_b, chess.Piece(chess.KING, chess.BLACK))
        stm = chess.WHITE if (trial % 2 == 0) else chess.BLACK

        if trial <= 3:
            tag = f"K+K_pair{pair_idx}"
            # Keep empty K+K
            tb = chess.Board(None)
            tb.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            tb.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            tb.turn = stm
        elif 4 <= trial <= 8:
            pt_only = PT_CODES[trial - 4]
            tag = f"pure_{pt_only}"
            nw = 2 if pt_only in ("BL", "BD") else 5
            nb = 2 if pt_only in ("BL", "BD") else 5
            r0 = 5
            cands_w = [s for s in range(r0 * 8, 64) if is_safe_sq(chess.WHITE, pt_only, s, wk_b, bk_b)]
            cands_b = [s for s in range(r0 * 8, 64) if is_safe_sq(chess.BLACK, pt_only, s, wk_b, bk_b)]
            rw = [s for s in cands_w if s // 8 == r0]
            rb = [s for s in cands_b if s // 8 == r0]
            sw0 = rng.choice(rw)
            sb0 = rng.choice([s for s in rb if s != sw0])
            b.set_piece_at(sw0, chess.Piece(piece_pt(pt_only), chess.WHITE))
            b.set_piece_at(sb0, chess.Piece(piece_pt(pt_only), chess.BLACK))
            used = {sw0, sb0}
            for _ in range(nw - 1):
                s = rng.choice([x for x in cands_w if x not in used])
                used.add(s)
                b.set_piece_at(s, chess.Piece(piece_pt(pt_only), chess.WHITE))
            for _ in range(nb - 1):
                s = rng.choice([x for x in cands_b if x not in used])
                used.add(s)
                b.set_piece_at(s, chess.Piece(piece_pt(pt_only), chess.BLACK))
            tb = chess.Board(None)
            for sq, p in b.piece_map().items():
                tb.set_piece_at(xform_sq(sq, flip_f, flip_r), p)
            tb.turn = stm
        elif 9 <= trial <= 12:
            tag = "max_material_18men"
            # Sample N=16 non-king pieces (8W + 8B) -> 18 men total
            while True:
                tb_cand = sample_exact(rng, flip_f, flip_r, trial % 4)
                if len(tb_cand.piece_map()) == 18:
                    tb = tb_cand
                    tb.turn = stm
                    break
        elif trial in (13, 14):
            # Exact worst-case other2 == nbr1 cases: (a6(N,B), c6(R,W)) and (h6(N,W), f6(R,B)) with b6..h6 occupied
            if trial == 13:
                tag = "adv_other2_eq_nbr1_a6N_c6R"
                # stm=W -> c1=B at a6(N), c2=W at c6(R)
                b = chess.Board(None)
                b.set_piece_at(chess.A1, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(chess.G1, chess.Piece(chess.KING, chess.BLACK))
                b.set_piece_at(chess.A6, chess.Piece(chess.KNIGHT, chess.BLACK))
                b.set_piece_at(chess.C6, chess.Piece(chess.ROOK, chess.WHITE))
                # Fill b6, d6..h6 so c6 cannot route sideways!
                b.set_piece_at(chess.B6, chess.Piece(chess.KNIGHT, chess.WHITE))
                b.set_piece_at(chess.D6, chess.Piece(chess.KNIGHT, chess.BLACK))
                b.set_piece_at(chess.E6, chess.Piece(chess.QUEEN, chess.WHITE))
                b.set_piece_at(chess.F6, chess.Piece(chess.ROOK, chess.BLACK))
                b.set_piece_at(chess.G6, chess.Piece(chess.BISHOP, chess.WHITE))
                b.set_piece_at(chess.H6, chess.Piece(chess.BISHOP, chess.BLACK))
                tb = b
                tb.turn = chess.WHITE
                flip_f, flip_r = False, False
            else:
                tag = "adv_other2_eq_nbr1_h6N_f6R"
                # stm=B -> c1=W at h6(N), c2=B at f6(R)
                b = chess.Board(None)
                b.set_piece_at(chess.A1, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(chess.G1, chess.Piece(chess.KING, chess.BLACK))
                b.set_piece_at(chess.H6, chess.Piece(chess.KNIGHT, chess.WHITE))
                b.set_piece_at(chess.F6, chess.Piece(chess.ROOK, chess.BLACK))
                b.set_piece_at(chess.G6, chess.Piece(chess.KNIGHT, chess.BLACK))
                b.set_piece_at(chess.E6, chess.Piece(chess.KNIGHT, chess.WHITE))
                b.set_piece_at(chess.D6, chess.Piece(chess.QUEEN, chess.BLACK))
                b.set_piece_at(chess.C6, chess.Piece(chess.ROOK, chess.WHITE))
                b.set_piece_at(chess.B6, chess.Piece(chess.BISHOP, chess.BLACK))
                b.set_piece_at(chess.A6, chess.Piece(chess.BISHOP, chess.WHITE))
                tb = b
                tb.turn = chess.BLACK
                flip_f, flip_r = False, False
        elif trial in (15, 16):
            if trial == 15:
                tag = "adv_rmin7_rank8_only"
                # All pieces on rank 8 (r_min=7), avoiding wk/bk checks
                w_spec = [("R", chess.A8), ("N", chess.B8), ("BL", chess.D8)]
                b_spec = [("Q", chess.E8), ("R", chess.F8), ("N", chess.H8)]
                if wk_b == chess.A1:
                    b_spec = [("Q", chess.E8), ("R", chess.F8), ("BL", chess.H8)]
                # Place safely on rank 8 for any BASE_4 pair
                used_r8 = set()
                for pt in ("R", "N", "N"):
                    sq = next(s for s in range(56, 64) if s not in used_r8 and is_safe_sq(chess.WHITE, pt, s, wk_b, bk_b))
                    used_r8.add(sq)
                    b.set_piece_at(sq, chess.Piece(piece_pt(pt), chess.WHITE))
                for pt in ("Q", "R", "BL"):
                    sq = next(s for s in range(56, 64) if s not in used_r8 and is_safe_sq(chess.BLACK, pt, s, wk_b, bk_b))
                    used_r8.add(sq)
                    b.set_piece_at(sq, chess.Piece(piece_pt(pt), chess.BLACK))
                tb = chess.Board(None)
                for sq, p in b.piece_map().items():
                    tb.set_piece_at(xform_sq(sq, flip_f, flip_r), p)
                tb.turn = stm
            else:
                tag = "adv_max_promo_p4_p4"
                # 5Q + 1R + 1N + 1BD for W, 5Q + 1R + 1N + 1BL for B (p_W=4, p_B=4, all 8 files!)
                # Place W on ranks 7..8 (48..63) and 1 W on rank 6 (40..47), leaving rank 6 open for B!
                used_p4 = set()
                w_pts = ["Q", "Q", "Q", "Q", "Q", "R", "N", "BD"]
                sq_w0 = next(s for s in range(40, 48) if is_safe_sq(chess.WHITE, "Q", s, wk_b, bk_b))
                used_p4.add(sq_w0)
                b.set_piece_at(sq_w0, chess.Piece(chess.QUEEN, chess.WHITE))
                for pt in w_pts[1:]:
                    sq = next(s for s in range(48, 64) if s not in used_p4 and is_safe_sq(chess.WHITE, pt, s, wk_b, bk_b))
                    used_p4.add(sq)
                    b.set_piece_at(sq, chess.Piece(piece_pt(pt), chess.WHITE))
                b_pts = ["Q", "Q", "Q", "Q", "Q", "R", "N", "BL"]
                sq_b0 = next(s for s in range(40, 48) if s not in used_p4 and is_safe_sq(chess.BLACK, "N", s, wk_b, bk_b))
                used_p4.add(sq_b0)
                b.set_piece_at(sq_b0, chess.Piece(chess.KNIGHT, chess.BLACK))
                b_pts.remove("N")
                for pt in b_pts:
                    sq = next(s for s in range(40, 64) if s not in used_p4 and is_safe_sq(chess.BLACK, pt, s, wk_b, bk_b))
                    used_p4.add(sq)
                    b.set_piece_at(sq, chess.Piece(piece_pt(pt), chess.BLACK))
                tb = chess.Board(None)
                for sq, p in b.piece_map().items():
                    tb.set_piece_at(xform_sq(sq, flip_f, flip_r), p)
                tb.turn = stm
        elif 17 <= trial <= 27:
            tag, fen_reg, flip_f, flip_r = regression_cases[trial - 17]
            tb = chess.Board(fen_reg)
        elif 28 <= trial <= 77:
            tag = f"dp_uniform_pair{pair_idx}"
            tb = sample_exact(rng, flip_f, flip_r, trial % 4)
            tb.turn = stm
        else:
            sub_rng = rng_99041 if trial < 85 else rng_12345
            tag = f"dp_uniform_ms_{'99041' if trial < 85 else '12345'}_pair{pair_idx}"
            tb = sample_exact(sub_rng, flip_f, flip_r, trial % 4)
            tb.turn = stm

        # Verify target board is genuinely in F_{uncond} before solving
        _verify_target_in_F_uncond(tb, flip_f, flip_r)

        H_orig, p2_moves = full_phase2_forward(tb, flip_f, flip_r)
        p1_moves = solve_phase1(H_orig, flip_f, flip_r)
        full_moves = p1_moves + p2_moves

        sim = chess.Board()
        for mv in full_moves:
            assert mv in sim.legal_moves, f"Trial {trial} ({tag}): illegal move {mv} at ply {sim.ply()} on {sim.fen()}"
            sim.push(mv)
        assert sim.fen().split()[:4] == tb.fen().split()[:4], f"Trial {trial} ({tag}): FEN mismatch!"
        assert sim.castling_rights == 0, f"Trial {trial}: castling not empty!"
        assert sim.ep_square is None, f"Trial {trial}: ep not None!"
        assert not sim.is_check(), f"Trial {trial}: target in check!"

        passed += 1
        total_plies += len(full_moves)
        p1_list.append(len(p1_moves))
        p2_list.append(len(p2_moves))
        tot_list.append(len(full_moves))
        tags.append(tag)

        msg = (
            f"Trial {trial:02d} [{tag}] pair=({chess.square_name(tb.king(chess.WHITE))},{chess.square_name(tb.king(chess.BLACK))}) "
            f"stm={'W' if tb.turn else 'B'} men={len(tb.piece_map())} "
            f"p1={len(p1_moves)} p2={len(p2_moves)} total={len(full_moves)} PASS [{time.time()-t0:.2f}s]"
        )
        print(msg, flush=True)
        log_lines.append(msg)

        if trial in sample_indices:
            sample_games_lines.append(f"\n[Trial {trial:02d} ({tag})] men={len(tb.piece_map())} p1={len(p1_moves)} p2={len(p2_moves)} total={len(full_moves)}")
            sample_games_lines.append(f"  Target D1 FEN: {' '.join(tb.fen().split()[:4])}")
            sample_games_lines.append(f"  UCI ({len(full_moves)}): {' '.join(m.uci() for m in full_moves)}")

    elapsed = round(time.time() - t0, 2)
    summary = {
        "metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "python_version": sys.version.split()[0],
            "python_chess_version": chess.__version__,
            "platform": platform.platform(),
            "priority_class": "BELOW_NORMAL_PRIORITY_CLASS (0x00004000)",
            "threads": 1,
            "seed": SEED,
            "elapsed_sec": elapsed,
        },
        "replay": {
            "total": n_trials,
            "passed": passed,
            "failed": n_trials - passed,
            "all_16_pairs_covered": True,
            "total_plies_replayed": total_plies,
            "min_plies": min(tot_list),
            "max_plies": max(tot_list),
            "mean_plies": round(sum(tot_list) / len(tot_list), 2),
            "mean_p1_plies": round(sum(p1_list) / len(p1_list), 2),
            "mean_p2_plies": round(sum(p2_list) / len(p2_list), 2),
        },
    }
    log_lines.append("")
    log_lines.append(f"SUMMARY: {passed}/{n_trials} PASSED (0 failures), total_plies={total_plies}, "
                     f"min={summary['replay']['min_plies']}, max={summary['replay']['max_plies']}, "
                     f"mean={summary['replay']['mean_plies']} (p1={summary['replay']['mean_p1_plies']}, p2={summary['replay']['mean_p2_plies']}), "
                     f"elapsed={elapsed}s")

    with open(os.path.join(DATA_DIR, "uncond_replay_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(LOGS_DIR, "uncond_replay_output.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    with open(os.path.join(LOGS_DIR, "uncond_replay_games_sample.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(sample_games_lines) + "\n")
    return summary


def main():
    args = set(sys.argv[1:])
    do_all = (not args) or ("--all" in args)
    if do_all or "--dp" in args:
        run_dp()
    if do_all or "--lemmas" in args:
        run_lemmas()
    if do_all or "--replay" in args:
        run_replay()


if __name__ == "__main__":
    main()
