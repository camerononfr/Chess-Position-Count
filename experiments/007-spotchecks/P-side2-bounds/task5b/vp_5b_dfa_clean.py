"""
V-P Clean-Room Derivation & Myhill-Nerode Minimization of the 7-Role Pawn-Column Chain DFA
Built strictly from experiments/029-sound-prefilters/proofs.md Theorem 3.1
and experiments/036-further-exclusions/survey_report.md §1 (without reading 036 code).
"""
import ctypes
import sys

try:
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )
except Exception:
    pass

# The 7 role classes from the 5-bit reachability masks of column strings col in {W, B}*:
#   bit 0 (1):  {"WB"}                                (len=1, wu=0, bu=0)
#   bit 1 (2):  {"", "W"}                             (len=1, bu=1; or len=2, wu=1, bu=0 source)
#   bit 2 (4):  {"", "B"}                             (len=1, wu=1; or len=2, wu=0, bu=1 source)
#   bit 3 (8):  {"", "W", "WB", "WW", "WWB", "WBW"}   (len=2, wu=0, bu=1 target)
#   bit 4 (16): {"", "B", "WB", "BB", "WBB", "BWB"}   (len=2, wu=1, bu=0 target)
ROLE_MASKS = [
    0b00000,  # 0: OTHER (e.g. "BW", "WWW", "BBB", ...)
    0b01000,  # 1: W-target-only {"WW", "WWB", "WBW"}
    0b10000,  # 2: B-target-only {"BB", "WBB", "BWB"}
    0b01010,  # 3: "W"
    0b10100,  # 4: "B"
    0b11001,  # 5: "WB"
    0b11110,  # 6: ""
]

ROLE_NAMES = ["OTHER", "W_TGT", "B_TGT", "W", "B", "WB", "EMPTY"]


def col_to_role_mask(col: str) -> int:
    m = 0
    if col == "WB":
        m |= 1
    if col in ("", "W"):
        m |= 2
    if col in ("", "B"):
        m |= 4
    if col in ("", "W", "WB", "WW", "WWB", "WBW"):
        m |= 8
    if col in ("", "B", "WB", "BB", "WBB", "BWB"):
        m |= 16
    return m


def col_to_role(col: str) -> int:
    return ROLE_MASKS.index(col_to_role_mask(col))


# All 15 (wM, bM) pairs with wM + bM <= 4
PAIRS15 = [(w, b) for s in range(5) for w in range(s + 1) for b in [s - w]]
PAIR_IDX = {p: i for i, p in enumerate(PAIRS15)}


def pareto_mask(pairs):
    """Given a set of achievable (wu, bu) pairs, return 15-bit mask of all (wM, bM) in PAIRS15
    dominated by at least one (wu, bu) in pairs (i.e. wu <= wM and bu <= bM)."""
    mask = 0
    for i, (wM, bM) in enumerate(PAIRS15):
        for wu, bu in pairs:
            if wu <= wM and bu <= bM:
                mask |= (1 << i)
                break
    return mask


def eval_modeA_naive(roles):
    """Naive O(8^2) interval DP for Mode A: minimum total captures minK (clamped at 5)."""
    n = len(roles)
    dp = [5] * (n + 1)
    dp[0] = 0
    for r in range(1, n + 1):
        # len = 1
        m0 = ROLE_MASKS[roles[r - 1]]
        if m0 & 1:
            dp[r] = min(dp[r], dp[r - 1])
        if (m0 & 2) or (m0 & 4):
            dp[r] = min(dp[r], dp[r - 1] + 1)
        # len = 2
        if r >= 2:
            mL = ROLE_MASKS[roles[r - 2]]
            mR = m0
            ok1 = (
                ((mL & 4) and (mR & 8))
                or ((mL & 8) and (mR & 4))
                or ((mL & 2) and (mR & 16))
                or ((mL & 16) and (mR & 2))
            )
            dp[r] = min(dp[r], dp[r - 2] + (1 if ok1 else 2))
        # len >= 3: general relaxation minK = len - 1
        for L in range(0, r - 2):
            length = r - L
            dp[r] = min(dp[r], dp[L] + (length - 1))
    return min(dp[n], 5)


