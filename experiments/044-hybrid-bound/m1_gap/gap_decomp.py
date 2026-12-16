"""Milestone 1 Deliverable A & B (empirical):
Exact/estimated gap decomposition (urpositions vs distinct D1 positions, multiplicity inflation)
and complete Stage-1 rejection string breakdown across:
  1. Tromp 1M sample (sortedRnd1mFENs + feat1m.tsv.gz + Texel.out.94903)
  2. Tromp 2M Texel outputs (Texel.out.94903 + Texel.out.95544)
  3. Read-only pilot1e7 (10,000,000 uniform cpr draws, 831,706 cprgen survivors, 100 chunks)

Strictly read-only on all external/existing datasets. Zero contact with big9e8.
"""
import collections
import gzip
import json
import math
import os
import sys
import time

N_HEAD = 8727878536878208144190883427864082859392620550
N_CPR = 8726713169886222032347729969256422370854716254

EXACT_COUNTS = {
    "Tromp_head": N_HEAD,
    "Tromp_cpr": N_CPR,
    "BC_head": 5277601197936340248908216947114238374379880006,
    "BC_cpr": 5276902434815015936517158933313844442639267630,
    "adjK_head": 4735430525600860361070962444772954321814133520,
    "adjK_cpr": 4734803279496699838487390515357006068209063700,
    "local_head": 2030499442804832780088023891810912606375283274,
    "local_cpr": 2030206093365164933341088805820901679608775234,
    "033_bonf2_head": 1253672175393175264176293409666205043346097466,
    "033_bonf2_cpr": 1253378825953507417429358323676194116579589426,
    "036_A2_head": 1245133656569964110471638584159986359829383942,
    "036_A2_cpr": 1244939200273161469092607404393190380030179022,
    "036_C35_head": 1003885674753729960546325643446745282484163558,
    "036_C35_cpr": 1003691218456927319167294463679949302684958638,
}

# Precomputed square-colour table for sq = 8*(r-1) + f, r=1..8, f=0..7
# a1 (f=0, r=1): dark -> (0+1)&1 == 1 -> light iff (f+r)&1 == 0
IS_LIGHT = [(((sq & 7) + (sq >> 3) + 1) & 1) == 0 for sq in range(64)]

# Swap case table for flipping BTM -> WTM
SWAP_CASE = str.maketrans("PNBRQKpnbrqk", "pnbrqkPNBRQK")
DIGIT_EXPAND = {str(d): "." * d for d in range(1, 9)}

# Knight offsets (df, dr)
KNIGHT_OFFS = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
ORTH_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAG_DIRS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
ALL_DIRS = ORTH_DIRS + DIAG_DIRS

# Precompute ray tables and local attack squares for each square 0..63
KNIGHT_SQS = []
ORTH_ADJ = []
DIAG_ADJ = []
RAYS = []  # RAYS[sq] = list of (is_orth, list_of_squares_dist_ge_2_in_order, adj_sq)
for sq in range(64):
    f0, r0 = sq & 7, sq >> 3
    kn = []
    for df, dr in KNIGHT_OFFS:
        nf, nr = f0 + df, r0 + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            kn.append((nr << 3) | nf)
    KNIGHT_SQS.append(tuple(kn))
    oa = []
    da = []
    ray_list = []
    for idx_d, (df, dr) in enumerate(ALL_DIRS):
        is_orth = idx_d < 4
        nf, nr = f0 + df, r0 + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            adj = (nr << 3) | nf
            if is_orth:
                oa.append(adj)
            else:
                da.append(adj)
            far = []
            nf += df
            nr += dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                far.append((nr << 3) | nf)
                nf += df
                nr += dr
            if far:
                ray_list.append((is_orth, adj, tuple(far)))
    ORTH_ADJ.append(tuple(oa))
    DIAG_ADJ.append(tuple(da))
    RAYS.append(tuple(ray_list))

# Role bitmask lookup for pawn column strings (bottom-to-top, WTM-normalized)
ROLE_MAP = {}
def _init_role_map():
    # Precompute for all W/B strings up to length 6
    def cls(s):
        m = 0
        if s == "WB":
            m |= 1
        if s in ("", "W"):
            m |= 2
        if s in ("", "B"):
            m |= 4
        if s in ("", "W", "WB", "WW", "WWB", "WBW"):
            m |= 8
        if s in ("", "B", "WB", "BB", "WBB", "BWB"):
            m |= 16
        return m
    for length in range(7):
        for mask in range(1 << length):
            s = "".join("B" if (mask & (1 << i)) else "W" for i in range(length))
            ROLE_MAP[s] = cls(s)

_init_role_map()

# Precompute Mode B exact DP via memoization over (roles_tuple, maxW, maxB)
_MODEB_CACHE = {}

def mode_b_fail(roles, max_w, max_b):
    if max_w < 0 or max_b < 0:
        return True
    key = (roles, max_w, max_b)
    res = _MODEB_CACHE.get(key)
    if res is not None:
        return res
    INF = 99
    # dp[L][wu] = min bu
    dp = [[INF] * (max_w + 1) for _ in range(9)]
    dp[0][0] = 0
    for L in range(8):
        rL = roles[L]
        row = dp[L]
        nxt1 = dp[L + 1]
        for wu in range(max_w + 1):
            bu = row[wu]
            if bu > max_b:
                continue
            if rL & 1:
                if bu < nxt1[wu]:
                    nxt1[wu] = bu
            if (rL & 2) and bu + 1 <= max_b:
                if bu + 1 < nxt1[wu]:
                    nxt1[wu] = bu + 1
            if (rL & 4) and wu + 1 <= max_w:
                if bu < nxt1[wu + 1]:
                    nxt1[wu + 1] = bu
            if L + 1 < 8:
                rR = roles[L + 1]
                nxt2 = dp[L + 2]
                if ((rL & 4) and (rR & 8)) or ((rR & 4) and (rL & 8)):
                    if bu + 1 <= max_b and bu + 1 < nxt2[wu]:
                        nxt2[wu] = bu + 1
                if ((rL & 2) and (rR & 16)) or ((rR & 2) and (rL & 16)):
                    if wu + 1 <= max_w and bu < nxt2[wu + 1]:
                        nxt2[wu + 1] = bu
            for R in range(L + 1, 8):
                ln = R - L + 1
                min_k = 2 if ln == 2 else (ln - 1)
                nxtR = dp[R + 1]
                dw_hi = min(min_k, max_w - wu)
                for dw in range(dw_hi + 1):
                    db = min_k - dw
                    nbu = bu + db
                    if nbu <= max_b and nbu < nxtR[wu + dw]:
                        nxtR[wu + dw] = nbu
    fail = True
    last = dp[8]
    for wu in range(max_w + 1):
        if last[wu] <= max_b:
            fail = False
            break
    if len(_MODEB_CACHE) < 200000:
        _MODEB_CACHE[key] = fail
    return fail


def expand_board_wtm(board_str, stm, cstl_str, ep_str):
    """Return WTM-normalized 64-char board string (index 0=a1 .. 63=h8), cstl_mask, ep_f."""
    ranks = board_str.split("/")
    # ranks[0] is rank 8, ranks[7] is rank 1
    out = []
    if stm == "w":
        for r_idx in range(7, -1, -1):
            row = ranks[r_idx]
            for ch in row:
                if "1" <= ch <= "8":
                    out.append("." * (ord(ch) - 48))
                else:
                    out.append(ch)
        b = "".join(out)
        cstl = 0
        if cstl_str != "-":
            if "K" in cstl_str: cstl |= 1
            if "Q" in cstl_str: cstl |= 2
            if "k" in cstl_str: cstl |= 4
            if "q" in cstl_str: cstl |= 8
    else:
        # Flip vertical + swap colours: old rank 8 (ranks[0]) becomes new rank 1
        for r_idx in range(8):
            row = ranks[r_idx]
            for ch in row:
                if "1" <= ch <= "8":
                    out.append("." * (ord(ch) - 48))
                else:
                    out.append(ch)
        b = "".join(out).translate(SWAP_CASE)
        cstl = 0
        if cstl_str != "-":
            if "k" in cstl_str: cstl |= 1
            if "q" in cstl_str: cstl |= 2
            if "K" in cstl_str: cstl |= 4
            if "Q" in cstl_str: cstl |= 8
    ep_f = -1 if ep_str == "-" else (ord(ep_str[0]) - 97)
    return b, cstl, ep_f


