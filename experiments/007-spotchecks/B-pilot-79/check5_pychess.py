"""Check 5 (python-chess part): for each of the 150 sampled static-classifier rejections, test the
python-chess-decidable illegality conditions independently of the old reason:
  OPP_CHECK  : side NOT to move is in check (board.was_into_check()). Illegal: the side not to move
               made the last move and a legal move never leaves the mover's king attacked; the
               start position has Black (side not to move) not in check.
  BOTH_CHECK : both kings attacked (implies OPP_CHECK).
  ADJ_KINGS  : kings on adjacent squares (implies OPP_CHECK, kings attack each other).
  CHECKERS>=3: side to move attacked by 3+ pieces (python-chess STATUS_TOO_MANY_CHECKERS);
               reported, but these positions are also sent to texelutil.
  BAD_EP     : FEN has an EP square but python-chess finds no strictly legal EP capture
               (board.ep_square differs from board._valid_ep_square() or no legal EP move).
Outputs a TSV, plus texel input files (all 150, and the subset not confirmed by OPP_CHECK/BAD_EP)."""
import sys
from collections import Counter

import chess

PY_ROUTE = {"Both Kings in Check", "Side Not To Move in Check", "Adjacent Kings"}

rows = []
with open(sys.argv[1], encoding="utf-8") as f:
    f.readline()
    for line in f:
        idx, fen, reason = line.rstrip("\r\n").split("\t")
        rows.append((int(idx), fen, reason))

out = open(sys.argv[2], "w", newline="\n")
out.write("idx\told_reason\topp_check\tboth_check\tadj_kings\tn_checkers\tbad_ep\tpy_status\tpy_confirms\tfen\n")
tally = Counter()
unconfirmed = []
for idx, fen, reason in rows:
    b = chess.Board(fen)
    opp = b.was_into_check()
    both = opp and b.is_check()
    wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
    adj = wk is not None and bk is not None and chess.square_distance(wk, bk) == 1
    ncheck = len(b.checkers())
    bad_ep = False
    if b.ep_square is not None:
        has_legal_ep = any(b.is_en_passant(m) for m in b.legal_moves)
        bad_ep = (not has_legal_ep) or (b._valid_ep_square() != b.ep_square)
    st = b.status()
    flags = [n for n in dir(chess) if n.startswith("STATUS_") and n != "STATUS_VALID"
             and getattr(chess, n) & st]
    # confirmation by the *specific* old reason where python-chess applies
    if reason == "Both Kings in Check":
        conf = both
    elif reason == "Side Not To Move in Check":
        conf = opp
    elif reason == "Adjacent Kings":
        conf = adj and opp
    else:
        conf = None  # not a python-chess category; goes to texelutil
    illegal_any = opp or bad_ep
    tally[(reason, conf)] += 1
    if conf is False:
        unconfirmed.append((idx, reason, fen))
    out.write(f"{idx}\t{reason}\t{opp}\t{both}\t{adj}\t{ncheck}\t{bad_ep}\t{'|'.join(flags) or 'VALID'}"
              f"\t{conf}\t{fen}\n")
out.close()

with open(sys.argv[3], "w", newline="\n") as f:  # all 150 -> texelutil second opinion
    for idx, fen, reason in rows:
        f.write(fen + "\n")
with open(sys.argv[4], "w", newline="\n") as f:  # the non-python-chess categories
    for idx, fen, reason in rows:
        if reason not in PY_ROUTE:
            f.write(fen + "\n")

for (reason, conf), c in sorted(tally.items(), key=lambda x: (-x[1], x[0][0])):
    print(f"{c:4d}  {reason:45s} python-chess confirms specific reason: {conf}")
print("python-chess categories:", sum(c for (r, cf), c in tally.items() if r in PY_ROUTE),
      " confirmed:", sum(c for (r, cf), c in tally.items() if cf is True))
print("other categories (to texelutil):", sum(c for (r, cf), c in tally.items() if cf is None))
print("UNCONFIRMED python-chess-category rows:", unconfirmed)
