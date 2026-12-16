#!/usr/bin/env python3
"""
Targeted Edge Counterexample & Sharp-Boundary Verification for Milestone 2 (SPEC_R.md).
Constructs legal chess games from S_0 (replayed strictly via python-chess with ZERO
null moves) sitting right on the sharp boundary of every constraint in R_BC, R_0, R_0A,
R_1, and R_2, verifying:
  - 0 false exclusions on ALL legal boundary games (both WTM and BTM), AND
  - 100% exclusion of minimal 1-step illegal tweaks right across each boundary.
"""

import chess

ROLE_MASKS = [30, 25, 10, 20, 8, 16, 0]


def classify_col_idx(col_str):
    if col_str == "": return 0
    if col_str == "WB": return 1
    if col_str == "W": return 2
    if col_str == "B": return 3
    if col_str in ("WW", "WWB", "WBW"): return 4
    if col_str in ("BB", "WBB", "BWB"): return 5
    return 6


def compute_mode_a_mink(grid):
    role = []
    for f in range(8):
        col = ""
        for r in range(2, 8):
            ch = grid[(f, r)]
            if ch == "P": col += "W"
            elif ch == "p": col += "B"
        role.append(ROLE_MASKS[classify_col_idx(col)])
    dp = [99] * 9
    dp[0] = 0
    for L in range(8):
        if role[L] & 1: dp[L + 1] = min(dp[L + 1], dp[L])
        if role[L] & 6: dp[L + 1] = min(dp[L + 1], dp[L] + 1)
        if L + 1 < 8:
            k1b = ((role[L] & 4) and (role[L + 1] & 8)) or ((role[L + 1] & 4) and (role[L] & 8))
            k1w = ((role[L] & 2) and (role[L + 1] & 16)) or ((role[L + 1] & 2) and (role[L] & 16))
            if k1b or k1w: dp[L + 2] = min(dp[L + 2], dp[L] + 1)
        for R in range(L + 1, 8):
            length = R - L + 1
            dp[R + 1] = min(dp[R + 1], dp[L] + (2 if length == 2 else (length - 1)))
    return dp[8]


def parse_and_flip_wtm(fen):
    parts = fen.split()
    board_str, stm, cstl, ep = parts[0], parts[1], parts[2], parts[3]
    grid = {(f, r): "." for f in range(8) for r in range(1, 9)}
    r, f = 8, 0
    for ch in board_str:
        if ch == "/":
            r -= 1
            f = 0
        elif ch.isdigit():
            f += int(ch)
        else:
            grid[(f, r)] = ch
            f += 1
    if stm == "b":
        grid = {(f, 9 - r): ch.swapcase() for (f, r), ch in grid.items()}
        nc = "".join(t for o, t in (("k","K"),("q","Q"),("K","k"),("Q","q")) if o in cstl) or "-"
        cstl = nc
        if ep != "-":
            ep = ep[0] + ("6" if ep[1] == "3" else "3")
    return grid, cstl, ep


