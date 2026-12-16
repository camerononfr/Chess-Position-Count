"""Replay the five session-1 proof games (experiments/003-hypotheses-verification/proof_games.json)
plus the 10-ply EP game, with python-chess, and check the property each is meant to witness.

Usage: python -I replay_games.py <path-to-proof_games.json>
"""
import json
import sys
from collections import Counter

import chess

FILES = "abcdefgh"


def replay(moves_uci=None, moves_san=None):
    b = chess.Board()
    sans = []
    reps = Counter()
    reps[b._transposition_key()] += 1
    max_hm = 0
    caps = {chess.WHITE: 0, chess.BLACK: 0}
    pawn_caps = {chess.WHITE: 0, chess.BLACK: 0}
    proms = {chess.WHITE: 0, chess.BLACK: 0}
    seq = moves_uci if moves_uci is not None else moves_san
    for i, mv in enumerate(seq):
        if moves_uci is not None:
            m = chess.Move.from_uci(mv)
            if m not in b.legal_moves:
                raise ValueError(f"ply {i+1}: {mv} illegal in {b.fen()}")
        else:
            m = b.parse_san(mv)  # raises if illegal/ambiguous
        side = b.turn
        if b.is_capture(m):
            caps[side] += 1
            if b.piece_type_at(m.from_square) == chess.PAWN:
                pawn_caps[side] += 1
        if m.promotion:
            proms[side] += 1
        sans.append(b.san(m))
        b.push(m)
        reps[b._transposition_key()] += 1
        max_hm = max(max_hm, b.halfmove_clock)
    return b, sans, max(reps.values()), max_hm, caps, pawn_caps, proms


def movetext(sans):
    out = []
    for i, s in enumerate(sans):
        if i % 2 == 0:
            out.append(f"{i//2+1}. {s}")
        else:
            out.append(s)
    return " ".join(out)


def pawns(b, color):
    return [chess.square_name(s) for s in b.pieces(chess.PAWN, color)]


def rank_of(sqname):
    return int(sqname[1])


def props(name, b):
    wp, bp = pawns(b, chess.WHITE), pawns(b, chess.BLACK)
    men = len(b.piece_map())
    if name == "contrast_5a_wBh8_bPg7":
        pc = b.piece_at(chess.H8)
        g7 = b.piece_at(chess.G7)
        ok = pc == chess.Piece(chess.BISHOP, chess.WHITE) and g7 == chess.Piece(chess.PAWN, chess.BLACK)
        return ok, f"h8={pc.symbol() if pc else None}, g7={g7.symbol() if g7 else None}"
    if name == "counterexample_5b_all8_rank7_rank2":
        ok = sorted(wp) == [f + "7" for f in FILES] and sorted(bp) == [f + "2" for f in FILES]
        return ok, f"W pawns={sorted(wp)}, B pawns={sorted(bp)}, men={men}"
    if name == "sharpness_5b_0cap_4perColour":
        w57 = sum(1 for s in wp if rank_of(s) >= 5)
        b24 = sum(1 for s in bp if rank_of(s) <= 4)
        ok = men == 32 and w57 == 4 and b24 == 4
        return ok, f"men={men}, W on ranks 5-7={w57}, B on ranks 2-4={b24}"
    if name == "counterexample_5b_6white_dfile":
        d = sorted(s for s in wp if s[0] == "d")
        ok = d == [f"d{r}" for r in range(2, 8)]
        return ok, f"white d-file pawns={d}"
    if name == "counterexample_5b_7perColour_queenside":
        wa = sum(1 for s in wp if s[0] in "abcd")
        ba = sum(1 for s in bp if s[0] in "abcd")
        ok = wa == 7 and ba == 7
        return ok, f"W pawns a-d={wa}, B pawns a-d={ba}, men={men}"
    if name == "tenply_ep":
        ep_moves = [b.san(m) for m in b.legal_moves if b.is_en_passant(m)]
        ok = b.has_legal_en_passant() and ep_moves == ["exd6"]
        return ok, f"has_legal_en_passant={b.has_legal_en_passant()}, legal EP moves={ep_moves}"
    return None, ""


def main():
    games = json.load(open(sys.argv[1]))
    games = dict(games)
    tenply = "d4 e5 Nf3 Nc6 Ng1 e4 Nf3 Ne5 dxe5 d5".split()
    rows = []
    for name, g in list(games.items()) + [("tenply_ep", None)]:
        if g is None:
            b, sans, mrep, mhm, caps, pcaps, proms = replay(moves_san=tenply)
            stored = None
            nplies = len(tenply)
        else:
            b, sans, mrep, mhm, caps, pcaps, proms = replay(moves_uci=g["moves"])
            stored = g["fen"]
            nplies = len(g["moves"])
            assert nplies == g["plies"], (name, nplies, g["plies"])
        fen4 = b.fen(en_passant="legal")
        fen_short = " ".join(fen4.split()[:4])
        stored_short = " ".join(stored.split()[:4]) if stored else None
        ok, detail = props(name, b)
        print("=" * 100)
        print("game:", name)
        print("plies:", nplies, "(all legal)")
        print("SAN:", movetext(sans))
        print("final FEN (en_passant='legal'):", fen4)
        print("final FEN (en_passant='fen')  :", b.fen(en_passant="fen"))
        if stored:
            print("stored FEN in proof_games.json:", stored, "| first 4 fields match:", fen_short == stored_short)
        print("max repetition count:", mrep, "| max halfmove clock:", mhm)
        print("captures W/B:", caps[chess.WHITE], caps[chess.BLACK], "| pawn captures W/B:", pcaps[chess.WHITE], pcaps[chess.BLACK],
              "| promotions W/B:", proms[chess.WHITE], proms[chess.BLACK], "| men on board:", len(b.piece_map()))
        print("status valid:", b.is_valid(), "| property holds:", ok, "|", detail)
        rows.append((name, nplies, fen4, ok))
    print("=" * 100)
    print("SUMMARY")
    for r in rows:
        print("\t".join(map(str, r)))


if __name__ == "__main__":
    main()
