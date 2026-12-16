"""E5b: draw a fixed-seed random 3,000 lines from each of tromp_legal.fen / tromp_illegal.fen
(written by e5_recount.py), keeping the 008 saved verdict line for each, for later line-by-line compare.
usage: python -I e5_sample.py <workdir> <008 raw dir> <seed>"""
import sys, os, gzip, random
wd, raw, seed = sys.argv[1], sys.argv[2], int(sys.argv[3])
for fenf, outgz, tag in (("tromp_legal.fen", "tromp_legal.orig.out.gz", "legal"),
                         ("tromp_illegal.fen", "tromp_illegal.both.out.gz", "illegal")):
    fens = open(os.path.join(wd, fenf), encoding="utf-8").read().splitlines()
    saved = gzip.open(os.path.join(raw, outgz), "rt", encoding="utf-8").read().splitlines()
    assert len(fens) == len(saved) and all(s.startswith(f + " ") for f, s in zip(fens, saved))
    rng = random.Random(f"{seed}-{tag}")
    idx = sorted(rng.sample(range(len(fens)), 3000))
    with open(os.path.join(wd, f"s3k_{tag}.fen"), "w", encoding="utf-8", newline="\n") as f:
        f.writelines(fens[i] + "\n" for i in idx)
    with open(os.path.join(wd, f"s3k_{tag}.saved"), "w", encoding="utf-8", newline="\n") as f:
        f.writelines(saved[i] + "\n" for i in idx)
    print(tag, "population", len(fens), "sampled", len(idx), "first idx", idx[:5])