def poly_coeff_k(cnts, k):
    if k < 0 or k > 8:
        return 0
    if k == 0:
        return 1
    dp = [0] * (k + 1)
    dp[0] = 1
    for c in cnts:
        if c:
            for j in range(k, 0, -1):
                dp[j] += dp[j - 1] * c
    return dp[k]


def analyze_pos_wtm(b, cstl, ep_f):
    """Compute exact (m_tromp_cpr, m_tromp_head, m_bc_cpr, m_bc_head) plus
    caps, wM, bM, adjK, localNTM, k_far, B1, B2, N1_fail, modeB_le4_fail, modeB_all_fail."""
    fixp = 1 if ep_f >= 0 else 0
    wP = wQ = wR = wN = wLB = wDB = 0
    bP = bQ = bR = bN = bLB = bDB = 0
    wk = bk = -1
    for sq, ch in enumerate(b):
        if ch == ".":
            continue
        if ch == "P": wP += 1
        elif ch == "p": bP += 1
        elif ch == "Q": wQ += 1
        elif ch == "q": bQ += 1
        elif ch == "R": wR += 1
        elif ch == "r": bR += 1
        elif ch == "N": wN += 1
        elif ch == "n": bN += 1
        elif ch == "B":
            if IS_LIGHT[sq]: wLB += 1
            else: wDB += 1
        elif ch == "b":
            if IS_LIGHT[sq]: bLB += 1
            else: bDB += 1
        elif ch == "K": wk = sq
        elif ch == "k": bk = sq

    wB = wLB + wDB
    bB = bLB + bDB
    wtot = 1 + wP + wQ + wR + wB + wN
    btot = 1 + bP + bQ + bR + bB + bN
    wM = 16 - wtot
    bM = 16 - btot
    caps = wM + bM
    wp = wP - fixp
    bp = bP - fixp
    np_ = 8 - fixp

    # Opposing pairs per file (consecutive P below p) + pawn column strings
    file_pairs_cnt = [0] * 8
    file_pairs_w5 = [0] * 8
    file_pairs_b5 = [0] * 8
    roles = [0] * 8
    for f in range(8):
        last_w = -1
        col_chars = []
        for r in range(1, 7):  # rank indices 1..6 = chess ranks 2..7
            ch = b[(r << 3) | f]
            if ch == "P":
                col_chars.append("W")
                last_w = r
            elif ch == "p":
                col_chars.append("B")
                if last_w != -1:
                    file_pairs_cnt[f] += 1
                    if last_w == 4:  # rank 5 (0-based 4)
                        file_pairs_w5[f] += 1
                    if r == 4:       # rank 5 (0-based 4)
                        file_pairs_b5[f] += 1
                    last_w = -1
        roles[f] = ROLE_MAP["".join(col_chars)]

    def eval_mult(colour_rule):
        if wp < 0 or bp < 0:
            return 0, 0
        wBp = (max(0, wLB - 1) + max(0, wDB - 1)) if colour_rule else max(0, wB - 2)
        bBp = (max(0, bLB - 1) + max(0, bDB - 1)) if colour_rule else max(0, bB - 2)
        wPr = max(0, wQ - 1) + max(0, wR - 2) + wBp + max(0, wN - 2)
        bPr = max(0, bQ - 1) + max(0, bR - 2) + bBp + max(0, bN - 2)
        if wp + wPr > np_ or bp + bPr > np_:
            return 0, 0
        maxuwp = (np_ - bp - bPr) + caps - wPr
        maxubp = (np_ - wp - wPr) + caps - bPr
        if maxuwp < 0 or maxubp < 0:
            return 0, 0
        minopp = max(0, wP - maxuwp)
        if not fixp:
            m = poly_coeff_k(file_pairs_cnt, minopp)
            return m, m
        bf = ep_f
        if b[(4 << 3) | bf] != "p" or b[(5 << 3) | bf] != "." or b[(6 << 3) | bf] != ".":
            return 0, 0
        m_cpr_tot = 0
        m_head_tot = 0
        for df in (-1, 1):
            wf = bf + df
            if 0 <= wf <= 7 and b[(4 << 3) | wf] == "P":
                m_head_tot += poly_coeff_k(file_pairs_cnt, minopp)
                c_cpr = list(file_pairs_cnt)
                c_cpr[wf] = file_pairs_w5[wf]
                c_cpr[bf] = file_pairs_b5[bf]
                m_cpr_tot += poly_coeff_k(c_cpr, minopp)
        return m_cpr_tot, m_head_tot

    m_tr_cpr, m_tr_head = eval_mult(False)
    m_bc_cpr, m_bc_head = eval_mult(True)

    # If m_bc_cpr == 0 and m_bc_head == 0, still compute basic king checks? Not needed beyond BC,
    # except wait: let's return fast if m_bc_cpr == 0 and m_bc_head == 0!
    if m_bc_cpr == 0 and m_bc_head == 0:
        return (m_tr_cpr, m_tr_head, 0, 0, caps, wM, bM, None)

    # Kings adjacency
    wkf, wkr = wk & 7, wk >> 3
    bkf, bkr = bk & 7, bk >> 3
    adjK = (abs(wkf - bkf) <= 1 and abs(wkr - bkr) <= 1)

    # Local NTM check on bk (by White pieces: P, N, adjacent Q/R/B)
    localNTM = False
    # White pawns attacking bk (from rank bkr-1, files bkf+-1)
    if bkr >= 2:  # white pawns sit on ranks 1..6 (0-based), attack rank bkr
        pr = bkr - 1
        if bkf > 0 and b[(pr << 3) | (bkf - 1)] == "P":
            localNTM = True
        elif bkf < 7 and b[(pr << 3) | (bkf + 1)] == "P":
            localNTM = True
    if not localNTM:
        for sq in KNIGHT_SQS[bk]:
            if b[sq] == "N":
                localNTM = True
                break
    if not localNTM:
        for sq in ORTH_ADJ[bk]:
            ch = b[sq]
            if ch == "Q" or ch == "R":
                localNTM = True
                break
    if not localNTM:
        for sq in DIAG_ADJ[bk]:
            ch = b[sq]
            if ch == "Q" or ch == "B":
                localNTM = True
                break

    # Distant NTM checks (K_far along the 8 rays from bk, first blocker at dist >= 2)
    k_far = 0
    for is_orth, adj_sq, far_sqs in RAYS[bk]:
        if b[adj_sq] != ".":
            continue
        for sq in far_sqs:
            ch = b[sq]
            if ch != ".":
                if is_orth:
                    if ch == "Q" or ch == "R":
                        k_far += 1
                else:
                    if ch == "Q" or ch == "B":
                        k_far += 1
                break

    # STM checks on wk (by Black pieces): B1 (rank-7 bP check) and B2 (k_loc(wk) >= 2)
    b1_fail = False
    k_loc_stm = 0
    if wkr <= 5:  # black pawns sit on ranks 1..6 (0-based)
        pr = wkr + 1
        if wkf > 0 and b[(pr << 3) | (wkf - 1)] == "p":
            k_loc_stm += 1
            if pr == 6:  # rank 7
                b1_fail = True
        if wkf < 7 and b[(pr << 3) | (wkf + 1)] == "p":
            k_loc_stm += 1
            if pr == 6:
                b1_fail = True
    for sq in KNIGHT_SQS[wk]:
        if b[sq] == "n":
            k_loc_stm += 1
    for sq in ORTH_ADJ[wk]:
        ch = b[sq]
        if ch == "q" or ch == "r":
            k_loc_stm += 1
    for sq in DIAG_ADJ[wk]:
        ch = b[sq]
        if ch == "q" or ch == "b":
            k_loc_stm += 1
    b2_fail = (k_loc_stm >= 2)

    # N1_SEALED_CAP (029 / 036 exact check):
    # 1. Sealed back-rank bishops (non-home enemy/own):
    #    White rank 1 (y=0): sealed at f iff (f==0 or P@(f-1,1)) and (f==7 or P@(f+1,1))
    #    Black rank 8 (y=7): sealed at f iff (f==0 or p@(f-1,6)) and (f==7 or p@(f+1,6))
    #    - Own non-home sealed bishop (f not in {2,5}) on rank 1/8 is impossible (12 squares incl. 4 corners)
    #    - Dead trapped original bishop (f in {2,5} sealed and original bishop absent) reduces orig bishop count
    #      AND consumes 1 piece-x-piece capture (reducing pawn-capture budget by 1 for that victim's side!)
    #    - Enemy bishop on sealed promotion square requires a promotion of that colour's bishop on that square colour!
    n1_fail = False
    w_dead_b = 0
    b_dead_b = 0
    w_orig_db = 1
    w_orig_lb = 1
    b_orig_lb = 1
    b_orig_db = 1
    w_sealed_prom_lb = 0
    w_sealed_prom_db = 0
    b_sealed_prom_lb = 0
    b_sealed_prom_db = 0
    for f in range(8):
        # Rank 1 (y=0) sealed by White pawns on rank 2 (y=1)
        w_seal = (f == 0 or b[8 + f - 1] == "P") and (f == 7 or b[8 + f + 1] == "P")
        if w_seal:
            ch = b[f]
            if ch == "B" and f != 2 and f != 5:
                n1_fail = True
                break
            if f == 2 and ch != "B":
                w_orig_db = 0
                w_dead_b += 1
            elif f == 5 and ch != "B":
                w_orig_lb = 0
                w_dead_b += 1
            if ch == "b":
                if IS_LIGHT[f]: b_sealed_prom_lb += 1
                else: b_sealed_prom_db += 1
        # Rank 8 (y=7) sealed by Black pawns on rank 7 (y=6)
        b_seal = (f == 0 or b[48 + f - 1] == "p") and (f == 7 or b[48 + f + 1] == "p")
        if b_seal:
            ch = b[56 + f]
            if ch == "b" and f != 2 and f != 5:
                n1_fail = True
                break
            if f == 2 and ch != "b":
                b_orig_lb = 0
                b_dead_b += 1
            elif f == 5 and ch != "b":
                b_orig_db = 0
                b_dead_b += 1
            if ch == "B":
                if IS_LIGHT[56 + f]: w_sealed_prom_lb += 1
                else: w_sealed_prom_db += 1

    if not n1_fail:
        wBp_n1 = max(w_sealed_prom_lb, max(0, wLB - w_orig_lb)) + max(w_sealed_prom_db, max(0, wDB - w_orig_db))
        bBp_n1 = max(b_sealed_prom_lb, max(0, bLB - b_orig_lb)) + max(b_sealed_prom_db, max(0, bDB - b_orig_db))
        wPr_n1 = max(0, wQ - 1) + max(0, wR - 2) + wBp_n1 + max(0, wN - 2)
        bPr_n1 = max(0, bQ - 1) + max(0, bR - 2) + bBp_n1 + max(0, bN - 2)
        if wP + wPr_n1 > 8 or bP + bPr_n1 > 8:
            n1_fail = True
        else:
            # Dead bishops must be captured by enemy piece (not pawn), consuming w_dead_b of wM and b_dead_b of bM
            # Also remaining pawn captures cannot exceed (wM - w_dead_b) for Black pawns and (bM - b_dead_b) for White pawns
            if w_dead_b > wM or b_dead_b > bM:
                n1_fail = True
            else:
                wpx = 8 - wP - wPr_n1
                bpx = 8 - bP - bPr_n1
                # Opposing-file bound with dead bishops: dead bishops do not reduce O!
                # Total pawn captures <= caps - w_dead_b - b_dead_b
                eff_caps = caps - w_dead_b - b_dead_b
                maxuwp = bpx + eff_caps - wPr_n1
                maxubp = wpx + eff_caps - bPr_n1
                if maxuwp < 0 or maxubp < 0:
                    n1_fail = True
                else:
                    n_opp_files = sum(1 for c in file_pairs_cnt if c > 0)
                    if n_opp_files < max(0, wP - maxuwp):
                        n1_fail = True

    # Mode B: role-only 8-file pawn-column chain DFA
    # Mode B (wM+bM <= 4): only applied when wM+bM <= 4 (as in 036)
    # Mode B (all): applied for ALL (wM, bM)
    roles_t = tuple(roles)
    mb_all_fail = mode_b_fail(roles_t, wM, bM)
    mb_le4_fail = mb_all_fail if (caps <= 4) else False

    extra = (adjK, localNTM, k_far, b1_fail, b2_fail, n1_fail, mb_le4_fail, mb_all_fail, cstl == 0 and fixp == 0)
    return (m_tr_cpr, m_tr_head, m_bc_cpr, m_bc_head, caps, wM, bM, extra)


