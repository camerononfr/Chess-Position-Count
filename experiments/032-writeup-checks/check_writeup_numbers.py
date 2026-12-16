"""Read-only arithmetic and text consistency verification for notes/writeup-draft.md.
Verifies all exact integers, ratios, sums, CI percentages, and verbatim quotes cited
from CLAIMS.md and primary local sources (external/texel/doc/numlegal.md,
experiments/028-side-research/upstream_github_20261206.txt, experiments/022, 023, 025).
"""
import math
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DRAFT_PATH = os.path.join(ROOT, "notes", "writeup-draft.md")
GH_LOG_PATH = os.path.join(ROOT, "experiments", "028-side-research", "upstream_github_20261206.txt")

with open(DRAFT_PATH, encoding="utf-8") as f:
    draft = f.read()

# 1. Exact upper-bound integers (C6, C16, C19, literature.md)
N_CPR       = 8726713169886222032347729969256422370854716254
N_HEAD      = 8727878536878208144190883427864082859392620550
DELTA_N     = 1165366991986111843153458607660488537904296
N_BC_CPR    = 5276902434815015936517158933313844442639267630
N_BC_HEAD   = 5277601197936340248908216947114238374379880006
N_TROMP_WEB = 7728772977965919677164873487685453137329736522

assert N_HEAD - N_CPR == DELTA_N, "DELTA_N mismatch"
print("=== 1. Upper Bounds (C6, C16, C19) ===")
print(f"N_HEAD - N_CPR == DELTA_N: OK ({DELTA_N})")
print(f"DELTA_N / N_CPR       = +{100.0 * DELTA_N / N_CPR:.6f}%")
print(f"N_CPR / N_HEAD        = {N_CPR / N_HEAD:.6f}")
print(f"N_TROMP_WEB / N_HEAD  = {N_TROMP_WEB / N_HEAD:.6f}")
print(f"N_BC_CPR / N_HEAD     = {N_BC_CPR / N_HEAD:.6f} (vs cpr: {N_BC_CPR / N_CPR:.6f})")
print(f"N_BC_HEAD / N_HEAD    = {N_BC_HEAD / N_HEAD:.6f} (reduction = {100.0*(1-N_BC_HEAD/N_HEAD):.2f}%)")
print(f"N_BC_HEAD / N_TROMP_WEB = {N_BC_HEAD / N_TROMP_WEB:.6f} (reduction = {100.0*(1-N_BC_HEAD/N_TROMP_WEB):.2f}%)")
print(f"log2(N_BC_HEAD) = {math.log2(N_BC_HEAD):.3f}, log10(N_BC_HEAD) = {math.log10(N_BC_HEAD):.4f}")
print(f"N_BC_HEAD / 4.823692e44 = {N_BC_HEAD / 4.823692e44:.2f}x; N_CPR / 4.823692e44 = {N_CPR / 4.823692e44:.2f}x")

# Check exact presence of comma-formatted big integers in draft
for name, val in [
    ("N_CPR", N_CPR),
    ("N_HEAD", N_HEAD),
    ("DELTA_N", DELTA_N),
    ("N_BC_CPR", N_BC_CPR),
    ("N_BC_HEAD", N_BC_HEAD),
    ("N_TROMP_WEB", N_TROMP_WEB),
]:
    fmt = f"{val:,}"
    assert fmt in draft, f"Missing exact formatted integer {name} = {fmt} in writeup-draft.md"
print("All 6 big integers verified character-for-character in notes/writeup-draft.md: OK")

# 2. Osterlund benchmark, C7 & C11 bias bounds
O_L = 4.823692e44
O_HW = 3.869557e41
b_tromp = N_CPR * (1.0 - 0.025 ** (1.0 / 2_000_000))
b_du = DELTA_N * (1.0 - 0.025 ** (1.0 / 10_000))
print("\n=== 2. Osterlund, C7 & C11 Bias Bounds ===")
print(f"Osterlund half-width = +- {100*O_HW/O_L:.4f}% (full width {200*O_HW/O_L:.4f}%)")
print(f"C11 joint 95%: Tromp={b_tromp:.4e}, dU={b_du:.4e}, sum={b_tromp+b_du:.4e}")
print(f"  vs O_L: {100*(b_tromp+b_du)/O_L:.4f}%; vs O_HW: {100*(b_tromp+b_du)/O_HW:.2f}%")
print(f"C7 B=8.18e39 vs 4.822011e44: +{100*8.18e39/4.822011e44:.4f}%; vs Tromp 2M HW: {100*8.18e39/2.74973e42:.3f}%")

# 3. Pilot table CI widths & unresolved rates
print("\n=== 3. Pilot Progression Table Checks ===")
table_checks = [
    ("Osterlund", 4.823692e44, 4.819822e44, 4.827561e44),
    ("Tromp 2M C7", 4.822011e44, 4.794514e44, 4.849508e44),
    ("1k pilot C8", 4.319723e44, 3.149044e44, 5.490402e44),
    ("10k pilot C13 S3 low", 4.888414e44, 4.497266e44, 5.279562e44),
    ("1e7 settled C23", 4.823004e44, 4.810653e44, 4.835355e44),
    ("1e6 dry run C25", 4.845306e44, 4.806337e44, 4.884276e44),
]
for lbl, est, lo, hi in table_checks:
    hw_pct = 100.0 * (hi - lo) / (2.0 * est)
    fw_pct = 100.0 * (hi - lo) / est
    print(f"  {lbl:22s}: full={fw_pct:.4f}%, half=+-{hw_pct:.4f}%")
