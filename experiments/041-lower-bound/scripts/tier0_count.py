"""Exact BigInt Tier 0 Counter (<= 1 man per 2x2 subgrid, Design 1B, k = 0).

Runs at BELOW_NORMAL_PRIORITY_CLASS (0x00004000) using 1 CPU thread.
"""
import ctypes
import json
import os
import sys
import time
from collections import defaultdict

# Enforce BELOW_NORMAL_PRIORITY_CLASS on Windows
if os.name == "nt":
    BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS
    )

ORIG = (1, 2, 1, 1, 2)
DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
KNIGHT_DIRS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]


def is_light(sq: int) -> int:
    r, f = divmod(sq, 8)
    return (r + f) & 1


def attacks_pt(pt: int, u: int, v: int) -> bool:
    if u == v:
        return False
    ru, fu = divmod(u, 8)
    rv, fv = divmod(v, 8)
    dr, df = abs(ru - rv), abs(fu - fv)
    if pt == 0:
        return dr == 0 or df == 0 or dr == df
    if pt == 1:
        return dr == 0 or df == 0
    if pt in (2, 3):
        return dr == df
    return (dr == 1 and df == 2) or (dr == 2 and df == 1)


def is_connected_pt(sw: int, sb: int, pt: int, own_is_w: bool) -> bool:
    k_opp = sb if own_is_w else sw
    allowed = 0
    for sq in range(64):
        if sq == sw or sq == sb:
            continue
        if pt == 2 and not is_light(sq):
            continue
        if pt == 3 and is_light(sq):
            continue
        if not attacks_pt(pt, sq, k_opp):
            allowed |= 1 << sq
    if not allowed:
        return False
    start = (allowed & -allowed).bit_length() - 1
    vis = 1 << start
    q = [start]
    head = 0
    while head < len(q):
        u = q[head]
        head += 1
        r, f = divmod(u, 8)
        if pt == 4:
            for dr, df in KNIGHT_DIRS:
                nr, nf = r + dr, f + df
                if 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    bit = 1 << v
                    if (allowed & bit) and not (vis & bit):
                        vis |= bit
                        q.append(v)
        else:
            d_start = 4 if pt in (2, 3) else 0
            d_end = 4 if pt == 1 else 8
            for dr, df in DIRS[d_start:d_end]:
                nr, nf = r + dr, f + df
                while 0 <= nr < 8 and 0 <= nf < 8:
                    v = nr * 8 + nf
                    if v == sw or v == sb:
                        break
                    bit = 1 << v
                    if (allowed & bit) and not (vis & bit):
                        vis |= bit
                        q.append(v)
                    nr += dr
                    nf += df
    return vis == allowed


def d4_transform(sq: int, sym: int) -> int:
    r, f = divmod(sq, 8)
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


def build_d4z2_orbits():
    orbits = {}
    for sw in range(64):
        rw, fw = divmod(sw, 8)
        for sb in range(64):
            rb, fb = divmod(sb, 8)
            if max(abs(rw - rb), abs(fw - fb)) < 2:
                continue
            if not all(
                is_connected_pt(sw, sb, pt, True) and is_connected_pt(sw, sb, pt, False)
                for pt in range(5)
            ):
                continue
            canon = min(
                min((d4_transform(sw, s), d4_transform(sb, s)),
                    (d4_transform(sb, s), d4_transform(sw, s)))
                for s in range(8)
            )
            if canon not in orbits:
                orbits[canon] = [canon[0], canon[1], 0]
            orbits[canon][2] += 1
    return list(orbits.values())


def count_independent_sets_exact():
    valid_rows = [m for m in range(256) if (m & (m << 1)) == 0]
    dp = defaultdict(int)
    for m in valid_rows:
        dp[(m, m.bit_count())] += 1
    for _ in range(1, 8):
        ndp = defaultdict(int)
        for (pm, cnt), v in dp.items():
            forb = pm | (pm << 1) | (pm >> 1)
            for m in valid_rows:
                if (m & forb) == 0:
                    ndp[(m, cnt + m.bit_count())] += v
        dp = ndp
    by_k = defaultdict(int)
    for (_, k), v in dp.items():
        by_k[k] += v
    return dict(by_k)


