"""Session 6 spot check of C24 (D1(3) = 3,888,250): recompute four of the ten no-castling cells with my own code.

Independent of session 5's solve3.cpp / build_proofs.py and of V-K2's code: python-chess 1.11.2 is the move
generator; predecessors come from experiments/018-big-run/retro.py (written in session 6, completeness tested in
retro_completeness.py). Session 5's proof games are used only as certificates, and each one used is replayed here.

Per cell (material K+X vs K, X owned by `owner`), both sides to move:
  U  = static universe: kings not adjacent, X not on a king, a pawn not on rank 1/8, the side not to move not in check;
  C  = forward closure, inside the cell (no captures, no promotions), from session 5's seeds in this cell, each
       certified by replaying its proof game here; extended by positions whose predecessor is a reachable K+P vs K
       position of the same owner (a promotion; the KP cell must be run first, it saves its reachable set);
  for P in U \\ C: no predecessor at all -> unreachable (1 ply); otherwise, if session 5 has a proof game for P that
       replays here -> reachable, and its forward closure is added; what is left: if every predecessor Y has no
       predecessor itself -> unreachable (2 ply); else UNSETTLED (reported).
Prints per cell: |U|, reachable, 1-ply and 2-ply unreachable, unsettled, split owner-to-move / opponent-to-move, to
compare with the C24 table. Usage: python -I c24_cells.py <cell> (cells: KBw KNb KPw KRw)
"""
import sys, os, json, time, collections
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), '018-big-run'))
import retro  # noqa: E402

PROOFS = os.path.join(os.path.dirname(HERE), '023-exact-3man-count', 'proof_games_3man.jsonl')
KP_REACH = os.path.join(os.environ.get('S6_SCRATCH', 'D:/tools/tmp/s6'), 'c24_KP{}_reach.txt')
CELLS = {'KBw': (chess.BISHOP, chess.WHITE), 'KNb': (chess.KNIGHT, chess.BLACK),
         'KPw': (chess.PAWN, chess.WHITE), 'KRw': (chess.ROOK, chess.WHITE)}
# C24 table (experiments/023-exact-3man-count/README.md): static otm/opp, 1-ply otm/opp, 2-ply otm/opp, reachable otm/opp
EXPECT = {'KBw': ((193284, 223944), (16, 724), (6, 0), (193262, 223220)),
          'KNb': ((205496, 223944), (16, 0), (0, 0), (205480, 223944)),
          'KPw': ((163328, 168024), (8, 780), (0, 0), (163320, 167244)),
          'KRw': ((175168, 223944), (0, 6), (0, 0), (175168, 223938))}


def key(b):
    return b.board_fen() + (' w' if b.turn == chess.WHITE else ' b')


def board(k):
    return chess.Board(k + ' - - 0 1')


def in_cell(b, pt, owner):
    return (len(b.piece_map()) == 3 and len(b.pieces(pt, owner)) == 1)


def universe(pt, owner):
    U = set()
    for wk in range(64):
        for bk in range(64):
            if chess.square_distance(wk, bk) <= 1:
                continue
            for x in range(64):
                if x in (wk, bk) or (pt == chess.PAWN and chess.square_rank(x) in (0, 7)):
                    continue
                b = chess.Board(None)
                b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
                b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                b.set_piece_at(x, chess.Piece(pt, owner))
                for turn in (chess.WHITE, chess.BLACK):
                    b.turn = turn
                    if not b.was_into_check():      # the side not to move is not in check
                        U.add(key(b))
    return U


def closure(starts, U, pt, owner, C):
    todo = [s for s in starts if s not in C]
    C.update(todo)
    while todo:
        k = todo.pop()
        b = board(k)
        for mv in b.legal_moves:
            if b.is_capture(mv) or mv.promotion:
                continue
            b.push(mv)
            k2 = key(b)
            b.pop()
            if k2 not in C:
                assert k2 in U, (k, mv.uci(), k2)
                C.add(k2)
                todo.append(k2)


def replay(game):
    b = chess.Board()
    for u in game['uci']:
        b.push(b.parse_uci(u))      # parse_uci raises on an illegal move
    return b


