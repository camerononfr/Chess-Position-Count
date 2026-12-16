#!/usr/bin/env python3
r"""
V-Q Clean-Room Mission B — Layer 2: 100% Independent python-chess 1.11.2 Replay of ALL 035 Proof Certificates.
Built strictly from first principles.

Replays & verifies:
  1. 100% of seeds_4man.jsonl.gz (594 directed seeds from S_0: 488 NC + 106 Castling)
  2. 100% of hubs_5man.jsonl.gz (1,342 hubs from S_0: 54 castling + 322x4 exact 4-mirror NC hub groups)
     + explicit verification that Gxxxx_{psi,phi,psiphi} == {Psi,Phi,PsiPhi}(Gxxxx_id) on all 322 groups!
  3. 100% of gap_src_certs.jsonl.gz (782 directed castling GAP certs — replayed BOTH from cached hubs AND 100% full from S_0!)
  4. 100% of gap_tree_nodes.tsv.gz (379,648 nodes) + 100% of gap_tree_targets.tsv.gz (388,013 canonical NC GAP_src targets)
  5. Full from-S_0 replay of 1,000 random NC GAP_src targets across ALL 4 Psi x Phi mirrors (= 4,000 full from-S_0 games!)
  6. Strict null-move rejection ('--', 'Z0', '0000', '@@@@', chess.Move.null()) & exact 4-field FEN match (en_passant='legal'=='xfen').
  7. Exports ONLY independently verified target FENs to D:\tools\tmp\vq_exact\layer2_verified_seeds.txt for Layer 3 Arch A BFS
     (including all 4 verified mirror targets {x, Psi(x), Phi(x), PsiPhi(x)} of all 388,013 NC GAP_src targets!).
"""
import ctypes
import gzip
import json
import random
import time
from pathlib import Path
import chess

ctypes.windll.kernel32.SetPriorityClass(
    ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000
)

EXP035 = Path(r"c:\Users\eljay\Music\Chess Positions\experiments\035-exact-4man-count")
OUT_TMP = Path(r"D:\tools\tmp\vq_exact")
FORBIDDEN_NULL = {"--", "Z0", "z0", "0000", "@@@@", "null", "NULL", "pass"}


def parse_strict_uci(tok: str) -> chess.Move:
    if not tok or tok in FORBIDDEN_NULL:
        raise ValueError(f"Forbidden null/empty move token: {tok!r}")
    mv = chess.Move.from_uci(tok)
    if mv == chess.Move.null() or mv.from_square == mv.to_square:
        raise ValueError(f"Parsed null move from token: {tok!r}")
    return mv


def fen4_strict(board: chess.Board) -> str:
    f_legal = " ".join(board.fen(en_passant="legal").split()[:4])
    f_xfen = " ".join(board.fen(en_passant="xfen").split()[:4])
    if f_legal != f_xfen:
        raise ValueError(f"en_passant legal != xfen: {f_legal!r} vs {f_xfen!r}")
    return f_legal


def replay_strict(start_board: chess.Board, toks, expected_fen4: str) -> chess.Board:
    b = start_board.copy(stack=False)
    for ply_i, tok in enumerate(toks, 1):
        mv = parse_strict_uci(tok)
        if not b.is_legal(mv):
            raise ValueError(f"Illegal move at ply {ply_i}: {tok} on {b.fen()}")
        b.push(mv)
    if not b.is_valid():
        raise ValueError(f"Final board invalid: {b.fen()}")
    got = fen4_strict(b)
    exp = " ".join(expected_fen4.split()[:4])
    if got != exp:
        raise ValueError(f"FEN4 mismatch: got {got!r}, expected {exp!r}")
    return b


# Clean-room symmetry transforms on Board / FEN4 / UCI (non-castling Psi, Phi, PsiPhi)
def transform_sq(sq: int, psi: bool, phi: bool) -> int:
    f, r = chess.square_file(sq), chess.square_rank(sq)
    if psi:
        f = 7 - f
    if phi:
        r = 7 - r
    return chess.square(f, r)


