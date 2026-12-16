"""Check 5 (join): combine python-chess results with texelutil -f verdicts for the 150 sampled
static-classifier rejections.  Usage: python -I check5_join.py check5_pychess.tsv <texel final out>"""
import sys
from collections import Counter

SUSPECT = {"No possible last move, all moves rejected", "No proof kernel"}
py = []
with open(sys.argv[1], encoding="utf-8") as f:
    hdr = f.readline().rstrip("\n").split("\t")
    for l in f:
        py.append(dict(zip(hdr, l.rstrip("\n").split("\t"))))
tex = [l.split() for l in open(sys.argv[2], encoding="utf-8") if l.strip()]
assert len(py) == len(tex) == 150
tab = Counter()
not_confirmed = []
suspect_only = []
for r, t in zip(py, tex):
    assert t[:4] == r["fen"].split()[:4]
    tv = t[6].rstrip(":")
    treason = " ".join(t[7:]) if tv == "illegal" else ""
    py_ok = r["py_confirms"] == "True"
    tex_ok = tv == "illegal"
    route = "python-chess" if r["py_confirms"] != "None" else "texelutil"
    confirmed = py_ok if route == "python-chess" else tex_ok
    tab[(r["old_reason"], route, confirmed, treason)] += 1
    if not confirmed:
        not_confirmed.append((r["idx"], r["old_reason"], tv, treason, r["fen"]))
    elif route == "texelutil" and treason in SUSPECT:
        suspect_only.append((r["idx"], r["old_reason"], treason, r["fen"]))
    if route == "python-chess" and not tex_ok:
        print("NOTE python-chess confirmed but texel did not:", r["idx"], tv, treason)
print("old_reason | designated route | confirmed | texel reason  -> count")
for k, c in sorted(tab.items(), key=lambda x: (x[0][1], x[0][0], x[0][3])):
    print(f"{c:4d}  {k[0]:38s} {k[1]:13s} {str(k[2]):5s} texel: {k[3]}")
print("confirmed:", 150 - len(not_confirmed), "/ 150")
print("NOT confirmed:", not_confirmed)
print("confirmed only via a texel reason under bug investigation:")
for s in suspect_only:
    print("  ", s)
