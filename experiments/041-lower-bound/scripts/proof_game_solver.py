#!/usr/bin/env python3
"""
Constructive Proof-Game Solver (S_0 -> H(sigma, stm_H) -> X) for F_0, F_2, F_{2+}.
Enforces 1 CPU thread and BELOW_NORMAL_PRIORITY_CLASS on Windows.
"""

import ctypes
import heapq
import os
import random
import sys
from collections import deque

_zob_rng = random.Random(42041)
ZOB = [[[_zob_rng.getrandbits(64) for _ in range(5)] for _ in range(2)] for _ in range(64)]

if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(-1, 0x00004000)
    except Exception:
        pass

import chess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import phase1_reachability_check as prc

ORIG = (1, 2, 1, 1, 2)
PT_TO_CHESS = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.BISHOP, chess.KNIGHT]
CHESS_TO_PT = {chess.QUEEN: 0, chess.ROOK: 1, chess.KNIGHT: 4}
PROMO_CHARS = {0: "q", 1: "r", 2: "b", 3: "b", 4: "n"}

# Precompute 2x4 blocks (8 blocks) and 2x2 subgrids (49 subgrids)
BLOCKS_2X4 = [
    [(2 * br + dr) * 8 + (4 * bc + dc) for dr in range(2) for dc in range(4)]
    for br in range(4)
    for bc in range(2)
]
SQ_TO_BLK = {}
for _bi, _sqs in enumerate(BLOCKS_2X4):
    for _sq in _sqs:
        SQ_TO_BLK[_sq] = _bi

MASKS_2X2 = [
    (1 << (r * 8 + f)) | (1 << (r * 8 + f + 1)) | (1 << ((r + 1) * 8 + f)) | (1 << ((r + 1) * 8 + f + 1))
    for r in range(7)
    for f in range(7)
]

LEFT_4X8_MASK = sum(1 << (r * 8 + f) for r in range(8) for f in range(4))
RIGHT_4X8_MASK = sum(1 << (r * 8 + f) for r in range(8) for f in range(4, 8))

# Precompute ray squares strictly between u and v (for sliders)
BETWEEN_MASK = [[0] * 64 for _ in range(64)]
for _u in range(64):
    _ru, _fu = _u >> 3, _u & 7
    for _v in range(64):
        if _u == _v:
            continue
        _rv, _fv = _v >> 3, _v & 7
        _dr, _df = _rv - _ru, _fv - _fu
        if _dr == 0 or _df == 0 or abs(_dr) == abs(_df):
            _sr = (1 if _dr > 0 else (-1 if _dr < 0 else 0))
            _sf = (1 if _df > 0 else (-1 if _df < 0 else 0))
            _rr, _ff = _ru + _sr, _fu + _sf
            _m = 0
            while (_rr, _ff) != (_rv, _fv):
                _m |= 1 << (_rr * 8 + _ff)
                _rr += _sr
                _ff += _sf
            BETWEEN_MASK[_u][_v] = _m


def sq_name(sq: int) -> str:
    return chess.SQUARE_NAMES[sq]


def move_uci(u: int, v: int, promo_pt: int = -1) -> str:
    s = chess.SQUARE_NAMES[u] + chess.SQUARE_NAMES[v]
    if promo_pt >= 0:
        s += PROMO_CHARS[promo_pt]
    return s


def counts_from_pieces(pieces: dict[int, tuple[bool, int]]) -> dict[tuple[bool, int], int]:
    cnts = {(c, pt): 0 for c in (True, False) for pt in range(5)}
    for c, pt in pieces.values():
        cnts[(c, pt)] += 1
    return cnts


def d1_fen_from_state(sw: int, sb: int, pieces: dict[int, tuple[bool, int]], stm_is_w: bool) -> str:
    b = chess.Board(None)
    b.set_piece_at(sw, chess.Piece(chess.KING, chess.WHITE))
    b.set_piece_at(sb, chess.Piece(chess.KING, chess.BLACK))
    for sq, (is_w, pt) in pieces.items():
        b.set_piece_at(sq, chess.Piece(PT_TO_CHESS[pt], chess.WHITE if is_w else chess.BLACK))
    b.turn = chess.WHITE if stm_is_w else chess.BLACK
    b.castling_rights = 0
    b.ep_square = None
    return " ".join(b.fen().split()[:4])


def pieces_from_sample(sample: dict) -> tuple[int, int, dict[int, tuple[bool, int]], bool]:
    sw = int(sample["sw"])
    sb = int(sample["sb"])
    stm_is_w = (sample["stm"] == "w")
    pieces = {}
    for sq, is_w, pt in sample["pieces"]:
        pieces[int(sq)] = (bool(is_w), int(pt))
    return sw, sb, pieces, stm_is_w


# ============================================================================
# Exact Family Exclusion Predicates (PROOFS.md + bound_ub.py)
# ============================================================================
def in_Sigma_bad(pieces: dict[int, tuple[bool, int]]) -> bool:
    w_cnt = [0] * 5
    b_cnt = [0] * 5
    for is_w, pt in pieces.values():
        if is_w:
            w_cnt[pt] += 1
        else:
            b_cnt[pt] += 1
    nw = sum(w_cnt)
    nb = sum(b_cnt)
    N = nw + nb
    if N > 26 or nw > 15 or nb > 15:
        return True
    ew = [max(0, w_cnt[pt] - ORIG[pt]) for pt in range(5)]
    eb = [max(0, b_cnt[pt] - ORIG[pt]) for pt in range(5)]
    pw = sum(ew)
    pb = sum(eb)
    if pw > 8 or pb > 8 or N + pw + pb > 38:
        return True
    c_val = 30 - N
    pB = max(ew[2], ew[3], eb[2], eb[3])
    if c_val == 4:
        return pB >= 4 or (pB >= 3 and pw in (4, 8))
    if pw + pb >= 14:
        return True
    if pB >= 4 or (pB >= 3 and (pw <= 4 or pb <= 4 or pw == 8 or pb == 8)):
        return True
    if (
        N == 25
        and (nw, nb) in ((12, 13), (13, 12), (11, 14), (14, 11))
        and w_cnt[2] >= 4
        and w_cnt[3] >= 4
        and b_cnt[2] >= 4
        and b_cnt[3] >= 4
    ):
        return True
    return False


def compute_d_blocks(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> tuple[int, int]:
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    occ = (1 << sw) | (1 << sb)
    for sq in pieces:
        occ |= 1 << sq
    dw_tot = 0
    db_tot = 0
    for sqs in BLOCKS_2X4:
        blk_mask = 0
        for s in sqs:
            blk_mask |= 1 << s
        emp_blk = blk_mask & ~occ
        hw_mask = 0
        hb_mask = 0
        for u in sqs:
            item = pieces.get(u)
            if item is None:
                continue
            is_w, pt = item
            am = aw[pt] if is_w else ab[pt]
            r, f = u >> 3, u & 7
            dirs = prc.KNIGHT_DIRS if pt == 4 else (prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG))
            reach = 0
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if (am >> v) & 1:
                        reach |= 1 << v
            reach &= emp_blk
            if is_w:
                hw_mask |= reach
            else:
                hb_mask |= reach
        dw_tot += hw_mask.bit_count()
        db_tot += hb_mask.bit_count()
    return dw_tot, db_tot


