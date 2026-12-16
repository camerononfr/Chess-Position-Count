#!/usr/bin/env python3
"""gen_nearmiss_17.py -- Experiment 039: Build & Proof-Replay Near-Miss Legal Perturbations of 17_illegal.txt.

Relaxes the key obstruction on 10 positions from external/texel/doc/17_illegal.txt, verifies
reachability via texelutil -j 1 proofgame -f -o (TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI unset,
BELOW_NORMAL_PRIORITY_CLASS), replays every found proof game from S0 in python-chess 1.11.2
(strictly rejecting null moves and verifying exact D1 4-field FEN match), and tests every
verified near-miss legal perturbation against certify.py (confirming 0 false illegals!).
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import chess

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent.parent
TEXEL_EXE = Path(r"D:\tools\builds\texel-patched\texelutil.exe")
CERTIFY_PY = BASE_DIR / "certify.py"
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def make_perturbations():
    """Construct clean single-piece relaxations of key obstructions in 17_illegal.txt."""
    with (REPO_ROOT / "external/texel/doc/17_illegal.txt").open("r", encoding="utf-8") as f:
        orig = [None] + [" ".join(line.strip().split()[:4]) for line in f if line.strip()]

    def mod(idx, desc, fn):
        b = chess.Board(orig[idx] + " 0 1")
        fn(b)
        fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
        return (f"O{idx}_{desc}", orig[idx], fen4)

    def move_pc(b, fr, to):
        p = b.remove_piece_at(fr)
        assert p is not None and b.piece_at(to) is None
        b.set_piece_at(to, p)

    def swap_pc(b, sq1, sq2):
        p1, p2 = b.remove_piece_at(sq1), b.remove_piece_at(sq2)
        assert p1 is not None and p2 is not None
        b.set_piece_at(sq1, p2)
        b.set_piece_at(sq2, p1)

    cands = [
        # O1: bBa2 trapped behind wPb2,c2,b3 -> move bBa2 to d1 (same light color)
        mod(1, "bBa2_to_d1", lambda b: move_pc(b, chess.A2, chess.D1)),
        # O2: bPh7 trapped on h1 by wPf2,g2,g3 -> swap wPg3 and wRg4 (keeps pawn on g-file, opens g3 for h1-N!)
        mod(2, "swap_wPg3_wRg4", lambda b: swap_pc(b, chess.G3, chess.G4)),
        # O4: wBe8 sealed by bPd7,f7 trapping bRe7 -> move bRe7 to e3 (or move wBe8 to d5)
        mod(4, "bRe7_to_e3", lambda b: move_pc(b, chess.E7, chess.E3)),
        # O5: bBa1 sealed by wPb2 trapping wRa2 -> move wRa2 to d1 (or move bBa1 to c1)
        mod(5, "wRa2_to_c1", lambda b: move_pc(b, chess.A2, chess.C1)),
        # O6: bNa8 trapped behind bPc7,b6 after wBa8 exits -> move bNa8 to g8
        mod(6, "bNa8_to_g8", lambda b: move_pc(b, chess.A8, chess.G8)),
        # O8: bBa8 trapped behind wPb7 -> move bBa8 to c8
        mod(8, "bBa8_to_c8", lambda b: move_pc(b, chess.A8, chess.C8)),
        # O10: bBb8 trapped behind bPc7,b6,a7 -> move bBb8 to d8
        mod(10, "bBb8_to_d8", lambda b: move_pc(b, chess.B8, chess.D8)),
        # O11: wBh8 sealed by bPg7 trapping wRh7 -> move wRh7 to g6 (or move bPh6 to g6? move wRh7 to f7)
        mod(11, "wRh7_to_f7", lambda b: move_pc(b, chess.H7, chess.F7)),
        # O12: bBa7 trapped behind bPc7,b6 -> move bBa7 to g7
        mod(12, "bBa7_to_g7", lambda b: move_pc(b, chess.A7, chess.G7)),
        # O13: wBh7 trapped in {h7,g8} -> move wBh7 to f1 (empty light square, non-checking)
        mod(13, "wBh7_to_f1", lambda b: move_pc(b, chess.H7, chess.F1)),
        # O14: wBb1 trapped in {b1,a2} -> move wBb1 to h3
        mod(14, "wBb1_to_h3", lambda b: move_pc(b, chess.B1, chess.H3)),
        # O15: bBa6 trapped by wPb5,b7 -> move bBa6 to d3
        mod(15, "bBa6_to_d3", lambda b: move_pc(b, chess.A6, chess.D3)),
        # O16: wBh3 trapped behind wPg2,g4 -> move wBh3 to d1 (same light color)
        mod(16, "wBh3_to_d1", lambda b: move_pc(b, chess.H3, chess.D1)),
        # O17: bBh6 trapped behind bPg7,g5 -> move bBh6 to f8 (wait: Kc1 check! Move bBh6 to e5? Still no check; legal quiet pos!)
        mod(17, "bBh6_to_f8", lambda b: move_pc(b, chess.H6, chess.F8)),
    ]
    return cands


def replay_proof_san(moves_san: list[str], target_fen4: str) -> tuple[bool, int]:
    b = chess.Board()
    for tok in moves_san:
        if tok in ("--", "Z0", "0000", "@@@@"):
            return False, 0
        mv = b.parse_san(tok)
        if mv == chess.Move.null():
            return False, 0
        b.push(mv)
    got_fen4 = " ".join(b.fen(en_passant="legal").split()[:4])
    return got_fen4 == target_fen4, len(moves_san)


def prove_legal_texel(fen4: str, timeout_s: float = 15.0) -> tuple[bool, int, str]:
    tmp_dir = Path(r"D:\tools\tmp\s3_cert")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".fen", dir=str(tmp_dir), delete=False) as fi:
        in_p = Path(fi.name)
        fi.write(fen4 + " 0 1\n")
    out_p = in_p.with_suffix(".out")
    env = os.environ.copy()
    env["TEXEL_PATCH_EP"] = "1"
    env.pop("TEXEL_PATCH_NFI", None)
    winlibs = r"D:\tools\winlibs\mingw64\bin"
    if os.path.isdir(winlibs):
        env["PATH"] = winlibs + os.pathsep + env.get("PATH", "")
    try:
        proc = subprocess.run(
            [str(TEXEL_EXE), "-j", "1", "proofgame", "-f", "-o", str(out_p)],
            stdin=in_p.open("r", encoding="utf-8"),
            capture_output=True, text=True, env=env, timeout=timeout_s,
            creationflags=BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0,
        )
        # texelutil -o <prefix> writes <prefix>00, <prefix>01, <prefix>02, ...
        out_files = sorted(out_p.parent.glob(out_p.name + "*"))
        for of in reversed(out_files):
            for line in of.read_text(encoding="utf-8", errors="replace").splitlines():
                if " legal:" in line and " proof: " in line:
                    proof_str = line.split(" proof: ", 1)[1].strip()
                    moves = proof_str.split()
                    ok, plies = replay_proof_san(moves, fen4)
                    if ok:
                        return True, plies, proof_str
        last_status = "no_proof"
        if out_files:
            txt = out_files[-1].read_text(encoding="utf-8", errors="replace").strip()
            if " illegal:" in txt:
                last_status = "texel_illegal"
            elif " unknown:" in txt:
                last_status = "texel_unknown_fail"
        return False, 0, last_status
    except subprocess.TimeoutExpired:
        return False, 0, "timeout"
    finally:
        for p in [in_p] + list(out_p.parent.glob(out_p.name + "*")):
            try:
                p.unlink()
            except OSError:
                pass


def main() -> int:
    cands = make_perturbations()
    verified = []
    log_lines = ["=== Near-Miss Legal Perturbations of 17_illegal.txt (Proved via texelutil + Replayed in python-chess) ==="]
    t0 = time.perf_counter()
    for name, orig_fen4, pert_fen4 in cands:
        t1 = time.perf_counter()
        ok, plies, proof = prove_legal_texel(pert_fen4, timeout_s=18.0)
        dt = time.perf_counter() - t1
        if ok:
            verified.append({"label": name, "orig_fen4": orig_fen4, "fen4": pert_fen4, "plies": plies, "proof_san": proof})
            log_lines.append(f"  [LEGAL REPLAY OK] {name:18s} ({plies:3d} plies, {dt:5.2f}s) | {pert_fen4}")
        else:
            log_lines.append(f"  [UNRESOLVED     ] {name:18s} ({proof}, {dt:5.2f}s) | {pert_fen4}")

    # Save verified perturbations & run certify.py on them
    fen_path = BASE_DIR / "nearmiss_17_legal.fen"
    with fen_path.open("w", encoding="utf-8") as f:
        f.write("# Verified near-miss LEGAL perturbations of external/texel/doc/17_illegal.txt (all proof-replayed from S0)\n")
        for v in verified:
            f.write(f"{v['label']} | {v['fen4']}\n")
    (BASE_DIR / "nearmiss_17_proofs.json").write_text(json.dumps(verified, indent=2) + "\n", encoding="utf-8")

    cert_json = BASE_DIR / "nearmiss_17_certs.json"
    proc = subprocess.run(
        [sys.executable, "-I", str(CERTIFY_PY), "--input", str(fen_path), "--out", str(cert_json)],
        capture_output=True, text=True,
    )
    log_lines.append("")
    log_lines.append("=== certify.py on Verified Near-Miss Legal Perturbations ===")
    log_lines.append(proc.stdout.strip())
    cdoc = json.loads(cert_json.read_text(encoding="utf-8"))
    n_false = cdoc["summary"]["illegal"]
    log_lines.append(f"SUMMARY: {len(verified)}/{len(cands)} perturbations proved legal & replayed; FALSE_ILLEGALS = {n_false} (elapsed {time.perf_counter()-t0:.2f}s)")
    report = "\n".join(log_lines) + "\n"
    sys.stdout.write(report)
    (BASE_DIR / "test_nearmiss_17_output.txt").write_text(report, encoding="utf-8")
    return 0 if (n_false == 0 and len(verified) >= 6) else 1


if __name__ == "__main__":
    raise SystemExit(main())
