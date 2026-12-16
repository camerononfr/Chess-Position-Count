"""Replay a random sample of C34's proof-game certificates from the start position with python-chess
(cross-model review, 2026-12-07). Checks every move is legal, no null moves, and the final 4-field FEN
(D1 e.p.: shown only if a legal e.p. capture exists) equals the certificate's target.

usage: python -I replay_cert_sample.py SEED N
"""
import gzip, json, random, sys, ast
import chess

D = r"C:\Users\eljay\Music\Chess Positions\experiments\035-exact-4man-count"

def fen4(b): return " ".join(b.fen(en_passant="legal").split()[:4])

def moves_of(v):
    if isinstance(v, str): v = ast.literal_eval(v)
    return list(v)

def replay(ucis):
    b = chess.Board()
    for u in ucis:
        if u in ("0000", "--", "Z0", "@@@@"): raise ValueError("null move")
        m = chess.Move.from_uci(u)
        if m not in b.legal_moves: raise ValueError(f"illegal move {u} in {b.fen()}")
        b.push(m)
    return b

def main():
    seed, n = int(sys.argv[1]), int(sys.argv[2])
    rng = random.Random(seed)
    seeds = [json.loads(l) for l in gzip.open(D + r"\seeds_4man.jsonl.gz", "rt")]
    hubs = [json.loads(l) for l in gzip.open(D + r"\hubs_5man.jsonl.gz", "rt")]
    gaps = [json.loads(l) for l in gzip.open(D + r"\gap_src_certs.jsonl.gz", "rt")]
    hub_by_id = {h["hub_id"]: h for h in hubs if "hub_id" in h}
    ok = 0; bad = []
    picks = [("seed", x) for x in rng.sample(seeds, min(n, len(seeds)))] + \
            [("hub", x) for x in rng.sample(hubs, min(n, len(hubs)))] + \
            [("gap", x) for x in rng.sample(gaps, min(n, len(gaps)))]
    for kind, c in picks:
        try:
            if kind == "gap":
                h = hub_by_id[c["hub_id"]]
                b = replay(moves_of(h["uci"]) + moves_of(c["suffix_uci"]))
            else:
                b = replay(moves_of(c["uci"]))
            target = c["fen4"]
            if fen4(b) != target: raise ValueError(f"final {fen4(b)} != {target}")
            ok += 1
        except Exception as e:
            bad.append((kind, c.get("tag", c.get("hub_id")), str(e)[:200]))
    print(f"replayed {len(picks)} certificates ({n} seeds, {n} hubs, {n} castling gap certs): ok={ok} failed={len(bad)}")
    for x in bad: print("  FAIL", x)

if __name__ == "__main__":
    main()
