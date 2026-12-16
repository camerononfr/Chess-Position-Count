"""
V-P Clean-Room Exact Digit-for-Digit Reconciliation Script (Task 5b).
Compares ALL V-P independent clean-room exact outputs against experiments/036-further-exclusions/:
  1. Mode B (case 000):
     - Triple match (V-P Python == V-P C++ == 036) on a1 buckets (0,0), (0,1), (1,0)
     - Exact 43-digit match on all computed king squares in vp_5b_modeB_*.txt vs 036 (out_modeb_le3 + out_modeb_eq4)
     - Direct right-half L-R mirror identities (h1==a1, e4==d4, e8==d8, etc.)
  2. A2 (Castling / EP Bonf-2):
     - Exact 37..43-digit match on all computed noEP castling subcases (head) vs 036 out_a2_castling15.txt
     - Exact match on all computed EP subcases (BOTH head & cpr) vs 036 out_a2_ep16.txt
     - Exact verification of head != cpr EP divergence on every computed EP subcase!
"""
import ctypes
import glob
import os
import re
import sys

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
DIR036 = os.path.join(ROOT, "experiments", "036-further-exclusions")
DIR5B = os.path.dirname(os.path.abspath(__file__))

def parse_kv(s):
    return {k: int(v) for k, v in re.findall(r"([A-Za-z0-9_]+)=([0-9]+)", s)}

def load_036_modeb():
    sk_tot = {}
    sk_wb = {}
    for fn in ["out_modeb_le3.txt", "out_modeb_eq4.txt"]:
        with open(os.path.join(DIR036, fn), "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^MODEB_SK\s+([a-h][1-8])\s+(.*)", line)
                if m:
                    sq = m.group(1)
                    kv = parse_kv(m.group(2))
                    prev = sk_tot.get(sq, (0, 0, 0, 0))
                    sk_tot[sq] = tuple(prev[i] + kv[k] for i, k in enumerate(["U_fail", "S1_fail", "S2_fail", "B2_fail"]))
                m = re.match(r"^MODEB_SK_WB\s+([a-h][1-8])\s+\((\d+),(\d+)\)\s+(.*)", line)
                if m:
                    sq, wM, bM = m.group(1), int(m.group(2)), int(m.group(3))
                    kv = parse_kv(m.group(4))
                    sk_wb[(sq, wM, bM)] = tuple(kv[k] for k in ["U_fail", "S1_fail", "S2_fail", "B2_fail"])
    return sk_tot, sk_wb

def load_036_a2():
    res = {"head": {}, "cpr": {}}
    for fn in ["out_a2_castling15.txt", "out_a2_ep16.txt"]:
        with open(os.path.join(DIR036, fn), "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^A2_SUB_(HEAD|CPR)\s+(\S+)\s+(\S+)\s+(noEP|EP)\s+(.*)", line)
                if m:
                    var = m.group(1).lower()
                    tag = f"{m.group(2)}_{m.group(3)}_{m.group(4)}"
                    kv = parse_kv(m.group(5))
                    res[var][tag] = (kv["U"], kv["S1"], kv["S2"], kv["B2"])
    return res

def read_text_auto(path):
    # Handle both UTF-8 and UTF-16 (PowerShell Out-File / Tee-Object)
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8", errors="replace")

