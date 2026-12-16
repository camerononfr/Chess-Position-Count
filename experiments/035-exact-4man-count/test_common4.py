"""Fast unit test harness for common4.hpp against python-chess 1.11.2 (< 2s, 1 thread).
Generates diverse legal 4-man and 5-man transitions (quiet, captures, promotions,
capture-promotions, EP captures, double pushes with/without EP, castling O-O/O-O-O,
castling-preserving moves) and verifies common4::enumerate_1ply_preds finds EVERY ONE
with 0 misses!
"""
import ctypes
import random
import subprocess
import sys
import time
import chess

# Low priority
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

EXE = r"D:\tools\builds\solve4\test_common4.exe"


def fen4(b: chess.Board) -> str:
    return " ".join(b.fen(en_passant="legal").split()[:4])


def is_c1_board(b: chess.Board) -> bool:
    for bsq, psq, col in (
        (chess.A1, chess.B2, chess.WHITE),
        (chess.H1, chess.G2, chess.WHITE),
        (chess.A8, chess.B7, chess.BLACK),
        (chess.H8, chess.G7, chess.BLACK),
    ):
        if b.piece_at(bsq) == chess.Piece(chess.BISHOP, col) and b.piece_at(psq) == chess.Piece(chess.PAWN, col):
            return True
    return False


def violates_castling_stm(b: chess.Board) -> bool:
    last = not b.turn
    mask = (chess.BB_H1 | chess.BB_A1) if last == chess.WHITE else (chess.BB_H8 | chess.BB_A8)
    my_cr = b.castling_rights & mask
    if not my_cr:
        return False
    hr_p = 1 if last == chess.WHITE else 6
    ksq = chess.E1 if last == chess.WHITE else chess.E8
    krsq = chess.H1 if last == chess.WHITE else chess.H8
    qrsq = chess.A1 if last == chess.WHITE else chess.A8
    kbit = chess.BB_H1 if last == chess.WHITE else chess.BB_H8
    qbit = chess.BB_A1 if last == chess.WHITE else chess.BB_A8
    for sq, p in b.piece_map().items():
        if p.color != last:
            continue
        if p.piece_type == chess.KING and sq == ksq:
            continue
        if p.piece_type == chess.ROOK:
            if (my_cr & kbit) and sq == krsq:
                continue
            if (my_cr & qbit) and sq == qrsq:
                continue
            return False
        if p.piece_type == chess.PAWN and chess.square_rank(sq) == hr_p:
            continue
        return False
    return True


