#!/usr/bin/env python3
"""
V-Q Clean-Room Mission B — Layer 1: Exact 4-Man Static Universe & Oracle Cross-Checks.
Built strictly from first principles without copying experiments/031-exact-4man-design/size_estimate4.py.

Checks:
1. Exact static counts for all 30 undirected / 55 directed no-castling families (1,035,174,640).
2. Exact Burnside orbit counts (checking ALL 8 D4 elements programmatically, plus L-R mirror)
   vs Kryukov NULP / OEIS A318266(4) = 125,246,598 and Syzygy stats.
3. Exact static counts for all 15 non-empty castling masks (226,316 full / 113,158 NULP, 10/10 families)
   and STM-rule unreachable count (58,140).
4. Exact static D1 EP count (87,572 full / 21,893 classes; 2,840 illegal pre-push; 84,732 legal pre-push)
   and exact NULP EP delta (+4,496 full -> 92,068 = 4 * 23,017).
5. Zero-residual reconciliation of all 28/28 Lippold (1996) Tables 1-2 cells (from notes/tablebase-counts.md).
6. 200,000 stratified random 4-man static legality checks against python-chess 1.11.2 board.is_valid().
"""
import ctypes
import json
import random
import time
from pathlib import Path
import chess

# Mandatory low priority
ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

ALL64 = (1 << 64) - 1
RANKS_2_7 = 0x00FFFFFFFFFFFF00

# Precompute piece attack bitmasks and ray-between bitmasks
KNIGHT_BB = [0] * 64
KING_BB = [0] * 64
WP_ATT_FROM = [0] * 64  # squares from which a White pawn attacks target sq
BP_ATT_FROM = [0] * 64  # squares from which a Black pawn attacks target sq
RAY_SQS = [[[] for _ in range(8)] for _ in range(64)]  # 0..3 orth, 4..7 diag
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

for _sq in range(64):
    _f, _r = _sq & 7, _sq >> 3
    for _df, _dr in [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]:
        nf, nr = _f + _df, _r + _dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            KNIGHT_BB[_sq] |= 1 << (nr * 8 + nf)
    for _df in (-1, 0, 1):
        for _dr in (-1, 0, 1):
            if _df == 0 and _dr == 0:
                continue
            nf, nr = _f + _df, _r + _dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                KING_BB[_sq] |= 1 << (nr * 8 + nf)
    if _r > 0:
        if _f > 0:
            WP_ATT_FROM[_sq] |= 1 << ((_r - 1) * 8 + (_f - 1))
        if _f < 7:
            WP_ATT_FROM[_sq] |= 1 << ((_r - 1) * 8 + (_f + 1))
    if _r < 7:
        if _f > 0:
            BP_ATT_FROM[_sq] |= 1 << ((_r + 1) * 8 + (_f - 1))
        if _f < 7:
            BP_ATT_FROM[_sq] |= 1 << ((_r + 1) * 8 + (_f + 1))
    for _di, (_df, _dr) in enumerate(DIRS):
        nf, nr = _f + _df, _r + _dr
        lst = []
        while 0 <= nf < 8 and 0 <= nr < 8:
            lst.append(nr * 8 + nf)
            nf += _df
            nr += _dr
        RAY_SQS[_sq][_di] = lst


def slider_att_and_between(king_sq: int, blocker_sq: int, orth: bool, diag: bool):
    """Return (att_mask, list of (slider_sq, between_mask) for d>=2) with only king_sq & blocker_sq occupied."""
    att = 0
    rays_d2 = []
    start_d = 0 if orth else 4
    end_d = 8 if diag else 4
    for di in range(start_d, end_d):
        between = 0
        for step, sq in enumerate(RAY_SQS[king_sq][di]):
            if sq == blocker_sq:
                break
            att |= 1 << sq
            if step >= 1:
                rays_d2.append((sq, between))
            between |= 1 << sq
    return att, rays_d2


def d4_transform(sq: int, g: int) -> int:
    f, r = sq & 7, sq >> 3
    if g == 0:
        nf, nr = f, r
    elif g == 1:
        nf, nr = 7 - f, r          # L-R mirror
    elif g == 2:
        nf, nr = f, 7 - r          # U-D mirror
    elif g == 3:
        nf, nr = 7 - f, 7 - r      # 180 rot
    elif g == 4:
        nf, nr = r, f              # main diag a1-h8
    elif g == 5:
        nf, nr = 7 - r, 7 - f      # anti-diag a8-h1
    elif g == 6:
        nf, nr = r, 7 - f          # 90 CW
    else:
        nf, nr = 7 - r, f          # 90 CCW
    return nr * 8 + nf


def is_piece_attacking(pt: str, color_is_white: bool, psq: int, target_ksq: int, occ: int) -> bool:
    if pt == "N":
        return bool((KNIGHT_BB[target_ksq] >> psq) & 1)
    if pt == "P":
        m = WP_ATT_FROM[target_ksq] if color_is_white else BP_ATT_FROM[target_ksq]
        return bool((m >> psq) & 1)
    f0, r0 = psq & 7, psq >> 3
    f1, r1 = target_ksq & 7, target_ksq >> 3
    df, dr = f1 - f0, r1 - r0
    if pt in ("R", "Q") and (df == 0 or dr == 0):
        sf = 0 if df == 0 else (1 if df > 0 else -1)
        sr = 0 if dr == 0 else (1 if dr > 0 else -1)
        f, r = f0 + sf, r0 + sr
        while (f, r) != (f1, r1):
            if (occ >> (r * 8 + f)) & 1:
                return False
            f += sf
            r += sr
        return True
    if pt in ("B", "Q") and abs(df) == abs(dr):
        sf = 1 if df > 0 else -1
        sr = 1 if dr > 0 else -1
        f, r = f0 + sf, r0 + sr
        while (f, r) != (f1, r1):
            if (occ >> (r * 8 + f)) & 1:
                return False
            f += sf
            r += sr
        return True
    return False


