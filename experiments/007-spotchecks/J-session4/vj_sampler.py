"""V-J: independent Python re-implementation of the cprgen rank sampler (experiment 016).

Written from the algorithm description (Blackman & Vigna's reference xoshiro256** / splitmix64 / jump), not by
translating cprgen.cpp line by line.

    python -I vj_sampler.py ranks <seed> <chunk> <n>      -> n ranks, one per line; rejections to stderr
"""
import sys

M64 = (1 << 64) - 1
N = 8726713169886222032347729969256422370854716254
NBITS = N.bit_length()          # 153
TOPMASK = (1 << (NBITS - 128)) - 1


def splitmix64_stream(x):
    while True:
        x = (x + 0x9E3779B97F4A7C15) & M64
        z = x
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
        yield z ^ (z >> 31)


def rotl(x, k):
    return ((x << k) | (x >> (64 - k))) & M64


class Xoshiro256ss:
    JUMP = (0x180EC6D33CFD0ABA, 0xD5A61266F0C9392C, 0xA9582618E03FC9AA, 0x39ABDC4529B1661C)

    def __init__(self, seed):
        g = splitmix64_stream(seed & M64)
        self.s = [next(g) for _ in range(4)]

    def next(self):
        s0, s1, s2, s3 = self.s
        result = (rotl((s1 * 5) & M64, 7) * 9) & M64
        t = (s1 << 17) & M64
        s2 ^= s0
        s3 ^= s1
        s1 ^= s2
        s0 ^= s3
        s2 ^= t
        s3 = rotl(s3, 45)
        self.s = [s0, s1, s2, s3]
        return result

    def jump(self):
        acc = [0, 0, 0, 0]
        for word in self.JUMP:
            for b in range(64):
                if (word >> b) & 1:
                    acc = [a ^ x for a, x in zip(acc, self.s)]
                self.next()
        self.s = acc


def chunk_stream(seed, chunk):
    g = Xoshiro256ss(seed)
    for _ in range(chunk):
        g.jump()
    return g


def draw_ranks(seed, chunk, n):
    """Return (ranks, rejections)."""
    g = chunk_stream(seed, chunk)
    out, rej = [], 0
    while len(out) < n:
        r0 = g.next(); r1 = g.next(); r2 = g.next() & TOPMASK
        r = r0 | (r1 << 64) | (r2 << 128)
        if r < N:
            out.append(r)
        else:
            rej += 1
    return out, rej


if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'ranks':
        rs, rej = draw_ranks(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
        sys.stdout.write(''.join(f'{r}\n' for r in rs))
        sys.stderr.write(f'rejections {rej}\n')
    else:
        sys.exit(__doc__)
