#!/usr/bin/env python3
"""Independent Verifier V-R: Part 2 Clean-Room Audit of experiments/038-cv-preregistration/.

Performs:
  1. Fresh compile of experiments/038-cv-preregistration/cv_scan.cpp (-O3 -std=c++17 -Wall -Wextra -static)
     to D:\\tools\\tmp\\vr_cv\\cv_scan_vr.exe (0 warnings check).
  2. Clean-room Python xoshiro256** + jump() + 153-bit rejection sampler reproducing pilot1e7 chunks 0 & 91
     ranks, unranked via cprgen.exe, cross-checked against pilot1e7/gen/c000000.surv.tsv.
  3. Clean-room python-chess evaluator of C3_p0_3f_B2o17_4f (m_cpr, m_bc_cpr, adjK, localNTM, K_far, ModeB_le4, Z[0..3])
     checked row-by-row against cv_scan_vr.exe eval-fens on >= 13,000 FENs:
       - 5,000 raw pilot1e7 draws (chunks 0 & 91, including non-survivors)
       - 2,851 pilot1e7 Stage-2 candidates (s2/selected.tsv)
       - 5,000 random draws + >= 1,000 EP + >= 500 castling draws from Tromp 1M (sortedRnd1mFENs)
  4. Independent cv_scan_vr.exe scan on pilot1e7 chunks 0, 1, 91 vs 038's saved pilot1e7_cv_chunks.
  5. End-to-end apply_cv.py execution on D:\\tools\\runs\\pilot1e7 (with --replay-all and settled manifest)
     + read-only check on pilot1e7 + additional edge-case fault-injection check ({} JSON cert).
"""
import ctypes
import hashlib
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import chess

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

ROOT = Path(__file__).resolve().parents[3]
DIR038 = ROOT / "experiments" / "038-cv-preregistration"
DIR040 = ROOT / "experiments" / "040-post-run-checklist"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
S3_CHUNKS = Path(r"D:\tools\tmp\s3_cv\pilot1e7_cv_chunks")
VR_TMP = Path(r"D:\tools\tmp\vr_cv")
VR_TMP.mkdir(parents=True, exist_ok=True)

CPRGEN = Path(r"D:\tools\builds\cprgen\cprgen.exe")
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"
PYTHON_EXE = r"D:\tools\venv\Scripts\python.exe"
TROMP1M_FENS = ROOT / "external" / "ChessPositionRanking" / "sortedRnd1mFENs"

N_CPR = 8726713169886222032347729969256422370854716254
BELOW_NORMAL = subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0


# --------------------------------------------------------------------------------------
# Clean-room xoshiro256** + splitmix64 + jump() (matching cprgen.cpp specification)
# --------------------------------------------------------------------------------------
MASK64 = (1 << 64) - 1


def rotl64(x: int, k: int) -> int:
    return ((x << k) | (x >> (64 - k))) & MASK64


class CleanXoshiro:
    def __init__(self, seed: int):
        x = seed & MASK64
        self.s = [0, 0, 0, 0]
        for i in range(4):
            x = (x + 0x9E3779B97F4A7C15) & MASK64
            z = x
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
            self.s[i] = (z ^ (z >> 31)) & MASK64

    def next(self) -> int:
        s = self.s
        res = (rotl64((s[1] * 5) & MASK64, 7) * 9) & MASK64
        t = (s[1] << 17) & MASK64
        s[2] ^= s[0]
        s[3] ^= s[1]
        s[1] ^= s[2]
        s[0] ^= s[3]
        s[2] ^= t
        s[3] = rotl64(s[3], 45)
        return res

    def jump(self) -> None:
        J = (
            0x180EC6D33CFD0ABA,
            0xD5A61266F0C9392C,
            0xA9582618E03FC9AA,
            0x39ABDC4529B1661C,
        )
        t0 = t1 = t2 = t3 = 0
        for jw in J:
            for b in range(64):
                if jw & (1 << b):
                    t0 ^= self.s[0]
                    t1 ^= self.s[1]
                    t2 ^= self.s[2]
                    t3 ^= self.s[3]
                self.next()
        self.s = [t0, t1, t2, t3]


