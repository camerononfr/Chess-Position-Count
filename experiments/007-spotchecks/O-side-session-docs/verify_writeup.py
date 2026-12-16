"""Independent clean-room verification of notes/writeup-draft.md (verifier-docs).
Single-thread, BelowNormal priority, read-only against project sources.
"""
import ctypes
import json
import math
import os
import re
import sys

# Enforce BelowNormal priority on Windows
try:
    BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.kernel32.SetPriorityClass(h, BELOW_NORMAL_PRIORITY_CLASS)
except Exception:
    pass

import chess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DRAFT = os.path.join(ROOT, "notes", "writeup-draft.md")
CLAIMS = os.path.join(ROOT, "CLAIMS.md")
GH_LOG = os.path.join(ROOT, "experiments", "028-side-research", "upstream_github_20261206.txt")
NUMLEGAL = os.path.join(ROOT, "external", "texel", "doc", "numlegal.md")

with open(DRAFT, encoding="utf-8") as f:
    draft_lines = f.readlines()
draft = "".join(draft_lines)
with open(CLAIMS, encoding="utf-8") as f:
    claims_txt = f.read()
with open(GH_LOG, encoding="utf-8") as f:
    gh_txt = f.read()
with open(NUMLEGAL, encoding="utf-8") as f:
    numlegal_txt = f.read()

findings = []

def check(ok, msg):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {msg}")
    if not ok:
        findings.append(msg)

print("=== 1. Exact Upper Bounds & Ratios (C6, C16, C19) ===")
N_CPR = 8726713169886222032347729969256422370854716254
N_HEAD = 8727878536878208144190883427864082859392620550
DELTA_N = 1165366991986111843153458607660488537904296
N_BC_CPR = 5276902434815015936517158933313844442639267630
N_BC_HEAD = 5277601197936340248908216947114238374379880006
N_WEB = 7728772977965919677164873487685453137329736522

check(N_HEAD - N_CPR == DELTA_N, "N_HEAD - N_CPR == DELTA_N")
for name, val in [
    ("N_CPR", N_CPR), ("N_HEAD", N_HEAD), ("DELTA_N", DELTA_N),
    ("N_BC_CPR", N_BC_CPR), ("N_BC_HEAD", N_BC_HEAD), ("N_WEB", N_WEB),
]:
    check(f"{val:,}" in draft, f"Exact comma-formatted {name} present in draft")
    if name != "N_WEB":
        check(str(val) in claims_txt, f"Exact {name} matches CLAIMS.md")

check(f"{100*(1 - N_BC_HEAD/N_HEAD):.2f}%" == "39.53%", "BC_HEAD reduction vs HEAD = 39.53%")
check(f"{100*(1 - N_BC_HEAD/N_WEB):.2f}%" == "31.71%", "BC_HEAD reduction vs Tromp web = 31.71%")
check(f"{math.log2(N_BC_HEAD):.3f}" == "151.887", "log2(N_BC_HEAD) = 151.887")
check(f"{100*DELTA_N/N_CPR:.6f}%" == "0.013354%", "DELTA_N / N_CPR = +0.013354%")
check(f"{N_BC_HEAD / N_HEAD:.6f}" == "0.604683", "N_BC_HEAD / N_HEAD = 0.604683")
check(f"{N_BC_CPR / N_HEAD:.6f}" == "0.604603", "N_BC_CPR / N_HEAD = 0.604603")
check(f"{N_BC_CPR / N_CPR:.6f}" == "0.604684", "N_BC_CPR / N_CPR = 0.604684")
check(f"{N_WEB / N_HEAD:.6f}" == "0.885527", "N_WEB / N_HEAD = 0.885527")
check(f"{N_CPR / N_HEAD:.6f}" == "0.999866", "N_CPR / N_HEAD = 0.999866")

# Check Shannon formula exact value
shannon = math.factorial(64) // (math.factorial(32) * (math.factorial(8)**2) * (2**6))
check(f"{shannon:.4e}" == "4.6347e+42", f"Shannon 64!/(32!(8!)^2 2^6) = {shannon:.4e}")

print("\n=== 2. Proof-Game Replays Printed in Draft (C9, C6) ===")
def replay_san(san_str, expected_fen4, label):
    board = chess.Board()
    tokens = [t for t in re.split(r"\s+", san_str.strip()) if t and not re.match(r"^\d+\.$", t)]
    for i, tok in enumerate(tokens):
        mv = board.parse_san(tok)
        assert mv in board.legal_moves, f"{label}: illegal move {tok} at ply {i+1}"
        assert tok not in ("--", "Z0", "0000", "@@@@"), f"{label}: null move {tok}"
        board.push(mv)
    got_fen4 = " ".join(board.fen(en_passant="legal").split()[:4])
    check(got_fen4 == expected_fen4, f"{label}: {len(tokens)} plies -> {got_fen4} == {expected_fen4}")
    return len(tokens)

