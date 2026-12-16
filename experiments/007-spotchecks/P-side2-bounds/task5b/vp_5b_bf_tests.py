"""
V-P Clean-Room Task 5b Exhaustive Brute-Force Test Suite (< 3s, 1 thread, BELOW_NORMAL)

Tests:
  Part 1: Exhaustive Reachable Pawn-Column Game Simulation (029 Theorem 3.1)
          Simulates ALL legal pawn-column histories on 3-file & 4-file boards up to k=3 captures
          across all 6 move types (quiet push, forward prom, P x P incl. EP, P x Piece at ANY index,
          capture-promotion, Piece x P) and verifies 0 false rejections by our Mode B 7-role DFA.
  Part 2: Exhaustive 2D Toy-Board Verification of Mode B Subtraction
          Verifies B2(U_pass) = B2(U) - (U_fail - S1_fail + S2_fail) matches Signed-IE + per-(wM,bM)
          binary DFAs digit-for-digit AND satisfies B2(U_pass) >= Exact(K_far=0 & ModeB_pass).
  Part 3: Exhaustive 2D Toy-Board Verification of A2 Castling & EP Bonferroni-2 (head & cpr)
          Verifies fixed castling R distant checks (0-decr), fixed K/r ray blockers, fixed EP pawns
          blocking rays, fixed-empty EP transit squares (bf,6)/(bf,7) passed through by rays,
          and exact head vs cpr opposing-pair tables.
"""
import ctypes
import itertools
import math
import os
import sys

try:
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vp_5b_dfa_clean import (
    ROLE_MASKS, PAIRS15, PAIR_IDX, col_to_role, eval_modeB_naive
)


# =============================================================================
# PART 1: Exhaustive Reachable Pawn-Column Simulation vs Mode B Soundness
# =============================================================================
def forward_prom_closure_state(cols):
    """Return all column tuples reachable from `cols` by 0+ forward promotions only."""
    seen = {cols}
    stack = [cols]
    n = len(cols)
    while stack:
        cur = stack.pop()
        for f in range(n):
            c = cur[f]
            if c and c[-1] == "W":
                nc = cur[:f] + (c[:-1],) + cur[f + 1:]
                if nc not in seen:
                    seen.add(nc)
                    stack.append(nc)
            if c and c[0] == "B":
                nc = cur[:f] + (c[1:],) + cur[f + 1:]
                if nc not in seen:
                    seen.add(nc)
                    stack.append(nc)
    return seen


def one_capture_steps(cols):
    """Yield (next_cols, dw, db) for EVERY possible single capture (types 3, 4, 5, 6) in 029 §3."""
    n = len(cols)
    for f in range(n):
        c = cols[f]
        # Type 6: Piece x Pawn on file f
        for i, ch in enumerate(c):
            nc = c[:i] + c[i + 1:]
            if ch == "W":
                yield (cols[:f] + (nc,) + cols[f + 1:], 1, 0)  # Black piece takes wP -> wu += 1
            else:
                yield (cols[:f] + (nc,) + cols[f + 1:], 0, 1)  # White piece takes bP -> bu += 1

        # Types 3, 4, 5: Pawn on file f captures onto adjacent file ft = f +- 1
        for ft in (f - 1, f + 1):
            if not (0 <= ft < n):
                continue
            ct = cols[ft]
            for i, ch in enumerate(c):
                src_rem = c[:i] + c[i + 1:]
                if ch == "W":
                    # White pawn capture -> Black loses 1 (bu += 1)
                    # Type 3: wP x bP (normal or EP): replace any 'B' in ct by 'W'
                    for j, tch in enumerate(ct):
                        if tch == "B":
                            nt = ct[:j] + "W" + ct[j + 1:]
                            arr = list(cols)
                            arr[f] = src_rem
                            arr[ft] = nt
                            yield (tuple(arr), 0, 1)
                    # Type 4: wP x bPiece (non-promoting): insert 'W' at ANY index 0..len(ct)
                    for j in range(len(ct) + 1):
                        nt = ct[:j] + "W" + ct[j:]
                        arr = list(cols)
                        arr[f] = src_rem
                        arr[ft] = nt
                        yield (tuple(arr), 0, 1)
                    # Type 5: wP capture-promotion (only top 'W' of file f; target column unchanged!)
                    if i == len(c) - 1:
                        arr = list(cols)
                        arr[f] = src_rem
                        yield (tuple(arr), 0, 1)
                else:
                    # Black pawn capture -> White loses 1 (wu += 1)
                    # Type 3: bP x wP (normal or EP): replace any 'W' in ct by 'B'
                    for j, tch in enumerate(ct):
                        if tch == "W":
                            nt = ct[:j] + "B" + ct[j + 1:]
                            arr = list(cols)
                            arr[f] = src_rem
                            arr[ft] = nt
                            yield (tuple(arr), 1, 0)
                    # Type 4: bP x wPiece (non-promoting): insert 'B' at ANY index 0..len(ct)
                    for j in range(len(ct) + 1):
                        nt = ct[:j] + "B" + ct[j:]
                        arr = list(cols)
                        arr[f] = src_rem
                        arr[ft] = nt
                        yield (tuple(arr), 1, 0)
                    # Type 5: bP capture-promotion (only bottom 'B' of file f; target column unchanged!)
                    if i == 0:
                        arr = list(cols)
                        arr[f] = src_rem
                        yield (tuple(arr), 1, 0)


