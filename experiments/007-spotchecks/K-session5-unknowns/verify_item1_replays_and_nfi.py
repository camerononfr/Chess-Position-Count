"""Independent Verifier V-K1: Item 1 verification.
1. Replay all 23 newly settled proof games from standard start in python-chess,
   verify strict FIDE legality of every move, exact 4-field FEN match (en_passant='legal'),
   distinctness, 1-to-1 match with 23 of 24 lines in unknown24.txt leaving only #13.
   Also cross-check pass1_summary.txt against raw pass1_no_nfi/pos*_iter* logs.
2. Spot-check 3 of the 23 positions (#1, #14, #24) directly with texelutil -j 1 proofgame -f
   under TEXEL_PATCH_EP=1 with TEXEL_PATCH_NFI=1 vs TEXEL_PATCH_NFI unset, verifying
   the capture consumption in extKernel/path vs caps = 32 - men, and revmoves capture-only property.
"""
import glob
import os
import re
import subprocess
import sys
import chess

ROOT = r"c:\Users\eljay\Music\Chess Positions"
UNKNOWN24 = os.path.join(ROOT, "experiments", "017-pilot-1e7", "results", "unknown24.txt")
PASS1_SUMMARY = os.path.join(ROOT, "experiments", "022-pilot-unknowns", "pass1_summary.txt")
PASS1_DIR = os.path.join(ROOT, "experiments", "022-pilot-unknowns", "pass1_no_nfi")
TEXELUTIL = r"D:\tools\builds\texel-patched\texelutil.exe"
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"
OUT_DIR = os.path.join(ROOT, "experiments", "007-spotchecks", "K-session5-unknowns")
POS13_EXPECTED = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"


def fen4(s):
    return " ".join(s.strip().split()[:4])


def count_men(f4):
    placement = f4.split()[0]
    return sum(1 for ch in placement if ch.isalpha())


def count_path_captures(path_str):
    # Replay path moves from standard start to count captures accurately
    b = chess.Board()
    caps = 0
    moves = path_str.strip().split()
    for san in moves:
        mv = b.parse_san(san)
        if b.is_capture(mv):
            caps += 1
        b.push(mv)
    return len(moves), caps, len(b.piece_map())


