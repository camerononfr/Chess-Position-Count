"""V-M (session 6 review): how often does the new stage 2's FIRST step say `illegal:` on stage-1 candidates?

With bare FENs and TEXEL_PATCH_NFI unset, the first pass of stage 2 (and of every retry / fallback run) is texel's
computeExtProofKernel with useNonForcedIrreversible = true (C10 bug active). Its `illegal:` verdicts are now untrusted
(rewritten to unknown), so each one becomes an unknown unless the retries/fallback prove the position. This script runs
exactly that step (`texelutil -j 1 proofgame -f`, env TEXEL_PATCH_EP=1, NFI unset, as stage 1 runs it but without NFI)
on a list of candidates, in 4 parallel processes (below-normal priority, 1200 s cap each), and counts the verdicts.
  set 'pilot': the 1e7 pilot's 2,851 stage-2 positions (truth known: 2,850 legal with replayed proofs, #13 illegal);
  set 'dry':   all 56,678 stage-1 candidates of the session-6 dry run (seed 20261206, chunk 0).
Usage: python -I vm_kernel_rate.py pilot|dry
"""
import sys, os, subprocess, time, json

TEXEL = 'D:/tools/builds/texel-patched/texelutil.exe'
MINGW = 'D:/tools/winlibs/mingw64/bin'
SCR = 'D:/tools/tmp/vm/kr'
NPROC = 4


def fen4(l):
    return ' '.join(l.split()[:4])


def status(l):
    p = l.split()
    return p[6].rstrip(':') if len(p) > 6 else 'missing'


def env_no_nfi():
    e = {k: v for k, v in os.environ.items() if not k.upper().startswith('TEXEL_PATCH')}
    e['PATH'] = MINGW + os.pathsep + e.get('PATH', '')
    e['TEXEL_PATCH_EP'] = '1'
    return e


def load(which):
    if which == 'pilot':
        rows = [l.rstrip('\n').split('\t', 4) for l in open('D:/tools/runs/pilot1e7/s2/selected.tsv', encoding='utf-8') if l.strip()]
        return [fen4(r[4]) + ' 0 1' for r in rows]
    rows = [l.rstrip('\n') for l in open('D:/tools/runs/s6_dryrun/s1/c000000.s1.txt', encoding='utf-8') if l.strip()]
    return [fen4(l) + ' 0 1' for l in rows if status(l) in ('unknown', 'legal')]


def main(which):
    fens = load(which)
    d = os.path.join(SCR, which)
    os.makedirs(d, exist_ok=True)
    parts = [fens[i::NPROC] for i in range(NPROC)]
    procs = []
    t0 = time.time()
    for i, part in enumerate(parts):
        inp, out = os.path.join(d, f'in{i}.txt'), os.path.join(d, f'out{i}.txt')
        open(inp, 'w', encoding='utf-8', newline='\n').write('\n'.join(part) + '\n')
        procs.append((subprocess.Popen([TEXEL, '-j', '1', 'proofgame', '-f'], stdin=open(inp, 'rb'),
                                       stdout=open(out, 'wb'), stderr=subprocess.DEVNULL, env=env_no_nfi(),
                                       creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS), inp, out))
    rcs = []
    for p, inp, out in procs:
        try:
            rcs.append(p.wait(timeout=max(1, 1200 - (time.time() - t0))))
        except subprocess.TimeoutExpired:
            p.kill()
            rcs.append('timeout')
    secs = time.time() - t0
    res = {}
    for i, (p, inp, out) in enumerate(procs):
        a = [l.strip() for l in open(inp, encoding='utf-8') if l.strip()]
        b = [l.strip() for l in open(out, encoding='utf-8') if l.strip()]
        for x, y in zip(a, b):
            assert fen4(x) == fen4(y)
            res[fen4(x)] = y
    st = {}
    for y in res.values():
        st[status(y)] = st.get(status(y), 0) + 1
    print(f'set {which}: {len(fens)} positions ({len(set(fen4(f) for f in fens))} distinct), {len(res)} with output; '
          f'rc {rcs}; wall {secs:.0f} s (4 processes)')
    print('verdicts of the stage-2 first step (EP=1, NFI unset):', st)
    ill = [y for y in res.values() if status(y) == 'illegal']
    for y in ill:
        print('  illegal:', y[:220])
    json.dump(sorted(fen4(y) for y in ill), open(os.path.join(d, 'illegal_fens.json'), 'w'))
    if which == 'pilot':
        unk24 = [fen4(l) for l in open('C:/Users/eljay/Music/Chess Positions/experiments/022-pilot-unknowns/fens24.txt') if l.strip()]
        pos13 = unk24[12]
        print('pilot #13 verdict:', status(res[pos13]), res[pos13][60:160])
        others = [y for y in ill if fen4(y) != pos13]
        print(f'known-legal pilot positions given illegal: by the NFI-unset first step: {len(others)} of {len(res) - 1}')


if __name__ == '__main__':
    main(sys.argv[1])
