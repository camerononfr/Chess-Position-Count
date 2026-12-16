"""V-I (session 4), task 2(b2): exhaustive game trees.

(1) 'start': every legal game of up to 5 plies from the start position (4,865,609 leaves).
(2) 'seeds': 10 seed positions picked from random games (mode 'ep' of vi_random.py with seeds FIRST..FIRST+N-1
    and mode 'capture' with seeds FIRST+N..FIRST+2N-1): 3 with the most e.p. captures available, 3 with promotions
    available and P binding (minopp > 0) and as tight as possible, 2 with the most pawn x pawn captures (Lemma 1 as tight as
    possible), 2 where P is tight (O = minopp > 0); see pick_seeds. Then every legal continuation of depth 4
    (depth 3 if the root has more than 41 legal moves).
At every node: L1 (per-ply decrease bound), L1g (O >= 8 - c - q), L2 (bookkeeping); at every node whose last
move was a capture, a promotion or a pawn move, also P with the true promotion counts of the path and the LB
checks (see vi_random.check_position).

Usage: python -I vi_tree.py start NPROC OUTFILE
       python -I vi_tree.py seeds FIRST N NPROC OUTFILE
"""
import sys, os, json, random, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
from vi_core import opp_count, classify, allowed_decrease
from vi_random import new_stats, merge, bump_max, check_position, weights

def dfs(board, depth, c, q, W, B, O, path, st, tag, only=None):
    for m in (only if only is not None else list(board.legal_moves)):
        cat, cap, vp, prom = classify(board, m)
        board.push(m)
        path.append(m.uci())
        O2 = opp_count(board)
        dec = O - O2
        st['plies'] += 1
        st['cat'][cat] += 1
        st['dec_hist'][dec] += 1
        bump_max(st['cat_maxdec'], cat, dec)
        al = allowed_decrease(cap, vp)
        if al > 0 and dec == al:
            st['cat_dec_eq_allowed'][cat] += 1
        if dec > al:
            st['viol_L1'] += 1
            if len(st['examples']) < 20:
                st['examples'].append({'src': tag, 'bad': ['L1'], 'moves': ' '.join(path), 'dec': dec})
        c2, q2 = c + cap, q + vp
        W2 = W + (prom == chess.WHITE)
        B2 = B + (prom == chess.BLACK)
        if cap or prom is not None or board.piece_type_at(m.to_square) == chess.PAWN:
            check_position(board, c2, q2, W2, B2, st, tag, path, len(path))
        else:
            if O2 < 8 - c2 - q2:
                st['viol_L1g'] += 1
                if len(st['examples']) < 20:
                    st['examples'].append({'src': tag, 'bad': ['L1g'], 'moves': ' '.join(path)})
            if c2 != 32 - chess.popcount(board.occupied):
                st['viol_L2'] += 1
        if depth > 1:
            dfs(board, depth - 1, c2, q2, W2, B2, O2, path, st, tag)
        path.pop()
        board.pop()

def replay(moves):
    board = chess.Board()
    c = q = W = B = 0
    for u in moves:
        m = chess.Move.from_uci(u)
        cat, cap, vp, prom = classify(board, m)
        board.push(m)
        c += cap; q += vp
        W += prom == chess.WHITE; B += prom == chess.BLACK
    return board, c, q, W, B

def subtree(args):
    tag, moves, depth = args
    st = new_stats()
    # replay all but the last move; the last move is checked like any other tree edge
    board, c, q, W, B = replay(moves[:-1])
    O = opp_count(board)
    dfs(board, depth + 1, c, q, W, B, O, list(moves[:-1]), st, tag, only=[chess.Move.from_uci(moves[-1])])
    return st

RISK = {'ep': 5, 'PxP': 1, 'PxPiece=prom': 2, 'PxPiece=prom(under)': 2, 'push=prom': 1, 'push=prom(under)': 1}

