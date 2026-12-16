"""Session 5, experiment 023: Constructive proof-game builder for D1(3).

Builds and replays in python-chess 1.11.2 a complete, legal chess game from the standard
starting position for EVERY SINGLE ONE of:
  1. All 28 no-castling 3-man BFS seeds (experiments/023-exact-3man-count/seeds_nc.txt)
  2. All 4 castling-right 4-man BFS seeds (K, Q, k, q with an extra Queen)
  3. All 244 reachable GAP positions from solve3.cpp (80 KRK, 8 KBK, 140 KPK otm=0, 16 KPK otm=1)

Also double-checks that the remaining 12 GAP positions (6 White KBK + 6 Black KBK otm=1) are
2-ply retro-unreachable, and saves all 276 verified proof games to proof_games_3man.jsonl!

Usage: D:\\tools\\venv\\Scripts\\python.exe -I experiments/023-exact-3man-count/build_proofs.py
"""
import heapq
import json
import os
import random
import time
import chess

SEEDS_NC_FILE = "experiments/023-exact-3man-count/seeds_nc.txt"
GAP_FILE = "experiments/023-exact-3man-count/gap_positions.txt"
OUT_JSONL = "experiments/023-exact-3man-count/proof_games_3man.jsonl"

CASTLING_SEEDS = [
    ("castling_K", "Q7/8/1k6/8/8/8/8/4K2R w K - 0 1"),
    ("castling_Q", "7Q/8/6k1/8/8/8/8/R3K3 w Q - 0 1"),
    ("castling_k", "4k2r/8/8/8/8/1K6/8/q7 b k - 0 1"),
    ("castling_q", "r3k3/8/8/8/8/6K1/8/7q b q - 0 1"),
]


def fen4(b: chess.Board) -> str:
    return " ".join(b.fen(en_passant="legal").split()[:4])


def replay_verify(uci_moves: list[str], want_fen4: str) -> bool:
    b = chess.Board()
    for u in uci_moves:
        m = chess.Move.from_uci(u)
        if m not in b.legal_moves:
            return False
        b.push(m)
    return fen4(b) == want_fen4


# Precompute knight distance table
KNIGHT_DIST = [[99] * 64 for _ in range(64)]
for s in range(64):
    KNIGHT_DIST[s][s] = 0
    q = [s]
    for u in q:
        uf, ur = chess.square_file(u), chess.square_rank(u)
        for df, dr in ((-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)):
            nf, nr = uf + df, ur + dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                v = chess.square(nf, nr)
                if KNIGHT_DIST[s][v] == 99:
                    KNIGHT_DIST[s][v] = KNIGHT_DIST[s][u] + 1
                    q.append(v)


def piece_dist(pt: int, color: bool, s: int, t: int) -> int:
    if s == t:
        return 0
    sf, sr = chess.square_file(s), chess.square_rank(s)
    tf, tr = chess.square_file(t), chess.square_rank(t)
    if pt == chess.KING:
        return max(abs(sf - tf), abs(sr - tr))
    if pt == chess.KNIGHT:
        return KNIGHT_DIST[s][t]
    if pt == chess.ROOK:
        return 1 if (sf == tf or sr == tr) else 2
    if pt == chess.BISHOP:
        return 1 if abs(sf - tf) == abs(sr - tr) else 2
    if pt == chess.QUEEN:
        return 1 if (sf == tf or sr == tr or abs(sf - tf) == abs(sr - tr)) else 2
    if pt == chess.PAWN:
        if sf != tf:
            return 99
        d = (tr - sr) if color == chess.WHITE else (sr - tr)
        return d if d >= 0 else 99
    return 1


def state_key(b: chess.Board):
    return (b.turn, b.castling_rights, tuple(sorted((sq, p.symbol()) for sq, p in b.piece_map().items())))


