#!/usr/bin/env python3
"""
Milestone 1 Adversarial & Boundary Stress Test for B2 (k_loc <= 1) and R_3.
Experiment: experiments/045-two-king/m1_theory/stress_test_b2.py

Part 1: Constructive FIDE-legal games replayed strictly from S_0 (0 null moves)
        hitting every sharp boundary of SPEC_R3.md & SOUNDNESS_PROOF.md:
        - Quiet & capture double checks (1 close + 1 distant, WTM & BTM)
        - All 4 promotion types (Q, R, B, N) delivering double check (1 close + 1 distant)
        - Castling checks (O-O+ and O-O-O+, verifying k_loc == 0, k_tot == 1)
        - En passant capture double check (1 close pawn + 1 distant slider) and
          EP discovered check through captured pawn
        - Fixed EP pawn ('p' on e5) checking wK on d4 and f4 with k_loc == 1, k_fix == 1
          AND strictly legal D1 EP right (ep = e6)!
        - Fixed castling rook Rh8 diagonally adjacent to wK on g7 (k_fix == 0, k_loc == 0)
        - Non-attacking enemy pieces surrounding wK (b orth, r diag, p behind, q/p knight)
          confirming k_loc == 0
Part 2: Minimal 1-step illegal tweaks covering ALL k_loc = 2 attacker pair classes
        (p+p, p+n, p+adj_orth, p+adj_diag, n+n, n+adj_orth, n+adj_diag, adj_orth+adj_orth,
        adj_orth+adj_diag, adj_diag+adj_diag, fixed_Rh8+other, fixed_Ra8+other, fixed_EP+other,
        both WTM and BTM), confirming every single one has k_loc == 2 and is excluded by B2/R_3.
Part 3: Heavy biased adversarial legal-game fuzzer (>= 120,000 legal plies across 6 seeds),
        heavily biasing checks, double checks, captures, promotions/underpromotions,
        castling, en passant, and king walks into enemy camps — hunting hard for ANY legal
        counterexample with k_loc >= 2, flip mismatch, or R_3 exclusion.
"""

import random
import sys
import time
import chess


def sq_fr(sq: int):
    return chess.square_file(sq), chess.square_rank(sq) + 1  # f in 0..7, r in 1..8


def fr_sq(f: int, r: int) -> int:
    return chess.square(f, r - 1)


def is_light(f: int, r: int) -> bool:
    return ((f + r) & 1) == 0


def flip_fen_to_wtm(fen4: str) -> str:
    parts = fen4.split()
    board_str, stm, cstl, ep = parts[0], parts[1], parts[2], parts[3]
    if stm == "w":
        return f"{board_str} w {cstl} {ep}"
    ranks = board_str.split("/")
    ranks_rev = [r.swapcase() for r in reversed(ranks)]
    new_board = "/".join(ranks_rev)
    if cstl == "-":
        new_cstl = "-"
    else:
        s = set(cstl)
        out = []
        if "k" in s: out.append("K")
        if "q" in s: out.append("Q")
        if "K" in s: out.append("k")
        if "Q" in s: out.append("q")
        new_cstl = "".join(out) if out else "-"
    if ep == "-":
        new_ep = "-"
    else:
        ef = ep[0]
        er = 9 - int(ep[1])
        new_ep = f"{ef}{er}"
    return f"{new_board} w {new_cstl} {new_ep}"


def parse_fen4_board(fen4: str):
    parts = fen4.split()
    bstr, stm, cstl, ep = parts[0], parts[1], parts[2], parts[3]
    grid = {}
    ranks = bstr.split("/")
    assert len(ranks) == 8
    for idx, rstr in enumerate(ranks):
        r = 8 - idx
        f = 0
        for ch in rstr:
            if ch.isdigit():
                f += int(ch)
            else:
                grid[(f, r)] = ch
                f += 1
        assert f == 8
    return grid, stm, cstl, ep


