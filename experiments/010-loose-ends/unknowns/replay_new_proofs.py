"""Replay texel proof games (lines 'FEN legal: proof: SAN...') in python-chess from the start position
and check the final 4-field FEN. Usage: python -I replay_new_proofs.py <texel_out_file>"""
import sys
import chess

ok = bad = 0
for line in open(sys.argv[1], encoding='utf-8'):
    p = line.split()
    if len(p) < 8 or p[6] != 'legal:':
        continue
    goal = ' '.join(p[:4])
    assert p[7] == 'proof:'
    board = chess.Board()
    try:
        for san in p[8:]:
            board.push_san(san)  # raises on an illegal or ambiguous move
        got = ' '.join(board.fen(en_passant='legal').split()[:4])
        if got == goal:
            ok += 1
            print(f'OK   {len(p) - 8:4d} plies  {goal}')
        else:
            bad += 1
            print(f'BAD  final {got} != goal {goal}')
    except Exception as e:  # noqa: BLE001
        bad += 1
        print(f'BAD  {goal}: {e}')
print(f'replayed OK: {ok}, failed: {bad}; python-chess {chess.__version__}')