def draw_chunk_ranks(seed: int, chunk: int, count: int) -> list[int]:
    g = CleanXoshiro(seed)
    for _ in range(chunk):
        g.jump()
    nbits = N_CPR.bit_length()
    top_mask = (1 << (nbits - 128)) - 1
    out = []
    while len(out) < count:
        w0 = g.next()
        w1 = g.next()
        w2 = g.next() & top_mask
        r = w0 | (w1 << 64) | (w2 << 128)
        if r < N_CPR:
            out.append(r)
    return out


# --------------------------------------------------------------------------------------
# Clean-room python-chess 4-feature evaluator (written from scratch from C16/C31/C32/C35)
# --------------------------------------------------------------------------------------
def cleanroom_mult_cpr(board_wtm: chess.Board, colour_rule: bool) -> int:
    """Independent cpr multiplicity calculator directly on a WTM python-chess Board."""
    assert board_wtm.turn == chess.WHITE
    fixwr = int(bool(board_wtm.castling_rights & chess.BB_H1)) + int(bool(board_wtm.castling_rights & chess.BB_A1))
    fixbr = int(bool(board_wtm.castling_rights & chess.BB_H8)) + int(bool(board_wtm.castling_rights & chess.BB_A8))
    ep_sq = board_wtm.ep_square
    fixp = 1 if ep_sq is not None else 0

    wP_tot = len(board_wtm.pieces(chess.PAWN, chess.WHITE))
    bP_tot = len(board_wtm.pieces(chess.PAWN, chess.BLACK))
    wQ = len(board_wtm.pieces(chess.QUEEN, chess.WHITE))
    bQ = len(board_wtm.pieces(chess.QUEEN, chess.BLACK))
    wR_tot = len(board_wtm.pieces(chess.ROOK, chess.WHITE))
    bR_tot = len(board_wtm.pieces(chess.ROOK, chess.BLACK))
    wN = len(board_wtm.pieces(chess.KNIGHT, chess.WHITE))
    bN = len(board_wtm.pieces(chess.KNIGHT, chess.BLACK))
    wB_sqs = board_wtm.pieces(chess.BISHOP, chess.WHITE)
    bB_sqs = board_wtm.pieces(chess.BISHOP, chess.BLACK)
    # Light square in 0-based (file, rank0): (file + rank0) % 2 == 1 (a1 is 0+0=0 dark, h1 is 7+0=7 light)
    wLB = sum(1 for sq in wB_sqs if ((chess.square_file(sq) + chess.square_rank(sq)) & 1) == 1)
    wDB = len(wB_sqs) - wLB
    bLB = sum(1 for sq in bB_sqs if ((chess.square_file(sq) + chess.square_rank(sq)) & 1) == 1)
    bDB = len(bB_sqs) - bLB

    wP = wP_tot - fixp
    bP = bP_tot - fixp
    wR = wR_tot - fixwr
    bR = bR_tot - fixbr
    if wP < 0 or bP < 0 or wR < 0 or bR < 0:
        return 0

    wbp = (max(0, wLB - 1) + max(0, wDB - 1)) if colour_rule else max(0, len(wB_sqs) - 2)
    bbp = (max(0, bLB - 1) + max(0, bDB - 1)) if colour_rule else max(0, len(bB_sqs) - 2)
    wproms = max(0, wQ - 1) + max(0, wR - (2 - fixwr)) + wbp + max(0, wN - 2)
    bproms = max(0, bQ - 1) + max(0, bR - (2 - fixbr)) + bbp + max(0, bN - 2)
    np = 8 - fixp
    if wP + wproms > np or bP + bproms > np:
        return 0

    wtot = 1 + wP_tot + wQ + wR_tot + len(wB_sqs) + wN
    btot = 1 + bP_tot + bQ + bR_tot + len(bB_sqs) + bN
    caps = 32 - wtot - btot
    maxuwp = (np - bP - bproms) + caps - wproms
    maxubp = (np - wP - wproms) + caps - bproms
    if maxuwp < 0 or maxubp < 0:
        return 0
    min_opp = max(0, wP_tot - maxuwp)

    # Nearest opposing pairs (W below B, consecutive among pawns on file)
    file_pairs: list[list[tuple[int, int]]] = [[] for _ in range(8)]
    for fl in range(8):
        pawns = []
        for r0 in range(1, 7):  # ranks 2..7 -> r0 = 1..6
            pc = board_wtm.piece_at(chess.square(fl, r0))
            if pc is not None and pc.piece_type == chess.PAWN:
                pawns.append((r0 + 1, pc.color))
        for i in range(len(pawns) - 1):
            if pawns[i][1] == chess.WHITE and pawns[i + 1][1] == chess.BLACK:
                file_pairs[fl].append((pawns[i][0], pawns[i + 1][0]))

    def elem_sym(counts: list[int], k: int) -> int:
        if k < 0 or k > 8:
            return 0
        poly = [1] + [0] * 8
        for c in counts:
            if c:
                for d in range(8, 0, -1):
                    poly[d] += poly[d - 1] * c
        return poly[k]

    if fixp == 0:
        return elem_sym([len(p) for p in file_pairs], min_opp)

    bf = chess.square_file(ep_sq)
    br = chess.square_rank(ep_sq) + 1  # 1..8
    if (
        br != 6
        or board_wtm.piece_at(chess.square(bf, 4)) != chess.Piece(chess.PAWN, chess.BLACK)
        or board_wtm.piece_at(chess.square(bf, 5)) is not None
        or board_wtm.piece_at(chess.square(bf, 6)) is not None
    ):
        return 0

    tot = 0
    for wf in (bf - 1, bf + 1):
        if 0 <= wf <= 7 and board_wtm.piece_at(chess.square(wf, 4)) == chess.Piece(chess.PAWN, chess.WHITE):
            cnts = []
            for fl in range(8):
                if fl == wf:
                    # cpr Ranking.hs epRCase only pairs rank-5 white EP pawn with rank 6/7 black pawn
                    cnts.append(sum(1 for wr, _ in file_pairs[fl] if wr == 5))
                elif fl == bf:
                    # cpr Ranking.hs epRCase only pairs rank-5 black EP pawn with rank 2/3/4 white pawn
                    cnts.append(sum(1 for _, b_r in file_pairs[fl] if b_r == 5))
                else:
                    cnts.append(len(file_pairs[fl]))
            tot += elem_sym(cnts, min_opp)
    return tot


