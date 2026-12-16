"""V-M: why did vm_fallback_inject.py's honest scenario S1 solve only 34 of 60 goals? Regenerates the SAME 60 random
games (same seed and the same sequence of random calls) and, for each goal P, finds the index of the true
(predecessor, move) in retro.predecessors(P): beyond the fb_max_preds = 48 cap -> a cap effect (efficiency);
absent -> a completeness bug of retro.py.
Usage: python -I vm_fallback_s1_diagnose.py
"""
import sys, os, random
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), '018-big-run'))
import retro  # noqa: E402


def f4(b):
    return ' '.join(b.fen(en_passant='legal').split()[:4])


def main():
    rng = random.Random(20261205)
    idxs, npreds, absent = [], [], 0
    for g in range(60):
        b = chess.Board()
        sans = []
        for _ in range(rng.randrange(6, 80)):
            ms = list(b.legal_moves)
            if not ms:
                break
            caps = [m for m in ms if b.is_capture(m) or b.is_castling(m) or m.promotion]
            m = rng.choice(caps) if caps and rng.random() < 0.5 else rng.choice(ms)
            sans.append(b.san(m))
            b.push(m)
        if len(sans) < 3:
            continue
        y = chess.Board()
        for s in sans[:-1]:
            y.push_san(s)
        last = y.parse_san(sans[-1])
        preds = retro.predecessors(b)
        keys = [(retro.fen4(yy), m.uci()) for yy, m in preds]
        k = (f4(y), last.uci())
        if k in keys:
            idxs.append(keys.index(k))
        else:
            absent += 1
            print(f'  game {g}: true predecessor ABSENT: {k}')
        npreds.append(len(preds))
    beyond = sum(1 for i in idxs if i >= 48)
    print(f'goals {len(npreds)}; true predecessor found {len(idxs)}, absent {absent}; index >= 48 (beyond the cap): {beyond}; '
          f'index < 48: {len(idxs) - beyond}')
    s = sorted(npreds)
    print(f'number of predecessors: min {s[0]}, median {s[len(s) // 2]}, max {s[-1]}; goals with > 48 predecessors: '
          f'{sum(1 for x in s if x > 48)}')
    print('RESULT:', 'no completeness failure (S1 misses are the 48-predecessor cap)' if absent == 0 else 'COMPLETENESS FAILURE')


if __name__ == '__main__':
    main()
