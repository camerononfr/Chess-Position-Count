"""Session 4: resumable estimation pipeline for the number of legal chess positions in Tromp's `cpr` space.

    python -I pipeline.py run    <config.json>     # do (or resume) every phase; safe to re-run after a crash/restart
    python -I pipeline.py status <config.json>     # progress and timing so far (read-only)

Phases (each resumable; finished work is never redone):
  1. per chunk c: `cprgen gen <seed> c 1 <draws>` (uniform ranks, unrank, sound cheap rules) -> survivors;
     texel stage 1 (`texelutil -j 1 proofgame -f`, patched build, switches from the config) on the survivors in
     small batches spread over `workers` processes -> each survivor is `illegal:` or a candidate (`unknown:`).
  2. stage-2 selection: each candidate is selected independently with probability `s2_pi`, decided by SHA-256 of
     (s2_seed, seed, chunk, draw index) -> Bernoulli (Poisson) sample, fixed before any stage-2 result is seen.
  3. stage 2: `texelutil -j 1 proofgame -f -o` (multi-pass full search) on the selected candidates, in batches.
  4. retries: candidates still unresolved get `-retry -rnd <s> -rndkernel` for each seed in `retry_seeds`.
  4b. fallback (session 6): candidates still unresolved get a one-ply predecessor search: every predecessor Y of the
     position (retro.py) gets its own stage-2 run, and a proof for Y plus the last move is a proof for the position.
  5. replay: every proof game is replayed from the start position in python-chess; only replayed proofs count.
  6. estimate: see estimate.py (written to <outdir>/results/).
All outputs are written to a temporary name and renamed when complete, so a crash loses at most the batches that
were running. Progress lines go to <outdir>/progress.log; a checkpoint summary to <outdir>/progress.json.

Session-6 stage-2 rule (CLAIMS C23, C25): stage 1 runs with the config's `texel_env` (TEXEL_PATCH_EP=1,
TEXEL_PATCH_NFI=1, the C9/C10 fixes). Stage 2, the retries and the fallback run from BARE FENs (the 6-field FEN only;
stage 1's kernel is not passed on) with `texel_env_s2`, which must not set TEXEL_PATCH_NFI. In that mode texel's
`illegal:` verdicts come from the unpatched stage-1 step inside stage 2 (C10 bug active), so a stage-2 `illegal:` is
NEVER trusted: it is rewritten to `unknown:` (the texel reason is kept after `untrusted-stage2-illegal`). Only
`legal:` lines whose proof game replays in python-chess count, so stage 2 can make a candidate count as legal or
leave it unknown, never make it count as illegal.
"""
import sys, os, json, time, hashlib, subprocess, shutil, glob, collections, threading
from concurrent.futures import ThreadPoolExecutor, wait

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LOCK = threading.Lock()
CODE_FILES = ('pipeline.py', 'estimate.py', 'retro.py')
TEXEL_SWITCHES = ('TEXEL_PATCH_EP', 'TEXEL_PATCH_NFI', 'TEXEL_PATCH_PROM', 'TEXEL_PATCH_PROM_GOAL',
                  'TEXEL_PATCH_PROM_GEN', 'TEXEL_PATCH_PROM_EXACT', 'TEXEL_PATCH_PROM_STATS')
UNTRUSTED = 'untrusted-stage2-illegal'


def now():
    return time.strftime('%Y-%m-%d %H:%M:%S')


CANDIDATE_STATUSES = ('unknown', 'legal')  # stage-1 statuses that make a survivor a candidate


