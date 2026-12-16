"""V-P Clean-Room Test 2 (Verification Item 4):
Exhaustive 2D toy-board brute-force verification of:
  1. 5-zone local-check exclusion (|U|) using our independent IE formula;
  2. 1-ray (S_1) and 2-ray (S_2) distant-slider fixed-checker decomposition
     (testing identical sliders Q+Q, R+R, Bc+Bc, distinct sliders Q+R, Q+Bc, R+Bc,
     zero-checker cases, and >=3-checker Bonferroni-2 overshoot identity);
  3. Fixed squares (castling rook local attack + distant ray, fixed EP pawn/empty squares);
  4. Toy full-board pawn + opposing-pair + piece integration (verifying sandwich squares
     holding s_k or forced-empty ray squares or fixed checkers!).
"""
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

from itertools import combinations, permutations
from math import comb, factorial

ORTH = [(-1, 0), (1, 0), (0, -1), (0, 1)]
DIAG = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
ALL_RAYS = ORTH + DIAG
KNIGHT = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]


def sq_light(f, r):
    return (f + r) % 2 == 0


def fp(n, k):
    if k < 0 or n < 0 or k > n:
        return 0
    out = 1
    for i in range(k):
        out *= n - i
    return out


def ie_place_fixed(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB,
                   fQ=0, fR=0, fBc=0):
    """Our independent signed IE formula with (fQ, fR, fBc) White sliders fixed outside the free zones."""
    qW_u = qW - fQ
    rW_u = rW - fR
    bWc_u = bWc - fBc
    if qW_u < 0 or rW_u < 0 or bWc_u < 0:
        return 0
    F = z1 + z2 + z3 + z4 + z5
    Fc = z2 + z4
    Fopp = z1 + z3 + z5
    sKQ = kW + qW_u
    oB = qB + rB + nB
    Bopp = bWopp + bBopp
    if kW + qW_u + rW_u + bWc_u + bWopp + nW + qB + rB + bBc + bBopp + nB > F:
        return 0

    b_denom = factorial(bWopp) * factorial(bBopp) * factorial(bBc) * factorial(qB) * factorial(rB) * factorial(nB)
    kq_split = comb(sKQ, kW)
    total = 0
    for u1 in range(min(z1, sKQ + rW_u) + 1):
        c1 = comb(z1, u1)
        for u2 in range(min(z2, sKQ + bWc_u) + 1):
            c2 = comb(z2, u2)
            for u3 in range(min(z3, nW) + 1):
                c3 = comb(z3, u3)
                sign = -1 if ((u1 + u2 + u3) & 1) else 1
                f_opp = fp(Fopp - u1 - u3, Bopp)
                if f_opp == 0:
                    continue
                nW_rem = nW - u3
                fnW = factorial(nW_rem)
                for v1_kq in range(max(0, u1 - rW_u), min(u1, sKQ) + 1):
                    v1_r = u1 - v1_kq
                    rW_rem = rW_u - v1_r
                    frW = factorial(rW_rem)
                    w1 = comb(u1, v1_kq)
                    for v2_kq in range(max(0, u2 - bWc_u), min(u2, sKQ - v1_kq) + 1):
                        v2_b = u2 - v2_kq
                        bWc_rem = bWc_u - v2_b
                        sKQ_rem = sKQ - v1_kq - v2_kq
                        f_c = fp(Fc - u2, bWc_rem + bBc)
                        if f_c == 0:
                            continue
                        F_nb = F - u1 - u2 - u3 - (bWc_rem + bBc) - Bopp
                        o_rem = sKQ_rem + rW_rem + nW_rem + oB
                        f_nb = fp(F_nb, o_rem)
                        if f_nb == 0:
                            continue
                        w2 = comb(u2, v2_kq)
                        denom = b_denom * factorial(bWc_rem) * factorial(sKQ_rem) * frW * fnW
                        num = c1 * c2 * c3 * w1 * w2 * f_c * f_opp * f_nb * kq_split
                        assert num % denom == 0
                        total += sign * (num // denom)
    return total


def classify_zones(squares, sk, blocked):
    """Partition squares \\ blocked into Z1, Z2, Z3, Z4, Z5 around sk=(fk, rk)."""
    fk, rk = sk
    ck = sq_light(fk, rk)
    z = [0, 0, 0, 0, 0]
    for sq in squares:
        if sq in blocked:
            continue
        f, r = sq
        df, dr = abs(f - fk), abs(r - rk)
        if df + dr == 1:
            z[0] += 1
        elif df == 1 and dr == 1:
            z[1] += 1
        elif (df, dr) in ((1, 2), (2, 1)):
            z[2] += 1
        elif sq_light(f, r) == ck:
            z[3] += 1
        else:
            z[4] += 1
    return tuple(z)


def brute_board_checks(W, H, sk, fixed_pieces, army):
    """Exhaustively enumerate ALL valid placements of `army` on a W x H board
    (coordinates f in 0..W-1, r in 1..H) with Black king on sk and fixed_pieces dict {sq: ch}.
    Returns (U_count, S1_count, S2_count, exact_no_far_count, bonf2_overshoot_check).
    """
    squares = [(f, r) for f in range(W) for r in range(1, H + 1)]
    fk, rk = sk
    ck = sq_light(fk, rk)
    free_sqs = [sq for sq in squares if sq != sk and sq not in fixed_pieces]
    # army = (kW, qW, rW, bWc, bWopp, nW, qB, rB, bBc, bBopp, nB)
    names = ['K', 'Q', 'R', 'Bc', 'Bo', 'N', 'q', 'r', 'bc', 'bo', 'n']
    active = [(names[i], army[i]) for i in range(len(names)) if army[i] > 0]

    # Check if fixed_pieces already give local check to sk
    for (f, r), ch in fixed_pieces.items():
        df, dr = abs(f - fk), abs(r - rk)
        if ch == 'K' and max(df, dr) == 1:
            return 0, 0, 0, 0, True
        if ch == 'R' and df + dr == 1:
            return 0, 0, 0, 0, True
        if ch == 'Q' and max(df, dr) == 1:
            return 0, 0, 0, 0, True
        if ch == 'B' and df == 1 and dr == 1:
            return 0, 0, 0, 0, True
        if ch == 'N' and (df, dr) in ((1, 2), (2, 1)):
            return 0, 0, 0, 0, True
        if ch == 'P' and r == rk - 1 and abs(f - fk) == 1:
            return 0, 0, 0, 0, True

    def is_local_attack(sq, ch):
        f, r = sq
        df, dr = abs(f - fk), abs(r - rk)
        if ch in ('K', 'Q') and max(df, dr) == 1:
            return True
        if ch == 'R' and df + dr == 1:
            return True
        if ch == 'Bc' and df == 1 and dr == 1:
            return True
        if ch == 'N' and (df, dr) in ((1, 2), (2, 1)):
            return True
        return False

    def allowed_sq(sq, ch):
        if ch in ('Bc', 'bc') and sq_light(*sq) != ck:
            return False
        if ch in ('Bo', 'bo') and sq_light(*sq) == ck:
            return False
        return not is_local_attack(sq, ch)

    U = 0
    S1 = 0
    S2 = 0
    K0 = 0
    overshoot_rhs = 0

    board = dict(fixed_pieces)
    board[sk] = 'k'

    def rec(idx, avail):
        nonlocal U, S1, S2, K0, overshoot_rhs
        if idx == len(active):
            U += 1
            # Count distant checking rays (d >= 2)
            kfar = 0
            for ridx, (df, dr) in enumerate(ALL_RAYS):
                is_orth = (ridx < 4)
                d = 1
                while True:
                    nf, nr = fk + df * d, rk + dr * d
                    if not (0 <= nf < W and 1 <= nr <= H):
                        break
                    ch = board.get((nf, nr))
                    if ch is not None and ch != '.':
                        if d >= 2:
                            if is_orth and ch in ('Q', 'R'):
                                kfar += 1
                            elif (not is_orth) and ch in ('Q', 'Bc', 'B'):
                                kfar += 1
                        break
                    d += 1
            S1 += kfar
            S2 += kfar * (kfar - 1) // 2
            if kfar == 0:
                K0 += 1
            else:
                overshoot_rhs += (kfar - 1) * (kfar - 2) // 2
            return

        ch, c = active[idx]
        cand = [sq for sq in avail if allowed_sq(sq, ch)]
        if len(cand) < c:
            return
        for comb_sq in combinations(cand, c):
            for s in comb_sq:
                board[s] = ch
            rem = [sq for sq in avail if sq not in comb_sq]
            rec(idx + 1, rem)
            for s in comb_sq:
                del board[s]

    rec(0, free_sqs)
    bonf_ok = (U - S1 + S2 == K0 + overshoot_rhs) and (U - S1 + S2 >= K0)
    return U, S1, S2, K0, bonf_ok


def formula_board_checks(W, H, sk, fixed_pieces, army):
    """Clean-room formula computation of (U, S1, S2) on W x H board using ie_place_fixed."""
    squares = [(f, r) for f in range(W) for r in range(1, H + 1)]
    fk, rk = sk
    # Check local attacks by fixed pieces
    for (f, r), ch in fixed_pieces.items():
        df, dr = abs(f - fk), abs(r - rk)
        if ch == 'K' and max(df, dr) == 1: return 0, 0, 0
        if ch == 'R' and df + dr == 1: return 0, 0, 0
        if ch == 'Q' and max(df, dr) == 1: return 0, 0, 0
        if ch == 'B' and df == 1 and dr == 1: return 0, 0, 0
        if ch == 'N' and (df, dr) in ((1, 2), (2, 1)): return 0, 0, 0
        if ch == 'P' and r == rk - 1 and abs(f - fk) == 1: return 0, 0, 0

    base_blocked = {sk} | set(fixed_pieces.keys())
    z0 = classify_zones(squares, sk, base_blocked)
    U = ie_place_fixed(*z0, *army)

    # Enumerate valid single-ray distant check events (ray_idx, d, extra_blocked_set, (fQ, fR, fBc))
    ray_events = [[] for _ in range(8)]
    for ridx, (df, dr) in enumerate(ALL_RAYS):
        is_orth = (ridx < 4)
        inter = []
        d = 1
        while True:
            nf, nr = fk + df * d, rk + dr * d
            if not (0 <= nf < W and 1 <= nr <= H):
                break
            sq = (nf, nr)
            if sq in fixed_pieces:
                ch = fixed_pieces[sq]
                if ch == '.':
                    # Fixed empty square: ray can pass through, cannot host a checker
                    inter.append(sq)
                    d += 1
                    continue
                else:
                    # Fixed piece blocks ray; check if it ITSELF gives a distant check at d >= 2
                    if d >= 2:
                        if (is_orth and ch in ('Q', 'R')) or ((not is_orth) and ch in ('Q', 'B')):
                            ray_events[ridx].append((d, set(inter), (0, 0, 0)))
                    break
            else:
                if d >= 2:
                    blk = set(inter) | {sq}
                    if is_orth:
                        ray_events[ridx].append((d, blk, (1, 0, 0)))  # Q
                        ray_events[ridx].append((d, blk, (0, 1, 0)))  # R
                    else:
                        ray_events[ridx].append((d, blk, (1, 0, 0)))  # Q
                        ray_events[ridx].append((d, blk, (0, 0, 1)))  # Bc
                inter.append(sq)
                d += 1

    S1 = 0
    for ridx in range(8):
        for d, blk, (fq, fr, fb) in ray_events[ridx]:
            z = classify_zones(squares, sk, base_blocked | blk)
            S1 += ie_place_fixed(*z, *army, fQ=fq, fR=fr, fBc=fb)

    S2 = 0
    for r1 in range(8):
        for r2 in range(r1 + 1, 8):
            for d1, blk1, (q1, rr1, b1) in ray_events[r1]:
                for d2, blk2, (q2, rr2, b2) in ray_events[r2]:
                    # Rays from sk are pairwise disjoint
                    assert blk1.isdisjoint(blk2)
                    z = classify_zones(squares, sk, base_blocked | blk1 | blk2)
                    S2 += ie_place_fixed(*z, *army, fQ=q1 + q2, fR=rr1 + rr2, fBc=b1 + b2)

    return U, S1, S2


if __name__ == "__main__":
    cases = [
        # (desc, W, H, sk, fixed_pieces, army=(kW,qW,rW,bWc,bWopp,nW,qB,rB,bBc,bBopp,nB))
        ("4x4 corner sk=(0,1), Q+Q & R+R & Bc+Bc (identical sliders!)",
         4, 4, (0, 1), {}, (1, 2, 2, 2, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 center sk=(1,2), mixed sliders Q+R+Bc+N + Black pieces",
         4, 4, (1, 2), {}, (1, 1, 1, 1, 1, 1, 1, 0, 1, 0, 0)),
        ("4x4 center sk=(1,2), 3 Queens (triggers k_far>=3 overshoot!)",
         4, 4, (1, 2), {}, (0, 3, 1, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x3 board, zero sliders (Q=R=Bc=0, only K+Bo+N+Black)",
         4, 3, (0, 1), {}, (1, 0, 0, 0, 1, 2, 1, 1, 1, 1, 0)),
        ("5x3 board, sk=(0,1), fixed castling R on (4,1) giving distant check along rank 1!",
         5, 3, (0, 1), {(4, 1): 'R', (2, 1): '.'}, (0, 1, 1, 1, 0, 1, 0, 1, 0, 0, 0)),
        ("5x3 board, sk=(0,1), fixed blocking K on (2,1) blocking rank-1 ray!",
         5, 3, (0, 1), {(2, 1): 'K', (4, 1): 'R'}, (0, 1, 1, 1, 0, 0, 0, 1, 0, 0, 0)),
        ("4x4 board, sk=(0,1), fixed EP-like pawn + fixed empty squares on ray",
         4, 4, (0, 1), {(1, 3): 'P', (2, 3): 'p', (2, 4): '.', (0, 2): '.'}, (1, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 board, sk=(1,2), fixed P locally attacking sk from (0,1) -> must be 0!",
         4, 4, (1, 2), {(0, 1): 'P'}, (1, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 board, sk=(1,2), fixed R locally attacking sk from (1,1) -> must be 0!",
         4, 4, (1, 2), {(1, 1): 'R'}, (0, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 board, sk=(1,2), fixed K on (2,3) adjacent to sk -> must be 0!",
         4, 4, (1, 2), {(2, 3): 'K'}, (0, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("4x4 board, sk=(0,1), 2 promoted R + 2 promoted Bc, no Q",
         4, 4, (0, 1), {}, (1, 0, 2, 2, 0, 1, 0, 0, 1, 0, 0)),
    ]
    print("=== V-P Clean-Room Toy-Board Exhaustive Brute-Force Verification ===")
    for i, (desc, W, H, sk, fp_, army) in enumerate(cases):
        bU, bS1, bS2, bK0, bonf_ok = brute_board_checks(W, H, sk, fp_, army)
        fU, fS1, fS2 = formula_board_checks(W, H, sk, fp_, army)
        assert (bU, bS1, bS2) == (fU, fS1, fS2), f"MISMATCH case {i}: brute={(bU,bS1,bS2)} vs formula={(fU,fS1,fS2)}"
        assert bonf_ok, f"Bonferroni-2 identity failed on case {i}!"
        bonf2 = fU - fS1 + fS2
        print(f"  Case {i:2d} PASS | {desc}")
        print(f"          U={fU}, S1={fS1}, S2={fS2}, Bonf2={bonf2} >= Exact(K_far=0)={bK0} (overshoot={bonf2 - bK0})")
    print(f"ALL {len(cases)}/{len(cases)} TOY-BOARD BRUTE-FORCE TESTS PASSED EXACTLY!")