class Accum:
    """Track raw draws (Tromp urpos), BC-urpos weight, D1 weight (1/m_cpr), and m_BC histogram."""
    def __init__(self):
        self.sum_tr = 0.0
        self.sum_tr2 = 0.0
        self.sum_bc = 0.0
        self.sum_bc2 = 0.0
        self.sum_d1 = 0.0
        self.sum_d12 = 0.0
        self.m_bc_hist = collections.Counter()
        self.m_tr_hist = collections.Counter()
        self.m_bc_d1_sum = collections.Counter()  # sum(1/m_tr) by m_bc value

    def add(self, w_tr, w_bc, w_d1, m_bc=None, m_tr=None):
        self.sum_tr += w_tr
        self.sum_tr2 += w_tr * w_tr
        self.sum_bc += w_bc
        self.sum_bc2 += w_bc * w_bc
        self.sum_d1 += w_d1
        self.sum_d12 += w_d1 * w_d1
        if m_bc is not None and w_tr == 1.0:
            self.m_bc_hist[m_bc] += 1
            self.m_bc_d1_sum[m_bc] += w_d1
        if m_tr is not None and w_tr == 1.0:
            self.m_tr_hist[m_tr] += 1

    def stats(self, n, N_scale=N_CPR):
        def ms(s, s2):
            mean = s / n
            var = max(0.0, s2 / n - mean * mean)
            se = math.sqrt(var / n)
            return mean * N_scale, se * N_scale, mean
        tr_est, tr_se, tr_sh = ms(self.sum_tr, self.sum_tr2)
        bc_est, bc_se, bc_sh = ms(self.sum_bc, self.sum_bc2)
        d1_est, d1_se, d1_sh = ms(self.sum_d1, self.sum_d12)
        infl_bc = (bc_est / d1_est) if d1_est > 0 else 0.0
        infl_tr = (tr_est / d1_est) if d1_est > 0 else 0.0
        return {
            "tr_est": tr_est, "tr_se": tr_se, "tr_share": tr_sh,
            "bc_est": bc_est, "bc_se": bc_se, "bc_share": bc_sh,
            "d1_est": d1_est, "d1_se": d1_se, "d1_share": d1_sh,
            "infl_bc": infl_bc, "infl_tr": infl_tr,
            "excess_bc": bc_est - d1_est,
            "excess_bc_pct": ((bc_est - d1_est) / bc_est * 100.0) if bc_est > 0 else 0.0,
            "excess_tr": tr_est - d1_est,
            "raw_draws": self.sum_tr,
        }


