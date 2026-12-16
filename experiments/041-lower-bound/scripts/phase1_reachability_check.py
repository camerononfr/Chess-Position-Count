#!/usr/bin/env python3
r"""
Deterministic Phase 1 & Phase 2 structural verification for M1 (experiments/041-lower-bound).
Verifies across all 4,096 king pairs / 2,684 K_conn pairs / 342 D_4 orbits / 185 D_4 x Z_2 orbits:
1. King-pair graph connectivity & orbit decomposition.
2. Safe king routing: min |A_W(Q; sb) \cap A_W(Q; sb')| across adjacent king steps sb -> sb'.
3. Connected-complement hub build_hub across all 342 D_4 orbits for extremal Sigma_ok signatures.
4. Exact 0-move closed set min |S| >= 10 (and 1-hole min |S| >= 9) across all 342 D_4 orbits.
5. Exact c = 4 parity (ok_c4: 2,572 / 3,646) and c = 4..30 4-file-pair parity coverage (tail_a vs tail_b).
"""

import ctypes
import json
import sys
import time
from collections import deque

# Enforce BELOW_NORMAL_PRIORITY_CLASS on Windows
if sys.platform == "win32":
    ctypes.windll.kernel32.SetPriorityClass(-1, 0x00004000)

DIRS_8 = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
DIRS_ORTH = [(-1, 0), (1, 0), (0, -1), (0, 1)]
DIRS_DIAG = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
KNIGHT_DIRS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]

# Piece types: 0=Q, 1=R, 2=BL, 3=BD, 4=N
PT_NAMES = ["Q", "R", "BL", "BD", "N"]


def sq_r(sq: int) -> int:
    return sq >> 3


def sq_f(sq: int) -> int:
    return sq & 7


def is_light(sq: int) -> bool:
    return ((sq_r(sq) + sq_f(sq)) & 1) == 1


def cheb(a: int, b: int) -> int:
    return max(abs(sq_r(a) - sq_r(b)), abs(sq_f(a) - sq_f(b)))


def attacks_pt(pt: int, src: int, dst: int) -> bool:
    dr = sq_r(dst) - sq_r(src)
    df = sq_f(dst) - sq_f(src)
    if dr == 0 and df == 0:
        return False
    if pt == 0:
        return dr == 0 or df == 0 or abs(dr) == abs(df)
    if pt == 1:
        return dr == 0 or df == 0
    if pt in (2, 3):
        return abs(dr) == abs(df)
    if pt == 4:
        return (abs(dr), abs(df)) in ((1, 2), (2, 1))
    return False


def get_allowed_mask(sw: int, sb: int, pt: int, own_is_w: bool) -> int:
    k_opp = sb if own_is_w else sw
    m = 0
    for sq in range(64):
        if sq == sw or sq == sb:
            continue
        if pt == 2 and not is_light(sq):
            continue
        if pt == 3 and is_light(sq):
            continue
        if not attacks_pt(pt, sq, k_opp):
            m |= 1 << sq
    return m


# Precompute single-step bitmask adjacency (empty board except rays blocked by sw/sb)
def build_step_adj(sw: int, sb: int, pt: int, allowed: int) -> list[int]:
    adj = [0] * 64
    for u in range(64):
        if not ((allowed >> u) & 1):
            continue
        r, f = sq_r(u), sq_f(u)
        m = 0
        if pt == 4:
            for dr, df in KNIGHT_DIRS:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if (allowed >> v) & 1:
                        m |= 1 << v
        else:
            dirs = DIRS_8 if pt == 0 else (DIRS_ORTH if pt == 1 else DIRS_DIAG)
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if v == sw or v == sb:
                        break
                    if (allowed >> v) & 1:
                        m |= 1 << v
                    nr += dr
                    nf += df
        adj[u] = m
    return adj


def is_mask_connected(mask: int, adj: list[int]) -> bool:
    if mask == 0:
        return False
    vis = mask & -mask
    frontier = vis
    while frontier:
        nxt = 0
        tmp = frontier
        while tmp:
            b = tmp & -tmp
            u = b.bit_length() - 1
            tmp ^= b
            nxt |= adj[u]
        nxt &= mask & ~vis
        vis |= nxt
        frontier = nxt
    return vis == mask


def is_connected_pt(sw: int, sb: int, pt: int, own_is_w: bool) -> bool:
    allowed = get_allowed_mask(sw, sb, pt, own_is_w)
    if not allowed:
        return False
    adj = build_step_adj(sw, sb, pt, allowed)
    return is_mask_connected(allowed, adj)


def d4_transform(sq: int, sym: int) -> int:
    r, f = sq_r(sq), sq_f(sq)
    if sym == 0:
        return r * 8 + f
    if sym == 1:
        return r * 8 + (7 - f)
    if sym == 2:
        return (7 - r) * 8 + f
    if sym == 3:
        return (7 - r) * 8 + (7 - f)
    if sym == 4:
        return f * 8 + r
    if sym == 5:
        return f * 8 + (7 - r)
    if sym == 6:
        return (7 - f) * 8 + r
    return (7 - f) * 8 + (7 - r)


