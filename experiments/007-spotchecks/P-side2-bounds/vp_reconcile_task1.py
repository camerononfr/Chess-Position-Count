"""V-P Task 1 Full Programmatic Reconciliation:
Compares V-P clean-room IE outputs (vp_{bc,adjk,local}_{head,cpr}.txt) against
@bounds outputs (experiments/033-local-bonf2-bound/out_{bc,adjk,local}_{head,cpr}.txt)
and C16 baseline (experiments/015-bishop-colour-count/count_output_colour_{head,cpr}.txt).
Checks every single subcase (192), case18 (108), per-s_k (128), and grand total (6)
for exact digit-for-digit identity, plus 1M Monte Carlo z-scores.
"""
import ctypes
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

import re

VP_DIR = "experiments/007-spotchecks/P-side2-bounds"
B_DIR = "experiments/033-local-bonf2-bound"
C16_DIR = "experiments/015-bishop-colour-count"


def open_text(path):
    with open(path, "rb") as fb:
        head = fb.read(2)
    enc = "utf-16" if head in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    return open(path, "r", encoding=enc)


def parse_vp(path):
    sub = {}
    c18 = {}
    sk = {}
    wtm = tot = None
    with open_text(path) as f:
        for line in f:
            line = line.strip()
            m = re.match(r"^sk=([a-h][1-8]) \(=([a-h][1-8])\): (\d+)$", line)
            if m:
                sk[m.group(1)] = int(m.group(3))
                sk[m.group(2)] = int(m.group(3))
                continue
            m = re.match(r"^([-KQ]+)_([-kq]+)\s+noEP=(\d+)\s+EP=(\d+)$", line)
            if m:
                wc, bc = m.group(1), m.group(2)
                sub[(wc, bc, "noEP")] = int(m.group(3))
                sub[(wc, bc, "EP")] = int(m.group(4))
                continue
            m = re.match(r"^fixwr=(\d+) fixbr=(\d+) ep=(\d+)\s+(\d+)$", line)
            if m:
                c18[f"{m.group(1)}{m.group(2)}{m.group(3)}"] = int(m.group(4))
                continue
            if line.startswith("WTM_TOTAL="):
                wtm = int(line.split("=")[1].split()[0])
            elif line.startswith("GRAND_TOTAL="):
                tot = int(line.split("=")[1].split()[0])
    return sub, c18, sk, wtm, tot


def parse_bounds(path):
    sub = {}
    c18 = {}
    sk = {}
    wtm = tot = None
    with open_text(path) as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "SK" and parts[1] == "case000":
                sk[parts[2]] = int(parts[3])
            elif parts[0] == "SUBCASE":
                sub[(parts[1], parts[2], parts[3])] = int(parts[4])
            elif parts[0] == "CASE18":
                c18[parts[1]] = int(parts[2])
            elif parts[0] == "WTM_TOTAL":
                wtm = int(parts[1])
            elif parts[0] == "GRAND_TOTAL":
                tot = int(parts[1])
    return sub, c18, sk, wtm, tot


def parse_c16(path):
    sub = {}
    tot = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            m = re.search(r"total=(\d+)", line)
            if m:
                tot = int(m.group(1))
                continue
            parts = line.split()
            if len(parts) == 6 and parts[2] == "noEP" and parts[4] == "EP":
                sub[(parts[0], parts[1], "noEP")] = int(parts[3])
                sub[(parts[0], parts[1], "EP")] = int(parts[5])
    return sub, tot


print("=== V-P vs @bounds Task 1 Full Digit-for-Digit Reconciliation ===")
total_checks = 0
total_mismatches = 0

for mode in ("bc", "adjk", "local"):
    for var in ("head", "cpr"):
        vp_sub, vp_c18, vp_sk, vp_wtm, vp_tot = parse_vp(f"{VP_DIR}/vp_{mode}_{var}.txt")
        b_sub, b_c18, b_sk, b_wtm, b_tot = parse_bounds(f"{B_DIR}/out_{mode}_{var}.txt")

        assert len(vp_sub) == 32 and len(b_sub) == 32, (len(vp_sub), len(b_sub))
        assert len(vp_c18) == 18 and len(b_c18) == 18

        sub_mis = sum(1 for k in vp_sub if vp_sub[k] != b_sub[k])
        c18_mis = sum(1 for k in vp_c18 if vp_c18[k] != b_c18[k])
        wtm_mis = int(vp_wtm != b_wtm)
        tot_mis = int(vp_tot != b_tot)
        sk_checked = 0
        sk_mis = 0
        if vp_sk and b_sk:
            assert len(vp_sk) == 64 and len(b_sk) == 64
            sk_checked = 64
            sk_mis = sum(1 for k in vp_sk if vp_sk[k] != b_sk[k])

        # Internal sum checks
        assert sum(vp_sub.values()) == vp_wtm
        assert sum(vp_c18.values()) == vp_wtm
        assert 2 * vp_wtm == vp_tot

        c16_msg = ""
        if mode == "bc":
            c16_sub, c16_tot = parse_c16(f"{C16_DIR}/count_output_colour_{var}.txt")
            c16_mis = sum(1 for k in c16_sub if c16_sub[k] != vp_sub[k]) + int(c16_tot != vp_tot)
            c16_msg = f" | vs C16: 33/33 ({c16_mis} mis)"
            total_checks += 33
            total_mismatches += c16_mis

        nchk = 32 + 18 + 2 + sk_checked
        nmis = sub_mis + c18_mis + wtm_mis + tot_mis + sk_mis
        total_checks += nchk
        total_mismatches += nmis
        print(f"  {mode:5s} {var:4s}: total={vp_tot} | sub32={32-sub_mis}/32 case18={18-c18_mis}/18 "
              f"sk={sk_checked-sk_mis}/{sk_checked} tot={2-wtm_mis-tot_mis}/2{c16_msg}")

print(f"\nTASK 1 RECONCILIATION SUMMARY: {total_checks - total_mismatches}/{total_checks} EXACT MATCHES ({total_mismatches} mismatches)")
assert total_mismatches == 0

# MC z-score check for Task 1 (cpr exact vs V-P 1M MC in vp_mc_1m_output.txt)
mc_est = {
    "N_BC(cpr)":        (5.269506e45, 4.2790e42, 5276902434815015936517158933313844442639267630),
    "N_adjK(cpr)":      (4.727684e45, 4.3578e42, 4734803279496699838487390515357006068209063700),
    "N_local(cpr)":     (2.025841e45, 3.6897e42, 2030206093365164933341088805820901679608775234),
    "U_local(000)":     (2.002751e45, 3.6748e42, 2 * 1003792959117499497433743979742317072459418008),
    "N_local(other17)": (2.309001e43, 4.4906e41, 2030206093365164933341088805820901679608775234 - 2 * 1003792959117499497433743979742317072459418008),
}
print("\n=== Task 1 Monte Carlo z-scores (V-P 1M sortedRnd1mFENs vs Exact cpr) ===")
for name, (est, se, exact) in mc_est.items():
    z = (est - float(exact)) / se
    print(f"  {name:18s}: MC={est:.6e} +/- {se:.3e} | Exact={float(exact):.6e} | z={z:+.2f} SE")