class Ctx:
    def __init__(self, cfg_path, read_only=False):
        with open(cfg_path, encoding='utf-8') as f:
            self.cfg = json.load(f)
        self.read_only = read_only
        c = self.cfg
        self.out = c['outdir']
        self.gen_dir = os.path.join(self.out, 'gen')
        self.s1_dir = os.path.join(self.out, 's1')
        self.s2_dir = os.path.join(self.out, 's2')
        self.res_dir = os.path.join(self.out, 'results')
        for d in (self.out, self.gen_dir, self.s1_dir, self.s2_dir, self.res_dir):
            os.makedirs(d, exist_ok=True)
        self.lock = None if read_only else acquire_runner_lock(self.out)
        base = dict(os.environ)
        base['PATH'] = c['mingw_bin'] + os.pathsep + base.get('PATH', '')
        for k in TEXEL_SWITCHES:
            base.pop(k, None)
        self.env = dict(base)                      # stage 1 (and cprgen)
        self.env.update(c.get('texel_env', {}))
        if not read_only and 'texel_env_s2' not in c:
            sys.exit('config has no "texel_env_s2": this pipeline (session 6) needs the stage-2 environment spelled out; '
                     'it must not set TEXEL_PATCH_NFI (CLAIMS C23)')
        s2e = c.get('texel_env_s2', {})
        if 'TEXEL_PATCH_NFI' in s2e:
            sys.exit('texel_env_s2 sets TEXEL_PATCH_NFI; stage 2 must run with it unset (CLAIMS C23)')
        self.env_s2 = dict(base)                   # stage 2, retries, fallback
        self.env_s2.update(s2e)
        self.flags = 0
        if os.name == 'nt' and c.get('priority', 'below_normal') == 'below_normal':
            self.flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS
        cfg_copy = os.path.join(self.out, 'config.json')
        # SHA-256 of the two binaries, so that a rebuilt cprgen/texelutil at the same path is noticed on resume
        c['_binaries_sha256'] = {k: hashlib.sha256(open(c[k], 'rb').read()).hexdigest() for k in ('cprgen', 'texelutil')}
        here = os.path.dirname(os.path.abspath(__file__))
        c['_code_sha256'] = {k: hashlib.sha256(open(os.path.join(here, k), 'rb').read()).hexdigest() for k in CODE_FILES}
        self.code_changed = False
        if os.path.exists(cfg_copy):
            with open(cfg_copy, encoding='utf-8') as f:
                old = json.load(f)
            if '_binaries_sha256' in old and old['_binaries_sha256'] != c['_binaries_sha256']:
                sys.exit(f'a binary changed since this run started: {old["_binaries_sha256"]} vs {c["_binaries_sha256"]}; '
                         'refusing to mix builds')
            if not read_only and 'texel_env_s2' not in old:
                sys.exit(f'{cfg_copy} was written by the pre-session-6 pipeline (stage 2 with NFI and stage-1 kernels); '
                         'refusing to resume it with the session-6 stage-2 rule (start a new outdir)')
            # a code change is allowed (e.g. a later fix) but logged, so the run's history shows it
            self.code_changed = old.get('_code_sha256') != c['_code_sha256']
            keys = ('seed', 'n_chunks', 'draws_per_chunk', 's2_seed', 's2_pi', 'retry_seeds', 'texel_env',
                    'texel_env_s2', 'texelutil', 'cprgen', 's1_batch', 's2_batch', 'fb_max_preds', 'fb_timeout')
            for k in keys:
                if old.get(k) != c.get(k) and not (k == 'n_chunks' and c.get(k, 0) >= old.get(k, 0)):
                    sys.exit(f'config mismatch for {k}: {old.get(k)} in {cfg_copy} vs {c.get(k)}; refusing to mix runs')
            if c.get('n_chunks', 0) > old.get('n_chunks', 0) and os.path.exists(os.path.join(self.s2_dir, 'selected.tsv')):
                sys.exit('n_chunks was raised after the stage-2 sample was drawn; extending a run at that point is not '
                         'supported (start a new outdir)')
        if not read_only:
            atomic_write(cfg_copy, json.dumps(c, indent=2))

    def log(self, msg):
        line = f'{now()} {msg}'
        with LOCK:
            with open(os.path.join(self.out, 'progress.log'), 'a', encoding='utf-8') as f:
                f.write(line + '\n')
        print(line, flush=True)

    def run(self, args, stdin_path=None, stdout_path=None, cwd=None, timeout=None, env=None):
        fin = open(stdin_path, 'rb') if stdin_path else subprocess.DEVNULL
        fout = open(stdout_path, 'wb') if stdout_path else subprocess.DEVNULL
        try:
            p = subprocess.run(args, stdin=fin, stdout=fout, stderr=subprocess.DEVNULL,
                               env=self.env if env is None else env, cwd=cwd,
                               creationflags=self.flags, timeout=timeout)
            return p.returncode
        except subprocess.TimeoutExpired:
            return 'timeout'
        finally:
            if stdin_path:
                fin.close()
            if stdout_path:
                fout.close()


def acquire_runner_lock(outdir):
    """Session 6: only one runner per outdir (two runners make each other crash at os.replace). An OS-level lock on
    outdir/runner.lock is held for the life of the process and released by the OS when it ends or is killed, so a
    crash never leaves a stale lock. `status` does not take it."""
    path = os.path.join(outdir, 'runner.lock')
    f = open(path, 'a+')
    try:
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        sys.exit(f'another runner is already working on {outdir} (it holds {path}). Nothing was changed. '
                 'To watch it use status.cmd; to stop it use stop_big.cmd.')
    return f   # keep the handle (and the lock) for the life of the process


