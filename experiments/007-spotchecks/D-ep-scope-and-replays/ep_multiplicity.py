"""m_full vs m_cpr for en-passant positions, following Ranking.hs.

m_full(P) = size (urChoices P)  (Ranking.hs:87-95: all (wep,bep) in eps x mkOppLists minOpp (mkOpps diag))
m_cpr(P)  = number of those choices that cpr can represent: on the capturing pawn's file only pairs
            whose white (WTM) / black (BTM) member is that capturing pawn, on the pushed pawn's file only
            pairs whose member is the pushed pawn (Ranking.hs:363-367, 369-374, 384-388).
Both reduce to elementary symmetric polynomials of per-file pair counts, but we enumerate
mkOppLists literally (same order as Haskell) so that the choice index n0 can be predicted.

Parts:
  1. spot FENs (10-ply game, #928, sortedRnd1mFENs:495150) -> m_full, m_cpr, per-choice "omitted" flags.
  2. structured random search over the WTM EP urposition space (not legality!) recording, per minOpp,
     whether m_cpr < m_full and m_cpr == 0 < m_full occur. Seeded.
  3. write a few FENs whose every choice is predicted to be non-representable (for an optional
     crash test with cpr.exe rank).

Usage: python -I ep_multiplicity.py
"""
import random
from collections import defaultdict
from math import comb

# Tromp coordinates: square = row*8+file, row 0 = rank 8.


def parse_fen(fen):
    f = fen.split()
    rows = f[0].split("/")
    diag = []
    for r in rows:
        for c in r:
            diag.extend(["."] * int(c) if c.isdigit() else [c])
    assert len(diag) == 64
    stm = f[1]
    cast = f[2]
    ep = 0 if f[3] == "-" else (8 - int(f[3][1])) * 8 + "abcdefgh".index(f[3][0])
    return diag, stm, cast, ep


def mkOpps(diag):  # Chess/Position.hs:117-120
    res = []
    for fl in range(8):
        pawns = [(sq, diag[sq]) for sq in range(8 + fl, 49 + fl, 8) if diag[sq].lower() == "p"]
        res.append([(pawns[i][0], pawns[i + 1][0]) for i in range(len(pawns) - 1)
                    if pawns[i][1] == "p" and pawns[i + 1][1] == "P"])
    return res


def mkOppLists(mo, files):  # Ranking.hs:81-84 (literal order)
    if mo == 0:
        return [[]]
    if not files:
        return []
    f, fs = files[0], files[1:]
    return mkOppLists(mo, fs) + [[opp] + rest for opp in f for rest in mkOppLists(mo - 1, fs)]


def minopp_from(diag, stm, cast, ep):  # Ranking.hs:99-116
    fxp = 0 if ep == 0 else 1
    wfr = ("K" in cast) + ("Q" in cast)
    bfr = ("k" in cast) + ("q" in cast)
    wfk = 1 if wfr else 0
    bfk = 1 if bfr else 0
    cnt = defaultdict(int)
    for c in diag:
        cnt[c] += 1
    wp = cnt["P"] - fxp
    bp = cnt["p"] - fxp
    wq, wr, wb, wn = cnt["Q"], cnt["R"] - wfr, cnt["B"], cnt["N"]
    bq, br, bb, bn = cnt["q"], cnt["r"] - bfr, cnt["b"], cnt["n"]
    wproms = sum(max(0, x) for x in [wq - 1, wr - (2 - wfr), wb - 2, wn - 2])
    bproms = sum(max(0, x) for x in [bq - 1, br - (2 - bfr), bb - 2, bn - 2])
    wtot = fxp + wfr + wp + 1 + wq + wr + wb + wn
    btot = fxp + bfr + bp + 1 + bq + br + bb + bn
    caps = 32 - wtot - btot
    maxuwp = 8 - fxp - bp - bproms + caps - wproms
    maxubp = 8 - fxp - wp - wproms + caps - bproms
    return fxp + wp - maxuwp, (maxuwp, maxubp)


def eps_of(diag, wtm, ep):  # Ranking.hs:88-94 with pep from fromPosition line 117
    pep = ep + 8 if wtm else ep - 8
    f = pep % 8
    if wtm:
        return ([(pep - 1, pep)] if f > 0 and diag[pep - 1] == "P" else []) + \
               ([(pep + 1, pep)] if f < 7 and diag[pep + 1] == "P" else [])
    return ([(pep, pep - 1)] if f > 0 and diag[pep - 1] == "p" else []) + \
           ([(pep, pep + 1)] if f < 7 and diag[pep + 1] == "p" else [])


def representable(oL, wep, bep):
    """True iff cpr's rnk would not hit unplaceOpp's missing pattern: every pair on wep's file has w==wep,
    every pair on bep's file has b==bep (Ranking.hs:386-390)."""
    for (b, w) in oL:
        if b % 8 == wep % 8 and w != wep:
            return False
        if b % 8 == bep % 8 and b != bep:
            return False
    return True


def choices(diag, wtm, ep, mo):
    files = mkOpps(diag)
    out = []
    for (wep, bep) in eps_of(diag, wtm, ep):
        for oL in mkOppLists(max(0, mo), files):
            out.append((wep, bep, oL, representable(oL, wep, bep)))
    return out