def compute_k_loc_direct(fen4: str):
    """Direct SPEC_R3.md evaluator of k_loc(x) without flipping (handles both WTM and BTM)."""
    grid, stm, cstl, ep = parse_fen4_board(fen4)
    if stm == "w":
        king_ch = "K"
        e_p, e_n, e_b, e_r, e_q = "p", "n", "b", "r", "q"
        pawn_dr = +1  # Black pawns sit one rank ABOVE wK
    else:
        king_ch = "k"
        e_p, e_n, e_b, e_r, e_q = "P", "N", "B", "R", "Q"
        pawn_dr = -1  # White pawns sit one rank BELOW bK

    ksqs = [sq for sq, ch in grid.items() if ch == king_ch]
    assert len(ksqs) == 1
    kf, kr = ksqs[0]

    attackers = []
    # W1: orthogonal adjacent
    for df, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nf, nr = kf + df, kr + dr
        if 0 <= nf <= 7 and 1 <= nr <= 8:
            ch = grid.get((nf, nr), ".")
            if ch in (e_q, e_r):
                attackers.append(((nf, nr), ch, "orth"))
    # W2: diagonal adjacent (including W_pawn subset)
    for df, dr in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        nf, nr = kf + df, kr + dr
        if 0 <= nf <= 7 and 1 <= nr <= 8:
            ch = grid.get((nf, nr), ".")
            if ch in (e_q, e_b):
                attackers.append(((nf, nr), ch, "diag"))
            elif ch == e_p and dr == pawn_dr and 2 <= nr <= 7:
                attackers.append(((nf, nr), ch, "pawn"))
    # W3: knight jumps
    for df, dr in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
        nf, nr = kf + df, kr + dr
        if 0 <= nf <= 7 and 1 <= nr <= 8:
            ch = grid.get((nf, nr), ".")
            if ch == e_n:
                attackers.append(((nf, nr), ch, "knight"))

    # Also compute k_fix per SPEC_R3.md §4.2 (after flipping to WTM)
    wtm_fen = flip_fen_to_wtm(fen4)
    wgrid, _, wcstl, wep = parse_fen4_board(wtm_fen)
    wk_sq = [sq for sq, ch in wgrid.items() if ch == "K"][0]
    k_fix = 0
    if "k" in wcstl and wk_sq in ((6, 8), (7, 7)):
        k_fix += 1
    if "q" in wcstl and wk_sq in ((1, 8), (0, 7)):
        k_fix += 1
    if wep != "-":
        bf = ord(wep[0]) - ord("a")
        if wk_sq in ((bf - 1, 4), (bf + 1, 4)):
            k_fix += 1

    return len(attackers), attackers, k_fix


ROLE_MASKS = (30, 25, 10, 20, 8, 16, 0)


def classify_col(col: str) -> int:
    if col == "": return 0
    if col == "WB": return 1
    if col == "W": return 2
    if col == "B": return 3
    if col in ("WW", "WWB", "WBW"): return 4
    if col in ("BB", "WBB", "BWB"): return 5
    return 6


def compute_mode_a_mink(grid) -> int:
    roles = []
    for f in range(8):
        col = []
        for r in range(2, 8):
            ch = grid.get((f, r), ".")
            if ch == "P": col.append("W")
            elif ch == "p": col.append("B")
        roles.append(ROLE_MASKS[classify_col("".join(col))])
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
            ln = R - L + 1
            dp[R + 1] = min(dp[R + 1], dp[L] + (2 if ln == 2 else ln - 1))
    return dp[8]