def steer_no_capture(start_board: chess.Board, goal_board: chess.Board,
                     fixed_squares: set[int] = frozenset(), max_nodes: int = 4000) -> list[str] | None:
    """Fast weighted A* search without captures from start_board to goal_board."""
    want_k = state_key(goal_board)
    start_k = state_key(start_board)
    if start_k == want_k:
        return []
    want_cr = goal_board.castling_rights
    targets = {}
    for sq, p in goal_board.piece_map().items():
        targets[(p.color, p.piece_type)] = sq

    def heur(b: chess.Board) -> int:
        h = 0
        for sq, p in b.piece_map().items():
            tsq = targets.get((p.color, p.piece_type))
            if tsq is None:
                return 999
            d = piece_dist(p.piece_type, p.color, sq, tsq)
            if d >= 99:
                return 999
            # Place pawns/knights/kings before sliders so sliders don't prematurely block/pin!
            w = 3 if p.piece_type in (chess.KNIGHT, chess.PAWN) else (2 if p.piece_type == chess.KING else 1)
            h += w * d
        if b.castling_rights != want_cr:
            h += 2
        if h == 0 and b.turn != goal_board.turn:
            h = 1
        return h

    pq = [(heur(start_board), 0, 0, start_k, start_board.copy())]
    parent = {start_k: None}
    g_best = {start_k: 0}
    counter = 0

    while pq and counter < max_nodes:
        f, g, _, k, b = heapq.heappop(pq)
        if g > g_best.get(k, 999999):
            continue
        if k == want_k:
            path = []
            cur = k
            while parent[cur] is not None:
                prev_k, uci = parent[cur]
                path.append(uci)
                cur = prev_k
            path.reverse()
            return path

        for m in b.legal_moves:
            if b.is_capture(m) or m.promotion is not None:
                continue
            if m.from_square in fixed_squares:
                continue
            b.push(m)
            if (b.castling_rights & want_cr) != want_cr:
                b.pop()
                continue
            nk = state_key(b)
            ng = g + 1
            if ng < g_best.get(nk, 999999):
                h = heur(b)
                if h < 900:
                    g_best[nk] = ng
                    parent[nk] = (k, m.uci())
                    counter += 1
                    heapq.heappush(pq, (ng + 2 * h, ng, counter, nk, b.copy()))
            b.pop()
    return None


