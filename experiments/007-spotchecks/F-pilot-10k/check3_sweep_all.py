"""Check 3 (supplement): apply the elementary python-chess rules of check3_static.py and the counting
rules of check3_extra.py to ALL 9,158 static rejections (not just the 300 sample), per static reason.
Usage: python -I check3_sweep_all.py <009 dir>/sample_10k_stage0.tsv"""
import sys, collections, chess
rows = [l.rstrip("\r\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")][1:]
LIGHT = chess.BB_LIGHT_SQUARES
def elem(fen4):
    b = chess.Board(fen4 + " 0 1"); stm = b.turn
    if b.is_attacked_by(stm, b.king(not stm)): return "nstm_in_check"
    if chess.square_distance(b.king(True), b.king(False)) <= 1: return "adjacent"
    if len(b.attackers(not stm, b.king(stm))) >= 3: return "3+checkers"
    ep = fen4.split()[3]
    if ep != "-":
        b.ep_square = chess.parse_square(ep)
        if not b.has_legal_en_passant(): return "ep_not_strictly_legal"
    for c in (True, False):
        q = len(b.pieces(chess.QUEEN, c)); r = len(b.pieces(chess.ROOK, c)); n = len(b.pieces(chess.KNIGHT, c))
        bb = b.pieces_mask(chess.BISHOP, c); bl = bin(bb & LIGHT).count("1"); bd = bin(bb & ~LIGHT).count("1")
        if max(0,q-1)+max(0,r-2)+max(0,n-2)+max(0,bl-1)+max(0,bd-1) + len(b.pieces(chess.PAWN, c)) > 8: return "promotion_count"
    for bsq, psq, col in ((chess.H8, chess.G7, False), (chess.A8, chess.B7, False), (chess.H1, chess.G2, True), (chess.A1, chess.B2, True)):
        if b.piece_at(bsq) == chess.Piece(chess.BISHOP, col) and b.piece_at(psq) == chess.Piece(chess.PAWN, col): return "corner_bishop"
    return None
tab = collections.defaultdict(collections.Counter)
for r in rows:
    if r[4] != "illegal": continue
    tab[r[5]][elem(r[2]) or "NOT SETTLED by elementary rules"] += 1
tot = collections.Counter()
for k, c in sorted(tab.items(), key=lambda kv: -sum(kv[1].values())):
    print(f"{k} ({sum(c.values())}): {dict(c)}")
    for kk, v in c.items(): tot[kk.startswith("NOT")] += v
print(f"total static rejections={sum(tot.values())}; settled by elementary rules={tot[False]}; not settled={tot[True]}")