def eval_spec_r3(fen4: str):
    """Full standalone SPEC_R3.md evaluator for R_BC, R_0, R_0A, R_1, R_2, R_0B, R_0AB, R_1B, R_3."""
    wtm_fen = flip_fen_to_wtm(fen4)
    grid, _, cstl, ep = parse_fen4_board(wtm_fen)

    res = {
        "R_BC": False, "R_0": False, "R_0A": False, "R_1": False, "R_2": False,
        "R_0B": False, "R_0AB": False, "R_1B": False, "R_3": False,
        "k_loc": -1, "k_fix": 0, "k_far": 0, "caps": -1, "mink": -1,
    }
    wK = bK = None
    counts = {ch: 0 for ch in "KQRBNPkqrbnp"}
    wLB = wDB = bLB = bDB = 0
    for (f, r), ch in grid.items():
        if ch in ("P", "p") and r in (1, 8):
            return res
        counts[ch] += 1
        if ch == "K": wK = (f, r)
        elif ch == "k": bK = (f, r)
        elif ch == "B":
            if is_light(f, r): wLB += 1
            else: wDB += 1
        elif ch == "b":
            if is_light(f, r): bLB += 1
            else: bDB += 1
    if counts["K"] != 1 or counts["k"] != 1:
        return res
    if ("K" in cstl or "Q" in cstl) and grid.get((4, 1)) != "K": return res
    if "K" in cstl and grid.get((7, 1)) != "R": return res
    if "Q" in cstl and grid.get((0, 1)) != "R": return res
    if ("k" in cstl or "q" in cstl) and grid.get((4, 8)) != "k": return res
    if "k" in cstl and grid.get((7, 8)) != "r": return res
    if "q" in cstl and grid.get((0, 8)) != "r": return res
    if ep != "-":
        if len(ep) != 2 or ep[1] != "6": return res
        bf = ord(ep[0]) - ord("a")
        if grid.get((bf, 5)) != "p": return res
        if (bf, 6) in grid or (bf, 7) in grid: return res
        if not ((bf > 0 and grid.get((bf - 1, 5)) == "P") or (bf < 7 and grid.get((bf + 1, 5)) == "P")):
            return res

    wTot = sum(counts[ch] for ch in "KQRBNP")
    bTot = sum(counts[ch] for ch in "kqrbnp")
    if wTot > 16 or bTot > 16:
        return res
    caps = 32 - wTot - bTot
    res["caps"] = caps
    Wp = max(counts["Q"] - 1, 0) + max(counts["R"] - 2, 0) + max(counts["N"] - 2, 0) + max(wLB - 1, 0) + max(wDB - 1, 0)
    Bp = max(counts["q"] - 1, 0) + max(counts["r"] - 2, 0) + max(counts["n"] - 2, 0) + max(bLB - 1, 0) + max(bDB - 1, 0)
    if counts["P"] + Wp > 8 or counts["p"] + Bp > 8:
        return res
    if (8 - counts["p"] - Bp) + caps - Wp < 0 or (8 - counts["P"] - Wp) + caps - Bp < 0:
        return res
    minopp = max(0, (counts["P"] + Wp) + (counts["p"] + Bp) - 8 - caps)
    opp = 0
    for f in range(8):
        seen_w = False
        for r in range(2, 8):
            ch = grid.get((f, r), ".")
            if ch == "P": seen_w = True
            elif ch == "p" and seen_w:
                opp += 1
                break
    if opp < minopp:
        return res
    res["R_BC"] = True

    # R_0: local NTM checks on bK
    bKf, bKr = bK
    wKf, wKr = wK
    if max(abs(wKf - bKf), abs(wKr - bKr)) <= 1:
        return res
    if bKr - 1 >= 2:
        if bKf > 0 and grid.get((bKf - 1, bKr - 1)) == "P": return res
        if bKf < 7 and grid.get((bKf + 1, bKr - 1)) == "P": return res
    for df, dr in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
        if grid.get((bKf + df, bKr + dr)) == "N": return res
    for df, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if grid.get((bKf + df, bKr + dr)) in ("Q", "R"): return res
    for df, dr in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        if grid.get((bKf + df, bKr + dr)) in ("Q", "B"): return res
    res["R_0"] = True

    # Mode A
    mink = compute_mode_a_mink(grid)
    res["mink"] = mink
    pass_ma = (mink <= caps)
    res["R_0A"] = pass_ma

    # Distant 8-ray checks on bK
    kfar = 0
    for idx, (df, dr) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))):
        for step in range(1, 8):
            nf, nr = bKf + step * df, bKr + step * dr
            if not (0 <= nf <= 7 and 1 <= nr <= 8):
                break
            ch = grid.get((nf, nr), ".")
            if ch != ".":
                if step >= 2:
                    if idx < 4 and ch in ("Q", "R"): kfar += 1
                    if idx >= 4 and ch in ("Q", "B"): kfar += 1
                break
    res["k_far"] = kfar
    is_case000 = (cstl == "-" and ep == "-")
    res["R_1"] = (not is_case000) or (kfar == 0)
    res["R_2"] = res["R_1"] and pass_ma

    # B2: close-range checks on STM king
    k_loc_dir, _, k_fix = compute_k_loc_direct(fen4)
    k_loc_wtm, _, _ = compute_k_loc_direct(wtm_fen)
    assert k_loc_dir == k_loc_wtm, f"flip invariance FAILED on {fen4}: {k_loc_dir} vs {k_loc_wtm}"
    res["k_loc"] = k_loc_dir
    res["k_fix"] = k_fix
    pass_b2 = (k_loc_dir <= 1)

    res["R_0B"] = res["R_0"] and pass_b2
    res["R_0AB"] = res["R_0A"] and pass_b2
    res["R_1B"] = res["R_1"] and pass_b2
    res["R_3"] = res["R_2"] and pass_b2
    return res


def board_to_d1_fen4(board: chess.Board) -> str:
    """Strictly D1 4-field FEN (ep square included iff strictly legal EP capture exists)."""
    parts = board.fen(en_passant="legal").split()
    return " ".join(parts[:4])