def main(cell):
    pt, owner = CELLS[cell]
    t0 = time.time()
    U = universe(pt, owner)
    otm = lambda k: (k.endswith(' w')) == (owner == chess.WHITE)  # noqa: E731
    print(f'{cell}: |U| = {len(U)} (owner to move {sum(1 for k in U if otm(k))}, opponent {sum(1 for k in U if not otm(k))})'
          f'  [{time.time() - t0:.0f} s]', flush=True)
    games = [json.loads(l) for l in open(PROOFS, encoding='utf-8')]
    by_target = {}
    for g in games:
        b4 = g['fen'].split()
        by_target.setdefault(b4[0] + ' ' + b4[1], []).append(g)
    seeds, replayed = [], 0
    for g in games:
        if g['kind'] != 'nc_seed':
            continue
        k = ' '.join(g['fen'].split()[:2])
        if k in U:
            b = replay(g)
            assert key(b) == k and b.castling_rights == 0 and b.ep_square is None, (g['tag'], retro.fen4(b), g['fen'])
            seeds.append(k)
            replayed += 1
    print(f'  seeds in this cell (proof games replayed here): {len(seeds)} {seeds}', flush=True)
    C = set()
    closure(seeds, U, pt, owner, C)
    print(f'  closure from seeds: {len(C)}  [{time.time() - t0:.0f} s]', flush=True)
    rest = sorted(U - C)
    preds = {}
    for k in rest:
        preds[k] = [(retro.fen4(y), m.uci()) for y, m in retro.predecessors(board(k))]
    u1 = [k for k in rest if not preds[k]]
    cert = []
    for k in rest:
        if preds[k] and k in by_target:
            for g in by_target[k]:
                b = replay(g)
                if key(b) == k and b.castling_rights == 0:
                    cert.append(k)
                    replayed += 1
                    break
    closure(cert, U, pt, owner, C)
    # promotions: a predecessor that is a reachable K+P vs K position of the same owner (computed by this script's
    # run on that cell, saved to KP_REACH) certifies P; then close again
    promo_cert = []
    kp_file = KP_REACH.format('w' if owner == chess.WHITE else 'b')
    if pt != chess.PAWN and os.path.exists(kp_file):
        kp = set(open(kp_file, encoding='utf-8').read().splitlines())
        for k in rest:
            if k in C or not preds[k]:
                continue
            for y, u in preds[k]:
                yb = chess.Board(y + ' 0 1')
                if len(yb.piece_map()) == 3 and key(yb) in kp and yb.castling_rights == 0:
                    promo_cert.append(k)
                    break
        closure(promo_cert, U, pt, owner, C)
    print(f'  certified via a promotion from a reachable KP position: {len(promo_cert)} (KP file: '
          f'{os.path.exists(kp_file)})')
    left = [k for k in rest if k not in C and preds[k]]
    u2, unsettled = [], []
    for k in left:
        ys = preds[k]
        if all(not retro.predecessors(chess.Board(y + ' 0 1')) for y, _ in ys):
            u2.append(k)
        else:
            unsettled.append(k)
    reach = C
    split = lambda S: (sum(1 for k in S if otm(k)), sum(1 for k in S if not otm(k)))  # noqa: E731
    got = (split(U), split(u1), split(u2), split(reach))
    print(f'  GAP certified by session-5 proof games (replayed here): {len(cert)}; closure now {len(C)}')
    print(f'  static (otm, opp)        {got[0]}   C24 {EXPECT[cell][0]}')
    print(f'  1-ply unreachable        {got[1]}   C24 {EXPECT[cell][1]}')
    print(f'  2-ply unreachable        {got[2]}   C24 {EXPECT[cell][2]}')
    print(f'  reachable                {got[3]}   C24 {EXPECT[cell][3]}')
    print(f'  unsettled                {split(unsettled)}  {unsettled[:10]}')
    print(f'  proof games replayed here: {replayed}')
    tot = len(reach) + len(u1) + len(u2) + len(unsettled)
    print(f'  partition check: {len(reach)} + {len(u1)} + {len(u2)} + {len(unsettled)} = {tot} vs |U| {len(U)}')
    ok = got == EXPECT[cell] and not unsettled and tot == len(U)
    print(f'  CELL {cell}: {"MATCHES C24" if ok else "MISMATCH"}  [{time.time() - t0:.0f} s]')
    if pt == chess.PAWN:
        with open(KP_REACH.format('w' if owner == chess.WHITE else 'b'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(sorted(reach)) + '\n')
    with open(os.path.join(HERE, f'c24_{cell}_lists.json'), 'w', encoding='utf-8') as f:
        json.dump({'u1': u1, 'u2': u2, 'u2_preds': {k: preds[k] for k in u2}, 'gap_certified': cert,
                   'unsettled': unsettled}, f, indent=0)


if __name__ == '__main__':
    main(sys.argv[1])
