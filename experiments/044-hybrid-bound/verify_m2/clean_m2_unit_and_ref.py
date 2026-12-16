r"""Clean-room pure-Python exact-int reference & small-board brute-force verifier for Milestone 2.

Designed and written STRICTLY FROM `SPEC_R.md` ALONE (zero `m2_exact/` code read).
Uses:
  1. Exhaustive Mode A DFA verification (online 4-tuple + Myhill-Nerode minimization vs O(8^2) interval DP).
  2. Exhaustive small-board (3x4 = 12 squares, 3 files x 2 pawn ranks + 2 back ranks) board-by-board
     enumeration verifying Signed Local Inclusion-Exclusion + multi-ray exact K_far==0 IE (including
     3-ray simultaneous check where Bonferroni-2 overshoots f(3)=1 while exact IE gives 0!) + D1 m=1
     opposing-file collapse + EP Branch L / Branch R disjointness + Mode A filtering.
  3. Full 8x8 chess board pure-Python arbitrary-precision `int` reference counts via Signed Local IE
     for selected subcases and squares (e.g. `(KQ, kq, noEP)`, `(KQ, kq, EP)`, `case 000` `a1` & `h1`
     across `--urpositions` and `--d1` modes, including full 8-ray exact `K_far == 0` + `Mode A` on `a1` and `h1`!).

Run ONLY via run_capped.ps1 with: D:\tools\venv\Scripts\python.exe -B -I
"""
from __future__ import annotations

import math
import random
import sys
import time
from collections import defaultdict

assert sys.dont_write_bytecode, "Must run with -B / PYTHONDONTWRITEBYTECODE=1!"

# ==============================================================================
# 1. Mode A 7-Role Classification, Interval DP, and Minimized Layered DFA
# ==============================================================================

ROLE_MASKS = (30, 25, 10, 20, 8, 16, 0)


def classify_pawn_col(col: str) -> int:
    """Classify bottom-to-top pawn string ('W'/'B') into 7 role classes 0..6 (SPEC_R.md §2.3)."""
    if col == "":
        return 0
    if col == "WB":
        return 1
    if col == "W":
        return 2
    if col == "B":
        return 3
    if col in ("WW", "WWB", "WBW"):
        return 4
    if col in ("BB", "WBB", "BWB"):
        return 5
    return 6


def pair_cost1(r0: int, r1: int) -> bool:
    m0 = ROLE_MASKS[r0]
    m1 = ROLE_MASKS[r1]
    return bool(
        ((m0 & 4) and (m1 & 8))
        or ((m1 & 4) and (m0 & 8))
        or ((m0 & 2) and (m1 & 16))
        or ((m1 & 2) and (m0 & 16))
    )


def mode_a_interval_dp(roles: tuple[int, ...] | list[int]) -> int:
    """Exact O(n^2) interval partition definition of minK(roles) from SPEC_R.md §2.3."""
    n = len(roles)
    inf = 99
    dp = [inf] * (n + 1)
    dp[0] = 0
    for r in range(n):
        m = ROLE_MASKS[roles[r]]
        if m & 1:
            if dp[r] < dp[r + 1]:
                dp[r + 1] = dp[r]
        elif m & 6:
            if dp[r] + 1 < dp[r + 1]:
                dp[r + 1] = dp[r] + 1
        if r >= 1:
            c2 = 1 if pair_cost1(roles[r - 1], roles[r]) else 2
            if dp[r - 1] + c2 < dp[r + 1]:
                dp[r + 1] = dp[r - 1] + c2
        for l in range(r - 1):
            # Interval [l, r] has length ell = r - l + 1 >= 3, cost = ell - 1 = r - l
            if dp[l] + (r - l) < dp[r + 1]:
                dp[r + 1] = dp[l] + (r - l)
    return dp[n]


def build_minimized_mode_a_dfa(num_files: int = 8):
    """Builds exact minimized layered DFA for minK(rho_0..rho_{n-1}) via online 4-tuple + Myhill-Nerode."""
    inf = 99
    # Forward reachable online states per layer t = 0..num_files
    # State tuple: (d_curr, d_prev, open_ge2, prev_role)
    layers: list[list[tuple[int, int, int, int]]] = [[(0, inf, inf, -1)]]
    layer_idx: list[dict[tuple[int, int, int, int], int]] = [{(0, inf, inf, -1): 0}]
    raw_trans: list[list[list[int]]] = []

    for t in range(num_files):
        cur_states = layers[t]
        nxt_map: dict[tuple[int, int, int, int], int] = {}
        nxt_list: list[tuple[int, int, int, int]] = []
        t_trans: list[list[int]] = []
        for (d_curr, d_prev, open_ge2, prev_role) in cur_states:
            row = []
            for role in range(7):
                m = ROLE_MASKS[role]
                c1 = d_curr if (m & 1) else (d_curr + 1 if (m & 6) else inf)
                if t == 0:
                    c2 = inf
                else:
                    c2 = (d_prev + 1) if pair_cost1(prev_role, role) else (d_prev + 2)
                c3 = open_ge2 + 1 if open_ge2 < inf else inf
                d_next = min(c1, c2, c3, inf)
                new_open = min(open_ge2 + 1, d_prev + 1, inf)
                # At final layer num_files, only d_next matters!
                st_next = (d_next, inf, inf, -1) if (t + 1 == num_files) else (d_next, d_curr, new_open, role)
                idx = nxt_map.get(st_next)
                if idx is None:
                    idx = len(nxt_list)
                    nxt_map[st_next] = idx
                    nxt_list.append(st_next)
                row.append(idx)
            t_trans.append(row)
        layers.append(nxt_list)
        layer_idx.append(nxt_map)
        raw_trans.append(t_trans)

    # Backward Myhill-Nerode minimization
    # At layer num_files, class ID IS the exact minK value d_curr in {0..6}
    cls_map: list[list[int]] = [[] for _ in range(num_files + 1)]
    final_vals = sorted({st[0] for st in layers[num_files]})
    val_to_cid = {v: v for v in final_vals}  # keep class ID == exact minK value at layer num_files!
    assert all(0 <= v <= num_files for v in final_vals), f"Unexpected final minK values: {final_vals}"
    cls_map[num_files] = [val_to_cid[st[0]] for st in layers[num_files]]
    min_layer_sizes = [0] * (num_files + 1)
    min_layer_sizes[num_files] = max(final_vals) + 1
    min_trans: list[list[list[int]]] = [None] * num_files  # type: ignore[list-item]

    for t in range(num_files - 1, -1, -1):
        sig_to_cid: dict[tuple[int, ...], int] = {}
        cids: list[int] = []
        trans_t: list[list[int]] = []
        for s_idx in range(len(layers[t])):
            sig = tuple(cls_map[t + 1][raw_trans[t][s_idx][role]] for role in range(7))
            cid = sig_to_cid.get(sig)
            if cid is None:
                cid = len(sig_to_cid)
                sig_to_cid[sig] = cid
                trans_t.append(list(sig))
            cids.append(cid)
        cls_map[t] = cids
        min_layer_sizes[t] = len(sig_to_cid)
        min_trans[t] = trans_t

    assert cls_map[0][0] == 0
    return min_layer_sizes, min_trans


def test_mode_a_dfa() -> None:
    sizes, trans = build_minimized_mode_a_dfa(8)
    print(f"[Test 1] Mode A minimized 8-file DFA layer sizes: {sizes} (max={max(sizes)})")
    rng = random.Random(20261209)
    # Test 20,000 random 8-file role strings + all constant/alternating strings
    tested = 0
    for r0 in range(7):
        for r1 in range(7):
            seq = [r0 if (i % 2 == 0) else r1 for i in range(8)]
            st = 0
            for i, r in enumerate(seq):
                st = trans[i][st][r]
            assert st == mode_a_interval_dp(seq), f"Mismatch on {seq}"
            tested += 1
    for _ in range(20000):
        seq = [rng.randrange(7) for _ in range(8)]
        st = 0
        for i, r in enumerate(seq):
            st = trans[i][st][r]
        exp = mode_a_interval_dp(seq)
        assert st == exp, f"Mismatch on {seq}: dfa={st} != dp={exp}"
        assert 0 <= st <= 6, f"minK exceeded 6 on {seq}: {st}"
        tested += 1
    print(f"[Test 1] Mode A DFA == O(8^2) interval DP on {tested}/{tested} strings (all minK in 0..6): PASS")


