"""V-M: run the session-6 estimate.py (unchanged import from experiments/018-big-run) on a COPY of the 1e7 pilot's
inputs (D:/tools/tmp/vm/pilot_copy: s1/*.done.json, s2/selected.tsv, results/s2_results.txt, results/replay.tsv) and
compare every number with the pilot's own results/estimate.json (written by the session-4 estimator). The pilot has
no stage-2 'illegal' lines, so the session-6 change must not change any number. Then a second copy with 3 of the
pilot's unknown lines rewritten as texel 'illegal:' lines checks that they still count as unknown (same numbers).
Usage: python -I vm_new_estimator_on_pilot.py
"""
import sys, os, json, shutil
BIG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '018-big-run')
sys.path.insert(0, BIG)
import estimate as E

cfg = json.load(open('D:/tools/runs/pilot1e7/config.json'))
old = json.load(open('D:/tools/runs/pilot1e7/results/estimate.json'))
def flat(d, pre=''):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, pre + k + '.'))
        elif isinstance(v, (int, float)) or (isinstance(v, list) and v and isinstance(v[0], float)):
            out[pre + k] = v
    return out
keys = ('estimate_m_cpr_plus_B_omit', 'estimate_tromp_convention_m_full_plus_B', 'stage2_outcomes')
for label, edit in (('unchanged copy', False), ('3 unknowns rewritten as texel illegal:', True)):
    d = 'D:/tools/tmp/vm/pilot_copy'
    if edit:
        d2 = 'D:/tools/tmp/vm/pilot_copy_ill'
        shutil.rmtree(d2, ignore_errors=True)
        shutil.copytree(d, d2)
        L = open(f'{d2}/results/s2_results.txt', encoding='utf-8').read().splitlines()
        n = 0
        for i, l in enumerate(L):
            if l.split()[6] != 'legal:' and n < 3:
                L[i] = ' '.join(l.split()[:6]) + ' illegal: Other'
                n += 1
        open(f'{d2}/results/s2_results.txt', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
        d = d2
    new = E.main(cfg, d)
    fo, fn = flat({k: old[k] for k in keys}), flat({k: new[k] for k in keys})
    diffs = [k for k in fo if fo[k] != fn.get(k)]
    print(f'[{label}] compared {len(fo)} numbers with the pilot estimate.json: {len(diffs)} differ {diffs[:5]}')
    print('RESULT', label, 'PASS' if not diffs else 'FAIL')