def main():
    print(f"python-chess version: {chess.__version__}")

    # 1. Parse unknown24.txt
    unk_lines = []
    with open(UNKNOWN24, encoding="utf-8") as f:
        for i, ln in enumerate(f, 1):
            ln = ln.strip()
            if not ln:
                continue
            unk_lines.append((i, fen4(ln), ln))
    print(f"unknown24.txt line count: {len(unk_lines)}")
    unk_fens = [f4 for _, f4, _ in unk_lines]
    assert len(unk_lines) == 24, f"Expected 24 lines, got {len(unk_lines)}"
    assert len(set(unk_fens)) == 24, "Duplicate FENs in unknown24.txt!"

    # 2. Parse pass1_summary.txt and replay every proof
    replayed = {}
    summary_unsolved = []
    with open(PASS1_SUMMARY, encoding="utf-8") as f:
        for line_no, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            m = re.match(r"^\[\s*(\d+)\]\s+(\w+)\s+([0-9.]+s)\s+(.*?)\s*\|\s*(.*)$", raw)
            assert m, f"Could not parse summary line {line_no}: {raw[:80]}"
            idx = int(m.group(1))
            status = m.group(2)
            rhs = m.group(5)
            f4 = fen4(rhs)

            if status == "legal":
                assert " legal: " in rhs and " proof: " in rhs, f"Missing proof on idx {idx}"
                proof_str = rhs.split(" proof: ", 1)[1].strip()
                sans = proof_str.split()

                # Independent strict FIDE replay
                board = chess.Board()
                for ply, san in enumerate(sans, 1):
                    mv = board.parse_san(san)
                    if mv not in board.legal_moves:
                        raise AssertionError(f"Illegal move at idx={idx} ply={ply}: {san}")
                    board.push(mv)

                got_legal = " ".join(board.fen(en_passant="legal").split()[:4])
                got_xfen = " ".join(board.fen(en_passant="xfen").split()[:4])
                assert got_legal == f4, f"idx {idx}: replay FEN mismatch: {got_legal} != {f4}"
                assert got_xfen == f4, f"idx {idx}: xfen mismatch: {got_xfen} != {f4}"

                # Cross-check against raw texelutil final iter file
                iters = sorted(glob.glob(os.path.join(PASS1_DIR, f"pos{idx:02d}_iter*")))
                assert iters, f"No raw iter files for pos{idx:02d}"
                raw_final = open(iters[-1], encoding="utf-8").read().strip()
                assert raw_final == rhs, f"Summary line {idx} differs from raw {iters[-1]}!"

                # Check final move properties (in check, last move was capture)
                in_check = board.is_check()
                # Check last move in proof game
                b_prev = chess.Board()
                for san in sans[:-1]:
                    b_prev.push_san(san)
                last_mv = b_prev.parse_san(sans[-1])
                last_was_cap = b_prev.is_capture(last_mv)

                replayed[f4] = {
                    "idx": idx,
                    "plies": len(sans),
                    "in_check": in_check,
                    "last_was_cap": last_was_cap,
                    "raw_file": os.path.basename(iters[-1]),
                }
                print(
                    f"  [PASS] #{idx:2d}: {len(sans):3d} plies | in_check={in_check} | "
                    f"last_cap={last_was_cap} | raw={os.path.basename(iters[-1])} | {f4}"
                )
            else:
                summary_unsolved.append((idx, status, f4))
                print(f"  [UNSOLVED] #{idx:2d}: status={status} | {f4}")

    # 3. Verify distinctness and exact 23/24 correspondence
    assert len(replayed) == 23, f"Expected 23 distinct legal FENs, got {len(replayed)}"
    unk_set = set(unk_fens)
    rep_set = set(replayed.keys())
    assert rep_set.issubset(unk_set), "Some replayed FEN is not in unknown24.txt!"
    leftover = sorted(unk_set - rep_set)
    assert len(leftover) == 1, f"Expected 1 leftover FEN, got {len(leftover)}"
    assert leftover[0] == POS13_EXPECTED, f"Leftover FEN mismatch: {leftover[0]} != {POS13_EXPECTED}"
    # Also confirm line 13 specifically in unknown24.txt
    assert unk_lines[12][0] == 13 and unk_lines[12][1] == POS13_EXPECTED
    assert len(summary_unsolved) == 1 and summary_unsolved[0][0] == 13 and summary_unsolved[0][2] == POS13_EXPECTED
    print(f"\nALL 23 REPLAYS VERIFIED: 23 distinct legal FENs match 23/24 lines of unknown24.txt.")
    print(f"Unique remaining position is #13: {leftover[0]}")

    # 4. Spot-check 3 positions (#1, #14, #24) directly with texelutil -j 1 proofgame -f
    print("\n=== SPOT-CHECK: Stage 1 (proofgame -f) with NFI=1 vs NFI unset (EP=1) ===")
    spot_indices = [1, 14, 24]
    base_env = os.environ.copy()
    base_env["PATH"] = MINGW_BIN + os.pathsep + base_env.get("PATH", "")

    for idx in spot_indices:
        _, f4, orig_line = unk_lines[idx - 1]
        men = count_men(f4)
        caps_avail = 32 - men
        fen6 = f4 + " 0 1"
        print(f"\n--- Spot-check Position #{idx} (men={men}, total_caps={caps_avail}): {f4} ---")

        # Check revmoves via texelutil revmoves
        p_rev = subprocess.run(
            [TEXELUTIL, "revmoves", fen6],
            capture_output=True, text=True, env=base_env, timeout=30
        )
        rev_out = p_rev.stdout.strip()
        rev_lines = [l for l in rev_out.splitlines() if l.strip()]
        # Count quiet vs capture reverse moves if formatted
        with open(os.path.join(OUT_DIR, f"spot_pos{idx:02d}_revmoves.txt"), "w", encoding="utf-8") as rf:
            rf.write(p_rev.stdout)
            if p_rev.stderr:
                rf.write("\nSTDERR:\n" + p_rev.stderr)
        print(f"  revmoves exit={p_rev.returncode}, lines={len(rev_lines)} (saved to spot_pos{idx:02d}_revmoves.txt)")
        for rl in rev_lines[:10]:
            print(f"    {rl}")
        if len(rev_lines) > 10:
            print(f"    ... ({len(rev_lines) - 10} more lines)")

        for mode, nfi_val in [("NFI=1", "1"), ("NFI=unset", None)]:
            env = base_env.copy()
            env["TEXEL_PATCH_EP"] = "1"
            if nfi_val is not None:
                env["TEXEL_PATCH_NFI"] = nfi_val
            else:
                env.pop("TEXEL_PATCH_NFI", None)

            in_path = os.path.join(OUT_DIR, f"spot_pos{idx:02d}_{mode.replace('=','_')}_in.txt")
            with open(in_path, "w", encoding="utf-8") as inf:
                inf.write(fen6 + "\n")

            p = subprocess.run(
                [TEXELUTIL, "-j", "1", "proofgame", "-f"],
                input=fen6 + "\n",
                capture_output=True, text=True, env=env, timeout=120
            )
            log_path = os.path.join(OUT_DIR, f"spot_pos{idx:02d}_{mode.replace('=','_')}_s1.txt")
            with open(log_path, "w", encoding="utf-8") as lf:
                lf.write("STDOUT:\n" + p.stdout + "\nSTDERR:\n" + p.stderr)
            out_line = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
            # Extract path: ...
            path_m = re.search(r"path:\s*(.*?)(?:\s+fail:|\s*$)", out_line)
            ext_m = re.search(r"extKernel:\s*(.*?)(?:\s+path:|\s*$)", out_line)
            if path_m:
                n_plies, path_caps, rem_men = count_path_captures(path_m.group(1))
                rem_caps = caps_avail - path_caps
            else:
                n_plies, path_caps, rem_men, rem_caps = 0, -1, -1, -1
            # Count 'x' tokens in extKernel
            ext_caps = sum(1 for tok in ext_m.group(1).split() if "x" in tok) if ext_m else -1
            print(
                f"  [{mode:9s}] rc={p.returncode} | extKernel_caps={ext_caps} | "
                f"path_plies={n_plies}, path_caps={path_caps}, rem_caps={rem_caps} (men_after_path={rem_men} vs goal_men={men})"
            )
            print(f"    line: {out_line[:220]}{'...' if len(out_line)>220 else ''}")

    # Also run a direct Stage 2 (-f -o) A/B test on #14 (known fast ~1.3s without NFI)
    print("\n=== DIRECT STAGE 2 (-f -o) A/B TEST ON POS #14 ===")
    f4_14 = unk_lines[13][1]
    fen6_14 = f4_14 + " 0 1"
    for mode, nfi_val in [("NFI=1", "1"), ("NFI=unset", None)]:
        env = base_env.copy()
        env["TEXEL_PATCH_EP"] = "1"
        if nfi_val is not None:
            env["TEXEL_PATCH_NFI"] = nfi_val
        else:
            env.pop("TEXEL_PATCH_NFI", None)
        in_path = os.path.join(OUT_DIR, f"spot_pos14_s2_{mode.replace('=','_')}_in.txt")
        out_prefix = os.path.join(OUT_DIR, f"spot_pos14_s2_{mode.replace('=','_')}_iter")
        with open(in_path, "w", encoding="utf-8") as inf:
            inf.write(fen6_14 + "\n")
        p = subprocess.run(
            [TEXELUTIL, "-j", "1", "proofgame", "-f", "-o", out_prefix],
            input=fen6_14 + "\n",
            capture_output=True, text=True, env=env, timeout=120
        )
        with open(os.path.join(OUT_DIR, f"spot_pos14_s2_{mode.replace('=','_')}_err.txt"), "w", encoding="utf-8") as ef:
            ef.write("STDOUT:\n" + p.stdout + "\nSTDERR:\n" + p.stderr)
        iters = sorted(glob.glob(out_prefix + "*"))
        final_txt = open(iters[-1], encoding="utf-8").read().strip() if iters else "<none>"
        verdict = "legal" if " legal: " in final_txt else ("illegal" if " illegal: " in final_txt else "unknown")
        replay_ok = False
        if verdict == "legal":
            moves = final_txt.split(" proof: ", 1)[1].strip().split()
            b = chess.Board()
            for san in moves:
                b.push_san(san)
            replay_ok = (" ".join(b.fen(en_passant="legal").split()[:4]) == f4_14)
        print(f"  Pos #14 Stage 2 [{mode:9s}]: rc={p.returncode}, iters={len(iters)}, verdict={verdict}, replay_ok={replay_ok}")
        print(f"    final: {final_txt[:220]}{'...' if len(final_txt)>220 else ''}")


if __name__ == "__main__":
    main()
