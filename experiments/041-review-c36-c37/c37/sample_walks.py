"""Seeded subsample of walk positions: up to K per seed, skipping seeds/positions already certified.

Usage: sample_walks.py <walks.jsonl> <done_cert.jsonl or -> <K> <out_prefix> [skip_seed1,skip_seed2,...]
"""
import json
import random
import sys


def main():
    src, done, k, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    skip = set(sys.argv[5].split(",")) if len(sys.argv) > 5 and sys.argv[5] else set()
    recs = [json.loads(l) for l in open(src, encoding="utf-8")]
    done_f = set()
    if done != "-":
        done_f = {json.loads(l)["fen4"] for l in open(done, encoding="utf-8")}
    by = {}
    for r in recs:
        if r["seed"] in skip or r["fen4"] in done_f:
            continue
        by.setdefault(r["seed"], []).append(r)
    rng = random.Random(4104)
    pick = []
    for s, lst in by.items():
        rng.shuffle(lst)
        pick += lst[:k]
        print(f"{s}: {min(k, len(lst))} of {len(lst)}")
    with open(out + ".fen", "w", encoding="utf-8", newline="\n") as f:
        for r in pick:
            f.write(r["fen4"] + "\n")
    with open(out + ".jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in pick:
            f.write(json.dumps(r) + "\n")
    print("total", len(pick))


if __name__ == "__main__":
    main()
