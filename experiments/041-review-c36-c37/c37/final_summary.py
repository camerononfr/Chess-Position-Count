"""Collect all C37 test outputs in c37/out into one summary (c37/out/FINAL_SUMMARY.txt)."""
import collections
import json
import os

O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def load(name):
    p = os.path.join(O, name)
    if not os.path.exists(p) and os.path.exists(p + ".gz"):
        import gzip
        return [json.loads(l) for l in gzip.open(p + ".gz", "rt", encoding="utf-8") if l.strip()]
    if not os.path.exists(p):
        return None
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def main():
    L = []
    legal_sets = [("walksA_part1_cert.jsonl", "walks.fen part 1 (seeds O1, O2, start of O5)"),
                  ("walksB_cert.jsonl", "walk sample B (300 per seed; stopped at 2,650 of 4,500, #13 seeds not reached)"),
                  ("walksC_cert.jsonl", "50 new near-miss seeds (seed_hunt) + 40 walk positions each"),
                  ("tightG_cert.jsonl", "few-capture games steered into V-S bug classes")]
    tot = 0
    tot_ill = 0
    for f, desc in legal_sets:
        r = load(f)
        if r is None:
            L.append(f"{desc}: NOT RUN")
            continue
        c = collections.Counter(x["reason"] for x in r)
        ill = [x for x in r if x["verdict"] == "ILLEGAL"]
        tot += len(r)
        tot_ill += len(ill)
        L.append(f"{desc} [{f}]: {len(r)} known-legal positions; verdicts {dict(c)}; FALSE ILLEGAL = {len(ill)}")
        for x in ill:
            L.append(f"   FALSE ILLEGAL: {x['fen4']} {x['reason']}")
    L.append(f"TOTAL known-legal positions certified here: {tot}; false ILLEGAL: {tot_ill}")
    a = load("attackS.jsonl")
    if a:
        c = collections.Counter()
        for x in a:
            k = x["texel"]
            if k == "TEXEL_UNKNOWN" and x["sec"] >= 14.9:
                k = "TIMEOUT_15s"
            c[k] += 1
        L.append(f"texel attack on {len(a)} certifier-ILLEGAL perturbations: {dict(c)}")
    s = open(os.path.join(O, "seedhunt_summary.txt"), encoding="utf-8").readline().strip() \
        if os.path.exists(os.path.join(O, "seedhunt_summary.txt")) else "not run"
    L.append(f"calibration (same texel search on certifier-UNKNOWN perturbations): {s}")
    p3 = os.path.join(O, "enum3_check.txt")
    if os.path.exists(p3):
        L.append("3-man exhaustive:")
        L += ["   " + x.rstrip() for x in open(p3, encoding="utf-8").readlines()[:12]]
    txt = "\n".join(L) + "\n"
    open(os.path.join(O, "FINAL_SUMMARY.txt"), "w", encoding="utf-8", newline="\n").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
