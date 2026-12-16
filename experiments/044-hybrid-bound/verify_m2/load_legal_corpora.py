r"""Clean-room legal-corpus loader for Milestone 2 independent verification (verify_m2).

Strictly read-only across all known-legal corpora (never touches big9e8).
Run ONLY via run_capped.ps1 with: D:\tools\venv\Scripts\python.exe -B -I
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Iterator

import chess

REPO_ROOT = Path(r"c:\Users\eljay\Music\Chess Positions")
PILOT1E7_S2 = Path(r"D:\tools\runs\pilot1e7\results\s2_results.txt")


def norm_fen4_from_tokens(tokens: list[str]) -> str:
    assert len(tokens) >= 4, f"Expected >=4 FEN tokens, got {tokens!r}"
    return " ".join(tokens[:4])


def iter_texel_legal_lines(path: Path, after_pipe: bool = False) -> Iterator[str]:
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            if after_pipe:
                if "|" not in line:
                    continue
                line = line.split("|", 1)[1].strip()
            toks = line.split()
            if len(toks) >= 8 and toks[6] == "legal:" and toks[7] == "proof:":
                yield norm_fen4_from_tokens(toks)


def iter_raw_fen_lines(path: Path) -> Iterator[str]:
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            yield norm_fen4_from_tokens(line.split())


def iter_003_and_witness_positions() -> Iterator[tuple[str, str]]:
    """Yields (tag, 4-field D1 FEN) for all plies of 003 edge proof games + C6/C9/C10 witnesses."""
    pg_path = REPO_ROOT / "experiments" / "003-hypotheses-verification" / "proof_games.json"
    data = json.loads(pg_path.read_text(encoding="utf-8"))
    for name, entry in data.items():
        board = chess.Board()
        yield (f"003:{name}:ply0", " ".join(board.fen(en_passant="legal").split()[:4]))
        for idx, uci in enumerate(entry["moves"], 1):
            mv = chess.Move.from_uci(uci)
            assert mv in board.legal_moves, f"Illegal move {uci} in {name} at ply {idx}"
            board.push(mv)
            yield (f"003:{name}:ply{idx}", " ".join(board.fen(en_passant="legal").split()[:4]))
        expected4 = " ".join(entry["fen"].split()[:4])
        got4 = " ".join(board.fen(en_passant="legal").split()[:4])
        assert got4 == expected4, f"003 {name} final mismatch: {got4} != {expected4}"

    # C6 10-ply legal EP witness (m_cpr = 0, m_head = 1)
    c6_san = ["d4", "e5", "Nf3", "Nc6", "Ng1", "e4", "Nf3", "Ne5", "dxe5", "d5"]
    b = chess.Board()
    for idx, san in enumerate(c6_san, 1):
        b.push_san(san)
        yield (f"witness:C6:ply{idx}", " ".join(b.fen(en_passant="legal").split()[:4]))
    assert " ".join(b.fen(en_passant="legal").split()[:4]) == (
        "r1bqkbnr/ppp2ppp/8/3pP3/4p3/5N2/PPP1PPPP/RNBQKB1R w KQkq d6"
    )


def load_all_legal_corpora() -> dict[str, list[str]]:
    """Returns dict mapping corpus name -> list of 4-field D1 FENs."""
    corpora: dict[str, list[str]] = {}
    corpora["tromp_1m_1_94903"] = list(
        iter_texel_legal_lines(REPO_ROOT / "external" / "ChessPositionRanking" / "Texel.out.94903")
    )
    corpora["tromp_1m_2_95544"] = list(
        iter_texel_legal_lines(REPO_ROOT / "external" / "ChessPositionRanking" / "Texel.out.95544")
    )
    corpora["pilot1e7_s2_2827"] = list(iter_texel_legal_lines(PILOT1E7_S2))
    corpora["pilot1e7_u23_022"] = list(
        iter_texel_legal_lines(
            REPO_ROOT / "experiments" / "022-pilot-unknowns" / "pass1_summary.txt",
            after_pipe=True,
        )
    )
    corpora["pilot10k_009_569"] = list(
        iter_texel_legal_lines(REPO_ROOT / "experiments" / "009-pilot-10k" / "texel_final_out.txt")
    )
    p10k_u4: list[str] = []
    for fn in ("round1_seed1_final.txt", "round2_seed5_final.txt"):
        p10k_u4.extend(
            iter_texel_legal_lines(REPO_ROOT / "experiments" / "010-loose-ends" / "unknowns" / fn)
        )
    corpora["pilot10k_010_u4"] = p10k_u4
    corpora["deltaU_004_89"] = list(
        iter_texel_legal_lines(
            REPO_ROOT / "experiments" / "004-tromp-ep-bug" / "delta_10k_texel_out.txt"
        )
    )
    corpora["pilot1k_002_50"] = list(
        iter_texel_legal_lines(REPO_ROOT / "experiments" / "002-pilot-pipeline" / "texel_79_out.txt")
    )
    corpora["sortedRnd100kLegalFENs"] = list(
        iter_raw_fen_lines(
            REPO_ROOT / "external" / "ChessPositionRanking" / "sortedRnd100kLegalFENs"
        )
    )
    corpora["edge_003_and_C6_plies"] = [fen for _, fen in iter_003_and_witness_positions()]
    return corpora


def main() -> int:
    t0 = time.perf_counter()
    corpora = load_all_legal_corpora()
    expected_counts = {
        "tromp_1m_1_94903": 56011,
        "tromp_1m_2_95544": 56743,
        "pilot1e7_s2_2827": 2827,
        "pilot1e7_u23_022": 23,
        "pilot10k_009_569": 569,
        "pilot10k_010_u4": 4,
        "deltaU_004_89": 89,
        "pilot1k_002_50": 50,
        "sortedRnd100kLegalFENs": 100000,
    }
    total_rows = 0
    distinct_all: set[str] = set()
    print("=== verify_m2 Prep: Known-Legal Corpora Loader Check (COMPUTED) ===")
    print(f"python={sys.version.split()[0]} dont_write_bytecode={sys.dont_write_bytecode} python_chess={chess.__version__}")
    assert sys.dont_write_bytecode, "Must run with -B / PYTHONDONTWRITEBYTECODE=1!"
    for name, fens in corpora.items():
        n = len(fens)
        total_rows += n
        distinct_all.update(fens)
        exp = expected_counts.get(name)
        status = "OK" if (exp is None or n == exp) else f"MISMATCH(exp={exp})"
        print(f"  {name:26s}: {n:7d} rows  [{status}]")
        if exp is not None:
            assert n == exp, f"{name}: got {n}, expected {exp}"

    # Quick EP D1 check on sortedRnd100kLegalFENs lines that carry a non-'-' 4th field
    ep_lines_100k = 0
    ep_non_strict_100k = 0
    for fen in corpora["sortedRnd100kLegalFENs"]:
        ep_field = fen.split()[3]
        if ep_field != "-":
            ep_lines_100k += 1
            b = chess.Board(fen + " 0 1")
            if not b.has_legal_en_passant():
                ep_non_strict_100k += 1

    dt = time.perf_counter() - t0
    print(f"Total rows loaded          : {total_rows}")
    print(f"Distinct 4-field D1 FENs   : {len(distinct_all)}")
    print(f"100kLegal non-'-' EP lines : {ep_lines_100k} (non-strictly-legal under D1: {ep_non_strict_100k})")
    print(f"Elapsed                    : {dt:.3f} s")
    print("STATUS: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
