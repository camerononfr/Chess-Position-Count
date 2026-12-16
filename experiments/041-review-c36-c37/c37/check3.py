"""Compare certifier verdicts on all of S_3 with the 3-man ground truth (C24 / experiment 023).

Usage: check3.py <cert.jsonl> <unreach.txt> <gap256.txt> <out_summary.txt>
An ILLEGAL verdict on a position outside (unreach.txt + the gap positions) is a false positive. Gap positions
(256 = 244 reachable + 12 two-ply-unreachable KBK) flagged ILLEGAL are listed for a hand check against 023's
description of the 12 (bishop owner to move, bare king in a corner).
"""
import collections
import json
import sys


def main():
    cert, unreach, gap, out = sys.argv[1:5]
    U = set(l.strip() for l in open(unreach, encoding="utf-8") if l.strip())
    G = set(l.strip() for l in open(gap, encoding="utf-8") if l.strip())
    n = 0
    ill = collections.Counter()
    fp, gap_ill, proved_u = [], [], 0
    for line in open(cert, encoding="utf-8"):
        r = json.loads(line)
        n += 1
        if r["verdict"] != "ILLEGAL":
            continue
        reason = r["reason"]
        if reason == "STATIC_D1":
            reason += ":" + json.loads(json.dumps(r["certificate"]))["rule_id"]
        ill[reason] += 1
        f = r["fen4"]
        if f in U:
            proved_u += 1
        elif f in G:
            gap_ill.append((f, reason))
        else:
            fp.append((f, reason))
    lines = [f"positions checked: {n}",
             f"ILLEGAL verdicts: {sum(ill.values())} by reason {dict(ill)}",
             f"  in the known-unreachable list ({len(U)}): {proved_u}",
             f"  among the 256 gap positions (244 reachable + 12 two-ply unreachable KBK): {len(gap_ill)}",
             f"  elsewhere (= on known-REACHABLE positions = FALSE POSITIVES): {len(fp)}"]
    for f, rs in gap_ill:
        lines.append(f"  GAP-ILLEGAL {f} {rs}")
    for f, rs in fp[:200]:
        lines.append(f"  FALSE POSITIVE {f} {rs}")
    s = "\n".join(lines) + "\n"
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print(s)


if __name__ == "__main__":
    main()