def parse_texel_verdict(line):
    """Classify a texelutil output line into detailed rejection string categories."""
    parts = line.strip().split()
    if len(parts) < 7:
        return None, None, None
    fen4 = " ".join(parts[:4])
    fen6 = " ".join(parts[:6])
    verdict = parts[6]
    if verdict == "legal:":
        return fen4, fen6, ("legal", "")
    if verdict == "unknown:":
        if "fail:" in parts[7:]:
            return fen4, fen6, ("unknown:fail", " ".join(parts[7:]))
        return fen4, fen6, ("unknown", "")
    if verdict == "illegal:":
        rest = " ".join(parts[7:])
        if rest.startswith("No proof kernel forced:"):
            forced_toks = rest[len("No proof kernel forced:"):].strip()
            return fen4, fen6, ("illegal:No proof kernel (with forced:)", forced_toks)
        elif rest == "No proof kernel":
            return fen4, fen6, ("illegal:No proof kernel (bare)", "")
        elif rest.startswith("No extended proof kernel"):
            return fen4, fen6, ("illegal:No extended proof kernel", "")
        elif rest == "No possible last move, all moves rejected":
            return fen4, fen6, ("illegal:No possible last move, all moves rejected", "")
        elif rest == "No possible last move":
            return fen4, fen6, ("illegal:No possible last move (bare)", "")
        elif rest == "Lossy FEN conversion":
            return fen4, fen6, ("illegal:Lossy FEN conversion", "")
        elif rest == "Other":
            return fen4, fen6, ("illegal:Other", "")
        elif rest.startswith("manual"):
            return fen4, fen6, ("illegal:manual", rest)
        else:
            return fen4, fen6, ("illegal:" + rest, "")
    return None, None, None


