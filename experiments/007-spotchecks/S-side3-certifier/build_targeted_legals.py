"""V-S (verifier-cert): Handcrafted targeted legal counterexample games (Suite A).

Every position emitted here is reached by a strictly legal FIDE move sequence from S_0,
replayed in python-chess 1.11.2 (explicitly rejecting null moves) and serialized to
D1 4-field FEN (`board.fen(en_passant="legal")` fields 0..3).

Each case specifically targets edge cases and potential over-pruning bugs in a
hard-position illegality certifier (modeled on Pos #13 and Osterlund's 17_illegal.txt).
"""
import json
from pathlib import Path
import chess

OUT_DIR = Path(__file__).resolve().parent


def replay_san(name: str, san_moves: list[str], extra_harvest_plies: list[int] | None = None):
    board = chess.Board()
    uci_moves = []
    harvested = []
    harvest_set = set(extra_harvest_plies or [])
    for idx, tok in enumerate(san_moves, start=1):
        assert tok not in ("--", "Z0", "0000", "@@@@"), f"{name}: null move token {tok}"
        move = board.parse_san(tok)
        assert move and bool(move), f"{name}: null move parsed at ply {idx}"
        assert move in board.legal_moves, f"{name}: illegal move {tok} at ply {idx}"
        board.push(move)
        uci_moves.append(move.uci())
        if idx in harvest_set:
            fen4 = " ".join(board.fen(en_passant="legal").split()[:4])
            harvested.append((f"{name}_ply{idx}", fen4, list(uci_moves)))
    fen4 = " ".join(board.fen(en_passant="legal").split()[:4])
    harvested.append((name, fen4, uci_moves))
    return harvested, board