def main():
    t0 = time.perf_counter()
    # 1. Run internal C++ tests (all 30 NC static counts, EP, C1, sym roundtrips, 10 witnesses)
    r1 = subprocess.run([EXE], capture_output=True, text=True, check=False)
    print(r1.stdout.strip())
    if r1.stderr.strip():
        print("STDERR:", r1.stderr.strip())
    assert r1.returncode == 0, "Internal C++ tests failed!"

    # 2. Generate 10,000+ diverse legal transitions in python-chess and test retro completeness!
    rng = random.Random(20261206)
    lines = []
    counts = {
        "quiet": 0, "capture": 0, "prom_q": 0, "prom_cap": 0,
        "ep_cap": 0, "dp_ep": 0, "dp_noep": 0, "castle": 0, "keep_cr": 0,
    }

    # (a) Explicit edge-case transitions: castling, EP, cap-prom, double-push
    # Random 4-man & 5-man boards with bias toward pawns on rank 2/7/4/5 and castling
    pts = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
    for trial in range(4500):
        b = chess.Board.empty()
        mode = trial % 9
        if mode == 0:
            # Castling positions (4-man & 5-man)
            white_cr = (trial % 2 == 0)
            ks = ((trial // 2) % 2 == 0)
            ok = chess.E1 if white_cr else chess.E8
            orr = (chess.H1 if ks else chess.A1) if white_cr else (chess.H8 if ks else chess.A8)
            b.set_piece_at(ok, chess.Piece(chess.KING, white_cr))
            b.set_piece_at(orr, chess.Piece(chess.ROOK, white_cr))
            b.castling_rights = (chess.BB_H1 if ks else chess.BB_A1) if white_cr else (chess.BB_H8 if ks else chess.BB_A8)
            used = {ok, orr}
            ek = rng.choice([s for s in range(64) if s not in used and chess.square_distance(s, ok) > 1])
            b.set_piece_at(ek, chess.Piece(chess.KING, not white_cr))
            used.add(ek)
            for _ in range(rng.choice([1, 2])):
                pt = rng.choice(pts)
                col = rng.choice([True, False])
                cands = [s for s in range(64) if s not in used and (pt != chess.PAWN or 1 <= chess.square_rank(s) <= 6)]
                s = rng.choice(cands)
                b.set_piece_at(s, chess.Piece(pt, col))
                used.add(s)
            b.turn = rng.choice([True, False])
        elif mode == 1:
            # EP capture position (5-man -> 4-man)
            white_mv = (trial % 2 == 0)
            f = rng.randrange(8)
            df = rng.choice([-1, 1])
            wf = f + df
            if not (0 <= wf < 8):
                wf = f - df
            r_cur = 4 if white_mv else 3
            r_ep = 5 if white_mv else 2
            r_orig = 6 if white_mv else 1
            b.set_piece_at(chess.square(wf, r_cur), chess.Piece(chess.PAWN, white_mv))
            b.set_piece_at(chess.square(f, r_cur), chess.Piece(chess.PAWN, not white_mv))
            used = {chess.square(wf, r_cur), chess.square(f, r_cur), chess.square(f, r_ep), chess.square(f, r_orig)}
            wk = rng.choice([s for s in range(64) if s not in used])
            used.add(wk)
            bk = rng.choice([s for s in range(64) if s not in used and chess.square_distance(s, wk) > 1])
            used.add(bk)
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            if rng.random() < 0.7:
                pt = rng.choice(pts)
                col = rng.choice([True, False])
                cands = [s for s in range(64) if s not in used and (pt != chess.PAWN or 1 <= chess.square_rank(s) <= 6)]
                b.set_piece_at(rng.choice(cands), chess.Piece(pt, col))
            b.turn = white_mv
            b.ep_square = chess.square(f, r_ep)
            # Check pre-push z is valid and non-C1
            z = b.copy()
            z.ep_square = None
            z.turn = not white_mv
            z.remove_piece_at(chess.square(f, r_cur))
            z.set_piece_at(chess.square(f, r_orig), chess.Piece(chess.PAWN, not white_mv))
            if not z.is_valid() or is_c1_board(z):
                continue
        elif mode == 2:
            # Double push test (KPvKP and 5-man with pawn on rank 2/7)
            wk, bk = rng.sample(range(64), 2)
            if chess.square_distance(wk, bk) <= 1:
                continue
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            used = {wk, bk}
            f = rng.randrange(8)
            wp = chess.square(f, 1)
            if wp in used:
                continue
            b.set_piece_at(wp, chess.Piece(chess.PAWN, chess.WHITE))
            used.add(wp)
            # Place a Black pawn adjacent on rank 4 half the time
            bf = f + rng.choice([-1, 1])
            if 0 <= bf < 8 and chess.square(bf, 3) not in used and rng.random() < 0.7:
                bp = chess.square(bf, 3)
            else:
                bp = rng.choice([s for s in range(8, 56) if s not in used])
            b.set_piece_at(bp, chess.Piece(chess.PAWN, chess.BLACK))
            used.add(bp)
            if rng.random() < 0.4:
                pt = rng.choice(pts)
                cands = [s for s in range(64) if s not in used and (pt != chess.PAWN or 1 <= chess.square_rank(s) <= 6)]
                b.set_piece_at(rng.choice(cands), chess.Piece(pt, rng.choice([True, False])))
            b.turn = chess.WHITE
        elif mode == 3:
            # Promotion & capture-promotion test
            wk, bk = rng.sample(range(64), 2)
            if chess.square_distance(wk, bk) <= 1:
                continue
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            used = {wk, bk}
            w_turn = (trial % 2 == 0)
            f = rng.randrange(8)
            psq = chess.square(f, 6 if w_turn else 1)
            if psq in used:
                continue
            b.set_piece_at(psq, chess.Piece(chess.PAWN, w_turn))
            used.add(psq)
            # Optionally put enemy piece on promotion diagonal
            df = rng.choice([-1, 1])
            if 0 <= f + df < 8 and rng.random() < 0.7:
                tsq = chess.square(f + df, 7 if w_turn else 0)
                if tsq not in used:
                    b.set_piece_at(tsq, chess.Piece(rng.choice([chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]), not w_turn))
                    used.add(tsq)
            if len(used) < 5:
                pt = rng.choice(pts)
                cands = [s for s in range(64) if s not in used and (pt != chess.PAWN or 1 <= chess.square_rank(s) <= 6)]
                b.set_piece_at(rng.choice(cands), chess.Piece(pt, rng.choice([True, False])))
            b.turn = w_turn
        else:
            # General 4-man & 5-man boards
            wk, bk = rng.sample(range(64), 2)
            if chess.square_distance(wk, bk) <= 1:
                continue
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            used = {wk, bk}
            for _ in range(rng.choice([2, 3])):
                pt = rng.choice(pts)
                col = rng.choice([True, False])
                cands = [s for s in range(64) if s not in used and (pt != chess.PAWN or 1 <= chess.square_rank(s) <= 6)]
                s = rng.choice(cands)
                b.set_piece_at(s, chess.Piece(pt, col))
                used.add(s)
            b.turn = rng.choice([True, False])

        if not b.is_valid() or is_c1_board(b) or violates_castling_stm(b):
            continue
        if b.ep_square is not None and not b.has_legal_en_passant():
            continue

        y_f4 = fen4(b)
        mvs = list(b.legal_moves)
        if not mvs:
            continue
        # Sample up to 3 interesting moves (always prioritize special moves!)
        special = [m for m in mvs if b.is_en_passant(m) or b.is_castling(m) or m.promotion is not None or b.is_capture(m)]
        chosen = special[:3]
        if len(chosen) < 3:
            chosen += rng.sample(mvs, min(3 - len(chosen), len(mvs)))
        for m in chosen:
            is_ep = b.is_en_passant(m)
            is_cas = b.is_castling(m)
            is_cap = b.is_capture(m)
            is_dp = (b.piece_at(m.from_square).piece_type == chess.PAWN and abs(m.from_square - m.to_square) == 16)
            b.push(m)
            x_f4 = fen4(b)
            has_ep_after = b.has_legal_en_passant()
            kept_cr = bool(b.castling_rights)
            b.pop()

            if is_ep: counts["ep_cap"] += 1
            elif is_cas: counts["castle"] += 1
            elif m.promotion is not None and is_cap: counts["prom_cap"] += 1
            elif m.promotion is not None: counts["prom_q"] += 1
            elif is_dp and has_ep_after: counts["dp_ep"] += 1
            elif is_dp: counts["dp_noep"] += 1
            elif is_cap: counts["capture"] += 1
            else: counts["quiet"] += 1
            if kept_cr: counts["keep_cr"] += 1

            lines.append(f"{y_f4}\t{m.uci()}\t{x_f4}")

    payload = "\n".join(lines) + "\n"
    r2 = subprocess.run([EXE, "--retro-stream"], input=payload, capture_output=True, text=True, check=False)
    print(r2.stdout.strip())
    if r2.stderr.strip():
        print("STDERR:", r2.stderr.strip())
    print("Transition coverage:", counts)
    assert r2.returncode == 0, "Retro stream check failed!"
    print(f"ALL COMMON4 UNIT TESTS PASSED in {time.perf_counter() - t0:.2f}s!")


if __name__ == "__main__":
    main()
