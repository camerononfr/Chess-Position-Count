#!/usr/bin/env python3
"""Experiment 038: Frozen post-run secondary Control-Variate (CV) analyzer.

Applies the pre-registered, frozen 4-feature control variate (model C3_p0_3f_B2o17_4f)
from prereg_params.json to:
  - A two-phase pipeline run directory (--mode run, default): joins unmodified
    <outdir>/{config.json, s1/c*.done.json, s2/selected.tsv, results/{s2_results.txt, replay.tsv}}
    with per-chunk CV sufficient statistics from `cv_scan.exe scan` (--cv-chunks),
    and optionally an explicit verified settlement manifest (--settled) matching
    `experiments/040-post-run-checklist/settled_unknowns_schema.json`.
  - A 1-phase FEN-list scan (--mode 1m): analyzes output of `cv_scan.exe scan-fens`
    (used for external OOS validation on Tromp's 1M sample).

Strictly READ-ONLY on `--outdir` (refuses to write `--out-json` or `--out-txt` inside `--outdir`).

Usage:
    D:\\tools\\venv\\Scripts\\python.exe -I experiments\\038-cv-preregistration\\apply_cv.py \\
        --outdir <run_dir> --cv-chunks <cv_chunks_dir> \\
        [--params experiments\\038-cv-preregistration\\prereg_params.json] \\
        [--settled <settled_unknowns.json>] \\
        [--out-json <path>] [--out-txt <path>] [--replay-all] [--require-verified-legal]

    D:\\tools\\venv\\Scripts\\python.exe -I experiments\\038-cv-preregistration\\apply_cv.py \\
        --mode 1m --scan-json <tromp1m_cv.json> \\
        [--params experiments\\038-cv-preregistration\\prereg_params.json] \\
        [--out-json <path>] [--out-txt <path>]
"""
from __future__ import annotations

import argparse
import ctypes
import glob
import hashlib
import io
import json
import math
import os
import re
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import chess
import chess.pgn

if os.name == "nt":
    ctypes.windll.kernel32.SetPriorityClass(
        ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
    )

DEFAULT_PARAMS_PATH = Path(__file__).resolve().parent / "prereg_params.json"

NULL_MOVE_TOKENS_LOWER = {"--", "z0", "0000", "@@@@"}
ALLOWED_VERIFIER_VERDICTS = {"PASS", "PROVEN ILLEGAL", "PROVEN_ILLEGAL", "VERIFIED", "CONFIRMED"}
START_FEN4 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
FEN4_RE = re.compile(r"^\S+ [wb] (?:K?Q?k?q?|-) (?:[a-h][36]|-)$")

OSTERLUND_REF = {
    "L": 4.823692e44,
    "SE": 0.001974e44,
    "CI95": [4.819822e44, 4.827561e44],
}


class CVAnalysisError(ValueError):
    """Raised on any schema, parity, proof-replay, or integrity failure."""


# ------------------------------------------------------------------------------------------------
# Pure-Python math helpers (exact chi2_4 p-value, exact Student-t quantile, 4x4 linear algebra)
# ------------------------------------------------------------------------------------------------
def chi2_survival_even(q: float, df: int) -> float:
    """Exact survival function P(chi^2_df >= q) for even df >= 2."""
    if df < 2 or (df % 2) != 0:
        raise CVAnalysisError(f"Expected even df >= 2, got {df}")
    if q <= 0.0:
        return 1.0
    half_q = 0.5 * q
    m = df // 2
    term = 1.0
    total = 1.0
    for j in range(1, m):
        term *= half_q / j
        total += term
    return math.exp(-half_q) * total


def normal_two_sided_p(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2.0))


def _student_t_cdf_pos(t: float, df: int) -> float:
    """High-accuracy Student-t CDF for t >= 0 via composite Simpson integration."""
    if t <= 0.0:
        return 0.5
    log_c = math.lgamma(0.5 * (df + 1)) - math.lgamma(0.5 * df) - 0.5 * math.log(df * math.pi)
    c = math.exp(log_c)
    exp_pow = -0.5 * (df + 1)

    def pdf(x: float) -> float:
        return c * ((1.0 + (x * x) / df) ** exp_pow)

    n_panels = 400
    h = t / n_panels
    s = pdf(0.0) + pdf(t)
    for k in range(1, n_panels):
        w = 4.0 if (k & 1) else 2.0
        s += w * pdf(k * h)
    return 0.5 + s * h / 3.0


def student_t_quantile(df: int, prob: float = 0.975) -> float:
    """Exact Student-t quantile t_{df, prob} (prob in (0.5, 1)) via bisection to 1e-12."""
    if df < 1:
        raise CVAnalysisError(f"Student-t requires df >= 1, got {df}")
    if not (0.5 < prob < 1.0):
        raise CVAnalysisError(f"Expected prob in (0.5, 1), got {prob}")
    lo, hi = 0.0, 2.0
    while _student_t_cdf_pos(hi, df) < prob:
        hi *= 2.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _student_t_cdf_pos(mid, df) < prob:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13:
            break
    return 0.5 * (lo + hi)