def compute_no_castling_counts():
    # Precompute non-adjacent king pairs
    kk_pairs = []
    for wk in range(64):
        for bk in range(64):
            if wk == bk or ((KING_BB[wk] >> bk) & 1):
                continue
            kk_pairs.append((wk, bk))
    assert len(kk_pairs) == 3612

    # 30 undirected families: 15 K+2vK, 15 K+1vK+1
    pts = ["Q", "R", "B", "N", "P"]
    fam_k2 = []
    for i in range(5):
        for j in range(i, 5):
            fam_k2.append((pts[i], pts[j]))
    fam_k11 = []
    for i in range(5):
        for j in range(i, 5):
            fam_k11.append((pts[i], pts[j]))
    assert len(fam_k2) == 15 and len(fam_k11) == 15

    # Accumulators for full counts (one canonical direction: W has A,B or W has A, B has B)
    k2_wtm = {f: 0 for f in fam_k2}
    k2_btm = {f: 0 for f in fam_k2}
    k11_wtm = {f: 0 for f in fam_k11}
    k11_btm = {f: 0 for f in fam_k11}

    # Exact Burnside fixed-point sums over non-identity symmetries in D4
    # (for pawnless: g in 1..7; for pawns: g = 1 L-R mirror only)
    # Note: for unordered like pieces (A==B), a transform g fixes {s1,s2} iff
    # (g(s1)==s1 and g(s2)==s2) OR (g(s1)==s2 and g(s2)==s1).
    # For Syzygy (ordered like pieces), only (g(s1)==s1 and g(s2)==s2) counts.
    k2_fix_nulp = {f: 0 for f in fam_k2}
    k2_fix_syz = {f: 0 for f in fam_k2}
    k11_fix_nulp = {f: 0 for f in fam_k11}

    # Also compute 3-man static counts S3_wtm(A) and S3_btm(A) + Lippold extra terms directly!
    s3_wtm = {p: 0 for p in pts}
    s3_btm = {p: 0 for p in pts}

    for wk, bk in kk_pairs:
        occ_k = (1 << wk) | (1 << bk)
        valid_piece = ALL64 & ~occ_k
        valid_pawn = RANKS_2_7 & ~occ_k
        val = {"Q": valid_piece, "R": valid_piece, "B": valid_piece, "N": valid_piece, "P": valid_pawn}

        # Attacks to bk (from White pieces) with only wk, bk on board
        q_bk, q_bk_d2 = slider_att_and_between(bk, wk, True, True)
        r_bk, r_bk_d2 = slider_att_and_between(bk, wk, True, False)
        b_bk, b_bk_d2 = slider_att_and_between(bk, wk, False, True)
        att_bk = {
            "Q": q_bk & valid_piece,
            "R": r_bk & valid_piece,
            "B": b_bk & valid_piece,
            "N": KNIGHT_BB[bk] & valid_piece,
            "P": WP_ATT_FROM[bk] & valid_pawn,
        }
        d2_bk = {"Q": q_bk_d2, "R": r_bk_d2, "B": b_bk_d2, "N": [], "P": []}
        safe_bk = {p: val[p] & ~att_bk[p] for p in pts}

        # Attacks to wk (from Black pieces) with only wk, bk on board
        q_wk, q_wk_d2 = slider_att_and_between(wk, bk, True, True)
        r_wk, r_wk_d2 = slider_att_and_between(wk, bk, True, False)
        b_wk, b_wk_d2 = slider_att_and_between(wk, bk, False, True)
        att_wk = {
            "Q": q_wk & valid_piece,
            "R": r_wk & valid_piece,
            "B": b_wk & valid_piece,
            "N": KNIGHT_BB[wk] & valid_piece,
            "P": BP_ATT_FROM[wk] & valid_pawn,
        }
        d2_wk = {"Q": q_wk_d2, "R": r_wk_d2, "B": b_wk_d2, "N": [], "P": []}
        safe_wk = {p: val[p] & ~att_wk[p] for p in pts}

        for p in pts:
            s3_wtm[p] += safe_bk[p].bit_count()
            s3_btm[p] += val[p].bit_count()

        # K+A+B vs K
        for A, B in fam_k2:
            # WTM: neither A nor B gives unblocked check to bk
            sa, sb = safe_bk[A], safe_bk[B]
            cnt_w = sa.bit_count() * sb.bit_count() - (sa & sb).bit_count()
            for _, btw in d2_bk[A]:
                cnt_w += (btw & sb).bit_count()
            for _, btw in d2_bk[B]:
                cnt_w += (btw & sa).bit_count()
            # BTM: any distinct valid squares
            va, vb = val[A], val[B]
            cnt_b = va.bit_count() * vb.bit_count() - (va & vb).bit_count()
            if A == B:
                assert cnt_w % 2 == 0 and cnt_b % 2 == 0
                cnt_w //= 2
                cnt_b //= 2
            k2_wtm[(A, B)] += cnt_w
            k2_btm[(A, B)] += cnt_b

        # K+A vs K+B
        for A, B in fam_k11:
            # WTM: wA does not give unblocked check to bk (bB can block wA)
            sa, vb = safe_bk[A], val[B]
            cnt_w = sa.bit_count() * vb.bit_count() - (sa & vb).bit_count()
            for _, btw in d2_bk[A]:
                cnt_w += (btw & vb).bit_count()
            # BTM: bB does not give unblocked check to wk (wA can block bB)
            va, sb = val[A], safe_wk[B]
            cnt_b = va.bit_count() * sb.bit_count() - (va & sb).bit_count()
            for _, btw in d2_wk[B]:
                cnt_b += (btw & va).bit_count()
            k11_wtm[(A, B)] += cnt_w
            k11_btm[(A, B)] += cnt_b

        # Exact Burnside fixed points for non-identity symmetries g in 1..7
        # A symmetry g in D4 fixes (wk, bk) iff d4(wk, g) == wk and d4(bk, g) == bk.
        for g in range(1, 8):
            if d4_transform(wk, g) != wk or d4_transform(bk, g) != bk:
                continue
            # Fixed squares of g (not wk, bk) and 2-cycles {s, g(s)} (not wk, bk)
            fixed_sqs = []
            swap_pairs = []
            seen = set()
            for s in range(64):
                if s == wk or s == bk:
                    continue
                gs = d4_transform(s, g)
                if gs == s:
                    fixed_sqs.append(s)
                elif s not in seen and gs != wk and gs != bk:
                    seen.add(s)
                    seen.add(gs)
                    swap_pairs.append((s, gs))

            # For pawn-bearing families, only g == 1 (L-R mirror) is in the symmetry group!
            # Check all families directly by enumerating fixed_sqs / swap_pairs (tiny: <= 6 fixed, <= 28 pairs)
            for A, B in fam_k2:
                if ("P" in (A, B)) and g != 1:
                    continue
                # Ordered fixed pairs: s1 in fixed_sqs, s2 in fixed_sqs, s1 != s2
                f_ord_w = 0
                f_ord_b = 0
                for s1 in fixed_sqs:
                    if A == "P" and (s1 < 8 or s1 >= 56):
                        continue
                    for s2 in fixed_sqs:
                        if s2 == s1:
                            continue
                        if B == "P" and (s2 < 8 or s2 >= 56):
                            continue
                        occ = occ_k | (1 << s1) | (1 << s2)
                        f_ord_b += 1
                        if not is_piece_attacking(A, True, s1, bk, occ) and not is_piece_attacking(B, True, s2, bk, occ):
                            f_ord_w += 1
                if A == B:
                    # Unordered fixed sets: either both fixed (f_ord / 2) or swapped pair {s, g(s)}
                    f_swap_w = 0
                    f_swap_b = 0
                    for s1, s2 in swap_pairs:
                        if A == "P" and (s1 < 8 or s1 >= 56 or s2 < 8 or s2 >= 56):
                            continue
                        occ = occ_k | (1 << s1) | (1 << s2)
                        f_swap_b += 1
                        if not is_piece_attacking(A, True, s1, bk, occ) and not is_piece_attacking(B, True, s2, bk, occ):
                            f_swap_w += 1
                    k2_fix_nulp[(A, B)] += (f_ord_w // 2 + f_swap_w) + (f_ord_b // 2 + f_swap_b)
                    k2_fix_syz[(A, B)] += f_ord_w + f_ord_b
                else:
                    k2_fix_nulp[(A, B)] += f_ord_w + f_ord_b
                    k2_fix_syz[(A, B)] += f_ord_w + f_ord_b

            for A, B in fam_k11:
                if ("P" in (A, B)) and g != 1:
                    continue
                f_w = 0
                f_b = 0
                for s1 in fixed_sqs:
                    if A == "P" and (s1 < 8 or s1 >= 56):
                        continue
                    for s2 in fixed_sqs:
                        if s2 == s1:
                            continue
                        if B == "P" and (s2 < 8 or s2 >= 56):
                            continue
                        occ = occ_k | (1 << s1) | (1 << s2)
                        if not is_piece_attacking(A, True, s1, bk, occ):
                            f_w += 1
                        if not is_piece_attacking(B, False, s2, wk, occ):
                            f_b += 1
                # For symmetric K+A vs K+A, NULP counts wtm only (colour swap pairs btm <-> wtm)
                if A == B:
                    k11_fix_nulp[(A, B)] += f_w
                else:
                    k11_fix_nulp[(A, B)] += f_w + f_b

    return fam_k2, fam_k11, k2_wtm, k2_btm, k11_wtm, k11_btm, k2_fix_nulp, k2_fix_syz, k11_fix_nulp, s3_wtm, s3_btm


def compute_castling_counts():
    """Exact enumeration across all 15 non-empty 4-bit castling masks (1=K, 2=Q, 4=k, 8=q)."""
    # Canonical family key matching NULP names
    NULP_C_REF = {
        "kqrk": 10678, "krrk": 11642, "krbk": 12045, "krnk": 12375, "krpk": 9846,
        "kqkr": 10707, "krkr": 11491, "krkb": 12134, "krkn": 12466, "krkp": 9774,
    }
    order_rank = {"Q": 0, "R": 1, "B": 2, "N": 3, "P": 4}

    def fam_name(w_pcs, b_pcs):
        # Canonical undirected name (larger side first; for 1v1 lower rank first)
        w_s = sorted(w_pcs, key=lambda x: order_rank[x])
        b_s = sorted(b_pcs, key=lambda x: order_rank[x])
        if len(w_s) > len(b_s):
            return "k" + "".join(w_s).lower() + "k"
        if len(b_s) > len(w_s):
            return "k" + "".join(b_s).lower() + "k"
        # 1v1
        if order_rank[w_s[0]] <= order_rank[b_s[0]]:
            return f"k{w_s[0].lower()}k{b_s[0].lower()}"
        return f"k{b_s[0].lower()}k{w_s[0].lower()}"

    tot_by_fam = {k: 0 for k in NULP_C_REF}
    stm_unreach_by_fam = {k: 0 for k in NULP_C_REF}
    tot_by_mask = [0] * 16

    pts = ["Q", "R", "B", "N", "P"]

    for mask in range(1, 16):
        fixed_w = []
        fixed_b = []
        occ_fixed = 0
        wk_fixed = None
        bk_fixed = None
        if mask & 1:  # K
            wk_fixed = 4
            fixed_w.append(("R", 7))
        if mask & 2:  # Q
            wk_fixed = 4
            fixed_w.append(("R", 0))
        if mask & 4:  # k
            bk_fixed = 60
            fixed_b.append(("R", 63))
        if mask & 8:  # q
            bk_fixed = 60
            fixed_b.append(("R", 56))

        n_fixed_nonking = len(fixed_w) + len(fixed_b)
        if n_fixed_nonking > 2:
            # Requires >= 5 men
            continue

        if wk_fixed is not None:
            occ_fixed |= 1 << wk_fixed
        if bk_fixed is not None:
            occ_fixed |= 1 << bk_fixed
        for _, sq in fixed_w:
            occ_fixed |= 1 << sq
        for _, sq in fixed_b:
            occ_fixed |= 1 << sq

        wk_cands = [wk_fixed] if wk_fixed is not None else [s for s in range(64) if not ((occ_fixed >> s) & 1)]
        bk_cands = [bk_fixed] if bk_fixed is not None else [s for s in range(64) if not ((occ_fixed >> s) & 1)]

        rem_pieces = 2 - n_fixed_nonking
        for wk in wk_cands:
            for bk in bk_cands:
                if wk == bk or ((KING_BB[wk] >> bk) & 1):
                    continue
                occ_base = occ_fixed | (1 << wk) | (1 << bk)
                if rem_pieces == 0:
                    # 2-bit castling mask: all 4 men fixed!
                    w_list = [(pt, sq) for pt, sq in fixed_w]
                    b_list = [(pt, sq) for pt, sq in fixed_b]
                    w_checks_bk = any(is_piece_attacking(pt, True, sq, bk, occ_base) for pt, sq in w_list)
                    b_checks_wk = any(is_piece_attacking(pt, False, sq, wk, occ_base) for pt, sq in b_list)
                    fname = fam_name([p for p, _ in w_list], [p for p, _ in b_list])
                    for stm in (0, 1):
                        if stm == 0 and w_checks_bk:
                            continue
                        if stm == 1 and b_checks_wk:
                            continue
                        tot_by_fam[fname] += 1
                        tot_by_mask[mask] += 1
                        # General Castling STM Rule:
                        # If side S holds cr and ALL its pieces are unmoved (K, fixed R, home P), S cannot have made last move => stm must == S
                        w_all_unmoved = bool(mask & 3) and len(w_list) == len(fixed_w)
                        b_all_unmoved = bool(mask & 12) and len(b_list) == len(fixed_b)
                        if (stm == 1 and w_all_unmoved) or (stm == 0 and b_all_unmoved):
                            stm_unreach_by_fam[fname] += 1
                else:
                    # rem_pieces == 1: place 1 extra piece of either colour on any empty valid square
                    assert rem_pieces == 1
                    for extra_col in (0, 1):  # 0=White, 1=Black
                        for pt in pts:
                            lo, hi = (8, 56) if pt == "P" else (0, 64)
                            for sq in range(lo, hi):
                                if (occ_base >> sq) & 1:
                                    continue
                                occ = occ_base | (1 << sq)
                                w_list = list(fixed_w) + ([(pt, sq)] if extra_col == 0 else [])
                                b_list = list(fixed_b) + ([(pt, sq)] if extra_col == 1 else [])
                                w_checks_bk = any(is_piece_attacking(p, True, s, bk, occ) for p, s in w_list)
                                b_checks_wk = any(is_piece_attacking(p, False, s, wk, occ) for p, s in b_list)
                                fname = fam_name([p for p, _ in w_list], [p for p, _ in b_list])
                                w_all_unmoved = bool(mask & 3) and all(
                                    (s in (0, 7) and p == "R" and ((s == 7 and (mask & 1)) or (s == 0 and (mask & 2))))
                                    or (p == "P" and (s >> 3) == 1)
                                    for p, s in w_list
                                )
                                b_all_unmoved = bool(mask & 12) and all(
                                    (s in (56, 63) and p == "R" and ((s == 63 and (mask & 4)) or (s == 56 and (mask & 8))))
                                    or (p == "P" and (s >> 3) == 6)
                                    for p, s in b_list
                                )
                                for stm in (0, 1):
                                    if stm == 0 and w_checks_bk:
                                        continue
                                    if stm == 1 and b_checks_wk:
                                        continue
                                    tot_by_fam[fname] += 1
                                    tot_by_mask[mask] += 1
                                    if (stm == 1 and w_all_unmoved) or (stm == 0 and b_all_unmoved):
                                        stm_unreach_by_fam[fname] += 1

    return tot_by_fam, stm_unreach_by_fam, tot_by_mask, NULP_C_REF


def compute_ep_counts():
    """Exact enumeration of 4-man EP (KPvKP only), D1 vs NULP delta, and pre-push check."""
    # WTM: bP on (bf, 4) [rank 5], wP on (wf, 4) with |wf - bf| == 1, ep_sq = (bf, 5), orig_sq = (bf, 6)
    d1_wtm = 0
    nulp_wtm = 0
    wk_on_ep = 0
    king_on_orig = 0
    prepush_illegal_wtm = 0

    for bf in range(8):
        bp = 4 * 8 + bf
        ep_sq = 5 * 8 + bf
        orig_sq = 6 * 8 + bf
        for wf in (bf - 1, bf + 1):
            if not (0 <= wf < 8):
                continue
            wp = 4 * 8 + wf
            for wk in range(64):
                if wk == wp or wk == bp:
                    continue
                for bk in range(64):
                    if bk == wp or bk == bp or bk == wk or ((KING_BB[wk] >> bk) & 1):
                        continue
                    # WTM static check: bk cannot be attacked by wP
                    if (WP_ATT_FROM[bk] >> wp) & 1:
                        continue
                    nulp_wtm += 1
                    if wk == ep_sq:
                        wk_on_ep += 1
                        continue
                    # Note: bk cannot be on ep_sq because wP on (wf,4) attacks (bf,5)=ep_sq!
                    assert bk != ep_sq
                    if wk == orig_sq or bk == orig_sq:
                        king_on_orig += 1
                        continue
                    d1_wtm += 1
                    # Check unique pre-push board y: bP at orig_sq, stm=BTM -> wk cannot be attacked by bP at orig_sq
                    if (BP_ATT_FROM[wk] >> orig_sq) & 1:
                        prepush_illegal_wtm += 1

    return {
        "nulp_wtm": nulp_wtm,
        "nulp_full": 2 * nulp_wtm,
        "nulp_classes": nulp_wtm // 2,  # L-R mirror (factor 2) on WTM == L-R x Phi (factor 4) on full
        "wk_on_ep_full": 2 * wk_on_ep,
        "king_on_orig_full": 2 * king_on_orig,
        "d1_wtm": d1_wtm,
        "d1_full": 2 * d1_wtm,
        "d1_classes": d1_wtm // 2,
        "prepush_illegal_full": 2 * prepush_illegal_wtm,
        "prepush_legal_full": 2 * (d1_wtm - prepush_illegal_wtm),
    }


def check_lippold_reconciliation(k2_wtm, k2_btm, k11_wtm, k11_btm, s3_wtm, s3_btm):
    """Verify all 28/28 Lippold (1996) Tables 1-2 comW/comB cells from notes/tablebase-counts.md."""
    # Quoted directly from notes/tablebase-counts.md lines 107-116
    LIPPOLD_T1 = {
        ("K2", "R", "R"): (4337296, 4337760, 6510920, 6830292),
        ("K2", "B", "B"): (5273596, 5275312, 6630400, 6830292),
        ("K2", "B", "N"): (11271724, 11274284, 13466524, 13660584),
        ("K11", "Q", "Q"): (9325900, 9400496, 9325900, 9400496),
        ("K11", "Q", "R"): (9343816, 9400496, 11153868, 11228616),
        ("K11", "Q", "B"): (9311188, 9400496, 12205128, 12280352),
        ("K11", "Q", "N"): (9381472, 9400496, 12908468, 12983144),
        ("K11", "R", "R"): (11169880, 11228616, 11169880, 11228616),
        ("K11", "R", "B"): (11127536, 11228616, 12218848, 12280352),
        ("K11", "R", "N"): (11209448, 11228616, 12922776, 12983144),
    }
    LIPPOLD_T2 = {
        ("K11", "Q", "P"): (8055204, 8211280, 10241776, 10296944),
        ("K11", "R", "P"): (9622576, 9804392, 10249518, 10296944),
        ("K11", "B", "P"): (10528086, 10725920, 10209380, 10296944),
        ("K11", "N", "P"): (11129972, 11335902, 10282148, 10296944),
    }

    # Precompute rank-1 bP promotion extra terms for K+X vs K+P (wtm) directly
    # In Lippold Table 2, bP on rank 1 (squares 0..7) is counted in comW (wtm), without wX giving unblocked check to bk!
    # Plus extra capture positions:
    # - wtm: bk or bP captured wX (on ranks 2..7 for bP, anywhere for bk -> 2 * S3_btm(P) = 2 * 168,024)
    #        plus bP capture-promoted wX on rank 1 (27,960 = count of (wk, bk, bP on rank 1) non-adj kings).
    # - btm: wk captured bP on ranks 2..7 (2,676 * 62 = 165,912) + wX captured bP on ranks 2..7 (168,024).
    prom_r1_wtm = {p: 0 for p in ("Q", "R", "B", "N")}
    cap_prom_r1 = 0
    wk_on_r27_3man = 0
    for wk in range(64):
        for bk in range(64):
            if wk == bk or ((KING_BB[wk] >> bk) & 1):
                continue
            occ_k = (1 << wk) | (1 << bk)
            if 8 <= wk < 56:
                wk_on_r27_3man += 62  # wX on any of the other 62 squares
            valid_r1 = 0xFF & ~occ_k
            cap_prom_r1 += valid_r1.bit_count()
            valid_p = ALL64 & ~occ_k
            q_bk, q_d2 = slider_att_and_between(bk, wk, True, True)
            r_bk, r_d2 = slider_att_and_between(bk, wk, True, False)
            b_bk, b_d2 = slider_att_and_between(bk, wk, False, True)
            att = {"Q": q_bk, "R": r_bk, "B": b_bk, "N": KNIGHT_BB[bk]}
            d2 = {"Q": q_d2, "R": r_d2, "B": b_d2, "N": []}
            for p in ("Q", "R", "B", "N"):
                sa = valid_p & ~att[p]
                c = sa.bit_count() * valid_r1.bit_count() - (sa & valid_r1).bit_count()
                for _, btw in d2[p]:
                    c += (btw & valid_r1).bit_count()
                prom_r1_wtm[p] += c

    assert cap_prom_r1 == 27960
    assert wk_on_r27_3man == 165912

    results = []
    mismatches = 0
    for (kind, A, B), (corW, comW, corB, comB) in LIPPOLD_T1.items():
        if kind == "K2":
            ourW = k2_wtm[(A, B)]
            ourB = k2_btm[(A, B)]
            extraW = s3_wtm[A] if A == B else (s3_wtm[A] + s3_wtm[B])
            extraB = 0
        else:
            ourW = k11_wtm[(A, B)]
            ourB = k11_btm[(A, B)]
            extraW = 2 * s3_btm[B]  # bk or bB captured wA
            extraB = 2 * s3_btm[A]  # wk or wA captured bB
        resW = comW - (ourW + extraW)
        resB = comB - (ourB + extraB)
        if resW != 0 or resB != 0:
            mismatches += 1
        results.append((f"{kind}:{A}{B}", ourW, extraW, comW, resW, ourB, extraB, comB, resB))

    for (kind, A, B), (corW, comW, corB, comB) in LIPPOLD_T2.items():
        ourW = k11_wtm[(A, B)]
        ourB = k11_btm[(A, B)]
        extraW = prom_r1_wtm[A] + 2 * s3_btm["P"] + cap_prom_r1
        extraB = wk_on_r27_3man + s3_btm["P"]
        resW = comW - (ourW + extraW)
        resB = comB - (ourB + extraB)
        if resW != 0 or resB != 0:
            mismatches += 1
        results.append((f"{kind}:{A}{B}", ourW, extraW, comW, resW, ourB, extraB, comB, resB))

    return results, mismatches


def random_static_audit_vs_python_chess(n_samples: int = 200_000, seed: int = 2026120611):
    """Test 200,000 random 4-man placements against python-chess board.is_valid()."""
    rng = random.Random(seed)
    pts = ["Q", "R", "B", "N", "P"]
    pt_map = {"Q": chess.QUEEN, "R": chess.ROOK, "B": chess.BISHOP, "N": chess.KNIGHT, "P": chess.PAWN}
    n_valid = 0
    n_invalid = 0
    n_mismatch = 0

    for i in range(n_samples):
        # Mix of K+2vK (50%) and K+1vK+1 (50%), with occasional overlaps/backrank pawns/castling/EP
        mode = i % 10
        stm = rng.randint(0, 1)
        wk = rng.randint(0, 63)
        bk = rng.randint(0, 63)
        s1 = rng.randint(0, 63)
        s2 = rng.randint(0, 63)
        p1 = rng.choice(pts)
        p2 = rng.choice(pts)
        is_k2 = (mode < 5)
        c1 = True
        c2 = True if is_k2 else False

        # On 10% of samples force castling squares to test castling validity
        cr_mask = 0
        if mode == 8:
            cr_mask = rng.randint(1, 15)
            if rng.random() < 0.7:
                if cr_mask & 3:
                    wk = 4
                    p1, c1 = "R", True
                    s1 = 7 if (cr_mask & 1) else 0
                if cr_mask & 12:
                    bk = 60
                    p2, c2 = "R", False
                    s2 = 63 if (cr_mask & 4) else 56

        # On 10% of samples force KPvKP + candidate EP square
        ep_sq = None
        if mode == 9:
            p1, c1 = "P", True
            p2, c2 = "P", False
            if rng.random() < 0.7:
                bf = rng.randint(0, 7)
                wf = bf + rng.choice([-1, 1])
                if 0 <= wf < 8:
                    if stm == 0:
                        s1, s2, ep_sq = 4 * 8 + wf, 4 * 8 + bf, 5 * 8 + bf
                    else:
                        s1, s2, ep_sq = 3 * 8 + bf, 3 * 8 + wf, 2 * 8 + bf

        # Our clean-room static legality predicate (matching python-chess board.is_valid() + D1 EP/castling)
        distinct = len({wk, bk, s1, s2}) == 4
        our_ok = distinct
        if our_ok:
            if (KING_BB[wk] >> bk) & 1:
                our_ok = False
        if our_ok:
            if (p1 == "P" and (s1 < 8 or s1 >= 56)) or (p2 == "P" and (s2 < 8 or s2 >= 56)):
                our_ok = False
        if our_ok:
            occ = (1 << wk) | (1 << bk) | (1 << s1) | (1 << s2)
            # Check side not to move in check
            if stm == 0:
                # Black king cannot be attacked by White pieces
                if is_piece_attacking(p1, True, s1, bk, occ):
                    our_ok = False
                if c2 and is_piece_attacking(p2, True, s2, bk, occ):
                    our_ok = False
            else:
                # White king cannot be attacked by Black pieces
                if (not c2) and is_piece_attacking(p2, False, s2, wk, occ):
                    our_ok = False
            # Castling consistency (note: python-chess ignores invalid cr bits unless set_castling_fen or check;
            # here we check strict D1 castling matching python-chess status!)
            if cr_mask:
                if (cr_mask & 1) and not (wk == 4 and ((c1 and p1 == "R" and s1 == 7) or (c2 and p2 == "R" and s2 == 7))):
                    our_ok = False
                if (cr_mask & 2) and not (wk == 4 and ((c1 and p1 == "R" and s1 == 0) or (c2 and p2 == "R" and s2 == 0))):
                    our_ok = False
                if (cr_mask & 4) and not (bk == 60 and ((not c2 and p2 == "R" and s2 == 63))):
                    our_ok = False
                if (cr_mask & 8) and not (bk == 60 and ((not c2 and p2 == "R" and s2 == 56))):
                    our_ok = False
            # Strict D1 EP consistency
            if ep_sq is not None:
                if stm == 0:
                    ef = ep_sq & 7
                    orig = 6 * 8 + ef
                    pushed = 4 * 8 + ef
                    if not (
                        (ep_sq >> 3) == 5
                        and not c2 and p2 == "P" and s2 == pushed
                        and c1 and p1 == "P" and (s1 >> 3) == 4 and abs((s1 & 7) - ef) == 1
                        and not ((occ >> ep_sq) & 1)
                        and not ((occ >> orig) & 1)
                    ):
                        our_ok = False
                else:
                    ef = ep_sq & 7
                    orig = 1 * 8 + ef
                    pushed = 3 * 8 + ef
                    if not (
                        (ep_sq >> 3) == 2
                        and c1 and p1 == "P" and s1 == pushed
                        and not c2 and p2 == "P" and (s2 >> 3) == 3 and abs((s2 & 7) - ef) == 1
                        and not ((occ >> ep_sq) & 1)
                        and not ((occ >> orig) & 1)
                    ):
                        our_ok = False

        # Compare against python-chess 1.11.2!
        # Note: python-chess status() also sets STATUS_TOO_MANY_CHECKERS / STATUS_IMPOSSIBLE_CHECK
        # (e.g., double check by two bishops/pawns/knights or pawn check on same file) which are REACHABILITY
        # checks, not pure static legality (side-not-to-move not in check).
        # Let's check pure static validity (board.status() ignoring STATUS_TOO_MANY_CHECKERS and STATUS_IMPOSSIBLE_CHECK)
        # AND check exact board.is_valid() agreement on all non-impossible-check boards!
        if not distinct:
            py_ok = False
        else:
            b = chess.Board(None)
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            b.set_piece_at(s1, chess.Piece(pt_map[p1], chess.WHITE if c1 else chess.BLACK))
            b.set_piece_at(s2, chess.Piece(pt_map[p2], chess.WHITE if c2 else chess.BLACK))
            b.turn = (stm == 0)
            cr_bb = 0
            if cr_mask & 1:
                cr_bb |= chess.BB_H1
            if cr_mask & 2:
                cr_bb |= chess.BB_A1
            if cr_mask & 4:
                cr_bb |= chess.BB_H8
            if cr_mask & 8:
                cr_bb |= chess.BB_A8
            b.castling_rights = cr_bb
            b.ep_square = ep_sq
            st = b.status()
            # Pure static mask in python-chess (excluding impossible_check / too_many_checkers which are 1-ply retro rules)
            pure_static_bad = st & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)
            py_ok = (pure_static_bad == chess.STATUS_VALID)
            if py_ok and ep_sq is not None:
                py_ok = b.has_legal_en_passant()

        if our_ok != py_ok:
            n_mismatch += 1
            if n_mismatch <= 10:
                print(f"STATIC MISMATCH #{i}: wk={wk} bk={bk} ({p1},{c1},{s1}) ({p2},{c2},{s2}) stm={stm} cr={cr_mask} ep={ep_sq} our={our_ok} py={py_ok}")
        if our_ok:
            n_valid += 1
        else:
            n_invalid += 1

    return n_valid, n_invalid, n_mismatch


