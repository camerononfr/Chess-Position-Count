"""V-H, H1(b): Monte Carlo check of N_BC(cpr) with our own multiplicity code (mult.py).
Input: file of 6-field FENs drawn uniformly from cpr's urposition space (field 6 = cpr's reported multiplicity).
X = m'(colour, cpr) / m(tromp, cpr);  N' = N * mean(X).  Also reports head-variant tallies vs field 6."""
import sys, math, collections
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mult import multiplicity
N = 8726713169886222032347729969256422370854716254
EXACT_CPR = 5276902434815015936517158933313844442639267630
n = 0; s = 0.0; s2 = 0.0
t = collections.Counter()
for line in open(sys.argv[1]):
    p = line.split()
    if len(p) < 6: continue
    fen = ' '.join(p[:4]); num1 = int(p[5])
    m = multiplicity(fen, 'tromp', 'cpr')
    mh = multiplicity(fen, 'tromp', 'head')
    if mh != num1: t['tromp-head m != reported num1'] += 1
    if m != num1: t['tromp-cpr m != reported num1 (C6 slice)'] += 1
    if m == 0:
        t['ERROR: draw with m_cpr = 0'] += 1
        continue
    m2 = multiplicity(fen, 'colour', 'cpr')
    m2h = multiplicity(fen, 'colour', 'head')
    if m2h == 0: t["head m'=0"] += 1
    elif m2h > num1: t["head m'>num1"] += 1
    elif m2h < num1: t["head 0<m'<num1"] += 1
    if m2 == 0: t["cpr m'=0"] += 1
    x = m2 / m
    n += 1; s += x; s2 += x * x
mean = s / n
sd = math.sqrt((s2 - n * mean * mean) / (n - 1)); se = sd / math.sqrt(n)
est = N * mean
print(f'file={sys.argv[1]} n={n}')
for k, v in sorted(t.items()): print(f'  {k}: {v}')
print(f"mean m'/m = {mean:.6f}  SE {se:.4e}")
print(f"N' estimate = {est:.6e}  95% CI [{N*(mean-1.96*se):.6e}, {N*(mean+1.96*se):.6e}]")
print(f"exact N_BC(cpr) = {EXACT_CPR:.6e}; (exact - est)/SE = {(EXACT_CPR/N - mean)/se:+.2f}")
