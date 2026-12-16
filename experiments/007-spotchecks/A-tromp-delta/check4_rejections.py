"""Item 4 spot-check: independently confirm illegality of a random subset of the DeltaU draws that
004's static classifier (classifier.mjs) rejected.

Usage:
  python -I check4_rejections.py sample <all_draws.json> <seed> <n> <out_prefix>
  python -I check4_rejections.py texel  <out_prefix> <texel_final_out_file>

'sample' draws n rejected draws with random.Random(seed).sample (from the list ordered by draw idx),
and applies my own python-chess tests (each is a necessary condition for legality):
  A  kings adjacent                                   -> illegal
  B  side NOT to move is in check                     -> illegal (covers both-kings-in-check)
  C  side to move has >= 3 checkers                   -> illegal (a single move gives at most 2)
  D  FEN has an EP square but no strictly legal EP capture -> not a position under DECISIONS D1
     (python-chess has_legal_en_passant() is False)
Draws not settled by A-D are written to <out_prefix>_fortexel.fen for texelutil proofgame -f.
'texel' merges texelutil verdicts for those.
"""
import json
import random
import sys

import chess


def static_tests(fen):
    b = chess.Board(fen)
    reasons = []
    wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
    if wk is None or bk is None:
        reasons.append("missing king")
        return reasons
    if chess.square_distance(wk, bk) <= 1:
        reasons.append("A adjacent kings")
    ntm_king = b.king(not b.turn)
    if b.is_attacked_by(b.turn, ntm_king):
        reasons.append("B side not to move in check")
    if len(b.checkers()) >= 3:
        reasons.append("C >=3 checkers")
    if b.ep_square is not None and not b.has_legal_en_passant():
        reasons.append("D no strictly legal EP")
    return reasons


def main():
    mode = sys.argv[1]
    if mode == "sample":
        draws = json.load(open(sys.argv[2]))
        seed, n, pre = int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
        rej = sorted([d for d in draws if d["status"] == "illegal"], key=lambda d: d["idx"])
        pick = random.Random(seed).sample(rej, n)
        out, for_texel = [], []
        for d in pick:
            r = static_tests(d["fen"])
            out.append({"idx": d["idx"], "fen": d["fen"], "classifier_reason": d["reason"],
                        "my_static_reasons": r, "confirmed_by": "python-chess" if r else None})
            if not r:
                for_texel.append(d["fen"])
        json.dump({"seed": seed, "n": n, "n_rejected_population": len(rej), "items": out},
                  open(pre + "_sample.json", "w"), indent=1)
        open(pre + "_fortexel.fen", "w").write("".join(f + "\n" for f in for_texel))
        print(f"rejected population={len(rej)} sampled={n} seed={seed}")
        print(f"confirmed by python-chess tests={sum(1 for o in out if o['my_static_reasons'])}"
              f" ; sent to texel={len(for_texel)}")
        from collections import Counter
        print("classifier reasons in sample:", dict(Counter(o["classifier_reason"] for o in out)))
        print("classifier reasons of texel-bound:",
              dict(Counter(o["classifier_reason"] for o in out if not o["my_static_reasons"])))
    else:
        pre, tout = sys.argv[2], sys.argv[3]
        data = json.load(open(pre + "_sample.json"))
        verdict = {}
        for line in open(tout, encoding="utf-8"):
            p = line.split()
            if len(p) >= 7:
                verdict[" ".join(p[:4])] = " ".join(p[6:])[:200]
        from collections import Counter
        c = Counter()
        unconfirmed = []
        for o in data["items"]:
            if o["my_static_reasons"]:
                c["python-chess"] += 1
                continue
            v = verdict.get(" ".join(o["fen"].split()[:4]))
            o["texel_verdict"] = v
            if v and v.startswith("illegal:"):
                o["confirmed_by"] = "texelutil"
                c["texel illegal: " + v[len("illegal: "):][:60]] += 1
            else:
                unconfirmed.append(o)
                c["UNCONFIRMED (" + (v[:40] if v else "no verdict") + ")"] += 1
        json.dump(data, open(pre + "_final.json", "w"), indent=1)
        print(json.dumps(c, indent=1))
        for o in unconfirmed:
            print("UNCONFIRMED", o["idx"], o["fen"], o["classifier_reason"], o.get("texel_verdict"))


if __name__ == "__main__":
    main()