def atomic_write(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())  # on disk before the rename, so a power cut cannot leave a renamed but empty file
    os.replace(tmp, path)


def read_lines(path):
    with open(path, encoding='utf-8') as f:
        return [l.rstrip('\r\n') for l in f if l.strip()]


def fen4(line):
    return ' '.join(line.split()[:4])


def bare(line):
    """The 6-field FEN at the start of a texel line (what stage 2 gets: no stage-1 kernel, no status)."""
    p = line.split()
    return ' '.join(p[:4] + ['0', '1'])


def status_of(line):
    p = line.split()
    return p[6].rstrip(':') if len(p) > 6 else 'missing'


def sanitize_s2(line):
    """Stage-2 rule: a stage-2 `illegal:` is never trusted; it becomes `unknown:` with texel's reason kept."""
    if status_of(line) == 'illegal':
        p = line.split()
        return ' '.join(p[:6] + ['unknown:', 'info:', UNTRUSTED] + p[7:])
    return line


# ---------------------------------------------------------------------------------------------- phase 1
def chunk_name(c):
    return f'c{c:06d}'


def chunk_done_path(ctx, c):
    return os.path.join(ctx.s1_dir, chunk_name(c) + '.done.json')


def ensure_gen(ctx, c):
    stats = os.path.join(ctx.gen_dir, chunk_name(c) + '.stats')
    if os.path.exists(stats):
        return
    t0 = time.time()
    rc = ctx.run([ctx.cfg['cprgen'], 'gen', str(ctx.cfg['seed']), str(c), '1', str(ctx.cfg['draws_per_chunk']), '1',
                  ctx.gen_dir])
    if rc != 0 or not os.path.exists(stats):
        raise RuntimeError(f'cprgen failed for chunk {c} (rc={rc})')
    ctx.log(f'gen {chunk_name(c)} done in {time.time() - t0:.1f} s')


def s1_batch_task(ctx, inp, out):
    """Stage 1 on one batch. If texel fails or times out on the batch, each position is run alone; a position
    that still fails stays a candidate ('unknown: stage1-error'), so a texel problem can never remove a position."""
    if os.path.exists(out):
        return 0.0
    t0 = time.time()
    tmp = out + '.tmp'
    args = [ctx.cfg['texelutil'], '-j', '1', 'proofgame', '-f']
    rc = ctx.run(args, stdin_path=inp, stdout_path=tmp, timeout=ctx.cfg.get('s1_batch_timeout', 1200))
    a = read_lines(inp)
    b = read_lines(tmp) if rc == 0 else []
    if rc != 0 or len(a) != len(b) or any(fen4(x) != fen4(y) for x, y in zip(a, b)):
        ctx.log(f'stage 1: batch {inp} failed (rc={rc}); running its {len(a)} positions one by one')
        b = []
        one_in, one_out = inp + '.one', inp + '.one.out'
        for x in a:
            atomic_write(one_in, x + '\n')
            r1 = ctx.run(args, stdin_path=one_in, stdout_path=one_out, timeout=ctx.cfg.get('s1_one_timeout', 1200))
            y = read_lines(one_out) if r1 == 0 else []
            if r1 == 0 and len(y) == 1 and fen4(y[0]) == fen4(x):
                b.append(y[0])
            else:
                b.append(f'{x} unknown: stage1-error-{r1}')
                ctx.log(f'stage 1: position kept as candidate after error {r1}: {fen4(x)}')
        atomic_write(tmp, '\n'.join(b) + '\n')
    os.replace(tmp, out)
    return time.time() - t0


def prepare_s1(ctx, c):
    tdir = os.path.join(ctx.s1_dir, 'tmp_' + chunk_name(c))
    os.makedirs(tdir, exist_ok=True)
    fens = read_lines(os.path.join(ctx.gen_dir, chunk_name(c) + '.surv.fen'))
    B = ctx.cfg['s1_batch']
    jobs = []
    for k in range(0, len(fens), B):
        inp = os.path.join(tdir, f'b{k // B:05d}.in')
        out = os.path.join(tdir, f'b{k // B:05d}.out')
        if not os.path.exists(out) and not os.path.exists(inp):
            atomic_write(inp, '\n'.join(fens[k:k + B]) + '\n')
        jobs.append((inp, out))
    return tdir, jobs


def m_hist_add(h, m):
    h[str(m)] = h.get(str(m), 0) + 1


