#!/usr/bin/env python3
r"""
Independent Verifier V-K2 — Master reproducible runner.
Compiles independent_bfs3.cpp to D:\tools\tmp\vk2\independent_bfs3.exe and executes
all 5 independent verification stages, saving clean UTF-8 raw outputs under
experiments/007-spotchecks/L-session5-exact3/.
"""

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

OUT_DIR = Path(r"c:\Users\eljay\Music\Chess Positions\experiments\007-spotchecks\L-session5-exact3")
PY = r"D:\tools\venv\Scripts\python.exe"
GXX = r"D:\tools\winlibs\mingw64\bin\g++.exe"
BIN_DIR = Path(r"D:\tools\tmp\vk2")
EXE = BIN_DIR / "independent_bfs3.exe"


def run_log(cmd, log_name):
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    dt = time.perf_counter() - t0
    combined = res.stdout + (("\n--- STDERR ---\n" + res.stderr) if res.stderr else "")
    (OUT_DIR / log_name).write_text(combined, encoding="utf-8", newline="\n")
    print(f"[{log_name:28s}] exit={res.returncode}  time={dt:5.2f}s  bytes={len(combined)}")
    if res.returncode != 0:
        print(combined)
        sys.exit(res.returncode)


def main():
    t_all = time.perf_counter()
    BIN_DIR.mkdir(parents=True, exist_ok=True)

    # Compile independent_bfs3.cpp
    comp = subprocess.run(
        [GXX, "-O2", "-std=c++17", "-static", "-Wall", "-Wextra", str(OUT_DIR / "independent_bfs3.cpp"), "-o", str(EXE)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if comp.returncode != 0:
        print("Compile failed:\n", comp.stdout, comp.stderr)
        sys.exit(comp.returncode)
    print(f"[compile independent_bfs3.exe] exit=0  warnings={len(comp.stderr.strip())}")

    # 1. Replay all 274 proof games
    run_log([PY, "-I", str(OUT_DIR / "verify_proof_games.py")], "replay_output.txt")

    # Export clean ASCII verified_seeds.tsv from verified_seeds.json
    seeds = json.loads((OUT_DIR / "verified_seeds.json").read_text(encoding="utf-8"))
    (OUT_DIR / "verified_seeds.tsv").write_text(
        "\n".join(f"{r['kind']}\t{r['tag']}\t{r['fen']}" for r in seeds) + "\n",
        encoding="ascii",
        newline="\n",
    )

    # 2. Run independent C++ static + castling + no-castling BFS solver
    run_log([str(EXE), str(OUT_DIR / "verified_seeds.tsv"), str(OUT_DIR)], "bfs3_output.txt")

    # Gzip movegen_audit_20k.tsv and remove uncompressed copy
    tsv = OUT_DIR / "movegen_audit_20k.tsv"
    gz = OUT_DIR / "movegen_audit_20k.tsv.gz"
    with tsv.open("rb") as fi, gzip.open(gz, "wb", compresslevel=6) as fo:
        shutil.copyfileobj(fi, fo)
    tsv.unlink()
    sha_gz = hashlib.sha256(gz.read_bytes()).hexdigest()
    print(f"[gzip movegen_audit_20k.tsv.gz] bytes={gz.stat().st_size}  sha256={sha_gz}")

    # 3. Direct python-chess castling verification (194 reachable + 228 unreachable)
    run_log([PY, "-I", str(OUT_DIR / "verify_castling_python_chess.py")], "castling_verify_output.txt")

    # 4. Zero-filter python-chess verification of all 3,112 unreachable nc positions
    run_log([PY, "-I", str(OUT_DIR / "verify_unreachable_3112.py")], "unreachable_3112_output.txt")

    # 5. Adversarial move-gen, static legality, EP, and table audits
    run_log([PY, "-I", str(OUT_DIR / "audit_movegen_and_tables.py")], "audit_output.txt")

    print(f"\nALL 5 CLEAN END-TO-END VERIFICATION STAGES PASSED in {time.perf_counter() - t_all:.2f} s!")


if __name__ == "__main__":
    main()