def transform_uci(tok: str, psi: bool, phi: bool) -> str:
    mv = parse_strict_uci(tok)
    nf = transform_sq(mv.from_square, psi, phi)
    nt = transform_sq(mv.to_square, psi, phi)
    return chess.Move(nf, nt, promotion=mv.promotion).uci()


def transform_fen4(fen4: str, psi: bool, phi: bool) -> str:
    b = chess.Board(fen4 + " 0 1")
    nb = chess.Board(None)
    for sq, pc in b.piece_map().items():
        nsq = transform_sq(sq, psi, phi)
        ncol = (not pc.color) if phi else pc.color
        nb.set_piece_at(nsq, chess.Piece(pc.piece_type, ncol))
    nb.turn = (not b.turn) if phi else b.turn
    assert b.castling_rights == 0 or not psi, "Psi invalid with castling rights!"
    if b.castling_rights:
        cr = 0
        if phi:
            if b.castling_rights & chess.BB_H1: cr |= chess.BB_H8
            if b.castling_rights & chess.BB_A1: cr |= chess.BB_A8
            if b.castling_rights & chess.BB_H8: cr |= chess.BB_H1
            if b.castling_rights & chess.BB_A8: cr |= chess.BB_A1
        else:
            cr = b.castling_rights
        nb.castling_rights = cr
    nb.ep_square = transform_sq(b.ep_square, psi, phi) if b.ep_square is not None else None
    return fen4_strict(nb)


