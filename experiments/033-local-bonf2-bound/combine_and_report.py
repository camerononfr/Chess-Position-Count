"""Exact integer reconciliation, combination, and summary tables for Tasks 1 & 2.

Reads all saved exact integer logs from bounds_counter.exe (out_bc_*, out_adjk_*,
out_local_*, out_bonf2_case000.txt, and optionally out_bonf2_noep.txt / out_bonf2_all_*),
verifies every internal sum and cross-file consistency to the last digit using Python
arbitrary-precision int, and outputs exact combined bounds + MC command arguments.
"""
import ctypes
import os
import sys

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

DIR = os.path.dirname(os.path.abspath(__file__))

N_TROMP_HEAD = 8727878536878208144190883427864082859392620550
N_TROMP_CPR = 8726713169886222032347729969256422370854716254
N_BC_HEAD = 5277601197936340248908216947114238374379880006
N_BC_CPR = 5276902434815015936517158933313844442639267630


def parse_task1(path):
    sub = {}
    c18 = {}
    sk = {}
    wtm = grand = None
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == "SUBCASE":
                sub[(p[1], p[2], p[3])] = int(p[4])
            elif p[0] == "CASE18":
                c18[p[1]] = int(p[2])
            elif p[0] == "SK" and p[1] == "case000":
                sk[p[2]] = int(p[3])
            elif p[0] == "WTM_TOTAL":
                wtm = int(p[1])
            elif p[0] == "GRAND_TOTAL":
                grand = int(p[1])
    assert len(sub) == 32, f"{path}: expected 32 subcases, got {len(sub)}"
    assert len(c18) == 18, f"{path}: expected 18 cases, got {len(c18)}"
    assert sum(sub.values()) == wtm, f"{path}: subcase sum != WTM"
    assert sum(c18.values()) == wtm, f"{path}: case18 sum != WTM"
    assert 2 * wtm == grand, f"{path}: 2*WTM != GRAND"
    if sk:
        assert len(sk) == 64 and sum(sk.values()) == sub[("-", "-", "noEP")], f"{path}: sk sum fail"
    return {"sub": sub, "c18": c18, "sk": sk, "wtm": wtm, "grand": grand}


def parse_bonf2(path):
    sub = {}
    sk = {}
    wtm_u = wtm_s1 = wtm_s2 = wtm_b2 = None
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == "BONF2_SK":
                sq = p[1]
                kv = dict(tok.split("=") for tok in p[2:])
                u, s1, s2, b2 = int(kv["U"]), int(kv["S1"]), int(kv["S2"]), int(kv["B2"])
                assert u - s1 + s2 == b2
                sk[sq] = (u, s1, s2, b2)
            elif p[0] == "BONF2_SUBCASE":
                wc, bc, ep = p[1], p[2], p[3]
                kv = dict(tok.split("=") for tok in p[4:])
                u, s1, s2, b2 = int(kv["U"]), int(kv["S1"]), int(kv["S2"]), int(kv["B2"])
                assert u - s1 + s2 == b2
                sub[(wc, bc, ep)] = (u, s1, s2, b2)
            elif p[0] == "WTM_U":
                wtm_u = int(p[1])
            elif p[0] == "WTM_S1":
                wtm_s1 = int(p[1])
            elif p[0] == "WTM_S2":
                wtm_s2 = int(p[1])
            elif p[0] == "WTM_B2":
                wtm_b2 = int(p[1])
    assert wtm_u - wtm_s1 + wtm_s2 == wtm_b2
    assert sum(v[0] for v in sub.values()) == wtm_u
    assert sum(v[1] for v in sub.values()) == wtm_s1
    assert sum(v[2] for v in sub.values()) == wtm_s2
    if sk:
        assert len(sk) == 64
        u0, s10, s20, b20 = sub[("-", "-", "noEP")]
        assert sum(v[0] for v in sk.values()) == u0
        assert sum(v[1] for v in sk.values()) == s10
        assert sum(v[2] for v in sk.values()) == s20
        assert sum(v[3] for v in sk.values()) == b20
    return {"sub": sub, "sk": sk, "wtm_u": wtm_u, "wtm_s1": wtm_s1, "wtm_s2": wtm_s2, "wtm_b2": wtm_b2}