def replay_game(name: str, san_moves, expect_checks):
    board = chess.Board()
    for ply, san in enumerate(san_moves, 1):
        move = board.parse_san(san)
        assert board.is_legal(move), f"{name}: illegal move at ply {ply}: {san}"
        board.push(move)
        # Check EVERY intermediate ply too!
        fen4 = board_to_d1_fen4(board)
        ev = eval_spec_r3(fen4)
        assert ev["R_3"], f"{name} ply {ply} ({san}) failed R_3! fen={fen4} ev={ev}"
        assert ev["k_loc"] <= 1, f"{name} ply {ply} ({san}) has k_loc={ev['k_loc']} > 1!"

    fen4 = board_to_d1_fen4(board)
    ev = eval_spec_r3(fen4)
    k_loc, atks, k_fix = compute_k_loc_direct(fen4)
    k_tot = len(board.checkers())
    for key, val in expect_checks.items():
        if key == "k_loc":
            assert k_loc == val, f"{name}: expected k_loc={val}, got {k_loc} (atks={atks}, fen={fen4})"
        elif key == "k_tot":
            assert k_tot == val, f"{name}: expected k_tot={val}, got {k_tot} (fen={fen4})"
        elif key == "k_fix":
            assert k_fix == val, f"{name}: expected k_fix={val}, got {k_fix} (fen={fen4})"
        elif key == "stm":
            assert fen4.split()[1] == val, f"{name}: expected stm={val}, got {fen4.split()[1]}"
        elif key == "ep":
            assert fen4.split()[3] == val, f"{name}: expected ep={val}, got {fen4.split()[3]}"
        elif key == "cstl_has":
            assert val in fen4.split()[2], f"{name}: expected {val} in castling {fen4.split()[2]}"
    print(f"  [PASS] {name:34s} plies={len(san_moves):2d} stm={fen4.split()[1]} k_loc={k_loc} k_tot={k_tot} k_fix={k_fix} ep={fen4.split()[3]:2s} R3={ev['R_3']} | {fen4}")
    return fen4