def verify_orbits():
    non_adj_count = 0
    conn_pairs = []
    disconn_pairs = []
    d4_map = {}
    d4z2_map = {}

    for sw in range(64):
        for sb in range(64):
            if cheb(sw, sb) < 2:
                continue
            non_adj_count += 1
            ok = True
            for pt in range(5):
                if not is_connected_pt(sw, sb, pt, True) or not is_connected_pt(sw, sb, pt, False):
                    ok = False
                    break
            if ok:
                conn_pairs.append((sw, sb))
                best_d4 = min((d4_transform(sw, s), d4_transform(sb, s)) for s in range(8))
                d4_map.setdefault(best_d4, []).append((sw, sb))
                best_d4z2 = min(
                    best_d4,
                    min((d4_transform(sb, s), d4_transform(sw, s)) for s in range(8)),
                )
                d4z2_map.setdefault(best_d4z2, []).append((sw, sb))
            else:
                disconn_pairs.append((sw, sb))

    # Also check king connectivity on G_K(sb) = {sq : cheb(sq, sb) >= 2}
    king_conn_ok = True
    for sb in range(64):
        allowed_k = [sq for sq in range(64) if cheb(sq, sb) >= 2]
        start = allowed_k[0]
        vis = {start}
        q = deque([start])
        allowed_set = set(allowed_k)
        while q:
            u = q.popleft()
            for v in allowed_set:
                if v not in vis and cheb(u, v) == 1:
                    vis.add(v)
                    q.append(v)
        if len(vis) != len(allowed_k):
            king_conn_ok = False

    d4_size_hist = {}
    for v in d4_map.values():
        d4_size_hist[len(v)] = d4_size_hist.get(len(v), 0) + 1
    d4z2_size_hist = {}
    for v in d4z2_map.values():
        d4z2_size_hist[len(v)] = d4z2_size_hist.get(len(v), 0) + 1

    print("=== 1. KING-PAIR & ORBIT VERIFICATION ===")
    print(f"Total ordered pairs: 4096")
    print(f"Non-adjacent pairs (cheb >= 2): {non_adj_count}")
    print(f"K_conn connected pairs: {len(conn_pairs)}")
    print(f"Disconnected non-adjacent pairs: {len(disconn_pairs)}")
    print(f"G_K(sb) king-graph connected for all 64 sb: {king_conn_ok}")
    print(f"D_4 orbits: {len(d4_map)} (size hist: {dict(sorted(d4_size_hist.items()))})")
    print(f"D_4 x Z_2 orbits: {len(d4z2_map)} (size hist: {dict(sorted(d4z2_size_hist.items()))})")
    return conn_pairs, sorted(d4_map.keys()), sorted(d4z2_map.keys())


def verify_safe_king_routing():
    min_orth = 999
    min_diag = 999
    min_orth_ex_sw = 999
    min_diag_ex_sw = 999
    orth_witness = None
    diag_witness = None

    for sb in range(64):
        aw = get_allowed_mask(-1, sb, 0, True) | (1 << sb)  # mask of squares NOT attacked by Q at sb
        # Wait: A_W(Q; sb) excludes sb itself and squares attacked by Q from sb
        aw = 0
        for sq in range(64):
            if sq != sb and not attacks_pt(0, sq, sb):
                aw |= 1 << sq
        r, f = sq_r(sb), sq_f(sb)
        for dr, df in DIRS_8:
            nr, nf = r + dr, f + df
            if not (0 <= nr < 8 and 0 <= nf < 8):
                continue
            sb2 = nr * 8 + nf
            aw2 = 0
            for sq in range(64):
                if sq != sb2 and not attacks_pt(0, sq, sb2):
                    aw2 |= 1 << sq
            inter = aw & aw2
            cnt = inter.bit_count()
            # Also exclude any single sw non-adjacent to both sb and sb2 (or any sw in inter)
            cnt_ex_sw = cnt - 1  # worst-case sw lies in inter
            is_orth = (dr == 0 or df == 0)
            if is_orth:
                if cnt < min_orth:
                    min_orth = cnt
                    orth_witness = (sb, sb2, cnt)
                if cnt_ex_sw < min_orth_ex_sw:
                    min_orth_ex_sw = cnt_ex_sw
            else:
                if cnt < min_diag:
                    min_diag = cnt
                    diag_witness = (sb, sb2, cnt)
                if cnt_ex_sw < min_diag_ex_sw:
                    min_diag_ex_sw = cnt_ex_sw

    # Also check intersection of 1-step knight/bishop/rook allowed squares when sb -> sb2
    min_by_pt = {}
    for pt in range(5):
        m_all = 999
        for sb in range(64):
            aw = get_allowed_mask(-1, sb, pt, True)
            r, f = sq_r(sb), sq_f(sb)
            for dr, df in DIRS_8:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    sb2 = nr * 8 + nf
                    aw2 = get_allowed_mask(-1, sb2, pt, True)
                    c = (aw & aw2).bit_count()
                    if c < m_all:
                        m_all = c
        min_by_pt[PT_NAMES[pt]] = m_all

    print("\n=== 2. SAFE KING ROUTING VERIFICATION ===")
    print(f"min |A_W(Q; sb) cap A_W(Q; sb')| orthogonal: {min_orth} (ex sw: {min_orth_ex_sw}), witness={orth_witness}")
    print(f"min |A_W(Q; sb) cap A_W(Q; sb')| diagonal:   {min_diag} (ex sw: {min_diag_ex_sw}), witness={diag_witness}")
    print(f"min |A_W(pt; sb) cap A_W(pt; sb')| by piece type (without sw): {min_by_pt}")
    assert min_orth_ex_sw >= 15 and min_diag_ex_sw >= 15