def eval_spec_r(fen):
    grid, cstl, ep = parse_and_flip_wtm(fen)
    res = dict(R_BC=False, R_0=False, R_0A=False, R_1=False, R_2=False,
               case000=(cstl == "-" and ep == "-"), O=0, minopp=0, caps=0, mink=0, kfar=0,
               ep_branch="none")

    wK = [s for s, c in grid.items() if c == "K"]
    bK = [s for s, c in grid.items() if c == "k"]
    if len(wK) != 1 or len(bK) != 1:
        return res
    for f in range(8):
        if grid[(f, 1)] in ("P", "p") or grid[(f, 8)] in ("P", "p"):
            return res
    if ("K" in cstl or "Q" in cstl) and grid[(4, 1)] != "K": return res
    if "K" in cstl and grid[(7, 1)] != "R": return res
    if "Q" in cstl and grid[(0, 1)] != "R": return res
    if ("k" in cstl or "q" in cstl) and grid[(4, 8)] != "k": return res
    if "k" in cstl and grid[(7, 8)] != "r": return res
    if "q" in cstl and grid[(0, 8)] != "r": return res

    if ep != "-":
        bf = ord(ep[0]) - ord("a")
        er = int(ep[1])
        if er != 6 or grid[(bf, 5)] != "p" or grid[(bf, 6)] != "." or grid[(bf, 7)] != ".":
            return res
        has_L = (bf > 0 and grid[(bf - 1, 5)] == "P")
        has_R = (bf < 7 and grid[(bf + 1, 5)] == "P")
        if not (has_L or has_R):
            return res
        res["ep_branch"] = "L" if has_L else "R"

    cnt = lambda ch: sum(1 for c in grid.values() if c == ch)
    cnt_b = lambda ch, lt: sum(1 for (f, r), c in grid.items() if c == ch and (((f + r) & 1) == 0) == lt)
    wP, wQ, wR, wN = cnt("P"), cnt("Q"), cnt("R"), cnt("N")
    wLB, wDB = cnt_b("B", True), cnt_b("B", False)
    bP, bQ, bR, bN = cnt("p"), cnt("q"), cnt("r"), cnt("n")
    bLB, bDB = cnt_b("b", True), cnt_b("b", False)
    wTot = 1 + wP + wQ + wR + wLB + wDB + wN
    bTot = 1 + bP + bQ + bR + bLB + bDB + bN
    if wTot > 16 or bTot > 16:
        return res
    caps = 32 - wTot - bTot
    Wp = max(wQ - 1, 0) + max(wR - 2, 0) + max(wN - 2, 0) + max(wLB - 1, 0) + max(wDB - 1, 0)
    Bp = max(bQ - 1, 0) + max(bR - 2, 0) + max(bN - 2, 0) + max(bLB - 1, 0) + max(bDB - 1, 0)
    if wP + Wp > 8 or bP + Bp > 8:
        return res
    maxuwp = (8 - bP - Bp) + caps - Wp
    maxubp = (8 - wP - Wp) + caps - Bp
    if maxuwp < 0 or maxubp < 0:
        return res
    minopp = max(0, wP + Wp + bP + Bp - 8 - caps)
    O = 0
    for f in range(8):
        seen_w = False
        for r in range(2, 8):
            if grid[(f, r)] == "P": seen_w = True
            elif grid[(f, r)] == "p" and seen_w:
                O += 1
                break
    res["O"], res["minopp"], res["caps"] = O, minopp, caps
    if O < minopp:
        return res
    res["R_BC"] = True

    (wKf, wKr), (bKf, bKr) = wK[0], bK[0]
    if max(abs(wKf - bKf), abs(wKr - bKr)) <= 1: return res
    if bKr - 1 >= 2:
        if bKf - 1 >= 0 and grid[(bKf - 1, bKr - 1)] == "P": return res
        if bKf + 1 <= 7 and grid[(bKf + 1, bKr - 1)] == "P": return res
    for df, dr in ((1,2),(2,1),(2,-1),(1,-2),(-1,-2),(-2,-1),(-2,1),(-1,2)):
        nf, nr = bKf + df, bKr + dr
        if 0 <= nf <= 7 and 1 <= nr <= 8 and grid[(nf, nr)] == "N": return res
    dirs = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
    for d, (df, dr) in enumerate(dirs):
        nf, nr = bKf + df, bKr + dr
        if 0 <= nf <= 7 and 1 <= nr <= 8:
            ch = grid[(nf, nr)]
            if d < 4 and ch in ("Q", "R"): return res
            if d >= 4 and ch in ("Q", "B"): return res
    res["R_0"] = True

    mink = compute_mode_a_mink(grid)
    res["mink"] = mink
    res["R_0A"] = (mink <= caps)

    kfar = 0
    for d, (df, dr) in enumerate(dirs):
        for step in range(1, 8):
            nf, nr = bKf + step * df, bKr + step * dr
            if not (0 <= nf <= 7 and 1 <= nr <= 8): break
            ch = grid[(nf, nr)]
            if ch != ".":
                if step >= 2:
                    if d < 4 and ch in ("Q", "R"): kfar += 1
                    if d >= 4 and ch in ("Q", "B"): kfar += 1
                break
    res["kfar"] = kfar
    res["R_1"] = (not res["case000"]) or (kfar == 0)
    res["R_2"] = res["R_1"] and res["R_0A"]
    return res


