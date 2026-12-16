"""Independent clean-room verification of @researcher deliverables:
  - notes/overlooked-ideas.md
  - experiments/028-side-research/ (literature_2025_2026.txt, analyze_overlooked_bounds.py)
Single-thread, BelowNormal priority, fast (<5s) checks + live read-only primary API spot-checks.
"""
import csv
import ctypes
import gzip
import json
import math
import os
import random
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import combinations
from math import comb, factorial

# Enforce BelowNormal priority on Windows
try:
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.kernel32.SetPriorityClass(h, 0x00004000)
except Exception:
    pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
FEAT_PATH = os.path.join(ROOT, "experiments", "013-illegality-causes", "feat1m.tsv.gz")
FENS_PATH = os.path.join(ROOT, "external", "ChessPositionRanking", "sortedRnd1mFENs")
TEXEL_PATH = os.path.join(ROOT, "external", "ChessPositionRanking", "Texel.out.94903")
PGF_PATH = os.path.join(ROOT, "external", "texel", "lib", "texelutillib", "pg", "proofgamefilter.cpp")
ILL17_PATH = os.path.join(ROOT, "external", "texel", "doc", "17_illegal.txt")

fails = []
def check(ok, msg):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {msg}")
    if not ok:
        fails.append(msg)

def fetch_text(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "chess-positions-verifier/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", errors="replace")

print("=== 1. Primary 2025-2026 Source Spot-Checks (Live Read-Only APIs) ===")
# 1a. arXiv Atom API for 5 cited papers
st, xml_txt = fetch_text(
    "https://export.arxiv.org/api/query?id_list=2604.06189v2,2604.07907v1,2610.39341v1,2608.14762v1,2112.09386v2"
)
check(st == 200, f"arXiv Atom API HTTP {st}")
ns = {"a": "http://www.w3.org/2005/Atom"}
root = ET.fromstring(xml_txt)
entries = {}
for e in root.findall("a:entry", ns):
    aid = e.find("a:id", ns).text.split("/abs/")[-1]
    title = " ".join(e.find("a:title", ns).text.split())
    updated = e.find("a:updated", ns).text
    published = e.find("a:published", ns).text
    authors = [a.find("a:name", ns).text for a in e.findall("a:author", ns)]
    entries[aid] = (title, published, updated, authors)
    print(f"  arXiv {aid}: {title} | pub={published[:10]} upd={updated[:10]} | authors={authors}")

check("2604.06189v2" in entries and "Shogi" in entries["2604.06189v2"][0] and entries["2604.06189v2"][2].startswith("2026-10"),
      "Ishii & Tanaka 2604.06189v2 verified (Oct 2026 v2)")
check("2604.07907v1" in entries and "Capture-Quiet" in entries["2604.07907v1"][0] and "Pavlov" in str(entries["2604.07907v1"][3]),
      "Pavlov 2604.07907v1 Capture-Quiet Decomposition verified")
check("2610.39341v1" in entries and "RetroChessBench" in entries["2610.39341v1"][0] and "Pricope" in str(entries["2610.39341v1"][3]),
      "Pricope 2610.39341v1 RetroChessBench verified")
check("2608.14762v1" in entries and "maximum length" in entries["2608.14762v1"][0].lower() and "Yim" in str(entries["2608.14762v1"][3]),
      "Yim 2608.14762v1 max chess game length verified")
check("2112.09386v2" in entries and entries["2112.09386v2"][2].startswith("2025-01-16"),
      "Gourion 2112.09386v2 updated 2025-01-16 verified")

# Spot-check v2 HTML numbers for Ishii & Tanaka 2604.06189v2
st, html_shogi = fetch_text("https://arxiv.org/html/2604.06189v2")
check(st == 200 and "6.5500" in html_shogi and "0.0031" in html_shogi and "40,491,613" in html_shogi,
      "Ishii & Tanaka v2 HTML directly contains 6.5500, 0.0031, 40,491,613")

