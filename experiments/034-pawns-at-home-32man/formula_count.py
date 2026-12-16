r"""Way 1: Pure Exact Combinatorial Formula for 32-Man "Pawns-at-Home" Positions (D1).

Computes exact counts WITHOUT any BFS or state-space traversal, using ONLY:
  1. Exact generating-function / binomial parity sums E(L, D, m, s) over the
     81 rook-castling states R = (r0, r1, r2, r3) in {0, 1, 2}^4;
  2. Exact inclusion/partition over the check squares C_W = {d6, f6} (2 dark)
     and C_B = {d3, f3} (2 light) for non-check and single-check states;
  3. Exact subtraction of the 51 1-ply retro-blocked non-check states from the
     22 closed-form trap templates (11 White-trapped BTM + 11 Black-trapped WTM,
     20 non-empty), cross-checked directly against the algebraic necessary and
     sufficient inequality |(Orig_X(u1;R) U Orig_X(u2;R) U P_req(X;R)) \ {u1,u2}| <= 2.

Outputs:
  - Detailed human-readable tables to stdout (redirected to formula_count_output.txt)
  - Machine-readable 81-rook-state table to formula_subtables.tsv
"""
import ctypes
from itertools import combinations
from math import comb
import os

# Rule 2: BELOW_NORMAL_PRIORITY_CLASS (0x00004000)
ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# Square indexing: sq = rank * 8 + file (a1=0, h1=7, a8=56, h8=63)
FILES = "abcdefgh"
RANKS = "12345678"


def parse_sq(name: str) -> int:
    return (int(name[1]) - 1) * 8 + FILES.index(name[0])


def sq_name(sq: int) -> str:
    return FILES[sq & 7] + RANKS[sq >> 3]


def sq_col(sq: int) -> int:
    """0 = dark (a1=0), 1 = light (h1=1)."""
    return ((sq >> 3) + (sq & 7)) & 1


def castle_str(mask: int) -> str:
    s = ""
    if mask & 1:
        s += "K"
    if mask & 2:
        s += "Q"
    if mask & 4:
        s += "k"
    if mask & 8:
        s += "q"
    return s if s else "-"


def rook_castle_mask(r0: int, r1: int, r2: int, r3: int) -> int:
    """r0=wRa1(Q), r1=wRh1(K), r2=bRa8(q), r3=bRh8(k)."""
    return (1 if r1 == 0 else 0) | (2 if r0 == 0 else 0) | (4 if r3 == 0 else 0) | (8 if r2 == 0 else 0)


def rook_avail_squares(r0: int, r1: int, r2: int, r3: int) -> set[int]:
    """The 36 knight-available squares V(R)."""
    v = set(range(16, 48))  # a3..h6 (16 dark, 16 light)
    v.add(0 if r0 == 1 else 1)    # a1 (dark=0) if wRa1 on b1, else b1 (light=1)
    v.add(7 if r1 == 1 else 6)    # h1 (light=1) if wRh1 on g1, else g1 (dark=0)
    v.add(56 if r2 == 1 else 57)  # a8 (light=1) if bRa8 on b8, else b8 (dark=0)
    v.add(63 if r3 == 1 else 62)  # h8 (dark=0) if bRh8 on g8, else g8 (light=1)
    return v


def rook_light_dark_and_parity(r0: int, r1: int, r2: int, r3: int) -> tuple[int, int, int]:
    """Exact closed-form (L_R, D_R, p_R) for rook state R = (r0, r1, r2, r3).

    Middle 32 squares contribute 16 light and 16 dark.
    Extra 4 vacant squares contribute light indicators:
      e0 (b1->1, a1->0): 1 - [r0==1]
      e1 (g1->0, h1->1): [r1==1]
      e2 (b8->0, a8->1): [r2==1]
      e3 (g8->1, h8->0): 1 - [r3==1]
    So L_R = 18 + ([r1==1] + [r2==1]) - ([r0==1] + [r3==1]), D_R = 36 - L_R.
    Rook displacement parity: p_R = ([r0==1] + [r1==1] + [r2==1] + [r3==1]) mod 2.
    """
    d0 = 1 if r0 == 1 else 0
    d1 = 1 if r1 == 1 else 0
    d2 = 1 if r2 == 1 else 0
    d3 = 1 if r3 == 1 else 0
    L_R = 18 + (d1 + d2) - (d0 + d3)
    D_R = 36 - L_R
    p_R = (d0 + d1 + d2 + d3) & 1
    return L_R, D_R, p_R


