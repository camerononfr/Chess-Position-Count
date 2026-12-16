"""V-M (session 6 review): own comparison of the crash test's run A (undisturbed) and run B (killed twice, resumed).

Every file under A and B is listed; files present in only one run are reported; common files are compared byte for byte
and the differing ones are classified. For files expected to differ only in timing (done.json, meta.json, config.json,
progress files, texel progress.txt), the non-timing content is compared: done.json without timing keys; meta.json
without 'seconds'; config.json without name/outdir. Pass files (out00..) are compared too. Leftover temporary files
(*.tmp, tmp_* dirs, *.one*) in B are listed.
Usage: python -I vm_crash_compare.py D:/tools/runs/s6_crash/A D:/tools/runs/s6_crash/B
"""
import sys, os, json, filecmp, collections

TIMING_DONE = {'s1_thread_seconds', 'chunk_wall_seconds', 'finished'}


def files(root):
    out = set()
    for d, _, fs in os.walk(root):
        for f in fs:
            out.add(os.path.relpath(os.path.join(d, f), root).replace('\\', '/'))
    return out


def norm(rel, path):
    base = os.path.basename(rel)
    if rel.endswith('.done.json'):
        j = json.load(open(path))
        j['gen'].pop('seconds', None)
        return {k: v for k, v in j.items() if k not in TIMING_DONE}
    if base == 'meta.json':
        j = json.load(open(path))
        j.pop('seconds', None)
        return j
    if rel == 'config.json':
        j = json.load(open(path))
        j.pop('name', None)
        j.pop('outdir', None)
        return j
    if base.endswith('.stats'):
        return [l for l in open(path).read().split('\n') if not l.startswith('seconds')]
    if rel == 'results/estimate.txt':
        return [l for l in open(path).read().split('\n') if 'thread-seconds' not in l]
    if rel == 'results/estimate.json':
        j = json.load(open(path))
        j.pop('timing', None)
        return j
    if rel == 'results/replay.tsv':
        return sorted(open(path).read().splitlines())
    return None


def main(A, B):
    fa, fb = files(A), files(B)
    print(f'A: {len(fa)} files; B: {len(fb)} files')
    only_a, only_b = sorted(fa - fb), sorted(fb - fa)
    print(f'only in A ({len(only_a)}):', only_a[:20])
    print(f'only in B ({len(only_b)}):', only_b[:20])
    same = collections.Counter()
    diff_ok = collections.Counter()
    diff_bad = []
    for rel in sorted(fa & fb):
        kind = rel.split('/')[0] + '/' + (os.path.splitext(rel)[1] or os.path.basename(rel))
        if filecmp.cmp(os.path.join(A, rel), os.path.join(B, rel), shallow=False):
            same[kind] += 1
            continue
        base = os.path.basename(rel)
        if rel in ('progress.log', 'progress.json') or base == 'progress.txt':
            diff_ok[kind + ' (timing/log)'] += 1
            continue
        na, nb = norm(rel, os.path.join(A, rel)), norm(rel, os.path.join(B, rel))
        if na is not None and na == nb:
            diff_ok[kind + ' (same apart from timing)'] += 1
        else:
            diff_bad.append(rel)
    print('byte-identical by kind:', dict(same))
    print('different only in timing/logs:', dict(diff_ok))
    print(f'REAL differences ({len(diff_bad)}):', diff_bad)
    leftovers = [f for f in fb if f.endswith('.tmp') or '/tmp_' in f or '.one' in f]
    print('leftover temporary files in B:', leftovers)
    # all stage-2 pass files byte-identical?
    passes = [r for r in fa & fb if '/out' in r and r.split('/')[-1].startswith('out')]
    print(f'stage-2 pass files common to A and B: {len(passes)}, identical: '
          f'{sum(filecmp.cmp(os.path.join(A, r), os.path.join(B, r), shallow=False) for r in passes)}')
    ok = not diff_bad and not only_a and all(f.split('/')[-1] in ('A_console.txt',) for f in only_b)
    print('RESULT:', 'PASS' if not diff_bad else 'FAIL', '(files only in one run listed above)')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
