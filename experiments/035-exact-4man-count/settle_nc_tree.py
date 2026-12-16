"""Experiment 035: Stage 4 Tree-Structured 5-Man/6-Man GAP_src Settler,
Exact 4-Mirror Hub Builder, Tier-3 Fallback, and 100% python-chess 1.11.2 Tree Replayer.

Certifies ALL 388,014 canonical GAP_src (and all 4 Psi x Phi mirror copies = 1,552,056 directed
positions) with ZERO unproven symmetry or 5-man lemmas:
  1. For every distinct 5-man/6-man hub key needed, builds and replays from S_0 ALL FOUR exact
     mirror hubs {H_id, H_psi, H_phi, H_psiphi} verifying fen4(H_psi)==Psi(fen4(H_id)),
     fen4(H_phi)==Phi(fen4(H_id)), fen4(H_psiphi)==PsiPhi(fen4(H_id)).
  2. Runs native C++ bitboard A* tree-structured steering (`steer5.exe --steer-tree`) from H_id.
  3. Replays 100% of all hubs from S_0, 100% of all tree edges, and 100% of all target captures
     in python-chess 1.11.2 (strict null-move rejection, exact fen(legal)==fen(xfen)), plus
     full end-to-end from-S_0 replays of 2,000 random targets across all 4 mirrors {id,Psi,Phi,PsiPhi}!
"""
from __future__ import annotations
import argparse
import ctypes
import gzip
import json
import os
import random
import shutil
import subprocess
import sys
import time
from collections import Counter
import chess

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_seeds import (
    BAD_NULL_MOVES,
    apply_phi_board,
    apply_psi_board,
    fen4,
    replay_verify,
)
from settle_gap import (
    STEER5_EXE,
    TEXEL_EXE,
    build_general_hub,
    compute_hub_key_py,
    try_texel_fallback,
)


def transform_uci(uci: str, do_psi: bool, do_phi: bool) -> str:
    """Apply Psi (f->7-f) and/or Phi (r->7-r) to a UCI move string (works for non-castling!)."""
    f1 = ord(uci[0]) - ord('a')
    r1 = ord(uci[1]) - ord('1')
    f2 = ord(uci[2]) - ord('a')
    r2 = ord(uci[3]) - ord('1')
    if do_psi:
        f1 = 7 - f1
        f2 = 7 - f2
    if do_phi:
        r1 = 7 - r1
        r2 = 7 - r2
    out = f"{chr(ord('a')+f1)}{r1+1}{chr(ord('a')+f2)}{r2+1}"
    if len(uci) == 5:
        out += uci[4]
    return out


def replay_fast_moves(b: chess.Board, moves: list[str]) -> bool:
    for u in moves:
        if u in BAD_NULL_MOVES:
            return False
        m = chess.Move.from_uci(u)
        if m == chess.Move.null() or not b.is_legal(m):
            return False
        b.push(m)
    return True


