"""Check 2a/2b: independent re-implementation of the 009 seed->rank sampler, and selection of
150 ranks for a native cpr.exe unrank check.
Usage: python -I check2_sampler.py <009 dir> <outdir>
Writes <outdir>/cpr_ranks_sorted.txt (ascending ranks, one per line) and
<outdir>/cpr_ranks_idx_sorted.txt (idx<TAB>tag<TAB>rank, same order). tag: R=random pick, L=legal pick."""
import sys, os, hashlib, random

exp, out = sys.argv[1], sys.argv[2]
SEED = "chess-positions-session2-pilot-10k-v1"
N = 8726713169886222032347729969256422370854716254
n = 10000
LIMIT = (2 ** 160 // N) * N

ranks, counter, rejected = [], 0, 0
while len(ranks) < n:
    h = hashlib.sha256(f"{SEED}:{counter}".encode("utf-8")).digest()
    counter += 1
    v = int.from_bytes(h[:20], "big")
    if v >= LIMIT:
        rejected += 1
        continue
    ranks.append(v % N)
print(f"N={N} 2^160 div N = {2**160 // N} counters used={counter} rejections={rejected}")

rows = []
with open(os.path.join(exp, "sample_10k_stage0.tsv"), encoding="utf-8") as f:
    hdr = f.readline()
    for l in f:
        rows.append(l.rstrip("\r\n").split("\t"))
assert len(rows) == n, len(rows)
mism = sum(1 for i, r in enumerate(rows) if int(r[0]) != i or int(r[1]) != ranks[i])
print(f"tsv rows={len(rows)} rank mismatches vs independent sampler: {mism}")
print(f"distinct ranks: {len(set(ranks))}")

# legal rows: survivors whose texel verdict is 'legal:' (proofs replayed separately in check 4)
tv = {}
for line in open(os.path.join(exp, "texel_final_out.txt"), encoding="utf-8"):
    t = line.split()
    if len(t) >= 7:
        tv[" ".join(t[:4])] = t[6]
legal_idx = [i for i, r in enumerate(rows) if r[4] == "unknown" and tv.get(r[2]) == "legal:"]
print(f"texel-legal rows: {len(legal_idx)}")

SEL_SEED = 2026120361
rng = random.Random(SEL_SEED)
L = rng.sample(legal_idx, 30)
rest = [i for i in range(n) if i not in set(L)]
R = rng.sample(rest, 120)
sel = sorted([(ranks[i], i, "L") for i in L] + [(ranks[i], i, "R") for i in R])
with open(os.path.join(out, "cpr_ranks_sorted.txt"), "w", newline="\n") as f:
    for r, i, t in sel:
        f.write(f"{r}\n")
with open(os.path.join(out, "cpr_ranks_idx_sorted.txt"), "w", newline="\n") as f:
    for r, i, t in sel:
        f.write(f"{i}\t{t}\t{r}\n")
nl_in_R = sum(1 for i in R if i in set(legal_idx))
print(f"selection seed={SEL_SEED}: 30 legal + 120 random (random part contains {nl_in_R} further legal rows) = {len(sel)} ranks")