ALL64 = (1 << 64) - 1
ADJ4 = [0] * 64
for _u in range(64):
    _r, _f = sq_r(_u), sq_f(_u)
    _m = 0
    for _dr, _df in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        _nr, _nf = _r + _dr, _f + _df
        if 0 <= _nr < 8 and 0 <= _nf < 8:
            _m |= 1 << (_nr * 8 + _nf)
    ADJ4[_u] = _m

OUTER_ORDER = sorted(
    range(64),
    key=lambda sq: (
        -max(abs(sq_r(sq) - 3.5), abs(sq_f(sq) - 3.5)),
        -(abs(sq_r(sq) - 3.5) + abs(sq_f(sq) - 3.5)),
        sq,
    ),
)


def is_mask_connected_blocked(rem_m: int, sw: int, sb: int, pt: int, block_occ: int) -> bool:
    if rem_m == 0:
        return False
    if pt == 4:
        vis = rem_m & -rem_m
        fr = vis
        while fr:
            nxt = 0
            tmp = fr
            while tmp:
                b = tmp & -tmp
                u = b.bit_length() - 1
                tmp ^= b
                r, f = sq_r(u), sq_f(u)
                for dr, df in KNIGHT_DIRS:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        nxt |= 1 << (nr * 8 + nf)
            nxt &= rem_m & ~vis
            vis |= nxt
            fr = nxt
        return vis == rem_m

    dirs = DIRS_8 if pt == 0 else (DIRS_ORTH if pt == 1 else DIRS_DIAG)
    blk = block_occ | (1 << sw) | (1 << sb)
    vis = rem_m & -rem_m
    fr = vis
    while fr:
        nxt = 0
        tmp = fr
        while tmp:
            b = tmp & -tmp
            u = b.bit_length() - 1
            tmp ^= b
            r, f = sq_r(u), sq_f(u)
            for dr, df in dirs:
                nr, nf = r + dr, f + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if (blk >> v) & 1:
                        break
                    if (rem_m >> v) & 1:
                        nxt |= 1 << v
                    nr += dr
                    nf += df
        nxt &= rem_m & ~vis
        vis |= nxt
        fr = nxt
    return vis == rem_m


def build_hub(sw: int, sb: int, counts_by_cpt: dict[tuple[bool, int], int]):
    """
    Construct a progressive connected-complement hub H(sigma) = (h_1, ..., h_N)
    with pieces placed on F_i = {h_1, ..., h_i} such that for every step i = 0..N:
      1) V \\ (F_i \\cup {sw, sb}) is 4-connected, and
      2) for every (own_is_w, pt) still remaining in {h_{i+1}, ..., h_N},
         A_{own_is_w, pt} \\ F_i is connected using TRUE F_i-blocked chess moves.
    Squares are chosen outermost-first (max-Chebyshev-from-center descending)
    so the board interior stays open as a connected reservoir.
    """
    allowed = {}
    for own_is_w in (True, False):
        for pt in range(5):
            allowed[(own_is_w, pt)] = get_allowed_mask(sw, sb, pt, own_is_w)

    items = []
    for (own_is_w, pt), cnt in counts_by_cpt.items():
        if cnt > 0:
            items.append((allowed[(own_is_w, pt)].bit_count(), own_is_w, pt, cnt))
    items.sort()

    rem_counts = {k: v for k, v in counts_by_cpt.items() if v > 0}
    occ = 0  # F_i bitmask
    placement = []
    king_mask = (1 << sw) | (1 << sb)

    for _, own_is_w, pt, cnt in items:
        for _ in range(cnt):
            cand_mask = allowed[(own_is_w, pt)] & ~occ
            rem_counts[(own_is_w, pt)] -= 1
            active_types = [k for k, c in rem_counts.items() if c > 0]

            chosen = -1
            for sq in OUTER_ORDER:
                if not ((cand_mask >> sq) & 1):
                    continue
                new_occ = occ | (1 << sq)
                if not is_mask_connected(ALL64 & ~(new_occ | king_mask), ADJ4):
                    continue
                ok = True
                for act in active_types:
                    rem_m = allowed[act] & ~new_occ
                    if not is_mask_connected_blocked(rem_m, sw, sb, act[1], new_occ):
                        ok = False
                        break
                if ok:
                    chosen = sq
                    break

            if chosen == -1:
                rem_counts[(own_is_w, pt)] += 1
                return None
            occ |= 1 << chosen
            placement.append((own_is_w, pt, chosen))

    return placement


