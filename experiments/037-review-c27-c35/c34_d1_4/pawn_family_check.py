"""Per-position check of C34's 1-ply-unreachable list on two pawn families (cross-model review, 2026-12-07).

Uses my general 1-ply retro test (castling_retro1.has_pred: pawn single/double un-pushes with the D1 e.p.
rule, pawn un-captures incl. e.p. un-captures, un-promotions, typed un-captures) on:
  (a) every position of C34's list `u_1_canon.fens.gz` (one per colour-flip orbit) for the family, plus its
      colour-flipped image: my code must find NO predecessor (soundness of their unreachable claims);
  (b) a seeded random sample of statically legal positions of the family that are NOT in the list (nor their
      flips): my code must find a predecessor (their list is complete at 1 ply on the sample).
usage: python -I pawn_family_check.py FAMILY NSAMPLE SEED     FAMILY in KQvKP, KPvKP (white men listed first)
"""
import sys, gzip, random
sys.path.insert(0, ".")
from castling_retro1 import has_pred
from ep_castling_static import attacked, adjacent
from depth2_check import parse

LIST = r"D:\tools\tmp\s2_solve4\u_1_canon.fens.gz"

def fen_of(b, wtm):
    rows = []
    for r in range(7, -1, -1):
        e = 0; row = ""
        for f in range(8):
            c = b.get(r*8+f)
            if c is None: e += 1; continue
            if e: row += str(e); e = 0
            row += c
        if e: row += str(e)
        rows.append(row)
    return "/".join(rows) + (" w" if wtm else " b") + " - -"

def flip(b, wtm):
    nb = {}
    for s, c in b.items():
        f, r = s % 8, s // 8
        nb[(7 - r)*8 + f] = c.lower() if c.isupper() else c.upper()
    return nb, not wtm

def sealed_bishop(b):
    """C1 / N1 part 1: a white bishop on a 1st-rank square other than c1/f1 whose diagonal neighbours on the 2nd
    rank all hold white pawns (never moved, so the bishop could never have entered); mirror for Black."""
    for s, c in b.items():
        f, r = s % 8, s // 8
        if c == "B" and r == 0 and f not in (2, 5):
            nb = [(1)*8 + f + d for d in (-1, 1) if 0 <= f + d < 8]
            if all(b.get(x) == "P" for x in nb): return True
        if c == "b" and r == 7 and f not in (2, 5):
            nb = [6*8 + f + d for d in (-1, 1) if 0 <= f + d < 8]
            if all(b.get(x) == "p" for x in nb): return True
    return False

def main():
    c1 = "--c1" in sys.argv
    if c1:
        sys.argv.remove("--c1")
        import castling_retro1
        castling_retro1.EXTRA_INVALID = sealed_bishop
        print("(C1 rule applied: predecessors with a sealed back-rank bishop count as dead; positions that are"
              " themselves sealed are reported separately as C1)")
    listmax = None
    if "--listmax" in sys.argv:
        i = sys.argv.index("--listmax"); listmax = int(sys.argv[i + 1]); del sys.argv[i:i + 2]
    fam, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    white = fam[1:fam.index("v")]          # e.g. "Q" for KQvKP
    black = fam[fam.index("v") + 2:]       # e.g. "P"
    listed = set()
    for line in gzip.open(LIST, "rt"):
        f, fen = line.rstrip("\n").split("\t")
        if f == fam: listed.add(fen)
    # (a) every listed position and its flip must have no predecessor
    bad_a = []
    all_listed = set(listed)
    for fen in listed:
        b, wtm, mask, ep = parse(fen)
        fb, fw = flip(b, wtm)
        all_listed.add(fen_of(fb, fw))
    check = sorted(listed)
    if listmax is not None and len(check) > listmax:
        check = random.Random(seed + 777).sample(check, listmax)
        print(f"{fam}: (a) restricted to a seeded random sample of {listmax} of the {len(listed)} canonical listed positions")
    for fen in check:
        b, wtm, mask, ep = parse(fen)
        fb, fw = flip(b, wtm)
        for (bb, ww) in ((b, wtm), (fb, fw)):
            if has_pred(bb, ww, "", None): bad_a.append(fen_of(bb, ww))
    print(f"{fam}: listed (canonical) = {len(listed)}, with flips = {len(all_listed)}; "
          f"listed positions where my code DOES find a predecessor: {len(bad_a)}")
    for x in bad_a[:10]: print("   ", x)
    # (b) random statically legal positions not listed must have a predecessor
    rng = random.Random(seed)
    tested = 0; bad_b = []; dead_found_listed = 0; c1_pos = 0
    while tested < n:
        sq = rng.sample(range(64), 2 + len(white) + len(black))
        b = {sq[0]: "K", sq[1]: "k"}
        ok = True
        for i, p in enumerate(white + black):
            s = sq[2 + i]
            if p == "P" and not (1 <= s // 8 <= 6): ok = False; break
            b[s] = p if i < len(white) else p.lower()
        if not ok or adjacent(sq[0], sq[1]): continue
        wtm = rng.random() < 0.5
        if attacked(b, sq[1] if wtm else sq[0], wtm): continue   # side not to move in check
        fen = fen_of(b, wtm)
        if c1 and sealed_bishop(b):
            c1_pos += 1
            continue
        tested += 1
        dead = not has_pred(b, wtm, "", None)
        if fen in all_listed:
            dead_found_listed += 1
            if not dead: bad_b.append(("listed but my code finds a predecessor", fen))
        elif dead:
            bad_b.append(("not listed but my code finds NO predecessor", fen))
    print(f"{fam}: random sample of {tested} statically legal positions (seed {seed}): {dead_found_listed} in the list; "
          f"disagreements: {len(bad_b)}" + (f" (plus {c1_pos} sampled positions that are themselves C1-sealed, skipped)" if c1 else ""))
    for x in bad_b[:10]: print("   ", x)

if __name__ == "__main__":
    main()