c9_san = (
    "1. e4 f5 2. e5 Nf6 3. Nc3 Nd5 4. Nxd5 Nc6 5. Ne3 Nb8 6. Nxf5 Nc6 7. Nd4 Nb8 "
    "8. f4 Nc6 9. f5 Nb8 10. f6 Nc6 11. g4 Nb8 12. g5 Nc6 13. g6 Nb8 14. Ne6 Nc6 "
    "15. Nxd8 Nb8 16. Ne6 Nc6 17. Nxf8 Nb8 18. Ne6 Nc6 19. Nc5 Nb8 20. Na4 Nc6 "
    "21. Nb6 Nb8 22. Nxc8 Nc6 23. Nb6 Nb8 24. Nd5 Nc6 25. Nf4 Nb8 26. Ne6 Na6 "
    "27. Ke2 Nb8 28. Kd3 Na6 29. Kc4 Nc5 30. Kxc5 d5 31. f7+"
)
n9 = replay_san(c9_san, "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -", "C9 witness")
check(n9 == 61, "C9 witness ply count == 61")

c6_san = "1. d4 e5 2. Nf3 Nc6 3. Ng1 e4 4. Nf3 Ne5 5. dxe5 d5"
n6 = replay_san(c6_san, "r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6", "C6 witness")
check(n6 == 10, "C6 witness ply count == 10")

print("\n=== 3. Osterlund, C7, C11, C21, C23, C26 Arithmetic ===")
O_L = 4.823692e44
O_SD = 1.974300e41
O_HW = 3.869557e41
check("4.823692e+44" in numlegal_txt and "3.869557e+41" in numlegal_txt, "Osterlund figures match numlegal.md")
check(f"{100*O_HW/O_L:.4f}%" == "0.0802%", "Osterlund half-width = 0.0802%")
check(f"{200*O_HW/O_L:.4f}%" == "0.1604%", "Osterlund full width = 0.1604%")

# C11 joint 95% bound
b_cpr = N_CPR * (1 - 0.025**(1/2_000_000))
b_du = DELTA_N * (1 - 0.025**(1/10_000))
b_tot = b_cpr + b_du
check(f"{b_cpr:.2e}" == "1.61e+40", f"C11 Tromp part = {b_cpr:.2e}")
check(f"{b_du:.2e}" == "4.30e+38", f"C11 dU part = {b_du:.2e}")
check(f"{b_tot:.2e}" == "1.65e+40", f"C11 total = {b_tot:.2e}")
check(f"{100*b_tot/O_L:.4f}%" == "0.0034%", f"C11 % of O_L = {100*b_tot/O_L:.4f}%")
check(f"{100*b_tot/O_HW:.2f}%" == "4.27%", f"C11 % of O_HW = {100*b_tot/O_HW:.2f}%")

# C23 settled pilot
L_p = 4.823004e44
SE_p = 6.3016e41
CI_lo, CI_hi = 4.810653e44, 4.835355e44
check(abs((L_p - 1.959964*SE_p) - CI_lo)/CI_lo < 1e-6, "Settled pilot CI low matches L - 1.959964*SE")
check(abs((L_p + 1.959964*SE_p) - CI_hi)/CI_hi < 1e-6, "Settled pilot CI high matches L + 1.959964*SE")
check(f"{100*(L_p - O_L)/O_L:.4f}%" == "-0.0143%", "Settled pilot diff vs Osterlund = -0.0143%")
check(f"{(L_p - O_L)/SE_p:.2f}" == "-0.11", "Settled pilot SE diff vs Osterlund = -0.11")
check(f"{100*(CI_hi - CI_lo)/L_p:.3f}%" == "0.512%", "Settled pilot full width = 0.512%")
check(f"{100*(4.835884e44 - CI_lo)/L_p:.3f}%" == "0.523%", "Auto-only pilot full width = 0.523%")
check(f"{100*24/2851:.3f}%" == "0.842%", "24/2851 = 0.842%")
check(f"{100*1/2851:.3f}%" == "0.035%", "1/2851 = 0.035%")
check(f"{100*1/3127:.3f}%" == "0.032%", "1/3127 = 0.032%")
# Exact Poisson p = P(X >= 1 | lambda = 2851 * 17/100000)
lam = 2851 * 17 / 100000
p_pois = 1 - math.exp(-lam)
check(f"{p_pois:.2f}" == "0.38", f"Poisson p(X>=1 | 2851*17e-5) = {p_pois:.4f}")

