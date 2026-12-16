"""V-M (session 6 review): fault injection into phase 4b (pipeline.fallback_one) and phase 5 (pipeline.replay_one).

No texel: pipeline.s2_task is replaced by a fake "texel" that answers each predecessor run from a table, so we control
exactly what texel claims. retro.predecessors is the real one except where a scenario replaces it. Question: can the
fallback write a `legal:` line that passes the pipeline's own phase-5 replay (replay_one) for a position that the proof
does not reach, or for an unreachable position?
Scenarios on goals P taken from random legal games (Y --mv--> P, with a real proof for Y):
  S1 honest texel, real retro                         -> expect: solved, proof ends in P (checked by my own replay)
  S2 retro returns a wrong predecessor Z (Z+m -> Q!=P) -> expect: not solved
  S3 retro returns (Y, wrong move m')                  -> expect: not solved
  S4 texel's "proof" for Y really ends in another W    -> expect: not solved
  S5 texel's "proof" for Y contains a null move "--"   -> P0 = start position after 1...e5 with White to move
     (unreachable: White's men are all home, so White has made an even number of moves, Black an odd number)
Usage: python -I vm_fallback_inject.py
"""
import sys, os, json, random, shutil
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
BIG = os.path.join(os.path.dirname(os.path.dirname(HERE)), '018-big-run')
sys.path.insert(0, BIG)
sys.path.insert(0, HERE)
import pipeline as P  # noqa: E402
import retro  # noqa: E402
from vm_replay import check_line  # noqa: E402

ROOT = 'D:/tools/tmp/vm/fb_inject'
TABLE = {}          # fen4 -> proof tokens the fake texel will return for that position


def fake_s2_task(ctx, bdir, extra_args, timeout):
    final = os.path.join(bdir, 'final.txt')
    if os.path.exists(final):
        return 0.0
    y = P.read_lines(os.path.join(bdir, 'in.txt'))[0]
    k = P.fen4(y)
    line = f'{y} legal: proof: {" ".join(TABLE[k])}' if k in TABLE else f'{y} unknown: info: fake'
    P.atomic_write(os.path.join(bdir, 'meta.json'), json.dumps({'rc': 0, 'seconds': 0.0, 'n': 1}))
    P.atomic_write(final, line + '\n')
    return 0.0


def f4(b):
    return ' '.join(b.fen(en_passant='legal').split()[:4])


def run_fb(ctx, key, tag):
    fdir = os.path.join(ROOT, 'fb', tag)
    shutil.rmtree(fdir, ignore_errors=True)
    os.makedirs(fdir)
    P.fallback_one(ctx, key, key + ' 0 1 unknown: info: test', fdir)
    return P.read_lines(os.path.join(fdir, 'final.txt'))[0]


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)
    cfg = json.load(open(os.path.join(BIG, 'big_run.json'), encoding='utf-8'))
    cfg['outdir'] = ROOT + '/out'
    json.dump(cfg, open(ROOT + '/cfg.json', 'w'))
    ctx = P.Ctx(ROOT + '/cfg.json', read_only=True)
    P.s2_task = fake_s2_task
    rng = random.Random(20261205)
    real_preds = retro.predecessors
    fails = []
    counts = {'S1 solved': 0, 'S1 total': 0, 'S2 wrongly solved': 0, 'S3 wrongly solved': 0, 'S4 wrongly solved': 0}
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
        # Y = position before the last move; P = final position; W = a different reachable position
        y = chess.Board()
        for s in sans[:-1]:
            y.push_san(s)
        Pkey, Ykey = f4(b), f4(y)
        TABLE.clear()
        TABLE[Ykey] = sans[:-1]
        # S1 honest
        counts['S1 total'] += 1
        l = run_fb(ctx, Pkey, f'g{g}_S1')
        if P.status_of(l) == 'legal':
            ok, info = check_line(l)
            if not ok or not P.replay_one(l)[1]:
                fails.append(f'S1 game {g}: solved but replay fails: {info}')
            counts['S1 solved'] += 1
        # S2 wrong predecessor: Z = position two plies earlier (another reachable position), with a legal move of Z
        z = chess.Board()
        for s in sans[:-2]:
            z.push_san(s)
        mz = next(iter(z.legal_moves))
        TABLE[f4(z)] = sans[:-2]
        retro.predecessors = lambda Pb, z=z, mz=mz: [(z, mz)]
        l = run_fb(ctx, Pkey, f'g{g}_S2')
        retro.predecessors = real_preds
        zz = z.copy(); zz.push(mz)
        if P.status_of(l) == 'legal' and f4(zz) != Pkey:
            counts['S2 wrongly solved'] += 1
            fails.append(f'S2 game {g}: solved from a wrong predecessor')
        # S3 right Y, wrong move
        wrong = [m for m in y.legal_moves if f4(_push(y, m)) != Pkey]
        if wrong:
            retro.predecessors = lambda Pb, y=y, w=wrong[0]: [(y, w)]
            l = run_fb(ctx, Pkey, f'g{g}_S3')
            retro.predecessors = real_preds
            if P.status_of(l) == 'legal':
                counts['S3 wrongly solved'] += 1
                fails.append(f'S3 game {g}: solved with a wrong move')
        # S4 texel lies: its "proof" for Y is the proof of another reachable position (one ply shorter)
        TABLE.clear()
        TABLE[Ykey] = sans[:-2]
        l = run_fb(ctx, Pkey, f'g{g}_S4')
        if P.status_of(l) == 'legal':
            counts['S4 wrongly solved'] += 1
            fails.append(f'S4 game {g}: solved from a false proof')
    print('counts:', counts)
    # S5 null move
    P0 = 'rnbqkbnr/pppp1ppp/8/4p3/8/8/PPPPPPPP/RNBQKBNR w KQkq -'
    preds = real_preds(chess.Board(P0 + ' 0 1'))
    print('S5: retro predecessors of P0:', [(retro.fen4(yy), m.uci()) for yy, m in preds][:6])
    TABLE.clear()
    TABLE['rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq -'] = ['--']
    l = run_fb(ctx, P0, 'S5')
    print('S5: fallback line for the unreachable P0:', l)
    print('S5: pipeline.replay_one on it:', P.replay_one(l))
    print('S5: my replay (rejects null moves):', check_line(l) if P.status_of(l) == 'legal' else 'n/a')
    direct = P0 + ' 0 1 legal: proof: -- e5'
    print('S5b: pipeline.replay_one on a direct texel-style line with a null move:', P.replay_one(direct))
    s5_hole = P.status_of(l) == 'legal' and P.replay_one(l)[1]
    if counts['S1 solved'] != counts['S1 total']:
        fails.append(f'S1: only {counts["S1 solved"]} of {counts["S1 total"]} solved (completeness)')
    print('RESULT S1-S4 (wrong position can never be proved):', 'PASS' if not fails else 'FAIL ' + '; '.join(fails[:10]))
    print('RESULT S5 (null move accepted by the pipeline replay):', 'HOLE CONFIRMED' if s5_hole else 'no hole')


def _push(b, m):
    c = b.copy(stack=False)
    c.push(m)
    return c


if __name__ == '__main__':
    main()