def E_parity(L: int, D: int, m: int, parity: int) -> int:
    """Exact count of m-element subsets from L light + D dark squares
    whose number of light squares == parity (mod 2)."""
    tot = 0
    for j in range(parity & 1, m + 1, 2):
        tot += comb(L, j) * comb(D, m - j)
    return tot


def candidate_counts_for_rook(r0: int, r1: int, r2: int, r3: int) -> tuple[int, int, int, int, int, int]:
    """Pure closed-form combinatorial counts for fixed rook state R.

    Returns:
      (par_wtm, par_btm, cand_wtm_none, cand_wtm_wchk, cand_btm_none, cand_btm_bchk)
    """
    L_R, D_R, p_R = rook_light_dark_and_parity(r0, r1, r2, r3)

    # 1. Pre-check parity-valid counts (all 4 knights anywhere in V(R))
    # Choosing 2 wN and 2 bN from a 4-subset has C(4, 2) = 6 ways.
    par_wtm = 6 * E_parity(L_R, D_R, 4, p_R)
    par_btm = 6 * E_parity(L_R, D_R, 4, 1 - p_R)

    # Pools after separating C_B = {d3, f3} (2 light) and C_W = {d6, f6} (2 dark):
    UL = L_R - 2
    UD = D_R - 2

    # 2. Non-check candidate counts: no wN in C_W, no bN in C_B.
    # Let w0 in {0,1,2} = #wN in C_B (light), b0 in {0,1,2} = #bN in C_W (dark).
    def calc_none(req_parity: int) -> int:
        tot = 0
        for w0 in range(3):
            for b0 in range(3):
                m = 4 - w0 - b0
                tot += (
                    comb(2, w0)
                    * comb(2, b0)
                    * comb(m, 2 - w0)
                    * E_parity(UL, UD, m, (req_parity + w0) & 1)
                )
        return tot

    cand_wtm_none = calc_none(p_R)
    cand_btm_none = calc_none(1 - p_R)

    # 3. Single-check candidate counts:
    # WTM w_in_check: exactly 1 bN in C_B (2 choices, contributes +1 light),
    #   other bN not in C_B (b0 in {0,1} in C_W), neither wN in C_W (w0 in {0,1} in C_B \ {checker}).
    cand_wtm_wchk = 0
    for w0 in range(2):
        for b0 in range(2):
            m = 3 - w0 - b0
            cand_wtm_wchk += (
                2
                * comb(1, w0)
                * comb(2, b0)
                * comb(m, 2 - w0)
                * E_parity(UL, UD, m, (p_R + 1 + w0) & 1)
            )

    # BTM b_in_check: exactly 1 wN in C_W (2 choices, contributes 0 light),
    #   other wN not in C_W (w0 in {0,1} in C_B), neither bN in C_B (b0 in {0,1} in C_W \ {checker}).
    cand_btm_bchk = 0
    for w0 in range(2):
        for b0 in range(2):
            m = 3 - w0 - b0
            cand_btm_bchk += (
                2
                * comb(2, w0)
                * comb(1, b0)
                * comb(m, 1 - w0)
                * E_parity(UL, UD, m, ((1 - p_R) + w0) & 1)
            )

    # Algebraic identity proven in proof.md Lemma 4
    assert cand_wtm_wchk == cand_btm_bchk
    return par_wtm, par_btm, cand_wtm_none, cand_wtm_wchk, cand_btm_none, cand_btm_bchk


# ---------------------------------------------------------------------------
# Closed-form 1-ply retro-blocked trap templates (Theorem 5 in proof.md)
# ---------------------------------------------------------------------------
# Each template is (label, stm, trapped_pair, blocker_pair):
#   stm=1 (BTM): White just moved and is retro-blocked (trapped=wN, blockers=bN)
#   stm=0 (WTM): Black just moved and is retro-blocked (trapped=bN, blockers=wN)
WHITE_TRAP_TEMPLATES = [
    ("I.1", 1, ("a1", "h1"), ("b3", "g3")),
    ("I.2", 1, ("a1", "a8"), ("b3", "b6")),
    ("I.3", 1, ("a1", "h8"), ("b3", "g6")),
    ("I.4", 1, ("a1", "g8"), ("b3", "h6")),
    ("I.5", 1, ("h1", "a8"), ("g3", "b6")),
    ("I.6", 1, ("h1", "h8"), ("g3", "g6")),
    ("I.7", 1, ("h1", "g8"), ("g3", "h6")),
    ("I.8", 1, ("a8", "h8"), ("b6", "g6")),  # 0 states due to parity
    ("I.9", 1, ("a8", "g8"), ("b6", "h6")),
    ("II.1", 1, ("h1", "h5"), ("g3", "f4")),
    ("III.1", 1, ("g8", "h6"), ("g4", "f5")),
]