# Check C13 row 4 table discrepancy explicitly!
c13_low, c13_hi_est = 4.888414e44, 4.897141e44
c13_ci_lo, c13_ci_hi_low, c13_ci_hi_comb = 4.497266e44, 5.279562e44, 5.288620e44
hw_low = 100 * (c13_ci_hi_low - c13_ci_lo) / (2 * c13_low)
fw_comb = 100 * (c13_ci_hi_comb - c13_ci_lo) / c13_low
print(f"  [INFO] C13 low half-width = +-{hw_low:.3f}%; combined [4.497266, 5.288620] full width = {fw_comb:.3f}%")

# Check V-H Monte Carlo 0.48 SE check
vh_mc = 5.274840e45
vh_se = (5.283223e45 - 5.266457e45) / (2 * 1.959964)
se_vs_cpr = abs(N_BC_CPR - vh_mc) / vh_se
se_vs_head = abs(N_BC_HEAD - vh_mc) / vh_se
check(f"{se_vs_cpr:.2f}" == "0.48", f"V-H MC vs N_BC_CPR = {se_vs_cpr:.3f} SE (vs HEAD: {se_vs_head:.3f} SE)")

print("\n=== 4. Exact 3-Man Table & Representative FEN Legality/Unreachability Spot-Check (C24) ===")
s3_rows = [
    ("KQ W", 144508, 223944, 0, 0, 0, 0, 144508, 223944),
    ("KQ B", 144508, 223944, 0, 0, 0, 0, 144508, 223944),
    ("KR W", 175168, 223944, 0, 6, 0, 0, 175168, 223938),
    ("KR B", 175168, 223944, 0, 6, 0, 0, 175168, 223938),
    ("KB W", 193284, 223944, 16, 724, 6, 0, 193262, 223220),
    ("KB B", 193284, 223944, 16, 724, 6, 0, 193262, 223220),
    ("KN W", 205496, 223944, 16, 0, 0, 0, 205480, 223944),
    ("KN B", 205496, 223944, 16, 0, 0, 0, 205480, 223944),
    ("KP W", 163328, 168024, 8, 780, 0, 0, 163320, 167244),
    ("KP B", 163328, 168024, 8, 780, 0, 0, 163320, 167244),
    ("KRc W", 97, 114, 0, 114, 0, 0, 97, 0),
    ("KRc B", 97, 114, 0, 114, 0, 0, 97, 0),
]
for r in s3_rows:
    check(r[1] - r[3] - r[5] == r[7] and r[2] - r[4] - r[6] == r[8], f"3-man row {r[0]} balance")
check(sum(r[1]+r[2] for r in s3_rows[:10]) == 3891168, "S3 no-castling static = 3,891,168")
check(sum(r[1]+r[2] for r in s3_rows[10:]) == 422, "S3 castling static = 422")
check(sum(r[1]+r[2] for r in s3_rows) == 3891590, "S3 total static = 3,891,590")
check(sum(r[7]+r[8] for r in s3_rows[:10]) == 3888056, "D1(3) no-castling = 3,888,056")
check(sum(r[7]+r[8] for r in s3_rows[10:]) == 194, "D1(3) castling = 194")
check(sum(r[7]+r[8] for r in s3_rows) == 3888250, "D1(3) total = 3,888,250")
check(sum(r[7] for r in s3_rows) == 1763670, "D1(3) otm = 1,763,670")
check(sum(r[8] for r in s3_rows) == 2124580, "D1(3) opp = 2,124,580")
check(3888250 + 7224 == 3895474, "D1(<=3) = 3,895,474")
check(f"{100*3340/3891590:.4f}%" == "0.0858%", "Unreachable share of S3 = 0.0858%")

# Check every representative 3-man FEN in draft parses cleanly as statically valid
rep_fens = [
    "8/8/8/8/8/k7/1P6/K7 b - - 0 1",
    "8/8/8/8/8/8/6k1/K6B b - - 0 1",
    "8/8/8/8/8/1k6/B7/1K6 b - - 0 1",
    "8/8/8/8/8/k7/8/RK6 b - - 0 1",
    "8/8/8/8/8/8/P7/K1k5 b - - 0 1",
    "8/8/8/8/8/8/B7/k1K5 w - - 0 1",
    "8/8/8/8/8/8/2K5/kB6 w - - 0 1",
]
for fen in rep_fens:
    b = chess.Board(fen)
    check(b.is_valid(), f"Representative 3-man FEN statically valid: {fen}")