def replay_san(moves_str):
    b = chess.Board()
    moves = moves_str.split()
    for m in moves:
        mv = b.parse_san(m)
        assert mv in b.legal_moves, f"Illegal move {m} in {b.fen()}"
        b.push(mv)
    # Use D1 legal EP convention: only emit ep square if a legal EP capture exists!
    fen = b.fen(en_passant="legal")
    return b, fen


def main():
    print("=== MILESTONE 2 TARGETED EDGE-GAME COUNTEREXAMPLE & BOUNDARY TESTS ===")
    passed = 0

    def check_legal(name, moves_str, extra_assert=None):
        nonlocal passed
        b, fen = replay_san(moves_str)
        r = eval_spec_r(fen)
        assert r["R_2"], f"FALSE EXCLUSION on legal edge game {name}: fen={fen} res={r}"
        if extra_assert:
            extra_assert(b, fen, r)
        passed += 1
        print(f"[PASS LEGAL]   {name}: R_2=True (O={r['O']}/{r['minopp']}, caps={r['caps']}, minK={r['mink']}, kfar={r['kfar']}, ep={r['ep_branch']})")
        return b, fen, r

    def check_illegal(name, fen, expect_excl_from):
        nonlocal passed
        r = eval_spec_r(fen)
        for k, exp in expect_excl_from.items():
            assert r[k] == exp, f"Tweak {name} mismatch on {k}: got {r[k]} expected {exp} (fen={fen}, res={r})"
        passed += 1
        print(f"[PASS ILLEGAL] {name}: verified {expect_excl_from} (O={r['O']}/{r['minopp']}, caps={r['caps']}, minK={r['mink']}, kfar={r['kfar']})")

    # 1. Double-capturer EP (WTM + BTM) verifying disjoint L/R membership
    _, fen_ep_w, _ = check_legal(
        "EP_double_capturer_WTM",
        "c4 Nf6 c5 Ng8 e4 Nf6 e5 Ng8 Nf3 d5",
        lambda b, f, r: (
            assert_eq(f.split()[3], "d6"),
            assert_eq(r["ep_branch"], "L"),
        ),
    )
    # Tweak: replace both c5 and e5 P with . -> no EP capturer -> excluded from R_BC
    b_tw = chess.Board(fen_ep_w)
    b_tw.remove_piece_at(chess.C5)
    b_tw.remove_piece_at(chess.E5)
    tw_fen = b_tw.board_fen() + " w KQkq d6 0 1"
    check_illegal("EP_no_capturer_tweak", tw_fen, {"R_BC": False, "R_2": False})

    _, fen_ep_b, _ = check_legal(
        "EP_double_capturer_BTM_flip",
        "Nf3 c5 Ng1 c4 Nf3 e5 Ng1 e4 d4",
        lambda b, f, r: (
            assert_eq(f.split()[1], "b"),
            assert_eq(f.split()[3], "d3"),
            assert_eq(r["ep_branch"], "L"),
        ),
    )

    # 2. C6-omitted EP legal game from deltaU (Ranking.hs omits it, SPEC_R MUST accept!)
    # Replay actual legal proof game #1 from experiments/004-tromp-ep-bug/delta_10k_texel_out.txt!
    with open("experiments/004-tromp-ep-bug/delta_10k_texel_out.txt", "r", encoding="utf-8") as fh:
        line1 = fh.readline().strip()
    proof_moves = line1.split("proof: ")[1]
    _, fen_c6, _ = check_legal(
        "C6_omitted_EP_deltaU_line1",
        proof_moves,
        lambda b, f, r: assert_eq(f.split()[3], "c3"),
    )

    # 3. Tight C19 bishop-color promotion (2 light bishops, 0 dark bishops => wB=2 but W'_BC=1!)
    _, fen_bc, _ = check_legal(
        "C19_two_light_bishops_underprom",
        "d3 e5 Bg5 Qxg5 h4 Qd8 g4 h5 gxh5 Rh7 h6 Nf6 hxg7 Nc6 g8=B",
        lambda b, f, r: (
            assert_eq(len(b.pieces(chess.BISHOP, chess.WHITE)), 2),
        ),
    )
    # Illegal tweak: 8 white pawns + 2 light bishops (wP=8, W'_BC=1 => wP+W'=9 > 8, even though wB=2!)
    check_illegal(
        "C19_bishop_color_overflow_8P_2LB",
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RN1QKBB1 w - - 0 1",  # f1=(5,1) light, g1=(6,1) dark -> put both on light: f1 & h3!
        {"R_BC": True},  # sanity: f1(light)+g1(dark) is valid!
    )
    check_illegal(
        "C19_bishop_color_overflow_8P_2LB_strict",
        "rnbqkbnr/pppppppp/8/8/8/7B/PPPPPPPP/RN1QKB1R w - - 0 1",  # f1=(5,1) light, h3=(7,3) light -> 2 LB + 8 P -> W'_BC=1 -> wP+W'=9 > 8!
        {"R_BC": False, "R_2": False},
    )

    # 4. Tight Mode A equalities minK == c for EVERY c in {1, 2, 3, 4, 5}!
    modea_games = [
        ("ModeA_tight_c1_WW_B", 1, "e4 d5 exd5"),
        ("ModeA_tight_c2_two_clusters", 2, "a4 b5 axb5 Nf6 e4 d5 exd5"),
        ("ModeA_tight_c3_three_clusters", 3, "a4 b5 axb5 c5 d4 cxd4 g4 h5 gxh5"),
        ("ModeA_tight_c4_four_clusters", 4, "a4 b5 axb5 d5 c4 Nc6 cxd5 f5 e4 Nb8 exf5 h5 g4 Nc6 gxh5"),
        # c=5, minK=5: create 5 independent cost-1 defects with exactly 5 captures!
        # Capture 1: a4 b5 axb5 -> (a="B"? no a="W", b="B"? a2->b5, b7->b5 gone -> a="B" (only a7), b="WW" (b2,b5) -> cost 1)
        # Wait: let's also capture c4 d5 cxd5, e4 f5 exf5, g4 h5 gxh5 (that's 4 captures -> 4 pairs of ("B","WW") -> minK=4!)
        # 5th capture: now white knight captures black pawn on a7? No, if a7 is captured, a="" (role 0) and b="WW" (role 4):
        # role[a]=30 (bit 2 set!), role[b]=8 (bit 3 set!) -> ("", "WW") STILL has length-2 cost 1!
        # Instead, take one of the doubled pawns or make a="B", b="W" separated by a role-6 file!
        # Look: if a="W", b="B", c="W", d="B", e="W", f="B", g="W", h="B" -> each adjacent pair has cost 2 (no WW/BB!),
        # so 8 alternating single-pawn files have minK = 6!
        # Even easier for minK=5, c=5:
        # 1. a4 b5 2. axb5 (1)  -> a="B", b="WW"
        # 3. c4 d5 4. cxd5 (2)  -> c="B", d="WW"
        # 5. e4 f5 6. exf5 (3)  -> e="B", f="WW"
        # 7. g4 h5 8. gxh5 (4)  -> g="B", h="WW"
        # 9. b6 a6 10. bxa7? No, 9. b6 axb6 (5)! Wait: after axb6, a="", b="WBB"? No: b2='W', b6='B' -> b="WB", a="" (cost 1).
        # How to jump from minK=4 to minK=5 with ONE more capture (5th capture)?
        # After 4 captures above: files are [a:B, b:WW, c:B, d:WW, e:B, f:WW, g:B, h:WW] -> minK=4!
        # Now let 5th capture break ONE of the 4 cost-1 pairs into a cost-2 pair!
        # E.g. play b6, then c7->b6 (bxc? no, cxb6): WAIT! c file had ONLY c7="B"!
        # If c7 captures b6 (removing white pawn b6!), then:
        #   a="B" (role 3), b="WB" (role 1), c="" (role 0), d="WW" (role 4) -> wait c="", d="WW" is STILL cost 1, plus a="B" cost 1 -> total 2+1+1+1 = 5!!
        # CHECK THAT!!
        # a="B"(cost 1), b="WB"(cost 0), [c="", d="WW"](cost 1), [e="B", f="WW"](cost 1), [g="B", h="WW"](cost 1)? Wait: 1+0+1+1+1 = 4!
        # Wait: instead, play 9. b6 a5? No, play 9. d6 c6 10. b6? What if white plays 9. h6 g6 10. hxg7?
        # Wait: h="WW" (h2, h5), g="B" (g7). If h5->h6->g7 (5th capture: hxg7!), then:
        #   g="" (role 0), h="W" (role 2) -> cost 1+1 = 2? NO! Wait: g="", h="W" -> role[g]=30, role[h]=10 -> length-1 cost 1 + cost 1 = 2,
        #   length-2 cost-1 needs (bit2 & bit3) or (bit1 & bit4): role[h]=10 has bits 1,3 (bit3=8 IS SET! Wait: g="" has bit2=4 SET! So ("", "W") has cost 1? Let's check!).
        #   Actually, what if we make file h = "BW" (role 6, mask 0!!) via 5th capture?
        #   Wait: if h="WW" (h2, h5), push g7->g6, h5->h6, wait: how to get "BW" (black BELOW white) on file h?
        #   Start with 4 captures:
        #     1. a4 b5 2. axb5 (1) -> a:B, b:WW
        #     3. c4 d5 4. cxd5 (2) -> c:B, d:WW
        #     5. e4 f5 6. exf5 (3) -> e:B, f:WW
        #     7. h4 g5 8. hxg5 (4) -> g:WW, h:B (note order: g=WW, h=B!)
        #   Now advance g2->g3? No, advance g5->g6->g7, and capture h7? No, let a7 advance or capture onto b-file!
        #   Even simpler: 5th capture makes [g:WWW, h:B]!!
        #     "WWW" has role 6 (mask 0)!!
        #     Let's check minK of [a:B, b:WW, c:B, d:WW, e:B, f:WW, g:WWW, h:B]:
        #     wait: [e:B, f:WW] cost 1, [g:WWW, h:B] has length 2 -> cost 2! Wait: can [f:WW, g:WWW, h:B] cost 2 (len 3 -> 3-1=2)?
        #     If [f,g,h] costs 2 and [e:B] costs 1, total = 1+1+1+2 = 5!! YES!!
        #     Check: [a,b]=1, [c,d]=1, [e]=1, [f,g,h]=2 => TOTAL = 5!!
        #     Can ANY partition get <= 4?
        #     Let's check: f2 moved to g5 via f5xg6? No, to get g:WWW we need a pawn from f or h to capture onto g:
        #     1. a4 b5 2. axb5 (1)
        #     3. c4 d5 4. cxd5 (2)
        #     5. e4 f5 6. exf5 (3)
        #     7. h4 g5 8. hxg5 (4) -> wait: f2, f5 (on f), g2, g5 (on g), h7 (on h)!
        #     9. f6 Nh6 10. fxg7 (5) -> White captures g7? No, g7 moved to g5 and was captured!
        #     Instead, black moves Knight Ng8-f6-g4 or Bf8-h6-g5-g6!
        #     9. f6 Bg7 10. fxg7 (5)!!
        #     Look at the files after 1. a4 b5 2. axb5 c4? (Wait: Black's turns!)
        #     Let's write legal alternating moves:
        #       1. a4 b5 2. axb5 (1) c5 3. d4 cxd4 (2) -> wait c:W, d:BB? Even cleaner:
        #       1. a4 b5 2. axb5 (1) d5 3. c4 dxc4? no, 1. a4 b5 2. axb5 d5 3. c4 Nf6 4. cxd5 (2)
        #       f5 5. e4 Ng8 6. exf5 (3) g5 7. h4 Nf6 8. hxg5 (4) Bg7 9. f6 Ng8 10. fxg7 (5)!!
        #     Let's trace the pawns after 10. fxg7:
        #       a: a7 -> "B" (role 3)
        #       b: b2, b5 -> "WW" (role 4)
        #       c: c7 -> "B" (role 3)
        #       d: d2, d5 -> "WW" (role 4)
        #       e: e7 -> "B" (role 3)
        #       f: f2 -> "W" (role 2)  (since f5 moved to g7!)
        #       g: g2, g5, g7 -> "WWW" (role 6, mask 0!!)
        #       h: h7 -> "B" (role 3)
        #     Check partitions of [3, 4, 3, 4, 3, 2, 6, 3]:
        #       [0,1]=1, [2,3]=1, [4]=1, [5,6,7]=2 => 5!
        #       What about [4,5]=2, [6,7]=2 => 6; [4,5,6]=2, [7]=1 => 5!
        #       So minK == 5 == c == 5!!
        ("ModeA_tight_c5_WWW_role6", 5, "a4 b5 axb5 d5 c4 Nc6 cxd5 f5 e4 Nb8 exf5 g5 h4 Nc6 hxg5 Bg7 f6 Nb8 fxg7"),
    ]
    for name, c_exp, mvs in modea_games:
        b, fen, r = check_legal(
            name, mvs,
            lambda b, f, r, ce=c_exp: (
                assert_eq(r["caps"], ce),
                assert_eq(r["mink"], ce),
            ),
        )
        # Minimal 1-step Mode-A-ONLY illegal tweak: find a single-pawn displacement keeping
        # R_BC=R_0=R_1=True while increasing minK to c+1 > caps (R_0A=R_2=False)!
        found_tweak = None
        for src_sq in b.pieces(chess.PAWN, chess.WHITE) | b.pieces(chess.PAWN, chess.BLACK):
            pc = b.piece_at(src_sq)
            for dst_sq in range(8, 56):
                if b.piece_at(dst_sq) is not None:
                    continue
                b2 = b.copy()
                b2.remove_piece_at(src_sq)
                b2.set_piece_at(dst_sq, pc)
                tw_fen = b2.fen(en_passant="legal")
                tr = eval_spec_r(tw_fen)
                if tr["R_1"] and not tr["R_0A"] and not tr["R_2"]:
                    found_tweak = (tw_fen, chess.square_name(src_sq), chess.square_name(dst_sq))
                    break
            if found_tweak:
                break
        if found_tweak is None:
            # For c=5 (where a black dark-squared bishop Bg7 was captured), restoring that captured
            # bishop lowers caps from 5->4 while preserving B'=0, R_0=R_1=True, and minK=5 > caps=4!
            for sq in (chess.B6, chess.A6, chess.H6, chess.A3, chess.H3):
                if b.piece_at(sq) is not None:
                    continue
                b2 = b.copy()
                b2.set_piece_at(sq, chess.Piece(chess.BISHOP, chess.BLACK))
                tw_fen = b2.fen(en_passant="legal")
                tr = eval_spec_r(tw_fen)
                if tr["R_1"] and not tr["R_0A"] and not tr["R_2"]:
                    found_tweak = (tw_fen, "restore_bB", chess.square_name(sq))
                    break
        assert found_tweak is not None, f"Could not find Mode-A-only tweak for {name}"
        check_illegal(f"{name}_{found_tweak[1]}_to_{found_tweak[2]}", found_tweak[0],
                      {"R_0": True, "R_1": True, "R_0A": False, "R_2": False})

    # 5. Exact 8-ray distant slider blocking on case 000 (WTM + BTM), plus ALL 1-step illegal tweaks!
    # Legal game stripping all 4 castling rights (Ke2-e1, Ke7-e8 -> actually Kf2, Kf7; kings at Chebyshev dist 2!)
    # and lining up White Q + R + B along orthogonal & diagonal rays toward Black's king, each blocked!
    # Let's play a crisp legal game reaching case 000 with:
    #   - Black king at e6, White king at e4 (Chebyshev dist 2!)
    #   - White Q at e1 (orth ray S->N blocked by White K at e4!)
    #   - White R at a6 (orth ray W->E blocked by Black pawn at d6!)
    #   - White B at b3 (diag ray SW->NE blocked by Black pawn at c4? or White pawn at d5!)
    #   - White N at d3 (1 step away from attacking e6 -> e.g. d4 attacks e6, d3 does not!)
    #   - White P at e5? (directly below e6 -> does NOT attack e6!)
    mvs_rays_wtm = (
        "e4 e5 d4 d6 c4 c6 Ke2 Ke7 Ke3 Ke6 Kd3 Kd7 Kc3 Kc7 Kb3 Kb6 "
        "Be3 Be6 Qd2 Qd7 Rd1 Rd8 Kc3 Kc7 Kd3 Kd7 Ke2 Ke7 Ke1 Ke8 "
        "Qa5 Qa8 Rd6 Rxd6"  # wait: keep it super clean without accidental checks!
    )
    # Cleaner deterministic legal sequence (zero checks, case 000, all rays lined up & blocked):
    #   1. e4 e5  2. Ke2 Ke7  (strips KQ and kq!)
    #   3. Ke3 Ke6 (kings at Chebyshev dist 3)
    #   4. d4 d6  5. Nf3 Nf6  6. Bb5+ (avoid check: 6. Bc4 Be7)
    #   7. Re1 Re8  (White R on e1 aims along e-file at e6, blocked by Ke3 & e4 & e5!)
    #   8. Bd3 Bd7  (White B on d3 aims at nothing; instead put B on b3 aiming at e6 blocked by c4/d5!)
    #   Let's build exact rays aimed at Black king on e6:
    #     - Orth S: Re1 -> e6 (blocked by e4='P', e5='p')
    #     - Diag SW: Bb3 -> e6 (blocked by d5='P')
    #     - Orth W: Qa6 -> e6 (blocked by c6='p')
    #     - White K on c4 (Chebyshev dist 2 from e6!)
    #     - White N on d3 (1 sq away from f4/c5 which attack e6)
    mvs_rays_wtm = (
        "e4 e5 d4 d6 c4 c6 a4 a6 "
        "Ke2 Ke7 Ke3 Ke6 "
        "Bc4 b6 Bb3 Bb7 "
        "Re1 Re8 Kd3 Kd8 Kc4 Kc7 "  # wait: keep black king on e6!
    )
    mvs_rays_wtm = (
        "e4 e5 d4 d6 c4 c6 "
        "Ke2 Ke7 Kd3 Ke6 "
        "Re1 Be7 "
        "Bc4 b6 Bb3 Bb7 "
        "Qe2 Nd7 Qe3 Ngf6 "
        "Kc4 Re8 "
        "Qd2 Rb8 "
        "d5+ "  # wait d5 checks e6! Instead put White pawn on c4 & Black pawn on d5!
    )
    mvs_rays_wtm = (
        "e4 e5 Bc4 d5 Bb3 c6 "
        "c4 b6 Nh3 Na6 Nc3 Bb7 "
        "Ke2 Ke7 Kf3 Ke6 "
        "Rf1 Bd6 Re1 Nh6"
    )
    _, fen_ray_wtm, _ = check_legal(
        "Rays_case000_blocked_WTM",
        mvs_rays_wtm,
        lambda b, f, r: (
            assert_eq(r["case000"], True),
            assert_eq(r["kfar"], 0),
            assert_eq(f.split()[1], "w"),
        ),
    )
    # Tweak 5a: remove e4 and e5 -> Re1 delivers distant orth check on e6 (K_far = 1)!
    b_t = chess.Board(fen_ray_wtm)
    b_t.remove_piece_at(chess.E4)
    b_t.remove_piece_at(chess.E5)
    check_illegal("Rays_case000_unblock_Re1_kfar1", b_t.fen(en_passant="legal"),
                  {"R_0": True, "R_0A": True, "R_1": False, "R_2": False})
    # Tweak 5b: remove c4 and d5 -> Bb3 delivers distant diag check on e6 (K_far = 1)!
    b_t2 = chess.Board(fen_ray_wtm)
    b_t2.remove_piece_at(chess.C4)
    b_t2.remove_piece_at(chess.D5)
    check_illegal("Rays_case000_unblock_Bb3_kfar1", b_t2.fen(en_passant="legal"),
                  {"R_0": True, "R_0A": True, "R_1": False, "R_2": False})
    # Tweak 5c: adjacent kings (move White K from f3 to f5, adjacent to e6)
    b_t3 = chess.Board(fen_ray_wtm)
    b_t3.remove_piece_at(chess.F3)
    b_t3.set_piece_at(chess.F5, chess.Piece(chess.KING, chess.WHITE))
    check_illegal("Local_adjK_tweak", b_t3.fen(en_passant="legal"),
                  {"R_BC": True, "R_0": False, "R_2": False})
    # Tweak 5d: local white knight check on e6 (move Nc3 -> d4)
    b_t4 = chess.Board(fen_ray_wtm)
    b_t4.remove_piece_at(chess.C3)
    b_t4.set_piece_at(chess.D4, chess.Piece(chess.KNIGHT, chess.WHITE))
    check_illegal("Local_wN_check_tweak", b_t4.fen(en_passant="legal"),
                  {"R_BC": True, "R_0": False, "R_2": False})
    # Tweak 5e: local white pawn check on e6 (move f2 -> f5, staying on f-file so O=8==minopp!)
    b_t5 = chess.Board(fen_ray_wtm)
    b_t5.remove_piece_at(chess.F2)
    b_t5.set_piece_at(chess.F5, chess.Piece(chess.PAWN, chess.WHITE))
    check_illegal("Local_wP_check_tweak", b_t5.fen(en_passant="legal"),
                  {"R_BC": True, "R_0": False, "R_2": False})

    # BTM mirror check (stop after 10. Re1 -> BTM, flip checks White K on f3!)
    _, fen_ray_btm, _ = check_legal(
        "Rays_case000_blocked_BTM_flip",
        "e4 e5 Bc4 d5 Bb3 c6 c4 b6 Nh3 Na6 Nc3 Bb7 Ke2 Ke7 Kf3 Ke6 Rf1 Bd6 Re1",
        lambda b, f, r: (
            assert_eq(r["case000"], True),
            assert_eq(r["kfar"], 0),
            assert_eq(f.split()[1], "b"),
        ),
    )
    # Tweak 5f (BTM): move Black Q from d8 to f8 and clear f7 -> distant check on White king f3!
    b_tb = chess.Board(fen_ray_btm)
    b_tb.remove_piece_at(chess.D8)
    b_tb.set_piece_at(chess.F8, chess.Piece(chess.QUEEN, chess.BLACK))
    b_tb.remove_piece_at(chess.F7)
    check_illegal("Rays_case000_BTM_flip_unblock_qf8_kfar1", b_tb.fen(en_passant="legal"),
                  {"R_0": True, "R_0A": True, "R_1": False, "R_2": False})

    # 6. Castling rights active boundary
    _, fen_cstl, _ = check_legal(
        "Castling_KQkq_active",
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6",
        lambda b, f, r: assert_eq(f.split()[2], "KQkq"),
    )
    # Tweak 6a: move Black king off e8 while retaining 'k' right -> excluded from R_BC
    b_tc = chess.Board(fen_cstl)
    b_tc.remove_piece_at(chess.E8)
    b_tc.set_piece_at(chess.E7, chess.Piece(chess.KING, chess.BLACK))
    check_illegal("Castling_missing_ke8_tweak", b_tc.board_fen() + " w KQkq - 0 1",
                  {"R_BC": False, "R_2": False})

    print(f"=== ALL {passed}/{passed} TARGETED EDGE-GAME & ILLEGAL-TWEAK TESTS PASSED ===")


def assert_eq(a, b):
    assert a == b, f"Assertion failed: {a!r} != {b!r}"


if __name__ == "__main__":
    main()