BLACK_TRAP_TEMPLATES = [
    ("I.1'", 0, ("a8", "h8"), ("b6", "g6")),
    ("I.2'", 0, ("a8", "a1"), ("b6", "b3")),
    ("I.3'", 0, ("a8", "h1"), ("b6", "g3")),
    ("I.4'", 0, ("a8", "g1"), ("b6", "h3")),
    ("I.5'", 0, ("h8", "a1"), ("g6", "b3")),
    ("I.6'", 0, ("h8", "h1"), ("g6", "g3")),
    ("I.7'", 0, ("h8", "g1"), ("g6", "h3")),
    ("I.8'", 0, ("a1", "h1"), ("b3", "g3")),
    ("I.9'", 0, ("a1", "g1"), ("b3", "h3")),  # 0 states due to parity
    ("II.1'", 0, ("h8", "h4"), ("g6", "f5")),
    ("III.1'", 0, ("g1", "h3"), ("g5", "f4")),
]


def eval_trap_templates() -> tuple[dict[tuple[int, int], int], list[tuple[str, int, int, tuple[str, str], tuple[str, str]]]]:
    """Evaluate the 22 analytical trap templates over all 81 rook states.

    For each template (trapped=X_knights, blockers=Y_knights) and rook state R:
      - All 4 knight squares must lie in V(R)
      - Every X-rook with lost castling right must have its partner square occupied
        by one of the 4 knights (equivalently: r_i == 1 if corner in knights else r_i == 0)
      - Exact parity (sum of knight colours + p_R) mod 2 == stm.
    """
    counts = {}  # (ri, stm) -> count
    instances = []
    for label, stm, tr_names, bl_names in WHITE_TRAP_TEMPLATES + BLACK_TRAP_TEMPLATES:
        tr = tuple(sorted(parse_sq(s) for s in tr_names))
        bl = tuple(sorted(parse_sq(s) for s in bl_names))
        knights = set(tr) | set(bl)
        k_par = sum(sq_col(s) for s in knights) & 1

        for ri in range(81):
            t = ri
            r3 = t % 3; t //= 3
            r2 = t % 3; t //= 3
            r1 = t % 3; t //= 3
            r0 = t
            V = rook_avail_squares(r0, r1, r2, r3)
            if not knights.issubset(V):
                continue
            # X-rooks retro-blocked condition:
            if stm == 1:  # X = White (r0, r1)
                if r0 != 0 and ((0 if r0 == 1 else 1) not in knights):
                    continue
                if r1 != 0 and ((7 if r1 == 1 else 6) not in knights):
                    continue
            else:  # X = Black (r2, r3)
                if r2 != 0 and ((56 if r2 == 1 else 57) not in knights):
                    continue
                if r3 != 0 and ((63 if r3 == 1 else 62) not in knights):
                    continue
            _, _, p_R = rook_light_dark_and_parity(r0, r1, r2, r3)
            if (k_par ^ p_R) != stm:
                continue
            counts[(ri, stm)] = counts.get((ri, stm), 0) + 1
            instances.append((label, ri, stm, tr_names, bl_names))
    return counts, instances


