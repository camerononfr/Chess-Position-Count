"""V-H: compare exact_recount.py outputs with experiment 015's count_output_*.txt and with the claimed totals.
Usage: python -I compare_recount.py <dir with recount_*.txt> <015 dir>"""
import sys, os, re

rdir, d015 = sys.argv[1:3]
CLAIM = {('tromp', 'cpr'): 8726713169886222032347729969256422370854716254,
         ('tromp', 'head'): 8727878536878208144190883427864082859392620550,
         ('colour', 'cpr'): 5276902434815015936517158933313844442639267630,
         ('colour', 'head'): 5277601197936340248908216947114238374379880006}

def read_recount(name):
    p = os.path.join(rdir, f'recount_{name}.txt')
    if not os.path.exists(p):
        return None
    cases = {}
    for l in open(p):
        m = re.match(r'([wb]) (\S+)\s+(\S+)\s+noEP (\d+) EP (\d+)', l)
        if m:
            cases[(m.group(2), m.group(3))] = (int(m.group(4)), int(m.group(5)))
    return cases if len(cases) == 16 else None

def read_015(rule, ep):
    cases = {}
    for l in open(os.path.join(d015, f'count_output_{rule}_{ep}.txt')):
        m = re.match(r'\s+(\S+)\s+(\S+)\s+noEP (\d+)\s+EP (\d+)', l)
        if m:
            cases[(m.group(1), m.group(2))] = (int(m.group(3)), int(m.group(4)))
    return cases

def mirror(case):   # (white rights, black rights) -> the colour-swapped, flipped case
    w, b = case
    sw = lambda s, up: ('-' if s == '-' else (s.upper() if up else s.lower()))
    return (sw(b, True), sw(w, False))

R = {n: read_recount(n) for n in ['tromp_cpr_w', 'tromp_cpr_b', 'tromp_head_w_eponly', 'colour_cpr_w',
                                   'colour_cpr_b', 'colour_head_w_eponly', 'colour_head_b_eponly']}
for n, v in R.items():
    print(f'{n}: {"complete" if v else "MISSING/INCOMPLETE"}')
ok = True
for rule in ('tromp', 'colour'):
    w = R[f'{rule}_cpr_w']
    for ep in ('cpr', 'head'):
        if w is None:
            continue
        ref = read_015(rule, ep)
        if ep == 'cpr':
            mine_w = w
        else:
            e = R.get(f'{rule}_head_w_eponly')
            if e is None:
                continue
            mine_w = {k: (w[k][0], e[k][1]) for k in w}
        diffs = [k for k in ref if ref[k] != mine_w.get(k)]
        wtm = sum(a + b for a, b in mine_w.values())
        print(f'{rule}/{ep}: WTM per-case vs 015 count_output: {"all 16 x 2 equal" if not diffs else "DIFFER " + str(diffs)}')
        ok &= not diffs
        # BTM explicit
        if ep == 'cpr':
            b = R.get(f'{rule}_cpr_b')
        else:
            bb, be = R.get(f'{rule}_cpr_b'), R.get(f'{rule}_head_b_eponly')
            b = {k: (bb[k][0], be[k][1]) for k in bb} if bb and be else None
        if b:
            btm = sum(x + y for x, y in b.values())
            mir = all(b[k] == mine_w[mirror(k)] for k in b)
            tot = wtm + btm
            print(f'    WTM {wtm}\n    BTM {btm}  (BTM == WTM: {btm == wtm}; every BTM case == mirrored WTM case: {mir})')
            print(f'    total WTM+BTM {tot}  claimed {CLAIM[(rule, ep)]}  -> {"MATCH" if tot == CLAIM[(rule, ep)] else "MISMATCH"}')
            ok &= btm == wtm and mir and tot == CLAIM[(rule, ep)]
        else:
            print(f'    WTM {wtm}; 2*WTM {2 * wtm} claimed {CLAIM[(rule, ep)]} -> {"MATCH" if 2 * wtm == CLAIM[(rule, ep)] else "MISMATCH"} (BTM not computed explicitly)')
            ok &= 2 * wtm == CLAIM[(rule, ep)]
print('ALL OK' if ok else 'SOME CHECK FAILED')
