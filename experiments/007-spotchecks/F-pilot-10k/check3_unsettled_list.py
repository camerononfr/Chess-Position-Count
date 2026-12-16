"""List all static rejections not settled by the elementary rules of check3_sweep_all.py as '<fen4> 0 1'.
Usage: python -I check3_unsettled_list.py <tsv> <out.fen> <out_idx.tsv>"""
import sys, importlib.util
spec = importlib.util.spec_from_file_location("sw", "check3_sweep_all.py")
src = open("check3_sweep_all.py", encoding="utf-8").read().split("tab = collections")[0]
ns = {}; exec(compile(src.replace("rows = [l", "_unused = [l"), "sweep", "exec"), ns)
rows = [l.rstrip("\r\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
sel = [r for r in rows if r[4] == "illegal" and ns["elem"](r[2]) is None]
with open(sys.argv[2], "w", newline="\n") as f:
    for r in sel: f.write(r[2] + " 0 1\n")
with open(sys.argv[3], "w", newline="\n") as f:
    for r in sel: f.write(f"{r[0]}\t{r[5]}\t{r[2]}\n")
print(len(sel))
