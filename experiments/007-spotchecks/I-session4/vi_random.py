"""V-I (session 4), task 2(a)/(b1): random legal games biased towards captures, promotions and en passant.

For every ply of every game:
  L1  per-ply decrease O_before - O_after <= allowed (0 non-capture; 1 capture of a piece; 2 capture of a pawn)
  L1g O_t >= 8 - c_t - q_t
  L2  bookkeeping: c_t = 32 - #men; q_t = 16 - wp - bp - W - B
  P   with the game's TRUE promotion counts W, B: army feasibility, both guards, O >= minopp, and Tromp's
      multiplicity m' >= 1 (e.p. tables of e7882b7), plus consistency (m' >= 1) == (F and G and O >= minopp)
  LB  Tromp's and the bishop-colour material bounds are <= the true counts, and the position is covered with them
Mode 'allmoves' (task 2b): additionally, at every visited position, EVERY legal move is pushed and the per-ply
bound L1 checked for it (so every e.p. capture / capture-promotion available anywhere is tested).

Usage: python -I vi_random.py MODE FIRST_SEED NGAMES NPROC OUTFILE
  MODE = capture | ep | allmoves   (sampler bias; see weights())
Each game g uses random.Random(FIRST_SEED + g). Replay: same seed and mode -> same game.
"""
import sys, os, json, random, time
from collections import defaultdict
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
from vi_core import opp_count, classify, allowed_decrease, tromp_cover, prom_lb

MAXPLY = 400

def weights(rng, mode):
    if mode in ('capture',) and rng.random() < 0.1:
        return defaultdict(lambda: 1.0)  # 10% unbiased games
    w = {
        'push=prom': rng.choice([20, 100, 1000]), 'PxPiece=prom': rng.choice([20, 100, 1000]),
        'ep': rng.choice([20, 100, 1000]), 'PxP': rng.choice([5, 20, 100]), 'PxPiece': rng.choice([5, 20, 100]),
        'piecexP': rng.choice([1, 5, 20]), 'piecexPiece': rng.choice([1, 5, 20]),
        'push2': rng.choice([1, 3, 10]), 'push1': rng.choice([1, 3, 10]), 'piece': 1.0, 'castle': rng.choice([1, 10]),
    }
    if mode in ('ep', 'allmoves'):
        # e.p. hunting: always take e.p.; prefer double pushes; keep pawns alive longer (fewer piece x pawn)
        w.update({'ep': 1e6, 'push2': rng.choice([20, 100]), 'PxP': rng.choice([2, 10, 50]), 'piecexP': rng.choice([0.2, 1, 5])})
    d = defaultdict(lambda: 1.0)
    d.update(w)
    return d

def new_stats():
    return {'games': 0, 'plies': 0, 'cat': defaultdict(int), 'cat_maxdec': {}, 'cat_dec_eq_allowed': defaultdict(int),
            'dec_hist': defaultdict(int), 'viol_L1': 0, 'viol_L1g': 0, 'viol_L2': 0, 'viol_P': 0, 'viol_cons': 0,
            'viol_LBvalid': 0, 'viol_LBcover': 0, 'viol_minopp_identity': 0, 'tight_L1g_c>0': 0, 'P_binding': 0, 'P_tight': 0, 'ep_positions': 0,
            'ep_tight': 0, 'table_filtered': 0, 'proms_W+B_max': 0, 'games_with_prom': 0, 'final_tight_games': 0,
            'allmoves_checked': 0, 'allmoves_cat': defaultdict(int), 'allmoves_maxdec': {}, 'examples': []}

def bump_max(d, k, v):
    if k not in d or v > d[k]:
        d[k] = v

def check_position(board, c, q, W, B, st, seed, moves, ply):
    """L1g, L2, P, LB checks on a position reached by the game prefix."""
    O = opp_count(board)
    bad = []
    if O < 8 - c - q:
        st['viol_L1g'] += 1; bad.append('L1g')
    if c > 0 and O == 8 - c - q:
        st['tight_L1g_c>0'] += 1
    wp = len(board.pieces(chess.PAWN, chess.WHITE)); bp = len(board.pieces(chess.PAWN, chess.BLACK))
    if c != 32 - chess.popcount(board.occupied) or q != 16 - wp - bp - W - B:
        st['viol_L2'] += 1; bad.append('L2')
    r = tromp_cover(board, W, B)
    okP = r['feasible'] and r['guards'] and r['O'] >= r['minopp'] and r['m'] >= 1
    if not okP:
        st['viol_P'] += 1; bad.append('P')
    if r['minopp'] != max(0, (wp + W) + (bp + B) - 8 - c):   # proof.md: minopp = (wp+W)+(bp+B)-8-c, e.p. pawns included
        st['viol_minopp_identity'] += 1; bad.append('minopp-identity')
    if (r['m'] >= 1) != (r['feasible'] and r['guards'] and r['O'] >= r['minopp']):
        st['viol_cons'] += 1; bad.append('cons')
    if r['minopp'] > 0:
        st['P_binding'] += 1
        if r['O'] == r['minopp']:
            st['P_tight'] += 1
    if r['fixp']:
        st['ep_positions'] += 1
        if r['minopp'] > 0 and r['O'] == r['minopp']:
            st['ep_tight'] += 1
    if r['table_filtered']:
        st['table_filtered'] += 1
    for rule in ('tromp', 'colour'):
        Wl, Bl = prom_lb(board, chess.WHITE, rule), prom_lb(board, chess.BLACK, rule)
        if Wl > W or Bl > B:
            st['viol_LBvalid'] += 1; bad.append('LBvalid-' + rule)
        if tromp_cover(board, Wl, Bl)['m'] < 1:
            st['viol_LBcover'] += 1; bad.append('LBcover-' + rule)
    if bad and len(st['examples']) < 20:
        st['examples'].append({'seed': seed, 'ply': ply, 'bad': bad, 'fen': board.fen(), 'moves': ' '.join(moves),
                               'c': c, 'q': q, 'W': W, 'B': B, 'tromp': r})
    return O

