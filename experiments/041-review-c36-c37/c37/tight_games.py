"""C37 review, part C: legal positions from games steered into the bug classes V-S found, with few captures.

V-S's round-1 bugs were all about promotion bookkeeping inside the proof-kernel search: (1) a forward-promoted
pawn later captured by a pawn (rank-CSP domain), (2) several same-colour promotions on one file, a non-extreme one
captured, (3) a pawn that promoted on file f before a same-colour pawn capture-promoted from f, then captured later,
(4) many pawns on one file. A false ILLEGAL needs every proof kernel refuted, so legal positions with FEW captures
(few kernels) and such events are the sharp test. This generator plays random games from the start with a policy:
  - a random subset of pawns per game is frozen (never moved) to create blocked squares / sealed files;
  - pawn moves and pawn captures are preferred, promotions always taken (25% knight/bishop/rook underpromotions);
  - after a promotion, captures OF promoted units are preferred (by pawns with probability 0.7);
  - non-pawn x non-pawn captures are avoided (they only add kernels);
  - games stop at 40 captures or 160 plies.
For every game we record the event history; every position after a promotion has happened is a candidate.
We keep positions with <= MAXCAP captures and at least one tagged event, dedupe, and save with the UCI move list
(each position is legal by construction; run_cert.py re-checks nothing about legality, the proof is the game).
"""
import argparse
import collections
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
from common import fen4  # noqa: E402


def play(rng, maxcap):
    b = chess.Board()
    frozen = set()
    for f in range(8):
        if rng.random() < 0.35:
            frozen.add(chess.square(f, 1))
        if rng.random() < 0.35:
            frozen.add(chess.square(f, 6))
    origin = {s: s for s in chess.SQUARES if b.piece_at(s)}   # unit id = start square, follows the unit
    promoted = {}          # unit id -> (colour, file of promotion)
    prom_files = collections.Counter()
    events = set()
    moves, out = [], []
    caps = 0
    for ply in range(160):
        legal = list(b.legal_moves)
        if not legal:
            break
        scored = []
        for m in legal:
            p = b.piece_at(m.from_square)
            uid = origin.get(m.from_square)
            if p.piece_type == chess.PAWN and uid in frozen:
                continue
            w = 1.0
            cap = b.is_capture(m)
            victim_sq = m.to_square
            if b.is_en_passant(m):
                victim_sq = chess.square(chess.square_file(m.to_square), chess.square_rank(m.from_square))
            vuid = origin.get(victim_sq) if cap else None
            if p.piece_type == chess.PAWN:
                w = 6.0
                if m.promotion:
                    w = 60.0
                    if m.promotion != chess.QUEEN:
                        w = 60.0 * (0.25 / 3) / 0.75
                if cap:
                    w *= 3.0
            else:
                if cap and b.piece_type_at(victim_sq) != chess.PAWN and vuid not in promoted:
                    w = 0.05
            if cap and vuid in promoted:
                w *= 25.0 if p.piece_type == chess.PAWN else 8.0
            if cap and vuid in frozen:
                w *= 0.02
            scored.append((w, m))
        if not scored:
            scored = [(1.0, m) for m in legal]
        tot = sum(w for w, _ in scored)
        r = rng.random() * tot
        for w, m in scored:
            r -= w
            if r <= 0:
                break
        p = b.piece_at(m.from_square)
        uid = origin.pop(m.from_square)
        cap = b.is_capture(m)
        if cap:
            victim_sq = m.to_square
            if b.is_en_passant(m):
                victim_sq = chess.square(chess.square_file(m.to_square), chess.square_rank(m.from_square))
                events.add("ep_capture")
            vuid = origin.pop(victim_sq)
            caps += 1
            if vuid in promoted:
                events.add("promoted_captured_by_pawn" if p.piece_type == chess.PAWN else "promoted_captured_by_piece")
        if m.promotion:
            f = chess.square_file(m.to_square)
            prom_files[(p.color, f)] += 1
            if prom_files[(p.color, f)] >= 2:
                events.add("two_proms_same_file")
            if cap:
                ff = chess.square_file(m.from_square)
                if prom_files[(p.color, ff)] >= 1:
                    events.add("capprom_from_file_with_earlier_prom")
                events.add("capture_promotion")
            if m.promotion != chess.QUEEN:
                events.add("underpromotion")
            promoted[uid] = (p.color, f)
        if b.is_castling(m):
            rook_from = chess.H1 if m.to_square == chess.G1 else chess.A1 if m.to_square == chess.C1 else \
                chess.H8 if m.to_square == chess.G8 else chess.A8
            rook_to = chess.F1 if m.to_square == chess.G1 else chess.D1 if m.to_square == chess.C1 else \
                chess.F8 if m.to_square == chess.G8 else chess.D8
            origin[rook_to] = origin.pop(rook_from)
        origin[m.to_square] = uid
        b.push(m)
        moves.append(m.uci())
        for f in range(8):
            n = sum(1 for r in range(8) if b.piece_type_at(chess.square(f, r)) == chess.PAWN)
            if n >= 5:
                events.add("five_pawns_one_file")
        if promoted and caps <= maxcap:
            out.append((fen4(b), list(moves), sorted(events), caps))
        if caps >= 40:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--games", type=int, default=3000)
    ap.add_argument("--maxcap", type=int, default=10)
    ap.add_argument("--per-game", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20261208)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    seen = {}
    ev = collections.Counter()
    for g in range(args.games):
        cands = [c for c in play(rng, args.maxcap) if c[2]]
        rng.shuffle(cands)
        rare = {"promoted_captured_by_pawn", "two_proms_same_file", "capprom_from_file_with_earlier_prom",
                "five_pawns_one_file", "ep_capture"}
        cands.sort(key=lambda c: -len(rare & set(c[2])))
        for f, mv, e, caps in cands[:args.per_game]:
            if f in seen:
                continue
            seen[f] = {"fen4": f, "uci": mv, "events": e, "caps": caps, "game": g}
            for x in e:
                ev[x] += 1
    recs = list(seen.values())
    with open(args.out + ".fen", "w", encoding="utf-8", newline="\n") as fo:
        for r in recs:
            fo.write(r["fen4"] + "\n")
    with open(args.out + ".jsonl", "w", encoding="utf-8", newline="\n") as fo:
        for r in recs:
            fo.write(json.dumps(r) + "\n")
    capdist = collections.Counter(r["caps"] for r in recs)
    print(f"games={args.games} positions={len(recs)} maxcap={args.maxcap}")
    print("events:", dict(ev))
    print("captures:", dict(sorted(capdist.items())))


if __name__ == "__main__":
    main()
