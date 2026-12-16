"""Item 2 prep: model m_full for each survivor, compare with 004's json, emit (fen,k) items."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tromp_model import analyse, predicted_cpr_representable, sort_key
surv = json.load(open("../../004-tromp-ep-bug/delta_10k_survivors.json"))
fens = [l.strip() for l in open("../../004-tromp-ep-bug/delta_10k_survivors.fen") if l.strip()]
assert [s["fen"] for s in surv] == fens
items, mism = [], 0
for i, s in enumerate(surv):
    diag, st, ch = analyse(s["fen"])
    m = len(ch)
    pred = sum(predicted_cpr_representable(s["fen"], k) for k in range(m))
    if m != s["m_full"] or pred != s["m_cpr"] or st["minopp"] != s["minOpp"]:
        mism += 1; print("MODEL vs 004 mismatch", s, m, pred, st["minopp"])
    f = s["fen"].split()
    for k in range(m):
        fenk = " ".join(f[:4] + [str(k), str(m)])
        items.append({"sid": i, "idx": s["idx"], "fen": fenk, "k": k, "m_model": m,
                      "pred_ok": predicted_cpr_representable(s["fen"], k),
                      "key": list(map(str, sort_key(s["fen"], k)))})
json.dump(items, open("item2_items.json", "w"), indent=0)
print(f"survivors={len(surv)} items(sum m_full)={len(items)} model-vs-004 mismatches={mism}")
print(f"predicted representable items={sum(x['pred_ok'] for x in items)}")
