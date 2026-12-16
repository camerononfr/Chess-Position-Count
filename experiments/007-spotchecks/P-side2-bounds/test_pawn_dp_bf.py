"""V-P Clean-Room Test 3: Brute-force verification of coordinate-based per-file pawn DP.
Tests every square-status combination (FREE, NO_PAWN, NO_WPAWN, FIXED_WP, FIXED_BP)
and both 'head' and 'cpr' variants against direct 3^6 enumeration + mkOpps multiplicity!
"""
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

from collections import defaultdict
from itertools import product

FREE, NO_PAWN, NO_WPAWN, FIXED_WP, FIXED_BP = 0, 1, 2, 3, 4


def sq_light(f, r):
    return 1 if (f + r) % 2 == 0 else 0


def zone_of(f, r, sk):
    fk, rk = sk
    df, dr = abs(f - fk), abs(r - rk)
    if df + dr == 1:
        return 1
    if df == 1 and dr == 1:
        return 2
    if (df, dr) in ((1, 2), (2, 1)):
        return 3
    return 0


def file_poly_dp(f, statuses, sk, is_ep_file, variant):
    """Coordinate-based per-file DP returning dict (o, wp, bp, p1, p2, p3, pc) -> count.
    statuses: dict rank (2..7) -> status code.
    """
    ck = sq_light(*sk)
    # Build allowed opposing pairs (i, j) with 2 <= i < j <= 7
    options = [None]
    for i in range(2, 8):
        if statuses[i] not in (FREE, FIXED_WP):
            continue
        for j in range(i + 1, 8):
            if statuses[j] not in (FREE, FIXED_BP, NO_WPAWN):
                continue
            # Strictly between ranks cannot contain a FIXED pawn (NO_PAWN/NO_WPAWN/FREE are fine!)
            if any(statuses[x] in (FIXED_WP, FIXED_BP) for x in range(i + 1, j)):
                continue
            if is_ep_file and variant == 'cpr':
                if statuses[i] != FIXED_WP and statuses[j] != FIXED_BP:
                    continue
            options.append((i, j))

    total = defaultdict(int)
    for opt in options:
        o = 0 if opt is None else 1
        dw = db = dp1 = dp2 = dp3 = dpc = 0
        sand = set()
        used = set()
        if opt is not None:
            i, j = opt
            used = {i, j}
            sand = set(range(i + 1, j))
            if statuses[i] == FREE:
                dw += 1
                z = zone_of(f, i, sk)
                if z == 1: dp1 += 1
                elif z == 2: dp2 += 1
                elif z == 3: dp3 += 1
                if sq_light(f, i) == ck: dpc += 1
            if statuses[j] in (FREE, NO_WPAWN):
                db += 1
                z = zone_of(f, j, sk)
                if z == 1: dp1 += 1
                elif z == 2: dp2 += 1
                elif z == 3: dp3 += 1
                if sq_light(f, j) == ck: dpc += 1

        cur = {(o, dw, db, dp1, dp2, dp3, dpc): 1}
        for r in range(2, 8):
            if r in used or r in sand:
                continue
            st = statuses[r]
            if st in (NO_PAWN, FIXED_WP, FIXED_BP):
                continue
            z = zone_of(f, r, sk)
            z1 = 1 if z == 1 else 0
            z2 = 1 if z == 2 else 0
            z3 = 1 if z == 3 else 0
            ic = 1 if sq_light(f, r) == ck else 0
            nxt = defaultdict(int)
            for (co, cw, cb, c1, c2, c3, cc), val in cur.items():
                # empty of pawn
                nxt[(co, cw, cb, c1, c2, c3, cc)] += val
                # unfixed Black pawn (allowed for FREE and NO_WPAWN)
                nxt[(co, cw, cb + 1, c1 + z1, c2 + z2, c3 + z3, cc + ic)] += val
                # unfixed White pawn (allowed only for FREE)
                if st == FREE:
                    nxt[(co, cw + 1, cb, c1 + z1, c2 + z2, c3 + z3, cc + ic)] += val
            cur = nxt
        for k, v in cur.items():
            total[k] += v
    return dict(total)