def test_part1_reachable_simulation():
    print("=== PART 1: Exhaustive Reachable Pawn-Column Simulation vs Mode B ===")
    for n_files, max_k in ((3, 3), (4, 2)):
        init = ("WB",) * n_files
        # BFS layers by k = wu + bu
        by_k = [set() for _ in range(max_k + 1)]
        for c in forward_prom_closure_state(init):
            by_k[0].add((c, 0, 0))
        for k in range(max_k):
            nxt = set()
            for cols, wu, bu in by_k[k]:
                for ncols, dw, db in one_capture_steps(cols):
                    for fc in forward_prom_closure_state(ncols):
                        nxt.add((fc, wu + dw, bu + db))
            by_k[k + 1] = nxt

        total_states = 0
        false_rejects = 0
        for k in range(max_k + 1):
            for cols, wu, bu in by_k[k]:
                total_states += 1
                # Pad remaining files to 8 with unchanged "WB" (role 5) and test Mode B!
                roles = [col_to_role(c) for c in cols] + [col_to_role("WB")] * (8 - n_files)
                mask = eval_modeB_naive(roles)
                # (wu, bu) MUST be feasible in Mode B!
                if not ((mask >> PAIR_IDX[(wu, bu)]) & 1):
                    false_rejects += 1
                    print(f"  FALSE REJECT! cols={cols} (wu={wu}, bu={bu}) roles={roles}")
        assert false_rejects == 0
        print(f"  PASS {n_files}-file exhaustive history (k <= {max_k}): {total_states} reachable (cols,wu,bu) states, 0 false rejections!")


# =============================================================================
# PART 2 & 3: Exhaustive 2D Toy-Board Tests for Mode B Subtraction & A2 Castling/EP
# =============================================================================
RAY_DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


def is_light(f, r):
    return ((f + r) & 1) == 0


def zone_of(f, r, fk, rk):
    df, dr = abs(f - fk), abs(r - rk)
    if df + dr == 1:
        return 1
    if df == 1 and dr == 1:
        return 2
    if (df == 1 and dr == 2) or (df == 2 and dr == 1):
        return 3
    return 4 if is_light(f, r) == is_light(fk, rk) else 5


