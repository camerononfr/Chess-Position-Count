"""Pick a manageable subset of perturbB (the full 25,421 do not fit the CPU left over by the big run).

Key squares of a target = squares named in its own 039 certificate as the obstruction's piece/component/arrival
(fields "square", "pre_square", "component", event names "arr(..,sq)"). For each target we take up to K_KEY
perturbations whose description touches a key square (move from/to, swap, retype, recolor, remove) and K_RND
others at random, plus the side-to-move flip. Seeded.
"""
import json
import os
import random
import re
import sys

REPO = r"C:\Users\eljay\Music\Chess Positions"
K_KEY, K_RND, SEED = 70, 30, 41


def main():
    out = sys.argv[1]
    src = sys.argv[2]
    certs = json.load(open(os.path.join(REPO, r"experiments\039-hard-pos-certifier\certificates_18.json"),
                           encoding="utf-8"))["results"]
    keysq = {}
    for r in certs:
        s = json.dumps(r["certificate"])
        sq = set(re.findall(r'"(?:square|pre_square)": "([a-h][1-8])"', s))
        sq |= set(re.findall(r"arr\([WB][A-Za-z]+,([a-h][1-8])\)", s))
        for comp in re.findall(r'"component": \[([^\]]*)\]', s):
            sq |= set(re.findall(r"[a-h][1-8]", comp))
        keysq[r["index"]] = sq
    recs = [json.loads(l) for l in open(src, encoding="utf-8")]
    rng = random.Random(SEED)
    chosen = []
    for t in range(18):
        mine = [r for r in recs if r["target"] == t]
        ks = keysq[t]

        def touches(desc):
            return bool(set(re.findall(r"[a-h][1-8]", desc)) & ks)
        key = [r for r in mine if r["desc"] != "stm" and ks and touches(r["desc"])]
        rest = [r for r in mine if r["desc"] != "stm" and r not in key]
        stm = [r for r in mine if r["desc"] == "stm"]
        rng.shuffle(key)
        rng.shuffle(rest)
        pick = stm + key[:K_KEY] + rest[:K_RND + max(0, K_KEY - len(key))]
        for r in pick:
            r["key_squares"] = sorted(ks)
        chosen.extend(pick)
        print(f"target {t}: key squares {sorted(ks)}; key-touching {len(key)}; picked {len(pick)}")
    with open(out + ".fen", "w", encoding="utf-8", newline="\n") as f:
        for r in chosen:
            f.write(r["fen4"] + "\n")
    with open(out + ".jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in chosen:
            f.write(json.dumps(r) + "\n")
    print("total", len(chosen))


if __name__ == "__main__":
    main()