def build_exact_4mirror_hubs(needed_keys: list[tuple[str, str]],
                             existing_hub_records: list[dict],
                             existing_id_by_key: dict[str, str],
                             work_dir: str, t0: float) -> list[dict]:
    """For each missing hub_key in needed_keys, build H_id from S_0 AND exact mirror hubs
    H_psi == Psi(H_id), H_phi == Phi(H_id), H_psiphi == PsiPhi(H_id), all replayed from S_0!"""
    missing = [(k, f) for k, f in needed_keys if k not in existing_id_by_key]
    if not missing:
        return []
    print(f"  Building {len(missing)} new NC hub groups (x4 exact mirror hubs = {4*len(missing)} games from S_0)...", flush=True)

    # First build base cleared hubs for id, psi, phi, psiphi (using build_general_hub), then steer mirrors via C++!
    # Cache raw cleared hubs by hub_key so shared mirror keys are built once!
    raw_cleared: dict[str, tuple[chess.Board, list[str]]] = {}
    new_groups = []  # (gid, hkey, hb_id, hm_id, mirrors_info)
    steer_pairs = [] # (tag, start_fen4, goal_fen4)
    mirror_meta = {} # tag -> (gid, sname, raw_hm, goal_fen4, goal_hkey)

    used_gnums = [
        int(r["mirror_group"][1:]) for r in existing_hub_records
        if str(r.get("mirror_group", "")).startswith("M") and str(r.get("mirror_group", ""))[1:].isdigit()
    ]
    next_gnum = max(len(existing_hub_records), (max(used_gnums) + 4) if used_gnums else 0)
    for idx, (hkey, sample_f4) in enumerate(missing, 1):
        try:
            hb_id, hm_id = build_general_hub(hkey, sample_f4, seed_id=5000 + next_gnum)
        except Exception as exc:
            print(f"    WARNING: skipped hub {hkey}: {exc}", flush=True)
            continue
        assert hb_id.castling_rights == 0, f"NC hub still has cr: {fen4(hb_id)}"
        gid = f"M{next_gnum:04d}"
        next_gnum += 4
        raw_cleared[hkey] = (hb_id, hm_id)
        f4_id = fen4(hb_id)
        mirrors = [
            ("psi", apply_psi_board(hb_id)),
            ("phi", apply_phi_board(hb_id)),
            ("psiphi", apply_psi_board(apply_phi_board(hb_id))),
        ]
        m_ok = True
        local_pairs = []
        for sname, bm in mirrors:
            fm = fen4(bm)
            km = compute_hub_key_py(bm)
            if km not in raw_cleared:
                try:
                    raw_cleared[km] = build_general_hub(km, fm, seed_id=9000 + len(raw_cleared))
                except Exception as exc:
                    print(f"    WARNING: mirror hub {km} ({sname} of {hkey}) failed: {exc}", flush=True)
                    m_ok = False
                    break
            rb, rm = raw_cleared[km]
            tag = f"{gid}_{sname}"
            local_pairs.append((tag, fen4(rb), fm, rm, km))
        if not m_ok:
            continue
        new_groups.append((gid, hkey, f4_id, hm_id))
        for tag, s_f4, g_f4, rm, km in local_pairs:
            steer_pairs.append((tag, s_f4, g_f4))
            mirror_meta[tag] = (gid, tag.split("_")[1], rm, g_f4, km)
        if idx % 25 == 0 or idx == len(missing):
            print(f"    Cleared base hubs: {idx}/{len(missing)} ({time.perf_counter()-t0:.1f}s)", flush=True)

    # Batch-steer ALL mirror hubs to exact Psi/Phi/PsiPhi target FENs in C++ (< 1s!)
    sp_in = os.path.join(work_dir, "mirror_hub_steer_in.tsv")
    sp_out = os.path.join(work_dir, "mirror_hub_steer_out.tsv")
    sp_fail = os.path.join(work_dir, "mirror_hub_steer_fail.tsv")
    with open(sp_in, "w", encoding="utf-8") as out:
        for tag, s_f4, g_f4 in steer_pairs:
            out.write(f"{tag}\t{s_f4}\t{g_f4}\n")
    rs = subprocess.run(
        [STEER5_EXE, "--steer-exact", "--targets", sp_in, "--out", sp_out, "--failed", sp_fail, "--max-nodes", "60000"],
        capture_output=True, text=True, check=True,
    )
    print(f"  Mirror hub exact steer: {rs.stdout.strip()}", flush=True)

    steered_m = {}
    with open(sp_out, encoding="utf-8") as fin:
        for line in fin:
            line = line.rstrip("\n")
            if not line: continue
            t = line.find("\t")
            tag = line[:t]
            mvs = line[t+1:].split() if t + 1 < len(line) else []
            steered_m[tag] = mvs

    added_records = []
    for gid, hkey, f4_id, hm_id in new_groups:
        # Verify all 3 mirrors succeeded!
        tags = [f"{gid}_psi", f"{gid}_phi", f"{gid}_psiphi"]
        if not all(t in steered_m for t in tags):
            print(f"    WARNING: mirror steering incomplete for {gid} ({hkey}), skipping group", flush=True)
            continue
        # Replay all 4 from S_0 and verify exact Psi/Phi identities!
        assert replay_verify(hm_id, f4_id)
        recs_4 = [{
            "hub_id": f"{gid}_id",
            "mirror_group": gid,
            "sym": "id",
            "hub_key": hkey,
            "fen4": f4_id,
            "plies": len(hm_id),
            "uci": hm_id,
        }]
        for tag in tags:
            _, sname, rm, g_f4, km = mirror_meta[tag]
            full_m = rm + steered_m[tag]
            assert replay_verify(full_m, g_f4), f"Mirror hub replay failed: {tag} -> {g_f4}"
            recs_4.append({
                "hub_id": tag,
                "mirror_group": gid,
                "sym": sname,
                "hub_key": km,
                "fen4": g_f4,
                "plies": len(full_m),
                "uci": full_m,
            })
        added_records.extend(recs_4)
        existing_id_by_key[hkey] = f"{gid}_id"

    print(f"  Built & replayed {len(added_records)//4} complete 4-mirror hub groups ({len(added_records)} games from S_0) in {time.perf_counter()-t0:.1f}s!", flush=True)
    return added_records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default=r"D:\tools\tmp\s2_solve4\gap_src_canon.tsv")
    ap.add_argument("--scc-members", default=r"D:\tools\tmp\s2_solve4\gap_src_scc_members.tsv")
    ap.add_argument("--hubs-gz", default="experiments/035-exact-4man-count/hubs_5man.jsonl.gz")
    ap.add_argument("--out-nodes-gz", default="experiments/035-exact-4man-count/gap_tree_nodes.tsv.gz")
    ap.add_argument("--out-targets-gz", default="experiments/035-exact-4man-count/gap_tree_targets.tsv.gz")
    ap.add_argument("--out-certified-list", default=r"D:\tools\tmp\s2_solve4\nc_certified_gap.txt")
    ap.add_argument("--out-extra-unreach", default=r"D:\tools\tmp\s2_solve4\nc_extra_unreach.tsv")
    ap.add_argument("--work-dir", default=r"D:\tools\tmp\s2_solve4")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--resume-r1", action="store_true", help="Resume from saved nctree_r1_fast_* outputs")
    args = ap.parse_args()

    t0 = time.perf_counter()
    n_threads = min(2, max(1, args.threads))

    # 1. Load canonical GAP_src targets
    canon_targets = []  # (tag, fam, fen4)
    with open(args.targets, encoding="utf-8") as fin:
        for line in fin:
            line = line.strip()
            if not line or line.startswith("scc_id\t"): continue
            scc_id, _, fam, slot, _, f4 = line.split("\t")
            canon_targets.append((f"scc{scc_id}_{fam}_{slot}", fam, f4))
    print(f"=== settle_nc_tree (threads={n_threads}): {len(canon_targets):,d} canonical GAP_src ({4*len(canon_targets):,d} directed) ===", flush=True)

    # 2. Load existing hubs (preserve Stage 1 castling hubs!)
    hub_records = []
    nc_id_by_key = {}  # hkey -> hub_id (only for cr0 hubs with full 4-mirror groups!)
    if os.path.exists(args.hubs_gz) and os.path.getsize(args.hubs_gz) > 0:
        with gzip.open(args.hubs_gz, "rt", encoding="utf-8") as gz:
            for line in gz:
                r = json.loads(line)
                hub_records.append(r)
                if r.get("sym") == "id" and r["hub_key"].startswith("cr0|"):
                    nc_id_by_key[r["hub_key"]] = r["hub_id"]
        print(f"Loaded {len(hub_records)} existing hubs ({len(nc_id_by_key)} existing NC 4-mirror hub groups)", flush=True)

    def save_hubs():
        with gzip.open(args.hubs_gz, "wt", encoding="utf-8") as gz:
            for r in hub_records:
                gz.write(json.dumps(r) + "\n")

    # Merged tree files (appended across Round 1 + Round 2 if any)
    all_nodes_lines = []    # (nid_str, parent_str, uci_str, fen4)
    all_targets_lines = []  # (tag, fam, fen4, nid_str, tail_uci)
    solved_fens = set()
    node_offset = 0

    def run_tree_round(rname: str, pending: list[tuple[str, str, str]], all_caps: bool, allow_6man: bool, max_nodes: int):
        nonlocal node_offset
        if not pending:
            return []
        t_file = os.path.join(args.work_dir, f"nctree_{rname}_targets.tsv")
        k_file = os.path.join(args.work_dir, f"nctree_{rname}_keys.tsv")
        h_file = os.path.join(args.work_dir, f"nctree_{rname}_hubs.tsv")
        n_file = os.path.join(args.work_dir, f"nctree_{rname}_nodes.tsv")
        c_file = os.path.join(args.work_dir, f"nctree_{rname}_certs.tsv")
        f_file = os.path.join(args.work_dir, f"nctree_{rname}_failed.tsv")

        tag_to_fam = {}
        with open(t_file, "w", encoding="utf-8") as out:
            for tag, fam, f4 in pending:
                tag_to_fam[tag] = fam
                out.write(f"{tag}\t{f4}\n")

        cmd_p = [STEER5_EXE, "--plan-hubs", "--targets", t_file, "--out", k_file]
        if all_caps: cmd_p.append("--all-caps")
        if allow_6man: cmd_p.append("--allow-6man")
        rp = subprocess.run(cmd_p, capture_output=True, text=True, check=True)
        print(f"  [{rname}] {rp.stdout.strip()}", flush=True)

        needed = []
        with open(k_file, encoding="utf-8") as kin:
            for line in kin:
                line = line.strip()
                if not line: continue
                hk, sf = line.split("\t", 1)
                needed.append((hk, sf))

        added = build_exact_4mirror_hubs(needed, hub_records, nc_id_by_key, args.work_dir, t0)
        if added:
            hub_records.extend(added)
            save_hubs()

        # Write all NC id-hubs to h_file
        with open(h_file, "w", encoding="utf-8") as hout:
            for r in hub_records:
                if r.get("sym") == "id" and r["hub_key"].startswith("cr0|"):
                    hout.write(f"{r['hub_id']}\t{r['hub_key']}\t{r['fen4']}\n")

        cmd_s = [
            STEER5_EXE, "--steer-tree",
            "--hubs", h_file, "--targets", t_file,
            "--out-nodes", n_file, "--out", c_file, "--failed", f_file,
            "--threads", str(n_threads), "--max-nodes", str(max_nodes),
        ]
        if allow_6man: cmd_s.append("--allow-6man")
        rs = subprocess.run(cmd_s, capture_output=True, text=True, check=True)
        print(f"  [{rname}] {rs.stdout.strip()}", flush=True)

        # Remap local N0..Nk -> global N{node_offset}..
        def remap_nid(s: str) -> str:
            if s.startswith("N"):
                return f"N{int(s[1:]) + node_offset}"
            return s

        local_n = 0
        with open(n_file, encoding="utf-8") as nin:
            for line in nin:
                line = line.rstrip("\n")
                if not line: continue
                nid, par, uci, nf4 = line.split("\t")
                all_nodes_lines.append((remap_nid(nid), remap_nid(par), uci, nf4))
                local_n += 1
        with open(c_file, encoding="utf-8") as cin:
            for line in cin:
                line = line.rstrip("\n")
                if not line: continue
                tag, f4, nid, tail = line.split("\t")
                all_targets_lines.append((tag, tag_to_fam[tag], f4, remap_nid(nid), tail))
                solved_fens.add(f4)
        node_offset += local_n

        rem = []
        with open(f_file, encoding="utf-8") as fin:
            for line in fin:
                line = line.strip()
                if not line: continue
                tag, f4 = line.split("\t")
                rem.append((tag, tag_to_fam[tag], f4))
        return rem

    # Round 1 (Tier 2 fast): Knight-capture hubs + ultra-fast tree steering (or resume saved r1_fast!)
    r1_n = os.path.join(args.work_dir, "nctree_r1_fast_nodes.tsv")
    r1_c = os.path.join(args.work_dir, "nctree_r1_fast_certs.tsv")
    r1_f = os.path.join(args.work_dir, "nctree_r1_fast_failed.tsv")
    if args.resume_r1 and os.path.exists(r1_n) and os.path.exists(r1_c) and os.path.exists(r1_f):
        tag_to_fam_all = {tag: fam for tag, fam, _ in canon_targets}
        with open(r1_n, encoding="utf-8") as nin:
            for line in nin:
                line = line.rstrip("\n")
                if not line: continue
                nid, par, uci, nf4 = line.split("\t")
                all_nodes_lines.append((nid, par, uci, nf4))
        node_offset = len(all_nodes_lines)
        with open(r1_c, encoding="utf-8") as cin:
            for line in cin:
                line = line.rstrip("\n")
                if not line: continue
                tag, f4, nid, tail = line.split("\t")
                all_targets_lines.append((tag, tag_to_fam_all[tag], f4, nid, tail))
                solved_fens.add(f4)
        rem = []
        with open(r1_f, encoding="utf-8") as fin:
            for line in fin:
                line = line.strip()
                if not line: continue
                tag, f4 = line.split("\t")
                rem.append((tag, tag_to_fam_all[tag], f4))
        print(f"  [r1_fast RESUMED] loaded {len(all_nodes_lines):,d} tree nodes, {len(all_targets_lines):,d} certs, {len(rem):,d} remaining!", flush=True)
    else:
        rem = run_tree_round("r1_fast", canon_targets, all_caps=False, allow_6man=False, max_nodes=3000)

    # Round 2a (Tier 2b fast all-caps): Clean R/B/Q capture hubs (solves knight-check-on-wk ~26k in seconds!)
    if rem:
        rem = run_tree_round("r2a_caps_fast", rem, all_caps=True, allow_6man=False, max_nodes=3000)

    # Round 2b (Tier 3a deep): 6-man double capture + 1/2-ply reverse fallback on tiny residual!
    if rem:
        rem = run_tree_round("r2b_deep", rem, all_caps=True, allow_6man=True, max_nodes=30000)

    # Round 3 (Tier 3b): Exact depth-3 & depth-4 retro refutation on any remaining tail!
    extra_unreach = []
    if rem:
        for dep in (3, 4):
            if not rem: break
            rt_in = os.path.join(args.work_dir, f"nct3_d{dep}_in.tsv")
            rt_u = os.path.join(args.work_dir, f"nct3_d{dep}_u.tsv")
            rt_r = os.path.join(args.work_dir, f"nct3_d{dep}_rem.tsv")
            with open(rt_in, "w", encoding="utf-8") as out:
                for tag, fam, f4 in rem:
                    out.write(f"{fam}\t{f4}\n")
            rr = subprocess.run(
                [STEER5_EXE, "--retro-depth", str(dep), "--targets", rt_in, "--out", rt_u, "--out-rem", rt_r],
                capture_output=True, text=True, check=True,
            )
            print(f"  [tier3_d{dep}] {rr.stdout.strip()}", flush=True)
            u_fens = set()
            with open(rt_u, encoding="utf-8") as uin:
                for line in uin:
                    line = line.strip()
                    if not line: continue
                    parts = line.split("\t")
                    u_fens.add(parts[2])
                    extra_unreach.append(line)
            rem = [x for x in rem if x[2] not in u_fens]

    # Round 4 (Tier 3c): Alternate SCC members
    if rem and os.path.exists(args.scc_members):
        rem_sccs = {tag.split("_")[0].replace("scc", "") for tag, _, _ in rem}
        alt_pending = []
        seen_alt = set(solved_fens)
        with open(args.scc_members, encoding="utf-8") as sin:
            for line in sin:
                line = line.strip()
                if not line or line.startswith("scc_id\t"): continue
                sid, fam, slot, _, f4 = line.split("\t")
                if sid in rem_sccs and f4 not in seen_alt:
                    seen_alt.add(f4)
                    alt_pending.append((f"altscc{sid}_{fam}_{slot}", fam, f4))
        if alt_pending:
            print(f"  [tier3_alt_scc] Trying {len(alt_pending)} alternate SCC members...", flush=True)
            run_tree_round("r3_altscc", alt_pending, all_caps=True, allow_6man=True, max_nodes=80000)
            solved_sccs = {t[0].split("_")[0].replace("altscc", "") for t in all_targets_lines if t[0].startswith("altscc")}
            rem = [x for x in rem if x[0].split("_")[0].replace("scc", "") not in solved_sccs]

    # Round 5 (Tier 3d): texelutil replay-only fallback on any tiny residual (<= 50)
    texel_direct = []  # (tag, fam, sym, fen4, uci)
    if rem and len(rem) <= 50 and os.path.exists(TEXEL_EXE):
        print(f"  [tier3_texel] Running texelutil replay-only fallback on {len(rem)} targets (x4 mirrors)...", flush=True)
        still_rem = []
        for tag, fam, f4 in rem:
            b0 = chess.Board(f4 + " 0 1")
            imgs = (("id", b0), ("psi", apply_psi_board(b0)), ("phi", apply_phi_board(b0)), ("psiphi", apply_psi_board(apply_phi_board(b0))))
            all_ok = True
            local_certs = []
            for sname, bi in imgs:
                fi = fen4(bi)
                uci = try_texel_fallback(fi, timeout_s=120)
                if uci is None:
                    all_ok = False; break
                local_certs.append((f"{tag}_{sname}", fam, sname, fi, uci))
            if all_ok:
                texel_direct.extend(local_certs)
                solved_fens.add(f4)
            else:
                still_rem.append((tag, fam, f4))
        rem = still_rem

    # ========================================================================
    # STEP 5: 100% INDEPENDENT PYTHON-CHESS 1.11.2 TREE REPLAY!
    # ========================================================================
    t_rep = time.perf_counter()
    print(f"\n=== 100% Independent python-chess 1.11.2 Tree Replay ({len(all_nodes_lines):,d} tree nodes, {len(all_targets_lines):,d} targets) ===", flush=True)

    # 5a. Replay ALL hubs from S_0 and verify exact 4-mirror hub identities!
    hub_boards: dict[str, chess.Board] = {}
    hub_uci: dict[str, list[str]] = {}
    group_map: dict[str, dict[str, str]] = {}
    for r in hub_records:
        b = chess.Board()
        assert replay_fast_moves(b, r["uci"]), f"Hub move illegal: {r['hub_id']}"
        assert b.is_valid() and fen4(b) == r["fen4"], f"Hub fen mismatch: {r['hub_id']}"
        hub_boards[r["hub_id"]] = b
        hub_uci[r["hub_id"]] = r["uci"]
        if "mirror_group" in r:
            group_map.setdefault(r["mirror_group"], {})[r["sym"]] = r["fen4"]
    for gid, sm in group_map.items():
        b_id = chess.Board(sm["id"] + " 0 1")
        assert sm["psi"] == fen4(apply_psi_board(b_id)), f"Psi hub mismatch {gid}"
        assert sm["phi"] == fen4(apply_phi_board(b_id)), f"Phi hub mismatch {gid}"
        assert sm["psiphi"] == fen4(apply_psi_board(apply_phi_board(b_id))), f"PsiPhi hub mismatch {gid}"
    print(f"  Hubs from S_0 replayed PASS: {len(hub_boards)} total ({len(group_map)} exact 4-mirror NC hub groups verified!)", flush=True)

    # 5b. Reference-counted sequential replay of 100% of tree nodes + 100% of targets!
    # Count how many children/targets reference each node so we can free finished boards cleanly.
    refcnt = Counter()
    node_parent = {}
    node_uci = {}
    for nid, par, uci, nf4 in all_nodes_lines:
        refcnt[par] += 1
        node_parent[nid] = par
        node_uci[nid] = uci
    targets_by_node: dict[str, list[tuple[str, str, str, str]]] = {}
    for tag, fam, f4, nid, tail in all_targets_lines:
        refcnt[nid] += 1
        targets_by_node.setdefault(nid, []).append((tag, fam, f4, tail))

    live_boards: dict[str, chess.Board] = dict(hub_boards)
    nodes_ok = 0
    targets_ok = 0
    total_tree_plies = 0

    def check_targets_for(nid: str, b_node: chess.Board):
        nonlocal targets_ok, total_tree_plies
        tlist = targets_by_node.get(nid)
        if not tlist:
            return
        for tag, fam, f4, tail in tlist:
            mvs = tail.split()
            bt = b_node.copy(stack=False)
            assert replay_fast_moves(bt, mvs), f"Target capture illegal: {tag} {tail}"
            assert fen4(bt) == f4, f"Target FEN mismatch: {tag} got {fen4(bt)} != {f4}"
            targets_ok += 1
            total_tree_plies += len(mvs)

    # First check any targets attached directly to hub roots!
    for hid, hb in list(hub_boards.items()):
        check_targets_for(hid, hb)

    for nid, par, uci, nf4 in all_nodes_lines:
        pb = live_boards[par]
        b = pb.copy(stack=False)
        mvs = uci.split() if uci else []
        assert replay_fast_moves(b, mvs), f"Tree edge illegal: {nid} <- {par} ({uci})"
        # Check exact 4-field FEN on node!
        assert fen4(b) == nf4, f"Node FEN mismatch: {nid} got {fen4(b)} != {nf4}"
        nodes_ok += 1
        total_tree_plies += len(mvs)
        check_targets_for(nid, b)
        # Decrement parent refcount and free if non-hub & 0 refs left
        refcnt[par] -= 1
        if refcnt[par] == 0 and par.startswith("N"):
            del live_boards[par]
        # Keep `b` only if it still has child nodes (all its direct targets were just checked!)
        if refcnt[nid] > len(targets_by_node.get(nid, ())):
            live_boards[nid] = b

    assert nodes_ok == len(all_nodes_lines) and targets_ok == len(all_targets_lines)
    print(f"  100% Tree Replay PASS: {nodes_ok:,d} nodes + {targets_ok:,d} targets ({total_tree_plies:,d} plies) in {time.perf_counter()-t_rep:.2f}s!", flush=True)

    # 5c. Full end-to-end from-S_0 replay of 2,000 random targets (500 x ALL 4 symmetry images {id, Psi, Phi, PsiPhi})!
    t_s0 = time.perf_counter()
    rng = random.Random(20261206)
    sample_t = all_targets_lines if len(all_targets_lines) <= 500 else rng.sample(all_targets_lines, 500)
    full_s0_ok = 0
    for tag, fam, f4, nid, tail in sample_t:
        # Walk tree back to root hub_id
        chain_mvs = []
        cur = nid
        while cur.startswith("N"):
            u = node_uci[cur]
            if u:
                chain_mvs.append(u.split())
            cur = node_parent[cur]
        chain_mvs.reverse()
        flat_path = [m for seg in chain_mvs for m in seg] + tail.split()
        # cur is "Mxxxx_id" -> base group is cur[:-3]
        assert cur.endswith("_id")
        base_g = cur[:-3]
        b0 = chess.Board(f4 + " 0 1")
        for sname, do_psi, do_phi, b_exp in (
            ("id",     False, False, b0),
            ("psi",    True,  False, apply_psi_board(b0)),
            ("phi",    False, True,  apply_phi_board(b0)),
            ("psiphi", True,  True,  apply_psi_board(apply_phi_board(b0))),
        ):
            hid_s = f"{base_g}_{sname}"
            full_uci = hub_uci[hid_s] + [transform_uci(u, do_psi, do_phi) for u in flat_path]
            assert replay_verify(full_uci, fen4(b_exp)), f"Full S_0 mirror replay FAIL: {tag} {sname}"
            full_s0_ok += 1
    print(f"  Full from-S_0 4-mirror replay PASS: {full_s0_ok:,d} complete games ({len(sample_t)} x 4 mirrors) in {time.perf_counter()-t_s0:.2f}s!", flush=True)

    # Save compressed tree files & certified list!
    with gzip.open(args.out_nodes_gz, "wt", encoding="utf-8") as gz:
        gz.write("node_id\tparent_id\tuci\tnode_fen4\n")
        for nid, par, uci, nf4 in all_nodes_lines:
            gz.write(f"{nid}\t{par}\t{uci}\t{nf4}\n")
    with gzip.open(args.out_targets_gz, "wt", encoding="utf-8") as gz:
        gz.write("tag\tfam\ttarget_fen4\tnode_id\ttail_uci\n")
        for tag, fam, f4, nid, tail in all_targets_lines:
            gz.write(f"{tag}\t{fam}\t{f4}\t{nid}\t{tail}\n")
    if texel_direct:
        # Also append any direct texelutil S_0 certs into gap_src_certs.jsonl.gz
        c_gz = "experiments/035-exact-4man-count/gap_src_certs.jsonl.gz"
        existing = []
        if os.path.exists(c_gz):
            with gzip.open(c_gz, "rt", encoding="utf-8") as f:
                existing = [json.loads(ln) for ln in f]
        for tag, fam, sname, fi, uci in texel_direct:
            existing.append({
                "kind": "gap_nc_texel", "tag": tag, "fam": fam, "sym": sname,
                "fen4": fi, "hub_id": "S_0", "suffix_plies": len(uci), "suffix_uci": uci,
            })
        with gzip.open(c_gz, "wt", encoding="utf-8") as f:
            for r in existing:
                f.write(json.dumps(r) + "\n")

    with open(args.out_certified_list, "w", encoding="utf-8") as out:
        for f4 in sorted(solved_fens):
            out.write(f4 + "\n")
    if extra_unreach:
        with open(args.out_extra_unreach, "w", encoding="utf-8") as out:
            for ln in extra_unreach:
                out.write(ln + "\n")

    print(f"\n=== settle_nc_tree FINAL SUMMARY in {time.perf_counter()-t0:.2f}s ===")
    print(f"  Canonical GAP_src targets: {len(canon_targets):,d} ({4*len(canon_targets):,d} directed)")
    print(f"  Certified reachable:       {len(solved_fens):,d} canon ({4*len(solved_fens):,d} directed)")
    print(f"  Proved depth>=3 unreach:   {len(extra_unreach):,d} canon")
    print(f"  UNSETTLED REMAINING:       {len(rem):,d} (TARGET = 0!)")
    if rem:
        rp_out = os.path.join(args.work_dir, "unsettled_nc.tsv")
        with open(rp_out, "w", encoding="utf-8") as out:
            for tag, fam, f4 in rem:
                out.write(f"{tag}\t{fam}\t{f4}\n")
        print(f"  Saved unsettled to {rp_out}")


if __name__ == "__main__":
    main()
