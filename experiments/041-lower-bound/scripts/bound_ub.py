"""
bound_ub.py: Exact BigInt Upper Bounds (U_B, U_{B,+}, U_{B,0}, U_{parity_extra})
and Net Proven Lower Bounds for Tier 0, Tier 2, Tier 2+, and Combined Tier 2 + Tier 2+.

All computations run single-threaded at BELOW_NORMAL_PRIORITY_CLASS (0x00004000)
across all 342 D_4 orbit representatives (2,684 K_conn king pairs).
"""

import ctypes
import json
import math
import os
import platform
import sys
import time

# Enforce BELOW_NORMAL_PRIORITY_CLASS on Windows
if os.name == "nt":
    try:
        ctypes.windll.kernel32.SetPriorityClass(-1, 0x00004000)
    except Exception:
        pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXP_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

import phase1_reachability_check as prc

BITS = 136
ME = (1 << BITS) - 1
MASK16 = (1 << (16 * BITS)) - 1


def build_d4_orbits():
    d4_map = {}
    for sw in range(64):
        for sb in range(64):
            if prc.cheb(sw, sb) < 2:
                continue
            ok = True
            for pt in range(5):
                if not prc.is_connected_pt(sw, sb, pt, True) or not prc.is_connected_pt(sw, sb, pt, False):
                    ok = False
                    break
            if not ok:
                continue
            can = min((prc.d4_transform(sw, s), prc.d4_transform(sb, s)) for s in range(8))
            d4_map.setdefault(can, []).append((sw, sb))
    reps = sorted(d4_map.keys())
    weights = [len(d4_map[k]) for k in reps]
    assert len(reps) == 342
    assert sum(weights) == 2684
    return reps, weights


# ============================================================================
# 1. TIER 0 (F_0: <= 1 man per 2x2 subgrid) EXACT DP & U_{B,move}(F_0)
# ============================================================================

VALID_F0_ROWS = [m for m in range(256) if (m & (m << 1)) == 0]


def tier0_orbit_counts(sw: int, sb: int):
    """
    Exact BigInt DP over F_0 (<= 1 man per 2x2 subgrid, including kings sw, sb).
    Returns:
      tot_placements: total F_0 placements on (sw, sb)
      bad_placements: placements in B_{move}(F_0) where:
        - (nw == 0) != (nb == 0), OR
        - nw == 1 or nb == 1, OR
        - W has no piece with >= 2 guaranteed empty Cheb=1 moves (max_gr(W) < 2), OR
        - B has no piece with >= 2 guaranteed empty Cheb=1 moves (max_gr(B) < 2).
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    gr_w = [[0] * 64 for _ in range(5)]
    gr_b = [[0] * 64 for _ in range(5)]
    for am, gr in ((aw, gr_w), (ab, gr_b)):
        for pt in range(4):
            dirs = prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG)
            for u in range(64):
                if not ((am[pt] >> u) & 1):
                    continue
                r, f = u >> 3, u & 7
                c = 0
                for dr, df in dirs:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8 and ((am[pt] >> (nr * 8 + nf)) & 1):
                        c += 1
                gr[pt][u] = c

    km = 0
    for k in (sw, sb):
        kr, kf = k >> 3, k & 7
        for dr in (-1, 0, 1):
            for df in (-1, 0, 1):
                if 0 <= kr + dr < 8 and 0 <= kf + df < 8:
                    km |= 1 << ((kr + dr) * 8 + kf + df)

    dp = {0: {(0, 0, 0, 0): 1}}
    for r in range(8):
        ndp = {}
        rkm = (km >> (r * 8)) & 255
        for m in VALID_F0_ROWS:
            if m & rkm:
                continue
            rf = {(0, 0, 0, 0): 1}
            for f in range(8):
                if not ((m >> f) & 1):
                    continue
                u = r * 8 + f
                w0 = sum(1 for pt in range(5) if ((aw[pt] >> u) & 1) and gr_w[pt][u] < 2)
                w1 = sum(1 for pt in range(5) if ((aw[pt] >> u) & 1) and gr_w[pt][u] >= 2)
                b0 = sum(1 for pt in range(5) if ((ab[pt] >> u) & 1) and gr_b[pt][u] < 2)
                b1 = sum(1 for pt in range(5) if ((ab[pt] >> u) & 1) and gr_b[pt][u] >= 2)
                nrf = {}
                for (nw, nb, hw, hb), mult in rf.items():
                    if nw + nb < 14:
                        if nw < 8:
                            if w0:
                                k = (nw + 1, nb, hw, hb)
                                nrf[k] = nrf.get(k, 0) + mult * w0
                            if w1:
                                k = (nw + 1, nb, 1, hb)
                                nrf[k] = nrf.get(k, 0) + mult * w1
                        if nb < 8:
                            if b0:
                                k = (nw, nb + 1, hw, hb)
                                nrf[k] = nrf.get(k, 0) + mult * b0
                            if b1:
                                k = (nw, nb + 1, hw, 1)
                                nrf[k] = nrf.get(k, 0) + mult * b1
                rf = nrf
            row_tot = {}
            for pm, pd in dp.items():
                if (pm & m) or (pm & (m << 1)) or (pm & (m >> 1)):
                    continue
                for k, v in pd.items():
                    row_tot[k] = row_tot.get(k, 0) + v
            if not row_tot:
                continue
            res = {}
            for (nw, nb, hw, hb), v in row_tot.items():
                for (dnw, dnb, dhw, dgb), mult in rf.items():
                    nnw, nnb = nw + dnw, nb + dnb
                    if nnw <= 8 and nnb <= 8 and nnw + nnb <= 14:
                        k = (nnw, nnb, hw | dhw, hb | dgb)
                        res[k] = res.get(k, 0) + v * mult
            if res:
                ndp[m] = res
        dp = ndp

    tot = 0
    bad = 0
    for pd in dp.values():
        for (nw, nb, hw, hb), v in pd.items():
            tot += v
            if (nw > 0 or nb > 0) and (nw < 2 or nb < 2 or hw == 0 or hb == 0):
                bad += v
    return tot, bad


# ============================================================================
# 2. TIER 2 EXACT UPPER BOUNDS: U_parity_extra, U_{B,move}, U_{B,frag}, U_{B,trap}
# ============================================================================

def parity_3333_exact_orbit(sw: int, sb: int) -> int:
    """
    Exact DP upper bound for the 4 c=5 Parity-3333 exception tuples:
      N = nw + nb = 25, {nw, nb} in {{12, 13}, {11, 14}},
      wBL >= 4, wBD >= 4, bBL >= 4, bBD >= 4.
    Since BL lives exclusively on light squares and BD on dark squares,
    the light and dark subboards are 100% independent!
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]

    def color_poly(target_light: int):
        # Track (nw, nb, wB_cap4, bB_cap4) where wB/bB counts pt == (2 if target_light else 3)
        b_pt = 2 if target_light else 3
        dp = {(0, 0, 0, 0): 1}
        for sq in range(64):
            if sq == sw or sq == sb:
                continue
            r, f = sq >> 3, sq & 7
            if ((r + f) & 1) != target_light:
                continue
            wb = 1 if ((aw[b_pt] >> sq) & 1) else 0
            wn = sum((aw[pt] >> sq) & 1 for pt in range(5) if pt != b_pt)
            bb = 1 if ((ab[b_pt] >> sq) & 1) else 0
            bn = sum((ab[pt] >> sq) & 1 for pt in range(5) if pt != b_pt)
            ndp = dict(dp)
            for (nw, nb, cwb, cbb), v in dp.items():
                if nw < 14:
                    if wn:
                        k = (nw + 1, nb, cwb, cbb)
                        ndp[k] = ndp.get(k, 0) + v * wn
                    if wb:
                        k = (nw + 1, nb, min(4, cwb + 1), cbb)
                        ndp[k] = ndp.get(k, 0) + v * wb
                if nb < 14:
                    if bn:
                        k = (nw, nb + 1, cwb, cbb)
                        ndp[k] = ndp.get(k, 0) + v * bn
                    if bb:
                        k = (nw, nb + 1, cwb, min(4, cbb + 1))
                        ndp[k] = ndp.get(k, 0) + v * bb
            dp = ndp
        return dp

    dp_l = color_poly(1)
    dp_d = color_poly(0)
    # Extract wBL==4, bBL==4 from dp_l, and wBD==4, bBD==4 from dp_d
    l_by_nb = {}
    for (nw, nb, cwb, cbb), v in dp_l.items():
        if cwb == 4 and cbb == 4:
            l_by_nb[(nw, nb)] = l_by_nb.get((nw, nb), 0) + v
    d_by_nb = {}
    for (nw, nb, cwb, cbb), v in dp_d.items():
        if cwb == 4 and cbb == 4:
            d_by_nb[(nw, nb)] = d_by_nb.get((nw, nb), 0) + v

    ans = 0
    for (nwl, nbl), vl in l_by_nb.items():
        for tw, tb in ((12, 13), (13, 12), (11, 14), (14, 11)):
            nwd, nbd = tw - nwl, tb - nbl
            if (nwd, nbd) in d_by_nb:
                ans += vl * d_by_nb[(nwd, nbd)]
    return ans