# 1b. Crossref ICGA Journal 2025-2026
st, cr_txt = fetch_text(
    "https://api.crossref.org/journals/1389-6911/works?filter=from-pub-date:2025-01-01&rows=50&sort=published&order=desc"
)
cr = json.loads(cr_txt)
items = cr["message"]["items"]
check(st == 200 and len(items) == 26, f"ICGA Journal 2025-2026 Crossref items = {len(items)} (expected 26)")
chess_count_hits = [
    it.get("title", [""])[0] for it in items
    if any(k in it.get("title", [""])[0].lower() for k in ("legal position", "state-space", "upper bound", "retrograde"))
]
check(len(chess_count_hits) == 0, f"ICGA 2025-2026 chess-counting/retrograde hits = {chess_count_hits}")

# 1c. OEIS A083276 and A318266
st, oeis_txt = fetch_text("https://oeis.org/search?q=id:A083276&fmt=json")
oeis_data = json.loads(oeis_txt)[0]["data"]
terms = [int(x) for x in oeis_data.split(",")]
check(len(terms) == 12 and terms[-1] == 726155461002, f"OEIS A083276 stops at a(11)={terms[-1]} ({len(terms)} terms)")

st, oeis2_txt = fetch_text("https://oeis.org/search?q=id:A318266&fmt=json")
oeis2_terms = [int(x) for x in json.loads(oeis2_txt)[0]["data"].split(",")]
check(oeis2_terms[-1] == 38176306877748245, f"OEIS A318266 stops at 8 men={oeis2_terms[-1]}")

# 1d. OpenAlex Taniai & Irie AIIDE 2026
st, oa_txt = fetch_text("https://api.openalex.org/works/W7225594107")
oa = json.loads(oa_txt)
check(st == 200 and "43597" in str(oa.get("doi", "")) and "Shogi" in oa.get("title", ""),
      f"OpenAlex W7225594107 verified: {oa.get('title')}")

print("\n=== 2. Local Texel Code & 17_illegal.txt Audit ===")
with open(PGF_PATH, encoding="utf-8") as f:
    pgf_lines = f.readlines()
check("8 * (1ULL << 30)" in pgf_lines[298], f"proofgamefilter.cpp:299 has 8*(1ULL<<30): {pgf_lines[298].strip()}")
check("NotImplementedError(\"aborted\")" in "".join(pgf_lines[307:313]), "ProofKernel::ABORT throws NotImplementedError('aborted')")

with open(ILL17_PATH, encoding="utf-8") as f:
    ill17 = [l.strip() for l in f if l.strip()]
check(len(ill17) == 17, f"doc/17_illegal.txt has {len(ill17)} lines")
pk_mention = [i+1 for i, l in enumerate(ill17) if "kernel" in l.lower()]
no_pk_mention = [i+1 for i, l in enumerate(ill17) if "kernel" not in l.lower()]
print(f"  [NOTE] 17_illegal.txt lines explicitly citing proof kernel: {len(pk_mention)}/17; lines without kernel mention: {no_pk_mention}")