def count_orbit_tier0(sw: int, sb: int):
    """Exact rank-DP for one (sw, sb) pair:
    Returns (t0_nw8_nb8_raw, t0_bishop_tail_4way_union) for placements (1x; multiply by 2 for stm).
    t0_nw8_nb8_raw counts all king-independent placements of non-king pieces with
    nw <= 8, nb <= 8, nw + nb <= 14.
    t0_bishop_tail_4way_union sums over T in {wBL, wBD, bBL, bBD} the placements with T >= 4
    (among nw <= 8, nb <= 8, nw + nb <= 14).
    """
    rw, fw = divmod(sw, 8)
    rb, fb = divmod(sb, 8)

    # Allowed non-king squares must satisfy cheb(sq, sw) >= 2 and cheb(sq, sb) >= 2
    rank_avail = [0] * 8
    w_cnt = [0] * 64
    b_cnt = [0] * 64
    w_masks = [0] * 64
    b_masks = [0] * 64
    for sq in range(64):
        r, f = divmod(sq, 8)
        if max(abs(r - rw), abs(f - fw)) < 2 or max(abs(r - rb), abs(f - fb)) < 2:
            continue
        rank_avail[r] |= 1 << f
        light = (r + f) & 1
        wm = 0
        bm = 0
        for pt in range(5):
            if pt == 2 and not light:
                continue
            if pt == 3 and light:
                continue
            if not attacks_pt(pt, sq, sb):
                wm |= 1 << pt
            if not attacks_pt(pt, sq, sw):
                bm |= 1 << pt
        w_masks[sq] = wm
        b_masks[sq] = bm
        w_cnt[sq] = wm.bit_count()
        b_cnt[sq] = bm.bit_count()

    valid_rows = [m for m in range(256) if (m & (m << 1)) == 0]
    row_to_idx = {m: i for i, m in enumerate(valid_rows)}
    row_compat_idx = [
        [row_to_idx[nm] for nm in valid_rows if (nm & (m | (m << 1) | (m >> 1))) == 0]
        for m in valid_rows
    ]

    # 1. Main Tier 0 rank DP: packed key = (m_idx << 8) | (nw << 4) | nb
    rank_polys = []
    for r in range(8):
        avail = rank_avail[r]
        mp = {}
        for m_idx, m in enumerate(valid_rows):
            if (m & ~avail) != 0:
                continue
            poly = {(0, 0): 1}
            mm = m
            while mm:
                lsb = mm & -mm
                f = lsb.bit_length() - 1
                mm ^= lsb
                sq = r * 8 + f
                wc, bc = w_cnt[sq], b_cnt[sq]
                npoly = defaultdict(int)
                for (dw, db), val in poly.items():
                    if wc:
                        npoly[(dw + 1, db)] += val * wc
                    if bc:
                        npoly[(dw, db + 1)] += val * bc
                poly = dict(npoly)
            mp[m_idx] = list(poly.items())
        rank_polys.append(mp)

    dp = defaultdict(int)
    for m_idx, terms in rank_polys[0].items():
        base = m_idx << 8
        for (dw, db), val in terms:
            if dw <= 8 and db <= 8 and dw + db <= 14:
                dp[base | (dw << 4) | db] += val

    for r in range(1, 8):
        ndp = defaultdict(int)
        mp_r = rank_polys[r]
        for key, v in dp.items():
            pm_idx = key >> 8
            nw = (key >> 4) & 15
            nb = key & 15
            rem_s = 14 - nw - nb
            rem_w = 8 - nw
            rem_b = 8 - nb
            for m_idx in row_compat_idx[pm_idx]:
                terms = mp_r.get(m_idx)
                if terms is None:
                    continue
                base = m_idx << 8
                for (dw, db), mult in terms:
                    if dw <= rem_w and db <= rem_b and dw + db <= rem_s:
                        ndp[base | ((nw + dw) << 4) | (nb + db)] += v * mult
        dp = ndp

    raw_tot = sum(dp.values())

    # 2. Exact 4-way bishop tail (T >= 4 for T in {wBL, wBD, bBL, bBD})
    # Packed key = (m_idx << 12) | (nw << 8) | (nb << 4) | tb
    # Pruning: tb + 2 * (7 - r) >= 4 (at most 2 same-colour squares per rank!)
    tail_4way = 0
    for target_is_w in (True, False):
        for b_pt in (2, 3):
            b_bit = 1 << b_pt
            r_polys_b = []
            for r in range(8):
                avail = rank_avail[r]
                mp = {}
                for m_idx, m in enumerate(valid_rows):
                    if (m & ~avail) != 0:
                        continue
                    poly = {(0, 0, 0): 1}
                    mm = m
                    while mm:
                        lsb = mm & -mm
                        f = lsb.bit_length() - 1
                        mm ^= lsb
                        sq = r * 8 + f
                        wc = w_cnt[sq]
                        bc = b_cnt[sq]
                        has_tb = 1 if ((w_masks[sq] if target_is_w else b_masks[sq]) & b_bit) else 0
                        npoly = defaultdict(int)
                        for (dw, db, dtb), val in poly.items():
                            if target_is_w:
                                if wc - has_tb > 0:
                                    npoly[(dw + 1, db, dtb)] += val * (wc - has_tb)
                                if has_tb:
                                    npoly[(dw + 1, db, min(4, dtb + 1))] += val
                                if bc:
                                    npoly[(dw, db + 1, dtb)] += val * bc
                            else:
                                if wc:
                                    npoly[(dw + 1, db, dtb)] += val * wc
                                if bc - has_tb > 0:
                                    npoly[(dw, db + 1, dtb)] += val * (bc - has_tb)
                                if has_tb:
                                    npoly[(dw, db + 1, min(4, dtb + 1))] += val
                        poly = dict(npoly)
                    mp[m_idx] = list(poly.items())
                r_polys_b.append(mp)

            dp_b = defaultdict(int)
            for m_idx, terms in r_polys_b[0].items():
                base = m_idx << 12
                for (dw, db, dtb), val in terms:
                    if dw <= 8 and db <= 8 and dw + db <= 14:
                        dp_b[base | (dw << 8) | (db << 4) | dtb] += val
            for r in range(1, 8):
                ndp_b = defaultdict(int)
                mp_r = r_polys_b[r]
                min_tb_needed = max(0, 4 - 2 * (7 - r))
                for key, v in dp_b.items():
                    pm_idx = key >> 12
                    nw = (key >> 8) & 15
                    nb = (key >> 4) & 15
                    tb = key & 15
                    rem_s = 14 - nw - nb
                    rem_w = 8 - nw
                    rem_b = 8 - nb
                    # Also tb + (rem_w if target_is_w else rem_b) >= 4
                    if tb + (rem_w if target_is_w else rem_b) < 4:
                        continue
                    for m_idx in row_compat_idx[pm_idx]:
                        terms = mp_r.get(m_idx)
                        if terms is None:
                            continue
                        base = m_idx << 12
                        for (dw, db, dtb), mult in terms:
                            ntb = tb + dtb
                            if ntb > 4:
                                ntb = 4
                            if ntb >= min_tb_needed and dw <= rem_w and db <= rem_b and dw + db <= rem_s:
                                ndp_b[base | ((nw + dw) << 8) | ((nb + db) << 4) | ntb] += v * mult
                dp_b = ndp_b
            tail_4way += sum(v for k, v in dp_b.items() if (k & 15) == 4)

    return raw_tot, tail_4way