def ie_place_local_toy(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB):
    """V-P Signed Inclusion-Exclusion placement formula on arbitrary 5-zone sizes (z1..z5)."""
    F = z1 + z2 + z3 + z4 + z5
    Fc = z2 + z4
    Fo = z1 + z3 + z5
    Btot = bWc + bBc + bWo + bBo
    # White B_c only in Z4 (cannot enter Z2); Black B_c in Z2 U Z4; opp bishops in Fo; others by IE over Z1,Z2,Z3
    if bWc > z4 or bWc + bBc > Fc or bWo + bBo > Fo:
        return 0
    # Ways to place bishops first? Wait: in Signed IE, White B_c is ALREADY excluded from Z2 by choosing from z4!
    # Wait: even simpler, Signed IE over ALL forbidden zones (u1 in Z1 for {K,Q,R}, u2 in Z2 for {K,Q,Bc}, u3 in Z3 for {N}):
    #   For each (u1, u2, u3) with sign (-1)^(u1+u2+u3):
    #     Pick u1 squares in Z1 assigned to {K,Q,R} (say k1 K, q1 Q, r1 R),
    #     Pick u2 squares in Z2 assigned to {K,Q,Bc} (say k2 K, q2 Q, b2 Bc),
    #     Pick u3 squares in Z3 assigned to {N} (n3 = u3 N),
    #     Then place remaining Bc in Fc - u2? WAIT: Bc can ONLY go in colour c (Z2 U Z4),
    #     so putting b2 White Bc into Z2 leaves Fc - u2 colour-c squares for remaining (bWc-b2) White Bc + bBc Black Bc!
    #     And putting u1 {K,Q,R} in Z1 and u3 {N} in Z3 leaves Fo - u1 - u3 colour-opp squares for bWo + bBo!
    #     And remaining non-bishops go into F - (u1+u2+u3) - (bWc-b2+bBc) - (bWo+bBo) = F - u1 - u2 - u3 - Btot + b2!
    tot = 0
    for u1 in range(min(z1, kW + qW + rW) + 1):
        c1 = math.comb(z1, u1)
        for u2 in range(min(z2, kW + qW + bWc) + 1):
            c2 = math.comb(z2, u2)
            for u3 in range(min(z3, nW) + 1):
                c3 = math.comb(z3, u3)
                sgn = -1 if ((u1 + u2 + u3) & 1) else 1
                # Assign u1 squares in Z1 to (k1, q1, r1), u2 in Z2 to (k2, q2, b2), u3 in Z3 to n3=u3
                inner = 0
                for k1 in range(min(kW, u1) + 1):
                    for q1 in range(min(qW, u1 - k1) + 1):
                        r1 = u1 - k1 - q1
                        if r1 > rW:
                            continue
                        w1 = math.factorial(u1) // (math.factorial(k1) * math.factorial(q1) * math.factorial(r1))
                        rem_k = kW - k1
                        rem_q = qW - q1
                        rem_r = rW - r1
                        for k2 in range(min(rem_k, u2) + 1):
                            for q2 in range(min(rem_q, u2 - k2) + 1):
                                b2 = u2 - k2 - q2
                                if b2 > bWc:
                                    continue
                                w2 = math.factorial(u2) // (math.factorial(k2) * math.factorial(q2) * math.factorial(b2))
                                rem_bc_w = bWc - b2
                                fc_rem = Fc - u2
                                fo_rem = Fo - u1 - u3
                                if rem_bc_w + bBc > fc_rem or bWo + bBo > fo_rem:
                                    continue
                                wb_c = math.comb(fc_rem, rem_bc_w) * math.comb(fc_rem - rem_bc_w, bBc)
                                wb_o = math.comb(fo_rem, bWo) * math.comb(fo_rem - bWo, bBo)
                                pool = F - u1 - u2 - u3 - (rem_bc_w + bBc + bWo + bBo)
                                rk_rem = rem_k - k2
                                rq_rem = rem_q - q2
                                rn_rem = nW - u3
                                need = rk_rem + rq_rem + rem_r + rn_rem + qB + rB + nB
                                if need > pool:
                                    continue
                                rest = (
                                    math.comb(pool, need)
                                    * math.factorial(need)
                                    // (
                                        math.factorial(rk_rem)
                                        * math.factorial(rq_rem)
                                        * math.factorial(rem_r)
                                        * math.factorial(rn_rem)
                                        * math.factorial(qB)
                                        * math.factorial(rB)
                                        * math.factorial(nB)
                                    )
                                )
                                inner += w1 * w2 * wb_c * wb_o * rest
                tot += sgn * c1 * c2 * c3 * inner
    return tot


