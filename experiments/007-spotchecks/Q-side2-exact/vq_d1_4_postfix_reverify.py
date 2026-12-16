#!/usr/bin/env python3
"""
V-Q Clean-Room Mission B — Post-Fix Final Arch A Re-Verification (Layers 5/6b/7 + 100% Arch A Set Identity).
Verifies @exact4's upgraded Arch A (Phi-only, 3,612 kk, ZERO Psi folding) deliverables in
experiments/035-exact-4man-count/ and D:\\tools\\tmp\\s2_solve4\\ against V-Q's clean-room Layer 3/5/6/7 oracle.
"""
import ctypes
import gzip
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vq_d1_4_layer2_full_replay import transform_fen4
from vq_d1_4_layer4_castling_ep import pure_static_valid
from vq_d1_4_layer4_5_6_7_audit import run_layer7_full, sha256_file
from vq_d1_4_layer5_py import is_c1, refute_depth_d, violates_castling_stm

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
EXP035 = REPO / "experiments" / "035-exact-4man-count"
TMP035 = Path(r"D:\tools\tmp\s2_solve4")
VQ_DIR = Path(__file__).resolve().parent
VQ_TMP = Path(r"D:\tools\tmp\vq_exact")
SYM_FAMS = {"KQvKQ", "KRvKR", "KBvKB", "KNvKN", "KPvKP"}


