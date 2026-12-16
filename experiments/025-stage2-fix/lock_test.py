"""Session 6: test of the runner lock and of stop_big.cmd (after V-M's finding that two runners crash each other).

Works on COPIES in D:/tools/tmp/s6/stoptest (pipeline.py, estimate.py, retro.py, stop_big.cmd, and a big_run.json that
is smoke.json with outdir D:/tools/runs/s6_lock), so the real big_run.json and its outdir are not touched (the big run
is not started while this runs).
  1. start runner R1 (python -I pipeline.py run big_run.json, cwd = the copy dir);
  2. once its first chunk is done, start runner R2 on the same outdir: it must exit at once with the lock message,
     and R1 must keep running;
  3. run the copied stop_big.cmd: R1 and all its texel processes must be gone;
  4. resume (R3) to completion; results must equal the final-code smoke run (same config, other outdir).
Usage: python -I lock_test.py   (writes lock_test_output.txt)
"""
import os, sys, time, json, glob, shutil, subprocess, filecmp
HERE = os.path.dirname(os.path.abspath(__file__))
BIG = os.path.join(os.path.dirname(HERE), '018-big-run')
T = 'D:/tools/tmp/s6/stoptest'
OUT = 'D:/tools/runs/s6_lock'
REF = 'D:/tools/runs/s6_smoke_final'
LOG = os.path.join(HERE, 'lock_test_output.txt')
PY = sys.executable


def say(m):
    line = time.strftime('%H:%M:%S ') + m
    print(line, flush=True)
    open(LOG, 'a', encoding='utf-8').write(line + '\n')


def procs():
    ps = subprocess.run(['powershell', '-NoProfile', '-Command',
                         "Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'python.exe' -and $_.CommandLine "
                         "-like '*pipeline.py run big_run.json*') -or $_.Name -eq 'texelutil.exe' } | "
                         "ForEach-Object { '' + $_.ProcessId + ' ' + $_.Name }"], capture_output=True, text=True).stdout
    return [l for l in ps.splitlines() if l.strip()]


def main():
    if os.path.exists(LOG):
        os.remove(LOG)
    shutil.rmtree(T, ignore_errors=True)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(T)
    for f in ('pipeline.py', 'estimate.py', 'retro.py', 'stop_big.cmd'):
        shutil.copy(os.path.join(BIG, f), T)
    cfg = json.load(open(os.path.join(HERE, 'smoke.json')))
    cfg['outdir'] = OUT
    json.dump(cfg, open(os.path.join(T, 'big_run.json'), 'w'))
    say(f'processes matching before start: {procs()}')
    r1 = subprocess.Popen([PY, '-I', 'pipeline.py', 'run', 'big_run.json'], cwd=T,
                          stdout=open(f'{OUT}_R1.txt', 'wb'), stderr=subprocess.STDOUT)
    while not glob.glob(f'{OUT}/s1/c*.done.json'):
        time.sleep(0.3)
    r2 = subprocess.run([PY, '-I', 'pipeline.py', 'run', 'big_run.json'], cwd=T, capture_output=True, text=True,
                        timeout=120)
    say(f'R2 (second runner) rc={r2.returncode}; message: {(r2.stdout + r2.stderr).strip()[:300]}')
    say(f'R1 still running after R2: {r1.poll() is None}')
    ok2 = r2.returncode != 0 and 'another runner' in (r2.stdout + r2.stderr) and r1.poll() is None
    time.sleep(2)
    say(f'processes before stop_big.cmd: {len(procs())} ({procs()[:6]})')
    st = subprocess.run(['cmd', '/c', os.path.normpath(os.path.join(T, 'stop_big.cmd'))], cwd=os.path.normpath(T),
                        input='\n', capture_output=True, text=True, timeout=120)   # the newline answers `pause`
    say(f'stop_big.cmd output: {st.stdout.strip()!r} stderr: {st.stderr.strip()!r}')
    time.sleep(3)
    left = procs()
    say(f'R1 exit code after stop: {r1.poll()}; processes left: {left}')
    ok3 = r1.poll() is not None and not left
    r3 = subprocess.run([PY, '-I', 'pipeline.py', 'run', 'big_run.json'], cwd=T, capture_output=True, text=True,
                        timeout=3600)
    say(f'R3 (resume) rc={r3.returncode}')
    same = diff = 0
    for pat in ('gen/*.surv.tsv', 's1/*.s1.txt', 's2/selected.tsv', 's2/batches/*/final.txt', 'results/s2_results.txt'):
        for fa in sorted(glob.glob(f'{REF}/{pat}')):
            fb = os.path.join(OUT, os.path.relpath(fa, REF))
            if os.path.exists(fb) and filecmp.cmp(fa, fb, shallow=False):
                same += 1
            else:
                diff += 1
                say(f'DIFF {os.path.relpath(fa, REF)}')
    ea = [l for l in open(f'{REF}/results/estimate.txt') if 'thread-seconds' not in l]
    eb = [l for l in open(f'{OUT}/results/estimate.txt') if 'thread-seconds' not in l]         if os.path.exists(f'{OUT}/results/estimate.txt') else ['(missing)']
    say(f'vs final-code smoke run {REF}: {same} files same, {diff} different; estimate {"SAME" if ea == eb else "DIFFERENT"}')
    ok4 = r3.returncode == 0 and diff == 0 and ea == eb
    say(f'RESULT: second runner refused {ok2}; stop_big.cmd stops everything {ok3}; resume identical {ok4} -> '
        + ('PASS' if ok2 and ok3 and ok4 else 'FAIL'))


if __name__ == '__main__':
    main()
