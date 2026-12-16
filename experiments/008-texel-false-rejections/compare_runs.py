"""Compare texelutil stage-1 (-f, one pass) verdicts on Tromp's 2M corpus.

Inputs (all in WORK dir, produced by commands in README.md):
  tromp_legal.fen        112,754 positions Tromp's texel proved legal (field 6 = multiplicity m)
  tromp_legal.orig.out   original texelutil -f verdicts on them
  tromp_illegal.fen      77,693 positions Tromp's texel called illegal
  tromp_illegal.both.out patched texelutil -f (TEXEL_PATCH_EP + TEXEL_PATCH_NFI) verdicts on them
Outputs: legal_rejected_by_orig.txt, illegal_flipped_by_patch.fen, summary printed.
"""
import sys, collections, os
WORK = sys.argv[1]
def read_out(p):
    d = {}
    with open(p) as f:
        for line in f:
            t = line.split()
            if len(t) < 7: continue
            d[" ".join(t[:6])] = (t[6], " ".join(t[7:]))
    return d
def read_fens(p):
    with open(p) as f:
        return [" ".join(l.split()[:6]) for l in f if l.strip()]

legal = read_fens(os.path.join(WORK, "tromp_legal.fen"))
illegal = read_fens(os.path.join(WORK, "tromp_illegal.fen"))
lo = read_out(os.path.join(WORK, "tromp_legal.orig.out"))
ib = read_out(os.path.join(WORK, "tromp_illegal.both.out"))
print("legal set:", len(legal), "verdicts:", len(lo))
print("  orig -f status counts:", collections.Counter(v[0] for v in lo.values()))
rej = [f for f in legal if lo.get(f, ("missing",))[0] == "illegal:"]
missing_l = [f for f in legal if f not in lo]
print("  rejected (illegal:) by original stage 1:", len(rej), " missing:", len(missing_l))
with open(os.path.join(WORK, "legal_rejected_by_orig.txt"), "w") as g:
    for f in rej: g.write(f + " " + " ".join(lo[f]) + "\n")
print("illegal set:", len(illegal), "verdicts:", len(ib))
print("  patched -f status counts:", collections.Counter(v[0] for v in ib.values()))
flips = [f for f in illegal if ib.get(f, ("missing",))[0] != "illegal:"]
print("  NOT illegal under patch:", len(flips))
# Tromp's own recorded verdict/reason for each (from Texel.out.*): "manual" = proved illegal by hand,
# i.e. texel stage 1 never rejected it, so it cannot be a stage-1 false rejection.
TR = sys.argv[2] if len(sys.argv) > 2 else None
if TR:
    reason = {}
    for fn in ("Texel.out.94903", "Texel.out.95544"):
        for line in open(os.path.join(TR, fn)):
            t = line.split()
            if len(t) > 6 and t[6] == "illegal:":
                reason[" ".join(t[:6])] = " ".join(t[7:9])
    print("  Tromp reasons of those:", collections.Counter(reason.get(f, "?") for f in flips))
with open(os.path.join(WORK, "illegal_flipped_by_patch.fen"), "w") as g:
    for f in flips: g.write(f + "\n")
sum_inv_m = sum(1.0 / int(f.split()[5]) for f in legal)
print("sum 1/m over Tromp legal:", sum_inv_m)
