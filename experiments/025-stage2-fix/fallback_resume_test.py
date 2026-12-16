"""Session 6: resume test of phase 4b (fallback). Uses the outdir of test_stage2_paths.py. For every fallback position
directory: keep its final line, then simulate a crash in the middle of it (delete final.txt, meta.json and the LAST
tried predecessor's final.txt/meta.json, i.e. the one that was running), re-run phase4b_fallback on the same inputs and
compare the final lines. Usage: python -I fallback_resume_test.py D:/tools/runs/s6_paths
"""
import sys, os, glob, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), '018-big-run'))
import pipeline as P


def main(out):
    ctx = P.Ctx(os.path.join(out, 'test_cfg.json'))
    fb = os.path.join(ctx.s2_dir, 'fallback')
    before, inputs = {}, {}
    for d in sorted(glob.glob(os.path.join(fb, '*'))):
        before[d] = P.read_lines(os.path.join(d, 'final.txt'))[0]
        m = json.load(open(os.path.join(d, 'meta.json')))
        last = os.path.join(d, f'p{m["tried"] - 1:03d}')
        for f in ('final.txt', 'meta.json'):
            os.remove(os.path.join(last, f))
        os.remove(os.path.join(d, 'final.txt'))
        os.remove(os.path.join(d, 'meta.json'))
        print(f'{os.path.basename(d)}: removed final + {os.path.basename(last)} (tried {m["tried"]} of {m["n_preds"]})')
    # unresolved inputs as phase 4b saw them: the retry-stage lines (stage-2 finals; retries found nothing for these)
    res = {}
    for d in glob.glob(os.path.join(ctx.s2_dir, 'batches', 'b*')):
        for l in P.read_lines(os.path.join(d, 'final.txt')):
            res[P.fen4(l)] = l
    res = {k: l for k, l in res.items() if P.status_of(l) != 'legal'}
    P.phase4b_fallback(ctx, res)
    ok = True
    for d, l in before.items():
        now = P.read_lines(os.path.join(d, 'final.txt'))[0]
        same = now == l
        ok &= same
        print(f'{os.path.basename(d)}: {"SAME" if same else "DIFFERENT"}  {P.status_of(now)}')
    print('RESULT:', 'PASS' if ok else 'FAIL')


if __name__ == '__main__':
    main(sys.argv[1])
