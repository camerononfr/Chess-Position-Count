"""V-J Part A.1: compare `cprgen ranks <seed> <chunk> <n>` with the Python re-implementation (vj_sampler.py).

    python -I a1_ranks_check.py <cprgen.exe> <scratchdir> <rawdir>
"""
import sys, os, subprocess, math
from fractions import Fraction
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vj_sampler import draw_ranks, N, NBITS

CPRGEN, SCRATCH, RAW = sys.argv[1:4]
PAIRS = [(20261204, 0, 20000), (20261204, 1, 20000), (20261204, 99, 20000), (20261204, 57, 5000),
         (20261204, 1000, 2000), (777, 0, 5000), (777, 37, 5000), (0, 0, 5000), (1, 3, 5000),
         (18446744073709551615, 2, 5000)]
BIG = (20261204, 7, 1000000)   # rejection-rate check (exact match of the rejection count too)

lines = []
def log(s):
    print(s, flush=True); lines.append(s)

p_rej = 1 - Fraction(N, 2 ** NBITS)
log(f'N = {N}; bits = {NBITS}; exact rejection probability 1 - N/2^{NBITS} = {float(p_rej):.9f}')
all_ok = True
tot_draws = tot_rej = 0
for seed, chunk, n in PAIRS + [BIG]:
    path = os.path.join(SCRATCH, f'ranks_{seed}_{chunk}_{n}.txt')
    with open(path, 'wb') as fo:
        p = subprocess.run([CPRGEN, 'ranks', str(seed), str(chunk), str(n)], stdout=fo, stderr=subprocess.PIPE)
    err = p.stderr.decode()
    c_rej = int([l for l in err.splitlines() if l.startswith('rejections')][0].split()[1])
    with open(path, 'rb') as f:
        data = f.read()
    crlf = b'\r\n' in data
    c_ranks = [int(x) for x in data.decode().split()]
    py_ranks, py_rej = draw_ranks(seed, chunk, n)
    same = c_ranks == py_ranks and c_rej == py_rej
    all_ok &= same
    tot_draws += n + py_rej; tot_rej += py_rej
    first_diff = next((i for i, (a, b) in enumerate(zip(c_ranks, py_ranks)) if a != b), None)
    log(f'seed {seed} chunk {chunk} n {n}: cprgen {len(c_ranks)} ranks, {c_rej} rejections, CRLF={crlf}; '
        f'python {len(py_ranks)} ranks, {py_rej} rejections; identical={same}'
        + ('' if same else f' first diff at {first_diff}') + f'; max rank < N: {max(c_ranks) < N}')
    if (seed, chunk, n) == BIG or True:
        a = n + py_rej
        rate = py_rej / a
        se = math.sqrt(float(p_rej) * (1 - float(p_rej)) / a)
        log(f'    rejection rate {rate:.6f} (expected {float(p_rej):.6f}, SE {se:.6f}, z = {(rate - float(p_rej)) / se:+.2f})')
rate = tot_rej / tot_draws
se = math.sqrt(float(p_rej) * (1 - float(p_rej)) / tot_draws)
log(f'pooled: {tot_rej} rejections in {tot_draws} attempts = {rate:.6f}; expected {float(p_rej):.6f}; '
    f'z = {(rate - float(p_rej)) / se:+.2f}')
log(f'ALL IDENTICAL: {all_ok}')
with open(os.path.join(RAW, 'a1_ranks_check.txt'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
