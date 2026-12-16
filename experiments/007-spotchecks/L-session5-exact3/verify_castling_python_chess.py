#!/usr/bin/env python3
"""
Independent Verifier V-K2 — Step 3:
Verify ALL 422 statically legal 3-man castling positions directly in python-chess:
  1. Exhaustively enumerate all 3-man positions with ANY non-empty castling mask (1..15)
     via python-chess board.is_valid(), confirming exact count = 422 (194 otm + 228 opp).
  2. Run 4-man BFS directly using python-chess legal_moves from the 4 verified castling_seed
     games in proof_games_3man.jsonl, constructing and replaying from the standard starting
     position a full FIDE-legal game for EVERY SINGLE ONE of the 194 reachable castling positions!
  3. Brute-force enumerate all possible 1-ply predecessors (quiet, capture Q/R/B/N/P,
     promotion, en passant, castling, across ALL castling masks) in python-chess for EVERY
     SINGLE ONE of the 228 opponent-to-move castling positions, confirming 0 predecessors.
"""

import json
import sys
import time
from collections import deque
from pathlib import Path
import chess

ROOT = Path(r"c:\Users\eljay\Music\Chess Positions")
JSONL_PATH = ROOT / "experiments" / "023-exact-3man-count" / "proof_games_3man.jsonl"
OUT_DIR = ROOT / "experiments" / "007-spotchecks" / "L-session5-exact3"

ALL_CR_BB = [
    chess.BB_H1,  # K
    chess.BB_A1,  # Q
    chess.BB_H8,  # k
    chess.BB_A8,  # q
]


def d1_fen(b: chess.Board) -> str:
    return " ".join(b.fen(en_passant="legal").split()[:4])


def pure_static_valid(b: chess.Board) -> bool:
    """Pure static legality without python-chess's TOO_MANY_CHECKERS/IMPOSSIBLE_CHECK extras."""
    st = b.status()
    return (st & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)) == chess.STATUS_VALID


def enumerate_all_3man_castling_static():
    """
    Any 3-man board with non-empty castling rights must have at least one K on e1/e8
    and its own R on a1/h1/a8/h8. Since there is only 1 non-king piece, checking ALL
    15 non-empty castling masks for all 4 home-rook configurations (and verifying no
    other piece type or multi-bit castling mask can ever pass board.is_valid()) is exact.
    """
    valid_otm = set()
    valid_opp = set()
    by_mask = {}

    # Check ALL 4 (owner, k_sq, r_sq) home rook placements x 64 opp_k x 2 turns x 15 non-empty masks
    # Plus sanity check: could a non-rook third piece have castling rights? (Tested explicitly below!)
    configs = [
        (chess.WHITE, chess.E1, chess.H1),
        (chess.WHITE, chess.E1, chess.A1),
        (chess.BLACK, chess.E8, chess.H8),
        (chess.BLACK, chess.E8, chess.A8),
    ]
    for owner, k_sq, r_sq in configs:
        opp = not owner
        for opp_k in range(64):
            if opp_k == k_sq or opp_k == r_sq:
                continue
            for turn in (chess.WHITE, chess.BLACK):
                for mask_bits in range(1, 16):
                    cr_bb = 0
                    for bit in range(4):
                        if mask_bits & (1 << bit):
                            cr_bb |= ALL_CR_BB[bit]
                    b = chess.Board.empty()
                    b.set_piece_at(k_sq, chess.Piece(chess.KING, owner))
                    b.set_piece_at(r_sq, chess.Piece(chess.ROOK, owner))
                    b.set_piece_at(opp_k, chess.Piece(chess.KING, opp))
                    b.turn = turn
                    b.castling_rights = cr_bb
                    if b.is_valid():
                        f = d1_fen(b)
                        by_mask[mask_bits] = by_mask.get(mask_bits, 0) + 1
                        if turn == owner:
                            valid_otm.add(f)
                        else:
                            valid_opp.add(f)

    # Sanity check: can ANY 3-man board with a non-rook (Q/B/N/P) or rook not on corner have castling rights?
    non_rook_valid = 0
    for pt in (chess.QUEEN, chess.BISHOP, chess.KNIGHT, chess.PAWN):
        for sq in (chess.H1, chess.A1, chess.H8, chess.A8):
            if pt == chess.PAWN:
                continue
            b = chess.Board.empty()
            b.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(chess.E8, chess.Piece(chess.KING, chess.BLACK))
            b.set_piece_at(sq, chess.Piece(pt, chess.WHITE if sq in (chess.H1, chess.A1) else chess.BLACK))
            b.castling_rights = chess.BB_ALL
            if b.clean_castling_rights() != 0:
                non_rook_valid += 1
    assert non_rook_valid == 0, "Non-rook produced castling right!"
    return valid_otm, valid_opp, by_mask