def algebraic_verify_retro_completeness(template_counts: dict[tuple[int, int], int]) -> int:
    """Independently solve the exact 1-ply retro-block inequality across all 81 rook states
    and all pairs of squares with |Orig_X(u; R)| <= 3, verifying the 22 templates miss 0 states."""
    KNIGHT_OFF = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
    CW = {parse_sq("d6"), parse_sq("f6")}
    CB = {parse_sq("d3"), parse_sq("f3")}

    def k_adj(s: int) -> list[int]:
        r, f = divmod(s, 8)
        return [(r + dr) * 8 + (f + df) for dr, df in KNIGHT_OFF if 0 <= r + dr < 8 and 0 <= f + df < 8]

    alg_counts: dict[tuple[int, int], int] = {}
    total = 0
    for ri in range(81):
        t = ri
        r3 = t % 3; t //= 3
        r2 = t % 3; t //= 3
        r1 = t % 3; t //= 3
        r0 = t
        V = rook_avail_squares(r0, r1, r2, r3)
        _, _, p_R = rook_light_dark_and_parity(r0, r1, r2, r3)
        for stm in (0, 1):
            X_is_W = (stm == 1)
            CX = CW if X_is_W else CB
            CY = CB if X_is_W else CW
            P_req = set()
            if X_is_W:
                if r0 != 0: P_req.add(0 if r0 == 1 else 1)
                if r1 != 0: P_req.add(7 if r1 == 1 else 6)
            else:
                if r2 != 0: P_req.add(56 if r2 == 1 else 57)
                if r3 != 0: P_req.add(63 if r3 == 1 else 62)

            Orig = {u: {v for v in k_adj(u) if v in V and v not in CX} for u in V - CX}
            low = sorted(u for u, s in Orig.items() if len(s) <= 3)
            for u1, u2 in combinations(low, 2):
                need_Y = (Orig[u1] | Orig[u2] | P_req) - {u1, u2}
                if len(need_Y) > 2 or (need_Y & CY):
                    continue
                rem = sorted(V - {u1, u2} - need_Y - CY)
                for extra in combinations(rem, 2 - len(need_Y)):
                    Y = need_Y | set(extra)
                    k_par = sum(sq_col(s) for s in (u1, u2, *Y)) & 1
                    if (k_par ^ p_R) == stm:
                        alg_counts[(ri, stm)] = alg_counts.get((ri, stm), 0) + 1
                        total += 1

    assert alg_counts == template_counts, "Template table != exhaustive inequality solution!"
    return total


