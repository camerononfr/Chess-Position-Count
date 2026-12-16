"""Session 6 crash test of the fixed pipeline: run A undisturbed; run B (same config, other outdir) killed twice
(whole process tree, `taskkill /F /T`: runner, texel processes, replay workers) and resumed; compare outputs.

Kill points are chosen from B's own progress, so they land in different phases:
  kill 1: in phase 1, once 1 chunk is finished (others in flight);
  kill 2: in phase 3 (stage 2), once at least 3 stage-2 batches are finished (others in flight).
Then B is resumed to completion and these files are compared byte for byte with A's:
  gen/*.surv.tsv, gen/*.surv.fen, s1/*.s1.txt, s2/selected.tsv, s2/batches/*/final.txt, results/s2_results.txt,
  results/estimate.txt (timing line excluded), and results/replay.tsv as a sorted set of lines.
Usage: python -I crash_test.py   (writes crash_test_output.txt next to this file)
"""
import os, sys, glob, time, shutil, subprocess, filecmp
HERE = os.path.dirname(os.path.abspath(__file__))
BIG = os.path.join(os.path.dirname(HERE), '018-big-run')
PY = sys.executable
RUNS = 'D:/tools/runs/s6_crash'
LOG = os.path.join(HERE, 'crash_test_output.txt')


def say(msg):
    line = time.strftime('%H:%M:%S ') + msg
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def start(cfg, console):
    return subprocess.Popen([PY, '-I', 'pipeline.py', 'run', os.path.join(HERE, cfg)], cwd=BIG,
                            stdout=open(console, 'ab'), stderr=subprocess.STDOUT)


def kill_tree(p):
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True)
    p.wait()


def main():
    if os.path.exists(LOG):
        os.remove(LOG)
    shutil.rmtree(RUNS, ignore_errors=True)
    os.makedirs(RUNS)
    t0 = time.time()
    say('run A (undisturbed)')
    a = start('crash_cfgA.json', f'{RUNS}/A_console.txt')
    a.wait()
    say(f'A finished rc={a.returncode} in {time.time() - t0:.0f} s')
    B = f'{RUNS}/B'
    con = f'{RUNS}/B_console.txt'
    # kill 1: phase 1
    b = start('crash_cfgB.json', con)
    while len(glob.glob(f'{B}/s1/c*.done.json')) < 1:
        time.sleep(0.5)
    time.sleep(3)
    kill_tree(b)
    say(f'killed B (1) in phase 1: {len(glob.glob(f"{B}/s1/c*.done.json"))} chunks done, '
        f'{len(glob.glob(f"{B}/s1/tmp_*/*.out"))} stage-1 batch outputs of unfinished chunks on disk')
    # kill 2: phase 3
    b = start('crash_cfgB.json', con)
    while len(glob.glob(f'{B}/s2/batches/b*/final.txt')) < 3:
        if b.poll() is not None:
            break
        time.sleep(0.5)
    time.sleep(2)
    kill_tree(b)
    n_all = len(glob.glob(f'{B}/s2/batches/b*'))
    say(f'killed B (2) in phase 3: {len(glob.glob(f"{B}/s2/batches/b*/final.txt"))} of {n_all} stage-2 batches done')
    b = start('crash_cfgB.json', con)
    b.wait()
    say(f'B finished rc={b.returncode}; total {time.time() - t0:.0f} s')
    A = f'{RUNS}/A'
    same = diff = 0
    pats = ['gen/*.surv.tsv', 'gen/*.surv.fen', 's1/*.s1.txt', 's2/selected.tsv', 's2/batches/*/final.txt',
            'results/s2_results.txt']
    for pat in pats:
        for fa in sorted(glob.glob(f'{A}/{pat}')):
            rel = os.path.relpath(fa, A)
            fb = os.path.join(B, rel)
            if os.path.exists(fb) and filecmp.cmp(fa, fb, shallow=False):
                same += 1
            else:
                diff += 1
                say(f'DIFF {rel}')
    ea = [l for l in open(f'{A}/results/estimate.txt', encoding='utf-8') if 'thread-seconds' not in l]
    eb = [l for l in open(f'{B}/results/estimate.txt', encoding='utf-8') if 'thread-seconds' not in l]
    ra = sorted(open(f'{A}/results/replay.tsv', encoding='utf-8').read().splitlines())
    rb = sorted(open(f'{B}/results/replay.tsv', encoding='utf-8').read().splitlines())
    say(f'files compared byte for byte: {same} same, {diff} different')
    say(f'estimate.txt (timing line excluded): {"SAME" if ea == eb else "DIFFERENT"}')
    say(f'replay.tsv (as sorted sets, {len(ra)} lines): {"SAME" if ra == rb else "DIFFERENT"}')
    fbA = sorted(glob.glob(f'{A}/s2/fallback/*/final.txt'))
    say(f'fallback positions in A: {len(fbA)}; retry tasks in A: {len(glob.glob(f"{A}/s2/retry_seed*/*/final.txt"))}')
    say(f'kills recorded in B console: {open(con, encoding="utf-8", errors="replace").read().count("start/resume")} starts')
    ok = diff == 0 and ea == eb and ra == rb and a.returncode == 0 and b.returncode == 0
    say('RESULT: ' + ('PASS (byte-identical after two kills)' if ok else 'FAIL'))
    say(''.join(ea))


if __name__ == '__main__':
    main()
