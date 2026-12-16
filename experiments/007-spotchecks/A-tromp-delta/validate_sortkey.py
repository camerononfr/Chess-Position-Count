"""Check tromp_model.sort_key is nondecreasing along Tromp's rank-sorted FEN files."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tromp_model import sort_key
for fn, rfn in zip(sys.argv[1::2], sys.argv[2::2]):
    fens = [l.strip() for l in open(fn) if l.strip()]
    ranks = [int(l) for l in open(rfn) if l.strip()]
    assert len(fens) == len(ranks) and ranks == sorted(ranks)
    prev, bad = None, 0
    for f in fens:
        p = f.split()
        key = sort_key(f, int(p[4]))
        if prev is not None and key < prev:
            bad += 1
        prev = key
    print(f"{os.path.basename(fn)}: n={len(fens)} key decreases={bad}")
