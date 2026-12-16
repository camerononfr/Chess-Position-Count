"""Shared helpers for the C37 review (experiment 041). Own code, written for this review.

- run_engine(): runs the frozen certifier binary (D:\\tools\\builds\\cert039\\cert_engine.exe) directly on a list of
  4-field FENs, in batches, at BELOW_NORMAL priority, one thread; returns the engine's JSONL records in input order.
- fen4(): D1 4-field FEN of a python-chess board (e.p. square only if a strictly legal e.p. capture exists).
- replay_uci(): replays a UCI move list from the standard start, asserting every move is legal (no null moves).
"""
import json
import os
import subprocess
import tempfile
import time

import chess

ENGINE = r"D:\tools\builds\cert039\cert_engine.exe"
ENGINE_SHA256 = "7bf3c18ffd239107492c67193c7667c49a14cabcba6a39ed8863018db000f9d1"
TEXEL = r"D:\tools\builds\texel-patched\texelutil.exe"
BELOW_NORMAL = 0x00004000
PRIORITY = int(os.environ.get("R041_PRIORITY", "0x00000020"), 16)  # NORMAL by default (owner allowed <= 2 threads)
SCRATCH = r"D:\tools\tmp\r041"
DEFAULTS = dict(max_nodes=20000000, max_kernels=200000, max_retro=4, max_rank=64)


def fen4(board: chess.Board) -> str:
    return " ".join(board.fen(en_passant="legal").split()[:4])


def replay_uci(ucis, start_fen=None) -> chess.Board:
    b = chess.Board(start_fen) if start_fen else chess.Board()
    for u in ucis:
        if u in ("0000", "--", "@@@@"):
            raise ValueError("null move in proof")
        m = chess.Move.from_uci(u)
        if m not in b.legal_moves:
            raise ValueError(f"illegal move {u} in {b.fen()}")
        b.push(m)
    return b


def replay_san(sans) -> tuple:
    b = chess.Board()
    ucis = []
    for s in sans:
        if s in ("--", "Z0", "0000", "@@@@"):
            raise ValueError("null move in proof")
        m = b.parse_san(s)
        if m not in b.legal_moves:
            raise ValueError(f"illegal move {s}")
        ucis.append(m.uci())
        b.push(m)
    return b, ucis


def run_engine(fens, batch=100, max_nodes=None, max_kernels=None, max_retro=None, max_rank=None, tag="eng",
               log=None):
    cfg = dict(DEFAULTS)
    if max_nodes is not None:
        cfg["max_nodes"] = max_nodes
    if max_kernels is not None:
        cfg["max_kernels"] = max_kernels
    if max_retro is not None:
        cfg["max_retro"] = max_retro
    if max_rank is not None:
        cfg["max_rank"] = max_rank
    os.makedirs(SCRATCH, exist_ok=True)
    out = []
    for i in range(0, len(fens), batch):
        chunk = fens[i:i + batch]
        with tempfile.TemporaryDirectory(dir=SCRATCH, prefix=tag + "_") as td:
            fin = os.path.join(td, "in.fen")
            fout = os.path.join(td, "out.jsonl")
            with open(fin, "w", encoding="utf-8", newline="\n") as f:
                for x in chunk:
                    f.write(x + "\n")
            cmd = [ENGINE, "--input", fin, "--out", fout,
                   "--max-nodes", str(cfg["max_nodes"]), "--max-kernels", str(cfg["max_kernels"]),
                   "--max-retro", str(cfg["max_retro"]), "--max-rank-branches", str(cfg["max_rank"])]
            env = os.environ.copy()
            env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
            p = subprocess.run(cmd, capture_output=True, text=True, env=env, creationflags=PRIORITY)
            if p.returncode != 0:
                raise RuntimeError(f"engine rc={p.returncode}: {p.stderr[:500]}")
            recs = [json.loads(s) for s in open(fout, encoding="utf-8") if s.strip()]
            if len(recs) != len(chunk):
                raise RuntimeError(f"engine returned {len(recs)} for {len(chunk)}")
            for x, r in zip(chunk, recs):
                if r["fen4"] != x:
                    raise RuntimeError(f"engine fen mismatch {r['fen4']} vs {x}")
            out.extend(recs)
        if log:
            log(f"  engine {tag}: {min(i + batch, len(fens))}/{len(fens)}")
    return out


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")