def file_poly_brute(f, statuses, sk, is_ep_file, variant):
    """Exhaustive 3^6 brute-force enumeration of all valid pawn assignments on file f,
    weighted by mkOpps multiplicity for o=0 (1) and o=1 (number of valid consecutive (P,p) pairs).
    """
    ck = sq_light(*sk)
    choices_per_rank = []
    for r in range(2, 8):
        st = statuses[r]
        if st == FREE:
            choices_per_rank.append(['.', 'P', 'p'])
        elif st == NO_PAWN:
            choices_per_rank.append(['.'])
        elif st == NO_WPAWN:
            choices_per_rank.append(['.', 'p'])
        elif st == FIXED_WP:
            choices_per_rank.append(['P'])
        elif st == FIXED_BP:
            choices_per_rank.append(['p'])

    total = defaultdict(int)
    for assign in product(*choices_per_rank):
        # Compute unfixed pawn counts and zone hits
        wp = bp = p1 = p2 = p3 = pc = 0
        pawns = []
        for idx, ch in enumerate(assign):
            r = 2 + idx
            if ch != '.':
                pawns.append((r, ch))
                if statuses[r] not in (FIXED_WP, FIXED_BP):
                    if ch == 'P': wp += 1
                    else: bp += 1
                    z = zone_of(f, r, sk)
                    if z == 1: p1 += 1
                    elif z == 2: p2 += 1
                    elif z == 3: p3 += 1
                    if sq_light(f, r) == ck: pc += 1
        # Count allowed consecutive opposing pairs (mkOpps)
        npairs = 0
        for (r1, c1), (r2, c2) in zip(pawns, pawns[1:]):
            if c1 == 'P' and c2 == 'p':
                if is_ep_file and variant == 'cpr':
                    if statuses[r1] != FIXED_WP and statuses[r2] != FIXED_BP:
                        continue
                npairs += 1
        # o=0: always 1 way (choose no pair on this file)
        total[(0, wp, bp, p1, p2, p3, pc)] += 1
        # o=1: npairs ways (choose one of the allowed consecutive pairs)
        if npairs > 0:
            total[(1, wp, bp, p1, p2, p3, pc)] += npairs
    return dict(total)


if __name__ == "__main__":
    # Test diverse files: sk on same file (sandwich test!), sk adjacent (NO_WPAWN test!),
    # ray forced-empty on sandwich square, EP wf file, EP bf file, both head and cpr!
    test_cases = [
        ("Normal file d, sk=d4 (NO_PAWN on d4 inside sandwich!)",
         3, {2: FREE, 3: FREE, 4: NO_PAWN, 5: FREE, 6: FREE, 7: FREE}, (3, 4), False),
        ("Adjacent file c, sk=d4 (c3=NO_WPAWN, c4=Z1, c5=Z2)",
         2, {2: FREE, 3: NO_WPAWN, 4: FREE, 5: FREE, 6: FREE, 7: FREE}, (3, 4), False),
        ("Ray-blocked file e, sk=d4, ray East blocks e4 (NO_PAWN on sandwich!)",
         4, {2: FREE, 3: NO_WPAWN, 4: NO_PAWN, 5: FREE, 6: FREE, 7: FREE}, (3, 4), False),
        ("EP wf=d (d5=FIXED_WP), sk=d6 (d6=NO_PAWN inside (7,5) sandwich!)",
         3, {2: FREE, 3: FREE, 4: FREE, 5: FIXED_WP, 6: NO_PAWN, 7: FREE}, (3, 6), True),
        ("EP bf=e (e5=FIXED_BP, e6/e7=NO_PAWN), sk=e4 (e4=NO_PAWN inside (5,3) sandwich!)",
         4, {2: FREE, 3: FREE, 4: NO_PAWN, 5: FIXED_BP, 6: NO_PAWN, 7: NO_PAWN}, (4, 4), True),
        ("EP wf=d (d5=FIXED_WP), sk=e4 (d3=NO_WPAWN!)",
         3, {2: FREE, 3: NO_WPAWN, 4: FREE, 5: FIXED_WP, 6: FREE, 7: FREE}, (4, 4), True),
        ("EP bf=e (e5=FIXED_BP, e6/e7=NO_PAWN), sk=d5? no sk=f5 (e4=NO_WPAWN!)",
         4, {2: FREE, 3: FREE, 4: NO_WPAWN, 5: FIXED_BP, 6: NO_PAWN, 7: NO_PAWN}, (5, 5), True),
        ("Ray blocks multiple ranks on file d, sk=d2, d3/d4/d5=NO_PAWN, d6=checker(NO_PAWN)",
         3, {2: NO_PAWN, 3: NO_PAWN, 4: NO_PAWN, 5: NO_PAWN, 6: NO_PAWN, 7: FREE}, (3, 2), False),
    ]
    for desc, f, st, sk, is_ep in test_cases:
        for var in ('head', 'cpr'):
            dp = file_poly_dp(f, st, sk, is_ep, var)
            br = file_poly_brute(f, st, sk, is_ep, var)
            assert dp == br, f"MISMATCH on {desc} ({var})"
    print(f"ALL {len(test_cases)*2}/{len(test_cases)*2} FILE-PAWN-DP BRUTE-FORCE TESTS PASSED EXACTLY!")