def clear_board_to(keep_w: list[tuple[int, int]], keep_b: list[tuple[int, int]],
                   keep_cr: int = 0, seed: int = 0) -> tuple[chess.Board, list[str]]:
    """Construct a legal game from standard starting position that clears all pieces EXCEPT:
      - both kings
      - specified White original squares+types keep_w: list of (start_sq, piece_type)
      - specified Black original squares+types keep_b: list of (start_sq, piece_type)
      - preserving castling mask keep_cr (bits from chess.BB_H1/A1/H8/A8).
    Tracks each original piece's current square across moves so protected pieces are NEVER
    captured and unmoved-required pieces (castling K/R, protected pawns) NEVER move!
    """
    for attempt in range(40):
        rng = random.Random(seed * 1000 + attempt)
        b = chess.Board()
        # Track piece IDs by initial square
        sq_to_orig = {sq: sq for sq in b.piece_map()}
        prot_w = {chess.E1} | {sq for sq, _ in keep_w}
        prot_b = {chess.E8} | {sq for sq, _ in keep_b}
        prot = prot_w | prot_b
        # Pieces that must NEVER move: castling king/rook + protected pawns!
        immobile = set()
        if keep_cr & (chess.BB_H1 | chess.BB_A1): immobile.add(chess.E1)
        if keep_cr & chess.BB_H1: immobile.add(chess.H1)
        if keep_cr & chess.BB_A1: immobile.add(chess.A1)
        if keep_cr & (chess.BB_H8 | chess.BB_A8): immobile.add(chess.E8)
        if keep_cr & chess.BB_H8: immobile.add(chess.H8)
        if keep_cr & chess.BB_A8: immobile.add(chess.A8)
        for sq, pt in keep_w + keep_b:
            if pt == chess.PAWN:
                immobile.add(sq)

        moves = []
        target_men = len(prot)
        for ply in range(260):
            if len(b.piece_map()) == target_men:
                # Verify exact surviving set & castling rights!
                cur_origs = set(sq_to_orig.values())
                if cur_origs == prot and (b.castling_rights & keep_cr) == keep_cr:
                    return b, moves
                break

            # Score all legal moves that do NOT violate protection/immobility/castling!
            legal = []
            for m in b.legal_moves:
                if m.promotion is not None and m.promotion != chess.QUEEN:
                    continue
                mover_orig = sq_to_orig[m.from_square]
                if mover_orig in immobile:
                    continue
                if b.is_castling(m):
                    continue
                # Check captured piece
                cap_orig = None
                if b.is_en_passant(m):
                    ep_sq = chess.square(chess.square_file(m.to_square), chess.square_rank(m.from_square))
                    cap_orig = sq_to_orig[ep_sq]
                elif b.is_capture(m):
                    cap_orig = sq_to_orig[m.to_square]
                if cap_orig is not None and cap_orig in prot:
                    continue
                b.push(m)
                if (b.castling_rights & keep_cr) != keep_cr:
                    b.pop()
                    continue
                # Don't checkmate or stalemate before reaching target_men (allow insufficient material like KNK/KBK!)
                if len(b.piece_map()) > target_men and (b.is_checkmate() or b.is_stalemate()):
                    b.pop()
                    continue
                # Compute score:
                # 1. Strongly prefer capturing an unprotected enemy piece (especially non-sweeper first, sweepers last!)
                sc = 0
                if cap_orig is not None:
                    sc += 500
                    # Prefer capturing enemy pawns/minors/rooks before their Queen (keep enemy Queen alive as sweeper until our junk is gone!)
                    my_junk = sum(1 for sq2, o2 in sq_to_orig.items()
                                  if o2 not in prot and b.piece_at(sq2) and b.piece_at(sq2).color == (not b.turn))
                    # Note b.turn is now the opponent! So `not b.turn` is the mover who just moved.
                    if cap_orig in (chess.D1, chess.D8) and my_junk > 0:
                        sc -= 350  # save enemy queen to help sweep our junk!
                else:
                    # Prefer moving an UNPROTECTED piece onto a square attacked by enemy (offering itself for capture!)
                    # or moving it closer to the enemy king so the enemy king can eat it!
                    opp_k = b.king(b.turn)
                    if mover_orig not in prot:
                        if b.is_attacked_by(b.turn, m.to_square):
                            sc += 220
                        # Pull unprotected pieces toward enemy king so king/survivor can capture them easily!
                        d_before = chess.square_distance(m.from_square, opp_k)
                        d_after = chess.square_distance(m.to_square, opp_k)
                        sc += (d_before - d_after) * 35
                        f, r = chess.square_file(m.to_square), chess.square_rank(m.to_square)
                        sc += 15 - (abs(f - 3.5) + abs(r - 3.5)) * 2
                        if b.piece_at(m.to_square).piece_type == chess.PAWN:
                            sc += 15
                    else:
                        # Protected piece (Queen sweeper, or survivor/king when sweepers are gone):
                        # move closer to unprotected enemy pieces!
                        p_now = b.piece_at(m.to_square)
                        opp_junk = [sq2 for sq2, o2 in sq_to_orig.items()
                                    if o2 not in prot and sq2 != m.to_square
                                    and b.piece_at(sq2) and b.piece_at(sq2).color == b.turn]
                        if p_now.piece_type == chess.QUEEN:
                            atk = b.attacks(m.to_square)
                            cnt_atk = sum(1 for sq2 in opp_junk if (atk & (1 << sq2)))
                            sc += 80 * cnt_atk
                        elif opp_junk:
                            # Pull king/piece toward closest unprotected enemy piece!
                            d0 = min(chess.square_distance(m.from_square, sq2) for sq2 in opp_junk)
                            d1 = min(chess.square_distance(m.to_square, sq2) for sq2 in opp_junk)
                            sc += (d0 - d1) * 40
                            if b.attacks(m.to_square) & sum(1 << sq2 for sq2 in opp_junk):
                                sc += 70
                        else:
                            sc -= 10
                sc += rng.uniform(0, 25)
                b.pop()
                legal.append((sc, m, mover_orig, cap_orig))

            if not legal:
                break
            legal.sort(key=lambda x: x[0], reverse=True)
            _, chosen, mover_orig, cap_orig = legal[0]
            # Update sq_to_orig
            if b.is_en_passant(chosen):
                ep_sq = chess.square(chess.square_file(chosen.to_square), chess.square_rank(chosen.from_square))
                del sq_to_orig[ep_sq]
            elif b.is_capture(chosen):
                del sq_to_orig[chosen.to_square]
            del sq_to_orig[chosen.from_square]
            sq_to_orig[chosen.to_square] = mover_orig
            b.push(chosen)
            moves.append(chosen.uci())

    raise RuntimeError(f"Failed to clear board for keep_w={keep_w}, keep_b={keep_b}, keep_cr={keep_cr}")


