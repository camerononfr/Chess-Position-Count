"""Run the C27 pre-filters (prefilters.exe classify-file) on positions from legal games and report any
rejection (each rejection of a position reached in a legal game would be a counterexample to C27).

usage: python -I run_prefilters_check.py positions.fen
"""
import sys, subprocess, collections

EXE = r"D:\tools\builds\prefilters\prefilters.exe"

def main():
    path = sys.argv[1]
    seen = []
    s = set()
    for line in open(path):
        f = line.strip()
        if f and f not in s:
            s.add(f); seen.append(f)
    uniq = path + ".uniq"
    with open(uniq, "w") as o:
        for f in seen: o.write(f + "\n")
    out = subprocess.run([EXE, "classify-file", uniq], capture_output=True, text=True, check=True).stdout.splitlines()
    assert len(out) == len(seen), (len(out), len(seen))
    rej = collections.Counter(); bad = []
    caps = collections.Counter()
    for fen, row in zip(seen, out):
        v = row.split("\t")
        r = int(v[1]); flags = v[4:10]
        board = fen.split()[0]
        men = sum(ch.isalpha() for ch in board)
        caps[32 - men] += 1
        if r != 0 or any(x != "0" for x in flags):
            rej[v[2]] += 1; bad.append((fen, row))
    print(f"distinct legal positions tested: {len(seen)}")
    print(f"  by number of captures (0..32): {dict(sorted(caps.items()))}")
    print(f"pre-filter rejections (any of N1,N2,N3a,N3b,N4a,N4b): {len(bad)}  {dict(rej)}")
    for fen, row in bad[:30]:
        print("  REJECTED", fen, "|", row)

if __name__ == "__main__":
    main()
