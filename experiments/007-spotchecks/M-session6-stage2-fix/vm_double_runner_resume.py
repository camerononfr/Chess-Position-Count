"""V-M: follow-up to vm_double_runner.py: resume outdir D (left behind by the two crashed concurrent runners) with ONE
runner and compare its deterministic files with the clean reference C, to see whether the double start left any
corruption that a resume would carry into the results.
Usage: python -I vm_double_runner_resume.py
"""
import os, glob, subprocess, filecmp, time
BIG = r'C:\Users\eljay\Music\Chess Positions\experiments\018-big-run'
ROOT = 'D:/tools/tmp/vm/double'
PY = r'D:\tools\venv\Scripts\python.exe'


def main():
    t0 = time.time()
    r = subprocess.run([PY, '-I', 'pipeline.py', 'run', f'{ROOT}/D.json'], cwd=BIG,
                       stdout=open(f'{ROOT}/D3_resume_console.txt', 'wb'), stderr=subprocess.STDOUT)
    print(f'single-runner resume of D: rc {r.returncode}, {time.time() - t0:.0f} s')
    C, D = f'{ROOT}/C', f'{ROOT}/D'
    same = diff = missing = 0
    for pat in ('gen/*.surv.tsv', 'gen/*.surv.fen', 's1/*.s1.txt', 's2/selected.tsv', 's2/batches/*/final.txt',
                'results/s2_results.txt', 'results/replay.tsv'):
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
    a = [l for l in open(f'{C}/results/estimate.txt') if 'thread-seconds' not in l]
    b = [l for l in open(f'{D}/results/estimate.txt') if 'thread-seconds' not in l] if os.path.exists(f'{D}/results/estimate.txt') else None
    print('estimate.txt (timing excluded):', 'SAME' if a == b else 'DIFFERENT/missing')
    print(f'deterministic files D (after resume) vs C: {same} same, {diff} different, {missing} missing')
    print(''.join(a))


if __name__ == '__main__':
    main()
