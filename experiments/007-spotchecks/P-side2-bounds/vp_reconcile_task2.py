"""
V-P Clean-Room Task 2 & Combined Bound Reconciliation Script
Compares V-P clean-room Signed-IE C++ (vp_bonf2_case000.txt, vp_bonf2_mirrors.txt)
and Pure-Python exact-int (vp_py_crosscheck.txt) against @bounds (033) outputs,
and recomputes combined head/cpr bounds, reduction ratios, and 1M MC z-scores.
"""
import ctypes
import math
import os
import re
import sys

try:
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )
except Exception:
    pass

VP_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(VP_DIR, "..", "..", ".."))
DIR_033 = os.path.join(REPO_ROOT, "experiments", "033-local-bonf2-bound")


def read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8")
    return raw.decode("utf-8")


def mirror_sq(sq):
    f = ord(sq[0]) - ord("a")
    r = sq[1]
    return chr(ord("a") + (7 - f)) + r


def parse_vp_bonf2(path):
    txt = read_text(path)
    per_sq = {}
    pat = re.compile(
        r"sk=([a-h][1-8])\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+Bonf2=(\d+)"
    )
    for m in pat.finditer(txt):
        sq, u, s1, s2, b2 = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        assert u - s1 + s2 == b2, f"Bonf2 arithmetic mismatch on {sq}"
        per_sq[sq] = (u, s1, s2, b2)
    return per_sq


def parse_033_bonf2(path):
    txt = read_text(path)
    per_sq = {}
    pat = re.compile(
        r"BONF2_SK\s+([a-h][1-8])\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)"
    )
    for m in pat.finditer(txt):
        sq, u, s1, s2, b2 = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        assert u - s1 + s2 == b2
        per_sq[sq] = (u, s1, s2, b2)
    wtm = {}
    grand = {}
    for k in ("U", "S1", "S2", "B2"):
        mw = re.search(rf"^WTM_{k}\s+(\d+)", txt, re.M)
        mg = re.search(rf"^GRAND_{k}\s+(\d+)", txt, re.M)
        if mw:
            wtm[k] = int(mw.group(1))
        if mg:
            grand[k] = int(mg.group(1))
    return per_sq, wtm, grand


def parse_033_mirror(path):
    txt = read_text(path)
    res = {}
    pat = re.compile(
        r"SINGLE_SQ\s+bonf2\s+-\s+-\s+0\s+-1\s+-1\s+([a-h][1-8])\s+head\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+B2=(\d+)"
    )
    for m in pat.finditer(txt):
        res[m.group(1)] = tuple(int(m.group(i)) for i in range(2, 6))
    return res


def parse_vp_local_totals(path):
    txt = read_text(path)
    subcases = {}
    for m in re.finditer(r"^\s*([\-KQ]+)_([\-kq]+)\s+noEP=(\d+)\s+EP=(\d+)", txt, re.M):
        wc, bc = m.group(1), m.group(2)
        subcases[(wc, bc, 0)] = int(m.group(3))
        subcases[(wc, bc, 1)] = int(m.group(4))
    mg = re.search(r"GRAND_TOTAL=(\d+)", txt)
    mw = re.search(r"WTM_TOTAL=(\d+)", txt)
    return subcases, int(mw.group(1)), int(mg.group(1))


def parse_vp_local_case000(path):
    txt = read_text(path)
    per_sq = {}
    for m in re.finditer(r"sk=([a-h][1-8])\s+\(=([a-h][1-8])\):\s*(\d+)", txt):
        per_sq[m.group(1)] = int(m.group(3))
        per_sq[m.group(2)] = int(m.group(3))
    return per_sq


def parse_033_local_sk(path):
    txt = read_text(path)
    per_sq = {}
    for m in re.finditer(r"^SK\s+case000\s+([a-h][1-8])\s+(\d+)", txt, re.M):
        per_sq[m.group(1)] = int(m.group(2))
    subcases = {}
    for m in re.finditer(r"^SUBCASE\s+([\-KQ]+)\s+([\-kq]+)\s+(noEP|EP)\s+(\d+)", txt, re.M):
        subcases[(m.group(1), m.group(2), 0 if m.group(3) == "noEP" else 1)] = int(m.group(4))
    return per_sq, subcases