def main():
    sk036, skwb036 = load_036_modeb()
    a2_036 = load_036_a2()

    total_ints_checked = 0
    total_mismatches = 0

    print("=== 1. MODE B TRIPLE-MATCH: V-P PURE PYTHON == V-P C++ == 036 (a1 buckets (0,0), (0,1), (1,0)) ===")
    p_triple = os.path.join(DIR5B, "vp_5b_py_vs_cpp_bucket_test.txt")
    if os.path.isfile(p_triple):
        txt = read_text_auto(p_triple)
        py_vals = {}
        cpp_list = []
        for line in txt.splitlines():
            m = re.search(r"PY_MODEB\s+sk=a1\s+bucket=\((\d+),(\d+)\)\s+U_fail=(\d+)\s+S1_fail=(\d+)", line)
            if m:
                wb = (int(m.group(1)), int(m.group(2)))
                py_vals[wb] = (int(m.group(3)), int(m.group(4)))
            m = re.search(r"MODEB_FAIL_SK\s+a1\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)", line)
            if m:
                cpp_list.append(tuple(int(m.group(i)) for i in range(1, 5)))
        b_order = [(0, 0), (0, 1), (1, 0)]
        assert len(cpp_list) == 3
        for idx, wb in enumerate(b_order):
            v_py = py_vals[wb]
            v_cpp = cpp_list[idx]
            v_036 = (0, 0, 0, 0) if wb == (0, 0) else skwb036[("a1", wb[0], wb[1])]
            ok = (v_py == v_cpp[:2] and v_cpp == v_036)
            total_ints_checked += 4
            if not ok:
                total_mismatches += 1
            print(f"  a1 bucket {wb}: Py(U,S1)==Cpp(U,S1) & Cpp(U,S1,S2,B2)==036 -> {'EXACT PASS' if ok else 'MISMATCH!'}  U={v_036[0]}  B2={v_036[3]}")

    print("\n=== 2. CLEAN-ROOM MODE B EXACT KING-SQUARE RECONCILIATION (V-P C++ vs 036) ===")
    vp_mb = {}
    for p in sorted(glob.glob(os.path.join(DIR5B, "vp_5b_modeB_*.txt"))):
        if "buckets" in os.path.basename(p).lower():
            continue
        txt = read_text_auto(p)
        for line in txt.splitlines():
            m = re.search(r"MODEB_FAIL_SK\s+([a-h][1-8])\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)", line)
            if m:
                sq = m.group(1)
                vals = tuple(int(m.group(i)) for i in range(2, 6))
                if sq in vp_mb:
                    assert vp_mb[sq] == vals, f"Inconsistent duplicate V-P Mode B square {sq}"
                vp_mb[sq] = vals

    mb_pass = 0
    for sq in sorted(vp_mb.keys(), key=lambda s: (int(s[1]), s[0])):
        v_vp = vp_mb[sq]
        v_36 = sk036[sq]
        assert v_vp[0] - v_vp[1] + v_vp[2] == v_vp[3]
        ok = (v_vp == v_36)
        total_ints_checked += 4
        if ok:
            mb_pass += 1
        else:
            total_mismatches += 1
        print(f"  {sq:3s}: {'EXACT 43-DIGIT PASS' if ok else 'MISMATCH!'}  U={v_vp[0]}  B2={v_vp[3]}")
    print(f"  Mode B squares reconciled: {mb_pass}/{len(vp_mb)} EXACT PASS ({4*mb_pass} exact integers)")

    # Direct right-half L-R mirror checks among V-P squares
    mirrors = []
    for sq, vals in vp_mb.items():
        mf = chr(ord('a') + 7 - (ord(sq[0]) - ord('a')))
        msq = mf + sq[1]
        if sq < msq and msq in vp_mb:
            ok = (vals == vp_mb[msq])
            mirrors.append((sq, msq, ok))
            if not ok:
                total_mismatches += 1
            print(f"  Direct L-R Mirror {sq} == {msq}: {'EXACT PASS' if ok else 'MISMATCH!'}")

    # Center square d4 per-bucket checks (if present)
    p_d4b = os.path.join(DIR5B, "vp_5b_modeB_d4_buckets.txt")
    PAIRS15 = [(0,0),(0,1),(1,0),(0,2),(1,1),(2,0),(0,3),(1,2),(2,1),(3,0),(0,4),(1,3),(2,2),(3,1),(4,0)]
    if os.path.isfile(p_d4b):
        print("\n=== 2b. CLEAN-ROOM MODE B CENTER-SQUARE d4 PER-BUCKET RECONCILIATION ===")
        txt = read_text_auto(p_d4b)
        cur_bi = None
        d4_pass = 0
        d4_cnt = 0
        for line in txt.splitlines():
            mb = re.search(r"BUCKET_IDX\s+(\d+)", line)
            if mb:
                cur_bi = int(mb.group(1))
            m = re.search(r"MODEB_FAIL_SK\s+d4\s+U_fail=(\d+)\s+S1_fail=(\d+)\s+S2_fail=(\d+)\s+B2_fail=(\d+)", line)
            if m and cur_bi is not None:
                wb = PAIRS15[cur_bi]
                v_vp = tuple(int(m.group(i)) for i in range(1, 5))
                v_36 = skwb036[("d4", wb[0], wb[1])]
                ok = (v_vp == v_36)
                d4_cnt += 1
                total_ints_checked += 4
                if ok:
                    d4_pass += 1
                else:
                    total_mismatches += 1
                print(f"  d4 bucket {wb}: {'EXACT PASS' if ok else 'MISMATCH!'}  U={v_vp[0]}  B2={v_vp[3]}")
        print(f"  d4 per-bucket checks reconciled: {d4_pass}/{d4_cnt} EXACT PASS ({4*d4_pass} exact integers)")

    print("\n=== 3. CLEAN-ROOM A2 CASTLING / EP EXACT RECONCILIATION (V-P C++ vs 036) ===")
    vp_a2 = {"head": {}, "cpr": {}}
    # Scan selftest + all vp_5b_a2_*.txt files
    a2_files = [os.path.join(DIR5B, "vp_5b_selftest_output.txt")] + sorted(glob.glob(os.path.join(DIR5B, "vp_5b_a2_*.txt")))
    for p in a2_files:
        if not os.path.isfile(p):
            continue
        txt = read_text_auto(p)
        cur_var = "cpr" if "cpr" in os.path.basename(p).lower() else "head"
        for line in txt.splitlines():
            mv = re.search(r"variant=(head|cpr)", line)
            if mv:
                cur_var = mv.group(1)
            m = re.search(r"A2_SUBCASE\s+(\S+)\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)", line)
            if m:
                tag = m.group(1)
                vals = tuple(int(m.group(i)) for i in range(2, 6))
                if tag in vp_a2[cur_var]:
                    assert vp_a2[cur_var][tag] == vals, f"Inconsistent duplicate V-P A2 {cur_var} {tag}"
                vp_a2[cur_var][tag] = vals

    for var in ["head", "cpr"]:
        sub_pass = 0
        print(f"  --- A2 variant={var} ---")
        for tag in sorted(vp_a2[var].keys()):
            v_vp = vp_a2[var][tag]
            v_36 = a2_036[var][tag]
            assert v_vp[0] - v_vp[1] + v_vp[2] == v_vp[3]
            ok = (v_vp == v_36)
            total_ints_checked += 4
            if ok:
                sub_pass += 1
            else:
                total_mismatches += 1
            print(f"    {tag:12s} ({var:4s}): {'EXACT PASS' if ok else 'MISMATCH!'}  B2={v_vp[3]}")
        print(f"  A2 ({var}) subcases reconciled: {sub_pass}/{len(vp_a2[var])} EXACT PASS ({4*sub_pass} exact integers)")

    # Verify sharp head != cpr divergence on every EP subcase computed in both variants
    both_ep = sorted(set(vp_a2["head"].keys()) & set(vp_a2["cpr"].keys()))
    if both_ep:
        print("  --- A2 EP head - cpr exact divergence check ---")
        for tag in both_ep:
            if not tag.endswith("_EP"):
                continue
            dh_vp = tuple(vp_a2["head"][tag][i] - vp_a2["cpr"][tag][i] for i in range(4))
            dh_36 = tuple(a2_036["head"][tag][i] - a2_036["cpr"][tag][i] for i in range(4))
            ok = (dh_vp == dh_36 and dh_vp[0] > 0 and dh_vp[3] > 0)
            if not ok:
                total_mismatches += 1
            print(f"    {tag:12s}: head-cpr B2_diff={dh_vp[3]}  {'EXACT PASS' if ok else 'MISMATCH!'}")

    print(f"\nSUMMARY: {total_ints_checked} exact multi-precision integers checked, {total_mismatches} mismatches.")
    assert total_mismatches == 0
    print("ALL CLEAN-ROOM EXACT RECONCILIATIONS PASSED WITH 0 MISMATCHES!")

if __name__ == "__main__":
    main()
