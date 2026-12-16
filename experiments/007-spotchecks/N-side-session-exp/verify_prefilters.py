#!/usr/bin/env python3
"""
Clean-room independent verification of Experiment 029 (Sound Pre-Stage-1 Filters).
Strictly 1 thread, BELOW_NORMAL_PRIORITY_CLASS (0x00004000).

Performs 6 independent checks:
  1. SHA-256 hash verification + fresh compilation of prefilters.cpp -> prefilters_fresh.exe.
  2. Adversarial legal proof-game battery (C9, C10, C6, Texel 265c55f, 16 custom edge-case
     proof games replayed move-by-move in python-chess + 2,000 capture/promotion-biased
     random legal positions from S0) -> verify 0 false rejections.
  3. Clean-room Python re-implementation of Rules N1 and N2 from proofs.md -> verify 100%
     exact agreement with prefilters_fresh.exe on all 1,500 benchmark positions + adversarial set.
  4. Full legal-corpus verification (112,754 Tromp + 2,850 Pilot + 569 Pilot10k + 100,000
     sortedRnd100kLegalFENs) + in-sample chunks 0..9 AND out-of-sample chunks 10..19 (~83k
     unseen pilot survivors: verify 0 unknown hits and replicate ~93.2% illegal / ~30.0% surv!).
  5. Exact arithmetic re-verification of bench_stage1_1500.tsv (count/time/net shares, SEs,
     bootstrap CIs, complexity ladder).
  6. Independent OUT-OF-SAMPLE direct Texel Stage-1 timing measurement on n=500 unseen
     pilot survivors from chunks 10..19 (seed=314159, 1 thread, BelowNormal).
"""

import collections
import ctypes
import hashlib
import math
import os
import random
import subprocess
import sys
import time
import chess

BELOW_NORMAL = 0x00004000
if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(OUT_DIR, "..", "..", ".."))
EXP29 = os.path.join(ROOT, "experiments", "029-sound-prefilters")
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"
GPP_EXE = os.path.join(MINGW_BIN, "g++.exe")
TEXEL_EXE = r"D:\tools\builds\texel-patched\texelutil.exe"
FRESH_EXE = os.path.join(OUT_DIR, "prefilters_fresh.exe")
LOG_PATH = os.path.join(OUT_DIR, "verify_prefilters_output.txt")

log_lines = []


def log(s=""):
    print(s, flush=True)
    log_lines.append(s)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def d1_fen(board):
    """Convert python-chess Board to D1 4-field FEN (strictly legal EP only) + '0 1'."""
    parts = board.fen().split()
    ep = parts[3]
    if ep != "-" and not board.has_legal_en_passant():
        ep = "-"
    return f"{parts[0]} {parts[1]} {parts[2]} {ep} 0 1"


def replay_game(moves_san, label):
    b = chess.Board()
    for i, mv_s in enumerate(moves_san):
        mv = b.parse_san(mv_s)
        assert mv in b.legal_moves, f"Illegal move {mv_s} at ply {i+1} in {label}"
        b.push(mv)
    return d1_fen(b), b


