"""Check 2b: compare native `cpr.exe unrank` output with sample_10k_stage0.tsv.
Fields 1-4 of each cpr FEN must equal the tsv fen4; field 6 must equal the tsv mult column.
Usage: python -I check2_cpr_compare.py <tsv> cpr_ranks_idx_sorted.txt cpr_unrank_out.txt"""
import sys
rows = {}
with open(sys.argv[1], encoding="utf-8") as f:
    f.readline()
    for l in f:
        c = l.rstrip("\r\n").split("\t"); rows[int(c[0])] = c
sel = [l.rstrip("\r\n").split("\t") for l in open(sys.argv[2], encoding="utf-8") if l.strip()]
fens = [l.strip() for l in open(sys.argv[3], encoding="utf-8") if l.strip()]
print(f"ranks sent={len(sel)} FENs returned={len(fens)}")
ok = {"L": [0, 0], "R": [0, 0]}; mult_gt1 = 0
for (i, tag, rank), fen in zip(sel, fens):
    c = rows[int(i)]; assert c[1] == rank
    f = fen.split()
    good = " ".join(f[:4]) == c[2] and f[5] == c[3]
    ok[tag][0] += good; ok[tag][1] += 1
    mult_gt1 += int(c[3]) > 1
    if not good: print(f"MISMATCH idx={i} rank={rank}\n  cpr: {fen}\n  tsv: {c[2]} mult={c[3]}")
print(f"legal picks: {ok['L'][0]}/{ok['L'][1]} match; random picks: {ok['R'][0]}/{ok['R'][1]} match; "
      f"rows with tsv mult>1 among checked: {mult_gt1}")