def convolve_block_polys(polys_list):
    """Convolve list of block_poly[nw][nb] (9x9) -> packed rows[nw] (16 ints)."""
    cur = [0] * 16
    cur[0] = 1
    for poly in polys_list:
        nxt = [0] * 16
        for nw1 in range(16):
            r1 = cur[nw1]
            if not r1:
                continue
            for nw2 in range(min(len(poly), 16 - nw1)):
                row2 = poly[nw2]
                ns = nw1 + nw2
                for nb2 in range(len(row2)):
                    w2 = row2[nb2]
                    if w2:
                        nxt[ns] += w2 * ((r1 << (nb2 * BITS)) & MASK16)
        cur = nxt
    return cur


def convolve_d_block_polys(d_polys_list, max_d: int):
    """Convolve list of d_poly[d][nw][nb] -> packed dp[d][nw] (0..max_d)."""
    cur = [[0] * 16 for _ in range(max_d + 1)]
    cur[0][0] = 1
    for poly in d_polys_list:
        nxt = [[0] * 16 for _ in range(max_d + 1)]
        for d1 in range(max_d + 1):
            for nw1 in range(16):
                r1 = cur[d1][nw1]
                if not r1:
                    continue
                for d2 in range(max_d + 1 - d1):
                    ds = d1 + d2
                    p2 = poly[d2]
                    for nw2 in range(min(len(p2), 16 - nw1)):
                        ns = nw1 + nw2
                        r2 = p2[nw2]
                        for nb2 in range(len(r2)):
                            w2 = r2[nb2]
                            if w2:
                                nxt[ds][ns] += w2 * ((r1 << (nb2 * BITS)) & MASK16)
        cur = nxt
    return cur


def get_cfgs(sw: int, sb: int):
    """Reproduce count_dp.cpp Tier 2+ V_1step checking configs on (sw, sb)."""
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    rb, fb = sb >> 3, sb & 7
    cfgs = []
    for d, (dr, df) in enumerate(prc.DIRS_8):
        nr, nf = rb + dr, fb + df
        prefix = []
        while 0 <= nr < 8 and 0 <= nf < 8:
            sq = nr * 8 + nf
            if sq == sw:
                break
            for pt in range(4):
                if pt == 1 and d >= 4:
                    continue
                if (pt == 2 or pt == 3) and d < 4:
                    continue
                is_lt = ((nr + nf) & 1) == 1
                if pt == 2 and not is_lt:
                    continue
                if pt == 3 and is_lt:
                    continue
                d_start = 4 if (pt == 2 or pt == 3) else 0
                d_end = 4 if pt == 1 else 8
                v1step = []
                for dp in range(d_start, d_end):
                    pr, pf = nr + prc.DIRS_8[dp][0], nf + prc.DIRS_8[dp][1]
                    if 0 <= pr < 8 and 0 <= pf < 8:
                        v = pr * 8 + pf
                        if v != sw and v != sb and ((aw[pt] >> v) & 1):
                            v1step.append(v)
                if v1step:
                    cfgs.append((sq, pt, tuple(prefix), tuple(v1step)))
            prefix.append(sq)
            nr += dr
            nf += df
    for dr, df in prc.KNIGHT_DIRS:
        nr, nf = rb + dr, fb + df
        if 0 <= nr < 8 and 0 <= nf < 8:
            sq = nr * 8 + nf
            if sq == sw:
                continue
            v1step = []
            for kdr, kdf in prc.KNIGHT_DIRS:
                pr, pf = nr + kdr, nf + kdf
                if 0 <= pr < 8 and 0 <= pf < 8:
                    v = pr * 8 + pf
                    if (aw[4] >> v) & 1:
                        v1step.append(v)
            if v1step:
                cfgs.append((sq, 4, (), tuple(v1step)))
    return cfgs