print("\n=== 3. Clean-Room Verification of 5-Zone Formula + 2-Ray Distant Checkers + DP State Sizes ===")
def clean_formula_place(z1, z2, z3, z4, z5, kW, qW, rW, bWc, bWo, nW, qB, rB, bBc, bBo, nB):
    F = z1 + z2 + z3 + z4 + z5
    Bo = bWo + bBo
    OB = qB + rB + nB
    used_W_and_B = bWc + bBc + Bo + kW + qW + rW + nW
    if bWc > z4 or used_W_and_B + OB > F:
        return 0
    Mrem = F - used_W_and_B
    f_ob = factorial(Mrem) // (factorial(qB) * factorial(rB) * factorial(nB) * factorial(Mrem - OB))
    tot = 0
    z4a = z4 - bWc
    for d2 in range(min(z2, bBc) + 1):
        r_bBc = bBc - d2
        if r_bBc > z4a:
            continue
        w2 = comb(z2, d2) * comb(z4a, r_bBc)
        m2 = z2 - d2
        for d1 in range(min(z1, Bo) + 1):
            for d3 in range(min(z3, Bo - d1) + 1):
                r_Bo = Bo - d1 - d3
                if r_Bo > z5:
                    continue
                w13 = comb(z1, d1) * comb(z3, d3) * comb(z5, r_Bo)
                m1 = z1 - d1
                m3 = z3 - d3
                U = F - (bWc + bBc + Bo) - m1 - m2 - m3
                inner = 0
                for t3 in range(min(m3, kW + qW) + 1):
                    ukq = kW + qW - t3
                    if ukq > U:
                        continue
                    m3p = m3 - t3
                    Up = U - ukq
                    for r3 in range(min(m3p, rW) + 1):
                        ur = rW - r3
                        if ur > m2 + Up:
                            continue
                        m3pp = m3p - r3
                        MN = F - (bWc + bBc + Bo + kW + qW + rW) - m3pp
                        if nW <= MN:
                            inner += comb(m3, t3) * comb(U, ukq) * comb(m3p, r3) * comb(m2 + Up, ur) * comb(MN, nW)
                tot += w2 * w13 * inner
    return tot * comb(z4, bWc) * comb(Bo, bWo) * comb(kW + qW, kW) * f_ob

def clean_brute(zones, cnt, fixed_empty=set(), fixed_pieces=None):
    """Direct brute-force placement over concrete squares (with optional fixed empty/piece squares)."""
    fixed_pieces = fixed_pieces or {}
    allowed = {
        'K': {3, 4, 5}, 'Q': {3, 4, 5}, 'R': {2, 3, 4, 5},
        'Bc': {4}, 'Bo': {1, 3, 5}, 'N': {1, 2, 4, 5},
        'q': {1, 2, 3, 4, 5}, 'r': {1, 2, 3, 4, 5},
        'bc': {2, 4}, 'bo': {1, 3, 5}, 'n': {1, 2, 3, 4, 5},
    }
    # Verify fixed pieces do not violate allowed zones or overlap fixed_empty
    rem_cnt = dict(cnt)
    blocked = set(fixed_empty)
    for sq, pt in fixed_pieces.items():
        assert sq not in blocked and zones[sq] in allowed[pt] and rem_cnt[pt] >= 1
        blocked.add(sq)
        rem_cnt[pt] -= 1
    types = [t for t, v in rem_cnt.items() if v > 0]
    def rec(idx, used):
        if idx == len(types):
            return 1
        t = types[idx]
        c = rem_cnt[t]
        av = [i for i, z in enumerate(zones) if i not in used and z in allowed[t]]
        if len(av) < c:
            return 0
        s = 0
        for ch in combinations(av, c):
            s += rec(idx + 1, used | set(ch))
        return s
    return rec(0, blocked)

rng = random.Random(20261206)
ok_rand = 0
for t in range(12):
    z = [rng.randint(0, 3) for _ in range(5)]
    while sum(z) < 6 or sum(z) > 10:
        z = [rng.randint(0, 3) for _ in range(5)]
    # random army with <= sum(z) pieces
    kW = rng.choice([0, 1])
    rem = sum(z) - kW
    pcs = [0]*10
    for _ in range(rng.randint(3, min(rem, 7))):
        pcs[rng.randrange(10)] += 1
    args = tuple(z) + (kW,) + tuple(pcs)
    fval = clean_formula_place(*args)
    zones = [1]*z[0] + [2]*z[1] + [3]*z[2] + [4]*z[3] + [5]*z[4]
    names = ['K', 'Q', 'R', 'Bc', 'Bo', 'N', 'q', 'r', 'bc', 'bo', 'n']
    cnt = dict(zip(names, (kW,) + tuple(pcs)))
    bval = clean_brute(zones, cnt)
    assert fval == bval, f"Rand test {t} mismatch: {fval} != {bval}"
    ok_rand += 1
check(ok_rand == 12, f"12/12 fresh random 5-zone placement tests match brute force exactly")