def main():
    t0 = time.time()
    repo = os.getcwd()
    fens_1m_path = os.path.join(repo, "external", "ChessPositionRanking", "sortedRnd1mFENs")
    feat_1m_path = os.path.join(repo, "experiments", "013-illegality-causes", "feat1m.tsv.gz")
    texel_94903_path = os.path.join(repo, "external", "ChessPositionRanking", "Texel.out.94903")
    texel_95544_path = os.path.join(repo, "external", "ChessPositionRanking", "Texel.out.95544")
    pilot_dir = r"D:\tools\runs\pilot1e7"

    print("=== MILESTONE 1: GAP DECOMPOSITION & STAGE-1 REJECTION AUDIT ===")
    print(f"Python: {sys.version.split()[0]}, PID: {os.getpid()}")

    # 1. Load Texel.out.94903 and Texel.out.95544 detailed verdicts
    tex1_map = {}
    tex1_cats = collections.Counter()
    tex1_forced = collections.Counter()
    with open(texel_94903_path, encoding="utf-8") as f:
        for line in f:
            fen4, fen6, cat = parse_texel_verdict(line)
            if cat is None:
                continue
            tex1_map[fen6] = cat
            tex1_cats[cat[0]] += 1
            if cat[0] == "illegal:No proof kernel (with forced:)":
                tex1_forced[cat[1]] += 1

    tex2_cats = collections.Counter()
    tex2_forced = collections.Counter()
    tex2_skipped = 0
    with open(texel_95544_path, encoding="utf-8") as f:
        for line in f:
            fen4, fen6, cat = parse_texel_verdict(line)
            if cat is None:
                if line.strip():
                    tex2_skipped += 1
                continue
            tex2_cats[cat[0]] += 1
            if cat[0] == "illegal:No proof kernel (with forced:)":
                tex2_forced[cat[1]] += 1

    # 2. Scan Tromp 1M (sortedRnd1mFENs + feat1m.tsv.gz)
    t_1m = time.time()
    rungs = [
        "00_Tromp_cpr",
        "01_BC",
        "02_BC_adjK",
        "03_BC_adjK_local",
        "04a_033_bonf2",
        "04b_036_A2_bonf2",
        "04c_exact_NTM",
        "05a_C35_Bonf2_ModeB_le4",
        "05b_exact_NTM_ModeB_le4_000",
        "05c_exact_NTM_ModeB_le4_all18",
        "05d_exact_NTM_ModeB_all_all18",
        "05e_local_ModeB_le4_all18",
        "05f_local_ModeB_all_all18",
        "06a_local_B1_B2",
        "06b_local_ModeB_all_N1_B1_B2",
        "06c_exact_NTM_B2",
        "06d_exact_NTM_B1_B2",
        "06e_exact_NTM_ModeB_all_N1_B1_B2",
        "07_all_static_013",
        "08_Stage1_cand_1M",
        "09_True_Legal_1M",
    ]
    # Also standalone exclusions inside 03_local and inside 04c_exact_NTM
    sub_rules = [
        "in_local__exact_NTM",
        "in_local__ModeB_le4",
        "in_local__ModeB_all",
        "in_local__N1",
        "in_local__B1",
        "in_local__B2",
        "in_local__tm3",
        "in_local__trompDbl",
        "in_local__pawnCap",
        "in_local__retro1",
        "in_local__epBad",
        "in_exactNTM__ModeB_le4",
        "in_exactNTM__ModeB_all",
        "in_exactNTM__N1",
        "in_exactNTM__B1",
        "in_exactNTM__B2",
        "in_exactNTM__tm3",
        "in_exactNTM__trompDbl",
        "in_exactNTM__pawnCap",
        "in_exactNTM__retro1",
        "in_exactNTM__epBad",
    ]
    acc = {k: Accum() for k in rungs + sub_rules}

    # Detailed Texel rejection breakdown inside 07_all_static_013 (1M)
    res_1m_cats = collections.defaultdict(lambda: [0, 0.0, 0.0])  # [raw, sum_bc_w, sum_d1_w]
    res_1m_forced = collections.Counter()

    # Track exact m_cpr vs m_head diagnostics
    head_mismatches = 0
    c6_diffs = 0
    bc_bud_diffs_noep = 0
    n_rows = 0
    # Track Bonferroni-2 overshoot specifically (exact_NTM vs A2_bonf2)
    bonf_overshoot_bc = 0.0
    bonf_overshoot_bc2 = 0.0
    bonf_overshoot_d1 = 0.0
    bonf_overshoot_d12 = 0.0
    # K_far distribution inside 03_local
    kfar_dist_bc = collections.Counter()
    kfar_dist_d1 = collections.Counter()

    with open(fens_1m_path, encoding="utf-8") as ff, gzip.open(feat_1m_path, "rt", encoding="utf-8") as fg:
        hdr = fg.readline().rstrip("\n").split("\t")
        H = {h: i for i, h in enumerate(hdr)}
        idx_mult = H["mult"]
        idx_tromp = H["tromp"]
        idx_adjk = H["adjK"]
        idx_ntm = H["ntmChk"]
        idx_tm3 = H["tm3"]
        idx_tdbl = H["trompDbl"]
        idx_epbad = H["epBad"]
        idx_cb = H["cornerB"]
        idx_bc = H["budColour"]
        idx_bt = H["budTrapped"]
        idx_pcap = H["pawnCap"]
        idx_ret1 = H["retro1"]

        for fen_line, feat_line in zip(ff, fg):
            n_rows += 1
            fparts = fen_line.split()
            board_s, stm_s, cstl_s, ep_s, f5_s, f6_s = fparts[:6]
            num1 = int(f6_s)
            row = feat_line.rstrip("\n").split("\t")
            tr_reason = row[idx_tromp]

            b, cstl, ep_f = expand_board_wtm(board_s, stm_s, cstl_s, ep_s)
            m_tr_cpr, m_tr_head, m_bc_cpr, m_bc_head, caps, wM, bM, extra = analyze_pos_wtm(b, cstl, ep_f)

            if m_tr_head != num1:
                head_mismatches += 1
            if m_tr_cpr != m_tr_head:
                c6_diffs += 1
            if ep_f < 0:
                if (m_bc_cpr == 0) != (row[idx_bc] == "1"):
                    bc_bud_diffs_noep += 1

            # True cpr multiplicity for draw weighting:
            # Note sortedRnd1mFENs was drawn uniformly from cpr (m_tr_cpr >= 1 always)
            m_draw = m_tr_cpr if m_tr_cpr > 0 else num1
            w_d1 = 1.0 / m_draw
            w_bc = m_bc_cpr / m_draw

            acc["00_Tromp_cpr"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)

            if m_bc_cpr == 0:
                continue

            acc["01_BC"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)

            adjK, localNTM, k_far, b1_fail, b2_fail, n1_fail, mb_le4_fail, mb_all_fail, is_case000 = extra
            if adjK:
                continue

            acc["02_BC_adjK"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)

            if localNTM:
                continue

            acc["03_BC_adjK_local"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            kfar_dist_bc[k_far] += w_bc
            kfar_dist_d1[k_far] += w_d1

            # Bonferroni-2 weight on this local survivor
            b2_wt = 1 - k_far + (k_far * (k_far - 1)) // 2
            # 033 Bonf-2: b2_wt on case 000, 1 on other 17
            w033 = b2_wt if is_case000 else 1
            acc["04a_033_bonf2"].add(w033, w_bc * w033, w_d1 * w033)
            # 036 A2 Bonf-2: b2_wt on all 18
            acc["04b_036_A2_bonf2"].add(b2_wt, w_bc * b2_wt, w_d1 * b2_wt)

            # C35: Mode B (wM+bM<=4) on case 000 + A2 on other 17
            if is_case000:
                if not mb_le4_fail:
                    acc["05a_C35_Bonf2_ModeB_le4"].add(b2_wt, w_bc * b2_wt, w_d1 * b2_wt)
            else:
                acc["05a_C35_Bonf2_ModeB_le4"].add(b2_wt, w_bc * b2_wt, w_d1 * b2_wt)

            # Bonf-2 overshoot = b2_wt - 1[k_far == 0]
            ov = b2_wt - (1 if k_far == 0 else 0)
            if ov:
                bonf_overshoot_bc += w_bc * ov
                bonf_overshoot_bc2 += (w_bc * ov) ** 2
                bonf_overshoot_d1 += w_d1 * ov
                bonf_overshoot_d12 += (w_d1 * ov) ** 2

            # Other 013 flags
            f_tm3 = (row[idx_tm3] == "1")
            f_tdbl = (row[idx_tdbl] == "1")
            f_epbad = (row[idx_epbad] == "1")
            f_cb = (row[idx_cb] == "1")
            f_bt = (row[idx_bt] == "1")
            f_pcap = (row[idx_pcap] == "1")
            f_ret1 = (row[idx_ret1] == "1")

            # Non-Bonferroni sets inside local
            if not mb_le4_fail:
                acc["05e_local_ModeB_le4_all18"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            if not mb_all_fail:
                acc["05f_local_ModeB_all_all18"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            if not b1_fail and not b2_fail:
                acc["06a_local_B1_B2"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            if not mb_all_fail and not n1_fail and not b1_fail and not b2_fail:
                acc["06b_local_ModeB_all_N1_B1_B2"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)

            # Standalone rules inside local (recording what SURVIVES the rule, so cut = local - surv)
            if k_far == 0: acc["in_local__exact_NTM"].add(1.0, w_bc, w_d1)
            if not mb_le4_fail: acc["in_local__ModeB_le4"].add(1.0, w_bc, w_d1)
            if not mb_all_fail: acc["in_local__ModeB_all"].add(1.0, w_bc, w_d1)
            if not n1_fail: acc["in_local__N1"].add(1.0, w_bc, w_d1)
            if not b1_fail: acc["in_local__B1"].add(1.0, w_bc, w_d1)
            if not b2_fail: acc["in_local__B2"].add(1.0, w_bc, w_d1)
            if not f_tm3: acc["in_local__tm3"].add(1.0, w_bc, w_d1)
            if not f_tdbl: acc["in_local__trompDbl"].add(1.0, w_bc, w_d1)
            if not f_pcap: acc["in_local__pawnCap"].add(1.0, w_bc, w_d1)
            if not f_ret1: acc["in_local__retro1"].add(1.0, w_bc, w_d1)
            if not f_epbad: acc["in_local__epBad"].add(1.0, w_bc, w_d1)

            if k_far != 0:
                continue

            # Exact NTM check-free (K_far == 0)
            acc["04c_exact_NTM"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)

            if not (is_case000 and mb_le4_fail):
                acc["05b_exact_NTM_ModeB_le4_000"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            if not mb_le4_fail:
                acc["05c_exact_NTM_ModeB_le4_all18"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
                acc["in_exactNTM__ModeB_le4"].add(1.0, w_bc, w_d1)
            if not mb_all_fail:
                acc["05d_exact_NTM_ModeB_all_all18"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
                acc["in_exactNTM__ModeB_all"].add(1.0, w_bc, w_d1)
            if not n1_fail: acc["in_exactNTM__N1"].add(1.0, w_bc, w_d1)
            if not b1_fail: acc["in_exactNTM__B1"].add(1.0, w_bc, w_d1)
            if not b2_fail:
                acc["06c_exact_NTM_B2"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
                acc["in_exactNTM__B2"].add(1.0, w_bc, w_d1)
            if not b1_fail and not b2_fail:
                acc["06d_exact_NTM_B1_B2"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            if not mb_all_fail and not n1_fail and not b1_fail and not b2_fail:
                acc["06e_exact_NTM_ModeB_all_N1_B1_B2"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
            if not f_tm3: acc["in_exactNTM__tm3"].add(1.0, w_bc, w_d1)
            if not f_tdbl: acc["in_exactNTM__trompDbl"].add(1.0, w_bc, w_d1)
            if not f_pcap: acc["in_exactNTM__pawnCap"].add(1.0, w_bc, w_d1)
            if not f_ret1: acc["in_exactNTM__retro1"].add(1.0, w_bc, w_d1)
            if not f_epbad: acc["in_exactNTM__epBad"].add(1.0, w_bc, w_d1)

            # All static cheap rules of 013 / cprgen
            if not (f_tm3 or f_tdbl or f_epbad or f_cb or f_bt or f_pcap or f_ret1):
                acc["07_all_static_013"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
                fen6 = " ".join(fparts[:6])
                if tr_reason.startswith("Illegal"):
                    cat_lbl = "static_tromp_mismatch"
                    ftok = ""
                else:
                    cat_lbl, ftok = tex1_map[fen6]
                res_1m_cats[cat_lbl][0] += 1
                res_1m_cats[cat_lbl][1] += w_bc
                res_1m_cats[cat_lbl][2] += w_d1
                if cat_lbl == "illegal:No proof kernel (with forced:)":
                    res_1m_forced[ftok] += 1
                if cat_lbl in ("legal", "illegal:manual"):
                    acc["08_Stage1_cand_1M"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
                if cat_lbl == "legal":
                    acc["09_True_Legal_1M"].add(1.0, w_bc, w_d1, m_bc=m_bc_cpr, m_tr=m_draw)
                    if b1_fail or b2_fail or n1_fail or mb_all_fail:
                        print(f"ERROR: legal pos failed new rule! fen={fen6} b1={b1_fail} b2={b2_fail} n1={n1_fail} mb={mb_all_fail}")

    t_1m_done = time.time() - t_1m
    print(f"\n[1M SCAN COMPLETE] n={n_rows} elapsed={t_1m_done:.2f}s head_mism={head_mismatches} c6_diffs={c6_diffs} bc_bud_diffs_noep={bc_bud_diffs_noep}")

    # 3. Scan read-only pilot1e7 (all 100 chunks: 10,000,000 draws, 831,706 cprgen survivors)
    t_p = time.time()
    p_draws = 0
    p_surv = 0
    p_cats = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])  # [raw, sum_d1, sum_d1^2, sum_bc, sum_bc^2]
    p_forced_toks = collections.Counter()
    p_surv_m_hist = collections.Counter()
    p_cand_m_hist = collections.Counter()
    p_surv_mbc_hist = collections.Counter()
    p_cand_mbc_hist = collections.Counter()
    p_acc_surv = Accum()
    p_acc_cand = Accum()

    for ch in range(100):
        done_p = os.path.join(pilot_dir, "s1", f"c{ch:06d}.done.json")
        surv_p = os.path.join(pilot_dir, "gen", f"c{ch:06d}.surv.tsv")
        s1_p = os.path.join(pilot_dir, "s1", f"c{ch:06d}.s1.txt")
        with open(done_p, encoding="utf-8") as fd:
            dj = json.load(fd)
            p_draws += dj["draws"]
        with open(surv_p, encoding="utf-8") as fs, open(s1_p, encoding="utf-8") as f1:
            for ls, l1 in zip(fs, f1):
                p_surv += 1
                sp = ls.rstrip("\n").split("\t")
                fen4 = sp[2]
                m_head_file = int(sp[3])
                m_cpr = int(sp[4])
                # Compute m_bc_cpr on pilot1e7 survivors as well!
                fp = fen4.split()
                b, cstl, ep_f = expand_board_wtm(fp[0], fp[1], fp[2], fp[3])
                fixp = 1 if ep_f >= 0 else 0
                wP = wQ = wR = wN = wLB = wDB = 0
                bP = bQ = bR = bN = bLB = bDB = 0
                for sq, chc in enumerate(b):
                    if chc == ".": continue
                    if chc == "P": wP += 1
                    elif chc == "p": bP += 1
                    elif chc == "Q": wQ += 1
                    elif chc == "q": bQ += 1
                    elif chc == "R": wR += 1
                    elif chc == "r": bR += 1
                    elif chc == "N": wN += 1
                    elif chc == "n": bN += 1
                    elif chc == "B":
                        if IS_LIGHT[sq]: wLB += 1
                        else: wDB += 1
                    elif chc == "b":
                        if IS_LIGHT[sq]: bLB += 1
                        else: bDB += 1
                wtot = 1 + wP + wQ + wR + wLB + wDB + wN
                btot = 1 + bP + bQ + bR + bLB + bDB + bN
                caps = 32 - wtot - btot
                wPr = max(0, wQ - 1) + max(0, wR - 2) + max(0, wLB - 1) + max(0, wDB - 1) + max(0, wN - 2)
                bPr = max(0, bQ - 1) + max(0, bR - 2) + max(0, bLB - 1) + max(0, bDB - 1) + max(0, bN - 2)
                wp = wP - fixp
                bp = bP - fixp
                np_ = 8 - fixp
                if wp < 0 or bp < 0 or wp + wPr > np_ or bp + bPr > np_:
                    m_bc = 0
                else:
                    maxuwp = (np_ - bp - bPr) + caps - wPr
                    maxubp = (np_ - wp - wPr) + caps - bPr
                    if maxuwp < 0 or maxubp < 0:
                        m_bc = 0
                    else:
                        minopp = max(0, wP - maxuwp)
                        if minopp == 0 and not fixp:
                            m_bc = 1
                        else:
                            fc = [0] * 8
                            fw5 = [0] * 8
                            fb5 = [0] * 8
                            for f_i in range(8):
                                lw = -1
                                for r_i in range(1, 7):
                                    chc = b[(r_i << 3) | f_i]
                                    if chc == "P": lw = r_i
                                    elif chc == "p" and lw != -1:
                                        fc[f_i] += 1
                                        if lw == 4: fw5[f_i] += 1
                                        if r_i == 4: fb5[f_i] += 1
                                        lw = -1
                            if not fixp:
                                m_bc = poly_coeff_k(fc, minopp)
                            else:
                                m_bc = 0
                                for df in (-1, 1):
                                    wf = ep_f + df
                                    if 0 <= wf <= 7 and b[32 + wf] == "P":
                                        cc = list(fc)
                                        cc[wf] = fw5[wf]
                                        cc[ep_f] = fb5[ep_f]
                                        m_bc += poly_coeff_k(cc, minopp)

                w_d1 = 1.0 / m_cpr
                w_bc = m_bc / m_cpr
                p_acc_surv.add(1.0, w_bc, w_d1, m_bc=m_bc, m_tr=m_cpr)
                p_surv_m_hist[m_cpr] += 1
                p_surv_mbc_hist[m_bc] += 1

                _, _, cat = parse_texel_verdict(l1)
                cat_lbl, ftok = cat
                rec = p_cats[cat_lbl]
                rec[0] += 1
                rec[1] += w_d1
                rec[2] += w_d1 * w_d1
                rec[3] += w_bc
                rec[4] += w_bc * w_bc
                if cat_lbl == "illegal:No proof kernel (with forced:)":
                    p_forced_toks[ftok] += 1
                if cat_lbl in ("unknown", "unknown:fail"):
                    p_acc_cand.add(1.0, w_bc, w_d1, m_bc=m_bc, m_tr=m_cpr)
                    p_cand_m_hist[m_cpr] += 1
                    p_cand_mbc_hist[m_bc] += 1

    t_p_done = time.time() - t_p
    print(f"[PILOT1E7 SCAN COMPLETE] draws={p_draws} surv={p_surv} elapsed={t_p_done:.2f}s")

    # =========================================================================
    # REPORT PRINTING
    # =========================================================================
    print("\n" + "=" * 100)
    print("SECTION 1: EXACT PROVEN / COMPUTED LADDER ANCHORS & 1M VALIDATION")
    print("=" * 100)
    val_pairs = [
        ("01_BC", "BC_cpr", "BC_head"),
        ("02_BC_adjK", "adjK_cpr", "adjK_head"),
        ("03_BC_adjK_local", "local_cpr", "local_head"),
        ("04a_033_bonf2", "033_bonf2_cpr", "033_bonf2_head"),
        ("04b_036_A2_bonf2", "036_A2_cpr", "036_A2_head"),
        ("05a_C35_Bonf2_ModeB_le4", "036_C35_cpr", "036_C35_head"),
    ]
    for rk, cpr_k, head_k in val_pairs:
        st = acc[rk].stats(n_rows)
        ex_cpr = EXACT_COUNTS[cpr_k]
        z = (st["bc_est"] - ex_cpr) / st["bc_se"] if st["bc_se"] > 0 else 0.0
        print(f"  {rk:26s} exact_head={EXACT_COUNTS[head_k]:>14.6e} exact_cpr={ex_cpr:>14.6e} 1M_BC_HT={st['bc_est']:>14.6e} +/- {st['bc_se']:.3e} (z={z:+.2f})")

    print("\n" + "=" * 100)
    print("SECTION 2: FULL GAP LADDER — URPOSITIONS (TROMP & BC) vs DISTINCT D1 POSITIONS (1M SAMPLE)")
    print("=" * 100)
    hdr_fmt = f"{'Rung':32s} | {'Tromp-Urpos':>12s} | {'BC-Urpos (SE)':>22s} | {'Distinct D1 (SE)':>22s} | {'BC Infl':>7s} | {'Excess BC':>11s} ({'Cut%':>5s}) | {'D1/L':>5s}"
    print(hdr_fmt)
    print("-" * len(hdr_fmt))
    L_REF = 4.823692e44
    summary_rungs = {}
    for rk in rungs:
        st = acc[rk].stats(n_rows)
        summary_rungs[rk] = st
        print(
            f"{rk:32s} | {st['tr_est']:12.5e} | "
            f"{st['bc_est']:11.5e} ({st['bc_se']:8.2e}) | "
            f"{st['d1_est']:11.5e} ({st['d1_se']:8.2e}) | "
            f"{st['infl_bc']:7.4f} | {st['excess_bc']:11.4e} ({st['excess_bc_pct']:5.2f}%) | "
            f"{st['d1_est']/L_REF:5.2f}x"
        )

    # Bonferroni-2 overshoot exact estimate
    ov_bc = (bonf_overshoot_bc / n_rows) * N_CPR
    ov_bc_se = math.sqrt(max(0.0, bonf_overshoot_bc2 / n_rows - (bonf_overshoot_bc / n_rows) ** 2) / n_rows) * N_CPR
    ov_d1 = (bonf_overshoot_d1 / n_rows) * N_CPR
    ov_d1_se = math.sqrt(max(0.0, bonf_overshoot_d12 / n_rows - (bonf_overshoot_d1 / n_rows) ** 2) / n_rows) * N_CPR
    print(f"\nBonferroni-2 Overshoot (all-18 A2 minus exact_NTM, K_far >= 3):")
    print(f"  BC-urpos overshoot = {ov_bc:.6e} +/- {ov_bc_se:.3e} ({ov_bc / EXACT_COUNTS['036_A2_cpr'] * 100:.2f}% of A2)")
    print(f"  D1-pos   overshoot = {ov_d1:.6e} +/- {ov_d1_se:.3e}")
    print("  K_far distribution inside 03_local (BC-urpos share / D1 share):")
    tot_loc_bc = sum(kfar_dist_bc.values())
    tot_loc_d1 = sum(kfar_dist_d1.values())
    for kf in sorted(kfar_dist_bc.keys()):
        b2w = 1 - kf + (kf * (kf - 1)) // 2
        print(f"    K_far={kf}: BC_share={kfar_dist_bc[kf]/tot_loc_bc*100:6.3f}% ({kfar_dist_bc[kf]/n_rows*N_CPR:10.4e}) | "
              f"D1_share={kfar_dist_d1[kf]/tot_loc_d1*100:6.3f}% ({kfar_dist_d1[kf]/n_rows*N_CPR:10.4e}) | bonf2_wt={b2w}")

    print("\n" + "=" * 100)
    print("SECTION 3: URPOSITION MULTIPLICITY DISTRIBUTIONS (m_BC and m_cpr) AT KEY RUNGS (1M)")
    print("=" * 100)
    for rk in ["00_Tromp_cpr", "01_BC", "03_BC_adjK_local", "04c_exact_NTM", "05d_exact_NTM_ModeB_all_all18", "07_all_static_013", "08_Stage1_cand_1M", "09_True_Legal_1M"]:
        a = acc[rk]
        st = summary_rungs[rk]
        buckets = [(1, 1, "m=1"), (2, 2, "m=2"), (3, 3, "m=3"), (4, 4, "m=4"), (5, 5, "m=5"), (6, 10, "6..10"), (11, 20, "11..20"), (21, 999999, ">20")]
        d1_tot = a.sum_d1
        if rk == "00_Tromp_cpr":
            print(f"\n  Rung {rk} (raw={int(st['raw_draws'])}, Tromp_infl={st['infl_tr']:.5f}, excess_Tromp={st['excess_tr']:.4e} = {st['excess_tr']/st['tr_est']*100:.2f}%):")
            tr_tot = a.sum_tr
            max_mtr = max(a.m_tr_hist.keys()) if a.m_tr_hist else 0
            for lo, hi, lbl in buckets:
                tr_b = sum(cnt for m, cnt in a.m_tr_hist.items() if lo <= m <= hi)
                d1_b = sum(cnt / m for m, cnt in a.m_tr_hist.items() if lo <= m <= hi)
                if tr_b > 0:
                    print(f"    m_cpr {lbl:6s}: D1_share={d1_b/d1_tot*100:6.3f}%  Tromp_urpos_share={tr_b/tr_tot*100:6.3f}%  excess_share={(tr_b-d1_b)/(tr_tot-d1_tot)*100:6.2f}%")
            print(f"    max observed m_cpr = {max_mtr}")
            continue
        print(f"\n  Rung {rk} (raw={int(st['raw_draws'])}, BC_infl={st['infl_bc']:.5f}, Tromp_infl={st['infl_tr']:.5f}, excess_BC={st['excess_bc']:.4e} = {st['excess_bc_pct']:.2f}%):")
        # Bucket m_bc by distinct D1 weight and by BC urpos weight
        # Note: each draw with m_bc contributes w_d1 = 1/m_tr to D1 count and w_bc = m_bc/m_tr to BC urpos count!
        bc_tot = a.sum_bc
        max_mbc = max(a.m_bc_d1_sum.keys()) if a.m_bc_d1_sum else 0
        for lo, hi, lbl in buckets:
            d1_b = sum(v for m, v in a.m_bc_d1_sum.items() if lo <= m <= hi)
            bc_b = sum(m * v for m, v in a.m_bc_d1_sum.items() if lo <= m <= hi)
            if d1_b > 0:
                print(f"    m_BC {lbl:6s}: D1_share={d1_b/d1_tot*100:6.3f}%  BC_urpos_share={bc_b/bc_tot*100:6.3f}%  excess_share={(bc_b-d1_b)/max(1e-30, bc_tot-d1_tot)*100:6.2f}%")
        print(f"    max observed m_BC = {max_mbc}")

    print("\n" + "=" * 100)
    print("SECTION 4: STANDALONE EXCLUSION POWER INSIDE 03_LOCAL (2.0305e45) AND 04c_EXACT_NTM (~1.224e45)")
    print("=" * 100)
    loc_st = summary_rungs["03_BC_adjK_local"]
    ntm_st = summary_rungs["04c_exact_NTM"]
    print(f"  Baseline 03_local    : BC_urpos={loc_st['bc_est']:.5e}  D1={loc_st['d1_est']:.5e}  (BC_infl={loc_st['infl_bc']:.4f})")
    print(f"  Baseline 04c_exactNTM: BC_urpos={ntm_st['bc_est']:.5e}  D1={ntm_st['d1_est']:.5e}  (BC_infl={ntm_st['infl_bc']:.4f})")
    print("\n  --- Standalone rules inside 03_local ---")
    print(f"  {'Rule':28s} | {'BC-Urpos Cut':>12s} ({'Cut%':>6s}) | {'D1 Cut':>12s} ({'Cut%':>6s}) | {'Rem D1':>11s}")
    sub_summary = {}
    for rk in sub_rules:
        st = acc[rk].stats(n_rows)
        sub_summary[rk] = st
        base = loc_st if rk.startswith("in_local__") else ntm_st
        bc_cut = base["bc_est"] - st["bc_est"]
        d1_cut = base["d1_est"] - st["d1_est"]
        if rk == "in_exactNTM__ModeB_le4":
            print("\n  --- Standalone rules inside 04c_exact_NTM ---")
            print(f"  {'Rule':28s} | {'BC-Urpos Cut':>12s} ({'Cut%':>6s}) | {'D1 Cut':>12s} ({'Cut%':>6s}) | {'Rem D1':>11s}")
        print(f"  {rk:28s} | {bc_cut:12.4e} ({bc_cut/base['bc_est']*100:5.2f}%) | {d1_cut:12.4e} ({d1_cut/base['d1_est']*100:5.2f}%) | {st['d1_est']:11.4e}")

    print("\n" + "=" * 100)
    print("SECTION 5: PILOT 1E7 (10,000,000 DRAWS, 831,706 CPRGEN SURVIVORS) — HIGH-PRECISION STAGE-1 & MULTIPLICITY AUDIT")
    print("=" * 100)
    ps_st = p_acc_surv.stats(p_draws)
    pc_st = p_acc_cand.stats(p_draws)
    print(f"  pilot1e7 all_static (cprgen surv, n={p_surv}/{p_draws}):")
    print(f"    Tromp-urpos = {ps_st['tr_est']:.6e} +/- {ps_st['tr_se']:.3e} (share={ps_st['tr_share']*100:.5f}%)")
    print(f"    BC-urpos    = {ps_st['bc_est']:.6e} +/- {ps_st['bc_se']:.3e}")
    print(f"    Distinct D1 = {ps_st['d1_est']:.6e} +/- {ps_st['d1_se']:.3e}")
    print(f"    Tromp infl  = {ps_st['infl_tr']:.5f} (excess={ps_st['excess_tr']:.4e}), BC infl = {ps_st['infl_bc']:.5f} (excess={ps_st['excess_bc']:.4e} = {ps_st['excess_bc_pct']:.3f}%)")
    print(f"  pilot1e7 Stage-1 candidates (unknown:, n={int(pc_st['raw_draws'])}/{p_draws}):")
    print(f"    Tromp-urpos = {pc_st['tr_est']:.6e} +/- {pc_st['tr_se']:.3e} (share={pc_st['tr_share']*100:.5f}%)")
    print(f"    BC-urpos    = {pc_st['bc_est']:.6e} +/- {pc_st['bc_se']:.3e}")
    print(f"    Distinct D1 = {pc_st['d1_est']:.6e} +/- {pc_st['d1_se']:.3e} (+B_omit 6.64e39 -> {pc_st['d1_est']+6.64e39:.6e})")
    print(f"    Tromp infl  = {pc_st['infl_tr']:.5f} (excess={pc_st['excess_tr']:.4e}), BC infl = {pc_st['infl_bc']:.5f} (excess={pc_st['excess_bc']:.4e} = {pc_st['excess_bc_pct']:.3f}%)")
    print(f"    pilot1e7 m_cpr hist (cprgen surv): {dict(sorted(p_surv_m_hist.items()))}")
    print(f"    pilot1e7 m_BC  hist (cprgen surv): {dict(sorted(p_surv_mbc_hist.items()))}")
    print(f"    pilot1e7 m_cpr hist (S1 cand)    : {dict(sorted(p_cand_m_hist.items()))}")

    print("\n  --- pilot1e7 Stage-1 Rejection String Breakdown (831,706 cprgen survivors, EP=1, NFI=1) ---")
    p_ill_tot = sum(v[0] for k, v in p_cats.items() if k.startswith("illegal:"))
    p_ill_d1_tot = sum(v[1] for k, v in p_cats.items() if k.startswith("illegal:"))
    print(f"  {'Category':48s} | {'Count':>8s} | {'%Surv':>6s} | {'%S1Ill':>6s} | {'D1 Mass':>11s} ({'SE':>8s}) | {'BC Mass':>11s}")
    for k, v in sorted(p_cats.items(), key=lambda kv: -kv[1][0]):
        cnt, s_d1, s_d12, s_bc, s_bc2 = v
        d1_m = s_d1 / p_draws * N_CPR
        d1_se = math.sqrt(max(0.0, s_d12 / p_draws - (s_d1 / p_draws) ** 2) / p_draws) * N_CPR
        bc_m = s_bc / p_draws * N_CPR
        pct_ill = (cnt / p_ill_tot * 100.0) if k.startswith("illegal:") else 0.0
        print(f"  {k:48s} | {cnt:8d} | {cnt/p_surv*100:5.2f}% | {pct_ill:5.2f}% | {d1_m:11.4e} ({d1_se:8.2e}) | {bc_m:11.4e}")
    print(f"  TOTAL S1 ILLEGAL: count={p_ill_tot} ({p_ill_tot/p_surv*100:.2f}% of surv), D1 mass={p_ill_d1_tot/p_draws*N_CPR:.5e}")
    print(f"  pilot1e7 forced: token histogram (top 15): {p_forced_toks.most_common(15)}")

    print("\n" + "=" * 100)
    print("SECTION 6: TEXEL.OUT.94903 / 95544 STAGE-1 REJECTION STRING BREAKDOWN (TROMP 2M)")
    print("=" * 100)
    print(f"  Texel.out.94903 total lines={sum(tex1_cats.values())}; Texel.out.95544 total={sum(tex2_cats.values())} (skipped free-text={tex2_skipped})")
    all_keys = sorted(set(tex1_cats.keys()) | set(tex2_cats.keys()), key=lambda k: -(tex1_cats[k] + tex2_cats[k]))
    t1_ill = sum(v for k, v in tex1_cats.items() if k.startswith("illegal:"))
    t2_ill = sum(v for k, v in tex2_cats.items() if k.startswith("illegal:"))
    print(f"  {'Category':48s} | {'94903':>7s} | {'95544':>7s} | {'2M Tot':>7s} | {'%2M Ill':>7s} | {'In 013-82k':>10s} | {'013 D1 Mass':>11s}")
    for k in all_keys:
        c1, c2 = tex1_cats[k], tex2_cats[k]
        ct = c1 + c2
        pct_i = (ct / (t1_ill + t2_ill) * 100.0) if k.startswith("illegal:") else 0.0
        c013, bc013, d1013 = res_1m_cats.get(k, [0, 0.0, 0.0])
        print(f"  {k:48s} | {c1:7d} | {c2:7d} | {ct:7d} | {pct_i:6.2f}% | {c013:10d} | {d1013/n_rows*N_CPR:11.4e}")
    print(f"  Texel.out.94903 forced: tokens (top 15): {tex1_forced.most_common(15)}")
    print(f"  Texel.out.95544 forced: tokens (top 15): {tex2_forced.most_common(15)}")
    print(f"  In 013-82k forced: tokens (top 15)     : {res_1m_forced.most_common(15)}")

    # Save structured JSON summary
    out_json = {
        "exact_counts": EXACT_COUNTS,
        "scan_1m": {
            "n": n_rows,
            "head_mismatches": head_mismatches,
            "c6_diffs": c6_diffs,
            "bc_bud_diffs_noep": bc_bud_diffs_noep,
            "rungs": summary_rungs,
            "sub_rules": sub_summary,
            "bonf2_overshoot": {"bc": ov_bc, "bc_se": ov_bc_se, "d1": ov_d1, "d1_se": ov_d1_se},
            "res_1m_cats": {k: {"raw": v[0], "bc_mass": v[1]/n_rows*N_CPR, "d1_mass": v[2]/n_rows*N_CPR} for k, v in res_1m_cats.items()},
        },
        "pilot1e7": {
            "draws": p_draws,
            "survivors": p_surv,
            "all_static": ps_st,
            "s1_candidates": pc_st,
            "cats": {k: {"count": v[0], "d1_mass": v[1]/p_draws*N_CPR, "bc_mass": v[3]/p_draws*N_CPR} for k, v in p_cats.items()},
            "forced_top15": p_forced_toks.most_common(15),
        },
        "tromp_2m": {
            "tex94903": dict(tex1_cats),
            "tex95544": dict(tex2_cats),
            "tex94903_forced": tex1_forced.most_common(15),
            "tex95544_forced": tex2_forced.most_common(15),
        },
        "elapsed_sec": time.time() - t0,
    }
    json_path = os.path.join(repo, "experiments", "044-hybrid-bound", "m1_gap", "gap_decomp_summary.json")
    with open(json_path, "w", encoding="utf-8") as fj:
        json.dump(out_json, fj, indent=2)
    print(f"\nSaved JSON summary -> {json_path}")
    print(f"TOTAL_ELAPSED_SEC {time.time() - t0:.2f}")


if __name__ == "__main__":
    main()
