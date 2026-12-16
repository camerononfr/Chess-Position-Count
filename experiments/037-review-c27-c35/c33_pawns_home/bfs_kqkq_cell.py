"""Independent check of one C33 cell (cross-model review, 2026-12-07): 32-man positions with all 16 pawns
at home and full castling rights KQkq.

With KQkq no king or rook ever moved; with all pawns home and 32 men no pawn moved and nothing was
captured; bishops and queens are boxed in. So every game reaching such a position consists only of knight
moves, and every intermediate position is in the same cell. The cell's reachable set is therefore exactly
the BFS closure of the start position under quiet knight moves (a move is legal iff the mover's own king
is not left attacked; kings are attacked only by enemy knights on d3/f3 resp. d6/f6).

Prints: total states, candidates (side not to move not in check), BFS-reachable count, and the
candidates not reached (C33 claims 314,224 reachable of 314,225 candidates, the one trap being
r1bqkbNr/pppppppp/7N/5n2/6n1/8/PPPPPPPP/R1BQKB1R b KQkq -).
"""
import itertools
from collections import deque

def sq(name): return "abcdefgh".index(name[0]) + 8 * (int(name[1]) - 1)
FREE = [f + 8 * r for r in range(2, 6) for f in range(8)] + [sq(s) for s in ("b1", "g1", "b8", "g8")]
FREESET = set(FREE)
ND = [(1,2),(2,1),(-1,2),(-2,1),(1,-2),(2,-1),(-1,-2),(-2,-1)]
NB = {}
for s in range(64):
    f, r = s % 8, s // 8
    NB[s] = [(r+dr)*8 + f+df for df, dr in ND if 0 <= f+df < 8 and 0 <= r+dr < 8]
WK, BK = sq("e1"), sq("e8")
W_CHECKERS = {s for s in FREE if WK in NB[s]}   # black knight here checks white king
B_CHECKERS = {s for s in FREE if BK in NB[s]}

def legal_static(w, b, wtm):
    # side NOT to move must not be in check
    if wtm:  # black not to move? no: white to move -> black is not to move
        return not (set(w) & B_CHECKERS)
    return not (set(b) & W_CHECKERS)

def moves(state):
    w, b, wtm = state
    occ = set(w) | set(b)
    mine, other = (w, b) if wtm else (b, w)
    res = []
    for i, s in enumerate(mine):
        for t in NB[s]:
            if t not in FREESET or t in occ: continue
            nm = tuple(sorted(mine[:i] + mine[i+1:] + (t,)))
            # own king must not be attacked after the move (enemy knights don't move)
            if wtm and (set(other) & W_CHECKERS): continue
            if (not wtm) and (set(other) & B_CHECKERS): continue
            res.append((nm, other, False) if wtm else (other, nm, True))
    return res

def fen(state):
    w, b, wtm = state
    board = {}
    base = {"a1":"R","c1":"B","d1":"Q","e1":"K","f1":"B","h1":"R","a8":"r","c8":"b","d8":"q","e8":"k","f8":"b","h8":"r"}
    for k, v in base.items(): board[sq(k)] = v
    for f in range(8): board[8 + f] = "P"; board[48 + f] = "p"
    for s in w: board[s] = "N"
    for s in b: board[s] = "n"
    rows = []
    for r in range(7, -1, -1):
        e = 0; row = ""
        for f in range(8):
            c = board.get(r*8+f)
            if c is None: e += 1; continue
            if e: row += str(e); e = 0
            row += c
        if e: row += str(e)
        rows.append(row)
    return "/".join(rows) + (" w" if wtm else " b") + " KQkq -"

start = ((sq("b1"), sq("g1")), (sq("b8"), sq("g8")), True)
seen = {start}
dq = deque([start])
while dq:
    s = dq.popleft()
    for t in moves(s):
        if t not in seen:
            seen.add(t); dq.append(t)

total = 0; cand = 0; missed = []
for w in itertools.combinations(FREE, 2):
    rest = [x for x in FREE if x not in w]
    for b in itertools.combinations(rest, 2):
        for wtm in (True, False):
            st = (tuple(sorted(w)), tuple(sorted(b)), wtm)
            total += 1
            if not legal_static(st[0], st[1], wtm): continue
            # a position where the side to move is checked by both enemy knights is a double knight check
            cand += 1
            if st not in seen: missed.append(st)
reach_legal = sum(1 for s in seen if legal_static(s[0], s[1], s[2]))
print(f"states={total} candidates(side not to move not in check)={cand} reached={len(seen)} (all reached are candidates: {reach_legal==len(seen)})")
by = {}
for st in missed:
    w, b, wtm = st
    chk = len(set(b) & W_CHECKERS) if wtm else len(set(w) & B_CHECKERS)
    by.setdefault(chk, []).append(st)
for k in sorted(by):
    print(f"  not reached with side-to-move in {k}-fold knight check: {len(by[k])}")
for st in by.get(0, [])[:10]:
    print("   unreached, no check:", fen(st))

# Parity: every knight move changes the colour of its square, so the number of knights (both sides)
# on light squares changes parity with every ply. From the start (WTM, ply 0) a WTM position has even
# ply count and a BTM position odd.
def light(s): return (s % 8 + s // 8 + 1) % 2 == 0   # a1 dark, h1 light
def nl(st): return sum(light(s) for s in st[0]) + sum(light(s) for s in st[1])
p0 = nl(start)
good = [st for st in missed if ((nl(st) - p0) % 2) == (0 if st[2] else 1)]
cand_good = 0
for w in itertools.combinations(FREE, 2):
    rest = [x for x in FREE if x not in w]
    for b in itertools.combinations(rest, 2):
        for wtm in (True, False):
            st = (tuple(sorted(w)), tuple(sorted(b)), wtm)
            if legal_static(st[0], st[1], wtm) and ((nl(st) - p0) % 2) == (0 if wtm else 1):
                cand_good += 1
print(f"parity-consistent candidates={cand_good}; reached={len(seen)}; parity-consistent candidates NOT reached={len(good)}")
for st in good:
    w, b, wtm = st
    chk = len(set(b) & W_CHECKERS) if wtm else len(set(w) & B_CHECKERS)
    print(f"   {fen(st)}   (side to move in {chk}-fold check)")