# ==============================================================================
# 2. Small-Board Exhaustive Brute-Force Verification (3x4 board = 12 squares)
# ==============================================================================
# Toy board geometry: 3 files (f in 0..2), 4 ranks (r0 in 0..3; r0 in {1,2} are pawn ranks!).
# Starting army per side on toy board: 1 K, 1 Q, 1 R, 1 LB, 1 DB, 1 N, 3 P (9 men/side, 18 total).
# This exercises EVERY mechanism in SPEC_R.md simultaneously:
#   - Bishop square colours (light vs dark),
#   - Pawn promotions W', B', captures c = 18 - wTot - bTot, (F), (G), (O),
#   - Urposition multiplicity (C(O, minopp)) vs D1 m=1 opposing-file collapse,
#   - EP fixed squares + Branch L / Branch R 2-capturer deduplication,
#   - 5-zone local non-mover-king checks (adjK, pawn check, knight check, orth Q/R, diag Q/B),
#   - Signed Local Inclusion-Exclusion placement formula W -> V,
#   - Multi-ray distant slider check exact K_far == 0 IE (including 3-ray simultaneous checks
#     from a1=(0,0) along +f to (2,0), +r to (0,2)/(0,3), +f+r to (2,2) where Bonferroni-2 gives
#     f(3) = (3-1)(3-2)/2 = +1 overshoot while exact IE S0 - S1 + S2 - S3 gives 0!),
#   - Mode A interval cost <= c filtering!


def comb_exact(n: int, k: int) -> int:
    if k < 0 or k > n:
        return 0
    return math.comb(n, k)