def main() -> None:
    trap_counts, trap_instances = eval_trap_templates()
    alg_total = algebraic_verify_retro_completeness(trap_counts)
    assert alg_total == len(trap_instances) == 51

    # Totals & breakdowns
    par_wtm_tot = par_btm_tot = 0
    cand_wtm_none_tot = cand_wtm_wchk_tot = cand_btm_none_tot = cand_btm_bchk_tot = 0
    reach_wtm_none_tot = reach_wtm_wchk_tot = reach_btm_none_tot = reach_btm_bchk_tot = 0
    unreach_wtm_tot = unreach_btm_tot = 0

    castle_reach = {c: [0, 0, 0, 0] for c in range(16)}  # WTM_none, WTM_wchk, BTM_none, BTM_bchk
    castle_cand = {c: [0, 0, 0, 0] for c in range(16)}
    rook_rows = []

    for ri in range(81):
        t = ri
        r3 = t % 3; t //= 3
        r2 = t % 3; t //= 3
        r1 = t % 3; t //= 3
        r0 = t
        cm = rook_castle_mask(r0, r1, r2, r3)

        pw, pb, c_wn, c_wc, c_bn, c_bc = candidate_counts_for_rook(r0, r1, r2, r3)
        u_w = trap_counts.get((ri, 0), 0)  # WTM unreachable (Black trapped)
        u_b = trap_counts.get((ri, 1), 0)  # BTM unreachable (White trapped)

        r_wn = c_wn - u_w
        r_wc = c_wc
        r_bn = c_bn - u_b
        r_bc = c_bc

        par_wtm_tot += pw
        par_btm_tot += pb
        cand_wtm_none_tot += c_wn
        cand_wtm_wchk_tot += c_wc
        cand_btm_none_tot += c_bn
        cand_btm_bchk_tot += c_bc
        reach_wtm_none_tot += r_wn
        reach_wtm_wchk_tot += r_wc
        reach_btm_none_tot += r_bn
        reach_btm_bchk_tot += r_bc
        unreach_wtm_tot += u_w
        unreach_btm_tot += u_b

        for idx, val in enumerate((r_wn, r_wc, r_bn, r_bc)):
            castle_reach[cm][idx] += val
        for idx, val in enumerate((c_wn, c_wc, c_bn, c_bc)):
            castle_cand[cm][idx] += val

        rook_rows.append((ri, r0, r1, r2, r3, cm, r_wn, r_wc, r_bn, r_bc, c_wn, c_wc, c_bn, c_bc, u_w + u_b))

    # Write machine-readable TSV
    tsv_path = os.path.join(OUT_DIR, "formula_subtables.tsv")
    with open(tsv_path, "w", encoding="utf-8") as f:
        f.write("ri\tr0\tr1\tr2\tr3\tcastle\tWTM_none\tWTM_wchk\tBTM_none\tBTM_bchk\tcand_WTM_none\tcand_WTM_wchk\tcand_BTM_none\tcand_BTM_bchk\n")
        for ri, r0, r1, r2, r3, cm, r_wn, r_wc, r_bn, r_bc, c_wn, c_wc, c_bn, c_bc, _ in rook_rows:
            f.write(f"{ri}\t{r0}\t{r1}\t{r2}\t{r3}\t{castle_str(cm)}\t{r_wn}\t{r_wc}\t{r_bn}\t{r_bc}\t{c_wn}\t{c_wc}\t{c_bn}\t{c_bc}\n")

    # Human-readable summary report
    raw_total = 81 * comb(36, 2) * comb(34, 2) * 2
    par_total = par_wtm_tot + par_btm_tot
    cand_total = cand_wtm_none_tot + cand_wtm_wchk_tot + cand_btm_none_tot + cand_btm_bchk_tot
    reach_wtm_tot = reach_wtm_none_tot + reach_wtm_wchk_tot
    reach_btm_tot = reach_btm_none_tot + reach_btm_bchk_tot
    reach_total = reach_wtm_tot + reach_btm_tot

    print("=== Way 1: Exact Combinatorial Formula for 32-Man Pawns-at-Home (D1) ===")
    print(f"raw_36sq_states: {raw_total}")
    print(f"parity_valid_total: {par_total} (WTM={par_wtm_tot}, BTM={par_btm_tot})")
    print(f"candidate_total (parity + no NTM check + no dbl check): {cand_total}")
    print(f"  cand_WTM: {cand_wtm_none_tot + cand_wtm_wchk_tot} (none={cand_wtm_none_tot}, w_in_check={cand_wtm_wchk_tot})")
    print(f"  cand_BTM: {cand_btm_none_tot + cand_btm_bchk_tot} (none={cand_btm_none_tot}, b_in_check={cand_btm_bchk_tot})")
    print(f"retro_blocked_1ply_subtraction: {unreach_wtm_tot + unreach_btm_tot} (WTM={unreach_wtm_tot}, BTM={unreach_btm_tot}) [algebraic completeness check: {alg_total} == 51 PASS]")
    print(f"exact_reachable_total: {reach_total} (WTM={reach_wtm_tot}, BTM={reach_btm_tot})")
    print(f"exact_reachable_by_check: none={reach_wtm_none_tot + reach_btm_none_tot} w_in_check={reach_wtm_wchk_tot} b_in_check={reach_btm_bchk_tot}")

    print("\n=== Trap Template Breakdown (22 analytical templates -> 51 states) ===")
    by_tpl: dict[str, int] = {}
    for label, _, _, _, _ in trap_instances:
        by_tpl[label] = by_tpl.get(label, 0) + 1
    for label, stm, tr, bl in WHITE_TRAP_TEMPLATES + BLACK_TRAP_TEMPLATES:
        side = "BTM (W trapped)" if stm == 1 else "WTM (B trapped)"
        print(f"  {label:5s}  {side:15s}  trapped={tr}  blockers={bl}  count={by_tpl.get(label, 0)}")

    print("\n=== Breakdown by Castling Mask (16) ===")
    print("mask\tstr\tWTM_none\tWTM_wchk\tBTM_none\tBTM_bchk\treach_sum\tcand_sum\tunreach")
    for c in range(16):
        r = castle_reach[c]
        cd = castle_cand[c]
        rsum = sum(r)
        csum = sum(cd)
        print(f"{c}\t{castle_str(c)}\t{r[0]}\t{r[1]}\t{r[2]}\t{r[3]}\t{rsum}\t{csum}\t{csum - rsum}")

    print("\n=== Breakdown by All 81 Rook States (r0,r1,r2,r3) ===")
    print("ri\tr0r1r2r3\tcastle\tWTM_none\tWTM_wchk\tBTM_none\tBTM_bchk\treach_sum\tunreach")
    for ri, r0, r1, r2, r3, cm, r_wn, r_wc, r_bn, r_bc, _, _, _, _, u in rook_rows:
        rsum = r_wn + r_wc + r_bn + r_bc
        print(f"{ri}\t{r0}{r1}{r2}{r3}\t{castle_str(cm)}\t{r_wn}\t{r_wc}\t{r_bn}\t{r_bc}\t{rsum}\t{u}")

    print(f"\nSaved formula_subtables.tsv to: {tsv_path}")


if __name__ == "__main__":
    main()
