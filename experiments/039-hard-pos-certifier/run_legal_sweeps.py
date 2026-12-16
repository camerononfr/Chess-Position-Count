#!/usr/bin/env python3
"""run_legal_sweeps.py -- Experiment 039: Known-Legal Zero-False-Positive Sweep Driver.

Runs cert_engine.exe (--sweep-legal, BELOW_NORMAL_PRIORITY_CLASS) across:
  1. Small mandatory controls (Pos13 controls e2/f1/d1, C9/C10 witnesses, 003 C1-C5 proof games)
  2. Pilot 1e7 known legals (2,827 from pilot1e7 s2_results + 23 settled in 022 = 2,850)
  3. 10k-pilot known legals (569 from 009 + 4 from 010 = 573)
  4. Delta-U known legals (89 from 004)
  5. Optional full Tromp proven-legal corpus (Texel.out.94903 [56,011] + Texel.out.95544 [56,743] = 112,754)
     plus an explicit high-stress subset report (high-pawn / tight-capture / trapped-piece positions).

Zero contact with D:\\tools\\runs\\big9e8!
"""

import argparse
import concurrent.futures
import glob
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent.parent
ENGINE_EXE = Path(r"D:\tools\builds\cert039\cert_engine.exe")
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def extract_fens_with_token(path: Path, token: str = " legal:", split_after: str | None = None) -> list[str]:
    out = []
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if token and token not in line:
                continue
            s = line
            if split_after:
                if split_after not in s:
                    continue
                s = s.split(split_after, 1)[1].strip()
            toks = s.strip().split()
            if len(toks) >= 4:
                out.append(" ".join(toks[:4]))
    return out


def run_engine_sweep(fens: list[str], max_nodes: int, max_kernels: int, max_retro: int, max_rank_branches: int = 64) -> tuple[dict, list[str]]:
    tmp_dir = Path(r"D:\tools\tmp\s3_cert")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".fen", dir=str(tmp_dir), delete=False) as tf:
        in_p = Path(tf.name)
        for fen4 in fens:
            tf.write(fen4 + "\n")
    try:
        cmd = [
            str(ENGINE_EXE),
            "--input", str(in_p),
            "--sweep-legal",
            "--max-nodes", str(max_nodes),
            "--max-kernels", str(max_kernels),
            "--max-retro", str(max_retro),
            "--max-rank-branches", str(max_rank_branches),
        ]
        env = os.environ.copy()
        winlibs = r"D:\tools\winlibs\mingw64\bin"
        if os.path.isdir(winlibs):
            env["PATH"] = winlibs + os.pathsep + env.get("PATH", "")
        proc = subprocess.run(
            cmd, env=env, capture_output=True, text=True,
            creationflags=BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"cert_engine failed rc={proc.returncode}: {proc.stderr}")
        false_lines = []
        stats = {}
        for ln in proc.stdout.splitlines():
            if ln.startswith("FALSE_ILLEGAL"):
                false_lines.append(ln)
            elif ln.startswith("SWEEP_SUMMARY"):
                for tok in ln.split()[1:]:
                    k, v = tok.split("=", 1)
                    stats[k] = float(v) if ("." in v or "e" in v.lower()) else int(v)
        return stats, false_lines
    finally:
        try:
            in_p.unlink()
        except OSError:
            pass