def bmove_and_t2p_orbit(sw: int, sb: int):
    """
    Computes exact BigInt placements for:
      1) Tier 2 B_{move}: (nw==0 != nb==0) | (1<=nw<=8) | (1<=nb<=8) | (nw>=9 & sum d_W<=4) | (nb>=9 & sum d_B<=4)
      2) Tier 2+ B_{+, move}:
         - nw<=8 or nb<=8 (exact within U_+(cfg) via unapply_sq + apply_occ_only on V_1step),
         - nw>=9 & nb>=9 & (sum d_W(Y)<=4 or sum d_B(Y)<=4): exact sum_{Y} sum_v chk_w(v, Y[v]) via (cnt, wsum) block DP!
         - plus Parity-3333 on U_+(cfg) (125 * p3333).
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    cw = [sum((aw[pt] >> u) & 1 for pt in range(5)) for u in range(64)]
    cb = [sum((ab[pt] >> u) & 1 for pt in range(5)) for u in range(64)]

    cfgs = get_cfgs(sw, sb)
    chk_w_pt = [[0] * 5 for _ in range(64)]
    cw_w = [0] * 64
    for sq, pt, ray, v1step in cfgs:
        for v in v1step:
            chk_w_pt[v][pt] += 1
            cw_w[v] += 1

    blocks = [[(2 * br + dr) * 8 + (4 * bc + dc) for dr in range(2) for dc in range(4)] for br in range(4) for bc in range(2)]

    nb1 = {}
    for is_w in (True, False):
        am = aw if is_w else ab
        for pt in range(5):
            arr = [0] * 64
            dirs = prc.KNIGHT_DIRS if pt == 4 else (prc.DIRS_8 if pt == 0 else (prc.DIRS_ORTH if pt == 1 else prc.DIRS_DIAG))
            for u in range(64):
                if not ((am[pt] >> u) & 1):
                    continue
                r, f = u >> 3, u & 7
                m = 0
                for dr, df in dirs:
                    nr, nf = r + dr, f + df
                    if 0 <= nr < 8 and 0 <= nf < 8:
                        v = nr * 8 + nf
                        if (am[pt] >> v) & 1:
                            m |= 1 << v
                arr[u] = m
            nb1[(is_w, pt)] = arr

    polys_unc = []
    polys_w = []
    polys_b = []
    for sqs in blocks:
        king_loc = sum((1 << i) for i, sq in enumerate(sqs) if sq == sw or sq == sb)
        loc_nb = {
            (c, pt): [sum((1 << j) for j, sq2 in enumerate(sqs) if (nb1[(c, pt)][sq] >> sq2) & 1) for sq in sqs]
            for c in (True, False) for pt in range(5)
        }
        free_loc = [i for i in range(8) if not ((king_loc >> i) & 1)]

        upoly = [[0] * 9 for _ in range(9)]
        upoly[0][0] = 1
        for i in free_loc:
            sq = sqs[i]
            wc, bc = cw[sq], cb[sq]
            nup = [[0] * 9 for _ in range(9)]
            for nw in range(9):
                for nb in range(9):
                    v = upoly[nw][nb]
                    if not v:
                        continue
                    nup[nw][nb] += v
                    if wc and nw < 8:
                        nup[nw + 1][nb] += v * wc
                    if bc and nb < 8:
                        nup[nw][nb + 1] += v * bc
            upoly = nup
        polys_unc.append(upoly)

        def calc_side_deriv(target_w: bool):
            pc = [[[0] * 9 for _ in range(9)] for _ in range(5)]
            pw = [[[0] * 9 for _ in range(9)] for _ in range(5)]
            for om_sub in range(1 << len(free_loc)):
                occ_loc = sum((1 << free_loc[bi]) for bi in range(len(free_loc)) if (om_sub >> bi) & 1)
                emp_loc = 255 & ~occ_loc & ~king_loc
                occ_cnt = occ_loc.bit_count()
                dp = {(0, 0): (1, 0)}
                for i in range(8):
                    if not ((occ_loc >> i) & 1):
                        continue
                    sq = sqs[i]
                    c_other = cb[sq] if target_w else cw[sq]
                    w_other = 0 if target_w else cw_w[sq]
                    hm = {}
                    am_t = aw if target_w else ab
                    for pt in range(5):
                        if (am_t[pt] >> sq) & 1:
                            h = loc_nb[(target_w, pt)][i] & emp_loc
                            prev = hm.get(h, (0, 0))
                            hm[h] = (prev[0] + 1, prev[1] + (chk_w_pt[sq][pt] if target_w else 0))
                    ndp = {}
                    for (nw_c, hm_c), (vc, vw) in dp.items():
                        if c_other:
                            k = (nw_c, hm_c)
                            prev = ndp.get(k, (0, 0))
                            ndp[k] = (prev[0] + vc * c_other, prev[1] + vw * c_other + vc * w_other)
                        for h, (cnt, wh) in hm.items():
                            nh = hm_c | h
                            if nh.bit_count() <= 4:
                                k = (nw_c + 1, nh)
                                prev = ndp.get(k, (0, 0))
                                ndp[k] = (prev[0] + vc * cnt, prev[1] + vw * cnt + vc * wh)
                    dp = ndp
                for (nw_c, hm_c), (vc, vw) in dp.items():
                    d = hm_c.bit_count()
                    if target_w:
                        pc[d][nw_c][occ_cnt - nw_c] += vc
                        pw[d][nw_c][occ_cnt - nw_c] += vw
                    else:
                        pc[d][occ_cnt - nw_c][nw_c] += vc
                        pw[d][occ_cnt - nw_c][nw_c] += vw
            return pc, pw

        polys_w.append(calc_side_deriv(True))
        polys_b.append(calc_side_deriv(False))

    # Tier 2 unconstrained totals for nw<=8 or nb<=8 (excluding nw==0 & nb==0)
    full_rows = convolve_block_polys(polys_unc)
    t2_small = 0
    for nw in range(16):
        r = full_rows[nw]
        for nb in range(16):
            if nw + nb > 26:
                break
            if nw == 0 and nb == 0:
                continue
            if nw <= 8 or nb <= 8:
                t2_small += (r >> (nb * BITS)) & ME

    # Exact (cnt, wsum) convolution across 8 blocks for d <= 4!
    def conv_deriv(plist):
        cc = [[0] * 16 for _ in range(5)]
        cw_dp = [[0] * 16 for _ in range(5)]
        cc[0][0] = 1
        for pc, pw in plist:
            ncc = [[0] * 16 for _ in range(5)]
            ncw = [[0] * 16 for _ in range(5)]
            for d1 in range(5):
                for nw1 in range(16):
                    rc1, rw1 = cc[d1][nw1], cw_dp[d1][nw1]
                    if not rc1 and not rw1:
                        continue
                    for d2 in range(5 - d1):
                        ds = d1 + d2
                        p2c, p2w = pc[d2], pw[d2]
                        for nw2 in range(min(9, 16 - nw1)):
                            ns = nw1 + nw2
                            r2c, r2w = p2c[nw2], p2w[nw2]
                            for nb2 in range(9):
                                w2c, w2w = r2c[nb2], r2w[nb2]
                                if w2c:
                                    ncc[ds][ns] += w2c * ((rc1 << (nb2 * BITS)) & MASK16)
                                    ncw[ds][ns] += w2c * ((rw1 << (nb2 * BITS)) & MASK16)
                                if w2w:
                                    ncw[ds][ns] += w2w * ((rc1 << (nb2 * BITS)) & MASK16)
            cc, cw_dp = ncc, ncw
        return cc, cw_dp

    cw_c, cw_wsum = conv_deriv(polys_w)
    cb_c, cb_wsum = conv_deriv(polys_b)

    t2_dw4 = 0
    t2_db4 = 0
    t2p_dw4 = 0
    t2p_db4 = 0
    for d in range(5):
        for nw in range(9, 16):
            rcw, rww = cw_c[d][nw], cw_wsum[d][nw]
            rcb, rwb = cb_c[d][nw], cb_wsum[d][nw]
            for nb in range(9, 16):
                if nw + nb > 26:
                    break
                t2_dw4 += (rcw >> (nb * BITS)) & ME
                t2p_dw4 += (rww >> (nb * BITS)) & ME
                t2_db4 += (rcb >> (nb * BITS)) & ME
                t2p_db4 += (rwb >> (nb * BITS)) & ME

    t2_bmove = t2_small + t2_dw4 + t2_db4

    # Tier 2+ nw<=8 or nb<=8: exact inside U_+(cfg) via unapply_sq + apply_occ_only on v1step!
    def unapply_sq(rows, c_w, c_b):
        cur = list(rows)
        for nw in range(16):
            if c_b:
                r = cur[nw]
                vals = [(r >> (nb * BITS)) & ME for nb in range(16)]
                for nb in range(1, 16):
                    vals[nb] -= c_b * vals[nb - 1]
                cur[nw] = sum(vals[nb] << (nb * BITS) for nb in range(16))
            if c_w and nw > 0:
                cur[nw] -= c_w * cur[nw - 1]
        return cur

    def apply_occ_only(rows, c_w, c_b):
        nxt = [0] * 16
        for nw in range(16):
            r = rows[nw]
            if not r:
                continue
            if c_w and nw < 15:
                nxt[nw + 1] += c_w * r
            if c_b:
                nxt[nw] += c_b * ((r << BITS) & MASK16)
        return nxt

    t2p_small = 0
    for sq, pt, ray, v1step in cfgs:
        dp = unapply_sq(full_rows, cw[sq], cb[sq])
        for u in ray:
            dp = unapply_sq(dp, cw[u], cb[u])
        dp_all = dp
        dp_occ = list(dp)
        for v in v1step:
            dp_occ = unapply_sq(dp_occ, cw[v], cb[v])
        for v in v1step:
            dp_occ = apply_occ_only(dp_occ, cw[v], cb[v])
        for nw in range(15):
            r_all = dp_all[nw]
            r_occ = dp_occ[nw]
            for nb in range(16):
                if nw + 1 + nb > 26:
                    break
                if (nw + 1 <= 8) or (nb <= 8):
                    t2p_small += ((r_all >> (nb * BITS)) & ME) - ((r_occ >> (nb * BITS)) & ME)

    t2p_bmove = t2p_small + t2p_dw4 + t2p_db4

    # Exact max checking moves from a single White piece at v is <= 5, and nw <= 25 => M_+(Y) <= 125.
    p3333 = parity_3333_exact_orbit(sw, sb)
    t2p_p3333 = 125 * p3333

    return t2_bmove, t2p_bmove, p3333, t2p_p3333


def bfrag_orbit(sw: int, sb: int):
    """
    Computes exact BigInt upper bounds for B_{frag} (Tier 2 and Tier 2+):
      Tier 2 B_{frag}:
        1) no_2x2 (128-state row DP): no empty 2x2 block Q_0,
        2) max_4x8 >= 19: left_4x8_occ >= 19 or right_4x8_occ >= 19 (<= 18 per half otherwise),
        3) all_4x4 >= 7: identically 0 by Pigeonhole Principle (4 * 7 = 28 > 26),
        4) BL >= 8 or BD >= 8: >= 8 same-complex Bishops (excludes T16-style monochromatic traps).
      Tier 2+ B_{+, frag}:
        1) no_2x2(X_prev): exact sum_{Y in no_2x2} sum_{v in Y} chk_w_sq(v) (~3.5-7.9%),
        2) max_4x8(X) >= 18 on U_+(sq*, ray) (since max_4x8(X_prev)>=19 => max_4x8(X)>=18),
        3) BL(X) >= 8 or BD(X) >= 8 on U_+(cfg) (exact via unapply on (nw,nb,b) DP, since X->X_prev preserves piece types).
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    cw = [sum((aw[pt] >> u) & 1 for pt in range(5)) for u in range(64)]
    cb = [sum((ab[pt] >> u) & 1 for pt in range(5)) for u in range(64)]

    cfgs = get_cfgs(sw, sb)
    by_sq = {}
    cw_w = [0] * 64
    for sq, pt, ray, v1step in cfgs:
        by_sq[sq] = (by_sq.get(sq, (0, ray))[0] + 1, ray)
        for v in v1step:
            cw_w[v] += 1

    # 1) Tier 2 exact no_2x2 + Tier 2+ exact sum_{Y in no_2x2} sum_v chk_w_sq(v)
    dp = {0: ([0] * 16, [0] * 16)}
    dp[0][0][0] = 1
    for r in range(8):
        cur_dp = {(m7, 0): pair for m7, pair in dp.items()}
        for f in range(8):
            sq = r * 8 + f
            is_k = (sq == sw or sq == sb)
            wc, bc, ww = cw[sq], cb[sq], cw_w[sq]
            nxt_dp = {}
            bit_mask = 1 << (f - 1) if f > 0 else 0
            for (m7, pe), (rc, rw) in cur_dp.items():
                nm7_occ = m7 & ~bit_mask if f > 0 else m7
                key_occ = (nm7_occ, 0)
                if key_occ not in nxt_dp:
                    nxt_dp[key_occ] = ([0] * 16, [0] * 16)
                dc, dw = nxt_dp[key_occ]
                if is_k:
                    for nw in range(16):
                        dc[nw] += rc[nw]
                        dw[nw] += rw[nw]
                else:
                    for nw in range(16):
                        vc, vw = rc[nw], rw[nw]
                        if not vc and not vw:
                            continue
                        if wc and nw < 15:
                            dc[nw + 1] += wc * vc
                            dw[nw + 1] += wc * vw + ww * vc
                        if bc:
                            dc[nw] += bc * ((vc << BITS) & MASK16)
                            dw[nw] += bc * ((vw << BITS) & MASK16)
                    if not (r > 0 and f > 0 and pe == 1 and ((m7 >> (f - 1)) & 1)):
                        nm7_emp = (m7 | bit_mask) if (f > 0 and pe == 1) else nm7_occ
                        key_emp = (nm7_emp, 1)
                        if key_emp not in nxt_dp:
                            nxt_dp[key_emp] = ([0] * 16, [0] * 16)
                        dce, dwe = nxt_dp[key_emp]
                        for nw in range(16):
                            dce[nw] += rc[nw]
                            dwe[nw] += rw[nw]
            cur_dp = nxt_dp
        dp = {}
        for (m7, pe), (rc, rw) in cur_dp.items():
            if m7 not in dp:
                dp[m7] = ([0] * 16, [0] * 16)
            dc, dw = dp[m7]
            for nw in range(16):
                dc[nw] += rc[nw]
                dw[nw] += rw[nw]

    t2_no2x2 = 0
    t2p_no22_mplus = 0
    for rc, rw in dp.values():
        for nw in range(16):
            vc, vw = rc[nw], rw[nw]
            for nb in range(16):
                if nw + nb > 26:
                    break
                t2_no2x2 += (vc >> (nb * BITS)) & ME
                t2p_no22_mplus += (vw >> (nb * BITS)) & ME

    # 2) Half-board 4x8 DPs: left_4x8 (f<4) & right_4x8 (f>=4)
    def half_poly(cols):
        poly = [[0] * 16 for _ in range(16)]
        poly[0][0] = 1
        for r in range(8):
            for f in cols:
                sq = r * 8 + f
                if sq == sw or sq == sb:
                    continue
                wc, bc = cw[sq], cb[sq]
                npoly = [list(row) for row in poly]
                for nw in range(15):
                    for nb in range(15):
                        v = poly[nw][nb]
                        if not v:
                            continue
                        if wc:
                            npoly[nw + 1][nb] += v * wc
                        if bc:
                            npoly[nw][nb + 1] += v * bc
                poly = npoly
        return poly

    def conv2_packed(A, B):
        out = [0] * 16
        for nw1 in range(16):
            r1 = A[nw1]
            if not r1:
                continue
            for nw2 in range(16 - nw1):
                r2 = B[nw2]
                if not r2:
                    continue
                for nb2 in range(16):
                    v2 = (r2 >> (nb2 * BITS)) & ME
                    if v2:
                        out[nw1 + nw2] += v2 * ((r1 << (nb2 * BITS)) & MASK16)
        return out

    def pack_16x16(mat):
        return [sum(mat[nw][nb] << (nb * BITS) for nb in range(16)) for nw in range(16)]

    pl = half_poly(range(0, 4))
    pr = half_poly(range(4, 8))
    pl_hi19 = [[pl[nw][nb] if nw + nb >= 19 else 0 for nb in range(16)] for nw in range(16)]
    pl_lo18 = [[pl[nw][nb] if nw + nb <= 18 else 0 for nb in range(16)] for nw in range(16)]
    pr_hi19 = [[pr[nw][nb] if nw + nb >= 19 else 0 for nb in range(16)] for nw in range(16)]

    t2_half19 = 0
    for A, B in ((pl_hi19, pr), (pl_lo18, pr_hi19)):
        rows = convolve_block_polys([A, B])
        for nw in range(16):
            r = rows[nw]
            for nb in range(16):
                if nw + nb > 26:
                    break
                t2_half19 += (r >> (nb * BITS)) & ME

    t2_min44_gt6 = 0  # Exact 0 by Pigeonhole Principle (4 * 7 = 28 > 26)

    # Tier 2+ half4x8 >= 18 on U_+(sq*, ray)
    t2p_half18 = 0
    pl_p = pack_16x16(pl)
    pr_p = pack_16x16(pr)
    pl_hi18 = pack_16x16([[pl[nw][nb] if nw + nb >= 18 else 0 for nb in range(16)] for nw in range(16)])
    pl_lo17 = pack_16x16([[pl[nw][nb] if nw + nb <= 17 else 0 for nb in range(16)] for nw in range(16)])
    pr_hi18 = pack_16x16([[pr[nw][nb] if nw + nb >= 18 else 0 for nb in range(16)] for nw in range(16)])

    for sq, (mult_pt, ray) in by_sq.items():
        f_sq = sq & 7
        ray_set = set(ray)
        is_right = (f_sq >= 4)
        cols = range(4, 8) if is_right else range(0, 4)
        hp = [[0] * 16 for _ in range(16)]
        hp[1][0] = 1
        for rr in range(8):
            for ff in cols:
                s = rr * 8 + ff
                if s == sw or s == sb or s == sq or (s in ray_set):
                    continue
                wc, bc = cw[s], cb[s]
                nhp = [list(row) for row in hp]
                for nw in range(15):
                    for nb in range(15):
                        v = hp[nw][nb]
                        if not v:
                            continue
                        if wc:
                            nhp[nw + 1][nb] += v * wc
                        if bc:
                            nhp[nw][nb + 1] += v * bc
                hp = nhp
        hp_hi = pack_16x16([[hp[nw][nb] if nw + nb >= 18 else 0 for nb in range(16)] for nw in range(16)])
        hp_lo = pack_16x16([[hp[nw][nb] if nw + nb <= 17 else 0 for nb in range(16)] for nw in range(16)])
        if is_right:
            r_half = conv2_packed(pl_hi18, pack_16x16(hp))
            r_half2 = conv2_packed(pl_lo17, hp_hi)
        else:
            r_half = conv2_packed(hp_hi, pr_p)
            r_half2 = conv2_packed(hp_lo, pr_hi18)
        cnt_h = 0
        for nw in range(16):
            rv = r_half[nw] + r_half2[nw]
            for nb in range(16):
                if nw + nb > 26:
                    break
                cnt_h += (rv >> (nb * BITS)) & ME
        t2p_half18 += mult_pt * cnt_h

    # 3) BL >= 8 or BD >= 8 (exact union upper bound = BL>=8 + BD>=8) for Tier 2 and exact on U_+(cfg) for Tier 2+!
    t2_bishop8 = 0
    t2p_bishop8 = 0
    for pt_b in (2, 3):
        # Packed (b = 0..26, nw = 0..15) DP across 62 non-king squares
        poly_b = [[0] * 16 for _ in range(27)]
        poly_b[0][0] = 1
        wbw = [1 if ((aw[pt_b] >> u) & 1) else 0 for u in range(64)]
        wbb = [1 if ((ab[pt_b] >> u) & 1) else 0 for u in range(64)]
        for u in range(64):
            if u == sw or u == sb:
                continue
            bw, bb = wbw[u], wbb[u]
            ow = cw[u] - bw
            ob = cb[u] - bb
            for b_cnt in range(26, -1, -1):
                for nw in range(15, -1, -1):
                    v = poly_b[b_cnt][nw]
                    if not v:
                        continue
                    if ow and nw < 15:
                        poly_b[b_cnt][nw + 1] += ow * v
                    if ob:
                        poly_b[b_cnt][nw] += ob * ((v << BITS) & MASK16)
                    if bw and b_cnt < 26 and nw < 15:
                        poly_b[b_cnt + 1][nw + 1] += bw * v
                    if bb and b_cnt < 26:
                        poly_b[b_cnt + 1][nw] += bb * ((v << BITS) & MASK16)

        # Tier 2 count: sum b_cnt >= 8
        for b_cnt in range(8, 27):
            for nw in range(16):
                rv = poly_b[b_cnt][nw]
                if not rv:
                    continue
                for nb in range(16):
                    if nw + nb > 26:
                        break
                    t2_bishop8 += (rv >> (nb * BITS)) & ME

        # Tier 2+ count: exact unapply on poly_b for each cfg = (sq, pt, ray, v1step)
        def unapply_b_sq(arr, u):
            bw, bb = wbw[u], wbb[u]
            ow = cw[u] - bw
            ob = cb[u] - bb
            out = [list(row) for row in arr]
            for b_cnt in range(27):
                for nw in range(16):
                    v = out[b_cnt][nw]
                    if ow and nw > 0:
                        v -= ow * out[b_cnt][nw - 1]
                    if bw and b_cnt > 0 and nw > 0:
                        v -= bw * out[b_cnt - 1][nw - 1]
                    if bb and b_cnt > 0:
                        v -= bb * ((out[b_cnt - 1][nw] << BITS) & MASK16)
                    # Now divide out (1 + ob * y) along nb ascending!
                    if ob:
                        vals = [(v >> (nb * BITS)) & ME for nb in range(16)]
                        for nb in range(1, 16):
                            vals[nb] -= ob * vals[nb - 1]
                        v = sum(vals[nb] << (nb * BITS) for nb in range(16))
                    out[b_cnt][nw] = v
            return out

        for sq, pt, ray, v1step in cfgs:
            arr = unapply_b_sq(poly_b, sq)
            for u in ray:
                arr = unapply_b_sq(arr, u)
            # Note: sq has (W, pt) placed! (adds +1 to nw, and +1 to b_cnt if pt == pt_b!)
            db_sq = 1 if pt == pt_b else 0
            b_min = max(0, 8 - db_sq)
            for b_cnt in range(b_min, 27 - db_sq):
                for nw in range(15):
                    rv = arr[b_cnt][nw]
                    if not rv:
                        continue
                    for nb in range(16):
                        if nw + 1 + nb > 26:
                            break
                        t2p_bishop8 += (rv >> (nb * BITS)) & ME

    t2_bfrag = t2_no2x2 + t2_half19 + t2_min44_gt6 + t2_bishop8
    t2p_bfrag = t2p_no22_mplus + t2p_half18 + t2p_bishop8
    return (t2_no2x2, t2_half19, t2_min44_gt6, t2_bishop8, t2_bfrag), (t2p_no22_mplus, t2p_half18, t2p_bishop8, t2p_bfrag)


