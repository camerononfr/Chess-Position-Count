"""Independent 1-ply retro check of the 4-man castling-right positions (cross-model review of C34, 2026-12-07).

Enumerates all 4-man positions with a non-empty castling mask (same enumeration as ep_castling_static.py),
drops those killed by the general STM theorem, and for the rest searches for a legal last move by the side
that just moved (L). Own code from the rules of chess (D1):
  * L's men locked by a castling right in P (king on e1/e8, rook on its corner) never moved;
  * L's pawns on their home rank never moved;
  * candidate last moves: quiet/capturing un-moves of L's free K/Q/R/B/N (captured stm piece Q/R/B/N, or P
    on ranks 2-7), un-promotions (quiet or capturing), L pawn single/double pushes back (a double push only
    if P has no e.p. square and no legal e.p. capture would exist for stm), L pawn diagonal un-captures,
    L e.p. un-captures, un-castling if L has no rights left;
  * predecessor P' valid iff stm's king is not attacked in P' (and kings are not adjacent).
The predecessor keeps P's castling rights (rights can only shrink along a game), plus whatever rights
the un-capture of a stm rook on its corner might restore (irrelevant for this 1-ply existence test).
Prints the number of castling positions with no 1-ply predecessor (C34 claims 8,382, none deeper).
"""
import itertools, sys
sys.path.insert(0, __file__.rsplit("\\", 1)[0] if "\\" in __file__ else ".")
from ep_castling_static import attacked, adjacent, PIECES

KD = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
ND = [(1,2),(2,1),(-1,2),(-2,1),(1,-2),(2,-1),(-1,-2),(-2,-1)]
def on(f, r): return 0 <= f < 8 and 0 <= r < 8

def sources(b, to, t):
    """squares from which a piece of type t could have come to 'to' (path empty), quiet geometry"""
    f, r = to % 8, to // 8
    out = []
    if t == 'K':
        for df, dr in KD:
            s = (r+dr)*8 + f+df
            if on(f+df, r+dr) and s not in b: out.append(s)
        return out
    if t == 'N':
        for df, dr in ND:
            s = (r+dr)*8 + f+df
            if on(f+df, r+dr) and s not in b: out.append(s)
        return out
    dirs = KD if t == 'Q' else (KD[:4] if t == 'R' else KD[4:])
    for df, dr in dirs:
        ff, rr = f, r
        while True:
            ff += df; rr += dr
            if not on(ff, rr): break
            s = rr*8 + ff
            if s in b: break
            out.append(s)
    return out

def legal_ep_exists(b, wtm, ep):
    """does stm have a legal e.p. capture onto ep in b?"""
    f, r = ep % 8, ep // 8
    if wtm:
        cap = ep - 8
        if b.get(cap) != 'p': return False
        for d in (-1, 1):
            s = cap + d
            if on(f+d, r-1) and b.get(s) == 'P':
                a = dict(b); del a[s]; del a[cap]; a[ep] = 'P'
                k = [x for x, c in a.items() if c == 'K'][0]
                if not attacked(a, k, False): return True
    else:
        cap = ep + 8
        if b.get(cap) != 'P': return False
        for d in (-1, 1):
            s = cap + d
            if on(f+d, r+1) and b.get(s) == 'p':
                a = dict(b); del a[s]; del a[cap]; a[ep] = 'p'
                k = [x for x, c in a.items() if c == 'k'][0]
                if not attacked(a, k, True): return True
    return False

# Optional extra static test applied to every predecessor (None = off, the default used for all runs except
# pawn_family_check.py --c1, which plugs in the C1 / sealed back-rank bishop rule).
EXTRA_INVALID = None