def eval_modeB_naive(roles):
    """Naive O(8^2) interval DP for Mode B: 15-bit mask of feasible (wM, bM) with wM+bM <= 4."""
    n = len(roles)
    # dp[i] = set of minimal (wu, bu) with wu + bu <= 4
    dp = [set() for _ in range(n + 1)]
    dp[0].add((0, 0))

    def add_pair(s, wu, bu):
        if wu + bu <= 4:
            s.add((wu, bu))

    def prune(s):
        out = set()
        for w1, b1 in s:
            if not any((w2 <= w1 and b2 <= b1 and (w2, b2) != (w1, b1)) for w2, b2 in s):
                out.add((w1, b1))
        return out

    for r in range(1, n + 1):
        cur = set()
        m0 = ROLE_MASKS[roles[r - 1]]
        # len = 1
        for wu, bu in dp[r - 1]:
            if m0 & 1:
                add_pair(cur, wu, bu)
            if m0 & 2:
                add_pair(cur, wu, bu + 1)
            if m0 & 4:
                add_pair(cur, wu + 1, bu)
        # len = 2
        if r >= 2:
            mL = ROLE_MASKS[roles[r - 2]]
            mR = m0
            ok_bu1 = ((mL & 4) and (mR & 8)) or ((mL & 8) and (mR & 4))
            ok_wu1 = ((mL & 2) and (mR & 16)) or ((mL & 16) and (mR & 2))
            for wu, bu in dp[r - 2]:
                if ok_bu1:
                    add_pair(cur, wu, bu + 1)
                if ok_wu1:
                    add_pair(cur, wu + 1, bu)
                # General relaxation len=2, k=2: any (dw, db) with dw+db = 2
                for dw in range(3):
                    add_pair(cur, wu + dw, bu + (2 - dw))
        # len >= 3: general relaxation minK = len - 1, any (dw, db) with dw+db = len - 1
        for L in range(0, r - 2):
            k = (r - L) - 1
            if k <= 4:
                for wu, bu in dp[L]:
                    for dw in range(k + 1):
                        add_pair(cur, wu + dw, bu + (k - dw))
        dp[r] = prune(cur)
    return pareto_mask(dp[n])


def build_layered_dfa_modeA():
    # Forward DP state after reading f files:
    # To compute future intervals ending at r > f, what history do we need?
    # - dp[f] (for len=1, or len=2 starting at f)
    # - role[f-1] and dp[f-1] (for len=2 starting at f-1)
    # - min_{L <= f-2} (dp[L] - L) (for len >= 3: dp[L] + (r - L - 1) = (dp[L] - L) + r - 1!)
    # Notice how clean that suffix trick is! Let B_f = min_{L <= f-2} (dp[L] - L) (wait: for r = f+1, L <= f-2 => r - L >= 3!).
    # Wait: when transitioning f -> f+1 (reading role x):
    #   dp_new = min(
    #     dp[f] + len1(x),
    #     dp[f-1] + len2(prev_role, x),   [if f >= 1]
    #     best_ge3 + (f + 1) - 1           [i.e. min_{L <= f-2}(dp[L] + f - L)]
    #   )
    # Better yet: track M_ge3 = min_{L <= f-2} (dp[L] + (f - L)), which increments by +1 each step and absorbs dp[f-1] + 2!
    # Let's check: at step f -> f+1, for r = f+1, we need min_{L <= (f+1)-3 = f-2} (dp[L] + (f+1) - L - 1) = min_{L <= f-2} (dp[L] + f - L)!
    # When we advance f -> f+1, the new M_ge3' for the NEXT step (r' = f+2, L <= f-1) is:
    #   min_{L <= f-1} (dp[L] + (f+1) - L) = min( M_ge3 + 1, dp[f-1] + 2 )!
    # CHECK: for L = f-1, (f+1) - (f-1) = 2 -> dp[f-1] + 2! For L <= f-2, (dp[L] + f - L) + 1 = M_ge3 + 1!
    # Clamp all costs at 5!
    # State at layer f: (dp_cur, dp_prev, prev_role, M_ge3)
    # At layer 0: (0, 5, -1, 5)
    layers = [{(0, 5, -1, 5): 0}]
    trans = []
    for f in range(8):
        cur_states = [None] * len(layers[f])
        for st, sid in layers[f].items():
            cur_states[sid] = st
        nxt_map = {}
        t_layer = []
        for st in cur_states:
            dp_cur, dp_prev, prev_role, m_ge3 = st
            row = []
            for x in range(7):
                mx = ROLE_MASKS[x]
                nd = 5
                # len = 1
                if mx & 1:
                    nd = min(nd, dp_cur)
                if (mx & 2) or (mx & 4):
                    nd = min(nd, dp_cur + 1)
                # len = 2
                if f >= 1:
                    mL = ROLE_MASKS[prev_role]
                    ok1 = (
                        ((mL & 4) and (mx & 8))
                        or ((mL & 8) and (mx & 4))
                        or ((mL & 2) and (mx & 16))
                        or ((mL & 16) and (mx & 2))
                    )
                    nd = min(nd, dp_prev + (1 if ok1 else 2))
                # len >= 3
                nd = min(nd, m_ge3)
                nd = min(nd, 5)
                nm_ge3 = min(5, m_ge3 + 1, dp_prev + 2) if f >= 1 else 5
                nst = (nd, dp_cur, x, nm_ge3) if f < 7 else (nd,)
                if nst not in nxt_map:
                    nxt_map[nst] = len(nxt_map)
                row.append(nxt_map[nst])
            t_layer.append(row)
        layers.append(nxt_map)
        trans.append(t_layer)

    # Bottom-up exact Myhill-Nerode minimization on DAG layers 8 -> 0
    # Layer 8 outputs:
    n8 = len(layers[8])
    st8 = [None] * n8
    for st, sid in layers[8].items():
        st8[sid] = st[0]
    equiv = [None] * 9
    equiv[8] = st8  # output value is already the equivalence class (0..5)
    min_sizes = [0] * 9
    min_sizes[8] = len(set(st8))
    # Map layer 8 states to canonical output IDs
    vals8 = sorted(set(st8))
    remap = {v: i for i, v in enumerate(vals8)}
    cur_class = [remap[v] for v in st8]
    for f in range(7, -1, -1):
        sig_map = {}
        new_class = []
        for sid, row in enumerate(trans[f]):
            sig = tuple(cur_class[nxt] for nxt in row)
            if sig not in sig_map:
                sig_map[sig] = len(sig_map)
            new_class.append(sig_map[sig])
        min_sizes[f] = len(sig_map)
        cur_class = new_class
    return min_sizes, [len(L) for L in layers]