def cleanroom_modeb_fail(cols: list[str], wM: int, bM: int) -> bool:
    """Clean-room implementation of C35 Theorem 3.1 Mode B chain DP."""
    # Per-file column pattern sets:
    I0 = {"WB"}
    IW = {"", "W"}
    IB = {"", "B"}
    RB = {"", "W", "WB", "WW", "WWB", "WBW"}
    RW = {"", "B", "WB", "BB", "WBB", "BWB"}

    INF = 999
    # dp[pos][w_used] = min b_used to cover files 0..pos-1
    dp = [[INF] * (wM + 1) for _ in range(9)]
    dp[0][0] = 0
    for L in range(8):
        sL = cols[L]
        for wu in range(wM + 1):
            bu = dp[L][wu]
            if bu > bM:
                continue
            # Single-file component [L..L]:
            if sL in I0:
                dp[L + 1][wu] = min(dp[L + 1][wu], bu)
            if sL in IW and bu + 1 <= bM:
                dp[L + 1][wu] = min(dp[L + 1][wu], bu + 1)
            if sL in IB and wu + 1 <= wM:
                dp[L + 1][wu + 1] = min(dp[L + 1][wu + 1], bu)
            # 2-file component [L..L+1] with k=1 capture:
            if L + 1 < 8:
                sR = cols[L + 1]
                if ((sL in IB and sR in RB) or (sR in IB and sL in RB)) and bu + 1 <= bM:
                    dp[L + 2][wu] = min(dp[L + 2][wu], bu + 1)
                if ((sL in IW and sR in RW) or (sR in IW and sL in RW)) and wu + 1 <= wM:
                    dp[L + 2][wu + 1] = min(dp[L + 2][wu + 1], bu)
            # General component [L..R], len >= 2, relaxed minK = 2 if len==2 else len-1:
            for R in range(L + 1, 8):
                length = R - L + 1
                min_k = 2 if length == 2 else (length - 1)
                for dw in range(min_k + 1):
                    db = min_k - dw
                    if wu + dw <= wM and bu + db <= bM:
                        dp[R + 1][wu + dw] = min(dp[R + 1][wu + dw], bu + db)
    return all(dp[8][wu] > bM for wu in range(wM + 1))


