"""
Check:
  1. Exact L-R palindrome symmetry of Mode B DFA (all 7^8 = 5,764,801 role strings? Or exact DFA isomorphism!)
  2. Exact flip (colour-swap + vertical reverse) symmetry of Mode B DFA (wM <-> bM).
  3. Per-(wM, bM) minimized DFA sizes & layer sizes for all 15 buckets (wM + bM <= 4).
  4. Unconstrained single-file transition sparsity for fast clean-room DP.
"""
import ctypes
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )
except Exception:
    pass

from vp_5b_dfa_clean import (
    ROLE_MASKS, PAIRS15, PAIR_IDX, build_layered_dfa_modeB, eval_modeB_naive
)


def main():
    minB, rawB, transB, st8B = build_layered_dfa_modeB()

    # 1. Minimize per-(wM, bM) single-bucket DFAs!
    print("=== Per-(wM, bM) Single-Bucket Minimized DFA Layer Sizes ===")
    total_states_sum = 0
    for idx, (wM, bM) in enumerate(PAIRS15):
        # Layer 8 output: 1 if FAIL (bit idx == 0), 0 if PASS (bit idx == 1)
        cur_class = [0 if ((m >> idx) & 1) else 1 for m in st8B]
        sizes = [0] * 9
        sizes[8] = len(set(cur_class))
        for f in range(7, -1, -1):
            sig_map = {}
            nxt_class = []
            for row in transB[f]:
                sig = tuple(cur_class[nxt] for nxt in row)
                if sig not in sig_map:
                    sig_map[sig] = len(sig_map)
                nxt_class.append(sig_map[sig])
            sizes[f] = len(sig_map)
            cur_class = nxt_class
        total_states_sum += max(sizes)
        print(f"  ({wM},{bM}) [caps={wM+bM}]: {sizes}  (max={max(sizes)})")
    print(f"Sum of max layer sizes across all 15 buckets: {total_states_sum} (vs joint Mode B max=588)")

    # 2. Check exact L-R palindrome symmetry & flip symmetry on 20,000 random 8-file role strings!
    # Under flip (colour swap + vertical reverse):
    #   role 0 (OTHER) -> 0
    #   role 1 (W_TGT: WW, WWB, WBW) -> 2 (B_TGT: BB, WBB, BWB)
    #   role 2 (B_TGT) -> 1 (W_TGT)
    #   role 3 (W) -> 4 (B)
    #   role 4 (B) -> 3 (W)
    #   role 5 (WB) -> 5 (WB)
    #   role 6 ("") -> 6 ("")
    FLIP_ROLE = [0, 2, 1, 4, 3, 5, 6]
    # Under flip, (wM, bM) swaps to (bM, wM)
    def flip_mask(m):
        out = 0
        for i, (w, b) in enumerate(PAIRS15):
            if (m >> i) & 1:
                out |= 1 << PAIR_IDX[(b, w)]
        return out

    import random
    rng = random.Random(2026)
    for _ in range(20000):
        roles = [rng.randrange(7) for _ in range(8)]
        def run_dfa(rs):
            s = 0
            for f in range(8):
                s = transB[f][s][rs[f]]
            return st8B[s]
        m = run_dfa(roles)
        m_rev = run_dfa(roles[::-1])
        assert m == m_rev, f"Palindrome fail on {roles}"
        m_flip = run_dfa([FLIP_ROLE[r] for r in roles])
        assert m_flip == flip_mask(m), f"Flip symmetry fail on {roles}"
    print("PALINDROME (L-R) & FLIP (W<->B + vert) SYMMETRY: 20,000/20,000 PASS!")


if __name__ == "__main__":
    main()
