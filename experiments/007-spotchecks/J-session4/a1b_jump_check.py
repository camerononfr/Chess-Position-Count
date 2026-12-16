"""V-J Part A.1b: is jump() really 2^128 steps of xoshiro256**?  And do the reference test vectors match?

Builds the 256x256 GF(2) matrix T of one xoshiro256 state step (by stepping the 256 unit states), computes
T^(2^128) by 128 squarings, applies it to seeded states and compares with Xoshiro256ss.jump() (the same jump
polynomial cprgen.cpp uses; A.1 showed cprgen and this Python code produce identical streams).
    python -I a1b_jump_check.py <rawdir>
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vj_sampler import Xoshiro256ss, splitmix64_stream, M64

RAW = sys.argv[1]
out = []
def say(s):
    print(s, flush=True); out.append(s)

def pack(s):
    return s[0] | (s[1] << 64) | (s[2] << 128) | (s[3] << 192)

def unpack(v):
    return [(v >> (64 * i)) & M64 for i in range(4)]

def step_state(v):
    g = Xoshiro256ss.__new__(Xoshiro256ss); g.s = unpack(v); g.next(); return pack(g.s)

cols = [step_state(1 << j) for j in range(256)]   # T e_j

def apply(cols, v):
    r = 0; j = 0
    while v:
        if v & 1:
            r ^= cols[j]
        v >>= 1; j += 1
    return r

def compose(A, B):   # A after B
    return [apply(A, b) for b in B]

# linearity sanity: T(x xor y) = T x xor T y on random-ish states
x, y = 0x123456789ABCDEF0FEDCBA9876543210 * 7919, 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0 << 64
say(f'linearity check: {step_state(x ^ y) == step_state(x) ^ step_state(y)}; matrix == stepping on x: {apply(cols, x) == step_state(x)}')

M = cols
for _ in range(128):
    M = compose(M, M)
ok_all = True
for seed in (20261204, 777, 0, 1):
    g = Xoshiro256ss(seed)
    v0 = pack(g.s)
    g.jump()
    ok = pack(g.s) == apply(M, v0)
    g.jump()
    ok2 = pack(g.s) == apply(M, apply(M, v0))
    ok_all &= ok and ok2
    say(f'seed {seed}: jump() == T^(2^128): {ok}; two jumps == T^(2^129): {ok2}')

# reference vectors (Vigna's published test values, from memory -- informative only)
g = Xoshiro256ss.__new__(Xoshiro256ss); g.s = [1, 2, 3, 4]
say('xoshiro256** from state {1,2,3,4}, first 6 outputs: ' + ' '.join(str(g.next()) for _ in range(6)))
sm = splitmix64_stream(1234567)
say('splitmix64(1234567), first 5 outputs: ' + ' '.join(str(next(sm)) for _ in range(5)))
say(f'JUMP == T^(2^128) for all seeds: {ok_all}')
with open(os.path.join(RAW, 'a1b_jump_check.txt'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(out) + '\n')
