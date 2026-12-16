"""V-M: what happens if a second runner is started on an outdir while the first is still running (e.g. the owner
double-clicks run_big.cmd while the detached run is going)? pipeline.py has no single-instance lock.
Scratch config (2 workers each, so at most 4 texel processes): 2 chunks x 6000 draws, pi 0.05. Run C = one clean
runner (reference); runs D1 + D2 = two runners on the same outdir, D2 started 3 s after D1. Then: return codes, the
tails of both consoles, and a byte comparison of the deterministic files (gen, s1, selected.tsv, stage-2 finals,
s2_results.txt, estimate.txt without timing) of D against C.
Usage: python -I vm_double_runner.py
"""
import os, sys, json, glob, time, shutil, subprocess, filecmp
BIG = r'C:\Users\eljay\Music\Chess Positions\experiments\018-big-run'
ROOT = 'D:/tools/tmp/vm/double'
PY = r'D:\tools\venv\Scripts\python.exe'


def cfg(name):
    c = json.load(open(os.path.join(BIG, 'big_run.json'), encoding='utf-8'))
    c.update({'name': 'vm-double-' + name, 'outdir': f'{ROOT}/{name}', 'seed': 777, 'n_chunks': 2,
              'draws_per_chunk': 6000, 'workers': 2, 's1_batch': 100, 'max_inflight_chunks': 2, 's2_pi': 0.05,
              's2_timeout': 900, 'retry_timeout': 300, 'fb_timeout': 120})
    p = f'{ROOT}/{name}.json'
    json.dump(c, open(p, 'w'))
    return p


def start(p, console):
    return subprocess.Popen([PY, '-I', 'pipeline.py', 'run', p], cwd=BIG, stdout=open(console, 'wb'),
                            stderr=subprocess.STDOUT)


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)
    t0 = time.time()
    c = start(cfg('C'), f'{ROOT}/C_console.txt')
    c.wait()
    print(f'C (single runner): rc {c.returncode}, {time.time() - t0:.0f} s')
    pd = cfg('D')
    d1 = start(pd, f'{ROOT}/D1_console.txt')
    time.sleep(3)
    d2 = start(pd, f'{ROOT}/D2_console.txt')
    d1.wait()
    d2.wait()
    print(f'D1 rc {d1.returncode}, D2 rc {d2.returncode} ({time.time() - t0:.0f} s total)')
    for n in ('D1', 'D2'):
        t = open(f'{ROOT}/{n}_console.txt', encoding='utf-8', errors='replace').read().strip().splitlines()
        print(f'--- {n} console (last 6 lines):')
        for l in t[-6:]:
            print('   ', l[:200])
    C, D = f'{ROOT}/C', f'{ROOT}/D'
    same = diff = missing = 0
    for pat in ('gen/*.surv.tsv', 'gen/*.surv.fen', 's1/*.s1.txt', 's2/selected.tsv', 's2/batches/*/final.txt',
                'results/s2_results.txt'):
        for fc in sorted(glob.glob(f'{C}/{pat}')):
            rel = os.path.relpath(fc, C)
            fd = os.path.join(D, rel)
            if not os.path.exists(fd):
                missing += 1
                print('MISSING in D:', rel)
            elif filecmp.cmp(fc, fd, shallow=False):
                same += 1
            else:
                diff += 1
                print('DIFF:', rel)
    ec = os.path.join(C, 'results', 'estimate.txt')
    ed = os.path.join(D, 'results', 'estimate.txt')
    if os.path.exists(ed):
        a = [l for l in open(ec) if 'thread-seconds' not in l]
        b = [l for l in open(ed) if 'thread-seconds' not in l]
        print('estimate.txt (timing excluded):', 'SAME' if a == b else 'DIFFERENT')
    else:
        print('estimate.txt: not written in D')
    print(f'deterministic files D vs C: {same} same, {diff} different, {missing} missing')
    print('leftover tmp files in D:', [os.path.relpath(p, D) for p in glob.glob(f'{D}/**/*.tmp', recursive=True)])


if __name__ == '__main__':
    main()
