"""Item 2 phase A: run native `cpr.exe rank` on single (FEN, k) items, one process per item.
Usage: python -I item2_isolated.py <items.json> <selector: crashpred|all> <timeout_s> <jobs> <out.jsonl>
Outcome per item: 'crash' (nonzero exit + stderr), 'ranked' (finished with a rank), or
'timeout' (still running after timeout_s, i.e. no early crash; killed, to be ranked in batch)."""
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
CPR = r"D:\tools\builds\cpr\dist-newstyle\build\x86_64-windows\ghc-9.8.4\cpr-native-0.1.0.0\x\cpr\build\cpr\cpr.exe"
items = json.load(open(sys.argv[1]))
sel, T, J, outp = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
todo = [it for it in items if sel == "all" or (sel == "crashpred" and not it["pred_ok"])]
def run(it):
    t0 = time.time()
    p = subprocess.Popen([CPR, "rank"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = p.communicate(it["fen"] + "\n", timeout=T)
        res = "ranked" if p.returncode == 0 and out.strip() else "crash"
    except subprocess.TimeoutExpired:
        p.kill(); out, err = p.communicate(); res = "timeout"
    return {"sid": it["sid"], "k": it["k"], "fen": it["fen"], "outcome": res, "exit": p.returncode,
            "stdout": out.strip(), "stderr": err.strip()[-300:], "secs": round(time.time() - t0, 1)}
with open(outp, "w") as fo, ThreadPoolExecutor(J) as ex:
    for r in ex.map(run, todo):
        fo.write(json.dumps(r) + "\n"); fo.flush()
print("done", len(todo))
