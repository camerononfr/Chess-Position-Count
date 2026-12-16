"""Session 6, experiment 025: targeted test of the session-6 stage-2 code paths in experiments/018-big-run/pipeline.py.

Runs the REAL pipeline functions (phase3_stage2, phase4_retries, phase4b_fallback, phase5_replay, estimate.main) on a
hand-made stage-2 selection of positions with known behaviour, in a scratch outdir:
  * 5 of the 23 pilot unknowns that failed only because of TEXEL_PATCH_NFI=1 in stage 2 (fed as the pilot's real
    stage-1 lines, i.e. WITH the NFI kernel, to check that the kernel is not passed on): expected legal + replayed;
  * pilot #13 (proven illegal, C23): expected unknown (never illegal);
  * the C10 witness (legal; texel's stage-1 step without NFI calls it illegal): expected stage-2 'illegal' rewritten
    to unknown, then solved by the one-ply fallback and replayed;
  * the C9 witness (legal): outcome recorded (legal or unknown; never illegal);
  * 2 ordinary pilot candidates (positive controls): expected legal.
Then a synthetic check that estimate.main counts a texel 'illegal' stage-2 line as unknown.
Usage: python -I test_stage2_paths.py <outdir>     (output: test_stage2_paths_output.txt via Tee)
"""
import sys, os, json, shutil, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
BIG = os.path.join(os.path.dirname(HERE), '018-big-run')
sys.path.insert(0, BIG)
import pipeline as P   # noqa: E402
import estimate as E   # noqa: E402

PILOT_SEL = 'D:/tools/runs/pilot1e7/s2/selected.tsv'
UNK24 = os.path.join(os.path.dirname(HERE), '022-pilot-unknowns', 'fens24.txt')
C10 = 'r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq - 0 1'
C9 = 'r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq - 0 1'