def solve_linear_system(A: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for small k x k systems (k = 4)."""
    k = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(k):
        piv = max(range(col, k), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-30:
            raise CVAnalysisError(f"Singular covariance matrix at pivot {col}")
        if piv != col:
            M[col], M[piv] = M[piv], M[col]
        pv = M[col][col]
        for j in range(col, k + 1):
            M[col][j] /= pv
        for r in range(k):
            if r == col:
                continue
            fac = M[r][col]
            if fac != 0.0:
                for j in range(col, k + 1):
                    M[r][j] -= fac * M[col][j]
    return [M[i][k] for i in range(k)]


def dot(a: list[float], b: list[float]) -> float:
    return math.fsum(x * y for x, y in zip(a, b))


def quad_form(v: list[float], M: list[list[float]]) -> float:
    return math.fsum(v[i] * M[i][j] * v[j] for i in range(len(v)) for j in range(len(v)))


# ------------------------------------------------------------------------------------------------
# Pure-Python Frozen 4-Feature Evaluator (100% bit-exact parity with cv_scan.cpp eval_cv4)
# ------------------------------------------------------------------------------------------------
_KN_DIRS = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
_OR_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
_DI_DIRS = ((1, 1), (1, -1), (-1, 1), (-1, -1))


def _sq_of(fl: int, r: int) -> int:
    return 8 * (r - 1) + fl


def _is_light_fr(fl: int, r: int) -> bool:
    return ((fl + r) & 1) == 0


def _parse_fen4_to_wtm(fen4: str) -> tuple[list[str], int, int, int]:
    """Parse 4-field FEN into WTM-normalized (board[64], cstl, ep_f, ep_r).
    board index is 8*(r-1)+fl for r=1..8, fl=0..7; cstl bits: 1=K, 2=Q, 4=k, 8=q (after WTM norm).
    """
    parts = fen4.split()
    if len(parts) < 4:
        raise CVAnalysisError(f"Malformed FEN4: {fen4!r}")
    bd_s, side, cs, ep = parts[:4]
    d = ["."] * 64
    idx = 0
    for ch in bd_s:
        if ch == "/":
            continue
        if "1" <= ch <= "8":
            idx += ord(ch) - ord("0")
        else:
            if idx >= 64:
                raise CVAnalysisError(f"Board overflow in FEN: {fen4!r}")
            d[idx] = ch
            idx += 1
    if idx != 64:
        raise CVAnalysisError(f"Board length {idx} != 64 in FEN: {fen4!r}")

    wtm = side == "w"
    if side not in ("w", "b"):
        raise CVAnalysisError(f"Invalid side to move in FEN: {fen4!r}")

    castle = 0
    if cs != "-":
        for ch in cs:
            if ch == "q":
                castle |= 1
            elif ch == "k":
                castle |= 2
            elif ch == "Q":
                castle |= 4
            elif ch == "K":
                castle |= 8
            else:
                raise CVAnalysisError(f"Invalid castling char {ch!r} in FEN: {fen4!r}")

    ep_sq = 0
    if ep != "-":
        ep_sq = (8 - (ord(ep[1]) - ord("0"))) * 8 + (ord(ep[0]) - ord("a"))

    wb = ["."] * 64
    if wtm:
        for r in range(1, 9):
            base_d = (8 - r) * 8
            base_w = (r - 1) * 8
            for fl in range(8):
                wb[base_w + fl] = d[base_d + fl]
        cstl = (((castle >> 3) & 1) << 0) | (((castle >> 2) & 1) << 1) | (((castle >> 1) & 1) << 2) | ((castle & 1) << 3)
        ep_f = (ep_sq % 8) if ep_sq else -1
        ep_r = (8 - ep_sq // 8) if ep_sq else -1
    else:
        for r in range(1, 9):
            base_d = (8 - r) * 8
            base_w = (8 - r) * 8  # wait: 9 - r -> index (9 - r - 1)*8 = (8 - r)*8
            for fl in range(8):
                wb[base_w + fl] = d[base_d + fl].swapcase()
        cstl = (((castle >> 1) & 1) << 0) | ((castle & 1) << 1) | (((castle >> 3) & 1) << 2) | (((castle >> 2) & 1) << 3)
        ep_f = (ep_sq % 8) if ep_sq else -1
        ep_r = (ep_sq // 8 + 1) if ep_sq else -1
    return wb, cstl, ep_f, ep_r


def _poly_coeff(cnts: list[int], k: int) -> int:
    if k < 0 or k > 8:
        return 0
    dp = [0] * 9
    dp[0] = 1
    for c in cnts:
        if c == 0:
            continue
        for j in range(8, 0, -1):
            dp[j] += dp[j - 1] * c
    return dp[k]


def _calc_mult_wtm_py(wb: list[str], cstl: int, ep_f: int, ep_r: int, colour_rule: bool, head_tables: bool) -> int:
    fixwr = (1 if (cstl & 1) else 0) + (1 if (cstl & 2) else 0)
    fixbr = (1 if (cstl & 4) else 0) + (1 if (cstl & 8) else 0)
    fixp = 1 if ep_f >= 0 else 0

    wP, bP = -fixp, -fixp
    wQ, wR, wLB, wDB, wN = 0, -fixwr, 0, 0, 0
    bQ, bR, bLB, bDB, bN = 0, -fixbr, 0, 0, 0
    for r in range(1, 9):
        row_base = 8 * (r - 1)
        for fl in range(8):
            ch = wb[row_base + fl]
            if ch == ".":
                continue
            if ch == "P":
                wP += 1
            elif ch == "p":
                bP += 1
            elif ch == "Q":
                wQ += 1
            elif ch == "q":
                bQ += 1
            elif ch == "R":
                wR += 1
            elif ch == "r":
                bR += 1
            elif ch == "N":
                wN += 1
            elif ch == "n":
                bN += 1
            elif ch == "B":
                if _is_light_fr(fl, r):
                    wLB += 1
                else:
                    wDB += 1
            elif ch == "b":
                if _is_light_fr(fl, r):
                    bLB += 1
                else:
                    bDB += 1

    wb_tot = wLB + wDB
    bb_tot = bLB + bDB
    wbp = (max(0, wLB - 1) + max(0, wDB - 1)) if colour_rule else max(0, wb_tot - 2)
    bbp = (max(0, bLB - 1) + max(0, bDB - 1)) if colour_rule else max(0, bb_tot - 2)
    wproms = max(0, wQ - 1) + max(0, wR - (2 - fixwr)) + wbp + max(0, wN - 2)
    bproms = max(0, bQ - 1) + max(0, bR - (2 - fixbr)) + bbp + max(0, bN - 2)
    np = 8 - fixp
    if wP < 0 or bP < 0 or wR < 0 or bR < 0:
        return 0
    if wP + wproms > np or bP + bproms > np:
        return 0

    wtot = fixp + fixwr + wP + 1 + wQ + wR + wb_tot + wN
    btot = fixp + fixbr + bP + 1 + bQ + bR + bb_tot + bN
    caps = 32 - wtot - btot
    maxuwp = (np - bP - bproms) + caps - wproms
    maxubp = (np - wP - wproms) + caps - bproms
    if maxuwp < 0 or maxubp < 0:
        return 0
    min_opp = max(0, fixp + wP - maxuwp)

    fp: list[list[tuple[int, int]]] = [[] for _ in range(8)]
    for fl in range(8):
        last_w = -1
        for r in range(2, 8):
            ch = wb[_sq_of(fl, r)]
            if ch == "P":
                last_w = r
            elif ch == "p":
                if last_w != -1:
                    fp[fl].append((last_w, r))
                    last_w = -1
    fn = [len(fp[fl]) for fl in range(8)]
    if fixp == 0:
        return _poly_coeff(fn, min_opp)

    bf = ep_f
    if ep_r != 6 or wb[_sq_of(bf, 5)] != "p" or wb[_sq_of(bf, 6)] != "." or wb[_sq_of(bf, 7)] != ".":
        return 0
    total = 0
    for df in (-1, 1):
        wf = bf + df
        if wf < 0 or wf > 7 or wb[_sq_of(wf, 5)] != "P":
            continue
        cnts = [0] * 8
        for fl in range(8):
            if head_tables or (fl != wf and fl != bf):
                cnts[fl] = fn[fl]
            elif fl == wf:
                cnts[fl] = sum(1 for wr, _ in fp[fl] if wr == 5)
            else:
                cnts[fl] = sum(1 for _, br in fp[fl] if br == 5)
        total += _poly_coeff(cnts, min_opp)
    return total


def _classify_col_py(s: str) -> int:
    m = 0
    if s == "WB":
        m |= 1
    if s in ("", "W"):
        m |= 2
    if s in ("", "B"):
        m |= 4
    if s in ("", "W", "WB", "WW", "WWB", "WBW"):
        m |= 8
    if s in ("", "B", "WB", "BB", "WBB", "BWB"):
        m |= 16
    return m


def _mode_b_fail_py(role: list[int], max_w: int, max_b: int) -> bool:
    INF = 99
    dp = [[INF] * (max_w + 1) for _ in range(9)]
    dp[0][0] = 0
    for L in range(8):
        for wu in range(max_w + 1):
            bu = dp[L][wu]
            if bu > max_b:
                continue
            if role[L] & 1:
                if bu < dp[L + 1][wu]:
                    dp[L + 1][wu] = bu
            if (role[L] & 2) and bu + 1 <= max_b:
                if bu + 1 < dp[L + 1][wu]:
                    dp[L + 1][wu] = bu + 1
            if (role[L] & 4) and wu + 1 <= max_w:
                if bu < dp[L + 1][wu + 1]:
                    dp[L + 1][wu + 1] = bu
            if L + 1 < 8:
                k1b = ((role[L] & 4) and (role[L + 1] & 8)) or ((role[L + 1] & 4) and (role[L] & 8))
                k1w = ((role[L] & 2) and (role[L + 1] & 16)) or ((role[L + 1] & 2) and (role[L] & 16))
                if k1b and bu + 1 <= max_b and bu + 1 < dp[L + 2][wu]:
                    dp[L + 2][wu] = bu + 1
                if k1w and wu + 1 <= max_w and bu < dp[L + 2][wu + 1]:
                    dp[L + 2][wu + 1] = bu
            for R in range(L + 1, 8):
                length = R - L + 1
                min_k = 2 if length == 2 else (length - 1)
                for dw in range(0, min(min_k, max_w - wu) + 1):
                    db = min_k - dw
                    if bu + db <= max_b and bu + db < dp[R + 1][wu + dw]:
                        dp[R + 1][wu + dw] = bu + db
    return not any(dp[8][wu] <= max_b for wu in range(max_w + 1))


def eval_cv4_py(fen4: str) -> tuple[list[float], int, int]:
    """Pure-Python evaluator of the frozen 4-feature vector C3_p0_3f_B2o17_4f.
    Returns (z[4], m_cpr, m_bc_cpr). Must match cv_scan.cpp eval_cv4 identically.
    """
    wb, cstl, ep_f, ep_r = _parse_fen4_to_wtm(fen4)
    m_tc = _calc_mult_wtm_py(wb, cstl, ep_f, ep_r, colour_rule=False, head_tables=False)
    m_bc = _calc_mult_wtm_py(wb, cstl, ep_f, ep_r, colour_rule=True, head_tables=False)

    wkf = wkr = bkf = bkr = -1
    w_tot = b_tot = 0
    cols: list[list[str]] = [[] for _ in range(8)]
    for fl in range(8):
        for r in range(1, 9):
            ch = wb[_sq_of(fl, r)]
            if ch == ".":
                continue
            if ch == "K":
                wkf, wkr = fl, r
                w_tot += 1
            elif ch == "k":
                bkf, bkr = fl, r
                b_tot += 1
            elif "A" <= ch <= "Z":
                w_tot += 1
                if ch == "P":
                    cols[fl].append("W")
            elif "a" <= ch <= "z":
                b_tot += 1
                if ch == "p":
                    cols[fl].append("B")

    if wkf < 0 or bkf < 0:
        raise CVAnalysisError(f"King missing in FEN: {fen4!r}")
    if max(abs(wkf - bkf), abs(wkr - bkr)) <= 1:
        return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    if bkr >= 3:
        if bkf > 0 and wb[_sq_of(bkf - 1, bkr - 1)] == "P":
            return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc
        if bkf < 7 and wb[_sq_of(bkf + 1, bkr - 1)] == "P":
            return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc
    for df, dr in _KN_DIRS:
        fl, r = bkf + df, bkr + dr
        if 0 <= fl < 8 and 1 <= r <= 8 and wb[_sq_of(fl, r)] == "N":
            return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    far_rays = 0
    for df, dr in _OR_DIRS:
        k = 1
        while True:
            fl, r = bkf + k * df, bkr + k * dr
            if not (0 <= fl < 8 and 1 <= r <= 8):
                break
            ch = wb[_sq_of(fl, r)]
            if ch != ".":
                if ch in ("Q", "R"):
                    if k == 1:
                        return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc
                    far_rays += 1
                break
            k += 1
    for df, dr in _DI_DIRS:
        k = 1
        while True:
            fl, r = bkf + k * df, bkr + k * dr
            if not (0 <= fl < 8 and 1 <= r <= 8):
                break
            ch = wb[_sq_of(fl, r)]
            if ch != ".":
                if ch in ("Q", "B"):
                    if k == 1:
                        return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc
                    far_rays += 1
                break
            k += 1

    is000 = cstl == 0 and ep_f < 0
    if is000:
        wM = 16 - w_tot
        bM = 16 - b_tot
        if wM + bM <= 4:
            roles = [_classify_col_py("".join(cols[fl])) for fl in range(8)]
            if _mode_b_fail_py(roles, wM, bM):
                return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    if m_tc <= 0 or m_bc <= 0:
        return [0.0, 0.0, 0.0, 0.0], m_tc, m_bc

    wbc = float(m_bc) / float(m_tc)
    s1 = float(far_rays)
    s2 = 0.5 * float(far_rays) * float(far_rays - 1)
    if is000:
        return [wbc, wbc * s1, wbc * s2, 0.0], m_tc, m_bc
    return [0.0, 0.0, 0.0, wbc * (1.0 - s1 + s2)], m_tc, m_bc


# ------------------------------------------------------------------------------------------------
# Run & Settled Manifest I/O + Strict Validation (100% compatible with settled_unknowns_schema.json)
# ------------------------------------------------------------------------------------------------
def read_lines(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8") as f:
        return [ln.rstrip("\r\n") for ln in f if ln.strip()]


def fen4_of_line(line: str) -> str:
    parts = line.split()
    if len(parts) < 4:
        raise CVAnalysisError(f"Malformed FEN line: {line!r}")
    return " ".join(parts[:4])


def status_of_line(line: str) -> str:
    parts = line.split()
    return parts[6].rstrip(":") if len(parts) > 6 else "missing"


def board_fen4(board: chess.Board) -> str:
    return " ".join(board.fen(en_passant="legal").split()[:4])


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_path_inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def detect_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for p in (cur, *cur.parents):
        if (p / "AGENTS.md").is_file() and (p / "CLAIMS.md").is_file():
            return p
    return cur


def resolve_ref_path(raw: str, repo_root: Path, manifest_dir: Path) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p
    cand_repo = repo_root / p
    if cand_repo.exists():
        return cand_repo
    cand_man = manifest_dir / p
    if cand_man.exists():
        return cand_man
    return cand_repo


def _clean_san_tokens(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        tokens = [str(t).strip() for t in raw if str(t).strip()]
    elif isinstance(raw, str):
        tokens = raw.strip().split()
    else:
        raise CVAnalysisError(f"proof_san must be string or list, got {type(raw).__name__}")
    out: list[str] = []
    for tok in tokens:
        if re.fullmatch(r"\d+\.+", tok) or tok in ("*", "1-0", "0-1", "1/2-1/2"):
            continue
        out.append(tok)
    return out


def _clean_uci_tokens(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()]
    if isinstance(raw, str):
        return raw.strip().split()
    raise CVAnalysisError(f"proof_uci must be string or list, got {type(raw).__name__}")


def replay_san_proof(target_fen4: str, raw_san: str | list[str]) -> list[str]:
    tokens = _clean_san_tokens(raw_san)
    if not tokens and target_fen4 != START_FEN4:
        raise CVAnalysisError(f"Empty SAN proof for {target_fen4}")
    board = chess.Board()
    uci: list[str] = []
    for ply_idx, tok in enumerate(tokens, start=1):
        if tok.lower() in NULL_MOVE_TOKENS_LOWER:
            raise CVAnalysisError(f"Null move rejected at ply {ply_idx}: {tok!r}")
        try:
            mv = board.parse_san(tok)
        except Exception as exc:  # noqa: BLE001
            raise CVAnalysisError(f"Illegal/unparseable SAN move at ply {ply_idx} ({tok!r}): {exc}") from exc
        if not mv or mv == chess.Move.null() or not board.is_legal(mv):
            raise CVAnalysisError(f"Non-FIDE-legal move at ply {ply_idx}: {tok!r}")
        board.push(mv)
        uci.append(mv.uci())
    got = board_fen4(board)
    if got != target_fen4:
        raise CVAnalysisError(f"SAN replay target mismatch: reached {got!r}, expected {target_fen4!r}")
    return uci


def replay_uci_proof(target_fen4: str, raw_uci: str | list[str]) -> list[str]:
    tokens = _clean_uci_tokens(raw_uci)
    if not tokens and target_fen4 != START_FEN4:
        raise CVAnalysisError(f"Empty UCI proof for {target_fen4}")
    board = chess.Board()
    uci: list[str] = []
    for ply_idx, tok in enumerate(tokens, start=1):
        if tok.lower() in NULL_MOVE_TOKENS_LOWER:
            raise CVAnalysisError(f"Null move rejected at ply {ply_idx}: {tok!r}")
        try:
            mv = chess.Move.from_uci(tok)
        except Exception as exc:  # noqa: BLE001
            raise CVAnalysisError(f"Invalid UCI move at ply {ply_idx} ({tok!r}): {exc}") from exc
        if not mv or mv == chess.Move.null() or not board.is_legal(mv):
            raise CVAnalysisError(f"Non-FIDE-legal UCI move at ply {ply_idx}: {tok!r}")
        board.push(mv)
        uci.append(mv.uci())
    got = board_fen4(board)
    if got != target_fen4:
        raise CVAnalysisError(f"UCI replay target mismatch: reached {got!r}, expected {target_fen4!r}")
    return uci


def replay_pgn_proof(target_fen4: str, pgn_text: str) -> list[str]:
    if not isinstance(pgn_text, str) or not pgn_text.strip():
        raise CVAnalysisError(f"Empty PGN proof for {target_fen4}")
    no_headers = "\n".join(ln for ln in pgn_text.splitlines() if not ln.lstrip().startswith("["))
    no_comments = re.sub(r"\{[^}]*\}", " ", no_headers)
    for tok in re.split(r"\s+", no_comments.strip()):
        cleaned = re.sub(r"^\d+\.+", "", tok)
        if cleaned.lower() in NULL_MOVE_TOKENS_LOWER:
            raise CVAnalysisError(f"Null move rejected in PGN: {tok!r}")
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None or game.errors:
        raise CVAnalysisError(f"Invalid PGN for {target_fen4}: {getattr(game, 'errors', None)}")
    if "FEN" in game.headers or game.headers.get("SetUp") == "1":
        raise CVAnalysisError(f"PGN must start from standard S_0 (no [FEN]/[SetUp]): {target_fen4}")
    board = chess.Board()
    uci: list[str] = []
    for ply_idx, mv in enumerate(game.mainline_moves(), start=1):
        if not mv or mv == chess.Move.null() or not board.is_legal(mv):
            raise CVAnalysisError(f"Illegal/null move in PGN at ply {ply_idx}")
        board.push(mv)
        uci.append(mv.uci())
    if not uci and target_fen4 != START_FEN4:
        raise CVAnalysisError(f"Empty mainline in PGN for {target_fen4}")
    got = board_fen4(board)
    if got != target_fen4:
        raise CVAnalysisError(f"PGN replay target mismatch: reached {got!r}, expected {target_fen4!r}")
    return uci


def replay_texel_s2_line(line: str) -> tuple[str, bool, str]:
    parts = line.split()
    goal = " ".join(parts[:4])
    if len(parts) < 8 or parts[6] != "legal:" or parts[7] != "proof:":
        return goal, False, "no proof"
    try:
        uci = replay_san_proof(goal, parts[8:])
    except CVAnalysisError as exc:
        return goal, False, str(exc)
    return goal, True, f"{len(uci)} plies"


def _extract_cert_fen(obj: dict[str, Any]) -> str | None:
    for fk in ("fen", "fen4", "input_fen"):
        val = obj.get(fk)
        if isinstance(val, str) and val.strip():
            return fen4_of_line(val)
    return None


def _validate_json_certificate(cert_path: Path, target_fen4: str) -> None:
    try:
        data = json.loads(cert_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise CVAnalysisError(f"Invalid JSON certificate {cert_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CVAnalysisError(
            f"Unrecognized JSON certificate root in {cert_path}: expected JSON object, got {type(data).__name__}"
        )
    if "verdict" in data:
        v = str(data["verdict"]).upper()
        if v != "ILLEGAL":
            raise CVAnalysisError(f"JSON certificate {cert_path} has verdict={v!r}, expected 'ILLEGAL'")
        cfen = _extract_cert_fen(data)
        if cfen is None:
            raise CVAnalysisError(f"JSON certificate {cert_path} missing target FEN ('fen'/'fen4'/'input_fen')")
        if cfen != target_fen4:
            raise CVAnalysisError(f"JSON certificate {cert_path} FEN mismatch: {cfen!r} != {target_fen4!r}")
        return
    for lk in ("certificates", "results", "entries"):
        if isinstance(data.get(lk), list):
            matches = [
                it for it in data[lk]
                if isinstance(it, dict) and _extract_cert_fen(it) == target_fen4
            ]
            if not matches or not any(str(m.get("verdict", "")).upper() == "ILLEGAL" for m in matches):
                raise CVAnalysisError(f"JSON certificate collection {cert_path} lacks ILLEGAL verdict for {target_fen4}")
            return
    raise CVAnalysisError(
        f"Unrecognized JSON certificate schema in {cert_path}: expected 'verdict'+'fen'/'fen4' or collection under 'certificates'/'results'/'entries'"
    )


def load_prereg_params(params_path: Path) -> dict[str, Any]:
    if not params_path.is_file():
        raise CVAnalysisError(f"Frozen parameters file not found: {params_path}")
    params = json.loads(params_path.read_text(encoding="utf-8"))
    if params.get("schema_version") != "1.0":
        raise CVAnalysisError(f"Unexpected prereg_params schema_version: {params.get('schema_version')!r}")
    if params.get("model_id") != "C3_p0_3f_B2o17_4f":
        raise CVAnalysisError(f"Unexpected model_id: {params.get('model_id')!r}")
    feats = params.get("features", [])
    if len(feats) != 4:
        raise CVAnalysisError(f"Expected 4 features, got {len(feats)}")
    N_cpr = int(params["N_cpr_int_str"])
    mu_fracs = [Fraction(int(f["numerator_int_str"]), N_cpr) for f in feats]
    mu_floats = [float(mf) for mf in mu_fracs]
    beta_0 = [float(f["beta_0"]) for f in feats]
    fnames = [str(f["name"]) for f in feats]
    return {
        "raw": params,
        "path": str(params_path),
        "sha256": sha256_file(params_path),
        "model_id": params["model_id"],
        "N_cpr": N_cpr,
        "B_omit": float(params["B_omit"]),
        "SE_B_omit": float(params["SE_B_omit"]),
        "z_95": float(params["z_95"]),
        "feature_names": fnames,
        "numerators": [int(f["numerator_int_str"]) for f in feats],
        "mu_fracs": mu_fracs,
        "mu": mu_floats,
        "beta_0": beta_0,
        "gates": params["diagnostic_gates"],
        "predicted": params["predicted_performance"],
    }


def load_run_and_cv_chunks(
    outdir: Path, cv_chunks_dir: Path, params: dict[str, Any], replay_all: bool
) -> dict[str, Any]:
    cfg_path = outdir / "config.json"
    if not cfg_path.is_file():
        raise CVAnalysisError(f"Missing config.json in {outdir}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    sel_meta_path = outdir / "s2" / "selection_meta.json"
    if sel_meta_path.is_file():
        sel_meta = json.loads(sel_meta_path.read_text(encoding="utf-8"))
        for k in ("seed", "n_chunks", "draws_per_chunk", "s2_seed", "s2_pi"):
            if sel_meta.get(k) != cfg.get(k):
                raise CVAnalysisError(f"selection_meta.json mismatch for {k}: {sel_meta.get(k)} vs {cfg.get(k)}")

    n_chunks = int(cfg["n_chunks"])
    seed = int(cfg["seed"])
    draws_per_chunk_cfg = int(cfg["draws_per_chunk"])

    done_paths = sorted(glob.glob(str(outdir / "s1" / "c*.done.json")))
    if len(done_paths) != n_chunks:
        raise CVAnalysisError(f"Expected {n_chunks} s1/c*.done.json files, found {len(done_paths)}")

    hist_cpr_total: dict[int, int] = {}
    chunks_info: list[dict[str, Any]] = []
    n_draws_total = 0
    survivors_total = 0
    candidates_total = 0
    max_w1_rel_err = 0.0
    max_w1_sq_rel_err = 0.0

    for c in range(n_chunks):
        done_p = outdir / "s1" / f"c{c:06d}.done.json"
        cv_p = cv_chunks_dir / f"c{c:06d}.cv.json"
        if not done_p.is_file():
            raise CVAnalysisError(f"Missing {done_p}")
        if not cv_p.is_file():
            raise CVAnalysisError(f"Missing CV chunk file {cv_p}")

        done = json.loads(done_p.read_text(encoding="utf-8"))
        cv = json.loads(cv_p.read_text(encoding="utf-8"))

        if cv.get("schema_version") != "1.0":
            raise CVAnalysisError(f"{cv_p}: unexpected schema_version {cv.get('schema_version')!r}")
        if cv.get("model_id") != params["model_id"]:
            raise CVAnalysisError(f"{cv_p}: model_id {cv.get('model_id')!r} != {params['model_id']!r}")
        if int(cv.get("seed", -1)) != seed:
            raise CVAnalysisError(f"{cv_p}: seed {cv.get('seed')} != config seed {seed}")
        if int(cv.get("chunk", -1)) != c:
            raise CVAnalysisError(f"{cv_p}: chunk {cv.get('chunk')} != {c}")
        if cv.get("feature_names") != params["feature_names"]:
            raise CVAnalysisError(f"{cv_p}: feature_names mismatch")
        if int(cv.get("m_cpr_mismatches", -1)) != 0:
            raise CVAnalysisError(f"{cv_p}: m_cpr_mismatches={cv.get('m_cpr_mismatches')} != 0")

        d_draws = int(done["draws"])
        d_surv = int(done["survivors"])
        d_hist = {int(m): int(cnt) for m, cnt in done["m_cpr_hist"].items()}
        d_cand = sum(d_hist.values())
        d_rej = done.get("gen", {}).get("rank_rejections")

        if int(cv["draws"]) != d_draws or d_draws != draws_per_chunk_cfg:
            raise CVAnalysisError(f"{cv_p}: draws mismatch cv={cv['draws']} done={d_draws} cfg={draws_per_chunk_cfg}")
        if int(cv["survivors"]) != d_surv:
            raise CVAnalysisError(f"{cv_p}: survivors mismatch cv={cv['survivors']} done={d_surv}")
        if int(cv["candidates"]) != d_cand:
            raise CVAnalysisError(f"{cv_p}: candidates mismatch cv={cv['candidates']} done={d_cand}")
        if d_rej is not None and int(cv["rank_rejections"]) != int(d_rej):
            raise CVAnalysisError(f"{cv_p}: rank_rejections mismatch cv={cv['rank_rejections']} done={d_rej}")

        A1_c = sum((Fraction(cnt, m) for m, cnt in d_hist.items()), Fraction(0))
        A2_c = sum((Fraction(cnt, m * m) for m, cnt in d_hist.items()), Fraction(0))
        w1_rel = abs(float(cv["sum_w1"]) - float(A1_c)) / max(1.0, float(A1_c))
        w1sq_rel = abs(float(cv["sum_w1_sq"]) - float(A2_c)) / max(1.0, float(A2_c))
        if w1_rel > 1e-11 or w1sq_rel > 1e-11:
            raise CVAnalysisError(
                f"{cv_p}: sum_w1 parity failure (rel_err w1={w1_rel:.3e}, w1_sq={w1sq_rel:.3e})"
            )
        max_w1_rel_err = max(max_w1_rel_err, w1_rel)
        max_w1_sq_rel_err = max(max_w1_sq_rel_err, w1sq_rel)

        for m, cnt in d_hist.items():
            hist_cpr_total[m] = hist_cpr_total.get(m, 0) + cnt
        n_draws_total += d_draws
        survivors_total += d_surv
        candidates_total += d_cand

        chunks_info.append(
            {
                "chunk": c,
                "draws": d_draws,
                "A1_exact": A1_c,
                "A2_exact": A2_c,
                "sum_z": [float(x) for x in cv["sum_z"]],
                "sum_zw1": [float(x) for x in cv["sum_zw1"]],
                "sum_zz": [[float(x) for x in row] for row in cv["sum_zz"]],
            }
        )

    # Load Stage-2 selection & automatic outcomes (strictly enforcing C25)
    sel_path = outdir / "s2" / "selected.tsv"
    if not sel_path.is_file():
        raise CVAnalysisError(f"Missing {sel_path}")
    sel_rows: list[dict[str, Any]] = []
    for raw in read_lines(sel_path):
        c_s, idx_s, mf_s, mc_s, line = raw.split("\t", 4)
        sel_rows.append(
            {
                "chunk": int(c_s),
                "draw": int(idx_s),
                "m_full": int(mf_s),
                "m_cpr": int(mc_s),
                "fen": fen4_of_line(line),
            }
        )

    s2_res_path = outdir / "results" / "s2_results.txt"
    if not s2_res_path.is_file():
        raise CVAnalysisError(f"Missing {s2_res_path}")
    s2_results: dict[str, str] = {}
    raw_s2_illegal_count = 0
    for line in read_lines(s2_res_path):
        f4 = fen4_of_line(line)
        if status_of_line(line) == "illegal":
            raw_s2_illegal_count += 1
        s2_results[f4] = line

    replay_ok: dict[str, bool] = {}
    replay_failures: list[str] = []
    if replay_all:
        for f4, line in s2_results.items():
            if status_of_line(line) == "legal":
                _, ok, why = replay_texel_s2_line(line)
                replay_ok[f4] = ok
                if not ok:
                    replay_failures.append(f"{f4} ({why})")
    else:
        replay_path = outdir / "results" / "replay.tsv"
        if not replay_path.is_file():
            raise CVAnalysisError(f"Missing {replay_path} (pass --replay-all to replay directly)")
        for line in read_lines(replay_path):
            parts = line.split("\t")
            if len(parts) == 3 and parts[1] in ("OK", "BAD"):
                replay_ok[parts[0]] = parts[1] == "OK"
                if parts[1] != "OK":
                    replay_failures.append(f"{parts[0]} ({parts[2]})")

    auto_rows: list[dict[str, Any]] = []
    auto_counts = {"legal": 0, "illegal": 0, "unknown": 0}
    auto_unknown_fens: dict[str, list[dict[str, Any]]] = {}
    auto_legal_fens: set[str] = set()
    for row in sel_rows:
        f4 = row["fen"]
        res_line = s2_results.get(f4)
        st = status_of_line(res_line) if res_line else "missing"
        if st == "legal" and replay_ok.get(f4, False):
            outcome = "legal"
            auto_legal_fens.add(f4)
        else:
            outcome = "unknown"  # C25: Stage-2 illegal NEVER trusted
            auto_unknown_fens.setdefault(f4, []).append(row)
        auto_counts[outcome] += 1
        auto_rows.append({**row, "outcome": outcome, "texel_status": st})

    return {
        "cfg": cfg,
        "n_chunks": n_chunks,
        "n_draws": n_draws_total,
        "survivors": survivors_total,
        "candidates": candidates_total,
        "hist_cpr": hist_cpr_total,
        "chunks": chunks_info,
        "parity": {
            "chunks_verified": n_chunks,
            "max_sum_w1_rel_err": max_w1_rel_err,
            "max_sum_w1_sq_rel_err": max_w1_sq_rel_err,
            "all_m_cpr_mismatches_zero": True,
        },
        "auto_rows": auto_rows,
        "auto_counts": auto_counts,
        "auto_unknown_fens": auto_unknown_fens,
        "auto_legal_fens": auto_legal_fens,
        "raw_s2_illegal_count": raw_s2_illegal_count,
        "replay_failures": replay_failures,
        "replayed_all_auto": replay_all,
    }


def validate_and_apply_settled(
    run: dict[str, Any],
    manifest_path: Path,
    outdir: Path,
    repo_root: Path,
    require_verified_legal: bool,
) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, Any]]:
    """Validate settled_unknowns.json against settled_unknowns_schema.json and return settled rows + audit."""
    if not manifest_path.is_file():
        raise CVAnalysisError(f"Settled manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise CVAnalysisError("Settled manifest root must be a JSON object")
    if manifest.get("schema_version") != "1.0":
        raise CVAnalysisError(f"Unsupported settled schema_version: {manifest.get('schema_version')!r}")
    entries = manifest.get("entries")
    if not isinstance(entries, list):
        raise CVAnalysisError("Settled manifest 'entries' must be a list")

    cfg = run["cfg"]
    for mkey, ckey in (("run_seed", "seed"), ("run_n_chunks", "n_chunks"), ("run_s2_seed", "s2_seed"), ("run_s2_pi", "s2_pi")):
        if mkey in manifest and manifest[mkey] is not None:
            if mkey == "run_s2_pi":
                if Fraction(str(manifest[mkey])) != Fraction(str(cfg[ckey])):
                    raise CVAnalysisError(f"Manifest {mkey}={manifest[mkey]} != config {ckey}={cfg[ckey]}")
            elif manifest[mkey] != cfg[ckey]:
                raise CVAnalysisError(f"Manifest {mkey}={manifest[mkey]} != config {ckey}={cfg[ckey]}")

    manifest_dir = manifest_path.resolve().parent
    seen_fens: set[str] = set()
    overrides: dict[str, str] = {}
    audit_entries: list[dict[str, Any]] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise CVAnalysisError(f"entries[{idx}] must be an object")
        fen = entry.get("fen")
        if not isinstance(fen, str) or not FEN4_RE.match(fen):
            raise CVAnalysisError(f"entries[{idx}] invalid 4-field FEN: {fen!r}")
        if fen in seen_fens:
            raise CVAnalysisError(f"entries[{idx}] duplicate FEN: {fen!r}")
        seen_fens.add(fen)
        if fen in run["auto_legal_fens"]:
            raise CVAnalysisError(f"entries[{idx}] FEN {fen!r} is already automatically legal")
        if fen not in run["auto_unknown_fens"]:
            raise CVAnalysisError(f"entries[{idx}] FEN {fen!r} is NOT an automatic Stage-2 unknown of {outdir}")

        matched_rows = run["auto_unknown_fens"][fen]
        for field in ("chunk", "draw", "m_cpr", "m_full"):
            if field in entry and entry[field] is not None:
                if not any(r[field] == entry[field] for r in matched_rows):
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) {field}={entry[field]} mismatches s2/selected.tsv")

        verdict = entry.get("verdict")
        if verdict not in ("legal", "illegal", "unknown"):
            raise CVAnalysisError(f"entries[{idx}] ({fen}) invalid verdict: {verdict!r}")

        prover = entry.get("prover")
        verifier = entry.get("verifier")
        verified = entry.get("verified")
        verifier_verdict = entry.get("verifier_verdict")
        vrp_raw = entry.get("verifier_report_path")

        if verdict == "legal":
            if verified is not None and verified is not True:
                raise CVAnalysisError(f"entries[{idx}] ({fen}) legal entry has verified={verified!r}")
            replayed: list[tuple[str, list[str]]] = []
            if entry.get("proof_san") is not None:
                replayed.append(("san", replay_san_proof(fen, entry["proof_san"])))
            if entry.get("proof_uci") is not None:
                replayed.append(("uci", replay_uci_proof(fen, entry["proof_uci"])))
            if entry.get("proof_pgn") is not None:
                replayed.append(("pgn", replay_pgn_proof(fen, entry["proof_pgn"])))
            if entry.get("proof_pgn_path") is not None:
                pp = resolve_ref_path(str(entry["proof_pgn_path"]), repo_root, manifest_dir)
                if not pp.is_file() or pp.stat().st_size == 0:
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) proof_pgn_path missing/empty: {pp}")
                replayed.append(("pgn_path", replay_pgn_proof(fen, pp.read_text(encoding="utf-8"))))
            if not replayed:
                raise CVAnalysisError(f"entries[{idx}] ({fen}) verdict='legal' requires a proof game")
            first_fmt, first_seq = replayed[0]
            for fmt, seq in replayed[1:]:
                if seq != first_seq:
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) proof mismatch between {first_fmt} and {fmt}")
            if require_verified_legal:
                if verified is not True:
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) --require-verified-legal requires verified=true")
                if not isinstance(verifier, str) or not verifier.strip():
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) --require-verified-legal requires verifier")
                if isinstance(prover, str) and prover.strip() and prover.strip().lower() == verifier.strip().lower():
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) verifier cannot equal prover")
                if not isinstance(vrp_raw, str) or not vrp_raw.strip():
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) --require-verified-legal requires verifier_report_path")
                vrp = resolve_ref_path(vrp_raw, repo_root, manifest_dir)
                if not vrp.is_file() or vrp.stat().st_size == 0:
                    raise CVAnalysisError(f"entries[{idx}] ({fen}) verifier_report_path missing/empty: {vrp}")
            overrides[fen] = "legal"
            audit_entries.append({"fen": fen, "verdict": "legal", "plies": len(first_seq), "verified": bool(verified is True)})

        elif verdict == "illegal":
            if verified is not True:
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): verified={verified!r}")
            if not isinstance(verifier, str) or not verifier.strip():
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing verifier")
            if isinstance(prover, str) and prover.strip() and prover.strip().lower() == verifier.strip().lower():
                raise CVAnalysisError(f"Self-verified illegal entry refused for entries[{idx}] ({fen}): verifier==prover")
            if not isinstance(verifier_verdict, str) or verifier_verdict.strip().upper() not in ALLOWED_VERIFIER_VERDICTS:
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): verifier_verdict={verifier_verdict!r}")
            cert_raw = entry.get("certificate_path")
            if not isinstance(cert_raw, str) or not cert_raw.strip():
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing certificate_path")
            cert_path = resolve_ref_path(cert_raw, repo_root, manifest_dir)
            if cert_path.resolve() == manifest_path.resolve():
                raise CVAnalysisError(f"Illegal entry refused for entries[{idx}] ({fen}): certificate_path cannot be the manifest itself")
            if is_path_inside(cert_path, outdir):
                raise CVAnalysisError(f"Illegal entry refused for entries[{idx}] ({fen}): certificate_path inside raw --outdir")
            if not cert_path.is_file() or cert_path.stat().st_size == 0:
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing/empty {cert_path}")
            cert_hash = sha256_file(cert_path)
            if entry.get("certificate_sha256") is not None and cert_hash.lower() != str(entry["certificate_sha256"]).lower():
                raise CVAnalysisError(f"Certificate SHA-256 mismatch for entries[{idx}] ({fen})")
            if cert_path.suffix.lower() == ".json":
                _validate_json_certificate(cert_path, fen)

            if not isinstance(vrp_raw, str) or not vrp_raw.strip():
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing verifier_report_path")
            vrp = resolve_ref_path(vrp_raw, repo_root, manifest_dir)
            if vrp.resolve() == manifest_path.resolve():
                raise CVAnalysisError(f"Illegal entry refused for entries[{idx}] ({fen}): verifier_report_path cannot be the manifest itself")
            if is_path_inside(vrp, outdir):
                raise CVAnalysisError(f"Illegal entry refused for entries[{idx}] ({fen}): verifier_report_path inside raw --outdir")
            if not vrp.is_file() or vrp.stat().st_size == 0:
                raise CVAnalysisError(f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing/empty {vrp}")
            vrp_hash = sha256_file(vrp)
            if entry.get("verifier_report_sha256") is not None and vrp_hash.lower() != str(entry["verifier_report_sha256"]).lower():
                raise CVAnalysisError(f"Verifier report SHA-256 mismatch for entries[{idx}] ({fen})")
            overrides[fen] = "illegal"
            audit_entries.append(
                {
                    "fen": fen,
                    "verdict": "illegal",
                    "verifier": verifier,
                    "verifier_verdict": verifier_verdict,
                    "certificate_path": str(cert_path),
                    "certificate_sha256": cert_hash,
                    "verifier_report_path": str(vrp),
                    "verifier_report_sha256": vrp_hash,
                }
            )
        else:
            overrides[fen] = "unknown"
            audit_entries.append({"fen": fen, "verdict": "unknown"})

    settled_rows: list[dict[str, Any]] = []
    settled_counts = {"legal": 0, "illegal": 0, "unknown": 0}
    for row in run["auto_rows"]:
        outc = overrides.get(row["fen"], row["outcome"])
        settled_counts[outc] += 1
        settled_rows.append({**row, "outcome": outc})

    audit = {
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_file(manifest_path),
        "entries_validated": len(audit_entries),
        "replayed_legal_proofs": sum(1 for a in audit_entries if a["verdict"] == "legal"),
        "verified_illegal_entries": sum(1 for a in audit_entries if a["verdict"] == "illegal"),
        "kept_unknown_entries": sum(1 for a in audit_entries if a["verdict"] == "unknown"),
        "entries": audit_entries,
    }
    return settled_rows, settled_counts, audit


# ------------------------------------------------------------------------------------------------
# Core CV Computation Engine (Phase 1 + Phase 2, Draw-Level + Chunk-Level + Diagnostics)
# ------------------------------------------------------------------------------------------------
def compute_feature_diagnostics(
    n: int,
    sum_z: list[float],
    sum_zz: list[list[float]],
    params: dict[str, Any],
) -> dict[str, Any]:
    """Compute marginal z-scores, joint Mahalanobis chi2_4, paired diff SE, and gate status."""
    k = len(params["feature_names"])
    mu = params["mu"]
    beta_0 = params["beta_0"]
    N_cpr = params["N_cpr"]
    gates = params["gates"]

    z_bar = [sum_z[j] / n for j in range(k)]
    diff = [z_bar[j] - mu[j] for j in range(k)]
    cov_zz = [
        [(sum_zz[i][j] - sum_z[i] * sum_z[j] / n) / (n - 1) for j in range(k)]
        for i in range(k)
    ]

    marginals = []
    max_abs_z = 0.0
    for j in range(k):
        se_j = math.sqrt(cov_zz[j][j] / n)
        zj = diff[j] / se_j if se_j > 0.0 else 0.0
        max_abs_z = max(max_abs_z, abs(zj))
        marginals.append(
            {
                "name": params["feature_names"][j],
                "mu_exact": mu[j],
                "z_bar": z_bar[j],
                "diff": diff[j],
                "se": se_j,
                "z_score": zj,
                "p_two_sided": normal_two_sided_p(zj),
            }
        )

    inv_diff = solve_linear_system(cov_zz, diff)
    chi2_stat = n * dot(diff, inv_diff)
    chi2_p = chi2_survival_even(chi2_stat, k)

    if max_abs_z > float(gates["marginal_z_fail"]) or chi2_p < float(gates["chi2_p_fail"]):
        gate_status = "FAIL"
    elif max_abs_z > float(gates["marginal_z_warn"]) or chi2_p < float(gates["chi2_p_warn"]):
        gate_status = "WARN"
    else:
        gate_status = "PASS"

    delta_cv = -float(N_cpr) * dot(beta_0, diff)
    se_delta_cv = float(N_cpr) * math.sqrt(quad_form(beta_0, cov_zz) / n)
    z_diff_vs_primary = delta_cv / se_delta_cv if se_delta_cv > 0.0 else 0.0

    return {
        "n": n,
        "z_bar": z_bar,
        "mu_exact": mu,
        "diff": diff,
        "cov_zz": cov_zz,
        "marginals": marginals,
        "max_abs_marginal_z": max_abs_z,
        "mahalanobis_chi2": chi2_stat,
        "mahalanobis_df": k,
        "mahalanobis_p": chi2_p,
        "gate_status": gate_status,
        "cv_adjustment_L": delta_cv,
        "cv_adjustment_SE": se_delta_cv,
        "z_diff_vs_primary": z_diff_vs_primary,
        "p_diff_vs_primary": normal_two_sided_p(z_diff_vs_primary),
    }


def compute_two_phase_block(
    run: dict[str, Any],
    s2_rows: list[dict[str, Any]],
    params: dict[str, Any],
    diag: dict[str, Any],
    sum_z: list[float],
    sum_zw1: list[float],
) -> dict[str, Any]:
    """Compute Primary + Secondary CV (draw-level AND C-chunk empirical) for low/high/interval95."""
    n = run["n_draws"]
    C = run["n_chunks"]
    n_frac = Fraction(n)
    N_cpr = params["N_cpr"]
    scale = Fraction(N_cpr, n)
    pi_frac = Fraction(str(run["cfg"]["s2_pi"]))
    pi_f = float(pi_frac)
    B_omit = params["B_omit"]
    SE_B = params["SE_B_omit"]
    Z95 = params["z_95"]
    t95_chunk = student_t_quantile(C - 1, 0.975) if C >= 2 else Z95
    beta_0 = params["beta_0"]
    mu = params["mu"]
    k = len(beta_0)
    cov_zz = diag["cov_zz"]
    delta_cv = diag["cv_adjustment_L"]

    hist = run["hist_cpr"]
    A1 = sum((Fraction(cnt, m) for m, cnt in hist.items()), Fraction(0))
    A2 = sum((Fraction(cnt, m * m) for m, cnt in hist.items()), Fraction(0))

    # Evaluate exact pure-Python Z(u_i) on all Stage-2 non-legal rows (illegal or unknown)
    # and cross-check m_cpr == row["m_cpr"] on every evaluated row!
    I1 = Fraction(0)
    I2 = Fraction(0)
    U1 = Fraction(0)
    U2 = Fraction(0)
    sum_z_ill = [0.0] * k
    sum_z_unk = [0.0] * k
    chunk_I1: list[Fraction] = [Fraction(0)] * C
    chunk_U1: list[Fraction] = [Fraction(0)] * C
    unk_details: list[dict[str, Any]] = []

    for row in s2_rows:
        outc = row["outcome"]
        if outc == "legal":
            continue
        m = int(row["m_cpr"])
        z_i, m_tc_py, _ = eval_cv4_py(row["fen"])
        if m_tc_py != m:
            raise CVAnalysisError(
                f"Stage-2 FEN m_cpr parity mismatch for {row['fen']}: eval_cv4_py={m_tc_py} vs selected.tsv={m}"
            )
        inv_m = Fraction(1, m)
        inv_m2 = Fraction(1, m * m)
        c_idx = int(row["chunk"])
        if outc == "illegal":
            I1 += inv_m
            I2 += inv_m2
            chunk_I1[c_idx] += inv_m
            for j in range(k):
                sum_z_ill[j] += z_i[j] / m
        elif outc == "unknown":
            U1 += inv_m
            U2 += inv_m2
            chunk_U1[c_idx] += inv_m
            for j in range(k):
                sum_z_unk[j] += z_i[j] / m
            unk_details.append({"fen": row["fen"], "m_cpr": m, "z": z_i})
        else:
            raise CVAnalysisError(f"Unexpected outcome {outc!r}")

    ost = OSTERLUND_REF
    ost_full_pct = 2.0 * Z95 * ost["SE"] / ost["L"] * 100.0
    ost_half_pct = ost_full_pct / 2.0

    b_cov_b = quad_form(beta_0, cov_zz)
    primary_out: dict[str, Any] = {}
    cv_out: dict[str, Any] = {}
    exploratory_ols: dict[str, Any] = {}

    for ver, (r1, r2, sz_drop, ch_r1) in (
        ("low", (I1 + U1, I2 + U2, [sum_z_ill[j] + sum_z_unk[j] for j in range(k)], [chunk_I1[c] + chunk_U1[c] for c in range(C)])),
        ("high", (I1, I2, sum_z_ill[:], chunk_I1)),
    ):
        T_frac = A1 - r1 / pi_frac
        Q_frac = A2 - r2 / pi_frac
        s2w_frac = (Q_frac - T_frac * T_frac / n_frac) / (n - 1)
        if s2w_frac < 0:
            raise CVAnalysisError(f"Negative primary variance estimate in {ver}")
        var1_prim_f = float(Fraction(N_cpr) ** 2 * s2w_frac / n_frac)
        var2_f = float((scale ** 2) * (1 - pi_frac) / (pi_frac ** 2) * r2)
        var_b_f = SE_B * SE_B
        var_tot_prim_f = var1_prim_f + var2_f + var_b_f

        L0_prim_f = float(scale * T_frac)
        L_prim_f = L0_prim_f + B_omit
        se_prim = math.sqrt(var_tot_prim_f)

        # Two-phase unbiased Cov(Z, w)
        T_f = float(T_frac)
        sum_zw_hat = [sum_zw1[j] - sz_drop[j] / pi_f for j in range(k)]
        cov_zw = [(sum_zw_hat[j] - sum_z[j] * T_f / n) / (n - 1) for j in range(k)]

        var_w_f = float(s2w_frac)
        var_psi_f = var_w_f - 2.0 * dot(beta_0, cov_zw) + b_cov_b
        if var_psi_f <= 0.0:
            raise CVAnalysisError(f"Non-positive CV Phase-1 variance estimate var_psi={var_psi_f} in {ver}")

        var1_cv_f = (float(N_cpr) ** 2) * var_psi_f / n
        var_tot_cv_f = var1_cv_f + var2_f + var_b_f
        L0_cv_f = L0_prim_f + delta_cv
        L_cv_f = L_prim_f + delta_cv
        se_cv = math.sqrt(var_tot_cv_f)

        # Exact C-chunk model-free empirical variance (captures Phase 1 + Phase 2 jointly)
        ch_L0_prim: list[float] = []
        ch_L0_cv: list[float] = []
        for c, ch in enumerate(run["chunks"]):
            mc = ch["draws"]
            scale_c = Fraction(N_cpr, mc)
            l0_p = float(scale_c * (ch["A1_exact"] - ch_r1[c] / pi_frac))
            zbar_c = [ch["sum_z"][j] / mc for j in range(k)]
            adj_c = -float(N_cpr) * dot(beta_0, [zbar_c[j] - mu[j] for j in range(k)])
            ch_L0_prim.append(l0_p)
            ch_L0_cv.append(l0_p + adj_c)

        mean_ch_prim = math.fsum(ch_L0_prim) / C
        mean_ch_cv = math.fsum(ch_L0_cv) / C
        var_ch_prim = math.fsum((x - mean_ch_prim) ** 2 for x in ch_L0_prim) / (C * (C - 1)) if C >= 2 else 0.0
        var_ch_cv = math.fsum((x - mean_ch_cv) ** 2 for x in ch_L0_cv) / (C * (C - 1)) if C >= 2 else 0.0
        se_ch_prim = math.sqrt(var_ch_prim + var_b_f)
        se_ch_cv = math.sqrt(var_ch_cv + var_b_f)

        # Exploratory in-sample OLS beta (DIAGNOSTIC ONLY; never used in L_cv!)
        beta_ols = solve_linear_system(cov_zz, cov_zw)
        r2_p1_frozen = 1.0 - var_psi_f / var_w_f
        r2_p1_ols = dot(beta_ols, cov_zw) / var_w_f
        vr_p1 = var_w_f / var_psi_f
        vr_tot = var_tot_prim_f / var_tot_cv_f
        vr_ch = var_ch_prim / var_ch_cv if var_ch_cv > 0.0 else None

        primary_out[ver] = {
            "L_without_correction": L0_prim_f,
            "L": L_prim_f,
            "SE": se_prim,
            "SE_phase1": math.sqrt(var1_prim_f),
            "SE_phase2": math.sqrt(var2_f),
            "SE_correction": SE_B,
            "CI95": [L_prim_f - Z95 * se_prim, L_prim_f + Z95 * se_prim],
            "half_width_pct": Z95 * se_prim / L_prim_f * 100.0,
            "chunk_SE": se_ch_prim,
            "chunk_CI95_t": [L_prim_f - t95_chunk * se_ch_prim, L_prim_f + t95_chunk * se_ch_prim],
            "rel_var_per_draw": var_w_f / ((T_f / n) ** 2) if T_f > 0 else None,
        }
        cv_out[ver] = {
            "L_without_correction": L0_cv_f,
            "L": L_cv_f,
            "SE": se_cv,
            "SE_phase1": math.sqrt(var1_cv_f),
            "SE_phase2": math.sqrt(var2_f),
            "SE_correction": SE_B,
            "var_share_phase1": var1_cv_f / var_tot_cv_f,
            "var_share_phase2": var2_f / var_tot_cv_f,
            "var_share_correction": var_b_f / var_tot_cv_f,
            "CI95": [L_cv_f - Z95 * se_cv, L_cv_f + Z95 * se_cv],
            "half_width_pct": Z95 * se_cv / L_cv_f * 100.0,
            "chunk_SE": se_ch_cv,
            "chunk_SE_ratio_vs_draw": se_ch_cv / se_cv if se_cv > 0 else None,
            "chunk_t95": t95_chunk,
            "chunk_CI95_t": [L_cv_f - t95_chunk * se_ch_cv, L_cv_f + t95_chunk * se_ch_cv],
            "achieved_r2_phase1": r2_p1_frozen,
            "achieved_vr_phase1": vr_p1,
            "achieved_vr_total": vr_tot,
            "achieved_se_ratio_phase1": math.sqrt(var1_cv_f / var1_prim_f),
            "achieved_se_ratio_total": se_cv / se_prim,
            "achieved_vr_chunk_empirical": vr_ch,
            "cov_zw_hat": cov_zw,
        }
        exploratory_ols[ver] = {
            "beta_ols_in_sample": beta_ols,
            "r2_phase1_in_sample_ols": r2_p1_ols,
            "note": "DIAGNOSTIC ONLY — NOT used in pre-registered frozen-beta_0 CV estimate.",
        }

    # Intervals covering both low & high
    for blk in (primary_out, cv_out):
        iv = [blk["low"]["CI95"][0], blk["high"]["CI95"][1]]
        iv_ch = [blk["low"]["chunk_CI95_t"][0], blk["high"]["chunk_CI95_t"][1]]
        mid = blk["low"]["L"]
        fw_pct = (iv[1] - iv[0]) / mid * 100.0
        fw_ch_pct = (iv_ch[1] - iv_ch[0]) / mid * 100.0
        blk["interval95"] = iv
        blk["full_width_pct"] = fw_pct
        blk["half_width_pct"] = fw_pct / 2.0
        blk["narrower_factor_vs_osterlund"] = ost_full_pct / fw_pct if fw_pct > 0 else None
        blk["chunk_interval95_t"] = iv_ch
        blk["chunk_full_width_pct"] = fw_ch_pct
        blk["chunk_narrower_factor_vs_osterlund"] = ost_full_pct / fw_ch_pct if fw_ch_pct > 0 else None

    # Exact deterministic conservativeness check for CV interval95 across all 2^|U| unknown assignments:
    # Upper-endpoint condition (ii): SE_cv(high) >= (Z/2) * [ (1-pi)*N/(n*pi) + (N/(n-1))*c_plus ]
    # Lower-endpoint condition (i) : for every unknown i, Delta V_2({i}) + Delta V_1^{lb}({i}) >= 0,
    #   using exact c_i^{low} = -1/m_i + 2*T(U)/n + 2*beta_0^T(Z_i - Z_bar) = c_i - 2*U1/(n*pi).
    zbar = diag["z_bar"]
    T_hi_f = float(A1 - I1 / pi_frac)
    T_lo_f = float(A1 - (I1 + U1) / pi_frac)
    c_plus = 0.0
    min_delta_v_ratio = None
    lower_cond_ok = True
    for u in unk_details:
        m = u["m_cpr"]
        z_term = 2.0 * dot(beta_0, [u["z"][j] - zbar[j] for j in range(k)])
        ci = -1.0 / m + 2.0 * T_hi_f / n + z_term
        ci_low = -1.0 / m + 2.0 * T_lo_f / n + z_term
        if ci > c_plus:
            c_plus = ci
        dv2 = ((float(N_cpr) / n) ** 2) * (1.0 - pi_f) / ((pi_f * m) ** 2)
        dv1_lb = ((float(N_cpr) ** 2) / (n * (n - 1) * pi_f * m)) * ci_low
        if dv2 + dv1_lb < 0.0:
            lower_cond_ok = False
        if dv2 > 0.0:
            ratio = (dv2 + dv1_lb) / dv2
            if min_delta_v_ratio is None or ratio < min_delta_v_ratio:
                min_delta_v_ratio = ratio

    rhs_upper = 0.5 * Z95 * ((1.0 - pi_f) * float(N_cpr) / (n * pi_f) + float(N_cpr) / (n - 1) * c_plus)
    se_cv_hi = cv_out["high"]["SE"]
    upper_margin = se_cv_hi / rhs_upper if rhs_upper > 0 else float("inf")
    cons_ok = (se_cv_hi > rhs_upper) and lower_cond_ok

    # Osterlund comparison for CV
    lo_cv, hi_cv = cv_out["low"], cv_out["high"]
    se_diff_ost = math.sqrt(lo_cv["SE"] ** 2 + ost["SE"] ** 2)
    ost_comp = {
        "osterlund_L": ost["L"],
        "osterlund_SE": ost["SE"],
        "osterlund_half_width_pct": ost_half_pct,
        "cv_low_diff_pct": (lo_cv["L"] - ost["L"]) / ost["L"] * 100.0,
        "cv_high_diff_pct": (hi_cv["L"] - ost["L"]) / ost["L"] * 100.0,
        "cv_low_z_own_SE": (lo_cv["L"] - ost["L"]) / lo_cv["SE"],
        "cv_low_z_indep": (lo_cv["L"] - ost["L"]) / se_diff_ost,
        "osterlund_in_cv_interval95": cv_out["interval95"][0] <= ost["L"] <= cv_out["interval95"][1],
    }

    return {
        "exact_rationals": {
            "pi": str(pi_frac),
            "A1": str(A1),
            "A2": str(A2),
            "I1": str(I1),
            "I2": str(I2),
            "U1": str(U1),
            "U2": str(U2),
        },
        "primary": primary_out,
        "cv": cv_out,
        "exploratory_in_sample_ols": exploratory_ols,
        "conservativeness_check": {
            "n_unknowns": len(unk_details),
            "se_cv_high": se_cv_hi,
            "upper_bound_threshold": rhs_upper,
            "upper_safety_margin": upper_margin,
            "min_unknown_delta_var_over_dv2": min_delta_v_ratio,
            "deterministic_envelope_proven": cons_ok,
        },
        "vs_osterlund": ost_comp,
    }


def compute_1m_mode(scan_json_path: Path, params: dict[str, Any]) -> dict[str, Any]:
    """Single-phase CV analysis for `cv_scan.exe scan-fens` (Tromp 1M external OOS validation)."""
    if not scan_json_path.is_file():
        raise CVAnalysisError(f"Scan JSON not found: {scan_json_path}")
    d = json.loads(scan_json_path.read_text(encoding="utf-8"))
    if d.get("model_id") != params["model_id"]:
        raise CVAnalysisError(f"model_id mismatch: {d.get('model_id')} != {params['model_id']}")
    if d.get("feature_names") != params["feature_names"]:
        raise CVAnalysisError("feature_names mismatch")
    if int(d.get("m_cpr_mismatches", -1)) != 0:
        raise CVAnalysisError(f"m_cpr_mismatches={d.get('m_cpr_mismatches')} != 0")

    n = int(d["draws"])
    sum_w = float(d["sum_w1"])
    sum_w2 = float(d["sum_w1_sq"])
    sum_z = [float(x) for x in d["sum_z"]]
    sum_zw = [float(x) for x in d["sum_zw1"]]
    sum_zz = [[float(x) for x in row] for row in d["sum_zz"]]

    diag = compute_feature_diagnostics(n, sum_z, sum_zz, params)
    N_cpr = params["N_cpr"]
    B_omit = params["B_omit"]
    SE_B = params["SE_B_omit"]
    Z95 = params["z_95"]
    beta_0 = params["beta_0"]
    k = len(beta_0)
    cov_zz = diag["cov_zz"]

    var_w = (sum_w2 - sum_w * sum_w / n) / (n - 1)
    cov_zw = [(sum_zw[j] - sum_z[j] * sum_w / n) / (n - 1) for j in range(k)]
    var_psi = var_w - 2.0 * dot(beta_0, cov_zw) + quad_form(beta_0, cov_zz)

    L0_prim = float(N_cpr) * (sum_w / n)
    L_prim = L0_prim + B_omit
    se_prim = math.sqrt((float(N_cpr) ** 2) * var_w / n + SE_B * SE_B)

    L0_cv = L0_prim + diag["cv_adjustment_L"]
    L_cv = L_prim + diag["cv_adjustment_L"]
    se_cv = math.sqrt((float(N_cpr) ** 2) * var_psi / n + SE_B * SE_B)

    beta_ols = solve_linear_system(cov_zz, cov_zw)
    ost = OSTERLUND_REF
    return {
        "mode": "1m",
        "scan_json": str(scan_json_path),
        "params_path": params["path"],
        "params_sha256": params["sha256"],
        "model_id": params["model_id"],
        "draws": n,
        "legal_count": int(d["candidates"]),
        "diagnostics": diag,
        "primary": {
            "L_without_correction": L0_prim,
            "L": L_prim,
            "SE": se_prim,
            "CI95": [L_prim - Z95 * se_prim, L_prim + Z95 * se_prim],
            "half_width_pct": Z95 * se_prim / L_prim * 100.0,
            "z_vs_osterlund_own_SE": (L_prim - ost["L"]) / se_prim,
        },
        "cv": {
            "L_without_correction": L0_cv,
            "L": L_cv,
            "SE": se_cv,
            "CI95": [L_cv - Z95 * se_cv, L_cv + Z95 * se_cv],
            "half_width_pct": Z95 * se_cv / L_cv * 100.0,
            "achieved_r2_phase1": 1.0 - var_psi / var_w,
            "achieved_vr_phase1": var_w / var_psi,
            "achieved_se_ratio_total": se_cv / se_prim,
            "z_vs_osterlund_own_SE": (L_cv - ost["L"]) / se_cv,
            "z_vs_osterlund_indep": (L_cv - ost["L"]) / math.sqrt(se_cv ** 2 + ost["SE"] ** 2),
        },
        "exploratory_in_sample_ols": {
            "beta_ols": beta_ols,
            "r2_ols": dot(beta_ols, cov_zw) / var_w,
        },
    }


# ------------------------------------------------------------------------------------------------
# Human-Readable Report Formatters
# ------------------------------------------------------------------------------------------------
def format_run_report(res: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("=" * 94)
    lines.append(f"PRE-REGISTERED SECONDARY CONTROL-VARIATE ANALYSIS  (model={res['model_id']})")
    lines.append("=" * 94)
    lines.append(f"Run outdir   : {res['outdir']}")
    lines.append(f"CV chunks dir: {res['cv_chunks_dir']}")
    lines.append(f"Params file  : {res['params_path']} (sha256={res['params_sha256'][:16]}...)")
    lines.append(
        f"Draws n      : {res['draws']:,} ({res['n_chunks']} chunks) | survivors {res['survivors']:,} | "
        f"candidates {res['candidates']:,} | pi={res['pi']}"
    )
    par = res["parity"]
    lines.append(
        f"Chunk parity : {par['chunks_verified']}/{res['n_chunks']} verified | m_cpr_mismatches=0 | "
        f"max rel err sum_w1={par['max_sum_w1_rel_err']:.2e}, sum_w1_sq={par['max_sum_w1_sq_rel_err']:.2e}"
    )

    diag = res["diagnostics"]
    lines.append("\n--- Diagnostic Balance Checks on (Z_bar - mu_Z) ---")
    lines.append(f"{'Feature':16s} {'mu_exact':>14s} {'Z_bar':>14s} {'diff':>13s} {'SE':>12s} {'z':>8s} {'p':>9s}")
    for m in diag["marginals"]:
        lines.append(
            f"{m['name']:16s} {m['mu_exact']:14.10f} {m['z_bar']:14.10f} "
            f"{m['diff']:+13.9f} {m['se']:12.9f} {m['z_score']:+8.3f} {m['p_two_sided']:9.4f}"
        )
    lines.append(
        f"Joint Mahalanobis chi2_{diag['mahalanobis_df']} = {diag['mahalanobis_chi2']:.4f} "
        f"(p = {diag['mahalanobis_p']:.4f})  |  GATE: {diag['gate_status']}"
    )
    lines.append(
        f"CV shift Delta_CV = L_CV - L_prim = {diag['cv_adjustment_L']:+.4e} "
        f"(SE_diff = {diag['cv_adjustment_SE']:.4e}, z_diff = {diag['z_diff_vs_primary']:+.3f}, "
        f"p = {diag['p_diff_vs_primary']:.4f})"
    )

    pred = res["predicted_performance"]
    for label, key, counts in (
        ("AUTOMATIC STAGE-2 BASELINE (C25)", "automatic", res["automatic_counts"]),
        ("SETTLED STAGE-2 (VERIFIED MANIFEST)", "settled", res.get("settled_counts")),
    ):
        if key not in res or res[key] is None:
            continue
        blk = res[key]
        pr, cv = blk["primary"], blk["cv"]
        cons = blk["conservativeness_check"]
        ost = blk["vs_osterlund"]
        lines.append("\n" + "-" * 94)
        lines.append(f"=== {label} ===")
        lines.append(
            f"Stage-2 outcomes: legal={counts['legal']}, illegal={counts['illegal']}, unknown={counts['unknown']}"
        )
        lines.append(
            f"Primary (exact HT, m_cpr + B_omit):\n"
            f"  low  : L = {pr['low']['L']:.6e}  SE = {pr['low']['SE']:.4e} "
            f"(p1={pr['low']['SE_phase1']:.3e}, p2={pr['low']['SE_phase2']:.3e})  "
            f"CI95 = [{pr['low']['CI95'][0]:.6e}, {pr['low']['CI95'][1]:.6e}]\n"
            f"  high : L = {pr['high']['L']:.6e}  SE = {pr['high']['SE']:.4e} "
            f"(p1={pr['high']['SE_phase1']:.3e}, p2={pr['high']['SE_phase2']:.3e})  "
            f"CI95 = [{pr['high']['CI95'][0]:.6e}, {pr['high']['CI95'][1]:.6e}]\n"
            f"  95% interval (draw):  [{pr['interval95'][0]:.6e}, {pr['interval95'][1]:.6e}]  "
            f"(full width {pr['full_width_pct']:.4f}%, {pr['narrower_factor_vs_osterlund']:.2f}x narrower vs Osterlund)\n"
            f"  95% interval (chunk): [{pr['chunk_interval95_t'][0]:.6e}, {pr['chunk_interval95_t'][1]:.6e}]  "
            f"(SE_chunk low={pr['low']['chunk_SE']:.4e}, high={pr['high']['chunk_SE']:.4e})"
        )
        lines.append(
            f"Secondary CV (frozen beta_0, exact mu_Z):\n"
            f"  low  : L = {cv['low']['L']:.6e}  SE = {cv['low']['SE']:.4e} "
            f"(p1={cv['low']['SE_phase1']:.3e}, p2={cv['low']['SE_phase2']:.3e})  "
            f"CI95 = [{cv['low']['CI95'][0]:.6e}, {cv['low']['CI95'][1]:.6e}]\n"
            f"  high : L = {cv['high']['L']:.6e}  SE = {cv['high']['SE']:.4e} "
            f"(p1={cv['high']['SE_phase1']:.3e}, p2={cv['high']['SE_phase2']:.3e})  "
            f"CI95 = [{cv['high']['CI95'][0]:.6e}, {cv['high']['CI95'][1]:.6e}]\n"
            f"  95% interval (draw):  [{cv['interval95'][0]:.6e}, {cv['interval95'][1]:.6e}]  "
            f"(full width {cv['full_width_pct']:.4f}%, +- {cv['half_width_pct']:.4f}%, "
            f"{cv['narrower_factor_vs_osterlund']:.2f}x narrower vs Osterlund)\n"
            f"  95% interval (chunk t_{res['n_chunks']-1}): [{cv['chunk_interval95_t'][0]:.6e}, {cv['chunk_interval95_t'][1]:.6e}]  "
            f"(SE_chunk low={cv['low']['chunk_SE']:.4e} [{cv['low']['chunk_SE_ratio_vs_draw']:.3f}x draw], "
            f"high={cv['high']['chunk_SE']:.4e} [{cv['high']['chunk_SE_ratio_vs_draw']:.3f}x draw])"
        )
        lines.append(
            f"Performance vs Pre-Registered Prediction:\n"
            f"  Phase-1 R^2 (low/high) : {cv['low']['achieved_r2_phase1']:.5f} / {cv['high']['achieved_r2_phase1']:.5f}  "
            f"(pre-registered 10-fold OOS: {pred['r2_pilot_10fold_oos']:.5f})\n"
            f"  Phase-1 VR  (low/high) : {cv['low']['achieved_vr_phase1']:.4f}x / {cv['high']['achieved_vr_phase1']:.4f}x  "
            f"(pre-registered: {pred['vr_phase1_10fold_oos']:.4f}x)\n"
            f"  Total VR    (low/high) : {cv['low']['achieved_vr_total']:.4f}x / {cv['high']['achieved_vr_total']:.4f}x  "
            f"| Chunk empirical VR (low/high): {cv['low']['achieved_vr_chunk_empirical']:.4f}x / {cv['high']['achieved_vr_chunk_empirical']:.4f}x\n"
            f"  Conservativeness check : proven={cons['deterministic_envelope_proven']} "
            f"(n_unk={cons['n_unknowns']}, upper_margin={cons['upper_safety_margin']:.2f}x)\n"
            f"  vs Osterlund ({ost['osterlund_L']:.6e} +- {ost['osterlund_half_width_pct']:.4f}%): "
            f"low {ost['cv_low_diff_pct']:+.4f}% (z_own={ost['cv_low_z_own_SE']:+.2f}, z_indep={ost['cv_low_z_indep']:+.2f}), "
            f"in_CI={ost['osterlund_in_cv_interval95']}"
        )
    lines.append("=" * 94)
    return "\n".join(lines) + "\n"


def format_1m_report(res: dict[str, Any]) -> str:
    diag = res["diagnostics"]
    pr, cv = res["primary"], res["cv"]
    lines = [
        "=" * 94,
        f"PRE-REGISTERED CV EXTERNAL OOS VALIDATION -- TROMP 1M (model={res['model_id']})",
        "=" * 94,
        f"Scan JSON   : {res['scan_json']}",
        f"Params file : {res['params_path']} (sha256={res['params_sha256'][:16]}...)",
        f"Draws n     : {res['draws']:,} | legal={res['legal_count']:,}",
        "\n--- Diagnostic Balance Checks on (Z_bar - mu_Z) ---",
        f"{'Feature':16s} {'mu_exact':>14s} {'Z_bar':>14s} {'diff':>13s} {'SE':>12s} {'z':>8s} {'p':>9s}",
    ]
    for m in diag["marginals"]:
        lines.append(
            f"{m['name']:16s} {m['mu_exact']:14.10f} {m['z_bar']:14.10f} "
            f"{m['diff']:+13.9f} {m['se']:12.9f} {m['z_score']:+8.3f} {m['p_two_sided']:9.4f}"
        )
    lines.extend(
        [
            f"Joint Mahalanobis chi2_{diag['mahalanobis_df']} = {diag['mahalanobis_chi2']:.4f} "
            f"(p = {diag['mahalanobis_p']:.4f})  |  GATE: {diag['gate_status']}",
            f"CV shift Delta_CV = {diag['cv_adjustment_L']:+.4e} "
            f"(SE_diff = {diag['cv_adjustment_SE']:.4e}, z_diff = {diag['z_diff_vs_primary']:+.3f})",
            "",
            f"Primary (m_cpr + B_omit): L = {pr['L']:.6e}  SE = {pr['SE']:.4e} (+- {pr['half_width_pct']:.4f}%)  "
            f"CI95 = [{pr['CI95'][0]:.6e}, {pr['CI95'][1]:.6e}]  (z vs Ost = {pr['z_vs_osterlund_own_SE']:+.2f})",
            f"Secondary CV (frozen b0): L = {cv['L']:.6e}  SE = {cv['SE']:.4e} (+- {cv['half_width_pct']:.4f}%)  "
            f"CI95 = [{cv['CI95'][0]:.6e}, {cv['CI95'][1]:.6e}]  (z vs Ost = {cv['z_vs_osterlund_own_SE']:+.2f})",
            f"Achieved OOS R^2 = {cv['achieved_r2_phase1']:.5f} | VR = {cv['achieved_vr_phase1']:.4f}x | "
            f"SE ratio = {cv['achieved_se_ratio_total']:.5f} | In-sample OLS R^2 = {res['exploratory_in_sample_ols']['r2_ols']:.5f}",
            "=" * 94,
        ]
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pre-registered secondary Control-Variate post-run analyzer.")
    ap.add_argument("--mode", choices=("run", "1m"), default="run", help="Analysis mode: 'run' (two-phase pipeline) or '1m' (scan-fens).")
    ap.add_argument("--outdir", type=Path, help="Read-only pipeline run directory (required for --mode run).")
    ap.add_argument("--cv-chunks", type=Path, help="Directory of cXXXXXX.cv.json files from cv_scan.exe (required for --mode run).")
    ap.add_argument("--scan-json", type=Path, help="JSON output from cv_scan.exe scan-fens (required for --mode 1m).")
    ap.add_argument("--params", type=Path, default=DEFAULT_PARAMS_PATH, help="Frozen prereg_params.json path.")
    ap.add_argument("--settled", type=Path, default=None, help="Optional verified settled_unknowns.json manifest.")
    ap.add_argument("--out-json", type=Path, default=None, help="Optional output JSON path (must NOT be inside --outdir).")
    ap.add_argument("--out-txt", type=Path, default=None, help="Optional output text report path (must NOT be inside --outdir).")
    ap.add_argument("--replay-all", action="store_true", help="Directly replay all Stage-2 automatic proofs in s2_results.txt.")
    ap.add_argument("--require-verified-legal", action="store_true", help="Also require verifier sign-off on newly settled legal entries.")
    args = ap.parse_args(argv)

    params = load_prereg_params(args.params.resolve())

    if args.mode == "1m":
        if args.scan_json is None:
            raise CVAnalysisError("--mode 1m requires --scan-json")
        res = compute_1m_mode(args.scan_json.resolve(), params)
        txt = format_1m_report(res)
    else:
        if args.outdir is None or args.cv_chunks is None:
            raise CVAnalysisError("--mode run requires --outdir and --cv-chunks")
        outdir = args.outdir.resolve()
        cv_chunks_dir = args.cv_chunks.resolve()
        for out_p in (args.out_json, args.out_txt):
            if out_p is not None and is_path_inside(out_p, outdir):
                raise CVAnalysisError(f"Refusing to write output inside read-only --outdir: {out_p}")

        run = load_run_and_cv_chunks(outdir, cv_chunks_dir, params, replay_all=args.replay_all)
        k = len(params["feature_names"])
        sum_z = [math.fsum(ch["sum_z"][j] for ch in run["chunks"]) for j in range(k)]
        sum_zw1 = [math.fsum(ch["sum_zw1"][j] for ch in run["chunks"]) for j in range(k)]
        sum_zz = [
            [math.fsum(ch["sum_zz"][i][j] for ch in run["chunks"]) for j in range(k)]
            for i in range(k)
        ]
        diag = compute_feature_diagnostics(run["n_draws"], sum_z, sum_zz, params)
        auto_block = compute_two_phase_block(run, run["auto_rows"], params, diag, sum_z, sum_zw1)

        settled_block = None
        settled_counts = None
        settled_audit = None
        if args.settled is not None:
            repo_root = detect_repo_root(Path(__file__))
            settled_rows, settled_counts, settled_audit = validate_and_apply_settled(
                run,
                args.settled.resolve(),
                outdir,
                repo_root,
                require_verified_legal=args.require_verified_legal,
            )
            settled_block = compute_two_phase_block(run, settled_rows, params, diag, sum_z, sum_zw1)

        res = {
            "schema_version": "1.0",
            "mode": "run",
            "model_id": params["model_id"],
            "outdir": str(outdir),
            "cv_chunks_dir": str(cv_chunks_dir),
            "params_path": params["path"],
            "params_sha256": params["sha256"],
            "draws": run["n_draws"],
            "n_chunks": run["n_chunks"],
            "survivors": run["survivors"],
            "candidates": run["candidates"],
            "pi": run["cfg"]["s2_pi"],
            "raw_s2_illegal_count_ignored": run["raw_s2_illegal_count"],
            "replay_failures": run["replay_failures"],
            "parity": run["parity"],
            "predicted_performance": params["predicted"],
            "diagnostics": diag,
            "automatic_counts": run["auto_counts"],
            "automatic": auto_block,
            "settled_counts": settled_counts,
            "settled_audit": settled_audit,
            "settled": settled_block,
        }
        txt = format_run_report(res)

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        with args.out_json.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=2)
            f.write("\n")
    if args.out_txt is not None:
        args.out_txt.parent.mkdir(parents=True, exist_ok=True)
        with args.out_txt.open("w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
    sys.stdout.write(txt)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CVAnalysisError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        raise SystemExit(2)
