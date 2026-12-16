"""Replay the pos-13 control proofs in python-chess and report the g/h pawn history (config (*) of the proof)."""
import glob, os, re, chess
for k in ('bish_e2', 'bish_f1', 'bish_d1', 'orig_h3'):
    f = sorted(glob.glob(f'{k}/out*'), key=lambda p: int(re.sub(r'\D', '', os.path.basename(p))))[-1]
    line = open(f).read().strip()
    p = line.split()
    goal = ' '.join(p[:4])
    if p[6] != 'legal:':
        print(f'{k}: {p[6]} (no proof)  last pass {os.path.basename(f)}: {" ".join(p[6:9])}')
        continue
    b = chess.Board()
    sans = p[8:]
    hist = []
    for san in sans:
        m = b.parse_san(san)
        pc = b.piece_at(m.from_square)
        if pc.piece_type == chess.PAWN and chess.square_file(m.from_square) in (6, 7):
            hist.append(f'{"w" if pc.color else "b"}:{san}')
        b.push(m)
    got = ' '.join(b.fen(en_passant='legal').split()[:4])
    print(f'{k}: replay {"OK" if got == goal else "BAD " + got} ({len(sans)} plies); g/h-file pawn moves: {" ".join(hist)}')
