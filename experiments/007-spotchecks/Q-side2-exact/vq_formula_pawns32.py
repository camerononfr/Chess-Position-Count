#!/usr/bin/env python3
"""
V-Q Clean-Room Independent Combinatorial Formula for 32-Man Pawns-at-Home (Task 4).
Built strictly from first principles without reading experiments/034-pawns-at-home-32man/.
"""
import ctypes
import json
import math
import time
from collections import defaultdict
from pathlib import Path

# Mandatory low process priority (BELOW_NORMAL_PRIORITY_CLASS = 0x00004000)
ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)


def sq_col(f: int, r: int) -> int:
    # a1=(0,0) -> 0 (dark), h1=(7,0) -> 1 (light), a8=(0,7) -> 1 (light), h8=(7,7) -> 0 (dark)
    return (f + r) & 1


def cr_mask_str(mask: int) -> str:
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


def main() -> None:
    t0 = time.perf_counter()

    # Rook state tuple (r0, r1, r2, r3) in {0,1,2}^4:
    # r0 (wRa1): 0 = a1 with Q, 1 = a1 no Q, 2 = b1 no Q
    # r1 (wRh1): 0 = h1 with K, 1 = h1 no K, 2 = g1 no K
    # r2 (bRa8): 0 = a8 with q, 1 = a8 no q, 2 = b8 no q
    # r3 (bRh8): 0 = h8 with k, 1 = h8 no k, 2 = g8 no k
    #
    # Square colours of the 8 outer rook/knight squares:
    # a1=(0,0):0, b1=(1,0):1, g1=(6,0):0, h1=(7,0):1
    # a8=(0,7):1, b8=(1,7):0, g8=(6,7):1, h8=(7,7):0
    #
    # Middle 32 squares (ranks 3..6): 16 Light (col=1) and 16 Dark (col=0).
    # Checking squares for knights:
    #   A = {d3=(3,2), f3=(5,2)}: both Light (col=1); Black knights here check wKe1.
    #   B = {d6=(3,5), f6=(5,5)}: both Dark  (col=0); White knights here check bKe8.
    assert sq_col(3, 2) == 1 and sq_col(5, 2) == 1
    assert sq_col(3, 5) == 0 and sq_col(5, 5) == 0

    grand_total = 0
    by_stm = [0, 0]  # 0=WTM, 1=BTM
    by_cr = [0] * 16
    by_cr_stm = [[0, 0] for _ in range(16)]
    by_chk = defaultdict(int)  # none_wtm, none_btm, w_in_check, b_in_check
    by_rook = {}

    # Also track pre-check parity-valid total (C29 item 4 cross-check: 28,627,830)
    pre_check_total = 0
    pre_check_stm = [0, 0]

    for r0 in range(3):
        wRa_sq = (0, 0) if r0 < 2 else (1, 0)
        free0_col = sq_col(1, 0) if r0 < 2 else sq_col(0, 0)
        bitQ = 2 if r0 == 0 else 0
        for r1 in range(3):
            wRh_sq = (7, 0) if r1 < 2 else (6, 0)
            free1_col = sq_col(6, 0) if r1 < 2 else sq_col(7, 0)
            bitK = 1 if r1 == 0 else 0
            for r2 in range(3):
                bRa_sq = (0, 7) if r2 < 2 else (1, 7)
                free2_col = sq_col(1, 7) if r2 < 2 else sq_col(0, 7)
                bitq = 8 if r2 == 0 else 0
                for r3 in range(3):
                    bRh_sq = (7, 7) if r3 < 2 else (6, 7)
                    free3_col = sq_col(6, 7) if r3 < 2 else sq_col(7, 7)
                    bitk = 4 if r3 == 0 else 0

                    cr = bitK | bitQ | bitk | bitq
                    rW_par = sq_col(*wRa_sq) ^ sq_col(*wRh_sq)
                    rB_par = sq_col(*bRa_sq) ^ sq_col(*bRh_sq)

                    nL = 16 + free0_col + free1_col + free2_col + free3_col
                    nD = 36 - nL
                    L_safe = nL - 2  # excluding A={d3, f3} (both Light)
                    D_safe = nD - 2  # excluding B={d6, f6} (both Dark)

                    rk_tot = 0
                    rk_wtm = 0
                    rk_btm = 0
                    rk_wchk = 0
                    rk_bchk = 0

                    # Distribute 2 white knights across (A, B, L_safe, D_safe)
                    # and 2 black knights disjointly across remaining squares
                    for wA in range(3):
                        for wB in range(3 - wA):
                            for wL in range(3 - wA - wB):
                                wD = 2 - wA - wB - wL
                                ways_w = (
                                    math.comb(2, wA)
                                    * math.comb(2, wB)
                                    * math.comb(L_safe, wL)
                                    * math.comb(D_safe, wD)
                                )
                                if ways_w == 0:
                                    continue
                                nW_par = (wA + wL) & 1
                                phi_W = rW_par ^ nW_par

                                remA = 2 - wA
                                remB = 2 - wB
                                remL = L_safe - wL
                                remD = D_safe - wD

                                for bA in range(min(2, remA) + 1):
                                    for bB in range(min(2 - bA, remB) + 1):
                                        for bL in range(min(2 - bA - bB, remL) + 1):
                                            bD = 2 - bA - bB - bL
                                            if bD > remD:
                                                continue
                                            ways_b = (
                                                math.comb(remA, bA)
                                                * math.comb(remB, bB)
                                                * math.comb(remL, bL)
                                                * math.comb(remD, bD)
                                            )
                                            if ways_b == 0:
                                                continue
                                            ways = ways_w * ways_b
                                            nB_par = (bA + bL) & 1
                                            phi_B = rB_par ^ nB_par

                                            # Bipartite parity invariant:
                                            # At S_0: rW_par=1, nW_par=1 -> phi_W=0; rB_par=1, nB_par=1 -> phi_B=0; stm=0.
                                            # Each White move flips phi_W; each Black move flips phi_B.
                                            # So stm == (phi_W ^ phi_B).
                                            stm = phi_W ^ phi_B
                                            pre_check_total += ways
                                            pre_check_stm[stm] += ways

                                            w_chk = bA
                                            b_chk = wB

                                            if stm == 0:
                                                # WTM: Black king cannot be in check; White king cannot be double-checked
                                                if b_chk > 0 or w_chk > 1:
                                                    continue
                                                rk_tot += ways
                                                rk_wtm += ways
                                                by_stm[0] += ways
                                                by_cr[cr] += ways
                                                by_cr_stm[cr][0] += ways
                                                if w_chk == 0:
                                                    by_chk["none_wtm"] += ways
                                                else:
                                                    by_chk["w_in_check"] += ways
                                                    rk_wchk += ways
                                            else:
                                                # BTM: White king cannot be in check; Black king cannot be double-checked
                                                if w_chk > 0 or b_chk > 1:
                                                    continue
                                                rk_tot += ways
                                                rk_btm += ways
                                                by_stm[1] += ways
                                                by_cr[cr] += ways
                                                by_cr_stm[cr][1] += ways
                                                if b_chk == 0:
                                                    by_chk["none_btm"] += ways
                                                else:
                                                    by_chk["b_in_check"] += ways
                                                    rk_bchk += ways

                    grand_total += rk_tot
                    rk_key = f"{r0}{r1}{r2}{r3}"
                    by_rook[rk_key] = {
                        "total": rk_tot,
                        "wtm": rk_wtm,
                        "btm": rk_btm,
                        "w_in_check": rk_wchk,
                        "b_in_check": rk_bchk,
                        "cr": cr_mask_str(cr),
                    }

    dt = time.perf_counter() - t0
    print(f"=== V-Q Clean-Room Formula: 32-Man Pawns-at-Home ===")
    print(f"Elapsed: {dt:.4f} s")
    print(f"Pre-check parity-valid total: {pre_check_total:,} (WTM {pre_check_stm[0]:,} + BTM {pre_check_stm[1]:,})")
    assert pre_check_total == 28_627_830
    assert pre_check_stm[0] == 14_315_382 and pre_check_stm[1] == 14_312_448
    print(f"Formula Grand Total:          {grand_total:,}")
    print(f"  WTM:                        {by_stm[0]:,}")
    print(f"  BTM:                        {by_stm[1]:,}")
    print(f"  Check breakdown:")
    print(f"    none (WTM):               {by_chk['none_wtm']:,}")
    print(f"    none (BTM):               {by_chk['none_btm']:,}")
    print(f"    none (total):             {by_chk['none_wtm'] + by_chk['none_btm']:,}")
    print(f"    w_in_check (WTM leaves):  {by_chk['w_in_check']:,}")
    print(f"    b_in_check (BTM leaves):  {by_chk['b_in_check']:,}")
    print(f"\nBy 16 castling masks:")
    for mask in range(16):
        print(
            f"  mask={mask:2d} ({cr_mask_str(mask):>4s}): total={by_cr[mask]:10,d}  "
            f"WTM={by_cr_stm[mask][0]:10,d}  BTM={by_cr_stm[mask][1]:10,d}"
        )

    out_json = Path(__file__).parent / "vq_formula_pawns32.json"
    out_json.write_text(
        json.dumps(
            {
                "pre_check_total": pre_check_total,
                "pre_check_wtm": pre_check_stm[0],
                "pre_check_btm": pre_check_stm[1],
                "grand_total": grand_total,
                "wtm": by_stm[0],
                "btm": by_stm[1],
                "check_breakdown": dict(by_chk),
                "by_cr": {
                    cr_mask_str(m): {
                        "total": by_cr[m],
                        "wtm": by_cr_stm[m][0],
                        "btm": by_cr_stm[m][1],
                    }
                    for m in range(16)
                },
                "by_rook": by_rook,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved JSON to {out_json}")


if __name__ == "__main__":
    main()
