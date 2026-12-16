"""E5a: recount F3 from 008's saved raw outputs against Tromp's Texel.out files.
usage: python -I e5_recount.py <project_root> <outdir>
Writes <outdir>/tromp_legal.fen, tromp_illegal.fen (FEN fields 1-6, input order) for re-runs."""
import gzip, sys, os, collections, hashlib

root, outdir = sys.argv[1], sys.argv[2]
cpr = os.path.join(root, "external", "ChessPositionRanking")
raw = os.path.join(root, "experiments", "008-texel-false-rejections", "raw")

def verdict(line):
    t = line.split()
    return " ".join(t[:6]), (t[6] if len(t) > 6 else None), t

tromp = []           # (fen6, verdict, rest)
odd = []
for fn in ("Texel.out.94903", "Texel.out.95544"):
    with open(os.path.join(cpr, fn), encoding="utf-8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                odd.append((fn, i + 1, repr(line))); continue
            fen, v, t = verdict(line)
            tromp.append((fen, v, t[7:9]))
cnt = collections.Counter(v for _, v, _ in tromp)
print("Tromp Texel.out.94903+95544 non-blank lines:", len(tromp), dict(cnt), "blank/odd lines:", odd)
legal = [f for f, v, _ in tromp if v == "legal:"]
illegal = [f for f, v, _ in tromp if v == "illegal:"]
manual = [f for f, v, r in tromp if v == "illegal:" and r[:1] and r[0].startswith("manual")]
print("legal:", len(legal), "distinct", len(set(legal)), "| illegal:", len(illegal), "distinct", len(set(illegal)),
      "| illegal: manual:", len(manual))
print("illegal second-token histogram:", collections.Counter(r[0] if r else None for f, v, r in tromp if v == "illegal:").most_common())

def load(name):
    with gzip.open(os.path.join(raw, name), "rt", encoding="utf-8") as f:
        return [verdict(l) for l in f if l.strip()]

lo = load("tromp_legal.orig.out.gz")
print("\ntromp_legal.orig.out.gz lines:", len(lo), collections.Counter(v for _, v, _ in lo))
print("  FEN list == Tromp legal: list (same order):", [f for f, _, _ in lo] == legal,
      "| as sets:", set(f for f, _, _ in lo) == set(legal))
io = load("tromp_illegal.both.out.gz")
c = collections.Counter(v for _, v, _ in io)
print("tromp_illegal.both.out.gz lines:", len(io), c)
print("  FEN list == Tromp illegal: list (same order):", [f for f, _, _ in io] == illegal,
      "| as sets:", set(f for f, _, _ in io) == set(illegal))
notill = [f for f, v, _ in io if v != "illegal:"]
print("  non-illegal verdicts:", collections.Counter(v for f, v, _ in io if v != "illegal:"))
print("  non-illegal set == Tromp 'illegal: manual' set:", set(notill) == set(manual), len(notill), len(manual))
fl = os.path.join(raw, "flipped23.orig.out")
if os.path.exists(fl):
    with open(fl, encoding="utf-8") as f:
        fv = [verdict(l) for l in f if l.strip()]
    print("  flipped23.orig.out:", len(fv), collections.Counter(v for _, v, _ in fv),
          "set == manual:", set(f for f, _, _ in fv) == set(manual))

os.makedirs(outdir, exist_ok=True)
for name, lst in (("tromp_legal.fen", legal), ("tromp_illegal.fen", illegal)):
    data = "".join(f + "\n" for f in lst).encode()
    with open(os.path.join(outdir, name), "wb") as f:
        f.write(data)
    print(f"{name}: {len(lst)} lines sha256 {hashlib.sha256(data).hexdigest()}")
