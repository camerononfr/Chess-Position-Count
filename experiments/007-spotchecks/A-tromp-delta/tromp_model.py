"""Independent re-implementation (written for experiment 007-A) of the parts of Tromp's
Chess.Position / Chess.Position.Ranking needed to (a) compute the multiplicity m_full that
toPosition reports (size of urChoices) and (b) compute sort keys so that a batch of FENs is in
the order that cpr.exe's batched `rank` requires at its non-uniform (bindR) levels.

Written from reading external/ChessPositionRanking/src/Chess/Position.hs and
src/Chess/Position/Ranking.hs (HEAD e7882b7). Square numbering: 0=a8 .. 63=h1.
"""


def parse_fen(fen):
    f = fen.split()
    diag = []
    for ch in f[0]:
        if ch == "/":
            continue
        if ch.isdigit():
            diag.extend(["."] * int(ch))
        else:
            diag.append(ch)
    assert len(diag) == 64, fen
    stm = f[1]
    cm = 0
    if f[2] != "-":
        for c in f[2]:
            cm |= 1 << "qkQK".index(c)
    if f[3] == "-":
        ep = 0
    else:
        ep = (8 - int(f[3][1])) * 8 + (ord(f[3][0]) - 97)
    n0 = int(f[4]) if len(f) > 4 else 0
    n1 = int(f[5]) if len(f) > 5 else 1
    return diag, stm, cm, ep, n0, n1


FAKEFAC = [0]
for d in [0, 0o100, 0o010, 0o200, 0o002, 0o110, 0o001, 0o300, 0o020, 0o102]:
    FAKEFAC.append(FAKEFAC[-1] + d)


def fac_prod(xs):
    return sum(FAKEFAC[x] for x in xs)


def from_position_stats(diag, stm, cm, ep):
    """Mirror of the counting part of Tromp's fromPosition."""
    wtm = stm == "w"
    wfr = bin((cm >> 2) & 3).count("1")
    bfr = bin(cm & 3).count("1")
    wfk = 0 if wfr == 0 else 1
    bfk = 0 if bfr == 0 else 1
    fxp = 0 if ep == 0 else 1
    cnt = {s: 0 for s in "PpKQRBNkqrbn"}
    for s, d in zip("PpKQRBNkqrbn", [-fxp, -fxp, -wfk, 0, -wfr, 0, 0, -bfk, 0, -bfr, 0, 0]):
        cnt[s] += d
    for c in diag:
        if c in cnt:
            cnt[c] += 1
    wp, bp = cnt["P"], cnt["p"]
    wq, wr, wb, wn = cnt["Q"], cnt["R"], cnt["B"], cnt["N"]
    bq, br, bb, bn = cnt["q"], cnt["r"], cnt["b"], cnt["n"]
    wproms = sum(max(0, x) for x in [wq - 1, wr - (2 - wfr), wb - 2, wn - 2])
    bproms = sum(max(0, x) for x in [bq - 1, br - (2 - bfr), bb - 2, bn - 2])
    wtot = fxp + wfr + wp + 1 + wq + wr + wb + wn
    btot = fxp + bfr + bp + 1 + bq + br + bb + bn
    caps = 32 - wtot - btot
    maxuwp = 8 - fxp - bp - bproms + caps - wproms
    minopp = fxp + wp - maxuwp
    pep = 0 if ep == 0 else (ep + 8 if wtm else ep - 8)
    return dict(wtm=wtm, wfr=wfr, bfr=bfr, fxp=fxp, wp=wp, bp=bp, minopp=minopp, pep=pep,
                wAS=(wtot, wp, wproms, fac_prod([wq, wr, wb, wn])),
                bAS=(btot, bp, bproms, fac_prod([bq, br, bb, bn])))


def mk_opps(diag):
    out = []
    for f in range(8):
        pawns = [(diag[co], co) for co in range(8 + f, 49 + f, 8) if diag[co].lower() == "p"]
        out.append([(pawns[i][1], pawns[i + 1][1]) for i in range(len(pawns) - 1)
                    if pawns[i][0] == "p" and pawns[i + 1][0] == "P"])
    return out


def mk_opp_lists(mo, files):
    if mo == 0:
        return [[]]
    if not files:
        return []
    f, fs = files[0], files[1:]
    return mk_opp_lists(mo, fs) + [[o] + rest for o in f for rest in mk_opp_lists(mo - 1, fs)]


def ur_choices(diag, st):
    pep = st["pep"]
    wtm = st["wtm"]
    if pep == 0:
        eps = [(0, 0)]
    else:
        fl = pep % 8
        if wtm:
            eps = ([(pep - 1, pep)] if fl > 0 and diag[pep - 1] == "P" else []) + \
                  ([(pep + 1, pep)] if fl < 7 and diag[pep + 1] == "P" else [])
        else:
            eps = ([(pep, pep - 1)] if fl > 0 and diag[pep - 1] == "p" else []) + \
                  ([(pep, pep + 1)] if fl < 7 and diag[pep + 1] == "p" else [])
    ol = mk_opp_lists(max(0, st["minopp"]), mk_opps(diag))
    return [(w, b, o) for (w, b) in eps for o in ol]


def analyse(fen):
    diag, stm, cm, ep, n0, n1 = parse_fen(fen)
    st = from_position_stats(diag, stm, cm, ep)
    ch = ur_choices(diag, st)
    return diag, st, ch


def sort_key(fen, k):
    """Key along cpr's bindR levels for the choice selected by field5=k (assuming field6 = m_full).
    Levels: stm | case | (wAS,bAS) | guard | (epIdx, epOpp(wopp,bopp), oppSep) | uniform rest."""
    diag, st, ch = analyse(fen)
    wep, bep, ol = ch[k]
    if st["fxp"]:
        wf, bf = wep % 8, bep % 8
        i7 = (wf + bf) // 2
        ep_idx = i7 * 2 + (wf - i7)
    else:
        ep_idx = 0
    wopp = sum(1 for (b, w) in ol if w == wep)
    bopp = sum(1 for (b, w) in ol if b == bep)
    sep = sum((w - 8 - b) // 8 for (b, w) in ol)
    case = 6 * st["wfr"] + 2 * st["bfr"] + st["fxp"]
    return (0 if st["wtm"] else 1, case, st["wAS"], st["bAS"], ep_idx, wopp, bopp, sep)


def predicted_cpr_representable(fen, k):
    """My own reading of Ranking.hs: cpr's opposeRanking with fixp=1 can only encode pairs on the
    wEP file that end at wEP and pairs on the bEP file that start at bEP (epRCase); any other pair
    on those two files makes unplaceOpp run out of files. Used only to compare with native runs."""
    diag, st, ch = analyse(fen)
    wep, bep, ol = ch[k]
    if not st["fxp"]:
        return True
    for (b, w) in ol:
        if b % 8 == wep % 8 and w != wep:
            return False
        if b % 8 == bep % 8 and b != bep:
            return False
    return True