def build_layered_dfa_modeB():
    # In Mode B, notice the general relaxation for len >= 2 ONLY depends on TOTAL captures k = wu + bu!
    # Wait: for len >= 3, dp[L] contributes {(wu + dw, bu + (k - dw)) : dw in 0..k} where k = (f+1) - L - 1 = f - L.
    # For ANY (wu, bu) in dp[L], adding ALL (dw, k - dw) with dw in 0..k produces ALL (w', b') with:
    #   w' >= wu, b' >= bu, and w' + b' = wu + bu + k!
    # Wait: even simpler, let's track the exact Pareto 15-bit mask of:
    #   - dp_cur (15-bit mask of feasible (wM, bM) at f)
    #   - dp_prev (15-bit mask at f-1)
    #   - prev_role (0..6)
    #   - m_ge3 (15-bit mask of all (wM, bM) already achievable at r = f+1 via ANY L <= f-2 with len >= 3!)
    # Check transition of m_ge3:
    #   Given a mask M at step r, shifting by +1 capture of EITHER color maps each (w, b) in M to (w+1, b) and (w, b+1) (clamped to w+b <= 4)!
    #   Let shift1(M) be that exact bitwise operator on 15-bit masks!
    #   Then at step f -> f+1:
    #     nd = len1(dp_cur, x) | len2(dp_prev, prev_role, x) | m_ge3
    #     nm_ge3 = shift1(m_ge3) | shift2(dp_prev)   (for f >= 1; 0 for f == 0)
    #   WAIT A SECOND! Verify shift1(shift1(M)) == shift2(M)!!
    #   (w, b) -> +1 either -> {(w+1,b), (w,b+1)} -> +1 either -> {(w+2,b), (w+1,b+1), (w,b+2)}!!
    #   IT IS EXACTLY ASSOCIATIVE AND COMMUTATIVE!!
    def shift_w(mask):
        out = 0
        for i, (w, b) in enumerate(PAIRS15):
            if (mask >> i) & 1:
                if w + 1 + b <= 4:
                    out |= 1 << PAIR_IDX[(w + 1, b)]
        return out

    def shift_b(mask):
        out = 0
        for i, (w, b) in enumerate(PAIRS15):
            if (mask >> i) & 1:
                if w + b + 1 <= 4:
                    out |= 1 << PAIR_IDX[(w, b + 1)]
        return out

    def shift1(mask):
        return shift_w(mask) | shift_b(mask)

    def shift2(mask):
        return shift1(shift1(mask))

    init_mask = (1 << 15) - 1  # (0, 0) dominates all 15 pairs!
    layers = [{(init_mask, 0, -1, 0): 0}]
    trans = []
    for f in range(8):
        cur_states = [None] * len(layers[f])
        for st, sid in layers[f].items():
            cur_states[sid] = st
        nxt_map = {}
        t_layer = []
        for st in cur_states:
            dp_cur, dp_prev, prev_role, m_ge3 = st
            row = []
            for x in range(7):
                mx = ROLE_MASKS[x]
                nd = m_ge3
                # len = 1
                if mx & 1:
                    nd |= dp_cur
                if mx & 2:
                    nd |= shift_b(dp_cur)
                if mx & 4:
                    nd |= shift_w(dp_cur)
                # len = 2
                if f >= 1:
                    mL = ROLE_MASKS[prev_role]
                    if ((mL & 4) and (mx & 8)) or ((mL & 8) and (mx & 4)):
                        nd |= shift_b(dp_prev)
                    if ((mL & 2) and (mx & 16)) or ((mL & 16) and (mx & 2)):
                        nd |= shift_w(dp_prev)
                    nd |= shift2(dp_prev)
                nm_ge3 = (shift1(m_ge3) | shift2(dp_prev)) if f >= 1 else 0
                nst = (nd, dp_cur, x, nm_ge3) if f < 7 else (nd,)
                if nst not in nxt_map:
                    nxt_map[nst] = len(nxt_map)
                row.append(nxt_map[nst])
            t_layer.append(row)
        layers.append(nxt_map)
        trans.append(t_layer)

    # Myhill-Nerode minimization
    st8 = [None] * len(layers[8])
    for st, sid in layers[8].items():
        st8[sid] = st[0]
    vals8 = sorted(set(st8))
    remap = {v: i for i, v in enumerate(vals8)}
    cur_class = [remap[v] for v in st8]
    min_sizes = [0] * 9
    min_sizes[8] = len(vals8)
    for f in range(7, -1, -1):
        sig_map = {}
        new_class = []
        for row in trans[f]:
            sig = tuple(cur_class[nxt] for nxt in row)
            if sig not in sig_map:
                sig_map[sig] = len(sig_map)
            new_class.append(sig_map[sig])
        min_sizes[f] = len(sig_map)
        cur_class = new_class
    return min_sizes, [len(L) for L in layers], trans, st8