def sqn(s):
    return "abcdefgh"[s % 8] + str(8 - s // 8)


def describe(fen):
    diag, stm, cast, ep = parse_fen(fen)
    mo, guard = minopp_from(diag, stm, cast, ep)
    ch = choices(diag, stm == "w", ep, mo)
    m_full = len(ch)
    m_cpr = sum(1 for c in ch if c[3])
    lines = [f"FEN {fen}", f"  minOpp={mo} (maxuwp,maxubp)={guard} m_full={m_full} m_cpr={m_cpr}"]
    for i, (wep, bep, oL, ok) in enumerate(ch):
        lines.append(f"  n0={i}: wep={sqn(wep)} bep={sqn(bep)} oL={[(sqn(b), sqn(w)) for b, w in oL]} representable={ok}")
    return m_full, m_cpr, "\n".join(lines)


# ------------------------------------------------------------------ random search (WTM, wep=e5, bep=d5)
TEMPLATES = [  # non-EP file contents, rank -> piece
    {}, {7: "p", 2: "P"}, {6: "p", 3: "P"}, {5: "p", 4: "P"}, {3: "P"}, {6: "p"}, {6: "P", 3: "p"},
    {5: "P"}, {7: "p", 5: "P", 4: "p", 2: "P"}, {7: "p", 6: "P", 3: "p", 2: "P"}, {4: "p", 3: "P"},
]


def random_diag(rng):
    diag = ["."] * 64
    def put(file, rank, c):
        diag[(8 - rank) * 8 + file] = c
    put(4, 5, "P")  # wep e5
    put(3, 5, "p")  # bep d5 ; d6,d7 stay empty
    for fl in [0, 1, 2, 5, 6, 7]:
        for r, c in rng.choice(TEMPLATES).items():
            put(fl, r, c)
    for r in [7, 6, 4, 3, 2]:  # capturing file e
        put(4, r, rng.choices([".", "P", "p"], [2, 1, 1])[0])
    for r in [4, 3, 2]:  # pushed file d
        put(3, r, rng.choices([".", "P", "p"], [2, 1, 1])[0])
    return diag


def search(n, seed):
    rng = random.Random(seed)
    stats = defaultdict(lambda: [0, 0, 0, 0])  # mo -> [in space, m_cpr<m_full, m_cpr==0<m_full, 0<m_cpr<m_full]
    examples = {}
    for _ in range(n):
        diag = random_diag(rng)
        wpt = diag.count("P")
        bpt = diag.count("p")
        if wpt > 8 or bpt > 8:
            continue
        wp, bp = wpt - 1, bpt - 1
        files = mkOpps(diag)
        eps = eps_of(diag, True, (8 - 6) * 8 + 3)
        cache = {}
        for nW in range(8):
            for nB in range(8):
                caps = 32 - (2 + wp + nW) - (2 + bp + nB)
                maxuwp = 7 - bp + caps
                maxubp = 7 - wp + caps
                if min(maxuwp, maxubp) < 0:
                    continue
                mo = 1 + wp - maxuwp
                if mo not in cache:
                    full = cpr = 0
                    for (wep, bep) in eps:
                        for oL in mkOppLists(max(0, mo), files):
                            full += 1
                            cpr += representable(oL, wep, bep)
                    cache[mo] = (full, cpr)
                full, cpr = cache[mo]
                if full == 0:
                    continue
                st = stats[mo]
                st[0] += 1
                if cpr < full:
                    st[1] += 1
                    kind = "zero" if cpr == 0 else "partial"
                    st[2 if cpr == 0 else 3] += 1
                    if (mo, kind) not in examples:
                        examples[(mo, kind)] = (diag[:], nW, nB, full, cpr)
    return stats, examples


def to_fen(diag, nW, nB, ep="d6"):
    d = diag[:]
    wpcs = ["K"] + ["Q", "R", "R", "B", "B", "N", "N"][:nW]
    bpcs = ["k"] + ["q", "r", "r", "b", "b", "n", "n"][:nB]
    back = [s for s in range(56, 64)] + [s for s in range(0, 8)]
    for s, c in zip(back, wpcs + bpcs):
        d[s] = c
    rows = []
    for r in range(8):
        row, e = "", 0
        for c in d[r * 8:(r + 1) * 8]:
            if c == ".":
                e += 1
            else:
                row += (str(e) if e else "") + c
                e = 0
        rows.append(row + (str(e) if e else ""))
    return "/".join(rows) + f" w - {ep} 0 1"


if __name__ == "__main__":
    print("== Part 1: spot FENs")
    for fen in ["r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6 0 1",
                "rnb1kbnr/pp2pppp/8/2Pp4/q2p4/8/PP1PPPPP/RNB1KB1R w KQkq d6 0 1",
                "2N1B1r1/p3Np2/1Nq1pQQK/p2pP1p1/2brpb2/3P4/2knPP2/b2n4 w - d6 0 1"]:
        print(describe(fen)[2])
    print("== Part 2: random search, WTM, wep=e5 bep=d5, seed=20261203, n=200000")
    stats, ex = search(200000, 20261203)
    print("minOpp | (urposition configs with m_full>0) | m_cpr<m_full | m_cpr==0<m_full | 0<m_cpr<m_full")
    for mo in sorted(stats):
        print(mo, *stats[mo], sep="\t")
    print("== Part 3: one example FEN per (minOpp, kind), with per-choice detail")
    for key in sorted(ex):
        diag, nW, nB, full, cpr = ex[key]
        fen = to_fen(diag, nW, nB)
        mf, mc, txt = describe(fen)
        assert (mf, mc) == (full, cpr), (key, mf, mc, full, cpr)
        print(f"-- minOpp={key[0]} kind={key[1]}")
        print(txt if mf <= 12 else txt.split("\n")[0] + "\n" + txt.split("\n")[1] + "\n  (choices omitted: m_full>12)")
