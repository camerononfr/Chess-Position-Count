#!/usr/bin/env python3
"""
Experiment 005: Reproducible soundness audit of Peter Osterlund's texel Stage-1 filter
(texelutil proofgame -f) on the three caveats identified in Session 1:
  1. proofgamefilter.cpp:279 (useNonForcedIrreversible = true) + proofgame.cpp:257-263
  2. proofkernel.cpp:376-389, 737 (nAllowedPromotions(oc, false) <= 0)
  3. proofgame.cpp:149, 180 (RevMoveGen::genMoves(..., includeAllEpSquares = false))

Verifies explicit legal proof games from the standard starting position in python-chess,
then tests both the pre-final position and final goalPos against native texelutil.exe.
"""

import json
import os
import subprocess
from itertools import product
import chess

TEXELUTIL = r"D:\tools\builds\texel\texelutil.exe"
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"

ENV = os.environ.copy()
ENV["PATH"] = MINGW_BIN + ";" + ENV["PATH"]


def run_texel_filter(fen: str):
    p = subprocess.run(
        [TEXELUTIL, "-j", "1", "proofgame", "-f"],
        input=fen + "\n",
        text=True,
        capture_output=True,
        env=ENV,
    )
    return {
        "returncode": p.returncode,
        "stdout": p.stdout.strip(),
        "stderr_summary": [
            ln
            for ln in p.stderr.splitlines()
            if any(
                k in ln
                for k in (
                    "min cost",
                    "Checking move",
                    "Forced last move",
                    "Only irreversible",
                    "New goalPos",
                    "found:",
                    "Move rejected",
                )
            )
        ],
    }


def replay_and_verify(name: str, moves_san: list[str], expected_fen4: str):
    b = chess.Board()
    san_numbered = []
    pre_final_fen = None
    pre_final_has_ep = None
    pre_final_ep_moves = None

    for idx, san in enumerate(moves_san):
        if idx == len(moves_san) - 1:
            pre_final_fen = b.fen()
            pre_final_has_ep = b.has_legal_en_passant()
            pre_final_ep_moves = [b.san(m) for m in b.legal_moves if b.is_en_passant(m)]
        move = b.parse_san(san)
        assert move in b.legal_moves, f"{name}: illegal move at ply {idx+1}: {san}"
        canon = b.san(move)
        if idx % 2 == 0:
            san_numbered.append(f"{idx // 2 + 1}. {canon}")
        else:
            san_numbered[-1] += f" {canon}"
        b.push(move)

    final_fen = b.fen()
    actual_fen4 = " ".join(final_fen.split()[:4])
    assert actual_fen4 == expected_fen4, f"{name}: FEN mismatch: {actual_fen4} != {expected_fen4}"
    return {
        "name": name,
        "plies": len(moves_san),
        "moves_pgn": " ".join(san_numbered),
        "pre_final_fen": pre_final_fen,
        "pre_final_fen_01": " ".join(pre_final_fen.split()[:4]) + " 0 1",
        "pre_final_has_legal_ep": pre_final_has_ep,
        "pre_final_ep_moves_san": pre_final_ep_moves,
        "final_fen": final_fen,
        "final_fen_01": actual_fen4 + " 0 1",
        "piece_count": len(b.piece_map()),
        "in_check": b.is_check(),
    }