def has_pred(b, wtm, mask, ep=None):
    Lw = not wtm
    stmK = [s for s, c in b.items() if c == ('K' if wtm else 'k')][0]
    def ok(p2):
        if EXTRA_INVALID is not None and EXTRA_INVALID(p2): return False
        return not attacked(p2, stmK, Lw)
    caps = ['Q', 'R', 'B', 'N', 'P']
    def capc(c): return c if wtm else c.lower()   # captured piece belongs to stm
    lock = set()
    if Lw:
        if 'K' in mask: lock |= {4, 7}
        if 'Q' in mask: lock |= {4, 0}
    else:
        if 'k' in mask: lock |= {60, 63}
        if 'q' in mask: lock |= {60, 56}
    if ep is not None:
        # only the double push across ep
        if Lw: to, frm = ep + 8, ep - 8
        else: to, frm = ep - 8, ep + 8
        if b.get(to) != ('P' if Lw else 'p') or ep in b or frm in b: return False
        p2 = dict(b); del p2[to]; p2[frm] = 'P' if Lw else 'p'
        return ok(p2)
    for s, c in list(b.items()):
        if c.isupper() != Lw: continue
        if s in lock: continue
        t = c.upper()
        if t == 'P':
            fwd = 1 if Lw else -1
            r = s // 8
            home = 1 if Lw else 6
            if r == home: continue
            frm = s - 8*fwd
            if frm // 8 >= 1 and frm // 8 <= 6 and frm not in b:
                p2 = dict(b); del p2[s]; p2[frm] = c
                if ok(p2): return True
                # double push back
                dbl_to = 3 if Lw else 4
                if r == dbl_to:
                    orig = s - 16*fwd
                    if orig not in b:
                        mid = s - 8*fwd
                        if not legal_ep_exists(b, wtm, mid):
                            p2 = dict(b); del p2[s]; p2[orig] = c
                            if ok(p2): return True
            for d in (-1, 1):
                f = s % 8 + d
                if not 0 <= f < 8: continue
                frm = (r - fwd)*8 + f
                if not (1 <= (r - fwd) <= 6) or frm in b: continue
                for C in caps:
                    if C == 'P' and not (1 <= r <= 6): continue
                    p2 = dict(b); p2[frm] = c; p2[s] = capc(C)
                    if ok(p2): return True
                # e.p. un-capture: L pawn on rank 6 (white) took a pawn that had double-pushed
                if r == (5 if Lw else 2):
                    capsq = s - 8*fwd; origsq = s + 8*fwd
                    if capsq not in b and origsq not in b:
                        p2 = dict(b); del p2[s]; p2[frm] = c; p2[capsq] = 'p' if Lw else 'P'
                        if ok(p2): return True
            continue
        # piece un-moves
        for frm in sources(b, s, t):
            if frm in lock: continue
            p2 = dict(b); del p2[s]; p2[frm] = c
            if ok(p2): return True
            for C in caps:
                if C == 'P' and not (1 <= s // 8 <= 6): continue
                p3 = dict(p2); p3[s] = capc(C)
                if ok(p3): return True
        # un-promotion
        if t in 'QRBN' and s // 8 == (7 if Lw else 0):
            pre = 6 if Lw else 1
            q = pre*8 + s % 8
            if q not in b:
                p2 = dict(b); del p2[s]; p2[q] = 'P' if Lw else 'p'
                if ok(p2): return True
            for d in (-1, 1):
                f = s % 8 + d
                if not 0 <= f < 8: continue
                q = pre*8 + f
                if q in b: continue
                for C in 'QRBN':
                    p2 = dict(b); p2[q] = 'P' if Lw else 'p'; p2[s] = capc(C)
                    if ok(p2): return True
    # un-castling (L must have no rights left)
    hasright = any(x in mask for x in ('KQ' if Lw else 'kq'))
    if not hasright:
        home = 0 if Lw else 7
        K, R = ('K', 'R') if Lw else ('k', 'r')
        e, fsq, g, h = home*8+4, home*8+5, home*8+6, home*8+7
        c1, d1, a, bb = home*8+2, home*8+3, home*8, home*8+1
        if b.get(g) == K and b.get(fsq) == R and e not in b and h not in b:
            p2 = dict(b); del p2[g]; del p2[fsq]; p2[e] = K; p2[h] = R
            if ok(p2) and not any(attacked(p2, x, wtm) for x in (e, fsq, g)): return True
        if b.get(c1) == K and b.get(d1) == R and e not in b and a not in b and bb not in b:
            p2 = dict(b); del p2[c1]; del p2[d1]; p2[e] = K; p2[a] = R
            if ok(p2) and not any(attacked(p2, x, wtm) for x in (e, d1, c1)): return True
    return False

def main():
    masks = []
    for wm in ['', 'K', 'Q', 'KQ']:
        for bm in ['', 'k', 'q', 'kq']:
            if wm or bm: masks.append(wm + bm)
    tot = 0; stm_dead = 0; dead = 0; dead_list = []
    for mask in masks:
        fixed = {}; wneed = []; bneed = []
        if any(c in mask for c in 'KQ'): fixed[4] = 'K'
        else: wneed.append('K')
        if 'K' in mask: fixed[7] = 'R'
        if 'Q' in mask: fixed[0] = 'R'
        if any(c in mask for c in 'kq'): fixed[60] = 'k'
        else: bneed.append('K')
        if 'k' in mask: fixed[63] = 'r'
        if 'q' in mask: fixed[56] = 'r'
        extra = 4 - (len(fixed) + len(wneed) + len(bneed))
        if extra < 0: continue
        for ew in range(extra + 1):
            eb = extra - ew
            for wset in itertools.combinations_with_replacement(PIECES, ew):
                for bset in itertools.combinations_with_replacement(PIECES, eb):
                    need = [(p, True) for p in wneed + list(wset)] + [(p, False) for p in bneed + list(bset)]
                    occ = set(fixed)
                    squares = [s for s in range(64) if s not in occ]
                    seen = set()
                    for combo in itertools.permutations(squares, len(need)):
                        bd = dict(fixed); okp = True
                        for (p, w), s in zip(need, combo):
                            if p == 'P' and not (1 <= s // 8 <= 6): okp = False; break
                            bd[s] = p if w else p.lower()
                        if not okp: continue
                        key = tuple(sorted(bd.items()))
                        if key in seen: continue
                        seen.add(key)
                        wk = [s for s, c in bd.items() if c == 'K'][0]; bk = [s for s, c in bd.items() if c == 'k'][0]
                        if adjacent(wk, bk): continue
                        for wtm in (True, False):
                            if attacked(bd, bk if wtm else wk, wtm): continue
                            tot += 1
                            lastw = not wtm
                            lock = set()
                            if lastw:
                                if 'K' in mask: lock |= {4, 7}
                                if 'Q' in mask: lock |= {4, 0}
                            else:
                                if 'k' in mask: lock |= {60, 63}
                                if 'q' in mask: lock |= {60, 56}
                            men = [s for s, c in bd.items() if c.isupper() == lastw]
                            if all((s in lock) or (bd[s] == 'P' and s // 8 == 1) or (bd[s] == 'p' and s // 8 == 6) for s in men):
                                stm_dead += 1; continue
                            if not has_pred(bd, wtm, mask):
                                dead += 1; dead_list.append((bd, wtm, mask))
    print(f"castling positions={tot}  STM-theorem={stm_dead}  rest={tot-stm_dead}  no 1-ply predecessor={dead}  => 1-ply-alive={tot-stm_dead-dead}")
    with open("castling_retro1_dead.txt", "w") as f:
        for bd, wtm, mask in dead_list:
            rows = []
            for r in range(7, -1, -1):
                e = 0; row = ""
                for ff in range(8):
                    c = bd.get(r*8+ff)
                    if c is None: e += 1; continue
                    if e: row += str(e); e = 0
                    row += c
                if e: row += str(e)
                rows.append(row)
            f.write("/".join(rows) + (" w " if wtm else " b ") + mask + " -\n")

if __name__ == "__main__":
    main()
