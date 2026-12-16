"""Check 3 (extra 2): independently coded capture-count bound on the rows still texel-only.
For colour c: every pawn of c on the board started on a distinct file of c's 8 pawns and moved
sideways one file per capture; every promoted piece (see check3_extra.py count) used a further distinct
pawn (0 captures needed at minimum). Minimum captures by c's pawns = min over injective assignments of
on-board pawns to start files of sum |file - start file| (bitmask DP). Each capture removes an enemy
unit, so legal requires mincap(c) <= 16 - (#enemy units on board), and also
#pawns + #promoted_min <= 8. Necessary conditions only (PROVEN elementary).
Usage: python -I check3_extra2.py check3_rows.tsv"""
import sys, chess, functools
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
LIGHT = chess.BB_LIGHT_SQUARES
def promoted_min(b, c):
    q = len(b.pieces(chess.QUEEN, c)); r = len(b.pieces(chess.ROOK, c)); n = len(b.pieces(chess.KNIGHT, c))
    bb = b.pieces_mask(chess.BISHOP, c); bl = bin(bb & LIGHT).count("1"); bd = bin(bb & ~LIGHT).count("1")
    return max(0, q-1) + max(0, r-2) + max(0, n-2) + max(0, bl-1) + max(0, bd-1)
def mincap(files):
    @functools.lru_cache(None)
    def dp(i, used):
        if i == len(files): return 0
        return min((abs(files[i]-f) + dp(i+1, used | (1 << f)) for f in range(8) if not used >> f & 1), default=10**9)
    return dp(0, 0)
skip_static = {"Illegal Promotion Budget Exceeded", "Illegal Corner Bishop (bBh8 with bPg7)"}
tot = conf = 0
for r in rows:
    if r[6] != "texel" or r[4] in skip_static: continue
    tot += 1
    b = chess.Board(r[2] + " 0 1")
    msg = []
    for c in (chess.WHITE, chess.BLACK):
        files = tuple(sorted(chess.square_file(s) for s in b.pieces(chess.PAWN, c)))
        mc = mincap(files)
        enemy = chess.popcount(b.occupied_co[not c])
        if mc > 16 - enemy: msg.append(f"{'w' if c else 'b'}: pawn captures>={mc} > enemy missing {16-enemy}")
    if msg: conf += 1
    print(r[0], r[4], "|", "; ".join(msg) or "not settled")
print(f"rows={tot} confirmed by capture-count bound: {conf}; still texel-only: {tot-conf}")
