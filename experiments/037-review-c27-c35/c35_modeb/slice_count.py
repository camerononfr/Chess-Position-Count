"""Independent exact recount of one C35 Mode B slice: U_fail, S1_fail, S2_fail, B2_fail for a given
Black-king square s_k and missing-men pair (wM, bM) on case 000 (no castling, no e.p.).

Cross-model review, 2026-12-07. Written from the definitions in 033 soundness_proof.md §1.3, §3.1-3.3,
§4.1-4.3 and 036 soundness_proof_5b.md §3, not from 036's or V-P's code. Pawn structures come from
pawn_dp.exe (board-side enumeration); armies and piece placement are done here with a generic
zone-by-zone placement DP (different decomposition from 033's closed form Phi).

usage: python -I slice_count.py wM bM sq [U|S1|ALL]
"""
import sys, os, subprocess, time
from functools import lru_cache
from math import comb, factorial

HERE = os.path.dirname(os.path.abspath(__file__))
PAWN_DP = r"D:\tools\tmp\r037_pawn_dp.exe"

def light(f, r):  # r = 1..8
    return (f + r) % 2 == 0

def sqname(s):
    return "abcdefgh"[s % 8] + str(s // 8 + 1)

def parse_sq(t):
    return "abcdefgh".index(t[0]) + 8 * (int(t[1]) - 1)

def zone_of(f, r, fk, rk, ck):
    df, dr = abs(f - fk), abs(r - rk)
    if df + dr == 1: return 1
    if df == 1 and dr == 1: return 2
    if (df, dr) in ((1, 2), (2, 1)): return 3
    return 4 if light(f, r) == ck else 5

def base_zones(sk, masked):
    fk, rk = sk % 8, sk // 8 + 1
    ck = light(fk, rk)
    z = [0] * 5
    for s in range(64):
        if s == sk or s in masked: continue
        z[zone_of(s % 8, s // 8 + 1, fk, rk, ck) - 1] += 1
    return z

_table_cache = {}
def pawn_table(wM, bM, sk, masked):
    key = (wM, bM, sk, tuple(sorted(masked)))
    if key in _table_cache: return _table_cache[key]
    dfa = os.path.join(HERE, f"dfa_{wM}_{bM}.txt")
    m = ",".join(map(str, sorted(masked))) if masked else "-"
    lo, hi = opp_range(wM, bM)
    out = subprocess.run([PAWN_DP, dfa, str(sk), m, str(lo), str(hi)], capture_output=True, text=True, check=True).stdout
    tab = {}
    for line in out.split("\n"):
        if not line.strip(): continue
        v = line.split()
        W, B, o, p1, p2, p3, p4, p5 = map(int, v[:8])
        tab.setdefault((W, B, o), []).append(((p1, p2, p3, p4, p5), int(v[8])))
    _table_cache[key] = tab
    return tab

def armies(nmen_nonking_nonpawn_total, side_pawns):
    """all (q, r, lb, db, n) with sum = total"""
    T = nmen_nonking_nonpawn_total
    res = []
    for q in range(T + 1):
        for r in range(T + 1 - q):
            for lb in range(T + 1 - q - r):
                for db in range(T + 1 - q - r - lb):
                    n = T - q - r - lb - db
                    res.append((q, r, lb, db, n))
    return res

def promo_lb(q, r, lb, db, n):
    return max(q - 1, 0) + max(r - 2, 0) + max(lb - 1, 0) + max(db - 1, 0) + max(n - 2, 0)

@lru_cache(maxsize=None)
def side_armies(missing, pawns):
    """one side's (q, r, lb, db, n, promotion lower bound) with 1 king + pawns + pieces = 16 - missing,
    condition (F): pawns + promotions <= 8"""
    P = 15 - missing - pawns
    if P < 0: return ()
    res = []
    for (q, r, lb, db, n) in armies(P, pawns):
        w = promo_lb(q, r, lb, db, n)
        if pawns + w <= 8:
            res.append((q, r, lb, db, n, w))
    return tuple(res)

@lru_cache(maxsize=None)
def opp_range(wM, bM):
    c = wM + bM
    vals = []
    for wp in range(9):
        for bp in range(9):
            for a in side_armies(wM, wp):
                for b in side_armies(bM, bp):
                    Wp, Bp = a[5], b[5]
                    mu = (8 - bp - Bp) + c - Wp
                    mb = (8 - wp - Wp) + c - Bp
                    if mu < 0 or mb < 0: continue
                    vals.append(max(0, wp - mu))
    return (min(vals), max(vals))

# restricted piece types and their allowed zones (1..5)
#   White B on king colour: only Z4 (Z2 would check); Black B on king colour: Z2, Z4
#   White/Black B on other colour: Z1, Z3, Z5
#   White K, Q: not Z1/Z2 ; White R: not Z1 ; White N: not Z3
ALLOWED = [(4,), (2, 4), (1, 3, 5), (1, 3, 5), (3, 4, 5), (3, 4, 5), (2, 3, 4, 5), (1, 2, 4, 5)]

def compositions(n, caps):
    """all tuples a with sum n, 0<=a_i<=caps_i"""
    if not caps:
        if n == 0: yield ()
        return
    for a in range(min(n, caps[0]) + 1):
        for rest in compositions(n - a, caps[1:]):
            yield (a,) + rest

@lru_cache(maxsize=200000)
def place(z, counts, black_free):
    """z: 5 zone sizes; counts: 8 restricted-type counts in ALLOWED order;
    black_free: (q, r, n) black non-bishop pieces, allowed anywhere."""
    return _rec(0, tuple(z), counts, black_free)

@lru_cache(maxsize=400000)   # bounded: unbounded caches reached 7 GB on c>=3 slices
def _rec(i, caps, counts, black_free):
    if True:
        if i == len(ALLOWED):
            R = sum(caps)
            m = sum(black_free)
            if m > R: return 0
            v = factorial(R) // factorial(R - m)
            for x in black_free: v //= factorial(x)
            return v
        n = counts[i]
        zs = ALLOWED[i]
        tot = 0
        for a in compositions(n, [caps[j - 1] for j in zs]):
            w = 1
            nc = list(caps)
            for j, aj in zip(zs, a):
                w *= comb(caps[j - 1], aj)
                nc[j - 1] -= aj
            if w:
                tot += w * _rec(i + 1, tuple(nc), counts, black_free)
        return tot

def count(wM, bM, sk, masked, dec):
    """dec = list of checker types fixed by the event(s): 'Q','R','Bc'."""
    fk, rk = sk % 8, sk // 8 + 1
    ck = light(fk, rk)
    z0 = base_zones(sk, masked)
    tab = pawn_table(wM, bM, sk, masked)
    c = wM + bM
    total = 0
    for wp in range(9):
        for bp in range(9):
            for (q, r, lb, db, n, Wp) in side_armies(wM, wp):
                bWc, bWo = (lb, db) if ck else (db, lb)
                uq, ur, ubc = q, r, bWc
                ok = True
                for t in dec:
                    if t == 'Q': uq -= 1
                    elif t == 'R': ur -= 1
                    else: ubc -= 1
                if uq < 0 or ur < 0 or ubc < 0: continue
                for (Q, R, LB, DB, N, Bp) in side_armies(bM, bp):
                    maxuwp = (8 - bp - Bp) + c - Wp
                    maxubp = (8 - wp - Wp) + c - Bp
                    if maxuwp < 0 or maxubp < 0: continue
                    minopp = max(0, wp - maxuwp)
                    rows = tab.get((wp, bp, minopp))
                    if not rows: continue
                    bBc, bBo = (LB, DB) if ck else (DB, LB)
                    counts = (ubc, bBc, bWo, bBo, 1, uq, ur, n)
                    bf = (Q, R, N)
                    for (p, cnt) in rows:
                        z = tuple(z0[i] - p[i] for i in range(5))
                        assert min(z) >= 0
                        total += cnt * place(z, counts, bf)
    return total

# ---- faster equivalent of count(): Black's Q/R/N are unrestricted, so once all restricted men are placed they
# contribute C(R, m) * m!/(Q! R! N!) with R = (free squares) - (restricted men), independent of where the restricted
# men went. Group Black armies by (B', LB, DB, m) with weight sum of m!/(Q!R!N!). Same total as count().
@lru_cache(maxsize=400000)
def restricted(z, counts):
    return _rec(0, z, counts, (0, 0, 0))

@lru_cache(maxsize=None)
def black_groups(bM, bp):
    g = {}
    for (Q, R, LB, DB, N, Bp) in side_armies(bM, bp):
        m = Q + R + N
        key = (Bp, LB, DB, m)
        g[key] = g.get(key, 0) + factorial(m) // (factorial(Q) * factorial(R) * factorial(N))
    return tuple(sorted(g.items()))

def count_fast(wM, bM, sk, masked, dec):
    fk, rk = sk % 8, sk // 8 + 1
    ck = light(fk, rk)
    z0 = base_zones(sk, masked)
    tab = pawn_table(wM, bM, sk, masked)
    c = wM + bM
    total = 0
    for wp in range(9):
        for bp in range(9):
            for (q, r, lb, db, n, Wp) in side_armies(wM, wp):
                bWc, bWo = (lb, db) if ck else (db, lb)
                uq, ur, ubc = q, r, bWc
                for t in dec:
                    if t == 'Q': uq -= 1
                    elif t == 'R': ur -= 1
                    else: ubc -= 1
                if uq < 0 or ur < 0 or ubc < 0: continue
                for ((Bp, LB, DB, m), wgt) in black_groups(bM, bp):
                    maxuwp = (8 - bp - Bp) + c - Wp
                    maxubp = (8 - wp - Wp) + c - Bp
                    if maxuwp < 0 or maxubp < 0: continue
                    minopp = max(0, wp - maxuwp)
                    rows = tab.get((wp, bp, minopp))
                    if not rows: continue
                    bBc, bBo = (LB, DB) if ck else (DB, LB)
                    counts = (ubc, bBc, bWo, bBo, 1, uq, ur, n)
                    nres = sum(counts)
                    for (p, cnt) in rows:
                        z = tuple(z0[i] - p[i] for i in range(5))
                        Rfree = sum(z) - nres
                        if Rfree < m: continue
                        total += cnt * restricted(z, counts) * comb(Rfree, m) * wgt
    return total

if os.environ.get("R037_SLOW") != "1":
    count = count_fast

RAYS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

def ray_squares(sk, v):
    fk, rk = sk % 8, sk // 8 + 1
    out = []
    d = 1
    while True:
        f, r = fk + d * v[0], rk + d * v[1]
        if not (0 <= f < 8 and 1 <= r <= 8): break
        out.append(f + 8 * (r - 1))
        d += 1
    return out

def events_for_ray(sk, ri):
    v = RAYS[ri]
    sqs = ray_squares(sk, v)
    types = ['Q', 'R'] if ri < 4 else ['Q', 'Bc']
    ev = []
    for d in range(2, len(sqs) + 1):
        for t in types:
            ev.append((frozenset(sqs[:d]), t))
    return ev

def main():
    wM, bM = int(sys.argv[1]), int(sys.argv[2])
    sk = parse_sq(sys.argv[3])
    what = sys.argv[4] if len(sys.argv) > 4 else "ALL"
    t0 = time.time()
    U = count(wM, bM, sk, frozenset(), [])
    print(f"sk={sqname(sk)} (wM,bM)=({wM},{bM}) U_fail={U}  [{time.time()-t0:.1f}s]", flush=True)
    if what == "U": return
    S1 = 0
    for ri in range(8):
        for (m, t) in events_for_ray(sk, ri):
            S1 += count(wM, bM, sk, m, [t])
    print(f"sk={sqname(sk)} (wM,bM)=({wM},{bM}) S1_fail={S1}  [{time.time()-t0:.1f}s]", flush=True)
    if what == "S1": return
    S2 = 0
    for ri in range(8):
        for si in range(ri + 1, 8):
            for (m1, t1) in events_for_ray(sk, ri):
                for (m2, t2) in events_for_ray(sk, si):
                    S2 += count(wM, bM, sk, m1 | m2, [t1, t2])
    print(f"sk={sqname(sk)} (wM,bM)=({wM},{bM}) S2_fail={S2}  [{time.time()-t0:.1f}s]", flush=True)
    print(f"sk={sqname(sk)} (wM,bM)=({wM},{bM}) B2_fail={U - S1 + S2}", flush=True)

if __name__ == "__main__":
    main()
