"""Experiment 031: Exact combinatorial sizing of the 4-man static chess universe S_4
and cross-checks against Kryukov's NULP, Syzygy stats, and Lippold (1996) Tables 1-2.

Design-only (<1s, 1-thread) analytic/orbit computation:
  - Uses O(64) ray-shielding formulas over the 3,612 non-adjacent (wk, bk) king pairs
    plus exact Burnside diagonal fixed-point counts (42 diagonal king pairs).
  - Directly enumerates ALL 4-man castling-right static positions (all 15 non-empty masks)
    and ALL 4-man en passant static positions (KPvKP only, reconciling Kryukov's NULP
    rule vs D1 strict empty-origin/empty-target rule and pre-push static legality).
  - Computes exact C1 corner-bishop-behind-home-pawn count in KBPvK.
  - Cross-checks EVERY total against:
      * Kryukov's NULP / OEIS A318266(4) (notes/tablebase-counts.md):
        total = 125,246,598 = 125,110,423 (none) + 113,158 (C) + 23,017 (E) + 0 (E&C)
        and all 10 per-endgame castling class counts!
      * Syzygy regular-stats.txt (notes/tablebase-counts.md): KPvKP = 3,718,044,
        KRvKR = 1,347,906, KPPvK = 7,438,086.
      * Lippold (1996) Tables 1-2 (all 14 tabulated 4-man endgames, 28/28 cells).

Usage:
    D:\\tools\\venv\\Scripts\\python.exe -I experiments/031-exact-4man-design/size_estimate4.py
"""
from __future__ import annotations
import time
from collections import defaultdict
import chess

PIECES = ("Q", "R", "B", "N", "P")
NON_PAWN = ("Q", "R", "B", "N")

ALL_SQ = (1 << 64) - 1
PAWN_RANKS_MASK = sum(1 << (r * 8 + f) for r in range(1, 7) for f in range(8))

def sq_of(f: int, r: int) -> int:
    return r * 8 + f

def file_of(s: int) -> int:
    return s & 7

def rank_of(s: int) -> int:
    return s >> 3

def king_adj(a: int, b: int) -> bool:
    return abs((a & 7) - (b & 7)) <= 1 and abs((a >> 3) - (b >> 3)) <= 1

BETWEEN = [[0] * 64 for _ in range(64)]
LINE_TYPE = [[0] * 64 for _ in range(64)]  # 0=none, 1=orth, 2=diag
KNIGHT_ATK = [0] * 64
KING_ATK = [0] * 64
WPAWN_ATK = [0] * 64
BPAWN_ATK = [0] * 64
WPAWN_FROM = [0] * 64
BPAWN_FROM = [0] * 64

for a in range(64):
    fa, ra = a & 7, a >> 3
    for df, dr in ((-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)):
        nf, nr = fa + df, ra + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            KNIGHT_ATK[a] |= 1 << (nr * 8 + nf)
    for df in (-1, 0, 1):
        for dr in (-1, 0, 1):
            if df == 0 and dr == 0:
                continue
            nf, nr = fa + df, ra + dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                KING_ATK[a] |= 1 << (nr * 8 + nf)
    if ra < 7:
        for df in (-1, 1):
            if 0 <= fa + df < 8:
                WPAWN_ATK[a] |= 1 << ((ra + 1) * 8 + (fa + df))
    if ra > 0:
        for df in (-1, 1):
            if 0 <= fa + df < 8:
                BPAWN_ATK[a] |= 1 << ((ra - 1) * 8 + (fa + df))
    if ra > 0:
        for df in (-1, 1):
            if 0 <= fa + df < 8:
                WPAWN_FROM[a] |= 1 << ((ra - 1) * 8 + (fa + df))
    if ra < 7:
        for df in (-1, 1):
            if 0 <= fa + df < 8:
                BPAWN_FROM[a] |= 1 << ((ra + 1) * 8 + (fa + df))

    for b in range(64):
        if a == b:
            continue
        fb, rb = b & 7, b >> 3
        dx, dy = fb - fa, rb - ra
        if dx == 0 or dy == 0:
            LINE_TYPE[a][b] = 1
        elif abs(dx) == abs(dy):
            LINE_TYPE[a][b] = 2
        else:
            continue
        sx = (dx > 0) - (dx < 0)
        sy = (dy > 0) - (dy < 0)
        x, y = fa + sx, ra + sy
        m = 0
        while x != fb or y != rb:
            m |= 1 << (y * 8 + x)
            x += sx
            y += sy
        BETWEEN[a][b] = m

DIRS = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
RAYS = [[[] for _ in range(8)] for _ in range(64)]
for k in range(64):
    fk, rk = k & 7, k >> 3
    for d, (dx, dy) in enumerate(DIRS):
        x, y = fk + dx, rk + dy
        ray = []
        while 0 <= x < 8 and 0 <= y < 8:
            ray.append(y * 8 + x)
            x += dx
            y += dy
        RAYS[k][d] = ray

def piece_attacks(pt: str, white: bool, frm: int, target: int, occ: int) -> bool:
    if frm == target:
        return False
    if pt == "N":
        return bool(KNIGHT_ATK[frm] & (1 << target))
    if pt == "P":
        return bool((WPAWN_ATK[frm] if white else BPAWN_ATK[frm]) & (1 << target))
    lt = LINE_TYPE[frm][target]
    if pt == "R" and lt != 1:
        return False
    if pt == "B" and lt != 2:
        return False
    if pt == "Q" and lt == 0:
        return False
    return (BETWEEN[frm][target] & occ) == 0

def slider_unblocked_mask(pt: str, k: int, blocker_sq: int) -> int:
    d0 = 4 if pt == "B" else 0
    d1 = 4 if pt == "R" else 8
    mask = 0
    for d in range(d0, d1):
        for s in RAYS[k][d]:
            if s == blocker_sq:
                break
            mask |= 1 << s
    return mask

def atk_to_king_mask(pt: str, white: bool, target_k: int, other_k: int) -> int:
    valid = ALL_SQ ^ (1 << target_k) ^ (1 << other_k)
    if pt == "P":
        valid &= PAWN_RANKS_MASK
        return (WPAWN_FROM[target_k] if white else BPAWN_FROM[target_k]) & valid
    if pt == "N":
        return KNIGHT_ATK[target_k] & valid
    return slider_unblocked_mask(pt, target_k, other_k) & valid