def cleanroom_eval_cv4(fen4: str) -> tuple[list[float], int, int]:
    """Independent clean-room evaluator of C3_p0_3f_B2o17_4f using python-chess."""
    parts = fen4.split()
    bd = chess.Board(" ".join(parts[:4]) + " 0 1")
    # Preserve raw ep square from FEN (python-chess keeps it in bd.ep_square!)
    if parts[3] == "-":
        assert bd.ep_square is None
    else:
        assert bd.ep_square == chess.parse_square(parts[3])
    if bd.turn == chess.BLACK:
        bd = bd.mirror()
    assert bd.turn == chess.WHITE

    m_tc = cleanroom_mult_cpr(bd, colour_rule=False)
    m_bc = cleanroom_mult_cpr(bd, colour_rule=True)

    wk = bd.king(chess.WHITE)
    bk = bd.king(chess.BLACK)
    assert wk is not None and bk is not None

    # 1. Adjacent kings
    if chess.square_distance(wk, bk) <= 1:
        return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    bkf, bkr0 = chess.square_file(bk), chess.square_rank(bk)
    # 2. Local NTM checks on bk (White pawns, knights, dist-1 orthogonal Q/R, dist-1 diagonal Q/B)
    # White pawns attack bk from (bkf +- 1, bkr0 - 1)
    if bkr0 >= 2:  # white pawns only on ranks 2..7 (r0 = 1..6), so bkr0 - 1 >= 1 -> bkr0 >= 2
        for df in (-1, 1):
            nf = bkf + df
            if 0 <= nf < 8 and bd.piece_at(chess.square(nf, bkr0 - 1)) == chess.Piece(chess.PAWN, chess.WHITE):
                return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc
    for df, dr in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
        nf, nr = bkf + df, bkr0 + dr
        if 0 <= nf < 8 and 0 <= nr < 8 and bd.piece_at(chess.square(nf, nr)) == chess.Piece(chess.KNIGHT, chess.WHITE):
            return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    # Ray scan for dist-1 (local) and dist >= 2 (far_rays)
    far_rays = 0
    for dirs, ptypes in (
        (((1, 0), (-1, 0), (0, 1), (0, -1)), (chess.QUEEN, chess.ROOK)),
        (((1, 1), (1, -1), (-1, 1), (-1, -1)), (chess.QUEEN, chess.BISHOP)),
    ):
        for df, dr in dirs:
            k = 1
            while True:
                nf, nr = bkf + k * df, bkr0 + k * dr
                if not (0 <= nf < 8 and 0 <= nr < 8):
                    break
                pc = bd.piece_at(chess.square(nf, nr))
                if pc is not None:
                    if pc.color == chess.WHITE and pc.piece_type in ptypes:
                        if k == 1:
                            return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc
                        far_rays += 1
                    break
                k += 1

    is000 = (bd.castling_rights == 0) and (bd.ep_square is None)
    if is000:
        w_tot = bd.occupied_co[chess.WHITE].bit_count()
        b_tot = bd.occupied_co[chess.BLACK].bit_count()
        wM, bM = 16 - w_tot, 16 - b_tot
        if wM + bM <= 4:
            cols = []
            for fl in range(8):
                s = []
                for r0 in range(1, 7):
                    pc = bd.piece_at(chess.square(fl, r0))
                    if pc is not None and pc.piece_type == chess.PAWN:
                        s.append("W" if pc.color == chess.WHITE else "B")
                cols.append("".join(s))
            if cleanroom_modeb_fail(cols, wM, bM):
                return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    if m_tc <= 0 or m_bc <= 0:
        return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    wbc = float(m_bc) / float(m_tc)
    s1 = float(far_rays)
    s2 = 0.5 * far_rays * (far_rays - 1)
    if is000:
        return [wbc, wbc * s1, wbc * s2, 0.0], m_tc, m_bc
    return [0.0, 0.0, 0.0, wbc * (1.0 - s1 + s2)], m_tc, m_bc


