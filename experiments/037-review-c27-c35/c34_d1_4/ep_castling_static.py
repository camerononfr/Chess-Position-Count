"""Independent static recounts for the C34 e.p. and castling slices (cross-model review, 2026-12-07).

E.p. (KPvKP only): count 4-man positions with a D1 e.p. square (White to move, ep on rank 6, black pawn
just pushed bf7-bf5; mirror for Black to move), and how many have an illegal pre-push position
(White king attacked by the black pawn back on bf7).

Castling: count all 4-man positions with a non-empty castling mask (fixed K/R squares), basic static
legality (kings apart, side not to move not attacked, pawns on ranks 2-7), and the 'STM theorem' subset
(every man of the side that just moved is castling-locked, so it had no possible last move).

usage: python -I ep_castling_static.py
"""
import itertools

KD = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
ND = [(1,2),(2,1),(-1,2),(-2,1),(1,-2),(2,-1),(-1,-2),(-2,-1)]

def on(f, r): return 0 <= f < 8 and 0 <= r < 8

def attacked(b, sq, by_white):
    f, r = sq % 8, sq // 8
    if by_white:
        for d in (-1, 1):
            if on(f+d, r-1) and b.get((r-1)*8+f+d) == 'P': return True
    else:
        for d in (-1, 1):
            if on(f+d, r+1) and b.get((r+1)*8+f+d) == 'p': return True
    K, N, Q, R, B = ('K','N','Q','R','B') if by_white else ('k','n','q','r','b')
    for df, dr in KD:
        if on(f+df, r+dr) and b.get((r+dr)*8+f+df) == K: return True
    for df, dr in ND:
        if on(f+df, r+dr) and b.get((r+dr)*8+f+df) == N: return True
    for k, (df, dr) in enumerate(KD):
        orth = k < 4
        ff, rr = f, r
        while True:
            ff += df; rr += dr
            if not on(ff, rr): break
            c = b.get(rr*8+ff)
            if c is None: continue
            if c == Q or (orth and c == R) or ((not orth) and c == B): return True
            break
    return False

