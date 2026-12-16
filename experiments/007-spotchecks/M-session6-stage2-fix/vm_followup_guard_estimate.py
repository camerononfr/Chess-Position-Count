"""V-M follow-up: (a) fallback_one_guarded: phase4b_fallback (current pipeline.py) on 3 unresolved positions with a fake
texel (no texel run): position A gets an exception from retro.predecessors, B is solved through its real predecessor,
C stays unresolved. Expect: no crash; A's final = its unchanged line, meta has 'error', the log has the error line;
B legal and replayed by my own replay; C unchanged; no status 'illegal'. Then a resume (phase4b again) changes nothing.
(b) estimate.py fallback timing: estimate.main on a minimal synthetic outdir with fallback meta files (one with an
'error' meta and no 'n_preds') -> timing line and json contain the fallback seconds; outcomes unchanged.
Usage: python -I vm_followup_guard_estimate.py
"""
import sys, os, json, shutil, hashlib
import chess
HERE = os.path.dirname(os.path.abspath(__file__))
BIG = os.path.join(os.path.dirname(os.path.dirname(HERE)), '018-big-run')
sys.path.insert(0, BIG)
sys.path.insert(0, HERE)
import pipeline as P  # noqa: E402
import estimate as E  # noqa: E402
import retro  # noqa: E402
from vm_replay import check_line  # noqa: E402

ROOT = 'D:/tools/tmp/vm/guard2'
TABLE = {}


def fake_s2_task(ctx, bdir, extra_args, timeout):
    final = os.path.join(bdir, 'final.txt')
    if os.path.exists(final):
        return 1.5
    y = P.read_lines(os.path.join(bdir, 'in.txt'))[0]
    k = P.fen4(y)
    line = f'{y} legal: proof: {" ".join(TABLE[k])}' if k in TABLE else f'{y} unknown: info: fake'
    P.atomic_write(os.path.join(bdir, 'meta.json'), json.dumps({'rc': 0, 'seconds': 1.5, 'n': 1}))
    P.atomic_write(final, line + '\n')
    return 1.5


def f4(b):
    return ' '.join(b.fen(en_passant='legal').split()[:4])


def main():
    print('pipeline.py', hashlib.sha256(open(os.path.join(BIG, 'pipeline.py'), 'rb').read()).hexdigest()[:16],
          'estimate.py', hashlib.sha256(open(os.path.join(BIG, 'estimate.py'), 'rb').read()).hexdigest()[:16])
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)
    cfg = json.load(open(os.path.join(BIG, 'big_run.json'), encoding='utf-8'))
    cfg['outdir'] = ROOT + '/out'
    cfg['workers'] = 3
    json.dump(cfg, open(ROOT + '/cfg.json', 'w'))
    ctx = P.Ctx(ROOT + '/cfg.json', read_only=True)
    P.s2_task = fake_s2_task
    # B: P = after 1.e4 e5 2.Nf3 ; Y = after 1.e4 e5 (first predecessor tried must include it within 48)
    yb = chess.Board()
    for s in ('e4', 'e5'):
        yb.push_san(s)
    pb = yb.copy()
    pb.push_san('Nf3')
    TABLE[f4(yb)] = ['e4', 'e5']
    A = 'r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -'      # C10 witness, used as the "odd" position
    B = f4(pb)
    C = '4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -'  # pilot #13
    results = {k: k + ' 0 1 unknown: info: test' for k in (A, B, C)}
    real = retro.predecessors

    def boom(Pb):
        if f4(Pb) == A:
            raise RuntimeError('injected failure')
        return real(Pb)
    retro.predecessors = boom
    out = P.phase4b_fallback(ctx, dict(results))
    retro.predecessors = real
    fails = []
    for k, name in ((A, 'A'), (B, 'B'), (C, 'C')):
        fdir = os.path.join(ctx.s2_dir, 'fallback', hashlib.sha256(k.encode()).hexdigest()[:16])
        meta = json.load(open(os.path.join(fdir, 'meta.json')))
        print(f'{name}: status {P.status_of(out[k])}; meta {meta}')
    if out[A] != results[A] or 'error' not in json.load(open(os.path.join(ctx.s2_dir, 'fallback', hashlib.sha256(A.encode()).hexdigest()[:16], 'meta.json'))):
        fails.append('A not handled by the guard')
    ok, info = check_line(out[B]) if P.status_of(out[B]) == 'legal' else (False, 'not solved')
    print('B own replay:', ok, info)
    if not ok:
        fails.append('B not solved/replayed')
    if out[C] != results[C]:
        fails.append('C changed')
    if any(P.status_of(l) == 'illegal' for l in out.values()):
        fails.append('illegal status')
    log = open(os.path.join(ctx.out, 'progress.log'), encoding='utf-8').read()
    print('log lines:', [l[20:140] for l in log.splitlines() if 'phase 4b' in l])
    if 'fallback error on' not in log:
        fails.append('error not logged')
    out2 = P.phase4b_fallback(ctx, dict(results))   # resume: everything cached, the guard's final is reused
    if out2 != out:
        fails.append('resume differs')
    print('resume identical:', out2 == out)
    # (b) estimate timing with these fallback metas
    est = ctx.out
    os.makedirs(os.path.join(est, 's1'), exist_ok=True)
    json.dump({'chunk': 0, 'draws': 1000, 'gen': {'seconds': 1.0}, 'survivors': 3, 's1_status': {'unknown': 3},
               'candidates': 3, 'm_cpr_hist': {'1': 3}, 'm_full_hist': {'1': 3}, 's1_thread_seconds': 1.0},
              open(os.path.join(est, 's1', 'c000000.done.json'), 'w'))
    open(os.path.join(est, 's2', 'selected.tsv'), 'w').write(''.join(f'0\t{i}\t1\t1\t{k} 0 1 unknown:\n'
                                                                     for i, k in enumerate((A, B, C))))
    summ = E.main({'n_chunks': 1, 's2_pi': 1.0}, est, out, {B: True})
    fbs = summ['timing'].get('fallback_thread_seconds')
    txt = open(os.path.join(est, 'results', 'estimate.txt')).read()
    print('estimate outcomes:', summ['stage2_outcomes'], '| fallback_thread_seconds:', fbs, '| timing line:',
          [l for l in txt.splitlines() if 'thread-seconds' in l])
    want = sum(json.load(open(os.path.join(est, 's2', 'fallback', d, 'meta.json'))).get('seconds', 0.0)
               for d in os.listdir(os.path.join(est, 's2', 'fallback')))
    if fbs != want or 'fallback' not in txt or summ['stage2_outcomes'] != {'legal': 1, 'illegal': 0, 'unknown': 2}:
        fails.append('estimate timing/outcomes')
    print('RESULT:', 'PASS' if not fails else 'FAIL ' + '; '.join(fails))


if __name__ == '__main__':
    main()