def is_tight_or_trapped(fen4: str) -> bool:
    """Identify high-pawn / tight-capture / sealed-or-trapped-bishop legal stress positions."""
    board = fen4.split()[0]
    pieces = sum(1 for c in board if c.isalpha())
    pawns = sum(1 for c in board if c in ("P", "p"))
    ranks = board.split("/")
    def exp(r):
        s = ""
        for ch in r:
            s += "." * int(ch) if ch.isdigit() else ch
        return s
    r8, r7, r2, r1 = exp(ranks[0]), exp(ranks[1]), exp(ranks[6]), exp(ranks[7])
    unmoved = r2.count("P") + r7.count("p")
    if pieces >= 29 or pawns >= 10 or unmoved >= 5:
        return True
    for f in range(8):
        if r8[f] == "B" and (f == 0 or r7[f - 1] == "p") and (f == 7 or r7[f + 1] == "p"):
            return True
        if r1[f] == "b" and (f == 0 or r2[f - 1] == "P") and (f == 7 or r2[f + 1] == "P"):
            return True
    if (r1[2] == "B" and r2[1] == "P" and r2[3] == "P") or (r1[5] == "B" and r2[4] == "P" and r2[6] == "P"):
        return True
    if (r8[2] == "b" and r7[1] == "p" and r7[3] == "p") or (r8[5] == "b" and r7[4] == "p" and r7[6] == "p"):
        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["core", "tromp", "tromp-2t"], required=True)
    ap.add_argument("--max-nodes", type=int, default=20000000)
    ap.add_argument("--stress-max-nodes", type=int, default=20000000)
    ap.add_argument("--max-kernels", type=int, default=200000)
    ap.add_argument("--max-retro", type=int, default=4)
    ap.add_argument("--max-rank-branches", type=int, default=64)
    ap.add_argument("--tromp-part", choices=["all", "94903", "95544"], default="all")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t_all = time.perf_counter()
    lines = []
    total_tested = 0
    total_false = 0

    def run_suite(label: str, fens: list[str], mn: int = args.max_nodes):
        nonlocal total_tested, total_false
        stats, fl = run_engine_sweep(fens, mn, args.max_kernels, args.max_retro)
        n = int(stats.get("total", 0))
        ill = int(stats.get("illegal", 0))
        bud = int(stats.get("budget_exceeded", 0))
        el = float(stats.get("elapsed_sec", 0.0))
        msp = float(stats.get("ms_per_pos", 0.0))
        total_tested += n
        total_false += ill
        lines.append(f"  {label:42s} | n={n:6d} | FALSE_ILLEGAL={ill} | unknown={n-ill:6d} (budget={bud:5d}) | {el:7.2f}s ({msp:6.3f} ms/pos)")
        for x in fl[:20]:
            lines.append("    " + x)

    if args.mode == "core":
        lines.append(f"=== Core Known-Legal Zero-False-Positive Suite (max_nodes={args.max_nodes}, max_kernels={args.max_kernels}, max_retro={args.max_retro}) ===")
        # 1. Pos13 controls + C9/C10 + 003 C1-C5 proof games
        ctrl_fens = [
            "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K3b1Pq/8 w - -",
            "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K5Pq/5b2 w - -",
            "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQ1/K5Pq/3b4 w - -",
            "r3k2r/ppp1pPpp/4N1P1/2KpP3/8/8/PPPP3P/R1BQ1BNR b kq -",
            "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -",
        ]
        pg003 = json.loads((REPO_ROOT / "experiments/003-hypotheses-verification/proof_games.json").read_text(encoding="utf-8"))
        for k, v in pg003.items():
            ctrl_fens.append(" ".join(v["fen"].split()[:4]))
        run_suite("Controls (#13x3 + C9/C10 + 003 C1-C5)", ctrl_fens)

        # 2. Pilot 1e7 legals (2,827 + 23 = 2,850)
        p1e7_s2 = extract_fens_with_token(Path(r"D:\tools\runs\pilot1e7\results\s2_results.txt"), " legal:")
        p1e7_23 = extract_fens_with_token(REPO_ROOT / "experiments/022-pilot-unknowns/pass1_summary.txt", " legal:", "|")
        p1e7_all = p1e7_s2 + p1e7_23
        assert len(p1e7_s2) == 2827 and len(p1e7_23) == 23 and len(p1e7_all) == 2850, (len(p1e7_s2), len(p1e7_23))
        run_suite("Pilot 1e7 Known Legals (2827 + 23)", p1e7_all)

        # 3. Pilot 10k legals (569 + 4 = 573)
        p10k_569 = extract_fens_with_token(REPO_ROOT / "experiments/009-pilot-10k/texel_final_out.txt", " legal:")
        p10k_extra = []
        seen_e = set(p10k_569)
        for fp in sorted(glob.glob(str(REPO_ROOT / "experiments/010-loose-ends/unknowns/*final*.txt"))):
            for fen4 in extract_fens_with_token(Path(fp), " legal:"):
                if fen4 not in seen_e:
                    seen_e.add(fen4)
                    p10k_extra.append(fen4)
        p10k_all = p10k_569 + p10k_extra
        assert len(p10k_569) == 569 and len(p10k_all) == 573, (len(p10k_569), len(p10k_all))
        run_suite("Pilot 10k Known Legals (569 + 4)", p10k_all)

        # 4. Delta-U legals (89)
        du_89 = extract_fens_with_token(REPO_ROOT / "experiments/004-tromp-ep-bug/delta_10k_texel_out.txt", " legal:")
        assert len(du_89) == 89, len(du_89)
        run_suite("Delta-U 004 Known Legals (89)", du_89)

    elif args.mode == "tromp-2t":
        lines.append(f"=== Tromp Proven-Legal Corpus 2-Thread Parallel Sweep (full: max_nodes={args.max_nodes}, max_rank_branches={args.max_rank_branches}; stress+10k: max_nodes={args.stress_max_nodes}, max_rank_branches=64; max_retro={args.max_retro}) ===")
        f1 = extract_fens_with_token(REPO_ROOT / "external/ChessPositionRanking/Texel.out.94903", " legal:")
        f2 = extract_fens_with_token(REPO_ROOT / "external/ChessPositionRanking/Texel.out.95544", " legal:")
        assert len(f1) == 56011 and len(f2) == 56743, (len(f1), len(f2))
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            fut1 = ex.submit(run_engine_sweep, f1, args.max_nodes, args.max_kernels, args.max_retro, args.max_rank_branches)
            fut2 = ex.submit(run_engine_sweep, f2, args.max_nodes, args.max_kernels, args.max_retro, args.max_rank_branches)
            s1, fl1 = fut1.result()
            s2, fl2 = fut2.result()
        for label, stats, fl in [
            ("Tromp 1M #1 (Texel.out.94903, full)", s1, fl1),
            ("Tromp 1M #2 (Texel.out.95544, full)", s2, fl2),
        ]:
            n = int(stats.get("total", 0))
            ill = int(stats.get("illegal", 0))
            bud = int(stats.get("budget_exceeded", 0))
            el = float(stats.get("elapsed_sec", 0.0))
            msp = float(stats.get("ms_per_pos", 0.0))
            total_tested += n
            total_false += ill
            lines.append(f"  {label:42s} | n={n:6d} | FALSE_ILLEGAL={ill} | unknown={n-ill:6d} (budget={bud:5d}) | {el:7.2f}s ({msp:6.3f} ms/pos)")
            for x in fl[:20]:
                lines.append("    " + x)

        all_tromp = f1 + f2
        tight = [x for x in all_tromp if is_tight_or_trapped(x)]
        lines.append(f"  Full Tromp corpus tight/trapped stress subset size: {len(tight)} / {len(all_tromp)}")
        if args.max_nodes < args.stress_max_nodes or args.max_rank_branches < 64:
            rng = random.Random(20261207)
            sample10k = rng.sample(all_tromp, 10000)
            lines.append(f"  --- Full-Default Follow-Up (max_nodes={args.stress_max_nodes}, max_rank_branches=64, max_retro={args.max_retro}, 2T parallel) ---")
            mid = len(tight) // 2
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                ft1 = ex.submit(run_engine_sweep, tight[:mid], args.stress_max_nodes, args.max_kernels, args.max_retro, 64)
                ft2 = ex.submit(run_engine_sweep, tight[mid:], args.stress_max_nodes, args.max_kernels, args.max_retro, 64)
                st1, flt1 = ft1.result()
                st2, flt2 = ft2.result()
            n_t = int(st1["total"]) + int(st2["total"])
            ill_t = int(st1["illegal"]) + int(st2["illegal"])
            bud_t = int(st1["budget_exceeded"]) + int(st2["budget_exceeded"])
            el_t = max(float(st1["elapsed_sec"]), float(st2["elapsed_sec"]))
            total_false += ill_t
            lines.append(f"  {'Tromp ALL Tight/Trapped (full default)':42s} | n={n_t:6d} | FALSE_ILLEGAL={ill_t} | unknown={n_t-ill_t:6d} (budget={bud_t:5d}) | {el_t:7.2f}s (wall 2T)")
            for x in (flt1 + flt2)[:20]:
                lines.append("    " + x)

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                fs1 = ex.submit(run_engine_sweep, sample10k[:5000], args.stress_max_nodes, args.max_kernels, args.max_retro, 64)
                fs2 = ex.submit(run_engine_sweep, sample10k[5000:], args.stress_max_nodes, args.max_kernels, args.max_retro, 64)
                ss1, fls1 = fs1.result()
                ss2, fls2 = fs2.result()
            n_s = int(ss1["total"]) + int(ss2["total"])
            ill_s = int(ss1["illegal"]) + int(ss2["illegal"])
            bud_s = int(ss1["budget_exceeded"]) + int(ss2["budget_exceeded"])
            el_s = max(float(ss1["elapsed_sec"]), float(ss2["elapsed_sec"]))
            total_false += ill_s
            lines.append(f"  {'Tromp Random 10k (seed=20261207, full)':42s} | n={n_s:6d} | FALSE_ILLEGAL={ill_s} | unknown={n_s-ill_s:6d} (budget={bud_s:5d}) | {el_s:7.2f}s (wall 2T)")
            for x in (fls1 + fls2)[:20]:
                lines.append("    " + x)

    else:
        lines.append(f"=== Tromp Proven-Legal Corpus Zero-False-Positive Sweep (part={args.tromp_part}, max_nodes={args.max_nodes}, max_retro={args.max_retro}) ===")
        if args.tromp_part in ("all", "94903"):
            f1 = extract_fens_with_token(REPO_ROOT / "external/ChessPositionRanking/Texel.out.94903", " legal:")
            assert len(f1) == 56011, len(f1)
            run_suite("Tromp 1M #1 (Texel.out.94903)", f1)
            tight1 = [x for x in f1 if is_tight_or_trapped(x)]
            lines.append(f"    (includes {len(tight1)} tight-capture/high-pawn/trapped-bishop stress positions)")
        if args.tromp_part in ("all", "95544"):
            f2 = extract_fens_with_token(REPO_ROOT / "external/ChessPositionRanking/Texel.out.95544", " legal:")
            assert len(f2) == 56743, len(f2)
            run_suite("Tromp 1M #2 (Texel.out.95544)", f2)
            tight2 = [x for x in f2 if is_tight_or_trapped(x)]
            lines.append(f"    (includes {len(tight2)} tight-capture/high-pawn/trapped-bishop stress positions)")

    lines.append("-" * 110)
    lines.append(f"TOTAL_TESTED={total_tested}  TOTAL_FALSE_ILLEGAL={total_false}  WALL_SEC={time.perf_counter()-t_all:.2f}")
    report = "\n".join(lines) + "\n"
    sys.stdout.write(report)
    Path(args.out).write_text(report, encoding="utf-8")
    return 0 if total_false == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
