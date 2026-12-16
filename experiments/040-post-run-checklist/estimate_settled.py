"""Standalone post-run settlement & exact-Fraction Horvitz-Thompson reconciliation script.

Implements HANDOFF.md:89-90 ("A stage-2 position can count as illegal only by a written proof
verified by a subagent ... add an explicit, separately proved list rather than editing results")
and CLAIMS C23 / C25 ("never trust a Stage-2 `illegal:` verdict; only replayed null-move-free
proof games count as legal").

Strictly READ-ONLY on `--outdir` (refuses to write any output inside `--outdir`).

Usage:
    D:\\tools\\venv\\Scripts\\python.exe -I estimate_settled.py \\
        --outdir D:\\tools\\runs\\pilot1e7 \\
        --settled pilot1e7_settled_unknowns.json \\
        [--out-txt summary.txt] [--out-json summary.json] \\
        [--replay-all] [--require-complete] [--require-verified-legal]
"""
from __future__ import annotations

import argparse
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

# Exact combinatorial space size of Tromp's cpr ranker (CLAIMS C6, C14, C18)
N_CPR = 8726713169886222032347729969256422370854716254

# C7 unbiased bias corrections (experiments/004-tromp-ep-bug/)
B_OMIT, SE_B_OMIT = 6.64e39, 8.8e38      # legal positions with m_cpr = 0
B_TOTAL, SE_B_TOTAL = 8.18e39, 9.2e38    # total bias under Tromp m_full convention

# Standard normal 95% quantile matching experiments/018-big-run/estimate.py:29
Z_95 = 1.959964

# Reference benchmarks (CLAIMS.md / DECISIONS.md / experiments/004, 022)
BENCHMARKS = {
    "osterlund": {
        "label": "Osterlund (texel/doc/numlegal.md)",
        "L": 4.823692e44,
        "SE": 0.001974e44,
        "CI95": [4.819822e44, 4.827561e44],
    },
    "tromp_2m_c7": {
        "label": "Tromp 2M (C7 corrected)",
        "L": 4.822011e44,
        "SE": 1.40292614421123e42,
        "CI95": [4.794514e44, 4.849508e44],
    },
    "pilot1e7_c23": {
        "label": "Pilot 1e7 settled (C23)",
        "L": 4.823004e44,
        "SE": 6.3016e41,
        "CI95": [4.810653e44, 4.835355e44],
    },
}

C11_C12_BIAS_BOUND = 1.65e40  # joint 95% upper bound on C9+C10+C12(b) Stage-1 false rejections

NULL_MOVE_TOKENS_LOWER = {"--", "z0", "0000", "@@@@"}
ALLOWED_VERIFIER_VERDICTS = {"PASS", "PROVEN ILLEGAL", "PROVEN_ILLEGAL", "VERIFIED", "CONFIRMED"}
START_FEN4 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
FEN4_RE = re.compile(r"^\S+ [wb] (?:K?Q?k?q?|-) (?:[a-h][36]|-)$")


class SettlementError(ValueError):
    """Raised whenever a manifest, proof game, certificate, or run invariant fails validation."""


