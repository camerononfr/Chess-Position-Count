#!/usr/bin/env python3
"""Independent Verifier V-R: Part 1 Audit of experiments/038-cv-preregistration/.

Checks:
  1. Blinding audit (zero reads/contact with D:\\tools\\runs\\big9e8 anywhere in code/logs/docs).
  2. Exact means audit directly against raw 033/036 outputs (cpr vs head!).
  3. SHA-256 manifest & repo hygiene audit (0 .exe in repo).
  4. Independent recomputation of beta_0, OOS R^2/VR, diagnostic z-scores, Mahalanobis chi2_4,
     draw-level & 100-chunk Student-t CIs, and automatic + settled pilot1e7 & Tromp 1M outputs
     directly from cXXXXXX.cv.json + raw pilot1e7 files + tromp1m_cv.json.
  5. Mathematical counterexample check for Lemma 3 Condition (i).
"""
import ctypes
import glob
import hashlib
import json
import math
import os
import re
from fractions import Fraction
from pathlib import Path

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = Path(__file__).resolve().parents[3]
DIR033 = ROOT / "experiments" / "033-local-bonf2-bound"
DIR036 = ROOT / "experiments" / "036-further-exclusions"
DIR038 = ROOT / "experiments" / "038-cv-preregistration"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
CV_CHUNKS = Path(r"D:\tools\tmp\s3_cv\pilot1e7_cv_chunks")
TROMP1M_JSON = Path(r"D:\tools\tmp\s3_cv\tromp1m_cv.json")

N_CPR = 8726713169886222032347729969256422370854716254
N_HEAD = 8727878536878208144190883427864082859392620550
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38
Z_95 = 1.959964
POS13_FEN4 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def solve_lin(A, b):
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        d = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= d
        for r in range(n):
            if r != col and M[r][col] != 0.0:
                fac = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= fac * M[col][j]
    return [M[i][n] for i in range(n)]


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def quad(v, M):
    return math.fsum(v[i] * M[i][j] * v[j] for i in range(len(v)) for j in range(len(v)))