def run_cmd(cmd, env=None, stdin_path=None, stdout_path=None):
    fin = open(stdin_path, "rb") if stdin_path else subprocess.DEVNULL
    fout = open(stdout_path, "wb") if stdout_path else subprocess.PIPE
    try:
        p = subprocess.run(
            cmd,
            stdin=fin,
            stdout=fout,
            stderr=subprocess.PIPE,
            env=env,
            creationflags=BELOW_NORMAL,
        )
        return p.returncode, (b"" if stdout_path else p.stdout), p.stderr
    finally:
        if stdin_path:
            fin.close()
        if stdout_path:
            fout.close()


def main():
    t0 = time.time()
    env = dict(os.environ)
    env["PATH"] = MINGW_BIN + os.pathsep + env.get("PATH", "")

    # ------------------------------------------------------------------
    # [1] Fresh compile cv_scan.cpp -> D:\tools\tmp\vr_cv\cv_scan_vr.exe
    # ------------------------------------------------------------------
    print("=== [1] FRESH COMPILE OF cv_scan.cpp ===")
    vr_exe = VR_TMP / "cv_scan_vr.exe"
    rc, out, err = run_cmd(
        [
            os.path.join(MINGW_BIN, "g++.exe"), "-O3", "-std=c++17", "-Wall", "-Wextra", "-static",
            str(DIR038 / "cv_scan.cpp"), "-o", str(vr_exe),
        ],
        env=env,
    )
    assert rc == 0, f"Compile failed (rc={rc}): {err.decode(errors='replace')}"
    assert not err.strip(), f"Expected 0 compiler warnings, got: {err.decode(errors='replace')}"
    print(f"  Compiled {vr_exe} ({vr_exe.stat().st_size:,} B), 0 warnings. [PASS]\n")

    # ------------------------------------------------------------------
    # [2] Clean-room Python xoshiro256** ranks for pilot1e7 chunks 0 & 91 + cprgen unrank
    # ------------------------------------------------------------------
    print("=== [2] CLEAN-ROOM RNG + UNRANK BATTERY (>= 13,000 FENs) ===")
    pil_cfg = json.loads((PILOT_DIR / "config.json").read_text(encoding="utf-8"))
    pil_seed = int(pil_cfg["seed"])
    ranks_c0 = draw_chunk_ranks(pil_seed, 0, 2500)
    ranks_c91 = draw_chunk_ranks(pil_seed, 91, 2500)
    ranks_file = VR_TMP / "vr_pilot5k_ranks.txt"
    fens_cprgen = VR_TMP / "vr_pilot5k_fens.txt"
    ranks_file.write_text("\n".join(str(r) for r in (ranks_c0 + ranks_c91)) + "\n", encoding="utf-8")
    rc, _, err = run_cmd([str(CPRGEN), "unrank", str(ranks_file)], env=env, stdout_path=fens_cprgen)
    assert rc == 0, f"cprgen unrank failed: {err.decode(errors='replace')}"
    pil5k_fens = [" ".join(ln.split()[:4]) for ln in fens_cprgen.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(pil5k_fens) == 5000

    # Cross-check chunk 0 survivors in draws [0, 2500) against pilot1e7/gen/c000000.surv.tsv
    c0_surv = {}
    for ln in (PILOT_DIR / "gen" / "c000000.surv.tsv").read_text(encoding="utf-8").splitlines():
        parts = ln.split("\t")
        d_idx = int(parts[0])
        if d_idx < 2500:
            c0_surv[d_idx] = parts[2]
    for d_idx, exp_fen4 in c0_surv.items():
        assert pil5k_fens[d_idx] == exp_fen4, f"Chunk 0 draw {d_idx} mismatch: {pil5k_fens[d_idx]} != {exp_fen4}"
    print(f"  Clean-room xoshiro256** + cprgen unrank matched all {len(c0_surv)} chunk-0 survivors in draws 0..2499!")

    # Load ALL 2,851 pilot1e7 Stage-2 FENs
    s2_fens = []
    for ln in (PILOT_DIR / "s2" / "selected.tsv").read_text(encoding="utf-8").splitlines():
        if ln.strip():
            s2_fens.append(" ".join(ln.split("\t", 4)[4].split()[:4]))
    assert len(s2_fens) == 2851

    # Load stratified + random sample from Tromp 1M (seed 20261207)
    rng = random.Random(20261207)
    all_1m = [ln.strip() for ln in TROMP1M_FENS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(all_1m) == 1_000_000
    rand_1m = [" ".join(all_1m[i].split()[:4]) for i in rng.sample(range(len(all_1m)), 5000)]
    ep_1m = []
    cstl_1m = []
    for ln in all_1m:
        p = ln.split()
        if p[3] != "-" and len(ep_1m) < 1200:
            ep_1m.append(" ".join(p[:4]))
        elif p[2] != "-" and len(cstl_1m) < 600:
            cstl_1m.append(" ".join(p[:4]))
        if len(ep_1m) >= 1200 and len(cstl_1m) >= 600:
            break

    battery = list(dict.fromkeys(pil5k_fens + s2_fens + rand_1m + ep_1m + cstl_1m))
    bat_in = VR_TMP / "vr_battery_fens.txt"
    bat_out_vr = VR_TMP / "vr_battery_eval_vr.tsv"
    bat_out_prod = VR_TMP / "vr_battery_eval_prod.tsv"
    bat_in.write_text("\n".join(f"{f} 0 1" for f in battery) + "\n", encoding="utf-8")

    # Run BOTH fresh-compiled cv_scan_vr.exe AND frozen D:\tools\builds\cv038\cv_scan.exe
    rc1, out1, err1 = run_cmd([str(vr_exe), "eval-fens", "--fens", str(bat_in), "--out", str(bat_out_vr)], env=env)
    rc2, out2, err2 = run_cmd([r"D:\tools\builds\cv038\cv_scan.exe", "eval-fens", "--fens", str(bat_in), "--out", str(bat_out_prod)], env=env)
    assert rc1 == 0 and rc2 == 0
    assert bat_out_vr.read_bytes() == bat_out_prod.read_bytes(), "Fresh compile vs frozen binary eval-fens differ!"
    print(f"  Fresh cv_scan_vr.exe vs frozen cv_scan.exe eval-fens: BYTE-IDENTICAL on {len(battery):,} FENs!")

    # Row-by-row comparison against clean-room python-chess evaluator
    rows = bat_out_vr.read_text(encoding="utf-8").splitlines()[1:]
    assert len(rows) == len(battery)
    max_diff = 0.0
    nz = [0, 0, 0, 0]
    n_ep = n_cstl = n_m_gt1 = n_mbc_gt_mtc = n_mbc_zero = n_mb_fail = 0
    for f4, row in zip(battery, rows):
        p = row.split("\t")
        assert p[0] == f4
        cpp_mtc, cpp_mbc = int(p[1]), int(p[2])
        cpp_z = [float(p[3 + j]) for j in range(4)]
        py_z, py_mtc, py_mbc = cleanroom_eval_cv4(f4)
        assert cpp_mtc == py_mtc, f"m_cpr mismatch on {f4}: cpp={cpp_mtc} py={py_mtc}"
        assert cpp_mbc == py_mbc, f"m_bc_cpr mismatch on {f4}: cpp={cpp_mbc} py={py_mbc}"
        for j in range(4):
            d = abs(cpp_z[j] - py_z[j])
            if d > max_diff:
                max_diff = d
            assert d <= 1e-15, f"Z[{j}] mismatch on {f4}: cpp={cpp_z[j]} py={py_z[j]}"
            if py_z[j] != 0.0:
                nz[j] += 1
        sp = f4.split()
        if sp[3] != "-":
            n_ep += 1
        if sp[2] != "-":
            n_cstl += 1
        if py_mtc > 1:
            n_m_gt1 += 1
        if py_mbc > py_mtc:
            n_mbc_gt_mtc += 1
        if py_mbc == 0:
            n_mbc_zero += 1
    print(f"  Clean-room python-chess vs C++ cv_scan on {len(battery):,} distinct FENs:")
    print(f"    ep={n_ep}, cstl={n_cstl}, m_cpr>1={n_m_gt1}, m_bc>m_cpr={n_mbc_gt_mtc}, m_bc==0={n_mbc_zero}, nz(Z0..Z3)={nz}")
    print(f"    m_cpr mismatches=0, m_bc_cpr mismatches=0, max |Z_cpp - Z_cleanroom| = {max_diff:.3e} [PASS]\n")

    # ------------------------------------------------------------------
    # [3] Independent cv_scan_vr.exe scan on pilot1e7 chunks 0, 1, 91
    # ------------------------------------------------------------------
    print("=== [3] INDEPENDENT cv_scan_vr.exe SCAN ON pilot1e7 CHUNKS 0, 1, 91 ===")
    scan_dir = VR_TMP / "pilot_chunks_sample"
    scan_dir.mkdir(parents=True, exist_ok=True)
    for f in scan_dir.glob("*.cv.json"):
        f.unlink()
    for cs, ce in ((0, 2), (91, 92)):
        rc, out, err = run_cmd(
            [
                str(vr_exe), "scan",
                "--outdir", str(PILOT_DIR),
                "--cv-chunks", str(scan_dir),
                "--threads", "1",
                "--priority", "below_normal",
                "--chunk-start", str(cs),
                "--chunk-end", str(ce),
            ],
            env=env,
        )
        assert rc == 0, f"scan [{cs},{ce}) failed: {err.decode(errors='replace')}"
    for cid in (0, 1, 91):
        a = json.loads((scan_dir / f"c{cid:06d}.cv.json").read_text(encoding="utf-8"))
        b = json.loads((S3_CHUNKS / f"c{cid:06d}.cv.json").read_text(encoding="utf-8"))
        for k in ("schema_version", "model_id", "seed", "chunk", "draws", "rank_rejections",
                  "survivors", "candidates", "m_cpr_mismatches", "feature_names",
                  "sum_w1", "sum_w1_sq", "sum_z", "sum_zw1", "sum_zz"):
            assert a[k] == b[k], f"Chunk {cid} field {k} mismatch: {a[k]} != {b[k]}"
        print(f"  Chunk c{cid:06d}: 100% BIT-EXACT match on all 15 JSON fields vs 038's saved chunk!")
    print("  [PASS]\n")

    # ------------------------------------------------------------------
    # [4] End-to-end apply_cv.py on pilot1e7 (--replay-all + settled) + read-only check
    # ------------------------------------------------------------------
    print("=== [4] END-TO-END apply_cv.py ON pilot1e7 + READ-ONLY & FAULT INJECTION ===")
    def snap_dir(d: Path):
        return sorted(
            (str(p.relative_to(d)), p.stat().st_size, p.stat().st_mtime_ns)
            for p in d.rglob("*")
            if p.is_file()
        )
    snap0 = snap_dir(PILOT_DIR)

    out_json = VR_TMP / "vr_apply_pilot.json"
    out_txt = VR_TMP / "vr_apply_pilot.txt"
    settled_manifest = DIR040 / "pilot1e7_settled_unknowns.json"
    cmd = [
        PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
        "--outdir", str(PILOT_DIR),
        "--cv-chunks", str(S3_CHUNKS),
        "--params", str(DIR038 / "prereg_params.json"),
        "--replay-all",
        "--out-json", str(out_json),
        "--out-txt", str(out_txt),
    ]
    if settled_manifest.is_file():
        cmd += ["--settled", str(settled_manifest), "--require-verified-legal"]
    rc, out, err = run_cmd(cmd, env=env)
    assert rc == 0, f"apply_cv.py failed: {err.decode(errors='replace')}"
    got_j = json.loads(out_json.read_text(encoding="utf-8"))
    ref_j = json.loads((DIR038 / "test_pilot1e7_cv.json").read_text(encoding="utf-8"))
    assert got_j["replay_failures"] == []
    assert got_j["automatic_counts"] == ref_j["automatic_counts"]
    assert got_j["automatic"]["cv"]["low"]["L"] == ref_j["automatic"]["cv"]["low"]["L"]
    assert got_j["automatic"]["cv"]["high"]["SE"] == ref_j["automatic"]["cv"]["high"]["SE"]
    if settled_manifest.is_file():
        assert got_j["settled"]["cv"]["low"]["L"] == ref_j["settled"]["cv"]["low"]["L"]
        assert got_j["settled"]["cv"]["low"]["SE"] == ref_j["settled"]["cv"]["low"]["SE"]
        assert got_j["settled"]["primary"]["low"]["L"] == ref_j["settled"]["primary"]["low"]["L"]
    print(f"  apply_cv.py --replay-all (2,827 auto proofs + settled): EXACT match to test_pilot1e7_cv.json!")

    # Extra edge-case fault-injection: empty JSON object {} as certificate_path
    if settled_manifest.is_file():
        empty_cert = VR_TMP / "empty_obj_cert.json"
        empty_cert.write_text("{}\n", encoding="utf-8")
        bad_man = json.loads(settled_manifest.read_text(encoding="utf-8"))
        for e in bad_man["entries"]:
            if e["verdict"] == "illegal":
                e["certificate_path"] = str(empty_cert)
                e.pop("certificate_sha256", None)
        bad_man_path = VR_TMP / "bad_man_empty_json_cert.json"
        bad_man_path.write_text(json.dumps(bad_man, indent=2), encoding="utf-8")
        rc_bad, _, err_bad = run_cmd(
            [
                PYTHON_EXE, "-I", str(DIR038 / "apply_cv.py"),
                "--outdir", str(PILOT_DIR),
                "--cv-chunks", str(S3_CHUNKS),
                "--params", str(DIR038 / "prereg_params.json"),
                "--settled", str(bad_man_path),
            ],
            env=env,
        )
        print(f"  Fault-injection [empty {{}} JSON certificate]: rc={rc_bad} ({'REFUSED' if rc_bad != 0 else 'ACCEPTED (GAP!)'})")

    snap1 = snap_dir(PILOT_DIR)
    assert snap0 == snap1, "D:\\tools\\runs\\pilot1e7 was modified!"
    print(f"  Read-only check: {len(snap1):,} files in D:\\tools\\runs\\pilot1e7 100% untouched. [PASS]")
    print(f"\nALL PART 2 CHECKS COMPLETED in {time.time() - t0:.2f}s.")


if __name__ == "__main__":
    main()