def candidates(first, n, mode):
    """Positions along random games of the given vi_random mode, with risk features and slacks."""
    out = []
    for s in range(first, first + n):
        rng = random.Random(s)
        wts = weights(rng, mode)
        board = chess.Board()
        c = q = W = B = 0
        moves = []
        for ply in range(400):
            legal = list(board.legal_moves)
            if not legal or not board.pawns:
                break
            info = [classify(board, m) for m in legal]
            O = opp_count(board)
            if c > 0:
                cnt = {}
                for i in info:
                    cnt[i[0]] = cnt.get(i[0], 0) + 1
                wp = len(board.pieces(chess.PAWN, chess.WHITE)); bp = len(board.pieces(chess.PAWN, chess.BLACK))
                minopp = wp + W + bp + B - 8 - c
                out.append({'seed': s, 'moves': list(moves), 'nlegal': len(legal),
                            'ep': cnt.get('ep', 0), 'pxp': cnt.get('PxP', 0),
                            'prom': sum(v * (2 if 'PxPiece' in k else 1) for k, v in cnt.items() if 'prom' in k),
                            'slack1': O - (8 - c - q), 'slackP': O - max(0, minopp), 'minopp': minopp})
            k = rng.choices(range(len(legal)), weights=[wts[i[0].replace('(under)', '')] for i in info])[0]
            m = legal[k]
            _, cap, vp, prom = info[k]
            board.push(m); moves.append(m.uci())
            c += cap; q += vp; W += prom == chess.WHITE; B += prom == chess.BLACK
    return out

def pick_seeds(first, n):
    """Return list of (tag, moves, info) seed positions: 3 e.p.-rich, 3 promotion-rich, 2 pawn-capture-rich
    (each with the Lemma-1 bound as tight as possible) and 2 where condition P is tight (O = minopp > 0)."""
    ce = candidates(first, n, 'ep')
    cc = candidates(first + n, n, 'capture')
    rules = [
        ('ep', ce, lambda d: (d['ep'], -d['slack1'], d['pxp'], -d['nlegal']), 3),
        ('prom', cc + ce, lambda d: (d['prom'] > 0, d['minopp'] > 0, -d['slackP'], -d['slack1'], d['prom'], -d['nlegal']), 3),
        ('pxp', ce, lambda d: (-d['slack1'], d['pxp'], d['ep'], -d['nlegal']), 2),
        ('Ptight', cc + ce, lambda d: (d['minopp'] > 0 and d['slackP'] == 0, d['ep'] + d['pxp'] + d['prom'], -d['nlegal']), 2),
    ]
    seeds, used = [], set()
    for name, lst, key, k in rules:
        took = 0
        for d in sorted(lst, key=key, reverse=True):
            if d['seed'] in used:
                continue
            used.add(d['seed'])
            seeds.append((f"{name}-game{d['seed']}-ply{len(d['moves'])}", d['moves'],
                          {'key': [int(x) for x in key(d)], 'slack1': d['slack1'], 'slackP': d['slackP'], 'minopp': d['minopp'],
                           'ep': d['ep'], 'pxp': d['pxp'], 'prom': d['prom']}))
            took += 1
            if took == k:
                break
    return seeds

def main():
    mode = sys.argv[1]
    t = time.time()
    if mode == 'start':
        nproc, out = int(sys.argv[2]), sys.argv[3]
        root = chess.Board()
        jobs = [('start', [m.uci()], 4) for m in root.legal_moves]
        meta = {'mode': 'start', 'depth': 5}
    else:
        first, n, nproc, out = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
        seeds = pick_seeds(first, n)
        jobs = []
        meta = {'mode': 'seeds', 'first_seed': first, 'n_games': n, 'seeds': []}
        for tag, moves, info in seeds:
            board, c, q, W, B = replay(moves)
            legal = list(board.legal_moves)
            depth = 4 if len(legal) <= 41 else 3
            meta['seeds'].append({'tag': tag, 'fen': board.fen(), 'moves': ' '.join(moves), 'c': c, 'q': q, 'W': W, 'B': B,
                                  'O': opp_count(board), 'nlegal': len(legal), 'depth': depth, 'info': info})
            print(tag, board.fen(), 'c', c, 'q', q, 'O', opp_count(board), 'legal', len(legal), 'depth', depth, flush=True)
            for m in legal:
                jobs.append((tag, moves + [m.uci()], depth - 1))
    tot = new_stats()
    with Pool(nproc) as pool:
        for i, st in enumerate(pool.imap_unordered(subtree, jobs)):
            merge(tot, st)
            if (i + 1) % 50 == 0:
                print(f'{i + 1}/{len(jobs)} subtrees, {tot["plies"]} nodes, viol L1 {tot["viol_L1"]} P {tot["viol_P"]}, {time.time() - t:.0f}s', flush=True)
    tot.update(meta)
    tot['seconds'] = round(time.time() - t, 1)
    with open(out, 'w') as fh:
        json.dump(tot, fh, indent=1, sort_keys=True, default=dict)
    print(json.dumps({k: v for k, v in tot.items() if k not in ('examples',)}, indent=1, sort_keys=True, default=dict))
    print('examples:', len(tot['examples']))

if __name__ == '__main__':
    main()
