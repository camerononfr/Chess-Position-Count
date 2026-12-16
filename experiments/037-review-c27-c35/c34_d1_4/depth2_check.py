"""Depth-2 retro check (cross-model review of C34, 2026-12-07).

For each candidate position (from retro2_family.exe pass 2: alive at 1 ply only through 5-man
un-capture predecessors or dead in-family ones), enumerate ALL its 1-ply predecessors with my general
retro generator and test whether any predecessor itself has a 1-ply predecessor. Positions where none
does are unreachable at depth 2.

Also verifies a given list of claimed depth-2 positions (argument 2, optional).
usage: python -I depth2_check.py candidates.txt [claimed_list.txt]
"""
import sys
sys.path.insert(0, ".")
from castling_retro1 import has_pred, sources, legal_ep_exists
from ep_castling_static import attacked

def parse(fen):
    f = fen.split()
    b = {}
    rows = f[0].split("/")
    for i, row in enumerate(rows):
        r = 7 - i; c = 0
        for ch in row:
            if ch.isdigit(): c += int(ch)
            else: b[r*8+c] = ch; c += 1
    wtm = f[1] == 'w'
    mask = "" if f[2] == '-' else f[2]
    ep = None
    if len(f) > 3 and f[3] != '-':
        ep = "abcdefgh".index(f[3][0]) + 8*(int(f[3][1]) - 1)
    return b, wtm, mask, ep

def preds(b, wtm, mask, ep=None):
    """all 1-ply predecessors (board, wtm', mask', ep'), same rules as castling_retro1.has_pred"""
    Lw = not wtm
    stmK = [s for s, c in b.items() if c == ('K' if wtm else 'k')][0]
    def ok(p2): return not attacked(p2, stmK, Lw)
    caps = ['Q', 'R', 'B', 'N', 'P']
    def capc(c): return c if wtm else c.lower()
    lock = set()
    if Lw:
        if 'K' in mask: lock |= {4, 7}
        if 'Q' in mask: lock |= {4, 0}
    else:
        if 'k' in mask: lock |= {60, 63}
        if 'q' in mask: lock |= {60, 56}
    out = []
    if ep is not None:
        to, frm = (ep + 8, ep - 8) if Lw else (ep - 8, ep + 8)
        if b.get(to) == ('P' if Lw else 'p') and ep not in b and frm not in b:
            p2 = dict(b); del p2[to]; p2[frm] = 'P' if Lw else 'p'
            if ok(p2): out.append((p2, Lw, mask, None))
        return out
    for s, c in list(b.items()):
        if c.isupper() != Lw or s in lock: continue
        t = c.upper()
        if t == 'P':
            fwd = 1 if Lw else -1; r = s // 8
            if r == (1 if Lw else 6): continue
            frm = s - 8*fwd
            if 1 <= frm // 8 <= 6 and frm not in b:
                p2 = dict(b); del p2[s]; p2[frm] = c
                if ok(p2): out.append((p2, Lw, mask, None))
                if r == (3 if Lw else 4):
                    orig = s - 16*fwd
                    if orig not in b and not legal_ep_exists(b, wtm, s - 8*fwd):
                        p2 = dict(b); del p2[s]; p2[orig] = c
                        if ok(p2): out.append((p2, Lw, mask, None))
            for d in (-1, 1):
                f = s % 8 + d
                if not 0 <= f < 8: continue
                frm = (r - fwd)*8 + f
                if not (1 <= r - fwd <= 6) or frm in b: continue
                for C in caps:
                    if C == 'P' and not (1 <= r <= 6): continue
                    p2 = dict(b); del p2[s]; p2[frm] = c; p2[s] = capc(C)
                    if ok(p2): out.append((p2, Lw, mask, None))
                if r == (5 if Lw else 2):
                    capsq = s - 8*fwd; origsq = s + 8*fwd
                    if capsq not in b and origsq not in b:
                        p2 = dict(b); del p2[s]; p2[frm] = c; p2[capsq] = 'p' if Lw else 'P'
                        if ok(p2): out.append((p2, Lw, mask, s))
            continue
        for frm in sources(b, s, t):
            if frm in lock: continue
            p2 = dict(b); del p2[s]; p2[frm] = c
            if ok(p2): out.append((p2, Lw, mask, None))
            for C in caps:
                if C == 'P' and not (1 <= s // 8 <= 6): continue
                p3 = dict(p2); p3[s] = capc(C)
                if ok(p3): out.append((p3, Lw, mask, None))
        if t in 'QRBN' and s // 8 == (7 if Lw else 0):
            pre = 6 if Lw else 1
            q = pre*8 + s % 8
            if q not in b:
                p2 = dict(b); del p2[s]; p2[q] = 'P' if Lw else 'p'
                if ok(p2): out.append((p2, Lw, mask, None))
            for d in (-1, 1):
                f = s % 8 + d
                if not 0 <= f < 8: continue
                q = pre*8 + f
                if q in b: continue
                for C in 'QRBN':
                    p2 = dict(b); p2[q] = 'P' if Lw else 'p'; p2[s] = capc(C)
                    if ok(p2): out.append((p2, Lw, mask, None))
    if not any(x in mask for x in ('KQ' if Lw else 'kq')):
        home = 0 if Lw else 7
        K, R = ('K', 'R') if Lw else ('k', 'r')
        e, fsq, g, h = home*8+4, home*8+5, home*8+6, home*8+7
        c1, d1, a, bb = home*8+2, home*8+3, home*8, home*8+1
        if b.get(g) == K and b.get(fsq) == R and e not in b and h not in b:
            p2 = dict(b); del p2[g]; del p2[fsq]; p2[e] = K; p2[h] = R
            if ok(p2) and not any(attacked(p2, x, wtm) for x in (e, fsq, g)):
                out.append((p2, Lw, mask + ('K' if Lw else 'k'), None))
        if b.get(c1) == K and b.get(d1) == R and e not in b and a not in b and bb not in b:
            p2 = dict(b); del p2[c1]; del p2[d1]; p2[e] = K; p2[a] = R
            if ok(p2) and not any(attacked(p2, x, wtm) for x in (e, d1, c1)):
                out.append((p2, Lw, mask + ('Q' if Lw else 'q'), None))
    return out

def depth2_dead(fen):
    b, wtm, mask, ep = parse(fen)
    ps = preds(b, wtm, mask, ep)
    assert ps, "candidate has no 1-ply predecessor at all: " + fen
    return not any(has_pred(p2, w2, m2, e2) for (p2, w2, m2, e2) in ps), len(ps)

def main():
    cands = [" ".join(l.split()[:4]) for l in open(sys.argv[1]) if l.strip()]
    dead = []
    for fen in cands:
        d, n = depth2_dead(fen)
        if d: dead.append(fen)
    print(f"candidates={len(cands)}  dead at depth 2={len(dead)}")
    for f in dead: print("  DEPTH2", f)
    if len(sys.argv) > 2:
        claimed = [l.strip() for l in open(sys.argv[2]) if l.strip()]
        ok = sum(1 for f in claimed if depth2_dead(f)[0])
        print(f"claimed list: {ok}/{len(claimed)} confirmed dead at depth 2 by my code; "
              f"set equality with mine: {sorted(claimed) == sorted(dead)}")

if __name__ == "__main__":
    main()
