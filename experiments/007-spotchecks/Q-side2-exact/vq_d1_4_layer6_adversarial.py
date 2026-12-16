#!/usr/bin/env python3
"""
V-Q Clean-Room Mission B — Layer 6: Adversarial Move-Gen (100k) & Retro-Completeness (100k) Audit.
  6a. Compares 100,000 stratified random 4-man states exported by vq_d1_4_layer3_bfs.exe against python-chess 1.11.2
      (exact outgoing in-S_4 move set AND exact 4-field FEN equality!).
  6b. Generates 100,000 random legal 4-man & 5-man transitions y -> x via python-chess 1.11.2 (covering ALL move types:
      quiet, captures Q/R/B/N/P, quiet/capture promotions, double pushes, EP, O-O, O-O-O, double checks) and exports
      them to TSV so both V-Q's clean-room C++ retro AND @exact4's retro can be verified for 0 false misses!
"""
import argparse
import ctypes
import random
import subprocess
import time
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)


def audit_movegen_100k(tsv_path: Path):
    t0 = time.perf_counter()
    n_states = 0
    n_moves = 0
    n_mismatches = 0
    move_cats = {"king": 0, "piece": 0, "pawn_push": 0, "pawn_dbl": 0, "prom": 0, "castle": 0, "to_ep": 0}

    with tsv_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t")
            fen4 = parts[0]
            cpp_entries = sorted(parts[1].split(";")) if len(parts) > 1 and parts[1] else []

            b = chess.Board(fen4 + " 0 1")
            py_entries = []
            for mv in b.legal_moves:
                if b.is_capture(mv):
                    continue
                is_cast = b.is_castling(mv)
                pt = b.piece_type_at(mv.from_square)
                b.push(mv)
                if len(b.piece_map()) == 4:
                    nfen4 = " ".join(b.fen(en_passant="legal").split()[:4])
                    py_entries.append(f"{mv.uci()}|{nfen4}")
                    if is_cast:
                        move_cats["castle"] += 1
                    elif mv.promotion is not None:
                        move_cats["prom"] += 1
                    elif pt == chess.KING:
                        move_cats["king"] += 1
                    elif pt == chess.PAWN:
                        if abs(chess.square_rank(mv.to_square) - chess.square_rank(mv.from_square)) == 2:
                            move_cats["pawn_dbl"] += 1
                            if b.ep_square is not None:
                                move_cats["to_ep"] += 1
                        else:
                            move_cats["pawn_push"] += 1
                    else:
                        move_cats["piece"] += 1
                b.pop()

            py_entries.sort()
            if py_entries != cpp_entries:
                n_mismatches += 1
                if n_mismatches <= 10:
                    print(f"MOVEGEN MISMATCH at {fen4}:\n  py ={py_entries[:6]}\n  cpp={cpp_entries[:6]}")
            n_states += 1
            n_moves += len(py_entries)

    dt = time.perf_counter() - t0
    print(f"=== V-Q Layer 6a: Stratified 4-Man Move-Gen Audit vs python-chess ===")
    print(f"States: {n_states:,} | Transitions: {n_moves:,} | Mismatches: {n_mismatches} | Elapsed: {dt:.2f} s")
    print(f"Breakdown: {move_cats}")
    assert n_states >= 100_000 and n_mismatches == 0
    print("LAYER 6a VERDICT: PASS")


