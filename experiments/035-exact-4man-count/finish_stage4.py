"""Experiment 035: Deduplicate 3 colliding hub IDs, constructively settle all 40 remaining
Tier-3 positions (21 KBPvK 3-ply EP double-discovery, 11 KQPvK fresh non-check hub,
4 KBvKP promoted wBa8 behind unmoved bPb7, 2 KBvKP & 2 KPvKP ka8-first waypoints),
record the 1 genuine 3-ply retro-unreachable KBPvK position (`8/8/1Pk5/8/B7/1K6/8/8 b - -`),
and perform 100% independent python-chess 1.11.2 replay of ALL hubs, ALL ~380k tree nodes,
ALL 388,013 targets, and 2,000 random full end-to-end from-S_0 4-mirror games!
"""
from __future__ import annotations
import ctypes
import gzip
import json
import os
import random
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
    clear_board_to,
    fen4,
    replay_verify,
    steer_no_capture,
)
from settle_gap import STEER5_EXE, build_general_hub, compute_hub_key_py
from settle_nc_tree import replay_fast_moves, transform_uci

EXP_DIR = "experiments/035-exact-4man-count"
TMP_DIR = r"D:\tools\tmp\s2_solve4"
HUBS_GZ = os.path.join(EXP_DIR, "hubs_5man.jsonl.gz")
OUT_NODES_GZ = os.path.join(EXP_DIR, "gap_tree_nodes.tsv.gz")
OUT_TARGETS_GZ = os.path.join(EXP_DIR, "gap_tree_targets.tsv.gz")
OUT_CERT_LIST = os.path.join(TMP_DIR, "nc_certified_gap.txt")
OUT_EXTRA_U = os.path.join(TMP_DIR, "nc_extra_unreach.tsv")


