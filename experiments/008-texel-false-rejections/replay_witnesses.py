import chess, sys
games = {
 "caveat3": "1. e4 f5 2. e5 Nf6 3. Nc3 Nd5 4. Nxd5 Nc6 5. Ne3 Nb8 6. Nxf5 Nc6 7. Nd4 Nb8 8. f4 Nc6 9. f5 Nb8 10. f6 Nc6 11. g4 Nb8 12. g5 Nc6 13. g6 Nb8 14. Ne6 Nc6 15. Nxd8 Nb8 16. Ne6 Nc6 17. Nxf8 Nb8 18. Ne6 Nc6 19. Nc5 Nb8 20. Na4 Nc6 21. Nb6 Nb8 22. Nxc8 Nc6 23. Nb6 Nb8 24. Nd5 Nc6 25. Nf4 Nb8 26. Ne6 Na6 27. Ke2 Nb8 28. Kd3 Na6 29. Kc4 Nc5 30. Kxc5 d5 31. f7+",
 "caveat1": "1. e3 f5 2. e4 Nh6 3. e5 Ng4 4. e6 Nc6 5. b4 Nh6 6. Bb2 Ng4 7. Qf3 Nh6 8. Qa3 Ng4 9. Qa6 Nh6 10. Qb6 axb6 11. Bd4 Ng4 12. Bc5 bxc5 13. Bd3 c4 14. Nc3 cxd3 15. cxd3 b6 16. Nb5 Ba6 17. Na7 Nb8 18. Nc8 Bb7 19. g3 Na6 20. Nf3 Nc5 21. Nh4 Ne4 22. dxe4 Nh6 23. exf5 Ng4 24. Rg1 Bg2 25. f6 Bh1 26. Rg2 Nh6 27. f4 Ng4 28. f5 Nf2 29. g4 Nd3+ 30. Kd1 Nxb4 31. Ke1 Nxa2 32. g5 Nb4 33. Ra7 Nc6 34. g6 Ne5 35. Nf3 Ng4 36. Ng5 Nf2 37. Nf7 Nh3 38. Nh6 Ng5 39. Ng8 Nf7 40. exf7#",
}
import re
for name, pgn in games.items():
    b = chess.Board()
    toks = [t for t in pgn.split() if not re.match(r'^\d+\.$', t)]
    for t in toks:
        m = b.parse_san(t)  # raises if illegal/ambiguous
        b.push(m)
    print(name, len(toks), "plies")
    print("  final:", b.fen(en_passant="legal"), "check:", b.is_check(), "mate:", b.is_checkmate())
    b.pop(); print("  prefinal:", b.fen(en_passant="legal"), "legal ep:", [b.san(m) for m in b.legal_moves if b.is_en_passant(m)])
