"""Item 2 aggregation: per survivor, native m_cpr and m_full vs 004's delta_10k_survivors.json.
Usage: python -I item2_final.py <items.json> <isolated.jsonl> <batch_prefix> [<batch_prefix> ...]
m_cpr_native = #distinct ranks r over k in [0,m) such that `cpr rank` on (FEN, field5=k, field6=m)
               succeeded and `cpr unrank r` gives back the same first 4 FEN fields.
m_full_native = field 6 reported by `cpr unrank` (only obtainable when m_cpr_native > 0).
m_model = len(urChoices) from my tromp_model.py (validated on 290,447 Tromp lines)."""
import json
import sys
from collections import Counter, defaultdict

items = json.load(open(sys.argv[1]))
iso = {(r["sid"], r["k"]): r for r in map(json.loads, open(sys.argv[2]))}
rt = {}
for pre in sys.argv[3:]:
    for r in json.load(open(pre + "_roundtrip.json")):
        rt[(r["sid"], r["k"])] = r
surv = json.load(open("../../004-tromp-ep-bug/delta_10k_survivors.json"))
per = defaultdict(lambda: {"ks": []})
unresolved = []
for it in items:
    key = (it["sid"], it["k"])
    d = per[it["sid"]]
    d["m_model"] = it["m_model"]
    if key in rt:
        r = rt[key]
        d["ks"].append({"k": it["k"], "outcome": "ranked", "rank": r["rank"], "same_position": r["same_position"],
                        "same_k": r["same_k"], "m_reported": r["m_reported"]})
    elif key in iso and iso[key]["outcome"] == "crash":
        d["ks"].append({"k": it["k"], "outcome": "crash", "stderr": iso[key]["stderr"][-80:]})
    else:
        d["ks"].append({"k": it["k"], "outcome": "UNRESOLVED"})
        unresolved.append(key)
mism = []
stats = Counter()
for sid, s in enumerate(surv):
    d = per[sid]
    good = {x["rank"] for x in d["ks"] if x["outcome"] == "ranked" and x["same_position"]}
    d["m_cpr"] = len(good)
    reps = {x["m_reported"] for x in d["ks"] if x["outcome"] == "ranked"}
    d["m_full_native"] = reps.pop() if len(reps) == 1 else (None if not reps else "INCONSISTENT")
    d["m_full"] = d["m_full_native"] if isinstance(d["m_full_native"], int) else d["m_model"]
    d["m_full_source"] = "native cpr unrank" if isinstance(d["m_full_native"], int) else "model only"
    d["bad_roundtrip"] = [x for x in d["ks"] if x["outcome"] == "ranked" and not (x["same_position"] and x["same_k"])]
    stats["survivors"] += 1
    stats["m_full native"] += d["m_full_source"] == "native cpr unrank"
    stats["m_full native == model"] += d["m_full_native"] == d["m_model"]
    stats["m_cpr==0"] += d["m_cpr"] == 0
    if d["m_full"] != s["m_full"] or d["m_cpr"] != s["m_cpr"] or d["m_model"] != s["m_full"]:
        mism.append({"sid": sid, "fen": s["fen"], "004": [s["m_full"], s["m_cpr"]],
                     "mine": [d["m_full"], d["m_cpr"], d["m_model"]]})
stats["items"] = len(items)
stats["items ranked+roundtrip ok"] = sum(1 for d in per.values() for x in d["ks"] if x["outcome"] == "ranked" and x["same_position"] and x["same_k"])
stats["items crash"] = sum(1 for d in per.values() for x in d["ks"] if x["outcome"] == "crash")
stats["items bad roundtrip"] = sum(len(d["bad_roundtrip"]) for d in per.values())
stats["items unresolved"] = len(unresolved)
stats["mismatches vs 004 json"] = len(mism)
json.dump({"stats": stats, "mismatches": mism, "per_survivor": {str(k): v for k, v in per.items()}},
          open("item2_final.json", "w"), indent=1)
print(json.dumps(stats, indent=1))
for x in mism:
    print("MISMATCH", x)