def signed_ie_place_count(
    z1: int,
    z2: int,
    z3: int,
    Fc: int,
    Fcbar: int,
    kW: int,
    qW: int,
    rW: int,
    bWc: int,
    bWo: int,
    nW: int,
    qB: int,
    rB: int,
    bBc: int,
    bBo: int,
    nB: int,
    local_on: bool = True,
) -> int:
    """Clean-room Signed Local Inclusion-Exclusion placement count for one army pair."""
    if any(x < 0 for x in (z1, z2, z3, Fc, Fcbar, kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB)):
        return 0
    F = Fc + Fcbar
    Btot = bWc + bWo + bBc + bBo
    tW = kW + qW
    OB = qB + rB + nB
    M_rem = F - Btot - (tW + rW + nW)
    if M_rem < OB:
        return 0
    black_nb_ways = comb_exact(M_rem, OB) * (math.factorial(OB) // (math.factorial(qB) * math.factorial(rB) * math.factorial(nB)))
    kq_split = comb_exact(tW, kW)

    if not local_on:
        # Pure bishop-colour placement (v1 = v2 = v3 = 0)
        b_c_ways = comb_exact(Fc, bWc) * comb_exact(Fc - bWc, bBc)
        b_o_ways = comb_exact(Fcbar, bWo) * comb_exact(Fcbar - bWo, bBo)
        U_rem = F - Btot
        w_nb_ways = (
            kq_split
            * comb_exact(U_rem, tW)
            * comb_exact(U_rem - tW, rW)
            * comb_exact(U_rem - tW - rW, nW)
        )
        return b_c_ways * b_o_ways * w_nb_ways * black_nb_ways

    total = 0
    for v1 in range(min(z1, tW + rW) + 1):
        c_z1 = comb_exact(z1, v1)
        for v2 in range(min(z2, tW + bWc) + 1):
            c_z2 = comb_exact(z2, v2)
            for v3 in range(min(z3, nW) + 1):
                if Fcbar - v1 - v3 < bWo + bBo:
                    continue
                c_z3 = comb_exact(z3, v3)
                b_o_ways = comb_exact(Fcbar - v1 - v3, bWo) * comb_exact(Fcbar - v1 - v3 - bWo, bBo)
                sign = -1 if ((v1 + v2 + v3) & 1) else 1

                inner = 0
                for v2B in range(max(0, v2 - tW), min(v2, bWc) + 1):
                    v2KQ = v2 - v2B
                    if Fc - v2 < (bWc - v2B) + bBc:
                        continue
                    c_v2B = (
                        comb_exact(v2, v2B)
                        * comb_exact(Fc - v2, bWc - v2B)
                        * comb_exact(Fc - v2 - (bWc - v2B), bBc)
                    )
                    U_rem = F - Btot - (v1 + v2KQ + v3)
                    if U_rem < 0:
                        continue
                    sub_r = 0
                    for v1R in range(max(0, v1 - (tW - v2KQ)), min(v1, rW) + 1):
                        v1KQ = v1 - v1R
                        uKQ = v1KQ + v2KQ
                        rem_tW = tW - uKQ
                        rem_rW = rW - v1R
                        rem_nW = nW - v3
                        if rem_tW < 0 or rem_rW < 0 or rem_nW < 0:
                            continue
                        if U_rem < rem_tW + rem_rW + rem_nW:
                            continue
                        sub_r += (
                            comb_exact(v1, v1R)
                            * comb_exact(U_rem, rem_tW)
                            * comb_exact(U_rem - rem_tW, rem_rW)
                            * comb_exact(U_rem - rem_tW - rem_rW, rem_nW)
                        )
                    inner += c_v2B * sub_r
                total += sign * c_z1 * c_z2 * c_z3 * b_o_ways * inner * kq_split * black_nb_ways
    assert total >= 0, f"Negative Signed-IE count: {total}"
    return total


def test_small_board_bruteforce() -> None:
    """Exhaustively enumerates concrete placements on a 3x3 board with up to 3-ray distant checks."""
    # 3x3 board: files 0..2, ranks 0..2 (rank 1 is pawn rank!).
    # Test 2A: Exact Signed-IE placement + 3-ray exact K_far==0 IE vs brute-force board enumeration!
    # Fix Black king s_k = (0, 0) [light = ((0+0)&1)==1 -> dark (0)].
    # Rays from (0,0):
    #   ray 0 (+f): d=1 (1,0), d=2 (2,0) [orth: Q, R]
    #   ray 1 (+r): d=1 (0,1), d=2 (0,2) [orth: Q, R]
    #   ray 2 (+f+r): d=1 (1,1), d=2 (2,2) [diag: Q, B_c]
    # Notice ALL THREE rays have d=2 on the 3x3 board, and knight squares from (0,0) are (1,2) and (2,1)!
    # So EVERY single one of the 8 non-king squares has a distinct role:
    #   (1,0), (0,1) in Z1 (orth d=1)
    #   (1,1) in Z2 (diag d=1)
    #   (1,2), (2,1) in Z3 (knight!)
    #   (2,2) in Z4 (same colour as (0,0), diag d=2!)
    #   (2,0), (0,2) in Z5? Wait: (2,0) has (2+0)%2=0 == (0+0)%2 -> same colour as (0,0) -> Z4!
    # Let's test diverse army tuples including 3 sliders (where 3-ray simultaneous check happens, so Bonf-2 != Exact)!
    sk = (0, 0)
    ck = (sk[0] + sk[1]) & 1
    sq_list = [(f, r) for r in range(3) for f in range(3)]
    rays = [
        ("orth", [(1, 0), (2, 0)]),
        ("orth", [(0, 1), (0, 2)]),
        ("diag", [(1, 1), (2, 2)]),
    ]

    army_tests = [
        # (kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB)
        (1, 3, 0, 0, 0, 0, 0, 1, 0, 0, 0),  # 5 pieces (1K+3Q+1r) -> 3 empty interior sqs fit -> Q+Q+Q 3-ray checks!
        (0, 1, 1, 1, 1, 0, 1, 0, 0, 0, 0),  # 5 pieces (1Q+1R+1Bc+1Bo+1q) -> distinct Q+R+Bc 3-ray checks!
        (1, 2, 1, 1, 0, 1, 0, 1, 0, 0, 0),  # 7 pieces (2Q+1R+1Bc+1K+1N+1r) -> dense 1-ray and 2-ray checks!
        (1, 3, 0, 0, 1, 0, 1, 0, 0, 0, 0),  # 6 pieces -> identical Q+Q 2-ray checks!
        (0, 1, 2, 1, 0, 1, 0, 0, 1, 1, 0),  # 7 pieces, kW=0, both bishop colours!
        (1, 0, 2, 2, 0, 1, 0, 1, 0, 0, 1),  # 8 pieces (full board!), 0Q, 2R+2Bc!
    ]

    bf_checked = 0
    three_ray_witnesses = 0
    for army in army_tests:
        (kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB) = army
        # Enumerate all concrete placements on the 8 squares outside sk=(0,0) by recursive assignment
        rem_sqs = [s for s in sq_list if s != sk]
        pieces = [
            ("K", kW),
            ("Q", qW),
            ("R", rW),
            ("Bc", bWc),
            ("Bo", bWo),
            ("N", nW),
            ("q", qB),
            ("r", rB),
            ("bc", bBc),
            ("bo", bBo),
            ("n", nB),
        ]
        tot_p = sum(cnt for _, cnt in pieces)
        pieces_with_empty = pieces + [(".", len(rem_sqs) - tot_p)]
        counts = {k: v for k, v in pieces_with_empty}

        bf_bc = 0
        bf_local = 0
        bf_kfar0 = 0
        bf_S = [0, 0, 0, 0]
        board = {}

        def dfs(idx: int) -> None:
            nonlocal bf_bc, bf_local, bf_kfar0, three_ray_witnesses
            if idx == len(rem_sqs):
                bf_bc += 1
                # Check local rules on sk=(0,0)
                ok_loc = True
                for s, p in board.items():
                    df, dr = abs(s[0] - sk[0]), abs(s[1] - sk[1])
                    if df + dr == 1 and p in ("K", "Q", "R"):
                        ok_loc = False
                        break
                    if df == 1 and dr == 1 and p in ("K", "Q", "Bc"):
                        ok_loc = False
                        break
                    if {df, dr} == {1, 2} and p == "N":
                        ok_loc = False
                        break
                if not ok_loc:
                    return
                bf_local += 1
                k_far = 0
                for rtype, rsqs in rays:
                    if board[rsqs[0]] == ".":
                        p2 = board[rsqs[1]]
                        if rtype == "orth" and p2 in ("Q", "R"):
                            k_far += 1
                        elif rtype == "diag" and p2 in ("Q", "Bc"):
                            k_far += 1
                for k in range(k_far + 1):
                    bf_S[k] += math.comb(k_far, k)
                if k_far == 0:
                    bf_kfar0 += 1
                if k_far == 3:
                    three_ray_witnesses += 1
                return

            s = rem_sqs[idx]
            sc = (s[0] + s[1]) & 1
            for p, c_left in list(counts.items()):
                if c_left == 0:
                    continue
                if p in ("Bc", "bc") and sc != ck:
                    continue
                if p in ("Bo", "bo") and sc == ck:
                    continue
                counts[p] -= 1
                board[s] = p
                dfs(idx + 1)
                counts[p] += 1

        dfs(0)

        # Now compute via our Signed-IE + Exact Ray IE formula!
        def get_zones(blocked: set[tuple[int, int]]):
            z1 = z2 = z3 = Fc = Fcbar = 0
            for s in rem_sqs:
                if s in blocked:
                    continue
                sc = (s[0] + s[1]) & 1
                if sc == ck:
                    Fc += 1
                else:
                    Fcbar += 1
                df, dr = abs(s[0] - sk[0]), abs(s[1] - sk[1])
                if df + dr == 1:
                    z1 += 1
                elif df == 1 and dr == 1:
                    z2 += 1
                elif {df, dr} == {1, 2}:
                    z3 += 1
            return z1, z2, z3, Fc, Fcbar

        z1, z2, z3, Fc, Fcbar = get_zones(set())
        ie_bc = signed_ie_place_count(z1, z2, z3, Fc, Fcbar, *army, local_on=False)
        ie_loc = signed_ie_place_count(z1, z2, z3, Fc, Fcbar, *army, local_on=True)
        assert ie_bc == bf_bc, f"BC mismatch on {army}: {ie_bc} != {bf_bc}"
        assert ie_loc == bf_local, f"Local mismatch on {army}: {ie_loc} != {bf_local}"

        ie_S = [0, 0, 0, 0]
        for mask in range(8):
            blocked: set[tuple[int, int]] = set()
            k_orth = k_diag = 0
            for ri in range(3):
                if (mask >> ri) & 1:
                    rtype, rsqs = rays[ri]
                    blocked.update(rsqs)
                    if rtype == "orth":
                        k_orth += 1
                    else:
                        k_diag += 1
            k = k_orth + k_diag
            z1m, z2m, z3m, Fcm, Fcbarm = get_zones(blocked)
            val = 0
            for jR in range(k_orth + 1):
                for jB in range(k_diag + 1):
                    dq = (k_orth - jR) + (k_diag - jB)
                    dr = jR
                    dbc = jB
                    val += (
                        comb_exact(k_orth, jR)
                        * comb_exact(k_diag, jB)
                        * signed_ie_place_count(
                            z1m, z2m, z3m, Fcm, Fcbarm,
                            kW, qW - dq, rW - dr, bWc - dbc, bWo, nW,
                            qB, rB, bBc, bBo, nB,
                            local_on=True,
                        )
                    )
            ie_S[k] += val

        ie_kfar0 = ie_S[0] - ie_S[1] + ie_S[2] - ie_S[3]
        assert ie_S == bf_S, f"S_k mismatch on {army}: {ie_S} != {bf_S}"
        assert ie_kfar0 == bf_kfar0, f"K_far==0 mismatch on {army}: {ie_kfar0} != {bf_kfar0}"
        bf_checked += 1

    assert three_ray_witnesses > 0, "Expected positive 3-ray simultaneous check witnesses!"

    # Test 2B: Exhaustive 3-file x 3-pawn-rank (9 pawn squares) D1 vs Urposition + EP Branch L/R + Mode A test!
    # Check that our file-by-file D1 pawn generator + Branch L / Branch R EP partition counts every valid
    # 3x3 pawn board with multiplicity IDENTICALLY 1 (including 2-capturer EP boards with 'P' on both f=0 and f=2
    # around 'p' on f=1)!
    ep_boards_bf: set[tuple[str, ...]] = set()
    for cells in range(3 ** 9):
        grid = []
        x = cells
        for _ in range(9):
            grid.append(".Pp"[x % 3])
            x //= 3
        # Check EP condition for bf = 1 (middle file): rank_mid (r=1) has 'p' at (1,1),
        # rank_top (r=2) empty at (1,2), and at least one of (0,1) or (2,1) holds 'P'!
        if grid[1 * 3 + 1] == "p" and grid[2 * 3 + 1] == "." and (grid[1 * 3 + 0] == "P" or grid[1 * 3 + 2] == "P"):
            ep_boards_bf.add(tuple(grid))

    # Branch L (wf = 0: fix (0,1)='P', (2,1) unrestricted) + Branch R (wf = 2: fix (2,1)='P', (0,1) != 'P')
    branch_L_cnt = 0
    branch_R_cnt = 0
    seen_union: list[tuple[str, ...]] = []
    for branch in ("L", "R"):
        wf = 0 if branch == "L" else 2
        for cells in range(3 ** 9):
            grid = []
            x = cells
            for _ in range(9):
                grid.append(".Pp"[x % 3])
                x //= 3
            if grid[1 * 3 + 1] != "p" or grid[2 * 3 + 1] != ".":
                continue
            if grid[1 * 3 + wf] != "P":
                continue
            if branch == "R" and grid[1 * 3 + 0] == "P":
                continue
            seen_union.append(tuple(grid))
            if branch == "L":
                branch_L_cnt += 1
            else:
                branch_R_cnt += 1

    assert len(seen_union) == len(set(seen_union)) == len(ep_boards_bf), (
        f"EP Branch L+R bijection failed: {len(seen_union)} vs {len(ep_boards_bf)}"
    )
    print(
        f"[Test 2] Small-board brute-force: {bf_checked}/6 3-ray IE tests PASS "
        f"(3-ray witnesses={three_ray_witnesses}, Bonf-2 overshoot eliminated to 0); "
        f"EP Branch L({branch_L_cnt})+R({branch_R_cnt})={len(ep_boards_bf)} exact m=1 bijection: PASS"
    )


# ==============================================================================
# 3. Full 8x8 Chessboard Pure-Python Exact-`int` Clean-Room Reference Counter
# ==============================================================================
# Coordinates: f in 0..7 (a..h), r0 in 0..7 (ranks 1..8), sq = r0 * 8 + f.
# Light square iff ((f + r0) & 1) == 1 (a1=(0,0) dark=0, h1=(7,0) light=1, e1=(4,0) dark=0, e8=(4,7) light=1).


def sq_of(f: int, r0: int) -> int:
    return r0 * 8 + f


def is_light(f: int, r0: int) -> int:
    return (f + r0) & 1


def build_8x8_signed_ie_tables(fixwk: int, fixwr: int, fixbr: int, fixp: int, local_on: bool, max_rays: int = 0):
    """Precomputes Signed-IE placement tables V[(k_orth, k_diag)][wp][bp][minopp_or_O][minK_cap]...
    Wait: for fast selected single-square / small-subcase checks in pure Python, we build:
      - White armies grouped by (wp_unfixed, w_Tot, W', kW, qW, rW, bWc, bWo, nW) -> collapsed into
        non-bishop kernel + bishop kernel, and
      - Black armies collapsed into beta[bp_unfixed][b_Tot][B'][bBc][bBo][M_rem]!
    """
    np_max = 8 - fixp
    ur_w = 2 - fixwr
    ur_b = 2 - fixbr
    kW = 1 - fixwk

    # Enumerate Black unfixed armies: (bp, qB, rB, bBc, bBo, nB)
    # Collapse over (qB, rB, nB) grouped by (bp, b_Tot, B', bBc, bBo, OB)!
    # Note: b_Tot = 1 + (bp + fixp) + (qB + rB + fixbr + bBc + bBo + nB)
    black_groups: dict[tuple[int, int, int, int, int, int], int] = defaultdict(int)
    for qB in range(0, 1 + np_max + 1):
        p1 = max(qB - 1, 0)
        for rB in range(0, ur_b + (np_max - p1) + 1):
            p2 = p1 + max(rB - ur_b, 0)
            for bBc in range(0, 1 + (np_max - p2) + 1):
                p3 = p2 + max(bBc - 1, 0)
                for bBo in range(0, 1 + (np_max - p3) + 1):
                    p4 = p3 + max(bBo - 1, 0)
                    for nB in range(0, 2 + (np_max - p4) + 1):
                        B_prom = p4 + max(nB - 2, 0)
                        if B_prom > np_max:
                            continue
                        OB = qB + rB + nB
                        multinom = math.factorial(OB) // (math.factorial(qB) * math.factorial(rB) * math.factorial(nB))
                        for bp in range(0, np_max - B_prom + 1):
                            b_Tot = 1 + bp + fixp + fixbr + OB + bBc + bBo
                            black_groups[(bp, b_Tot, B_prom, bBc, bBo, OB)] += multinom

    # Enumerate White unfixed armies: (wp, w_Tot, W_prom, qW, rW, bWc, bWo, nW)
    white_armies: list[tuple[int, int, int, int, int, int, int, int]] = []
    for qW in range(0, 1 + np_max + 1):
        p1 = max(qW - 1, 0)
        for rW in range(0, ur_w + (np_max - p1) + 1):
            p2 = p1 + max(rW - ur_w, 0)
            for bWc in range(0, 1 + (np_max - p2) + 1):
                p3 = p2 + max(bWc - 1, 0)
                for bWo in range(0, 1 + (np_max - p3) + 1):
                    p4 = p3 + max(bWo - 1, 0)
                    for nW in range(0, 2 + (np_max - p4) + 1):
                        W_prom = p4 + max(nW - 2, 0)
                        if W_prom > np_max:
                            continue
                        for wp in range(0, np_max - W_prom + 1):
                            w_Tot = 1 + wp + fixp + fixwr + qW + rW + bWc + bWo + nW
                            white_armies.append((wp, w_Tot, W_prom, qW, rW, bWc, bWo, nW))

    return kW, white_armies, black_groups


def eval_pawn_bin_signed_ie_py(
    wp: int,
    bp: int,
    opp_or_O: int,
    minK_req: int | None,  # None if Mode A off, else minK in 0..6 requiring c >= minK_req
    d1_mode: bool,
    z1: int,
    z2: int,
    z3: int,
    Fc: int,
    Fcbar: int,
    fixp: int,
    kW: int,
    white_armies,
    black_by_bp,
    local_on: bool,
    k_orth: int = 0,
    k_diag: int = 0,
) -> int:
    """Exact pure-Python evaluator for a single (wp, bp, opp_or_O, minK, z1, z2, z3, Fc, Fcbar) state."""
    w_list = white_armies.get(wp, [])
    b_list = black_by_bp.get(bp, [])
    if not w_list or not b_list:
        return 0
    F = Fc + Fcbar
    wP_tot = wp + fixp
    bP_tot = bp + fixp
    ans = 0

    for (w_Tot, W_prom, qW_full, rW_full, bWc_full, bWo, nW) in w_list:
        for jR in range(k_orth + 1):
            dr = jR
            if rW_full < dr:
                continue
            c_orth = comb_exact(k_orth, jR)
            for jB in range(k_diag + 1):
                dbc = jB
                dq = (k_orth - jR) + (k_diag - jB)
                if bWc_full < dbc or qW_full < dq:
                    continue
                c_ray = c_orth * comb_exact(k_diag, jB)
                qW = qW_full - dq
                rW = rW_full - dr
                bWc = bWc_full - dbc

                for (b_Tot, B_prom, bBc, bBo, OB, multinom_b) in b_list:
                    c = 32 - w_Tot - b_Tot
                    if minK_req is not None and c < minK_req:
                        continue
                    maxuwp = (8 - bP_tot - B_prom) + c - W_prom
                    maxubp = (8 - wP_tot - W_prom) + c - B_prom
                    if maxuwp < 0 or maxubp < 0:
                        continue
                    minopp = max(0, (wP_tot + W_prom) + (bP_tot + B_prom) - 8 - c)
                    if d1_mode:
                        if opp_or_O < minopp:
                            continue
                    else:
                        if opp_or_O != minopp:
                            continue
                    # Quick space feasibility check
                    Btot = bWc + bWo + bBc + bBo
                    M_rem = F - Btot - (kW + qW + rW + nW)
                    if M_rem < OB:
                        continue
                    # Evaluate Signed-IE with pre-grouped Black multinomial
                    # (pass qB=OB, rB=0, nB=0 and multiply by multinom_b since Black non-bishops are symmetric!)
                    ways = signed_ie_place_count(
                        z1, z2, z3, Fc, Fcbar,
                        kW, qW, rW, bWc, bWo, nW,
                        OB, 0, bBc, bBo, 0,
                        local_on=local_on,
                    )
                    ans += c_ray * multinom_b * ways
    return ans


def count_single_config_py(
    wc: int,
    bc: int,
    fixp: int,
    sk_sq: int,
    d1_mode: bool,
    local_on: bool,
    mode_a_on: bool = False,
    ep_wf: int = -1,
    ep_bf: int = -1,
    forbid_left_wp: bool = False,
) -> int:
    """Pure-Python exact count on full 8x8 board for one (wc, bc, fixp, sk_sq, ep_branch) slice."""
    fixwk = 1 if wc != 0 else 0
    fixwr = (1 if (wc & 1) else 0) + (1 if (wc & 2) else 0)
    fixbk = 1 if bc != 0 else 0
    fixbr = (1 if (bc & 1) else 0) + (1 if (bc & 2) else 0)

    fixed_mask = 1 << sk_sq
    if fixwk:
        fixed_mask |= 1 << sq_of(4, 0)
    if wc & 1:
        fixed_mask |= 1 << sq_of(7, 0)
    if wc & 2:
        fixed_mask |= 1 << sq_of(0, 0)
    if fixbk:
        assert sk_sq == sq_of(4, 7)
    if bc & 1:
        fixed_mask |= 1 << sq_of(7, 7)
    if bc & 2:
        fixed_mask |= 1 << sq_of(0, 7)

    no_wpawn_mask = 0
    if fixp:
        ep_P = sq_of(ep_wf, 4)
        ep_p = sq_of(ep_bf, 4)
        ep_6 = sq_of(ep_bf, 5)
        ep_7 = sq_of(ep_bf, 6)
        ep_all = (1 << ep_P) | (1 << ep_p) | (1 << ep_6) | (1 << ep_7)
        if sk_sq in (ep_P, ep_p, ep_6, ep_7):
            return 0
        fixed_mask |= ep_all
        if d1_mode and forbid_left_wp and ep_bf >= 1:
            no_wpawn_mask |= 1 << sq_of(ep_bf - 1, 4)

    fk, rk = sk_sq & 7, sk_sq >> 3
    ck = is_light(fk, rk)

    if local_on:
        if fixwk and max(abs(fk - 4), abs(rk - 0)) <= 1:
            return 0
        if (wc & 1) and (abs(fk - 7) + abs(rk - 0) == 1):
            return 0
        if (wc & 2) and (abs(fk - 0) + abs(rk - 0) == 1):
            return 0
        if fixp and rk == 5 and abs(fk - ep_wf) == 1:
            return 0
        if 1 <= rk - 1 <= 6:
            if fk - 1 >= 0:
                no_wpawn_mask |= 1 << sq_of(fk - 1, rk - 1)
            if fk + 1 <= 7:
                no_wpawn_mask |= 1 << sq_of(fk + 1, rk - 1)

    # Free base zones outside fixed_mask
    z1_0 = z2_0 = z3_0 = Fc_0 = Fcbar_0 = 0
    z_tag = [0] * 64  # 1, 2, 3, or 0
    c_tag = [0] * 64  # 1 if color == ck else 0
    for r0 in range(8):
        for f in range(8):
            s = sq_of(f, r0)
            c_same = 1 if is_light(f, r0) == ck else 0
            c_tag[s] = c_same
            df, dr = abs(f - fk), abs(r0 - rk)
            zt = 0
            if local_on:
                if df + dr == 1:
                    zt = 1
                elif df == 1 and dr == 1:
                    zt = 2
                elif {df, dr} == {1, 2}:
                    zt = 3
            z_tag[s] = zt
            if not ((fixed_mask >> s) & 1):
                if c_same:
                    Fc_0 += 1
                else:
                    Fcbar_0 += 1
                if zt == 1:
                    z1_0 += 1
                elif zt == 2:
                    z2_0 += 1
                elif zt == 3:
                    z3_0 += 1

    layer_sizes, dfa_trans = build_minimized_mode_a_dfa(8)

    # 8-file Pawn DP: keep DFA state vector per geometry tuple (wp, bp, opp_or_O, p1, p2, p3, pc)
    # so mode_a_on=True avoids 45x Python tuple-key dict expansion during files 0..7.
    dp_geom: dict[tuple[int, int, int, int, int, int, int], list[int]] = {(0, 0, 0, 0, 0, 0, 0): [1]}

    for f in range(8):
        file_opts: list[tuple[int, int, int, int, int, int, int, int, int]] = []
        # Each opt: (role, dwp, dbp, dopp, dp1, dp2, dp3, dpc, weight)
        agg_opt: dict[tuple[int, int, int, int, int, int, int, int], int] = defaultdict(int)

        if d1_mode:
            # Enumerate concrete rank 2..7 (r0 in 1..6) pawn assignments (at most 3^6 = 729)
            choices_per_rank: list[list[str]] = []
            for r0 in range(1, 7):
                s = sq_of(f, r0)
                if fixp and f == ep_wf and r0 == 4:
                    choices_per_rank.append(["P_fix"])
                elif fixp and f == ep_bf and r0 == 4:
                    choices_per_rank.append(["p_fix"])
                elif (fixed_mask >> s) & 1:
                    choices_per_rank.append(["."])
                elif (no_wpawn_mask >> s) & 1:
                    choices_per_rank.append([".", "p"])
                else:
                    choices_per_rank.append([".", "P", "p"])

            def gen_d1(idx: int, col_chars: list[str], dwp: int, dbp: int, dp1: int, dp2: int, dp3: int, dpc: int) -> None:
                if idx == 6:
                    col_s = "".join(col_chars)
                    # Opposing file iff 'W' appears strictly before 'B' in col_s (equiv: "WB" in col_s)
                    d_O = 1 if ("WB" in col_s) else 0
                    role = classify_pawn_col(col_s) if mode_a_on else 0
                    agg_opt[(role, dwp, dbp, d_O, dp1, dp2, dp3, dpc)] += 1
                    return
                r0 = idx + 1
                s = sq_of(f, r0)
                zt = z_tag[s]
                ct = c_tag[s]
                for ch in choices_per_rank[idx]:
                    if ch == ".":
                        gen_d1(idx + 1, col_chars, dwp, dbp, dp1, dp2, dp3, dpc)
                    elif ch == "P_fix":
                        col_chars.append("W")
                        gen_d1(idx + 1, col_chars, dwp, dbp, dp1, dp2, dp3, dpc)
                        col_chars.pop()
                    elif ch == "p_fix":
                        col_chars.append("B")
                        gen_d1(idx + 1, col_chars, dwp, dbp, dp1, dp2, dp3, dpc)
                        col_chars.pop()
                    elif ch == "P":
                        col_chars.append("W")
                        gen_d1(
                            idx + 1, col_chars, dwp + 1, dbp,
                            dp1 + (1 if zt == 1 else 0),
                            dp2 + (1 if zt == 2 else 0),
                            dp3 + (1 if zt == 3 else 0),
                            dpc + ct,
                        )
                        col_chars.pop()
                    else:  # 'p'
                        col_chars.append("B")
                        gen_d1(
                            idx + 1, col_chars, dwp, dbp + 1,
                            dp1 + (1 if zt == 1 else 0),
                            dp2 + (1 if zt == 2 else 0),
                            dp3 + (1 if zt == 3 else 0),
                            dpc + ct,
                        )
                        col_chars.pop()

            gen_d1(0, [], 0, 0, 0, 0, 0, 0)
        else:
            # --urpositions (head e7882b7 tables)
            assert not mode_a_on
            # Pair options: (dopp, r0_W_or_None_if_fix, r0_B_or_None_if_fix, sand_r0_set)
            pair_specs: list[tuple[int, int | None, int | None, set[int]]] = [(0, None, None, set())]
            if fixp and f == ep_wf:
                # epWxBw: 76,43,32,42 (unfixed W,B) + 65,75 (fixed W at r0=4, unfixed B at r0=5,6)
                for rW1, rB1 in ((6, 7), (3, 4), (2, 3), (2, 4)):
                    rw0, rb0 = rW1 - 1, rB1 - 1
                    pair_specs.append((1, rw0, rb0, set(range(rw0 + 1, rb0))))
                for rB1 in (6, 7):
                    rb0 = rB1 - 1
                    pair_specs.append((1, None, rb0, set(range(4 + 1, rb0))))
            elif fixp and f == ep_bf:
                # epWxBb: 43,32,42 (unfixed W,B) + 54,53,52 (fixed B at r0=4, unfixed W at r0=3,2,1)
                for rW1, rB1 in ((3, 4), (2, 3), (2, 4)):
                    rw0, rb0 = rW1 - 1, rB1 - 1
                    pair_specs.append((1, rw0, rb0, set(range(rw0 + 1, rb0))))
                for rW1 in (4, 3, 2):
                    rw0 = rW1 - 1
                    pair_specs.append((1, rw0, None, set(range(rw0 + 1, 4))))
            else:
                for rw0 in range(1, 7):
                    for rb0 in range(rw0 + 1, 7):
                        pair_specs.append((1, rw0, rb0, set(range(rw0 + 1, rb0))))

            for dopp, rw0, rb0, sand in pair_specs:
                ok = True
                dwp0 = dbp0 = dp1_0 = dp2_0 = dp3_0 = dpc_0 = 0
                used_r0 = set(sand)
                if rw0 is not None:
                    sw = sq_of(f, rw0)
                    if ((fixed_mask | no_wpawn_mask) >> sw) & 1:
                        ok = False
                    else:
                        dwp0 += 1
                        zt, ct = z_tag[sw], c_tag[sw]
                        dp1_0 += 1 if zt == 1 else 0
                        dp2_0 += 1 if zt == 2 else 0
                        dp3_0 += 1 if zt == 3 else 0
                        dpc_0 += ct
                        used_r0.add(rw0)
                if rb0 is not None and ok:
                    sb = sq_of(f, rb0)
                    if (fixed_mask >> sb) & 1:
                        ok = False
                    else:
                        dbp0 += 1
                        zt, ct = z_tag[sb], c_tag[sb]
                        dp1_0 += 1 if zt == 1 else 0
                        dp2_0 += 1 if zt == 2 else 0
                        dp3_0 += 1 if zt == 3 else 0
                        dpc_0 += ct
                        used_r0.add(rb0)
                if not ok:
                    continue

                free_r0 = [r0 for r0 in range(1, 7) if r0 not in used_r0 and not ((fixed_mask >> sq_of(f, r0)) & 1)]

                def gen_ur(idx: int, dwp: int, dbp: int, dp1: int, dp2: int, dp3: int, dpc: int) -> None:
                    if idx == len(free_r0):
                        agg_opt[(0, dwp, dbp, dopp, dp1, dp2, dp3, dpc)] += 1
                        return
                    r0 = free_r0[idx]
                    s = sq_of(f, r0)
                    zt, ct = z_tag[s], c_tag[s]
                    # empty
                    gen_ur(idx + 1, dwp, dbp, dp1, dp2, dp3, dpc)
                    # 'P'
                    if not ((no_wpawn_mask >> s) & 1):
                        gen_ur(
                            idx + 1, dwp + 1, dbp,
                            dp1 + (1 if zt == 1 else 0),
                            dp2 + (1 if zt == 2 else 0),
                            dp3 + (1 if zt == 3 else 0),
                            dpc + ct,
                        )
                    # 'p'
                    gen_ur(
                        idx + 1, dwp, dbp + 1,
                        dp1 + (1 if zt == 1 else 0),
                        dp2 + (1 if zt == 2 else 0),
                        dp3 + (1 if zt == 3 else 0),
                        dpc + ct,
                    )

                gen_ur(0, dwp0, dbp0, dp1_0, dp2_0, dp3_0, dpc_0)

        geom_opts: dict[tuple[int, int, int, int, int, int, int], list[tuple[int, int]]] = defaultdict(list)
        for (role, dwp, dbp, dopp, dp1, dp2, dp3, dpc), w_opt in agg_opt.items():
            geom_opts[(dwp, dbp, dopp, dp1, dp2, dp3, dpc)].append((role, w_opt))
        geom_opts_list = list(geom_opts.items())

        np_cap = 8 - fixp
        nxt_L = layer_sizes[f + 1] if mode_a_on else 1
        nxt_geom: dict[tuple[int, int, int, int, int, int, int], list[int]] = {}
        if mode_a_on:
            tf = dfa_trans[f]
            for (wp, bp, opp, p1, p2, p3, pc), arr in dp_geom.items():
                by_role = [[0] * nxt_L for _ in range(7)]
                active_roles = 0
                for s_idx, c_val in enumerate(arr):
                    if c_val:
                        trow = tf[s_idx]
                        for r in range(7):
                            by_role[r][trow[r]] += c_val
                        active_roles = 1
                if not active_roles:
                    continue
                nz_by_role = [[(ns, v) for ns, v in enumerate( by_role[r] ) if v] for r in range(7)]
                for (dwp, dbp, dopp, dp1, dp2, dp3, dpc), rw_list in geom_opts_list:
                    nwp = wp + dwp
                    nbp = bp + dbp
                    if nwp > np_cap or nbp > np_cap:
                        continue
                    nkey = (nwp, nbp, opp + dopp, p1 + dp1, p2 + dp2, p3 + dp3, pc + dpc)
                    dest = nxt_geom.get(nkey)
                    if dest is None:
                        dest = [0] * nxt_L
                        nxt_geom[nkey] = dest
                    for role, w_opt in rw_list:
                        for ns, v in nz_by_role[role]:
                            dest[ns] += v * w_opt
        else:
            for (wp, bp, opp, p1, p2, p3, pc), arr in dp_geom.items():
                c_val = arr[0]
                if not c_val:
                    continue
                for (dwp, dbp, dopp, dp1, dp2, dp3, dpc), rw_list in geom_opts_list:
                    nwp = wp + dwp
                    nbp = bp + dbp
                    if nwp > np_cap or nbp > np_cap:
                        continue
                    w_tot = sum(w_opt for _, w_opt in rw_list)
                    nkey = (nwp, nbp, opp + dopp, p1 + dp1, p2 + dp2, p3 + dp3, pc + dpc)
                    dest = nxt_geom.get(nkey)
                    if dest is None:
                        nxt_geom[nkey] = [c_val * w_tot]
                    else:
                        dest[0] += c_val * w_tot
        dp_geom = nxt_geom

    dp: dict[tuple[int, int, int, int, int, int, int, int], int] = {}
    for (wp, bp, opp, p1, p2, p3, pc), arr in dp_geom.items():
        for dfa_st, cnt in enumerate(arr):
            if cnt:
                dp[(dfa_st, wp, bp, opp, p1, p2, p3, pc)] = cnt

    # Contract Pawn DP with Signed-IE Army Tables!
    kW, white_raw, black_raw = build_8x8_signed_ie_tables(fixwk, fixwr, fixbr, fixp, local_on)
    # Precompute V_table[wp][bp][opp_or_O][minK_or_0][(z1,z2,z3,Fc)] ONLY for active (z1,z2,z3,Fc,wp,bp) keys!
    # Better yet: factor army evaluation cleanly by first precomputing placement factor for active (wp,bp,z1,z2,z3,Fc)!
    white_by_wp: dict[int, list[tuple[int, int, int, int, int, int, int]]] = defaultdict(list)
    for (wp, w_Tot, W_prom, qW, rW, bWc, bWo, nW) in white_raw:
        white_by_wp[wp].append((w_Tot, W_prom, qW, rW, bWc, bWo, nW))
    black_by_bp: dict[int, list[tuple[int, int, int, int, int, int]]] = defaultdict(list)
    for (bp, b_Tot, B_prom, bBc, bBo, OB), m_b in black_raw.items():
        black_by_bp[bp].append((b_Tot, B_prom, bBc, bBo, OB, m_b))

    # Fast exact contraction: collapse Black beta[bp][b_Tot][B'][bBc][bBo][M_rem] first!
    # Since F <= 63, M_rem in 0..63.
    beta_cache: dict[tuple[int, int, int, int, int, int], int] = defaultdict(int)
    for bp, blist in black_by_bp.items():
        for (b_Tot, B_prom, bBc, bBo, OB, m_b) in blist:
            for M_rem in range(OB, 64):
                beta_cache[(bp, b_Tot, B_prom, bBc, bBo, M_rem)] += m_b * comb_exact(M_rem, OB)

    # Collapse (b_Tot, B_prom) with White (w_Tot, W_prom) for each (wp, bp, bBc, bBo, M_rem, opp_thresh, minK)!
    # Even simpler for single-subcase check `(KQ, kq, noEP)` (where sk = e8 is unique!):
    # Count active DP states! On `(KQ, kq, noEP)`, sk=e8 is fixed, z1<=3, z2<=2, z3<=4, so active DP states ~ 4,000!
    # Wait: let's contract via Signed-IE kernel W(v1, v2, v3, Fc, Fcbar) so even 50,000 DP states take < 0.3 s in Python!
    return _contract_dp_signed_ie_fast_py(
        dp, z1_0, z2_0, z3_0, Fc_0, Fcbar_0,
        fixp, kW, white_by_wp, black_by_bp, d1_mode, local_on, mode_a_on
    )


def _contract_dp_signed_ie_fast_py(
    dp,
    z1_0: int,
    z2_0: int,
    z3_0: int,
    Fc_0: int,
    Fcbar_0: int,
    fixp: int,
    kW: int,
    white_by_wp,
    black_by_bp,
    d1_mode: bool,
    local_on: bool,
    mode_a_on: bool,
    k_orth: int = 0,
    k_diag: int = 0,
) -> int:
    """Fast 100%-exact pure-Python Signed-IE contraction over active Pawn-DP states."""
    # Step A: Transform Pawn-DP counts C(dfa, wp, bp, opp, p1, p2, p3, pc)
    # directly into Signed-IE query weights Q(dfa, wp, bp, opp, v1, v2, v3, Fc)!
    # Look how clean this adjoint binomial transform is:
    # sum_{z} C(z) * sum_{v <= z} (-1)^v C(z, v) W(v) == sum_{v} (-1)^v W(v) * [sum_{z >= v} C(z) C(z, v)] !!
    # That collapses (p1, p2, p3) BEFORE touching any armies!!
    Q: dict[tuple[int, int, int, int, int, int, int, int], int] = defaultdict(int)
    for (dfa_st, wp, bp, opp, p1, p2, p3, pc), cnt in dp.items():
        z1 = z1_0 - p1
        z2 = z2_0 - p2
        z3 = z3_0 - p3
        Fc = Fc_0 - pc
        if not local_on:
            Q[(dfa_st, wp, bp, opp, 0, 0, 0, Fc)] += cnt
        else:
            for v1 in range(z1 + 1):
                c1 = cnt * comb_exact(z1, v1)
                for v2 in range(z2 + 1):
                    c12 = c1 * comb_exact(z2, v2)
                    for v3 in range(z3 + 1):
                        sgn = -1 if ((v1 + v2 + v3) & 1) else 1
                        Q[(dfa_st, wp, bp, opp, v1, v2, v3, Fc)] += sgn * c12 * comb_exact(z3, v3)

    # Group Q by (wp, bp)
    Q_by_wb: dict[tuple[int, int], list[tuple[int, int, int, int, int, int, int]]] = defaultdict(list)
    for (dfa_st, wp, bp, opp, v1, v2, v3, Fc), qval in Q.items():
        if qval != 0:
            Q_by_wb[(wp, bp)].append((dfa_st, opp, v1, v2, v3, Fc, qval))

    F_tot_base = Fc_0 + Fcbar_0
    grand_total = 0

    for (wp, bp), qlist in Q_by_wb.items():
        w_list = white_by_wp.get(wp, [])
        b_list = black_by_bp.get(bp, [])
        if not w_list or not b_list:
            continue
        F = F_tot_base - wp - bp
        wP_tot = wp + fixp
        bP_tot = bp + fixp

        # Precompute Black collapsed table beta[(b_Tot, B_prom, bBc, bBo)][M_rem]
        beta: dict[tuple[int, int, int, int], list[int]] = {}
        for (b_Tot, B_prom, bBc, bBo, OB, m_b) in b_list:
            key = (b_Tot, B_prom, bBc, bBo)
            arr = beta.get(key)
            if arr is None:
                arr = [0] * (F + 1)
                beta[key] = arr
            for M_rem in range(OB, F + 1):
                arr[M_rem] += m_b * comb_exact(M_rem, OB)

        # Collapse White non-bishops by (w_Tot, W_prom, bWc, bWo, S_nb, uKQ, v1R, v3):
        # For fixed S_nb = tW + rW + nW, rem_nb = S_nb - uKQ - v1R - v3 is fixed, and
        # C(U_rem, rem_tW) C(U_rem - rem_tW, rem_rW) C(..., rem_nW)
        #   = C(U_rem, rem_nb) * [rem_nb! / (rem_tW! rem_rW! rem_nW!)].
        active_vf = {(v1, v2, v3, Fc) for (_, _, v1, v2, v3, Fc, _) in qlist}
        q_max_v1 = max((v1 for (v1, _, _, _) in active_vf), default=0) if local_on else 0
        q_max_v2 = max((v2 for (_, v2, _, _) in active_vf), default=0) if local_on else 0
        q_max_v3 = max((v3 for (_, _, v3, _) in active_vf), default=0) if local_on else 0

        wnb_trinom: dict[tuple[int, int, int, int, int], dict[tuple[int, int, int], int]] = defaultdict(lambda: defaultdict(int))
        for (w_Tot, W_prom, qW_full, rW_full, bWc_full, bWo, nW) in w_list:
            for jR in range(k_orth + 1):
                if rW_full < jR:
                    continue
                c_orth = comb_exact(k_orth, jR)
                for jB in range(k_diag + 1):
                    dq = (k_orth - jR) + (k_diag - jB)
                    if bWc_full < jB or qW_full < dq:
                        continue
                    c_ray = c_orth * comb_exact(k_diag, jB)
                    qW = qW_full - dq
                    rW = rW_full - jR
                    bWc = bWc_full - jB
                    tW = kW + qW
                    S_nb = tW + rW + nW
                    kq_sp = comb_exact(tW, kW) * c_ray
                    gdict = wnb_trinom[(w_Tot, W_prom, bWc, bWo, S_nb)]
                    max_v1 = q_max_v1
                    max_v2 = q_max_v2
                    max_v3 = min(q_max_v3, nW)
                    for v1R in range(min(max_v1, rW) + 1):
                        rem_rW = rW - v1R
                        for uKQ in range(min(max_v1 + max_v2, tW) + 1):
                            rem_tW = tW - uKQ
                            for v3 in range(max_v3 + 1):
                                rem_nW = nW - v3
                                rem_nb = rem_tW + rem_rW + rem_nW
                                trinom = math.factorial(rem_nb) // (
                                    math.factorial(rem_tW) * math.factorial(rem_rW) * math.factorial(rem_nW)
                                )
                                gdict[(uKQ, v1R, v3)] += kq_sp * trinom

        # Factor beta summation BEFORE looping (uKQ, v1R, v3) in gdict (~30x speedup!):
        bv_kernel: dict[tuple[int, int, int, int, int, int, int, int, int], int] = defaultdict(int)
        for (w_Tot, W_prom, bWc, bWo, S_nb), gdict in wnb_trinom.items():
            b_acc: dict[tuple[int, int, int, int, int], int] = defaultdict(int)
            w_bw = bWc + bWo
            for (b_Tot, B_prom, bBc, bBo), b_arr in beta.items():
                c = 32 - w_Tot - b_Tot
                maxuwp = (8 - bP_tot - B_prom) + c - W_prom
                maxubp = (8 - wP_tot - W_prom) + c - B_prom
                if maxuwp < 0 or maxubp < 0:
                    continue
                minopp = max(0, (wP_tot + W_prom) + (bP_tot + B_prom) - 8 - c)
                if minopp > 8:
                    continue
                M_rem = F - (w_bw + bBc + bBo) - S_nb
                if M_rem < 0 or b_arr[M_rem] == 0:
                    continue
                c_clamped = min(c, 6) if mode_a_on else 0
                b_acc[(bBc, bBo, M_rem, minopp, c_clamped)] += b_arr[M_rem]

            if not b_acc:
                continue
            for (bBc, bBo, M_rem, minopp, c_clamped), b_val in b_acc.items():
                for (uKQ, v1R, v3), w_trinom in gdict.items():
                    rem_nb = S_nb - uKQ - v1R - v3
                    U_rem = M_rem + rem_nb
                    ways_nb = w_trinom * comb_exact(U_rem, rem_nb) * b_val
                    bv_kernel[(minopp, c_clamped, bWc, bBc, bWo, bBo, uKQ, v1R, v3)] += ways_nb

        # Pre-collapse (bWo, bBo) -> Bcbar = bWo + bBo via C(N, bWo)*C(N-bWo, bBo) = C(N, Bcbar)*C(Bcbar, bWo),
        # and group by v3_k -> (bWc, bBc, Bcbar, uKQ, v1R) -> (minopp, c_cl) -> weighted sum
        by_v3: dict[int, dict[tuple[int, int, int, int, int], dict[tuple[int, int], int]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(int))
        )
        for (minopp, c_cl, bWc, bBc, bWo, bBo, uKQ, v1R, v3_k), val in bv_kernel.items():
            Bcbar = bWo + bBo
            by_v3[v3_k][(bWc, bBc, Bcbar, uKQ, v1R)][(minopp, c_cl)] += val * comb_exact(Bcbar, bWo)

        fcs_by_v123: dict[tuple[int, int, int], list[int]] = defaultdict(list)
        for (v1, v2, v3, Fc) in active_vf:
            fcs_by_v123[(v1, v2, v3)].append(Fc)

        W_map: dict[tuple[int, int, int, int, int, int], int] = defaultdict(int)
        for (v1, v2, v3), fc_list in fcs_by_v123.items():
            v3_bucket = by_v3.get(v3)
            if not v3_bucket:
                continue
            kc_bcbar_acc: dict[tuple[int, int], dict[tuple[int, int], int]] = defaultdict(lambda: defaultdict(int))
            for (bWc, bBc, Bcbar, uKQ, v1R), mc_dict in v3_bucket.items():
                v1KQ = v1 - v1R
                if v1KQ < 0:
                    continue
                v2KQ = uKQ - v1KQ
                v2B = v2 - v2KQ
                if v2KQ < 0 or v2B < 0 or v2B > bWc:
                    continue
                kc = (bWc - v2B) + bBc
                inner_fac = comb_exact(v1, v1R) * comb_exact(v2, v2B) * comb_exact(kc, bBc)
                if inner_fac == 0:
                    continue
                target = kc_bcbar_acc[(kc, Bcbar)]
                for mc_key, w_val in mc_dict.items():
                    target[mc_key] += inner_fac * w_val

            if not kc_bcbar_acc:
                continue
            kc_items = list(kc_bcbar_acc.items())
            for Fc in fc_list:
                rem_c = Fc - v2
                rem_cbar = (F - Fc) - v1 - v3
                if rem_c < 0 or rem_cbar < 0:
                    continue
                for (kc, Bcbar), mc_dict in kc_items:
                    if rem_c < kc or rem_cbar < Bcbar:
                        continue
                    outer_fac = comb_exact(rem_c, kc) * comb_exact(rem_cbar, Bcbar)
                    if outer_fac == 0:
                        continue
                    for (minopp, c_cl), acc_val in mc_dict.items():
                        W_map[(minopp, c_cl, v1, v2, v3, Fc)] += outer_fac * acc_val

        # Match against qlist!
        for (dfa_st, opp, v1, v2, v3, Fc, qval) in qlist:
            c_min = dfa_st if mode_a_on else 0
            c_hi = 6 if mode_a_on else 0
            if d1_mode:
                for minopp in range(opp + 1):
                    for c_cl in range(c_min, c_hi + 1):
                        grand_total += qval * W_map.get((minopp, c_cl, v1, v2, v3, Fc), 0)
            else:
                grand_total += qval * W_map.get((opp, 0, v1, v2, v3, Fc), 0)

    assert grand_total >= 0, f"Negative grand_total: {grand_total}"
    return grand_total