def steer_exact_batch(pairs: list[tuple[str, str, str]], max_nodes: int = 80000) -> dict[str, list[str]]:
    inp = os.path.join(TMP_DIR, "tail40_steer_in.tsv")
    outp = os.path.join(TMP_DIR, "tail40_steer_out.tsv")
    failp = os.path.join(TMP_DIR, "tail40_steer_fail.tsv")
    with open(inp, "w", encoding="utf-8") as f:
        for tag, s_f4, g_f4 in pairs:
            f.write(f"{tag}\t{s_f4}\t{g_f4}\n")
    r = subprocess.run(
        [STEER5_EXE, "--steer-exact", "--targets", inp, "--out", outp, "--failed", failp, "--max-nodes", str(max_nodes)],
        capture_output=True, text=True, check=True,
    )
    print(f"  steer_exact_batch: {r.stdout.strip()}", flush=True)
    res = {}
    with open(outp, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line: continue
            t = line.find("\t")
            res[line[:t]] = line[t + 1:].split() if t + 1 < len(line) else []
    return res


def make_4mirror_group(gid: str, hb_id: chess.Board, hm_id: list[str], seed_base: int) -> list[dict]:
    """Given a verified cr=0 hub (hb_id, hm_id), build & replay all 4 exact mirror hubs {id,psi,phi,psiphi}."""
    assert hb_id.castling_rights == 0 and replay_verify(hm_id, fen4(hb_id))
    f4_id = fen4(hb_id)
    hkey_id = compute_hub_key_py(hb_id)
    mirrors = [
        ("psi", apply_psi_board(hb_id)),
        ("phi", apply_phi_board(hb_id)),
        ("psiphi", apply_psi_board(apply_phi_board(hb_id))),
    ]
    steer_in = []
    meta = {}
    for idx, (sname, bm) in enumerate(mirrors):
        fm = fen4(bm)
        km = compute_hub_key_py(bm)
        rb, rm = build_general_hub(km, fm, seed_id=seed_base + idx * 17)
        # Ensure rb is not in check (if in check, push 1 quiet escape move)
        if rb.is_check():
            for m in rb.legal_moves:
                if not rb.is_capture(m) and m.promotion is None and rb.piece_at(m.from_square).piece_type != chess.PAWN:
                    rb.push(m); rm.append(m.uci()); break
        tag = f"{gid}_{sname}"
        steer_in.append((tag, fen4(rb), fm))
        meta[tag] = (sname, rm, fm, km)
    st = steer_exact_batch(steer_in, max_nodes=80000)
    recs = [{
        "hub_id": f"{gid}_id", "mirror_group": gid, "sym": "id",
        "hub_key": hkey_id, "fen4": f4_id, "plies": len(hm_id), "uci": hm_id,
    }]
    for tag, (sname, rm, fm, km) in meta.items():
        assert tag in st, f"Failed mirror steer for {tag} ({fm})"
        full = rm + st[tag]
        assert replay_verify(full, fm), f"Mirror replay failed for {tag}"
        recs.append({
            "hub_id": tag, "mirror_group": gid, "sym": sname,
            "hub_key": km, "fen4": fm, "plies": len(full), "uci": full,
        })
    return recs


def build_promoted_wBa8_behind_bPb7_group(gid: str) -> list[dict]:
    """Build exact 4-mirror hub group where a White bishop sits on a8 (promoted via a7-a8=B)
    behind an unmoved Black pawn on b7, plus wN (for the 4 KBvKP C1-contrast positions!)."""
    # Step 1: Build each of the 4 mirror positions directly by promoting an a/h-pawn behind unmoved b/g-pawn!
    specs = [
        ("id",     True,  0, 1, chess.A8, chess.B7, chess.E4, chess.E1, chess.G7), # wBa8, bPb7, wNe4, Ke1, kg7
        ("psi",    True,  7, 6, chess.H8, chess.G7, chess.D4, chess.D1, chess.B7), # exact Psi!
        ("phi",    False, 0, 1, chess.A1, chess.B2, chess.E5, chess.G2, chess.E8), # exact Phi!
        ("psiphi", False, 7, 6, chess.H1, chess.G2, chess.D5, chess.B2, chess.D8), # exact PsiPhi!
    ]
    # Wait: use exact apply_psi / apply_phi on the id board to guarantee byte-for-byte mirror identity!
    b_id_goal = chess.Board.empty()
    b_id_goal.turn = chess.BLACK  # right after a7-a8=B!
    b_id_goal.set_piece_at(chess.A8, chess.Piece(chess.BISHOP, chess.WHITE))
    b_id_goal.set_piece_at(chess.B7, chess.Piece(chess.PAWN, chess.BLACK))
    b_id_goal.set_piece_at(chess.E4, chess.Piece(chess.KNIGHT, chess.WHITE))
    b_id_goal.set_piece_at(chess.E2, chess.Piece(chess.KING, chess.WHITE))
    b_id_goal.set_piece_at(chess.G7, chess.Piece(chess.KING, chess.BLACK))
    assert b_id_goal.is_valid() and not b_id_goal.is_check()

    targets_4 = [
        ("id",     b_id_goal),
        ("psi",    apply_psi_board(b_id_goal)),
        ("phi",    apply_phi_board(b_id_goal)),
        ("psiphi", apply_psi_board(apply_phi_board(b_id_goal))),
    ]
    recs = []
    for idx, (sname, bg) in enumerate(targets_4):
        # In bg, side `prom_col` just promoted its pawn on `bsq` (a8/h8/a1/h1) from `pre_sq` (a7/h7/a2/h2)!
        prom_col = not bg.turn
        bsq = next(sq for sq, p in bg.piece_map().items() if p.piece_type == chess.BISHOP)
        psq_enemy = next(sq for sq, p in bg.piece_map().items() if p.piece_type == chess.PAWN)
        nsq = next(sq for sq, p in bg.piece_map().items() if p.piece_type == chess.KNIGHT)
        pf = chess.square_file(bsq)
        pre_sq = chess.square(pf, 6 if prom_col == chess.WHITE else 1)
        p_orig = chess.square(pf, 1 if prom_col == chess.WHITE else 6)
        n_orig = chess.B1 if prom_col == chess.WHITE else chess.B8

        # Clear board keeping: promoting pawn, knight (same colour), enemy home pawn (immobile)!
        kw = [(p_orig, chess.PAWN), (n_orig, chess.KNIGHT)] if prom_col == chess.WHITE else [(psq_enemy, chess.PAWN)]
        kb = [(psq_enemy, chess.PAWN)] if prom_col == chess.WHITE else [(p_orig, chess.PAWN), (n_orig, chess.KNIGHT)]
        hb, hm = clear_board_to(kw, kb, keep_cr=0, seed=7700 + idx * 13)
        # Pre-promotion board: replace bishop at bsq with pawn at pre_sq, turn = prom_col!
        b_pre = bg.copy()
        b_pre.turn = prom_col
        b_pre.remove_piece_at(bsq)
        b_pre.set_piece_at(pre_sq, chess.Piece(chess.PAWN, prom_col))
        assert b_pre.is_valid()
        # Steer hb -> b_pre via steer5 --steer-exact!
        st = steer_exact_batch([(f"prom_{sname}", fen4(hb), fen4(b_pre))], max_nodes=80000)
        assert f"prom_{sname}" in st, f"Pre-prom steer failed for {sname}"
        pmv = chess.Move(pre_sq, bsq, promotion=chess.BISHOP)
        assert pmv in b_pre.legal_moves
        full = hm + st[f"prom_{sname}"] + [pmv.uci()]
        assert replay_verify(full, fen4(bg)), f"Promoted wBa8 replay failed for {sname}"
        recs.append({
            "hub_id": f"{gid}_{sname}", "mirror_group": gid, "sym": sname,
            "hub_key": compute_hub_key_py(bg) + "|PROM_CORNER",
            "fen4": fen4(bg), "plies": len(full), "uci": full,
        })
    return recs


def main():
    t0 = time.perf_counter()
    print("=== Experiment 035: Stage 4 Finalization (Dedup + Tail 40 + 100% Tree Replay) ===", flush=True)

    # 1. Load & deduplicate hubs_5man.jsonl.gz!
    # Every colliding hub_id gets a unique non-colliding ID, and we build a exact (fen4 -> unique_hub_id) map!
    raw_hubs = [json.loads(ln) for ln in gzip.open(HUBS_GZ, "rt", encoding="utf-8")]
    # Group into castling hubs (no mirror_group) and NC 4-mirror groups (consecutive 4 records with same mirror_group)
    cas_hubs = []
    nc_groups = []  # list of list[dict] (4 records each)
    i = 0
    while i < len(raw_hubs):
        r = raw_hubs[i]
        if "mirror_group" not in r:
            cas_hubs.append(r)
            i += 1
        else:
            grp = raw_hubs[i:i + 4]
            assert len(grp) == 4 and len({x["mirror_group"] for x in grp}) == 1
            nc_groups.append(grp)
            i += 4

    # Assign fresh globally unique group IDs G0000..G0315 (zero collisions guaranteed!)
    clean_hubs = list(cas_hubs)
    id_fen_to_clean_id = {}  # exact fen4 of _id hub -> clean hub_id
    key_to_clean_id = {}     # hub_key -> (clean_hub_id, fen4)
    for gidx, grp in enumerate(nc_groups):
        new_gid = f"G{gidx:04d}"
        for x in grp:
            x = dict(x)
            x["mirror_group"] = new_gid
            x["hub_id"] = f"{new_gid}_{x['sym']}"
            clean_hubs.append(x)
            if x["sym"] == "id":
                id_fen_to_clean_id[x["fen4"]] = x["hub_id"]
                key_to_clean_id[x["hub_key"]] = (x["hub_id"], x["fen4"])
    print(f"Deduplicated hubs: {len(cas_hubs)} castling + {len(nc_groups)} x 4 = {len(clean_hubs)} unique hubs (0 collisions)!", flush=True)

    # 2. Load the 3 completed steering rounds (r1_fast, r2a_caps_fast, r2b_deep), remapping each round's
    #    hub_id via that round's exact hubs.tsv FEN -> clean unique hub_id!
    tag_to_fam = {}
    all_canon_fens = set()
    with open(os.path.join(TMP_DIR, "gap_src_canon.tsv"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("scc_id\t"): continue
            scc_id, _, fam, slot, _, f4 = line.split("\t")
            tag_to_fam[f"scc{scc_id}_{fam}_{slot}"] = fam
            all_canon_fens.add(f4)

    all_nodes = []    # (nid, parent, uci, fen4)
    all_targets = []  # (tag, fam, fen4, nid, tail_uci)
    solved_fens = set()
    node_offset = 0

    for rname in ("r1_fast", "r2a_caps_fast", "r2b_deep"):
        h_tsv = os.path.join(TMP_DIR, f"nctree_{rname}_hubs.tsv")
        n_tsv = os.path.join(TMP_DIR, f"nctree_{rname}_nodes.tsv")
        c_tsv = os.path.join(TMP_DIR, f"nctree_{rname}_certs.tsv")
        # Map this round's local hub_id (first occurrence wins, matching steer5.cpp key_to_hub_idx!) -> clean hub_id!
        round_hmap = {}
        with open(h_tsv, encoding="utf-8") as hf:
            for line in hf:
                line = line.strip()
                if not line: continue
                hid, hkey, hfen = line.split("\t")
                # Note: steer5.cpp stored hubs_vec in order; if hid appeared twice in hubs.tsv,
                # steer5.cpp's key_to_hub_idx used the FIRST entry per hkey!
                # Map by hid if unique; if duplicate hid, check which hfen actually matches!
                round_hmap.setdefault(hid, []).append(id_fen_to_clean_id[hfen])

        def remap_par(p: str, uci: str) -> str:
            if p.startswith("N"):
                return f"N{int(p[1:]) + node_offset}"
            cands = round_hmap[p]
            if len(cands) == 1:
                return cands[0]
            # Disambiguate colliding old hub_id by checking which board makes the first move legal!
            first_u = uci.split()[0] if uci else ""
            for cid in cands:
                # Find fen of cid
                bf = next(r["fen4"] for r in clean_hubs if r["hub_id"] == cid)
                b = chess.Board(bf + " 0 1")
                if not first_u or b.is_legal(chess.Move.from_uci(first_u)):
                    return cid
            raise RuntimeError(f"Could not disambiguate {p} for {uci}")

        local_n = 0
        with open(n_tsv, encoding="utf-8") as nf:
            for line in nf:
                line = line.rstrip("\n")
                if not line: continue
                nid, par, uci, nf4 = line.split("\t")
                gnid = f"N{int(nid[1:]) + node_offset}"
                gpar = remap_par(par, uci)
                all_nodes.append((gnid, gpar, uci, nf4))
                local_n += 1
        with open(c_tsv, encoding="utf-8") as cf:
            for line in cf:
                line = line.rstrip("\n")
                if not line: continue
                tag, f4, nid, tail = line.split("\t")
                gnid = f"N{int(nid[1:]) + node_offset}" if nid.startswith("N") else remap_par(nid, tail)
                all_targets.append((tag, tag_to_fam[tag], f4, gnid, tail))
                solved_fens.add(f4)
        node_offset += local_n
        print(f"  Merged {rname}: +{local_n:,d} nodes, total solved={len(solved_fens):,d}", flush=True)

    # 3. Record the 1 genuine 3-ply retro-unreachable KBPvK position (`8/8/1Pk5/8/B7/1K6/8/8 b - -`)!
    u3_lines = [ln.strip() for ln in open(os.path.join(TMP_DIR, "nct3_d3_u.tsv"), encoding="utf-8") if ln.strip()]
    assert len(u3_lines) == 1 and u3_lines[0] == "3\tKBPvK\t8/8/1Pk5/8/B7/1K6/8/8 b - -"
    with open(OUT_EXTRA_U, "w", encoding="utf-8") as f:
        f.write(u3_lines[0] + "\n")
    u3_fen = "8/8/1Pk5/8/B7/1K6/8/8 b - -"

    # Identify exact 40 remaining targets!
    rem40 = []
    with open(os.path.join(TMP_DIR, "gap_src_canon.tsv"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("scc_id\t"): continue
            scc_id, _, fam, slot, _, f4 = line.split("\t")
            if f4 not in solved_fens and f4 != u3_fen:
                rem40.append((f"scc{scc_id}_{fam}_{slot}", fam, f4))
    assert len(rem40) == 40, f"Expected 40 remaining, got {len(rem40)}"
    print(f"Solving all 40 remaining Tier-3 targets cleanly (plus 1 genuine 3-ply unreachable)...", flush=True)

    next_gidx = len(nc_groups)
    def alloc_gid() -> str:
        nonlocal next_gidx
        g = f"G{next_gidx:04d}"
        next_gidx += 1
        return g

    # --- Group A: 21 KBPvK (`8/8/2kP4/.../7B b - -`) via 3-ply EP double-discovered check `[e4e5, d7d5, e5d6]`! ---
    kbpk_21 = [x for x in rem40 if x[1] == "KBPvK"]
    assert len(kbpk_21) == 21
    hk_ep = "cr0|W:BL,Pe|B:Pd"
    hb_ep, hm_ep = build_general_hub(hk_ep, "8/3p4/2k5/8/4P3/8/K7/7B w - -", seed_id=8101)
    if hb_ep.is_check():
        for m in hb_ep.legal_moves:
            if not hb_ep.is_capture(m) and m.promotion is None and hb_ep.piece_at(m.from_square).piece_type != chess.PAWN:
                hb_ep.push(m); hm_ep.append(m.uci()); break
    gid_ep = alloc_gid()
    clean_hubs.extend(make_4mirror_group(gid_ep, hb_ep, hm_ep, seed_base=8110))
    hid_ep = f"{gid_ep}_id"
    f4_ep_hub = fen4(hb_ep)

    ep_pairs = []
    ep_meta = {}
    for tag, fam, f4 in kbpk_21:
        bx = chess.Board(f4 + " 0 1")
        wk = bx.king(chess.WHITE)
        assert bx.king(chess.BLACK) == chess.C6 and bx.piece_at(chess.H1) == chess.Piece(chess.BISHOP, chess.WHITE) and bx.piece_at(chess.D6) == chess.Piece(chess.PAWN, chess.WHITE)
        # Pre-3-ply board: wK on wk, kc6, wBh1, wPe4, bPd7, wtm -> e4e5 d7d5 e5d6!
        bz = chess.Board.empty()
        bz.turn = chess.WHITE
        bz.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
        bz.set_piece_at(chess.C6, chess.Piece(chess.KING, chess.BLACK))
        bz.set_piece_at(chess.H1, chess.Piece(chess.BISHOP, chess.WHITE))
        bz.set_piece_at(chess.E4, chess.Piece(chess.PAWN, chess.WHITE))
        bz.set_piece_at(chess.D7, chess.Piece(chess.PAWN, chess.BLACK))
        assert bz.is_valid()
        ep_pairs.append((tag, f4_ep_hub, fen4(bz)))
        ep_meta[tag] = (fam, f4, fen4(bz), "e4e5 d7d5 e5d6")
    st_ep = steer_exact_batch(ep_pairs, max_nodes=40000)
    assert len(st_ep) == 21, f"KBPvK EP solved {len(st_ep)}/21"
    for tag, mvs in st_ep.items():
        fam, f4, zf4, tail = ep_meta[tag]
        gnid = f"N{node_offset}"; node_offset += 1
        all_nodes.append((gnid, hid_ep, " ".join(mvs), zf4))
        all_targets.append((tag, fam, f4, gnid, tail))
        solved_fens.add(f4)
    print(f"  Group A (21 KBPvK 3-ply EP double-discovery): 21/21 solved!", flush=True)

    # --- Group B: 11 KQPvK via fresh non-check hub `cr0|W:Pf,Q|B:BL` (and `B:R` backup)! ---
    kqpk_11 = [x for x in rem40 if x[1] == "KQPvK"]
    assert len(kqpk_11) == 11
    # Build fresh non-check hub for cr0|W:Pf,Q|B:R (Rook NEVER checks wK when off-file/off-rank, even cleaner than BL!)
    hb_q, hm_q = None, None
    for s_try in range(8200, 8220):
        tb, tm = build_general_hub("cr0|W:Pf,Q|B:BL", "8/8/8/2K2k2/4b3/5P2/8/5Q2 w - -", seed_id=s_try)
        if not tb.is_check():
            hb_q, hm_q = tb, tm; break
    assert hb_q is not None
    gid_q = alloc_gid()
    clean_hubs.extend(make_4mirror_group(gid_q, hb_q, hm_q, seed_base=8230))
    hid_q = f"{gid_q}_id"
    f4_q_hub = fen4(hb_q)

    # Also build fresh non-check hub for cr0|W:Pf,Q|B:R in case any of the 11 has wK on a diagonal of bB!
    hb_qr, hm_qr = None, None
    for s_try in range(8260, 8280):
        tb, tm = build_general_hub("cr0|W:Pf,Q|B:R", "8/8/8/2K2k2/4r3/5P2/8/5Q2 w - -", seed_id=s_try)
        if not tb.is_check():
            hb_qr, hm_qr = tb, tm; break
    assert hb_qr is not None
    gid_qr = alloc_gid()
    clean_hubs.extend(make_4mirror_group(gid_qr, hb_qr, hm_qr, seed_base=8290))
    hid_qr = f"{gid_qr}_id"
    f4_qr_hub = fen4(hb_qr)

    q_pairs = []
    q_meta = {}
    for tag, fam, f4 in kqpk_11:
        bx = chess.Board(f4 + " 0 1")
        wp_sq = next(sq for sq, p in bx.piece_map().items() if p.piece_type == chess.PAWN)
        p_from = chess.square(chess.square_file(wp_sq) + 1, chess.square_rank(wp_sq) - 1) # f3->e4 or f5->e6
        # Pick bB (BL) or bR on wp_sq whichever doesn't check wK!
        chosen = None
        for cpt, hid_use, f4_use in ((chess.BISHOP, hid_q, f4_q_hub), (chess.ROOK, hid_qr, f4_qr_hub)):
            by = bx.copy()
            by.turn = chess.WHITE
            by.remove_piece_at(wp_sq)
            by.set_piece_at(p_from, chess.Piece(chess.PAWN, chess.WHITE))
            by.set_piece_at(wp_sq, chess.Piece(cpt, chess.BLACK))
            if by.is_valid() and not by.is_check():
                mv = chess.Move(p_from, wp_sq)
                if mv in by.legal_moves:
                    chosen = (hid_use, f4_use, fen4(by), mv.uci())
                    break
        assert chosen is not None, f"No clean pred for KQPvK {f4}"
        q_pairs.append((tag, chosen[1], chosen[2]))
        q_meta[tag] = (fam, f4, chosen[0], chosen[2], chosen[3])
    st_q = steer_exact_batch(q_pairs, max_nodes=60000)
    assert len(st_q) == 11, f"KQPvK solved {len(st_q)}/11"
    for tag, mvs in st_q.items():
        fam, f4, hid_use, yf4, tail = q_meta[tag]
        gnid = f"N{node_offset}"; node_offset += 1
        all_nodes.append((gnid, hid_use, " ".join(mvs), yf4))
        all_targets.append((tag, fam, f4, gnid, tail))
        solved_fens.add(f4)
    print(f"  Group B (11 KQPvK fresh non-check hub): 11/11 solved!", flush=True)

    # --- Group C1: 4 KBvKP (`B7/...`) with promoted wBa8 behind unmoved bPb7! ---
    kbkp_prom4 = [x for x in rem40 if x[1] == "KBvKP" and x[2].startswith("B7/")]
    assert len(kbkp_prom4) == 4
    gid_ba8 = alloc_gid()
    ba8_recs = build_promoted_wBa8_behind_bPb7_group(gid_ba8)
    clean_hubs.extend(ba8_recs)
    hid_ba8 = f"{gid_ba8}_id"
    f4_ba8 = ba8_recs[0]["fen4"]

    ba8_pairs = []
    ba8_meta = {}
    for tag, fam, f4 in kbkp_prom4:
        bx = chess.Board(f4 + " 0 1")
        bp_sq = next(sq for sq, p in bx.piece_map().items() if p.piece_type == chess.PAWN) # a6 or c6
        by = bx.copy()
        by.turn = chess.BLACK
        by.remove_piece_at(bp_sq)
        by.set_piece_at(chess.B7, chess.Piece(chess.PAWN, chess.BLACK))
        by.set_piece_at(bp_sq, chess.Piece(chess.KNIGHT, chess.WHITE))
        assert by.is_valid()
        mv = chess.Move(chess.B7, bp_sq)
        assert mv in by.legal_moves
        ba8_pairs.append((tag, f4_ba8, fen4(by)))
        ba8_meta[tag] = (fam, f4, fen4(by), mv.uci())
    st_ba8 = steer_exact_batch(ba8_pairs, max_nodes=60000)
    assert len(st_ba8) == 4, f"KBvKP wBa8 solved {len(st_ba8)}/4"
    for tag, mvs in st_ba8.items():
        fam, f4, yf4, tail = ba8_meta[tag]
        gnid = f"N{node_offset}"; node_offset += 1
        all_nodes.append((gnid, hid_ba8, " ".join(mvs), yf4))
        all_targets.append((tag, fam, f4, gnid, tail))
        solved_fens.add(f4)
    print(f"  Group C1 (4 KBvKP promoted wBa8 behind unmoved bPb7): 4/4 solved!", flush=True)

    # --- Group C2: 2 KBvKP (`k7/B7/pK6/...`, `k7/B7/1Kp5/...`) — genuine 6-man double-capture! ---
    kbkp_6man = [x for x in rem40 if x[1] == "KBvKP" and x[2] not in solved_fens]
    assert len(kbkp_6man) == 2
    hb_c2, hm_c2 = None, None
    for s_try in range(8400, 8420):
        tb, tm = build_general_hub("cr0|W:BD,N|B:N,Pb", "kB6/1p6/NK6/1n6/8/8/8/8 b - -", seed_id=s_try)
        if not tb.is_check():
            hb_c2, hm_c2 = tb, tm; break
    assert hb_c2 is not None
    gid_c2 = alloc_gid()
    clean_hubs.extend(make_4mirror_group(gid_c2, hb_c2, hm_c2, seed_base=8430))
    hid_c2 = f"{gid_c2}_id"
    f4_c2_hub = fen4(hb_c2)
    # Open waypoint: bk already on a8, bP on b7, bN on b5, wBD on c7, wK on d5, wN on e4!
    wp_c2 = "k7/1pB5/8/1n1K4/4N3/8/8/8 b - -"
    s_c2_wp = steer_exact_batch([("c2_wp", f4_c2_hub, wp_c2)], max_nodes=80000)
    assert "c2_wp" in s_c2_wp, "Group C2 waypoint failed"
    gnid_c2_wp = f"N{node_offset}"; node_offset += 1
    all_nodes.append((gnid_c2_wp, hid_c2, " ".join(s_c2_wp["c2_wp"]), wp_c2))
    for tag, fam, f4 in kbkp_6man:
        bx = chess.Board(f4 + " 0 1")
        bp_sq = next(sq for sq, p in bx.piece_map().items() if p.color == chess.BLACK and p.piece_type == chess.PAWN)
        bz = chess.Board.empty()
        bz.turn = chess.BLACK
        bz.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
        bz.set_piece_at(chess.B7, chess.Piece(chess.PAWN, chess.BLACK))
        bz.set_piece_at(chess.B5, chess.Piece(chess.KNIGHT, chess.BLACK))
        bz.set_piece_at(chess.B8, chess.Piece(chess.BISHOP, chess.WHITE))
        bz.set_piece_at(chess.B6, chess.Piece(chess.KING, chess.WHITE))
        bz.set_piece_at(bp_sq, chess.Piece(chess.KNIGHT, chess.WHITE))
        assert bz.is_valid() and not bz.is_check()
        s_fin = steer_exact_batch([(f"{tag}_fin", wp_c2, fen4(bz))], max_nodes=80000)
        assert f"{tag}_fin" in s_fin, f"Group C2 final steer failed for {tag}"
        gnid = f"N{node_offset}"; node_offset += 1
        all_nodes.append((gnid, gnid_c2_wp, " ".join(s_fin[f"{tag}_fin"]), fen4(bz)))
        tail = f"b5a7 b8a7 b7{chess.square_name(bp_sq)}"
        all_targets.append((tag, fam, f4, gnid, tail))
        solved_fens.add(f4)
    print(f"  Group C2 (2 KBvKP 6-man double-capture): 2/2 solved!", flush=True)

    # --- Group D: 2 KPvKP (`k7/P1K5/p7/...`, `k1K5/P7/p7/...`) — genuine 6-man double-capture! ---
    kpkp_6man = [x for x in rem40 if x[1] == "KPvKP" and x[2] not in solved_fens]
    assert len(kpkp_6man) == 2
    hb_d, hm_d = None, None
    for s_try in range(8500, 8520):
        tb, tm = build_general_hub("cr0|W:N,Pb|B:N,Pb", "k7/1pK5/NPn5/8/8/8/8/8 b - -", seed_id=s_try)
        if not tb.is_check():
            hb_d, hm_d = tb, tm; break
    assert hb_d is not None
    gid_d = alloc_gid()
    clean_hubs.extend(make_4mirror_group(gid_d, hb_d, hm_d, seed_base=8530))
    hid_d = f"{gid_d}_id"
    f4_d_hub = fen4(hb_d)
    for tag, fam, f4 in kpkp_6man:
        bx = chess.Board(f4 + " 0 1")
        wk = bx.king(chess.WHITE)
        bz = chess.Board.empty()
        bz.turn = chess.BLACK
        bz.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
        bz.set_piece_at(chess.B7, chess.Piece(chess.PAWN, chess.BLACK))
        bz.set_piece_at(chess.C6, chess.Piece(chess.KNIGHT, chess.BLACK))
        bz.set_piece_at(chess.B6, chess.Piece(chess.PAWN, chess.WHITE))
        bz.set_piece_at(chess.A6, chess.Piece(chess.KNIGHT, chess.WHITE))
        bz.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
        assert bz.is_valid() and not bz.is_check()
        s_fin = steer_exact_batch([(f"{tag}_fin", f4_d_hub, fen4(bz))], max_nodes=120000)
        assert f"{tag}_fin" in s_fin, f"Group D steer failed for {tag}"
        gnid = f"N{node_offset}"; node_offset += 1
        all_nodes.append((gnid, hid_d, " ".join(s_fin[f"{tag}_fin"]), fen4(bz)))
        all_targets.append((tag, fam, f4, gnid, "c6a7 b6a7 b7a6"))
        solved_fens.add(f4)
    print(f"  Group D (2 KPvKP 6-man double-capture): 2/2 solved!", flush=True)

    assert len(solved_fens) == 388013 and len(all_targets) == 388013
    assert solved_fens | {u3_fen} == all_canon_fens
    print(f"ALL 388,014 CANONICAL GAP_src SETTLED: 388,013 REACHABLE + 1 GENUINE 3-PLY UNREACHABLE -> 0 UNSETTLED!", flush=True)

    # 4. Save deduplicated clean hubs_5man.jsonl.gz!
    with gzip.open(HUBS_GZ, "wt", encoding="utf-8") as gz:
        for r in clean_hubs:
            gz.write(json.dumps(r) + "\n")

    # 5. 100% INDEPENDENT PYTHON-CHESS 1.11.2 TREE REPLAY!
    t_rep = time.perf_counter()
    print(f"\n=== 100% Independent python-chess 1.11.2 Replay ({len(clean_hubs)} hubs, {len(all_nodes):,d} nodes, {len(all_targets):,d} targets) ===", flush=True)
    hub_boards = {}
    hub_uci = {}
    group_map = {}
    for r in clean_hubs:
        b = chess.Board()
        assert replay_fast_moves(b, r["uci"]), f"Hub illegal: {r['hub_id']}"
        assert b.is_valid() and fen4(b) == r["fen4"], f"Hub fen mismatch: {r['hub_id']}"
        assert r["hub_id"] not in hub_boards, f"Duplicate hub_id {r['hub_id']}!"
        hub_boards[r["hub_id"]] = b
        hub_uci[r["hub_id"]] = r["uci"]
        if "mirror_group" in r:
            group_map.setdefault(r["mirror_group"], {})[r["sym"]] = r["fen4"]
    for gid, sm in group_map.items():
        b_id = chess.Board(sm["id"] + " 0 1")
        assert sm["psi"] == fen4(apply_psi_board(b_id)), f"Psi hub mismatch {gid}"
        assert sm["phi"] == fen4(apply_phi_board(b_id)), f"Phi hub mismatch {gid}"
        assert sm["psiphi"] == fen4(apply_psi_board(apply_phi_board(b_id))), f"PsiPhi hub mismatch {gid}"
    print(f"  Hubs from S_0 PASS: {len(hub_boards)} unique hubs ({len(group_map)} exact 4-mirror NC hub groups verified!)", flush=True)

    refcnt = Counter()
    node_parent = {}
    node_uci = {}
    for nid, par, uci, nf4 in all_nodes:
        refcnt[par] += 1
        node_parent[nid] = par
        node_uci[nid] = uci
    targets_by_node = {}
    for tag, fam, f4, nid, tail in all_targets:
        refcnt[nid] += 1
        targets_by_node.setdefault(nid, []).append((tag, fam, f4, tail))

    live_boards = dict(hub_boards)
    nodes_ok = targets_ok = total_plies = 0

    def check_targets_for(nid: str, b_node: chess.Board):
        nonlocal targets_ok, total_plies
        tlist = targets_by_node.get(nid)
        if not tlist: return
        for tag, fam, f4, tail in tlist:
            mvs = tail.split()
            bt = b_node.copy(stack=False)
            assert replay_fast_moves(bt, mvs), f"Target tail illegal: {tag} {tail}"
            assert fen4(bt) == f4, f"Target FEN mismatch: {tag} got {fen4(bt)} != {f4}"
            targets_ok += 1
            total_plies += len(mvs)

    for hid, hb in list(hub_boards.items()):
        check_targets_for(hid, hb)

    for idx_n, (nid, par, uci, nf4) in enumerate(all_nodes, 1):
        b = live_boards[par].copy(stack=False)
        mvs = uci.split() if uci else []
        assert replay_fast_moves(b, mvs), f"Tree edge illegal: {nid} <- {par} ({uci})"
        assert fen4(b) == nf4, f"Node FEN mismatch: {nid}"
        nodes_ok += 1
        total_plies += len(mvs)
        check_targets_for(nid, b)
        refcnt[par] -= 1
        if refcnt[par] == 0 and par.startswith("N"):
            del live_boards[par]
        if refcnt[nid] > len(targets_by_node.get(nid, ())):
            live_boards[nid] = b
        if idx_n % 100000 == 0:
            print(f"    Tree replay progress: {idx_n:,d}/{len(all_nodes):,d} nodes ({time.perf_counter()-t_rep:.1f}s)", flush=True)

    assert nodes_ok == len(all_nodes) and targets_ok == len(all_targets)
    print(f"  100% Tree Replay PASS: {nodes_ok:,d} nodes + {targets_ok:,d} targets ({total_plies:,d} plies) in {time.perf_counter()-t_rep:.2f}s!", flush=True)

    # Full end-to-end from-S_0 replay of 2,000 random targets (500 x ALL 4 mirrors {id,Psi,Phi,PsiPhi})!
    t_s0 = time.perf_counter()
    rng = random.Random(20261206)
    sample_t = rng.sample(all_targets, 500) + all_targets[-40:]  # include ALL 40 Tier-3 tail targets!
    full_s0_ok = 0
    for tag, fam, f4, nid, tail in sample_t:
        chain_mvs = []
        cur = nid
        while cur.startswith("N"):
            u = node_uci[cur]
            if u: chain_mvs.append(u.split())
            cur = node_parent[cur]
        chain_mvs.reverse()
        flat_path = [m for seg in chain_mvs for m in seg] + tail.split()
        assert cur.endswith("_id")
        base_g = cur[:-3]
        b0 = chess.Board(f4 + " 0 1")
        for sname, do_psi, do_phi, b_exp in (
            ("id", False, False, b0),
            ("psi", True, False, apply_psi_board(b0)),
            ("phi", False, True, apply_phi_board(b0)),
            ("psiphi", True, True, apply_psi_board(apply_phi_board(b0))),
        ):
            full_uci = hub_uci[f"{base_g}_{sname}"] + [transform_uci(u, do_psi, do_phi) for u in flat_path]
            assert replay_verify(full_uci, fen4(b_exp)), f"Full S_0 mirror replay FAIL: {tag} {sname}"
            full_s0_ok += 1
    print(f"  Full from-S_0 4-mirror replay PASS: {full_s0_ok:,d} complete games ({len(sample_t)} x 4 mirrors, incl. ALL 40 Tier-3 tail targets!) in {time.perf_counter()-t_s0:.2f}s!", flush=True)

    # 6. Write final gzipped proof tree + certified list!
    with gzip.open(OUT_NODES_GZ, "wt", encoding="utf-8") as gz:
        gz.write("node_id\tparent_id\tuci\tnode_fen4\n")
        for nid, par, uci, nf4 in all_nodes:
            gz.write(f"{nid}\t{par}\t{uci}\t{nf4}\n")
    with gzip.open(OUT_TARGETS_GZ, "wt", encoding="utf-8") as gz:
        gz.write("tag\tfam\ttarget_fen4\tnode_id\ttail_uci\n")
        for tag, fam, f4, nid, tail in all_targets:
            gz.write(f"{tag}\t{fam}\t{f4}\t{nid}\t{tail}\n")
    with open(OUT_CERT_LIST, "w", encoding="utf-8") as out:
        for f4 in sorted(solved_fens):
            out.write(f4 + "\n")
    print(f"SAVED {OUT_NODES_GZ}, {OUT_TARGETS_GZ}, {OUT_CERT_LIST} in {time.perf_counter()-t0:.2f}s total!", flush=True)


if __name__ == "__main__":
    main()
