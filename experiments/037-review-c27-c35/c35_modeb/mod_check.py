"""Driver for slice_mod.exe (cross-model review, 2026-12-07): build the pawn table with my pawn_dp.exe and my
automaton, run the C++ modular counter, and compare its three residues with (a) 036's logged integer and
(b) my exact Python result where one exists.

usage: python -I mod_check.py SQ wM bM [wM bM ...]
"""
import sys, os, re, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_count as S

PR = [2305843009213693951, 4611686018427387847, 9223372036854775783]
EXE = r"D:\tools\tmp\r037_slice_mod.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
D036 = os.path.join(HERE, "..", "..", "036-further-exclusions")

def logged(sq, w, b, key="U_fail"):
    for fn in ("out_modeb_le3.txt", "out_modeb_eq4.txt"):
        for line in open(os.path.join(D036, fn)):
            m = re.match(r"MODEB_SK_WB (\w\d) \((\d),(\d)\) (.*)", line)
            if m and m.group(1) == sq and int(m.group(2)) == w and int(m.group(3)) == b:
                return int(re.search(key + r"=(\d+)", m.group(4)).group(1))
    return None

def mine_exact(sq, w, b):
    import glob
    for fn in glob.glob(os.path.join(HERE, "recount_*_output.txt")):
        for line in open(fn):
            m = re.match(r"sk=(\w\d) \(wM,bM\)=\((\d),(\d)\) U_fail=(\d+)", line)
            if m and m.group(1) == sq and int(m.group(2)) == w and int(m.group(3)) == b:
                return int(m.group(4))
    return None

def run(sq, w, b):
    sk = S.parse_sq(sq)
    lo, hi = S.opp_range(w, b)
    dfa = os.path.join(HERE, f"dfa_{w}_{b}.txt")
    tab = rf"D:\tools\tmp\r037_tab_{sq}_{w}_{b}.txt"
    with open(tab, "w") as f:
        subprocess.run([S.PAWN_DP, dfa, str(sk), "-", str(lo), str(hi)], stdout=f, check=True)
    out = subprocess.run([EXE, str(w), str(b), str(sk), tab], capture_output=True, text=True, check=True).stdout.split()
    res = [int(x) for x in out]
    L = logged(sq, w, b)
    ok_l = L is not None and all(L % p == r for p, r in zip(PR, res))
    E = mine_exact(sq, w, b)
    ok_e = None if E is None else all(E % p == r for p, r in zip(PR, res))
    print(f"{sq} (wM,bM)=({w},{b}) U_fail residues mod (2^61-1, 2^62-57, 2^63-25) = {res} | "
          f"vs 036 logged {L}: {'MATCH' if ok_l else 'MISMATCH'}"
          + ("" if ok_e is None else f" | vs my exact Python value: {'MATCH' if ok_e else 'MISMATCH'}"), flush=True)
    os.remove(tab)

if __name__ == "__main__":
    sq = sys.argv[1]
    args = list(map(int, sys.argv[2:]))
    for i in range(0, len(args), 2):
        run(sq, args[i], args[i + 1])