def main():
    t0 = time.time()
    indep_by_k = count_independent_sets_exact()
    orbits = build_d4z2_orbits()
    assert sum(o[2] for o in orbits) == 2684

    raw_placements = 0
    tail_b_placements = 0
    for sw, sb, mult in orbits:
        r_orb, t_orb = count_orbit_tier0(sw, sb)
        raw_placements += mult * r_orb
        tail_b_placements += mult * t_orb

    # Upper bound on placements with pw + pb >= 13 (requires nw+nb in {13,14} and s_w+s_b <= 1):
    # At most 1 piece can be R or N (otherwise s >= 2), and all other 12..14 pieces must be a SINGLE
    # type in {Q_w, BL_w, BD_w, Q_b, BL_b, BD_b}. Even more loosely, among all 8x8 king-independent sets
    # of size k in {15, 16} (4,142,000 + 281,571 = 4,423,571), each has at most 14 non-king squares,
    # 6 choices of repeated type, and at most (14*4 + 1) choices for optional <=1 R/N piece.
    k15_16 = indep_by_k[15] + indep_by_k[16]
    ub_pw13p_placements = k15_16 * 6 * (14 * 4 + 1)

    proven_placements = raw_placements - tail_b_placements - ub_pw13p_placements
    proven_positions = 2 * proven_placements

    elapsed = time.time() - t0
    out = {
        "python_version": sys.version.split()[0],
        "elapsed_seconds": round(elapsed, 3),
        "indep_sets_8x8_k14_15_16": {
            "k14": indep_by_k[14],
            "k15": indep_by_k[15],
            "k16": indep_by_k[16],
        },
        "orbits_d4z2": len(orbits),
        "tier0_raw_placements_nw8_nb8_S14": str(raw_placements),
        "tier0_bishop_tail_4way_ub_placements": str(tail_b_placements),
        "tier0_pw13p_ub_placements": str(ub_pw13p_placements),
        "tier0_proven_placements": str(proven_placements),
        "tier0_proven_positions_2x": str(proven_positions),
        "tier0_proven_positions_sci": f"{proven_positions:.6e}",
    }
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main()
