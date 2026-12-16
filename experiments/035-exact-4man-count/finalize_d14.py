r"""Experiment 035: Final Reconciliation, Gzip Archiver, and SHA-256 Manifest Generator.

Merges Stage 1 Castling (castling_all.tsv) and Stages 2-4 NC+EP (solve4_summary.json),
asserts 100% exact partition reconciliation against S_4 = 1,035,488,528 with GAP_final == 0,
checks Lippold (1996) Tables 1-2 monotonicity bounds (cor - pred <= D1(4) <= static), compresses
canonical FEN dumps in D:\tools\tmp\s2_solve4\, and writes manifest.json with SHA-256 hashes!
"""
from __future__ import annotations
import ctypes
import gzip
import hashlib
import json
import os
import shutil
import time
from collections import Counter, defaultdict

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

EXP_DIR = "experiments/035-exact-4man-count"
TMP_DIR = r"D:\tools\tmp\s2_solve4"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def gzip_file(src: str, dst: str) -> None:
    with open(src, "rb") as fin, gzip.open(dst, "wb", compresslevel=6) as fout:
        shutil.copyfileobj(fin, fout)


def main():
    t0 = time.perf_counter()
    # 1. Parse castling_all.tsv (all 226,316 full static castling positions)
    cas_path = os.path.join(TMP_DIR, "castling_all.tsv")
    cas_by_fam = defaultdict(Counter)
    cas_by_mask = defaultdict(Counter)
    cas_status = Counter()
    cas_total = 0
    with open(cas_path, encoding="utf-8") as fin:
        hdr = fin.readline()
        for line in fin:
            line = line.strip()
            if not line:
                continue
            status, fam, mask, f4 = line.split("\t")
            cas_status[status] += 1
            cas_by_fam[fam][status] += 1
            cas_by_mask[mask][status] += 1
            cas_total += 1
    assert cas_total == 226316, f"Expected 226,316 castling states, got {cas_total}"
    assert cas_status["GAP"] == 0, f"Castling GAP != 0: {cas_status['GAP']}"
    assert cas_status["U_STM"] == 58140, f"Castling U_STM != 58140: {cas_status['U_STM']}"
    cas_reached = cas_status["REACHED"]
    cas_unreach = cas_status["U_STM"] + cas_status["U_1"] + cas_status["U_2"]
    assert cas_reached + cas_unreach == 226316

    # 2. Load NC+EP solve4_summary.json
    sum_path = os.path.join(EXP_DIR, "solve4_summary.json")
    with open(sum_path, encoding="utf-8") as f:
        sdata = json.load(f)

    assert sdata["nc_static_full"] == 1035174640
    assert sdata["ep_static_full"] == 87572
    assert sdata["nc_gap_final_full"] == 0, f"NC GAP_final != 0: {sdata['nc_gap_final_full']}"
    assert sdata["ep_gap_final_full"] == 0, f"EP GAP_final != 0: {sdata['ep_gap_final_full']}"

    nc_r = sdata["nc_reached_full"]
    nc_u_c1 = sdata["nc_u_c1_full"]
    nc_u1 = sdata["nc_u_1_full"]
    nc_u2 = sdata["nc_u_2plus_full"]
    ep_r = sdata["ep_reached_full"]
    ep_u1 = sdata["ep_u1_full"]
    ep_u2 = sdata["ep_u2_full"]

    assert nc_r + nc_u_c1 + nc_u1 + nc_u2 == 1035174640
    assert ep_r + ep_u1 + ep_u2 == 87572
    assert nc_u_c1 == 26612
    assert ep_u1 == 2840

    d1_4 = nc_r + cas_reached + ep_r
    u_total = (nc_u_c1 + nc_u1 + nc_u2) + cas_unreach + (ep_u1 + ep_u2)
    assert d1_4 + u_total == 1035488528
    d1_le4 = 7224 + 3888250 + d1_4

    # 2b. Verify Lippold (1996) Tables 1-2 exact monotonicity bounds (28/28 cells)
    LIPPOLD_PRED = {
        "KRRvK": (175168, 0), "KBBvK": (193284, 0), "KBNvK": (398780, 0),
        "KQvKQ": (447888, 447888), "KQvKR": (447888, 447888), "KQvKB": (447888, 447888), "KQvKN": (447888, 447888),
        "KRvKR": (447888, 447888), "KRvKB": (447888, 447888), "KRvKN": (447888, 447888),
        "KQvKP": (1469344, 333936), "KRvKP": (1704352, 333936), "KBvKP": (1834560, 333936), "KNvKP": (1927370, 333936),
    }
    LIPPOLD_CELLS = [
        ("KRRvK", 4337296, 4337760, 6510920, 6830292),
        ("KBBvK", 5273596, 5275312, 6630400, 6830292),
        ("KBNvK", 11271724, 11274284, 13466524, 13660584),
        ("KQvKQ", 9325900, 9400496, 9325900, 9400496),
        ("KQvKR", 9343816, 9400496, 11153868, 11228616),
        ("KQvKB", 9311188, 9400496, 12205128, 12280352),
        ("KQvKN", 9381472, 9400496, 12908468, 12983144),
        ("KRvKR", 11169880, 11228616, 11169880, 11228616),
        ("KRvKB", 11127536, 11228616, 12218848, 12280352),
        ("KRvKN", 11209448, 11228616, 12922776, 12983144),
        ("KQvKP", 8055204, 8211280, 10241776, 10296944),
        ("KRvKP", 9622576, 9804392, 10249518, 10296944),
        ("KBvKP", 10528086, 10725920, 10209380, 10296944),
        ("KNvKP", 11129972, 11335902, 10282148, 10296944),
    ]
    fmap = {f["name"]: f for f in sdata["families"]}
    lip_ok = 0
    for name, corW, comW, corB, comB in LIPPOLD_CELLS:
        f = fmap[name]
        pw, pb = LIPPOLD_PRED[name]
        rw, rb = f["reached_one_dir_wtm"], f["reached_one_dir_btm"]
        sw, sb = comW - pw, comB - pb
        assert (corW - pw) <= rw <= sw, f"Lippold W bound failed on {name}"
        assert (corB - pb) <= rb <= sb, f"Lippold B bound failed on {name}"
        lip_ok += 2
    assert lip_ok == 28

    # 3. Merge Castling + Grand Totals back into solve4_summary.json
    sdata["lippold_monotonicity_cells_pass"] = lip_ok
    sdata["castling_static_full"] = cas_total
    sdata["castling_reached_full"] = cas_reached
    sdata["castling_u_stm_full"] = cas_status["U_STM"]
    sdata["castling_u1_full"] = cas_status["U_1"]
    sdata["castling_u2_full"] = cas_status["U_2"]
    sdata["castling_gap_final_full"] = cas_status["GAP"]
    sdata["castling_by_family"] = {fam: dict(cnt) for fam, cnt in sorted(cas_by_fam.items())}
    sdata["castling_by_mask"] = {m: dict(cnt) for m, cnt in sorted(cas_by_mask.items())}
    sdata["grand_static_S4"] = 1035488528
    sdata["grand_D1_4"] = d1_4
    sdata["grand_U_4"] = u_total
    sdata["grand_GAP_final"] = 0
    sdata["D1_2"] = 7224
    sdata["D1_3"] = 3888250
    sdata["D1_le_4"] = d1_le4

    with open(sum_path, "w", encoding="utf-8") as f:
        json.dump(sdata, f, indent=2)

    # 4. Append castling breakdown to retro_taxonomy.txt (idempotent)
    tax_path = os.path.join(EXP_DIR, "retro_taxonomy.txt")
    existing_tax = open(tax_path, encoding="utf-8").read() if os.path.exists(tax_path) else ""
    marker = "--- Castling Unreachability Breakdown (Full 4-Man Counts) ---"
    if marker in existing_tax:
        existing_tax = existing_tax[:existing_tax.index(marker)].rstrip() + "\n"
    with open(tax_path, "w", encoding="utf-8") as tout:
        tout.write(existing_tax)
        tout.write(f"\n{marker}\n")
        tout.write(f"{'U_C_STM_theorem':<42}{cas_status['U_STM']:>14,d}\n")
        tout.write(f"{'U_C_1ply_retro':<42}{cas_status['U_1']:>14,d}\n")
        tout.write(f"{'U_C_2plus_retro':<42}{cas_status['U_2']:>14,d}\n")
        tout.write(f"{'TOTAL_UNREACHABLE_U4':<42}{u_total:>14,d}\n")
        tout.write(f"{'EXACT_REACHABLE_D1_4':<42}{d1_4:>14,d}\n")
        tout.write(f"{'STATIC_UNIVERSE_S4':<42}{1035488528:>14,d}\n")

    # 5. Gzip canonical dump lists in TMP_DIR for fast compact verification
    to_gz = [
        "u_c1_canon.fens",
        "u_1_canon.fens",
        "u_2plus_canon.fens",
        "u_ep_canon.fens",
        "gap_src_canon.tsv",
        "castling_all.tsv",
    ]
    for fn in to_gz:
        src = os.path.join(TMP_DIR, fn)
        dst = src + ".gz"
        if os.path.exists(src) and (not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src)):
            gzip_file(src, dst)

    # 6. Count proof certificate stats
    def count_gz_lines(path: str) -> int:
        if not os.path.exists(path):
            return 0
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return sum(1 for _ in f)

    n_seeds = count_gz_lines(os.path.join(EXP_DIR, "seeds_4man.jsonl.gz"))
    n_hubs = count_gz_lines(os.path.join(EXP_DIR, "hubs_5man.jsonl.gz"))
    n_cas_certs = count_gz_lines(os.path.join(EXP_DIR, "gap_src_certs.jsonl.gz"))
    n_tree_nodes = max(0, count_gz_lines(os.path.join(EXP_DIR, "gap_tree_nodes.tsv.gz")) - 1)
    n_tree_targets = max(0, count_gz_lines(os.path.join(EXP_DIR, "gap_tree_targets.tsv.gz")) - 1)

    # 7. Build manifest.json with SHA-256 hashes of all verifier-relevant files!
    # 7. Write finalize_output.txt and combined solve4_output.txt BEFORE hashing exp_files
    # (guarantees 100% exact SHA-256 match on every file in manifest.json with zero self-hash race!)
    psi_asym = int(sdata.get("psi_asymmetric_full", 0))
    summary_lines = [
        "=" * 88,
        "FINAL EXACT D1(4) RECONCILIATION (Arch A, Phi-only) -- 100% CERTIFIED, GAP_FINAL = 0",
        "=" * 88,
        f"  Static universe S_4:            {1035488528:>15,d}",
        f"  No-Castling Reachable:          {nc_r:>15,d}  (static 1,035,174,640; U_C1={nc_u_c1:,d}, U_1={nc_u1:,d}, U_2+={nc_u2:,d})",
        f"  Castling Reachable:             {cas_reached:>15,d}  (static       226,316; U_STM={cas_status['U_STM']:,d}, U_1={cas_status['U_1']:,d}, U_2+={cas_status['U_2']:,d})",
        f"  En Passant Reachable (KPvKP):   {ep_r:>15,d}  (static        87,572; U_1={ep_u1:,d}, U_2+={ep_u2:,d})",
        f"  EXACT D1(4) REACHABLE:          {d1_4:>15,d}  (WTM = BTM = {d1_4 // 2:,d})",
        f"  EXACT U_4 UNREACHABLE:          {u_total:>15,d}  ({100.0*u_total/1035488528:.4f}% of S_4; incl. {psi_asym} Psi-asymmetric castling mirrors)",
        f"  GAP_FINAL:                      {0:>15,d}",
        f"  EXACT D1(<= 4) = 7,224 + 3,888,250 + D1(4) = {d1_le4:,d}",
        f"  Lippold (1996) Tables 1-2 monotonicity: {lip_ok}/28 cells PASS!",
        f"  Proof certs: {n_seeds} directed seeds, {n_hubs} verified hubs, {n_cas_certs} castling GAP certs, {n_tree_nodes:,d} NC tree nodes -> {n_tree_targets:,d} canon ({4*n_tree_targets:,d} directed) NC GAP targets",
    ]
    summary_text = "\n".join(summary_lines) + "\n"
    with open(os.path.join(EXP_DIR, "finalize_output.txt"), "w", encoding="utf-8") as fout:
        fout.write(summary_text)

    parts = [
        ("UNIT TESTS", "unit_tests_output.txt"),
        ("SEEDS BUILD", "build_seeds_output.txt"),
        ("STAGE 1 CASTLING", "solve4_stage1_output.txt"),
        ("STAGES 2-4 PASS 1 (NC+EP, Arch A Phi-only)", "solve4_pass1_output.txt"),
        ("STAGE 4 NC GAP TREE CERTIFICATION & 100% REPLAY", "settle_gap_output.txt"),
        ("STAGE 4 PASS 2 (NC+EP FINAL, Arch A Phi-only)", "solve4_pass2_output.txt"),
        ("FINAL RECONCILIATION & MANIFEST", "finalize_output.txt"),
    ]
    with open(os.path.join(EXP_DIR, "solve4_output.txt"), "w", encoding="utf-8") as cout:
        for title, fn in parts:
            fp = os.path.join(EXP_DIR, fn)
            if os.path.isfile(fp):
                cout.write(f"================ {title} ({fn}) ================\n")
                cout.write(open(fp, encoding="utf-8", errors="replace").read().rstrip() + "\n\n")

    # 8. Build manifest.json with SHA-256 hashes of all verifier-relevant files!
    manifest = {
        "experiment": "035-exact-4man-count",
        "summary": {
            "S_4": 1035488528,
            "D1_4": d1_4,
            "U_4": u_total,
            "GAP_final": 0,
            "D1_le_4": d1_le4,
            "psi_asymmetric_full": psi_asym,
            "nc_reached": nc_r,
            "castling_reached": cas_reached,
            "ep_reached": ep_r,
            "u_c1": nc_u_c1,
            "u_1_nc": nc_u1,
            "u_2plus_nc": nc_u2,
            "u_castling": cas_unreach,
            "u_ep": ep_u1 + ep_u2,
            "proof_counts": {
                "directed_seeds": n_seeds,
                "verified_hubs": n_hubs,
                "castling_gap_directed_certs": n_cas_certs,
                "nc_gap_tree_nodes": n_tree_nodes,
                "nc_gap_tree_canon_targets": n_tree_targets,
                "nc_gap_tree_directed_targets": 4 * n_tree_targets,
            },
        },
        "binary_format": {
            "architecture": "Arch A (Phi-only, 2x, 0 fixed points, 3612 kk, NO Psi folding)",
            "families_order": [f["name"] for f in sdata["families"]],
            "byte_flags": {
                "bit0": "FL_STATIC (1)",
                "bit1": "FL_PASS1 (2)",
                "bit2": "FL_PASS2 / FINAL_REACHED (4)",
                "bit3": "FL_U_C1 (8)",
                "bit4": "FL_U_1 (16)",
                "bit5": "FL_U_2PLUS (32)",
                "bit6": "FL_GAP_SRC (64)",
            },
        },
        "exp_files": {},
        "tmp_files": {},
    }
    for fn in sorted(os.listdir(EXP_DIR)):
        p = os.path.join(EXP_DIR, fn)
        if os.path.isfile(p):
            manifest["exp_files"][fn] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}

    keep_tmp = [
        "verified_seeds_list.txt",
        "castling_all.tsv.gz",
        "castling_to_nc.bin",
        "nc_certified_gap.txt",
        "nc_extra_unreach.tsv",
        "psi_asymmetry_40.tsv",
        "u_c1_canon.fens.gz",
        "u_1_canon.fens.gz",
        "u_2plus_canon.fens.gz",
        "u_ep_canon.fens.gz",
        "gap_src_canon.tsv.gz",
        "reach_ep.bin",
    ] + [f"reach_nc_fam_{i:02d}.bin" for i in range(30)]
    for fn in keep_tmp:
        p = os.path.join(TMP_DIR, fn)
        if os.path.isfile(p):
            manifest["tmp_files"][fn] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}

    man_path = os.path.join(TMP_DIR, "manifest.json")
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(summary_text, end="")
    print(f"  Manifest saved to {man_path} in {time.perf_counter()-t0:.2f}s ({len(manifest['exp_files'])} exp + {len(manifest['tmp_files'])} tmp SHA-256 hashes)")


if __name__ == "__main__":
    main()