def finalize_chunk(ctx, c, tdir, jobs, t_start, thread_secs):
    lines = []
    for inp, out in jobs:
        lines.extend(read_lines(out))
    tsv = [l.split('\t') for l in read_lines(os.path.join(ctx.gen_dir, chunk_name(c) + '.surv.tsv'))]
    gstats = {}
    for l in read_lines(os.path.join(ctx.gen_dir, chunk_name(c) + '.stats')):
        k, v = l.split()
        gstats[k] = float(v) if k == 'seconds' else int(v)
    if len(tsv) != gstats['rule_survivor'] or len(tsv) != len(lines):
        raise RuntimeError(f'chunk {c}: {gstats["rule_survivor"]} survivors counted, {len(tsv)} in surv.tsv, '
                           f'{len(lines)} stage-1 lines (delete gen/{chunk_name(c)}.* and resume to redo it)')
    st = collections.Counter()
    hist_cpr, hist_full = {}, {}
    for row, line in zip(tsv, lines):
        if row[2] != fen4(line):
            raise RuntimeError(f'chunk {c}: survivor/stage-1 mismatch at draw {row[0]}')
        s = status_of(line)
        st[s] += 1
        if s in CANDIDATE_STATUSES:   # a stage-1 'legal:' (proof within 2 nodes) is a candidate like 'unknown:'
            m_hist_add(hist_cpr, int(row[4]))
            m_hist_add(hist_full, int(row[3]))
        elif s != 'illegal':
            raise RuntimeError(f'chunk {c}: unexpected stage-1 status {s!r}')
    s1_path = os.path.join(ctx.s1_dir, chunk_name(c) + '.s1.txt')
    atomic_write(s1_path, '\n'.join(lines) + ('\n' if lines else ''))
    done = {'chunk': c, 'draws': gstats['draws'], 'gen': gstats, 'survivors': len(lines), 's1_status': dict(st),
            'candidates': sum(st[s] for s in CANDIDATE_STATUSES), 'm_cpr_hist': hist_cpr, 'm_full_hist': hist_full,
            's1_thread_seconds': round(thread_secs, 3), 'chunk_wall_seconds': round(time.time() - t_start, 3),
            'finished': now()}
    atomic_write(chunk_done_path(ctx, c), json.dumps(done))
    shutil.rmtree(tdir, ignore_errors=True)
    ctx.log(f's1 {chunk_name(c)}: {len(lines)} survivors, {st["illegal"]} illegal, {done["candidates"]} candidates, '
            f'{thread_secs:.0f} thread-s')


def phase1(ctx):
    n_chunks = ctx.cfg['n_chunks']
    todo = [c for c in range(n_chunks) if not os.path.exists(chunk_done_path(ctx, c))]
    if not todo:
        return
    ctx.log(f'phase 1: {len(todo)} of {n_chunks} chunks to do')
    pool = ThreadPoolExecutor(ctx.cfg['workers'])
    inflight = collections.deque()
    try:
        for c in todo:
            ensure_gen(ctx, c)
            tdir, jobs = prepare_s1(ctx, c)
            futs = [pool.submit(s1_batch_task, ctx, inp, out) for inp, out in jobs]
            inflight.append((c, tdir, jobs, futs, time.time()))
            # several chunks in flight, so that one slow stage-1 position never leaves the other workers idle
            while len(inflight) >= ctx.cfg.get('max_inflight_chunks', 6):
                c0, t0dir, j0, f0, ts0 = inflight.popleft()
                wait(f0)
                finalize_chunk(ctx, c0, t0dir, j0, ts0, sum(f.result() for f in f0))
                write_progress(ctx)
        while inflight:
            c0, t0dir, j0, f0, ts0 = inflight.popleft()
            wait(f0)
            finalize_chunk(ctx, c0, t0dir, j0, ts0, sum(f.result() for f in f0))
            write_progress(ctx)
    finally:
        pool.shutdown(wait=True)


# ---------------------------------------------------------------------------------------------- phase 2-4
def selected(ctx, c, idx):
    h = hashlib.sha256(f"{ctx.cfg['s2_seed']}:{ctx.cfg['seed']}:{c}:{idx}".encode()).digest()
    return int.from_bytes(h[:8], 'big') < ctx.cfg['s2_pi'] * 2 ** 64