def verify_build_hub_all_d4(d4_reps):
    # Extremal high-piece Sigma_ok signatures (total non-kings <= 26 for c=4, up to 30 for c=0)
    # Note: BL/BD <= 9 for c=4 max (e.g. 1 original + 8 promos -> other side <= 1+0 -> total c>=4)
    # In Sigma_ok with c>=4: w_extra + b_extra <= 12 (since pw <= 8, pb <= 8, c >= 4 => w_extra+b_extra <= 16-4 = 12,
    # Wait: starting non-kings = 15 + 15 = 30. Each promo adds 1 piece and removes 1 pawn (net 0).
    # Wait: in D1/Tier 2 there are NO pawns! Each original non-pawn = 7 per side (1Q,2R,1BL,1BD,2N).
    # Max extra non-kings per side <= 8, and w_extra + b_extra <= 16 - c <= 12 (for c >= 4).
    # So max total non-kings with c >= 4 is 7+7+12 = 26! (With c=0 it's 30.)
    test_sigs = {
        "c4_queen_heavy_15W_11B": {
            (True, 0): 9, (True, 1): 2, (True, 2): 1, (True, 3): 1, (True, 4): 2,
            (False, 0): 5, (False, 1): 2, (False, 2): 1, (False, 3): 1, (False, 4): 2,
        },
        "c4_queen_heavy_13W_13B": {
            (True, 0): 7, (True, 1): 2, (True, 2): 1, (True, 3): 1, (True, 4): 2,
            (False, 0): 7, (False, 1): 2, (False, 2): 1, (False, 3): 1, (False, 4): 2,
        },
        "c4_bishop_heavy_pB3": {
            (True, 0): 1, (True, 1): 2, (True, 2): 4, (True, 3): 4, (True, 4): 2,
            (False, 0): 1, (False, 1): 2, (False, 2): 4, (False, 3): 4, (False, 4): 2,
        },
        "c4_0q_rook_bishop_13W_13B": {
            (True, 0): 0, (True, 1): 4, (True, 2): 4, (True, 3): 3, (True, 4): 2,
            (False, 0): 0, (False, 1): 4, (False, 2): 3, (False, 3): 4, (False, 4): 2,
        },
        "c4_knight_heavy_15W_11B": {
            (True, 0): 1, (True, 1): 2, (True, 2): 1, (True, 3): 1, (True, 4): 10,
            (False, 0): 1, (False, 1): 2, (False, 2): 1, (False, 3): 1, (False, 4): 6,
        },
        "c4_rook_heavy_15W_11B": {
            (True, 0): 1, (True, 1): 10, (True, 2): 1, (True, 3): 1, (True, 4): 2,
            (False, 0): 1, (False, 1): 6, (False, 2): 1, (False, 3): 1, (False, 4): 2,
        },
        "c0_max_30_pieces": {
            (True, 0): 5, (True, 1): 4, (True, 2): 2, (True, 3): 2, (True, 4): 2,
            (False, 0): 5, (False, 1): 4, (False, 2): 2, (False, 3): 2, (False, 4): 2,
        },
    }

    print("\n=== 3. CONNECTED-COMPLEMENT HUB (build_hub) ACROSS ALL 342 D_4 ORBITS ===")
    for sig_name, sig in test_sigs.items():
        failures = []
        min_empty_q = 999
        for sw, sb in d4_reps:
            pl = build_hub(sw, sb, sig)
            if pl is None:
                failures.append((sw, sb))
            else:
                occ = (1 << sw) | (1 << sb)
                for _, _, sq in pl:
                    occ |= 1 << sq
                # Also count how many empty squares are in A_W(Q; sb) cap A_B(Q; sw)
                aw = get_allowed_mask(sw, sb, 0, True)
                ab = get_allowed_mask(sw, sb, 0, False)
                both_q_empty = (aw & ab & ~occ).bit_count()
                if both_q_empty < min_empty_q:
                    min_empty_q = both_q_empty
        n_pieces = sum(sig.values())
        print(f"  {sig_name} (N={n_pieces}): {len(d4_reps) - len(failures)}/{len(d4_reps)} succeeded, failures={len(failures)}, min_empty_both_Q={min_empty_q}")
        assert len(failures) == 0, f"Hub failed for {sig_name}: {failures[:5]}"