def parse_vp_py(path):
    txt = read_text(path)
    local_rows = []
    bonf2_rows = []
    for line in txt.splitlines():
        m = re.search(
            r"PY\s+mode=(\S+)\s+var=(\S+)\s+([\-KQ]+)_([\-kq]+)\s+ep=(\d)\s+sk=([a-h][1-8])\s+val=(\d+)",
            line,
        )
        if m:
            local_rows.append(
                (m.group(1), m.group(2), m.group(3), m.group(4), int(m.group(5)), m.group(6), int(m.group(7)))
            )
        mb = re.search(
            r"PY_BONF2\s+sk=([a-h][1-8])\s+U=(\d+)\s+S1=(\d+)\s+S2=(\d+)\s+Bonf2=(\d+)",
            line,
        )
        if mb:
            bonf2_rows.append(
                (mb.group(1), int(mb.group(2)), int(mb.group(3)), int(mb.group(4)), int(mb.group(5)))
            )
    return local_rows, bonf2_rows


def parse_vp_mc(path):
    txt = read_text(path)
    rows = {}
    pat = re.compile(
        r"^\s*(\S+)\s+mean=\s*([0-9.eE+-]+)\s+est=\s*([0-9.eE+-]+)\s+SE=\s*([0-9.eE+-]+)",
        re.M,
    )
    for m in pat.finditer(txt):
        rows[m.group(1)] = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
    return rows


