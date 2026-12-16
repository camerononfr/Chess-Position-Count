# V-G: draw 300 random lines (seed 'V-G-c12-2026-12-03') from tromp_legal1k.fen + tromp_illegal1k.fen
import random, sys, pathlib
src = pathlib.Path(sys.argv[1])
lines = []
for name in ("tromp_legal1k.fen", "tromp_illegal1k.fen"):
    lines += [l.rstrip("\r\n") for l in open(src / name, encoding="utf-8") if l.strip()]
assert len(lines) == 2000, len(lines)
rng = random.Random("V-G-c12-2026-12-03")
idx = sorted(rng.sample(range(len(lines)), 300))
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    for i in idx:
        f.write(lines[i] + "\n")
print("legal-part", sum(i < 1000 for i in idx), "illegal-part", sum(i >= 1000 for i in idx))
