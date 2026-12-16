"""Check 1: unknown_79.fen must hold exactly the rows of sample_1000.tsv whose status is 'unknown'.
Independent re-implementation (does not import any experiment-002 code)."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(sys.argv[1])  # experiments/002-pilot-pipeline
rows = []
with open(ROOT / "sample_1000.tsv", encoding="utf-8", newline="") as f:
    header = f.readline().rstrip("\r\n").split("\t")
    for line in f:
        line = line.rstrip("\r\n")
        if not line:
            continue
        rec = dict(zip(header, line.split("\t")))
        rows.append(rec)
print("sample rows:", len(rows))
print("idx values 0..999 contiguous:", sorted(int(r["idx"]) for r in rows) == list(range(1000)))
print("status counts:", dict(Counter(r["status"] for r in rows)))
unk = [r["fen"].strip() for r in rows if r["status"] == "unknown"]
print("unknown rows in tsv:", len(unk), " distinct:", len(set(unk)))

fen_lines = [l.strip() for l in (ROOT / "unknown_79.fen").read_text(encoding="utf-8").splitlines()]
nonblank = [l for l in fen_lines if l]
print("unknown_79.fen non-blank lines:", len(nonblank), " blank:", len(fen_lines) - len(nonblank),
      " distinct:", len(set(nonblank)))
print("same multiset:", Counter(unk) == Counter(nonblank))
print("same order:", unk == nonblank)
print("in fen file but not tsv-unknown:", [x for x in nonblank if x not in set(unk)])
print("tsv-unknown but not in fen file:", [x for x in unk if x not in set(nonblank)])
# Also: do any of the 79 FENs appear elsewhere in the sample with a non-unknown status?
other = Counter(r["fen"] for r in rows if r["status"] != "unknown")
print("unknown FENs also appearing with another status:", [x for x in nonblank if other[x]])
print("duplicate FENs in whole sample:", sum(1 for v in Counter(r["fen"] for r in rows).values() if v > 1))