def phase2_select(ctx):
    path = os.path.join(ctx.s2_dir, 'selected.tsv')
    meta_path = os.path.join(ctx.s2_dir, 'selection_meta.json')
    meta = {k: ctx.cfg[k] for k in ('seed', 'n_chunks', 'draws_per_chunk', 's2_seed', 's2_pi')}
    if os.path.exists(path):
        if os.path.exists(meta_path):
            with open(meta_path, encoding='utf-8') as f:
                if json.load(f) != meta:
                    sys.exit('stage-2 selection was drawn under a different configuration; refusing to reuse it')
        return read_lines(path)
    rows = []
    for c in range(ctx.cfg['n_chunks']):
        tsv = [l.split('\t') for l in read_lines(os.path.join(ctx.gen_dir, chunk_name(c) + '.surv.tsv'))]
        lines = read_lines(os.path.join(ctx.s1_dir, chunk_name(c) + '.s1.txt'))
        with open(chunk_done_path(ctx, c), encoding='utf-8') as f:
            done = json.load(f)
        ncand = sum(1 for l in lines if status_of(l) in CANDIDATE_STATUSES)
        if len(tsv) != len(lines) or ncand != done['candidates']:
            raise RuntimeError(f'chunk {c}: files disagree with done.json; delete s1/{chunk_name(c)}.* and resume')
        for row, line in zip(tsv, lines):
            if status_of(line) in CANDIDATE_STATUSES and selected(ctx, c, int(row[0])):
                rows.append('\t'.join([str(c), row[0], row[3], row[4], line]))
    atomic_write(path, '\n'.join(rows) + '\n')
    atomic_write(meta_path, json.dumps(meta))
    ctx.log(f'phase 2: selected {len(rows)} candidates (pi = {ctx.cfg["s2_pi"]})')
    return read_lines(path)


def last_pass_file(d):
    files = sorted(glob.glob(os.path.join(d, 'out[0-9][0-9]')) + glob.glob(os.path.join(d, 'out[0-9][0-9][0-9]')),
                   key=lambda p: int(os.path.basename(p)[3:]))
    return files[-1] if files else None


def s2_task(ctx, bdir, extra_args, timeout):
    """One texel stage-2 run (bare FENs in bdir/in.txt, stage-2 environment). Writes bdir/final.txt with one line per
    input line, in order: texel's last complete pass, with every `illegal:` rewritten to `unknown:` (sanitize_s2)."""
    final = os.path.join(bdir, 'final.txt')
    if os.path.exists(final):
        return json.load(open(os.path.join(bdir, 'meta.json')))['seconds']
    for f in glob.glob(os.path.join(bdir, 'out*')):
        os.remove(f)
    inp = os.path.join(bdir, 'in.txt')
    t0 = time.time()
    rc = ctx.run([ctx.cfg['texelutil'], '-j', '1', 'proofgame', '-f', '-o', os.path.join(bdir, 'out')] + extra_args,
                 stdin_path=inp, stdout_path=os.path.join(bdir, 'progress.txt'), cwd=bdir, timeout=timeout,
                 env=ctx.env_s2)
    secs = time.time() - t0
    a = read_lines(inp)
    # the last COMPLETE pass file holds every position's latest state (each pass rewrites all lines)
    b = None
    passes = sorted(glob.glob(os.path.join(bdir, 'out[0-9][0-9]')) + glob.glob(os.path.join(bdir, 'out[0-9][0-9][0-9]')),
                    key=lambda p: int(os.path.basename(p)[3:]), reverse=True)
    for pf in passes:
        y = read_lines(pf)
        if len(y) == len(a) and all(fen4(u) == fen4(v) for u, v in zip(a, y)):
            b = y
            break
    if b is None:
        b = list(a)
    b = [sanitize_s2(y) for y in b]
    # keep proofs; mark everything else unresolved (run error, or no status at all); never drop a position
    b = [y if status_of(y) == 'legal' or (rc == 0 and status_of(y) == 'unknown') else
         (' '.join(y.split()[:6]) + f' unknown: fail: run-error-{rc} ' + ' '.join(y.split()[6:])).rstrip()
         for y in b]
    assert len(b) == len(a) and all(fen4(u) == fen4(v) for u, v in zip(a, b))
    assert all(status_of(y) in ('legal', 'unknown') for y in b), 'stage 2 must never record illegal'
    atomic_write(os.path.join(bdir, 'meta.json'), json.dumps({'rc': rc, 'seconds': secs, 'n': len(a)}))
    atomic_write(final, '\n'.join(b) + '\n')
    return secs