def btrap_orbit(sw: int, sb: int):
    """
    Computes proven Chernoff integer upper bounds for minimal k-hole sealed traps (S, E)
    with k = 0, 1, 2, 3, 4 holes (|T| = |S u E| >= 12) for BOTH Tier 2 (U_{B,trap})
    and Tier 2+ (U_{B,+,trap}), using:
      1) 640-bit packed deterministic hole propagation (src_int),
      2) exact bopt-derivative + M_ext(T, unres) for Tier 2+ (10-20x tighter than worst-case 125),
      3) adaptive refinement: (lim=12, mr=6), refined to (lim=13, mr=8) if k<=3 Tier 2+ > 0.25 * U26.
    Returns: (int_t2_k[0..4], int_t2p_k[0..4], U26)
    """
    aw = [prc.get_allowed_mask(sw, sb, pt, True) for pt in range(5)]
    ab = [prc.get_allowed_mask(sw, sb, pt, False) for pt in range(5)]
    w_all = [sum((aw[pt] >> u) & 1 for pt in range(5)) + sum((ab[pt] >> u) & 1 for pt in range(5)) for u in range(64)]

    dp26 = [0] * 27
    dp26[0] = 1
    for u in range(64):
        if u == sw or u == sb:
            continue
        w = w_all[u]
        for n in range(26, 0, -1):
            dp26[n] += w * dp26[n - 1]
    U26 = sum(dp26)

    x = 0.095
    P_all = 1.0
    emp_p = [0.0] * 64
    one_p = [0.0] * 64
    occ_p = [0.0] * 64
    for u in range(64):
        if u == sw or u == sb:
            continue
        w = w_all[u]
        P_all *= (1.0 + w * x)
        emp_p[u] = 1.0 / (1.0 + w * x)
        one_p[u] = x / (1.0 + w * x)
        occ_p[u] = (w * x) / (1.0 + w * x)
    ub_tot = (x ** -26) * P_all

    cfgs = get_cfgs(sw, sb)
    cplus_by_v_pt = {}
    cplus_all = []
    for sq, pt, ray, v1s in cfgs:
        rm_base = (1 << sq) | sum(1 << u for u in ray)
        for v in v1s:
            rm = rm_base
            if pt != 4:
                r1, f1 = v >> 3, v & 7
                r2, f2 = sq >> 3, sq & 7
                dr = (r2 > r1) - (r2 < r1)
                df = (f2 > f1) - (f2 < f1)
                rr, ff = r1 + dr, f1 + df
                while (rr, ff) != (r2, f2):
                    rm |= 1 << (rr * 8 + ff)
                    rr += dr
                    ff += df
            cplus_by_v_pt.setdefault((v, pt), []).append(rm)
            cplus_all.append((v, pt, rm))

    m_cache = {}
    def get_M_ext(T: int, unres: int):
        key = (T, unres)
        if key in m_cache:
            return m_cache[key]
        tot = 0.0
        for v, pt, rm in cplus_all:
            if (T >> v) & 1:
                if not ((unres >> v) & 1):
                    continue
                w = 1.0 / w_all[v]
            else:
                w = one_p[v]
            rem = rm & ~T
            while rem:
                bb = rem & -rem
                w *= emp_p[bb.bit_length() - 1]
                rem ^= bb
            tot += w
        m_cache[key] = tot
        return tot

    req = {}
    req_by_cpt = {}
    for u in range(64):
        if u == sw or u == sb:
            continue
        opts = []
        r, f = u >> 3, u & 7
        for c_i, c in enumerate((True, False)):
            for pt in range(5):
                cpt = c_i * 5 + pt
                am = aw[pt] if c else ab[pt]
                if not ((am >> u) & 1):
                    req_by_cpt[(u, cpt)] = None
                    continue
                if pt == 4:
                    fo = 0
                    for dr, df in prc.KNIGHT_DIRS:
                        nr, nf = r + dr, f + df
                        if 0 <= nr < 8 and 0 <= nf < 8:
                            v = nr * 8 + nf
                            if (am >> v) & 1:
                                fo |= 1 << v
                    req_by_cpt[(u, cpt)] = (fo, ())
                    opts.append((fo, (), cpt))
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
                    req_by_cpt[(u, cpt)] = (fo, chs)
                    opts.append((fo, chs, cpt))
        cnts = {}
        for fo, chs, cpt in opts:
            k = (fo, chs)
            if k not in cnts:
                cnts[k] = [0, 0, 0]
            cnts[k][0] += 1
            cnts[k][1] |= 1 << cpt
            if cpt < 5:
                cnts[k][2] += len(cplus_by_v_pt.get((u, cpt), ()))
        req[u] = [(fo, chs, v[0], v[1], v[2]) for (fo, chs), v in cnts.items()]

    sq_amask = [
        sum((1 << (c_i * 5 + pt)) for c_i, c in enumerate((True, False)) for pt in range(5) if ((aw[pt] if c else ab[pt]) >> u) & 1)
        for u in range(64)
    ]
    emp_cache = {}
    def get_emp_opts(u: int, cmask: int):
        k = (u, cmask)
        if k in emp_cache:
            return emp_cache[k]
        seen = set()
        out = []
        m = cmask
        while m:
            bb = m & -m
            cpt = bb.bit_length() - 1
            m ^= bb
            res = req_by_cpt[(u, cpt)]
            if res is not None and res not in seen:
                seen.add(res)
                out.append((res[0], res[1], 1 << cpt))
        emp_cache[k] = out
        return out

    def pack_add(mask: int, cmask: int):
        s = 0
        tmp = mask
        while tmp:
            bb = tmp & -tmp
            vv = bb.bit_length() - 1
            tmp ^= bb
            c2 = cmask & sq_amask[vv]
            if c2:
                s |= c2 << (10 * vv)
        return s

    kmax = 4
    K1 = 5
    CLR = [~(1023 << (10 * u)) for u in range(64)]

    def run_tree(lim: int, mr: int):
        memo = {}
        ZERO = (0.0,) * (2 * K1)

        def solve(T: int, unres: int, src_int: int, has_src: int, pend: tuple, below: int, rc: int):
            if pend:
                nch = []
                for ch, cmask in pend:
                    if not (ch & T):
                        ch_hi = ch & ~below
                        if ch_hi == 0:
                            return ZERO
                        nch.append((ch_hi, cmask))
                ncht = tuple(sorted(set(nch)))
            else:
                ncht = ()
            key = (T, unres, src_int, has_src, ncht, rc >= mr)
            if key in memo:
                return memo[key]
            if T.bit_count() >= lim and rc >= mr:
                dp = [0.0] * K1
                dp[0] = 1.0
                tmp = unres
                while tmp:
                    bb = tmp & -tmp
                    v = bb.bit_length() - 1
                    tmp ^= bb
                    ow, ew = occ_p[v], emp_p[v]
                    ndp = [0.0] * K1
                    for k in range(K1):
                        ndp[k] += dp[k] * ow
                        if k < kmax:
                            ndp[k + 1] += dp[k] * ew
                    dp = ndp
                M = get_M_ext(T, unres)
                res = tuple(dp) + tuple(d * M for d in dp)
                memo[key] = res
                return res
            tot = [0.0] * (2 * K1)
            if unres:
                bu_sq = -1
                bopts = None
                tmp = unres
                while tmp:
                    bb = tmp & -tmp
                    u = bb.bit_length() - 1
                    tmp ^= bb
                    vopts = []
                    for fo, chs, m, cmask, c_hit in req[u]:
                        add = fo & ~T
                        if add & below:
                            continue
                        vopts.append((add, chs, m, cmask, c_hit))
                    if not vopts:
                        memo[key] = ZERO
                        return ZERO
                    if bopts is None or len(vopts) < len(bopts):
                        bu_sq = u
                        bopts = vopts
                        if len(bopts) == 1:
                            break
                bu = 1 << bu_sq
                owb = one_p[bu_sq]
                ew = emp_p[bu_sq]
                ns_base = src_int & CLR[bu_sq]
                nh_base = has_src & ~bu
                for add, chs, m, cmask, c_hit in bopts:
                    new_sq = add & ~nh_base
                    sub = solve(
                        T | add,
                        (unres ^ bu) | add,
                        ns_base | pack_add(new_sq, cmask),
                        nh_base | new_sq,
                        ncht + tuple((ch, cmask) for ch in chs),
                        below,
                        rc + 1,
                    )
                    ow = m * owb
                    dw = c_hit * owb
                    for k in range(K1):
                        tot[k] += sub[k] * ow
                        tot[K1 + k] += sub[K1 + k] * ow + sub[k] * dw
                if (has_src >> bu_sq) & 1:
                    u_cm = (src_int >> (10 * bu_sq)) & 1023
                    for fo, chs, cm1 in get_emp_opts(bu_sq, u_cm):
                        add = fo & ~T
                        if add & below:
                            continue
                        new_sq = add & ~nh_base
                        sub = solve(
                            T | add,
                            (unres ^ bu) | add,
                            ns_base | pack_add(new_sq, cm1),
                            nh_base | new_sq,
                            ncht + tuple((ch, cm1) for ch in chs),
                            below,
                            rc + 1,
                        )
                        for k in range(kmax):
                            tot[k + 1] += sub[k] * ew
                            tot[K1 + k + 1] += sub[K1 + k] * ew
                else:
                    for add, chs, m, cmask, c_hit in bopts:
                        new_sq = add & ~nh_base
                        sub = solve(
                            T | add,
                            (unres ^ bu) | add,
                            ns_base | pack_add(new_sq, cmask),
                            nh_base | new_sq,
                            ncht + tuple((ch, cmask) for ch in chs),
                            below,
                            rc + 1,
                        )
                        for k in range(kmax):
                            tot[k + 1] += sub[k] * ew
                            tot[K1 + k + 1] += sub[K1 + k] * ew
            elif ncht:
                ch, cmask = min(ncht, key=lambda item: item[0].bit_count())
                tmp = ch
                while tmp:
                    bb = tmp & -tmp
                    vv = bb.bit_length() - 1
                    tmp ^= bb
                    if (has_src >> vv) & 1:
                        ns, nh = src_int, has_src
                    else:
                        ns = src_int | ((cmask & sq_amask[vv]) << (10 * vv))
                        nh = has_src | bb
                    sub = solve(T | bb, unres | bb, ns, nh, ncht, below, rc)
                    for k in range(2 * K1):
                        tot[k] += sub[k]
            else:
                tot[0] = 1.0
                tot[K1] = get_M_ext(T, 0)
            res = tuple(tot)
            memo[key] = res
            return res

        tot = [0.0] * (2 * K1)
        below = 0
        for u0 in range(64):
            if u0 == sw or u0 == sb:
                continue
            memo.clear()
            sub = solve(1 << u0, 1 << u0, 0, 0, (), below, 0)
            for k in range(2 * K1):
                tot[k] += sub[k]
            below |= 1 << u0
        return [ub_tot * tot[k] for k in range(K1)], [ub_tot * tot[K1 + k] for k in range(K1)]

    v2, v2p = run_tree(12, 7)
    if sum(v2p[:4]) > 0.25 * U26 or sum(v2[:4]) > 0.035 * U26:
        v2_b, v2p_b = run_tree(13, 8)
        v2 = [min(v2[k], v2_b[k]) for k in range(K1)]
        v2p = [min(v2p[k], v2p_b[k]) for k in range(K1)]

    int_v2 = [math.ceil(v * (1.0 + 1e-12)) for v in v2]
    int_v2p = [math.ceil(v * (1.0 + 1e-12)) for v in v2p]
    return int_v2, int_v2p, U26


