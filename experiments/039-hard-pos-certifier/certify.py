#!/usr/bin/env python3
"""certify.py -- Experiment 039: Hard-Position Illegality Certificate Tool CLI.

Wraps the formally sound C++17 Proof-Kernel + Space-Time Routing engine
(`D:\\tools\\builds\\cert039\\cert_engine.exe`, launched at BELOW_NORMAL_PRIORITY_CLASS)
and outputs structured machine-checkable JSON certificates (`schema_version: "cert039-v1"`)
plus a concise human-readable summary.

Usage:
    python -I certify.py --input <fens.txt> --out <certs.json> [--summary <out.txt>]
                         [--max-nodes 20000000] [--max-kernels 200000] [--max-retro 4]
                         [--engine D:\\tools\\builds\\cert039\\cert_engine.exe]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
DEFAULT_ENGINE = r"D:\tools\builds\cert039\cert_engine.exe"
SCHEMA_VERSION = "cert039-v1"


def extract_fen_lines(path: Path):
    """Read non-empty, non-comment lines and extract 4-field FEN + optional label."""
    records = []
    with path.open("r", encoding="utf-8-sig") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            # Support optional "label | fen" or plain "fen [extra...]"
            label = None
            fen_part = s
            if "|" in s and not s.split("|", 1)[0].strip().count("/") == 7:
                left, right = s.split("|", 1)
                label = left.strip()
                fen_part = right.strip()
            toks = fen_part.split()
            if len(toks) < 4:
                raise ValueError(f"Invalid FEN line (expected >=4 fields): {s!r}")
            fen4 = " ".join(toks[:4])
            records.append({"input_fen": s, "fen4": fen4, "label": label})
    return records


def format_summary_line(rec: dict) -> str:
    idx = rec["index"]
    tag = rec.get("label") or f"#{idx}"
    verdict = rec["verdict"]
    ms = rec["elapsed_ms"]
    reason = rec["reason"]
    cert = rec.get("certificate")
    extra = ""
    if cert:
        ctype = cert.get("type", "")
        if ctype == "KERNEL_EXHAUSTION":
            st = cert.get("stats", {})
            extra = f" | kernels={st.get('total_kernels', 0)} classes={st.get('unique_classes', 0)} nodes={st.get('pk_nodes', 0)} breakdown={cert.get('obstruction_breakdown', {})}"
        elif ctype == "FORCED_SEALED_PROM_ROUTING":
            sp = cert["sealed_prom"]
            tp = cert["trapped_piece"]
            extra = f" | sealed {sp['color']}{sp['piece']}@{sp['square']} traps {tp['color']}{tp['piece']}@{tp['square']}"
        elif ctype == "RETRO_1PLY":
            ch_r = [c["reason"] for c in cert.get("children", [])]
            extra = f" | preds={cert.get('predecessor_count', 0)} child_reasons={ch_r}"
        elif ctype == "STATIC_D1":
            extra = f" | rule={cert.get('rule_id', '')}: {cert.get('detail', '')}"
    return f"[{tag:>6}] {verdict:7s} | {ms:8.2f} ms | {reason:28s} | {rec['fen4']}{extra}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Hard-position illegality certifier (DECISIONS.md D1).")
    ap.add_argument("--input", required=True, help="Input file of FENs (one per line; # comments ignored).")
    ap.add_argument("--out", required=True, help="Output JSON certificate path.")
    ap.add_argument("--summary", default=None, help="Optional human-readable summary text file path.")
    ap.add_argument("--engine", default=DEFAULT_ENGINE, help="Path to compiled cert_engine.exe.")
    ap.add_argument("--max-nodes", type=int, default=20000000, help="ProofKernel node cap per position.")
    ap.add_argument("--max-kernels", type=int, default=200000, help="ProofKernel leaf cap per position.")
    ap.add_argument("--max-retro", type=int, default=4, help="Max C9-safe 1-ply retro predecessors to branch on.")
    ap.add_argument("--max-rank-branches", type=int, default=64, help="Max rank-CSP case-split branches per kernel.")
    ap.add_argument("--quiet", action="store_true", help="Do not print per-position summary to stdout.")
    args = ap.parse_args()

    engine = Path(args.engine)
    if not engine.exists():
        print(f"ERROR: engine binary not found at {engine}", file=sys.stderr)
        return 2

    records = extract_fen_lines(Path(args.input))
    t0 = time.perf_counter()

    # Pass normalized 4-field FENs via a temporary file in D:\tools\tmp\s3_cert if available, else tempdir
    tmp_root = Path(r"D:\tools\tmp\s3_cert")
    tmp_dir = str(tmp_root) if tmp_root.exists() else None
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".fen", dir=tmp_dir, delete=False) as tf_in:
        in_tmp = Path(tf_in.name)
        for r in records:
            tf_in.write(r["fen4"] + "\n")
    out_tmp = in_tmp.with_suffix(".jsonl")

    try:
        cmd = [
            str(engine),
            "--input", str(in_tmp),
            "--out", str(out_tmp),
            "--max-nodes", str(args.max_nodes),
            "--max-kernels", str(args.max_kernels),
            "--max-retro", str(args.max_retro),
            "--max-rank-branches", str(args.max_rank_branches),
        ]
        env = os.environ.copy()
        winlibs = r"D:\tools\winlibs\mingw64\bin"
        if os.path.isdir(winlibs) and winlibs.lower() not in env.get("PATH", "").lower():
            env["PATH"] = winlibs + os.pathsep + env.get("PATH", "")

        cflags = BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, creationflags=cflags)
        if proc.returncode != 0:
            print(f"ERROR: cert_engine exited with code {proc.returncode}\n{proc.stderr}", file=sys.stderr)
            return proc.returncode

        raw_results = []
        with out_tmp.open("r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s:
                    raw_results.append(json.loads(s))
    finally:
        for p in (in_tmp, out_tmp):
            try:
                p.unlink()
            except OSError:
                pass

    if len(raw_results) != len(records):
        print(f"ERROR: engine returned {len(raw_results)} results for {len(records)} input FENs", file=sys.stderr)
        return 3

    results = []
    n_illegal = 0
    n_unknown = 0
    for rec_in, res in zip(records, raw_results):
        item = {
            "index": res["index"],
            "label": rec_in["label"],
            "input_fen": rec_in["input_fen"],
            "fen4": res["fen4"],
            "verdict": res["verdict"],
            "elapsed_ms": round(float(res["elapsed_ms"]), 3),
            "reason": res["reason"],
            "certificate": res["certificate"],
        }
        if item["verdict"] == "ILLEGAL":
            n_illegal += 1
        else:
            n_unknown += 1
        results.append(item)

    elapsed = round(time.perf_counter() - t0, 4)
    doc = {
        "schema_version": SCHEMA_VERSION,
        "tool": "experiments/039-hard-pos-certifier/certify.py",
        "definition": "DECISIONS.md D1 (4-field FEN, historical castling, strictly legal EP)",
        "config": {
            "max_nodes": args.max_nodes,
            "max_kernels": args.max_kernels,
            "max_retro_branch": args.max_retro,
            "max_rank_branches": args.max_rank_branches,
        },
        "summary": {
            "total": len(results),
            "illegal": n_illegal,
            "unknown": n_unknown,
            "elapsed_sec": elapsed,
        },
        "results": results,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")

    lines = [
        f"cert039-v1 summary: total={len(results)} illegal={n_illegal} unknown={n_unknown} elapsed={elapsed:.3f}s",
        "-" * 110,
    ]
    for item in results:
        lines.append(format_summary_line(item))
    summary_text = "\n".join(lines) + "\n"

    if args.summary:
        sp = Path(args.summary)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(summary_text, encoding="utf-8")

    if not args.quiet:
        sys.stdout.write(summary_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