def phase3_stage2(ctx, sel):
    B = ctx.cfg['s2_batch']
    bdirs = []
    for k in range(0, len(sel), B):
        bdir = os.path.join(ctx.s2_dir, 'batches', f'b{k // B:05d}')
        os.makedirs(bdir, exist_ok=True)
        inp = os.path.join(bdir, 'in.txt')
        if not os.path.exists(inp):
            # bare FENs: stage 1's kernel (computed with TEXEL_PATCH_NFI=1) is NOT passed on (C23)
            atomic_write(inp, '\n'.join(bare(r.split('\t', 4)[4]) for r in sel[k:k + B]) + '\n')
        bdirs.append(bdir)
    todo = [d for d in bdirs if not os.path.exists(os.path.join(d, 'final.txt'))]
    if todo:
        ctx.log(f'phase 3 (stage 2): {len(todo)} of {len(bdirs)} batches to do')
        with ThreadPoolExecutor(ctx.cfg['workers']) as pool:
            futs = [pool.submit(s2_task, ctx, d, [], ctx.cfg.get('s2_timeout', 6 * 3600)) for d in todo]
            for i, f in enumerate(futs):
                f.result()
                if (i + 1) % 50 == 0:
                    ctx.log(f'stage 2: {i + 1} of {len(todo)} batches done')
                    write_progress(ctx)
    results = {}
    for d in bdirs:
        for l in read_lines(os.path.join(d, 'final.txt')):
            results[fen4(l)] = l
    return results


def phase4_retries(ctx, results):
    seeds = ctx.cfg.get('retry_seeds', [])
    for s in seeds:
        unresolved = [k for k, l in results.items() if status_of(l) != 'legal']
        if not unresolved:
            break
        rdir = os.path.join(ctx.s2_dir, f'retry_seed{s}')
        os.makedirs(rdir, exist_ok=True)
        tasks = []
        for k in sorted(unresolved):
            h = hashlib.sha256(k.encode()).hexdigest()[:16]
            bdir = os.path.join(rdir, h)
            os.makedirs(bdir, exist_ok=True)
            inp = os.path.join(bdir, 'in.txt')
            if not os.path.exists(inp):
                atomic_write(inp, bare(results[k]) + '\n')
            tasks.append(bdir)
        ctx.log(f'phase 4: retry seed {s} on {len(tasks)} unresolved positions')
        with ThreadPoolExecutor(ctx.cfg['workers']) as pool:
            list(pool.map(lambda d: s2_task(ctx, d, ['-retry', '-rnd', str(s), '-rndkernel'],
                                            ctx.cfg.get('retry_timeout', 3 * 3600)), tasks))
        for d in tasks:
            for l in read_lines(os.path.join(d, 'final.txt')):
                if status_of(l) == 'legal':          # only proofs replace a line; nothing else is ever trusted
                    results[fen4(l)] = l
        write_progress(ctx)
    return results


# ---------------------------------------------------------------------------------------------- phase 4b (session 6)
def fallback_one(ctx, key, line, fdir):
    """One-ply predecessor fallback for one unresolved position. Each predecessor Y (retro.py, python-chess) gets a
    stage-2 run of its own (bare FEN, stage-2 environment, `fb_timeout`); the first Y whose proof game, extended by the
    last move, replays to the position in python-chess gives the position's proof. At most `fb_max_preds`
    predecessors, in retro.py's (deterministic) order. Writes fdir/final.txt (one line) and fdir/meta.json."""
    import chess
    import retro
    final = os.path.join(fdir, 'final.txt')
    if os.path.exists(final):
        return
    goal = chess.Board(bare(line))
    pred_path = os.path.join(fdir, 'preds.tsv')
    if not os.path.exists(pred_path):
        preds = retro.predecessors(goal)
        atomic_write(pred_path, ''.join(f'{retro.fen4(y)}\t{m.uci()}\n' for y, m in preds))
    preds = [l.split('\t') for l in read_lines(pred_path)]
    result, used, secs = None, 0, 0.0
    for i, (yfen4, uci) in enumerate(preds[:ctx.cfg.get('fb_max_preds', 48)]):
        pdir = os.path.join(fdir, f'p{i:03d}')
        os.makedirs(pdir, exist_ok=True)
        if not os.path.exists(os.path.join(pdir, 'in.txt')):
            atomic_write(os.path.join(pdir, 'in.txt'), yfen4 + ' 0 1\n')
        secs += s2_task(ctx, pdir, [], ctx.cfg.get('fb_timeout', 300))
        used = i + 1
        yl = read_lines(os.path.join(pdir, 'final.txt'))[0]
        if status_of(yl) != 'legal':
            continue
        p = yl.split()
        if len(p) < 8 or p[7] != 'proof:':
            continue
        b = chess.Board()
        try:
            for san in p[8:]:
                m = b.parse_san(san)
                if not m:                          # null move ('--' etc.): not a chess move
                    raise ValueError(f'null move {san!r}')
                b.push(m)
            if retro.fen4(b) != yfen4:
                continue
            mv = chess.Move.from_uci(uci)
            if not b.is_legal(mv):
                continue
            last = b.san(mv)
            b.push(mv)
        except Exception:  # noqa: BLE001  (a bad proof for Y is just a failure for this Y)
            continue
        if retro.fen4(b) == key:
            result = f'{bare(line)} legal: proof: {" ".join(p[8:] + [last])}'
            break
    out = result if result is not None else line
    atomic_write(os.path.join(fdir, 'meta.json'), json.dumps({'n_preds': len(preds), 'tried': used, 'seconds': secs,
                                                              'solved': result is not None}))
    atomic_write(final, out + '\n')