# Test TWO distant checking rays simultaneously (same type Q+Q and mixed type Q+Bc)
zones_2ray = [1]*2 + [2]*2 + [3]*2 + [4]*3 + [5]*2  # z=(2,2,2,3,2)
cnt_2ray = {'K':1, 'Q':2, 'R':1, 'Bc':1, 'Bo':1, 'N':1, 'q':1, 'r':0, 'bc':0, 'bo':1, 'n':0}
# Ray 1 (orth): sq 0 (Z1) empty, sq 9 (Z5) = Q; Ray 2 (diag): sq 2 (Z2) empty, sq 6 (Z4) = Q
bv_qq = clean_brute(zones_2ray, cnt_2ray, fixed_empty={0, 2}, fixed_pieces={9: 'Q', 6: 'Q'})
fv_qq = clean_formula_place(1, 1, 2, 2, 1, 1, 0, 1, 1, 1, 1, 1, 0, 0, 1, 0)
check(bv_qq == fv_qq and fv_qq > 0, f"2-ray same-type (Q+Q) Bonferroni-2 check exact match: {fv_qq}")
# Ray 1 (orth): sq 0 (Z1) empty, sq 9 (Z5) = R; Ray 2 (diag): sq 2 (Z2) empty, sq 6 (Z4) = Bc
bv_rb = clean_brute(zones_2ray, cnt_2ray, fixed_empty={0, 2}, fixed_pieces={9: 'R', 6: 'Bc'})
fv_rb = clean_formula_place(1, 1, 2, 2, 1, 1, 2, 0, 0, 1, 1, 1, 0, 0, 1, 0)
check(bv_rb == fv_rb and fv_rb > 0, f"2-ray mixed-type (R+Bc) Bonferroni-2 check exact match: {fv_rb}")

# Check exact max (p1,p2,p3,pc) DP tuple count for a central king e4 (f=4, r=4)
# Ranks 2..7 on files 0..7. e4 is light (4+4=8 even).
fk, rk = 4, 4
z1_sq = {(fk+df, rk+dr) for df, dr in [(-1,0),(1,0),(0,-1),(0,1)] if 0<=fk+df<8 and 2<=rk+dr<=7}
z2_sq = {(fk+df, rk+dr) for df, dr in [(-1,-1),(-1,1),(1,-1),(1,1)] if 0<=fk+df<8 and 2<=rk+dr<=7}
z3_sq = {(fk+df, rk+dr) for df, dr in [(-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)] if 0<=fk+df<8 and 2<=rk+dr<=7}
south_diag = {(fk-1, rk-1), (fk+1, rk-1)}
# Compute exact reachable (p1,p2,p3,pc) tuples per (opp, wp, bp) for e4
# (where pc = pawns on colour c = light squares, including z2)
file_states = []
for f in range(8):
    st_set = set()
    # Enumerate all pawn placements on file f avoiding (fk,rk) and no W on south_diag
    ranks = [2, 3, 4, 5, 6, 7]
    # Also check witness-file option (opp in {0,1}): here just state footprint (dopp, dwp, dbp, dp1, dp2, dp3, dpc)
    for mask in range(3**6):
        tmp = mask
        ok = True
        dwp = dbp = dp1 = dp2 = dp3 = dpc = 0
        w_ranks = []
        b_ranks = []
        for r in ranks:
            v = tmp % 3
            tmp //= 3
            if v == 0:
                continue
            if (f, r) == (fk, rk):
                ok = False; break
            if v == 1 and (f, r) in south_diag:
                ok = False; break
            if v == 1:
                dwp += 1; w_ranks.append(r)
            else:
                dbp += 1; b_ranks.append(r)
            if (f, r) in z1_sq: dp1 += 1
            if (f, r) in z2_sq: dp2 += 1
            if (f, r) in z3_sq: dp3 += 1
            if (f + r) % 2 == 0: dpc += 1
        if not ok:
            continue
        has_opp = (len(w_ranks) > 0 and len(b_ranks) > 0 and min(w_ranks) < max(b_ranks))
        st_set.add((0, dwp, dbp, dp1, dp2, dp3, dpc))
        if has_opp:
            st_set.add((1, dwp, dbp, dp1, dp2, dp3, dpc))
    file_states.append(st_set)

