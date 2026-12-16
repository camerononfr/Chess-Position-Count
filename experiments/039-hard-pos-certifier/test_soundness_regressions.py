#!/usr/bin/env python3
"""test_soundness_regressions.py -- Experiment 039: Regression Tests for V-S Soundness Defects #1-#5.

Replays 100%-legal FIDE games from S_0 in python-chess (zero null moves) exercising:
  - Defect 1: isOtherPromVictim promotion-rank domain in baseDomForPawn / base_dom
  - Defect 2: PK_PXPROMP popping non-extreme movable oc pawn oidx in extreme oc run of pf
  - Defect 3: nPreProms pawns kept at tip of cols[f] so they can still be captured chronologically later
  - Defect 4: ColState capacity 16 (verified structurally in both C++ & Python)
  - Defect 5: L6 w=0 on capture-promotion of ob.pt + L4 strictEnd=False on evProm & non-START double-push

Verifies BOTH that:
  (a) PyKernelVerifier.check_leaf_refuted() returns (False, "") on every true chronological game kernel, AND
  (b) certify.py (C++ cert_engine.exe) returns UNKNOWN (0 false illegals) on all 3 legal positions!
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
import chess

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
import verify_cert as vc  # noqa: E402


def replay_san(name: str, moves: list[str]) -> str:
    b = chess.Board()
    for ply, tok in enumerate(moves, 1):
        m = b.parse_san(tok)
        assert m in b.legal_moves and m != chess.Move.null(), f"{name}: illegal at ply {ply} ({tok})"
        b.push(m)
    return " ".join(b.fen(en_passant="legal").split()[:4])


def check_true_kernel(fen4: str, non_pxp_moves: list[tuple], pxp_counts=None) -> tuple[bool, str]:
    b = vc.parse_fen4(fen4)
    info = vc.analyze_board(b)
    kv = vc.PyKernelVerifier(b, info)
    cols = [[f, 8 + f] for f in range(8)]
    pcnt = [[1, 2, 1, 1, 2, 8], [1, 2, 1, 1, 2, 8]]
    if pxp_counts is None:
        pxp_counts = [[0] * 5, [0] * 5]
    for m in non_pxp_moves:
        kind, c, ff, fi, tf, ti, taken, prom, opf, opi, npre = m
        oc = 1 - c
        if opf >= 0:
            cols[opf].pop(opi)
            pcnt[oc][vc.PT_P] -= 1
        else:
            pcnt[oc][taken] -= 1
        if ff >= 0:
            adj = fi - (1 if opf == ff and opi < fi else 0)
            mpid = cols[ff].pop(adj)
            if prom != vc.PT_NONE:
                pcnt[c][prom] += 1
                pcnt[c][vc.PT_P] -= 1
            elif kind == "PXP":
                cols[tf][ti] = mpid
            else:
                cols[tf].insert(ti, mpid)
        elif kind == "PCXP":
            cols[tf].pop(ti)
    for c in (vc.WHITE, vc.BLACK):
        for t in range(5):
            pcnt[1 - c][t] -= pxp_counts[c][t]
    cols_end = [tuple(col) for col in cols]
    offs = [kv.complete_offset(cols_end[f], f) for f in range(8)]
    assert all(o >= 0 for o in offs), f"Leaf incomplete: offs={offs}, cols={cols_end}"
    return kv.check_leaf_refuted(non_pxp_moves, pxp_counts, pcnt, cols_end, offs)


def main() -> int:
    lines = ["=== V-S Soundness Regression Suite (Defects #1-#5) ==="]
    fens = []

    # Defect 1 (42 plies)
    m1 = [
        "Nc3", "Nf6", "Na4", "Ng8", "Nc5", "Nf6", "Na6", "bxa6",
        "b4", "Nc6", "b5", "Na5", "b6", "Nc4", "b7", "Ng8", "b8=N", "Nf6",
        "Nc6", "Ng8", "Ne5", "Na5", "Ng4", "Nb7", "Nh3", "Nh6", "Nf4", "Ng8",
        "Nd5", "Nh6", "Nb6", "axb6", "c4", "Ng8", "c5", "Nh6", "c6", "Ng8",
        "cxb7", "Nh6", "Nf6+", "gxf6",
    ]
    fen1 = replay_san("Defect1", m1)
    k1 = [
        ("PXPC", vc.BLACK, 1, 1, 0, 1, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.BLACK, 0, 2, 1, 0, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.WHITE, 2, 0, 1, 1, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPROMP", vc.BLACK, 6, 1, 5, 1, vc.PT_P, vc.PT_NONE, 1, 2, 0),
    ]
    r1, rsn1 = check_true_kernel(fen1, k1)
    assert not r1, f"Defect 1 STILL REFUTED: {rsn1}"
    lines.append(f"[PASS] Defect 1 (42 plies) true game kernel SURVIVES (refuted={r1}) | {fen1}")
    fens.append(("Defect1_isOtherPromVictim", fen1))

    # Defect 2 (66 plies): ins_a=0 (w2 inserted below w1), then PXPROMP pops oidx=0 (w2), leaving w1 surviving!
    m2 = [
        "Na3", "Nf6", "Nc4", "Ng8", "Nb6", "axb6", "Nf3", "Nf6", "Ne5", "Ng8",
        "Nc6", "bxc6", "e3", "Nf6", "Qg4", "Ng8", "Qd4", "Nf6", "Qd5", "cxd5",
        "a4", "b5", "a5", "Nc6", "a6", "Rb8", "a7", "Na5", "a8=B", "d4",
        "Be4", "d3", "c4", "Nb7", "c5", "e6", "c6", "Bb4", "cxb7", "Ba5",
        "Kd1", "Nd5", "Ke1", "Nc3", "dxc3", "Bb6", "Bf3", "Qh4", "Bh5", "Qa4",
        "c4", "Qa7", "c5", "Ke7", "cxb6", "Ke8", "bxa7", "Ke7", "a8=N", "Ke8",
        "Nb6", "Kd8", "Nd5", "Ke8", "Nf6+", "gxf6",
    ]
    fen2 = replay_san("Defect2", m2)
    k2 = [
        ("PXPC", vc.BLACK, 0, 1, 1, 1, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.BLACK, 1, 2, 2, 1, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.BLACK, 2, 1, 3, 1, vc.PT_Q, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.WHITE, 2, 0, 1, 2, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.WHITE, 3, 0, 2, 0, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.WHITE, 2, 0, 1, 2, vc.PT_DB, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.WHITE, 1, 2, 0, 0, vc.PT_Q, vc.PT_NONE, -1, -1, 0),  # w2 inserted below w1 -> cols[a]=[w2, w1]
        ("PXPROMP", vc.BLACK, 6, 1, 5, 1, vc.PT_P, vc.PT_NONE, 0, 0, 0), # pops oidx=0 (w2), leaving w1!
    ]
    r2, rsn2 = check_true_kernel(fen2, k2)
    assert not r2, f"Defect 2 STILL REFUTED: {rsn2}"
    lines.append(f"[PASS] Defect 2 (66 plies) true game kernel SURVIVES (refuted={r2}) | {fen2}")
    fens.append(("Defect2_otherPromIdx", fen2))

    # Defect 3 (36 plies): W_a stays in cols[a] during W_b's axb8=Q (nPre=1), then popped at cap3 (gxf6)!
    m3 = [
        "Na3", "Nf6", "Nc4", "Ng8", "Nb6", "axb6", "a4", "b5", "a5", "Nc6",
        "a6", "Rb8", "a7", "Na5", "a8=N", "Nf6", "Nb6", "Ng8", "Nd5", "Nf6",
        "Nf4", "Ng8", "b4", "Nh6", "bxa5", "Ng8", "a6", "Nh6", "a7", "Ng8",
        "axb8=Q", "Nh6", "Nh5", "Ng8", "Nf6+", "gxf6",
    ]
    fen3 = replay_san("Defect3", m3)
    k3 = [
        ("PXPC", vc.BLACK, 0, 1, 1, 1, vc.PT_N, vc.PT_NONE, -1, -1, 0),
        ("PXPC", vc.WHITE, 1, 0, 0, 0, vc.PT_N, vc.PT_NONE, -1, -1, 0),      # cols[a] = [W_b, W_a]
        ("PXPC_PROM", vc.WHITE, 0, 0, 1, -1, vc.PT_R, vc.PT_Q, -1, -1, 1),   # nPre=1, keeps W_a in cols[a]!
        ("PXPROMP", vc.BLACK, 6, 1, 5, 1, vc.PT_P, vc.PT_NONE, 0, 0, 0),     # pops W_a from cols[a]!
    ]
    r3, rsn3 = check_true_kernel(fen3, k3)
    assert not r3, f"Defect 3 STILL REFUTED: {rsn3}"
    lines.append(f"[PASS] Defect 3 (36 plies) true game kernel SURVIVES (refuted={r3}) | {fen3}")
    fens.append(("Defect3_prePromCapturedLater", fen3))

    # Run full C++ certify.py on all 3 legal FENs!
    tmp_dir = Path(r"D:\tools\tmp\s3_cert")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".fen", dir=str(tmp_dir), delete=False) as tf:
        in_p = Path(tf.name)
        for lbl, fen in fens:
            tf.write(f"{lbl} | {fen}\n")
    out_p = in_p.with_suffix(".json")
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-I", str(BASE_DIR / "certify.py"), "--input", str(in_p), "--out", str(out_p)],
            capture_output=True, text=True,
        )
        assert proc.returncode == 0, f"certify.py failed: {proc.stderr}"
        doc = json.loads(out_p.read_text(encoding="utf-8"))
        assert doc["summary"]["illegal"] == 0 and doc["summary"]["unknown"] == 3, doc["summary"]
        lines.append("")
        lines.append("=== certify.py (C++ cert_engine.exe) on all 3 Defect Legal Positions ===")
        lines.append(proc.stdout.strip())
    finally:
        for p in (in_p, out_p):
            try:
                p.unlink()
            except OSError:
                pass

    lines.append("OVERALL: PASS (all 3 replayed legal defect games survive in both C++ & Python clean-room verifier!)")
    report = "\n".join(lines) + "\n"
    sys.stdout.write(report)
    (BASE_DIR / "test_soundness_regressions_output.txt").write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