def audit_caveat2_compute_goal_data():
    """Exhaustive check of ProofKernel::PawnColumn::computeGoalData over all maxPawns=7 configs."""
    total_triples = 0
    ub_false = 0
    complete_and_ub_false = 0
    complete_and_neg_nprom = 0
    sample_ub_false = []

    for can_w in (False, True):
        for can_b in (False, True):
            for glen in range(0, 8):
                for g in product("WB", repeat=glen):
                    gs = "".join(g)
                    for dlen in range(0, 8):
                        for d in product("WB", repeat=dlen):
                            ds = "".join(d)
                            total_triples += 1

                            def n_prom(s, c, can_f):
                                if not can_f:
                                    return 0
                                cnt = 0
                                seq = reversed(s) if c == "W" else s
                                stop = "B" if c == "W" else "W"
                                for ch in seq:
                                    if ch == stop:
                                        break
                                    cnt += 1
                                return cnt

                            max_w = n_prom(ds, "W", can_w)
                            max_b = n_prom(ds, "B", can_b)

                            def comp(offs):
                                if ds[offs : offs + glen] != gs:
                                    return -1, -1
                                wp = 0
                                for ch in reversed(ds[offs + glen :]):
                                    if ch == "B":
                                        break
                                    wp += 1
                                bp = 0
                                for ch in ds[:offs]:
                                    if ch == "W":
                                        break
                                    bp += 1
                                return wp, bp

                            white_prom, black_prom = -1, -1
                            is_complete = False
                            for offs in range(0, dlen - glen + 1):
                                wp, bp = comp(offs)
                                if wp + bp > white_prom + black_prom:
                                    white_prom, black_prom = wp, bp
                                if (
                                    wp >= 0
                                    and bp >= 0
                                    and min(wp, max_w) + min(bp, max_b) + glen == dlen
                                ):
                                    is_complete = True
                            unique_best = True
                            for offs in range(0, dlen - glen + 1):
                                wp, bp = comp(offs)
                                if wp > white_prom or bp > black_prom:
                                    unique_best = False
                                    break
                            nw = min(white_prom, max_w) if unique_best else -1
                            nb = min(black_prom, max_b) if unique_best else -1
                            if not unique_best:
                                ub_false += 1
                                if is_complete:
                                    complete_and_ub_false += 1
                                if can_w and can_b and len(sample_ub_false) < 8:
                                    sample_ub_false.append({"data": ds, "goal": gs})
                            if is_complete and (nw < 0 or nb < 0):
                                complete_and_neg_nprom += 1

    return {
        "total_triples_checked": total_triples,
        "unique_best_false_count": ub_false,
        "complete_and_unique_best_false": complete_and_ub_false,
        "complete_and_negative_nProm": complete_and_neg_nprom,
        "sample_unique_best_false_mask11": sample_ub_false,
    }