def play(seed, mode, st):
    rng = random.Random(seed)
    wts = weights(rng, mode)
    board = chess.Board()
    c = q = W = B = 0
    moves = []
    O = opp_count(board)
    assert O == 8
    allm = mode == 'allmoves'
    for ply in range(MAXPLY):
        legal = list(board.legal_moves)
        if not legal:
            break
        info = [classify(board, m) for m in legal]
        if allm:
            for m, (cat, cap, vp, prom) in zip(legal, info):
                board.push(m)
                dec = O - opp_count(board)
                board.pop()
                st['allmoves_checked'] += 1
                st['allmoves_cat'][cat] += 1
                bump_max(st['allmoves_maxdec'], cat, dec)
                if dec > allowed_decrease(cap, vp):
                    st['viol_L1'] += 1
                    if len(st['examples']) < 20:
                        st['examples'].append({'seed': seed, 'ply': ply, 'bad': ['L1-allmoves'], 'fen': board.fen(),
                                               'moves': ' '.join(moves), 'tested': m.uci(), 'dec': dec})
        k = rng.choices(range(len(legal)), weights=[wts[i[0].replace('(under)', '')] for i in info])[0]
        m = legal[k]
        cat, cap, vp, prom = info[k]
        board.push(m)
        moves.append(m.uci())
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
                st['examples'].append({'seed': seed, 'ply': ply, 'bad': ['L1'], 'fen': board.fen(), 'moves': ' '.join(moves), 'dec': dec})
        c += cap
        q += vp
        if prom is not None:
            if prom == chess.WHITE:
                W += 1
            else:
                B += 1
        O = check_position(board, c, q, W, B, st, seed, moves, ply + 1)
        assert O == O2
        if not board.pawns:
            break
    st['games'] += 1
    if W + B:
        st['games_with_prom'] += 1
    st['proms_W+B_max'] = max(st['proms_W+B_max'], W + B)
    if O == 8 - c - q:
        st['final_tight_games'] += 1

def run_chunk(args):
    mode, s0, n = args
    st = new_stats()
    for s in range(s0, s0 + n):
        play(s, mode, st)
    return st

def merge(a, b):
    for k, v in b.items():
        if k == 'examples':
            a[k] = (a[k] + v)[:20]
        elif k in ('cat_maxdec', 'allmoves_maxdec'):
            for kk, vv in v.items():
                bump_max(a[k], kk, vv)
        elif k == 'proms_W+B_max':
            a[k] = max(a[k], v)
        elif isinstance(v, dict):
            for kk, vv in v.items():
                a[k][kk] += vv
        else:
            a[k] += v
    return a

def main():
    mode, s0, n, nproc, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    chunk = 200 if mode == 'allmoves' else 500
    jobs = [(mode, s, min(chunk, s0 + n - s)) for s in range(s0, s0 + n, chunk)]
    t = time.time()
    tot = new_stats()
    with Pool(nproc) as pool:
        for i, st in enumerate(pool.imap_unordered(run_chunk, jobs)):
            merge(tot, st)
            if (i + 1) % 20 == 0:
                print(f'{i + 1}/{len(jobs)} chunks, {tot["games"]} games, {tot["plies"]} plies, '
                      f'viol L1 {tot["viol_L1"]} L1g {tot["viol_L1g"]} P {tot["viol_P"]}, {time.time() - t:.0f}s', flush=True)
    tot['mode'] = mode; tot['first_seed'] = s0; tot['ngames_requested'] = n; tot['seconds'] = round(time.time() - t, 1)
    tot['python_chess'] = chess.__version__
    with open(out, 'w') as fh:
        json.dump(tot, fh, indent=1, sort_keys=True, default=dict)
    print(json.dumps({k: v for k, v in tot.items() if k != 'examples'}, indent=1, sort_keys=True, default=dict))
    print('examples:', len(tot['examples']))

if __name__ == '__main__':
    main()
