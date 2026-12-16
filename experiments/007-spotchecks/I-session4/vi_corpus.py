"""V-I (session 4), task 2(c): replay Tromp's proof-game corpus and check Lemma 1 and P along every game.

Input lines: '<FEN> legal: proof: <SAN moves>' (Texel.out.94903, Texel.out.95544). Each game is replayed from
the start position in python-chess. At every ply: L1 (per-ply decrease bound), L1g (O >= 8 - c - q), L2
(bookkeeping). At every ply where the move was a capture, a promotion or a pawn move, and at the final
position: P with the game's true promotion counts (feasibility, guards, O >= minopp, m' >= 1) and the
LB checks (Tromp and bishop-colour bounds <= true counts; covered with them). The final position is compared
with the line's FEN (placement, side to move, castling, e.p. if a legal e.p. capture exists).

Usage: python -I vi_corpus.py NPROC OUTFILE FILE [FILE ...]
"""
import sys, os, json, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
from vi_core import opp_count, classify, allowed_decrease
from vi_random import new_stats, merge, bump_max, check_position

def run_lines(args):
    tag, lines = args
    st = new_stats()
    st['fen_mismatch'] = 0
    st['san_error'] = 0
    st['final_checked'] = 0
    for ln, line in lines:
        fen, proof = line.split(' legal: proof: ')
        sans = proof.split()
        board = chess.Board()
        c = q = W = B = 0
        O = 8
        moves = []
        ok = True
        for ply, san in enumerate(sans):
            try:
                m = board.parse_san(san)
            except ValueError:
                st['san_error'] += 1
                ok = False
                break
            cat, cap, vp, prom = classify(board, m)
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
                    st['examples'].append({'src': tag, 'line': ln, 'ply': ply, 'bad': ['L1'], 'moves': ' '.join(moves)})
            c += cap
            q += vp
            if prom is not None:
                if prom == chess.WHITE:
                    W += 1
                else:
                    B += 1
            O = O2
            last = ply == len(sans) - 1
            if cap or prom is not None or board.piece_type_at(m.to_square) == chess.PAWN or last:
                check_position(board, c, q, W, B, st, f'{tag}:{ln}', moves, ply + 1)
            else:
                if O < 8 - c - q:
                    st['viol_L1g'] += 1
                if c != 32 - chess.popcount(board.occupied):
                    st['viol_L2'] += 1
        if not ok:
            continue
        st['games'] += 1
        st['final_checked'] += 1
        if W + B:
            st['games_with_prom'] += 1
        st['proms_W+B_max'] = max(st['proms_W+B_max'], W + B)
        if O == 8 - c - q:
            st['final_tight_games'] += 1
        f = fen.split()
        ep = board.fen(en_passant='legal').split()[3]
        if not (board.board_fen() == f[0] and ('w' if board.turn else 'b') == f[1]
                and board.castling_xfen() == f[2] and ep == f[3]):
            st['fen_mismatch'] += 1
            if len(st['examples']) < 20:
                st['examples'].append({'src': tag, 'line': ln, 'bad': ['fen_mismatch'], 'want': fen, 'got': board.fen(en_passant='legal')})
    return st

def main():
    nproc, out, files = int(sys.argv[1]), sys.argv[2], sys.argv[3:]
    jobs = []
    for fn in files:
        tag = os.path.basename(fn)
        buf = []
        with open(fn, encoding='utf-8', errors='replace') as fh:
            for ln, line in enumerate(fh, 1):
                line = line.rstrip('\r\n')
                if ' legal: proof: ' in line:
                    buf.append((ln, line))
                    if len(buf) == 500:
                        jobs.append((tag, buf)); buf = []
        if buf:
            jobs.append((tag, buf))
    t = time.time()
    tot = new_stats()
    tot.update({'fen_mismatch': 0, 'san_error': 0, 'final_checked': 0})
    with Pool(nproc) as pool:
        for i, st in enumerate(pool.imap_unordered(run_lines, jobs)):
            merge(tot, st)
            if (i + 1) % 20 == 0:
                print(f'{i + 1}/{len(jobs)} chunks, {tot["games"]} games, {time.time() - t:.0f}s', flush=True)
    tot['files'] = files
    tot['seconds'] = round(time.time() - t, 1)
    with open(out, 'w') as fh:
        json.dump(tot, fh, indent=1, sort_keys=True, default=dict)
    print(json.dumps({k: v for k, v in tot.items() if k != 'examples'}, indent=1, sort_keys=True, default=dict))
    print('examples:', len(tot['examples']))

if __name__ == '__main__':
    main()
