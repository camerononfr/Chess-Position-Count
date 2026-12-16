"""
V-P Adversarial Audit Script for experiments/033-local-bonf2-bound/
Verifies:
  1. SHA-256 checksums & exact byte sizes of all 16 files listed in 033/README.md §7.
  2. Zero .exe / compiled binaries in 033/ and P-side2-bounds/.
  3. Priority hygiene (SetPriorityClass) in all .cpp and .py files of 033/.
  4. Exact arithmetic verification of every numeric bound in 033/soundness_proof.md §5.
  5. Exact match between 033/mc_and_legal_audit_output.txt and V-P's independent 1M MC & 116,173 legal audit.
"""
import ctypes
import hashlib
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


def main():
    checks = 0
    fails = 0

    def chk(label, cond, detail=""):
        nonlocal checks, fails
        checks += 1
        if not cond:
            fails += 1
            print(f"FAIL [{label}] {detail}")
        else:
            print(f"  PASS [{label}] {detail}")

    print("=== 1. SHA-256 & BYTE-SIZE MANIFEST VERIFICATION (033/README.md §7) ===")
    readme = read_text(os.path.join(DIR_033, "README.md"))
    pat = re.compile(r"\|\s*`([^`]+)`\s*\|\s*`([0-9,]+)`\s*\|\s*`([0-9a-f]{64})`\s*\|")
    entries = pat.findall(readme)
    chk("Manifest entry count == 16", len(entries) == 16, f"found {len(entries)}")
    manifest_files = set()
    for fname, sz_str, sha_ref in entries:
        manifest_files.add(fname)
        fpath = os.path.join(DIR_033, fname)
        data = open(fpath, "rb").read()
        actual_sz = len(data)
        expected_sz = int(sz_str.replace(",", ""))
        actual_sha = hashlib.sha256(data).hexdigest()
        chk(
            f"SHA256+size {fname}",
            actual_sz == expected_sz and actual_sha == sha_ref,
            f"bytes={actual_sz} sha={actual_sha[:12]}...",
        )

    actual_dir_files = set(os.listdir(DIR_033))
    extra = actual_dir_files - manifest_files - {"README.md"}
    chk("No unlisted files in 033/", len(extra) == 0, f"extra={sorted(extra)}")

    print("\n=== 2. ZERO-BINARY HYGIENE CHECK ===")
    bad_ext = (".exe", ".dll", ".obj", ".o", ".pdb")
    bad_033 = [f for f in os.listdir(DIR_033) if f.lower().endswith(bad_ext)]
    bad_vp = [f for f in os.listdir(VP_DIR) if f.lower().endswith(bad_ext)]
    chk("Zero binaries in 033/", len(bad_033) == 0, f"found={bad_033}")
    chk("Zero binaries in P-side2-bounds/", len(bad_vp) == 0, f"found={bad_vp}")

    print("\n=== 3. PRIORITY HYGIENE IN ALL 033 CODE FILES ===")
    for fname in sorted(actual_dir_files):
        if fname.endswith(".cpp"):
            src = read_text(os.path.join(DIR_033, fname))
            ok = "SetPriorityClass" in src and "BELOW_NORMAL_PRIORITY_CLASS" in src
            chk(f"BELOW_NORMAL in {fname}", ok)
        elif fname.endswith(".py"):
            src = read_text(os.path.join(DIR_033, fname))
            ok = "SetPriorityClass" in src and ("0x00004000" in src or "BELOW_NORMAL" in src)
            chk(f"BELOW_NORMAL in {fname}", ok)

    print("\n=== 4. SOUNDNESS_PROOF.MD §5 EXACT OVERFLOW-BOUND VERIFICATION ===")
    # 1. Binomial & Factorial
    b64_32 = math.comb(64, 32)
    f20 = math.factorial(20)
    chk("C(64,32) < 2^61", b64_32 < (1 << 61), f"C(64,32)={b64_32}")
    chk("20! < 2^62", f20 < (1 << 62), f"20!={f20}")

    # 2. 8-file Pawn DP max single-(wp,bp,opp) and total sum over all (wp,bp,opp)
    max_single = 0
    total_all = 0
    for opp in range(9):
        c_opp = math.comb(8, opp) * (15 ** opp)
        rem = 48 - 2 * opp
        for wp in range(opp, 9):
            fw = wp - opp
            for bp in range(opp, 9):
                fb = bp - opp
                if fw + fb <= rem:
                    v = c_opp * math.comb(rem, fw) * math.comb(rem - fw, fb)
                    if v > max_single:
                        max_single = v
                    total_all += v
    chk(
        "Pawn DP max single == 122,773,081,626,795,600 < 2^57",
        max_single == 122773081626795600 and max_single < (1 << 57),
        f"computed={max_single:,}",
    )
    chk(
        "Pawn DP sum all == 508,086,987,324,117,942 < 2^59",
        total_all == 508086987324117942 and total_all < (1 << 59),
        f"computed={total_all:,}",
    )

    # 3. Black collapsed beta bound: 3^13 * C(64, 13)
    beta_bound = (3 ** 13) * math.comb(64, 13)
    chk(
        "beta bound 3^13*C(64,13) == 20,944,396,152,081,404,352 < 2^65",
        beta_bound == 20944396152081404352 and beta_bound < (1 << 65),
        f"computed={beta_bound:,}",
    )

    # 4. 28 * 5.28e45 < 2^157 << 2^256
    c16_head = 5277601197936340248908216947114238374379880006
    chk("28 * C16_head < 2^157", 28 * c16_head < (1 << 157), f"bits={(28*c16_head).bit_length()}")

    print("\n=== 5. CROSS-CHECK 033 MC & LEGAL AUDIT VS V-P INDEPENDENT RUNS ===")
    mc_033 = read_text(os.path.join(DIR_033, "mc_and_legal_audit_output.txt"))
    mc_vp = read_text(os.path.join(VP_DIR, "vp_mc_1m_output.txt"))
    leg_vp = read_text(os.path.join(VP_DIR, "vp_legal_116k_output.txt"))

    pairs = [
        ("N_bc_cpr", "N_BC(cpr)"),
        ("N_adjk_cpr", "N_adjK(cpr)"),
        ("N_local_cpr", "N_local(cpr)"),
        ("N_local_000", "U_local(000)"),
        ("S1_000", "S1(000)"),
        ("S2_000", "S2(000)"),
        ("B2_000", "Bonf2(000)"),
        ("N_bonf2_000_comb", "N_hybrid(Bonf2_000+Loc17)"),
        ("S1_all_cpr", "S1(cpr,all)"),
        ("S2_all_cpr", "S2(cpr,all)"),
        ("N_bonf2_all_cpr", "N_bonf2(cpr,all)"),
    ]
    for k033, kvp in pairs:
        m1 = re.search(rf"{re.escape(k033)}\s+est=\s*([0-9.eE+-]+)\s+SE=\s*([0-9.eE+-]+)", mc_033)
        m2 = re.search(rf"{re.escape(kvp)}\s+mean=\s*[0-9.eE+-]+\s+est=\s*([0-9.eE+-]+)\s+SE=\s*([0-9.eE+-]+)", mc_vp)
        assert m1 and m2, f"Missing MC row {k033}/{kvp}"
        est1, se1 = float(m1.group(1)), float(m1.group(2))
        est2, se2 = float(m2.group(1)), float(m2.group(2))
        # Printed to 6 sig figs for est, 3-4 for SE
        ok = (abs(est1 - est2) / est1 < 1e-6) and (abs(se1 - se2) / se1 < 5e-4)
        chk(f"1M MC {k033} == VP {kvp}", ok, f"033={est1:.6e} VP={est2:.6e}")

    chk(
        "Legal 116,173 subtotal == 0 failures in both 033 & VP",
        ("n=116173, total failures=0" in mc_033)
        and ("TOTAL: n=116173  fail_BC=0  fail_adjK=0  fail_local=0  fail_far=0" in leg_vp),
    )

    print(f"\n=== AUDIT SUMMARY: {checks - fails}/{checks} CHECKS PASSED, {fails} FAILURES ===")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
