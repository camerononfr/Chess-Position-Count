"""Compute and verify exact minimized 8-file DFA tables for Role-Only Pawn-Column Chain Bounds:
  - Mode A: minK(role[0..7]) <= caps (total captures <= 4)
  - Mode B: (wMiss, bMiss) split on role[0..7] (wMiss + bMiss <= 4)
  - Mode A/B exactness cross-checked against naive O(8^2) interval DP on 50,000 random 8-file role strings!
"""
import ctypes
import random
import time

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

# The 7 distinct single-file role bitmasks from classify_col:
#   bit0: "WB" (len=1, wu=0, bu=0)
#   bit1: "", "W" (len=1 bu=1; len=2 k=1 wu=1 source)
#   bit2: "", "B" (len=1 wu=1; len=2 k=1 bu=1 source)
#   bit3: "", "W", "WB", "WW", "WWB", "WBW" (len=2 k=1 bu=1 target)
#   bit4: "", "B", "WB", "BB", "WBB", "BWB" (len=2 k=1 wu=1 target)
ROLES = [30, 25, 10, 20, 8, 16, 0]
ROLE_NAMES = {30: "E", 25: "WB", 10: "W", 20: "B", 8: "T_b", 16: "T_w", 0: "X"}


def naive_mode_A(roles):
    dp = [99] * 9
    dp[0] = 0
    for L in range(8):
        if roles[L] & 1:
            dp[L + 1] = min(dp[L + 1], dp[L])
        if roles[L] & 6:
            dp[L + 1] = min(dp[L + 1], dp[L] + 1)
        if L + 1 < 8:
            k1b = ((roles[L] & 4) and (roles[L + 1] & 8)) or ((roles[L + 1] & 4) and (roles[L] & 8))
            k1w = ((roles[L] & 2) and (roles[L + 1] & 16)) or ((roles[L + 1] & 2) and (roles[L] & 16))
            if k1b or k1w:
                dp[L + 2] = min(dp[L + 2], dp[L] + 1)
        for R in range(L + 1, 8):
            length = R - L + 1
            dp[R + 1] = min(dp[R + 1], dp[L] + (2 if length == 2 else (length - 1)))
    return min(5, dp[8])


def naive_mode_B(roles):
    INF = 5
    dp = [[INF] * 5 for _ in range(9)]
    dp[0][0] = 0
    for L in range(8):
        for wu in range(5):
            bu = dp[L][wu]
            if wu + bu > 4:
                continue
            if roles[L] & 1 and bu < dp[L + 1][wu]:
                dp[L + 1][wu] = bu
            if (roles[L] & 2) and wu + bu + 1 <= 4 and bu + 1 < dp[L + 1][wu]:
                dp[L + 1][wu] = bu + 1
            if (roles[L] & 4) and wu + 1 + bu <= 4 and bu < dp[L + 1][wu + 1]:
                dp[L + 1][wu + 1] = bu
            if L + 1 < 8:
                k1b = ((roles[L] & 4) and (roles[L + 1] & 8)) or ((roles[L + 1] & 4) and (roles[L] & 8))
                k1w = ((roles[L] & 2) and (roles[L + 1] & 16)) or ((roles[L + 1] & 2) and (roles[L] & 16))
                if k1b and wu + bu + 1 <= 4 and bu + 1 < dp[L + 2][wu]:
                    dp[L + 2][wu] = bu + 1
                if k1w and wu + 1 + bu <= 4 and bu < dp[L + 2][wu + 1]:
                    dp[L + 2][wu + 1] = bu
            for R in range(L + 1, 8):
                length = R - L + 1
                minK = 2 if length == 2 else (length - 1)
                for dw in range(minK + 1):
                    db = minK - dw
                    if wu + dw <= 4 and (wu + dw) + (bu + db) <= 4 and bu + db < dp[R + 1][wu + dw]:
                        dp[R + 1][wu + dw] = bu + db
    return tuple(dp[8][wu] if wu + dp[8][wu] <= 4 else INF for wu in range(5))


def step_A(st, r):
    CAP = 5
    d0, d1, m2, pr = st
    nd0 = min(CAP, m2)
    if r & 1:
        nd0 = min(nd0, d0)
    if r & 6:
        nd0 = min(nd0, d0 + 1)
    if pr >= 0:
        k1b = ((pr & 4) and (r & 8)) or ((r & 4) and (pr & 8))
        k1w = ((pr & 2) and (r & 16)) or ((r & 2) and (pr & 16))
        nd0 = min(nd0, d1 + (1 if (k1b or k1w) else 2))
    nm2 = min(CAP, m2 + 1)
    if pr >= 0:
        nm2 = min(nm2, d1 + 2)
    return (nd0, d0, nm2, r)


