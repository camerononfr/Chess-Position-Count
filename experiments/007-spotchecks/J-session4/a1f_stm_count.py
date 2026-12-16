import sys, math
HALF = 4363356584943111016173864984628211185427358127
n = w = 0
for l in sys.stdin.buffer:
    n += 1
    w += int(l) < HALF
print(f'{sys.argv[1]}: n {n}, white-to-move share {w/n:.6f}, z {(w - n/2)/math.sqrt(n/4):+.2f}', flush=True)