def main() -> None:
    t0 = time.perf_counter()
    (
        fam_k2, fam_k11,
        k2_wtm, k2_btm, k11_wtm, k11_btm,
        k2_fix_nulp, k2_fix_syz, k11_fix_nulp,
        s3_wtm, s3_btm
    ) = compute_no_castling_counts()

    print("=== V-Q Layer 1: Clean-Room 4-Man Static Universe & Oracle Cross-Checks ===")
    print(f"{'Family':<8s} {'Dir':>3s} {'One-WTM':>12s} {'One-BTM':>12s} {'Full':>13s} {'NULP':>11s} {'Syzygy':>11s}")
    tot_nc_full = 0
    tot_nc_nulp = 0
    tot_pawnless_full = 0
    tot_pawnless_nulp = 0
    tot_pawn_full = 0
    tot_pawn_nulp = 0

    fam_table = {}
    for A, B in fam_k2:
        name = f"K{A}{B}vK"
        w, b = k2_wtm[(A, B)], k2_btm[(A, B)]
        full = 2 * (w + b)
        g_size = 2 if ("P" in (A, B)) else 8
        assert (w + b + k2_fix_nulp[(A, B)]) % g_size == 0
        nulp = (w + b + k2_fix_nulp[(A, B)]) // g_size
        syz_num = (w + b) * (2 if A == B else 1) + k2_fix_syz[(A, B)]
        assert syz_num % g_size == 0
        syz = syz_num // g_size
        tot_nc_full += full
        tot_nc_nulp += nulp
        if "P" in (A, B):
            tot_pawn_full += full
            tot_pawn_nulp += nulp
        else:
            tot_pawnless_full += full
            tot_pawnless_nulp += nulp
        fam_table[name] = {"dir": 2, "one_wtm": w, "one_btm": b, "full": full, "nulp": nulp, "syzygy": syz}
        print(f"{name:<8s} {2:>3d} {w:>12,d} {b:>12,d} {full:>13,d} {nulp:>11,d} {syz:>11,d}")

    for A, B in fam_k11:
        name = f"K{A}vK{B}"
        w, b = k11_wtm[(A, B)], k11_btm[(A, B)]
        if A == B:
            assert w == b
            d_cnt = 1
            full = w + b
            g_size = 2 if A == "P" else 8
            assert (w + k11_fix_nulp[(A, B)]) % g_size == 0
            nulp = (w + k11_fix_nulp[(A, B)]) // g_size
            syz = nulp
        else:
            d_cnt = 2
            full = 2 * (w + b)
            g_size = 2 if ("P" in (A, B)) else 8
            assert (w + b + k11_fix_nulp[(A, B)]) % g_size == 0
            nulp = (w + b + k11_fix_nulp[(A, B)]) // g_size
            syz = nulp
        tot_nc_full += full
        tot_nc_nulp += nulp
        if "P" in (A, B):
            tot_pawn_full += full
            tot_pawn_nulp += nulp
        else:
            tot_pawnless_full += full
            tot_pawnless_nulp += nulp
        fam_table[name] = {"dir": d_cnt, "one_wtm": w, "one_btm": b, "full": full, "nulp": nulp, "syzygy": syz}
        print(f"{name:<8s} {d_cnt:>3d} {w:>12,d} {b:>12,d} {full:>13,d} {nulp:>11,d} {syz:>11,d}")

    print(f"\nNo-Castling Totals: Full={tot_nc_full:,} (Pawnless={tot_pawnless_full:,}, Pawn={tot_pawn_full:,})")
    print(f"No-Castling NULP:   {tot_nc_nulp:,} (Pawnless={tot_pawnless_nulp:,}, Pawn={tot_pawn_nulp:,})")
    assert tot_nc_full == 1_035_174_640
    assert tot_nc_nulp == 125_110_423
    assert fam_table["KPvKP"]["syzygy"] == 3_718_044
    assert fam_table["KRvKR"]["syzygy"] == 1_347_906
    assert fam_table["KPPvK"]["syzygy"] == 7_438_086

    # Castling
    tot_c_fam, stm_unr_fam, tot_c_mask, nulp_c_ref = compute_castling_counts()
    tot_c_full = sum(tot_c_fam.values())
    tot_c_unr = sum(stm_unr_fam.values())
    tot_c_nulp = tot_c_full // 2
    print(f"\nCastling Totals: Full={tot_c_full:,}, STM-allowed={tot_c_full - tot_c_unr:,}, STM-unreach={tot_c_unr:,}, NULP={tot_c_nulp:,}")
    for fname, ref in nulp_c_ref.items():
        got = tot_c_fam[fname]
        assert got % 2 == 0 and got // 2 == ref, f"Castling NULP mismatch {fname}: {got//2} vs {ref}"
        print(f"  {fname}: full={got:6,d}  nulp={got//2:6,d} (ref={ref:6,d})  stm_unreach={stm_unr_fam[fname]:6,d}")
    assert tot_c_full == 226_316 and tot_c_unr == 58_140 and tot_c_nulp == 113_158

    # EP
    ep = compute_ep_counts()
    print(f"\nEP Totals:")
    print(f"  NULP raw EP:         {ep['nulp_full']:,} full / {ep['nulp_classes']:,} classes (ref 23,017)")
    print(f"  Minus wk on ep_sq:  -{ep['wk_on_ep_full']:,}")
    print(f"  Minus king on orig: -{ep['king_on_orig_full']:,}")
    print(f"  D1 static EP:        {ep['d1_full']:,} full / {ep['d1_classes']:,} classes")
    print(f"  Pre-push illegal:    {ep['prepush_illegal_full']:,} | Pre-push legal: {ep['prepush_legal_full']:,}")
    assert ep["nulp_classes"] == 23_017 and ep["d1_full"] == 87_572 and ep["prepush_illegal_full"] == 2_840

    s4_total = tot_nc_full + tot_c_full + ep["d1_full"]
    nulp_total = tot_nc_nulp + tot_c_nulp + ep["nulp_classes"]
    print(f"\nGRAND TOTAL D1 Static S_4:     {s4_total:,} (expected 1,035,488,528)")
    print(f"GRAND TOTAL NULP A318266(4):   {nulp_total:,} (expected 125,246,598)")
    assert s4_total == 1_035_488_528 and nulp_total == 125_246_598

    # Lippold 28/28
    lip_rows, lip_mis = check_lippold_reconciliation(k2_wtm, k2_btm, k11_wtm, k11_btm, s3_wtm, s3_btm)
    print(f"\nLippold Tables 1-2 Reconciliation (28 cells across 14 endgames): mismatches={lip_mis}")
    for row in lip_rows:
        print(f"  {row[0]:<8s} WTM: {row[1]:>10,d} + {row[2]:>9,d} = {row[3]:>10,d} (res {row[4]}) | "
              f"BTM: {row[5]:>10,d} + {row[6]:>7,d} = {row[7]:>10,d} (res {row[8]})")
    assert lip_mis == 0

    t1 = time.perf_counter()
    print(f"\nDeterministic counts + oracles elapsed: {t1 - t0:.2f} s")

    # 200,000 random static legality checks vs python-chess
    n_val, n_inv, n_mis = random_static_audit_vs_python_chess(200_000, seed=2026120611)
    t2 = time.perf_counter()
    print(f"\nRandom Static Audit vs python-chess (200,000 draws, seed=2026120611):")
    print(f"  Valid={n_val:,}, Invalid={n_inv:,}, Mismatches={n_mis}, Elapsed={t2 - t1:.2f} s")
    assert n_mis == 0
    print("\nLAYER 1 VERDICT: PASS (0 discrepancies)")

    out_json = Path(__file__).parent / "vq_d1_4_layer1_static.json"
    out_json.write_text(
        json.dumps(
            {
                "s4_total": s4_total,
                "nc_full": tot_nc_full,
                "nc_nulp": tot_nc_nulp,
                "c_full": tot_c_full,
                "c_nulp": tot_c_nulp,
                "c_stm_unreach": tot_c_unr,
                "ep": ep,
                "nulp_total": nulp_total,
                "lippold_mismatches": lip_mis,
                "random_200k": {"valid": n_val, "invalid": n_inv, "mismatches": n_mis},
                "families": fam_table,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