def main():
    bc_h = parse_task1(os.path.join(DIR, "out_bc_head.txt"))
    bc_c = parse_task1(os.path.join(DIR, "out_bc_cpr.txt"))
    assert bc_h["grand"] == N_BC_HEAD
    assert bc_c["grand"] == N_BC_CPR

    adj_h = parse_task1(os.path.join(DIR, "out_adjk_head.txt"))
    adj_c = parse_task1(os.path.join(DIR, "out_adjk_cpr.txt"))
    loc_h = parse_task1(os.path.join(DIR, "out_local_head.txt"))
    loc_c = parse_task1(os.path.join(DIR, "out_local_cpr.txt"))

    # Verify noEP identity between head and cpr
    for d_h, d_c in [(bc_h, bc_c), (adj_h, adj_c), (loc_h, loc_c)]:
        for k, v in d_h["sub"].items():
            if k[2] == "noEP":
                assert d_c["sub"][k] == v, f"noEP head != cpr on {k}"

    print("=== EXACT TASK 1 SUMMARY (ALL 32 SUBCASES / 18 CASES RECONCILED) ===")
    for name, val, base in [
        ("Tromp (head)", N_TROMP_HEAD, N_TROMP_HEAD),
        ("BC (head, C16+C19)", bc_h["grand"], N_BC_HEAD),
        ("BC (cpr)", bc_c["grand"], N_BC_CPR),
        ("BC + adjK (head)", adj_h["grand"], N_BC_HEAD),
        ("BC + adjK (cpr)", adj_c["grand"], N_BC_CPR),
        ("BC + adjK + local (head)", loc_h["grand"], N_BC_HEAD),
        ("BC + adjK + local (cpr)", loc_c["grand"], N_BC_CPR),
    ]:
        print(f"  {name:28s}: {val} ({val:.6e})  ratio_BC={val/base:.6f}  ratio_Tromp={val/N_TROMP_HEAD:.6f}")

    p000 = os.path.join(DIR, "out_bonf2_case000.txt")
    if os.path.exists(p000):
        b000 = parse_bonf2(p000)
        # Verify exact U(sk) match between Task 1 local and Task 2 bonf2 on all 64 squares!
        for sq, (u, s1, s2, b2) in b000["sk"].items():
            assert u == loc_h["sk"][sq], f"U mismatch on {sq}: {u} != {loc_h['sk'][sq]}"
        assert b000["wtm_u"] == loc_h["sub"][("-", "-", "noEP")]

        rest_h = loc_h["wtm"] - loc_h["sub"][("-", "-", "noEP")]
        rest_c = loc_c["wtm"] - loc_c["sub"][("-", "-", "noEP")]
        comb_000_h = 2 * (b000["wtm_b2"] + rest_h)
        comb_000_c = 2 * (b000["wtm_b2"] + rest_c)
        print("\n=== EXACT TASK 2 (BONFERRONI-2 ON CASE 000 + TASK 1 ON 17 CASTLING/EP SLICES) ===")
        print(f"  case000 WTM U  : {b000['wtm_u']}  (2*WTM = {2*b000['wtm_u']})")
        print(f"  case000 WTM S1 : {b000['wtm_s1']}  (2*WTM = {2*b000['wtm_s1']})")
        print(f"  case000 WTM S2 : {b000['wtm_s2']}  (2*WTM = {2*b000['wtm_s2']})")
        print(f"  case000 WTM B2 : {b000['wtm_b2']}  (2*WTM = {2*b000['wtm_b2']})")
        print(f"  17-slice rest WTM (head): {rest_h}")
        print(f"  17-slice rest WTM (cpr) : {rest_c}")
        print(f"  COMBINED PROVEN BOUND (case000 bonf2 + 17 local, head): {comb_000_h} ({comb_000_h:.6e})")
        print(f"    vs Tromp head ({N_TROMP_HEAD:.6e}): {N_TROMP_HEAD/comb_000_h:.4f}x lower ({100*(1-comb_000_h/N_TROMP_HEAD):.2f}% cut)")
        print(f"    vs C16+C19    ({N_BC_HEAD:.6e}): {N_BC_HEAD/comb_000_h:.4f}x lower ({100*(1-comb_000_h/N_BC_HEAD):.2f}% cut)")
        print(f"  COMBINED CPR SPACE    (case000 bonf2 + 17 local, cpr) : {comb_000_c} ({comb_000_c:.6e})")

    pnoep = os.path.join(DIR, "out_bonf2_noep.txt")
    if os.path.exists(pnoep):
        bnoep = parse_bonf2(pnoep)
        # Verify exact match on all 16 noEP subcases with Task 1 local
        for k, (u, s1, s2, b2) in bnoep["sub"].items():
            assert k[2] == "noEP"
            assert u == loc_h["sub"][k], f"noEP U mismatch on {k}"
        if os.path.exists(p000):
            assert bnoep["sub"][("-", "-", "noEP")] == b000["sub"][("-", "-", "noEP")]
        ep_rest_h = sum(v for k, v in loc_h["sub"].items() if k[2] == "EP")
        ep_rest_c = sum(v for k, v in loc_c["sub"].items() if k[2] == "EP")
        comb_noep_h = 2 * (bnoep["wtm_b2"] + ep_rest_h)
        comb_noep_c = 2 * (bnoep["wtm_b2"] + ep_rest_c)
        print("\n=== EXACT TASK 2 EXTENDED (BONFERRONI-2 ON ALL 16 NO-EP SLICES + TASK 1 ON EP) ===")
        print(f"  noEP WTM U  : {bnoep['wtm_u']}  (2*WTM = {2*bnoep['wtm_u']})")
        print(f"  noEP WTM S1 : {bnoep['wtm_s1']}  (2*WTM = {2*bnoep['wtm_s1']})")
        print(f"  noEP WTM S2 : {bnoep['wtm_s2']}  (2*WTM = {2*bnoep['wtm_s2']})")
        print(f"  noEP WTM B2 : {bnoep['wtm_b2']}  (2*WTM = {2*bnoep['wtm_b2']})")
        print(f"  EP-only rest WTM (head): {ep_rest_h}")
        print(f"  EP-only rest WTM (cpr) : {ep_rest_c}")
        print(f"  COMBINED PROVEN BOUND (all 16 noEP bonf2 + EP local, head): {comb_noep_h} ({comb_noep_h:.6e})")
        print(f"    vs Tromp head ({N_TROMP_HEAD:.6e}): {N_TROMP_HEAD/comb_noep_h:.4f}x lower ({100*(1-comb_noep_h/N_TROMP_HEAD):.2f}% cut)")
        print(f"    vs C16+C19    ({N_BC_HEAD:.6e}): {N_BC_HEAD/comb_noep_h:.4f}x lower ({100*(1-comb_noep_h/N_BC_HEAD):.2f}% cut)")
        print(f"  COMBINED CPR SPACE    (all 16 noEP bonf2 + EP local, cpr) : {comb_noep_c} ({comb_noep_c:.6e})")

    print("\nALL EXACT INTEGER RECONCILIATIONS PASSED!")


if __name__ == "__main__":
    main()