def in_B_move(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    nw = sum(1 for c, _ in pieces.values() if c)
    nb = len(pieces) - nw
    if nw == 0 and nb == 0:
        return False
    if nw <= 8 or nb <= 8:
        return True
    dw, db = compute_d_blocks(sw, sb, pieces)
    return dw <= 4 or db <= 4


def in_B_frag(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    occ = (1 << sw) | (1 << sb)
    left_cnt = 0
    right_cnt = 0
    n_bl = 0
    n_bd = 0
    for sq, (_, pt) in pieces.items():
        occ |= 1 << sq
        if (sq & 7) < 4:
            left_cnt += 1
        else:
            right_cnt += 1
        if pt == 2:
            n_bl += 1
        elif pt == 3:
            n_bd += 1
    if max(left_cnt, right_cnt) >= 19:
        return True
    if n_bl >= 8 or n_bd >= 8:
        return True
    if not any((occ & m22) == 0 for m22 in MASKS_2X2):
        return True
    return False


def has_k04_trap(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    """
    Exact check whether `pieces` on (sw, sb) admits any non-empty closed trap (S, E)
    with S subset occ_non_king, E subset emp_non_king, |E| <= 4 (matching bound_ub.py).
    """
    if not pieces:
        return False
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]

    occ_mask = 0
    for u in pieces:
        occ_mask |= 1 << u
    king_mask = (1 << sw) | (1 << sb)
    emp_mask = ((1 << 64) - 1) & ~(occ_mask | king_mask)

    # Precompute req(u, c, pt) -> (forced_mask, tuple_of_choice_masks)
    req_cpt = {}
    for u in range(64):
        if u == sw or u == sb:
            continue
        r, f = u >> 3, u & 7
        for c in (True, False):
            for pt in range(5):
                am = aw[pt] if c else ab[pt]
                if not ((am >> u) & 1):
                    continue
                if pt == 4:
                    fo = 0
                    for dr, df in prc.KNIGHT_DIRS:
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if (am >> v) & 1:
                                fo |= 1 << v
                    req_cpt[(u, c, pt)] = (fo, ())
                else:
                    dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
                    fo = 0
                    chs = []
                    for dr, df in dirs:
                        nr, nf = r + dr, f + df
                        pref = 0
                        hit = False
                        while 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if v == sw or v == sb:
                                break
                            pref |= 1 << v
                            if (am >> v) & 1:
                                hit = True
                                break
                            nr += dr
                            nf += df
                        if hit:
                            if pref.bit_count() == 1:
                                fo |= pref
                            else:
                                chs.append(pref)
                    chs = tuple(sorted(set(ch for ch in chs if not (ch & fo))))
                    req_cpt[(u, c, pt)] = (fo, chs)

    # Quick filter: can u0 even start a trap? Notice any empty forced square goes into E (|E| <= 4).
    occ_list = sorted(pieces.keys())

    # DFS state:
    # S: bitmask of occupied squares in S
    # E: bitmask of empty holes in E (popcount <= 4)
    # unres_s: bitmask of squares in S not yet expanded
    # unres_e: tuple/set of (e_sq, c, pt) pairs (holes reached by piece (c, pt)) not yet expanded
    # pending: tuple of (choice_mask, opt_c, opt_pt) (if opt_c is None, choice_mask is from S, wait:
    # in bound_ub.py any piece in S or E propagates its (c, pt) to holes it can step into).
    # Even tighter: in genuine trap (S, E) for fixed board P:
    #   - Every u in S has fixed piece (c, pt) = pieces[u].
    #   - Any hole e in E reached by (c, pt) from u in S must itself satisfy req(e, c, pt) subset S | E!
    # Wait: to be 100% consistent with bound_ub.py's slightly broader definition (where hole e inherits
    # ANY (c, pt) of u or S), checking the genuine trap (exact (c, pt) per piece u in S, propagated to
    # reachable e in E) is exact for Theorem 2.4; and wait: checking BOTH or genuine trap?
    # Note: in bound_ub.py, a trap in genuine P is ALSO counted in bound_ub's broader tree,
    # Wait: what if a sample in F_2 fails genuine trap? Obviously reject. What if a sample fails bound_ub's
    # slightly broader non-piece-preserving hole check? Rejecting bound_ub's broader check is EVEN SAFER
    # because then the remaining set is guaranteed subset of U \ U_{B,trap}!
    # Actually let's check genuine trap with exact piece-type propagation (or any (c, pt) in source's mask).
    # Wait: for a concrete board P, genuine trap (S, E) with |E| <= 4 means:
    #   S != empty, |E| <= 4, for every u in S with P[u]=(c,pt), all 1-step moves of (c,pt) from u
    #   are blocked by S | E, AND for every hole e in E reached by some (c,pt) in S (via moves inside E),
    #   all 1-step moves of (c,pt) from e are blocked by S | E.
    def check_from_root(u0: int, below: int) -> bool:
        c0, pt0 = pieces[u0]
        fo0, chs0 = req_cpt[(u0, c0, pt0)]
        if fo0 & below:
            return False
        s0 = (1 << u0) | (fo0 & occ_mask)
        e0 = fo0 & emp_mask
        if e0.bit_count() > 4:
            return False

        # Track which holes e have been checked for (c, pt): bitmask per (c, pt)
        checked_e = [0] * 10
        unres_s = (fo0 & occ_mask)
        # Holes reached by (c0, pt0):
        e_queue = []
        tmp = e0
        while tmp:
            bb = tmp & -tmp
            e_sq = bb.bit_length() - 1
            tmp ^= bb
            if (aw[pt0] if c0 else ab[pt0]) & bb:
                e_queue.append((e_sq, c0, pt0))
                checked_e[(0 if c0 else 5) + pt0] |= bb

        pend = [(ch, c0, pt0) for ch in chs0]

        def dfs(S: int, E: int, us: int, ueq: list, pnd: list, ce: list) -> bool:
            T = S | E
            # Filter pending choices
            npnd = []
            for ch, pc, ppt in pnd:
                if not (ch & T):
                    ch_hi = ch & ~below
                    if ch_hi == 0:
                        return False
                    npnd.append((ch_hi, pc, ppt))
            if us:
                bb = us & -us
                u = bb.bit_length() - 1
                nus = us ^ bb
                uc, upt = pieces[u]
                fo, chs = req_cpt[(u, uc, upt)]
                add = fo & ~T
                if add & below:
                    return False
                nS = S | (add & occ_mask)
                nE = E | (add & emp_mask)
                if nE.bit_count() > 4:
                    return False
                nus |= (add & occ_mask)
                nueq = list(ueq)
                nce = list(ce)
                # Note: ALL holes in E reachable by (uc, upt) from u (including ones already in E!)
                # wait: if a hole e was already in fo & E, (e, uc, upt) must also be checked!
                e_hits = fo & nE
                cpt_idx = (0 if uc else 5) + upt
                am_u = aw[upt] if uc else ab[upt]
                todo_e = e_hits & ~nce[cpt_idx] & am_u
                while todo_e:
                    eb = todo_e & -todo_e
                    esq = eb.bit_length() - 1
                    todo_e ^= eb
                    nce[cpt_idx] |= eb
                    nueq.append((esq, uc, upt))
                return dfs(nS, nE, nus, nueq, npnd + [(ch, uc, upt) for ch in chs], nce)

            if ueq:
                esq, ec, ept = ueq[0]
                nueq = ueq[1:]
                fo, chs = req_cpt[(esq, ec, ept)]
                add = fo & ~T
                if add & below:
                    return False
                nS = S | (add & occ_mask)
                nE = E | (add & emp_mask)
                if nE.bit_count() > 4:
                    return False
                nus = add & occ_mask
                nce = list(ce)
                cpt_idx = (0 if ec else 5) + ept
                am_e = aw[ept] if ec else ab[ept]
                todo_e = (fo & nE) & ~nce[cpt_idx] & am_e
                nueq2 = list(nueq)
                while todo_e:
                    eb = todo_e & -todo_e
                    e2 = eb.bit_length() - 1
                    todo_e ^= eb
                    nce[cpt_idx] |= eb
                    nueq2.append((e2, ec, ept))
                return dfs(nS, nE, nus, nueq2, npnd + [(ch, ec, ept) for ch in chs], nce)

            if npnd:
                ch, pc, ppt = min(npnd, key=lambda x: x[0].bit_count())
                cpt_idx = (0 if pc else 5) + ppt
                am_p = aw[ppt] if pc else ab[ppt]
                tmp_c = ch
                while tmp_c:
                    bb = tmp_c & -tmp_c
                    vv = bb.bit_length() - 1
                    tmp_c ^= bb
                    if (occ_mask >> vv) & 1:
                        if dfs(S | bb, E, us | bb, ueq, npnd, ce):
                            return True
                    else:
                        if E.bit_count() < 4:
                            nce = list(ce)
                            nueq = list(ueq)
                            if (am_p & bb) and not (nce[cpt_idx] & bb):
                                nce[cpt_idx] |= bb
                                nueq.append((vv, pc, ppt))
                            if dfs(S, E | bb, us, nueq, npnd, nce):
                                return True
                return False

            return True

        return dfs(s0, e0, unres_s, e_queue, pend, checked_e)

    below = 0
    for u0 in occ_list:
        if check_from_root(u0, below):
            return True
        below |= 1 << u0
    return False


_CONN_OK_CACHE: dict[tuple[int, int], bool] = {}


def is_valid_F2(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    if prc.cheb(sw, sb) < 2:
        return False
    conn_ok = _CONN_OK_CACHE.get((sw, sb))
    if conn_ok is None:
        conn_ok = all(prc.is_connected_pt(sw, sb, pt, c) for c in (True, False) for pt in range(5))
        _CONN_OK_CACHE[(sw, sb)] = conn_ok
    if not conn_ok:
        return False
    # Verify all pieces in A_c(pt; sw, sb)
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    for sq, (is_w, pt) in pieces.items():
        am = aw[pt] if is_w else ab[pt]
        if not ((am >> sq) & 1):
            return False
    if in_Sigma_bad(pieces):
        return False
    if in_B_move(sw, sb, pieces):
        return False
    if in_B_frag(sw, sb, pieces):
        return False
    if has_k04_trap(sw, sb, pieces):
        return False
    return True


def in_B_move_F0(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    nw = sum(1 for c, _ in pieces.values() if c)
    nb = len(pieces) - nw
    if nw == 0 and nb == 0:
        return False
    if nw <= 1 or nb <= 1:
        return True
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    max_gr_w = 0
    max_gr_b = 0
    for u, (is_w, pt) in pieces.items():
        if pt == 4:
            continue
        am = aw[pt] if is_w else ab[pt]
        dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
        r, f = u >> 3, u & 7
        c = 0
        for dr, df in dirs:
            nr, nf = r + dr, f + df
            if 0 <= nr < 8 and 0 <= nf < 8 and ((am >> (nr * 8 + nf)) & 1):
                c += 1
        if is_w:
            if c > max_gr_w:
                max_gr_w = c
        else:
            if c > max_gr_b:
                max_gr_b = c
    return max_gr_w < 2 or max_gr_b < 2


def is_valid_F0(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]) -> bool:
    if prc.cheb(sw, sb) < 2:
        return False
    all_men = [sw, sb] + list(pieces.keys())
    for i in range(len(all_men)):
        for j in range(i + 1, len(all_men)):
            if prc.cheb(all_men[i], all_men[j]) < 2:
                return False
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    w_cnt = [0] * 5
    b_cnt = [0] * 5
    for sq, (is_w, pt) in pieces.items():
        am = aw[pt] if is_w else ab[pt]
        if not ((am >> sq) & 1):
            return False
        if is_w:
            w_cnt[pt] += 1
        else:
            b_cnt[pt] += 1
    nw, nb = sum(w_cnt), sum(b_cnt)
    if nw > 8 or nb > 8 or nw + nb > 14:
        return False
    pw = sum(max(0, w_cnt[pt] - ORIG[pt]) for pt in range(5))
    pb = sum(max(0, b_cnt[pt] - ORIG[pt]) for pt in range(5))
    if pw + pb >= 13:
        return False
    if w_cnt[2] >= 4 or w_cnt[3] >= 4 or b_cnt[2] >= 4 or b_cnt[3] >= 4:
        return False
    return not in_B_move_F0(sw, sb, pieces)


def find_valid_F2p_predecessor(sw: int, sb: int, pieces: dict[int, tuple[bool, int]]):
    """
    For X in F_{2+} (stm = B, unique White checker at sq* attacking sb along empty ray):
    Searches ALL empty v in V_{1step}(sq*, pt*; sw, sb) and returns (sq_star, pt_star, v)
    for the first v such that Y = X_{prev}(v) is in F_2. Returns None if invalid.
    """
    if in_Sigma_bad(pieces):
        return None
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    occ = (1 << sw) | (1 << sb)
    for sq in pieces:
        occ |= 1 << sq

    checkers = []
    for sq, (is_w, pt) in pieces.items():
        if is_w:
            if prc.attacks_pt(pt, sq, sb):
                if pt == 4 or (BETWEEN_MASK[sq][sb] & occ) == 0:
                    checkers.append((sq, pt))
        else:
            if not ((ab[pt] >> sq) & 1):
                return None

    if len(checkers) != 1:
        return None
    sq_star, pt_star = checkers[0]
    for sq, (is_w, pt) in pieces.items():
        if sq == sq_star:
            continue
        if is_w and not ((aw[pt] >> sq) & 1):
            return None

    # Enumerate V_{1step}(sq_star, pt_star)
    r0, f0 = sq_star >> 3, sq_star & 7
    v1_cands = []
    if pt_star == 4:
        for dr, df in prc.KNIGHT_DIRS:
            nr, nf = r0 + dr, f0 + df
            if 0 <= nr < 8 and 0 <= nf < 8:
                v = nr * 8 + nf
                if not ((occ >> v) & 1) and ((aw[4] >> v) & 1):
                    v1_cands.append(v)
    else:
        dirs = prc.DIRS_8 if pt_star == 0 else (prc.DIRS_ORTH if pt_star == 1 else prc.DIRS_DIAG)
        for dr, df in dirs:
            nr, nf = r0 + dr, f0 + df
            if 0 <= nr < 8 and 0 <= nf < 8:
                v = nr * 8 + nf
                if not ((occ >> v) & 1) and ((aw[pt_star] >> v) & 1):
                    v1_cands.append(v)

    for v in v1_cands:
        y_pieces = dict(pieces)
        del y_pieces[sq_star]
        y_pieces[v] = (True, pt_star)
        if is_valid_F2(sw, sb, y_pieces):
            return (sq_star, pt_star, v, y_pieces)
    return None


# ============================================================================
# Shared Design 1B Disassembly & Hub-Assembly Engine
# ============================================================================
class Design1BEngine:
    def __init__(self, sw: int, sb: int, pieces: dict[int, tuple[bool, int]], stm_is_w: bool):
        self.sw = sw
        self.sb = sb
        self.pieces = dict(pieces)
        self.stm = stm_is_w
        self.king_mask = (1 << sw) | (1 << sb)
        self.aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
        self.ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
        self.moves: list[tuple[int, int]] = []

        # Precompute minimal 1-step Design 1B adjacency (|target + ray| <= 4) AND knight hops
        self.min_adj = {}
        for is_w in (True, False):
            for pt in range(5):
                am = self.aw[pt] if is_w else self.ab[pt]
                adj = [[] for _ in range(64)]
                for u in range(64):
                    if not ((am >> u) & 1):
                        continue
                    r, f = u >> 3, u & 7
                    if pt == 4:
                        for dr, df in prc.KNIGHT_DIRS:
                            nr, nf = r + dr, f + df
                            if 0 <= nr < 8 and 0 <= nf < 8:
                                v = nr * 8 + nf
                                if (am >> v) & 1:
                                    adj[u].append(v)
                    else:
                        dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
                        for dr, df in dirs:
                            nr, nf = r + dr, f + df
                            while 0 <= nr < 8 and 0 <= nf < 8:
                                v = nr * 8 + nf
                                if v == sw or v == sb:
                                    break
                                if (am >> v) & 1:
                                    adj[u].append(v)
                                    break
                                nr += dr
                                nf += df
                self.min_adj[(is_w, pt)] = adj

    def occ_mask(self) -> int:
        m = self.king_mask
        for sq in self.pieces:
            m |= 1 << sq
        return m

    def legal_1step_moves(self, pieces: dict[int, tuple[bool, int]], color: bool, occ: int, locked: set[int] | None = None):
        out = []
        for u, (c, pt) in pieces.items():
            if c != color:
                continue
            if locked and u in locked:
                continue
            for v in self.min_adj[(c, pt)][u]:
                if (occ >> v) & 1:
                    continue
                if pt != 4 and (BETWEEN_MASK[u][v] & occ):
                    continue
                out.append((u, v))
        return out

    def find_wiggle(self, pieces: dict[int, tuple[bool, int]], opp_c: bool, occ: int, u_moved: int, v_dst: int, forb_mask: int):
        for b, (c, pt) in pieces.items():
            if c != opp_c or b == u_moved:
                continue
            for bp in self.min_adj[(c, pt)][b]:
                if (occ >> bp) & 1:
                    continue
                if (forb_mask >> bp) & 1:
                    continue
                if pt != 4 and (BETWEEN_MASK[b][bp] & (occ | (1 << v_dst))):
                    continue
                return (b, bp)
        # Fallback: King wiggle when `opp_c` has no non-king wiggle (e.g. K+Q vs K)
        k_b = self.sw if opp_c else self.sb
        k_o = self.sb if opp_c else self.sw
        u_c, u_pt = pieces[u_moved]
        occ_after = (occ ^ (1 << u_moved)) | (1 << v_dst)
        kr, kf = k_b >> 3, k_b & 7
        for dr, df in prc.DIRS_8:
            nr, nf = kr + dr, kf + df
            if 0 <= nr < 8 and 0 <= nf < 8:
                bp = nr * 8 + nf
                if ((occ >> bp) & 1) or ((forb_mask >> bp) & 1) or prc.cheb(bp, k_o) < 2:
                    continue
                safe_bp = True
                for sq_p, (c_p, pt_p) in pieces.items():
                    if c_p == opp_c:
                        continue
                    if sq_p == u_moved:
                        if prc.attacks_pt(u_pt, u_moved, bp) and (u_pt == 4 or (BETWEEN_MASK[u_moved][bp] & occ) == 0):
                            safe_bp = False
                            break
                        if prc.attacks_pt(u_pt, v_dst, bp) and (u_pt == 4 or (BETWEEN_MASK[v_dst][bp] & occ_after) == 0):
                            safe_bp = False
                            break
                    else:
                        if prc.attacks_pt(pt_p, sq_p, bp):
                            if pt_p == 4 or (BETWEEN_MASK[sq_p][bp] & occ) == 0 or (BETWEEN_MASK[sq_p][bp] & occ_after) == 0:
                                safe_bp = False
                                break
                if safe_bp:
                    return (k_b, bp)
        return None

    def can_move_raw(self, pieces: dict[int, tuple[bool, int]], u: int, v: int, occ: int) -> bool:
        c, pt = pieces[u]
        am = self.aw[pt] if c else self.ab[pt]
        if not ((am >> v) & 1) or ((occ >> v) & 1):
            return False
        if pt == 4:
            dr, df = abs((u >> 3) - (v >> 3)), abs((u & 7) - (v & 7))
            return (dr, df) in ((1, 2), (2, 1))
        ru, fu = u >> 3, u & 7
        rv, fv = v >> 3, v & 7
        dr, df = rv - ru, fv - fu
        if pt == 1 and dr != 0 and df != 0:
            return False
        if pt in (2, 3) and abs(dr) != abs(df):
            return False
        if not (dr == 0 or df == 0 or abs(dr) == abs(df)):
            return False
        return (BETWEEN_MASK[u][v] & occ) == 0

    def apply_raw(self, u: int, v: int):
        if u == self.sw:
            self.sw = v
            self.king_mask = (1 << self.sw) | (1 << self.sb)
        elif u == self.sb:
            self.sb = v
            self.king_mask = (1 << self.sw) | (1 << self.sb)
        else:
            item = self.pieces.pop(u)
            self.pieces[v] = item
        self.stm = not self.stm
        self.moves.append((u, v))

    def exec_macro(self, u: int, v: int) -> bool:
        c, pt = self.pieces[u]
        occ = self.occ_mask()
        if not self.can_move_raw(self.pieces, u, v, occ):
            return False
        if self.stm == c:
            self.apply_raw(u, v)
            return True
        forb = (1 << v) | (BETWEEN_MASK[u][v] if pt != 4 else 0)
        wig = self.find_wiggle(self.pieces, not c, occ, u, v, forb)
        if wig is None:
            return False
        b, bp = wig
        self.apply_raw(b, bp)
        self.apply_raw(u, v)
        self.apply_raw(bp, b)
        return True

    def count_wiggles(self, pieces: dict[int, tuple[bool, int]], color: bool, occ: int) -> int:
        for u, (c, pt) in pieces.items():
            if c != color:
                continue
            for v in self.min_adj[(c, pt)][u]:
                if (occ >> v) & 1:
                    continue
                if pt != 4 and (BETWEEN_MASK[u][v] & occ):
                    continue
                return 1
        k_b = self.sw if color else self.sb
        k_o = self.sb if color else self.sw
        kr, kf = k_b >> 3, k_b & 7
        for dr, df in prc.DIRS_8:
            nr, nf = kr + dr, kf + df
            if 0 <= nr < 8 and 0 <= nf < 8:
                bp = nr * 8 + nf
                if not ((occ >> bp) & 1) and prc.cheb(bp, k_o) >= 2:
                    if all(c_p == color or not prc.attacks_pt(pt_p, sq_p, bp) or (pt_p != 4 and (BETWEEN_MASK[sq_p][bp] & occ) != 0) for sq_p, (c_p, pt_p) in pieces.items()):
                        return 1
        return 0

    def exec_path(self, path: list[int]) -> bool:
        for i in range(len(path) - 1):
            if not self.exec_macro(path[i], path[i + 1]):
                return False
        return True


def largest_4conn_empty(occ: int) -> set[int]:
    emp = ((1 << 64) - 1) & ~occ
    best = set()
    vis = 0
    tmp = emp
    while tmp:
        bb = tmp & -tmp
        s0 = bb.bit_length() - 1
        tmp ^= bb
        if (vis >> s0) & 1:
            continue
        comp = set()
        q = deque([s0])
        vis |= 1 << s0
        while q:
            u = q.popleft()
            comp.add(u)
            nbrs = prc.ADJ4[u] & emp & ~vis
            while nbrs:
                nb = nbrs & -nbrs
                v = nb.bit_length() - 1
                nbrs ^= nb
                vis |= nb
                q.append(v)
        if len(comp) > len(best):
            best = comp
    return best


def all_4conn_empty_components(occ: int) -> list[set[int]]:
    emp = ((1 << 64) - 1) & ~occ
    comps = []
    vis = 0
    tmp = emp
    while tmp:
        bb = tmp & -tmp
        s0 = bb.bit_length() - 1
        tmp ^= bb
        if (vis >> s0) & 1:
            continue
        comp = set()
        q = deque([s0])
        vis |= 1 << s0
        while q:
            u = q.popleft()
            comp.add(u)
            nbrs = prc.ADJ4[u] & emp & ~vis
            while nbrs:
                nb = nbrs & -nbrs
                v = nb.bit_length() - 1
                nbrs ^= nb
                vis |= nb
                q.append(v)
        comps.append(comp)
    return comps


def expand_sanctuary(eng: Design1BEngine) -> None:
    r"""
    Stage 2.1: Clear OUTER_ORDER[51..61] \ {sw, sb} into a >=14-square 4-connected empty sea
    while keeping wiggles alive on both sides.
    """
    target_sanctuary = set(prc.OUTER_ORDER[51:62]) - {eng.sw, eng.sb}
    center_zone = set(prc.OUTER_ORDER[42:64]) - {eng.sw, eng.sb}
    rim_bonus = {sq: (64 - idx) for idx, sq in enumerate(prc.OUTER_ORDER)}

    def score_board(pieces: dict[int, tuple[bool, int]]) -> tuple:
        occ = eng.king_mask
        for sq in pieces:
            occ |= 1 << sq
        comps = all_4conn_empty_components(occ)
        best_c = max(comps, key=lambda s: (len(s & target_sanctuary), len(s))) if comps else set()
        sanc_emp = len(best_c & target_sanctuary)
        occ_sanc = sum(1 for s in target_sanctuary if (occ >> s) & 1)
        occ_ctr = sum(1 for s in center_zone if (occ >> s) & 1)
        rim_sum = sum(rim_bonus[sq] for sq in pieces)
        return (-occ_sanc, sanc_emp, len(best_c), -occ_ctr, rim_sum)

    for _ in range(300):
        occ = eng.occ_mask()
        comps = all_4conn_empty_components(occ)
        best_c = max(comps, key=lambda s: (len(s & target_sanctuary), len(s))) if comps else set()
        if all(((occ >> s) & 1) == 0 for s in target_sanctuary) and target_sanctuary <= best_c and len(best_c) >= 14:
            return

        cur_sc = score_board(eng.pieces)
        best_mv = None
        best_next_sc = cur_sc

        # Evaluate all 1-step Design 1B moves realizable by exec_macro
        for c in (True, False):
            for u, v in eng.legal_1step_moves(eng.pieces, c, occ):
                if eng.stm != c:
                    pt = eng.pieces[u][1]
                    forb = (1 << v) | (BETWEEN_MASK[u][v] if pt != 4 else 0)
                    if eng.find_wiggle(eng.pieces, not c, occ, u, v, forb) is None:
                        continue
                np = dict(eng.pieces)
                np[v] = np.pop(u)
                nocc = (occ ^ (1 << u)) | (1 << v)
                if eng.count_wiggles(np, True, nocc) < 1 or eng.count_wiggles(np, False, nocc) < 1:
                    continue
                sc = score_board(np)
                if sc > best_next_sc:
                    best_next_sc = sc
                    best_mv = (u, v)

        if best_mv is not None:
            ok = eng.exec_macro(best_mv[0], best_mv[1])
            assert ok
            continue

        # Bounded Best-First / Beam Search (depth <= 10) to unblock sanctuary
        def sim_exec(pieces_in, stm_in, u, v):
            c, pt = pieces_in[u]
            occ_i = eng.king_mask
            for sq in pieces_in:
                occ_i |= 1 << sq
            if stm_in == c:
                np = dict(pieces_in)
                np[v] = np.pop(u)
                return np, not stm_in, [(u, v)]
            forb = (1 << v) | (BETWEEN_MASK[u][v] if pt != 4 else 0)
            wig = eng.find_wiggle(pieces_in, not c, occ_i, u, v, forb)
            if wig is None:
                return None
            b, bp = wig
            np = dict(pieces_in)
            np[v] = np.pop(u)
            return np, not c, [(b, bp), (u, v), (bp, b)]

        start_key = tuple(sorted(eng.pieces.items()))
        vis = {(start_key, eng.stm)}
        beam = [(cur_sc, 0, eng.pieces, eng.stm, [])]
        found_seq = None
        for depth in range(1, 11):
            nxt_beam = []
            for _, _, pcs, st, path in beam:
                occ_i = eng.king_mask
                for sq in pcs:
                    occ_i |= 1 << sq
                for c in (True, False):
                    for u, v in eng.legal_1step_moves(pcs, c, occ_i):
                        res = sim_exec(pcs, st, u, v)
                        if res is None:
                            continue
                        np, nst, _ = res
                        nocc = (occ_i ^ (1 << u)) | (1 << v)
                        if eng.count_wiggles(np, True, nocc) < 1 or eng.count_wiggles(np, False, nocc) < 1:
                            continue
                        k = (tuple(sorted(np.items())), nst)
                        if k in vis:
                            continue
                        vis.add(k)
                        sc = score_board(np)
                        npath = path + [(u, v)]
                        if sc > cur_sc:
                            found_seq = npath
                            break
                        nxt_beam.append((sc, depth, np, nst, npath))
                    if found_seq is not None:
                        break
                if found_seq is not None:
                    break
            if found_seq is not None:
                break
            if not nxt_beam:
                break
            nxt_beam.sort(key=lambda x: x[0], reverse=True)
            beam = nxt_beam[:80]

        if found_seq is None:
            # Fallback: allow any move that clears sanctuary even if rim_sum drops slightly
            raise RuntimeError("expand_sanctuary beam search stalled")
        for u, v in found_seq:
            ok = eng.exec_macro(u, v)
            assert ok


def _bfs_path_unblocked(eng: Design1BEngine, c: bool, pt: int, src: int, dst_set: set[int], occ: int, locked: set[int]):
    """Shortest path in A_c(pt) \\ (occ | locked) with empty rays."""
    q = deque([(src, [src])])
    vis = {src}
    while q:
        u, path = q.popleft()
        for v in eng.min_adj[(c, pt)][u]:
            if v in vis or (v in locked) or ((occ >> v) & 1):
                continue
            if pt != 4 and (BETWEEN_MASK[u][v] & occ):
                continue
            npath = path + [v]
            if v in dst_set:
                return npath
            vis.add(v)
            q.append((v, npath))
    return None


def _bfs_path_ignoring_unplaced(eng: Design1BEngine, c: bool, pt: int, src: int, dst_set: set[int], locked: set[int]):
    """Shortest path in A_c(pt) \\ locked ignoring unplaced pieces (only blocked by locked + kings)."""
    blk = eng.king_mask
    for sq in locked:
        blk |= 1 << sq
    q = deque([(src, [src])])
    vis = {src}
    while q:
        u, path = q.popleft()
        for v in eng.min_adj[(c, pt)][u]:
            if v in vis or (v in locked):
                continue
            if pt != 4 and (BETWEEN_MASK[u][v] & blk):
                continue
            npath = path + [v]
            if v in dst_set:
                return npath
            vis.add(v)
            q.append((v, npath))
    return None


def _vacate_square_bfs(
    eng: Design1BEngine,
    sq_to_free: int,
    locked: set[int],
    prefer_avoid: set[int],
    forbid_dst: set[int] | None = None,
    end_empty: set[int] | None = None,
    max_exp: int = 3500,
) -> bool:
    """
    Free `sq_to_free` (occupied by an unlocked piece) without moving `locked` pieces,
    using Best-First Search over unlocked Design 1B moves if direct unblocked move fails.
    """
    if sq_to_free not in eng.pieces:
        return True
    assert sq_to_free not in locked
    c, pt = eng.pieces[sq_to_free]
    occ = eng.occ_mask()
    forb = (forbid_dst or set()) - {sq_to_free}
    forb_empty = {s for s in forb if s not in eng.pieces}
    must_empty = forb_empty | ((end_empty or set()) - locked) | {sq_to_free}
    all_emp = {s for s in range(64) if not ((occ >> s) & 1) and s not in locked and s not in forb}
    # Prefer empty squares NOT in prefer_avoid and near center/sanctuary
    good_emp = all_emp - prefer_avoid
    if not (must_empty - forb_empty - {sq_to_free}):
        for cand_set in (good_emp, all_emp):
            if not cand_set:
                continue
            p = _bfs_path_unblocked(eng, c, pt, sq_to_free, cand_set, occ, locked)
            if p is not None:
                # Check wiggles remain alive? Try executing; if wiggle safe, commit!
                if eng.exec_path(p):
                    return True

    # Best-First Search keeping `locked` fixed until `sq_to_free` becomes empty
    # Heuristic: minimize min_blockers on path from sq_to_free to empty square outside prefer_avoid
    path_plan = _bfs_path_ignoring_unplaced(eng, c, pt, sq_to_free, good_emp or all_emp, locked)
    if path_plan is None:
        path_plan = _bfs_path_ignoring_unplaced(eng, c, pt, sq_to_free, all_emp, locked)
    watch_sqs = set(path_plan) if path_plan else {sq_to_free}
    if path_plan:
        for i in range(len(path_plan) - 1):
            if pt != 4:
                m = BETWEEN_MASK[path_plan[i]][path_plan[i + 1]]
                while m:
                    bb = m & -m
                    watch_sqs.add(bb.bit_length() - 1)
                    m ^= bb

    def h_score(pieces):
        forb_cnt = sum(1 for s in forb_empty if s in pieces)
        end_cnt = sum(1 for s in must_empty if s in pieces and s != sq_to_free)
        if sq_to_free not in pieces:
            return 12 * forb_cnt + 4 * end_cnt
        blk_cnt = sum(1 for s in watch_sqs if s in pieces and s != sq_to_free)
        pref_cnt = sum(1 for s in prefer_avoid if s in pieces)
        return 12 * forb_cnt + 4 * end_cnt + 2 * blk_cnt + pref_cnt

    h0 = 0
    for sq_i, (pc_i, ppt_i) in eng.pieces.items():
        h0 ^= ZOB[sq_i][1 if pc_i else 0][ppt_i]
    vis = {(h0, occ, eng.stm)}
    pq = []
    counter = 0
    heapq.heappush(pq, (2 * h_score(eng.pieces), 0, counter, eng.pieces, eng.stm, h0, []))
    expansions = 0
    while pq and expansions < max_exp:
        _, g, _, pcs, st, cur_h, mv_seq = heapq.heappop(pq)
        expansions += 1
        occ_i = eng.king_mask
        for sq in pcs:
            occ_i |= 1 << sq
        for mc in (True, False):
            mc_idx = 1 if mc else 0
            for u, v in eng.legal_1step_moves(pcs, mc, occ_i, locked):
                mpt = pcs[u][1]
                nh = cur_h ^ ZOB[u][mc_idx][mpt] ^ ZOB[v][mc_idx][mpt]
                nst = not mc
                nocc = (occ_i ^ (1 << u)) | (1 << v)
                k = (nh, nocc, nst)
                if k in vis:
                    continue
                if st != mc:
                    forb = (1 << v) | (BETWEEN_MASK[u][v] if mpt != 4 else 0)
                    wig = eng.find_wiggle(pcs, not mc, occ_i, u, v, forb)
                    if wig is None:
                        continue
                np = dict(pcs)
                np[v] = np.pop(u)
                if eng.count_wiggles(np, True, nocc) < 1 or eng.count_wiggles(np, False, nocc) < 1:
                    continue
                if all(s not in np for s in must_empty):
                    for mu, mv in mv_seq + [(u, v)]:
                        ok = eng.exec_macro(mu, mv)
                        assert ok
                    return True
                vis.add(k)
                sc = h_score(np)
                ng = g + 1
                counter += 1
                heapq.heappush(pq, (ng + 2 * sc, ng, counter, np, nst, nh, mv_seq + [(u, v)]))
    return False


def _route_piece_to_slot(eng: Design1BEngine, target_c: bool, target_pt: int, th: int, locked: set[int]) -> bool:
    """
    With `th` empty and `locked` fixed, route an unlocked piece of `(target_c, target_pt)` onto `th`.
    """
    assert th not in eng.pieces
    occ = eng.occ_mask()
    cands = [u for u, (c, pt) in eng.pieces.items() if c == target_c and pt == target_pt and u not in locked]
    assert cands, f"No unplaced {(target_c, target_pt)} left for {th}"

    for _attempt in range(6):
        if th in eng.pieces:
            if not _vacate_square_bfs(eng, th, locked, set()):
                break
        occ = eng.occ_mask()
        cands = [u for u, (c, pt) in eng.pieces.items() if c == target_c and pt == target_pt and u not in locked]
        assert cands, f"No unplaced {(target_c, target_pt)} left for {th}"

        # 1) Try direct unblocked path from any candidate
        best_p = None
        for u in cands:
            p = _bfs_path_unblocked(eng, target_c, target_pt, u, {th}, occ, locked)
            if p is not None and (best_p is None or len(p) < len(best_p)):
                best_p = p
        if best_p is not None:
            if eng.exec_path(best_p):
                return True

        # 2) Pick candidate with shortest path ignoring unplaced pieces, and clear blockers step-by-step
        cands = [u for u, (c, pt) in eng.pieces.items() if c == target_c and pt == target_pt and u not in locked]
        best_ign = None
        for u in cands:
            p = _bfs_path_ignoring_unplaced(eng, target_c, target_pt, u, {th}, locked)
            if p is not None and (best_ign is None or len(p) < len(best_ign)):
                best_ign = p
        assert best_ign is not None, f"build_hub connectivity broken for {(target_c, target_pt)} -> {th}"

        path_sqs = set(best_ign)
        if target_pt != 4:
            for k in range(len(best_ign) - 1):
                m = BETWEEN_MASK[best_ign[k]][best_ign[k + 1]]
                while m:
                    bb = m & -m
                    path_sqs.add(bb.bit_length() - 1)
                    m ^= bb

        u_cur = best_ign[0]
        moved_any = False
        replan = False
        for step_idx in range(len(best_ign) - 1):
            nxt = best_ign[step_idx + 1]
            blockers = []
            if target_pt != 4:
                m = BETWEEN_MASK[u_cur][nxt]
                while m:
                    bb = m & -m
                    s = bb.bit_length() - 1
                    m ^= bb
                    if s in eng.pieces:
                        blockers.append(s)
            if nxt in eng.pieces:
                blockers.append(nxt)
            step_sqs = {u_cur, nxt}
            if target_pt != 4:
                m_st = BETWEEN_MASK[u_cur][nxt]
                while m_st:
                    bb_st = m_st & -m_st
                    step_sqs.add(bb_st.bit_length() - 1)
                    m_st ^= bb_st
            avoid = locked | path_sqs
            end1 = path_sqs - {u_cur}
            end2 = (step_sqs - {u_cur}) | {th}
            for bsq in blockers:
                if bsq in eng.pieces:
                    if not _vacate_square_bfs(eng, bsq, locked | {u_cur}, avoid, {th}, end_empty=end1, max_exp=1800):
                        if end2 != (end1 | {th}):
                            _vacate_square_bfs(
                                eng,
                                bsq,
                                locked | {u_cur},
                                locked | step_sqs | {th},
                                {th},
                                end_empty=end2,
                                max_exp=1800,
                            )
                        if bsq in eng.pieces or any(s in eng.pieces for s in (step_sqs - {u_cur})):
                            if _vacate_square_bfs(eng, bsq, locked, avoid | {th}, {th}, end_empty=path_sqs, max_exp=3500):
                                moved_any = True
                                replan = True
                            break
            if replan:
                break
            occ_now = eng.occ_mask()
            if eng.can_move_raw(eng.pieces, u_cur, nxt, occ_now) and eng.exec_macro(u_cur, nxt):
                u_cur = nxt
                moved_any = True
            else:
                break

        if eng.pieces.get(th) == (target_c, target_pt):
            return True
        if not moved_any:
            break

    if th in eng.pieces:
        if not _vacate_square_bfs(eng, th, locked, set()):
            return False

    # 3) General Best-First Search (keeping `locked` fixed) to land `(target_c, target_pt)` on `th`
    # Precompute BFS distance to `th` in A_{target_c}(target_pt) \ locked
    blk = eng.king_mask
    for sq in locked:
        blk |= 1 << sq
    dist_map = {th: 0}
    dq = deque([th])
    while dq:
        x = dq.popleft()
        for y in eng.min_adj[(target_c, target_pt)][x]:
            if y in dist_map or y in locked:
                continue
            if target_pt != 4 and (BETWEEN_MASK[y][x] & blk):
                continue
            dist_map[y] = dist_map[x] + 1
            dq.append(y)

    def min_dist(pcs):
        best = 99
        for sq, (pc, ppt) in pcs.items():
            if pc == target_c and ppt == target_pt and sq not in locked:
                d = dist_map.get(sq, 99)
                if d < best:
                    best = d
        return best

    h0 = 0
    occ0 = eng.occ_mask()
    for sq_i, (pc_i, ppt_i) in eng.pieces.items():
        h0 ^= ZOB[sq_i][1 if pc_i else 0][ppt_i]
    vis = {(h0, occ0, eng.stm)}
    pq = []
    cnt = 0
    heapq.heappush(pq, (3 * min_dist(eng.pieces), 0, cnt, eng.pieces, eng.stm, h0, []))
    expansions = 0
    while pq and expansions < 6000:
        _, g, _, pcs, st, cur_h, mv_seq = heapq.heappop(pq)
        expansions += 1
        occ_i = eng.king_mask
        for sq in pcs:
            occ_i |= 1 << sq
        for mc in (True, False):
            mc_idx = 1 if mc else 0
            for u, v in eng.legal_1step_moves(pcs, mc, occ_i, locked):
                mpt = pcs[u][1]
                nh = cur_h ^ ZOB[u][mc_idx][mpt] ^ ZOB[v][mc_idx][mpt]
                nst = not mc
                nocc = (occ_i ^ (1 << u)) | (1 << v)
                k = (nh, nocc, nst)
                if k in vis:
                    continue
                if st != mc:
                    forb = (1 << v) | (BETWEEN_MASK[u][v] if mpt != 4 else 0)
                    if eng.find_wiggle(pcs, not mc, occ_i, u, v, forb) is None:
                        continue
                np = dict(pcs)
                np[v] = np.pop(u)
                if eng.count_wiggles(np, True, nocc) < 1 or eng.count_wiggles(np, False, nocc) < 1:
                    continue
                if np.get(th) == (target_c, target_pt):
                    for mu, mv in mv_seq + [(u, v)]:
                        ok = eng.exec_macro(mu, mv)
                        assert ok
                    return True
                vis.add(k)
                cnt += 1
                ng = g + 1
                heapq.heappush(pq, (ng + 3 * min_dist(np), ng, cnt, np, nst, nh, mv_seq + [(u, v)]))
    raise RuntimeError(f"Failed to route {(target_c, target_pt)} to slot {th}")


def assemble_hub(eng: Design1BEngine, hub: list[tuple[bool, int, int]]) -> None:
    """Route all pieces in `eng` into `hub` in exact `build_hub` order."""
    locked = set()
    for tc, tpt, th in hub:
        if eng.pieces.get(th) == (tc, tpt):
            locked.add(th)
            continue
        if th in eng.pieces:
            ok = _vacate_square_bfs(eng, th, locked, set())
            if not ok:
                raise RuntimeError(f"Failed to vacate slot {th}")
        ok = _route_piece_to_slot(eng, tc, tpt, th, locked)
        if not ok:
            raise RuntimeError(f"Failed to route {(tc, tpt)} to {th}")
        locked.add(th)


def solve_phase2_disassembly(sw: int, sb: int, pieces: dict[int, tuple[bool, int]], stm_target: bool):
    """
    Disassembles `(pieces, stm_start = not stm_target)` -> `(H(sigma), stm_dis)`,
    returning `(forward_moves_uci, stm_H_needed)` where `stm_H_needed = not stm_dis`
    and executing `forward_moves_uci` from `(H(sigma), stm_H_needed)` produces `(pieces, stm_target)`.
    """
    cnts = counts_from_pieces(pieces)
    hub = prc.build_hub(sw, sb, cnts)
    assert hub is not None, f"build_hub failed on ({sw}, {sb})"
    if not pieces:
        return [], stm_target

    eng = Design1BEngine(sw, sb, pieces, not stm_target)
    expand_sanctuary(eng)
    assemble_hub(eng, hub)

    # Verify exact match with hub
    hub_dict = {sq: (c, pt) for c, pt, sq in hub}
    assert eng.pieces == hub_dict, "Disassembly did not reach exact H(sigma)"

    stm_H = not eng.stm
    fwd_moves = [move_uci(v, u) for (u, v) in reversed(eng.moves)]
    return fwd_moves, stm_H


# ============================================================================
# Phase 1: Deterministic S_0 -> H(sigma, stm_H)
# ============================================================================
def plan_pawn_schedule(e_w: list[int], e_b: list[int], d_w: list[int], d_b: list[int]):
    """
    Returns an explicit collision-free pawn execution plan:
    - `steps`: ordered list of operations:
        ('pvp', att_c, att_f, vic_f)         # pawn on att_f captures opposing pawn on vic_f
        ('die_piece', c, f)                  # doomed pawn on f is captured by opposing piece
        ('bait', att_c, att_f, tgt_f)        # pawn on att_f captures opposing bait piece on tgt_f
        ('prom', c, src_f, tgt_f, promo_pt)  # pawn originally at src_f (now at tgt_f) promotes on tgt_f
    """
    pw, pb = sum(e_w), sum(e_b)
    kw, kb = 8 - pw, 8 - pb
    dw_tot, db_tot = sum(d_w), sum(d_b)
    c_val = kw + kb + dw_tot + db_tot
    bWL, bWD, bBL, bBD = e_w[2], e_w[3], e_b[2], e_b[3]

    # Helper to assign exact promoted piece types to Light / Dark promotion squares
    def assign_promos(w_files: list[tuple[int, int]], b_files: list[tuple[int, int]]):
        # w_files: list of (src_f, promo_f); b_files: list of (src_f, promo_f)
        # W rank 8: even=BL(2), odd=BD(3); B rank 1: odd=BL(2), even=BD(3)
        w_out = {}
        w_l_slots = [i for i, (_, pf) in enumerate(w_files) if pf % 2 == 0]
        w_d_slots = [i for i, (_, pf) in enumerate(w_files) if pf % 2 == 1]
        assert len(w_l_slots) >= e_w[2] and len(w_d_slots) >= e_w[3]
        for idx in w_l_slots[: e_w[2]]:
            w_out[idx] = 2
        for idx in w_d_slots[: e_w[3]]:
            w_out[idx] = 3
        rem_w = [pt for pt in (0, 1, 4) for _ in range(e_w[pt])]
        rem_slots = [i for i in range(len(w_files)) if i not in w_out]
        assert len(rem_w) == len(rem_slots)
        for idx, pt in zip(rem_slots, rem_w):
            w_out[idx] = pt

        b_out = {}
        b_l_slots = [i for i, (_, pf) in enumerate(b_files) if pf % 2 == 1]
        b_d_slots = [i for i, (_, pf) in enumerate(b_files) if pf % 2 == 0]
        assert len(b_l_slots) >= e_b[2] and len(b_d_slots) >= e_b[3]
        for idx in b_l_slots[: e_b[2]]:
            b_out[idx] = 2
        for idx in b_d_slots[: e_b[3]]:
            b_out[idx] = 3
        rem_b = [pt for pt in (0, 1, 4) for _ in range(e_b[pt])]
        rem_bslots = [i for i in range(len(b_files)) if i not in b_out]
        assert len(rem_b) == len(rem_bslots)
        for idx, pt in zip(rem_bslots, rem_b):
            b_out[idx] = pt
        return [w_out[i] for i in range(len(w_files))], [b_out[i] for i in range(len(b_files))]

    # Case 1: c == 4 (exact 4 x 2x8 file-pair modes)
    if c_val == 4:
        assert dw_tot == 0 and db_tot == 0 and pw + pb == 12
        chosen = None
        for n1 in range(5):
            for n2 in range(5 - n1):
                for n3 in range(5 - n1 - n2):
                    n4 = 4 - n1 - n2 - n3
                    wL = 2 * n2 + n3
                    wD = 2 * n1 + n4
                    bL = n2 + 2 * n3
                    bD = n1 + 2 * n4
                    if wL + wD == pw and bL + bD == pb and wL >= bWL and wD >= bWD and bL >= bBL and bD >= bBD:
                        chosen = (n1, n2, n3, n4)
                        break
                if chosen:
                    break
            if chosen:
                break
        assert chosen is not None, f"No c=4 gadget for e_w={e_w}, e_b={e_b}"
        modes = [1] * chosen[0] + [2] * chosen[1] + [3] * chosen[2] + [4] * chosen[3]
        caps = []
        w_survivors = []
        b_survivors = []
        for pair_idx, mode in enumerate(modes):
            ef, of = 2 * pair_idx, 2 * pair_idx + 1
            if mode == 1:
                caps.append(("pvp", True, ef, of))
                w_survivors.append((ef, of))
                w_survivors.append((of, of))
                b_survivors.append((ef, ef))
            elif mode == 2:
                caps.append(("pvp", True, of, ef))
                w_survivors.append((of, ef))
                w_survivors.append((ef, ef))
                b_survivors.append((of, of))
            elif mode == 3:
                caps.append(("pvp", False, ef, of))
                b_survivors.append((ef, of))
                b_survivors.append((of, of))
                w_survivors.append((ef, ef))
            else:
                caps.append(("pvp", False, of, ef))
                b_survivors.append((of, ef))
                b_survivors.append((ef, ef))
                w_survivors.append((of, of))
        w_pts, b_pts = assign_promos(w_survivors, b_survivors)
        proms = [("prom", True, sf, tf, pt) for (sf, tf), pt in zip(w_survivors, w_pts)] + [
            ("prom", False, sf, tf, pt) for (sf, tf), pt in zip(b_survivors, b_pts)
        ]
        return caps, proms

    # Case 2: c >= 6 (6,7)/(7,6) Parity-3333 with mW==0 or mB==0
    if c_val >= 6 and (pw, pb) in ((6, 7), (7, 6)) and (dw_tot == 0 or db_tot == 0) and (bWL, bWD, bBL, bBD) == (3, 3, 3, 3):
        # 4 verified collision-free overlap schedules with explicit chronological order!
        if (pw, pb) == (6, 7) and dw_tot == 0:
            # mW=0, mB>=3:
            # 1) pvp: W@d x B@c, B@a x W@b, B@f x W@e
            # 2) Clear/promote B@b(b->b), B@a(a->b), B@d(d->d), B@e(e->e), B@f(f->e)
            # 3) W@a->a, W@d->c, W@f->f, W@g x bait@f, W@c x bait@d, W@h x bait@g, then B@g->g, B@h->h!
            w_surv = [(0, 0), (3, 2), (5, 5), (6, 5), (2, 3), (7, 6)]  # L:{a,c,g}=3, D:{d,f,f}=3
            b_surv = [(1, 1), (0, 1), (3, 3), (4, 4), (5, 4), (6, 6), (7, 7)]  # L:{b,b,d}=3, D:{e,e,g,h}=4
            w_pts, b_pts = assign_promos(w_surv, b_surv)
            seq = [
                ("pvp", True, 3, 2),
                ("pvp", False, 0, 1),
                ("pvp", False, 5, 4),
                ("prom", False, 1, 1, b_pts[0]),
                ("prom", False, 0, 1, b_pts[1]),
                ("prom", False, 3, 3, b_pts[2]),
                ("prom", False, 4, 4, b_pts[3]),
                ("prom", False, 5, 4, b_pts[4]),
                ("prom", True, 0, 0, w_pts[0]),
                ("prom", True, 3, 2, w_pts[1]),
                ("prom", True, 5, 5, w_pts[2]),
                ("bait", True, 6, 5),
                ("prom", True, 6, 5, w_pts[3]),
                ("bait", True, 2, 3),
                ("prom", True, 2, 3, w_pts[4]),
                ("prom", False, 6, 6, b_pts[5]),
                ("bait", True, 7, 6),
                ("prom", True, 7, 6, w_pts[5]),
                ("prom", False, 7, 7, b_pts[6]),
            ]
            return seq, []
        if (pw, pb) == (7, 6) and db_tot == 0:
            # Exact 180-deg (r -> 7-r, f -> 7-f) rotation of (6,7,0,3)
            b_surv = [(7, 7), (4, 5), (2, 2), (1, 2), (5, 4), (0, 1)]
            w_surv = [(6, 6), (7, 6), (4, 4), (3, 3), (2, 3), (1, 1), (0, 0)]
            w_pts, b_pts = assign_promos(w_surv, b_surv)
            seq = [
                ("pvp", False, 4, 5),
                ("pvp", True, 7, 6),
                ("pvp", True, 2, 3),
                ("prom", True, 6, 6, w_pts[0]),
                ("prom", True, 7, 6, w_pts[1]),
                ("prom", True, 4, 4, w_pts[2]),
                ("prom", True, 3, 3, w_pts[3]),
                ("prom", True, 2, 3, w_pts[4]),
                ("prom", False, 7, 7, b_pts[0]),
                ("prom", False, 4, 5, b_pts[1]),
                ("prom", False, 2, 2, b_pts[2]),
                ("bait", False, 1, 2),
                ("prom", False, 1, 2, b_pts[3]),
                ("bait", False, 5, 4),
                ("prom", False, 5, 4, b_pts[4]),
                ("prom", True, 1, 1, w_pts[5]),
                ("bait", False, 0, 1),
                ("prom", False, 0, 1, b_pts[5]),
                ("prom", True, 0, 0, w_pts[6]),
            ]
            return seq, []
        if (pw, pb) == (7, 6) and dw_tot == 0:
            # mW=0, mB>=3: pvp B@b x W@a, W@d x B@c, W@f x B@e; W baits g->f, h->g, (f->e)->d
            w_surv = [(1, 1), (2, 2), (3, 2), (4, 4), (5, 3), (6, 5), (7, 6)]  # L:{c,c,e,g}=4, D:{b,d,f}=3
            b_surv = [(0, 0), (1, 0), (3, 3), (5, 5), (6, 6), (7, 7)]          # L:{d,f,h}=3, D:{a,a,g}=3
            w_pts, b_pts = assign_promos(w_surv, b_surv)
            seq = [
                ("pvp", False, 1, 0),
                ("pvp", True, 3, 2),
                ("pvp", True, 5, 4),
                ("prom", False, 0, 0, b_pts[0]),
                ("prom", False, 1, 0, b_pts[1]),
                ("prom", False, 3, 3, b_pts[2]),
                ("prom", False, 5, 5, b_pts[3]),
                ("bait", True, 6, 5),
                ("prom", False, 6, 6, b_pts[4]),
                ("bait", True, 7, 6),
                ("prom", False, 7, 7, b_pts[5]),
                ("prom", True, 1, 1, w_pts[0]),
                ("prom", True, 2, 2, w_pts[1]),
                ("prom", True, 3, 2, w_pts[2]),
                ("prom", True, 4, 4, w_pts[3]),
                ("bait", True, 5, 3),
                ("prom", True, 5, 3, w_pts[4]),
                ("prom", True, 6, 5, w_pts[5]),
                ("prom", True, 7, 6, w_pts[6]),
            ]
            return seq, []
        if (pw, pb) == (6, 7) and db_tot == 0:
            # Exact 180-deg (r -> 7-r, f -> 7-f) rotation of (7,6) with dw_tot == 0
            b_surv = [(6, 6), (5, 5), (4, 5), (3, 3), (2, 4), (1, 2), (0, 1)]  # L:{f,f,d,b}=4, D:{g,e,c}=3
            w_surv = [(7, 7), (6, 7), (4, 4), (2, 2), (1, 1), (0, 0)]          # L:{e,c,a}=3, D:{h,h,b}=3
            w_pts, b_pts = assign_promos(w_surv, b_surv)
            seq = [
                ("pvp", True, 6, 7),
                ("pvp", False, 4, 5),
                ("pvp", False, 2, 3),
                ("prom", True, 7, 7, w_pts[0]),
                ("prom", True, 6, 7, w_pts[1]),
                ("prom", True, 4, 4, w_pts[2]),
                ("prom", True, 2, 2, w_pts[3]),
                ("bait", False, 1, 2),
                ("prom", True, 1, 1, w_pts[4]),
                ("bait", False, 0, 1),
                ("prom", True, 0, 0, w_pts[5]),
                ("prom", False, 6, 6, b_pts[0]),
                ("prom", False, 5, 5, b_pts[1]),
                ("prom", False, 4, 5, b_pts[2]),
                ("prom", False, 3, 3, b_pts[3]),
                ("bait", False, 2, 4),
                ("prom", False, 2, 4, b_pts[4]),
                ("prom", False, 1, 2, b_pts[5]),
                ("prom", False, 0, 1, b_pts[6]),
            ]
            return seq, []

    # Fast path when no bishop parity constraint and pw + pb <= 8: zero pawn-vs-pawn/bait needed!
    if bWL == 0 and bWD == 0 and bBL == 0 and bBD == 0 and pw + pb <= 8:
        die_ops = []
        prom_ops = []
        for f in range(8):
            if f < pw:
                die_ops.append(("die_piece", False, f))
                rem = [pt for pt in (0, 1, 4) for _ in range(e_w[pt])]
                prom_ops.append(("prom", True, f, f, rem[f]))
            elif f < pw + pb:
                die_ops.append(("die_piece", True, f))
                rem = [pt for pt in (0, 1, 4) for _ in range(e_b[pt])]
                prom_ops.append(("prom", False, f, f, rem[f - pw]))
            else:
                die_ops.append(("die_piece", True, f))
                die_ops.append(("die_piece", False, f))
        return die_ops, prom_ops

    # Case 3: General 8-file 0/1-step DP (try minimal bait budget first, capping L/D at exact requirements!)
    file_acts = None
    for m_budget in range(min(dw_tot + db_tot, 6) + 1):
        mw_cap = min(dw_tot, m_budget)
        mb_cap = min(db_tot, m_budget)
        dp = {("N", 0, 0, 0, 0): {(0, 0, 0, 0, 0, 0, 0, 0): None}}
        hist = []
        for f in range(8):
            ndp = {}
            is_even = (f % 2 == 0)
            for (pf, pwb, pbb, wa_prev, ba_prev), vals in dp.items():
                for cur_f in ("W", "B", "N"):
                    if wa_prev and cur_f != "W":
                        continue
                    if ba_prev and cur_f != "B":
                        continue
                    for actW in ("die", "stay", "L", "R"):
                        if actW == "stay" and cur_f != "W":
                            continue
                        if actW == "L" and (f == 0 or pf != "W"):
                            continue
                        if actW == "R" and f == 7:
                            continue
                        for actB in ("die", "stay", "L", "R"):
                            if actB == "stay" and cur_f != "B":
                                continue
                            if actB == "L" and (f == 0 or pf != "B"):
                                continue
                            if actB == "R" and f == 7:
                                continue
                            dmB = (1 if (actW == "L" and pwb == 0) else 0) + (1 if (wa_prev and actB != "die") else 0)
                            dmW = (1 if (actB == "L" and pbb == 0) else 0) + (1 if (ba_prev and actW != "die") else 0)
                            free_wb = 1 if (actB == "die" and not wa_prev) else 0
                            free_bb = 1 if (actW == "die" and not ba_prev) else 0
                            dkW = 1 if actW == "die" else 0
                            dkB = 1 if actB == "die" else 0
                            dwL = 1 if ((actW == "stay" and is_even) or (actW in ("L", "R") and not is_even)) else 0
                            dwD = (1 if actW != "die" else 0) - dwL
                            dbL = 1 if ((actB == "stay" and not is_even) or (actB in ("L", "R") and is_even)) else 0
                            dbD = (1 if actB != "die" else 0) - dbL
                            nkey = (cur_f, free_wb, free_bb, 1 if actW == "R" else 0, 1 if actB == "R" else 0)
                            nd = ndp.setdefault(nkey, {})
                            for st_tuple in vals:
                                kw0, kb0, mw0, mb0, wl0, wd0, bl0, bd0 = st_tuple
                                nkw, nkb, nmw, nmb = kw0 + dkW, kb0 + dkB, mw0 + dmW, mb0 + dmB
                                if nkw <= kw and nkb <= kb and nmw <= mw_cap and nmb <= mb_cap and nmw + nmb <= m_budget:
                                    nst = (
                                        nkw, nkb, nmw, nmb,
                                        min(bWL, wl0 + dwL), min(bWD, wd0 + dwD),
                                        min(bBL, bl0 + dbL), min(bBD, bd0 + dbD),
                                    )
                                    if nst not in nd:
                                        nd[nst] = ((pf, pwb, pbb, wa_prev, ba_prev), st_tuple, (cur_f, actW, actB))
            hist.append(ndp)
            dp = ndp

        goal = None
        for key, vals in dp.items():
            if key[3] or key[4]:
                continue
            for st_tuple in vals:
                kw0, kb0, _, _, wl, wd, bl, bd = st_tuple
                if kw0 == kw and kb0 == kb and wl >= bWL and wd >= bWD and bl >= bBL and bd >= bBD:
                    goal = (key, st_tuple)
                    break
            if goal:
                break
        if goal is not None:
            file_acts = [None] * 8
            cur_k, cur_st = goal
            for f in range(7, -1, -1):
                prev_k, prev_st, act = hist[f][cur_k][cur_st]
                file_acts[f] = act
                cur_k, cur_st = prev_k, prev_st
            break
    assert file_acts is not None, f"8-file DP found no solution for e_w={e_w}, e_b={e_b}, d_w={d_w}, d_b={d_b}"

    # Convert file_acts[0..7] into collision-free ordered operations!
    # Notice: each file f has (cur_f, actW, actB).
    # What captures occur?
    # - For f where wa_prev (actW=='R' on f-1):
    #   if actB == 'die': ('pvp', True, f-1, f)
    #   else: ('bait', True, f-1, f)
    # - For f where actW == 'L':
    #   if file_acts[f-1][2] == 'die' and not (f >= 2 and file_acts[f-2][1] == 'R'):
    #       ('pvp', True, f, f-1)
    #   else:
    #       ('bait', True, f, f-1)
    # - Symmetrically for B!
    # - Any 'die' pawn NOT claimed by an opposing 'pvp' gets ('die_piece', c, f).
    # Watch out for crossing (actB[f] == 'R' and actW[f+1] == 'L') or (actW[f] == 'R' and actB[f+1] == 'L'),
    # OR staying on f while another pawn captures onto f (Wait: if actW[f]=='stay', cur_f=='W', so actB[f]!='stay';
    # if actB[f]=='R' and actW[f+1]=='L': B@f leaves f FIRST to take W_bait@(f+1), then W@f promotes, then W@(f+1) takes B_bait@f!).
    claimed_die_w = set()
    claimed_die_b = set()
    pvp_ops = []
    bait_ops = []
    w_surv = []
    b_surv = []
    for f in range(8):
        cur_f, aw_f, ab_f = file_acts[f]
        if aw_f == "L":
            prev_ab = file_acts[f - 1][2]
            prev_wa = (f >= 2 and file_acts[f - 2][1] == "R")
            if prev_ab == "die" and not prev_wa and (f - 1) not in claimed_die_b:
                claimed_die_b.add(f - 1)
                pvp_ops.append(("pvp", True, f, f - 1))
            else:
                bait_ops.append(("bait", True, f, f - 1))
            w_surv.append((f, f - 1))
        elif aw_f == "R":
            nxt_ab = file_acts[f + 1][2]
            if nxt_ab == "die" and (f + 1) not in claimed_die_b:
                claimed_die_b.add(f + 1)
                pvp_ops.append(("pvp", True, f, f + 1))
            else:
                bait_ops.append(("bait", True, f, f + 1))
            w_surv.append((f, f + 1))
        elif aw_f == "stay":
            w_surv.append((f, f))

        if ab_f == "L":
            prev_aw = file_acts[f - 1][1]
            prev_ba = (f >= 2 and file_acts[f - 2][2] == "R")
            if prev_aw == "die" and not prev_ba and (f - 1) not in claimed_die_w:
                claimed_die_w.add(f - 1)
                pvp_ops.append(("pvp", False, f, f - 1))
            else:
                bait_ops.append(("bait", False, f, f - 1))
            b_surv.append((f, f - 1))
        elif ab_f == "R":
            nxt_aw = file_acts[f + 1][1]
            if nxt_aw == "die" and (f + 1) not in claimed_die_w:
                claimed_die_w.add(f + 1)
                pvp_ops.append(("pvp", False, f, f + 1))
            else:
                bait_ops.append(("bait", False, f, f + 1))
            b_surv.append((f, f + 1))
        elif ab_f == "stay":
            b_surv.append((f, f))

    die_piece_ops = []
    for f in range(8):
        _, aw_f, ab_f = file_acts[f]
        if aw_f == "die" and f not in claimed_die_w:
            die_piece_ops.append(("die_piece", True, f))
        if ab_f == "die" and f not in claimed_die_b:
            die_piece_ops.append(("die_piece", False, f))

    w_pts, b_pts = assign_promos(w_surv, b_surv)
    prom_ops = [("prom", True, sf, tf, pt) for (sf, tf), pt in zip(w_surv, w_pts)] + [
        ("prom", False, sf, tf, pt) for (sf, tf), pt in zip(b_surv, b_pts)
    ]
    return pvp_ops + die_piece_ops + bait_ops, prom_ops


def solve_phase1(sw_tgt: int, sb_tgt: int, counts_by_cpt: dict[tuple[bool, int], int], target_stm_H: bool) -> list[str]:
    """
    Constructs a completely legal sequence of UCI moves from `chess.Board()` (`S_0`)
    to `(H(sigma), target_stm_H, '-', '-')`.
    """
    hub = prc.build_hub(sw_tgt, sb_tgt, counts_by_cpt)
    assert hub is not None, f"build_hub failed on ({sw_tgt}, {sb_tgt})"

    w_tgt = [counts_by_cpt[(True, pt)] for pt in range(5)]
    b_tgt = [counts_by_cpt[(False, pt)] for pt in range(5)]
    d_w = [max(0, ORIG[pt] - w_tgt[pt]) for pt in range(5)]
    d_b = [max(0, ORIG[pt] - b_tgt[pt]) for pt in range(5)]
    e_w = [max(0, w_tgt[pt] - ORIG[pt]) for pt in range(5)]
    e_b = [max(0, b_tgt[pt] - ORIG[pt]) for pt in range(5)]

    board = chess.Board()
    moves: list[str] = []

    def push_mv(mv: chess.Move):
        assert mv in board.legal_moves, f"Illegal Phase 1 move {mv.uci()} on {board.fen()}"
        board.push(mv)
        moves.append(mv.uci())

    def pass_turn_safely(
        need_color: bool,
        forbidden_sqs: set[int] | None = None,
        avoid_attacking: int | None = None,
        forb_king_to: set[int] | None = None,
    ):
        """Make 1 legal non-checking move of `board.turn` if `board.turn != need_color`."""
        if board.turn == need_color:
            return
        forb = forbidden_sqs or set()
        kforb = forb_king_to or set()
        # Prefer moving a non-king piece safely without creating checks or leaving rank 1/8 blocked;
        # fallback to a king step that preserves cheb >= 2.
        wK_sq = board.king(chess.WHITE)
        bK_sq = board.king(chess.BLACK)
        best_mv = None
        for allow_king_from_forb in (False, True):
            for mv in board.legal_moves:
                if mv.to_square in forb or board.is_capture(mv):
                    continue
                p = board.piece_at(mv.from_square)
                if p.piece_type == chess.PAWN:
                    continue
                if mv.from_square in forb:
                    if not allow_king_from_forb or p.piece_type != chess.KING:
                        continue
                if p.piece_type == chess.KING:
                    if mv.to_square in kforb:
                        continue
                    opp_k = bK_sq if board.turn == chess.WHITE else wK_sq
                    if prc.cheb(mv.to_square, opp_k) < 2:
                        continue
                    if avoid_attacking is not None and prc.cheb(mv.to_square, avoid_attacking) < 2:
                        continue
                elif avoid_attacking is not None:
                    mpt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(mv.to_square) else 3)
                    if prc.attacks_pt(mpt, mv.to_square, avoid_attacking):
                        continue
                board.push(mv)
                chk = board.is_check()
                board.pop()
                if chk:
                    continue
                if p.piece_type != chess.KING:
                    best_mv = mv
                    break
                if best_mv is None:
                    best_mv = mv
            if best_mv is not None:
                break
        assert best_mv is not None, f"No safe parity pass move on {board.fen()}"
        push_mv(best_mv)

    def ensure_piece_route(src: int, dst: int, avoid_sqs: set[int] | None = None, keep_fixed: set[int] | None = None) -> bool:
        """
        Route piece at `src` to `dst` using legal non-checking chess moves (never moving pawns),
        avoiding `avoid_sqs` as destinations when possible.
        """
        if src == dst:
            return True
        p = board.piece_at(src)
        assert p is not None and p.piece_type != chess.PAWN
        c = p.color
        pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(src) else 3) if p.piece_type != chess.KING else -1
        forb = avoid_sqs or set()
        # BFS over empty squares using legal-move geometry (avoiding checking enemy king)
        opp_k = board.king(not c)
        own_k = board.king(c)
        occ_all = board.occupied
        # Build allowed squares for this piece
        allowed = set()
        for sq in range(64):
            if sq != dst and ((occ_all >> sq) & 1):
                continue
            if sq == dst and sq in forb:
                return False
            if pt == -1:
                if prc.cheb(sq, opp_k) >= 2:
                    allowed.add(sq)
            else:
                if pt == 2 and not prc.is_light(sq):
                    continue
                if pt == 3 and prc.is_light(sq):
                    continue
                if (not prc.attacks_pt(pt, sq, opp_k) or (pt != 4 and (BETWEEN_MASK[sq][opp_k] & (occ_all ^ (1 << src))) != 0)) and sq != own_k:
                    allowed.add(sq)
        if dst not in allowed:
            return False
        q = deque([(src, [src])])
        vis = {src}
        found = None
        while q:
            u, path = q.popleft()
            r, f = u >> 3, u & 7
            if pt == -1:
                for dr, df in prc.DIRS_8:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if v in allowed and v not in vis:
                            # Make sure v is not attacked by enemy!
                            if not board.is_attacked_by(not c, v):
                                np = path + [v]
                                if v == dst:
                                    found = np
                                    break
                                vis.add(v)
                                q.append((v, np))
            elif pt == 4:
                for dr, df in prc.KNIGHT_DIRS:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if v in allowed and v not in vis:
                            np = path + [v]
                            if v == dst:
                                found = np
                                break
                            vis.add(v)
                            q.append((v, np))
            else:
                dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
                for dr, df in dirs:
                    nr, nf = r + dr, f + df
                    while 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if v in allowed and v not in vis:
                            np = path + [v]
                            if v == dst:
                                found = np
                                break
                            vis.add(v)
                            q.append((v, np))
                        if (occ_all >> v) & 1:
                            break
                        nr += dr
                        nf += df
                    if found:
                        break
            if found:
                break
        if found is None:
            return False
        # Validate entire move sequence on a scratch copy before committing so failed routes never corrupt state
        sim_b = board.copy(stack=False)
        sim_moves = []
        for i in range(len(found) - 1):
            # Find safe pass move on sim_b if needed
            if sim_b.turn != c:
                forb_i = (keep_fixed or set()) | set(found)
                wk_s, bk_s = sim_b.king(chess.WHITE), sim_b.king(chess.BLACK)
                pmv = None
                for cand_mv in sim_b.legal_moves:
                    if cand_mv.from_square in forb_i or cand_mv.to_square in forb_i or sim_b.is_capture(cand_mv):
                        continue
                    cp = sim_b.piece_at(cand_mv.from_square)
                    if cp.piece_type == chess.PAWN:
                        continue
                    if cp.piece_type == chess.KING:
                        ok_s = bk_s if sim_b.turn == chess.WHITE else wk_s
                        if prc.cheb(cand_mv.to_square, ok_s) < 2:
                            continue
                    sim_b.push(cand_mv)
                    chk = sim_b.is_check()
                    sim_b.pop()
                    if not chk:
                        pmv = cand_mv
                        if cp.piece_type != chess.KING:
                            break
                if pmv is None:
                    return False
                sim_b.push(pmv)
                sim_moves.append(pmv)
            mv = chess.Move(found[i], found[i + 1])
            if mv not in sim_b.legal_moves:
                return False
            sim_b.push(mv)
            if sim_b.is_check():
                return False
            sim_moves.append(mv)
        for mv in sim_moves:
            push_mv(mv)
        return True

    def safe_evacuate_piece(
        sq: int,
        avoid_sqs: set[int],
        depth: int = 0,
        keep_fixed: set[int] | None = None,
        forb_atk: tuple[bool, set[int]] | None = None,
    ):
        """Move non-pawn piece off `sq` to a safe empty square not in `avoid_sqs`."""
        p = board.piece_at(sq)
        if p is None or p.piece_type == chess.PAWN:
            return
        c = p.color
        opp_k = board.king(not c)
        kf = keep_fixed if keep_fixed is not None else set()
        if forb_atk is not None and c == forb_atk[0] and p.piece_type != chess.KING:
            pt_here = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
            avoid_sqs = avoid_sqs | {s for s in range(64) if any(prc.attacks_pt(pt_here, s, t) for t in forb_atk[1])}
        # Prefer ranks 3..6 interior first so ranks 1, 2, 7, 8 stay completely open for promotions!
        ring_order = (
            [s for s in prc.OUTER_ORDER[::-1] if 2 <= (s >> 3) <= 5]
            + [s for s in prc.OUTER_ORDER[::-1] if (s >> 3) in (1, 6)]
            + [s for s in prc.OUTER_ORDER[::-1] if (s >> 3) in (0, 7)]
        )
        cands = [s for s in ring_order if s not in avoid_sqs and board.piece_at(s) is None]
        for dst in cands:
            if p.piece_type != chess.KING:
                pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                if pt == 2 and not prc.is_light(dst):
                    continue
                if pt == 3 and prc.is_light(dst):
                    continue
                if prc.attacks_pt(pt, dst, opp_k):
                    continue
            if ensure_piece_route(sq, dst, avoid_sqs, kf):
                return
        # Fallback 1: any legal non-capturing move of `sq` outside avoid_sqs (and not attacking opp_k if non-king!)
        pass_turn_safely(c, kf | {sq})
        sq_pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3) if p.piece_type != chess.KING else -1
        for mv in board.legal_moves:
            if mv.from_square == sq and mv.to_square not in avoid_sqs and not board.is_capture(mv):
                if sq_pt != -1 and prc.attacks_pt(sq_pt, mv.to_square, opp_k):
                    continue
                if sq_pt == -1 and prc.cheb(mv.to_square, opp_k) < 2:
                    continue
                board.push(mv)
                chk = board.is_check()
                board.pop()
                if not chk:
                    push_mv(mv)
                    return
        # Fallback 2: if pinned or boxed in by blockers on relevant rays (1..7 steps), unpin/unblock and retry!
        if depth < 2:
            if p.piece_type != chess.KING and board.is_pinned(c, sq):
                pin_mask = int(board.pin(c, sq))
                for psq in range(64):
                    if (pin_mask >> psq) & 1:
                        pp = board.piece_at(psq)
                        if pp is not None and pp.color != c:
                            try:
                                safe_evacuate_piece(psq, {sq, psq}, depth + 1, kf, forb_atk)
                                safe_evacuate_piece(sq, avoid_sqs, depth + 1, kf, forb_atk)
                                return
                            except RuntimeError:
                                pass
            if p.piece_type != chess.KING:
                dr_k = (sq >> 3) - (opp_k >> 3)
                df_k = (sq & 7) - (opp_k & 7)
                if (dr_k == 0 or df_k == 0 or abs(dr_k) == abs(df_k)) and (BETWEEN_MASK[opp_k][sq] & board.occupied) == 0:
                    sr_k = 1 if dr_k > 0 else (-1 if dr_k < 0 else 0)
                    sf_k = 1 if df_k > 0 else (-1 if df_k < 0 else 0)
                    nr_k, nf_k = (sq >> 3) + sr_k, (sq & 7) + sf_k
                    while 0 <= nr_k < 8 and 0 <= nf_k < 8:
                        psq = nr_k * 8 + nf_k
                        pp = board.piece_at(psq)
                        if pp is not None:
                            is_orth = (sr_k == 0 or sf_k == 0)
                            if pp.color == c and (
                                pp.piece_type == chess.QUEEN
                                or (is_orth and pp.piece_type == chess.ROOK)
                                or (not is_orth and pp.piece_type == chess.BISHOP)
                            ):
                                try:
                                    safe_evacuate_piece(psq, {sq, psq}, depth + 1, kf, forb_atk)
                                    safe_evacuate_piece(sq, avoid_sqs, depth + 1, kf, forb_atk)
                                    return
                                except RuntimeError:
                                    pass
                            break
                        nr_k += sr_k
                        nf_k += sf_k
            r0, f0 = sq >> 3, sq & 7
            if p.piece_type == chess.KING:
                for strict_av in (True, False):
                    for dr, df in prc.DIRS_8:
                        nr, nf = r0 + dr, f0 + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            nb = nr * 8 + nf
                            if board.piece_at(nb) is None and nb != sq and (not strict_av or nb not in avoid_sqs) and prc.cheb(nb, opp_k) >= 2:
                                atks = [a_sq for a_sq in board.attackers(not c, nb)]
                                if atks and all(board.piece_at(a_sq).piece_type not in (chess.PAWN, chess.KING) and a_sq not in kf for a_sq in atks):
                                    try:
                                        for a_sq in atks:
                                            a_pt = CHESS_TO_PT.get(board.piece_at(a_sq).piece_type, 2 if prc.is_light(a_sq) else 3)
                                            safe_evacuate_piece(a_sq, {sq, nb, a_sq} | {s for s in range(64) if prc.attacks_pt(a_pt, s, nb)}, depth + 1, kf | {nb}, forb_atk)
                                        safe_evacuate_piece(sq, avoid_sqs if strict_av else {sq}, depth + 1, kf, forb_atk)
                                        return
                                    except RuntimeError:
                                        pass
            nb_dirs = (
                prc.KNIGHT_DIRS if p.piece_type == chess.KNIGHT
                else (prc.DIRS_ORTH if p.piece_type == chess.ROOK
                else (prc.DIRS_DIAG if p.piece_type == chess.BISHOP else prc.DIRS_8))
            )
            for dr, df in nb_dirs:
                nr, nf = r0 + dr, f0 + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    nb = nr * 8 + nf
                    np_p = board.piece_at(nb)
                    if np_p is not None:
                        if np_p.piece_type != chess.PAWN and (np_p.piece_type != chess.KING or (prc.cheb(sq, nb) == 1 and nb not in kf)):
                            for av_fb2 in ([avoid_sqs | kf | {sq, nb}, kf | {sq, nb}] if np_p.color == c else [kf | {sq, nb}]):
                                try:
                                    safe_evacuate_piece(nb, av_fb2, depth + 1, kf, forb_atk)
                                    safe_evacuate_piece(sq, avoid_sqs, depth + 1, kf, forb_atk)
                                    return
                                except RuntimeError:
                                    pass
                        break
                    if p.piece_type in (chess.KING, chess.KNIGHT):
                        break
                    nr += dr
                    nf += df
        # Fallback 3: screened ray destination (not in avoid_sqs, legal, non-capturing, non-checking)
        pass_turn_safely(c, kf | {sq})
        for mv in board.legal_moves:
            if mv.from_square == sq and mv.to_square not in avoid_sqs and not board.is_capture(mv):
                board.push(mv)
                chk = board.is_check()
                board.pop()
                if not chk:
                    push_mv(mv)
                    return
        raise RuntimeError(f"Could not evacuate piece at {sq_name(sq)} on {board.fen()}")

    def park_kings_safely_for_square(target_sq: int, promo_pt: int, mover_color: bool, avoid_sqs: set[int]):
        """Ensure neither king is attacked from `target_sq` by `promo_pt` (or adjacent pawn)."""
        opp_k_sq = board.king(not mover_color)
        if prc.attacks_pt(promo_pt, target_sq, opp_k_sq):
            # Step opp_k off attack line!
            k_col = not mover_color
            own_k_sq = board.king(mover_color)
            r, f = opp_k_sq >> 3, opp_k_sq & 7
            # BFS 1-2 steps to safe square
            for dist_lim in (1, 2):
                pass_turn_safely(k_col, avoid_sqs | {opp_k_sq})
                for mv in board.legal_moves:
                    if mv.from_square == opp_k_sq and not board.is_capture(mv) and prc.cheb(mv.to_square, own_k_sq) >= 2:
                        if not prc.attacks_pt(promo_pt, target_sq, mv.to_square) and mv.to_square not in avoid_sqs:
                            push_mv(mv)
                            return
                for mv in board.legal_moves:
                    if mv.from_square == opp_k_sq and not board.is_capture(mv) and prc.cheb(mv.to_square, own_k_sq) >= 2 and mv.to_square not in avoid_sqs:
                        push_mv(mv)
                        opp_k_sq = board.king(k_col)
                        break
            if prc.attacks_pt(promo_pt, target_sq, board.king(k_col)):
                safe_evacuate_piece(board.king(k_col), avoid_sqs | {s for s in range(64) if prc.attacks_pt(promo_pt, target_sq, s)})

    # ---- Plan Stage 1B schedule first so Stage 1A only advances needed files ----
    ops_a, ops_b = plan_pawn_schedule(e_w, e_b, d_w, d_b)
    # Sort prom ops in ops_b so Left Wave (tf <= 4) finishes before Right Wave (tf >= 5)!
    ops_b_left = [op for op in ops_b if op[0] == "prom" and op[3] <= 4]
    ops_b_right = [op for op in ops_b if not (op[0] == "prom" and op[3] <= 4)]
    all_ops = ops_a + ops_b_left + ([("king_shift_left",)] if (ops_b_left and ops_b_right) else []) + ops_b_right

    bait_srcs_w = {op[2] for op in all_ops if op[0] == "bait" and op[1]}
    bait_srcs_b = {op[2] for op in all_ops if op[0] == "bait" and not op[1]}
    open_w_f = 3 if 3 not in bait_srcs_w else (1 if 1 not in bait_srcs_w else 3)
    open_b_f = 3 if 3 not in bait_srcs_b else (1 if 1 not in bait_srcs_b else 3)

    # Track pawn locations by (color, orig_file) -> current_sq (None if dead/promoted)
    pawn_loc = {}
    for f in range(8):
        pawn_loc[(True, f)] = 8 + f
        pawn_loc[(False, f)] = 48 + f

    # ---- Stage 1A: Advance e..h pawns + 1 bishop-opening pawn 1 rank & move kings to (h2, h7) ----
    for wf, bf in zip([open_w_f, 4, 5, 6, 7], [open_b_f, 4, 5, 6, 7]):
        push_mv(chess.Move(8 + wf, 16 + wf))
        pawn_loc[(True, wf)] = 16 + wf
        push_mv(chess.Move(48 + bf, 40 + bf))
        pawn_loc[(False, bf)] = 40 + bf
    for w_to, b_to in [(12, 52), (13, 53), (14, 54), (15, 55)]:
        push_mv(chess.Move(board.king(chess.WHITE), w_to))
        push_mv(chess.Move(board.king(chess.BLACK), b_to))
    assert board.castling_rights == 0

    # Track expendable original pieces left for baits: list of (color, pt, current_sq)
    # Wait: track remaining d_w / d_b bait budget!
    rem_bait_w = list(d_w)
    rem_bait_b = list(d_b)

    # Active pawn lane avoidance helper
    def active_pawn_sqs() -> set[int]:
        s = set()
        for (pc, _), psq in pawn_loc.items():
            if psq is not None:
                s.add(psq)
        return s

    def ensure_king_safe_from_pawn(pawn_sq: int, pawn_color: bool, avoid_sqs: set[int]):
        """If a pawn of `pawn_color` on `pawn_sq` would attack `board.king(not pawn_color)`, move that king away."""
        opp_c = not pawn_color
        opp_k = board.king(opp_c)
        pr, pf = pawn_sq >> 3, pawn_sq & 7
        kr, kf = opp_k >> 3, opp_k & 7
        atk_r = pr + (1 if pawn_color else -1)
        if kr == atk_r and abs(kf - pf) == 1:
            own_k = board.king(pawn_color)
            pass_turn_safely(opp_c, avoid_sqs | {opp_k, pawn_sq})
            for av in (avoid_sqs, {pawn_sq}):
                for mv in board.legal_moves:
                    if mv.from_square == opp_k and not board.is_capture(mv) and mv.to_square not in av:
                        tr, tf = mv.to_square >> 3, mv.to_square & 7
                        if prc.cheb(mv.to_square, own_k) >= 2 and not (tr == atk_r and abs(tf - pf) == 1):
                            push_mv(mv)
                            return
            for dr, df in prc.DIRS_8:
                nr, nf = kr + dr, kf + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    nb = nr * 8 + nf
                    if nb != pawn_sq and board.piece_at(nb) is None and prc.cheb(nb, own_k) >= 2 and not (nr == atk_r and abs(nf - pf) == 1):
                        for _cl_p in range(6):
                            atk_p = None
                            for sq in range(64):
                                p = board.piece_at(sq)
                                if p is not None and p.color == pawn_color and p.piece_type not in (chess.PAWN, chess.KING):
                                    pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                                    if prc.attacks_pt(pt, sq, nb):
                                        atk_p = sq
                                        break
                            if atk_p is None:
                                break
                            try:
                                safe_evacuate_piece(atk_p, avoid_sqs | {nb, opp_k, pawn_sq}, keep_fixed={opp_k, pawn_sq, nb})
                            except RuntimeError:
                                break
                        if board.piece_at(nb) is not None:
                            try:
                                safe_evacuate_piece(nb, avoid_sqs | {nb, opp_k, pawn_sq}, keep_fixed={opp_k, pawn_sq})
                            except RuntimeError:
                                continue
                        pass_turn_safely(opp_c, avoid_sqs | {opp_k, pawn_sq, nb})
                        mv = chess.Move(opp_k, nb)
                        if mv in board.legal_moves and not board.is_capture(mv):
                            push_mv(mv)
                            return
            for dr, df in prc.DIRS_8:
                nr, nf = kr + dr, kf + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    nb = nr * 8 + nf
                    np_p = board.piece_at(nb)
                    if nb != pawn_sq and np_p is not None and np_p.piece_type not in (chess.PAWN, chess.KING) and prc.cheb(nb, own_k) >= 2 and not (nr == atk_r and abs(nf - pf) == 1):
                        for av_evac in (avoid_sqs | {nb, opp_k, pawn_sq}, active_pawn_sqs() | {nb, opp_k, pawn_sq}):
                            try:
                                safe_evacuate_piece(nb, av_evac, keep_fixed={opp_k, pawn_sq})
                                ensure_king_safe_from_pawn(pawn_sq, pawn_color, avoid_sqs)
                                return
                            except RuntimeError:
                                pass
            for mv in board.legal_moves:
                if mv.from_square == opp_k and not board.is_capture(mv) and mv.to_square != pawn_sq:
                    if prc.cheb(mv.to_square, own_k) >= 2:
                        push_mv(mv)
                        ensure_king_safe_from_pawn(pawn_sq, pawn_color, avoid_sqs)
                        return

    def push_pawn_to_rank(c: bool, cur_sq: int, tgt_rank: int, extra_avoid: set[int] | None = None) -> int:
        step = 8 if c else -8
        ex_av = extra_avoid or set()
        while (cur_sq >> 3) != tgt_rank:
            nxt = cur_sq + step
            atk_r = (nxt >> 3) + (1 if c else -1)
            nxt_atks = {atk_r * 8 + ((nxt & 7) + df) for df in (-1, 1) if 0 <= atk_r < 8 and 0 <= (nxt & 7) + df < 8}
            for _ in range(4):
                if board.is_pinned(c, cur_sq):
                    pm_p = int(board.pin(c, cur_sq))
                    for psq in range(64):
                        if (pm_p >> psq) & 1:
                            pp = board.piece_at(psq)
                            if pp is not None and pp.color != c and pp.piece_type not in (chess.PAWN, chess.KING):
                                try:
                                    safe_evacuate_piece(psq, active_pawn_sqs() | ex_av | {cur_sq, nxt, psq})
                                except RuntimeError:
                                    pass
                ensure_king_safe_from_pawn(nxt, c, active_pawn_sqs() | ex_av | {cur_sq, nxt})
                if board.piece_at(nxt) is not None:
                    safe_evacuate_piece(nxt, active_pawn_sqs() | ex_av | {cur_sq, nxt} | nxt_atks)
                if board.turn != c:
                    pass_turn_safely(c, ex_av | {cur_sq, nxt} | nxt_atks)
                if board.turn == c and board.piece_at(nxt) is None and board.king(not c) not in nxt_atks and not board.is_pinned(c, cur_sq):
                    break
            push_mv(chess.Move(cur_sq, nxt))
            cur_sq = nxt
        return cur_sq

    def find_pawn_on_file(c: bool, file_idx: int) -> tuple[int, int]:
        """Find (orig_f, cur_sq) of a live pawn of color `c` currently on `file_idx`."""
        for (pc, sf), psq in pawn_loc.items():
            if pc == c and psq is not None and (psq & 7) == file_idx:
                return sf, psq
        raise RuntimeError(f"No pawn of color {c} on file {file_idx}")

    def open_gate_for_slider(opp_c: bool, target_sq: int):
        """If all pawns on rank 3/6 block a slider bait/hunter, push a pawn 1 rank to open a gate."""
        for (pc, sf), psq in pawn_loc.items():
            if pc == opp_c and psq is not None:
                r = psq >> 3
                if (opp_c and r == 2) or ((not opp_c) and r == 5):
                    nxt = psq + (8 if opp_c else -8)
                    if board.piece_at(nxt) is None and nxt != target_sq:
                        ensure_king_safe_from_pawn(nxt, opp_c, active_pawn_sqs() | {psq, nxt})
                        pass_turn_safely(opp_c, {psq, nxt})
                        mv = chess.Move(psq, nxt)
                        if mv in board.legal_moves:
                            board.push(mv)
                            chk = board.is_check()
                            board.pop()
                            if not chk:
                                push_mv(mv)
                                pawn_loc[(pc, sf)] = nxt
                                return

    def get_expendable_orig_pieces(opp_c: bool, rem_budget: list[int], preferred_is_light: int | None = None):
        """Find all on-board original pieces of `opp_c` with rem_budget[pt] > 0."""
        # Prefer Knights first (jump over pawn walls!), then Q/R, then matching-color B
        order = [4, 0, 1, 2, 3]
        if preferred_is_light == 1:
            order = [4, 2, 0, 1, 3]
        elif preferred_is_light == 0:
            order = [4, 3, 0, 1, 2]
        out = []
        for pt in order:
            if rem_budget[pt] <= 0:
                continue
            for sq in range(64):
                p = board.piece_at(sq)
                if p is not None and p.color == opp_c and p.piece_type == PT_TO_CHESS[pt]:
                    if pt == 2 and not prc.is_light(sq):
                        continue
                    if pt == 3 and prc.is_light(sq):
                        continue
                    out.append((sq, pt))
        if not out:
            raise RuntimeError("No expendable original piece found for bait!")
        return out

    # Execute operations in dependency-safe manner:
    # Note: for general 8-file DP, some `prom` or `bait` ops may need another pawn to promote/leave first.
    # For `c=4` and `c>=6` overlap witnesses, the order is already collision-free; for 8-file DP we run
    # a simple ready-queue loop over `all_ops`!
    pending = list(all_ops)

    def is_file_clear_ahead(c: bool, cur_sq: int, tgt_rank: int) -> bool:
        if (c and (cur_sq >> 3) >= tgt_rank) or ((not c) and (cur_sq >> 3) <= tgt_rank):
            return False
        step = 8 if c else -8
        sq = cur_sq + step
        while 0 <= sq < 64:
            p = board.piece_at(sq)
            if p is not None and p.piece_type == chess.PAWN:
                return False
            if (sq >> 3) == tgt_rank:
                return True
            sq += step
        return False

    def execute_op(op) -> bool:
        kind = op[0]
        if kind == "king_shift_left":
            if any(o is not op and (o[0] in ("pvp", "die_piece", "bait") or (o[0] == "prom" and o[3] <= 4)) for o in pending):
                return False
            # Walk kings step-by-step onto a-file (a2=8, a7=48) safely before Right Wave f..h promotions!
            pawns_av = active_pawn_sqs()
            for k_col, k_dst in ((chess.WHITE, 8), (chess.BLACK, 48)):
                for _kstep in range(12):
                    k_sq = board.king(k_col)
                    if k_sq == k_dst:
                        break
                    opp_k = board.king(not k_col)
                    # Pick 1-step king move reducing distance to k_dst
                    kr, kf = k_sq >> 3, k_sq & 7
                    dr_t, df_t = k_dst >> 3, k_dst & 7
                    step_cands = []
                    for dr, df in prc.DIRS_8:
                        nr, nf = kr + dr, kf + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            ns = nr * 8 + nf
                            if ns not in pawns_av and prc.cheb(ns, opp_k) >= 2:
                                d = max(abs(nr - dr_t), abs(nf - df_t)) * 10 + abs(nr - dr_t) + abs(nf - df_t)
                                step_cands.append((d, ns))
                    step_cands.sort()
                    moved_k = False
                    for _, nxt_k in step_cands:
                        if board.piece_at(nxt_k) is not None:
                            try:
                                safe_evacuate_piece(nxt_k, pawns_av | {nxt_k, k_sq, opp_k}, keep_fixed={k_sq, opp_k})
                            except RuntimeError:
                                continue
                        # Clear any opposing pieces attacking nxt_k
                        for _cl in range(12):
                            atk_sq = None
                            for sq in range(64):
                                p = board.piece_at(sq)
                                if p is not None and p.color != k_col and p.piece_type not in (chess.PAWN, chess.KING):
                                    pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                                    if prc.attacks_pt(pt, sq, nxt_k):
                                        atk_sq = (sq, pt)
                                        break
                            if atk_sq is None:
                                break
                            sq, pt = atk_sq
                            bads = pawns_av | {nxt_k, k_sq, opp_k} | {
                                s for s in range(64) if prc.attacks_pt(pt, s, nxt_k) or prc.attacks_pt(pt, s, k_sq)
                            }
                            try:
                                safe_evacuate_piece(sq, bads, keep_fixed={k_sq, opp_k, nxt_k})
                            except RuntimeError:
                                break
                        if board.piece_at(nxt_k) is not None:
                            try:
                                safe_evacuate_piece(nxt_k, pawns_av | {nxt_k, k_sq, opp_k}, keep_fixed={k_sq, opp_k})
                            except RuntimeError:
                                continue
                        pass_turn_safely(k_col, pawns_av | {k_sq, nxt_k, opp_k})
                        mv_k = chess.Move(k_sq, nxt_k)
                        if mv_k in board.legal_moves and not board.is_capture(mv_k):
                            push_mv(mv_k)
                            moved_k = True
                            break
                    if not moved_k:
                        break
            return True

        if kind == "pvp":
            _, att_c, att_f, vic_f = op
            # Find pawns on att_f and vic_f
            # Note: att_f and vic_f are original files here
            a_sq = pawn_loc[(att_c, att_f)]
            v_sq = pawn_loc[(not att_c, vic_f)]
            assert a_sq is not None and v_sq is not None
            # Target meeting ranks: if att_c is W (moving up): a_sq at r=2..3, v_sq at r=5..4 -> meet at r=3 or r=4!
            if att_c:
                a_r, v_r = a_sq >> 3, v_sq >> 3
                if a_r >= v_r:
                    return False
                tgt_vr = max(a_r + 1, min(4, v_r))
                tgt_ar = tgt_vr - 1
            else:
                a_r, v_r = a_sq >> 3, v_sq >> 3
                if a_r <= v_r:
                    return False
                tgt_vr = min(a_r - 1, max(3, v_r))
                tgt_ar = tgt_vr + 1
            if not is_file_clear_ahead(not att_c, v_sq, tgt_vr) if (v_sq >> 3) != tgt_vr else False:
                return False
            if not is_file_clear_ahead(att_c, a_sq, tgt_ar) if (a_sq >> 3) != tgt_ar else False:
                return False
            v_sq = push_pawn_to_rank(not att_c, v_sq, tgt_vr)
            pawn_loc[(not att_c, vic_f)] = v_sq
            a_sq = push_pawn_to_rank(att_c, a_sq, tgt_ar)
            pawn_loc[(att_c, att_f)] = a_sq
            vr_atk = (v_sq >> 3) + (1 if att_c else -1)
            v_atks = {vr_atk * 8 + ((v_sq & 7) + df) for df in (-1, 1) if 0 <= vr_atk < 8 and 0 <= (v_sq & 7) + df < 8}
            for _ in range(3):
                ensure_king_safe_from_pawn(v_sq, att_c, active_pawn_sqs() | {a_sq, v_sq})
                pass_turn_safely(att_c, {a_sq, v_sq, board.king(not att_c)}, forb_king_to=v_atks)
                if board.turn == att_c and board.king(not att_c) not in v_atks:
                    break
            push_mv(chess.Move(a_sq, v_sq))
            pawn_loc[(att_c, att_f)] = v_sq
            pawn_loc[(not att_c, vic_f)] = None
            return True

        if kind == "die_piece":
            _, c, sf = op
            sq = pawn_loc[(c, sf)]
            assert sq is not None
            opp_c = not c
            tgt_r = 3 if c else 4
            if (sq >> 3) != tgt_r:
                if not is_file_clear_ahead(c, sq, tgt_r):
                    return False
                sq = push_pawn_to_rank(c, sq, tgt_r)
                pawn_loc[(c, sf)] = sq
            # Try ALL capturing pieces of opp_c (Knights first, then Q/R/B), then opp king!
            cand_caps = []
            for pt_pref in (4, 0, 1, 2, 3):
                for s in range(64):
                    p = board.piece_at(s)
                    if p is not None and p.color == opp_c and p.piece_type == PT_TO_CHESS[pt_pref]:
                        if pt_pref == 2 and (not prc.is_light(s) or not prc.is_light(sq)):
                            continue
                        if pt_pref == 3 and (prc.is_light(s) or prc.is_light(sq)):
                            continue
                        cand_caps.append((s, pt_pref))
            for _ in range(2):
                for cap_sq, pt_cap in cand_caps:
                    if board.piece_at(cap_sq) is None or board.piece_at(cap_sq).color != opp_c:
                        continue
                    for s in prc.OUTER_ORDER:
                        if board.piece_at(s) is None and prc.attacks_pt(pt_cap, s, sq):
                            if pt_cap != 4 and (BETWEEN_MASK[s][sq] & board.occupied) != 0:
                                continue
                            if not prc.attacks_pt(pt_cap, sq, board.king(c)) and not prc.attacks_pt(pt_cap, s, board.king(c)) and ensure_piece_route(cap_sq, s):
                                cap_sq = s
                                pass_turn_safely(opp_c, {sq, s, board.king(c)}, forb_king_to={ks for ks in range(64) if prc.attacks_pt(pt_cap, sq, ks)})
                                mv = chess.Move(cap_sq, sq)
                                if mv in board.legal_moves:
                                    board.push(mv)
                                    chk = board.is_check()
                                    board.pop()
                                    if not chk:
                                        push_mv(mv)
                                        pawn_loc[(c, sf)] = None
                                        return True
                open_gate_for_slider(opp_c, sq)
            # Fallback: use opposing king
            cap_k = board.king(opp_c)
            r0, f0 = sq >> 3, sq & 7
            for dr, df in prc.DIRS_8:
                nr, nf = r0 + dr, f0 + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    adj = nr * 8 + nf
                    if board.piece_at(adj) is None and prc.cheb(adj, board.king(c)) >= 2 and ensure_piece_route(cap_k, adj):
                        cap_k = adj
                        pass_turn_safely(opp_c, {sq, adj})
                        mv = chess.Move(adj, sq)
                        if mv in board.legal_moves:
                            push_mv(mv)
                            pawn_loc[(c, sf)] = None
                            return True
            return False

        if kind == "bait":
            _, att_c, sf, tgt_f = op
            a_sq = pawn_loc[(att_c, sf)]
            assert a_sq is not None
            opp_c = not att_c
            rem_b = rem_bait_b if att_c else rem_bait_w
            # Possible bait target ranks for W (att_c=True): r=3 or r=4; for B (att_c=False): r=4 or r=3
            cand_ranks = [r for r in (2, 3, 4, 5) if (a_sq >> 3) < r] if att_c else [r for r in (5, 4, 3, 2) if (a_sq >> 3) > r]
            # Try to match Bishop color if only Bishops left in rem_b
            only_bl = (rem_b[0] + rem_b[1] + rem_b[3] + rem_b[4] == 0 and rem_b[2] > 0)
            only_bd = (rem_b[0] + rem_b[1] + rem_b[2] + rem_b[4] == 0 and rem_b[3] > 0)
            if only_bl:
                cand_ranks = [r for r in cand_ranks if ((r + tgt_f) & 1) == 1]
            elif only_bd:
                cand_ranks = [r for r in cand_ranks if ((r + tgt_f) & 1) == 0]

            for tgt_r in cand_ranks:
                tgt_sq = tgt_r * 8 + tgt_f
                # Must NOT have a pawn already on tgt_sq, and pawn push to tgt_r +- 1 must be clear!
                p_here = board.piece_at(tgt_sq)
                if p_here is not None and p_here.piece_type == chess.PAWN:
                    continue
                att_r = tgt_r - 1 if att_c else tgt_r + 1
                if (att_c and (a_sq >> 3) > att_r) or ((not att_c) and (a_sq >> 3) < att_r):
                    continue
                if (a_sq >> 3) != att_r and not is_file_clear_ahead(att_c, a_sq, att_r):
                    continue
                if p_here is not None:
                    safe_evacuate_piece(tgt_sq, active_pawn_sqs() | {tgt_sq})
                pref_light = (tgt_r + tgt_f) & 1
                cands_bait = get_expendable_orig_pieces(opp_c, rem_b, pref_light)
                routed = False
                chosen_pt = -1
                for bait_sq, bait_pt in cands_bait:
                    if ensure_piece_route(bait_sq, tgt_sq, active_pawn_sqs()):
                        routed = True
                        chosen_pt = bait_pt
                        break
                if not routed:
                    open_gate_for_slider(opp_c, tgt_sq)
                    cands_bait = get_expendable_orig_pieces(opp_c, rem_b, pref_light)
                    for bait_sq, bait_pt in cands_bait:
                        if ensure_piece_route(bait_sq, tgt_sq, active_pawn_sqs()):
                            routed = True
                            chosen_pt = bait_pt
                            break
                if not routed:
                    # Park opposing king away from tgt_sq if it guards tgt_sq, and clear blockers/attackers around bait_sq & tgt_sq
                    for b_sq, b_pt in cands_bait:
                        park_kings_safely_for_square(tgt_sq, b_pt, opp_c, active_pawn_sqs() | {tgt_sq, b_sq})
                        if ensure_piece_route(b_sq, tgt_sq, active_pawn_sqs()):
                            routed = True
                            chosen_pt = b_pt
                            break
                if not routed:
                    # Evacuate non-pawn non-king blockers adjacent to tgt_sq or attacking bait_sq's neighbors
                    tr0, tf0 = tgt_sq >> 3, tgt_sq & 7
                    for dr, df in prc.DIRS_8:
                        nr, nf = tr0 + dr, tf0 + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            bsq = nr * 8 + nf
                            bp = board.piece_at(bsq)
                            if bp is not None and bp.piece_type not in (chess.PAWN, chess.KING):
                                if not any(bsq == b_sq for b_sq, _ in cands_bait[:1]):
                                    try:
                                        safe_evacuate_piece(bsq, active_pawn_sqs() | {tgt_sq, bsq})
                                    except RuntimeError:
                                        pass
                    for b_sq, b_pt in cands_bait:
                        br0, bf0 = b_sq >> 3, b_sq & 7
                        for dr, df in prc.DIRS_8:
                            nr, nf = br0 + dr, bf0 + df
                            if 0 <= nr < 8 and 0 <= nf < 8:
                                nsq = nr * 8 + nf
                                np2 = board.piece_at(nsq)
                                if np2 is not None and np2.piece_type not in (chess.PAWN, chess.KING) and nsq != b_sq:
                                    try:
                                        safe_evacuate_piece(nsq, active_pawn_sqs() | {tgt_sq, b_sq, nsq})
                                    except RuntimeError:
                                        pass
                                if board.piece_at(nsq) is None:
                                    for a_sq2 in list(board.attackers(att_c, nsq)):
                                        ap2 = board.piece_at(a_sq2)
                                        if ap2 is not None and ap2.piece_type not in (chess.PAWN, chess.KING):
                                            try:
                                                safe_evacuate_piece(a_sq2, active_pawn_sqs() | {tgt_sq, b_sq, a_sq2, nsq})
                                            except RuntimeError:
                                                pass
                    cands_bait = get_expendable_orig_pieces(opp_c, rem_b, pref_light)
                    for bait_sq, bait_pt in cands_bait:
                        if ensure_piece_route(bait_sq, tgt_sq, active_pawn_sqs()):
                            routed = True
                            chosen_pt = bait_pt
                            break
                if not routed:
                    continue
                a_sq = push_pawn_to_rank(att_c, a_sq, att_r)
                pawn_loc[(att_c, sf)] = a_sq
                tr_atk = (tgt_sq >> 3) + (1 if att_c else -1)
                t_atks = {tr_atk * 8 + ((tgt_sq & 7) + df) for df in (-1, 1) if 0 <= tr_atk < 8 and 0 <= (tgt_sq & 7) + df < 8}
                for _ in range(3):
                    ensure_king_safe_from_pawn(tgt_sq, att_c, active_pawn_sqs() | {a_sq, tgt_sq})
                    pass_turn_safely(att_c, {a_sq, tgt_sq, board.king(not att_c)}, forb_king_to=t_atks)
                    if board.turn == att_c and board.king(not att_c) not in t_atks:
                        break
                push_mv(chess.Move(a_sq, tgt_sq))
                pawn_loc[(att_c, sf)] = tgt_sq
                rem_b[chosen_pt] -= 1
                return True
            return False

        if kind == "prom":
            _, c, sf, tf, promo_pt = op
            sq = pawn_loc[(c, sf)]
            assert sq is not None
            if (sq & 7) != tf:
                return False
            tgt_r = 7 if c else 0
            tgt_sq = tgt_r * 8 + tf
            if promo_pt in (2, 3):
                adj_r = 6 if c else 1
                diag_exits = [adj_r * 8 + nf for nf in (tf - 1, tf + 1) if 0 <= nf < 8]
                if all(board.piece_at(d) is not None and board.piece_at(d).piece_type == chess.PAWN for d in diag_exits):
                    return False
            if not is_file_clear_ahead(c, sq, tgt_r):
                return False
            step = 8 if c else -8
            lane_sqs = set()
            chk_sq = sq + step
            while True:
                lane_sqs.add(chk_sq)
                if chk_sq == tgt_sq:
                    break
                chk_sq += step
            # Evacuate any non-pawn pieces on the lane (including tgt_sq!)
            chk_sq = tgt_sq
            while True:
                if board.piece_at(chk_sq) is not None and board.piece_at(chk_sq).piece_type != chess.PAWN:
                    safe_evacuate_piece(chk_sq, active_pawn_sqs() | lane_sqs, keep_fixed=lane_sqs)
                if chk_sq == sq + step:
                    break
                chk_sq -= step
            # Push to penultimate rank (r=6 for W, r=1 for B)
            pre_r = 6 if c else 1
            sq = push_pawn_to_rank(c, sq, pre_r, lane_sqs)
            pawn_loc[(c, sf)] = sq
            # Make sure tgt_sq is empty and neither king is attacked from tgt_sq by promo_pt!
            if board.piece_at(tgt_sq) is not None:
                safe_evacuate_piece(tgt_sq, active_pawn_sqs() | lane_sqs, keep_fixed=lane_sqs)
            park_kings_safely_for_square(tgt_sq, promo_pt, c, active_pawn_sqs() | lane_sqs)
            if board.piece_at(tgt_sq) is not None:
                safe_evacuate_piece(tgt_sq, active_pawn_sqs() | lane_sqs, keep_fixed=lane_sqs)
                park_kings_safely_for_square(tgt_sq, promo_pt, c, active_pawn_sqs() | lane_sqs)
            pass_turn_safely(c, lane_sqs | {board.king(not c)}, forb_king_to={s for s in range(64) if prc.attacks_pt(promo_pt, tgt_sq, s)})
            if prc.attacks_pt(promo_pt, tgt_sq, board.king(not c)):
                park_kings_safely_for_square(tgt_sq, promo_pt, c, active_pawn_sqs() | lane_sqs)
                pass_turn_safely(c, lane_sqs | {board.king(not c)}, forb_king_to={s for s in range(64) if prc.attacks_pt(promo_pt, tgt_sq, s)})
            push_mv(chess.Move(sq, tgt_sq, promotion=PT_TO_CHESS[promo_pt]))
            pawn_loc[(c, sf)] = None
            # Immediately evacuate newly promoted piece off tgt_sq into safe parking!
            safe_evacuate_piece(tgt_sq, active_pawn_sqs())
            return True

        raise ValueError(f"Unknown op {op}")

    # Run dependency-safe loop over pending ops!
    while pending:
        progressed = False
        for i, op in enumerate(pending):
            # In general 8-file DP, if we have a pawn waiting on `bait` on file `tgt_f` blocked by an opp pawn
            # on `tgt_f` that wants to `prom` or `pvp` first, skipping to ready ops resolves it!
            if execute_op(op):
                pending.pop(i)
                progressed = True
                break
        if not progressed:
            raise RuntimeError(f"Phase 1 Stage 1B stalled with pending={pending}")

    # Verify 0 pawns remain!
    assert all(v is None for v in pawn_loc.values()), "Pawns still on board after Stage 1B!"

    # ---- Stage 1C: Excess Original Piece Cleanup ----
    def current_nonking_counts():
        cnts = {(c, pt): 0 for c in (True, False) for pt in range(5)}
        for sq in range(64):
            p = board.piece_at(sq)
            if p is not None and p.piece_type != chess.KING:
                pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                cnts[(p.color == chess.WHITE, pt)] += 1
        return cnts

    while True:
        cur_cnts = current_nonking_counts()
        excess = [
            (c, pt)
            for (c, pt), cnt in cur_cnts.items()
            if cnt > counts_by_cpt[(c, pt)]
        ]
        if not excess:
            break
        tot_w_now = sum(cur_cnts[(True, p)] for p in range(5))
        tot_b_now = sum(cur_cnts[(False, p)] for p in range(5))

        # Order excess candidates: prefer side with >= opp count & has_opp_piece, then other has_opp_piece, then K+K cleanup
        def ex_sort_key(item):
            c, pt = item
            has_opp = any(cur_cnts[(not c, p)] > 0 for p in range(5))
            more_side = (c and tot_w_now >= tot_b_now) or ((not c) and tot_b_now >= tot_w_now)
            return (0 if (has_opp and more_side) else (1 if has_opp else 2), -pt)

        ordered_excess = sorted(excess, key=ex_sort_key)
        captured = False

        for ex_c, ex_pt in ordered_excess:
            opp_c = not ex_c
            ex_sqs = []
            for sq in range(64):
                p = board.piece_at(sq)
                if p is not None and (p.color == chess.WHITE) == ex_c and p.piece_type == PT_TO_CHESS[ex_pt]:
                    if ex_pt == 2 and not prc.is_light(sq):
                        continue
                    if ex_pt == 3 and prc.is_light(sq):
                        continue
                    ex_sqs.append(sq)

            has_opp_piece = any(cur_cnts[(opp_c, p)] > 0 for p in range(5))
            if has_opp_piece:
                for _cap_round in range(2):
                    if _cap_round == 1:
                        moved_ex = []
                        for es0 in ex_sqs:
                            try:
                                safe_evacuate_piece(es0, {es0})
                            except RuntimeError:
                                pass
                        ex_sqs = [
                            sq for sq in range(64)
                            if board.piece_at(sq) is not None
                            and (board.piece_at(sq).color == chess.WHITE) == ex_c
                            and board.piece_at(sq).piece_type == PT_TO_CHESS[ex_pt]
                            and (ex_pt != 2 or prc.is_light(sq))
                            and (ex_pt != 3 or not prc.is_light(sq))
                        ]
                    for ex_sq in ex_sqs:
                        for cap_sq in range(64):
                            p = board.piece_at(cap_sq)
                            if p is None or (p.color == chess.WHITE) != opp_c or p.piece_type == chess.KING:
                                continue
                            cap_pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(cap_sq) else 3)
                            opp_k_of_ex = board.king(opp_c)
                            opp_k_of_cap = board.king(ex_c)
                            for meet_sq in prc.OUTER_ORDER[::-1]:
                                if board.piece_at(meet_sq) is not None and meet_sq != ex_sq:
                                    continue
                                if ex_pt == 2 and not prc.is_light(meet_sq):
                                    continue
                                if ex_pt == 3 and prc.is_light(meet_sq):
                                    continue
                                if cap_pt == 2 and not prc.is_light(meet_sq):
                                    continue
                                if cap_pt == 3 and prc.is_light(meet_sq):
                                    continue
                                if prc.attacks_pt(ex_pt, meet_sq, opp_k_of_ex) or prc.attacks_pt(cap_pt, meet_sq, opp_k_of_cap):
                                    continue
                                if meet_sq == ex_sq and prc.attacks_pt(cap_pt, cap_sq, ex_sq):
                                    if cap_pt == 4 or (BETWEEN_MASK[cap_sq][ex_sq] & board.occupied) == 0:
                                        if board.turn != opp_c:
                                            pass_turn_safely(opp_c, {cap_sq, ex_sq, opp_k_of_cap}, forb_king_to={s for s in range(64) if prc.attacks_pt(cap_pt, ex_sq, s)})
                                        mv = chess.Move(cap_sq, ex_sq)
                                        if mv in board.legal_moves:
                                            board.push(mv)
                                            chk = board.is_check()
                                            board.pop()
                                            if not chk:
                                                push_mv(mv)
                                                captured = True
                                                break
                                atk_sq = None
                                for s2 in prc.OUTER_ORDER[::-1]:
                                    if s2 != meet_sq and board.piece_at(s2) is None and prc.attacks_pt(cap_pt, s2, meet_sq):
                                        if not prc.attacks_pt(cap_pt, s2, opp_k_of_cap):
                                            if cap_pt == 4 or (BETWEEN_MASK[s2][meet_sq] & board.occupied) == 0:
                                                atk_sq = s2
                                                break
                                if atk_sq is None:
                                    continue
                                if ensure_piece_route(ex_sq, meet_sq, {atk_sq, cap_sq}, {atk_sq, cap_sq}):
                                    ex_sq_now = meet_sq
                                    if ensure_piece_route(cap_sq, atk_sq, {meet_sq}, {meet_sq}):
                                        pass_turn_safely(opp_c, {meet_sq, atk_sq, opp_k_of_cap}, forb_king_to={s for s in range(64) if prc.attacks_pt(cap_pt, meet_sq, s)})
                                        mv = chess.Move(atk_sq, meet_sq)
                                        if mv in board.legal_moves and board.is_capture(mv):
                                            board.push(mv)
                                            chk = board.is_check()
                                            board.pop()
                                            if not chk:
                                                push_mv(mv)
                                                captured = True
                                                break
                                    ex_sq = ex_sq_now
                            if captured:
                                break
                        if captured:
                            break
                    if captured:
                        break
            if not captured:
                # K+K / King-capture fallback: joint BFS on (ex_sq, opp_k, turn)
                opp_k = board.king(opp_c)
                own_k = board.king(ex_c)
                for ex_sq in ex_sqs:
                    occ_static = board.occupied ^ (1 << ex_sq) ^ (1 << opp_k)
                    init_state = (ex_sq, opp_k, board.turn)
                    parent_s = {init_state: None}
                    q_s = deque([init_state])
                    goal_state = None
                    goal_final_mv = None
                    while q_s and goal_state is None and len(parent_s) < 6000:
                        es, ok, trn = q_s.popleft()
                        if trn == opp_c and prc.cheb(es, ok) == 1 and prc.cheb(es, own_k) >= 2:
                            tb = board.copy(stack=False)
                            tb.remove_piece_at(ex_sq)
                            tb.remove_piece_at(opp_k)
                            tb.set_piece_at(es, chess.Piece(PT_TO_CHESS[ex_pt], ex_c))
                            tb.set_piece_at(ok, chess.Piece(chess.KING, opp_c))
                            tb.turn = opp_c
                            cap_mv = chess.Move(ok, es)
                            if cap_mv in tb.legal_moves:
                                tb.push(cap_mv)
                                if not tb.is_check():
                                    goal_state = (es, ok, trn)
                                    goal_final_mv = cap_mv
                                    break
                        if trn == ex_c:
                            r0, f0 = es >> 3, es & 7
                            cands_es = []
                            if ex_pt == 4:
                                for dr, df in prc.KNIGHT_DIRS:
                                    nr, nf = r0 + dr, f0 + df
                                    if 0 <= nr < 8 and 0 <= nf < 8:
                                        cands_es.append(nr * 8 + nf)
                            else:
                                dirs = prc.DIRS_8 if ex_pt == 0 else (prc.DIRS_ORTH if ex_pt == 1 else prc.DIRS_DIAG)
                                for dr, df in dirs:
                                    nr, nf = r0 + dr, f0 + df
                                    while 0 <= nr < 8 and 0 <= nf < 8:
                                        v = nr * 8 + nf
                                        if ((occ_static >> v) & 1) or v == ok:
                                            break
                                        cands_es.append(v)
                                        nr += dr
                                        nf += df
                            for nes in cands_es:
                                if ((occ_static >> nes) & 1) or nes == ok:
                                    continue
                                if (ex_pt == 2 and not prc.is_light(nes)) or (ex_pt == 3 and prc.is_light(nes)):
                                    continue
                                nxt_st = (nes, ok, opp_c)
                                if nxt_st in parent_s:
                                    continue
                                tb = board.copy(stack=False)
                                tb.remove_piece_at(ex_sq)
                                tb.remove_piece_at(opp_k)
                                tb.set_piece_at(es, chess.Piece(PT_TO_CHESS[ex_pt], ex_c))
                                tb.set_piece_at(ok, chess.Piece(chess.KING, opp_c))
                                tb.turn = ex_c
                                mv = chess.Move(es, nes)
                                if mv in tb.legal_moves:
                                    tb.push(mv)
                                    if tb.is_check():
                                        fmv = chess.Move(ok, nes)
                                        if prc.cheb(nes, ok) == 1 and fmv in tb.legal_moves:
                                            tb.push(fmv)
                                            if not tb.is_check():
                                                parent_s[nxt_st] = ((es, ok, trn), mv)
                                                goal_state = nxt_st
                                                goal_final_mv = fmv
                                                break
                                    else:
                                        parent_s[nxt_st] = ((es, ok, trn), mv)
                                        q_s.append(nxt_st)
                        else:
                            r0, f0 = ok >> 3, ok & 7
                            for dr, df in prc.DIRS_8:
                                nr, nf = r0 + dr, f0 + df
                                if 0 <= nr < 8 and 0 <= nf < 8:
                                    nok = nr * 8 + nf
                                    if ((occ_static >> nok) & 1) or nok == es or prc.cheb(nok, own_k) < 2:
                                        continue
                                    nxt_st = (es, nok, ex_c)
                                    if nxt_st in parent_s:
                                        continue
                                    tb = board.copy(stack=False)
                                    tb.remove_piece_at(ex_sq)
                                    tb.remove_piece_at(opp_k)
                                    tb.set_piece_at(es, chess.Piece(PT_TO_CHESS[ex_pt], ex_c))
                                    tb.set_piece_at(ok, chess.Piece(chess.KING, opp_c))
                                    tb.turn = opp_c
                                    mv = chess.Move(ok, nok)
                                    if mv in tb.legal_moves:
                                        tb.push(mv)
                                        if not tb.is_check():
                                            parent_s[nxt_st] = ((es, ok, trn), mv)
                                            q_s.append(nxt_st)
                    if goal_state is not None:
                        seq_mvs = []
                        cur_st = goal_state
                        while parent_s[cur_st] is not None:
                            prev_st, mv = parent_s[cur_st]
                            seq_mvs.append(mv)
                            cur_st = prev_st
                        seq_mvs.reverse()
                        for mv in seq_mvs:
                            push_mv(mv)
                        push_mv(goal_final_mv)
                        captured = True
                        break
                if captured:
                    break
        assert captured, f"Stage 1C capture failed on {board.fen()} excess={ordered_excess}"

    # ---- Stage 1D-1: King Walk (wK, bK) -> (sw_tgt, sb_tgt) ----
    # Extract current non-king pieces
    def extract_pieces():
        pcs = {}
        for sq in range(64):
            p = board.piece_at(sq)
            if p is not None and p.piece_type != chess.KING:
                pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                pcs[sq] = (p.color == chess.WHITE, pt)
        return pcs

    cur_wk = board.king(chess.WHITE)
    cur_bk = board.king(chess.BLACK)
    if not extract_pieces():
        # K+K direct BFS on (wK, bK, turn) -> (sw_tgt, sb_tgt, target_stm_H)!
        init_k = (cur_wk, cur_bk, board.turn)
        par_k = {init_k: None}
        qk = deque([init_k])
        goal_k = (sw_tgt, sb_tgt, target_stm_H)
        while qk and goal_k not in par_k:
            kw, kb, trn = qk.popleft()
            if trn:
                rw, fw = kw >> 3, kw & 7
                for dr, df in prc.DIRS_8:
                    nr, nf = rw + dr, fw + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        nkw = nr * 8 + nf
                        if prc.cheb(nkw, kb) >= 2 and (nkw, kb, False) not in par_k:
                            par_k[(nkw, kb, False)] = ((kw, kb, trn), chess.Move(kw, nkw))
                            qk.append((nkw, kb, False))
            else:
                rb, fb = kb >> 3, kb & 7
                for dr, df in prc.DIRS_8:
                    nr, nf = rb + dr, fb + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        nkb = nr * 8 + nf
                        if prc.cheb(kw, nkb) >= 2 and (kw, nkb, True) not in par_k:
                            par_k[(kw, nkb, True)] = ((kw, kb, trn), chess.Move(kb, nkb))
                            qk.append((kw, nkb, True))
        assert goal_k in par_k
        kmvs = []
        ck = goal_k
        while par_k[ck] is not None:
            pk, mv = par_k[ck]
            kmvs.append(mv)
            ck = pk
        for mv in reversed(kmvs):
            push_mv(mv)
    else:
        vis_k_states = set()
        for _k_iter in range(80):
            cur_wk_s, cur_bk_s = board.king(chess.WHITE), board.king(chess.BLACK)
            if (cur_wk_s, cur_bk_s) == (sw_tgt, sb_tgt):
                break
            vis_k_states.add((cur_wk_s, cur_bk_s))
            q = deque([(cur_wk_s, cur_bk_s)])
            parent_k = {(cur_wk_s, cur_bk_s): None}
            while q:
                kw, kb = q.popleft()
                if (kw, kb) == (sw_tgt, sb_tgt):
                    break
                rw, fw = kw >> 3, kw & 7
                for dr, df in prc.DIRS_8:
                    nr, nf = rw + dr, fw + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        nkw = nr * 8 + nf
                        if prc.cheb(nkw, kb) >= 2 and (nkw, kb) not in parent_k:
                            parent_k[(nkw, kb)] = (kw, kb)
                            q.append((nkw, kb))
                rb, fb = kb >> 3, kb & 7
                for dr, df in prc.DIRS_8:
                    nr, nf = rb + dr, fb + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        nkb = nr * 8 + nf
                        if prc.cheb(kw, nkb) >= 2 and (kw, nkb) not in parent_k:
                            parent_k[(kw, nkb)] = (kw, kb)
                            q.append((kw, nkb))
            king_path = []
            cur_k = (sw_tgt, sb_tgt)
            while cur_k is not None:
                king_path.append(cur_k)
                cur_k = parent_k[cur_k]
            king_path.reverse()

            def _clear_kto_only(kc: bool, kt: int, extra_forb: set[int] | None = None, actual_only: bool = False) -> bool:
                kf_cur = board.king(kc)
                ko_cur = board.king(not kc)
                exf = extra_forb or set()
                for _pass in range(25):
                    p_kto = board.piece_at(kt)
                    if p_kto is not None:
                        try:
                            safe_evacuate_piece(kt, {kt, kf_cur, ko_cur} | exf, keep_fixed={kf_cur, kt, ko_cur} | exf)
                        except RuntimeError:
                            return False
                    atk_list = []
                    occ_k = board.occupied
                    for sq in range(64):
                        p = board.piece_at(sq)
                        if p is None or p.piece_type == chess.KING:
                            continue
                        pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
                        if p.color != kc:
                            if prc.attacks_pt(pt, sq, kt):
                                if not actual_only or pt == 4 or (BETWEEN_MASK[sq][kt] & occ_k) == 0:
                                    atk_list.append((sq, pt, False))
                        elif pt != 4 and prc.attacks_pt(pt, sq, ko_cur):
                            if (BETWEEN_MASK[sq][ko_cur] & occ_k) == (1 << kf_cur) and not ((BETWEEN_MASK[sq][ko_cur] >> kt) & 1):
                                atk_list.append((sq, pt, True))
                    if not atk_list and board.piece_at(kt) is None:
                        return True
                    if not atk_list:
                        continue
                    moved_any_atk = False
                    for sq, pt, is_disc in atk_list:
                        if is_disc:
                            bad_dsts = {kt, kf_cur, ko_cur} | exf | {
                                s for s in range(64) if prc.attacks_pt(pt, s, ko_cur)
                            }
                            fa = (kc, {ko_cur})
                        else:
                            bad_dsts = {kt, kf_cur, ko_cur} | exf | {
                                s for s in range(64) if prc.attacks_pt(pt, s, kt) or prc.attacks_pt(pt, s, kf_cur) or any(prc.attacks_pt(pt, s, e) for e in exf)
                            }
                            fa = (not kc, {kt, kf_cur} | exf)
                        try:
                            safe_evacuate_piece(sq, bad_dsts, keep_fixed={kf_cur, kt, ko_cur} | exf, forb_atk=fa)
                            moved_any_atk = True
                            break
                        except RuntimeError:
                            continue
                    if not moved_any_atk:
                        if not actual_only:
                            return _clear_kto_only(kc, kt, extra_forb, actual_only=True)
                        return False
                ok_res = (
                    board.piece_at(kt) is None
                    and not any(
                        board.piece_at(sq) is not None
                        and board.piece_at(sq).color != kc
                        and board.piece_at(sq).piece_type != chess.KING
                        and prc.attacks_pt(
                            CHESS_TO_PT.get(board.piece_at(sq).piece_type, 2 if prc.is_light(sq) else 3),
                            sq,
                            kt,
                        )
                        and (not actual_only or board.piece_at(sq).piece_type == chess.KNIGHT or (BETWEEN_MASK[sq][kt] & board.occupied) == 0)
                        for sq in range(64)
                    )
                )
                if not ok_res and not actual_only:
                    return _clear_kto_only(kc, kt, extra_forb, actual_only=True)
                return ok_res

            def _move_k_step(kc: bool, kt: int) -> bool:
                kf_cur = board.king(kc)
                ko_cur = board.king(not kc)
                pass_turn_safely(kc, {kf_cur, kt, ko_cur}, avoid_attacking=kt)
                if board.king(not kc) != ko_cur or board.king(kc) != kf_cur or prc.cheb(kt, board.king(not kc)) < 2:
                    return False
                mv_fk = chess.Move(kf_cur, kt)
                if mv_fk not in board.legal_moves or board.is_capture(mv_fk):
                    return False
                board.push(mv_fk)
                dc = board.is_check()
                board.pop()
                if dc:
                    return False
                push_mv(mv_fk)
                return True

            for idx_k in range(len(king_path) - 1):
                kw0, kb0 = king_path[idx_k]
                kw1, kb1 = king_path[idx_k + 1]
                moving_w = (kw1 != kw0)
                k_from = kw0 if moving_w else kb0
                k_to = kw1 if moving_w else kb1
                k_opp = kb0 if moving_w else kw0
                k_color = chess.WHITE if moving_w else chess.BLACK

                if not _clear_kto_only(k_color, k_to):
                    # Try sidestepping k_from 1 square so trapped attacker of k_to can move without checking k_from
                    kr0, kf0 = k_from >> 3, k_from & 7
                    side_cands = []
                    for dr, df in prc.DIRS_8:
                        nr, nf = kr0 + dr, kf0 + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            ktmp = nr * 8 + nf
                            nxt_pair = (ktmp, k_opp) if moving_w else (k_opp, ktmp)
                            if ktmp != k_to and prc.cheb(ktmp, k_opp) >= 2 and nxt_pair not in vis_k_states:
                                side_cands.append(
                                    (
                                        0 if board.piece_at(ktmp) is None else 1,
                                        len(board.attackers(not k_color, ktmp)),
                                        prc.cheb(ktmp, k_to),
                                        ktmp,
                                    )
                                )
                    side_cands.sort()
                    sidestepped = False
                    for _, _, _, ktmp in side_cands:
                        if _clear_kto_only(k_color, ktmp) and _move_k_step(k_color, ktmp):
                            _clear_kto_only(k_color, k_to, extra_forb={k_from})
                            sidestepped = True
                            break
                    if sidestepped:
                        break
                    raise AssertionError(f"Failed to clear check on {sq_name(k_to)}")

                if not _move_k_step(k_color, k_to):
                    break

    assert board.king(chess.WHITE) == sw_tgt and board.king(chess.BLACK) == sb_tgt

    # Ensure every piece lies in A_c(pt; sw_tgt, sb_tgt) (no hidden ray attacks through blockers!)
    for _clean in range(30):
        bad_sq = None
        for sq in range(64):
            p = board.piece_at(sq)
            if p is None or p.piece_type == chess.KING:
                continue
            pt = CHESS_TO_PT.get(p.piece_type, 2 if prc.is_light(sq) else 3)
            opp_k = sb_tgt if p.color == chess.WHITE else sw_tgt
            if prc.attacks_pt(pt, sq, opp_k):
                bad_sq = (sq, pt, opp_k)
                break
        if bad_sq is None:
            break
        sq, pt, opp_k = bad_sq
        bad_dsts = {sw_tgt, sb_tgt} | {s for s in range(64) if prc.attacks_pt(pt, s, opp_k)}
        safe_evacuate_piece(sq, bad_dsts)

    # ---- Stage 1D-2: Hub Assembly -> H(sigma) ----
    pcs_now = extract_pieces()
    assert counts_from_pieces(pcs_now) == counts_by_cpt, f"Counts mismatch before hub assembly: {counts_from_pieces(pcs_now)} != {counts_by_cpt}"
    hub_dict = {sq: (c, pt) for c, pt, sq in hub}
    if pcs_now != hub_dict:
        eng = Design1BEngine(sw_tgt, sb_tgt, pcs_now, board.turn == chess.WHITE)
        expand_sanctuary(eng)
        assemble_hub(eng, hub)
        for u, v in eng.moves:
            push_mv(chess.Move(u, v))
    assert extract_pieces() == hub_dict

    # ---- Stage 1D-3: Exact stm_H Alignment via 5-Ply Triangulation ----
    if (board.turn == chess.WHITE) != target_stm_H:
        # Currently board.turn == (not target_stm_H). We need an ODD number of plies returning to H(sigma),
        # i.e. a 3-cycle x -> y -> z -> x by color `c_need = not target_stm_H` interleaved with 2-ply opp wiggle!
        c_need = not target_stm_H
        occ = board.occupied
        aligned = False

        # Strategy A: 5-ply slider 3-cycle (u -> v -> w -> u) of color c_need + opp wiggle (b -> bp -> b)
        aw_c = [prc.get_allowed_mask(sw_tgt, sb_tgt, pt, c_need) for pt in range(5)]
        aw_o = [prc.get_allowed_mask(sw_tgt, sb_tgt, pt, not c_need) for pt in range(5)]
        for u in range(64):
            pu = board.piece_at(u)
            if pu is None or pu.color != c_need or pu.piece_type in (chess.KING, chess.KNIGHT):
                continue
            pt = CHESS_TO_PT.get(pu.piece_type, 2 if prc.is_light(u) else 3)
            # Find 2 empty squares (v, w) forming a legal 3-cycle u -> v -> w -> u
            cands = []
            r, f = u >> 3, u & 7
            dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    s = nr * 8 + nf
                    if (occ >> s) & 1:
                        break
                    if (aw_c[pt] >> s) & 1:
                        cands.append(s)
                    nr += dr
                    nf += df
            # Try pairs (v, w) in cands
            for v in cands:
                for w in cands:
                    if v == w:
                        continue
                    # Check w -> u and v -> w are legal (collinear/diagonal and clear ray!)
                    if pt == 1 and (v >> 3) != (w >> 3) and (v & 7) != (w & 7):
                        continue
                    if pt in (2, 3) and abs((v >> 3) - (w >> 3)) != abs((v & 7) - (w & 7)):
                        continue
                    if pt == 0:
                        dr, df = abs((v >> 3) - (w >> 3)), abs((v & 7) - (w & 7))
                        if not (dr == 0 or df == 0 or dr == df):
                            continue
                    if BETWEEN_MASK[v][w] & occ:
                        continue
                    # Find opp wiggle (b -> bp -> b) avoiding {u, v, w} and rays!
                    forb = (1 << u) | (1 << v) | (1 << w) | BETWEEN_MASK[u][v] | BETWEEN_MASK[v][w] | BETWEEN_MASK[w][u]
                    for b in range(64):
                        pb_p = board.piece_at(b)
                        if pb_p is None or pb_p.color == c_need or pb_p.piece_type == chess.KING:
                            continue
                        bpt = CHESS_TO_PT.get(pb_p.piece_type, 2 if prc.is_light(b) else 3)
                        br, bf = b >> 3, b & 7
                        b_dirs = prc.KNIGHT_DIRS if bpt == 4 else (prc.DIRS_8 if bpt == 0 else (prc.DIRS_ORTH if bpt == 1 else prc.DIRS_DIAG))
                        for dr, df in b_dirs:
                            nr, nf = br + dr, bf + df
                            if 0 <= nr < 8 and 0 <= nf < 8:
                                bp = nr * 8 + nf
                                if not ((occ >> bp) & 1) and not ((forb >> bp) & 1) and ((aw_o[bpt] >> bp) & 1):
                                    push_mv(chess.Move(u, v))
                                    push_mv(chess.Move(b, bp))
                                    push_mv(chess.Move(v, w))
                                    push_mv(chess.Move(bp, b))
                                    push_mv(chess.Move(w, u))
                                    aligned = True
                                    break
                        if aligned:
                            break
                    if aligned:
                        break
                if aligned:
                    break
            if aligned:
                break

        # Strategy B: Odd-length King walk (L = 3, 5, 7, ...) of either king + other side's 2-ply toggle pairs
        if not aligned:
            for walk_color in (c_need, not c_need):
                k_sq = board.king(walk_color)
                opp_k_sq = board.king(not walk_color)
                safe_king_sqs = {k_sq}
                for s in range(64):
                    if not ((occ >> s) & 1) and prc.cheb(s, opp_k_sq) >= 2 and not board.is_attacked_by(not walk_color, s):
                        safe_king_sqs.add(s)

                # BFS on (sq, parity) for shortest odd walk k_sq -> ... -> k_sq
                q_kb = deque([(k_sq, 0)])
                par_kb = {(k_sq, 0): None}
                odd_walk = None
                while q_kb:
                    sq_cur, p_cur = q_kb.popleft()
                    r0, f0 = sq_cur >> 3, sq_cur & 7
                    np_par = p_cur ^ 1
                    for dr, df in prc.DIRS_8:
                        nr, nf = r0 + dr, f0 + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            nxt = nr * 8 + nf
                            if nxt not in safe_king_sqs:
                                continue
                            if nxt == k_sq and np_par == 1:
                                w_rev = [k_sq]
                                st_c = (sq_cur, p_cur)
                                while st_c is not None:
                                    w_rev.append(st_c[0])
                                    st_c = par_kb[st_c]
                                odd_walk = w_rev[::-1]
                                break
                            if (nxt, np_par) not in par_kb:
                                par_kb[(nxt, np_par)] = (sq_cur, p_cur)
                                q_kb.append((nxt, np_par))
                    if odd_walk is not None:
                        break

                if odd_walk is not None:
                    walk_set = set(odd_walk)
                    opp_moves = []
                    for b in range(64):
                        pb_p = board.piece_at(b)
                        if pb_p is None or pb_p.color == walk_color:
                            continue
                        if pb_p.piece_type == chess.KING:
                            kr, kf = b >> 3, b & 7
                            for dr, df in prc.DIRS_8:
                                nr, nf = kr + dr, kf + df
                                if 0 <= nr < 8 and 0 <= nf < 8:
                                    bp = nr * 8 + nf
                                    if not ((occ >> bp) & 1) and bp not in walk_set:
                                        if all(prc.cheb(bp, ws) >= 2 for ws in walk_set) and not board.is_attacked_by(walk_color, bp):
                                            opp_moves.append((b, bp))
                        else:
                            bpt = CHESS_TO_PT.get(pb_p.piece_type, 2 if prc.is_light(b) else 3)
                            br, bf = b >> 3, b & 7
                            b_dirs = prc.KNIGHT_DIRS if bpt == 4 else (prc.DIRS_8 if bpt == 0 else (prc.DIRS_ORTH if bpt == 1 else prc.DIRS_DIAG))
                            for dr, df in b_dirs:
                                nr, nf = br + dr, bf + df
                                while 0 <= nr < 8 and 0 <= nf < 8:
                                    bp = nr * 8 + nf
                                    if (occ >> bp) & 1:
                                        break
                                    if bp not in walk_set and all(not prc.attacks_pt(bpt, bp, ws) for ws in walk_set):
                                        if (bpt != 2 or prc.is_light(bp)) and (bpt != 3 or not prc.is_light(bp)):
                                            opp_moves.append((b, bp))
                                    if bpt == 4:
                                        break
                                    nr += dr
                                    nf += df
                        for b, bp in opp_moves:
                            L = len(odd_walk) - 1
                            assert L % 2 == 1
                            seq = []
                            sim_b = board.copy(stack=False)
                            ok_seq = True
                            if walk_color == c_need:
                                for wi in range(L):
                                    m1 = chess.Move(odd_walk[wi], odd_walk[wi + 1])
                                    if m1 not in sim_b.legal_moves:
                                        ok_seq = False
                                        break
                                    sim_b.push(m1)
                                    seq.append(m1)
                                    if sim_b.is_check():
                                        ok_seq = False
                                        break
                                    if wi < L - 1:
                                        m2 = chess.Move(b, bp) if wi % 2 == 0 else chess.Move(bp, b)
                                        if m2 not in sim_b.legal_moves:
                                            ok_seq = False
                                            break
                                        sim_b.push(m2)
                                        seq.append(m2)
                                        if sim_b.is_check():
                                            ok_seq = False
                                            break
                            else:
                                for wi in range(L):
                                    m2 = chess.Move(b, bp) if wi % 2 == 0 else chess.Move(bp, b)
                                    if m2 not in sim_b.legal_moves:
                                        ok_seq = False
                                        break
                                    sim_b.push(m2)
                                    seq.append(m2)
                                    if sim_b.is_check():
                                        ok_seq = False
                                        break
                                    m1 = chess.Move(odd_walk[wi], odd_walk[wi + 1])
                                    if m1 not in sim_b.legal_moves:
                                        ok_seq = False
                                        break
                                    sim_b.push(m1)
                                    seq.append(m1)
                                    if sim_b.is_check():
                                        ok_seq = False
                                        break
                                if ok_seq:
                                    m2 = chess.Move(bp, b)
                                    if m2 not in sim_b.legal_moves:
                                        ok_seq = False
                                    else:
                                        sim_b.push(m2)
                                        seq.append(m2)
                                        if sim_b.is_check():
                                            ok_seq = False
                            if ok_seq:
                                for m in seq:
                                    push_mv(m)
                                aligned = True
                                break
                        opp_moves.clear()
                        if aligned:
                            break
                if aligned:
                    break

        # Strategy C: Unslot opp pieces blocking k_need's 3-cycle, do 5-ply King triangulation, re-slot!
        if not aligned:
            raise RuntimeError(f"5-ply triangulation failed on H(sigma) {board.fen()}")

    assert (board.turn == chess.WHITE) == target_stm_H
    assert board.castling_rights == 0 and board.ep_square is None
    assert " ".join(board.fen().split()[:4]) == d1_fen_from_state(sw_tgt, sb_tgt, hub_dict, target_stm_H)
    return moves