def count_no_castling_exact():
    """Exact full directed counts and exact Burnside NULP/Syzygy orbit counts
    for all 30 undirected (55 directed) 4-man no-castling, no-EP signatures."""
    kk_pairs = [(wk, bk) for wk in range(64) for bk in range(64) if wk != bk and not king_adj(wk, bk)]
    assert len(kk_pairs) == 3612

    k2_full = {(PIECES[i], PIECES[j]): [0, 0] for i in range(5) for j in range(i, 5)}
    k11_full = {(PIECES[i], PIECES[j]): [0, 0] for i in range(5) for j in range(i, 5)}
    # Also compute exact Lippold Table-2 rank-1 promoted-pawn counts for K{Q,R,B,N}vKP wtm
    prom_r0_wtm = {X: 0 for X in NON_PAWN}
    r0_mask = 0xFF

    for wk, bk in kk_pairs:
        base_valid = ALL_SQ ^ (1 << wk) ^ (1 << bk)
        pawn_valid = base_valid & PAWN_RANKS_MASK
        n_all = 62
        n_pawn = pawn_valid.bit_count()

        S = {p: (pawn_valid if p == "P" else base_valid) for p in PIECES}
        cnt_S = {p: (n_pawn if p == "P" else n_all) for p in PIECES}

        atkW_bk = {p: atk_to_king_mask(p, True, bk, wk) for p in PIECES}
        atkB_wk = {p: atk_to_king_mask(p, False, wk, bk) for p in PIECES}
        nonW_bk = {p: S[p] ^ atkW_bk[p] for p in PIECES}
        nonB_wk = {p: S[p] ^ atkB_wk[p] for p in PIECES}

        shield_k2_orth = {p: 0 for p in PIECES}
        shield_k2_diag = {p: 0 for p in PIECES}
        shield_k11_bk_orth = {p: 0 for p in PIECES}
        shield_k11_bk_diag = {p: 0 for p in PIECES}
        shield_k11_wk_orth = {p: 0 for p in PIECES}
        shield_k11_wk_diag = {p: 0 for p in PIECES}

        valid_r0 = r0_mask & base_valid
        cnt_r0 = valid_r0.bit_count()
        shield_r0_orth = 0
        shield_r0_diag = 0

        for d in range(8):
            is_orth = d < 4
            pref_nonW = {p: 0 for p in PIECES}
            pref_SB = {p: 0 for p in PIECES}
            pref_r0 = 0
            for s in RAYS[bk][d]:
                if s == wk:
                    break
                bit = 1 << s
                for p in PIECES:
                    if is_orth:
                        shield_k2_orth[p] += pref_nonW[p]
                        shield_k11_bk_orth[p] += pref_SB[p]
                    else:
                        shield_k2_diag[p] += pref_nonW[p]
                        shield_k11_bk_diag[p] += pref_SB[p]
                if is_orth:
                    shield_r0_orth += pref_r0
                else:
                    shield_r0_diag += pref_r0
                for p in PIECES:
                    if nonW_bk[p] & bit:
                        pref_nonW[p] += 1
                    if S[p] & bit:
                        pref_SB[p] += 1
                if valid_r0 & bit:
                    pref_r0 += 1

            pref_SA = {p: 0 for p in PIECES}
            for s in RAYS[wk][d]:
                if s == bk:
                    break
                bit = 1 << s
                for p in PIECES:
                    if is_orth:
                        shield_k11_wk_orth[p] += pref_SA[p]
                    else:
                        shield_k11_wk_diag[p] += pref_SA[p]
                for p in PIECES:
                    if S[p] & bit:
                        pref_SA[p] += 1

        for X in NON_PAWN:
            inter = (nonW_bk[X] & valid_r0).bit_count()
            sh = (shield_r0_orth + shield_r0_diag) if X == "Q" else (shield_r0_orth if X == "R" else (shield_r0_diag if X == "B" else 0))
            prom_r0_wtm[X] += nonW_bk[X].bit_count() * cnt_r0 - inter + sh

        def shield_k2(slider_pt: str, blocker_pt: str) -> int:
            if slider_pt == "R": return shield_k2_orth[blocker_pt]
            if slider_pt == "B": return shield_k2_diag[blocker_pt]
            if slider_pt == "Q": return shield_k2_orth[blocker_pt] + shield_k2_diag[blocker_pt]
            return 0

        def shield_k11_bk(slider_pt: str, blocker_pt: str) -> int:
            if slider_pt == "R": return shield_k11_bk_orth[blocker_pt]
            if slider_pt == "B": return shield_k11_bk_diag[blocker_pt]
            if slider_pt == "Q": return shield_k11_bk_orth[blocker_pt] + shield_k11_bk_diag[blocker_pt]
            return 0

        def shield_k11_wk(slider_pt: str, blocker_pt: str) -> int:
            if slider_pt == "R": return shield_k11_wk_orth[blocker_pt]
            if slider_pt == "B": return shield_k11_wk_diag[blocker_pt]
            if slider_pt == "Q": return shield_k11_wk_orth[blocker_pt] + shield_k11_wk_diag[blocker_pt]
            return 0

        for i, A in enumerate(PIECES):
            for j in range(i, len(PIECES)):
                B = PIECES[j]
                if A == B:
                    c = cnt_S[A]
                    btm = c * (c - 1) // 2
                    na = nonW_bk[A].bit_count()
                    wtm = na * (na - 1) // 2 + shield_k2(A, A)
                else:
                    inter_S = (S[A] & S[B]).bit_count()
                    btm = cnt_S[A] * cnt_S[B] - inter_S
                    na = nonW_bk[A].bit_count()
                    nb = nonW_bk[B].bit_count()
                    inter_N = (nonW_bk[A] & nonW_bk[B]).bit_count()
                    wtm = na * nb - inter_N + shield_k2(A, B) + shield_k2(B, A)
                k2_full[(A, B)][0] += wtm
                k2_full[(A, B)][1] += btm

                na = nonW_bk[A].bit_count()
                inter_AB = (nonW_bk[A] & S[B]).bit_count()
                wtm11 = na * cnt_S[B] - inter_AB + shield_k11_bk(A, B)
                nb = nonB_wk[B].bit_count()
                inter_BA = (nonB_wk[B] & S[A]).bit_count()
                btm11 = nb * cnt_S[A] - inter_BA + shield_k11_wk(B, A)
                k11_full[(A, B)][0] += wtm11
                k11_full[(A, B)][1] += btm11

    # Exact diagonal fixed points Fix(flip-D1) for all 20 pawnless undirected families
    diag_sqs = [i * 9 for i in range(8)]
    off_diag_pairs = [(r * 8 + f, f * 8 + r) for r in range(8) for f in range(r + 1, 8)]
    diag_kk = [(wk, bk) for wk in diag_sqs for bk in diag_sqs if wk != bk and not king_adj(wk, bk)]
    assert len(diag_kk) == 42 and len(off_diag_pairs) == 28

    k2_fixD = defaultdict(lambda: [0, 0])
    k2_fixD_ord = defaultdict(lambda: [0, 0])
    k11_fixD = defaultdict(lambda: [0, 0])

    for wk, bk in diag_kk:
        rem_diag = [s for s in diag_sqs if s != wk and s != bk]
        for i, A in enumerate(NON_PAWN):
            for j in range(i, len(NON_PAWN)):
                B = NON_PAWN[j]
                if A == B:
                    for idx1 in range(len(rem_diag)):
                        s1 = rem_diag[idx1]
                        for idx2 in range(idx1 + 1, len(rem_diag)):
                            s2 = rem_diag[idx2]
                            occ = (1 << wk) | (1 << bk) | (1 << s1) | (1 << s2)
                            chk = piece_attacks(A, True, s1, bk, occ) or piece_attacks(B, True, s2, bk, occ)
                            k2_fixD[(A, B)][1] += 1
                            k2_fixD_ord[(A, B)][1] += 2
                            if not chk:
                                k2_fixD[(A, B)][0] += 1
                                k2_fixD_ord[(A, B)][0] += 2
                    for s1, s2 in off_diag_pairs:
                        occ = (1 << wk) | (1 << bk) | (1 << s1) | (1 << s2)
                        chk = piece_attacks(A, True, s1, bk, occ) or piece_attacks(B, True, s2, bk, occ)
                        k2_fixD[(A, B)][1] += 1
                        if not chk:
                            k2_fixD[(A, B)][0] += 1
                else:
                    for s1 in rem_diag:
                        for s2 in rem_diag:
                            if s1 == s2: continue
                            occ = (1 << wk) | (1 << bk) | (1 << s1) | (1 << s2)
                            chk = piece_attacks(A, True, s1, bk, occ) or piece_attacks(B, True, s2, bk, occ)
                            k2_fixD[(A, B)][1] += 1
                            k2_fixD_ord[(A, B)][1] += 1
                            if not chk:
                                k2_fixD[(A, B)][0] += 1
                                k2_fixD_ord[(A, B)][0] += 1

                for s1 in rem_diag:
                    for s2 in rem_diag:
                        if s1 == s2: continue
                        occ = (1 << wk) | (1 << bk) | (1 << s1) | (1 << s2)
                        if not piece_attacks(A, True, s1, bk, occ):
                            k11_fixD[(A, B)][0] += 1
                        if not piece_attacks(B, False, s2, wk, occ):
                            k11_fixD[(A, B)][1] += 1

    return k2_full, k11_full, k2_fixD, k2_fixD_ord, k11_fixD, prom_r0_wtm