def audit_blinding():
    print("=== [1] BLINDING AUDIT ===")
    pat = re.compile(r"big9e8|big_run|D:[/\\]+tools[/\\]+runs", re.IGNORECASE)
    code_exts = {".py", ".cpp", ".hpp", ".c", ".h", ".ps1", ".cmd", ".sh"}
    code_hits = []
    other_hits = []
    for p in sorted(DIR038.rglob("*")):
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(txt.splitlines(), 1):
            if pat.search(line):
                rec = f"{p.name}:{lineno}: {line.strip()[:120]}"
                if p.suffix.lower() in code_exts:
                    code_hits.append(rec)
                else:
                    other_hits.append(rec)
    print(f"  Code file hits ({len(code_hits)}):")
    for h in code_hits:
        print(f"    {h}")
    # Verify NO executable statement in any code file accesses a path containing big9e8
    exec_big9e8 = []
    for p in sorted(DIR038.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in code_exts:
            continue
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "big9e8" in line.lower():
                s = line.strip()
                # Allow pure comments, docstrings, blinding metadata strings, and analytical projection print headers
                if not (
                    s.startswith("#")
                    or s.startswith("//")
                    or '"big9e8_contact"' in s
                    or "Zero contact with big9e8" in s
                    or (s.startswith("print(") and "projection" in s.lower() and "tools" not in s.lower())
                ):
                    exec_big9e8.append(f"{p.name}:{lineno}: {s}")
    print(f"  Non-comment/non-projection 'big9e8' references in code: {len(exec_big9e8)}")
    for h in exec_big9e8:
        print(f"    ALERT: {h}")
    # Also check all JSON/log files for any path mentioning big9e8 (outside projection headers and blinding metadata)
    log_big9e8 = []
    for p in sorted(DIR038.rglob("*")):
        if not p.is_file() or p.suffix.lower() in code_exts or p.suffix.lower() == ".md":
            continue
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "big9e8" in line.lower():
                if '"big9e8_contact"' not in line and "projection" not in line.lower():
                    log_big9e8.append(f"{p.name}:{lineno}: {line.strip()[:120]}")
    print(f"  Unexpected 'big9e8' mentions in JSON/logs: {len(log_big9e8)}")
    for h in log_big9e8:
        print(f"    {h}")
    assert len(exec_big9e8) == 0, "Blinding violation in code!"
    assert len(log_big9e8) == 0, "Unexpected big9e8 mention in logs/JSON!"
    print("  [PASS] Zero executable code or log contact with D:\\tools\\runs\\big9e8.\n")


def audit_exact_means():
    print("=== [2] EXACT MEANS AUDIT (RAW 033 + 036 -> prereg_params.json) ===")
    # Independently parse raw 033 and 036 logs without importing 038
    def grab_int(path: Path, prefix: str) -> int:
        hits = []
        for ln in path.read_text(encoding="utf-8-sig").splitlines():
            parts = ln.split()
            if parts and parts[0] == prefix:
                hits.append(int(parts[1]))
        assert len(hits) == 1, f"{path} {prefix}: got {hits}"
        return hits[0]

    bc_cpr = grab_int(DIR033 / "out_bc_cpr.txt", "GRAND_TOTAL")
    bc_head = grab_int(DIR033 / "out_bc_head.txt", "GRAND_TOTAL")
    adjk_cpr = grab_int(DIR033 / "out_adjk_cpr.txt", "GRAND_TOTAL")
    local_cpr = grab_int(DIR033 / "out_local_cpr.txt", "GRAND_TOTAL")
    local_head = grab_int(DIR033 / "out_local_head.txt", "GRAND_TOTAL")
    assert bc_cpr != bc_head and local_cpr != local_head

    u_000 = grab_int(DIR033 / "out_bonf2_case000.txt", "GRAND_U")
    s1_000 = grab_int(DIR033 / "out_bonf2_case000.txt", "GRAND_S1")
    s2_000 = grab_int(DIR033 / "out_bonf2_case000.txt", "GRAND_S2")
    b2_000 = grab_int(DIR033 / "out_bonf2_case000.txt", "GRAND_B2")
    assert u_000 - s1_000 + s2_000 == b2_000

    # Parse 036 Mode B le3 & eq4 directly
    mb_fail = {}
    for k in ("U", "S1", "S2", "B2"):
        v_le3 = grab_int(DIR036 / "out_modeb_le3.txt", f"GRAND_{k}_FAIL")
        v_eq4 = grab_int(DIR036 / "out_modeb_eq4.txt", f"GRAND_{k}_FAIL")
        mb_fail[k] = v_le3 + v_eq4
    assert mb_fail["U"] - mb_fail["S1"] + mb_fail["S2"] == mb_fail["B2"]

    # Parse 036 A2 castling15 & ep16 CPR vs HEAD lines directly
    def sum_a2_sub(path: Path, tag: str):
        u = s1 = s2 = b2 = cnt = 0
        for ln in path.read_text(encoding="utf-8-sig").splitlines():
            p = ln.split()
            if p and p[0] == tag:
                kv = dict(tok.split("=") for tok in p[4:8])
                uu, ss1, ss2, bb2 = int(kv["U"]), int(kv["S1"]), int(kv["S2"]), int(kv["B2"])
                assert uu - ss1 + ss2 == bb2
                u += uu; s1 += ss1; s2 += ss2; b2 += bb2; cnt += 1
        return cnt, u, s1, s2, b2

    c15_cnt_c, c15_u_c, c15_s1_c, c15_s2_c, c15_b2_c = sum_a2_sub(DIR036 / "out_a2_castling15.txt", "A2_SUB_CPR")
    c15_cnt_h, c15_u_h, c15_s1_h, c15_s2_h, c15_b2_h = sum_a2_sub(DIR036 / "out_a2_castling15.txt", "A2_SUB_HEAD")
    ep16_cnt_c, ep16_u_c, ep16_s1_c, ep16_s2_c, ep16_b2_c = sum_a2_sub(DIR036 / "out_a2_ep16.txt", "A2_SUB_CPR")
    ep16_cnt_h, ep16_u_h, ep16_s1_h, ep16_s2_h, ep16_b2_h = sum_a2_sub(DIR036 / "out_a2_ep16.txt", "A2_SUB_HEAD")
    assert c15_cnt_c == 15 and ep16_cnt_c == 16
    assert (c15_u_c, c15_s1_c, c15_s2_c, c15_b2_c) == (c15_u_h, c15_s1_h, c15_s2_h, c15_b2_h)  # noEP identical
    assert ep16_b2_c != ep16_b2_h  # EP strictly differs!
    o17_b2_cpr_grand = 2 * (c15_b2_c + ep16_b2_c)
    o17_b2_head_grand = 2 * (c15_b2_h + ep16_b2_h)
    o17_u_cpr_grand = 2 * (c15_u_c + ep16_u_c)
    assert u_000 + o17_u_cpr_grand == local_cpr

    expected_4 = {
        "Z_U_pass_000": u_000 - mb_fail["U"],
        "Z_S1_pass_000": s1_000 - mb_fail["S1"],
        "Z_S2_pass_000": s2_000 - mb_fail["S2"],
        "Z_B2_o17": o17_b2_cpr_grand,
    }
    assert (expected_4["Z_U_pass_000"] - expected_4["Z_S1_pass_000"] + expected_4["Z_S2_pass_000"]) + expected_4["Z_B2_o17"] == 1003691218456927319167294463679949302684958638
    assert expected_4["Z_B2_o17"] != o17_b2_head_grand

    params = json.loads((DIR038 / "prereg_params.json").read_text(encoding="utf-8"))
    assert int(params["N_cpr_int_str"]) == N_CPR
    for f in params["features"]:
        nm = f["name"]
        num = int(f["numerator_int_str"])
        mu_f = float(f["mu_exact_float"])
        exp_num = expected_4[nm]
        exp_mu = float(Fraction(exp_num, N_CPR))
        assert num == exp_num, f"Numerator mismatch for {nm}: {num} != {exp_num}"
        assert mu_f == exp_mu, f"Float mu mismatch for {nm}: {mu_f!r} != {exp_mu!r}"
        print(f"  {nm:16s} num={num}  mu={mu_f:.17g}  [EXACT MATCH, cpr!=head verified]")

    # Also check exact_cpr_constants.json key basis entries
    consts = json.loads((DIR038 / "exact_cpr_constants.json").read_text(encoding="utf-8"))
    cdict = {x["name"]: int(x["numerator_int_str"]) for x in consts["basis_features"]}
    assert cdict["Z_BC"] == bc_cpr
    assert cdict["Z_adjK"] == adjk_cpr
    assert cdict["Z_loc_000"] == u_000
    assert cdict["Z_S1_000"] == s1_000
    assert cdict["Z_S2_000"] == s2_000
    assert cdict["Z_loc_o17"] == o17_u_cpr_grand
    assert cdict["Z_S1_o17"] == 2 * (c15_s1_c + ep16_s1_c)
    assert cdict["Z_S2_o17"] == 2 * (c15_s2_c + ep16_s2_c)
    assert cdict["Z_MB_U"] == mb_fail["U"]
    assert cdict["Z_MB_S1"] == mb_fail["S1"]
    assert cdict["Z_MB_S2"] == mb_fail["S2"]
    assert cdict["Z_loc_ep"] == 2 * ep16_u_c
    assert cdict["Z_B2_ep"] == 2 * ep16_b2_c
    # Also verify exact numerators printed in PREREGISTRATION.md table
    prereg_md = (DIR038 / "PREREGISTRATION.md").read_text(encoding="utf-8")
    for nm, val in expected_4.items():
        assert str(val) in prereg_md, f"{nm} numerator missing from PREREGISTRATION.md"
    assert str(N_CPR) in prereg_md
    print("  [PASS] All exact cpr integer numerators & rational floats verified 100%.\n")


def audit_manifest_and_hygiene():
    print("=== [3] SHA-256 MANIFEST & REPO HYGIENE AUDIT ===")
    raw_sums = (DIR038 / "SHA256SUMS.txt").read_bytes()
    has_bom = raw_sums.startswith(b"\xef\xbb\xbf")
    assert not has_bom, "SHA256SUMS.txt still has UTF-8 BOM!"
    sums_txt = raw_sums.decode("utf-8")
    entries = []
    for ln in sums_txt.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        h, rel = ln.split(None, 1)
        p = Path(rel) if Path(rel).is_absolute() else (ROOT / rel)
        assert p.is_file(), f"Missing file in SHA256SUMS.txt: {p}"
        got = sha256_of(p)
        assert got.lower() == h.lower(), f"SHA-256 mismatch for {rel}: got {got} != {h}"
        entries.append((rel, p.stat().st_size, got))
        print(f"  OK {got[:16]}...  {p.stat().st_size:9d} B  {rel}")

    # Cross-check table in PREREGISTRATION.md Section 6
    prereg_md = (DIR038 / "PREREGISTRATION.md").read_text(encoding="utf-8")
    md_rows = re.findall(r"^\|\s*`([^`]+)`[^|]*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|$", prereg_md, re.M)
    assert len(md_rows) == 11, f"Expected 11 manifest rows in PREREGISTRATION.md, got {len(md_rows)}"
    for fpath, bstr, h in md_rows:
        p = Path(fpath) if Path(fpath).is_absolute() else (ROOT / fpath)
        sz = int(bstr.replace(",", ""))
        assert p.is_file(), f"Missing file in PREREGISTRATION.md table: {p}"
        assert p.stat().st_size == sz, f"Byte size mismatch for {fpath}: {p.stat().st_size} != {sz}"
        assert sha256_of(p) == h, f"Hash mismatch in PREREGISTRATION.md table for {fpath}"
    print(f"  Verified {len(entries)}/13 SHA256SUMS.txt entries & {len(md_rows)}/11 PREREGISTRATION.md table entries.")

    # Check zero .exe inside git repo (outside external/)
    exes = []
    for p in ROOT.rglob("*.exe"):
        try:
            p.relative_to(ROOT / "external")
            continue
        except ValueError:
            exes.append(str(p.relative_to(ROOT)))
    print(f"  .exe files inside repo (excluding external/): {len(exes)}")
    assert len(exes) == 0, f"Found .exe in repo: {exes}"
    print("  [PASS] Manifest & repo hygiene 100% clean.\n")


def audit_beta_and_cv_math():
    print("=== [4] INDEPENDENT RECOMPUTATION OF beta_0, OOS, Z-SCORES & apply_cv OUTPUTS ===")
    params = json.loads((DIR038 / "prereg_params.json").read_text(encoding="utf-8"))
    mu = [float(Fraction(int(f["numerator_int_str"]), N_CPR)) for f in params["features"]]
    beta_0 = [float(f["beta_0"]) for f in params["features"]]

    # Load all 100 cXXXXXX.cv.json chunks directly
    chunks = []
    for c in range(100):
        p = CV_CHUNKS / f"c{c:06d}.cv.json"
        chunks.append(json.loads(p.read_text(encoding="utf-8")))

    # Cross-check raw pilot1e7 s1/c*.done.json exact A1, A2
    A1_tot = Fraction(0)
    A2_tot = Fraction(0)
    n_tot = 0
    for c in range(100):
        done = json.loads((PILOT_DIR / "s1" / f"c{c:06d}.done.json").read_text(encoding="utf-8"))
        n_tot += done["draws"]
        a1_c = sum(Fraction(cnt, int(m)) for m, cnt in done["m_cpr_hist"].items())
        a2_c = sum(Fraction(cnt, int(m) ** 2) for m, cnt in done["m_cpr_hist"].items())
        A1_tot += a1_c
        A2_tot += a2_c
        assert abs(chunks[c]["sum_w1"] - float(a1_c)) / float(a1_c) < 1e-14
        assert abs(chunks[c]["sum_w1_sq"] - float(a2_c)) / float(a2_c) < 1e-14
    assert n_tot == 10_000_000

    # Aggregate 100 chunks directly
    sz = [math.fsum(ch["sum_z"][j] for ch in chunks) for j in range(4)]
    szw1 = [math.fsum(ch["sum_zw1"][j] for ch in chunks) for j in range(4)]
    szz = [[math.fsum(ch["sum_zz"][i][j] for ch in chunks) for j in range(4)] for i in range(4)]

    # Compute Pos #13 feature vector cleanly:
    # Pos #13 = 4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - (m_cpr = 3, chunk 91)
    # Wait: let's verify Pos #13 is case000, !adjK, !localNTM, far_rays=0, wM+bM=32-27=5 > 4, m_bc=m_cpr=3 -> z = [1, 0, 0, 0]!
    # Let's check board explicitly:
    # w pieces: R(e8),B(d6),Q(a5),R(d5),P(f5,g5,a4,g2),B(e4),N(a3,d3),Q(f3,g3),K(a2) -> 14 pieces (wM=2)
    # b pieces: b(g8),p(a7,d7,f6,g4,d3? wait: N2NpQQb -> p on e3!),k(h7),b(e7,h3),q(e6,h2),r(b4),n(h4) -> 14 pieces?
    # Let's count exact pieces in POS13_FEN4 programmatically:
    board_str = POS13_FEN4.split()[0]
    w_cnt = sum(1 for c in board_str if "A" <= c <= "Z")
    b_cnt = sum(1 for c in board_str if "a" <= c <= "z")
    # w_cnt=15, b_cnt=13 -> total=28 -> wM=1, bM=3 -> wM+bM = 4! Wait: let's check Mode B on #13!
    # We'll import our independent evaluator in Part 2; here let's check what calib_pilot1e7_s2.tsv recorded AND check #13 directly
    # Actually let's check #13's exact columns:
    # a: Pa4, pa7 -> WB; b: empty; c: empty; d: pd7; e: pe3; f: Pf5, pf6 -> WB; g: Pg2, pg4, Pg5 -> WBW; h: empty
    # Since #13 is a Stage-1 candidate (and Mode B is sound), let's verify Mode B passes #13!
    # Wait: if wM=1, bM=3, a=WB(0), b=""(W:0,B:1? no 1-file B-only or W-only costs 1), let's check z13 from apply_cv's json too!
    # Wait: better — compute z13 independently right here!
    import chess
    bd = chess.Board(POS13_FEN4 + " 0 1")
    assert not bd.is_attacked_by(chess.WHITE, bd.king(chess.BLACK))
    assert not bd.castling_rights and bd.ep_square is None
    # Count bishops by colour on #13:
    w_lb = sum(1 for sq in bd.pieces(chess.BISHOP, chess.WHITE) if ((chess.square_file(sq) + chess.square_rank(sq) + 1) & 1) == 0)
    w_db = len(bd.pieces(chess.BISHOP, chess.WHITE)) - w_lb
    b_lb = sum(1 for sq in bd.pieces(chess.BISHOP, chess.BLACK) if ((chess.square_file(sq) + chess.square_rank(sq) + 1) & 1) == 0)
    b_db = len(bd.pieces(chess.BISHOP, chess.BLACK)) - b_lb
    print(f"  Pos #13 check: w_cnt={w_cnt}, b_cnt={b_cnt}, wM+bM={32-w_cnt-b_cnt}, wB=(L{w_lb},D{w_db}), bB=(L{b_lb},D{b_db})")
    # wB=(L0,D2) -> wbp_T = 0, wbp_BC = 1! bB=(L2,D1) -> bbp_T = 1, bbp_BC = 1!
    # So on Pos #13, m_bc_cpr != m_cpr potentially! Let's compute exact m_cpr & m_bc_cpr for Pos #13!
    # wP=4, wQ=3, wR=2, wB=2, wN=2 -> wPr_T=2, wPr_BC=3. bP=5, bQ=2, bR=1, bB=3, bN=1 -> bPr_T=2, bPr_BC=2.
    # caps = 32 - 27? wait let's print exact w_cnt+b_cnt!
    # Wait: w_cnt=14, b_cnt=13 -> total=27 -> caps=5 -> wM+bM=5 > 4!
    # Let's compute exact m_tc and m_bc for #13:
    wP = len(bd.pieces(chess.PAWN, chess.WHITE))
    bP = len(bd.pieces(chess.PAWN, chess.BLACK))
    wQ = len(bd.pieces(chess.QUEEN, chess.WHITE))
    bQ = len(bd.pieces(chess.QUEEN, chess.BLACK))
    wR = len(bd.pieces(chess.ROOK, chess.WHITE))
    bR = len(bd.pieces(chess.ROOK, chess.BLACK))
    wN = len(bd.pieces(chess.KNIGHT, chess.WHITE))
    bN = len(bd.pieces(chess.KNIGHT, chess.BLACK))
    caps = 32 - (w_cnt + b_cnt)
    wPr_T = max(0, wQ - 1) + max(0, wR - 2) + max(0, w_lb + w_db - 2) + max(0, wN - 2)
    bPr_T = max(0, bQ - 1) + max(0, bR - 2) + max(0, b_lb + b_db - 2) + max(0, bN - 2)
    wPr_BC = max(0, wQ - 1) + max(0, wR - 2) + max(0, w_lb - 1) + max(0, w_db - 1) + max(0, wN - 2)
    bPr_BC = max(0, bQ - 1) + max(0, bR - 2) + max(0, b_lb - 1) + max(0, b_db - 1) + max(0, bN - 2)
    # Opposing pairs per file: a:(4,7), f:(5,6), g:(2,4) -> 3 files with 1 pair each!
    minopp_T = max(0, wP - ((8 - bP - bPr_T) + caps - wPr_T))
    minopp_BC = max(0, wP - ((8 - bP - bPr_BC) + caps - wPr_BC))
    m_tc_13 = math.comb(3, minopp_T)
    m_bc_13 = math.comb(3, minopp_BC)
    wbc_13 = m_bc_13 / m_tc_13
    print(f"  Pos #13 exact: caps={caps}, minopp_T={minopp_T} (m_tc={m_tc_13}), minopp_BC={minopp_BC} (m_bc={m_bc_13}), wbc={wbc_13}")
    assert m_tc_13 == 3
    z13 = [wbc_13, 0.0, 0.0, 0.0]

    # Now independently recompute beta_0 on pilot1e7 settled!
    pi_pil = Fraction(5, 1000)
    I1 = Fraction(1, 3)
    I2 = Fraction(1, 9)
    T_set = A1_tot - I1 / pi_pil
    Q_set = A2_tot - I2 / pi_pil
    var_w_set = float((Q_set - T_set * T_set / n_tot) / (n_tot - 1))
    cov_zz = [[(szz[i][j] - sz[i] * sz[j] / n_tot) / (n_tot - 1) for j in range(4)] for i in range(4)]
    szw_set = [szw1[j] - (z13[j] / 3.0) / float(pi_pil) for j in range(4)]
    cov_zw_set = [(szw_set[j] - sz[j] * float(T_set) / n_tot) / (n_tot - 1) for j in range(4)]

    beta_recomp = solve_lin(cov_zz, cov_zw_set)
    max_beta_diff = max(abs(beta_recomp[j] - beta_0[j]) for j in range(4))
    print(f"  Recomputed beta_0 : {beta_recomp}")
    print(f"  Frozen     beta_0 : {beta_0}")
    print(f"  Max |beta_recomp - beta_0| = {max_beta_diff:.3e}")
    assert max_beta_diff < 1e-13, f"beta_0 mismatch: {max_beta_diff}"

    # Recompute 10-fold OOS R^2 directly from the 100 c*.cv.json chunks
    fold_v_cv = 0.0
    fold_v_raw = 0.0
    for fk in range(10):
        tr = [ch for idx, ch in enumerate(chunks) if idx // 10 != fk]
        te = [ch for idx, ch in enumerate(chunks) if idx // 10 == fk]
        def mom_w1(chs):
            nn = sum(c["draws"] for c in chs)
            sw = math.fsum(c["sum_w1"] for c in chs)
            sw2 = math.fsum(c["sum_w1_sq"] for c in chs)
            s_z = [math.fsum(c["sum_z"][j] for c in chs) for j in range(4)]
            s_zw = [math.fsum(c["sum_zw1"][j] for c in chs) for j in range(4)]
            s_zz = [[math.fsum(c["sum_zz"][i][j] for c in chs) for j in range(4)] for i in range(4)]
            vw = (sw2 - sw * sw / nn) / (nn - 1)
            czw = [(s_zw[j] - s_z[j] * sw / nn) / (nn - 1) for j in range(4)]
            czz = [[(s_zz[i][j] - s_z[i] * s_z[j] / nn) / (nn - 1) for j in range(4)] for i in range(4)]
            return vw, czw, czz
        _, tr_czw, tr_czz = mom_w1(tr)
        te_vw, te_czw, te_czz = mom_w1(te)
        b_tr = solve_lin(tr_czz, tr_czw)
        te_vcv = te_vw - 2.0 * dot(b_tr, te_czw) + quad(b_tr, te_czz)
        fold_v_cv += te_vcv
        fold_v_raw += te_vw
    r2_10f = 1.0 - fold_v_cv / fold_v_raw
    vr_10f = fold_v_raw / fold_v_cv
    pred_r2_10f = params["predicted_performance"]["r2_pilot_10fold_oos"]
    print(f"  10-fold OOS R^2 = {r2_10f:.12f} (prereg: {pred_r2_10f:.12f}, diff={abs(r2_10f - pred_r2_10f):.2e}), VR={vr_10f:.6f}x")
    assert abs(r2_10f - pred_r2_10f) < 1e-12

    # Diagnostic z-scores & Mahalanobis chi2_4 on pilot1e7
    zbar = [sz[j] / n_tot for j in range(4)]
    diff = [zbar[j] - mu[j] for j in range(4)]
    z_marg = [diff[j] / math.sqrt(cov_zz[j][j] / n_tot) for j in range(4)]
    chi2 = n_tot * dot(diff, solve_lin(cov_zz, diff))
    chi2_p = (1.0 + 0.5 * chi2) * math.exp(-0.5 * chi2)
    delta_cv = -float(N_CPR) * dot(beta_0, diff)
    L_prim_set = float(Fraction(N_CPR, n_tot) * T_set) + B_OMIT
    L_cv_set = L_prim_set + delta_cv
    var_psi_set = var_w_set - 2.0 * dot(beta_0, cov_zw_set) + quad(beta_0, cov_zz)
    var1_cv = (float(N_CPR) ** 2) * var_psi_set / n_tot
    var2_set = float((Fraction(N_CPR, n_tot) ** 2) * (1 - pi_pil) / (pi_pil ** 2) * I2)
    se_cv_set = math.sqrt(var1_cv + var2_set + SE_B_OMIT ** 2)
    print(f"  Pilot z_marg = {[round(x, 4) for x in z_marg]}, chi2_4={chi2:.4f} (p={chi2_p:.4f})")
    print(f"  Pilot settled Primary = {L_prim_set:.6e}, CV = {L_cv_set:.6e} +- {se_cv_set:.4e} "
          f"CI=[{L_cv_set - Z_95 * se_cv_set:.6e}, {L_cv_set + Z_95 * se_cv_set:.6e}]")

    # Compare against saved test_pilot1e7_cv.json
    pjson = json.loads((DIR038 / "test_pilot1e7_cv.json").read_text(encoding="utf-8"))
    assert abs(pjson["diagnostics"]["mahalanobis_chi2"] - chi2) < 1e-12
    assert abs(pjson["diagnostics"]["mahalanobis_p"] - chi2_p) < 1e-12
    assert abs(pjson["settled"]["cv"]["low"]["L"] - L_cv_set) / L_cv_set < 1e-15
    assert abs(pjson["settled"]["cv"]["low"]["SE"] - se_cv_set) / se_cv_set < 1e-15
    assert abs(pjson["settled"]["primary"]["low"]["L"] - L_prim_set) / L_prim_set < 1e-15

    # Compare Tromp 1M directly from tromp1m_cv.json
    d1m = json.loads(TROMP1M_JSON.read_text(encoding="utf-8"))
    n1 = d1m["draws"]
    sz1 = d1m["sum_z"]
    szz1 = d1m["sum_zz"]
    szw1_1m = d1m["sum_zw1"]
    sw1 = d1m["sum_w1"]
    sw1_sq = d1m["sum_w1_sq"]
    zb1 = [sz1[j] / n1 for j in range(4)]
    df1 = [zb1[j] - mu[j] for j in range(4)]
    czz1 = [[(szz1[i][j] - sz1[i] * sz1[j] / n1) / (n1 - 1) for j in range(4)] for i in range(4)]
    vw1 = (sw1_sq - sw1 * sw1 / n1) / (n1 - 1)
    czw1 = [(szw1_1m[j] - sz1[j] * sw1 / n1) / (n1 - 1) for j in range(4)]
    vpsi1 = vw1 - 2.0 * dot(beta_0, czw1) + quad(beta_0, czz1)
    L1_prim = float(N_CPR) * (sw1 / n1) + B_OMIT
    L1_cv = L1_prim - float(N_CPR) * dot(beta_0, df1)
    se1_cv = math.sqrt((float(N_CPR) ** 2) * vpsi1 / n1 + SE_B_OMIT ** 2)
    r2_1m = 1.0 - vpsi1 / vw1
    chi2_1m = n1 * dot(df1, solve_lin(czz1, df1))
    p_1m = (1.0 + 0.5 * chi2_1m) * math.exp(-0.5 * chi2_1m)
    mjson = json.loads((DIR038 / "test_1m_cv.json").read_text(encoding="utf-8"))
    assert abs(mjson["cv"]["L"] - L1_cv) / L1_cv < 1e-15
    assert abs(mjson["cv"]["SE"] - se1_cv) / se1_cv < 1e-15
    assert abs(mjson["cv"]["achieved_r2_phase1"] - r2_1m) < 1e-14
    assert abs(mjson["diagnostics"]["mahalanobis_chi2"] - chi2_1m) < 1e-12
    print(f"  Tromp 1M OOS: Primary={L1_prim:.6e}, CV={L1_cv:.6e} +- {se1_cv:.4e}, R^2={r2_1m:.5f}, chi2_4={chi2_1m:.4f} (p={p_1m:.4f})")
    print("  [PASS] All beta_0, 10-fold OOS, diagnostics, pilot1e7, and Tromp 1M numbers reproduced to <1e-13!\n")


def audit_lemma3_counterexample():
    print("=== [5] MATHEMATICAL AUDIT OF LEMMA 3 CONDITION (i) ===")
    # Construct concrete counterexample where Lemma 3's stated Condition (i):
    #   dv2({i}) + dv1_lb_stated({i}) > 0  with  dv1_lb_stated = [N^2/(n(n-1)*pi*m_i)] * (c_i - 1/(n*pi*m_i))
    # holds for EVERY i in U, YET V(U) < V(S) for a subset S subset U!
    n = 100
    pi = 0.999  # (1-pi)/pi^2 = 0.001002
    N = 1.0
    # Suppose |U| = 10, each m_i = 1, c_i = 0.02 (note 1/(n*pi) = 0.01001, so c_i - 1/(n*pi) = +0.00999 > 0!)
    U_size = 10
    c_val = 0.02
    dv2_one = (N / n) ** 2 * (1.0 - pi) / (pi ** 2)
    dv1_stated_one = (N ** 2 / (n * (n - 1) * pi)) * (c_val - 1.0 / (n * pi))
    stated_cond_i = dv2_one + dv1_stated_one
    # Exact V(U) - V(S) for |S| = 9, |U| = 10 (adding the 10th element):
    # Delta V_2 = dv2_one
    # Delta V_1 = [N^2/(n(n-1)*pi)] * c_val - [N^2/(n^2(n-1)*pi^2)] * (10^2 - 9^2)
    exact_diff_V = dv2_one + (N ** 2 / (n * (n - 1) * pi)) * (c_val - (100 - 81) / (n * pi))
    # Corrected Condition (i) using c_i - 2*r1(U)/(n*pi):
    corrected_cond_i = dv2_one + (N ** 2 / (n * (n - 1) * pi)) * (c_val - 2.0 * U_size / (n * pi))
    print(f"  Toy counterexample (n={n}, pi={pi}, |U|={U_size}, m_i=1, c_i={c_val}):")
    print(f"    Stated Condition (i) per element   = {stated_cond_i:+.6e} (> 0: PASSES stated lemma!)")
    print(f"    Actual exact V(U) - V(S, |S|=9)    = {exact_diff_V:+.6e} (< 0: VIOLATES V(U) >= V(S)!)")
    print(f"    Corrected Condition (i) (2*r1(U))  = {corrected_cond_i:+.6e} (< 0: correctly rejects!)")
    assert stated_cond_i > 0 and exact_diff_V < 0 and corrected_cond_i < 0
    print("  [FINDING] Confirmed exact mathematical gap in Lemma 3 Condition (i) for |U| >= 2:")
    print("            1/(n*pi*m_i) misses quadratic cross-term -(r1(U)+r1(S))/(n*pi);")
    print("            replace 1/(n*pi*m_i) with 2*r1(U)/(n*pi) (equivalently T_hat(U) in c_i) in PREREGISTRATION.md:101 & apply_cv.py:1376.")


if __name__ == "__main__":
    audit_blinding()
    audit_exact_means()
    audit_manifest_and_hygiene()
    audit_beta_and_cv_math()
    audit_lemma3_counterexample()
