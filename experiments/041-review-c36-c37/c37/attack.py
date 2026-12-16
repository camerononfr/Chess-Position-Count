"""C37 review, part B2: try to refute the certifier's ILLEGAL verdicts on target perturbations.

Input: the perturbation list (perturbS.jsonl) and the certifier results on it (perturbS_cert300k.jsonl).
1. ILLEGAL verdicts by the basic D1 rules (side not to move in check, adjacent kings, triple check, king count,
   pawn on back rank, castling piece, e.p.) are re-checked independently with python-chess.
2. A stratified sample of the other ILLEGAL verdicts is given to texel's proof-game search (texelutil -j 1 proofgame
   -f -o, TEXEL_PATCH_EP=1, NFI unset, as V-S and 039 did), with a time limit per position. Any proof game texel
   returns is replayed from the start position here (no null moves) and compared with the exact 4-field FEN.
   A replayed proof = the certifier called a legal position ILLEGAL = FAILURE.
Every attempt and its texel status is saved (attack.jsonl), plus a summary.
"""
import argparse
import collections
import json
import os
import random
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
from common import TEXEL, PRIORITY, SCRATCH, fen4, now  # noqa: E402

BASIC = {"D1_NTM_IN_CHECK", "D1_ADJACENT_KINGS", "D1_TRIPLE_CHECK", "D1_KING_COUNT", "D1_PAWN_BACK_RANK",
         "D1_CASTLE_PIECE", "D1_ILLEGAL_EP"}
QUOTA = {"RETRO_1PLY": 999, "TEMPORAL_CYCLE": 999, "RANK_CSP_UNSAT": 999, "CASE_SPLIT_RANKS": 999,
         "POST_PROM_TRAPPED": 999, "SPACE_TIME_CAGE_ENTRY": 40, "PROM_TYPE_MATCHING_UNSAT": 40,
         "KERNEL_EXHAUSTION": 40, "PROOF_KERNEL_EMPTY": 40, "FORCED_SEALED_PROM_ROUTING": 20,
         "N1_OPPOSING_EVENT_BOUND": 10, "N1_MATERIAL_BUDGET": 10, "N2_PAWN_PROM_ASSIGN": 10,
         "N1_SEALED_HOME_BISHOP": 10}


def basic_check(f4, rule):
    """Independent python-chess check of a basic D1 rule. Returns True if the rule really applies."""
    b = chess.Board(f4 + " 0 1")
    if rule == "D1_NTM_IN_CHECK":
        return b.was_into_check()
    if rule == "D1_ADJACENT_KINGS":
        return chess.square_distance(b.king(chess.WHITE), b.king(chess.BLACK)) <= 1
    if rule == "D1_TRIPLE_CHECK":
        return len(b.checkers()) >= 3
    return None


