"""V-M: re-check of the lead's null-move fix (pipeline.py modified 2026-12-05 03:07, after the tests and the dry run;
SHA-256 printed below). Uses the CURRENT pipeline.py:
  1. S5/S5b of vm_fallback_inject.py again (fake texel returns the "proof" '--' for the start position with Black to
     move): fallback_one must not solve the unreachable P0, and replay_one must reject '-- e5' (and 'Z0', '0000', '@@@@');
  2. regression: the current replay_one on every legal: line of the dry run's s2_results.txt, the smoke run and the
     test outdir s6_paths (batch/retry/fallback finals) must accept all of them (as the old one and my replay did).
Usage: python -I vm_null_move_recheck.py
"""
import sys, os, json, glob, shutil, hashlib
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
BIG = os.path.join(os.path.dirname(os.path.dirname(HERE)), '018-big-run')
sys.path.insert(0, BIG)
import pipeline as P  # noqa: E402

ROOT = 'D:/tools/tmp/vm/null_recheck'


def fake_s2_task(ctx, bdir, extra_args, timeout):
    final = os.path.join(bdir, 'final.txt')
    y = P.read_lines(os.path.join(bdir, 'in.txt'))[0]
    line = f'{y} legal: proof: --' if P.fen4(y) == 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq -' \
        else f'{y} unknown: info: fake'
    P.atomic_write(os.path.join(bdir, 'meta.json'), json.dumps({'rc': 0, 'seconds': 0.0, 'n': 1}))
    P.atomic_write(final, line + '\n')
    return 0.0


def main():
    print('pipeline.py SHA-256:', hashlib.sha256(open(os.path.join(BIG, 'pipeline.py'), 'rb').read()).hexdigest())
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)
    cfg = json.load(open(os.path.join(BIG, 'big_run.json'), encoding='utf-8'))
    cfg['outdir'] = ROOT + '/out'
    json.dump(cfg, open(ROOT + '/cfg.json', 'w'))
    ctx = P.Ctx(ROOT + '/cfg.json', read_only=True)
    real = P.s2_task
    P.s2_task = fake_s2_task
    P0 = 'rnbqkbnr/pppp1ppp/8/4p3/8/8/PPPPPPPP/RNBQKBNR w KQkq -'
    fdir = os.path.join(ROOT, 'fb')
    os.makedirs(fdir)
    P.fallback_one(ctx, P0, P0 + ' 0 1 unknown: info: test', fdir)
    P.s2_task = real
    l = P.read_lines(os.path.join(fdir, 'final.txt'))[0]
    fails = []
    print('S5: fallback final line for the unreachable P0:', l, '| meta', open(os.path.join(fdir, 'meta.json')).read())
    if P.status_of(l) == 'legal':
        fails.append('fallback solved P0 via a null move')
    for tok in ('--', 'Z0', '0000', '@@@@'):
        r = P.replay_one(f'{P0} 0 1 legal: proof: {tok} e5')
        print(f'S5b: replay_one("{tok} e5") ->', r)
        if r[1]:
            fails.append(f'replay_one accepted {tok}')
    # regression on real proofs
    n = ok = 0
    files = glob.glob('D:/tools/runs/s6_dryrun/results/s2_results.txt') + \
        glob.glob('D:/tools/runs/s6_smoke/results/s2_results.txt') + \
        glob.glob('D:/tools/runs/s6_paths/s2/*/*/final.txt') + glob.glob('D:/tools/runs/s6_paths/s2/fallback/*/p*/final.txt')
    for f in files:
        for x in P.read_lines(f):
            if P.status_of(x) == 'legal':
                n += 1
                g, good, info = P.replay_one(x)
                ok += good
                if not good:
                    print('  regression:', f, g, info)
    print(f'regression: current replay_one accepts {ok} of {n} legal: lines (dry run, smoke, s6_paths)')
    if ok != n:
        fails.append('regression')
    print('RESULT:', 'PASS (null moves rejected; no regression)' if not fails else 'FAIL ' + '; '.join(fails))


if __name__ == '__main__':
    main()
