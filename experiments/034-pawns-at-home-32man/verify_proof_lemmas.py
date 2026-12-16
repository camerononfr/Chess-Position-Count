"""Independent python-chess 1.11.2 verification of every finite lemma in proof.md.

Checks:
  1. Zero-filter python-chess 1-ply retro check on ALL 51 witnesses in
     unreachable_51_witnesses.tsv (confirming 0/51 have any legal 1-ply
     predecessor across all non-pawn pieces, empty origins, and 16 castling masks).
  2. Explicit constructive proof games replayed in python-chess from S_0 to
     ALL 162 canonical hubs H(R, stm) (81 rook states x 2 STM), confirming exact
     4-field FEN match with 0 errors.
  3. Complete graph verification of M0 (28 squares): 2-connectedness, exact list
     of 6 two-vertex cuts and 8 non-free pairs, connectedness of M0 \\ SB, M0 \\ SW,
     M0 \\ HUB_B, and all 10/10 pairs in MID5 = {c4, d4, e4, d5, e5} being free,
     non-cut, and disjoint from SB.
  4. Blocker-escape verification on all 51 states of B_51 (confirming every
     1-ply forward successor of any state in B_51 has >= 2 legal 1-ply
     predecessors outside B_51).
"""
import ctypes
from itertools import combinations
import os
import time
import chess

# Rule 2: BELOW_NORMAL_PRIORITY_CLASS (0x00004000)
ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
KNIGHT_OFF = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
HOME_WP = 0x000000000000FF00
HOME_BP = 0x00FF000000000000


def k_adj(s: int) -> list[int]:
    r, f = divmod(s, 8)
    return [(r + dr) * 8 + (f + df) for dr, df in KNIGHT_OFF if 0 <= r + dr < 8 and 0 <= f + df < 8]


def is_connected(nodes: set[int]) -> bool:
    if not nodes:
        return True
    seen = {next(iter(nodes))}
    q = list(seen)
    while q:
        u = q.pop()
        for v in k_adj(u):
            if v in nodes and v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen) == len(nodes)


def fen4(b: chess.Board) -> str:
    return " ".join(b.fen().split()[:4])


def verify_51_witnesses() -> set[str]:
    path = os.path.join(OUT_DIR, "unreachable_51_witnesses.tsv")
    with open(path, "r", encoding="utf-8") as f:
        rows = [line.strip().split("\t") for line in f][1:]
    assert len(rows) == 51
    fens = set()

    for idx, row in enumerate(rows, 1):
        target_fen4 = row[6]
        fens.add(target_fen4)
        tb = chess.Board(target_fen4 + " 0 1")
        assert tb.status() == chess.STATUS_VALID, f"Invalid board {target_fen4}"
        assert len(tb.piece_map()) == 32
        assert int(tb.pieces_mask(chess.PAWN, chess.WHITE)) == HOME_WP
        assert int(tb.pieces_mask(chess.PAWN, chess.BLACK)) == HOME_BP

        prev_color = not tb.turn
        empty_sqs = [s for s in range(64) if tb.piece_at(s) is None]
        for cur in range(64):
            pc = tb.piece_at(cur)
            if pc is None or pc.color != prev_color or pc.piece_type == chess.PAWN:
                continue
            for orig in empty_sqs:
                pb = tb.copy(stack=False)
                pb.remove_piece_at(cur)
                pb.set_piece_at(orig, pc)
                pb.turn = prev_color
                for cm in range(16):
                    c_bb = 0
                    if cm & 1: c_bb |= chess.BB_H1
                    if cm & 2: c_bb |= chess.BB_A1
                    if cm & 4: c_bb |= chess.BB_H8
                    if cm & 8: c_bb |= chess.BB_A8
                    pb.castling_rights = c_bb
                    if pb.status() != chess.STATUS_VALID:
                        continue
                    mv = chess.Move(orig, cur)
                    if mv in pb.legal_moves:
                        pb2 = pb.copy(stack=False)
                        pb2.push(mv)
                        assert fen4(pb2) != target_fen4, f"Found predecessor for {target_fen4}: {pb.fen()} {mv}"

    print(f"[PASS] 1. Zero-filter python-chess 1-ply retro check: 51/51 witnesses have 0 legal predecessors.")
    return fens