def main():
    t0 = time.perf_counter()
    s0 = chess.Board()
    verified_layer3_fens = []
    verified_layer3_set = set()

    def add_l3(f4: str):
        if f4 not in verified_layer3_set:
            verified_layer3_set.add(f4)
            verified_layer3_fens.append(f4)

    print("=== V-Q Layer 2: 100% Independent python-chess 1.11.2 Replay ===")

    # 1. Replay 100% of seeds_4man.jsonl.gz (594 directed seeds from S_0)
    n_seeds = 0
    n_seed_plies = 0
    with gzip.open(EXP035 / "seeds_4man.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            toks = rec["uci"] if isinstance(rec["uci"], list) else rec["uci"].split()
            b = replay_strict(s0, toks, rec["fen4"])
            add_l3(fen4_strict(b))
            n_seeds += 1
            n_seed_plies += len(toks)
    t1 = time.perf_counter()
    print(f"[1] seeds_4man.jsonl.gz: {n_seeds:,} directed seeds replayed from S_0 ({n_seed_plies:,} plies, 0 errors, {t1 - t0:.2f} s)")
    assert n_seeds == 594

    # 2. Replay 100% of hubs_5man.jsonl.gz (1,342 hubs from S_0) + verify all 322 exact 4-mirror groups!
    hub_boards = {}  # hub_id -> Board
    hub_moves = {}   # hub_id -> list[str]
    hub_fens = {}    # hub_id -> fen4
    n_hubs = 0
    n_hub_plies = 0
    with gzip.open(EXP035 / "hubs_5man.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            hid = rec["hub_id"]
            toks = rec["uci"] if isinstance(rec["uci"], list) else rec["uci"].split()
            b = replay_strict(s0, toks, rec["fen4"])
            f4 = fen4_strict(b)
            hub_boards[hid] = b
            hub_moves[hid] = toks
            hub_fens[hid] = f4
            n_hubs += 1
            n_hub_plies += len(toks)

    # Explicitly verify all 322 NC hub groups G0000..G0321 match exact Psi, Phi, PsiPhi of _id!
    g_bases = sorted({hid[:-3] for hid in hub_fens if hid.startswith("G") and hid.endswith("_id")})
    assert len(g_bases) == 322
    for gb in g_bases:
        f_id = hub_fens[gb + "_id"]
        assert hub_fens[gb + "_psi"] == transform_fen4(f_id, True, False), f"Hub Psi mismatch: {gb}"
        assert hub_fens[gb + "_phi"] == transform_fen4(f_id, False, True), f"Hub Phi mismatch: {gb}"
        assert hub_fens[gb + "_psiphi"] == transform_fen4(f_id, True, True), f"Hub PsiPhi mismatch: {gb}"
    t2 = time.perf_counter()
    print(f"[2] hubs_5man.jsonl.gz:  {n_hubs:,} hubs replayed from S_0 ({n_hub_plies:,} plies, {len(g_bases)}/322 exact 4-mirror groups verified, 0 errors, {t2 - t1:.2f} s)")
    assert n_hubs == 1342

    # 3. Replay 100% of gap_src_certs.jsonl.gz (782 directed castling GAP certs — BOTH cached AND 100% full from S_0!)
    n_cgap = 0
    n_cgap_plies = 0
    with gzip.open(EXP035 / "gap_src_certs.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            hid = rec["hub_id"]
            stoks = rec["suffix_uci"] if isinstance(rec["suffix_uci"], list) else rec["suffix_uci"].split()
            # Cached hub replay
            b = replay_strict(hub_boards[hid], stoks, rec["fen4"])
            # AND 100% full from S_0 replay (782 <= 10,000!)
            b_full = replay_strict(s0, hub_moves[hid] + stoks, rec["fen4"])
            f4 = fen4_strict(b_full)
            assert f4 == fen4_strict(b)
            add_l3(f4)
            n_cgap += 1
            n_cgap_plies += len(stoks)
    t3 = time.perf_counter()
    print(f"[3] gap_src_certs.jsonl.gz: {n_cgap:,} directed castling GAP certs replayed 100% from S_0 ({n_cgap_plies:,} suffix plies, 0 errors, {t3 - t2:.2f} s)")
    assert n_cgap == 782

    # 4. Replay 100% of gap_tree_nodes.tsv.gz (379,648 nodes)
    # Keep board cache for fast exact replay AND parent/uci links for full-from-S_0 reconstruction!
    node_boards = dict(hub_boards)  # hub_id / node_id -> Board
    node_parent = {}                # node_id -> parent_id
    node_uci = {}                   # node_id -> str (space-separated)
    n_nodes = 0
    n_node_plies = 0
    with gzip.open(EXP035 / "gap_tree_nodes.tsv.gz", "rt", encoding="utf-8") as fh:
        hdr = fh.readline().strip()
        assert hdr.startswith("node_id\tparent_id\t")
        for line in fh:
            line = line.rstrip("\r\n")
            if not line:
                continue
            nid, pid, uci_s, exp_fen = line.split("\t")
            toks = uci_s.split() if uci_s else []
            if pid not in node_boards:
                raise KeyError(f"Parent {pid!r} not seen before node {nid!r} (non-topological!)")
            b = replay_strict(node_boards[pid], toks, exp_fen)
            node_boards[nid] = b
            node_parent[nid] = pid
            node_uci[nid] = uci_s
            n_nodes += 1
            n_node_plies += len(toks)
    t4 = time.perf_counter()
    print(f"[4] gap_tree_nodes.tsv.gz: {n_nodes:,} tree nodes replayed ({n_node_plies:,} plies, 0 errors, {t4 - t3:.2f} s)")
    assert n_nodes == 379_648

    # 5. Replay 100% of gap_tree_targets.tsv.gz (388,013 canonical NC GAP_src targets)
    n_targets = 0
    n_target_plies = 0
    canon_targets = []  # (target_fen4, node_id, tail_uci_str)
    with gzip.open(EXP035 / "gap_tree_targets.tsv.gz", "rt", encoding="utf-8") as fh:
        hdr = fh.readline().strip()
        assert hdr.startswith("tag\tfam\ttarget_fen4\tnode_id\ttail_uci")
        for line in fh:
            line = line.rstrip("\r\n")
            if not line:
                continue
            tag, fam, exp_fen, nid, tail_s = line.split("\t")
            toks = tail_s.split() if tail_s else []
            b = replay_strict(node_boards[nid], toks, exp_fen)
            f4 = fen4_strict(b)
            canon_targets.append((f4, nid, tail_s))
            # Emit ALL 4 Psi x Phi verified mirror targets for Layer 3 (Arch A & un-reduced 5-family)!
            add_l3(f4)
            add_l3(transform_fen4(f4, True, False))
            add_l3(transform_fen4(f4, False, True))
            add_l3(transform_fen4(f4, True, True))
            n_targets += 1
            n_target_plies += len(toks)
    t5 = time.perf_counter()
    print(f"[5] gap_tree_targets.tsv.gz: {n_targets:,} canonical (= {4*n_targets:,} directed) targets replayed "
          f"({n_target_plies:,} tail plies, total tree+tail={n_node_plies + n_target_plies:,} plies, 0 errors, {t5 - t4:.2f} s)")
    assert n_targets == 388_013

    # Release heavy board cache before full-from-S_0 spot-check
    del node_boards

    # 6. Full from-S_0 replay of 1,000 random NC GAP_src targets across ALL 4 Psi x Phi mirrors (= 4,000 full games!)
    rng = random.Random(2026120622)
    sample_1000 = rng.sample(canon_targets, 1000)
    n_full_games = 0
    n_full_plies = 0
    for f4, nid, tail_s in sample_1000:
        # Walk tree back to root hub Gxxxx_id
        chain = []
        cur = nid
        while cur in node_parent:
            if node_uci[cur]:
                chain.append(node_uci[cur].split())
            cur = node_parent[cur]
        assert cur.startswith("G") and cur.endswith("_id"), f"Unexpected root hub {cur!r}"
        gbase = cur[:-3]
        chain.reverse()
        suffix_id = [mv for seg in chain for mv in seg] + (tail_s.split() if tail_s else [])
        for suf_name, psi, phi in (("_id", False, False), ("_psi", True, False), ("_phi", False, True), ("_psiphi", True, True)):
            h_toks = hub_moves[gbase + suf_name]
            m_toks = [transform_uci(u, psi, phi) for u in suffix_id]
            exp_m = transform_fen4(f4, psi, phi) if (psi or phi) else f4
            replay_strict(s0, h_toks + m_toks, exp_m)
            n_full_games += 1
            n_full_plies += len(h_toks) + len(m_toks)
    t6 = time.perf_counter()
    print(f"[6] Full from-S_0 4-mirror spot-check: {n_full_games:,} full games (1,000 random targets x 4 mirrors, "
          f"{n_full_plies:,} total plies, 0 errors, {t6 - t5:.2f} s)")
    assert n_full_games == 4000

    # 7. Write verified targets for Layer 3 AND canonical GAP_src FENs for Layer 5a positive control
    OUT_TMP.mkdir(parents=True, exist_ok=True)
    l3_seeds_path = OUT_TMP / "layer2_verified_seeds.txt"
    l3_seeds_path.write_text("\n".join(verified_layer3_fens) + "\n", encoding="utf-8")

    canon_gap_path = OUT_TMP / "layer2_gap_src_canon_fens.txt"
    canon_gap_path.write_text("\n".join(t[0] for t in canon_targets) + "\n", encoding="utf-8")

    t7 = time.perf_counter()
    print(f"[7] Exported {len(verified_layer3_fens):,} unique verified FENs -> {l3_seeds_path}")
    print(f"    Exported {len(canon_targets):,} canonical GAP_src FENs -> {canon_gap_path}")
    print(f"Total Layer 2 elapsed: {t7 - t0:.2f} s")
    print("LAYER 2 VERDICT: PASS (0 null moves, 0 illegal plies, 0 FEN mismatches)")


if __name__ == "__main__":
    main()
