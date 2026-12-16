"""Run the frozen certifier on a FEN file and save JSONL results + a summary. Any ILLEGAL verdict on an input file of
known-legal positions is a false positive; the summary lists them.

Usage: python -I run_cert.py --fens X.fen --out X_cert [--legal] [--max-nodes N ...]
"""
import argparse
import collections
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ENGINE, ENGINE_SHA256, run_engine, now  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fens", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--legal", action="store_true", help="inputs are known legal: ILLEGAL = false positive")
    ap.add_argument("--max-nodes", type=int, default=None)
    ap.add_argument("--max-kernels", type=int, default=None)
    ap.add_argument("--max-retro", type=int, default=None)
    ap.add_argument("--max-rank", type=int, default=None)
    ap.add_argument("--batch", type=int, default=50)
    args = ap.parse_args()
    h = hashlib.sha256(open(ENGINE, "rb").read()).hexdigest()
    assert h == ENGINE_SHA256, h
    fens = [l.strip() for l in open(args.fens, encoding="utf-8") if l.strip() and not l.startswith("#")]
    t0 = time.time()
    logf = open(args.out + ".log", "w", encoding="utf-8", newline="\n")

    def log(s):
        logf.write(s + "\n")
        logf.flush()

    log(f"{now()} start: {len(fens)} fens from {args.fens}; engine sha256 {h}")
    recs = []
    with open(args.out + ".jsonl", "w", encoding="utf-8", newline="\n") as f:
        for i in range(0, len(fens), args.batch):
            part = run_engine(fens[i:i + args.batch], batch=args.batch, max_nodes=args.max_nodes,
                              max_kernels=args.max_kernels, max_retro=args.max_retro, max_rank=args.max_rank,
                              tag=os.path.basename(args.out))
            for r in part:
                f.write(json.dumps(r) + "\n")
            f.flush()
            recs.extend(part)
            log(f"{now()} {len(recs)}/{len(fens)}; ILLEGAL so far {sum(r['verdict'] == 'ILLEGAL' for r in recs)}")
    cnt = collections.Counter((r["verdict"], r["reason"]) for r in recs)
    ill = [r for r in recs if r["verdict"] == "ILLEGAL"]
    lines = [f"{now()} done in {time.time() - t0:.1f} s; {len(recs)} positions; engine sha256 {h}",
             f"settings: nodes={args.max_nodes} kernels={args.max_kernels} retro={args.max_retro} rank={args.max_rank} "
             f"(None = certify.py defaults 20M/200k/4/64)"]
    for (v, rs), n in sorted(cnt.items()):
        lines.append(f"  {v:8s} {rs:32s} {n}")
    tms = sorted(r["elapsed_ms"] for r in recs)
    if tms:
        lines.append(f"  time ms: median {tms[len(tms) // 2]:.2f}, p99 {tms[int(len(tms) * 0.99)]:.1f}, max {tms[-1]:.1f}")
    if args.legal:
        lines.append(f"KNOWN-LEGAL INPUT: false ILLEGAL verdicts = {len(ill)}")
        for r in ill:
            lines.append(f"  FALSE POSITIVE: {r['fen4']} reason={r['reason']}")
    else:
        lines.append(f"ILLEGAL verdicts = {len(ill)}")
    s = "\n".join(lines) + "\n"
    open(args.out + "_summary.txt", "w", encoding="utf-8", newline="\n").write(s)
    log(s)
    print(s)


if __name__ == "__main__":
    main()
