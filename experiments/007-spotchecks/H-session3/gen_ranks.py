"""V-H: draw uniform ranks in [0, N_cpr) with Python's Mersenne Twister (randrange is exactly uniform)."""
import random, sys
N = 8726713169886222032347729969256422370854716254
seed, n = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
for _ in range(n):
    print(rng.randrange(N))