def fallback_one_guarded(ctx, key, line, fdir):
    """fallback_one, but an unexpected error on one position (python-chess or retro.py raising on an odd position)
    leaves that position unresolved and is logged, instead of stopping the run on every resume."""
    try:
        fallback_one(ctx, key, line, fdir)
    except Exception as e:  # noqa: BLE001
        ctx.log(f'phase 4b: fallback error on {key}: {type(e).__name__}: {e}; position left unresolved')
        atomic_write(os.path.join(fdir, 'meta.json'), json.dumps({'error': f'{type(e).__name__}: {e}', 'seconds': 0.0,
                                                                  'solved': False}))
        atomic_write(os.path.join(fdir, 'final.txt'), line + '\n')


def phase4b_fallback(ctx, results):
    if ctx.cfg.get('fb_max_preds', 48) <= 0:
        return results
    unresolved = sorted(k for k, l in results.items() if status_of(l) != 'legal')
    if not unresolved:
        return results
    fbase = os.path.join(ctx.s2_dir, 'fallback')
    tasks = []
    for k in unresolved:
        fdir = os.path.join(fbase, hashlib.sha256(k.encode()).hexdigest()[:16])
        os.makedirs(fdir, exist_ok=True)
        tasks.append((k, fdir))
    ctx.log(f'phase 4b: one-ply predecessor fallback on {len(tasks)} unresolved positions')
    with ThreadPoolExecutor(ctx.cfg['workers']) as pool:
        list(pool.map(lambda kd: fallback_one_guarded(ctx, kd[0], results[kd[0]], kd[1]), tasks))
    n = 0
    for k, fdir in tasks:
        l = read_lines(os.path.join(fdir, 'final.txt'))[0]
        if fen4(l) == k and status_of(l) == 'legal':
            results[k] = l
            n += 1
    ctx.log(f'phase 4b: fallback found {n} proofs (each is replayed again in phase 5)')
    write_progress(ctx)
    return results


def replay_one(line):
    import chess
    p = line.split()
    goal = ' '.join(p[:4])
    if len(p) < 8 or p[6] != 'legal:' or p[7] != 'proof:':
        return goal, False, 'no proof'
    board = chess.Board()
    try:
        for san in p[8:]:
            m = board.parse_san(san)   # raises on an illegal or ambiguous move
            if not m:                  # python-chess parses '--', 'Z0', '0000', '@@@@' as a null move: not a chess move
                raise ValueError(f'null move {san!r}')
            board.push(m)
    except Exception as e:  # noqa: BLE001
        return goal, False, f'illegal move: {e}'
    got = ' '.join(board.fen(en_passant='legal').split()[:4])
    return goal, got == goal, f'{len(p) - 8} plies' if got == goal else f'final {got}'


def phase5_replay(ctx, results):
    path = os.path.join(ctx.res_dir, 'replay.tsv')
    legal_lines = [l for l in results.values() if status_of(l) == 'legal']
    done = {}
    if os.path.exists(path):
        for l in read_lines(path):
            parts = l.split('\t')
            if len(parts) == 3 and parts[1] in ('OK', 'BAD'):  # a line cut by a crash is ignored and redone
                done[parts[0]] = parts[1] == 'OK'
    todo = [l for l in legal_lines if fen4(l) not in done]
    if todo:
        from multiprocessing import Pool
        with Pool(ctx.cfg['workers']) as pool:
            out = pool.map(replay_one, todo, chunksize=16)
        with open(path, 'a', encoding='utf-8', newline='\n') as f:
            for g, ok, info in out:
                f.write(f"{g}\t{'OK' if ok else 'BAD'}\t{info}\n")
                done[g] = ok
        ctx.log(f'phase 5: replayed {len(todo)} proof games, {sum(1 for _, ok, _ in out if not ok)} failed')
    return done