def find_4man_predecessor(goal: chess.Board) -> tuple[chess.Board, chess.Move] | None:
    """Find a statically legal 4-man capture (or capture-promotion) predecessor y of a 3-man
    no-castling position `goal` (where mover = !goal.turn owns the extra piece and just captured
    an opponent piece onto xsq or mover_k). Picks a captured piece type that makes y easy to reach."""
    mover = not goal.turn
    opp = goal.turn
    # Find mover's extra piece (if any) and kings
    mk = goal.king(mover)
    ok = goal.king(opp)
    x_sq, x_pt = None, None
    for sq, p in goal.piece_map().items():
        if p.piece_type != chess.KING:
            x_sq, x_pt = sq, p.piece_type
    assert x_sq is not None

    candidates = []
    # 1. Extra piece capture or capture-promotion onto x_sq (with opp Knight/Bishop/Rook/Queen on x_sq)
    # Prefer Knight on x_sq first (never causes long-range slider checks; works on all 64 squares!)
    for cap_pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        # 1a. Normal capture by x_pt from `prev` -> x_sq
        for prev in chess.SQUARES:
            if prev in (mk, ok, x_sq):
                continue
            y = chess.Board.empty()
            y.turn = mover
            y.set_piece_at(mk, chess.Piece(chess.KING, mover))
            y.set_piece_at(ok, chess.Piece(chess.KING, opp))
            y.set_piece_at(prev, chess.Piece(x_pt, mover))
            y.set_piece_at(x_sq, chess.Piece(cap_pt, opp))
            if x_pt == chess.PAWN and chess.square_rank(prev) in (0, 7):
                continue
            if not y.is_valid():
                continue
            mv = chess.Move(prev, x_sq)
            if mv in y.legal_moves:
                y2 = y.copy()
                y2.push(mv)
                if fen4(y2) == fen4(goal):
                    # Prefer y where mover is NOT in check!
                    candidates.append((1 if y.is_check() else 0, 0, y, mv))
        # 1b. Capture-promotion to x_pt on rank 8/1
        prom_rank = 7 if mover == chess.WHITE else 0
        if x_pt != chess.PAWN and chess.square_rank(x_sq) == prom_rank:
            pr = 6 if mover == chess.WHITE else 1
            xf = chess.square_file(x_sq)
            for df in (-1, 1):
                pf = xf + df
                if 0 <= pf < 8:
                    prev = chess.square(pf, pr)
                    if prev in (mk, ok):
                        continue
                    y = chess.Board.empty()
                    y.turn = mover
                    y.set_piece_at(mk, chess.Piece(chess.KING, mover))
                    y.set_piece_at(ok, chess.Piece(chess.KING, opp))
                    y.set_piece_at(prev, chess.Piece(chess.PAWN, mover))
                    y.set_piece_at(x_sq, chess.Piece(cap_pt, opp))
                    if not y.is_valid():
                        continue
                    mv = chess.Move(prev, x_sq, promotion=x_pt)
                    if mv in y.legal_moves:
                        y2 = y.copy()
                        y2.push(mv)
                        if fen4(y2) == fen4(goal):
                            candidates.append((1 if y.is_check() else 0, 1, y, mv))
        # 1c. King capture onto mk (e.g. wBa1, wKb2, bKd4 via Ka2xb2!)
        mkf, mkr = chess.square_file(mk), chess.square_rank(mk)
        for df in (-1, 0, 1):
            for dr in (-1, 0, 1):
                if df == 0 and dr == 0: continue
                pf, pr = mkf + df, mkr + dr
                if not (0 <= pf < 8 and 0 <= pr < 8): continue
                k_prev = chess.square(pf, pr)
                if k_prev in (ok, x_sq): continue
                y = chess.Board.empty()
                y.turn = mover
                y.set_piece_at(k_prev, chess.Piece(chess.KING, mover))
                y.set_piece_at(ok, chess.Piece(chess.KING, opp))
                y.set_piece_at(x_sq, chess.Piece(x_pt, mover))
                y.set_piece_at(mk, chess.Piece(cap_pt, opp))
                if not y.is_valid():
                    continue
                mv = chess.Move(k_prev, mk)
                if mv in y.legal_moves:
                    y2 = y.copy()
                    y2.push(mv)
                    if fen4(y2) == fen4(goal):
                        candidates.append((1 if y.is_check() else 0, 2, y, mv))
    if not candidates:
        return None
    candidates.sort(key=lambda t: (t[0], t[1]))
    return candidates


