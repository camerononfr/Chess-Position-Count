"""C37 review, part B3: find more legal near-misses (walk seeds) for targets that have no saved near-miss proof.

From the perturbations the certifier left UNKNOWN with a surviving witness (perturbS_cert300k), take up to K per
target (key-square-touching single-unit moves first, then other kinds), run texel proof-game search on each with a
time cap, replay every returned proof from the start position, and save the replayed ones as seeds
(JSON list of {label, uci, fen4}) for walks.py --extra.
"""
import argparse
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attack import run_texel  # noqa: E402
from common import SCRATCH, now, replay_san, fen4  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--cert", required=True)
    ap.add_argument("--targets", required=True, help="comma-separated target indices")
    ap.add_argument("--per-target", type=int, default=4)
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    meta = [json.loads(l) for l in open(args.meta, encoding="utf-8")]
    cert = [json.loads(l) for l in open(args.cert, encoding="utf-8")]
    want = [int(x) for x in args.targets.split(",")]
    rng = random.Random(4103)
    log = open(args.out + ".log", "w", encoding="utf-8", newline="\n")
    seeds, tried = [], []
    for t in want:
        cands = [m for m, r in zip(meta, cert) if m["target"] == t and r["reason"] == "UNKNOWN_SURVIVING_WITNESS"]
        rng.shuffle(cands)

        def pri(m):
            ks = set(m.get("key_squares", []))
            touch = bool(set(re.findall(r"[a-h][1-8]", m["desc"])) & ks)
            return (0 if touch else 1, 0 if m["desc"].startswith("move") else 1)
        cands.sort(key=pri)
        got = 0
        for k, m in enumerate(cands[:args.per_target]):
            work = os.path.join(SCRATCH, "seedhunt", f"t{t:02d}_{k}")
            status, proof, sec = run_texel(m["fen4"], work, args.timeout)
            rec = {"target": t, "desc": m["desc"], "fen4": m["fen4"], "texel": status, "sec": sec}
            if proof is not None:
                try:
                    b, ucis = replay_san(proof)
                    if fen4(b) == m["fen4"]:
                        rec["texel"] = "LEGAL_REPLAYED"
                        seeds.append({"label": f"T{t:02d}_{m['desc'].replace(' ', '_')}", "uci": ucis,
                                      "fen4": m["fen4"]})
                        got += 1
                except ValueError as e:
                    rec["replay_error"] = str(e)
            tried.append(rec)
            log.write(f"{now()} {json.dumps(rec)}\n")
            log.flush()
    json.dump(seeds, open(args.out + ".json", "w", encoding="utf-8"), indent=1)
    s = f"{now()} tried {len(tried)}, replayed seeds {len(seeds)}: " + ", ".join(x["label"] for x in seeds)
    log.write(s + "\n")
    print(s)


if __name__ == "__main__":
    main()
