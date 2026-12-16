"""Item 2 phase B/C: batch native `cpr.exe rank` (inputs sorted along cpr's non-uniform bindR
levels, see tromp_model.sort_key) then batch `cpr.exe unrank` of the resulting ranks (sorted
numerically), and compare round trips.
Usage: python -I item2_batch.py rank   <items.json> <isolated.jsonl> <exclude_sids_csv|-> <prefix>
       python -I item2_batch.py unrank <prefix>"""
import json, subprocess, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tromp_model import sort_key
CPR = r"D:\tools\builds\cpr\dist-newstyle\build\x86_64-windows\ghc-9.8.4\cpr-native-0.1.0.0\x\cpr\build\cpr\cpr.exe"

def run(mode, inp_path, out_path, err_path):
    t0 = time.time()
    with open(inp_path) as fi, open(out_path, "w") as fo, open(err_path, "w") as fe:
        rc = subprocess.call([CPR, mode], stdin=fi, stdout=fo, stderr=fe)
    return rc, round(time.time() - t0, 1)

if sys.argv[1] == "rank":
    items = json.load(open(sys.argv[2]))
    crashed = {(r["sid"], r["k"]) for r in map(json.loads, open(sys.argv[3])) if r["outcome"] == "crash"}
    excl = set() if sys.argv[4] == "-" else {tuple(map(int, x.split(":"))) for x in sys.argv[4].split(",")}
    pre = sys.argv[5]
    todo = [it for it in items if (it["sid"], it["k"]) not in crashed and (it["sid"], it["k"]) not in excl]
    todo.sort(key=lambda it: sort_key(it["fen"], it["k"]))
    json.dump(todo, open(pre + "_items.json", "w"), indent=0)
    open(pre + "_rank_in.fen", "w").write("".join(it["fen"] + "\n" for it in todo))
    rc, secs = run("rank", pre + "_rank_in.fen", pre + "_rank_out.txt", pre + "_rank_err.txt")
    outs = [l.strip() for l in open(pre + "_rank_out.txt") if l.strip()]
    print(f"rank: inputs={len(todo)} outputs={len(outs)} exit={rc} secs={secs}")
    print("stderr:", open(pre + "_rank_err.txt").read()[-400:])
else:
    pre = sys.argv[2]
    todo = json.load(open(pre + "_items.json"))
    outs = [l.strip() for l in open(pre + "_rank_out.txt") if l.strip()]
    assert len(outs) == len(todo)
    ranks = sorted(set(int(x) for x in outs))
    open(pre + "_unrank_in.txt", "w").write("".join(f"{r}\n" for r in ranks))
    rc, secs = run("unrank", pre + "_unrank_in.txt", pre + "_unrank_out.txt", pre + "_unrank_err.txt")
    back = [l.strip() for l in open(pre + "_unrank_out.txt") if l.strip()]
    print(f"unrank: inputs={len(ranks)} outputs={len(back)} exit={rc} secs={secs}")
    assert len(back) == len(ranks)
    r2f = dict(zip(ranks, back))
    res = []
    for it, r in zip(todo, outs):
        f = r2f[int(r)]
        a, b = it["fen"].split(), f.split()
        res.append({"sid": it["sid"], "k": it["k"], "fen_in": it["fen"], "rank": r, "fen_back": f,
                    "same_position": a[:4] == b[:4], "same_k": a[4] == b[4], "m_reported": int(b[5])})
    json.dump(res, open(pre + "_roundtrip.json", "w"), indent=0)
    print("same_position:", sum(x["same_position"] for x in res), "/", len(res),
          " same_k:", sum(x["same_k"] for x in res), " distinct ranks:", len(ranks))