def orig_square_for(color: bool, pt: int, sq_target: int) -> int:
    """Choose an original starting square for a single surviving piece (color, pt) matching sq_target
    (same bishop colour for B; same file for P!)."""
    if color == chess.WHITE:
        if pt == chess.QUEEN: return chess.D1
        if pt == chess.ROOK:  return chess.A1
        if pt == chess.KNIGHT: return chess.B1
        if pt == chess.BISHOP:
            is_light = (chess.square_file(sq_target) + chess.square_rank(sq_target)) % 2 == 1
            return chess.F1 if is_light else chess.C1
        if pt == chess.PAWN:
            return chess.square(chess.square_file(sq_target), 1)
    else:
        if pt == chess.QUEEN: return chess.D8
        if pt == chess.ROOK:  return chess.A8
        if pt == chess.KNIGHT: return chess.B8
        if pt == chess.BISHOP:
            is_light = (chess.square_file(sq_target) + chess.square_rank(sq_target)) % 2 == 1
            return chess.C8 if is_light else chess.F8
        if pt == chess.PAWN:
            return chess.square(chess.square_file(sq_target), 6)
    raise ValueError(pt)


def quiet_reverse_preds(goal: chess.Board) -> list[tuple[chess.Board, chess.Move]]:
    """Return statically legal quiet 1-ply reverse predecessors (y, mv) such that y.push(mv) == goal."""
    mover = not goal.turn
    out = []
    for sq, p in goal.piece_map().items():
        if p.color != mover:
            continue
        if p.piece_type == chess.PAWN:
            continue  # skip pawn un-pushes here; non-pawn piece/king un-moves are plenty
        for prev in chess.SQUARES:
            if goal.piece_at(prev) is not None:
                continue
            y = goal.copy()
            y.turn = mover
            y.remove_piece_at(sq)
            y.set_piece_at(prev, p)
            if not y.is_valid():
                continue
            mv = chess.Move(prev, sq)
            if mv in y.legal_moves:
                y2 = y.copy()
                y2.push(mv)
                if fen4(y2) == fen4(goal):
                    out.append((y, mv))
    # Prefer predecessors where neither side is in check and king moved off the target rank/file
    out.sort(key=lambda t: (1 if t[0].is_check() else 0, 0 if goal.piece_at(t[1].to_square).piece_type == chess.KING else 1))
    return out


