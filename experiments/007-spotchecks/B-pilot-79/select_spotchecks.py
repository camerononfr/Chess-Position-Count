"""Pick (a) 50 random sampled ranks for cpr unrank spot-check (plus every rank that ended 'legal',
since those carry the estimate), and (b) 150 random positions rejected by the old static classifier.
Selection uses Python's random.Random with a fixed, recorded seed."""
import random
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])  # experiments/002-pilot-pipeline
OUT = Path(sys.argv[2])   # experiments/007-spotchecks/B-pilot-79
SEED_RANKS = 20261203_1
SEED_ILLEGAL = 20261203_2


def load(name):
    out = []
    with open(ROOT / name, encoding="utf-8", newline="") as f:
        header = f.readline().rstrip("\r\n").split("\t")
        for line in f:
            line = line.rstrip("\r\n")
            if line:
                out.append(dict(zip(header, line.split("\t"))))
    return out


rows = load("sample_1000.tsv")
resolved = load("sample_1000_resolved.tsv")
assert len(rows) == 1000 and len(resolved) == 1000

rnd = random.Random(SEED_RANKS)
rank_idx = sorted(rnd.sample(range(1000), 50))
legal_idx = [int(r["idx"]) for r in resolved if r["status"] == "legal"]
all_idx = sorted(set(rank_idx) | set(legal_idx))
with open(OUT / "cpr_ranks_idx.txt", "w", newline="\n") as f:
    for i in all_idx:
        f.write(f"{i}\t{'R' if i in rank_idx else '-'}{'L' if i in legal_idx else '-'}\n")
with open(OUT / "cpr_ranks.txt", "w", newline="\n") as f:
    for i in all_idx:
        f.write(rows[i]["rank"] + "\n")
print(f"random rank idx (seed {SEED_RANKS}): {rank_idx}")
print(f"legal idx: {len(legal_idx)}; union to unrank: {len(all_idx)}")

static_illegal = [int(r["idx"]) for r in rows if r["status"] == "illegal"]
print("static-classifier illegal rows:", len(static_illegal))
rnd2 = random.Random(SEED_ILLEGAL)
pick = sorted(rnd2.sample(static_illegal, 150))
with open(OUT / "illegal150.tsv", "w", newline="\n") as f:
    f.write("idx\tfen\told_reason\n")
    for i in pick:
        f.write(f"{i}\t{rows[i]['fen']}\t{rows[i]['reason']}\n")
print(f"illegal pick (seed {SEED_ILLEGAL}): {pick}")