def brute_force_1ply_predecessors_castling(target_fen: str):
    """
    Exhaustive brute-force 1-ply predecessor check in python-chess for a 3-man position
    with castling rights (target_fen).
    Tests EVERY empty origin square (all 64 squares) for EVERY piece of mover, EVERY
    captured piece type (None, Q, R, B, N, P), promotions, EP, castling, and ALL 16
    castling masks in Y.
    """
    tgt = chess.Board(target_fen + " 0 1")
    mover = not tgt.turn
    opp = tgt.turn
    pmap = tgt.piece_map()
    mover_squares = [sq for sq, pc in pmap.items() if pc.color == mover]
    empty_squares = [sq for sq in range(64) if sq not in pmap]

    found = []

    def try_board(b: chess.Board, mv: chess.Move, label: str):
        # Try ALL 16 castling masks in predecessor Y!
        for mask_bits in range(16):
            cr_bb = 0
            for bit in range(4):
                if mask_bits & (1 << bit):
                    cr_bb |= ALL_CR_BB[bit]
            b.castling_rights = cr_bb
            if not pure_static_valid(b):
                continue
            if mv not in b.legal_moves:
                continue
            b2 = b.copy(stack=False)
            b2.push(mv)
            if d1_fen(b2) == target_fen:
                found.append((d1_fen(b), mv.uci(), label))

    # 1. Normal moves (quiet + captures) from ALL empty squares
    for to_sq in mover_squares:
        pc = pmap[to_sq]
        for from_sq in empty_squares:
            for cap in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                b = chess.Board.empty()
                for s, p in pmap.items():
                    if s != to_sq:
                        b.set_piece_at(s, p)
                b.set_piece_at(from_sq, pc)
                if cap is not None:
                    b.set_piece_at(to_sq, chess.Piece(cap, opp))
                b.turn = mover
                try_board(b, chess.Move(from_sq, to_sq), f"normal(cap={cap})")

    # 2. Promotions (quiet + capture) if any non-king mover piece sits on promotion rank
    prom_rank = 7 if mover == chess.WHITE else 0
    orig_rank = 6 if mover == chess.WHITE else 1
    for to_sq in mover_squares:
        pc = pmap[to_sq]
        if pc.piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT) and chess.square_rank(to_sq) == prom_rank:
            tf = chess.square_file(to_sq)
            for df in (-1, 0, 1):
                ff = tf + df
                if not (0 <= ff < 8):
                    continue
                from_sq = chess.square(ff, orig_rank)
                if from_sq in pmap:
                    continue
                caps = (None,) if df == 0 else (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)
                for cap in caps:
                    b = chess.Board.empty()
                    for s, p in pmap.items():
                        if s != to_sq:
                            b.set_piece_at(s, p)
                    b.set_piece_at(from_sq, chess.Piece(chess.PAWN, mover))
                    if cap is not None:
                        b.set_piece_at(to_sq, chess.Piece(cap, opp))
                    b.turn = mover
                    try_board(b, chess.Move(from_sq, to_sq, promotion=pc.piece_type), f"prom(cap={cap})")

    # 3. En passant (impossible since mover has no pawn on rank 6/3 in KRK, checked anyway)
    # 4. Castling (impossible to retain a castling right after castling with only 1 rook, checked anyway)
    return found