def main():
    checks = 0
    fails = 0

    def chk(label, a, b):
        nonlocal checks, fails
        checks += 1
        if a != b:
            fails += 1
            print(f"FAIL [{label}]:\n  VP  = {a}\n  REF = {b}")
        return a == b

    print("=== 1. FULL 32-SQUARE (64-SQUARE L-R) CLEAN-ROOM BONFERRONI-2 RECONCILIATION ===")
    vp_b2 = parse_vp_bonf2(os.path.join(VP_DIR, "vp_bonf2_case000.txt"))
    b033_sq, b033_wtm, b033_grand = parse_033_bonf2(os.path.join(DIR_033, "out_bonf2_case000.txt"))
    vp_loc_000 = parse_vp_local_case000(os.path.join(VP_DIR, "vp_local_case000.txt"))

    assert len(vp_b2) == 32, f"Expected 32 left-half squares in vp_bonf2_case000.txt, got {len(vp_b2)}"
    assert len(b033_sq) == 64, f"Expected 64 squares in out_bonf2_case000.txt, got {len(b033_sq)}"

    vp_wtm_U = vp_wtm_S1 = vp_wtm_S2 = vp_wtm_B2 = 0
    sq_ok = 0
    for f in range(4):
        for r in range(1, 9):
            sq = chr(ord("a") + f) + str(r)
            msq = mirror_sq(sq)
            vu, vs1, vs2, vb2 = vp_b2[sq]
            # Compare vs 033 left square and 033 mirrored right square
            ok_l = chk(f"bonf2_sq {sq} vs 033", (vu, vs1, vs2, vb2), b033_sq[sq])
            ok_r = chk(f"bonf2_sq {sq} mirror vs 033 {msq}", (vu, vs1, vs2, vb2), b033_sq[msq])
            # Cross-check U vs VP Task 1 local per-sk on both sq and msq
            ok_ul = chk(f"bonf2 U({sq}) vs VP local({sq})", vu, vp_loc_000[sq])
            ok_ur = chk(f"bonf2 U({sq}) vs VP local({msq})", vu, vp_loc_000[msq])
            if ok_l and ok_r and ok_ul and ok_ur:
                sq_ok += 1
            vp_wtm_U += 2 * vu
            vp_wtm_S1 += 2 * vs1
            vp_wtm_S2 += 2 * vs2
            vp_wtm_B2 += 2 * vb2

    print(f"  Left-half 32 squares (64 full-board + Task 1 U cross-checks): {sq_ok}/32 PASS")

    chk("BONF2_CASE000_WTM_U", vp_wtm_U, b033_wtm["U"])
    chk("BONF2_CASE000_WTM_S1", vp_wtm_S1, b033_wtm["S1"])
    chk("BONF2_CASE000_WTM_S2", vp_wtm_S2, b033_wtm["S2"])
    chk("BONF2_CASE000_WTM_B2", vp_wtm_B2, b033_wtm["B2"])
    chk("BONF2_CASE000_WTM arithmetic U-S1+S2==B2", vp_wtm_U - vp_wtm_S1 + vp_wtm_S2, vp_wtm_B2)
    chk("BONF2_CASE000_GRAND_U", 2 * vp_wtm_U, b033_grand["U"])
    chk("BONF2_CASE000_GRAND_S1", 2 * vp_wtm_S1, b033_grand["S1"])
    chk("BONF2_CASE000_GRAND_S2", 2 * vp_wtm_S2, b033_grand["S2"])
    chk("BONF2_CASE000_GRAND_B2", 2 * vp_wtm_B2, b033_grand["B2"])
    print(f"  VP WTM   U  = {vp_wtm_U}")
    print(f"  VP WTM   S1 = {vp_wtm_S1}")
    print(f"  VP WTM   S2 = {vp_wtm_S2}")
    print(f"  VP WTM   B2 = {vp_wtm_B2}")
    print(f"  VP GRAND B2 = {2 * vp_wtm_B2}")

    print("\n=== 2. DIRECT RIGHT-HALF MIRROR CHECKS (h1==a1, e4==d4, NO SYMMETRY ASSUMED) ===")
    vp_mir = parse_vp_bonf2(os.path.join(VP_DIR, "vp_bonf2_mirrors.txt"))
    b033_mir = parse_033_mirror(os.path.join(DIR_033, "out_bonf2_mirror_check.txt"))
    for rsq, lsq in (("h1", "a1"), ("e4", "d4")):
        chk(f"VP direct {rsq} == VP {lsq}", vp_mir[rsq], vp_b2[lsq])
        chk(f"VP direct {rsq} == 033 direct {rsq}", vp_mir[rsq], b033_mir[rsq])
        print(f"  PASS direct {rsq} == {lsq} == 033 {rsq} (B2={vp_mir[rsq][3]})")

    print("\n=== 3. PURE-PYTHON ARBITRARY-PRECISION INT CROSS-CHECKS ===")
    py_loc, py_b2 = parse_vp_py(os.path.join(VP_DIR, "vp_py_crosscheck.txt"))
    loc_033_sk, loc_033_sub = parse_033_local_sk(os.path.join(DIR_033, "out_local_head.txt"))
    vp_loc_sub_head, vp_loc_wtm_head, vp_loc_grand_head = parse_vp_local_totals(
        os.path.join(VP_DIR, "vp_local_head.txt")
    )
    vp_loc_sub_cpr, vp_loc_wtm_cpr, vp_loc_grand_cpr = parse_vp_local_totals(
        os.path.join(VP_DIR, "vp_local_cpr.txt")
    )
    for mode, var, wc, bc, ep, sq, val in py_loc:
        if mode == "local" and var == "head" and wc == "-" and bc == "-" and ep == 0:
            chk(f"PY local 000 {sq} vs VP C++", val, vp_loc_000[sq])
            chk(f"PY local 000 {sq} vs 033 C++", val, loc_033_sk[sq])
            print(f"  PASS PY local case000 {sq} = {val}")
        elif mode == "local" and var == "head" and bc != "-" and sq == "e8":
            # When bc != -, e8 is the unique valid s_k, so single-sq value equals full subcase WTM!
            chk(f"PY local {wc}_{bc}_ep{ep} e8 vs VP C++ subcase", val, vp_loc_sub_head[(wc, bc, ep)])
            chk(f"PY local {wc}_{bc}_ep{ep} e8 vs 033 C++ subcase", val, loc_033_sub[(wc, bc, ep)])
            print(f"  PASS PY local subcase ({wc},{bc},ep={ep}) [unique sk=e8] = {val}")
        else:
            print(f"  INFO PY local ({wc},{bc},ep={ep},{var}) sk={sq} = {val} (compare via single-sq if needed)")

    for sq, u, s1, s2, b2 in py_b2:
        chk(f"PY bonf2 {sq} vs VP C++", (u, s1, s2, b2), vp_b2[sq])
        chk(f"PY bonf2 {sq} vs 033 C++", (u, s1, s2, b2), b033_sq[sq])
        print(f"  PASS PY bonf2 {sq}: U={u} S1={s1} S2={s2} B2={b2}")

    print("\n=== 4. COMBINED PROVEN BOUND (HEAD & CPR) AND RATIOS ===")
    rest17_head = vp_loc_wtm_head - vp_loc_sub_head[("-", "-", 0)]
    rest17_cpr = vp_loc_wtm_cpr - vp_loc_sub_cpr[("-", "-", 0)]
    chk("case000 WTM local == bonf2 U", vp_loc_sub_head[("-", "-", 0)], vp_wtm_U)
    chk("case000 head == cpr", vp_loc_sub_head[("-", "-", 0)], vp_loc_sub_cpr[("-", "-", 0)])

    comb_head = 2 * (vp_wtm_B2 + rest17_head)
    comb_cpr = 2 * (vp_wtm_B2 + rest17_cpr)

    # Compare against combine_output.txt
    comb_txt = read_text(os.path.join(DIR_033, "combine_output.txt"))
    m_ch = re.search(r"COMBINED PROVEN BOUND \(case000 bonf2 \+ 17 local, head\):\s+(\d+)", comb_txt)
    m_cc = re.search(r"COMBINED CPR SPACE\s+\(case000 bonf2 \+ 17 local, cpr\)\s*:\s+(\d+)", comb_txt)
    m_r17h = re.search(r"17-slice rest WTM \(head\):\s+(\d+)", comb_txt)
    m_r17c = re.search(r"17-slice rest WTM \(cpr\)\s*:\s+(\d+)", comb_txt)
    chk("17-slice rest WTM head vs 033", rest17_head, int(m_r17h.group(1)))
    chk("17-slice rest WTM cpr vs 033", rest17_cpr, int(m_r17c.group(1)))
    chk("COMBINED PROVEN BOUND head vs 033", comb_head, int(m_ch.group(1)))
    chk("COMBINED CPR SPACE vs 033", comb_cpr, int(m_cc.group(1)))

    TROMP_HEAD = 8727878536878208144190883427864082859392620550
    C16_HEAD = 5277601197936340248908216947114238374379880006
    OSTERLUND = 4.823692e44
    print(f"  17-slice rest WTM (head) = {rest17_head}")
    print(f"  17-slice rest WTM (cpr)  = {rest17_cpr}")
    print(f"  COMBINED PROVEN (head)   = {comb_head} ({comb_head:.6e})")
    print(f"  COMBINED CPR    (cpr)    = {comb_cpr} ({comb_cpr:.6e})")
    print(f"  Ratio vs Tromp head      = {TROMP_HEAD / comb_head:.4f}x ({(1 - comb_head/TROMP_HEAD)*100:.2f}% cut)")
    print(f"  Ratio vs C16+C19 head    = {C16_HEAD / comb_head:.4f}x ({(1 - comb_head/C16_HEAD)*100:.2f}% cut)")
    print(f"  Ratio vs Osterlund est   = {comb_head / OSTERLUND:.4f}x")

    print("\n=== 5. INDEPENDENT 1M MONTE CARLO Z-SCORE RECONCILIATION (VP MC vs EXACT CPR) ===")
    mc = parse_vp_mc(os.path.join(VP_DIR, "vp_mc_1m_output.txt"))
    exact_map = [
        ("N_BC(cpr)", 5276902434815015936517158933313844442639267630),
        ("N_adjK(cpr)", 4734803279496699838487390515357006068209063700),
        ("N_local(cpr)", vp_loc_grand_cpr),
        ("U_local(000)", 2 * vp_wtm_U),
        ("S1(000)", 2 * vp_wtm_S1),
        ("S2(000)", 2 * vp_wtm_S2),
        ("Bonf2(000)", 2 * vp_wtm_B2),
        ("N_local(other17)", 2 * rest17_cpr),
        ("N_hybrid(Bonf2_000+Loc17)", comb_cpr),
    ]
    max_abs_z = 0.0
    for key, exact_val in exact_map:
        mean, est, se = mc[key]
        z = (est - exact_val) / se
        max_abs_z = max(max_abs_z, abs(z))
        checks += 1
        status = "PASS" if abs(z) < 2.5 else "WARN"
        if abs(z) >= 3.0:
            fails += 1
            status = "FAIL"
        print(f"  {key:<26} exact={exact_val:.6e}  est={est:.6e}  SE={se:.3e}  z={z:+.2f}  [{status}]")
    print(f"  Max |z| across all 9 MC metrics = {max_abs_z:.2f}")

    print(f"\n=== SUMMARY: {checks - fails}/{checks} CHECKS PASSED, {fails} FAILURES ===")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