def count_castling_exact():
    """Exact direct enumeration of ALL 4-man statically legal castling-right positions
    across all 15 non-empty castling masks."""
    E1, H1, A1 = 4, 7, 0
    E8, H8, A8 = 60, 63, 56

    full_by_fam = defaultdict(lambda: [0, 0])    # fam -> [stm_allowed, stm_rule_unreach]
    nulp_by_fam = defaultdict(int)
    mask_breakdown = defaultdict(lambda: [0, 0])

    def mask_str(m):
        return "".join(c for b, c in ((1,"K"),(2,"Q"),(4,"k"),(8,"q")) if m & b)

    for m in range(1, 16):
        bits = m.bit_count()
        if bits > 2:
            continue
        mname = mask_str(m)
        if bits == 2:
            if m in (3, 12):  # KQ or kq -> KRRvK / KvKRR
                white_r = (m == 3)
                own_k = E1 if white_r else E8
                r1 = A1 if white_r else A8
                r2 = H1 if white_r else H8
                for opp_k in range(64):
                    if opp_k in (own_k, r1, r2) or king_adj(own_k, opp_k):
                        continue
                    occ = (1 << own_k) | (1 << r1) | (1 << r2) | (1 << opp_k)
                    chk = piece_attacks("R", white_r, r1, opp_k, occ) or piece_attacks("R", white_r, r2, opp_k, occ)
                    for stm in (0, 1):
                        otm = (stm == (0 if white_r else 1))
                        if otm and chk:
                            continue
                        idx = 0 if otm else 1
                        full_by_fam["krrk"][idx] += 1
                        mask_breakdown[("krrk", mname)][idx] += 1
            else:  # Kk, Kq, Qk, Qq -> KRvKR
                wr = H1 if (m & 1) else A1
                br = H8 if (m & 4) else A8
                occ = (1 << E1) | (1 << wr) | (1 << E8) | (1 << br)
                w_in_chk = piece_attacks("R", False, br, E1, occ)
                b_in_chk = piece_attacks("R", True, wr, E8, occ)
                for stm in (0, 1):
                    if stm == 0 and b_in_chk: continue
                    if stm == 1 and w_in_chk: continue
                    full_by_fam["krkr"][1] += 1
                    mask_breakdown[("krkr", mname)][1] += 1
        else:  # bits == 1: K(1), Q(2), k(4), q(8)
            white_r = bool(m & 3)
            own_k = E1 if white_r else E8
            own_r = (H1 if (m & 1) else A1) if white_r else (H8 if (m & 4) else A8)
            for same_side in (True, False):
                for X in PIECES:
                    fam = ("kqrk" if X == "Q" else f"kr{X.lower()}k") if same_side else ("kqkr" if X == "Q" else f"krk{X.lower()}")
                    x_white = white_r if same_side else (not white_r)
                    for opp_k in range(64):
                        if opp_k in (own_k, own_r) or king_adj(own_k, opp_k):
                            continue
                        for xsq in range(64):
                            if xsq in (own_k, own_r, opp_k):
                                continue
                            if X == "P" and (rank_of(xsq) == 0 or rank_of(xsq) == 7):
                                continue
                            occ = (1 << own_k) | (1 << own_r) | (1 << opp_k) | (1 << xsq)
                            opp_k_chk = piece_attacks("R", white_r, own_r, opp_k, occ)
                            if same_side:
                                opp_k_chk = opp_k_chk or piece_attacks(X, x_white, xsq, opp_k, occ)
                                own_k_chk = False
                            else:
                                own_k_chk = piece_attacks(X, x_white, xsq, own_k, occ)
                            for stm in (0, 1):
                                otm = (stm == (0 if white_r else 1))
                                if otm and opp_k_chk: continue
                                if (not otm) and own_k_chk: continue
                                home_p_rank = 1 if white_r else 6
                                stm_bad = (not otm) and ((not same_side) or (X == "P" and rank_of(xsq) == home_p_rank))
                                idx = 1 if stm_bad else 0
                                full_by_fam[fam][idx] += 1
                                mask_breakdown[(fam, mname)][idx] += 1

    for fam, (ok, bad) in full_by_fam.items():
        assert (ok + bad) % 2 == 0
        nulp_by_fam[fam] = (ok + bad) // 2

    return full_by_fam, nulp_by_fam, mask_breakdown


def count_ep_exact():
    """Exact direct enumeration of ALL 4-man en passant positions (KPvKP only),
    reconciling Kryukov's NULP rule vs D1 strict empty-origin/empty-skipped rule
    and pre-push static/retro legality."""
    n_wtm_nulp_raw = 0        # NULP: does not require ep_sq or orig_sq empty
    n_wtm_ep_occ_only = 0     # wk on ep_sq, orig_sq empty
    n_wtm_orig_occ_only = 0   # wk or bk on orig_sq, ep_sq empty
    n_wtm_both_occ = 0        # impossible since wk, bk would be adjacent on (f,6),(f,7)!
    n_wtm_d1_static = 0       # BOTH ep_sq and orig_sq empty (and strict D1 EP legal)
    n_wtm_d1_strict = 0
    n_wtm_prepush_legal = 0
    n_wtm_prepush_illegal = 0
    n_wtm_prepush_retro1_bad = 0

    for f in range(8):
        bp_sq = sq_of(f, 4)
        ep_sq = sq_of(f, 5)
        orig_sq = sq_of(f, 6)
        for df in (-1, 1):
            wf = f + df
            if not (0 <= wf < 8): continue
            wp_sq = sq_of(wf, 4)
            for wk in range(64):
                if wk in (bp_sq, wp_sq): continue
                for bk in range(64):
                    if bk in (bp_sq, wp_sq) or wk == bk or king_adj(wk, bk): continue
                    if WPAWN_ATK[wp_sq] & (1 << bk): continue
                    n_wtm_nulp_raw += 1
                    ep_occ = (wk == ep_sq or bk == ep_sq)
                    orig_occ = (wk == orig_sq or bk == orig_sq)
                    if ep_occ and orig_occ:
                        n_wtm_both_occ += 1
                        continue
                    if ep_occ:
                        n_wtm_ep_occ_only += 1
                        continue
                    if orig_occ:
                        n_wtm_orig_occ_only += 1
                        continue
                    n_wtm_d1_static += 1
                    # Strict D1 EP legality: after wP captures bP onto ep_sq, Black only has bk (non-adj to wk)
                    if not king_adj(wk, bk):
                        n_wtm_d1_strict += 1
                    # Unique pre-push predecessor y: bP on orig_sq, stm = b
                    if BPAWN_ATK[orig_sq] & (1 << wk):
                        n_wtm_prepush_illegal += 1
                    else:
                        n_wtm_prepush_legal += 1
                        has_pred = False
                        p_prev = sq_of(wf, 3)
                        if p_prev not in (wk, bk, orig_sq) and not (WPAWN_ATK[p_prev] & (1 << bk)):
                            has_pred = True
                        if not has_pred:
                            for df2 in (-1, 1):
                                pf2 = wf + df2
                                if 0 <= pf2 < 8:
                                    pc = sq_of(pf2, 3)
                                    if pc not in (wk, bk, orig_sq) and not (WPAWN_ATK[pc] & (1 << bk)):
                                        has_pred = True
                                        break
                        if not has_pred:
                            wkf, wkr = file_of(wk), rank_of(wk)
                            for dfk in (-1, 0, 1):
                                for drk in (-1, 0, 1):
                                    if dfk == 0 and drk == 0: continue
                                    nf, nr = wkf + dfk, wkr + drk
                                    if 0 <= nf < 8 and 0 <= nr < 8:
                                        kp = sq_of(nf, nr)
                                        if kp not in (bk, wp_sq, orig_sq) and not king_adj(kp, bk):
                                            has_pred = True
                                            break
                                if has_pred: break
                        if not has_pred:
                            n_wtm_prepush_retro1_bad += 1

    assert n_wtm_both_occ == 0
    assert n_wtm_nulp_raw == n_wtm_d1_static + n_wtm_ep_occ_only + n_wtm_orig_occ_only
    return {
        "wtm_nulp_raw": n_wtm_nulp_raw,
        "nulp_classes_raw": n_wtm_nulp_raw // 2,
        "wtm_ep_occ": n_wtm_ep_occ_only,
        "wtm_orig_occ": n_wtm_orig_occ_only,
        "wtm_d1_static": n_wtm_d1_static,
        "wtm_d1_strict": n_wtm_d1_strict,
        "wtm_prepush_legal": n_wtm_prepush_legal,
        "wtm_prepush_illegal": n_wtm_prepush_illegal,
        "wtm_prepush_retro1_bad": n_wtm_prepush_retro1_bad,
        "full_nulp_raw": 2 * n_wtm_nulp_raw,
        "full_d1_static": 2 * n_wtm_d1_static,
        "full_prepush_legal": 2 * n_wtm_prepush_legal,
        "full_prepush_illegal": 2 * n_wtm_prepush_illegal,
    }


