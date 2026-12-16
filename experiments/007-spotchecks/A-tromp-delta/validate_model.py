"""Validate tromp_model.m_full (= len(ur_choices)) against field 6 of FENs produced by Tromp's
own cpr unrank (sortedRnd*FENs) / carried into Texel.out files. Usage: python -I validate_model.py FILE..."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tromp_model import analyse
for fn in sys.argv[1:]:
    n = bad = nep = 0
    for line in open(fn):
        p = line.split()
        if len(p) < 6 or "/" not in p[0] or len(p) >= 7 and p[6] not in ("legal:", "illegal:"): continue
        fen = " ".join(p[:6])
        diag, st, ch = analyse(fen)
        n += 1; nep += st["fxp"]
        if len(ch) != int(p[5]) or not (0 <= int(p[4]) < len(ch)):
            bad += 1
            if bad <= 5: print("MISMATCH", fn, fen, len(ch))
    print(f"{os.path.basename(fn)}: lines={n} ep_lines={nep} m_full mismatches vs field6={bad}")
