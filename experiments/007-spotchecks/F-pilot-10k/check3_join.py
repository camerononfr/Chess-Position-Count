"""Check 3 (join): merge python-chess findings (check3_rows.tsv) with texelutil -f verdicts on all 300.
Usage: python -I check3_join.py check3_rows.tsv texel_ill300_out01.txt"""
import sys, collections
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
tv = {}
for line in open(sys.argv[2], encoding="utf-8"):
    t = line.split()
    if len(t) >= 7:
        tv[" ".join(t[:4])] = (t[6], " ".join(t[7:])[:60])
assert len(rows) == 300 and all(r[2] in tv for r in rows)
tex = collections.Counter(tv[r[2]][0] for r in rows)
print("texel verdicts on all 300:", dict(tex))
unconf = [r for r in rows if r[6] == "texel" and tv[r[2]][0] != "illegal:"]
print("rows needing texel that texel does NOT call illegal:", len(unconf))
for r in unconf: print("  UNCONFIRMED", r[0], r[2], tv[r[2]])
tonly = [r for r in rows if r[6] == "texel" and tv[r[2]][0] == "illegal:"]
c = collections.Counter((r[4], tv[r[2]][1]) for r in tonly)
print(f"rows confirmed by texel only: {len(tonly)}")
for (sr, tr), v in sorted(c.items(), key=lambda kv: -kv[1]): print(f"  {v:3d}  static={sr} | texel={tr}")
print("idx of texel-only rows:", " ".join(r[0] for r in tonly))
pcn = [r for r in rows if r[6] == "python-chess" and tv[r[2]][0] != "illegal:"]
print("python-chess-confirmed rows where texel disagrees:", len(pcn))