def main():
    t0 = time.time()
    print("=== BOUND_UB: EXACT UPPER BOUNDS & NET PROVEN LOWER BOUNDS ===")
    print(f"Python: {sys.version.split()[0]} on {platform.platform()}")
    reps, weights = build_d4_orbits()
    print(f"D_4 orbits: {len(reps)}, total K_conn pairs: {sum(weights)}")

    with open(os.path.join(EXP_DIR, "data", "exact_counts.json"), "r", encoding="utf-8") as f:
        ec = json.load(f)

    # Accumulators (1x placements first; multiply Tier 0 & Tier 2 by 2 for stm in {W, B})
    t0_tot_1x = 0
    t0_bad_1x = 0

    t2_p3333_1x = 0
    t2_bmove_1x = 0
    t2_no22_1x = 0
    t2_half19_1x = 0
    t2_min44_1x = 0
    t2_bishop8_1x = 0
    t2_bfrag_1x = 0
    t2_trap_k_1x = [0, 0, 0, 0, 0]
    U26_tot_1x = 0

    t2p_p3333 = 0
    t2p_bmove = 0
    t2p_no22_mplus = 0
    t2p_half18 = 0
    t2p_bishop8 = 0
    t2p_bfrag = 0
    t2p_btrap_k = [0, 0, 0, 0, 0]

    for idx, ((sw, sb), w) in enumerate(zip(reps, weights)):
        t0_t, t0_b = tier0_orbit_counts(sw, sb)
        t0_tot_1x += w * t0_t
        t0_bad_1x += w * t0_b

        t2_bm, t2p_bm, p3333, t2p_p3 = bmove_and_t2p_orbit(sw, sb)
        t2_bmove_1x += w * t2_bm
        t2_p3333_1x += w * p3333
        t2p_bmove += w * t2p_bm
        t2p_p3333 += w * t2p_p3

        (n22, h19, m44, b8, bf), (pn22, ph18, pb8, pbf) = bfrag_orbit(sw, sb)
        t2_no22_1x += w * n22
        t2_half19_1x += w * h19
        t2_min44_1x += w * m44
        t2_bishop8_1x += w * b8
        t2_bfrag_1x += w * bf
        t2p_no22_mplus += w * pn22
        t2p_half18 += w * ph18
        t2p_bishop8 += w * pb8
        t2p_bfrag += w * pbf

        tr2_vals, tr2p_vals, u26_orb = btrap_orbit(sw, sb)
        U26_tot_1x += w * u26_orb
        for k in range(5):
            t2_trap_k_1x[k] += w * tr2_vals[k]
            t2p_btrap_k[k] += w * tr2p_vals[k]

        if (idx + 1) % 25 == 0 or (idx + 1) == len(reps):
            print(f"  Processed {idx+1}/{len(reps)} orbits ({time.time()-t0:.1f}s)", flush=True)

    # Sanity check Tier 0 raw exact match (nw<=8, nb<=8, S<=14)
    ec_t0_raw_1x = int(ec["tier0"]["tier0_raw_placements_nw8_nb8_S14"])
    ec_t0_2x = int(ec["tier0"]["tier0_proven_positions_2x"])
    assert t0_tot_1x == ec_t0_raw_1x, f"Tier 0 raw mismatch: {t0_tot_1x} != {ec_t0_raw_1x}"

    t0_bad_2x = 2 * t0_bad_1x
    t0_net_2x = ec_t0_2x - t0_bad_2x

    # Tier 2 totals (2x positions)
    t2_after_pb_2x = int(ec["derived_net_universes_before_UB"]["tier2_after_parity_b_2x"])
    t2_p3333_2x = 2 * t2_p3333_1x
    t2_bmove_2x = 2 * t2_bmove_1x
    t2_bfrag_2x = 2 * t2_bfrag_1x
    t2_btrap_k03_2x = 2 * sum(t2_trap_k_1x[:4])
    t2_btrap_k04_2x = 2 * sum(t2_trap_k_1x)
    t2_ub_k03_2x = t2_p3333_2x + t2_bmove_2x + t2_bfrag_2x + t2_btrap_k03_2x
    t2_ub_k04_2x = t2_p3333_2x + t2_bmove_2x + t2_bfrag_2x + t2_btrap_k04_2x
    t2_net_k03_2x = t2_after_pb_2x - t2_ub_k03_2x
    t2_net_k04_2x = t2_after_pb_2x - t2_ub_k04_2x

    # Tier 2+ totals
    t2p_after_pb = int(ec["derived_net_universes_before_UB"]["tier2plus_after_parity_b"])
    t2p_btrap_k03 = sum(t2p_btrap_k[:4])
    t2p_btrap_k04 = sum(t2p_btrap_k)
    t2p_ub_k03 = t2p_p3333 + t2p_bmove + t2p_bfrag + t2p_btrap_k03
    t2p_ub_k04 = t2p_p3333 + t2p_bmove + t2p_bfrag + t2p_btrap_k04
    t2p_net_k03 = t2p_after_pb - t2p_ub_k03
    t2p_net_k04 = t2p_after_pb - t2p_ub_k04

    comb_net_k03 = t2_net_k03_2x + t2p_net_k03
    comb_net_k04 = t2_net_k04_2x + t2p_net_k04

    print("\n=== TIER 0 RESULTS ===")
    print(f"  Tier 0 raw (2x):        {ec_t0_2x} ({ec_t0_2x:.6e})")
    print(f"  U_{{B,move}}(F_0) (2x): {t0_bad_2x} ({t0_bad_2x:.6e}, {100*t0_bad_2x/ec_t0_2x:.4f}%)")
    print(f"  Tier 0 NET PROVEN:      {t0_net_2x} ({t0_net_2x:.6e})")

    print("\n=== TIER 2 RESULTS (2x POSITIONS) ===")
    print(f"  Tier 2 after tail_b:    {t2_after_pb_2x} ({t2_after_pb_2x:.6e})")
    print(f"  U_parity_extra (3333):  {t2_p3333_2x} ({t2_p3333_2x:.6e})")
    print(f"  U_{{B,move}}:             {t2_bmove_2x} ({t2_bmove_2x:.6e}, {100*t2_bmove_2x/t2_after_pb_2x:.4f}%)")
    print(f"  U_{{B,frag}}:             {t2_bfrag_2x} ({t2_bfrag_2x:.6e}, {100*t2_bfrag_2x/t2_after_pb_2x:.4f}%)")
    print(f"    (no_2x2={2*t2_no22_1x:.4e}, half4x8>=19={2*t2_half19_1x:.4e}, min4x4>=7={2*t2_min44_1x}, BL|BD>=8={2*t2_bishop8_1x:.4e})")
    print(f"  U_{{B,trap}} (k=0..3):    {t2_btrap_k03_2x} ({t2_btrap_k03_2x:.6e}, {100*t2_btrap_k03_2x/t2_after_pb_2x:.4f}%)")
    print(f"  U_{{B,trap}} (k=0..4):    {t2_btrap_k04_2x} ({t2_btrap_k04_2x:.6e}, {100*t2_btrap_k04_2x/t2_after_pb_2x:.4f}%)")
    print(f"    (k0={2*t2_trap_k_1x[0]:.3e}, k1={2*t2_trap_k_1x[1]:.3e}, k2={2*t2_trap_k_1x[2]:.3e}, k3={2*t2_trap_k_1x[3]:.3e}, k4={2*t2_trap_k_1x[4]:.3e})")
    print(f"  TOTAL U_B (k<=3 / k<=4): {t2_ub_k03_2x:.6e} ({100*t2_ub_k03_2x/t2_after_pb_2x:.4f}%) / {t2_ub_k04_2x:.6e} ({100*t2_ub_k04_2x/t2_after_pb_2x:.4f}%)")
    print(f"  Tier 2 NET (k<=3):      {t2_net_k03_2x} ({t2_net_k03_2x:.6e})")
    print(f"  Tier 2 NET (k<=4):      {t2_net_k04_2x} ({t2_net_k04_2x:.6e})")

    print("\n=== TIER 2+ RESULTS ===")
    print(f"  Tier 2+ after tail_b:   {t2p_after_pb} ({t2p_after_pb:.6e})")
    print(f"  U_{{+,parity_extra}}:     {t2p_p3333} ({t2p_p3333:.6e})")
    print(f"  U_{{B,+,move}}:           {t2p_bmove} ({t2p_bmove:.6e}, {100*t2p_bmove/t2p_after_pb:.4f}%)")
    print(f"  U_{{B,+,frag}}:           {t2p_bfrag} ({t2p_bfrag:.6e}, {100*t2p_bfrag/t2p_after_pb:.4f}%)")
    print(f"    (no22_M+={t2p_no22_mplus:.4e}, half4x8>=18={t2p_half18:.4e}, BL|BD>=8={t2p_bishop8:.4e})")
    print(f"  U_{{B,+,trap}} (k=0..3):  {t2p_btrap_k03} ({t2p_btrap_k03:.6e}, {100*t2p_btrap_k03/t2p_after_pb:.4f}%)")
    print(f"  U_{{B,+,trap}} (k=0..4):  {t2p_btrap_k04} ({t2p_btrap_k04:.6e}, {100*t2p_btrap_k04/t2p_after_pb:.4f}%)")
    print(f"    (k0={t2p_btrap_k[0]:.3e}, k1={t2p_btrap_k[1]:.3e}, k2={t2p_btrap_k[2]:.3e}, k3={t2p_btrap_k[3]:.3e}, k4={t2p_btrap_k[4]:.3e})")
    print(f"  TOTAL U_{{B,+}} (k<=3/4): {t2p_ub_k03:.6e} ({100*t2p_ub_k03/t2p_after_pb:.4f}%) / {t2p_ub_k04:.6e} ({100*t2p_ub_k04/t2p_after_pb:.4f}%)")
    print(f"  Tier 2+ NET (k<=3):     {t2p_net_k03} ({t2p_net_k03:.6e})")
    print(f"  Tier 2+ NET (k<=4):     {t2p_net_k04} ({t2p_net_k04:.6e})")

    print("\n=== COMBINED NET PROVEN LOWER BOUND (TIER 2 + TIER 2+) ===")
    print(f"  Combined before UB:     {t2_after_pb_2x + t2p_after_pb} ({(t2_after_pb_2x + t2p_after_pb):.6e})")
    print(f"  Combined NET (k<=3):    {comb_net_k03} ({comb_net_k03:.6e})")
    print(f"  Combined NET (k<=4):    {comb_net_k04} ({comb_net_k04:.6e})")
    print(f"\nDone in {time.time() - t0:.2f}s")

    out = {
        "metadata": {
            "python_version": sys.version,
            "platform": platform.platform(),
            "d4_orbits": len(reps),
            "k_conn_pairs": sum(weights),
            "elapsed_sec": round(time.time() - t0, 2),
        },
        "tier0": {
            "raw_placements_1x": str(t0_tot_1x),
            "raw_positions_2x": str(ec_t0_2x),
            "U_B_move_1x": str(t0_bad_1x),
            "U_B_move_2x": str(t0_bad_2x),
            "net_proven_2x": str(t0_net_2x),
        },
        "tier2": {
            "after_parity_b_2x": str(t2_after_pb_2x),
            "U_parity_extra_2x": str(t2_p3333_2x),
            "U_B_move_2x": str(t2_bmove_2x),
            "U_B_frag_no2x2_2x": str(2 * t2_no22_1x),
            "U_B_frag_half4x8_ge19_2x": str(2 * t2_half19_1x),
            "U_B_frag_min4x4_ge7_2x": str(2 * t2_min44_1x),
            "U_B_frag_bishop_ge8_2x": str(2 * t2_bishop8_1x),
            "U_B_frag_2x": str(t2_bfrag_2x),
            "U_B_trap_k0_2x": str(2 * t2_trap_k_1x[0]),
            "U_B_trap_k1_2x": str(2 * t2_trap_k_1x[1]),
            "U_B_trap_k2_2x": str(2 * t2_trap_k_1x[2]),
            "U_B_trap_k3_2x": str(2 * t2_trap_k_1x[3]),
            "U_B_trap_k4_2x": str(2 * t2_trap_k_1x[4]),
            "U_B_trap_k03_2x": str(t2_btrap_k03_2x),
            "U_B_trap_k04_2x": str(t2_btrap_k04_2x),
            "U_B_total_k03_2x": str(t2_ub_k03_2x),
            "U_B_total_k04_2x": str(t2_ub_k04_2x),
            "net_proven_k03_2x": str(t2_net_k03_2x),
            "net_proven_k04_2x": str(t2_net_k04_2x),
        },
        "tier2plus": {
            "after_parity_b": str(t2p_after_pb),
            "U_parity_extra": str(t2p_p3333),
            "U_B_move": str(t2p_bmove),
            "U_B_frag_no2x2_Mplus": str(t2p_no22_mplus),
            "U_B_frag_half4x8_ge18": str(t2p_half18),
            "U_B_frag_bishop_ge8": str(t2p_bishop8),
            "U_B_frag": str(t2p_bfrag),
            "U_B_trap_k0": str(t2p_btrap_k[0]),
            "U_B_trap_k1": str(t2p_btrap_k[1]),
            "U_B_trap_k2": str(t2p_btrap_k[2]),
            "U_B_trap_k3": str(t2p_btrap_k[3]),
            "U_B_trap_k4": str(t2p_btrap_k[4]),
            "U_B_trap_k03": str(t2p_btrap_k03),
            "U_B_trap_k04": str(t2p_btrap_k04),
            "U_B_total_k03": str(t2p_ub_k03),
            "U_B_total_k04": str(t2p_ub_k04),
            "net_proven_k03": str(t2p_net_k03),
            "net_proven_k04": str(t2p_net_k04),
        },
        "combined": {
            "after_parity_b": str(t2_after_pb_2x + t2p_after_pb),
            "U_B_total_k03": str(t2_ub_k03_2x + t2p_ub_k03),
            "U_B_total_k04": str(t2_ub_k04_2x + t2p_ub_k04),
            "net_proven_k03": str(comb_net_k03),
            "net_proven_k04": str(comb_net_k04),
        },
    }
    os.makedirs(os.path.join(EXP_DIR, "data"), exist_ok=True)
    with open(os.path.join(EXP_DIR, "data", "ub_bounds.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
