"""C37 review, part A: legal positions next to the 18 hard illegal targets, by random walks.

Seeds: the 14 near-miss legal positions of the 17_illegal targets whose proof games are saved in the repo
(039/nearmiss_17_proofs.json: 8, SAN; 007-spotchecks/S-side3-certifier/nearmiss_17_legals_manifest.json: 6, UCI),
plus any extra seeds given with --extra (JSON list of {label, uci}). Every seed proof is replayed from the start
position here (no null moves).

From each seed's final position we play W random walks of up to L plies. Moves are drawn with a bias that keeps the
pawn structure and material of the target (so the certifier sees nearly the same proof kernels as for the illegal
target): mostly quiet non-pawn moves, sometimes piece captures, rarely pawn moves. Every position visited is legal
by construction (its proof = seed proof + walk prefix). We also keep the last P positions of each seed proof.

Output: <out>.fen (one 4-field FEN per line) and <out>.jsonl (fen4, seed label, walk moves in UCI).
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
from common import fen4, replay_san, replay_uci  # noqa: E402

REPO = r"C:\Users\eljay\Music\Chess Positions"


def load_seeds(extra=None):
    seeds = []
    a = json.load(open(os.path.join(REPO, r"experiments\039-hard-pos-certifier\nearmiss_17_proofs.json"),
                       encoding="utf-8"))
    for r in a:
        b, ucis = replay_san(r["proof_san"].split())
        assert fen4(b) == r["fen4"], (r["label"], fen4(b), r["fen4"])
        seeds.append({"label": "A_" + r["label"], "uci": ucis})
    v = json.load(open(os.path.join(REPO, r"experiments\007-spotchecks\S-side3-certifier\nearmiss_17_legals_manifest.json"),
                       encoding="utf-8"))
    for r in v["verified_legals"]:
        b = replay_uci(r["uci"])
        assert fen4(b) == r["fen4"], (r["tag"], fen4(b), r["fen4"])
        seeds.append({"label": "S_" + r["tag"], "uci": r["uci"]})
    if extra:
        for r in json.load(open(extra, encoding="utf-8")):
            b = replay_uci(r["uci"])
            seeds.append({"label": "X_" + r["label"], "uci": r["uci"]})
    return seeds


def pick_move(b, rng):
    moves = list(b.legal_moves)
    if not moves:
        return None
    quiet_piece, piece_cap, pawn = [], [], []
    for m in moves:
        pc = b.piece_type_at(m.from_square)
        if pc == chess.PAWN:
            pawn.append(m)
        elif b.is_capture(m):
            piece_cap.append(m)
        else:
            quiet_piece.append(m)
    r = rng.random()
    if r < 0.86 and quiet_piece:
        return rng.choice(quiet_piece)
    if r < 0.95 and piece_cap:
        return rng.choice(piece_cap)
    if pawn and r >= 0.95:
        return rng.choice(pawn)
    return rng.choice(moves)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--walks", type=int, default=40)
    ap.add_argument("--len", type=int, default=30)
    ap.add_argument("--prefix", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--extra", default=None)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    seeds = load_seeds(args.extra)
    seen = {}
    for s in seeds:
        start = replay_uci(s["uci"])
        # last positions of the seed proof itself
        b = chess.Board()
        n = len(s["uci"])
        for i, u in enumerate(s["uci"]):
            b.push(chess.Move.from_uci(u))
            if i + 1 >= n - args.prefix:
                f = fen4(b)
                if f not in seen:
                    seen[f] = {"fen4": f, "seed": s["label"], "proof_prefix": i + 1, "walk": []}
        for w in range(args.walks):
            b = start.copy(stack=False)
            walk = []
            for step in range(args.len):
                m = pick_move(b, rng)
                if m is None:
                    break
                b.push(m)
                walk.append(m.uci())
                f = fen4(b)
                if f not in seen:
                    seen[f] = {"fen4": f, "seed": s["label"], "proof_prefix": n, "walk": list(walk)}
    recs = list(seen.values())
    with open(args.out + ".fen", "w", encoding="utf-8", newline="\n") as f:
        for r in recs:
            f.write(r["fen4"] + "\n")
    with open(args.out + ".jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    by = {}
    for r in recs:
        by[r["seed"]] = by.get(r["seed"], 0) + 1
    print(f"seeds={len(seeds)} positions={len(recs)}")
    for k, v in by.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