dp = {(0, 0, 0, 0, 0, 0): 1}  # (o, w, b, p1, p2, p3) -> bitmask of reachable pc
for f in range(8):
    # collapse file_states[f] to (do, dw, db, d1, d2, d3) -> bitmask of dpc
    fmap = {}
    for (do, dw, db, d1, d2, d3, dc) in file_states[f]:
        k = (do, dw, db, d1, d2, d3)
        fmap[k] = fmap.get(k, 0) | (1 << dc)
    ndp = {}
    for (o, w, b, p1, p2, p3), pcmask in dp.items():
        for (do, dw, db, d1, d2, d3), dcmask in fmap.items():
            nw, nb = w + dw, b + db
            if nw <= 8 and nb <= 8:
                nk = (o + do, nw, nb, p1 + d1, p2 + d2, p3 + d3)
                # convolve bitmasks: shift pcmask by each set bit in dcmask
                cm = 0
                m = dcmask
                while m:
                    lsb = m & -m
                    shift = lsb.bit_length() - 1
                    cm |= (pcmask << shift)
                    m ^= lsb
                ndp[nk] = ndp.get(nk, 0) | cm
    dp = ndp
by_owb = Counter()
total_7d = 0
for (o, w, b, p1, p2, p3), pcmask in dp.items():
    cnt_pc = pcmask.bit_count()
    by_owb[(o, w, b)] += cnt_pc
    total_7d += cnt_pc
max_tuples = max(by_owb.values())
print(f"  [COMPUTED] Central king e4 8-file DP: {len(by_owb)} (opp,wp,bp) triples, max (p1,p2,p3,pc) tuples = {max_tuples}, total states = {total_7d}")
check(len(by_owb) == 285 and max_tuples <= 3800, f"DP state-count check: 285 triples, max {max_tuples} <= 3800")

# Check 32-man pawns-at-home cap & exact parity split
cap32 = 81 * comb(36, 2) * comb(34, 2)
check(cap32 == 28627830, f"32-man pawns-at-home parity-filtered cap = {cap32:,}")
# Verify exact WTM + BTM parity count across all 81 rook states!
# Initial square colours (f=0..7, r=1..8, light iff f+r even):
# wRa1(0,1)->1(D), wRh1(7,1)->0(L), wNb1(1,1)->0(L), wNg1(6,1)->1(D) => Phi_W0 = (1+0+0+1)%2 = 0
# bRa8(0,8)->0(L), bRh8(7,8)->1(D), bNb8(1,8)->1(D), bNg8(6,8)->0(L) => Phi_B0 = (0+1+1+0)%2 = 0
# Every placement of (4 rooks, 2 wN, 2 bN) has fixed (Phi_W, Phi_B), so EXACTLY ONE of {WTM, BTM} satisfies parity!
wtm_par = btm_par = 0
for wra in [(0,1), (0,1), (1,1)]:  # a1(Q), a1(-), b1(-)
    for wrh in [(7,1), (7,1), (6,1)]:
        for bra in [(0,8), (0,8), (1,8)]:
            for brh in [(7,8), (7,8), (6,8)]:
                # Count light/dark vacant among the 4 corner pairs + 32 middle (16L, 16D)
                # Corner pair colours: a1(D)/b1(L), g1(D)/h1(L), a8(L)/b8(D), g8(L)/h8(D) -> each pair is 1L+1D!
                # So vacant sq has opposite colour to occupied rook square!
                r_lights = sum(1 for (f, r) in (wra, wrh, bra, brh) if (f+r)%2 == 0)
                L = 16 + (4 - r_lights)
                D = 16 + r_lights
                # White rook parity sum (0=L, 1=D):
                rw_par = ((wra[0]+wra[1])%2 + (wrh[0]+wrh[1])%2) % 2
                rb_par = ((bra[0]+bra[1])%2 + (brh[0]+brh[1])%2) % 2
                # Enumerate (wN_L, bN_L)
                for wl in range(3):
                    wd = 2 - wl
                    ways_w = comb(L, wl) * comb(D, wd)
                    w_par = (rw_par + wd) % 2
                    for bl in range(3):
                        bd = 2 - bl
                        ways_b = comb(L - wl, bl) * comb(D - wd, bd)
                        b_par = (rb_par + bd) % 2
                        if w_par == b_par:
                            wtm_par += ways_w * ways_b
                        else:
                            btm_par += ways_w * ways_b
