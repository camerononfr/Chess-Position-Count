"""Check 4b: compare native `cpr.exe unrank` output with the sample file.
Usage: python -I check4_cpr_compare.py <sample_1000.tsv> cpr_ranks_idx.txt cpr_unrank_out.txt
Compares the full 6-field FEN string and field 6 (multiplicity) against the tsv 'mult' column."""
import sys

sample_path, idx_path, out_path = sys.argv[1:4]
rows = {}
with open(sample_path, encoding="utf-8") as f:
    f.readline()
    for l in f:
        c = l.rstrip("\r\n").split("\t")
        rows[int(c[0])] = c
idx = [(int(l.split("\t")[0]), l.split("\t")[1].strip()) for l in open(idx_path) if l.strip()]
fens = [l.strip() for l in open(out_path, encoding="utf-8") if l.strip()]
print(f"ranks sent={len(idx)} FENs returned={len(fens)}")
assert len(idx) == len(fens)
n_ok = n_rand_ok = n_legal_ok = n_rand = n_legal = 0
for (i, tag), fen in zip(idx, fens):
    c = rows[i]
    fen_ok = fen == c[2]
    m_ok = fen.split()[5] == c[3]
    ok = fen_ok and m_ok
    n_ok += ok
    if tag[0] == "R":
        n_rand += 1
        n_rand_ok += ok
    if tag[1] == "L":
        n_legal += 1
        n_legal_ok += ok
    if not ok:
        print(f"MISMATCH idx={i} rank={c[1]}\n  cpr: {fen}\n  tsv: {c[2]} mult={c[3]}")
print(f"all: {n_ok}/{len(idx)} match; random-50 subset: {n_rand_ok}/{n_rand}; legal subset: {n_legal_ok}/{n_legal}")
