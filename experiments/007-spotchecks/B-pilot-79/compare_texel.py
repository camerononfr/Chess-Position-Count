"""Check 2 / Check 6: compare two texelutil -f final output files line by line, and list the
positions whose illegal verdict is 'No possible last move, all moves rejected' or 'No proof kernel'.

Usage: python -I compare_texel.py <sample_1000.tsv> <old_out> <new_out>"""
import sys
from collections import Counter

SUSPECT = {"No possible last move, all moves rejected", "No proof kernel"}


def verdicts(path):
    out = []
    for l in open(path, encoding="utf-8"):
        if not l.strip():
            continue
        p = l.split()
        fen4 = " ".join(p[:4])
        if p[6] == "legal:":
            out.append((fen4, "legal", "", " ".join(p[8:]) if len(p) > 7 and p[7] == "proof:" else None))
        elif p[6] == "illegal:":
            out.append((fen4, "illegal", " ".join(p[7:]), None))
        else:
            out.append((fen4, "other", " ".join(p[6:])[:120], None))
    return out


sample_path, old_path, new_path = sys.argv[1:4]
idx_of = {}
with open(sample_path, encoding="utf-8") as f:
    f.readline()
    for l in f:
        c = l.rstrip("\r\n").split("\t")
        idx_of[" ".join(c[2].split()[:4])] = int(c[0])

old, new = verdicts(old_path), verdicts(new_path)
print(f"old lines={len(old)} new lines={len(new)}")
assert [o[0] for o in old] == [n[0] for n in new], "FEN order differs"
print("old verdicts:", dict(Counter((o[1], o[2]) for o in old)))
print("new verdicts:", dict(Counter((n[1], n[2]) for n in new)))
ndiff = 0
same_proof = 0
for i, (o, n) in enumerate(zip(old, new)):
    if (o[1], o[2]) != (n[1], n[2]):
        ndiff += 1
        print(f"DIFF line {i + 1} idx={idx_of[o[0]]}: old={o[1]} {o[2]!r} new={n[1]} {n[2]!r}  {o[0]}")
    if o[1] == n[1] == "legal" and o[3] == n[3]:
        same_proof += 1
print(f"verdict+reason differences: {ndiff}")
print(f"legal in both with byte-identical proof move list: {same_proof}")

for label, data in (("OLD", old), ("NEW", new)):
    print(f"--- {label}: suspect-reason illegal verdicts (check 6)")
    k = 0
    for o in data:
        if o[1] == "illegal" and o[2] in SUSPECT:
            k += 1
            print(f"{label}\tidx={idx_of[o[0]]}\t{o[2]}\t{o[0]}")
    print(f"{label}: {k} suspect verdicts")