def build_cases():
    cases = []

    # T00: Start position (T=0), ply 1 (T=1), ply 2 (T=2)
    cases.append(("T00_start_pos", [], []))
    cases.append(("T00_ply1_ply2", ["e4", "e5"], [1]))

    # T01 (#1 near-miss): Pb2, Pc2 unmoved, a2xb3, Black pawn walks down a-file, plays a2xb1=B, Bb1-a2!
    # Matches Osterlund #1's local {bBa2, Pb2, Pc2, Pb3} cage completely legally!
    cases.append(("T01_bBa2_via_b1_prom", [
        "Na3", "b5", "Nb1", "b4", "Nc3", "b3", "axb3",  # Pb2, Pc2 unmoved; Pb3 = original a2!
        "a5", "Nb1", "a4", "Nh3", "a3", "Ng1", "a2",
        "Nh3", "axb1=B",  # capture-promotion on b1 (capturing White's Nb1)!
        "Ng1", "Ba2",     # Black bishop enters a2 from b1 inside the {a2,b1} cage!
    ], [16]))

    # T02 (#1/#14 near-miss): Pa2 pushes a2-a4, Black light bishop enters a2 via b3, THEN c2xb3 seals b3 (Pb2 unmoved)
    cases.append(("T02_bBa2_via_b3_before_c2xb3", [
        "a4", "b6", "h4", "Ba6", "h5", "Bb5", "h6", "Bc4",
        "Na3", "Bb3", "Nb1", "Ba2",
        "Nf3", "Nc6", "Ng1", "Nd4", "Nf3", "Nb3",
        "cxb3",
    ], []))

    # T03 (#2 near-miss): Pf2, Pg2 unmoved; h2xg3 seals g3; Black h7 promotes to ROOK on h1 and escapes via g1!
    # Original Black a8 rook is captured so Black ends with only 2 rooks (looks like 0 rook promotions needed!).
    cases.append(("T03_h1_prom_rook_escapes_orig_captured", [
        "Nc3", "Nf6", "Nb5", "Ne4", "Nh3", "Ng3", "hxg3",  # Pf2, Pg2 unmoved; Pg3 = h2xg3!
        "a5", "Ng1", "Ra6", "Rh4", "Rc6", "Ra4", "Rb6",
        "Nd4", "Rb5", "Nxb5",  # Black's original a8 rook is captured!
        "h5", "Ra3", "h4", "Nf3", "h3", "Nh4", "h2", "Nf3",
        "h1=R",  # Black h7 promotes to ROOK on h1 (with Pf2, Pg2, Pg3 all occupied!)
        "Nfd4", "Rg1",  # Promoted rook escapes h1 via g1!
        "Nf3", "Rg2",  # Leaves h1 empty; Black has only 2 rooks total!
    ], [26]))

    # T04 (#2 near-miss): Black h7 promotes to KNIGHT on h1 (trapped by Pf2, Pg2, Pg3!) and is CAPTURED on h1 by White!
    cases.append(("T04_h1_prom_knight_captured_on_h1", [
        "Nc3", "Nf6", "Nb5", "Ne4", "Nh3", "Ng3", "hxg3",
        "h5", "Ng1", "a6", "Rh4", "a5", "Ra4", "h4", "Nf3", "h3", "Nh4", "h2", "Nf3",
        "h1=N",  # Trapped knight on h1 (f2, g2, g3 all White pawns!)
        "Rh4", "Nc6", "Rxh1",  # White rook captures trapped knight on h1!
        "Nb8", "Rh4",  # h1 is now empty!
    ], [20]))

    # T05 (#2 near-miss): h2 leaves via h4xg5 (NOT h2xg3!), h1=N escapes Nh1-g3-e4, THEN f2xg3 seals g3 (Pg2 unmoved)!
    cases.append(("T05_h1_prom_knight_escapes_before_f2xg3", [
        "h4", "g5", "hxg5",
        "h5", "Rh4", "a6", "Ra4", "h4", "Nf3", "h3", "Ng1", "h2", "Nf3",
        "h1=N", "Ng1", "Ng3", "Nf3", "Ne4",  # Promoted knight escaped h1 -> g3 -> e4!
        "Nh4", "Ngf6", "Nf3", "Ng4", "Ng1", "Nh6", "Nh3", "Nf5", "Ng1", "Nfg3",
        "fxg3",  # f2xg3 seals g3 AFTER h1=N escaped! (Pg2 unmoved, h1 empty, Pg3 present!)
    ], []))

    # T06 (#3 near-miss): Black capture-promotes to bishop on g1 (Pf2, Pg2 unmoved, h2xg3 seals g3) and STAYS on h2!
    cases.append(("T06_g1_prom_bishop_stays_on_h2", [
        "Nc3", "Nf6", "Nb5", "Ne4", "Nh3", "Ng3", "hxg3",
        "h5", "Ng1", "a6", "Rh4", "a5", "Ra4", "h4", "Rb4", "h3", "Rc4", "h2", "Rd4",
        "hxg1=B",  # Capture-promotion to bishop on g1 inside {g1, h2} cage!
        "Re4", "Bh2",  # Moves to h2 and STAYS inside the cage!
    ], [20]))

    # T07 (#4 near-miss): Capture-promotion d7xe8=B while Black rook ALREADY sits on e7 (pd7 moved, pf7 unmoved, pe6 present)!
    cases.append(("T07_e8_cap_prom_with_re7_already_present", [
        "d4", "d5", "c4", "e6", "cxd5", "Nf6", "d6", "Be7", "Nc3", "O-O",
        "d7", "Re8", "Nf3", "Bf8", "Ne5", "Re7", "Nd3", "Qe8",
        "dxe8=B",  # Capture-promotion to Bishop on e8 while re7 is ALREADY on e7!
    ], []))

    # T08 (#4 near-miss): pd7, pf7 unmoved, pe7-e6, White d6xe7-e8=B, AND Black KNIGHT jumps into sealed e7!
    cases.append(("T08_e8_prom_bishop_knight_jumps_to_e7", [
        "d4", "e6", "d5", "Ke7", "d6+", "Kf6", "Nc3", "Ne7",
        "dxe7", "Kg6", "e8=B+", "Kf6",  # White bishop promoted on sealed e8 (pd7, pf7 unmoved, pe6 present)!
        "Nf3", "Nc6", "Ng1", "Ne7",  # Black KNIGHT jumps into orthogonally sealed e7!
    ], []))

    # T09 (#4 near-miss): pd7, pf7 unmoved, pe7-e6, re7 enters e7 via e8, THEN White ROOK slides onto e8!
    cases.append(("T09_e8_white_rook_seals_re7", [
        "h4", "e6", "Rh3", "Ke7", "Re3", "Kf6", "Re4", "Kg6", "Rg4+", "Kh6",
        "Rg5", "Bb4", "Ra5", "Nf6", "Ra7", "Re8", "Ra8", "Kg6",
        "Rxb8", "Re7",  # Black rook enters e7 via e8!
        "Rxc8", "Kh6", "Rd8", "Kg6", "Re8",  # White ROOK slides onto e8 sealing re7 orthogonally!
    ], []))

    # T10 (#5 near-miss): Pb2 unmoved, bBa1 promoted from a2-a1=B, White Ra2 enters from a3, THEN BLACK pawn pa4-a3 seals a2!
    cases.append(("T10_bBa1_Ra2_sealed_by_black_pa3", [
        "Na3", "b5", "Rb1", "b4", "Nc4", "b3", "Ne3", "bxa2",
        "Nd5", "a5", "Nc3", "a4", "Nb5", "a1=B",  # bBa1 promoted on a1!
        "h4", "e6", "Rh3", "e5", "Ra3", "e4", "Ra2",  # White Rh1 reaches a2 via a3!
        "a3",  # Black pawn pushes a4-a3 sealing Ra2 orthogonally between bBa1, Pb2, pa3!
    ], []))

    # T11 (#5 near-miss): Pb2 unmoved, Pa2-a3, Black b3xa2-a1=B, White BISHOP enters a2 diagonally from b3!
    cases.append(("T11_bBa1_Ba2_sealed_by_Pa3", [
        "a3", "b5", "Ra2", "b4", "Nc3", "b3", "Nb1", "bxa2",
        "Nc3", "a1=B",  # bBa1 promoted on a1 (Pb2 unmoved, Pa3 on a3)!
        "e4", "a6", "Bc4", "a5", "Bb3", "h6", "Ba2",  # White light bishop enters a2 diagonally from b3!
    ], []))

    # T12 (#6 near-miss): pc7 unmoved, b7-b5, White promotes b7xa8=B, bishop escapes Ba8-b7-a6, Black knight jumps Nb6-a8, THEN a7xb6 seals b6!
    cases.append(("T12_a8_prom_bishop_escapes_na8_then_a7xb6", [
        "c4", "b5", "cxb5",
        "Nc6", "b6", "Nb4", "b7", "Nd5",
        "bxa8=B",
        "e6", "Bb7",
        "Nb6", "Ba6",
        "Na8",  # Black knight is now on a8!
        "Nc3", "e5", "Na4", "e4", "Nb6",
        "axb6",  # Black plays a7xb6, sealing BOTH b6 and c7 around na8!
    ], []))

    # T13 (#7 near-miss): Pd2, Pe2, Pg2 unmoved, f2-f3; Black knight captures wBf1 on f1 and leaves,
    # White Rh1 slides h1-g1-f1-f2, THEN Black pawn plays e3xf2 while Pd2, Pe2, Pg2, Pf3 are ALL occupied!
    cases.append(("T13_f2_rook_via_captured_wBf1", [
        "f3", "e5", "Nh3", "e4", "Nf2", "e3",
        "Nd3", "Nf6", "Nc3", "Ne4", "Nb1", "Ng3", "Rg1", "Nxf1",
        "Nc3", "Ng3",
        "Rf1", "Nh5", "Rf2",
        "exf2+",
    ], [14, 19]))

    # T14 (#9 near-miss): pe7 unmoved, pg7 still on g7; White knight captures bBf8 on f8 and leaves,
    # White promotes a pawn on f8, queen leaves, second White pawn sits on f7, THEN Black plays g7xf6!
    cases.append(("T14_f8_white_prom_via_captured_bBf8", [
        "e4", "f5", "exf5", "c5", "f6", "Qa5", "Nf3", "Nh6", "Ng5", "Ng8",
        "Ne6", "Nh6", "Nxf8", "Ng8", "Ng6", "Nh6", "f7+", "Kd8", "f8=Q+", "Kc7",
        "Qf5", "Kb6", "Qfh5", "Ng8", "Qh4", "Nh6", "f4", "Ng8", "f5", "Nh6",
        "f6", "Ng8", "f7", "Nh6", "Qf6", "gxf6", "Nh4", "Ng8", "f8=Q",
    ], [36]))

    # T15 (#9 near-miss): pe7 unmoved, bf8 STILL on f8, first White f-pawn capture-promotes f7xg8=Q BEFORE gxf6!
    cases.append(("T15_f7_cap_prom_g8_before_gxf6", [
        "e4", "f5", "exf5", "c5", "f6", "Qa5", "f7+", "Kd8",
        "fxg8=Q+",  # Capture-promotion off f-file onto g8 while pe7, pg7, bf8 ALL unmoved!
        "Kc7", "Qe6", "Kd8", "f4", "Kc7", "f5", "Kd8", "f6", "Kc7", "f7", "Kd8",
        "Qf6", "gxf6",
    ], []))

    # T16 (#13 near-miss): pf7, pg7 unmoved, ph7 plays h7xg6, White h2 walks to h7, plays h7xg8=B, Bg8-h7!
    cases.append(("T16_wBh7_via_h7xg8_cap_prom", [
        "Nf3", "a6", "Ne5", "a5", "Ng6", "hxg6",
        "h4", "a4", "h5", "a3", "h6", "Ra6", "h7", "Rd6",
        "hxg8=B",
        "Ra6", "Bh7",
    ], [15]))

    # T17 (#14 near-miss): Pc2 unmoved, Pa2-a4, White bishop moves Bc4-b3-a2-b1, THEN Pb2-b3 seals b3!
    cases.append(("T17_wBb1_via_a2a4_then_b2b3", [
        "a4", "e6", "e4", "d6", "Na3", "c6", "Bc4", "b6",
        "Bb3", "a6", "Ba2", "h6", "Bb1",
        "g6", "b3",
    ], []))

    # T18 (#16 near-miss): Pg2 unmoved, White h2 plays h2xg3 (capturing knight on dark g3, NOT LB!),
    # White light bishop slides Bf3-g4-h3, THEN Pg3-g4 seals g4!
    cases.append(("T18_wBh3_via_h2xg3_then_g3g4", [
        "e4", "Nf6", "Bd3", "Ne4", "Be2", "Ng3", "hxg3",
        "a6", "Bf3", "a5", "Bg4", "a4", "Bh3",
        "a3", "g4",
    ], []))

    # T19 (#17 near-miss A): pg7 unmoved, NO Pg6, h7xg6, Black bishop slides Bg5-h6 while Ke1 on e1,
    # g6-g5, White castles O-O-O to Kc1, clears c1-h6 diagonal, Black plays g5-g4+ (discovered check from bh6 on Kc1)!
    cases.append(("T19_bBh6_discovered_check_no_Pg6", [
        "Nf3", "e6", "Ne5", "Be7", "Ng6", "hxg6",
        "d4", "Bg5", "Nc3", "Bh6",
        "Qd3", "g5", "Bd2", "Nc6", "O-O-O", "Nb8", "Be3", "Nc6", "Bf4", "Nb8",
        "Bg3", "g4+",
    ], []))

    # T20 (#17 near-miss B): pg7 unmoved, Pg6 PRESENT, h7-h6, h6xg5, g5-g4, THEN Bg5-h6 (Kc1 NOT on c1)!
    cases.append(("T20_bBh6_with_Pg6_no_check", [
        "g4", "h6", "g5", "e6", "g6",
        "Be7", "Nf3", "Bf6", "Ng5", "hxg5",
        "Nc3", "g4", "Nb1", "Bg5", "Nc3", "Bh6",
    ], []))

    # T21 (#13 near-miss): Pg2 unmoved, pg4, Pg5, bh3 ALL present, legal because Pg5 came from f4xg5!
    cases.append(("T21_pos13_local_cage_legal_variant", [
        "f4", "d6", "Nc3", "Bg4", "Nb1", "Bh3",
        "Nc3", "g5", "Nb1", "g4",
        "Nc3", "Nh6", "Nb1", "Nf5", "Nc3", "Ng3", "Nb1", "Ne4", "Nc3", "Ng5", "fxg5",
    ], []))

    # T22: 4 same-color bishops (3 promoted light-squared bishops on a8, c8, e8) + dead-trapped wBc1 captured + underproms R, N!
    cases.append(("T22_four_LB_dead_trapped_wBc1_underproms", [
        "a4", "b5", "axb5", "Nc6", "b6", "Na5", "b7", "Nb3", "bxa8=B",
        "Nxc1",
        "c4", "d6", "c5", "Kd7", "cxd6", "Ke6", "dxc7", "Ba6", "c8=B+",
        "Kd6", "f4", "e5", "fxe5+", "Kc5", "e6", "Nb3", "e7", "Na5", "e8=B",
        "Nb3", "g4", "Na5", "g5", "Nb3", "g6", "Na5", "gxh7", "Nb3", "hxg8=N",
        "Na5", "Nf6", "Rg8", "h4", "Nb3", "h5", "Na5", "h6", "Nb3", "h7", "Na5", "h8=R",
        "Nb3", "Bab7", "Kb6", "Bxf7",
    ], [10, 19, 29, 39]))

    # T23: Dead-trapped wBc1 captured on c1 and replaced by promoted dark-squared bishop on b8 (wDB=1, wODB=0)
    cases.append(("T23_dead_trapped_wBc1_replaced_by_b8_DB", [
        "a4", "Nc6", "a5", "Nd4", "a6", "Nb3", "axb7", "Nxc1",
        "b8=B",
        "Nb3", "Ba7",
    ], [9]))

    # T24-T25: Underpromotion to N and R in diagonally sealed corner h8 (pg7 unmoved!) and escaping!
    cases.append(("T24_underprom_N_in_sealed_corner_h8", [
        "h4", "h5", "g4", "hxg4", "h5", "Rh6", "Nc3", "Rf6", "h6", "Re6", "h7", "Rd6",
        "h8=N", "Re6", "Ng6",
    ], [13]))
    cases.append(("T25_underprom_R_in_sealed_corner_h8", [
        "h4", "h5", "g4", "hxg4", "h5", "Rh6", "Nc3", "Rb6", "h6", "Ra6", "h7", "Rb6",
        "h8=R", "Rb5", "R8h7",
    ], [13]))

    # T26-T27: Strict EP (normal, resolving check, giving check, declined)
    cases.append(("T26_strict_ep_and_ep_declined", [
        "e4", "a6", "e5", "d5", "exd6", "c5", "d4", "c4", "b4",
    ], [4, 9]))
    cases.append(("T27_strict_ep_resolving_check_and_giving_check", [
        "e4", "e6", "e5", "Ke7", "Ke2", "Ke8", "Kd3", "Ke7", "Kc4", "d5+",
        "exd6+",
    ], [10, 11]))

    # T28-T30: Castling (both sides), smothered mate, true double check (Reti)
    cases.append(("T28_both_sides_castled", [
        "e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6", "Ng5", "d5", "exd5", "Nxd5",
        "d4", "Be6", "O-O", "Qd7", "Re1", "O-O-O",
    ], [13, 16]))
    cases.append(("T29_smothered_mate_Nd6", [
        "e4", "c6", "d4", "d5", "Nc3", "dxe4", "Nxe4", "Nd7", "Qe2", "Ngf6", "Nd6#",
    ], []))
    cases.append(("T30_true_double_check_Reti", [
        "e4", "c6", "d4", "d5", "Nc3", "dxe4", "Nxe4", "Nf6", "Qd3", "e5",
        "dxe5", "Qa5+", "Bd2", "Qxe5", "O-O-O", "Nxe4", "Qd8+", "Kxd8", "Bg5+",
    ], []))

    # T31: Preserved full castling rights KQkq with promotions by BOTH sides!
    cases.append(("T31_full_KQkq_with_promotions", [
        "b4", "g5", "b5", "g4", "b6", "g3", "bxc7", "gxh2", "cxb8=B",
        "hxg1=N", "Ba7", "Nf3",
    ], [9, 10]))

    # T32: EP capture creating stacked column + promotions on both sides
    cases.append(("T32_ep_stacked_column_and_prom", [
        "e4", "d6", "e5", "f5", "exf6",
        "Kd7", "f7", "c6", "fxg8=B", "b5", "Be6+", "Ke8",
        "f4", "b4", "f5", "b3", "h4", "bxc2", "f6", "cxb1=B",
    ], [5, 9, 20]))

    # T33-T34: Exact C9 and C10 witnesses from experiments/008-texel-false-rejections/README.md
    cases.append(("T33_C9_witness_61ply", [
        "e4", "f5", "e5", "Nf6", "Nc3", "Nd5", "Nxd5", "Nc6", "Ne3", "Nb8",
        "Nxf5", "Nc6", "Nd4", "Nb8", "f4", "Nc6", "f5", "Nb8", "f6", "Nc6",
        "g4", "Nb8", "g5", "Nc6", "g6", "Nb8", "Ne6", "Nc6", "Nxd8", "Nb8",
        "Ne6", "Nc6", "Nxf8", "Nb8", "Ne6", "Nc6", "Nc5", "Nb8", "Na4", "Nc6",
        "Nb6", "Nb8", "Nxc8", "Nc6", "Nb6", "Nb8", "Nd5", "Nc6", "Nf4", "Nb8",
        "Ne6", "Na6", "Ke2", "Nb8", "Kd3", "Na6", "Kc4", "Nc5", "Kxc5", "d5",
        "f7+",
    ], [60]))
    cases.append(("T34_C10_witness_79ply", [
        "e3", "f5", "e4", "Nh6", "e5", "Ng4", "e6", "Nc6", "b4", "Nh6",
        "Bb2", "Ng4", "Qf3", "Nh6", "Qa3", "Ng4", "Qa6", "Nh6", "Qb6", "axb6",
        "Bd4", "Ng4", "Bc5", "bxc5", "Bd3", "c4", "Nc3", "cxd3", "cxd3", "b6",
        "Nb5", "Ba6", "Na7", "Nb8", "Nc8", "Bb7", "g3", "Na6", "Nf3", "Nc5",
        "Nh4", "Ne4", "dxe4", "Nh6", "exf5", "Ng4", "Rg1", "Bg2", "f6", "Bh1",
        "Rg2", "Nh6", "f4", "Ng4", "f5", "Nf2", "g4", "Nd3+", "Kd1", "Nxb4",
        "Ke1", "Nxa2", "g5", "Nb4", "Ra7", "Nc6", "g6", "Ne5", "Nf3", "Ng4",
        "Ng5", "Nf2", "Nf7", "Nh3", "Nh6", "Ng5", "Ng8", "Nf7", "exf7#",
    ], []))

    return cases