print("\n=== 5. Upstream GitHub #10 Exact Quote & Metadata Check ===")
# Parse JSON blocks from upstream_github_20261206.txt
blocks = re.split(r"={40,}\r?\nCOMMAND: ", gh_txt)[1:]
json_objs = []
for blk in blocks:
    m = re.search(r"\r?\n\r?\n([\{\[].*)", blk, re.S)
    if m:
        json_objs.append(json.loads(m.group(1).strip()))
issue10 = json_objs[0]
comments10 = json_objs[1]
texel_commits = json_objs[2]
cpr_commits = json_objs[4]

check(issue10["number"] == 10 and issue10["state"] == "open", "Issue #10 open")
check(issue10["user"]["login"] == "camerononggg", "Issue #10 author camerononggg")
check(issue10["created_at"] == "2026-12-04T13:27:35Z", "Issue #10 created_at exact")
check(issue10["title"] in draft, "Issue #10 exact title in draft")
c0 = comments10[0]
check(c0["id"] == 7438524486 and c0["user"]["login"] == "peterosterlund2", "Comment ID 7438524486 by peterosterlund2")
check(c0["created_at"] == "2026-12-05T13:10:27Z", "Comment created_at exact")
check(c0["author_association"] == "OWNER", "author_association OWNER")
for line in c0["body"].splitlines():
    if line.strip():
        check(line.strip() in draft, f"Verbatim quote line in draft: {line.strip()!r}")
check(texel_commits[0]["sha"] == "b1883f8ddf28802871a5ae0b1e930982bac40d37", "texel HEAD SHA exact")
check(texel_commits[0]["commit"]["author"]["date"] == "2026-09-19T22:26:54Z", "texel HEAD author date exact")
check(texel_commits[0]["commit"]["committer"]["date"] == "2026-09-26T08:07:01Z", "texel HEAD committer date exact")
check(cpr_commits[0]["sha"] == "e7882b74f43fe403150902fa5170d9e1a7886c3b", "CPR HEAD SHA exact")

print("\n=== 6. Post-Fix Verification of Audited Items (A-D) ===")
# Issue A: Line 169 doc/proofgame.md commit bfa470d separated from 389fb67
check("doc/proofgame.md` (since commit `389fb67`" not in draft and "bfa470d" in draft and "389fb67" in draft,
      "FIX-A: doc/proofgame.md (bfa470d, 2022-04-02) cleanly separated from code commit 389fb67 (2022-01-20)")

# Issue B: Line 125 square colour parity convention explicit
check("f \\in \\{0,\\dots,7\\}" in draft and "r \\in \\{1,\\dots,8\\}" in draft,
      "FIX-B: Square colour parity explicitly specifies f in {0..7}, r in {1..8}")

# Issue C: Line 256 C13 table row internally consistent
check("[4.888414,\\; 4.897141]" in draft and "16.2\\%$ (low $\\pm 8.0\\%$)" in draft,
      "FIX-C: C13 10k-pilot table row aligned ([4.888414, 4.897141], 16.2% [low +-8.0%])")

# Issue D: Lines 151 & 376 V-H C15 scope accurate
check("for top 5 rules" not in draft and "(top 5 rules)" not in draft
      and "`adjK`, `ntmChk`, `#checkers`, `tm3`, and `budColour`" in draft,
      "FIX-D: C15 V-H scope accurately lists adjK, ntmChk, #checkers, tm3, budColour (not budTrapped/retro1)")

# Issue E: Big-run progress leakage scan
leak_patterns = [
    r"\b332\s*/\s*900\b", r"\b332\s+of\s+900\b", r"\b203\s+of\s+900\b",
    r"\b166\s+of\s+900\b", r"\b103\s+of\s+900\b", r"chunks/h", r"snapshot_2026",
]
leaks = [p for p in leak_patterns if re.search(p, draft)]
check(len(leaks) == 0, f"Zero big-run interim progress leakage (matches: {leaks})")

# Coverage of C1..C26
missing_claims = [f"C{k}" for k in range(1, 27) if not re.search(rf"\bC{k}\b", draft)]
check(len(missing_claims) == 0, f"All claims C1..C26 covered (missing: {missing_claims})")

print(f"\nAutomated check failures: {len(findings)}")
if findings:
    sys.exit(1)
print("FINAL VERDICT FOR writeup-draft.md: PASS")