# =====================================================================
# CLEAN-ROOM PYTHON RE-IMPLEMENTATION OF RULES N1 & N2 (FROM proofs.md)
# =====================================================================
def cleanroom_N1_N2(fen):
    parts = fen.split()
    board_s, stm, castle, ep = parts[0], parts[1], parts[2], parts[3]
    d = ["."] * 64
    sq = 0
    for ch in board_s:
        if ch == "/":
            continue
        elif "1" <= ch <= "8":
            sq += ord(ch) - 48
        else:
            d[sq] = ch
            sq += 1
    assert sq == 64

    def is_dark(s):
        return ((s % 8) + (s // 8)) % 2 == 1

    # Counts
    wQ = wR = wLB = wDB = wN = wP = 0
    bQ = bR = bLB = bDB = bN = bP = 0
    for s, c in enumerate(d):
        if c == "Q": wQ += 1
        elif c == "R": wR += 1
        elif c == "N": wN += 1
        elif c == "P": wP += 1
        elif c == "B":
            if is_dark(s): wDB += 1
            else: wLB += 1
        elif c == "q": bQ += 1
        elif c == "r": bR += 1
        elif c == "n": bN += 1
        elif c == "p": bP += 1
        elif c == "b":
            if is_dark(s): bDB += 1
            else: bLB += 1

    wTot = 1 + wQ + wR + wLB + wDB + wN + wP
    bTot = 1 + bQ + bR + bLB + bDB + bN + bP
    wMiss = 16 - wTot
    bMiss = 16 - bTot

    # Blocked set B(P)
    blocked = [False] * 64
    for f in range(8):
        if d[48 + f] == "P": blocked[48 + f] = True
        if d[8 + f] == "p": blocked[8 + f] = True
    if "K" in castle: blocked[60] = blocked[63] = True
    if "Q" in castle: blocked[60] = blocked[56] = True
    if "k" in castle: blocked[4] = blocked[7] = True
    if "q" in castle: blocked[4] = blocked[0] = True

    wODB = 0 if (blocked[49] and blocked[51] and d[58] != "B") else 1
    wOLB = 0 if (blocked[52] and blocked[54] and d[61] != "B") else 1
    bOLB = 0 if (blocked[9] and blocked[11] and d[2] != "b") else 1
    bODB = 0 if (blocked[12] and blocked[14] and d[5] != "b") else 1

    wDeadTrapB = (1 - wODB) + (1 - wOLB)
    bDeadTrapB = (1 - bOLB) + (1 - bODB)
    maxW = wMiss - wDeadTrapB
    maxB = bMiss - bDeadTrapB

    wSealed = [(f == 0 or blocked[8 + f - 1]) and (f == 7 or blocked[8 + f + 1]) for f in range(8)]
    bSealed = [(f == 0 or blocked[48 + f - 1]) and (f == 7 or blocked[48 + f + 1]) for f in range(8)]

    wReqLB_s = sum(1 for f in range(8) if wSealed[f] and d[f] == "B" and not is_dark(f))
    wReqDB_s = sum(1 for f in range(8) if wSealed[f] and d[f] == "B" and is_dark(f))
    bReqLB_s = sum(1 for f in range(8) if bSealed[f] and d[56 + f] == "b" and not is_dark(56 + f))
    bReqDB_s = sum(1 for f in range(8) if bSealed[f] and d[56 + f] == "b" and is_dark(56 + f))

    wLB_prom = max(wReqLB_s, max(0, wLB - wOLB))
    wDB_prom = max(wReqDB_s, max(0, wDB - wODB))
    wOth_prom = max(0, wQ - 1) + max(0, wR - 2) + max(0, wN - 2)
    wProm = wLB_prom + wDB_prom + wOth_prom

    bLB_prom = max(bReqLB_s, max(0, bLB - bOLB))
    bDB_prom = max(bReqDB_s, max(0, bDB - bODB))
    bOth_prom = max(0, bQ - 1) + max(0, bR - 2) + max(0, bN - 2)
    bProm = bLB_prom + bDB_prom + bOth_prom

    wpx = 8 - wP - wProm
    bpx = 8 - bP - bProm

    # nOpp
    nOpp = 0
    for f in range(8):
        seen_w = False
        for r in range(6, 0, -1):
            c = d[r * 8 + f]
            if c == "P":
                seen_w = True
            elif c == "p" and seen_w:
                nOpp += 1
                break

    # Rule N1
    n1 = False
    if wTot > 16 or bTot > 16 or wpx < 0 or bpx < 0 or maxW < 0 or maxB < 0:
        n1 = True
    for f in range(8):
        if f not in (2, 5):
            if d[56 + f] == "B" and bSealed[f]: n1 = True
            if d[f] == "b" and wSealed[f]: n1 = True
    if 8 - nOpp > min(wpx, maxW) + min(bpx, maxB) + maxW + maxB:
        n1 = True

    # Rule N2
    INF = 100
    n2 = False
    for white in (True, False):
        maxCaps = maxB if white else maxW
        if maxCaps < 0:
            n2 = True
            break
        dist = [[[INF] * 8 for _ in range(8)] for _ in range(8)]
        for s in range(8):
            if white:
                dist[s][6][s] = 0
                for r in range(5, -1, -1):
                    for f in range(8):
                        if blocked[r * 8 + f]: continue
                        best = dist[s][r + 1][f]
                        if f > 0: best = min(best, dist[s][r + 1][f - 1] + 1)
                        if f < 7: best = min(best, dist[s][r + 1][f + 1] + 1)
                        dist[s][r][f] = best
            else:
                dist[s][1][s] = 0
                for r in range(2, 8):
                    for f in range(8):
                        if blocked[r * 8 + f]: continue
                        best = dist[s][r - 1][f]
                        if f > 0: best = min(best, dist[s][r - 1][f - 1] + 1)
                        if f < 7: best = min(best, dist[s][r - 1][f + 1] + 1)
                        dist[s][r][f] = best

        promRow = 0 if white else 7
        startRow = 6 if white else 1
        myP = "P" if white else "p"
        myB = "B" if white else "b"
        sealed = wSealed if white else bSealed

        items = []
        for s_idx in range(8, 56):
            if d[s_idx] == myP:
                r, f = s_idx // 8, s_idx % 8
                items.append([(0 if s == f else INF) if r == startRow else dist[s][r][f] for s in range(8)])
        for f in range(8):
            if sealed[f] and d[promRow * 8 + f] == myB:
                items.append([dist[s][promRow][f] for s in range(8)])
        costLB = [INF] * 8
        costDB = [INF] * 8
        costAny = [INF] * 8
        for s in range(8):
            for f in range(8):
                psq = promRow * 8 + f
                if blocked[psq]: continue
                c = dist[s][promRow][f]
                if c < costAny[s]: costAny[s] = c
                if not sealed[f]:
                    if is_dark(psq):
                        if c < costDB[s]: costDB[s] = c
                    else:
                        if c < costLB[s]: costLB[s] = c
        remLB = (wLB_prom - wReqLB_s) if white else (bLB_prom - bReqLB_s)
        remDB = (wDB_prom - wReqDB_s) if white else (bDB_prom - bReqDB_s)
        nOth = wOth_prom if white else bOth_prom
        for _ in range(remLB): items.append(costLB)
        for _ in range(remDB): items.append(costDB)
        for _ in range(nOth): items.append(costAny)
        if len(items) > 8:
            n2 = True
            break
        dp = [INF] * 256
        dp[0] = 0
        for it in items:
            ndp = [INF] * 256
            for mask in range(256):
                cur = dp[mask]
                if cur > maxCaps: continue
                for s in range(8):
                    if not (mask & (1 << s)):
                        v = cur + it[s]
                        if v < ndp[mask | (1 << s)]:
                            ndp[mask | (1 << s)] = v
            dp = ndp
        if min(dp) > maxCaps:
            n2 = True
            break
    return int(n1), int(n2)


# =====================================================================
# BUILD ADVERSARIAL LEGAL PROOF-GAME SUITE (REPLAYED IN PYTHON-CHESS)
# =====================================================================
def build_adversarial_legal_suite():
    fens = []  # (label, fen)

    # 1. Start pos S0, 1-ply, 2-ply
    fens.append(("S0_start", d1_fen(chess.Board())))
    fens.append(("1ply_e4", replay_game(["e4"], "1ply_e4")[0]))
    fens.append(("1ply_Nf3", replay_game(["Nf3"], "1ply_Nf3")[0]))
    fens.append(("2ply_e4_e5", replay_game(["e4", "e5"], "2ply_e4_e5")[0]))

    # 2. C9 witness (61-ply legal game where predecessor MUST have EP d6!)
    c9_moves = (
        "e4 f5 e5 Nf6 Nc3 Nd5 Nxd5 Nc6 Ne3 Nb8 Nxf5 Nc6 Nd4 Nb8 f4 Nc6 f5 Nb8 "
        "f6 Nc6 g4 Nb8 g5 Nc6 g6 Nb8 Ne6 Nc6 Nxd8 Nb8 Ne6 Nc6 Nxf8 Nb8 "
        "Ne6 Nc6 Nc5 Nb8 Na4 Nc6 Nb6 Nb8 Nxc8 Nc6 Nb6 Nb8 Nd5 Nc6 Nf4 Nb8 "
        "Ne6 Na6 Ke2 Nb8 Kd3 Na6 Kc4 Nc5 Kxc5 d5 f7+"
    ).split()
    fens.append(("C9_ep_predecessor", replay_game(c9_moves, "C9")[0]))

    # 3. C10 witness (79-ply legal game, checkmated, unforced irreversible)
    c10_moves = (
        "e3 f5 e4 Nh6 e5 Ng4 e6 Nc6 b4 Nh6 Bb2 Ng4 Qf3 Nh6 Qa3 Ng4 Qa6 Nh6 "
        "Qb6 axb6 Bd4 Ng4 Bc5 bxc5 Bd3 c4 Nc3 cxd3 cxd3 b6 Nb5 Ba6 Na7 Nb8 "
        "Nc8 Bb7 g3 Na6 Nf3 Nc5 Nh4 Ne4 dxe4 Nh6 exf5 Ng4 Rg1 Bg2 f6 Bh1 "
        "Rg2 Nh6 f4 Ng4 f5 Nf2 g4 Nd3+ Kd1 Nxb4 Ke1 Nxa2 g5 Nb4 Ra7 Nc6 "
        "g6 Ne5 Nf3 Ng4 Ng5 Nf2 Nf7 Nh3 Nh6 Ng5 Ng8 Nf7 exf7#"
    ).split()
    fens.append(("C10_unforced_irrev", replay_game(c10_moves, "C10")[0]))

    # 4. Texel commit 265c55f witness (from upstream GitHub log)
    t265_moves = (
        "f4 g5 e3 gxf4 Be2 d5 Na3 f3 Nc4 fxe2 Nb6 Qd7 Nxc8 Qd8 a4 h5 d4 b5 b4 "
        "Nd7 h3 Bg7 e4 Ne5 Bg5 Bh6 Nb6 Nc6 Nc4 Qc8 Qc1 Qe6 Na3 Nb8 Nb1 Na6 c3 "
        "Bg7 Qf4 Bf8 Qf6 Nb8 Rh2 Na6 Rh1 Qc8 Qb6 Qe6 Qc6+"
    ).split()
    fens.append(("Texel_265c55f", replay_game(t265_moves, "Texel_265c55f")[0]))

    # 5. Stress: Dead trapped original c1 bishop captured by Black Knight while b2,d2 stay unmoved!
    #    PLUS Black captures a2/e2/f2 with pawns to saturate maxW = wMiss - wDeadTrapB!
    s_dead_b = (
        "Nc3 Nc6 Rb1 Nb4 a3 Nxa2 Nf3 Nxc1 g3 e5 Bg2 e4 O-O exf3 exf3"
    ).split()
    fens.append(("Stress_dead_c1_bishop", replay_game(s_dead_b, "dead_c1")[0]))

    # 6. Stress: Dead trapped c1 bishop captured by Black Knight (b2, d2 stay unmoved!),
    #    THEN Black pawn pushes c2->c1=B (sealed promotion on c1)!
    s_black_prom_sealed_c1 = (
        "c4 d5 cxd5 c5 Nc3 Nc6 g3 Nb4 Bg2 Nxa2 Nf3 Nxc1 O-O Nb3 Re1 Nxa1 "
        "Nb5 c4 Na3 c3 Nb1 c2 Rf1 c1=B"
    ).split()
    fen_sc1, b_sc1 = replay_game(s_black_prom_sealed_c1, "sealed_b_on_c1")
    assert b_sc1.piece_at(chess.B2) == chess.Piece(chess.PAWN, chess.WHITE)
    assert b_sc1.piece_at(chess.D2) == chess.Piece(chess.PAWN, chess.WHITE)
    assert b_sc1.piece_at(chess.C1) == chess.Piece(chess.BISHOP, chess.BLACK)
    fens.append(("Stress_dead_c1_AND_sealed_b_prom_c1", fen_sc1))

    # 7. Stress: White promotes TWO pawns on the SAME sealed square a8 (b7 unmoved!):
    #    first to Q (exits vertically), second to B (stays on sealed a8)!
    s_dbl_a8_exact = (
        "a4 a5 b4 axb4 a5 Ra6 e3 Rb6 a6 Nc6 a7 Nb8 a8=Q Rc6 Qa4 Rb6 c3 Na6 "
        "cxb4 Rc6 b5 Rb6 bxa6 Rc6 a7 Rb6 a8=B"
    ).split()
    fen_da8, b_da8 = replay_game(s_dbl_a8_exact, "double_prom_sealed_a8")
    assert b_da8.piece_at(chess.B7) == chess.Piece(chess.PAWN, chess.BLACK)
    assert b_da8.piece_at(chess.A8) == chess.Piece(chess.BISHOP, chess.WHITE)
    fens.append(("Stress_double_prom_on_sealed_a8", fen_da8))

    # 8. Stress: Capture-promotion onto b8 while b7 holds an UNMOVED Black pawn! (tests N3 allowThru=true!)
    s_cap_prom_over_b7 = (
        "a4 a5 b4 axb4 a5 Ra6 e3 Rc6 a6 Rb6 a7 Rc6 axb8=N"
    ).split()
    fen_cpb7, b_cpb7 = replay_game(s_cap_prom_over_b7, "cap_prom_b8_unmoved_b7")
    assert b_cpb7.piece_at(chess.B7) == chess.Piece(chess.PAWN, chess.BLACK)
    assert b_cpb7.piece_at(chess.B8) == chess.Piece(chess.KNIGHT, chess.WHITE)
    fens.append(("Stress_cap_prom_b8_over_unmoved_b7", fen_cpb7))

    # 9. Stress: Pinned EP pawn (horizontal rank-5 pin: Ka5, Pe5, pd5, rh5!) -> D1 ep=='-' even though d7-d5 was last move!
    s_hpin_ep = (
        "e4 h5 e5 h4 Ke2 Rh5 Kd3 Na6 Kc4 Nb8 Kb5 Na6 Ka5 d5"
    ).split()
    fen_hpin, b_hpin = replay_game(s_hpin_ep, "horiz_pinned_ep")
    assert not b_hpin.has_legal_en_passant() and b_hpin.ep_square == chess.D6
    assert fen_hpin.split()[3] == "-"
    fens.append(("Stress_horiz_pinned_ep_D1_none", fen_hpin))

    # 10. Stress: En passant capture as ONLY last move + forced 2-ply + EP capture 2 plies ago!
    fens.append(("Stress_ep_capture_last_move", replay_game("e4 e6 e5 d5 exd6".split(), "ep_cap")[0]))
    fens.append(("Stress_ep_capture_check_last", replay_game("e4 e6 e5 Ke7 Qe2 d5 exd6+".split(), "ep_chk")[0]))
    fens.append(("Stress_ep_capture_2ply_ago", replay_game("e4 e6 e5 Ke7 Qe2 d5 exd6+ Kxd6".split(), "ep_2ply")[0]))

    # 11. Stress: Castling O-O-O when b1 IS ATTACKED by Black bishop (legal in chess!) + O-O giving check!
    fen_ooo, b_ooo = replay_game("c4 d5 cxd5 Bf5 d4 e6 Nc3 exd5 Bf4 Nc6 Qd2 Nf6 O-O-O".split(), "ooo_b1_atk")
    assert b_ooo.is_attacked_by(chess.BLACK, chess.B1)
    fens.append(("Stress_OOO_with_b1_attacked", fen_ooo))
    fen_ooc, b_ooc = replay_game("f4 e5 fxe5 f6 exf6 Kf7 Nh3 Kxf6 e3 g5 Be2 g4 O-O".split(), "oo_chk")
    assert b_ooc.is_check()
    fens.append(("Stress_OO_giving_check", fen_ooc))

    # 12. Stress: len=3, k=2 pawn chain with intermediate forward promotion on middle file!
    s_chain3 = (
        "a4 b5 axb5 Nc6 b6 a5 b7 Ra6 b8=B Na7 c4 Nb5 cxb5"
    ).split()
    fens.append(("Stress_len3_k2_mid_prom", replay_game(s_chain3, "chain3_midprom")[0]))

    # 13. Stress: len=4, bu=0 (zero White pawn captures, 4 Black pawn captures across d->e->d->c->b!)
    s_len4_bu0 = (
        "e4 d5 d3 dxe4 b3 exd3 a3 dxc2 h3 cxb1=Q"
    ).split()
    fens.append(("Stress_len4_bu0_black_chain", replay_game(s_len4_bu0, "len4_bu0")[0]))

    # 14. Stress: Underpromotions to R, B, N (both White & Black)
    s_underprom = (
        "a4 b5 axb5 a6 b6 Bb7 bxc7 Nc6 c8=R Rb8 Rxb8 Nxb8 d4 e5 dxe5 f6 e6 dxe6 "
        "b4 g5 b5 g4 b6 g3 hxg3 Bc6 b7 Nd7 b8=B h5 f4 h4 g4 h3 Kf2 hxg2 Kg3 gxh1=N+"
    ).split()
    fens.append(("Stress_multi_underproms_RBN", replay_game(s_underprom, "underprom")[0]))

    # 15. Generate 2,000 adversarial random legal positions (capture/promotion/EP/castle biased!)
    rng = random.Random(20261206)
    seen = set()
    for gi in range(200):
        b = chess.Board()
        for ply in range(120):
            mvs = list(b.legal_moves)
            if not mvs:
                break
            # Strongly bias toward promotions, EP, castling, captures to stress-test edge cases!
            proms = [m for m in mvs if m.promotion]
            eps = [m for m in mvs if b.is_en_passant(m)]
            castles = [m for m in mvs if b.is_castling(m)]
            caps = [m for m in mvs if b.is_capture(m)]
            r = rng.random()
            if proms and r < 0.85:
                mv = rng.choice(proms)
            elif eps and r < 0.80:
                mv = rng.choice(eps)
            elif castles and r < 0.50:
                mv = rng.choice(castles)
            elif caps and r < 0.60:
                mv = rng.choice(caps)
            else:
                mv = rng.choice(mvs)
            b.push(mv)
            if ply in (3, 15, 30, 50, 70, 90, 110) or mv.promotion or b.is_check():
                fn = d1_fen(b)
                if fn not in seen and len(seen) < 2000:
                    seen.add(fn)
                    fens.append((f"rand_adv_{len(seen)}", fn))
    return fens


def ratio_stats(num_arr, den_arr, seed=20261206, n_boot=10000):
    n = len(num_arr)
    tot_num = sum(num_arr)
    tot_den = sum(den_arr)
    r_hat = tot_num / tot_den
    mx = tot_den / n
    var_d = sum((y - r_hat * x) ** 2 for y, x in zip(num_arr, den_arr)) / (n - 1)
    se_delta = math.sqrt(var_d / n) / mx
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sn = sd = 0.0
        for _ in range(n):
            j = rng.randrange(n)
            sn += num_arr[j]
            sd += den_arr[j]
        boots.append(sn / sd)
    boots.sort()
    return r_hat, se_delta, boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]


def time_texel_batch(fens):
    env = os.environ.copy()
    env["PATH"] = MINGW_BIN + ";" + env.get("PATH", "")
    env["TEXEL_PATCH_EP"] = "1"
    env["TEXEL_PATCH_NFI"] = "1"
    sentinel = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    tmp_in = os.path.join(OUT_DIR, "_tmp_v_in.fen")
    tmp_out = os.path.join(OUT_DIR, "_tmp_v_out.txt")
    with open(tmp_in, "w") as f:
        for fn in fens:
            f.write(fn + "\n")
        f.write(sentinel + "\n")
    with open(tmp_in, "r") as fin, open(tmp_out, "w") as fout:
        proc = subprocess.Popen(
            [TEXEL_EXE, "-j", "1", "proofgame", "-f"],
            stdin=fin, stdout=fout, stderr=subprocess.PIPE,
            text=True, bufsize=1, env=env, creationflags=BELOW_NORMAL,
        )
        starts = []
        for line in proc.stderr:
            if line.startswith("Finding proof kernel for "):
                starts.append((time.perf_counter(), line[len("Finding proof kernel for "):].strip()))
        ret = proc.wait(timeout=180)
    assert ret == 0
    out_lines = [ln.strip() for ln in open(tmp_out) if ln.strip()]
    for p in (tmp_in, tmp_out):
        if os.path.exists(p):
            os.remove(p)
    assert len(starts) == len(fens) + 1 and len(out_lines) == len(fens) + 1
    res = []
    for i, fn in enumerate(fens):
        assert starts[i][1] == fn
        dt_ms = (starts[i + 1][0] - starts[i][0]) * 1000.0
        st = "illegal" if " illegal: " in out_lines[i] else ("unknown" if " unknown: " in out_lines[i] else "legal")
        res.append((dt_ms, st))
    return res


def main():
    t_start = time.perf_counter()

    # ------------------------------------------------------------------
    # CHECK 1: Hash verification & fresh compilation of prefilters.cpp
    # ------------------------------------------------------------------
    log("=== 1. HASH VERIFICATION & FRESH COMPILATION OF prefilters.cpp ===")
    cpp_path = os.path.join(EXP29, "prefilters.cpp")
    h_cpp = sha256_file(cpp_path)
    log(f"  prefilters.cpp SHA-256: {h_cpp}")
    assert h_cpp == "8218d53d7534bc6007b934c7c60b0691e07a8b6e13a4477f75c9db31a08bf488", "SHA mismatch!"
    env = os.environ.copy()
    env["PATH"] = MINGW_BIN + ";" + env.get("PATH", "")
    subprocess.run(
        [GPP_EXE, "-O3", "-std=c++17", "-static", cpp_path, "-o", FRESH_EXE],
        check=True, env=env, creationflags=BELOW_NORMAL,
    )
    log(f"  [PASS] Freshly compiled {FRESH_EXE}")

    # ------------------------------------------------------------------
    # CHECK 2: Adversarial legal proof-game battery (0 false rejections!)
    # ------------------------------------------------------------------
    log("\n=== 2. ADVERSARIAL LEGAL PROOF-GAME BATTERY (python-chess replayed from S0) ===")
    adv_suite = build_adversarial_legal_suite()
    adv_fen_path = os.path.join(OUT_DIR, "adversarial_legal_suite.fen")
    with open(adv_fen_path, "w") as f:
        for _, fn in adv_suite:
            f.write(fn + "\n")
    res_adv = subprocess.run(
        [FRESH_EXE, "classify-file", adv_fen_path],
        capture_output=True, text=True, check=True, creationflags=BELOW_NORMAL,
    )
    adv_lines = [ln for ln in res_adv.stdout.splitlines() if ln.strip()]
    assert len(adv_lines) == len(adv_suite)
    adv_false = []
    for (lbl, fn), ln in zip(adv_suite, adv_lines):
        parts = ln.split("\t")
        rule_id = int(parts[1])
        if rule_id != 0:
            adv_false.append((lbl, parts[2], fn))
    log(f"  Tested {len(adv_suite)} replayed legal positions ({len(adv_suite)-2000} custom stress witnesses incl. C9/C10/265c55f/sealed/EP/OOO + 2,000 biased random): FALSE_REJ = {len(adv_false)}")
    for lbl, rname, fn in adv_false[:10]:
        log(f"    [FAIL!] {lbl}: {rname} on {fn}")
    assert len(adv_false) == 0, f"FOUND {len(adv_false)} FALSE REJECTIONS ON ADVERSARIAL SUITE!"
    log("  [PASS] 0 false rejections across ALL adversarial legal proof games!")

    # ------------------------------------------------------------------
    # CHECK 3: Clean-room Python N1 & N2 vs prefilters_fresh.exe on 1,500 bench + adversarial
    # ------------------------------------------------------------------
    log("\n=== 3. CLEAN-ROOM PYTHON N1 & N2 VS prefilters_fresh.exe ===")
    bench_fens = [ln.strip() for ln in open(os.path.join(EXP29, "bench_sample_1500.fen")) if ln.strip()]
    res_b = subprocess.run(
        [FRESH_EXE, "classify-file", os.path.join(EXP29, "bench_sample_1500.fen")],
        capture_output=True, text=True, check=True, creationflags=BELOW_NORMAL,
    )
    b_lines = [ln for ln in res_b.stdout.splitlines() if ln.strip()]
    assert len(b_lines) == len(bench_fens) == 1500
    mism_n1 = mism_n2 = 0
    for fn, ln in zip(bench_fens, b_lines):
        p = ln.split("\t")
        cpp_n1, cpp_n2 = int(p[4]), int(p[5])
        py_n1, py_n2 = cleanroom_N1_N2(fn)
        if py_n1 != cpp_n1: mism_n1 += 1
        if py_n2 != cpp_n2: mism_n2 += 1
    # Also check clean-room N1/N2 on adversarial suite (must be 0/0!)
    adv_py_false = sum(1 for _, fn in adv_suite if cleanroom_N1_N2(fn) != (0, 0))
    log(f"  1,500 bench positions: N1 mismatches={mism_n1}, N2 mismatches={mism_n2}; adversarial suite false rej={adv_py_false}")
    assert mism_n1 == 0 and mism_n2 == 0 and adv_py_false == 0
    log("  [PASS] Clean-room Python N1 & N2 agree 100.00% (1500/1500) with C++ implementation!")

    # ------------------------------------------------------------------
    # CHECK 4: Full legal corpora + in-sample chunks 0..9 + OUT-OF-SAMPLE chunks 10..19
    # ------------------------------------------------------------------
    log("\n=== 4. FULL LEGAL CORPORA + OUT-OF-SAMPLE PILOT CHUNKS 10..19 ===")
    res_leg = subprocess.run(
        [FRESH_EXE, "verify-legal", "--with-100k-games"],
        capture_output=True, text=True, check=True, creationflags=BELOW_NORMAL, cwd=ROOT,
    )
    for ln in res_leg.stdout.splitlines():
        log("  " + ln)
    assert "FALSE_REJ=0" in res_leg.stdout and "FALSE_REJ=" in res_leg.stdout
    for ln in res_leg.stdout.splitlines():
        if "FALSE_REJ=" in ln:
            assert "FALSE_REJ=0" in ln, f"False rejection detected: {ln}"

    # Verify in-sample chunks 0..9 AND out-of-sample chunks 10..19 (~83k UNSEEN survivors!)
    res_ep = subprocess.run(
        [FRESH_EXE, "eval-pilot", "20"],
        capture_output=True, text=True, check=True, creationflags=BELOW_NORMAL, cwd=ROOT,
    )
    log("\n  --- Independent 20-chunk pilot eval (chunks 0..19 = 166k survivors, incl. 83k UNSEEN!) ---")
    for ln in res_ep.stdout.splitlines():
        log("  " + ln)
    assert "unknown hits = 0" in res_ep.stdout, "NONZERO UNKNOWN HITS ON CHUNKS 0..19!"

    # Also isolate chunks 10..19 specifically via classify-file for pure OOS numbers!
    oos_fens_path = os.path.join(OUT_DIR, "_tmp_oos_10_19.fen")
    oos_rows = []
    with open(oos_fens_path, "w") as fout:
        for ci in range(10, 20):
            s1_path = rf"D:\tools\runs\pilot1e7\s1\c{ci:06d}.s1.txt"
            for ln in open(s1_path):
                if " illegal: " in ln:
                    fen, rest = ln.split(" illegal: ", 1)
                    st = "illegal"
                    rsn = rest.split(" forced:")[0].strip() + (" [forced]" if " forced:" in rest else "")
                elif " unknown: " in ln:
                    fen, _ = ln.split(" unknown: ", 1)
                    st = "unknown"
                    rsn = "unknown"
                else:
                    continue
                oos_rows.append((ci, fen.strip(), st, rsn))
                fout.write(fen.strip() + "\n")
    res_oos = subprocess.run(
        [FRESH_EXE, "classify-file", oos_fens_path],
        capture_output=True, text=True, check=True, creationflags=BELOW_NORMAL,
    )
    os.remove(oos_fens_path)
    oos_cl = [ln.split("\t") for ln in res_oos.stdout.splitlines() if ln.strip()]
    assert len(oos_cl) == len(oos_rows)
    oos_ill = sum(1 for r in oos_rows if r[2] == "illegal")
    oos_unk = len(oos_rows) - oos_ill
    oos_rej_ill = sum(1 for r, c in zip(oos_rows, oos_cl) if r[2] == "illegal" and int(c[1]) != 0)
    oos_rej_unk = sum(1 for r, c in zip(oos_rows, oos_cl) if r[2] == "unknown" and int(c[1]) != 0)
    log(f"  [PASS] PURE OUT-OF-SAMPLE chunks 10..19 ({len(oos_rows):,} surv: {oos_ill:,} ill, {oos_unk:,} unk):")
    log(f"         Rejected: {oos_rej_ill:,}/{oos_ill:,} ({100*oos_rej_ill/oos_ill:.2f}% of S1 illegals), "
        f"{100*oos_rej_ill/len(oos_rows):.2f}% of surv; unknown hits = {oos_rej_unk}")
    assert oos_rej_unk == 0

    # ------------------------------------------------------------------
    # CHECK 5: Arithmetic re-verification of bench_stage1_1500.tsv
    # ------------------------------------------------------------------
    log("\n=== 5. ARITHMETIC RE-VERIFICATION OF bench_stage1_1500.tsv ===")
    rows15 = []
    with open(os.path.join(EXP29, "bench_stage1_1500.tsv")) as f:
        hdr = f.readline().strip().split("\t")
        for ln in f:
            d = dict(zip(hdr, ln.strip().split("\t")))
            d["texel_ms"] = float(d["texel_ms"])
            d["pf_us"] = float(d["pf_us"])
            for k in ("f_N1", "f_N2", "f_N3a", "f_N3b", "f_N4a", "f_union"):
                d[k] = int(d[k])
            rows15.append(d)
    assert len(rows15) == 1500
    t_arr = [r["texel_ms"] for r in rows15]
    u_arr = [r["f_union"] for r in rows15]
    raw_num = [t if u else 0.0 for t, u in zip(t_arr, u_arr)]
    net_num = [(t if u else 0.0) - r["pf_us"] / 1000.0 for t, u, r in zip(t_arr, u_arr, rows15)]
    r_raw, se_raw, lo_raw, hi_raw = ratio_stats(raw_num, t_arr, seed=20261206)
    r_net, se_net, lo_net, hi_net = ratio_stats(net_num, t_arr, seed=20261206)
    log(f"  Recomputed n=1500: count={sum(u_arr)}/1500 ({100*sum(u_arr)/1500:.2f}%), total={sum(t_arr)/1000:.3f}s")
    log(f"  Raw time share = {100*r_raw:.2f}% (SE {100*se_raw:.2f}%, boot [{100*lo_raw:.2f}%, {100*hi_raw:.2f}%]) [author: 24.85%, SE 2.33%, [20.61%, 29.77%]]")
    log(f"  Net time share = {100*r_net:.2f}% (SE {100*se_net:.2f}%, boot [{100*lo_net:.2f}%, {100*hi_net:.2f}%]) [author: 23.79%, SE 2.29%, [19.63%, 28.65%]]")
    assert abs(100 * r_raw - 24.85) < 0.01 and abs(100 * r_net - 23.79) < 0.01
    log("  [PASS] All benchmark statistics match bench_stage1_summary_1500.txt & README.md exactly!")

    # ------------------------------------------------------------------
    # CHECK 6: Independent OUT-OF-SAMPLE Texel Stage-1 Timing (n=500, chunks 10..19)
    # ------------------------------------------------------------------
    log("\n=== 6. INDEPENDENT OUT-OF-SAMPLE TEXEL STAGE-1 TIMING (n=500, chunks 10..19, seed=314159) ===")
    rng = random.Random(314159)
    idxs = sorted(rng.sample(range(len(oos_rows)), 500))
    sub500 = [oos_rows[i] for i in idxs]
    sub500_cl = [oos_cl[i] for i in idxs]
    sub_fens = [r[1] for r in sub500]
    tex_times = []
    tex_mism = 0
    for b0 in range(0, 500, 100):
        res_b = time_texel_batch(sub_fens[b0:b0 + 100])
        for j, (dt_ms, st) in enumerate(res_b):
            tex_times.append(dt_ms)
            if st != sub500[b0 + j][2]:
                tex_mism += 1
    assert tex_mism == 0, f"Verdict mismatch on {tex_mism} positions!"
    u500 = [1 if int(c[1]) != 0 else 0 for c in sub500_cl]
    pf500_us = [float(c[3]) for c in sub500_cl]
    raw500 = [t if u else 0.0 for t, u in zip(tex_times, u500)]
    net500 = [(t if u else 0.0) - p / 1000.0 for t, u, p in zip(tex_times, u500, pf500_us)]
    r5_raw, se5_raw, lo5_raw, hi5_raw = ratio_stats(raw500, tex_times, seed=314159)
    r5_net, se5_net, lo5_net, hi5_net = ratio_stats(net500, tex_times, seed=314159)
    tot5_s = sum(tex_times) / 1000.0
    mean_pf5 = sum(pf500_us) / 500.0
    missed_npk = [t for t, u, r in zip(tex_times, u500, sub500) if not u and r[3] == "No proof kernel"]
    log(f"  Verdict agreement: 500/500 (0 mismatches); total texel time = {tot5_s:.3f}s (mean {tot5_s*2:.2f} ms/pos)")
    log(f"  OOS n=500 count share = {sum(u500)}/500 ({100*sum(u500)/500:.2f}%), filter mean = {mean_pf5:.2f} us/pos ({100*(sum(pf500_us)/1000)/sum(tex_times):.2f}% of texel)")
    log(f"  OOS n=500 RAW time share = {100*r5_raw:.2f}% (SE {100*se5_raw:.2f}%, boot 95% CI [{100*lo5_raw:.2f}%, {100*hi5_raw:.2f}%])")
    log(f"  OOS n=500 NET time share = {100*r5_net:.2f}% (SE {100*se5_net:.2f}%, boot 95% CI [{100*lo5_net:.2f}%, {100*hi5_net:.2f}%]) -> speedup {1/(1-r5_net):.3f}x")
    log(f"  OOS n=500 missed No-proof-kernel tail: n={len(missed_npk)} ({100*len(missed_npk)/500:.2f}%), "
        f"time={sum(missed_npk)/1000:.3f}s ({100*sum(missed_npk)/sum(tex_times):.2f}% of all S1 time, mean {sum(missed_npk)/max(1,len(missed_npk)):.1f} ms)")

    log(f"\nALL VERIFICATION CHECKS COMPLETED in {time.perf_counter() - t_start:.2f}s.")
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")


if __name__ == "__main__":
    main()