def main():
    minA, rawA = build_layered_dfa_modeA()
    print(f"Mode A raw layer sizes: {rawA}")
    print(f"Mode A MIN layer sizes: {minA}")
    assert minA == [1, 7, 9, 17, 28, 33, 40, 38, 6], f"Mode A mismatch: {minA}"

    minB, rawB, transB, st8B = build_layered_dfa_modeB()
    print(f"Mode B raw layer sizes: {rawB}")
    print(f"Mode B MIN layer sizes: {minB}")
    assert minB == [1, 7, 11, 33, 88, 179, 388, 588, 46], f"Mode B mismatch: {minB}"

    # Verify raw DFA vs naive O(8^2) interval DP on 5,000 random 8-file role strings!
    import random
    rng = random.Random(12345)
    for trial in range(5000):
        roles = [rng.randrange(7) for _ in range(8)]
        # Walk Mode B DFA
        s = 0
        for f in range(8):
            s = transB[f][s][roles[f]]
        got_mask = st8B[s]
        exp_mask = eval_modeB_naive(roles)
        assert got_mask == exp_mask, f"Mode B mismatch on {roles}: {got_mask} != {exp_mask}"
        # Also verify Mode A == min(w+b) over Mode B mask!
        expA = eval_modeA_naive(roles)
        min_wb = 5
        for i, (w, b) in enumerate(PAIRS15):
            if (got_mask >> i) & 1:
                min_wb = min(min_wb, w + b)
        assert expA == min_wb, f"Mode A vs Mode B min(w+b) mismatch on {roles}: {expA} != {min_wb}"

    print("CLEAN-ROOM 7-ROLE DFA VERIFIED: exact layer sizes match survey_report.md AND 5000/5000 random strings match naive DP + ModeA==min(w+b)!")


if __name__ == "__main__":
    main()
