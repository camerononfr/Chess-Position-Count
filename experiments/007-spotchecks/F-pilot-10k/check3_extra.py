"""Check 3 (extra): two elementary, independently coded necessary conditions applied to the 44 rows
python-chess's check rules could not settle.
 (a) promotion count: for each colour, minimum promoted pieces = max(0,Q-1)+max(0,R-2)+max(0,N-2)
     +max(0,light B-1)+max(0,dark B-1); legal requires that + pawns <= 8.
 (b) corner bishop: a black bishop on h8 (a8) with a black pawn on g7 (b7), or a white bishop on
     h1 (a1) with a white pawn on g2 (b2): the pawn is on its home square and never left it, and the
     corner is reachable only through that square; no bishop starts on the corner. Illegal.
Usage: python -I check3_extra.py check3_rows.tsv"""
import sys, collections, chess
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
rows = [r for r in rows if r[6] == "texel"]
LIGHT = chess.BB_LIGHT_SQUARES
def promo_violation(b):
    out = []
    for c in (chess.WHITE, chess.BLACK):
        q = len(b.pieces(chess.QUEEN, c)); r = len(b.pieces(chess.ROOK, c)); n = len(b.pieces(chess.KNIGHT, c))
        bb = b.pieces_mask(chess.BISHOP, c); bl = bin(bb & LIGHT).count("1"); bd = bin(bb & ~LIGHT).count("1")
        p = len(b.pieces(chess.PAWN, c))
        need = max(0, q-1) + max(0, r-2) + max(0, n-2) + max(0, bl-1) + max(0, bd-1)
        if need + p > 8: out.append(f"{'w' if c else 'b'}:promoted>={need}+pawns={p}>8")
    return out
def corner(b):
    out = []
    for bsq, psq, col in ((chess.H8, chess.G7, chess.BLACK), (chess.A8, chess.B7, chess.BLACK), (chess.H1, chess.G2, chess.WHITE), (chess.A1, chess.B2, chess.WHITE)):
        if b.piece_at(bsq) == chess.Piece(chess.BISHOP, col) and b.piece_at(psq) == chess.Piece(chess.PAWN, col):
            out.append(f"corner_bishop_{chess.square_name(bsq)}")
    return out
cnt = collections.Counter(); conf = []
for r in rows:
    b = chess.Board(r[2] + " 0 1")
    f = promo_violation(b) + corner(b)
    cnt[(r[4], bool(f))] += 1
    if f: conf.append((r[0], r[4], f))
for k, v in sorted(cnt.items()): print(f"  static={k[0]:40s} elementary-confirmed={k[1]}: {v}")
for c in conf: print("  CONFIRMED", *c)
print(f"rows={len(rows)} confirmed by elementary own-code rule: {len(conf)}; still texel-only: {len(rows)-len(conf)}")