print(f"  10k pilot C13 combined full width (rel to 4.888414e44): {100*(5.288620e44-4.497266e44)/4.888414e44:.2f}%")
print(f"  1e7 initial C21 full width (rel to 4.823586e44): {100*(4.835884e44-4.763805e44)/4.823586e44:.2f}%")
print(f"  1e7 auto-only C23 full width: {100*(4.835884e44-4.810653e44)/4.823004e44:.4f}%")
print(f"  1e7 settled diff vs Osterlund: {100*(4.823004e44-O_L)/O_L:.4f}% ({(4.823004e44-O_L)/6.3016e41:.2f} SE)")
print(f"  Unresolved rate: 24/2851 = {100*24/2851:.3f}% -> 1/2851 = {100/2851:.3f}% (24.0x); pooled 1/3127 = {100/3127:.3f}%")

# 4. Exact 3-man partition table (C20, C24)
rows_nc = [
    ("KQ (W)", 144508, 223944,  0,   0, 0, 0, 144508, 223944),
    ("KQ (B)", 144508, 223944,  0,   0, 0, 0, 144508, 223944),
    ("KR (W)", 175168, 223944,  0,   6, 0, 0, 175168, 223938),
    ("KR (B)", 175168, 223944,  0,   6, 0, 0, 175168, 223938),
    ("KB (W)", 193284, 223944, 16, 724, 6, 0, 193262, 223220),
    ("KB (B)", 193284, 223944, 16, 724, 6, 0, 193262, 223220),
    ("KN (W)", 205496, 223944, 16,   0, 0, 0, 205480, 223944),
    ("KN (B)", 205496, 223944, 16,   0, 0, 0, 205480, 223944),
    ("KP (W)", 163328, 168024,  8, 780, 0, 0, 163320, 167244),
    ("KP (B)", 163328, 168024,  8, 780, 0, 0, 163320, 167244),
]
rows_c = [
    ("KR (W) K/Q", 97, 114, 0, 114, 0, 0, 97, 0),
    ("KR (B) k/q", 97, 114, 0, 114, 0, 0, 97, 0),
]
for lbl, so, sp, u1o, u1p, u2o, u2p, ro, rp in rows_nc + rows_c:
    assert so - u1o - u2o == ro and sp - u1p - u2p == rp
assert sum(r[1]+r[2] for r in rows_nc) == 3891168
assert sum(r[1]+r[2] for r in rows_c) == 422
assert sum(r[7]+r[8] for r in rows_nc) == 3888056
assert sum(r[7]+r[8] for r in rows_c) == 194
assert sum(r[7] for r in rows_nc + rows_c) == 1763670
assert sum(r[8] for r in rows_nc + rows_c) == 2124580
assert 228 + 1552 + 1196 + 252 + 12 + 8 + 80 + 12 == 3340
assert 252 + 80 + 12 == 344 and 3888594 - 344 == 3888250 and 3888250 + 7224 == 3895474
assert 3887812 + 244 == 3888056 and 4 + 26 + 244 == 274

print("\n=== 4. Exact 3-Man Partition (C20, C24) ===")
print("All 12 row identities, taxonomy sums, GAP sums, and D1(<=3) sums: PASS")
print(f"Unreachable share of S_3 = {100.0 * 3340 / 3891590:.4f}%")

# 5. GitHub #10 verbatim quote & metadata check against saved API log
with open(GH_LOG_PATH, encoding="utf-8") as f:
    gh_log = f.read()

quote_part1 = "Thanks, this is much appreciated."
quote_part2 = "I can confirm that these are bugs and that the 2M sample is unaffected. I will also check my `rndfen` sample before pushing the fixes."
assert quote_part1 in gh_log and quote_part2 in gh_log, "Quote not found in GH API log"
assert quote_part1 in draft and quote_part2 in draft, "Verbatim quote mismatch in draft"
for token in ["7438524486", "2026-12-04T13:27:35Z", "2026-12-05T13:10:27Z", "b1883f8ddf"]:
    assert token in gh_log and token in draft, f"Token {token} mismatch"
print("\n=== 5. GitHub #10 Verbatim Quote & Metadata Check ===")
print("Verbatim Osterlund quote, comment ID 7438524486, timestamps, and b1883f8ddf match raw API log: OK")

# 6. Check all 26 claims C1..C26 are accounted for & no leaked big-run interim counts
for k in range(1, 27):
    assert f"C{k}" in draft, f"Missing C{k} reference in draft"
for forbidden in ["332 of 900", "203 of 900", "166 of 900", "103 of 900"]:
    assert forbidden not in draft, f"Forbidden big-run progress leakage found: {forbidden}"
print("\n=== 6. Coverage & Non-Leakage Check ===")
print("All claims C1-C26 referenced; zero big-run progress leakage: OK")
print("\nALL CHECKS PASSED.")