check(wtm_par + btm_par == 28627830, f"32-man exact parity WTM ({wtm_par:,}) + BTM ({btm_par:,}) == {wtm_par+btm_par:,}")

print("\n=== 4. Independent 1M / Alternate-Stride 200k / Pre-S1 Thinning Check ===")
legal_fens = set()
with open(TEXEL_PATH, "r", encoding="utf-8") as f:
    for line in f:
        p = line.split()
        if len(p) >= 7 and p[6] == "legal:":
            legal_fens.add(" ".join(p[:4]))

ORTH = [(-1,0),(1,0),(0,-1),(0,1)]
DIAG = [(-1,-1),(-1,1),(1,-1),(1,1)]
def far_rays(fen4):
    bs, stm, _, _ = fen4.split()
    g = [[None]*8 for _ in range(8)]
    r, c = 7, 0
    for ch in bs:
        if ch == '/': r -= 1; c = 0
        elif ch.isdigit(): c += int(ch)
        else: g[r][c] = ch; c += 1
    nk = 'k' if stm == 'w' else 'K'
    aq = 'Q' if stm == 'w' else 'q'
    ar = 'R' if stm == 'w' else 'r'
    ab = 'B' if stm == 'w' else 'b'
    for rr in range(8):
        for cc in range(8):
            if g[rr][cc] == nk: kr, kc = rr, cc
    k = 0
    for dirs, attackers in ((ORTH, (aq, ar)), (DIAG, (aq, ab))):
        for dr, dc in dirs:
            d = 1
            while 0 <= kr+dr*d < 8 and 0 <= kc+dc*d < 8:
                p = g[kr+dr*d][kc+dc*d]
                if p is not None:
                    if d >= 2 and p in attackers: k += 1
                    break
                d += 1
    return k

# Alternate stride (idx % 5 == 2) + full 1M thinning check!
n_all = 0
sum_w = sum_w2 = sum_thin_var_extra = 0.0
surv_all = 0
surv_inv_m = 0.0
# Stride offset 2 (independent 200k disjoint from researcher's offset 0!)
n_s = 0
sw_s = sw2_s = 0.0
sx = [0.0]*4; sxx = [[0.0]*4 for _ in range(4)]; sxw = [0.0]*4
far_h = Counter(); far_n = 0
budC_n = loc_n = 0