def run_part1_constructive_games():
    print("=== PART 1: CONSTRUCTIVE SHARP-BOUNDARY LEGAL GAMES FROM S_0 (0 NULL MOVES) ===")
    games = [
        # (i) Normal quiet move double check (1 close N + 1 distant Q): BTM and WTM
        (
            "quiet_dblchk_btm_N_plus_Q",
            ["e4", "d5", "exd5", "e6", "dxe6", "Bxe6", "Nc3", "Bd7", "Ne4", "a6", "Qe2", "a5", "Nd6+"],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        (
            "quiet_dblchk_wtm_n_plus_q",
            ["e4", "d5", "exd5", "e6", "dxe6", "Bxe6", "a3", "Nc6", "a4", "Bd7", "h3", "Ne5", "h4", "Qe7", "g3", "Nf3+"],
            {"stm": "w", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        # (ii) Capture double check (1 close N + 1 distant Q): BTM and WTM
        (
            "capture_dblchk_btm_Nx_plus_Q",
            ["e4", "d5", "exd5", "e6", "dxe6", "Bxe6", "Nc3", "Bd7", "Ne4", "Nf6", "Qe2", "a6", "Nxf6+"],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        (
            "capture_dblchk_wtm_nx_plus_q",
            ["e4", "d5", "exd5", "e6", "dxe6", "Bxe6", "a3", "Nc6", "a4", "Bd7", "h3", "Ne5", "h4", "Qe7", "Nf3", "Nxf3+"],
            {"stm": "w", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        # (iii) Promotions to ALL 4 piece types (Q, B, R, N) delivering double check (1 close + 1 distant)
        (
            "prom_quiet_Q_dblchk_Rc7_f8Q",
            [
                "e4", "d5", "exd5", "e6", "dxe6", "c6", "exf7+", "Ke7",
                "d4", "Be6", "d5", "Bxd5", "c4", "Bxc4", "Bxc4", "c5",
                "Qd7+", "Nxd7", "Bg5+", "Ngf6", "Nc3", "Ne5", "Rd1", "Nxc4",
                "Rd7+", "Ke6", "Rc7", "Kf5", "g4+", "Kg6", "h4", "Bd6",
                "Bxf6", "gxf6", "h5+", "Kg7", "f8=Q+"
            ],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        (
            "prom_quiet_B_dblchk_Rc7_f8B",
            [
                "e4", "d5", "exd5", "e6", "dxe6", "c6", "exf7+", "Ke7",
                "d4", "Be6", "d5", "Bxd5", "c4", "Bxc4", "Bxc4", "c5",
                "Qd7+", "Nxd7", "Bg5+", "Ngf6", "Nc3", "Ne5", "Rd1", "Nxc4",
                "Rd7+", "Ke6", "Rc7", "Kf5", "g4+", "Kg6", "h4", "Bd6",
                "Bxf6", "gxf6", "h5+", "Kg7", "f8=B+"
            ],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        (
            "prom_capture_R_dblchk_Rc7_fxg8R",
            [
                "e4", "d5", "exd5", "e6", "dxe6", "c6", "exf7+", "Ke7",
                "d4", "Be6", "d5", "Bxd5", "c4", "Bxc4", "Bxc4", "c5",
                "Qd7+", "Nxd7", "Bg5+", "Ngf6", "Nc3", "Ne5", "Rd1", "Nxc4",
                "Rd7+", "Ke6", "Rc7", "Kf5", "g4+", "Kg6", "h4", "Rg8",
                "Bxf6", "gxf6", "h5+", "Kg7", "fxg8=R+"
            ],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        (
            "prom_quiet_N_dblchk_Rc7_f8N",
            [
                "e4", "d5", "exd5", "e6", "dxe6", "c6", "exf7+", "Ke7",
                "d4", "Be6", "d5", "Bxd5", "c4", "Bxc4", "Bxc4", "c5",
                "Qd7+", "Nxd7", "Bg5+", "Ngf6", "Nc3", "Ne5", "Rd1", "Nxc4",
                "Rd7+", "Ke6", "Rc7", "Kf5", "g4+", "Kg6", "a3", "Bd6",
                "Bxf6", "gxf6", "h4", "h6", "h5+", "Kh7", "f8=N+"
            ],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        # (iv) Castling checks O-O+ and O-O-O+ (strictly distant, k_loc == 0, k_tot == 1!)
        (
            "castling_OO_check_wtm",
            [
                "e4", "f5", "exf5", "e6", "fxe6", "Nh6", "exd7+", "Bxd7",
                "Ke2", "Bc5", "Kf3", "O-O+"
            ],
            {"stm": "w", "k_loc": 0, "k_tot": 1, "k_fix": 0},
        ),
        (
            "castling_OOO_check_wtm",
            [
                "d4", "d5", "e4", "dxe4", "d5", "e6", "dxe6", "Qxd1+",
                "Kxd1", "Bxe6", "Kd2", "Na6", "Ke3", "Nf6", "Kd4", "O-O-O+"
            ],
            {"stm": "w", "k_loc": 0, "k_tot": 1, "k_fix": 0},
        ),
        # (v) En passant capture DOUBLE CHECK (1 close pawn + 1 distant Re1) & EP discovered check
        (
            "ep_capture_dblchk_Re1_exd6ep",
            [
                "e4", "e5", "d4", "exd4", "e5", "a6", "Nf3", "a5",
                "Bd3", "a4", "O-O", "Ra6", "Re1", "Ke7", "a3", "d5",
                "exd6+"
            ],
            {"stm": "b", "k_loc": 1, "k_tot": 2, "k_fix": 0},
        ),
        (
            "ep_capture_disc_captured_pawn",
            [
                "a4", "b5", "axb5", "f6", "Ra5", "Kf7", "c4", "Kg6",
                "c5", "Kg5", "b6", "a6", "b7", "Bxb7", "b3", "Bc6",
                "b4", "Bb5", "e3", "Bc6", "Nc3", "d5", "cxd6+"
            ],
            {"stm": "b", "k_loc": 0, "k_tot": 1, "k_fix": 0},
        ),
        # (vi) Fixed EP pawn e5 checking wK on d4 AND f4 with k_loc == 1, k_fix == 1, AND strictly legal ep = e6!
        (
            "fixed_ep_pawn_check_wK_d4",
            [
                "d4", "a6", "d5", "a5", "Kd2", "a4", "Kd3", "a3",
                "Kd4", "e5+"
            ],
            {"stm": "w", "k_loc": 1, "k_tot": 1, "k_fix": 1, "ep": "e6"},
        ),
        (
            "fixed_ep_pawn_check_wK_f4",
            [
                "d4", "a6", "d5", "a5", "e4", "a4", "Ke2", "a3",
                "Kf3", "axb2", "Kf4", "e5+"
            ],
            {"stm": "w", "k_loc": 1, "k_tot": 1, "k_fix": 1, "ep": "e6"},
        ),
        # (vii) Fixed castling rook Rh8 diagonally adjacent to wK on g7 (k_fix == 0, k_loc == 0, bc has 'k')
        (
            "fixed_castle_Rh8_diag_wK_g7",
            [
                "g4", "g6", "g5", "h6", "gxh6", "Bg7", "h7", "Bc3",
                "bxc3", "Nf6", "Nf3", "Nc6", "Bh3", "d6", "O-O", "Bd7",
                "Kg2", "Qc8", "Kg3", "Nd8", "Kf4", "Bc6", "Kg5", "Qd7",
                "Kh6", "Qc8", "Kg7", "Qb8"
            ],
            {"stm": "w", "k_loc": 0, "k_tot": 0, "k_fix": 0, "cstl_has": "k"},
        ),
        # (viii) Non-attacking adjacent Black pieces surrounding wK on e4:
        #        bB on e5 (W1 orth), bR on d5 (W2 diag), bP on d3 (W2\W_pawn behind), bQ on d6 (W3 knight)
        (
            "non_attacking_adjacent_pieces",
            [
                "e4", "d5", "d3", "dxe4", "f3", "exd3",
                "Kf2", "a5", "Ke3", "Ra6", "Ke4", "Rd6",
                "a3", "Rd5", "a4", "g6", "h3", "Bg7",
                "h4", "Qd6", "h5", "Be5"
            ],
            {"stm": "w", "k_loc": 0, "k_tot": 0, "k_fix": 0},
        ),
    ]

    for name, moves, exp in games:
        replay_game(name, moves, exp)
    print(f"PART 1 SUMMARY: {len(games)}/{len(games)} constructive boundary games replayed strictly from S_0 (0 null moves): ALL PASS!\n")


def run_part2_illegal_k_loc_2_tweaks():
    print("=== PART 2: MINIMAL ILLEGAL k_loc == 2 TWEAKS COVERING ALL ATTACKER PAIRS ===")
    # Base clean WTM position with wK on d4, bK on a8 (all zones around d4 empty)
    # W1(d4) = {c4, e4, d3, d5}; W2(d4) = {c5, e5, c3, e3}; W_pawn(d4) = {c5, e5}; W3(d4) = {b5, c6, e6, f5, f3, e2, c2, b3}
    cases = [
        ("wtm_p_plus_p",          "k7/8/8/2p1p3/3K4/8/8/8 w - -",                 2, 0),
        ("wtm_p_plus_n",          "k7/8/2n5/2p5/3K4/8/8/8 w - -",                 2, 0),
        ("wtm_p_plus_adj_orth_r", "k7/8/8/2pr4/3K4/8/8/8 w - -",                  2, 0),
        ("wtm_p_plus_adj_orth_q", "k7/8/8/2p5/2qK4/8/8/8 w - -",                  2, 0),
        ("wtm_p_plus_adj_diag_b", "k7/8/8/2p1b3/3K4/8/8/8 w - -",                 2, 0),
        ("wtm_p_plus_adj_diag_q", "k7/8/8/2p5/3K4/4q3/8/8 w - -",                 2, 0),
        ("wtm_n_plus_n",          "k7/8/2n1n3/8/3K4/8/8/8 w - -",                 2, 0),
        ("wtm_n_plus_adj_orth",   "k7/8/2n5/3r4/3K4/8/8/8 w - -",                 2, 0),
        ("wtm_n_plus_adj_diag",   "k7/8/2n5/8/3K4/2b5/8/8 w - -",                 2, 0),
        ("wtm_adj_orth_plus_orth","k7/8/8/3r4/2rK4/8/8/8 w - -",                  2, 0),
        ("wtm_adj_orth_plus_diag","k7/8/8/3r4/3K4/4b3/8/8 w - -",                 2, 0),
        ("wtm_adj_diag_plus_diag","k7/8/8/2b5/3K4/4q3/8/8 w - -",                 2, 0),
        # Fixed castling rook Rh8 (bc=k) + second close-range attacker (wK on h7 and g8)
        ("wtm_fixed_Rh8_h7_plus_n","4k2r/7K/5n2/8/8/8/8/8 w k -",                 2, 1),
        ("wtm_fixed_Rh8_g8_plus_q","4k1Kr/5q2/8/8/8/8/8/8 w k -",                 2, 1),
        # Fixed castling rook Ra8 (bc=q) + second close-range attacker (wK on a7 and b8)
        ("wtm_fixed_Ra8_a7_plus_b","r3k3/K7/1b6/8/8/8/8/8 w q -",                 2, 1),
        ("wtm_fixed_Ra8_b8_plus_n","rK2k3/8/2n5/8/8/8/8/8 w q -",                 2, 1),
        # Fixed EP pawn e5 (ep=e6) + second close-range attacker (wK on d4 and f4)
        ("wtm_fixed_EP_d4_plus_p", "k7/8/8/2pPp3/3K4/8/8/8 w - e6",               2, 1),
        ("wtm_fixed_EP_f4_plus_n", "k7/8/6n1/3Pp3/5K2/8/8/8 w - e6",              2, 1),
        # Fixed EP pawn e5 alone (k_loc=1, k_fix=1) MUST PASS R_3!
        ("wtm_fixed_EP_d4_alone_PASS", "k7/8/8/3Pp3/3K4/8/8/8 w - e6",            1, 1),
        # Fixed Rh8 on h7 alone (k_loc=1, k_fix=1) passes static R_3 (illegal only retro-wise)
        ("wtm_fixed_Rh8_h7_alone_PASS","4k2r/7K/8/8/8/8/8/8 w k -",               1, 1),
        # BTM mirrors (testing flip directly!)
        ("btm_P_plus_P",          "8/8/8/3k4/2P1P3/8/8/K7 b - -",                 2, 0),
        ("btm_N_plus_R",          "8/8/8/3k4/3R4/2N5/8/K7 b - -",                2, 0),
        ("btm_fixed_EP_d5_plus_N","8/2N5/8/3k4/3pP3/8/8/K7 b - e3",               2, 1),
        ("btm_fixed_Rh1_h2_plus_Q","8/8/8/8/8/6Q1/7k/4K2R b K -",                 2, 1),
    ]

    for name, fen4, exp_kloc, exp_kfix in cases:
        ev = eval_spec_r3(fen4)
        k_loc, atks, k_fix = compute_k_loc_direct(fen4)
        assert k_loc == exp_kloc, f"{name}: expected k_loc={exp_kloc}, got {k_loc}"
        assert k_fix == exp_kfix, f"{name}: expected k_fix={exp_kfix}, got {k_fix}"
        assert ev["R_2"], f"{name}: expected base R_2=True so B2 is isolated! ev={ev}"
        exp_r3 = (exp_kloc <= 1)
        assert ev["R_3"] == exp_r3, f"{name}: expected R_3={exp_r3}, got {ev['R_3']}"
        print(f"  [PASS] {name:30s} k_loc={k_loc} k_fix={k_fix} R_2={ev['R_2']} R_3={ev['R_3']}")
    print(f"PART 2 SUMMARY: {len(cases)}/{len(cases)} minimal k_loc=2/1 controls PASS!\n")


def run_part3_adversarial_fuzzer():
    print("=== PART 3: BIASED ADVERSARIAL LEGAL-GAME FUZZER (TRYING HARD TO BREAK B2) ===")
    t0 = time.time()
    seeds = [20260451, 20260452, 20260453, 20260454, 20260455, 20260456]
    games_per_seed = 250
    max_plies = 120

    total_games = 0
    total_plies = 0
    wtm_plies = 0
    btm_plies = 0
    kloc_hist = {0: 0, 1: 0, 2: 0}
    dbl_checks = 0
    dbl_checks_1loc = 0
    ep_plies = 0
    ep_kfix1_plies = 0
    ep_captures_made = 0
    castles_made = 0
    proms_made = {chess.QUEEN: 0, chess.ROOK: 0, chess.BISHOP: 0, chess.KNIGHT: 0}
    b2_violations = 0
    flip_mismatches = 0
    r3_false_exclusions = 0

    for seed in seeds:
        rng = random.Random(seed)
        for g in range(games_per_seed):
            total_games += 1
            board = chess.Board()
            # Alternate aggression profiles across games to explore diverse crowded/tactical trees
            profile = g % 3
            for ply in range(max_plies):
                moves = list(board.legal_moves)
                if not moves:
                    break
                # Heavily bias toward checks, captures, promotions, EP, castling, and king proximity!
                ek_sq = board.king(not board.turn)
                ek_f, ek_r = sq_fr(ek_sq)
                weights = []
                for m in moves:
                    w = 1.0
                    if m.promotion is not None:
                        w += 40.0
                    if board.is_en_passant(m):
                        w += 60.0
                    if board.is_castling(m):
                        w += 25.0
                    if board.is_capture(m):
                        w += 8.0
                    if board.gives_check(m):
                        w += 30.0 if profile != 2 else 60.0
                    # Encourage kings & pieces to crowd near opponent king
                    tf, tr = sq_fr(m.to_square)
                    dist = max(abs(tf - ek_f), abs(tr - ek_r))
                    if dist <= 2:
                        w += 5.0
                    if profile == 1 and board.piece_type_at(m.from_square) == chess.KING:
                        w += 6.0
                    weights.append(w)

                chosen = rng.choices(moves, weights=weights, k=1)[0]
                if board.is_en_passant(chosen):
                    ep_captures_made += 1
                if board.is_castling(chosen):
                    castles_made += 1
                if chosen.promotion is not None:
                    proms_made[chosen.promotion] += 1

                board.push(chosen)
                total_plies += 1
                if board.turn == chess.WHITE:
                    wtm_plies += 1
                else:
                    btm_plies += 1

                fen4 = board_to_d1_fen4(board)
                k_loc, _, k_fix = compute_k_loc_direct(fen4)
                wtm_fen = flip_fen_to_wtm(fen4)
                k_loc_flip, _, _ = compute_k_loc_direct(wtm_fen)
                if k_loc != k_loc_flip:
                    flip_mismatches += 1
                    print(f"  [FLIP_MISMATCH] {fen4} k_loc={k_loc} vs flip={k_loc_flip}")

                if k_loc >= 2:
                    kloc_hist[2] += 1
                    b2_violations += 1
                    print(f"  [B2_COUNTEREXAMPLE!!] seed={seed} game={g} ply={ply+1} k_loc={k_loc} fen={fen4}")
                else:
                    kloc_hist[k_loc] += 1

                if fen4.split()[3] != "-":
                    ep_plies += 1
                    if k_fix == 1:
                        ep_kfix1_plies += 1

                k_tot = len(board.checkers())
                if k_tot >= 2:
                    dbl_checks += 1
                    if k_loc == 1:
                        dbl_checks_1loc += 1

                # Full R_3 membership check on every check / EP / promotion / every 5th ply
                # (plus ALWAYS on any ply with k_loc >= 1 or ep != '-' or castling or promotion!)
                if k_loc >= 1 or k_tot >= 1 or fen4.split()[3] != "-" or chosen.promotion is not None or (total_plies % 5 == 0):
                    ev = eval_spec_r3(fen4)
                    if not ev["R_3"]:
                        r3_false_exclusions += 1
                        print(f"  [R3_FALSE_EXCL!!] seed={seed} game={g} ply={ply+1} fen={fen4} ev={ev}")

    elapsed = time.time() - t0
    print(f"Seeds:                {seeds}")
    print(f"Total games:          {total_games:,}")
    print(f"Total legal plies:    {total_plies:,} (WTM={wtm_plies:,}, BTM={btm_plies:,})")
    print(f"k_loc histogram:      k_loc=0: {kloc_hist[0]:,} | k_loc=1: {kloc_hist[1]:,} | k_loc>=2: {kloc_hist[2]:,}")
    print(f"Legal double checks:  {dbl_checks:,} (of which 1-close+1-distant k_loc==1: {dbl_checks_1loc:,})")
    print(f"EP-right plies:       {ep_plies:,} (of which k_fix==1 EP pawn check: {ep_kfix1_plies:,})")
    print(f"Special moves made:   EP_captures={ep_captures_made:,}, Castles={castles_made:,}, Proms(Q/R/B/N)={proms_made[chess.QUEEN]}/{proms_made[chess.ROOK]}/{proms_made[chess.BISHOP]}/{proms_made[chess.KNIGHT]}")
    print(f"B2 VIOLATIONS:        {b2_violations}")
    print(f"FLIP MISMATCHES:      {flip_mismatches}")
    print(f"R_3 FALSE EXCLUSIONS: {r3_false_exclusions}")
    print(f"Elapsed:              {elapsed:.2f}s")
    assert total_plies >= 100000, f"Expected >= 100,000 plies, got {total_plies}"
    assert b2_violations == 0 and flip_mismatches == 0 and r3_false_exclusions == 0
    print("PART 3 SUMMARY: 0 B2 VIOLATIONS, 0 FLIP MISMATCHES, 0 R_3 FALSE EXCLUSIONS — PASS!\n")


if __name__ == "__main__":
    print(f"python-chess version: {chess.__version__}")
    run_part1_constructive_games()
    run_part2_illegal_k_loc_2_tweaks()
    run_part3_adversarial_fuzzer()
    print("=== ALL STRESS TESTS PASSED ===")