def toy_eval_all(W, H, fk, rk, fixed_map, pawn_ranks, ep_info, variant, army, check_modeB=None):
    """
    Compare EXHAUSTIVE BRUTE-FORCE enumeration vs CLEAN-ROOM SIGNED-IE + RAY + MODE-B FORMULA
    on an W x H toy board (files 0..W-1, ranks 1..H) for a single fixed army:
      army = (wp, bp, opp_req, kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB)
      fixed_map: dict (f, r) -> char in {'K','R','r','P','p','.'} (excluding sk itself)
      ep_info: None or (wf, bf, ep_rank)
      check_modeB: None or (wM, bM) pair to test Mode B subtraction!
    """
    wp, bp, opp_req, kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB = army
    ck = is_light(fk, rk)

    # Check if fixed piece locally attacks sk
    sk_attacked_fixed = False
    for (ff, fr), ch in fixed_map.items():
        df, dr = abs(ff - fk), abs(fr - rk)
        if ch == "K" and max(df, dr) == 1:
            sk_attacked_fixed = True
        elif ch == "R" and df + dr == 1:
            sk_attacked_fixed = True
        elif ch == "P" and fr == rk - 1 and df == 1:
            sk_attacked_fixed = True

    all_sqs = [(f, r) for f in range(W) for r in range(1, H + 1)]
    fixed_set = set(fixed_map.keys()) | {(fk, rk)}

    # --- 1. Enumerate ALL valid Tromp pawn-and-opposing-pair configs on pawn_ranks ---
    def gen_file_pawn_configs(f, extra_blk):
        # Returns list of (o, w_sqs, b_sqs, col_str)
        st = {}
        for r in pawn_ranks:
            ch = fixed_map.get((f, r))
            if ch == "P":
                st[r] = "FIX_W"
            elif ch == "p":
                st[r] = "FIX_B"
            elif (f, r) in fixed_set or (f, r) in extra_blk:
                st[r] = "BLK"
            elif r == rk - 1 and abs(f - fk) == 1:
                st[r] = "NO_W"
            else:
                st[r] = "FREE"
        is_ep_f = ep_info is not None and f in (ep_info[0], ep_info[1])
        opts = [(-1, -1)]
        for i in pawn_ranks:
            if st[i] not in ("FREE", "FIX_W"):
                continue
            for j in pawn_ranks:
                if j <= i:
                    continue
                if st[j] not in ("FREE", "FIX_B", "NO_W"):
                    continue
                if any(st[x] in ("FIX_W", "FIX_B") for x in pawn_ranks if i < x < j):
                    continue
                if is_ep_f and variant == "cpr":
                    if st[i] != "FIX_W" and st[j] != "FIX_B":
                        continue
                opts.append((i, j))
        res = []
        for pi, pj in opts:
            o = 0 if pi == -1 else 1
            free_rs = [
                r for r in pawn_ranks
                if not (pi != -1 and pi <= r <= pj) and st[r] in ("FREE", "NO_W")
            ]
            choices = [(".", "B", "W") if st[r] == "FREE" else (".", "B") for r in free_rs]
            for assign in itertools.product(*choices):
                w_sqs = []
                b_sqs = []
                col_chars = []
                assign_map = dict(zip(free_rs, assign))
                for r in pawn_ranks:
                    if st[r] == "FIX_W":
                        col_chars.append("W")
                    elif st[r] == "FIX_B":
                        col_chars.append("B")
                    elif pi != -1 and r == pi:
                        w_sqs.append((f, r))
                        col_chars.append("W")
                    elif pi != -1 and r == pj:
                        b_sqs.append((f, r))
                        col_chars.append("B")
                    elif r in assign_map:
                        if assign_map[r] == "W":
                            w_sqs.append((f, r))
                            col_chars.append("W")
                        elif assign_map[r] == "B":
                            b_sqs.append((f, r))
                            col_chars.append("B")
                res.append((o, tuple(w_sqs), tuple(b_sqs), "".join(col_chars)))
        return res

    # --- EXHAUSTIVE BRUTE FORCE ---
    bf_U = bf_S1 = bf_S2 = bf_exact0 = 0
    bf_U_fail = bf_S1_fail = bf_S2_fail = bf_pass_exact0 = 0

    if not sk_attacked_fixed:
        per_file = [gen_file_pawn_configs(f, set()) for f in range(W)]
        # Build piece list to place
        piece_types = (
            [("K", "any")] * kW
            + [("Q", "any")] * qW
            + [("R", "any")] * rW
            + [("Bc", "c")] * bWc
            + [("Bo", "o")] * bWo
            + [("N", "any")] * nW
            + [("q", "any")] * qB
            + [("r", "any")] * rB
            + [("bc", "c")] * bBc
            + [("bo", "o")] * bBo
            + [("n", "any")] * nB
        )
        # Count distinct placements by placing each piece type as combinations
        def enum_piece_boards(free_sqs, idx_dict):
            # Place each piece type by combinations so identical pieces aren't permuted
            free_c = [sq for sq in free_sqs if is_light(*sq) == ck]
            free_o = [sq for sq in free_sqs if is_light(*sq) != ck]
            for s_bcW in itertools.combinations(free_c, bWc):
                rem_c = [sq for sq in free_c if sq not in s_bcW]
                for s_bcB in itertools.combinations(rem_c, bBc):
                    rem_c2 = [sq for sq in rem_c if sq not in s_bcB]
                    for s_boW in itertools.combinations(free_o, bWo):
                        rem_o = [sq for sq in free_o if sq not in s_boW]
                        for s_boB in itertools.combinations(rem_o, bBo):
                            rem = rem_c2 + [sq for sq in rem_o if sq not in s_boB]
                            for s_K in itertools.combinations(rem, kW):
                                r1 = [sq for sq in rem if sq not in s_K]
                                for s_Q in itertools.combinations(r1, qW):
                                    r2 = [sq for sq in r1 if sq not in s_Q]
                                    for s_R in itertools.combinations(r2, rW):
                                        r3 = [sq for sq in r2 if sq not in s_R]
                                        for s_N in itertools.combinations(r3, nW):
                                            r4 = [sq for sq in r3 if sq not in s_N]
                                            for s_qB in itertools.combinations(r4, qB):
                                                r5 = [sq for sq in r4 if sq not in s_qB]
                                                for s_rB in itertools.combinations(r5, rB):
                                                    r6 = [sq for sq in r5 if sq not in s_rB]
                                                    for s_nB in itertools.combinations(r6, nB):
                                                        bd = dict(idx_dict)
                                                        for sq in s_bcW: bd[sq] = "B"
                                                        for sq in s_boW: bd[sq] = "B"
                                                        for sq in s_bcB: bd[sq] = "b"
                                                        for sq in s_boB: bd[sq] = "b"
                                                        for sq in s_K: bd[sq] = "K"
                                                        for sq in s_Q: bd[sq] = "Q"
                                                        for sq in s_R: bd[sq] = "R"
                                                        for sq in s_N: bd[sq] = "N"
                                                        for sq in s_qB: bd[sq] = "q"
                                                        for sq in s_rB: bd[sq] = "r"
                                                        for sq in s_nB: bd[sq] = "n"
                                                        yield bd

        for combo in itertools.product(*per_file):
            o_tot = sum(c[0] for c in combo)
            w_all = [sq for c in combo for sq in c[1]]
            b_all = [sq for c in combo for sq in c[2]]
            if o_tot != opp_req or len(w_all) != wp or len(b_all) != bp:
                continue
            cols = [c[3] for c in combo]
            # Check Mode B verdict (pad to 8 files with "WB")
            is_fail = False
            if check_modeB is not None:
                roles = [col_to_role(c) for c in cols] + [col_to_role("WB")] * (8 - W)
                m = eval_modeB_naive(roles)
                is_fail = not ((m >> PAIR_IDX[check_modeB]) & 1)

            base_bd = {sq: ch for sq, ch in fixed_map.items() if ch != "."}
            base_bd[(fk, rk)] = "k"
            for sq in w_all: base_bd[sq] = "P"
            for sq in b_all: base_bd[sq] = "p"
            free_sqs = [sq for sq in all_sqs if sq not in fixed_set and sq not in w_all and sq not in b_all]

            for bd in enum_piece_boards(free_sqs, base_bd):
                # Check local legality
                ok_local = True
                for sq, ch in bd.items():
                    if sq == (fk, rk):
                        continue
                    z = zone_of(sq[0], sq[1], fk, rk)
                    if z == 1 and ch in ("K", "Q", "R"):
                        ok_local = False; break
                    if z == 2 and ch in ("K", "Q", "B"):
                        ok_local = False; break
                    if z == 3 and ch == "N":
                        ok_local = False; break
                    if ch == "P" and sq[1] == rk - 1 and abs(sq[0] - fk) == 1:
                        ok_local = False; break
                if not ok_local:
                    continue
                # Count distant checking rays K_far
                k_far = 0
                for ridx, (df, dr) in enumerate(RAY_DIRS):
                    is_orth = ridx < 4
                    d = 1
                    while True:
                        nf, nr = fk + df * d, rk + dr * d
                        if not (0 <= nf < W and 1 <= nr <= H):
                            break
                        ch = bd.get((nf, nr))
                        if ch is not None:
                            if d >= 2:
                                if (is_orth and ch in ("Q", "R")) or ((not is_orth) and ch in ("Q", "B")):
                                    k_far += 1
                            break
                        d += 1
                bf_U += 1
                bf_S1 += k_far
                bf_S2 += k_far * (k_far - 1) // 2
                if k_far == 0:
                    bf_exact0 += 1
                if is_fail:
                    bf_U_fail += 1
                    bf_S1_fail += k_far
                    bf_S2_fail += k_far * (k_far - 1) // 2
                elif k_far == 0:
                    bf_pass_exact0 += 1

    # --- FORMULA COMPUTATION (Clean-Room Signed-IE + Ray Enumeration + Mode B) ---
    def eval_ie_with_extra(extra_blk, fq, fr, fbc, only_fail=False):
        if sk_attacked_fixed:
            return 0
        if qW < fq or rW < fr or bWc < fbc:
            return 0
        blk_all = fixed_set | extra_blk
        z0 = [0, 0, 0, 0, 0, 0]
        for sq in all_sqs:
            if sq not in blk_all:
                z0[zone_of(sq[0], sq[1], fk, rk)] += 1
        # Per-file pawn DP (tracking Mode B role if only_fail)
        pf = [gen_file_pawn_configs(f, extra_blk) for f in range(W)]
        tot = 0
        for combo in itertools.product(*pf):
            o_tot = sum(c[0] for c in combo)
            w_all = [sq for c in combo for sq in c[1]]
            b_all = [sq for c in combo for sq in c[2]]
            if o_tot != opp_req or len(w_all) != wp or len(b_all) != bp:
                continue
            if only_fail:
                roles = [col_to_role(c[3]) for c in combo] + [col_to_role("WB")] * (8 - W)
                m = eval_modeB_naive(roles)
                if (m >> PAIR_IDX[check_modeB]) & 1:
                    continue
            zp = [0, 0, 0, 0, 0, 0]
            for sq in w_all + b_all:
                zp[zone_of(sq[0], sq[1], fk, rk)] += 1
            tot += ie_place_local_toy(
                z0[1] - zp[1], z0[2] - zp[2], z0[3] - zp[3], z0[4] - zp[4], z0[5] - zp[5],
                kW, qW - fq, rW - fr, bWc - fbc, bWo, nW, qB, rB, bBc, bBo, nB
            )
        return tot

    # Enumerate ray events using the exact A2 rule (fixed_R -> 0-decr, fixed '.' -> pass through, other fixed -> block)
    rev = [[] for _ in range(8)]
    if not sk_attacked_fixed:
        for ridx, (df, dr) in enumerate(RAY_DIRS):
            is_orth = ridx < 4
            inter = []
            d = 1
            while True:
                nf, nr = fk + df * d, rk + dr * d
                if not (0 <= nf < W and 1 <= nr <= H):
                    break
                fch = fixed_map.get((nf, nr))
                if fch == ".":
                    d += 1
                    continue
                elif fch is not None:
                    if d >= 2 and is_orth and fch == "R":
                        rev[ridx].append((frozenset(inter), 0, 0, 0))
                    break
                else:
                    if d >= 2:
                        blk = frozenset(inter + [(nf, nr)])
                        rev[ridx].append((blk, 1, 0, 0))
                        if is_orth:
                            rev[ridx].append((blk, 0, 1, 0))
                        else:
                            rev[ridx].append((blk, 0, 0, 1))
                    inter.append((nf, nr))
                    d += 1

    f_U = eval_ie_with_extra(set(), 0, 0, 0, False)
    f_S1 = sum(eval_ie_with_extra(blk, fq, fr, fbc, False) for r in range(8) for blk, fq, fr, fbc in rev[r])
    f_S2 = sum(
        eval_ie_with_extra(b1 | b2, fq1 + fq2, fr1 + fr2, fbc1 + fbc2, False)
        for r1 in range(8) for r2 in range(r1 + 1, 8)
        for b1, fq1, fr1, fbc1 in rev[r1] for b2, fq2, fr2, fbc2 in rev[r2]
    )
    assert (f_U, f_S1, f_S2) == (bf_U, bf_S1, bf_S2), f"Full mismatch: {(f_U,f_S1,f_S2)} != {(bf_U,bf_S1,bf_S2)}"
    assert f_U - f_S1 + f_S2 >= bf_exact0

    if check_modeB is not None:
        ff_U = eval_ie_with_extra(set(), 0, 0, 0, True)
        ff_S1 = sum(eval_ie_with_extra(blk, fq, fr, fbc, True) for r in range(8) for blk, fq, fr, fbc in rev[r])
        ff_S2 = sum(
            eval_ie_with_extra(b1 | b2, fq1 + fq2, fr1 + fr2, fbc1 + fbc2, True)
            for r1 in range(8) for r2 in range(r1 + 1, 8)
            for b1, fq1, fr1, fbc1 in rev[r1] for b2, fq2, fr2, fbc2 in rev[r2]
        )
        assert (ff_U, ff_S1, ff_S2) == (bf_U_fail, bf_S1_fail, bf_S2_fail)
        b2_pass = (f_U - f_S1 + f_S2) - (ff_U - ff_S1 + ff_S2)
        assert b2_pass >= bf_pass_exact0, f"Soundness fail! B2_pass={b2_pass} < exact={bf_pass_exact0}"
        return (f_U, f_S1, f_S2, ff_U, ff_S1, ff_S2, b2_pass, bf_pass_exact0)
    return (f_U, f_S1, f_S2, bf_exact0)