def verify_162_hubs() -> None:
    """Explicit constructive recipe from S_0 to all 81 x 2 = 162 canonical hubs H(R, stm).

    Hub knight placements (all inside M0, disjoint from ranks 1/8):
      K_even (k_L = 2 == 0 mod 2): wN on {c4, d4}, bN on {c5, d5}
      K_odd  (k_L = 1 == 1 mod 2): wN on {c4, e4}, bN on {c5, d5}
    Notice:
      - White knight on d4 reaches e4? Wait: d4 -> f3 -> e5 -> c4 (or b5 -> d4, c3 -> e4).
        Actually d4 (dark) <-> c4 (light) aren't adjacent; better:
        Use K_even = {wN: {c4, d4}, bN: {c5, d5}} (k_L = 1+0 + 0+1 = 2 == 0 mod 2)
        and K_odd  = {wN: {c4, f5}, bN: {c5, d5}} (since d4 <-> f5 is a 1-move knight jump!!).
    Check colors:
      c4 = (2+3)%2 = 1 (light)
      d4 = (3+3)%2 = 0 (dark)
      f5 = (5+4)%2 = 1 (light)   [and d4 <-> f5 is (+2, +1), a single legal knight move!]
      c5 = (2+4)%2 = 0 (dark)
      d5 = (3+4)%2 = 1 (light)
    Check safe bounce edges while moving rooks:
      White bounces d4 <-> f5 (both disjoint from c4, c5, d5 and ranks 1/8; neither checks e8!)
      Black bounces c5 <-> a4 (both disjoint from c4, d4, f5, d5 and ranks 1/8; neither checks e1!)
    """
    # Base 10-ply opening from S_0 to K_even (WTM, KQkq):
    # wN: b1->c3->b5->d4 (3), g1->f3->e5->c4 (3) -> total 6 White moves? Let's make exact 6-ply each (12 plies)!
    # Check:
    #   1. Nc3 Nc6
    #   2. Nf3 Nf6
    #   3. Ne4 Ne5
    #   4. Nc5 (no, want c4, d4 for W and c5, d5 for B!)
    # Route W:
    #   Nb1: b1 -> a3 -> c4 (2 moves!)
    #   Ng1: g1 -> f3 -> d4 (2 moves!)  [total 4 White moves! Exact parity: b1(1)+g1(0)=1 -> c4(1)+d4(0)=1 -> even # moves = 4!]
    # Route B:
    #   Nb8: b8 -> a6 -> c5 (2 moves!)
    #   Ng8: g8 -> f6 -> d5 (2 moves!)  [total 4 Black moves! Exact parity: b8(0)+g8(1)=1 -> c5(0)+d5(1)=1 -> even # moves = 4!]
    # Check collisions:
    #   1. Na3 Na6
    #   2. Nc4 Nc5
    #   3. Nf3 Nf6  (f3 does not check e8, f6 does not check e1!)
    #   4. Nd4 Nd5  -> K_even (wN={c4,d4}, bN={c5,d5}, WTM, KQkq) in JUST 8 PLIES!!
    opening = ["b1a3", "b8a6", "a3c4", "a6c5", "g1f3", "g8f6", "f3d4", "f6d5"]

    def make_hub_moves(r0: int, r1: int, r2: int, r3: int, target_stm: int) -> list[str]:
        # White rook moves needed: r0 steps for wRa1 (0, 1, or 2), r1 steps for wRh1 (0, 1, or 2)
        w_moves = []
        if r0 >= 1: w_moves.append("a1b1")
        if r0 == 2: w_moves.append("b1a1")
        if r1 >= 1: w_moves.append("h1g1")
        if r1 == 2: w_moves.append("g1h1")

        b_moves = []
        if r2 >= 1: b_moves.append("a8b8")
        if r2 == 2: b_moves.append("b8a8")
        if r3 >= 1: b_moves.append("h8g8")
        if r3 == 2: b_moves.append("g8h8")

        # We want after opening (WTM, knights at K_even = {c4,d4; c5,d5}):
        #   White makes W_tot moves, Black makes B_tot moves, with:
        #   - If target_stm == 0 (WTM): W_tot == B_tot
        #   - If target_stm == 1 (BTM): W_tot == B_tot + 1
        # White's rook parity change is dW = (r0==1) + (r1==1) == len(w_moves) mod 2.
        # Black's rook parity change is dB = (r2==1) + (r3==1) == len(b_moves) mod 2.
        # White can pad with d4 <-> f5 (ending at d4 if #pads even, at f5 if #pads odd!).
        # Black can pad with c5 <-> a4 (MUST do an EVEN number of pads so Black ends on c5!).
        # Choose B_tot >= len(b_moves) with B_tot == len(b_moves) (mod 2) so Black pads evenly,
        # and W_tot = B_tot + target_stm >= len(w_moves)!
        B_tot = len(b_moves)
        while B_tot + target_stm < len(w_moves):
            B_tot += 2
        W_tot = B_tot + target_stm

        # Pad Black evenly with c5->a4, a4->c5
        b_pad = B_tot - len(b_moves)
        assert b_pad >= 0 and b_pad % 2 == 0
        for _ in range(b_pad // 2):
            b_moves.extend(["c5a4", "a4c5"])

        # Pad White with d4->f5, f5->d4, ... (ends at d4 if even, f5 if odd!)
        w_pad = W_tot - len(w_moves)
        assert w_pad >= 0
        at_d4 = True
        for _ in range(w_pad):
            if at_d4:
                w_moves.append("d4f5")
            else:
                w_moves.append("f5d4")
            at_d4 = not at_d4

        # Interleave W, B, W, B, ...
        seq = list(opening)
        for i in range(W_tot):
            seq.append(w_moves[i])
            if i < B_tot:
                seq.append(b_moves[i])
        return seq

    max_len = 0
    seen_hubs = set()
    for r0 in range(3):
        for r1 in range(3):
            for r2 in range(3):
                for r3 in range(3):
                    pR = ((r0 == 1) + (r1 == 1) + (r2 == 1) + (r3 == 1)) & 1
                    for stm in (0, 1):
                        seq = make_hub_moves(r0, r1, r2, r3, stm)
                        max_len = max(max_len, len(seq))
                        b = chess.Board()
                        for uci in seq:
                            mv = chess.Move.from_uci(uci)
                            assert mv in b.legal_moves, f"Illegal move {uci} in {seq}"
                            assert not b.is_capture(mv)
                            assert b.piece_type_at(mv.from_square) != chess.PAWN
                            b.push(mv)
                        assert len(b.piece_map()) == 32
                        assert int(b.pieces_mask(chess.PAWN, chess.WHITE)) == HOME_WP
                        assert int(b.pieces_mask(chess.PAWN, chess.BLACK)) == HOME_BP
                        assert b.turn == (chess.WHITE if stm == 0 else chess.BLACK)
                        # Verify expected knight placement (K_even iff stm == pR else K_odd)
                        exp_wn = {chess.C4, chess.D4} if (stm == pR) else {chess.C4, chess.F5}
                        exp_bn = {chess.C5, chess.D5}
                        assert set(b.pieces(chess.KNIGHT, chess.WHITE)) == exp_wn
                        assert set(b.pieces(chess.KNIGHT, chess.BLACK)) == exp_bn
                        # Verify rook squares and castling rights
                        assert b.piece_at(chess.B1 if r0 == 1 else chess.A1) == chess.Piece(chess.ROOK, chess.WHITE)
                        assert b.piece_at(chess.G1 if r1 == 1 else chess.H1) == chess.Piece(chess.ROOK, chess.WHITE)
                        assert b.piece_at(chess.B8 if r2 == 1 else chess.A8) == chess.Piece(chess.ROOK, chess.BLACK)
                        assert b.piece_at(chess.G8 if r3 == 1 else chess.H8) == chess.Piece(chess.ROOK, chess.BLACK)
                        assert bool(b.castling_rights & chess.BB_A1) == (r0 == 0)
                        assert bool(b.castling_rights & chess.BB_H1) == (r1 == 0)
                        assert bool(b.castling_rights & chess.BB_A8) == (r2 == 0)
                        assert bool(b.castling_rights & chess.BB_H8) == (r3 == 0)
                        seen_hubs.add(fen4(b))

    assert len(seen_hubs) == 162
    print(f"[PASS] 2. Constructive python-chess proof games from S_0 to ALL 162/162 canonical hubs verified (max length = {max_len} plies).")


def verify_m0_graph_properties() -> None:
    M0 = set(range(16, 48)) - {chess.D3, chess.F3, chess.D6, chess.F6}
    assert len(M0) == 28
    assert is_connected(M0)

    # 1-cuts and 2-cuts
    cuts1 = [u for u in M0 if not is_connected(M0 - {u})]
    cuts2 = sorted(tuple(sorted((u, v))) for u, v in combinations(M0, 2) if not is_connected(M0 - {u, v}))
    assert len(cuts1) == 0
    assert len(cuts2) == 6

    # Non-free pairs (external neighborhood <= 3)
    N_M0 = {u: {v for v in k_adj(u) if v in M0} for u in M0}
    non_free = sorted(
        tuple(sorted((u, v)))
        for u, v in combinations(M0, 2)
        if len((N_M0[u] | N_M0[v]) - {u, v}) <= 3
    )
    assert len(non_free) == 8
    assert set(cuts2).isdisjoint(set(non_free))

    # MID5 = {c4, d4, e4, d5, e5}
    MID5 = {chess.C4, chess.D4, chess.E4, chess.D5, chess.E5}
    SB = {chess.A4, chess.C3, chess.A5}
    SW = {chess.H5, chess.G3, chess.H4}
    HUB_B = {chess.C5, chess.D5, chess.A4}
    assert MID5.isdisjoint(SB)
    assert is_connected(M0 - SB)
    assert is_connected(M0 - SW)
    assert is_connected(M0 - HUB_B)
    for pair in combinations(sorted(MID5), 2):
        assert pair not in cuts2
        assert pair not in non_free

    # Check K_even and K_odd hubs lie in M0 \ HUB_B
    assert {chess.C4, chess.D4, chess.F5}.issubset(M0 - HUB_B)
    assert {chess.C5, chess.D5}.issubset(M0 - SW)
    assert {chess.H5, chess.H4}.issubset(M0 - SB)

    # Exhaustive check of Step 1 of Lemma 6.3: all 14 bad pairs x 325 White pairs = 4,550 cases
    bad_set = set(cuts2) | set(non_free)
    cuts2_set = set(cuts2)
    escape1 = 0
    escape2_via_cut = 0
    for B in sorted(bad_set):
        b1, b2 = B
        rem = sorted(M0 - set(B))
        for W in combinations(rem, 2):
            Wset = set(W)
            good_1 = False
            cut_1 = False
            for mv_sq, fix_sq in ((b1, b2), (b2, b1)):
                for nb in N_M0[mv_sq]:
                    if nb != fix_sq and nb not in Wset:
                        nB = tuple(sorted((nb, fix_sq)))
                        if nB not in bad_set:
                            good_1 = True
                            break
                        elif nB in cuts2_set:
                            cut_1 = True
                if good_1:
                    break
            if good_1:
                escape1 += 1
            else:
                assert B not in cuts2_set and cut_1, f"Failed escape for {B} with {W}"
                escape2_via_cut += 1
    assert escape1 == 4544 and escape2_via_cut == 6
    print(f"[PASS] 3. M0 graph properties verified: 28 vertices, 0 1-cuts, 6 2-cuts, 8 non-free pairs (disjoint), 10/10 MID5 pairs free & non-cut, M0\\SB / M0\\SW / M0\\HUB_B all connected; bad-pair escape: 4544/4550 in 1 move + 6/4550 in 2 moves via deg-5 cut-pair.")


def verify_b51_forward_successors(b51_fens: set[str]) -> None:
    """Confirm every 1-ply forward successor P of every Q in B_51 has >= 1 legal 1-ply
    predecessor OUTSIDE B_51 (proving zero 2-ply unreachables can arise from B_51)."""
    succ_fens = set()
    min_alt_preds = 999
    for q_fen in b51_fens:
        qb = chess.Board(q_fen + " 0 1")
        for m in qb.legal_moves:
            if qb.is_capture(m) or qb.piece_type_at(m.from_square) == chess.PAWN:
                continue
            pb = qb.copy(stack=False)
            pb.push(m)
            pf = fen4(pb)
            if pf in succ_fens:
                continue
            succ_fens.add(pf)
            # Count distinct knight-unmove predecessors of pb that are NOT in b51_fens
            prev_color = not pb.turn
            alt = 0
            empty_sqs = [s for s in range(64) if pb.piece_at(s) is None]
            for cur in pb.pieces(chess.KNIGHT, prev_color):
                for orig in k_adj(cur):
                    if orig not in empty_sqs:
                        continue
                    rb = pb.copy(stack=False)
                    rb.remove_piece_at(cur)
                    rb.set_piece_at(orig, chess.Piece(chess.KNIGHT, prev_color))
                    rb.turn = prev_color
                    if rb.status() != chess.STATUS_VALID:
                        continue
                    mv = chess.Move(orig, cur)
                    if mv in rb.legal_moves:
                        rf = fen4(rb)
                        if rf not in b51_fens:
                            alt += 1
            min_alt_preds = min(min_alt_preds, alt)
            assert alt >= 2, f"Successor {pf} of {q_fen} had only {alt} predecessors outside B_51"

    print(f"[PASS] 4. All {len(succ_fens)} distinct 1-ply forward successors of B_51 have >= {min_alt_preds} legal 1-ply knight predecessors outside B_51.")


def main() -> None:
    t0 = time.perf_counter()
    print(f"=== Independent python-chess {chess.__version__} Proof-Lemma Verification ===")
    b51 = verify_51_witnesses()
    verify_162_hubs()
    verify_m0_graph_properties()
    verify_b51_forward_successors(b51)
    print(f"All proof-lemma checks PASSED in {time.perf_counter() - t0:.3f} s.")


if __name__ == "__main__":
    main()
