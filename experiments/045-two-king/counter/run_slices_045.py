#!/usr/bin/env python3
"""
Exact verification slice runner for Experiment 045 (SPEC_R3.md §5.1 & §5.2).
Always invoked under run_capped.ps1 -Slot A so all child twoking_counter.exe calls
inherit BelowNormal priority and AffinityMask=1.
Supports incremental flushing and --resume (skips labels already logged in --out).
"""
import argparse
import os
import subprocess
import sys
import time

EXE = r"D:\tools\builds\twoking045\twoking_counter.exe"

BATCHES = {
    "edges_castling": [
        # 9 fixed-king noEP castling subcases (e8, e1): b2=off AND b2=on, ma=on
        ("cast_KQ_kq_b2off", ["--pair", "e8", "e1", "--wc", "KQ", "--bc", "kq", "--b2", "off", "--ma", "on"]),
        ("cast_KQ_kq_b2on",  ["--pair", "e8", "e1", "--wc", "KQ", "--bc", "kq", "--b2", "on",  "--ma", "on"]),
        ("cast_K_kq_b2off",  ["--pair", "e8", "e1", "--wc", "K",  "--bc", "kq", "--b2", "off", "--ma", "on"]),
        ("cast_K_kq_b2on",   ["--pair", "e8", "e1", "--wc", "K",  "--bc", "kq", "--b2", "on",  "--ma", "on"]),
        ("cast_Q_kq_b2off",  ["--pair", "e8", "e1", "--wc", "Q",  "--bc", "kq", "--b2", "off", "--ma", "on"]),
        ("cast_Q_kq_b2on",   ["--pair", "e8", "e1", "--wc", "Q",  "--bc", "kq", "--b2", "on",  "--ma", "on"]),
        ("cast_KQ_k_b2off",  ["--pair", "e8", "e1", "--wc", "KQ", "--bc", "k",  "--b2", "off", "--ma", "on"]),
        ("cast_KQ_k_b2on",   ["--pair", "e8", "e1", "--wc", "KQ", "--bc", "k",  "--b2", "on",  "--ma", "on"]),
        ("cast_KQ_q_b2off",  ["--pair", "e8", "e1", "--wc", "KQ", "--bc", "q",  "--b2", "off", "--ma", "on"]),
        ("cast_KQ_q_b2on",   ["--pair", "e8", "e1", "--wc", "KQ", "--bc", "q",  "--b2", "on",  "--ma", "on"]),
        ("cast_K_k_b2off",   ["--pair", "e8", "e1", "--wc", "K",  "--bc", "k",  "--b2", "off", "--ma", "on"]),
        ("cast_K_k_b2on",    ["--pair", "e8", "e1", "--wc", "K",  "--bc", "k",  "--b2", "on",  "--ma", "on"]),
        ("cast_Q_q_b2off",   ["--pair", "e8", "e1", "--wc", "Q",  "--bc", "q",  "--b2", "off", "--ma", "on"]),
        ("cast_Q_q_b2on",    ["--pair", "e8", "e1", "--wc", "Q",  "--bc", "q",  "--b2", "on",  "--ma", "on"]),
        ("cast_K_q_b2off",   ["--pair", "e8", "e1", "--wc", "K",  "--bc", "q",  "--b2", "off", "--ma", "on"]),
        ("cast_K_q_b2on",    ["--pair", "e8", "e1", "--wc", "K",  "--bc", "q",  "--b2", "on",  "--ma", "on"]),
        ("cast_Q_k_b2off",   ["--pair", "e8", "e1", "--wc", "Q",  "--bc", "k",  "--b2", "off", "--ma", "on"]),
        ("cast_Q_k_b2on",    ["--pair", "e8", "e1", "--wc", "Q",  "--bc", "k",  "--b2", "on",  "--ma", "on"]),
        # 3 fixed-rook edges in (-, k, noEP)
        ("edge_bck_e8_h7_b2off", ["--pair", "e8", "h7", "--wc", "-", "--bc", "k", "--b2", "off", "--ma", "on"]),
        ("edge_bck_e8_h7_b2on",  ["--pair", "e8", "h7", "--wc", "-", "--bc", "k", "--b2", "on",  "--ma", "on"]),
        ("edge_bck_e8_g8_b2off", ["--pair", "e8", "g8", "--wc", "-", "--bc", "k", "--b2", "off", "--ma", "on"]),
        ("edge_bck_e8_g8_b2on",  ["--pair", "e8", "g8", "--wc", "-", "--bc", "k", "--b2", "on",  "--ma", "on"]),
        ("edge_bck_e8_g7_b2off", ["--pair", "e8", "g7", "--wc", "-", "--bc", "k", "--b2", "off", "--ma", "on"]),
        ("edge_bck_e8_g7_b2on",  ["--pair", "e8", "g7", "--wc", "-", "--bc", "k", "--b2", "on",  "--ma", "on"]),
        # 5 fixed-EP & Branch-R edges in (-, -, EP) bf=4 (ep=e6)
        ("edge_ep4L_a8_d4_b2off", ["--pair", "a8", "d4", "--ep", "4", "--branch", "L", "--b2", "off", "--ma", "on"]),
        ("edge_ep4L_a8_d4_b2on",  ["--pair", "a8", "d4", "--ep", "4", "--branch", "L", "--b2", "on",  "--ma", "on"]),
        ("edge_ep4L_a8_f4_b2off", ["--pair", "a8", "f4", "--ep", "4", "--branch", "L", "--b2", "off", "--ma", "on"]),
        ("edge_ep4L_a8_f4_b2on",  ["--pair", "a8", "f4", "--ep", "4", "--branch", "L", "--b2", "on",  "--ma", "on"]),
        ("edge_ep4L_a8_e4_b2off", ["--pair", "a8", "e4", "--ep", "4", "--branch", "L", "--b2", "off", "--ma", "on"]),
        ("edge_ep4L_a8_e4_b2on",  ["--pair", "a8", "e4", "--ep", "4", "--branch", "L", "--b2", "on",  "--ma", "on"]),
        ("edge_ep4R_d5_a1_b2off", ["--pair", "d5", "a1", "--ep", "4", "--branch", "R", "--b2", "off", "--ma", "on"]),
        ("edge_ep4R_d5_a1_b2on",  ["--pair", "d5", "a1", "--ep", "4", "--branch", "R", "--b2", "on",  "--ma", "on"]),
        ("edge_ep4R_a8_d5_b2off", ["--pair", "a8", "d5", "--ep", "4", "--branch", "R", "--b2", "off", "--ma", "on"]),
        ("edge_ep4R_a8_d5_b2on",  ["--pair", "a8", "d5", "--ep", "4", "--branch", "R", "--b2", "on",  "--ma", "on"]),
    ],
    "canonical_nonray": [
        ("c000_nr_a1_h8_b2off", ["--pair", "a1", "h8", "--b2", "off", "--ma", "on"]),
        ("c000_nr_a1_h8_b2on",  ["--pair", "a1", "h8", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_h1_a8_b2on",  ["--pair", "h1", "a8", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_a1_a3_b2off", ["--pair", "a1", "a3", "--b2", "off", "--ma", "on"]),
        ("c000_nr_a1_a3_b2on",  ["--pair", "a1", "a3", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_h1_h3_b2on",  ["--pair", "h1", "h3", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_a1_b3_b2off", ["--pair", "a1", "b3", "--b2", "off", "--ma", "on"]),
        ("c000_nr_a1_b3_b2on",  ["--pair", "a1", "b3", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_a7_h2_b2off", ["--pair", "a7", "h2", "--b2", "off", "--ma", "on"]),
        ("c000_nr_a7_h2_b2on",  ["--pair", "a7", "h2", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_d4_h8_b2off", ["--pair", "d4", "h8", "--b2", "off", "--ma", "on"]),
        ("c000_nr_d4_h8_b2on",  ["--pair", "d4", "h8", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_d4_d1_b2off", ["--pair", "d4", "d1", "--b2", "off", "--ma", "on"]),
        ("c000_nr_d4_d1_b2on",  ["--pair", "d4", "d1", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_e4_e1_b2on",  ["--pair", "e4", "e1", "--b2", "on",  "--ma", "on"]),
        ("c000_nr_d4_d6_b2off", ["--pair", "d4", "d6", "--b2", "off", "--ma", "on"]),
        ("c000_nr_e4_e6_b2off", ["--pair", "e4", "e6", "--b2", "off", "--ma", "on"]),
        ("c000_nr_d4_e6_b2off", ["--pair", "d4", "e6", "--b2", "off", "--ma", "on"]),
        ("c000_nr_e4_d6_b2off", ["--pair", "e4", "d6", "--b2", "off", "--ma", "on"]),
    ],
    "canonical_8ray": [
        ("c000_8r_a1_h8_b2off", ["--pair", "a1", "h8", "--ray", "on", "--b2", "off", "--ma", "on"]),
        ("c000_8r_a1_h8_b2on",  ["--pair", "a1", "h8", "--ray", "on", "--b2", "on",  "--ma", "on"]),
        ("c000_8r_h1_a8_b2on",  ["--pair", "h1", "a8", "--ray", "on", "--b2", "on",  "--ma", "on"]),
        ("c000_8r_a1_a3_b2off", ["--pair", "a1", "a3", "--ray", "on", "--b2", "off", "--ma", "on"]),
        ("c000_8r_a1_a3_b2on",  ["--pair", "a1", "a3", "--ray", "on", "--b2", "on",  "--ma", "on"]),
        ("c000_8r_h1_h3_b2on",  ["--pair", "h1", "h3", "--ray", "on", "--b2", "on",  "--ma", "on"]),
        ("c000_8r_a1_b3_b2off", ["--pair", "a1", "b3", "--ray", "on", "--b2", "off", "--ma", "on"]),
        ("c000_8r_a1_b3_b2on",  ["--pair", "a1", "b3", "--ray", "on", "--b2", "on",  "--ma", "on"]),
        ("c000_8r_a7_h2_b2off", ["--pair", "a7", "h2", "--ray", "on", "--b2", "off", "--ma", "on"]),
        ("c000_8r_a7_h2_b2on",  ["--pair", "a7", "h2", "--ray", "on", "--b2", "on",  "--ma", "on"]),
        ("c000_8r_d4_h8_b2off", ["--pair", "d4", "h8", "--ray", "on", "--b2", "off", "--ma", "on"]),
        ("c000_8r_d4_h8_b2on",  ["--pair", "d4", "h8", "--ray", "on", "--b2", "on",  "--ma", "on"]),
    ],
    "m2_b2off_gates": [
        ("m2_sub_bck_b2off",   ["--subcase", "-", "k", "0", "--b2", "off", "--ma", "on"]),
        ("m2_sk_a1_nr_b2off",  ["--sk", "a1", "--ray", "off", "--b2", "off", "--ma", "on"]),
        ("m2_sk_d4_nr_b2off",  ["--sk", "d4", "--ray", "off", "--b2", "off", "--ma", "on"]),
    ],
    "m2_families": [
        ("m2_sub_bck_b2off",   ["--subcase", "-", "k", "0", "--b2", "off", "--ma", "on"]),
        ("m2_sub_bck_b2on",    ["--subcase", "-", "k", "0", "--b2", "on",  "--ma", "on"]),
        ("m2_sk_a1_nr_b2off",  ["--sk", "a1", "--ray", "off", "--b2", "off", "--ma", "on"]),
        ("m2_sk_a1_nr_b2on",   ["--sk", "a1", "--ray", "off", "--b2", "on",  "--ma", "on"]),
        ("m2_sk_h1_nr_b2on",   ["--sk", "h1", "--ray", "off", "--b2", "on",  "--ma", "on"]),
        ("m2_sk_d4_nr_b2off",  ["--sk", "d4", "--ray", "off", "--b2", "off", "--ma", "on"]),
        ("m2_sk_d4_8r_b2off",  ["--sk", "d4", "--ray", "on",  "--b2", "off", "--ma", "on"]),
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", required=True, choices=sorted(BATCHES.keys()))
    ap.add_argument("--out", required=True)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    done_labels = set()
    if args.resume and os.path.exists(args.out):
        with open(args.out, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("[DONE] "):
                    done_labels.add(line.strip().split()[1])

    mode = "a" if (args.resume and os.path.exists(args.out)) else "w"
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    items = BATCHES[args.batch]
    t_batch0 = time.time()
    with open(args.out, mode, encoding="utf-8") as fout:
        fout.write(f"=== BATCH {args.batch} START (n={len(items)}, resume={args.resume}) ===\n")
        fout.flush()
        for idx, (label, cmd_args) in enumerate(items, 1):
            if label in done_labels:
                print(f"[{idx}/{len(items)}] SKIP {label} (already done)", flush=True)
                continue
            t0 = time.time()
            fout.write(f"[RUN] {label} :: {' '.join(cmd_args)}\n")
            fout.flush()
            res = subprocess.run([EXE] + cmd_args, capture_output=True, text=True)
            dt = time.time() - t0
            if res.stdout:
                fout.write(res.stdout)
                if not res.stdout.endswith("\n"):
                    fout.write("\n")
            if res.stderr:
                fout.write("STDERR: " + res.stderr + "\n")
            if res.returncode != 0:
                fout.write(f"[FAIL] {label} rc={res.returncode} wall={dt:.2f}s\n")
                fout.flush()
                print(f"[{idx}/{len(items)}] FAIL {label} rc={res.returncode} ({dt:.2f}s)", flush=True)
                sys.exit(res.returncode)
            fout.write(f"[DONE] {label} wall={dt:.2f}s\n")
            fout.flush()
            print(f"[{idx}/{len(items)}] DONE {label} ({dt:.2f}s)", flush=True)
        fout.write(f"=== BATCH {args.batch} COMPLETE total_wall={time.time() - t_batch0:.2f}s ===\n")
        fout.flush()


if __name__ == "__main__":
    main()
