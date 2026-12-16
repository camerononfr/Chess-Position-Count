"""E1: independent replay of the two 008 witness games (python-chess 1.11.2).
Own tokenizer; every SAN is resolved by searching board.legal_moves (not parse_san),
so a move counts as legal only if some strictly legal move has that SAN."""
import sys, chess

EP = ("1. e4 f5 2. e5 Nf6 3. Nc3 Nd5 4. Nxd5 Nc6 5. Ne3 Nb8 6. Nxf5 Nc6 7. Nd4 Nb8 8. f4 Nc6 "
      "9. f5 Nb8 10. f6 Nc6 11. g4 Nb8 12. g5 Nc6 13. g6 Nb8 14. Ne6 Nc6 15. Nxd8 Nb8 16. Ne6 Nc6 "
      "17. Nxf8 Nb8 18. Ne6 Nc6 19. Nc5 Nb8 20. Na4 Nc6 21. Nb6 Nb8 22. Nxc8 Nc6 23. Nb6 Nb8 "
      "24. Nd5 Nc6 25. Nf4 Nb8 26. Ne6 Na6 27. Ke2 Nb8 28. Kd3 Na6 29. Kc4 Nc5 30. Kxc5 d5 31. f7+")
NFI = ("1. e3 f5 2. e4 Nh6 3. e5 Ng4 4. e6 Nc6 5. b4 Nh6 6. Bb2 Ng4 7. Qf3 Nh6 8. Qa3 Ng4 "
       "9. Qa6 Nh6 10. Qb6 axb6 11. Bd4 Ng4 12. Bc5 bxc5 13. Bd3 c4 14. Nc3 cxd3 15. cxd3 b6 "
       "16. Nb5 Ba6 17. Na7 Nb8 18. Nc8 Bb7 19. g3 Na6 20. Nf3 Nc5 21. Nh4 Ne4 22. dxe4 Nh6 "
       "23. exf5 Ng4 24. Rg1 Bg2 25. f6 Bh1 26. Rg2 Nh6 27. f4 Ng4 28. f5 Nf2 29. g4 Nd3+ "
       "30. Kd1 Nxb4 31. Ke1 Nxa2 32. g5 Nb4 33. Ra7 Nc6 34. g6 Ne5 35. Nf3 Ng4 36. Ng5 Nf2 "
       "37. Nf7 Nh3 38. Nh6 Ng5 39. Ng8 Nf7 40. exf7#")
EXPECT = {
    "EP": "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -",
    "NFI": "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -",
}

def play(pgn):
    b = chess.Board()
    toks = [t for t in pgn.split() if not t.rstrip(".").isdigit()]
    for i, t in enumerate(toks):
        matches = [m for m in b.legal_moves if b.san(m) == t]
        if len(matches) != 1:
            raise SystemExit(f"ply {i+1} {t!r}: {len(matches)} legal matches")
        b.push(matches[0])
    return b, len(toks)

ok = True
for name, pgn in (("EP", EP), ("NFI", NFI)):
    b, n = play(pgn)
    fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
    print(f"{name}: {n} plies, all legal; final {fen4}; check={b.is_check()} mate={b.is_checkmate()}"
          f" valid={b.is_valid()}")
    print(f"   matches README: {fen4 == EXPECT[name]}")
    ok &= fen4 == EXPECT[name]
    last = b.pop()
    pre = b
    print(f"   last move {last.uci()} capture={pre.is_capture(last)} captured={pre.piece_at(last.to_square)}")
    eps = [m for m in pre.legal_moves if pre.is_en_passant(m)]
    print(f"   pre-final FEN(legal ep) {pre.fen(en_passant='legal')}; legal ep moves: {[pre.san(m) for m in eps]}")
    if name == "EP":
        ok &= [pre.san(m) for m in eps] == ["exd6"] and pre.ep_square == chess.D6
        # Black made no captures? (White still has 16 men)
        print(f"   white men in final: {chess.popcount(b.occupied_co[chess.WHITE])}")
        # predecessor of 30...d5 with pawn on d6 instead of d7: is the side not to move in check?
        t = chess.Board(pre.fen()); t.remove_piece_at(chess.D5); t.set_piece_at(chess.D6, chess.Piece(chess.PAWN, chess.BLACK))
        t.turn = chess.BLACK; t.ep_square = None
        print(f"   hypothetical d6-d5 predecessor {t.fen()}: white king attacked by black? "
              f"{t.is_attacked_by(chess.BLACK, t.king(chess.WHITE))}  (=> illegal, Black to move with White in check)")
    if name == "NFI":
        ok &= pre.piece_at(last.to_square) == chess.Piece(chess.KNIGHT, chess.BLACK)
print("ALL OK" if ok else "MISMATCH")