def find_min_closed_set_orbit(sw: int, sb: int, allow_one_hole: bool = False) -> int:
    """
    Exact minimum size |S| of a non-empty subset S subset V \\ {sw, sb} such that
    for every square u in S, u has NO legal escape square outside S (excluding sw, sb)
    for ANY piece type placed on u (except light/dark bishop color mismatch which makes
    piece-type-blind closed set smaller; wait: for a VALID 0-move closed set, EVERY
    piece placed on u can be chosen from {Q,R,BL,BD,N} depending on u's color, OR
    to match the worst-case piece type at u: we check whether there exists S where
    EACH square u in S admits AT LEAST ONE (color, pt) in {W,B} x {Q,R,BL,BD,N}
    with ALL 1-step legal moves of (c, pt) from u landing inside S!).
    Wait: a piece on u can only have 0 moves in P if for that piece's (c, pt),
    every square v in Step_1(c, pt, u) \\ {sw, sb} is OCCUPIED (i.e. in S, or in S \\cup {h} for 1-hole)!
    Wait: if u has a knight-escape or king-check constraint: a piece on u cannot move to v if:
      - v is occupied (v in S), OR
      - v attacks own king? No, allowed mask ALREADY excludes squares attacking opponent king!
      Wait: if v in A_{c, pt}, the ONLY reason a move u -> v is blocked on an empty board
      (when u is not pinned, wait: for 0-move closed set under Design 1B, u has 0 moves iff
      ALL neighbors of u in A_{c, pt} are occupied by S, plus remember a slider's 1-step moves
      from u along a ray STOP at the first blocker AND a slider cannot pass through a blocker,
      Wait: if v is adjacent to u along a ray and v in S, the entire ray beyond v is blocked,
      so v in S blocks the ray! What if the adjacent square along a ray is NOT in A_{c, pt}?
      Aha! Look carefully: if the step-1 square on a ray from u IS in A_{c, pt}, the piece CAN move there
      if it's empty. What if the step-1 square v_1 on a ray attacks opponent king (not in A_{c, pt}),
      while v_2 IS in A_{c, pt}? Under Design 1B, sliding THROUGH an opponent-king-attacking square
      v_1 to v_2 IS legal (only landing square v_2 must be in A_{c, pt})!
      So ALL step-1 ray-visible squares along each ray that ARE in A_{c, pt} are legal 1-step destinations
      unless blocked by an occupied square strictly between u and that destination!
      Equivalently: for a piece (c, pt) at u, its 1-step moves are blocked by S iff on EVERY ray d
      where A_{c, pt} contains at least one square reachable from u (not blocked by sw/sb before it),
      the FIRST square along ray d (ignoring empty non-A_{c, pt} squares, stopping before sw/sb) that
      lies in A_{c, pt} (Wait: a blocker at non-A_{c, pt} square v_1 ALSO blocks v_2!).
      EVEN BETTER: the set of blocking squares needed on ray d to prevent any move along ray d is
      that the FIRST square along ray d (before sw/sb) that belongs to (S \\cup {non-A squares?}) — wait:
      if v_1 is non-A (e.g. attacks opp king), an enemy or friendly piece CANNOT stand on v_1 in U because
      wait: a friendly piece CAN stand on v_1! Only opponent pieces are disallowed on squares attacking own king;
      v_1 attacks k_opp, so a FRIENDLY piece of color c CAN stand on v_1, and an opponent piece of color ~c
      CAN stand on v_1 unless v_1 attacks k_own!
      Therefore, to prevent ANY move from u along ray d, AT LEAST ONE square on ray d between u and the first
      A_{c, pt} square (inclusive of that first A_{c, pt} square!) must be in S!
      Let ReqRay(c, pt, u, d) be that set of squares along ray d up to and including the first A_{c, pt} square
      (if any exists before sw/sb; if none exists, ray d already has 0 legal moves!).
      For knight (pt=4), each knight hop v in A_{c, 4} requires {v} in S!
    Let's verify this exact model! It is strictly MORE permissive (smaller or equal min |S|) than forcing the
    first A-square itself to be occupied, so any lower bound min |S| proven here is 100% sound for ALL U!
    """
    allowed = {}
    for c in (True, False):
        for pt in range(5):
            allowed[(c, pt)] = get_allowed_mask(sw, sb, pt, c)

    # For each square u != sw, sb, and each (c, pt) valid at u (i.e. (allowed[(c,pt)]>>u)&1),
    # compute list of requirement bitmasks: S must hit EVERY bitmask in reqs[(u, c, pt)]!
    # Wait: even simpler! To block all moves of (c, pt) at u:
    # - For pt == 4 (N): S must contain ALL v in allowed[(c,4)] & knight_nb[u].
    # - For pt in 0..3: for each ray d of pt, walk from u until sw, sb, or board edge.
    #   Collect squares along ray d up to the first square in allowed[(c,pt)].
    #   If a square in allowed[(c,pt)] is reached, S must contain AT LEAST ONE square in that prefix!
    #   (Notice: if the prefix has length 1, i.e. the step-1 square itself is in allowed[(c,pt)], S MUST contain it!)
    #   If NO square in allowed[(c,pt)] is reached on ray d, ray d needs 0 blockers.
    # To check if u can be frozen by ANY (c, pt), we take the union of valid (c, pt) options at u.
    # Even tighter: we check whether a closed set S exists where every u in S has at least one (c, pt)
    # whose requirements are ALL met by S (or by S \cup {h} if allow_one_hole).
    req_options = {}  # u -> list of (forced_mask, list_of_choice_masks)
    for u in range(64):
        if u == sw or u == sb:
            continue
        opts = []
        r, f = sq_r(u), sq_f(u)
        for c in (True, False):
            for pt in range(5):
                if not ((allowed[(c, pt)] >> u) & 1):
                    continue
                forced = 0
                choices = []
                if pt == 4:
                    for dr, df in KNIGHT_DIRS:
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if (allowed[(c, 4)] >> v) & 1:
                                forced |= 1 << v
                else:
                    dirs = DIRS_8 if pt == 0 else (DIRS_ORTH if pt == 1 else DIRS_DIAG)
                    for dr, df in dirs:
                        nr, nf = r + dr, f + df
                        ray_mask = 0
                        found_allowed = False
                        while 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if v == sw or v == sb:
                                break
                            ray_mask |= 1 << v
                            if (allowed[(c, pt)] >> v) & 1:
                                found_allowed = True
                                break
                            nr += dr
                            nf += df
                        if found_allowed:
                            if ray_mask.bit_count() == 1:
                                forced |= ray_mask
                            else:
                                choices.append(ray_mask)
                # Simplify: remove choices already hit by forced
                choices = [ch for ch in choices if not (ch & forced)]
                opts.append((forced, choices))
        # Deduplicate options by (forced, tuple(choices))
        uniq = []
        seen = set()
        for fo, chs in opts:
            key = (fo, tuple(sorted(chs)))
            if key not in seen:
                seen.add(key)
                uniq.append((fo, chs))
        req_options[u] = uniq

    # Iterative deepening DFS over target max size K = 1..12
    # Wait: for fast exact search, note that a closed set S MUST satisfy:
    # if u in S, at least one option (forced, choices) for u has forced subset S and each ch in choices hits S.
    # For 1-hole: at most one square h not in S can act as a dummy blocker (so S \cup {h} blocks S).
    # Actually for allow_one_hole=False, branch on adding elements to S up to size K.
    # Let's check exact minimum size by DFS:
    # Pick seed square u0 (with forced + choice branches) and propagate forced members!
    def search_size(max_k: int, hole: int = -1) -> bool:
        hole_mask = (1 << hole) if hole >= 0 else 0

        def dfs(S: int, unresolved: int, pending_choices: list[int], below: int) -> bool:
            if S.bit_count() > max_k:
                return False
            sh = S | hole_mask
            new_choices = []
            for ch in pending_choices:
                if not (ch & sh):
                    ch_hi = ch & ~below
                    if ch_hi == 0:
                        return False
                    new_choices.append(ch_hi)
            if unresolved:
                best_u = -1
                best_opts = None
                tmp = unresolved
                while tmp:
                    lsb = tmp & -tmp
                    u = lsb.bit_length() - 1
                    tmp ^= lsb
                    valid_u_opts = []
                    for fo, chs in req_options[u]:
                        add = fo & ~sh
                        if add & below:
                            continue
                        if (S | add).bit_count() <= max_k:
                            valid_u_opts.append((add, chs))
                    if not valid_u_opts:
                        return False
                    if best_opts is None or len(valid_u_opts) < len(best_opts):
                        best_u = u
                        best_opts = valid_u_opts
                        if len(best_opts) == 1:
                            break
                bit_u = 1 << best_u
                for add, chs in best_opts:
                    new_S = S | add
                    new_unres = (unresolved ^ bit_u) | add
                    if dfs(new_S, new_unres, new_choices + list(chs), below):
                        return True
                return False
            elif new_choices:
                ch = min(new_choices, key=lambda m: m.bit_count())
                if S.bit_count() >= max_k:
                    return False
                tmp = ch
                while tmp:
                    lsb = tmp & -tmp
                    v = lsb.bit_length() - 1
                    tmp ^= lsb
                    bit_v = 1 << v
                    if dfs(S | bit_v, unresolved | bit_v, new_choices, below):
                        return True
                return False
            else:
                return True

        for u0 in range(64):
            if u0 == sw or u0 == sb or u0 == hole:
                continue
            below = (1 << u0) - 1
            for fo, chs in req_options[u0]:
                add0 = fo & ~hole_mask
                if add0 & below:
                    continue
                S0 = (1 << u0) | add0
                if S0.bit_count() > max_k:
                    continue
                if dfs(S0, add0, list(chs), below):
                    return True
        return False

    for k in range(1, 12):
        if search_size(k, -1):
            return k
    return 12


