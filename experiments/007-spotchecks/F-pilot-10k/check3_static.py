"""Check 3: 300 random statically-rejected rows of the 009 sample, confirmed illegal by python-chess
where an elementary rule applies; the rest are written out for texelutil -f.
Usage: python -I check3_static.py <009 dir> <outdir>
Writes <outdir>/check3_rows.tsv (idx, rank, fen4, mult, static reason, python-chess findings, route)
       <outdir>/check3_all300.fen (all 300, '<fen4> 0 1', for texel corroboration)
       <outdir>/check3_texel_needed.fen (rows python-chess cannot settle)."""
import sys, os, random, collections, chess

exp, out = sys.argv[1], sys.argv[2]
rows = []
with open(os.path.join(exp, "sample_10k_stage0.tsv"), encoding="utf-8") as f:
    f.readline()
    for l in f:
        rows.append(l.rstrip("\r\n").split("\t"))
illegal = [r for r in rows if r[4] == "illegal"]
print(f"static-illegal rows: {len(illegal)}")
SEED = 2026120362
pick = random.Random(SEED).sample(illegal, 300)
pick.sort(key=lambda r: int(r[0]))


def findings(fen4):
    b = chess.Board(fen4 + " 0 1")
    f = []
    wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
    if wk is None or bk is None or len(b.pieces(chess.KING, chess.WHITE)) != 1 or len(b.pieces(chess.KING, chess.BLACK)) != 1:
        f.append("king_count")
        return f
    stm, nstm = b.turn, not b.turn
    stm_in_check = b.is_attacked_by(nstm, b.king(stm))
    nstm_in_check = b.is_attacked_by(stm, b.king(nstm))
    if nstm_in_check:
        f.append("side_not_to_move_in_check")
    if stm_in_check and nstm_in_check:
        f.append("both_kings_in_check")
    if chess.square_distance(wk, bk) <= 1:
        f.append("adjacent_kings")
    nchk = len(b.attackers(nstm, b.king(stm)))
    if nchk >= 3:
        f.append(f"checkers={nchk}")
    if b.pawns & (chess.BB_RANK_1 | chess.BB_RANK_8):
        f.append("pawn_on_back_rank")
    ep = fen4.split()[3]
    if ep != "-":
        sq = chess.parse_square(ep)
        # double-push geometry: pawn of side not to move just passed over sq
        if stm == chess.WHITE:
            ok_geom = (chess.square_rank(sq) == 5 and b.piece_at(sq - 8) == chess.Piece(chess.PAWN, chess.BLACK)
                       and b.piece_at(sq) is None and b.piece_at(sq + 8) is None)
        else:
            ok_geom = (chess.square_rank(sq) == 2 and b.piece_at(sq + 8) == chess.Piece(chess.PAWN, chess.WHITE)
                       and b.piece_at(sq) is None and b.piece_at(sq - 8) is None)
        if not ok_geom:
            f.append("ep_bad_geometry")
        b.ep_square = sq
        if not b.has_legal_en_passant():
            f.append("ep_no_strictly_legal_capture")
    return f


ROUTE_PC = {"side_not_to_move_in_check", "both_kings_in_check", "adjacent_kings", "ep_bad_geometry",
            "ep_no_strictly_legal_capture", "king_count", "pawn_on_back_rank"}
by_reason = collections.defaultdict(lambda: [0, 0])
consistent = collections.Counter()
need = []
with open(os.path.join(out, "check3_rows.tsv"), "w", newline="\n", encoding="utf-8") as fo:
    fo.write("idx\trank\tfen4\tmult\tstatic_reason\tpychess_findings\troute\n")
    for r in pick:
        fs = findings(r[2])
        pc = any(x in ROUTE_PC or x.startswith("checkers=") for x in fs)
        route = "python-chess" if pc else "texel"
        by_reason[r[5]][0 if pc else 1] += 1
        # does python-chess confirm the *specific* static reason (where it is elementary)?
        spec = {"Both Kings in Check": "both_kings_in_check", "Side Not To Move in Check": "side_not_to_move_in_check",
                "Adjacent Kings": "adjacent_kings", "No Strictly Legal EP Capture": "ep_no_strictly_legal_capture"}
        if r[5] in spec:
            consistent[(r[5], spec[r[5]] in fs)] += 1
        if r[5] == "Triple+ Check":
            consistent[(r[5], any(x.startswith("checkers=") and int(x.split("=")[1]) >= 3 for x in fs))] += 1
        fo.write("\t".join(r[:4] + [r[5], ",".join(fs) or "-", route]) + "\n")
        if not pc:
            need.append(r)
with open(os.path.join(out, "check3_all300.fen"), "w", newline="\n") as fo:
    for r in pick:
        fo.write(r[2] + " 0 1\n")
with open(os.path.join(out, "check3_texel_needed.fen"), "w", newline="\n") as fo:
    for r in need:
        fo.write(r[2] + " 0 1\n")
print(f"seed={SEED} picked=300")
print("static reason: [confirmed by python-chess, needs texel]")
for k, v in sorted(by_reason.items(), key=lambda kv: -sum(kv[1])):
    print(f"  {k:45s} {v}")
print("specific static reason reproduced by python-chess:")
for k, v in sorted(consistent.items()):
    print(f"  {k}: {v}")
print(f"python-chess confirmed: {300 - len(need)}  texel needed: {len(need)}")