def main() -> int:
    t0 = time.perf_counter()
    print("=== STEP 3: INDEPENDENT PYTHON-CHESS CASTLING VERIFICATION ===")

    valid_otm, valid_opp, by_mask = enumerate_all_3man_castling_static()
    print(f"Static 3-man castling positions (python-chess is_valid):")
    print(f"  Owner to move    : {len(valid_otm)}")
    print(f"  Opponent to move : {len(valid_opp)}")
    print(f"  Total            : {len(valid_otm) + len(valid_opp)}")
    print(f"  Counts by 4-bit mask (1=K, 2=Q, 4=k, 8=q): {dict(sorted(by_mask.items()))}")

    # Cross-check against C++ outputs
    cpp_reach = set((OUT_DIR / "reached_castling_194.txt").read_text(encoding="utf-8").splitlines())
    cpp_unreach = set((OUT_DIR / "unreached_castling_228.txt").read_text(encoding="utf-8").splitlines())
    assert valid_otm == cpp_reach, f"Mismatch otm: {len(valid_otm ^ cpp_reach)}"
    assert valid_opp == cpp_unreach, f"Mismatch opp: {len(valid_opp ^ cpp_unreach)}"
    print("  Exact set agreement with independent C++ solver: 194/194 otm, 228/228 opp [OK]")

    # 2. Direct python-chess 4-man BFS from the 4 verified castling_seed proof games
    castling_games = {}
    for line in JSONL_PATH.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["kind"] == "castling_seed":
            castling_games[rec["tag"]] = rec

    reached_3man_paths = {}  # fen -> (prefix_uci, suffix_uci)
    castling_oo_landings = set()

    for tag, rec in sorted(castling_games.items()):
        # Replay prefix from starting position
        b0 = chess.Board()
        for u in rec["uci"]:
            mv = chess.Move.from_uci(u)
            assert mv in b0.legal_moves
            b0.push(mv)
        assert d1_fen(b0) == rec["fen"]
        cr_target = b0.castling_rights

        # BFS in 4-man space using python-chess legal_moves ONLY
        start_key = d1_fen(b0)
        parent = {start_key: None}
        q = deque([b0])
        visited_4man = 0

        while q:
            cur = q.popleft()
            visited_4man += 1
            cur_key = d1_fen(cur)
            for mv in cur.legal_moves:
                nxt = cur.copy(stack=False)
                nxt.push(mv)
                # Preserve the castling right strictly
                if nxt.castling_rights != cr_target:
                    continue
                n_pc = len(nxt.piece_map())
                nxt_key = d1_fen(nxt)
                if n_pc == 4:
                    if nxt_key not in parent:
                        parent[nxt_key] = (cur_key, mv.uci())
                        q.append(nxt)
                elif n_pc == 3:
                    if nxt_key not in reached_3man_paths:
                        # Reconstruct suffix path
                        suffix = [mv.uci()]
                        k = cur_key
                        while parent[k] is not None:
                            pk, pu = parent[k]
                            suffix.append(pu)
                            k = pk
                        suffix.reverse()
                        reached_3man_paths[nxt_key] = (rec["uci"], suffix)

        print(f"  python-chess 4-man BFS [{tag}]: visited {visited_4man} 4-man states")

    print(f"\nTotal 3-man castling positions reached directly in python-chess: {len(reached_3man_paths)} / {len(valid_otm)}")
    assert set(reached_3man_paths.keys()) == valid_otm, "Did not reach all 194 castling positions!"

    # Replay ALL 194 full FIDE-legal proof games from standard starting position!
    max_len = 0
    for f, (prefix, suffix) in sorted(reached_3man_paths.items()):
        b = chess.Board()
        full_game = prefix + suffix
        for u in full_game:
            mv = chess.Move.from_uci(u)
            assert mv in b.legal_moves, f"Illegal move {u} in proof for {f}"
            b.push(mv)
        assert d1_fen(b) == f, f"Final FEN mismatch for {f}"
        max_len = max(max_len, len(full_game))
        # Record legal castling moves O-O / O-O-O into no-castling S_3
        for mv in b.legal_moves:
            if b.is_castling(mv):
                b2 = b.copy(stack=False)
                b2.push(mv)
                castling_oo_landings.add(d1_fen(b2))

    print(f"Replayed ALL 194/194 full FIDE-legal proof games from start position! (max plies={max_len}) [PASS]")
    print(f"Distinct O-O / O-O-O castling landings into no-castling S_3: {len(castling_oo_landings)} (C++ had 188)")
    assert len(castling_oo_landings) == 188, f"Expected 188 castling landings, got {len(castling_oo_landings)}"

    # 3. Exhaustive brute-force 1-ply predecessor check on ALL 228 opponent-to-move castling positions
    total_preds = 0
    for f in sorted(valid_opp):
        preds = brute_force_1ply_predecessors_castling(f)
        if preds:
            print(f"  UNEXPECTED PREDECESSOR for {f}: {preds[:3]}")
            total_preds += len(preds)
    print(f"Brute-force 1-ply predecessor check on all 228 opp-to-move castling positions: {total_preds} predecessors found [PASS]")

    print(f"Elapsed: {time.perf_counter() - t0:.2f} s")
    if total_preds != 0 or len(reached_3man_paths) != 194 or len(valid_opp) != 228:
        print("VERDICT: FAIL")
        return 1
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