# ---------------------------------------------------------------------------------------------- progress
def write_progress(ctx):
    dones = []
    for p in glob.glob(os.path.join(ctx.s1_dir, 'c*.done.json')):
        with open(p, encoding='utf-8') as f:
            dones.append(json.load(f))
    draws = sum(d['draws'] for d in dones)
    surv = sum(d['survivors'] for d in dones)
    cand = sum(d['candidates'] for d in dones)
    th = sum(d['s1_thread_seconds'] for d in dones)
    first = min((d['finished'] for d in dones), default=None)
    prog = {'updated': now(), 'chunks_done': len(dones), 'chunks_total': ctx.cfg['n_chunks'], 'draws_done': draws,
            'survivors': surv, 'candidates': cand, 's1_thread_seconds': th, 'first_chunk_finished': first}
    s2b = glob.glob(os.path.join(ctx.s2_dir, 'batches', 'b*', 'final.txt'))
    prog['s2_batches_done'] = len(s2b)
    prog['s2_batches_total'] = len(glob.glob(os.path.join(ctx.s2_dir, 'batches', 'b*')))
    prog['retry_tasks_done'] = len(glob.glob(os.path.join(ctx.s2_dir, 'retry_seed*', '*', 'final.txt')))
    prog['fallback_done'] = len(glob.glob(os.path.join(ctx.s2_dir, 'fallback', '*', 'final.txt')))
    prog['fallback_total'] = len(glob.glob(os.path.join(ctx.s2_dir, 'fallback', '*')))
    if not ctx.read_only:
        atomic_write(os.path.join(ctx.out, 'progress.json'), json.dumps(prog, indent=1))
    return prog


def cmd_status(ctx):
    prog = write_progress(ctx)  # read-only context: computes, writes nothing
    tail = []
    lp = os.path.join(ctx.out, 'progress.log')
    if os.path.exists(lp):
        tail = read_lines(lp)[-5:]
    print('last log lines:\n  ' + '\n  '.join(tail))
    print(json.dumps(prog, indent=1))
    dones = []
    for p in glob.glob(os.path.join(ctx.s1_dir, 'c*.done.json')):
        with open(p, encoding='utf-8') as f:
            dones.append(json.load(f))
    if len(dones) >= 2:
        ts = sorted(time.mktime(time.strptime(d['finished'], '%Y-%m-%d %H:%M:%S')) for d in dones)
        rate = (len(ts) - 1) / max(1.0, ts[-1] - ts[0])
        left = ctx.cfg['n_chunks'] - len(dones)
        print(f'phase 1: {rate * 3600:.1f} chunks/hour; about {left / rate / 3600:.1f} h left' if left else
              'phase 1 complete')


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ('run', 'status'):
        sys.exit(__doc__)
    ctx = Ctx(sys.argv[2], read_only=(sys.argv[1] == 'status'))
    if sys.argv[1] == 'status':
        return cmd_status(ctx)
    t0 = time.time()
    ctx.log(f'start/resume: {ctx.cfg.get("name", "")} seed {ctx.cfg["seed"]}, {ctx.cfg["n_chunks"]} chunks x '
            f'{ctx.cfg["draws_per_chunk"]} draws (pid {os.getpid()})')
    ctx.log('code sha256: ' + ' '.join(f'{k} {v[:16]}' for k, v in ctx.cfg['_code_sha256'].items()) +
            '; binaries: ' + ' '.join(f'{k} {v[:16]}' for k, v in ctx.cfg['_binaries_sha256'].items()))
    if ctx.code_changed:
        ctx.log(f'NOTE: code changed since the previous start of this run: {ctx.cfg["_code_sha256"]}')
    phase1(ctx)
    ctx.log('phase 1 complete')
    sel = phase2_select(ctx)
    results = phase3_stage2(ctx, sel)
    ctx.log('phase 3 complete')
    results = phase4_retries(ctx, results)
    results = phase4b_fallback(ctx, results)
    assert all(status_of(l) in ('legal', 'unknown') for l in results.values()), 'stage 2 must never record illegal'
    atomic_write(os.path.join(ctx.res_dir, 's2_results.txt'), '\n'.join(results[k] for k in sorted(results)) + '\n')
    replay = phase5_replay(ctx, results)
    import estimate
    estimate.main(ctx.cfg, ctx.out, results, replay)
    ctx.log(f'all phases complete ({time.time() - t0:.0f} s this invocation); see results/estimate.txt')


if __name__ == '__main__':
    main()