def main():
    # --- CAVEAT 1: proofgamefilter.cpp:279 (useNonForcedIrreversible = true) ---
    caveat1_moves = [
        "e3", "f5", "e4", "Nh6", "e5", "Ng4", "e6", "Nc6",
        "b4", "Nh6", "Bb2", "Ng4", "Qf3", "Nh6", "Qa3", "Ng4",
        "Qa6", "Nh6", "Qb6", "axb6", "Bd4", "Ng4", "Bc5", "bxc5",
        "Bd3", "c4", "Nc3", "cxd3", "cxd3", "b6", "Nb5", "Ba6",
        "Na7", "Nb8", "Nc8", "Bb7", "g3", "Na6", "Nf3", "Nc5",
        "Nh4", "Ne4", "dxe4", "Nh6", "exf5", "Ng4", "Rg1", "Bg2",
        "f6", "Bh1", "Rg2", "Nh6", "f4", "Ng4", "f5", "Nf2",
        "g4", "Nd3+", "Kd1", "Nxb4", "Ke1", "Nxa2", "g5", "Nb4",
        "Ra7", "Nc6", "g6", "Ne5", "Nf3", "Ng4", "Ng5", "Nf2",
        "Nf7", "Nh3", "Nh6", "Ng5", "Ng8", "Nf7", "exf7+",
    ]
    c1 = replay_and_verify(
        "caveat1_useNonForcedIrreversible",
        caveat1_moves,
        "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -",
    )
    c1["texel_pre_final"] = run_texel_filter(c1["pre_final_fen_01"])
    c1["texel_final"] = run_texel_filter(c1["final_fen_01"])

    # --- CAVEAT 3: proofgame.cpp:149,180 (includeAllEpSquares = false) ---
    caveat3_moves = [
        "e4", "f5", "e5", "Nf6", "Nc3", "Nd5", "Nxd5", "Nc6",
        "Ne3", "Nb8", "Nxf5", "Nc6", "Nd4", "Nb8", "f4", "Nc6",
        "f5", "Nb8", "f6", "Nc6", "g4", "Nb8", "g5", "Nc6",
        "g6", "Nb8", "Ne6", "Nc6", "Nxd8", "Nb8", "Ne6", "Nc6",
        "Nxf8", "Nb8", "Ne6", "Nc6", "Nc5", "Nb8", "Na4", "Nc6",
        "Nb6", "Nb8", "Nxc8", "Nc6", "Nb6", "Nb8", "Nd5", "Nc6",
        "Nf4", "Nb8", "Ne6", "Na6", "Ke2", "Nb8", "Kd3", "Na6",
        "Kc4", "Nc5", "Kxc5", "d5", "f7+",
    ]
    c3 = replay_and_verify(
        "caveat3_includeAllEpSquares_false",
        caveat3_moves,
        "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -",
    )
    c3["texel_pre_final"] = run_texel_filter(c3["pre_final_fen_01"])
    c3["texel_final"] = run_texel_filter(c3["final_fen_01"])

    # --- CAVEAT 2: proofkernel.cpp:376-389, 737 ---
    c2_exhaustive = audit_caveat2_compute_goal_data()
    # Also verify our 6-pawn c-file game (tested in ProofKernel: handled via maxPawns=7!)
    c2_6pawn_moves = [
        "Nc3", "d6", "Na4", "f6", "Nb6", "cxb6", "c4", "Nh6",
        "c5", "Ng8", "c6", "Nh6", "c7", "Bd7", "c8=Q", "Be6",
        "Qc3", "Bd7", "Qa3", "Bc8", "Nf3", "Ng8", "Nd4", "Nh6",
        "Ne6", "Ng8", "Nc5", "dxc5", "e3", "Nh6", "g3", "Ng8",
        "Bh3", "Nh6", "Bf5", "Ng8", "Ke2", "Nh6", "Re1", "Ng8",
        "Kf1", "Nh6", "Kg1", "Ng8", "b4", "Nh6", "Bb2", "Ng8",
        "Be5", "fxe5", "Qe2", "Nh6", "Rec1", "Ng8", "Rc3", "Nh6",
        "Rd3", "Ng8", "Rd4", "exd4", "Qd1", "Nh6", "Qb2", "c4",
        "a4", "c3", "Ra3", "c2", "Rc3", "dxc3", "Bd3", "b5",
        "Bc4", "bxc4", "d4", "Nf5", "b5", "Nd6", "a5", "Bd7",
        "Qa3", "Bc6", "bxc6", "Qd7", "Qb2", "Qe6", "Qa3", "Qd5",
        "Qb2", "Qb5", "Qa3", "Qb6", "axb6", "Ne4", "Qb2", "Nc5",
        "dxc5", "Na6", "Qa3", "Nb8", "Qa5", "Na6", "Qa4", "Nc7",
        "bxc7",
    ]
    c2_game = replay_and_verify(
        "caveat2_6pawn_cfile_sanity",
        c2_6pawn_moves,
        "r3kb1r/ppP1p1pp/2P5/2P5/Q1p5/2p1P1P1/2p2P1P/3Q2K1 b kq -",
    )

    results = {
        "caveat1": c1,
        "caveat2_exhaustive": c2_exhaustive,
        "caveat2_6pawn_game": c2_game,
        "caveat3": c3,
    }

    out_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(out_dir, "verification_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # Human-readable summary
    print("=== CAVEAT 1 (proofgamefilter.cpp:279, useNonForcedIrreversible=true) ===")
    print(f"  Game: {c1['plies']} plies -> {c1['final_fen']} ({c1['piece_count']} pcs)")
    print(f"  PGN:  {c1['moves_pgn']}")
    print(f"  texelutil on pre-final (1 ply earlier): {c1['texel_pre_final']['stdout'][:120]}...")
    print(f"  texelutil on final goalPos:             {c1['texel_final']['stdout']}")
    assert " illegal:" in c1["texel_final"]["stdout"]
    assert " unknown:" in c1["texel_pre_final"]["stdout"]

    print("\n=== CAVEAT 2 (proofkernel.cpp:376-389, 737) ===")
    print(f"  Exhaustive triples checked (maxPawns=7, 4 masks): {c2_exhaustive['total_triples_checked']}")
    print(f"  uniqueBest==False: {c2_exhaustive['unique_best_false_count']}")
    print(f"  isComplete && uniqueBest==False: {c2_exhaustive['complete_and_unique_best_false']}")
    print(f"  isComplete && nProm<0:           {c2_exhaustive['complete_and_negative_nProm']}")
    print(f"  6-pawn c-file game verified: {c2_game['plies']} plies -> {c2_game['final_fen']}")

    print("\n=== CAVEAT 3 (proofgame.cpp:149,180, includeAllEpSquares=false) ===")
    print(f"  Game: {c3['plies']} plies -> {c3['final_fen']} ({c3['piece_count']} pcs)")
    print(f"  PGN:  {c3['moves_pgn']}")
    print(f"  Pre-final FEN: {c3['pre_final_fen']} (has_legal_ep={c3['pre_final_has_legal_ep']}, ep={c3['pre_final_ep_moves_san']})")
    print(f"  texelutil on pre-final (ep=d6): {c3['texel_pre_final']['stdout'][:120]}...")
    print(f"  texelutil on final goalPos:     {c3['texel_final']['stdout']}")
    assert " illegal:" in c3["texel_final"]["stdout"]
    assert " unknown:" in c3["texel_pre_final"]["stdout"]
    assert c3["pre_final_has_legal_ep"] is True

    print("\nALL SOUNDNESS AUDIT VERIFICATIONS PASSED!")


if __name__ == "__main__":
    main()