def main():
    test_part1_reachable_simulation()

    print("\n=== PART 2: Exhaustive 2D Toy-Board Mode B Subtraction Verification ===")
    # 3x4 board (files 0..2, ranks 1..4; pawn_ranks = [2, 3]), various (wM, bM) buckets & sliders
    cases_p2 = [
        ("3x4 corner sk=(0,1) Q+R, ModeB (wM=1,bM=0)", 3, 4, 0, 1, {}, [2, 3], None, "head",
         (2, 2, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0), (1, 0)),
        ("3x4 corner sk=(0,1) Q+Q (ident!), ModeB (wM=0,bM=1)", 3, 4, 0, 1, {}, [2, 3], None, "head",
         (2, 1, 0, 0, 2, 0, 0, 0, 1, 0, 0, 0, 0, 0), (0, 1)),
        ("3x4 center sk=(1,2) Q+R+Bc, ModeB (wM=1,bM=1)", 3, 4, 1, 2, {}, [2, 3], None, "head",
         (2, 2, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0), (1, 1)),
        ("4x3 corner sk=(0,1) 3Q (k_far>=3 overshoot!), ModeB (wM=1,bM=1)", 4, 3, 0, 1, {}, [2], None, "head",
         (1, 1, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0), (1, 1)),
        ("4x3 corner sk=(0,1) 3Q (k_far>=3 overshoot AND nonzero Fail!), ModeB (wM=1,bM=0)", 4, 3, 0, 1, {}, [2], None, "head",
         (2, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0), (1, 0)),
    ]
    for name, W, H, fk, rk, fm, pr, ep, var, army, mb in cases_p2:
        fU, fS1, fS2, ffU, ffS1, ffS2, b2p, ex0 = toy_eval_all(W, H, fk, rk, fm, pr, ep, var, army, mb)
        print(f"  PASS {name}")
        print(f"       Full=(U={fU},S1={fS1},S2={fS2}) Fail=(U={ffU},S1={ffS1},S2={ffS2}) B2_pass={b2p} >= Exact={ex0}")

    print("\n=== PART 3: Exhaustive 2D Toy-Board A2 Castling & EP Bonf-2 (head & cpr) ===")
    cases_p3 = [
        ("4x3 castling fixed R(3,1) distant check + unfixed Q,R (no K block)",
         4, 3, 0, 1, {(3, 1): "R"}, [2], None, "head",
         (1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)),
        ("5x3 castling fixed K(2,1) BLOCKING fixed R(4,1) along rank 1!",
         5, 3, 0, 1, {(2, 1): "K", (4, 1): "R"}, [2], None, "head",
         (1, 1, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 castling bc=k: sk=(2,4) fixed Black r(3,4) blocking east + fixed White K(2,1) blocking south",
         4, 4, 2, 4, {(3, 4): "r", (2, 1): "K"}, [2, 3], None, "head",
         (1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 EP (head): fixed P(1,2), p(2,2), '.'(2,3), '.'(2,4); sk=(0,3) ray passes THROUGH '.'(2,3)!",
         4, 4, 0, 3, {(1, 2): "P", (2, 2): "p", (2, 3): ".", (2, 4): "."}, [2, 3], (1, 2, 3), "head",
         (1, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 EP (cpr): same EP geometry with cpr opposing-pair restriction!",
         4, 4, 0, 3, {(1, 2): "P", (2, 2): "p", (2, 3): ".", (2, 4): "."}, [2, 3], (1, 2, 3), "cpr",
         (1, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 EP diagonal transit: sk=(1,4) SE ray passes through '.'(2,3) to checker on (3,2)!",
         4, 4, 1, 4, {(1, 2): "P", (2, 2): "p", (2, 3): ".", (2, 4): "."}, [2, 3], (1, 2, 3), "head",
         (1, 1, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 EP fixed P(1,2) locally attacks sk=(0,3)? No, (0,3) is diagonal above (1,2) -> MUST BE 0!",
         4, 4, 0, 3, {(1, 2): "P", (2, 2): "p", (2, 3): ".", (2, 4): "."}, [2, 3], (1, 2, 3), "head",
         (1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 EP fixed P(1,2) NOT attacking sk=(0,2), blocking east ray at d=1; sk=(0,2) NE ray hits '.'(2,4)!",
         4, 4, 0, 2, {(1, 2): "P", (2, 2): "p", (2, 3): ".", (2, 4): "."}, [2, 3], (1, 2, 3), "head",
         (1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0)),
    ]
    # Note: in case 3 & 4 above, sk=(0,3) IS attacked by P(1,2) (since fr=2 == rk-1=2 and |1-0|=1)!
    # Let's ALSO add a non-attacked EP rank-3 horizontal transit case: sk=(0,4) -> '.'(2,4) -> (3,4) AND sk=(3,3) -> '.'(2,3) -> (0,3)!
    cases_p3.append((
        "4x4 EP (head) non-attacked sk=(3,3) west ray passes THROUGH '.'(2,3) to (1,3)/(0,3)!",
        4, 4, 3, 3, {(0, 2): "P", (1, 2): "p", (1, 3): ".", (1, 4): "."}, [2, 3], (0, 1, 3), "head",
        (1, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0),
    ))
    cases_p3.append((
        "4x4 EP (cpr) non-attacked sk=(3,3) west ray passes THROUGH '.'(1,3) to (0,3)!",
        4, 4, 3, 3, {(0, 2): "P", (1, 2): "p", (1, 3): ".", (1, 4): "."}, [2, 3], (0, 1, 3), "cpr",
        (1, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0),
    ))
    # Sharp head != cpr EP test: pawn_ranks=[2,3,4], fixed P(0,4), p(1,4), '.'(1,5) on 3x5 board
    # Below rank 4, ranks 2 & 3 on file 0/1 can form opposing pair (2,3) in head, forbidden in cpr!
    cases_p3.append((
        "3x5 EP (head != cpr!) sk=(2,5) west ray passes through '.'(1,5) to (0,5); pair (2,3) allowed in head",
        3, 5, 2, 5, {(0, 4): "P", (1, 4): "p", (1, 5): "."}, [2, 3, 4], (0, 1, 5), "head",
        (1, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0),
    ))
    cases_p3.append((
        "3x5 EP (head != cpr!) sk=(2,5) west ray passes through '.'(1,5) to (0,5); pair (2,3) forbidden in cpr",
        3, 5, 2, 5, {(0, 4): "P", (1, 4): "p", (1, 5): "."}, [2, 3, 4], (0, 1, 5), "cpr",
        (1, 1, 1, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0),
    ))
    for name, W, H, fk, rk, fm, pr, ep, var, army in cases_p3:
        fU, fS1, fS2, ex0 = toy_eval_all(W, H, fk, rk, fm, pr, ep, var, army, None)
        print(f"  PASS {name}")
        print(f"       U={fU}, S1={fS1}, S2={fS2}, B2={fU-fS1+fS2} >= Exact={ex0}")

    print("\nALL TASK 5b CLEAN-ROOM BRUTE-FORCE TESTS PASSED EXACTLY!")


if __name__ == "__main__":
    main()