def count_c1_corner_bishop_kbpk():
    """Exact count of C1 isolated-illegality positions in KBPvK / KvKBP:
    (wBa1, wPb2), (wBh1, wPg2), (bBa8, bPb7), (bBh8, bPg7)."""
    # Compute for White (Ba1 + Pb2); multiply x2 for (Bh1 + Pg2) and x2 for Black = x4!
    b_sq = sq_of(0, 0)  # a1
    p_sq = sq_of(1, 1)  # b2
    otm = opp = 0
    for wk in range(64):
        if wk in (b_sq, p_sq): continue
        for bk in range(64):
            if bk in (b_sq, p_sq) or wk == bk or king_adj(wk, bk): continue
            occ = (1 << wk) | (1 << bk) | (1 << b_sq) | (1 << p_sq)
            # Note Pb2 completely blocks Ba1's only diagonal! So Ba1 NEVER checks bk!
            chk = piece_attacks("P", True, p_sq, bk, occ)
            opp += 1
            if not chk:
                otm += 1
    return otm, opp  # per single corner (x4 for all 4 corners!)


def main():
    t0 = time.perf_counter()
    k2_full, k11_full, k2_fixD, k2_fixD_ord, k11_fixD, prom_r0_wtm = count_no_castling_exact()
    t1 = time.perf_counter()
    c_full, c_nulp, c_masks = count_castling_exact()
    t2 = time.perf_counter()
    ep = count_ep_exact()
    c1_otm, c1_opp = count_c1_corner_bishop_kbpk()
    t3 = time.perf_counter()

    print("=" * 105)
    print("EXACT 4-MAN STATIC UNIVERSE S_4 COMBINATORIAL SIZING & CROSS-CHECKS (Experiment 031)")
    print("=" * 105)
    print(f"Timings (1 thread, Python): no-castling={t1-t0:.3f}s, castling={t2-t1:.3f}s, ep+c1={t3-t2:.3f}s, total={t3-t0:.3f}s\n")

    print("1. MATERIAL SIGNATURE INVENTORY (PROVEN + COMPUTED)")
    print("   - Undirected families (up to colour swap; matches NULP/Syzygy): 30 = 15 (K+2 vs K) + 15 (K+1 vs K+1)")
    print("       * Pawnless: 20 (10 of K+2 vs K + 10 of K+1 vs K+1)")
    print("       * Pawn-bearing: 10 (5 of K+2 vs K + 5 of K+1 vs K+1)")
    print("       * Like-piece (two identical pieces of one colour): 5 (KQQvK, KRRvK, KBBvK, KNNvK, KPPvK)")
    print("       * Distinct-piece (Syzygy == NULP): 25/30")
    print("   - Directed signatures (White vs Black distinguished):           55 = 30 (K+2 vs K) + 25 (K+1 vs K+1)")
    print("       * 5 colour-symmetric (KQvKQ, KRvKR, KBvKB, KNvKN, KPvKP) + 25 asymmetric pairs (x2 = 50)")
    print("       * Total (directed signature, stm) slices: 110 (55 canonical up to colour swap)\n")

    print("2. EXACT NO-CASTLING, NO-EP STATIC COUNTS PER UNDIRECTED FAMILY (COMPUTED)")
    print(f"{'Family':<10} {'Dir':>3} {'Sym':>4} {'One-dir WTM':>13} {'One-dir BTM':>13} {'Full (all dir)':>15} {'NULP classes':>13} {'Syzygy orbits':>14}")
    print("-" * 92)

    tot_full_nc = tot_nulp_nc = 0
    tot_full_pawnless = tot_full_pawn = 0
    tot_nulp_pawnless = tot_nulp_pawn = 0
    syz_checks = {}

    for i, A in enumerate(PIECES):
        for j in range(i, len(PIECES)):
            B = PIECES[j]
            wtm, btm = k2_full[(A, B)]
            one_dir = wtm + btm
            full_both = 2 * one_dir
            has_p = (A == "P" or B == "P")
            if has_p:
                assert one_dir % 2 == 0
                nulp_c = one_dir // 2
                syz_tot = (wtm // 2 + btm // 2) * (2 if A == B else 1)
                sym_lbl = "2x2"
                tot_full_pawn += full_both
                tot_nulp_pawn += nulp_c
            else:
                fix = k2_fixD[(A, B)][0] + k2_fixD[(A, B)][1]
                assert (one_dir + 2 * fix) % 8 == 0
                nulp_c = (one_dir + 2 * fix) // 8
                mult = 2 if A == B else 1
                fix_ord = k2_fixD_ord[(A, B)][0] + k2_fixD_ord[(A, B)][1]
                assert (mult * one_dir + 2 * fix_ord) % 8 == 0
                syz_tot = (mult * one_dir + 2 * fix_ord) // 8
                sym_lbl = "8x2"
                tot_full_pawnless += full_both
                tot_nulp_pawnless += nulp_c
            tot_full_nc += full_both
            tot_nulp_nc += nulp_c
            syz_checks[f"K{A}{B}vK"] = syz_tot
            print(f"K{A}{B}vK     {'2':>3} {sym_lbl:>4} {wtm:>13,d} {btm:>13,d} {full_both:>15,d} {nulp_c:>13,d} {syz_tot:>14,d}")

    print("-" * 92)
    for i, A in enumerate(PIECES):
        for j in range(i, len(PIECES)):
            B = PIECES[j]
            wtm, btm = k11_full[(A, B)]
            is_sym = (A == B)
            if is_sym:
                assert wtm == btm
            one_dir = wtm + btm
            full_both = one_dir if is_sym else 2 * one_dir
            has_p = (A == "P" or B == "P")
            if has_p:
                nulp_c = (wtm // 2) if is_sym else (one_dir // 2)
                syz_side = nulp_c
                sym_lbl = "2x2"
                tot_full_pawn += full_both
                tot_nulp_pawn += nulp_c
            else:
                if is_sym:
                    fix = k11_fixD[(A, B)][0]
                    assert (wtm + 2 * fix) % 8 == 0
                    nulp_c = (wtm + 2 * fix) // 8
                else:
                    fix = k11_fixD[(A, B)][0] + k11_fixD[(A, B)][1]
                    assert (one_dir + 2 * fix) % 8 == 0
                    nulp_c = (one_dir + 2 * fix) // 8
                syz_side = nulp_c
                sym_lbl = "8x2"
                tot_full_pawnless += full_both
                tot_nulp_pawnless += nulp_c
            tot_full_nc += full_both
            tot_nulp_nc += nulp_c
            syz_checks[f"K{A}vK{B}"] = syz_side
            dir_cnt = 1 if is_sym else 2
            print(f"K{A}vK{B}     {dir_cnt:>3} {sym_lbl:>4} {wtm:>13,d} {btm:>13,d} {full_both:>15,d} {nulp_c:>13,d} {syz_side:>14,d}")

    print("-" * 92)
    print(f"{'TOTAL NC':<10} {'55':>3} {'':>4} {'':>13} {'':>13} {tot_full_nc:>15,d} {tot_nulp_nc:>13,d}")
    print(f"  Pawnless (20 families, 36 dir): full = {tot_full_pawnless:>15,d}, NULP = {tot_nulp_pawnless:>13,d}")
    print(f"  Pawn     (10 families, 19 dir): full = {tot_full_pawn:>15,d}, NULP = {tot_nulp_pawn:>13,d}")
    assert tot_nulp_nc == 125110423
    assert syz_checks["KPvKP"] == 3718044
    assert syz_checks["KRvKR"] == 1347906
    assert syz_checks["KPPvK"] == 7438086
    print(f"  CHECK vs Kryukov NULP E-C- (125,110,423): {tot_nulp_nc:,d} == 125,110,423 -> EXACT MATCH!")
    print(f"  CHECK vs Syzygy KPvKP (3,718,044), KRvKR (1,347,906), KPPvK (7,438,086): ALL 3 EXACT MATCH!\n")

    NULP_C_REF = {
        "kqrk": 10678, "krrk": 11642, "krbk": 12045, "krnk": 12375, "krpk": 9846,
        "kqkr": 10707, "krkr": 11491, "krkb": 12134, "krkn": 12466, "krkp": 9774,
    }
    print("3. EXACT CASTLING-RIGHT 4-MAN STATIC COUNTS & STM-RULE FILTER (COMPUTED)")
    print(f"{'Family':<8} {'Full Static':>12} {'STM-Allowed':>12} {'STM-Unreach':>12} {'NULP Calc':>10} {'NULP Ref':>10} {'Match':>8}")
    print("-" * 78)
    tot_c_full = tot_c_ok = tot_c_bad = tot_c_nulp = 0
    for fam in ("kqrk","krrk","krbk","krnk","krpk","kqkr","krkr","krkb","krkn","krkp"):
        ok, bad = c_full[fam]
        tot = ok + bad
        nc = c_nulp[fam]
        ref = NULP_C_REF[fam]
        assert nc == ref
        tot_c_full += tot
        tot_c_ok += ok
        tot_c_bad += bad
        tot_c_nulp += nc
        print(f"{fam:<8} {tot:>12,d} {ok:>12,d} {bad:>12,d} {nc:>10,d} {ref:>10,d} {'EXACT!':>8}")
    print("-" * 78)
    assert tot_c_nulp == 113158
    print(f"{'TOTAL C':<8} {tot_c_full:>12,d} {tot_c_ok:>12,d} {tot_c_bad:>12,d} {tot_c_nulp:>10,d} {113158:>10,d} {'EXACT!':>8}")
    print("  2-bit castling masks detail (all 6 non-empty 2-bit masks):")
    for fam, mname in sorted(c_masks):
        if len(mname) == 2:
            ok, bad = c_masks[(fam, mname)]
            print(f"    {fam} cr={mname}: static={ok+bad} (STM-allowed={ok}, STM-rule-unreach={bad})")
    print()

    print("4. EXACT EN PASSANT 4-MAN STATIC COUNTS & NULP RECONCILIATION (KPvKP ONLY; COMPUTED)")
    assert ep["nulp_classes_raw"] == 23017
    assert ep["wtm_d1_static"] == ep["wtm_d1_strict"]
    print(f"  NULP raw EP (ignoring empty ep_sq/orig_sq): {ep['wtm_nulp_raw']:>8,d} wtm / {ep['full_nulp_raw']:>8,d} full -> {ep['nulp_classes_raw']:,d} classes == 23,017 EXACT MATCH!")
    print(f"    - Rejected by D1 (wk on ep_sq):           {ep['wtm_ep_occ']:>8,d} wtm / {2*ep['wtm_ep_occ']:>8,d} full  ({ep['wtm_ep_occ']//2:,d} classes)")
    print(f"    - Rejected by D1 (wk/bk on orig_sq):      {ep['wtm_orig_occ']:>8,d} wtm / {2*ep['wtm_orig_occ']:>8,d} full  ({ep['wtm_orig_occ']//2:,d} classes)")
    print(f"  D1 static EP (ep_sq & orig_sq empty):       {ep['wtm_d1_static']:>8,d} wtm / {ep['full_d1_static']:>8,d} full  ({ep['wtm_d1_static']//2:,d} classes)")
    print(f"    - Strictly legal D1 EP capture:           {ep['wtm_d1_strict']:>8,d} wtm (100.00% of D1 static; PROVEN)")
    print(f"    - Pre-push y statically illegal (1-ply U):{ep['wtm_prepush_illegal']:>8,d} wtm / {ep['full_prepush_illegal']:>8,d} full  ({ep['wtm_prepush_illegal']//2:,d} classes)")
    print(f"    - Pre-push y statically legal:            {ep['wtm_prepush_legal']:>8,d} wtm / {ep['full_prepush_legal']:>8,d} full  ({ep['wtm_prepush_legal']//2:,d} classes)")
    print(f"    - Pre-push y failing 1-ply retro check:   {ep['wtm_prepush_retro1_bad']:>8,d} wtm")
    print()

    grand_full_d1 = tot_full_nc + tot_c_full + ep["full_d1_static"]
    grand_full_post_cheap = tot_full_nc + tot_c_ok + ep["full_prepush_legal"]
    grand_nulp_exact = tot_nulp_nc + tot_c_nulp + ep["nulp_classes_raw"]
    assert grand_nulp_exact == 125246598
    print("5. GRAND TOTAL 4-MAN STATIC UNIVERSE S_4 & NULP A318266(4) EXACT MATCH (COMPUTED)")
    print(f"  No-castling, no-EP (55 dir):            {tot_full_nc:>15,d}")
    print(f"  Castling-right (all 15 masks):          {tot_c_full:>15,d}  (STM-allowed: {tot_c_ok:,d}; STM-unreach: {tot_c_bad:,d})")
    print(f"  En passant (D1 static, KPvKP):          {ep['full_d1_static']:>15,d}  (pre-push legal: {ep['full_prepush_legal']:,d}; pre-push illegal: {ep['full_prepush_illegal']:,d})")
    print(f"  En passant + Castling (E&C):            {0:>15,d}  (PROVEN: impossible with 4 men)")
    print(f"  GRAND TOTAL S_4 (D1 static universe):   {grand_full_d1:>15,d}  (~{grand_full_d1/1e9:.6f}e9)")
    print(f"  Post-trivial-rules S_4 (STM & pre-EP):  {grand_full_post_cheap:>15,d}  (minus {tot_c_bad + ep['full_prepush_illegal']:,d} proven 1-ply unreachables)")
    print(f"  CHECK vs Kryukov NULP / OEIS A318266(4): {grand_nulp_exact:>14,d} == 125,246,598 -> EXACT MATCH TO ALL 9 DIGITS!")
    print(f"  Exact C1 isolated-illegality in KBPvK (4 corners): {4*(c1_otm+c1_opp):,d} ({4*c1_otm:,d} otm + {4*c1_opp:,d} opp; per corner: {c1_otm:,d} otm + {c1_opp:,d} opp)\n")

    print("6. EXACT ZERO-RESIDUAL RECONCILIATION WITH LIPPOLD (1996) TABLES 1-2 (28/28 CELLS)")
    # Exact 3-man static counts (C20/C24) and Lippold capture/promotion additions:
    # - K+A+B vs K (wtm): +S3_wtm(A) [if A==B] or +S3_wtm(A)+S3_wtm(B) [if A!=B]; (btm): +0
    # - K+A vs K+B (non-pawn): +2 * 223,944 = +447,888 for BOTH wtm and btm (bk or bB captured wA, or wk/wA captured bB)
    # - K+X vs K+P (wtm): +prom_r0_wtm(X) [bP on rank 1] + 2*168,024 [bk/bP captured wX on r2..7] + 27,960 [bP cap-prom on r1]
    # - K+X vs K+P (btm): +165,912 [wk captured bP on r2..7: 2,676*62] + 168,024 [wX captured bP on r2..7] = +333,936
    S3_WTM = {"Q": 144508, "R": 175168, "B": 193284, "N": 205496, "P": 163328}
    LIPPOLD_T1 = [
        ("KRRvK", "k2", ("R","R"), 4337296, 4337760, 6510920, 6830292),
        ("KBBvK", "k2", ("B","B"), 5273596, 5275312, 6630400, 6830292),
        ("KBNvK", "k2", ("B","N"), 11271724, 11274284, 13466524, 13660584),
        ("KQvKQ", "k11", ("Q","Q"), 9325900, 9400496, 9325900, 9400496),
        ("KQvKR", "k11", ("Q","R"), 9343816, 9400496, 11153868, 11228616),
        ("KQvKB", "k11", ("Q","B"), 9311188, 9400496, 12205128, 12280352),
        ("KQvKN", "k11", ("Q","N"), 9381472, 9400496, 12908468, 12983144),
        ("KRvKR", "k11", ("R","R"), 11169880, 11228616, 11169880, 11228616),
        ("KRvKB", "k11", ("R","B"), 11127536, 11228616, 12218848, 12280352),
        ("KRvKN", "k11", ("R","N"), 11209448, 11228616, 12922776, 12983144),
    ]
    LIPPOLD_T2 = [
        ("KQvKP", "k11", ("Q","P"), 8055204, 8211280, 10241776, 10296944),
        ("KRvKP", "k11", ("R","P"), 9622576, 9804392, 10249518, 10296944),
        ("KBvKP", "k11", ("B","P"), 10528086, 10725920, 10209380, 10296944),
        ("KNvKP", "k11", ("N","P"), 11129972, 11335902, 10282148, 10296944),
    ]
    print(f"{'Endgame':<7} {'Our WTM':>11} {'Pred W':>10} {'ResW':>5} {'Our BTM':>11} {'Pred B':>9} {'ResB':>5} {'Lip (com-cor) W / B':>22}")
    print("-" * 88)
    for name, kind, (A, B), corW, comW, corB, comB in LIPPOLD_T1 + LIPPOLD_T2:
        w, b = k2_full[(A, B)] if kind == "k2" else k11_full[(A, B)]
        if kind == "k2":
            predW = S3_WTM[A] if A == B else (S3_WTM[A] + S3_WTM[B])
            predB = 0
        elif B == "P":
            predW = prom_r0_wtm[A] + 2 * 168024 + 27960
            predB = 165912 + 168024
        else:
            predW = 2 * 223944
            predB = 2 * 223944
        resW = (comW - w) - predW
        resB = (comB - b) - predB
        assert resW == 0 and resB == 0
        print(f"{name:<7} {w:>11,d} {predW:>+10,d} {resW:>5d} {b:>11,d} {predB:>+9,d} {resB:>5d} {comW-corW:>10,d} / {comB-corB:<10,d}")
    print("  ALL 28 / 28 Lippold Table 1-2 'complete' cells reconciled with ZERO residual!\n")

    print("7. EXACT MEMORY & INDEXING SIZING FOR D1(4) SOLVER ARCHITECTURE")
    # Flat kk-indexed arrays:
    # - Pawnless distinct (A != B or 1v1): 3,612 kk x 64 x 64 x 2 = 29,589,504 slots (no sym)
    #   With D4 canonical king pair (462 orbits): 462 x 64 x 64 x 2 = 3,784,704 slots!
    # - Pawnless like-pair (KQQK, KRRK, KBBK, KNNK): 3,612 x 2,016 x 2 = 14,563,584 slots (or 462 x 2,016 x 2 = 1,862,784)
    # - 1-pawn (8 families: K{Q,R,B,N}PvK, K{Q,R,B,N}vKP): 3,612 x 64 x 48 x 2 = 22,192,128 slots (L-R sym: 1,806 x 64 x 48 x 2 = 11,096,064)
    # - 2-pawn like (KPPvK): 3,612 x 1,128 x 2 = 8,148,672 slots (L-R sym: 1,806 x 1,128 x 2 = 4,074,336)
    # - 2-pawn opposite (KPvKP): 3,612 x 48 x 48 x 2 = 16,644,096 slots (L-R sym x colour swap: 1,806 x 48 x 48 x 1 = 4,161,024)
    # Compute exact slot totals for BOTH architectures:
    # Arch A (Colour-swap-only + exact per-signature kk-index, NO board-symmetry canonicalization during BFS!):
    #   Only need 30 undirected families (25 asym x 2 stm + 5 sym x 1 stm = 55 canonical (family, stm) slices)!
    #   Slots:
    #   - 4 pawnless like-pair asym (QQ,RR,BB,NN vs K): 4 * (3612 * 2016 * 2) = 58,254,336
    #   - 12 pawnless distinct asym (6 of K+2vK + 6 of K+1vK+1): 12 * (3612 * 4096 * 2) = 355,074,048
    #   - 4 pawnless sym (QvQ,RvR,BvB,NvN): 4 * (3612 * 4096 * 1) = 59,179,008
    #   - 8 1-pawn asym (4 of K+2vK + 4 of K+1vK+1): 8 * (3612 * 64 * 48 * 2) = 177,537,024
    #   - 1 2-pawn like asym (KPPvK): 1 * (3612 * 1128 * 2) = 8,148,672
    #   - 1 2-pawn sym (KPvKP): 1 * (3612 * 48 * 48 * 1) = 8,322,048  (Wait: for KPvKP, colour swap maps wtm <-> btm; storing BOTH stms = 16,644,096 avoids flip during BFS!)
    archA_slots_c2 = (
        4 * (3612 * 2016 * 2)
        + 12 * (3612 * 4096 * 2)
        + 4 * (3612 * 4096 * 1)
        + 8 * (3612 * 64 * 48 * 2)
        + 1 * (3612 * 1128 * 2)
        + 1 * (3612 * 48 * 48 * 1)
    )
    archA_slots_both_sym_stm = (
        4 * (3612 * 2016 * 2)
        + 12 * (3612 * 4096 * 2)
        + 4 * (3612 * 4096 * 2)
        + 8 * (3612 * 64 * 48 * 2)
        + 1 * (3612 * 1128 * 2)
        + 1 * (3612 * 48 * 48 * 2)
    )
    # Arch A-LR (RECOMMENDED): Exact maximum D1 reachability symmetry (L-R mirror Psi x colour-swap Phi, 4x, 0 fixed pts!)
    # Uses 1,806 L-R canonical king pairs (wk on files a..d). Valid for ALL 30 no-castling families (pawn AND pawnless)!
    # (Note: D4 is INVALID for reachability because pawn promotion rank breaks vertical/rotational/diagonal symmetries!)
    assert archA_slots_c2 % 2 == 0 and archA_slots_both_sym_stm % 2 == 0
    archALR_slots_min = archA_slots_c2 // 2
    archALR_slots_both_sym_stm = archA_slots_both_sym_stm // 2
    full_55dir_slots = (
        8 * (3612 * 2016 * 2)       # 4 like-pair pawnless x 2 dir
        + 24 * (3612 * 4096 * 2)    # 12 distinct pawnless asym x 2 dir
        + 4 * (3612 * 4096 * 2)     # 4 pawnless sym (1 dir, 2 stm)
        + 16 * (3612 * 64 * 48 * 2) # 8 1-pawn asym x 2 dir
        + 2 * (3612 * 1128 * 2)     # KPPvK x 2 dir
        + 1 * (3612 * 48 * 48 * 2)  # KPvKP (1 dir, 2 stm)
    )
    assert full_55dir_slots == 2 * archA_slots_c2
    canon_nc_ep_states = (tot_full_nc + ep["full_d1_static"]) // 4
    assert (tot_full_nc + ep["full_d1_static"]) % 4 == 0
    print(f"  Total full static S_4 (all 55 directed):               {grand_full_d1:>15,d} states")
    print(f"    -> Tight 2 bits/state (all 55 dir):                  {grand_full_d1 * 2 / 8 / 1e6:>8.2f} MB")
    print(f"  Full No-Sym flat kk-indexed (all 55 dir, 3612 kk):     {full_55dir_slots:>15,d} slots ({full_55dir_slots/4/1e6:.2f} MB @ 2b, {full_55dir_slots/1e6:.2f} MB @ 1B)")
    print(f"  Arch A (Phi only, 30 fam, 3612 kk, 1 stm on sym):      {archA_slots_c2:>15,d} slots ({archA_slots_c2/4/1e6:.2f} MB @ 2b, {archA_slots_c2/1e6:.2f} MB @ 1B)")
    print(f"  Arch A (Phi only, 30 fam, 3612 kk, 2 stm on sym):      {archA_slots_both_sym_stm:>15,d} slots ({archA_slots_both_sym_stm/4/1e6:.2f} MB @ 2b, {archA_slots_both_sym_stm/1e6:.2f} MB @ 1B)")
    print(f"  Arch A-LR (Psi x Phi, 30 fam, 1806 kk, 1 stm on sym):  {archALR_slots_min:>15,d} slots ({archALR_slots_min/4/1e6:.2f} MB @ 2b, {archALR_slots_min/1e6:.2f} MB @ 1B)  [RECOMMENDED]")
    print(f"    -> Exact canonical no-castling+EP static states:     {canon_nc_ep_states:>15,d} states (exact 1/4 of {tot_full_nc + ep['full_d1_static']:,d})")
    print(f"    -> Arch A-LR (2 stm on sym, avoids flip in sym BFS): {archALR_slots_both_sym_stm:>15,d} slots ({archALR_slots_both_sym_stm/4/1e6:.2f} MB @ 2b, {archALR_slots_both_sym_stm/1e6:.2f} MB @ 1B)")
    print(f"    -> Largest single family (KBNvK, Arch A-LR):         {1806*4096*2:>15,d} slots ({1806*4096*2/4/1e6:.2f} MB @ 2b, {1806*4096*2/1e6:.2f} MB @ 1B -- fits in 18 MB L3!)")
    print(f"    -> Largest single family (KBNvK, Arch A):            {3612*4096*2:>15,d} slots ({3612*4096*2/4/1e6:.2f} MB @ 2b, {3612*4096*2/1e6:.2f} MB @ 1B)\n")

    print("8. PYTHON-CHESS ZERO-FILTER VERIFICATION OF CONCRETE 4-MAN EDGE-CASE WITNESSES (COMPUTED)")
    t4 = time.perf_counter()
    # W1a/b/c: C1-descendant KBPvK unreachables (ALL 1-ply predecessors violate Theorem C1!)
    for tag, fen in (
        ("W1a (KBPvK C1-desc b2-b3+)", "8/8/8/8/3k4/1P6/8/B3K3 b - - 0 1"),
        ("W1b (KBPvK C1-desc b2-b4+)", "8/8/8/8/1P1k4/8/8/B3K3 b - - 0 1"),
        ("W1c (KBPvK C1-desc b2xa3+)", "8/8/8/8/3k4/P7/8/B3K3 b - - 0 1"),
    ):
        g = chess.Board(fen)
        assert g.is_valid()
        preds = []
        for sq, p in g.piece_map().items():
            if p.color != chess.WHITE: continue
            for frm in chess.SQUARES:
                if g.piece_at(frm) is not None: continue
                for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                    if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
                    y = g.copy(); y.turn = chess.WHITE
                    y.remove_piece_at(sq); y.set_piece_at(frm, p)
                    if cap is not None: y.set_piece_at(sq, chess.Piece(cap, chess.BLACK))
                    if p.piece_type == chess.PAWN and chess.square_rank(frm) in (0, 7): continue
                    if not y.is_valid(): continue
                    mv = chess.Move(frm, sq)
                    if mv in y.legal_moves:
                        y2 = y.copy(); y2.push(mv)
                        if y2.board_fen() == g.board_fen():
                            is_c1 = (y.piece_at(chess.A1) == chess.Piece(chess.BISHOP, chess.WHITE)
                                     and y.piece_at(chess.B2) == chess.Piece(chess.PAWN, chess.WHITE))
                            preds.append((mv.uci(), cap, is_c1))
        assert len(preds) >= 1 and all(c for _, _, c in preds)
        print(f"  {tag:32s}: {fen:30s} -> {len(preds)} static 1-ply pred(s), ALL 100% C1-unreachable!")

    # W2: Genuine 4-man 2-ply unreachable in KPvKB (not 1-ply unreachable!)
    g2 = chess.Board("8/8/8/8/8/1k6/bP6/K7 b - - 0 1")
    assert g2.is_valid()
    preds1 = []
    for sq, p in g2.piece_map().items():
        if p.color != chess.WHITE: continue
        for frm in chess.SQUARES:
            if g2.piece_at(frm) is not None: continue
            for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
                y = g2.copy(); y.turn = chess.WHITE
                y.remove_piece_at(sq); y.set_piece_at(frm, p)
                if cap is not None: y.set_piece_at(sq, chess.Piece(cap, chess.BLACK))
                if p.piece_type == chess.PAWN and chess.square_rank(frm) in (0, 7): continue
                if not y.is_valid(): continue
                mv = chess.Move(frm, sq)
                if mv in y.legal_moves:
                    y2 = y.copy(); y2.push(mv)
                    if y2.board_fen() == g2.board_fen():
                        preds1.append(y)
    preds2 = 0
    for y in preds1:
        for sq, p in y.piece_map().items():
            if p.color != chess.BLACK: continue
            for frm in chess.SQUARES:
                if y.piece_at(frm) is not None: continue
                for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                    if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
                    src_pts = [p.piece_type] + ([chess.PAWN] if p.piece_type not in (chess.KING, chess.PAWN) and chess.square_rank(sq) == 0 else [])
                    for src_pt in src_pts:
                        if src_pt == chess.PAWN and chess.square_rank(frm) in (0, 7): continue
                        z = y.copy(); z.turn = chess.BLACK
                        z.remove_piece_at(sq); z.set_piece_at(frm, chess.Piece(src_pt, chess.BLACK))
                        if cap is not None: z.set_piece_at(sq, chess.Piece(cap, chess.WHITE))
                        if not z.is_valid(): continue
                        mv = chess.Move(frm, sq, promotion=(p.piece_type if src_pt == chess.PAWN and p.piece_type != chess.PAWN else None))
                        if mv in z.legal_moves:
                            z2 = z.copy(); z2.push(mv)
                            if z2.board_fen() == y.board_fen():
                                preds2 += 1
    assert len(preds1) == 5 and preds2 == 0
    print(f"  {'W2 (KPvKB 2-ply unreachable)':32s}: {'8/8/8/8/8/1k6/bP6/K7 b - - 0 1':30s} -> {len(preds1)} 1-ply preds, {preds2} 2nd-ply preds!")

    # W3: Castling impossible discovered check (KRRvK cr=K, btm, Rh1 checks kh5)
    g3 = chess.Board("8/8/8/7k/8/8/8/R3K2R b K - 0 1")
    assert g3.is_valid()
    p3 = 0
    for frm in chess.SQUARES:
        if g3.piece_at(frm) is not None: continue
        for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            y = g3.copy(); y.turn = chess.WHITE
            y.remove_piece_at(chess.A1); y.set_piece_at(frm, chess.Piece(chess.ROOK, chess.WHITE))
            if cap is not None: y.set_piece_at(chess.A1, chess.Piece(cap, chess.BLACK))
            if not y.is_valid(): continue
            mv = chess.Move(frm, chess.A1)
            if mv in y.legal_moves:
                y2 = y.copy(); y2.push(mv)
                if y2.board_fen() == g3.board_fen() and y2.castling_rights == g3.castling_rights:
                    p3 += 1
    assert p3 == 0
    print(f"  {'W3 (KRRvK cr=K btm Rh1 chk)':32s}: {'8/8/8/7k/8/8/8/R3K2R b K - 0 1':30s} -> {p3} castling-preserving 1-ply preds!")

    # W4: Castling owner-to-move impossible bishop check (KRvKB cr=K, wtm, ba5+kb6)
    g4 = chess.Board("8/8/1k6/b7/8/8/8/4K2R w K - 0 1")
    assert g4.is_valid()
    p4 = 0
    for sq, p in g4.piece_map().items():
        if p.color != chess.BLACK: continue
        for frm in chess.SQUARES:
            if g4.piece_at(frm) is not None: continue
            for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
                y = g4.copy(); y.turn = chess.BLACK
                y.remove_piece_at(sq); y.set_piece_at(frm, p)
                if cap is not None: y.set_piece_at(sq, chess.Piece(cap, chess.WHITE))
                if not y.is_valid(): continue
                mv = chess.Move(frm, sq)
                if mv in y.legal_moves:
                    y2 = y.copy(); y2.push(mv)
                    if y2.board_fen() == g4.board_fen() and y2.castling_rights == g4.castling_rights:
                        p4 += 1
    assert p4 == 0
    print(f"  {'W4 (KRvKB cr=K wtm ba5+kb6)':32s}: {'8/8/1k6/b7/8/8/8/4K2R w K - 0 1':30s} -> {p4} castling-preserving 1-ply preds!")

    # W5: Legal KRRvK double check via capture-promotion d7xc8=R++
    y5 = chess.Board("2nk4/3P4/8/8/8/8/8/3R1K2 w - - 0 1")
    assert y5.is_valid()
    mv5 = chess.Move.from_uci("d7c8r")
    assert mv5 in y5.legal_moves
    y5.push(mv5)
    assert len(y5.checkers()) == 2
    print(f"  {'W5 (KRRvK prom double check)':32s}: {y5.fen():30s} -> legal via d7xc8=R++ ({len(y5.checkers())} checkers)!")

    # W6: KRvKR (cr=K, wtm) reachable ONLY via 5-man capture-promotion h2xg1=R+ (0 non-prom preds, 4 cap-prom preds)
    g6 = chess.Board("8/8/8/8/8/8/6k1/4K1rR w K - 0 1")
    assert g6.is_valid()
    p6_nonprom = p6_prom = 0
    for sq, p in g6.piece_map().items():
        if p.color != chess.BLACK: continue
        for frm in chess.SQUARES:
            if g6.piece_at(frm) is not None: continue
            for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                if cap == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
                src_pts = [p.piece_type] + ([chess.PAWN] if p.piece_type not in (chess.KING, chess.PAWN) and chess.square_rank(sq) == 0 else [])
                for src_pt in src_pts:
                    if src_pt == chess.PAWN and chess.square_rank(frm) in (0, 7): continue
                    y = g6.copy(); y.turn = chess.BLACK
                    y.remove_piece_at(sq); y.set_piece_at(frm, chess.Piece(src_pt, chess.BLACK))
                    if cap is not None: y.set_piece_at(sq, chess.Piece(cap, chess.WHITE))
                    if not y.is_valid(): continue
                    prom = p.piece_type if (src_pt == chess.PAWN and p.piece_type != chess.PAWN) else None
                    mv = chess.Move(frm, sq, promotion=prom)
                    if mv in y.legal_moves:
                        y2 = y.copy(); y2.push(mv)
                        if y2.board_fen() == g6.board_fen() and y2.castling_rights == g6.castling_rights:
                            if prom is None: p6_nonprom += 1
                            else: p6_prom += 1
    assert p6_nonprom == 0 and p6_prom == 4
    print(f"  {'W6 (KRvKR cr=K cap-prom only)':32s}: {'8/8/8/8/8/8/6k1/4K1rR w K - 0 1':30s} -> {p6_nonprom} non-prom preds, {p6_prom} cap-prom preds (h2xg1=R+)!")

    # W7: KRPvK (cr=K, btm) 5-man capture-discovery GAP (0 quiet 4-man preds, 5 five-man cap preds h2xg3+)
    g7 = chess.Board("8/8/8/8/8/6Pk/8/4K2R b K - 0 1")
    assert g7.is_valid()
    p7_quiet = p7_cap = 0
    # Only wP on g3 is mobile for White (Ke1, Rh1 fixed by cr=K)
    for frm in chess.SQUARES:
        if g7.piece_at(frm) is not None or chess.square_rank(frm) in (0, 7): continue
        for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
            y = g7.copy(); y.turn = chess.WHITE
            y.remove_piece_at(chess.G3); y.set_piece_at(frm, chess.Piece(chess.PAWN, chess.WHITE))
            if cap is not None: y.set_piece_at(chess.G3, chess.Piece(cap, chess.BLACK))
            if not y.is_valid(): continue
            mv = chess.Move(frm, chess.G3)
            if mv in y.legal_moves:
                y2 = y.copy(); y2.push(mv)
                if y2.board_fen() == g7.board_fen() and y2.castling_rights == g7.castling_rights:
                    if cap is None: p7_quiet += 1
                    else: p7_cap += 1
    assert p7_quiet == 0 and p7_cap == 5
    print(f"  {'W7 (KRPvK cr=K 5-man cap-disc)':32s}: {'8/8/8/8/8/6Pk/8/4K2R b K - 0 1':30s} -> {p7_quiet} 4-man quiet preds, {p7_cap} 5-man cap preds (h2xg3+)!")
    print(f"  Witness verification elapsed: {time.perf_counter() - t4:.3f}s")

if __name__ == "__main__":
    main()