# ============================================================================
# End-to-End Proof-Game Solver & Strict python-chess Verifier
# ============================================================================
def solve_position(family: str, sample: dict) -> dict:
    """
    Given `family in ('F0', 'F2', 'F2+')` and `sample` dict (`sw, sb, stm, pieces`),
    constructs the complete UCI move sequence `S_0 -> H(sigma, stm_H) -> X` and verifies
    every single ply in `python-chess`.
    """
    sw, sb, pieces, stm_is_w = pieces_from_sample(sample)
    target_d1 = d1_fen_from_state(sw, sb, pieces, stm_is_w)

    if family == "F0":
        assert is_valid_F0(sw, sb, pieces), f"Sample failed F0 predicate: {target_d1}"
        fwd_p2, stm_H = solve_phase2_disassembly(sw, sb, pieces, stm_is_w)
        tail_moves = []
    elif family == "F2":
        assert is_valid_F2(sw, sb, pieces), f"Sample failed F2 predicate: {target_d1}"
        fwd_p2, stm_H = solve_phase2_disassembly(sw, sb, pieces, stm_is_w)
        tail_moves = []
    elif family == "F2+":
        assert stm_is_w is False, "F2+ requires stm == BLACK"
        pred = find_valid_F2p_predecessor(sw, sb, pieces)
        assert pred is not None, f"Sample failed F2+ predicate: {target_d1}"
        sq_star, pt_star, v, y_pieces = pred
        fwd_p2, stm_H = solve_phase2_disassembly(sw, sb, y_pieces, True)
        tail_moves = [move_uci(v, sq_star)]
    else:
        raise ValueError(f"Unknown family {family}")

    cnts = counts_from_pieces(pieces)
    p1_moves = solve_phase1(sw, sb, cnts, stm_H)
    all_moves = p1_moves + fwd_p2 + tail_moves

    # Strict independent replay verification in python-chess
    board = chess.Board()
    for ply, uci in enumerate(all_moves):
        assert uci not in ("--", "Z0", "0000", "@@@@") and len(uci) in (4, 5), f"Null/bad token {uci} at ply {ply}"
        mv = chess.Move.from_uci(uci)
        assert mv != chess.Move.null(), f"Null move at ply {ply}"
        assert mv in board.legal_moves and board.is_legal(mv), f"Illegal move {uci} at ply {ply} on {board.fen()}"
        board.push(mv)

    d1_actual = " ".join(board.fen().split()[:4])
    assert d1_actual == target_d1, f"FEN mismatch: got {d1_actual} != target {target_d1}"
    assert board.castling_rights == 0 and board.ep_square is None
    if family in ("F0", "F2"):
        assert not board.is_check(), f"Unexpected check in {family}: {d1_actual}"
    else:
        assert board.turn == chess.BLACK and board.is_check() and len(board.checkers()) == 1, f"Bad check state in F2+: {d1_actual}"

    return {
        "family": family,
        "target_d1_fen": target_d1,
        "sw": sw,
        "sb": sb,
        "stm": "w" if stm_is_w else "b",
        "n_pieces": len(pieces),
        "p1_plies": len(p1_moves),
        "p2_plies": len(fwd_p2) + len(tail_moves),
        "total_plies": len(all_moves),
        "moves_uci": all_moves,
    }