def main():
    t0 = time.perf_counter()
    print("=== V-Q Post-Fix Final Arch A Re-Verification (Layers 5 / 6b / 7 + 100% Set Identity) ===")

    # 1. Layer 7 full check (0 .exe in 035, 70/70 manifest SHA-256, 30/30 families, 10/10 castling, EP, Lippold 28/28, D1(<=4))
    run_layer7_full()
    vq_exes = list(VQ_DIR.rglob("*.exe"))
    assert len(vq_exes) == 0, f"Found .exe in V-Q dir: {vq_exes}"
    print("[PF-1] V-Q repo hygiene: 0 .exe files in experiments/007-spotchecks/Q-side2-exact/ -> PASS")

    # 2. Verify retro_taxonomy.txt sums to exact 8,379,682
    tax_sum = 0
    for ln in (EXP035 / "retro_taxonomy.txt").read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("===") or s.startswith("---") or s.startswith(("TOTAL_", "EXACT_", "STATIC_")):
            continue
        val = int(s.split()[-1].replace(",", ""))
        tax_sum += val
    assert tax_sum == 8_379_682, f"Taxonomy sum mismatch: {tax_sum}"
    print(f"[PF-2] retro_taxonomy.txt exact sum = {tax_sum:,} (== U_4 = 8,379,682; + D1(4) = 1,035,488,528) -> PASS")

    # 3. Verify 100% Arch A state-by-state set identity across ALL 4,155,160 Arch A (= 8,310,320 full) unreached NC states!
    t_set = time.perf_counter()
    u1_bare = VQ_TMP / "postfix_u1_archA_4137088.txt"
    s4_u1 = set()
    n_u1 = 0
    with gzip.open(TMP035 / "u_1_canon.fens.gz", "rt", encoding="utf-8") as fin, u1_bare.open("w", encoding="utf-8") as fout:
        for ln in fin:
            s = ln.strip()
            if not s:
                continue
            fam, f4 = s.split("\t")
            s4_u1.add(f4)
            fout.write(f4 + "\n")
            n_u1 += 1
    assert n_u1 == 4_137_088 and len(s4_u1) == 4_137_088, f"u_1 count/unique mismatch: {n_u1}, {len(s4_u1)}"

    s4_c1 = set()
    with gzip.open(TMP035 / "u_c1_canon.fens.gz", "rt", encoding="utf-8") as fin:
        for ln in fin:
            s = ln.strip()
            if not s:
                continue
            fam, f4 = s.split("\t")
            assert fam == "KBPvK"
            b = chess.Board(f4 + " 0 1")
            assert pure_static_valid(b) and is_c1(b)
            s4_c1.add(f4)
    assert len(s4_c1) == 13_306, f"u_c1 count mismatch: {len(s4_c1)}"

    s4_u2 = set()
    d2_cnt = 0
    d3_fens = []
    with gzip.open(TMP035 / "u_2plus_canon.fens.gz", "rt", encoding="utf-8") as fin:
        for ln in fin:
            s = ln.strip()
            if not s:
                continue
            d_str, fam, f4 = s.split("\t")
            d = int(d_str)
            if d == 2:
                d2_cnt += 1
            elif d == 3:
                d3_fens.append(f4)
            else:
                raise AssertionError(f"Unexpected depth {d}")
            s4_u2.add(f4)
    assert len(s4_u2) == 4_766 and d2_cnt == 4_764 and len(d3_fens) == 2
    for f4 in d3_fens:
        got_d = refute_depth_d(chess.Board(f4 + " 0 1"), max_depth=4)
        assert got_d == 3, f"Depth-3 check failed on {f4}: got {got_d}"
    assert s4_u1.isdisjoint(s4_c1) and s4_u1.isdisjoint(s4_u2) and s4_c1.isdisjoint(s4_u2)
    s4_all_nc_u = s4_u1 | s4_c1 | s4_u2
    assert len(s4_all_nc_u) == 4_155_160

    # Load V-Q Layer 3 Arch A unreached NC set (filtering stm=='w' on symmetric families for exact Phi-orbit 1-to-1)
    vq_archa_u = set()
    for p in sorted((VQ_TMP / "l3_unreach").glob("*_unreached.txt")):
        if p.name == "KPvKP_EP_unreached.txt":
            continue
        fam = p.name.replace("_unreached.txt", "")
        is_sym = fam in SYM_FAMS
        with p.open("r", encoding="utf-8") as fh:
            for ln in fh:
                s = ln.strip()
                if not s:
                    continue
                if is_sym and " b " in s:
                    continue
                vq_archa_u.add(s)
    assert len(vq_archa_u) == 4_155_160
    only_vq = vq_archa_u - s4_all_nc_u
    only_s4 = s4_all_nc_u - vq_archa_u
    assert len(only_vq) == 0 and len(only_s4) == 0, f"Set mismatch: |VQ\\035|={len(only_vq)}, |035\\VQ|={len(only_s4)}"
    print(f"[PF-3] 100% Arch A NC Unreached Set Identity ({time.perf_counter() - t_set:.2f} s):")
    print(f"       |VQ Arch A| == |035 Arch A| == 4,155,160 (= 8,310,320 full; 4,137,088 U_1 + 13,306 U_C1 + 4,766 U_2+)")
    print(f"       |VQ \\ 035| = 0, |035 \\ VQ| = 0; 13,306/13,306 U_C1 & 2/2 depth-3 U_3 re-verified -> EXACT PASS!")

    # 4. Verify u_ep_canon.fens.gz (1,420) == V-Q Layer 3 KPvKP_EP_unreached.txt (stm=='w') & psi_asymmetry_40.tsv (20 pairs)
    s4_ep = set(ln.strip().split("\t")[-1] for ln in gzip.open(TMP035 / "u_ep_canon.fens.gz", "rt", encoding="utf-8") if ln.strip())
    vq_ep_w = set(
        ln.strip() for ln in (VQ_TMP / "l3_unreach" / "KPvKP_EP_unreached.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip() and " w " in ln
    )
    assert len(s4_ep) == 1_420 and s4_ep == vq_ep_w
    psi_rows = [ln.strip().split("\t") for ln in (TMP035 / "psi_asymmetry_40.tsv").read_text(encoding="utf-8").splitlines()[1:] if ln.strip()]
    assert len(psi_rows) == 20
    for fam, uf4, rf4 in psi_rows:
        assert fam in {"KRPvK", "KRRvK", "KQRvK", "KRvKN"}
        assert uf4 in s4_u1
        assert rf4 == transform_fen4(uf4, True, False)
        assert rf4 not in s4_all_nc_u
    print("[PF-4] EP Arch A exact set identity (1,420/1,420 == 2,840/2) & psi_asymmetry_40.tsv (20/20 pairs == 40 full) -> PASS!")

    # 5. Clean-room C++ zero-filter 1-ply retro on 100% of ALL 4,137,088 Arch A U_1 states in updated 035 u_1_canon.fens.gz!
    r_cpp = subprocess.run(
        [str(VQ_TMP / "vq_d1_4_layer5_retro.exe"), "--threads", "2", "--audit-unreach", str(u1_bare)],
        capture_output=True, text=True, check=True,
    )
    print(f"[PF-5] C++ zero-filter 1-ply retro on 100% of updated Arch A U_1 (4,137,088/4,137,088):\n{r_cpp.stdout.strip()}")

    # 6. Layer 6b re-check on updated Arch A U_1 / U_EP / U_C (strictly {id, Phi} only — ZERO Psi folding!)
    t_6b = time.perf_counter()
    u1_c_full = set()
    with gzip.open(TMP035 / "castling_all.tsv.gz", "rt", encoding="utf-8") as fh:
        fh.readline()
        for ln in fh:
            st, _, _, f4 = ln.rstrip("\r\n").split("\t")
            if st == "U_1":
                u1_c_full.add(f4)
    checked = 0
    false_u1 = 0
    with (VQ_TMP / "layer6b_transitions_100k.tsv").open("r", encoding="utf-8") as fh:
        for ln in fh:
            y_fen, mv_uci, x_fen = ln.rstrip("\r\n").split("\t")
            yb = chess.Board(y_fen + " 0 1")
            if is_c1(yb) or violates_castling_stm(yb):
                continue
            checked += 1
            parts = x_fen.split()
            if parts[2] != "-":
                if x_fen in u1_c_full:
                    false_u1 += 1
            elif parts[3] != "-":
                if x_fen in s4_ep or transform_fen4(x_fen, False, True) in s4_ep:
                    false_u1 += 1
            else:
                if x_fen in s4_u1 or transform_fen4(x_fen, False, True) in s4_u1:
                    false_u1 += 1
    assert checked == 99_998 and false_u1 == 0
    print(f"[PF-6] Layer 6b (Arch A Phi-only, ZERO Psi folding) on 99,998 legal transitions: 0 false U_1 ({time.perf_counter() - t_6b:.2f} s) -> PASS!")

    print(f"\n=== ALL POST-FIX ARCH A CHECKS PASSED WITH 0 DISCREPANCIES ({time.perf_counter() - t0:.2f} s) ===")


if __name__ == "__main__":
    main()
