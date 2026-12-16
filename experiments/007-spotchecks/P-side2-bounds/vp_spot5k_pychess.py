"""V-P Cross-Check: Verify all 5,000 strided rows of mc_spot5k.tsv against
independent python-chess 1.11.2 (for adjK, localNTM, k_far) and H-session3/mult.py
(for m_tromp_head, m_tromp_cpr, m_bc_cpr).
"""
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

import os, sys, csv
import chess

sys.path.insert(0, os.path.abspath("experiments/007-spotchecks/H-session3"))
from mult import multiplicity

ORTH = [(-1, 0), (1, 0), (0, -1), (0, 1)]
DIAG = [(-1, -1), (-1, 1), (1, -1), (1, 1)]

def check_row(fen4):
    board = chess.Board(fen4 + " 0 1")
    wk = board.king(chess.WHITE)
    bk = board.king(chess.BLACK)
    adjK = (chess.square_distance(wk, bk) == 1)

    att_color = board.turn
    ntm_k = bk if att_color == chess.WHITE else wk
    attackers = board.attackers(att_color, ntm_k)

    localNTM = False
    for sq in attackers:
        pt = board.piece_type_at(sq)
        if pt == chess.KING:
            continue  # adjK is tracked separately
        if pt in (chess.PAWN, chess.KNIGHT):
            localNTM = True
        elif chess.square_distance(sq, ntm_k) == 1:
            localNTM = True

    # Count distant attacking rays (d >= 2)
    kf, kr = chess.square_file(ntm_k), chess.square_rank(ntm_k)
    k_far = 0
    for sq in attackers:
        pt = board.piece_type_at(sq)
        if pt in (chess.QUEEN, chess.ROOK, chess.BISHOP) and chess.square_distance(sq, ntm_k) >= 2:
            k_far += 1
    return adjK, localNTM, k_far

n = 0
mismatches = 0
with open("D:/tools/tmp/vp_bounds/mc_spot5k.tsv", "r", encoding="utf-8") as f:
    for row in csv.DictReader(f, delimiter="\t"):
        n += 1
        fen4 = row["fen4"]
        adjK, localNTM, k_far = check_row(fen4)
        m_th = multiplicity(fen4, "tromp", "head")
        m_tc = multiplicity(fen4, "tromp", "cpr")
        m_bc = multiplicity(fen4, "colour", "cpr")
        if (m_th != int(row["m_tromp_head"]) or m_tc != int(row["m_tromp_cpr"]) or
            m_bc != int(row["m_bc_cpr"]) or int(adjK) != int(row["adjK"]) or
            int(localNTM) != int(row["localNTM"]) or k_far != int(row["k_far"])):
            mismatches += 1
            print("MISMATCH:", row, (m_th, m_tc, m_bc, int(adjK), int(localNTM), k_far))

print(f"V-P python-chess + mult.py spot-check: {n} rows checked, {mismatches} mismatches!")
assert mismatches == 0
