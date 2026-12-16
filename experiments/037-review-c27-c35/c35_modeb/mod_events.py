"""S1_fail / S2_fail (and B2_fail) for one (square, wM, bM) slice with the modular C++ counter
(cross-model review, 2026-12-07). Events as in slice_count.py: for each ray from the black king and distance d >= 2,
mask the ray squares 1..d and fix one white checker (Q or R on orthogonal rays, Q or same-colour B on diagonals);
pairs of events on two different rays for S2. Residues are summed mod each prime and compared with 036's logged
values (and with my exact Python values where they exist).

usage: python -I mod_events.py SQ wM bM [S1|ALL]
"""
import sys, os, re, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_count as S
from mod_check import PR, EXE, HERE, logged

def resid(sk, w, b, masked, dec, lo, hi):
    dfa = os.path.join(HERE, f"dfa_{w}_{b}.txt")
    tab = rf"D:\tools\tmp\r037_evtab_{sk}_{w}_{b}.txt"
    m = ",".join(map(str, sorted(masked)))
    with open(tab, "w") as f:
        f.write(f"# mask {m}\n"); f.flush()
        subprocess.run([S.PAWN_DP, dfa, str(sk), m, str(lo), str(hi)], stdout=f, stderr=subprocess.DEVNULL, check=True)
    out = subprocess.run([EXE, str(w), str(b), str(sk), tab, "".join('B' if t == 'Bc' else t for t in dec) or "-"],
                         capture_output=True, text=True, check=True).stdout.split()
    os.remove(tab)
    return [int(x) for x in out]

def mine_exact(sq, w, b, key):
    import glob
    for fn in glob.glob(os.path.join(HERE, "recount_*_output.txt")):
        for line in open(fn):
            mm = re.match(r"sk=(\w\d) \(wM,bM\)=\((\d),(\d)\) " + key + r"=(\d+)", line)
            if mm and mm.group(1) == sq and int(mm.group(2)) == w and int(mm.group(3)) == b:
                return int(mm.group(4))
    return None

def report(sq, w, b, key, res):
    L = logged(sq, w, b, key)
    ok = L is not None and all(L % p == r for p, r in zip(PR, res))
    E = mine_exact(sq, w, b, key)
    extra = "" if E is None else f" | vs my exact Python value: {'MATCH' if all(E % p == r for p, r in zip(PR, res)) else 'MISMATCH'}"
    print(f"{sq} (wM,bM)=({w},{b}) {key} residues = {res} | vs 036 logged {L}: {'MATCH' if ok else 'MISMATCH'}{extra}", flush=True)

def main():
    sq, w, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    what = sys.argv[4] if len(sys.argv) > 4 else "ALL"
    sk = S.parse_sq(sq)
    lo, hi = S.opp_range(w, b)
    s1 = [0, 0, 0]
    for ri in range(8):
        for (mk, t) in S.events_for_ray(sk, ri):
            r = resid(sk, w, b, mk, [t], lo, hi)
            s1 = [(x + y) % p for x, y, p in zip(s1, r, PR)]
    report(sq, w, b, "S1_fail", s1)
    if what == "S1": return
    s2 = [0, 0, 0]
    for ri in range(8):
        for si in range(ri + 1, 8):
            for (m1, t1) in S.events_for_ray(sk, ri):
                for (m2, t2) in S.events_for_ray(sk, si):
                    r = resid(sk, w, b, m1 | m2, [t1, t2], lo, hi)
                    s2 = [(x + y) % p for x, y, p in zip(s2, r, PR)]
    report(sq, w, b, "S2_fail", s2)
    # B2 = U - S1 + S2 needs U residues: recompute U
    u = resid(sk, w, b, frozenset(), [], lo, hi)
    b2 = [(x - y + z) % p for x, y, z, p in zip(u, s1, s2, PR)]
    report(sq, w, b, "U_fail", u)
    report(sq, w, b, "B2_fail", b2)

if __name__ == "__main__":
    main()