def read_lines(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8") as f:
        return [line.rstrip("\r\n") for line in f if line.strip()]


def fen4_of_line(line: str) -> str:
    parts = line.split()
    if len(parts) < 4:
        raise SettlementError(f"Malformed FEN line (fewer than 4 fields): {line!r}")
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
    cand_manifest = manifest_dir / p
    if cand_manifest.exists():
        return cand_manifest
    return cand_repo


def _clean_san_tokens(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        tokens = [str(t).strip() for t in raw if str(t).strip()]
    elif isinstance(raw, str):
        tokens = raw.strip().split()
    else:
        raise SettlementError(f"proof_san must be string or list of strings, got {type(raw).__name__}")
    out: list[str] = []
    for tok in tokens:
        if re.fullmatch(r"\d+\.+", tok):
            continue
        if tok in ("*", "1-0", "0-1", "1/2-1/2"):
            continue
        out.append(tok)
    return out


def _clean_uci_tokens(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()]
    if isinstance(raw, str):
        return raw.strip().split()
    raise SettlementError(f"proof_uci must be string or list of strings, got {type(raw).__name__}")


def replay_san_proof(target_fen4: str, raw_san: str | list[str]) -> list[str]:
    tokens = _clean_san_tokens(raw_san)
    if not tokens and target_fen4 != START_FEN4:
        raise SettlementError(f"Empty SAN proof for non-starting position {target_fen4}")
    board = chess.Board()
    uci_moves: list[str] = []
    for ply_idx, tok in enumerate(tokens, start=1):
        if tok.lower() in NULL_MOVE_TOKENS_LOWER:
            raise SettlementError(f"Null move rejected at ply {ply_idx}: {tok!r}")
        try:
            mv = board.parse_san(tok)
        except Exception as exc:  # noqa: BLE001
            raise SettlementError(f"Illegal or unparseable SAN move at ply {ply_idx} ({tok!r}): {exc}") from exc
        if not mv or mv == chess.Move.null():
            raise SettlementError(f"Null move object rejected at ply {ply_idx}: {tok!r}")
        if not board.is_legal(mv):
            raise SettlementError(f"Move not FIDE-legal at ply {ply_idx}: {tok!r}")
        board.push(mv)
        uci_moves.append(mv.uci())
    got = board_fen4(board)
    if got != target_fen4:
        raise SettlementError(f"SAN replay target FEN mismatch: reached {got!r}, expected {target_fen4!r}")
    return uci_moves


def replay_uci_proof(target_fen4: str, raw_uci: str | list[str]) -> list[str]:
    tokens = _clean_uci_tokens(raw_uci)
    if not tokens and target_fen4 != START_FEN4:
        raise SettlementError(f"Empty UCI proof for non-starting position {target_fen4}")
    board = chess.Board()
    uci_moves: list[str] = []
    for ply_idx, tok in enumerate(tokens, start=1):
        if tok.lower() in NULL_MOVE_TOKENS_LOWER:
            raise SettlementError(f"Null move rejected at ply {ply_idx}: {tok!r}")
        try:
            mv = chess.Move.from_uci(tok)
        except Exception as exc:  # noqa: BLE001
            raise SettlementError(f"Invalid UCI move at ply {ply_idx} ({tok!r}): {exc}") from exc
        if not mv or mv == chess.Move.null():
            raise SettlementError(f"Null move object rejected at ply {ply_idx}: {tok!r}")
        if not board.is_legal(mv):
            raise SettlementError(f"Move not FIDE-legal at ply {ply_idx}: {tok!r}")
        board.push(mv)
        uci_moves.append(mv.uci())
    got = board_fen4(board)
    if got != target_fen4:
        raise SettlementError(f"UCI replay target FEN mismatch: reached {got!r}, expected {target_fen4!r}")
    return uci_moves


def replay_pgn_proof(target_fen4: str, pgn_text: str) -> list[str]:
    if not isinstance(pgn_text, str) or not pgn_text.strip():
        raise SettlementError(f"Empty PGN proof for {target_fen4}")
    # Strip brace comments and headers before checking raw tokens for null-move literals
    no_headers = "\n".join(ln for ln in pgn_text.splitlines() if not ln.lstrip().startswith("["))
    no_comments = re.sub(r"\{[^}]*\}", " ", no_headers)
    for tok in re.split(r"\s+", no_comments.strip()):
        cleaned = re.sub(r"^\d+\.+", "", tok)
        if cleaned.lower() in NULL_MOVE_TOKENS_LOWER:
            raise SettlementError(f"Null move token rejected in PGN: {tok!r}")

    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise SettlementError(f"Could not parse PGN proof for {target_fen4}")
    if game.errors:
        raise SettlementError(f"PGN parse errors for {target_fen4}: {game.errors}")
    if "FEN" in game.headers or game.headers.get("SetUp") == "1":
        raise SettlementError(f"PGN proof must start from standard initial position S_0 (no [FEN]/[SetUp] tag): {target_fen4}")

    board = chess.Board()
    uci_moves: list[str] = []
    for ply_idx, mv in enumerate(game.mainline_moves(), start=1):
        if not mv or mv == chess.Move.null():
            raise SettlementError(f"Null move rejected in PGN at ply {ply_idx}")
        if not board.is_legal(mv):
            raise SettlementError(f"Illegal move in PGN at ply {ply_idx}: {mv.uci()}")
        board.push(mv)
        uci_moves.append(mv.uci())
    if not uci_moves and target_fen4 != START_FEN4:
        raise SettlementError(f"PGN contains zero moves for non-starting position {target_fen4}")
    got = board_fen4(board)
    if got != target_fen4:
        raise SettlementError(f"PGN replay target FEN mismatch: reached {got!r}, expected {target_fen4!r}")
    return uci_moves


def replay_texel_s2_line(line: str) -> tuple[str, bool, str]:
    parts = line.split()
    goal = " ".join(parts[:4])
    if len(parts) < 8 or parts[6] != "legal:" or parts[7] != "proof:":
        return goal, False, "no proof"
    try:
        uci = replay_san_proof(goal, parts[8:])
    except SettlementError as exc:
        return goal, False, str(exc)
    return goal, True, f"{len(uci)} plies"


def compute_exact(
    n: int,
    pi_val: float | str,
    hist: dict[int, int],
    s2rows: list[tuple[int, str]],
    b: float,
    seb: float,
) -> dict[str, Any]:
    """Compute exact-Fraction Horvitz-Thompson estimates and variance components."""
    pi_frac = Fraction(str(pi_val))
    if pi_frac <= 0 or pi_frac > 1:
        raise SettlementError(f"Invalid Stage-2 probability pi={pi_val}")

    A1 = sum((Fraction(c, m) for m, c in hist.items()), Fraction(0))
    A2 = sum((Fraction(c, m * m) for m, c in hist.items()), Fraction(0))
    I1 = sum((Fraction(1, m) for m, o in s2rows if o == "illegal"), Fraction(0))
    I2 = sum((Fraction(1, m * m) for m, o in s2rows if o == "illegal"), Fraction(0))
    U1 = sum((Fraction(1, m) for m, o in s2rows if o == "unknown"), Fraction(0))
    U2 = sum((Fraction(1, m * m) for m, o in s2rows if o == "unknown"), Fraction(0))

    n_frac = Fraction(n)
    scale = Fraction(N_CPR, n)

    out: dict[str, Any] = {
        "exact_rationals": {
            "pi": str(pi_frac),
            "A1": str(A1),
            "A2": str(A2),
            "I1": str(I1),
            "I2": str(I2),
            "U1": str(U1),
            "U2": str(U2),
        }
    }
    for ver, (r1, r2) in (("low", (I1 + U1, I2 + U2)), ("high", (I1, I2))):
        T = A1 - r1 / pi_frac
        Q = A2 - r2 / pi_frac
        s2z = (Q - T * T / n_frac) / (n - 1)
        if s2z < 0:
            raise SettlementError(f"Negative Phase-1 variance estimate s2z={float(s2z)} in version={ver}")
        var1 = Fraction(N_CPR) ** 2 * s2z / n_frac
        var2 = (scale ** 2) * (1 - pi_frac) / (pi_frac ** 2) * r2
        L0 = scale * T

        L0_f = float(L0)
        L_f = L0_f + b
        var1_f = float(var1)
        var2_f = float(var2)
        var_corr_f = seb * seb
        var_tot_f = var1_f + var2_f + var_corr_f

        se_p1 = math.sqrt(var1_f)
        se_p2 = math.sqrt(var2_f)
        se = math.sqrt(var_tot_f)
        ci95 = [L_f - Z_95 * se, L_f + Z_95 * se]
        rel_var = float(s2z / ((T / n_frac) ** 2)) if T > 0 else None

        out[ver] = {
            "T_exact": str(T),
            "Q_exact": str(Q),
            "T": float(T),
            "L_without_correction": L0_f,
            "L": L_f,
            "SE": se,
            "SE_phase1": se_p1,
            "SE_phase2": se_p2,
            "SE_correction": seb,
            "var_share_phase1": var1_f / var_tot_f if var_tot_f > 0 else 0.0,
            "var_share_phase2": var2_f / var_tot_f if var_tot_f > 0 else 0.0,
            "var_share_correction": var_corr_f / var_tot_f if var_tot_f > 0 else 0.0,
            "CI95": ci95,
            "half_width_pct": (Z_95 * se / L_f * 100.0) if L_f > 0 else None,
            "rel_var_per_draw": rel_var,
        }

    iv = [out["low"]["CI95"][0], out["high"]["CI95"][1]]
    mid_ref = out["low"]["L"]
    full_width_pct = (iv[1] - iv[0]) / mid_ref * 100.0
    ost = BENCHMARKS["osterlund"]
    ost_full_width_pct = (2.0 * Z_95 * ost["SE"] / ost["L"]) * 100.0

    out["interval95"] = iv
    out["full_width_pct"] = full_width_pct
    out["half_width_pct"] = full_width_pct / 2.0
    out["width_ratio_vs_osterlund"] = ost_full_width_pct / full_width_pct if full_width_pct > 0 else None
    out["narrower_factor_vs_osterlund"] = out["width_ratio_vs_osterlund"]
    return out


def compute_benchmark_comparisons(est_block: dict[str, Any]) -> dict[str, Any]:
    """Compare estimate to Österlund, Tromp 2M (C7), and settled Pilot 1e7 (C23)."""
    lo, hi = est_block["low"], est_block["high"]
    settled_point = abs(lo["L"] - hi["L"]) == 0.0 and abs(lo["SE"] - hi["SE"]) == 0.0
    comps: dict[str, Any] = {"is_point_estimate": settled_point}
    for key, bm in BENCHMARKS.items():
        diff_lo = lo["L"] - bm["L"]
        pct_lo = diff_lo / bm["L"] * 100.0
        diff_hi = hi["L"] - bm["L"]
        pct_hi = diff_hi / bm["L"] * 100.0
        se_diff_indep = math.sqrt(lo["SE"] ** 2 + bm["SE"] ** 2)
        z_own_se = diff_lo / lo["SE"]
        z_indep = diff_lo / se_diff_indep
        entry: dict[str, Any] = {
            "benchmark_label": bm["label"],
            "benchmark_L": bm["L"],
            "benchmark_SE": bm["SE"],
            "diff_L_low": diff_lo,
            "diff_pct_low": pct_lo,
            "diff_L_high": diff_hi,
            "diff_pct_high": pct_hi,
            "z_vs_own_SE_low": z_own_se,
            "z_indep_low": z_indep,
            "benchmark_in_interval95": est_block["interval95"][0] <= bm["L"] <= est_block["interval95"][1],
        }
        if key == "osterlund" and settled_point:
            # Exploratory inverse-variance pooling (C11/C12 shared Stage-1 caveat applies)
            w_ours = 1.0 / (lo["SE"] ** 2)
            w_ost = 1.0 / (bm["SE"] ** 2)
            L_pool = (w_ours * lo["L"] + w_ost * bm["L"]) / (w_ours + w_ost)
            se_pool = math.sqrt(1.0 / (w_ours + w_ost))
            entry["exploratory_ivw_pooled"] = {
                "L": L_pool,
                "SE": se_pool,
                "CI95": [L_pool - Z_95 * se_pool, L_pool + Z_95 * se_pool],
                "half_width_pct": Z_95 * se_pool / L_pool * 100.0,
                "weight_ours": w_ours / (w_ours + w_ost),
                "weight_osterlund": w_ost / (w_ours + w_ost),
                "consistent_2sigma": abs(z_indep) < 2.0,
                "caveat": "EXPLORATORY ONLY: assumes independent sampling noise; shares Texel Stage-1 code lineage (C11/C12 bias bound <= 1.65e40).",
            }
        comps[key] = entry
    return comps


def load_run_readonly(outdir: Path, replay_all: bool) -> dict[str, Any]:
    """Read all primary run artifacts strictly read-only."""
    cfg_path = outdir / "config.json"
    if not cfg_path.is_file():
        raise SettlementError(f"Missing config.json in {outdir}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    # Optional selection_meta.json cross-check
    sel_meta_path = outdir / "s2" / "selection_meta.json"
    if sel_meta_path.is_file():
        sel_meta = json.loads(sel_meta_path.read_text(encoding="utf-8"))
        for k in ("seed", "n_chunks", "draws_per_chunk", "s2_seed", "s2_pi"):
            if sel_meta.get(k) != cfg.get(k):
                raise SettlementError(
                    f"selection_meta.json mismatch for {k}: {sel_meta.get(k)} vs config.json {cfg.get(k)}"
                )

    done_paths = sorted(glob.glob(str(outdir / "s1" / "c*.done.json")))
    if len(done_paths) != cfg["n_chunks"]:
        raise SettlementError(f"Expected {cfg['n_chunks']} done chunks in {outdir / 's1'}, found {len(done_paths)}")

    n_draws = 0
    survivors = 0
    hist_cpr: dict[int, int] = {}
    hist_full: dict[int, int] = {}
    for p in done_paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        n_draws += int(d["draws"])
        survivors += int(d["survivors"])
        for m, c in d["m_cpr_hist"].items():
            hist_cpr[int(m)] = hist_cpr.get(int(m), 0) + int(c)
        for m, c in d["m_full_hist"].items():
            hist_full[int(m)] = hist_full.get(int(m), 0) + int(c)

    sel_path = outdir / "s2" / "selected.tsv"
    if not sel_path.is_file():
        raise SettlementError(f"Missing s2/selected.tsv in {outdir}")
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
        raise SettlementError(f"Missing results/s2_results.txt in {outdir}")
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
            raise SettlementError(f"Missing results/replay.tsv in {outdir} (pass --replay-all to replay directly)")
        for line in read_lines(replay_path):
            parts = line.split("\t")
            if len(parts) == 3 and parts[1] in ("OK", "BAD"):
                replay_ok[parts[0]] = parts[1] == "OK"
                if parts[1] != "OK":
                    replay_failures.append(f"{parts[0]} ({parts[2]})")

    # Classify automatic Stage-2 outcomes strictly under C25 (Stage-2 illegal NEVER trusted)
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
            # Includes Stage-2 'illegal' (never trusted per C25), 'unknown', missing, and failed replays
            outcome = "unknown"
            auto_unknown_fens.setdefault(f4, []).append(row)
        auto_counts[outcome] += 1
        auto_rows.append({**row, "auto_outcome": outcome, "texel_status": st})

    return {
        "cfg": cfg,
        "n_draws": n_draws,
        "survivors": survivors,
        "candidates": sum(hist_cpr.values()),
        "hist_cpr": hist_cpr,
        "hist_full": hist_full,
        "sel_rows": sel_rows,
        "auto_rows": auto_rows,
        "auto_counts": auto_counts,
        "auto_unknown_fens": auto_unknown_fens,
        "auto_legal_fens": auto_legal_fens,
        "raw_s2_illegal_count": raw_s2_illegal_count,
        "replay_failures": replay_failures,
        "replayed_all_auto": replay_all,
    }


def _require_nonempty_text_file(path: Path, desc: str) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise SettlementError(f"{desc} does not exist or is empty: {path}")
    if not path.read_text(encoding="utf-8", errors="replace").strip():
        raise SettlementError(f"{desc} is whitespace-only: {path}")


def _extract_cert_fen4(obj: dict[str, Any]) -> str | None:
    for k in ("fen", "fen4", "input_fen", "target_fen"):
        if k in obj and isinstance(obj[k], str) and obj[k].strip():
            return fen4_of_line(obj[k])
    return None


def _validate_json_certificate(cert_path: Path, target_fen4: str) -> None:
    """Strictly validate a JSON illegality certificate: must explicitly assert ILLEGAL for target_fen4."""
    try:
        data = json.loads(cert_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SettlementError(f"Invalid JSON certificate at {cert_path}: {exc}") from exc

    if isinstance(data, dict):
        if "verdict" in data:
            v = str(data["verdict"]).upper()
            if v != "ILLEGAL":
                raise SettlementError(f"JSON certificate {cert_path} has verdict={v!r}, expected 'ILLEGAL'")
            cfen = _extract_cert_fen4(data)
            if cfen is None:
                raise SettlementError(f"JSON certificate {cert_path} missing target FEN field ('fen'/'fen4')")
            if cfen != target_fen4:
                raise SettlementError(
                    f"JSON certificate {cert_path} FEN mismatch: {cfen!r} != {target_fen4!r}"
                )
            return
        for list_key in ("certificates", "results", "entries"):
            if isinstance(data.get(list_key), list):
                matches = [
                    item for item in data[list_key]
                    if isinstance(item, dict) and _extract_cert_fen4(item) == target_fen4
                ]
                if not matches:
                    raise SettlementError(
                        f"JSON certificate collection {cert_path} ({list_key}) contains no entry for {target_fen4!r}"
                    )
                if not any(str(m.get("verdict", "")).upper() == "ILLEGAL" for m in matches):
                    raise SettlementError(
                        f"JSON certificate collection {cert_path} does not mark {target_fen4!r} as ILLEGAL"
                    )
                return
    elif isinstance(data, list):
        matches = [
            item for item in data
            if isinstance(item, dict) and _extract_cert_fen4(item) == target_fen4
        ]
        if matches and any(str(m.get("verdict", "")).upper() == "ILLEGAL" for m in matches):
            return
        raise SettlementError(
            f"JSON certificate list {cert_path} contains no ILLEGAL entry matching {target_fen4!r}"
        )

    raise SettlementError(
        f"Unrecognized JSON certificate schema at {cert_path}: must contain 'verdict'+'fen' or a 'certificates'/'results'/'entries' list marking {target_fen4!r} ILLEGAL"
    )


def validate_and_apply_settled(
    run: dict[str, Any],
    manifest_path: Path,
    outdir: Path,
    repo_root: Path,
    require_verified_legal: bool,
) -> dict[str, Any]:
    """Validate settled_unknowns.json rigorously and return verified verdict overrides + audit trail."""
    if not manifest_path.is_file():
        raise SettlementError(f"Settled manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise SettlementError("Settled manifest root must be a JSON object")
    if manifest.get("schema_version") != "1.0":
        raise SettlementError(f"Unsupported schema_version: {manifest.get('schema_version')!r} (expected '1.0')")
    entries = manifest.get("entries")
    if not isinstance(entries, list):
        raise SettlementError("Settled manifest 'entries' must be a list")

    cfg = run["cfg"]
    # Cross-check optional run metadata against outdir/config.json
    meta_checks = [
        ("run_seed", "seed"),
        ("run_n_chunks", "n_chunks"),
        ("run_s2_seed", "s2_seed"),
        ("run_s2_pi", "s2_pi"),
    ]
    for mkey, ckey in meta_checks:
        if mkey in manifest and manifest[mkey] is not None:
            if mkey == "run_s2_pi":
                if Fraction(str(manifest[mkey])) != Fraction(str(cfg[ckey])):
                    raise SettlementError(
                        f"Manifest {mkey}={manifest[mkey]} mismatches run config {ckey}={cfg[ckey]}"
                    )
            elif manifest[mkey] != cfg[ckey]:
                raise SettlementError(
                    f"Manifest {mkey}={manifest[mkey]} mismatches run config {ckey}={cfg[ckey]}"
                )

    manifest_dir = manifest_path.resolve().parent
    seen_fens: set[str] = set()
    overrides: dict[str, str] = {}
    audit_entries: list[dict[str, Any]] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise SettlementError(f"entries[{idx}] must be a JSON object")
        fen = entry.get("fen")
        if not isinstance(fen, str) or not FEN4_RE.match(fen):
            raise SettlementError(f"entries[{idx}] invalid 4-field D1 FEN: {fen!r}")
        if fen in seen_fens:
            raise SettlementError(f"entries[{idx}] duplicate FEN in manifest: {fen!r}")
        seen_fens.add(fen)

        if fen in run["auto_legal_fens"]:
            raise SettlementError(
                f"entries[{idx}] FEN {fen!r} is already automatically legal in {outdir}; "
                "settled manifest must contain only automatic Stage-2 unknowns"
            )
        if fen not in run["auto_unknown_fens"]:
            raise SettlementError(
                f"entries[{idx}] FEN {fen!r} is NOT among automatic Stage-2 unknowns of {outdir}"
            )

        # Cross-check optional row metadata against s2/selected.tsv
        matched_rows = run["auto_unknown_fens"][fen]
        for field in ("chunk", "draw", "m_cpr", "m_full"):
            if field in entry and entry[field] is not None:
                if not any(r[field] == entry[field] for r in matched_rows):
                    raise SettlementError(
                        f"entries[{idx}] ({fen}) {field}={entry[field]} does not match s2/selected.tsv "
                        f"({[r[field] for r in matched_rows]})"
                    )

        verdict = entry.get("verdict")
        if verdict not in ("legal", "illegal", "unknown"):
            raise SettlementError(f"entries[{idx}] ({fen}) invalid verdict: {verdict!r}")

        prover = entry.get("prover")
        verifier = entry.get("verifier")
        verified = entry.get("verified")
        verifier_verdict = entry.get("verifier_verdict")
        verifier_report_path_raw = entry.get("verifier_report_path")

        if verdict == "legal":
            if verified is not None and verified is not True:
                raise SettlementError(
                    f"entries[{idx}] ({fen}) legal entry has verified={verified!r}; refusing unverified/rejected entry"
                )
            replayed_sequences: list[tuple[str, list[str]]] = []
            if entry.get("proof_san") is not None:
                replayed_sequences.append(("san", replay_san_proof(fen, entry["proof_san"])))
            if entry.get("proof_uci") is not None:
                replayed_sequences.append(("uci", replay_uci_proof(fen, entry["proof_uci"])))
            if entry.get("proof_pgn") is not None:
                replayed_sequences.append(("pgn", replay_pgn_proof(fen, entry["proof_pgn"])))
            if entry.get("proof_pgn_path") is not None:
                pgn_path = resolve_ref_path(str(entry["proof_pgn_path"]), repo_root, manifest_dir)
                _require_nonempty_text_file(pgn_path, f"entries[{idx}] ({fen}) proof_pgn_path")
                replayed_sequences.append(("pgn_path", replay_pgn_proof(fen, pgn_path.read_text(encoding="utf-8"))))

            if not replayed_sequences:
                raise SettlementError(
                    f"entries[{idx}] ({fen}) verdict='legal' requires at least one of proof_san, proof_uci, proof_pgn, or proof_pgn_path"
                )
            # If multiple formats provided, ensure they agree on the exact move sequence
            first_fmt, first_seq = replayed_sequences[0]
            for fmt, seq in replayed_sequences[1:]:
                if seq != first_seq:
                    raise SettlementError(
                        f"entries[{idx}] ({fen}) proof format mismatch between {first_fmt} and {fmt}"
                    )

            if require_verified_legal:
                if verified is not True:
                    raise SettlementError(f"entries[{idx}] ({fen}) --require-verified-legal requires verified=true")
                if not isinstance(verifier, str) or not verifier.strip():
                    raise SettlementError(f"entries[{idx}] ({fen}) --require-verified-legal requires verifier")
                if isinstance(prover, str) and prover.strip() and prover.strip().lower() == verifier.strip().lower():
                    raise SettlementError(
                        f"entries[{idx}] ({fen}) verifier {verifier!r} cannot equal prover {prover!r}"
                    )
                if not isinstance(verifier_report_path_raw, str) or not verifier_report_path_raw.strip():
                    raise SettlementError(
                        f"entries[{idx}] ({fen}) --require-verified-legal requires verifier_report_path"
                    )
                vrp = resolve_ref_path(verifier_report_path_raw, repo_root, manifest_dir)
                _require_nonempty_text_file(vrp, f"entries[{idx}] ({fen}) verifier_report_path")

            overrides[fen] = "legal"
            audit_entries.append(
                {
                    "fen": fen,
                    "verdict": "legal",
                    "plies": len(first_seq),
                    "proof_formats_replayed": [fmt for fmt, _ in replayed_sequences],
                    "verified": bool(verified is True),
                    "verifier": verifier,
                }
            )

        elif verdict == "illegal":
            # Strict non-negotiable enforcement of HANDOFF.md:89-90 & C25:
            # An illegal verdict is NEVER accepted without an existing proof/certificate + independent verifier sign-off.
            if verified is not True:
                raise SettlementError(
                    f"Unverified illegal entry refused for entries[{idx}] ({fen}): "
                    f"verified must be boolean true, got {verified!r}"
                )
            if not isinstance(verifier, str) or not verifier.strip():
                raise SettlementError(
                    f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing non-empty 'verifier'"
                )
            if isinstance(prover, str) and prover.strip() and prover.strip().lower() == verifier.strip().lower():
                raise SettlementError(
                    f"Unverified illegal entry refused for entries[{idx}] ({fen}): "
                    f"self-verification forbidden (verifier == prover == {verifier!r})"
                )
            if not isinstance(verifier_verdict, str) or verifier_verdict.strip().upper() not in ALLOWED_VERIFIER_VERDICTS:
                raise SettlementError(
                    f"Unverified illegal entry refused for entries[{idx}] ({fen}): "
                    f"verifier_verdict={verifier_verdict!r} not in {sorted(ALLOWED_VERIFIER_VERDICTS)}"
                )

            cert_raw = entry.get("certificate_path")
            if not isinstance(cert_raw, str) or not cert_raw.strip():
                raise SettlementError(
                    f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing 'certificate_path'"
                )
            cert_path = resolve_ref_path(cert_raw, repo_root, manifest_dir)
            if cert_path.resolve() == manifest_path.resolve():
                raise SettlementError(
                    f"Illegal entry refused for entries[{idx}] ({fen}): certificate_path cannot be the manifest itself"
                )
            if is_path_inside(cert_path, outdir):
                raise SettlementError(
                    f"Illegal entry refused for entries[{idx}] ({fen}): certificate_path {cert_path} points inside "
                    f"raw run directory {outdir} (C25: Stage-2 texelutil output is NEVER a valid illegality proof)"
                )
            _require_nonempty_text_file(cert_path, f"Unverified illegal entry refused for entries[{idx}] ({fen}): certificate_path")
            cert_hash = sha256_file(cert_path)
            if entry.get("certificate_sha256") is not None:
                expected_hash = str(entry["certificate_sha256"]).lower()
                if cert_hash.lower() != expected_hash:
                    raise SettlementError(
                        f"Certificate SHA-256 mismatch for entries[{idx}] ({fen}): "
                        f"got {cert_hash}, expected {expected_hash}"
                    )
            if cert_path.suffix.lower() == ".json":
                _validate_json_certificate(cert_path, fen)

            if not isinstance(verifier_report_path_raw, str) or not verifier_report_path_raw.strip():
                raise SettlementError(
                    f"Unverified illegal entry refused for entries[{idx}] ({fen}): missing 'verifier_report_path'"
                )
            vrp = resolve_ref_path(verifier_report_path_raw, repo_root, manifest_dir)
            if vrp.resolve() == manifest_path.resolve():
                raise SettlementError(
                    f"Illegal entry refused for entries[{idx}] ({fen}): verifier_report_path cannot be the manifest itself"
                )
            if vrp.resolve() == cert_path.resolve():
                raise SettlementError(
                    f"Illegal entry refused for entries[{idx}] ({fen}): verifier_report_path cannot be the same file as certificate_path"
                )
            if is_path_inside(vrp, outdir):
                raise SettlementError(
                    f"Illegal entry refused for entries[{idx}] ({fen}): verifier_report_path points inside raw run dir"
                )
            _require_nonempty_text_file(vrp, f"Unverified illegal entry refused for entries[{idx}] ({fen}): verifier_report_path")
            vrp_hash = sha256_file(vrp)
            if entry.get("verifier_report_sha256") is not None:
                expected_vrp = str(entry["verifier_report_sha256"]).lower()
                if vrp_hash.lower() != expected_vrp:
                    raise SettlementError(
                        f"Verifier report SHA-256 mismatch for entries[{idx}] ({fen}): "
                        f"got {vrp_hash}, expected {expected_vrp}"
                    )

            overrides[fen] = "illegal"
            audit_entries.append(
                {
                    "fen": fen,
                    "verdict": "illegal",
                    "certificate_path": str(cert_raw),
                    "certificate_sha256": cert_hash,
                    "verifier": verifier,
                    "verifier_verdict": verifier_verdict,
                    "verifier_report_path": str(verifier_report_path_raw),
                    "verifier_report_sha256": vrp_hash,
                }
            )

        else:  # verdict == "unknown"
            overrides[fen] = "unknown"
            audit_entries.append({"fen": fen, "verdict": "unknown"})

    return {
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_file(manifest_path),
        "manifest_entry_count": len(entries),
        "overrides": overrides,
        "audit_entries": audit_entries,
    }


def format_report(summary: dict[str, Any]) -> str:
    lines: list[str] = []
    run_info = summary["run"]
    lines.append(f"=== Settlement Reconciliation Report: {run_info['name']} ===")
    lines.append(
        f"Run outdir (read-only): {run_info['outdir']} | seed={run_info['seed']} "
        f"| chunks={run_info['n_chunks']} | draws n={run_info['draws']:,} | pi={run_info['pi']}"
    )
    lines.append(
        f"Phase 1: survivors={run_info['survivors']:,} ({run_info['survivors'] / run_info['draws']:.5f}), "
        f"stage1_illegal={run_info['stage1_illegal']:,}, "
        f"candidates={run_info['candidates']:,} ({run_info['candidates'] / run_info['draws']:.5f})"
    )
    lines.append(
        f"Stage 2 checks: selected={run_info['stage2_selected']:,}, "
        f"raw_s2_illegal_lines_ignored_per_C25={run_info['raw_s2_illegal_count']}, "
        f"replay_failures={len(run_info['replay_failures'])}, "
        f"replayed_all_auto={run_info['replayed_all_auto']}"
    )

    def append_block(title: str, outcomes: dict[str, int], est_cpr: dict[str, Any], est_full: dict[str, Any], comps: dict[str, Any]) -> None:
        lines.append("")
        lines.append(f"--- {title} ---")
        lines.append(
            f"  Stage-2 outcomes: legal={outcomes['legal']:,}, illegal={outcomes['illegal']:,}, "
            f"unknown={outcomes['unknown']:,}"
        )
        lo, hi = est_cpr["low"], est_cpr["high"]
        iv = est_cpr["interval95"]
        lines.append(f"  Primary (m_cpr + B_omit {B_OMIT:.3g} +- {SE_B_OMIT:.2g}) [ESTIMATED]:")
        lines.append(
            f"    unknowns illegal (low) : L = {lo['L']:.6e}  SE = {lo['SE']:.4e} "
            f"(p1={lo['SE_phase1']:.3e} [{lo['var_share_phase1']*100:.2f}%], "
            f"p2={lo['SE_phase2']:.3e} [{lo['var_share_phase2']*100:.2f}%], "
            f"corr={lo['SE_correction']:.2e} [{lo['var_share_correction']*100:.4f}%])  "
            f"CI95 = [{lo['CI95'][0]:.6e}, {lo['CI95'][1]:.6e}]"
        )
        lines.append(
            f"    unknowns legal   (high): L = {hi['L']:.6e}  SE = {hi['SE']:.4e} "
            f"(p1={hi['SE_phase1']:.3e}, p2={hi['SE_phase2']:.3e})  "
            f"CI95 = [{hi['CI95'][0]:.6e}, {hi['CI95'][1]:.6e}]"
        )
        lines.append(
            f"    95% interval covering both: [{iv[0]:.6e}, {iv[1]:.6e}] "
            f"(full width {est_cpr['full_width_pct']:.4f}% of L, half-width +- {est_cpr['half_width_pct']:.4f}%, "
            f"{est_cpr['narrower_factor_vs_osterlund']:.2f}x narrower than Osterlund)"
        )
        lines.append(f"    relative variance per draw (phase 1, high/low): {hi['rel_var_per_draw']:.4f} / {lo['rel_var_per_draw']:.4f}")
        lines.append(
            f"  Tromp convention (m_full + B {B_TOTAL:.3g}) [ESTIMATED]: "
            f"L_low={est_full['low']['L']:.6e}, L_high={est_full['high']['L']:.6e}, "
            f"interval=[{est_full['interval95'][0]:.6e}, {est_full['interval95'][1]:.6e}]"
        )
        lines.append("  Benchmark comparisons:")
        for bk in ("osterlund", "tromp_2m_c7", "pilot1e7_c23"):
            c = comps[bk]
            if comps["is_point_estimate"]:
                lines.append(
                    f"    vs {c['benchmark_label']} ({c['benchmark_L']:.6e}): "
                    f"{c['diff_pct_low']:+.4f}% ({c['z_vs_own_SE_low']:+.2f} own SE, "
                    f"{c['z_indep_low']:+.2f} combined SE; inside 95% CI: {c['benchmark_in_interval95']})"
                )
            else:
                lines.append(
                    f"    vs {c['benchmark_label']} ({c['benchmark_L']:.6e}): "
                    f"low {c['diff_pct_low']:+.4f}%, high {c['diff_pct_high']:+.4f}% "
                    f"(inside 95% interval: {c['benchmark_in_interval95']})"
                )
            if "exploratory_ivw_pooled" in c:
                p = c["exploratory_ivw_pooled"]
                gate = "consistent |z|<2" if p["consistent_2sigma"] else "WARNING |z|>=2: pooling NOT recommended"
                lines.append(
                    f"    [EXPLORATORY / SECONDARY] IVW pooled with Osterlund ({gate}): "
                    f"L = {p['L']:.6e}  SE = {p['SE']:.4e}  CI95 = [{p['CI95'][0]:.6e}, {p['CI95'][1]:.6e}] "
                    f"(+- {p['half_width_pct']:.4f}%; weights ours={p['weight_ours']:.3f}, ost={p['weight_osterlund']:.3f}; "
                    f"caveat: shared Texel Stage-1 lineage, C11/C12 bound <= {C11_C12_BIAS_BOUND:.2e})"
                )

    append_block(
        "AUTOMATIC-ONLY BASELINE (unmodified outdir; C25 rule enforced)",
        summary["automatic"]["stage2_outcomes"],
        summary["automatic"]["estimate_m_cpr_plus_B_omit"],
        summary["automatic"]["estimate_tromp_convention_m_full_plus_B"],
        summary["automatic"]["comparisons"],
    )

    if summary["settled"] is not None:
        s = summary["settled"]
        m = s["manifest_audit"]
        n_leg = sum(1 for a in m["audit_entries"] if a["verdict"] == "legal")
        n_ill = sum(1 for a in m["audit_entries"] if a["verdict"] == "illegal")
        n_unk = sum(1 for a in m["audit_entries"] if a["verdict"] == "unknown")
        lines.append("")
        lines.append(
            f"Settlement manifest verified: {m['manifest_path']} (SHA-256 {m['manifest_sha256'][:16]}...; "
            f"{n_leg} legal proofs replayed in python-chess [0 null moves], "
            f"{n_ill} independently verified illegality certificates, {n_unk} kept unknown)"
        )
        append_block(
            "SETTLED PRIMARY ESTIMATE (automatic + verified settled_unknowns.json)",
            s["stage2_outcomes"],
            s["estimate_m_cpr_plus_B_omit"],
            s["estimate_tromp_convention_m_full_plus_B"],
            s["comparisons"],
        )

    lines.append("")
    lines.append(
        f"Mandatory Stage-1 caveat (CLAIMS C11/C12): Stage-1 texelutil illegal verdicts are trusted; "
        f"joint 95% upper bound on C9/C10/C12(b) false-rejection bias is <= {C11_C12_BIAS_BOUND:.2e} "
        f"(<= 0.0034% of L; point estimate 0)."
    )
    return "\n".join(lines) + "\n"


def reconcile(
    outdir: Path,
    settled_path: Path | None = None,
    repo_root: Path | None = None,
    replay_all: bool = False,
    require_complete: bool = False,
    require_verified_legal: bool = False,
) -> dict[str, Any]:
    outdir = outdir.resolve()
    if repo_root is None:
        repo_root = detect_repo_root(Path(__file__).resolve().parent)

    run = load_run_readonly(outdir, replay_all=replay_all)
    cfg = run["cfg"]
    n_draws = run["n_draws"]
    pi_val = cfg["s2_pi"]

    auto_s2_cpr = [(r["m_cpr"], r["auto_outcome"]) for r in run["auto_rows"]]
    auto_s2_full = [(r["m_full"], r["auto_outcome"]) for r in run["auto_rows"]]
    auto_est_cpr = compute_exact(n_draws, pi_val, run["hist_cpr"], auto_s2_cpr, B_OMIT, SE_B_OMIT)
    auto_est_full = compute_exact(n_draws, pi_val, run["hist_full"], auto_s2_full, B_TOTAL, SE_B_TOTAL)
    auto_comps = compute_benchmark_comparisons(auto_est_cpr)

    settled_block: dict[str, Any] | None = None
    if settled_path is not None:
        manifest_audit = validate_and_apply_settled(
            run=run,
            manifest_path=settled_path,
            outdir=outdir,
            repo_root=repo_root,
            require_verified_legal=require_verified_legal,
        )
        overrides = manifest_audit["overrides"]
        settled_counts = {"legal": 0, "illegal": 0, "unknown": 0}
        settled_s2_cpr: list[tuple[int, str]] = []
        settled_s2_full: list[tuple[int, str]] = []
        remaining_unknowns: list[dict[str, Any]] = []
        for row in run["auto_rows"]:
            o = overrides.get(row["fen"], row["auto_outcome"])
            settled_counts[o] += 1
            settled_s2_cpr.append((row["m_cpr"], o))
            settled_s2_full.append((row["m_full"], o))
            if o == "unknown":
                remaining_unknowns.append(
                    {"chunk": row["chunk"], "draw": row["draw"], "fen": row["fen"], "m_cpr": row["m_cpr"], "m_full": row["m_full"]}
                )
        if require_complete and remaining_unknowns:
            raise SettlementError(
                f"--require-complete failed: {len(remaining_unknowns)} Stage-2 unknowns remain unsettled"
            )
        settled_est_cpr = compute_exact(n_draws, pi_val, run["hist_cpr"], settled_s2_cpr, B_OMIT, SE_B_OMIT)
        settled_est_full = compute_exact(n_draws, pi_val, run["hist_full"], settled_s2_full, B_TOTAL, SE_B_TOTAL)
        settled_comps = compute_benchmark_comparisons(settled_est_cpr)
        settled_block = {
            "manifest_audit": {
                "manifest_path": manifest_audit["manifest_path"],
                "manifest_sha256": manifest_audit["manifest_sha256"],
                "manifest_entry_count": manifest_audit["manifest_entry_count"],
                "audit_entries": manifest_audit["audit_entries"],
            },
            "stage2_outcomes": settled_counts,
            "remaining_unknowns": remaining_unknowns,
            "estimate_m_cpr_plus_B_omit": settled_est_cpr,
            "estimate_tromp_convention_m_full_plus_B": settled_est_full,
            "comparisons": settled_comps,
        }
    elif require_complete and run["auto_counts"]["unknown"] > 0:
        raise SettlementError(
            f"--require-complete failed: {run['auto_counts']['unknown']} automatic Stage-2 unknowns and no --settled manifest"
        )

    return {
        "schema_version": "1.0",
        "run": {
            "name": cfg.get("name", ""),
            "outdir": str(outdir),
            "seed": cfg["seed"],
            "n_chunks": cfg["n_chunks"],
            "draws": n_draws,
            "survivors": run["survivors"],
            "stage1_illegal": run["survivors"] - run["candidates"],
            "candidates": run["candidates"],
            "pi": pi_val,
            "s2_seed": cfg["s2_seed"],
            "stage2_selected": len(run["sel_rows"]),
            "raw_s2_illegal_count": run["raw_s2_illegal_count"],
            "replay_failures": run["replay_failures"],
            "replayed_all_auto": run["replayed_all_auto"],
        },
        "automatic": {
            "stage2_outcomes": run["auto_counts"],
            "estimate_m_cpr_plus_B_omit": auto_est_cpr,
            "estimate_tromp_convention_m_full_plus_B": auto_est_full,
            "comparisons": auto_comps,
        },
        "settled": settled_block,
        "stage1_bias_bound": {
            "claims": ["C11", "C12"],
            "upper_bound_95": C11_C12_BIAS_BOUND,
            "note": "Joint 95% upper bound on C9/C10/C12(b) Stage-1 false rejections; point estimate 0.",
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Read-only post-run settlement reconciliation with exact-Fraction HT estimator."
    )
    ap.add_argument("--outdir", required=True, help="Unmodified run directory (read-only).")
    ap.add_argument("--settled", default=None, help="Path to settled_unknowns.json manifest.")
    ap.add_argument("--out-txt", default=None, help="Optional path to save formatted report text.")
    ap.add_argument("--out-json", default=None, help="Optional path to save full JSON summary.")
    ap.add_argument("--repo-root", default=None, help="Repo root for resolving relative certificate paths.")
    ap.add_argument("--replay-all", action="store_true", help="Replay all automatic Stage-2 legal proofs in python-chess.")
    ap.add_argument("--require-complete", action="store_true", help="Fail if any Stage-2 unknown remains unsettled.")
    ap.add_argument(
        "--require-verified-legal",
        action="store_true",
        help="Require verified=true, verifier, and verifier_report_path on newly settled legal entries too.",
    )
    args = ap.parse_args(argv)

    outdir = Path(args.outdir).resolve()
    for out_flag, out_val in (("--out-txt", args.out_txt), ("--out-json", args.out_json)):
        if out_val is not None:
            p = Path(out_val).resolve()
            if is_path_inside(p, outdir):
                print(f"ERROR: {out_flag} ({p}) must NOT write inside raw run directory {outdir}", file=sys.stderr)
                return 2

    try:
        summary = reconcile(
            outdir=outdir,
            settled_path=Path(args.settled) if args.settled else None,
            repo_root=Path(args.repo_root).resolve() if args.repo_root else None,
            replay_all=args.replay_all,
            require_complete=args.require_complete,
            require_verified_legal=args.require_verified_legal,
        )
    except SettlementError as exc:
        print(f"SETTLEMENT ERROR: {exc}", file=sys.stderr)
        return 1

    text = format_report(summary)
    sys.stdout.write(text)

    if args.out_txt:
        out_txt = Path(args.out_txt)
        out_txt.parent.mkdir(parents=True, exist_ok=True)
        out_txt.write_text(text, encoding="utf-8", newline="\n")
    if args.out_json:
        out_json = Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
