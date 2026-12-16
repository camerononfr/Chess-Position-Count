"""Fast unit test verifying solve4_nc.exe's inline Arch A-LR move generator
against python-chess 1.11.2 across ALL 30 NC families + KPvKP_EP!
Checks exact set equality of canonical outgoing quiet + quiet-promotion + EP children
(0 missing, 0 extra).
"""
import ctypes
import subprocess
import time
import chess

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

EXE = r"D:\tools\builds\solve4\solve4_nc.exe"


def fen4(b: chess.Board) -> str:
    return " ".join(b.fen(en_passant="legal").split()[:4])


def apply_psi(b: chess.Board) -> chess.Board:
    r = chess.Board.empty()
    r.turn = b.turn
    r.ep_square = (b.ep_square ^ 7) if b.ep_square is not None else None
    for sq, p in b.piece_map().items():
        r.set_piece_at(sq ^ 7, p)
    return r


def apply_phi(b: chess.Board) -> chess.Board:
    r = chess.Board.empty()
    r.turn = not b.turn
    r.ep_square = (b.ep_square ^ 56) if b.ep_square is not None else None
    for sq, p in b.piece_map().items():
        r.set_piece_at(sq ^ 56, chess.Piece(p.piece_type, not p.color))
    return r


PT_RANK = {chess.QUEEN: 0, chess.ROOK: 1, chess.BISHOP: 2, chess.KNIGHT: 3, chess.PAWN: 4}


def canon_fen4(b: chess.Board) -> str:
    """Canonical Arch A (Phi-only, NO Psi folding!) representative of a 4-man no-castling/EP board."""
    pcs = [(sq, p) for sq, p in b.piece_map().items() if p.piece_type != chess.KING]
    assert len(pcs) == 2
    do_phi = False
    if pcs[0][1].color == pcs[1][1].color:
        if pcs[0][1].color == chess.BLACK:
            do_phi = True
    else:
        w_pt = PT_RANK[pcs[0][1].piece_type if pcs[0][1].color == chess.WHITE else pcs[1][1].piece_type]
        b_pt = PT_RANK[pcs[1][1].piece_type if pcs[0][1].color == chess.WHITE else pcs[0][1].piece_type]
        if w_pt > b_pt:
            do_phi = True
        elif w_pt == b_pt and b.turn == chess.BLACK:
            do_phi = True
    c = apply_phi(b) if do_phi else b.copy()
    return fen4(c)


def main():
    t0 = time.perf_counter()
    res = subprocess.run([EXE, "--movegen-audit", "100"], capture_output=True, text=True, check=True)
    lines = [ln for ln in res.stdout.splitlines() if ln.strip()]
    total_states = 0
    total_edges = 0
    mismatches = 0
    for ln in lines:
        parts = ln.split("\t")
        f4 = parts[0]
        got = set(parts[1].split(",")) if len(parts) > 1 and parts[1] else set()
        b = chess.Board(f4 + " 0 1")
        st = b.status() & ~(chess.STATUS_IMPOSSIBLE_CHECK | chess.STATUS_TOO_MANY_CHECKERS)
        assert st == chess.STATUS_VALID, f"Invalid audited board: {f4} (status={b.status()})"
        want = set()
        for m in b.legal_moves:
            if b.is_capture(m):
                continue
            b.push(m)
            want.add(canon_fen4(b))
            b.pop()
        total_states += 1
        total_edges += len(want)
        if got != want:
            mismatches += 1
            if mismatches <= 5:
                print(f"MISMATCH on {f4}:")
                print("  missing:", sorted(want - got)[:5])
                print("  extra:  ", sorted(got - want)[:5])
    print(f"MOVEGEN_AUDIT: states={total_states}, canonical_edges={total_edges}, mismatches={mismatches} in {time.perf_counter()-t0:.2f}s")
    assert mismatches == 0, f"{mismatches} move-gen mismatches!"


if __name__ == "__main__":
    main()
