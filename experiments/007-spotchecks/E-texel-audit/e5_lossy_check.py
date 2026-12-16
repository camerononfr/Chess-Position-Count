"""E5c (side check): Tromp's 988 'illegal: Lossy FEN conversion' lines. Does python-chess see a
strictly legal en passant capture / valid castling rights there (i.e. would the FEN field be meaningful)?
usage: python -I e5_lossy_check.py <ChessPositionRanking dir>"""
import sys, os, collections, chess
d = sys.argv[1]
res = collections.Counter(); ex = {}
for fn in ("Texel.out.94903", "Texel.out.95544"):
    for line in open(os.path.join(d, fn), encoding="utf-8"):
        t = line.split()
        if len(t) < 8 or t[6] != "illegal:" or t[7] != "Lossy":
            continue
        fen = " ".join(t[:6])
        b = chess.Board(fen)
        if t[3] != "-":
            k = ("ep", "legal-ep" if b.has_legal_en_passant() else "no-legal-ep",
                 "pseudo-ep" if b.has_pseudo_legal_en_passant() else "no-pseudo-ep")
        else:
            k = ("castle", t[2], "clean_castling_rights==given" if
                 b.clean_castling_rights() == b.castling_rights else "rights-not-supported-by-board")
        res[k] += 1; ex.setdefault(k, fen)
for k, v in sorted(res.items()):
    print(v, k, "e.g.", ex[k])
print("total", sum(res.values()))