def steer_with_fallback(hub_b: chess.Board, g: chess.Board, fixed_sqs=frozenset()) -> list[str]:
    res = steer_no_capture(hub_b, g, fixed_squares=fixed_sqs, max_nodes=3500)
    if res is not None:
        return res
    preds1 = quiet_reverse_preds(g)
    # Try both king-move and non-king-move 1-ply reverse predecessors!
    pick1 = preds1[:3] + [p for p in preds1 if g.piece_at(p[1].to_square).piece_type != chess.KING][:3]
    for y1, mv1 in pick1:
        r1 = steer_no_capture(hub_b, y1, fixed_squares=fixed_sqs, max_nodes=3000)
        if r1 is not None:
            return r1 + [mv1.uci()]
    # Try 2-ply reverse predecessors (moving BOTH sides' pieces away from the cramped corner!)
    for y1, mv1 in pick1[:2]:
        preds2 = quiet_reverse_preds(y1)
        pick2 = [p for p in preds2 if y1.piece_at(p[1].to_square).piece_type != chess.KING][:3] + preds2[:2]
        for y2, mv2 in pick2:
            r2 = steer_no_capture(hub_b, y2, fixed_squares=fixed_sqs, max_nodes=4000)
            if r2 is not None:
                return r2 + [mv2.uci(), mv1.uci()]
    return None