def main():
    cases = build_cases()
    records = []
    seen = set()
    errors = []
    for name, san_moves, extra_plies in cases:
        try:
            harvested, _ = replay_san(name, san_moves, extra_plies)
        except Exception as exc:
            errors.append((name, str(exc)))
            continue
        for tag, fen4, uci_moves in harvested:
            if fen4 not in seen:
                seen.add(fen4)
                records.append({
                    "tag": tag,
                    "fen4": fen4,
                    "plies": len(uci_moves),
                    "uci": uci_moves,
                })
    if errors:
        print(f"ERRORS ({len(errors)}):")
        for n, e in errors:
            print(f"  {n}: {e}")
        raise SystemExit(1)

    # Verify C9 and C10 expected FENs match CLAIMS.md verbatim
    by_tag = {r["tag"]: r["fen4"] for r in records}
    assert by_tag["T33_C9_witness_61ply"] == "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -"
    assert by_tag["T34_C10_witness_79ply"] == "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -"

    # Also append all 5 games from experiments/003-hypotheses-verification/proof_games.json (independently replayed!)
    pg_path = OUT_DIR.parents[1] / "003-hypotheses-verification" / "proof_games.json"
    with pg_path.open("r", encoding="utf-8") as f:
        pg003 = json.load(f)
    for k, v in pg003.items():
        b = chess.Board()
        for u in v["moves"]:
            assert u not in ("--", "Z0", "0000", "@@@@")
            m = chess.Move.from_uci(u)
            assert m in b.legal_moves, f"003/{k}: illegal move {u}"
            b.push(m)
        fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
        exp4 = " ".join(v["fen"].split()[:4])
        assert fen4 == exp4, f"003/{k}: {fen4} != {exp4}"
        if fen4 not in seen:
            seen.add(fen4)
            records.append({"tag": f"003_{k}", "fen4": fen4, "plies": len(v["moves"]), "uci": v["moves"]})

    # Also append the 3 proven legal #13 controls from 024 (replaying their actual texel proof games!)
    ctrl_dir = OUT_DIR.parents[1] / "024-session6-review" / "pos13_controls"
    for cname in ("bish_e2", "bish_f1", "bish_d1"):
        out_files = sorted((ctrl_dir / cname).glob("out*"))
        found = False
        for of in out_files:
            for line in of.read_text(encoding="utf-8").splitlines():
                if " legal: " in line:
                    fen_part, rest = line.split(" legal: ", 1)
                    exp4 = " ".join(fen_part.split()[:4])
                    if "proof:" in rest:
                        rest = rest.split("proof:", 1)[1]
                    tokens = rest.strip().split()
                    b = chess.Board()
                    ucis = []
                    for tok in tokens:
                        assert tok not in ("--", "Z0", "0000", "@@@@")
                        m = b.parse_san(tok)
                        assert m and m in b.legal_moves
                        b.push(m)
                        ucis.append(m.uci())
                    fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
                    assert fen4 == exp4, f"024/{cname}: {fen4} != {exp4}"
                    if fen4 not in seen:
                        seen.add(fen4)
                        records.append({"tag": f"024_pos13_ctrl_{cname}", "fen4": fen4, "plies": len(ucis), "uci": ucis})
                    found = True
                    break
            if found:
                break
        assert found, f"Could not find legal proof for 024/{cname}"

    fen_out = OUT_DIR / "targeted_legals.fen"
    json_out = OUT_DIR / "targeted_legals_manifest.json"
    with fen_out.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(r["fen4"] + "\n")
    with json_out.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(records, f, indent=2)

    print(f"Suite A built and 100% replayed in python-chess: {len(records)} distinct legal positions")
    for r in records:
        print(f"  {r['tag']:42s} plies={r['plies']:3d}  {r['fen4']}")


if __name__ == "__main__":
    main()