def adjacent(a, c):
    return max(abs(a%8 - c%8), abs(a//8 - c//8)) <= 1

def ep_counts():
    total = 0; prepush_bad = 0
    # White to move: white pawn (wf, rank5 idx4), black pawn (bf, idx4), ep (bf, idx5), (bf, idx6) empty
    for wf in range(8):
        for bf in (wf-1, wf+1):
            if not 0 <= bf < 8: continue
            wp, bp, e6, e7 = 4*8+wf, 4*8+bf, 5*8+bf, 6*8+bf
            used = {wp, bp, e6, e7}
            for wk in range(64):
                if wk in used: continue
                for bk in range(64):
                    if bk in used or bk == wk or adjacent(wk, bk): continue
                    b = {wp: 'P', bp: 'p', wk: 'K', bk: 'k'}
                    if attacked(b, bk, True): continue   # black (not to move) in check
                    # e.p. capture wf5xbf6 must be legal: after it, white king not attacked
                    a = dict(b); del a[wp]; del a[bp]; a[e6] = 'P'
                    if attacked(a, wk, False): continue
                    total += 1
                    pre = {wp: 'P', e7: 'p', wk: 'K', bk: 'k'}
                    if attacked(pre, wk, False): prepush_bad += 1   # BTM pre-push: white king attacked
    return 2*total, 2*prepush_bad   # x2: Black-to-move mirror (colour flip)

PIECES = ['Q','R','B','N','P']

def castling_counts():
    # families: white K + 2 others vs black K, or K + 1 vs K + 1, and colour mirrors; masks over K,Q,k,q
    rows = {}
    stat = 0; stm_thm = 0
    by_mask = {}
    def place_count(fixed, free_w, free_b, mask):
        nonlocal stat, stm_thm
        # fixed: dict sq->piece; free_w/free_b: lists of piece letters to place (no kings among them)
        occ = set(fixed)
        need = [(p, True) for p in free_w] + [(p, False) for p in free_b]
        cnt = 0; thm = 0; thm_gen = 0
        squares = [s for s in range(64) if s not in occ]
        seen = set()
        for combo in itertools.permutations(squares, len(need)):
            b = dict(fixed)
            ok = True
            for (p, w), s in zip(need, combo):
                if p in 'Pp' and not (1 <= s//8 <= 6): ok = False; break
                b[s] = p if w else p.lower()
            if not ok: continue
            key = tuple(sorted(b.items()))
            if key in seen: continue
            seen.add(key)
            wk = [s for s, c in b.items() if c == 'K'][0]; bk = [s for s, c in b.items() if c == 'k'][0]
            if adjacent(wk, bk): continue
            for wtm in (True, False):
                ntm = bk if wtm else wk
                if attacked(b, ntm, wtm): continue
                cnt += 1
                # last mover = not wtm; locked men of last mover
                lastw = not wtm
                lock = set()
                if lastw:
                    if 'K' in mask: lock |= {4, 7}
                    if 'Q' in mask: lock |= {4, 0}
                else:
                    if 'k' in mask: lock |= {60, 63}
                    if 'q' in mask: lock |= {60, 56}
                men = [s for s, c in b.items() if (c.isupper() == lastw)]
                if all(s in lock for s in men): thm += 1
                # general form (031 README line 259): pawns on their home rank are also unmoved by necessity
                if all((s in lock) or (b[s] == 'P' and s // 8 == 1) or (b[s] == 'p' and s // 8 == 6) for s in men):
                    thm_gen += 1
        return cnt, thm, thm_gen
    masks = []
    for wm in ['', 'K', 'Q', 'KQ']:
        for bm in ['', 'k', 'q', 'kq']:
            if wm or bm: masks.append(wm + bm)
    for mask in masks:
        fixed = {}
        wneed = []; bneed = []
        if any(c in mask for c in 'KQ'): fixed[4] = 'K'
        else: wneed.append('K')
        if 'K' in mask: fixed[7] = 'R'
        if 'Q' in mask: fixed[0] = 'R'
        if any(c in mask for c in 'kq'): fixed[60] = 'k'
        else: bneed.append('K')
        if 'k' in mask: fixed[63] = 'r'
        if 'q' in mask: fixed[56] = 'r'
        nw = sum(1 for c in fixed.values() if c.isupper()); nb = len(fixed) - nw
        nfixed_men = len(fixed) + len(wneed) + len(bneed)  # kings counted
        extra = 4 - nfixed_men
        if extra < 0: continue
        # distribute 'extra' additional non-king men; total 4 men, each side >= 1 king
        tot_c = 0; tot_t = 0; tot_g = 0
        # enumerate multisets of extra pieces for white/black
        for ew in range(extra + 1):
            eb = extra - ew
            for wset in itertools.combinations_with_replacement(PIECES, ew):
                for bset in itertools.combinations_with_replacement(PIECES, eb):
                    c, t, g = place_count(fixed, wneed + list(wset), [p if p != 'K' else 'K' for p in bneed] + list(bset), mask)
                    tot_c += c; tot_t += t; tot_g += g
        by_mask[mask] = (tot_c, tot_t, tot_g)
        stat += 0
    return by_mask

if __name__ == "__main__":
    ep_total, ep_bad = ep_counts()
    print(f"EP (KPvKP, both colours): static D1 e.p. positions = {ep_total}; pre-push illegal = {ep_bad}; rest = {ep_total-ep_bad}")
    bm = castling_counts()
    T = sum(v[0] for v in bm.values()); S = sum(v[1] for v in bm.values()); G = sum(v[2] for v in bm.values())
    for k, v in sorted(bm.items()):
        print(f"  castling mask {k:5s}: static={v[0]:7d}  locked-only STM={v[1]:6d}  general STM (incl. home-rank pawns)={v[2]:6d}")
    print(f"Castling (all non-empty masks, 4 men): static = {T}; locked-only STM = {S}; general STM = {G}; rest = {T-G}")