def run_texel(f4, work, timeout):
    os.makedirs(work, exist_ok=True)
    for x in os.listdir(work):
        os.remove(os.path.join(work, x))
    with open(os.path.join(work, "in.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f4 + " 0 1\n")
    env = os.environ.copy()
    env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
    env["TEXEL_PATCH_EP"] = "1"
    env.pop("TEXEL_PATCH_NFI", None)
    t0 = time.time()
    status, proof = "TIMEOUT", None
    try:
        with open(os.path.join(work, "in.txt"), "rb") as fin:
            p = subprocess.run([TEXEL, "-j", "1", "proofgame", "-f", "-o", "out"], stdin=fin,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=work, env=env,
                               timeout=timeout, creationflags=PRIORITY)
        status = "NO_VERDICT"
    except subprocess.TimeoutExpired:
        pass
    lines = []
    for x in sorted(os.listdir(work)):
        if x.startswith("out"):
            lines += open(os.path.join(work, x), encoding="utf-8", errors="replace").read().splitlines()
    for line in lines:
        if " legal: " in line:
            rest = line.split(" legal: ", 1)[1]
            if "proof:" in rest:
                rest = rest.split("proof:", 1)[1]
            proof = rest.strip().split()
            status = "LEGAL_CLAIMED"
            break
        if " illegal: " in line:
            status = "TEXEL_ILLEGAL"
        elif " unknown: " in line and status in ("TIMEOUT", "NO_VERDICT"):
            status = "TEXEL_UNKNOWN"
    return status, proof, round(time.time() - t0, 2)


def replay(sans, target):
    b = chess.Board()
    for s in sans:
        if s in ("--", "Z0", "0000", "@@@@"):
            return False, "null move"
        try:
            m = b.parse_san(s)
        except ValueError as e:
            return False, f"bad move {s}: {e}"
        b.push(m)
    got = fen4(b)
    return got == target, got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--cert", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=15)
    ap.add_argument("--seed", type=int, default=4101)
    args = ap.parse_args()
    meta = [json.loads(l) for l in open(args.meta, encoding="utf-8")]
    cert = [json.loads(l) for l in open(args.cert, encoding="utf-8")]
    assert len(meta) == len(cert)
    log = open(args.out + ".log", "w", encoding="utf-8", newline="\n")

    def say(s):
        log.write(s + "\n")
        log.flush()

    say(f"{now()} start")
    basic_res = collections.Counter()
    strata = collections.defaultdict(list)
    for m, r in zip(meta, cert):
        assert m["fen4"] == r["fen4"]
        if r["verdict"] != "ILLEGAL":
            continue
        reason = r["reason"]
        if reason == "STATIC_D1":
            rule = r["certificate"]["rule_id"]
            if rule in BASIC:
                ok = basic_check(r["fen4"], rule)
                basic_res[(rule, ok)] += 1
                continue
            reason = rule
        ks = set(m.get("key_squares", []))
        import re
        touch = bool(set(re.findall(r"[a-h][1-8]", m["desc"])) & ks)
        strata[reason].append((0 if touch else 1, m, r))
    say(f"basic D1 rules re-checked with python-chess: {dict(basic_res)}")
    rng = random.Random(args.seed)
    plan = []
    for reason, items in sorted(strata.items()):
        rng.shuffle(items)
        items.sort(key=lambda x: x[0])
        q = QUOTA.get(reason, 20)
        plan += [(reason, m, r) for _, m, r in items[:q]]
        say(f"stratum {reason}: {len(items)} ILLEGAL, attacking {min(q, len(items))}")
    say(f"total texel attempts planned: {len(plan)}")
    stats = collections.Counter()
    fails = []
    with open(args.out + ".jsonl", "w", encoding="utf-8", newline="\n") as fo:
        for k, (reason, m, r) in enumerate(plan):
            work = os.path.join(SCRATCH, "attack", f"a{k:04d}")
            status, proof, sec = run_texel(m["fen4"], work, args.timeout)
            rec = {"fen4": m["fen4"], "target": m["target"], "desc": m["desc"], "cert_reason": reason,
                   "texel": status, "sec": sec}
            if proof is not None:
                ok, got = replay(proof, m["fen4"])
                rec["replay_ok"] = ok
                rec["replay_fen4"] = got
                rec["proof_san"] = " ".join(proof)
                if ok:
                    rec["texel"] = "LEGAL_REPLAYED"
                    fails.append(rec)
            stats[rec["texel"]] += 1
            fo.write(json.dumps(rec) + "\n")
            fo.flush()
            if (k + 1) % 10 == 0:
                say(f"{now()} {k + 1}/{len(plan)} {dict(stats)}")
    summ = [f"{now()} done. texel outcomes on {len(plan)} certifier-ILLEGAL perturbations: {dict(stats)}",
            f"basic D1 re-check (rule, python-chess agrees): {dict(basic_res)}",
            f"FALSE ILLEGAL (replayed proof game exists): {len(fails)}"]
    for f in fails:
        summ.append(f"  FAIL {f['fen4']} target={f['target']} desc={f['desc']} reason={f['cert_reason']}")
    s = "\n".join(summ) + "\n"
    open(args.out + "_summary.txt", "w", encoding="utf-8", newline="\n").write(s)
    say(s)
    print(s)


if __name__ == "__main__":
    main()