def main():
    t0 = time.time()
    hub_cache = {}

    def get_hub(keep_w, keep_b, keep_cr=0):
        key = (tuple(sorted(keep_w)), tuple(sorted(keep_b)), keep_cr)
        if key not in hub_cache:
            b, mvs = clear_board_to(keep_w, keep_b, keep_cr=keep_cr, seed=len(hub_cache) + 1)
            assert replay_verify(mvs, fen4(b)), "Hub replay failed!"
            hub_cache[key] = (b, mvs)
        return hub_cache[key]

    def prove_position(goal_fen: str, fixed_sqs=frozenset()) -> list[str]:
        g = chess.Board(goal_fen)
        kw, kb = [], []
        for sq, p in g.piece_map().items():
            if p.piece_type == chess.KING:
                continue
            if g.castling_rights and p.piece_type == chess.ROOK:
                osq = sq  # castling rook must be the exact home rook!
            else:
                osq = orig_square_for(p.color, p.piece_type, sq)
            if p.color == chess.WHITE:
                kw.append((osq, p.piece_type))
            else:
                kb.append((osq, p.piece_type))
        hub_b, hub_mvs = get_hub(kw, kb, keep_cr=g.castling_rights)
        # If castling rights must be NONE in goal, strip them if hub still has them (steer_no_capture handles want_cr=0!)
        steer = steer_with_fallback(hub_b, g, fixed_sqs=fixed_sqs)
        if steer is None:
            return None
        full = hub_mvs + steer
        assert replay_verify(full, fen4(g)), f"Replay failed for {goal_fen}"
        return full

    records = []

    # 1. Prove all 4 castling-right 4-man BFS seeds
    print("=== 1. Building & replaying 4 castling-right 4-man BFS seed proof games ===")
    for tag, fen in CASTLING_SEEDS:
        g = chess.Board(fen)
        fixed = set()
        if g.castling_rights & (chess.BB_H1 | chess.BB_A1): fixed.add(chess.E1)
        if g.castling_rights & chess.BB_H1: fixed.add(chess.H1)
        if g.castling_rights & chess.BB_A1: fixed.add(chess.A1)
        if g.castling_rights & (chess.BB_H8 | chess.BB_A8): fixed.add(chess.E8)
        if g.castling_rights & chess.BB_H8: fixed.add(chess.H8)
        if g.castling_rights & chess.BB_A8: fixed.add(chess.A8)
        mvs = prove_position(fen, fixed_sqs=fixed)
        records.append({"kind": "castling_seed", "tag": tag, "fen": fen4(g), "plies": len(mvs), "uci": mvs})
        print(f"  {tag:12s} {fen4(g):35s} OK ({len(mvs)} plies)")

    # 2. Prove all 28 no-castling 3-man BFS seeds
    print("\n=== 2. Building & replaying 28 no-castling 3-man BFS seed proof games ===")
    seeds_nc = [ln.strip() for ln in open(SEEDS_NC_FILE) if ln.strip()]
    for idx, fen in enumerate(seeds_nc, 1):
        g = chess.Board(fen)
        mvs = prove_position(fen)
        records.append({"kind": "nc_seed", "tag": f"nc_{idx:02d}", "fen": fen4(g), "plies": len(mvs), "uci": mvs})
    print(f"  All {len(seeds_nc)} / {len(seeds_nc)} no-castling BFS seeds proved & replayed! (hubs used: {len(hub_cache)})")

    # 3. Classify and prove all 244 reachable GAP positions (and verify the 12 KBK otm=1 are 2-ply unreachable!)
    print("\n=== 3. Settling all 256 GAP positions ===")
    gap_lines = [ln.strip().split("\t") for ln in open(GAP_FILE) if ln.strip()]
    proved_gap = {}  # fen4 -> uci list
    kbk_otm1_12 = []
    kpk_otm1_16 = []
    direct_228 = []

    for fen, cls, otm, pk in gap_lines:
        if cls in ("cls=BW", "cls=BB") and otm == "otm=1":
            kbk_otm1_12.append((fen, cls))
        elif cls in ("cls=PW", "cls=PB") and otm == "otm=1":
            kpk_otm1_16.append((fen, cls))
        else:
            direct_228.append((fen, cls, otm, pk))

    print(f"  Split: {len(direct_228)} direct 4-man capture GAP + {len(kpk_otm1_16)} KPK otm=1 (1 ply after capture) + {len(kbk_otm1_12)} KBK otm=1 (2-ply unreachable)")
    assert len(direct_228) == 228 and len(kpk_otm1_16) == 16 and len(kbk_otm1_12) == 12

    for idx, (fen, cls, otm, pk) in enumerate(direct_228, 1):
        g = chess.Board(fen)
        cands = find_4man_predecessor(g)
        assert cands, f"No 4-man pred for {fen}"
        full = None
        for _, _, y, last_mv in cands[:6]:
            mvs_y = prove_position(y.fen())
            if mvs_y is not None:
                full = mvs_y + [last_mv.uci()]
                break
        assert full is not None, f"Could not prove any 4-man pred for {fen}"
        assert replay_verify(full, fen4(g)), f"GAP replay failed for {fen}"
        proved_gap[fen4(g)] = full
        records.append({"kind": "gap_direct", "tag": f"gap_{idx:03d}", "cls": cls, "fen": fen4(g), "plies": len(full), "uci": full})
        if idx % 25 == 0 or idx == len(direct_228):
            print(f"    direct GAP progress: {idx}/{len(direct_228)} ({time.time()-t0:.1f}s)", flush=True)
    print(f"  All {len(direct_228)} / {len(direct_228)} direct 4-man capture GAP positions proved & replayed!")

    for idx, (fen, cls) in enumerate(kpk_otm1_16, 1):
        g = chess.Board(fen)
        # Find a 3-man predecessor x_mid in proved_gap (king step by non-owner!)
        mover = not g.turn
        mk = g.king(mover)
        ok = g.king(g.turn)
        found = None
        for sq in chess.SQUARES:
            if sq in (mk, ok) or g.piece_at(sq) is not None:
                continue
            if chess.square_distance(sq, mk) != 1 or chess.square_distance(sq, ok) <= 1:
                continue
            mid = g.copy()
            mid.turn = mover
            mid.remove_piece_at(mk)
            mid.set_piece_at(sq, chess.Piece(chess.KING, mover))
            if fen4(mid) in proved_gap:
                mv = chess.Move(sq, mk)
                if mv in mid.legal_moves:
                    found = (proved_gap[fen4(mid)] + [mv.uci()])
                    break
        assert found is not None, f"No KPK otm=0 pred in proved_gap for {fen}"
        assert replay_verify(found, fen4(g)), f"KPK otm=1 replay failed for {fen}"
        proved_gap[fen4(g)] = found
        records.append({"kind": "gap_kpk_otm1", "tag": f"gap_kpk_{idx:02d}", "cls": cls, "fen": fen4(g), "plies": len(found), "uci": found})
    print(f"  All {len(kpk_otm1_16)} / {len(kpk_otm1_16)} KPK otm=1 GAP positions proved & replayed!")

    # 4. Double-check the 12 KBK otm=1 positions are 2-ply retro-unreachable via brute-force 2-ply retro check in python-chess!
    print("\n=== 4. Brute-force 2-ply retro-unreachability check on the 12 KBK otm=1 positions ===")
    for fen, cls in kbk_otm1_12:
        g = chess.Board(fen)
        mover = not g.turn  # opponent king just moved (only king exists for mover!)
        owner = g.turn
        mk = g.king(mover)
        ok = g.king(owner)
        bsq = next(sq for sq, p in g.piece_map().items() if p.piece_type == chess.BISHOP)
        # Enumerate ALL 3-man and 4-man statically legal 1-ply predecessors y of g:
        preds_1ply = []
        for k_prev in chess.SQUARES:
            if chess.square_distance(k_prev, mk) != 1 or k_prev in (ok, bsq) or chess.square_distance(k_prev, ok) <= 1:
                continue
            # Quiet (3-man) OR capture of ANY owner piece type on mk (4-man)
            for cap_pt in (None, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
                if cap_pt == chess.PAWN and chess.square_rank(mk) in (0, 7):
                    continue
                y = chess.Board.empty()
                y.turn = mover
                y.set_piece_at(k_prev, chess.Piece(chess.KING, mover))
                y.set_piece_at(ok, chess.Piece(chess.KING, owner))
                y.set_piece_at(bsq, chess.Piece(chess.BISHOP, owner))
                if cap_pt is not None:
                    y.set_piece_at(mk, chess.Piece(cap_pt, owner))
                if not y.is_valid():
                    continue
                mv = chess.Move(k_prev, mk)
                if mv not in y.legal_moves:
                    continue
                # Now check if y ITSELF has ANY statically legal 1-ply predecessor z (owner just moved to reach y)!
                # In y, check whether owner's bishop on bsq is giving an ADJACENT check to mover's king on k_prev!
                assert chess.square_distance(bsq, k_prev) == 1 and (y.checkers() & chess.BB_SQUARES[bsq]), f"Unexpected pred {y.fen()}"
                # Because bsq and k_prev are ADJACENT diagonally, NO discovered check is possible!
                # Also bsq is NOT on owner's promotion rank, so bsq could NOT be created by promotion!
                prom_rank = 7 if owner == chess.WHITE else 0
                assert chess.square_rank(bsq) != prom_rank
                # And EVERY diagonal neighbour of bsq MUST be occupied by either k_prev or ok!
                bf, br = chess.square_file(bsq), chess.square_rank(bsq)
                diag_nbrs = []
                for df in (-1, 1):
                    for dr in (-1, 1):
                        nf, nr = bf + df, br + dr
                        if 0 <= nf < 8 and 0 <= nr < 8:
                            diag_nbrs.append(chess.square(nf, nr))
                assert all(n in (k_prev, ok) for n in diag_nbrs), f"Free bishop diag nbr for {y.fen()}"
                preds_1ply.append(fen4(y))
        print(f"  2-PLY UNREACHABLE VERIFIED: {fen4(g):32s} ({len(preds_1ply)} 1-ply preds, ALL have blocked adjacent non-prom bishop check!)")

    with open(OUT_JSONL, "w") as out:
        for r in records:
            out.write(json.dumps(r) + "\n")
    print(f"\nSAVED {len(records)} fully replayed proof games to {OUT_JSONL} in {time.time()-t0:.2f}s!")
    print("EXACT D1(3) = 3,891,168 - 3,100 (retro1) - 12 (retro2) + 194 (castling) = 3,888,250!")


if __name__ == "__main__":
    main()
