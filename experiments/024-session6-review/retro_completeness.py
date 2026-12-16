"""Session 6: completeness test of experiments/018-big-run/retro.py on real game transitions.

Plays random legal games (python-chess), biased towards captures, promotions, e.p. and castling, and checks for every
ply Y --move--> P that (fen4(Y), move) is among retro.predecessors(P). Also checks that every returned (Y', m')
really gives P (soundness, re-checked here independently of retro.py's own check) and that no returned Y' repeats.
Usage: python -I retro_completeness.py <n_games> <seed>
"""
import sys, os, random, time, collections
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), '018-big-run'))
import retro  # noqa: E402


def f4(b):
    return ' '.join(b.fen(en_passant='legal').split()[:4])


def pick(b, rng):
    ms = list(b.legal_moves)
    special = [m for m in ms if b.is_castling(m) or b.is_en_passant(m) or m.promotion]
    caps = [m for m in ms if b.is_capture(m)]
    dbl = [m for m in ms if b.piece_type_at(m.from_square) == chess.PAWN and abs(m.to_square - m.from_square) == 16]
    r = rng.random()
    if special and r < 0.6:
        return rng.choice(special)
    if dbl and r < 0.75:
        return rng.choice(dbl)
    if caps and r < 0.9:
        return rng.choice(caps)
    return rng.choice(ms)


def main(n_games, seed):
    rng = random.Random(seed)
    t0 = time.time()
    stats = collections.Counter()
    fails = []
    for g in range(n_games):
        b = chess.Board()
        for ply in range(rng.randint(20, 300)):
            if b.is_game_over():
                break
            m = pick(b, rng)
            y4 = f4(b)
            kind = ('castle' if b.is_castling(m) else 'ep' if b.is_en_passant(m) else
                    'promo-cap' if m.promotion and b.is_capture(m) else 'promo' if m.promotion else
                    'capture' if b.is_capture(m) else 'quiet')
            y_had_ep = ' -' != (' ' + y4.split()[3])
            b.push(m)
            preds = retro.predecessors(b)
            got = {(retro.fen4(y), mv.uci()) for y, mv in preds}
            stats['transitions'] += 1
            stats[kind] += 1
            if y_had_ep:
                stats['Y_with_ep'] += 1
            if y4.split()[2] != f4(b).split()[2]:
                stats['rights_lost'] += 1
            if len(got) != len(preds):
                fails.append(('duplicate', f4(b)))
            if (y4, m.uci()) not in got:
                fails.append(('missing', y4, m.uci(), f4(b)))
            for y, mv in preds:
                z = y.copy()
                z.push(mv)
                if f4(z) != f4(b):
                    fails.append(('unsound', retro.fen4(y), mv.uci(), f4(b)))
            stats['preds_checked'] += len(preds)
        if (g + 1) % 200 == 0:
            print(f'  {g + 1} games, {stats["transitions"]} transitions, {len(fails)} failures [{time.time() - t0:.0f} s]',
                  flush=True)
    print(dict(stats))
    print(f'failures: {len(fails)}', fails[:10])
    print('RESULT:', 'PASS' if not fails else 'FAIL', f'[{time.time() - t0:.0f} s]')


if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]))