def main(OUT):
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    cfg = {"name": "s6-paths-test", "outdir": OUT, "cprgen": "D:/tools/builds/cprgen/cprgen.exe",
           "texelutil": "D:/tools/builds/texel-patched/texelutil.exe", "mingw_bin": "D:/tools/winlibs/mingw64/bin",
           "texel_env": {"TEXEL_PATCH_EP": "1", "TEXEL_PATCH_NFI": "1"}, "texel_env_s2": {"TEXEL_PATCH_EP": "1"},
           "seed": 1, "n_chunks": 1, "draws_per_chunk": 1, "workers": 6, "s1_batch": 200,
           "s2_seed": 1, "s2_pi": 0.5, "s2_batch": 2, "s2_timeout": 900, "retry_seeds": [1], "retry_timeout": 300,
           "fb_max_preds": 48, "fb_timeout": 120, "priority": "below_normal"}
    cfg_path = os.path.join(OUT, 'test_cfg.json')
    json.dump(cfg, open(cfg_path, 'w'))
    ctx = P.Ctx(cfg_path)

    # --- the pilot's real stage-1 lines for unknowns #3, #6, #13, #14, #23, #24 and two ordinary candidates
    unk = [l.strip() for l in open(UNK24) if l.strip()]
    want = {P.fen4(unk[i - 1]): f'pilot#{i}' for i in (3, 6, 13, 14, 23, 24)}
    rows, ordinary = [], 0
    for l in open(PILOT_SEL, encoding='utf-8'):
        c, idx, mf, mc, line = l.rstrip('\n').split('\t', 4)
        k = P.fen4(line)
        if k in want:
            rows.append((want.pop(k), line))
        elif ordinary < 2 and P.status_of(line) == 'unknown':
            rows.append((f'ordinary{ordinary}', line))
            ordinary += 1
    assert not want, want
    # --- C9/C10 witnesses: their stage-1 lines from the stage-1 environment (EP=1, NFI=1), as the pipeline would make them
    s1in = os.path.join(OUT, 'wit.in')
    P.atomic_write(s1in, C10 + '\n' + C9 + '\n')
    rc = ctx.run([cfg['texelutil'], '-j', '1', 'proofgame', '-f'], stdin_path=s1in, stdout_path=s1in + '.out', timeout=600)
    w = P.read_lines(s1in + '.out')
    print('stage 1 (EP=1, NFI=1) on the witnesses, rc', rc)
    for x in w:
        print('  ', x[:160])
    rows.append(('C10witness', w[0]))
    rows.append(('C9witness', w[1]))
    names = {P.fen4(line): n for n, line in rows}
    sel = [f'0\t{i}\t1\t1\t{line}' for i, (n, line) in enumerate(rows)]
    P.atomic_write(os.path.join(ctx.s2_dir, 'selected.tsv'), '\n'.join(sel) + '\n')

    t0 = time.time()
    res = P.phase3_stage2(ctx, sel)
    print(f'\n--- after stage 2 ({time.time() - t0:.0f} s); inputs were bare FENs:')
    for d in sorted(os.listdir(os.path.join(ctx.s2_dir, 'batches'))):
        for x in P.read_lines(os.path.join(ctx.s2_dir, 'batches', d, 'in.txt')):
            assert len(x.split()) == 6, x          # bare: exactly the 6 FEN fields, no kernel
    for k, l in res.items():
        print(f'  {names[k]:12s} {P.status_of(l):8s} {" ".join(l.split()[6:12])[:110]}')
    res = P.phase4_retries(ctx, res)
    print(f'--- after retries ({time.time() - t0:.0f} s):')
    for k, l in res.items():
        print(f'  {names[k]:12s} {P.status_of(l):8s} {" ".join(l.split()[6:12])[:110]}')
    res = P.phase4b_fallback(ctx, res)
    print(f'--- after fallback ({time.time() - t0:.0f} s):')
    for k, l in res.items():
        print(f'  {names[k]:12s} {P.status_of(l):8s} {" ".join(l.split()[6:12])[:110]}')
    for d in sorted(os.listdir(os.path.join(ctx.s2_dir, 'fallback'))):
        m = json.load(open(os.path.join(ctx.s2_dir, 'fallback', d, 'meta.json')))
        k = P.fen4(P.read_lines(os.path.join(ctx.s2_dir, 'fallback', d, 'final.txt'))[0])
        print(f'  fallback {names[k]:12s} {m}')
    replay = P.phase5_replay(ctx, res)
    print('--- replay:', {names[k]: ok for k, ok in replay.items()})

    # --- checks
    fails = []
    st = {names[k]: P.status_of(l) for k, l in res.items()}
    if any(s not in ('legal', 'unknown') for s in st.values()):
        fails.append('a stage-2 status other than legal/unknown')
    for n in ('pilot#3', 'pilot#6', 'pilot#14', 'pilot#23', 'pilot#24', 'ordinary0', 'ordinary1', 'C10witness'):
        k = [k for k in res if names[k] == n][0]
        if not (st[n] == 'legal' and replay.get(k)):
            fails.append(f'{n} not legal+replayed')
    if st['pilot#13'] != 'unknown':
        fails.append('pilot#13 not unknown')
    # the C10 witness must have gone through an untrusted stage-2 illegal (the case the rule is for)
    c10dir = [d for d in os.listdir(os.path.join(ctx.s2_dir, 'batches'))
              if C10[:30] in open(os.path.join(ctx.s2_dir, 'batches', d, 'in.txt')).read()][0]
    c10line = [x for x in P.read_lines(os.path.join(ctx.s2_dir, 'batches', c10dir, 'final.txt')) if x.startswith(C10[:30])][0]
    print('C10 witness stage-2 final line:', c10line[:160])
    if P.UNTRUSTED not in c10line:
        fails.append('C10 witness stage-2 illegal was not marked untrusted')
    raw = [x for f in sorted(os.listdir(os.path.join(ctx.s2_dir, 'batches', c10dir))) if f.startswith('out')
           for x in P.read_lines(os.path.join(ctx.s2_dir, 'batches', c10dir, f)) if x.startswith(C10[:30])]
    print('C10 witness raw texel stage-2 lines:', [x[60:140] for x in raw])
    if not any(P.status_of(x) == 'illegal' for x in raw):
        fails.append('texel did not say illegal on the C10 witness (test premise)')

    # --- estimator: a texel 'illegal' stage-2 line must count as unknown
    os.makedirs(os.path.join(OUT, 'est', 's1'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'est', 's2'), exist_ok=True)
    json.dump({'chunk': 0, 'draws': 1000, 'gen': {'seconds': 1.0}, 'survivors': 3, 's1_status': {'unknown': 3},
               'candidates': 3, 'm_cpr_hist': {'1': 3}, 'm_full_hist': {'1': 3}, 's1_thread_seconds': 1.0},
              open(os.path.join(OUT, 'est', 's1', 'c000000.done.json'), 'w'))
    fake = ['8/8/8/8/8/8/1k6/K7 w - - 0 1', '8/8/8/8/8/8/2k5/K7 w - - 0 1', '8/8/8/8/8/8/3k4/K7 w - - 0 1']
    open(os.path.join(OUT, 'est', 's2', 'selected.tsv'), 'w').write(
        ''.join(f'0\t{i}\t1\t1\t{f} unknown:\n' for i, f in enumerate(fake)))
    results = {P.fen4(fake[0]): fake[0] + ' illegal: Other', P.fen4(fake[1]): fake[1] + ' unknown: info: x',
               P.fen4(fake[2]): fake[2] + ' legal: proof: e4'}
    summ = E.main({'n_chunks': 1, 's2_pi': 1.0}, os.path.join(OUT, 'est'), results, {P.fen4(fake[2]): False})
    print('estimator outcomes on (texel illegal, unknown, legal-with-bad-replay):', summ['stage2_outcomes'])
    if summ['stage2_outcomes'] != {'legal': 0, 'illegal': 0, 'unknown': 3}:
        fails.append('estimator trusted a stage-2 illegal or an unreplayed proof')
    print('\nRESULT:', 'PASS' if not fails else 'FAIL ' + '; '.join(fails))


if __name__ == '__main__':   # needed: phase 5 uses a spawn-based multiprocessing Pool
    main(sys.argv[1])