def step_B(st, r):
    INF = 5
    c0, c1, m2, pr = st
    nc0 = list(m2)
    for wu in range(5):
        bu = c0[wu]
        if wu + bu > 4:
            continue
        if r & 1 and bu < nc0[wu]:
            nc0[wu] = bu
        if (r & 2) and wu + bu + 1 <= 4 and bu + 1 < nc0[wu]:
            nc0[wu] = bu + 1
        if (r & 4) and wu + 1 + bu <= 4 and bu < nc0[wu + 1]:
            nc0[wu + 1] = bu
    if pr >= 0:
        k1b = ((pr & 4) and (r & 8)) or ((r & 4) and (pr & 8))
        k1w = ((pr & 2) and (r & 16)) or ((r & 2) and (pr & 16))
        for wu in range(5):
            bu = c1[wu]
            if wu + bu > 4:
                continue
            if k1b and wu + bu + 1 <= 4 and bu + 1 < nc0[wu]:
                nc0[wu] = bu + 1
            if k1w and wu + 1 + bu <= 4 and bu < nc0[wu + 1]:
                nc0[wu + 1] = bu
            for dw in range(3):
                db = 2 - dw
                if wu + dw <= 4 and (wu + dw) + (bu + db) <= 4 and bu + db < nc0[wu + dw]:
                    nc0[wu + dw] = bu + db
    nc0 = tuple(b if wu + b <= 4 else INF for wu, b in enumerate(nc0))
    nm2 = [INF] * 5
    for wu in range(5):
        bu = m2[wu]
        if wu + bu + 1 <= 4:
            if bu + 1 < nm2[wu]:
                nm2[wu] = bu + 1
            if wu + 1 <= 4 and bu < nm2[wu + 1]:
                nm2[wu + 1] = bu
    if pr >= 0:
        for wu in range(5):
            bu = c1[wu]
            if wu + bu + 2 <= 4:
                for dw in range(3):
                    db = 2 - dw
                    if wu + dw <= 4 and bu + db < nm2[wu + dw]:
                        nm2[wu + dw] = bu + db
    nm2 = tuple(b if wu + b <= 4 else INF for wu, b in enumerate(nm2))
    return (nc0, c0, nm2, r)


def build_and_minimize(init_st, step_fn, out_fn):
    layers = [{init_st}]
    for _ in range(8):
        nxt = set()
        for st in layers[-1]:
            for r in ROLES:
                nxt.add(step_fn(st, r))
        layers.append(nxt)
    # Backward Myhill-Nerode minimization per file layer
    out_vals = sorted({out_fn(st) for st in layers[8]})
    out_id = {v: i for i, v in enumerate(out_vals)}
    eq = {st: out_id[out_fn(st)] for st in layers[8]}
    min_sizes = [len(out_vals)]
    trans = [None] * 8
    for f in range(7, -1, -1):
        sig_map = {}
        neq = {}
        ft = {}
        for st in layers[f]:
            sig = tuple(eq[step_fn(st, r)] for r in ROLES)
            if sig not in sig_map:
                sid = len(sig_map)
                sig_map[sig] = sid
                ft[sid] = sig
            neq[st] = sig_map[sig]
        eq = neq
        trans[f] = ft
        min_sizes.append(len(sig_map))
    return [len(L) for L in layers], list(reversed(min_sizes)), trans, out_vals


if __name__ == "__main__":
    t0 = time.time()
    rawA, minA, transA, outsA = build_and_minimize((0, 5, 5, -1), step_A, lambda s: s[0])
    rawB, minB, transB, outsB = build_and_minimize(((0, 5, 5, 5, 5), (5,) * 5, (5,) * 5, -1), step_B, lambda s: s[0])

    # Cross-check exact equivalence of minimized DFAs vs naive O(8^2) interval DP on 50,000 random strings
    rng = random.Random(20261207)
    r_idx = {r: i for i, r in enumerate(ROLES)}
    for _ in range(50000):
        seq = [rng.choice(ROLES) for _ in range(8)]
        sA = 0
        sB = 0
        for f in range(8):
            ri = r_idx[seq[f]]
            sA = transA[f][sA][ri]
            sB = transB[f][sB][ri]
        assert outsA[sA] == naive_mode_A(seq), f"Mode A mismatch on {seq}"
        assert outsB[sB] == naive_mode_B(seq), f"Mode B mismatch on {seq}"

    print(f"Mode A (minK <= caps, caps <= 4):")
    print(f"  Raw layer sizes (f=0..8):       {rawA}")
    print(f"  Minimized DFA sizes (f=0..8):   {minA}  (max={max(minA)}, outputs={len(outsA)})")
    print(f"  Output values: {outsA}")
    print(f"Mode B ((wMiss, bMiss) split, wM+bM <= 4):")
    print(f"  Raw layer sizes (f=0..8):       {rawB}")
    print(f"  Minimized DFA sizes (f=0..8):   {minB}  (max={max(minB)}, outputs={len(outsB)})")
    print(f"Cross-check vs naive O(8^2) interval DP: 50,000/50,000 EXACT MATCHES (Mode A & Mode B) in {time.time()-t0:.2f}s")
