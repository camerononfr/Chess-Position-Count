"""Compare my independent C35 slice recounts (recount_*_output.txt) with 036's logged values
(experiments/036-further-exclusions/out_modeb_le3.txt, out_modeb_eq4.txt; lines MODEB_SK_WB).
Prints one line per compared integer: MATCH / MISMATCH.
"""
import re, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
D036 = os.path.join(HERE, "..", "..", "036-further-exclusions")

logged = {}
for fn in ("out_modeb_le3.txt", "out_modeb_eq4.txt"):
    for line in open(os.path.join(D036, fn)):
        m = re.match(r"MODEB_SK_WB (\w\d) \((\d),(\d)\) (.*)", line)
        if not m: continue
        sq, w, b, rest = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        for k, v in re.findall(r"(U_fail|S1_fail|S2_fail|B2_fail)=(\d+)", rest):
            logged[(sq, w, b, k)] = int(v)

mine = {}
for fn in sorted(glob.glob(os.path.join(HERE, "recount_*_output.txt"))):
    for line in open(fn):
        m = re.match(r"sk=(\w\d) \(wM,bM\)=\((\d),(\d)\) (U_fail|S1_fail|S2_fail|B2_fail)=(\d+)", line)
        if m:
            mine[(m.group(1), int(m.group(2)), int(m.group(3)), m.group(4))] = int(m.group(5))

nm = nx = 0
for key in sorted(mine):
    if key in logged:
        ok = mine[key] == logged[key]
        nm += ok; nx += (not ok)
        print(f"{'MATCH   ' if ok else 'MISMATCH'} {key[0]} (wM,bM)=({key[1]},{key[2]}) {key[3]:8s} mine={mine[key]} 036={logged[key]}")
    else:
        print(f"(no 036 per-square value logged) {key} mine={mine[key]}")
# per-square totals over all 14 (wM,bM) pairs (036 lines "MODEB_SK <sq> U_fail=...")
sq_tot = {}
for fn in ("out_modeb_le3.txt", "out_modeb_eq4.txt"):
    for line in open(os.path.join(D036, fn)):
        m = re.match(r"MODEB_SK (\w\d) (.*)", line)
        if not m: continue
        for k, v in re.findall(r"(U_fail|S1_fail|S2_fail|B2_fail)=(\d+)", m.group(2)):
            sq_tot[(m.group(1), k)] = sq_tot.get((m.group(1), k), 0) + int(v)   # le3 part + eq4 part
PAIRS = [(0,1),(1,0),(0,2),(1,1),(2,0),(0,3),(1,2),(2,1),(3,0),(0,4),(1,3),(2,2),(3,1),(4,0)]
# 036 logs the per-square total separately for wM+bM <= 3 (out_modeb_le3.txt) and = 4 (out_modeb_eq4.txt)
le3 = {}
for line in open(os.path.join(D036, "out_modeb_le3.txt")):
    m = re.match(r"MODEB_SK (\w\d) (.*)", line)
    if m:
        for k, v in re.findall(r"(U_fail|S1_fail|S2_fail|B2_fail)=(\d+)", m.group(2)):
            le3[(m.group(1), k)] = int(v)
for sq in ("a1", "d4"):
    for k in ("U_fail", "S1_fail", "S2_fail", "B2_fail"):
        P3 = PAIRS[:9]
        if all((sq, w, b, k) in mine for (w, b) in P3) and (sq, k) in le3:
            s3 = sum(mine[(sq, w, b, k)] for (w, b) in P3)
            ok = s3 == le3[(sq, k)]
            nm += ok; nx += (not ok)
            print(f"{'MATCH   ' if ok else 'MISMATCH'} {sq} sum over the 9 slices with wM+bM<=3 {k}: mine={s3} 036={le3[(sq, k)]}")
for sq in ("a1", "d4"):
    for k in ("U_fail", "S1_fail", "S2_fail", "B2_fail"):
        if all((sq, w, b, k) in mine for (w, b) in PAIRS) and (sq, k) in sq_tot:
            s = sum(mine[(sq, w, b, k)] for (w, b) in PAIRS)
            ok = s == sq_tot[(sq, k)]
            nm += ok; nx += (not ok)
            print(f"{'MATCH   ' if ok else 'MISMATCH'} {sq} sum over all 14 (wM,bM) {k}: mine={s} 036={sq_tot[(sq, k)]}")
print(f"compared {nm + nx} integers: {nm} match, {nx} mismatch")