def gen_random_transitions_100k(out_tsv: Path, n_total: int = 100_000, seed: int = 2026120662):
    """Generate 100,000 random legal 4-man and 5-man transitions y -> x landing in S_4."""
    t0 = time.perf_counter()
    rng = random.Random(seed)
    pts = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
    cats = {"quiet4": 0, "prom4": 0, "castle4": 0, "dbl_ep4": 0, "cap5": 0, "cap_prom5": 0, "ep5": 0}
    written = 0

    with out_tsv.open("w", encoding="utf-8") as fh:
        while written < n_total:
            bucket = written % 20
            b = chess.Board(None)
            b.turn = rng.choice([chess.WHITE, chess.BLACK])

            if bucket < 7:
                # 5-man capture into 4-man (35%)
                n_extra = 3
                cr_mode = (bucket == 6)
            elif bucket < 10:
                # 5-man capture-promotion into 4-man (15%)
                n_extra = 3
                cr_mode = False
            elif bucket < 12:
                # 5-man EP capture into 4-man (10%)
                n_extra = 3
                cr_mode = False
            elif bucket < 14:
                # 4-man castling (10%)
                n_extra = 2
                cr_mode = True
            elif bucket < 16:
                # 4-man quiet promotion (10%)
                n_extra = 2
                cr_mode = False
            elif bucket < 18:
                # 4-man KPvKP double push -> EP (10%)
                n_extra = 2
                cr_mode = False
            else:
                # General 4-man quiet (10%)
                n_extra = 2
                cr_mode = False

            if bucket in (10, 11):
                # Construct legal 5-man EP board y directly
                us = b.turn
                them = not us
                ef = rng.randint(0, 7)
                wf = ef + rng.choice([-1, 1])
                if not (0 <= wf < 8):
                    continue
                pr = 4 if us == chess.WHITE else 3
                ep_r = 5 if us == chess.WHITE else 2
                orig_r = 6 if us == chess.WHITE else 1
                ep_sq = chess.square(ef, ep_r)
                orig_sq = chess.square(ef, orig_r)
                cap_sq = chess.square(ef, pr)
                from_sq = chess.square(wf, pr)
                used = {ep_sq, orig_sq, cap_sq, from_sq}
                rem = [s for s in range(64) if s not in used]
                wk, bk, s3 = rng.sample(rem, 3)
                if chess.square_distance(wk, bk) <= 1:
                    continue
                p3 = rng.choice(pts)
                if p3 == chess.PAWN and (s3 < 8 or s3 >= 56):
                    continue
                c3 = rng.choice([chess.WHITE, chess.BLACK])
                b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                b.set_piece_at(from_sq, chess.Piece(chess.PAWN, us))
                b.set_piece_at(cap_sq, chess.Piece(chess.PAWN, them))
                b.set_piece_at(s3, chess.Piece(p3, c3))
                b.ep_square = ep_sq
                st = b.status() & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)
                if st != chess.STATUS_VALID or not b.has_legal_en_passant():
                    continue
                # Verify pre-push z is pure static valid too
                z = b.copy(stack=False)
                z.turn = them
                z.ep_square = None
                z.remove_piece_at(cap_sq)
                z.set_piece_at(orig_sq, chess.Piece(chess.PAWN, them))
                if (z.status() & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)) != chess.STATUS_VALID:
                    continue
                mv = chess.Move(from_sq, ep_sq)
                if mv not in b.legal_moves:
                    continue
                y_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
                b.push(mv)
                x_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
                fh.write(f"{y_fen4}\t{mv.uci()}\t{x_fen4}\n")
                cats["ep5"] += 1
                written += 1
                continue

            if bucket in (16, 17):
                # Construct KPvKP double-push into EP
                us = b.turn
                them = not us
                ef = rng.randint(0, 7)
                wf = ef + rng.choice([-1, 1])
                if not (0 <= wf < 8):
                    continue
                home_r = 1 if us == chess.WHITE else 6
                mid_r = 2 if us == chess.WHITE else 5
                dst_r = 3 if us == chess.WHITE else 4
                from_sq = chess.square(ef, home_r)
                mid_sq = chess.square(ef, mid_r)
                dst_sq = chess.square(ef, dst_r)
                adj_sq = chess.square(wf, dst_r)
                rem = [s for s in range(64) if s not in {from_sq, mid_sq, dst_sq, adj_sq}]
                wk, bk = rng.sample(rem, 2)
                if chess.square_distance(wk, bk) <= 1:
                    continue
                b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                b.set_piece_at(from_sq, chess.Piece(chess.PAWN, us))
                b.set_piece_at(adj_sq, chess.Piece(chess.PAWN, them))
                if (b.status() & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)) != chess.STATUS_VALID:
                    continue
                mv = chess.Move(from_sq, dst_sq)
                if mv not in b.legal_moves:
                    continue
                y_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
                b.push(mv)
                x_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
                fh.write(f"{y_fen4}\t{mv.uci()}\t{x_fen4}\n")
                cats["dbl_ep4"] += 1
                written += 1
                continue

            # General builder for remaining buckets
            us = b.turn
            them = not us
            used = set()
            cr_bb = 0
            if cr_mode:
                if us == chess.WHITE:
                    wk = chess.E1
                    rsq = rng.choice([chess.H1, chess.A1])
                    cr_bb = chess.BB_H1 if rsq == chess.H1 else chess.BB_A1
                    used |= {wk, rsq}
                    b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                    b.set_piece_at(rsq, chess.Piece(chess.ROOK, chess.WHITE))
                    bk = rng.choice([s for s in range(64) if s not in used and chess.square_distance(wk, s) > 1])
                    used.add(bk)
                    b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                else:
                    bk = chess.E8
                    rsq = rng.choice([chess.H8, chess.A8])
                    cr_bb = chess.BB_H8 if rsq == chess.H8 else chess.BB_A8
                    used |= {bk, rsq}
                    b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                    b.set_piece_at(rsq, chess.Piece(chess.ROOK, chess.BLACK))
                    wk = rng.choice([s for s in range(64) if s not in used and chess.square_distance(bk, s) > 1])
                    used.add(wk)
                    b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                b.castling_rights = cr_bb
                rem_extra = n_extra - 1
            else:
                wk, bk = rng.sample(range(64), 2)
                if chess.square_distance(wk, bk) <= 1:
                    continue
                used |= {wk, bk}
                b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                rem_extra = n_extra

            if bucket in (7, 8, 9):
                # Force a capture-promotion setup
                p_r = 6 if us == chess.WHITE else 1
                t_r = 7 if us == chess.WHITE else 0
                pf = rng.randint(0, 7)
                tf = pf + rng.choice([-1, 1])
                if not (0 <= tf < 8):
                    continue
                psq = chess.square(pf, p_r)
                tsq = chess.square(tf, t_r)
                if psq in used or tsq in used:
                    continue
                b.set_piece_at(psq, chess.Piece(chess.PAWN, us))
                b.set_piece_at(tsq, chess.Piece(rng.choice([chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]), them))
                used |= {psq, tsq}
                rem_extra -= 2
            elif bucket in (14, 15):
                # Force a quiet-promotion setup
                p_r = 6 if us == chess.WHITE else 1
                pf = rng.randint(0, 7)
                psq = chess.square(pf, p_r)
                if psq in used:
                    continue
                b.set_piece_at(psq, chess.Piece(chess.PAWN, us))
                used.add(psq)
                rem_extra -= 1

            ok_place = True
            for _ in range(rem_extra):
                pt = rng.choice(pts)
                col = rng.choice([chess.WHITE, chess.BLACK])
                lo, hi = (8, 56) if pt == chess.PAWN else (0, 64)
                cands = [s for s in range(lo, hi) if s not in used]
                if not cands:
                    ok_place = False
                    break
                sq = rng.choice(cands)
                b.set_piece_at(sq, chess.Piece(pt, col))
                used.add(sq)
            if not ok_place:
                continue

            if (b.status() & ~(chess.STATUS_TOO_MANY_CHECKERS | chess.STATUS_IMPOSSIBLE_CHECK)) != chess.STATUS_VALID:
                continue

            # Pick a matching legal move landing in 4-man S_4
            good_moves = []
            for mv in b.legal_moves:
                is_cap = b.is_capture(mv)
                if n_extra == 3 and not is_cap:
                    continue
                if n_extra == 2 and is_cap:
                    continue
                if bucket in (7, 8, 9) and mv.promotion is None:
                    continue
                if bucket in (12, 13) and not b.is_castling(mv):
                    continue
                if bucket in (14, 15) and mv.promotion is None:
                    continue
                good_moves.append(mv)
            if not good_moves:
                continue
            mv = rng.choice(good_moves)
            is_cast = b.is_castling(mv)
            y_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
            b.push(mv)
            assert len(b.piece_map()) == 4
            x_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
            fh.write(f"{y_fen4}\t{mv.uci()}\t{x_fen4}\n")
            if n_extra == 3:
                if mv.promotion is not None:
                    cats["cap_prom5"] += 1
                else:
                    cats["cap5"] += 1
            else:
                if is_cast:
                    cats["castle4"] += 1
                elif mv.promotion is not None:
                    cats["prom4"] += 1
                else:
                    cats["quiet4"] += 1
            written += 1

    dt = time.perf_counter() - t0
    print(f"Generated {written:,} random legal 4/5-man transitions -> {out_tsv} ({dt:.2f} s)")
    print(f"Breakdown: {cats}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-movegen", type=str)
    ap.add_argument("--gen-transitions", type=str)
    ap.add_argument("--n-transitions", type=int, default=100000)
    args = ap.parse_args()
    if args.audit_movegen:
        audit_movegen_100k(Path(args.audit_movegen))
    if args.gen_transitions:
        gen_random_transitions_100k(Path(args.gen_transitions), n_total=args.n_transitions)


if __name__ == "__main__":
    main()