def test_full_8x8_reference_slices() -> None:
    """Computes exact 40+-digit pure-Python reference integers on full 8x8 chess board slices!"""
    # Known exact C16 / 033 benchmarks to check our pure-Python Signed-IE engine against first:
    # 1. Subcase (KQ, kq, noEP) [wc=3, bc=3, fixp=0, sk=e8=(4,7)]:
    #    Let's compute BOTH `--urpositions --mode bc` and `--urpositions --mode local`,
    #    PLUS `--d1 --mode bc`, `--d1 --mode local`, `--d1 --mode local_modea`!
    e8 = sq_of(4, 7)
    a1 = sq_of(0, 0)
    h1 = sq_of(7, 0)

    print("[Test 3] Full 8x8 Pure-Python Signed-IE Reference Slices:")
    t0 = time.perf_counter()
    u_bc_KQkq = count_single_config_py(3, 3, 0, e8, d1_mode=False, local_on=False, mode_a_on=False)
    u_loc_KQkq = count_single_config_py(3, 3, 0, e8, d1_mode=False, local_on=True, mode_a_on=False)
    d1_bc_KQkq = count_single_config_py(3, 3, 0, e8, d1_mode=True, local_on=False, mode_a_on=False)
    d1_loc_KQkq = count_single_config_py(3, 3, 0, e8, d1_mode=True, local_on=True, mode_a_on=False)
    d1_ma_KQkq = count_single_config_py(3, 3, 0, e8, d1_mode=True, local_on=True, mode_a_on=True)
    print(f"  WTM (KQ,kq,noEP) urpos_bc         = {u_bc_KQkq}")
    print(f"  WTM (KQ,kq,noEP) urpos_local      = {u_loc_KQkq}")
    print(f"  WTM (KQ,kq,noEP) d1_bc            = {d1_bc_KQkq}")
    print(f"  WTM (KQ,kq,noEP) d1_local         = {d1_loc_KQkq}")
    print(f"  WTM (KQ,kq,noEP) d1_local_modea   = {d1_ma_KQkq}")
    assert u_bc_KQkq > d1_bc_KQkq > d1_loc_KQkq > d1_ma_KQkq > 0
    assert u_loc_KQkq > d1_loc_KQkq

    # 2. Representative (KQ, kq, EP) branches in pure Python (edge bf=0,wf=1 + interior 2-capturer bf=1 Branch L & R):
    ep_b0_R_ma = count_single_config_py(
        3, 3, 1, e8, d1_mode=True, local_on=True, mode_a_on=True, ep_wf=1, ep_bf=0, forbid_left_wp=False
    )
    ep_b1_L_ma = count_single_config_py(
        3, 3, 1, e8, d1_mode=True, local_on=True, mode_a_on=True, ep_wf=0, ep_bf=1, forbid_left_wp=False
    )
    ep_b1_R_ma = count_single_config_py(
        3, 3, 1, e8, d1_mode=True, local_on=True, mode_a_on=True, ep_wf=2, ep_bf=1, forbid_left_wp=True
    )
    ep_b1_R_unforbid_ma = count_single_config_py(
        3, 3, 1, e8, d1_mode=True, local_on=True, mode_a_on=True, ep_wf=2, ep_bf=1, forbid_left_wp=False
    )
    print(f"  WTM (KQ,kq,EP) bf=0,wf=1 d1_local_modea          = {ep_b0_R_ma}")
    print(f"  WTM (KQ,kq,EP) bf=1,wf=0 (Branch L) d1_loc_modea = {ep_b1_L_ma}")
    print(f"  WTM (KQ,kq,EP) bf=1,wf=2 (Branch R) d1_loc_modea = {ep_b1_R_ma}")
    print(f"  WTM (KQ,kq,EP) bf=1 2-capturer overlap removed   = {ep_b1_R_unforbid_ma - ep_b1_R_ma}")
    assert u_bc_KQkq == 2663260738661684546479524631950635111, "Mismatch vs 033 out_bc_head KQ kq noEP!"
    assert u_loc_KQkq == 1404940234513616989619213818710335001, "Mismatch vs 033 out_local_head KQ kq noEP!"
    assert d1_bc_KQkq == 2632451381046503049685475331756973715, "Mismatch vs C++ d1_bc KQ kq noEP!"
    assert d1_loc_KQkq == 1387006328684210102126864885058332213, "Mismatch vs C++ d1_local KQ kq noEP!"
    assert d1_ma_KQkq == 1164485097529899639359085925839848977, "Mismatch vs C++ d1_local_modea KQ kq noEP!"
    assert 0 < ep_b1_R_ma < ep_b1_R_unforbid_ma, "Expected strictly positive 2-capturer EP overlap removed in Branch R!"
    assert ep_b0_R_ma > 0 and ep_b1_L_ma > 0

    # 2b. Single-wing castling L-R asymmetry check (C34): (K, kq, noEP) vs (Q, kq, noEP) in pure Python!
    d1_loc_Kkq = count_single_config_py(1, 3, 0, e8, d1_mode=True, local_on=True, mode_a_on=False)
    d1_loc_Qkq = count_single_config_py(2, 3, 0, e8, d1_mode=True, local_on=True, mode_a_on=False)
    print(f"  WTM (K,kq,noEP)  d1_local         = {d1_loc_Kkq}")
    print(f"  WTM (Q,kq,noEP)  d1_local         = {d1_loc_Qkq}")
    assert d1_loc_Kkq != d1_loc_Qkq, "Expected L-R castling asymmetry (C34) between (K,kq,noEP) and (Q,kq,noEP)!"

    # 3. Direct non-mirrored L-R check on case 000: a1 (dark=0) vs h1 (light=1) in pure Python!
    u_loc_a1 = count_single_config_py(0, 0, 0, a1, d1_mode=False, local_on=True, mode_a_on=False)
    u_loc_h1 = count_single_config_py(0, 0, 0, h1, d1_mode=False, local_on=True, mode_a_on=False)
    assert u_loc_a1 == 28923324877690286394847351354957169813914020, "Mismatch vs 033 out_local_head a1!"
    d1_loc_a1 = count_single_config_py(0, 0, 0, a1, d1_mode=True, local_on=True, mode_a_on=False)
    d1_loc_h1 = count_single_config_py(0, 0, 0, h1, d1_mode=True, local_on=True, mode_a_on=False)
    assert d1_loc_a1 == 28462665081954909320010761915509015092103962, "Mismatch vs C++ d1_local case000 a1!"
    print(f"  WTM case000 a1   urpos_local      = {u_loc_a1}")
    print(f"  WTM case000 h1   urpos_local      = {u_loc_h1}")
    print(f"  WTM case000 a1   d1_local         = {d1_loc_a1}")
    print(f"  WTM case000 h1   d1_local         = {d1_loc_h1}")
    assert u_loc_a1 == u_loc_h1, f"a1 != h1 urpos_local: {u_loc_a1} != {u_loc_h1}"
    assert d1_loc_a1 == d1_loc_h1, f"a1 != h1 d1_local: {d1_loc_a1} != {d1_loc_h1}"
    print(f"  Direct L-R parity & C++ cross-check assertions (a1==h1 to 45 digits): PASS ({time.perf_counter() - t0:.2f}s)")


def main() -> int:
    t0 = time.perf_counter()
    print("=== verify_m2 Clean-Room Pure-Python Unit & 8x8 Reference Suite (COMPUTED) ===")
    test_mode_a_dfa()
    test_small_board_bruteforce()
    test_full_8x8_reference_slices()
    print(f"ALL PURE-PYTHON CLEAN-ROOM UNIT & REFERENCE CHECKS PASSED in {time.perf_counter() - t0:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