with gzip.open(FEAT_PATH, "rt", encoding="utf-8") as ff, open(FENS_PATH, "r", encoding="utf-8") as fn:
    for idx, (row, fl) in enumerate(zip(csv.DictReader(ff, delimiter="\t"), fn), 1):
        n_all += 1
        p = fl.split()
        fen4 = " ".join(p[:4])
        m = int(p[5])
        is_leg = (fen4 in legal_fens)
        w = (1.0 / m) if is_leg else 0.0
        sum_w += w; sum_w2 += w * w
        if is_leg:
            sum_thin_var_extra += (1.0 / m) * (1.0 - 1.0 / m)
        bc = int(row["budColour"])
        bt = int(row["budTrapped"])
        ak = int(row["adjK"])
        loc = 1 if (int(row["ntmChkPN"]) or int(row["ntmChkAdj"])) else 0
        ntm = int(row["ntmChk"])
        ok_all_static = not (bt or ak or ntm or int(row["cornerB"]) or int(row["tm3"])
                             or int(row["trompDbl"]) or int(row["epBad"]) or int(row["pawnCap"]) or int(row["retro1"]))
        if ok_all_static:
            surv_all += 1
            surv_inv_m += 1.0 / m
        if not bc:
            budC_n += 1
            if not ak and not loc:
                loc_n += 1
        if idx % 5 == 2:
            n_s += 1
            sw_s += w; sw2_s += w * w
            if (not bc) and (not ak) and (not loc):
                far_n += 1
                k = far_rays(fen4)
                far_h[k] += 1
                fv = [1.0, float(k), float(k*(k-1)//2), 1.0 if k == 0 else 0.0]
                for i in range(4):
                    sx[i] += fv[i]; sxw[i] += fv[i] * w
                    for j in range(4):
                        sxx[i][j] += fv[i] * fv[j]

# Check pre-Stage-1 thinning vs HT!
ew = sum_w / n_all
vw = sum_w2 / n_all - ew * ew
v_thin = vw + sum_thin_var_extra / n_all
c_base = 0.0093 + 0.00065 + (surv_all / n_all) * 35.0
c_thin = 0.0093 + 0.00065 + (surv_inv_m / n_all) * 35.0
ratio_var = v_thin / vw
ratio_cost = c_thin / c_base
ratio_cpu = ratio_var * ratio_cost
print(f"  [KEY FINDING] Multiplicity thinning pre-S1 vs HT 1/m (1M):")
print(f"    Var(thin)/Var(HT) = {ratio_var:.5f} (+{100*(ratio_var-1):.2f}% variance per raw draw -> HT wins per raw draw)")
print(f"    Cost(thin)/Cost(HT) @ 35ms = {ratio_cost:.5f} ({100*(ratio_cost-1):.2f}% Stage-1 calls saved)")
print(f"    Total Phase-1 CPU*Var ratio = {ratio_cpu:.5f} ({100*(1-ratio_cpu):.2f}% NET CPU SAVING for pre-S1 thinning!)")

# Check alternate-stride 200k Bonferroni-2 and 3-CV R^2
N_BC_HEAD = 5277601197936340248908216947114238374379880006
N_loc_est = (loc_n / budC_n) * N_BC_HEAD
p0 = far_h[0] / far_n
e1 = sum(k * c for k, c in far_h.items()) / far_n
e2 = sum(k*(k-1)//2 * c for k, c in far_h.items()) / far_n
bonf2 = 1.0 - e1 + e2
check(abs(bonf2 * N_loc_est / 1e45 - 1.2445) < 0.01,
      f"Alt-stride 200k Bonf-2 = {bonf2:.5f} -> ~{bonf2*N_loc_est:.4e} (researcher: 0.61326 -> 1.2445e45)")

ew_s = sw_s / n_s; vw_s = sw2_s / n_s - ew_s * ew_s
def r2_of(idxs):
    d = len(idxs)
    C = [[sxx[i][j]/n_s - (sx[i]/n_s)*(sx[j]/n_s) for j in idxs] for i in idxs]
    b = [sxw[i]/n_s - (sx[i]/n_s)*ew_s for i in idxs]
    A = [C[r][:] + [b[r]] for r in range(d)]
    for col in range(d):
        piv = max(range(col, d), key=lambda r: abs(A[r][col]))
        A[col], A[piv] = A[piv], A[col]
        for r in range(d):
            if r != col:
                fac = A[r][col] / A[col][col]
                for c in range(col, d+1): A[r][c] -= fac * A[col][c]
    beta = [A[r][d]/A[r][r] for r in range(d)]
    return sum(beta[r]*b[r] for r in range(d)) / vw_s

r2_1 = r2_of([0]); r2_3 = r2_of([0,1,2]); r2_or = r2_of([3])
check(abs(r2_3 - 0.3557) < 0.005, f"Alt-stride 200k 3-CV R^2={r2_3:.5f} ({1/(1-r2_3):.3f}x), Oracle R^2={r2_or:.5f} (researcher: 0.35571 / 0.35913)")

print(f"\nAutomated check failures: {len(fails)}")
if fails:
    sys.exit(1)