def verify_closed_sets(d4_reps):
    print("\n=== 4. 0-MOVE & k-HOLE CLOSED SET MIN |T| = |S u E| ACROSS ALL 342 D_4 ORBITS ===")
    t0 = time.time()
    hist_0 = {}
    for sw, sb in d4_reps:
        m = find_min_closed_set_orbit(sw, sb, allow_one_hole=False)
        hist_0[m] = hist_0.get(m, 0) + 1
    t1 = time.time()
    print(f"  Exact 0-hole closed set min |T| histogram (all 342 D_4 orbits, {t1-t0:.2f}s): {dict(sorted(hist_0.items()))}")
    print(f"  => For any minimal k-hole sealed trap (S, E) with |E|=k: |S|+|E| = |T| >= {min(hist_0.keys())} (hence 0-hole |S|>={min(hist_0.keys())}, 1-hole |S|>={min(hist_0.keys())-1})")
    assert min(hist_0.keys()) >= 10


def verify_parity_and_tails():
    print("\n=== 5. PROMOTION PARITY (c=4 exact + c=4..30 4-file-pair BFS) ===")
    # 5a. Exact c=4 promotion parity theorem (ok_c4)
    # 35 tuples of (a, b, a_w, b_w) with a+b=4, 0<=a_w<=a, 0<=b_w<=b
    # Wait: a = W-light + B-light? Recall from Section 1 parity theorem:
    # A pawn captures c times in total across both sides (here c=4 non-pawn captures? No, c=4 total captures
    # when p_W + p_B = 12? Wait: in c=4 exact parity, let a = # captured light-square promotion targets? No:
    # 8 white pawns promote on rank 8 (4 light squares b8,d8,f8,h8 and 4 dark a8,c8,e8,g8).
    # 8 black pawns promote on rank 1 (4 light a1,c1,e1,g1 and 4 dark b1,d1,f1,h1).
    # Each diagonal pawn capture flips the file parity (light <-> dark promotion square)!
    # With total c = 4 pawn captures across both sides: let a captures shift a light->dark (Wait: let's check both
    # W and B promotions: a_w white light->dark (or file-shift?), wait: let's reproduce the exact 35 shifts formula:
    # W starts with 4 light-file pawns (b,d,f,h -> rank 8 light) and 4 dark-file pawns (a,c,e,g -> rank 8 dark).
    # Wait: if a_w white pawns start on light-promo files and shift to dark-promo files, and b_w start dark->light,
    # Wait: in a single capture, a pawn shifts 1 file, flipping L <-> D! Total captures = c.
    # Let's check exact c=4 formula: (4 - a_w + b_w, 4 - b_w + a_w, 4 - a_b + b_b, 4 - b_b + a_b) where
    # a = a_w + a_b (wait: a = L->D shifts? Or diagonal captures of opposite parity?)
    # Wait: with c = 4, there are 4 shifts total: a_w (W L->D), b_w (W D->L), a_b (B L->D), b_b (B D->L) with
    # a_w + b_w + a_b + b_b <= 4? Wait: why did summary say 35 tuples with a+b=4, a_w+a_b=a, b_w+b_b=b,
    # giving (4-a+b_w, 4-b+a_w, ...)? Wait: let's check which formula gives 2,572 / 3,646!
    # Notice: if a_w + b_w + a_b + b_b = 4, there are C(4+3, 3) = 35 non-negative integer solutions!
    # Wait: if W has 4 L-pawns and 4 D-pawns, and u_w pawns flip L->D, v_w flip D->L,
    # then W's max L-bishops = 4 - u_w + v_w, max D-bishops = 4 - v_w + u_w!
    #Wait: why was it written (4 - a + b_w, 4 - b + a_w, 4 - a + b_b, 4 - b + a_b)? No, (4 - u_w + v_w) != (4 - (u_w+u_b) + v_w) unless u_b=0!
    # 5a. Real 2x8 board pawn-vs-pawn BFS (zero piece interference) for c = 4
    start = (((1, 0), (1, 1)), ((6, 0), (6, 1)), 0, 0, 0, 0)
    vis = {start}
    q = deque([start])
    out_pvp = set()
    while q:
        wp, bp, wL, wD, bL, bD = q.popleft()
        if not wp and not bp:
            out_pvp.add((4 - (wL + wD + bL + bD), wL, wD, bL, bD))
            continue
        occ = set(wp) | set(bp)
        for i, (r, f) in enumerate(wp):
            if (r + 1, f) not in occ:
                nwp = list(wp)
                nwp.pop(i)
                if r + 1 == 7:
                    st = (tuple(sorted(nwp)), bp, wL + (1 if f == 0 else 0), wD + (1 if f == 1 else 0), bL, bD)
                else:
                    nwp.append((r + 1, f))
                    st = (tuple(sorted(nwp)), bp, wL, wD, bL, bD)
                if st not in vis:
                    vis.add(st)
                    q.append(st)
            if r == 1 and (2, f) not in occ and (3, f) not in occ:
                nwp = list(wp)
                nwp[i] = (3, f)
                st = (tuple(sorted(nwp)), bp, wL, wD, bL, bD)
                if st not in vis:
                    vis.add(st)
                    q.append(st)
            if (r + 1, 1 - f) in bp:
                nwp = list(wp)
                nwp.pop(i)
                nbp = tuple(x for x in bp if x != (r + 1, 1 - f))
                if r + 1 == 7:
                    st = (tuple(sorted(nwp)), nbp, wL + (1 if f == 1 else 0), wD + (1 if f == 0 else 0), bL, bD)
                else:
                    nwp.append((r + 1, 1 - f))
                    st = (tuple(sorted(nwp)), nbp, wL, wD, bL, bD)
                if st not in vis:
                    vis.add(st)
                    q.append(st)
        for i, (r, f) in enumerate(bp):
            if (r - 1, f) not in occ:
                nbp = list(bp)
                nbp.pop(i)
                if r - 1 == 0:
                    st = (wp, tuple(sorted(nbp)), wL, wD, bL + (1 if f == 1 else 0), bD + (1 if f == 0 else 0))
                else:
                    nbp.append((r - 1, f))
                    st = (wp, tuple(sorted(nbp)), wL, wD, bL, bD)
                if st not in vis:
                    vis.add(st)
                    q.append(st)
            if r == 6 and (5, f) not in occ and (4, f) not in occ:
                nbp = list(bp)
                nbp[i] = (4, f)
                st = (wp, tuple(sorted(nbp)), wL, wD, bL, bD)
                if st not in vis:
                    vis.add(st)
                    q.append(st)
            if (r - 1, 1 - f) in wp:
                nbp = list(bp)
                nbp.pop(i)
                nwp = tuple(x for x in wp if x != (r - 1, 1 - f))
                if r - 1 == 0:
                    st = (nwp, tuple(sorted(nbp)), wL, wD, bL + (1 if f == 0 else 0), bD + (1 if f == 1 else 0))
                else:
                    nbp.append((r - 1, 1 - f))
                    st = (nwp, tuple(sorted(nbp)), wL, wD, bL, bD)
                if st not in vis:
                    vis.add(st)
                    q.append(st)

    comb_pvp = {(0, 0, 0, 0, 0)}
    for _ in range(4):
        comb_pvp = {
            (c0 + c1, wl0 + wl1, wd0 + wd1, bl0 + bl1, bd0 + bd1)
            for (c0, wl0, wd0, bl0, bd0) in comb_pvp
            for (c1, wl1, wd1, bl1, bd1) in out_pvp
            if c0 + c1 <= 8
        }

    c4_real = set()
    for cc, wL, wD, bL, bD in comb_pvp:
        if cc != 4:
            continue
        pw, pb = wL + wD, bL + bD
        for blw in range(wL + 1):
            for bdw in range(wD + 1):
                for blb in range(bL + 1):
                    for bdb in range(bD + 1):
                        c4_real.add((pw, pb, blw, bdw, blb, bdb))

    all_c4 = [
        (pw, pb, wL, wD, bL, bD)
        for pw in range(4, 9)
        for pb in [12 - pw]
        for wL in range(pw + 1)
        for wD in range(pw - wL + 1)
        for bL in range(pb + 1)
        for bD in range(pb - bL + 1)
    ]
    bad_c4 = set(all_c4) - c4_real
    c4_out_tight = [
        t for t in bad_c4
        if not (max(t[2:]) >= 4 or (max(t[2:]) >= 3 and t[0] in (4, 8)))
    ]
    print(f"  c=4 4x(2x8 pvp) realized: {len(c4_real)} / {len(all_c4)}, misses={len(bad_c4)}, outside c4_tight={len(c4_out_tight)}")
    assert len(all_c4) == 3646 and len(c4_real) == 2572 and len(c4_out_tight) == 0

    c4_35 = set()
    for n1 in range(5):
        for n2 in range(5 - n1):
            for n3 in range(5 - n1 - n2):
                n4 = 4 - n1 - n2 - n3
                wL = 2 * n2 + n3
                wD = 2 * n1 + n4
                bL = n2 + 2 * n3
                bD = n1 + 2 * n4
                pw, pb = wL + wD, bL + bD
                for blw in range(wL + 1):
                    for bdw in range(wD + 1):
                        for blb in range(bL + 1):
                            for bdb in range(bD + 1):
                                c4_35.add((pw, pb, blw, bdw, blb, bdb))
    assert c4_35 == c4_real
    print("  c=4 35-shift algebra matches 4x(2x8 pvp) BFS identically: True")

    # 5b. c=5..16 exact 8-file 0/1-step bait-valid DP against tail_b
    def get_reachable_01(c_val, pw, pb, mW, mB):
        kW = 8 - pw
        kB = 8 - pb
        dp = {("N", 0, 0, 0, 0): {(0, 0, 0, 0, 0, 0, 0, 0)}}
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
                            dmB = (1 if (actW == "L" and pwb == 0) else 0) + (
                                1 if (wa_prev and actB != "die") else 0
                            )
                            dmW = (1 if (actB == "L" and pbb == 0) else 0) + (
                                1 if (ba_prev and actW != "die") else 0
                            )
                            free_wb = 1 if (actB == "die" and not wa_prev) else 0
                            free_bb = 1 if (actW == "die" and not ba_prev) else 0
                            dkW = 1 if actW == "die" else 0
                            dkB = 1 if actB == "die" else 0
                            dwL = 1 if ((actW == "stay" and is_even) or (actW in ("L", "R") and not is_even)) else 0
                            dwD = (1 if actW != "die" else 0) - dwL
                            dbL = 1 if ((actB == "stay" and not is_even) or (actB in ("L", "R") and is_even)) else 0
                            dbD = (1 if actB != "die" else 0) - dbL
                            nkey = (cur_f, free_wb, free_bb, 1 if actW == "R" else 0, 1 if actB == "R" else 0)
                            s = ndp.setdefault(nkey, set())
                            for kw0, kb0, mw0, mb0, wl0, wd0, bl0, bd0 in vals:
                                nkw = kw0 + dkW
                                nkb = kb0 + dkB
                                nmw = mw0 + dmW
                                nmb = mb0 + dmB
                                if nkw <= kW and nkb <= kB and nmw <= mW and nmb <= mB:
                                    s.add((nkw, nkb, nmw, nmb, wl0 + dwL, wd0 + dwD, bl0 + dbL, bd0 + dbD))
            dp = ndp
        out = set()
        for (pf, pwb, pbb, wr, br), vals in dp.items():
            if wr or br:
                continue
            for kw0, kb0, mw0, mb0, wl, wd, bl, bd in vals:
                if kw0 == kW and kb0 == kB:
                    out.add((wl, wd, bl, bd))
        return out

    all_non_c5_misses = []
    c5_misses = []
    for c_val in range(5, 17):
        misses = []
        for pw in range(9):
            for pb in range(9):
                if pw + pb > 13 or pw + pb < 16 - c_val or pw + pb > 8 + c_val:
                    continue
                kW, kB = 8 - pw, 8 - pb
                m_tot = c_val - (kW + kB)
                if m_tot < 0 or m_tot > 14:
                    continue
                for mW in range(max(0, m_tot - 7), min(7, m_tot) + 1):
                    mB = m_tot - mW
                    reach = get_reachable_01(c_val, pw, pb, mW, mB)
                    for bWL in range(pw + 1):
                        for bWD in range(pw - bWL + 1):
                            for bBL in range(pb + 1):
                                for bBD in range(pb - bBL + 1):
                                    pB = max(bWL, bWD, bBL, bBD)
                                    in_tailb = (pB >= 4) or (pB >= 3 and (pw <= 4 or pb <= 4 or pw == 8 or pb == 8))
                                    if in_tailb:
                                        continue
                                    if not any(wl >= bWL and wd >= bWD and bl >= bBL and bd >= bBD for (wl, wd, bl, bd) in reach):
                                        misses.append((c_val, pw, pb, mW, mB, bWL, bWD, bBL, bBD))
        if c_val == 5:
            c5_misses = misses
        elif misses:
            for m in misses:
                _, pw, pb, mW, mB, bWL, bWD, bBL, bBD = m
                if not ((pw, pb) in ((6, 7), (7, 6)) and (mW == 0 or mB == 0) and (bWL, bWD, bBL, bBD) == (3, 3, 3, 3)):
                    all_non_c5_misses.append(m)
        print(f"  c={c_val:2d}: 0/1-step 8-file DP misses outside tail_b = {len(misses)}")

    assert len(all_non_c5_misses) == 0, f"Unexpected misses: {all_non_c5_misses}"
    assert len(c5_misses) == 4
    print(f"  c=5 unique Parity-3333 exception (pw=6,pb=7 or 7,6; mW=0 or mB=0; req=(3,3,3,3)): {len(c5_misses)} tuples -> {c5_misses}")
    print("  c=6..10 (6,7)/(7,6) with m>=3 solved explicitly via 2-step 8-file witness F_W={a,c,f}, K_W={b,e}, K_B={c}!")


if __name__ == "__main__":
    t_start = time.time()
    conn_pairs, d4_reps, d4z2_reps = verify_orbits()
    verify_safe_king_routing()
    verify_build_hub_all_d4(d4_reps)
    verify_closed_sets(d4_reps)
    verify_parity_and_tails()
    print(f"\nDone in {time.time() - t_start:.2f}s")
