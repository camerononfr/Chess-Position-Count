"""Check my independent Mode B predicate (c35_modeb/modeb_dfa.py) on positions from legal games.
A FAIL on any legal position would refute C35's Theorem 3.1. Reports counts by capture total.

usage: python -I check_modeb.py positions.fen
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "c35_modeb"))
import modeb_dfa as M
from collections import Counter

def columns(board_field):
    rows = board_field.split("/")  # rank 8 .. rank 1
    grid = {}
    for i, row in enumerate(rows):
        r = 8 - i
        f = 0
        for ch in row:
            if ch.isdigit(): f += int(ch)
            else:
                grid[(f, r)] = ch; f += 1
    cols = []
    for f in range(8):
        s = ""
        for r in range(2, 8):
            c = grid.get((f, r))
            if c == "P": s += "W"
            elif c == "p": s += "B"
        cols.append(s)
    w = sum(1 for c in grid.values() if c.isupper())
    b = sum(1 for c in grid.values() if c.islower())
    return cols, 16 - w, 16 - b

def coverage_ok(board_field, cols, wM, bM):
    """C16/C19 bishop-colour urposition coverage of a no-e.p. position: (F), (G) and enough files with an
    opposing pair (a W directly below a B among the file's pawns) for minopp. Must hold for legal positions."""
    cnt = Counter(ch for ch in board_field if ch.isalpha())
    # bishops by square colour
    rows = board_field.split("/")
    lb = {True: 0, False: 0}; db = {True: 0, False: 0}
    for i, row in enumerate(rows):
        r = 8 - i; f = 0
        for ch in row:
            if ch.isdigit(): f += int(ch); continue
            if ch in "Bb":
                light = (f + r) % 2 == 0
                (lb if light else db)[ch == "B"] += 1
            f += 1
    def promo(q, rr, l, d, n):
        return max(q-1, 0) + max(rr-2, 0) + max(l-1, 0) + max(d-1, 0) + max(n-2, 0)
    Wp = promo(cnt["Q"], cnt["R"], lb[True], db[True], cnt["N"])
    Bp = promo(cnt["q"], cnt["r"], lb[False], db[False], cnt["n"])
    wp, bp, c = cnt["P"], cnt["p"], wM + bM
    if wp + Wp > 8 or bp + Bp > 8: return False
    if (8 - bp - Bp) + c - Wp < 0 or (8 - wp - Wp) + c - Bp < 0: return False
    minopp = max(0, wp + Wp + bp + Bp - 8 - c)
    files_with_pair = sum(1 for s in cols if "WB" in s)
    return files_with_pair >= minopp

def main():
    seen = set()
    by_c = Counter()
    nonwb = Counter()
    fails = []
    cov_n = 0; cov_fail = []
    for line in open(sys.argv[1]):
        fen = line.strip()
        if not fen or fen in seen: continue
        seen.add(fen)
        cols, wM, bM = columns(fen.split()[0])
        if fen.split()[3] == "-":
            cov_n += 1
            if not coverage_ok(fen.split()[0], cols, wM, bM): cov_fail.append(fen)
        c = wM + bM
        if c > 6: continue
        by_c[c] += 1
        roles = [M.role_of(s) for s in cols]
        if any(s != "WB" for s in cols): nonwb[c] += 1
        if not M.brute_pass(roles, wM, bM):
            fails.append(fen)
    print(f"distinct positions with <=6 captures: {sum(by_c.values())}  by captures: {dict(sorted(by_c.items()))}")
    print(f"  of which with some file != 'WB': {dict(sorted(nonwb.items()))}")
    print(f"Mode B FAILS on legal positions: {len(fails)}")
    for f in fails[:20]:
        print("  FAIL", f)
    print(f"C16/C19 bishop-colour coverage checked on {cov_n} distinct no-e.p. positions (all capture counts): "
          f"failures = {len(cov_fail)}")
    for f in cov_fail[:20]:
        print("  COVERAGE FAIL", f)

if __name__ == "__main__":
    main()
