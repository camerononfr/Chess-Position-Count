#!/usr/bin/env python3
"""
V-Q Clean-Room Mission B — Layer 2: Independent 100% Proof-Game & Suffix Replayer (python-chess 1.11.2).
Built strictly from first principles.

Enforces:
  1. STRICT null-move rejection: rejects '--', 'Z0', '0000', '@@@@', empty tokens, and mv == chess.Move.null() (C25/V-M).
  2. Exact move legality at every ply: mv in board.legal_moves.
  3. Exact 4-field FEN match: board.fen(en_passant='legal') == board.fen(en_passant='xfen') (first 4 fields) == claimed FEN.
  4. board.is_valid() == True at every target.
  5. Replays 100% of seeds, castling seeds, 5-man hubs from S_0; replays 100% of GAP_src suffixes from cached replayed
     hub boards; AND independently replays full-from-S_0 (hub_moves + suffix_moves) for 1,000 random GAP_src entries
     (or 100% if |GAP_src| <= 10,000)!
  6. Exports ONLY independently verified target FENs to --out-verified-seeds for Layer 3 clean-room Arch A BFS.
"""
import argparse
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

FORBIDDEN_NULL_TOKENS = {"--", "Z0", "z0", "0000", "@@@@", "null", "NULL", "pass"}


def parse_strict_uci(tok: str) -> chess.Move:
    if not tok or tok in FORBIDDEN_NULL_TOKENS:
        raise ValueError(f"Forbidden null/empty move token: {tok!r}")
    mv = chess.Move.from_uci(tok)
    if mv == chess.Move.null() or mv.from_square == mv.to_square:
        raise ValueError(f"Parsed null move from token: {tok!r}")
    return mv


def fen4_strict(board: chess.Board) -> str:
    f_legal = " ".join(board.fen(en_passant="legal").split()[:4])
    f_xfen = " ".join(board.fen(en_passant="xfen").split()[:4])
    if f_legal != f_xfen:
        raise ValueError(f"en_passant legal vs xfen mismatch: {f_legal!r} vs {f_xfen!r}")
    return f_legal


def replay_moves_strict(start_board: chess.Board, uci_moves, expected_fen4: str | None = None) -> chess.Board:
    b = start_board.copy(stack=False)
    if isinstance(uci_moves, str):
        toks = uci_moves.split()
    else:
        toks = list(uci_moves)
    for ply_i, tok in enumerate(toks, 1):
        mv = parse_strict_uci(tok)
        if not b.is_legal(mv):
            raise ValueError(f"Illegal move at ply {ply_i}: {tok} on {b.fen()}")
        b.push(mv)
    if not b.is_valid():
        raise ValueError(f"Final board not valid: {b.fen()}")
    got4 = fen4_strict(b)
    if expected_fen4 is not None:
        exp4 = " ".join(expected_fen4.split()[:4])
        if got4 != exp4:
            raise ValueError(f"FEN4 mismatch: got {got4!r}, expected {exp4!r}")
    return b


def open_text_maybe_gz(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def extract_moves_field(rec: dict):
    for k in ("moves", "uci", "moves_uci", "game", "pgn_uci"):
        if k in rec and rec[k] is not None:
            return rec[k]
    raise KeyError(f"No moves field in record keys={list(rec.keys())}")


def extract_suffix_field(rec: dict):
    for k in ("suffix", "suffix_uci", "suffix_moves", "moves", "uci"):
        if k in rec and rec[k] is not None:
            m = rec[k]
            toks = m.split() if isinstance(m, str) else list(m)
            for lk in ("last_mv", "last_move", "cap_move"):
                if lk in rec and rec[lk]:
                    toks = toks + [rec[lk]]
            return toks
    raise KeyError(f"No suffix field in record keys={list(rec.keys())}")


def extract_fen_field(rec: dict):
    for k in ("fen", "fen4", "target_fen", "target"):
        if k in rec and rec[k]:
            return " ".join(str(rec[k]).split()[:4])
    raise KeyError(f"No FEN field in record keys={list(rec.keys())}")


def self_test():
    # Ensure null moves are strictly rejected!
    s0 = chess.Board()
    for bad in ("--", "Z0", "0000", "@@@@"):
        rejected = False
        try:
            replay_moves_strict(s0, [bad])
        except ValueError:
            rejected = True
        assert rejected, f"Failed to reject null move {bad!r}!"
    # Valid short game check
    b = replay_moves_strict(s0, ["e2e4", "e7e5", "g1f3"], "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq -")
    assert fen4_strict(b) == "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq -"
    print("Layer 2 replayer self-test PASS (all null-move tokens strictly rejected).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--seeds", type=str, nargs="*", default=[], help="JSONL(.gz) files of full seed games from S_0")
    ap.add_argument("--hubs", type=str, nargs="*", default=[], help="JSONL(.gz) files of full 5-man hub games from S_0")
    ap.add_argument("--gap-certs", type=str, nargs="*", default=[], help="JSONL(.gz) files of GAP_src suffix/full certificates")
    ap.add_argument("--out-verified-seeds", type=str, help="Output file of independently verified target FENs for Layer 3")
    ap.add_argument("--full-s0-sample", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026120622)
    args = ap.parse_args()

    if args.self_test:
        self_test()
        return

    t0 = time.perf_counter()
    s0 = chess.Board()
    verified_targets = []
    verified_set = set()
    hub_boards = {}  # hub_id -> (Board, moves_list)
    stats = {
        "seeds_replayed": 0, "seeds_plies": 0,
        "hubs_replayed": 0, "hubs_plies": 0,
        "gap_suffix_replayed": 0, "gap_full_replayed": 0, "gap_plies": 0,
        "gap_s0_spotcheck": 0, "failures": 0,
    }

    # 1. Replay 100% of full seed games from S_0
    for sp in args.seeds:
        p = Path(sp)
        with open_text_maybe_gz(p) as fh:
            for ln_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                exp_fen = extract_fen_field(rec)
                mvs = extract_moves_field(rec)
                toks = mvs.split() if isinstance(mvs, str) else list(mvs)
                b = replay_moves_strict(s0, toks, exp_fen)
                f4 = fen4_strict(b)
                stats["seeds_replayed"] += 1
                stats["seeds_plies"] += len(toks)
                if f4 not in verified_set:
                    verified_set.add(f4)
                    verified_targets.append(f4)

    # 2. Replay 100% of 5-man hub games from S_0
    for hp in args.hubs:
        p = Path(hp)
        with open_text_maybe_gz(p) as fh:
            for ln_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                hid = rec.get("hub_id", rec.get("id", rec.get("tag")))
                if hid is None:
                    raise KeyError(f"Hub record missing hub_id/id/tag at {p}:{ln_no}")
                exp_fen = extract_fen_field(rec)
                mvs = extract_moves_field(rec)
                toks = mvs.split() if isinstance(mvs, str) else list(mvs)
                b = replay_moves_strict(s0, toks, exp_fen)
                hub_boards[str(hid)] = (b, toks)
                stats["hubs_replayed"] += 1
                stats["hubs_plies"] += len(toks)

    # 3. Replay 100% of GAP_src certificates (either suffix from cached hub or full from S_0)
    suffix_records_for_s0_check = []
    for gp in args.gap_certs:
        p = Path(gp)
        with open_text_maybe_gz(p) as fh:
            for ln_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                exp_fen = extract_fen_field(rec)
                hid = rec.get("hub_id")
                if hid is not None and str(hid) != "":
                    if str(hid) not in hub_boards:
                        raise KeyError(f"Unknown hub_id {hid!r} in {p}:{ln_no}")
                    hb, h_toks = hub_boards[str(hid)]
                    s_toks = extract_suffix_field(rec)
                    b = replay_moves_strict(hb, s_toks, exp_fen)
                    stats["gap_suffix_replayed"] += 1
                    stats["gap_plies"] += len(s_toks)
                    suffix_records_for_s0_check.append((h_toks, s_toks, exp_fen))
                else:
                    # Full proof game from S_0
                    mvs = extract_moves_field(rec)
                    toks = mvs.split() if isinstance(mvs, str) else list(mvs)
                    b = replay_moves_strict(s0, toks, exp_fen)
                    stats["gap_full_replayed"] += 1
                    stats["gap_plies"] += len(toks)
                f4 = fen4_strict(b)
                if f4 not in verified_set:
                    verified_set.add(f4)
                    verified_targets.append(f4)

    # 4. Full from-S_0 replay of 1,000 random GAP_src entries (or 100% if <= 10,000!)
    if suffix_records_for_s0_check:
        if len(suffix_records_for_s0_check) <= 10_000:
            check_list = suffix_records_for_s0_check
        else:
            rng = random.Random(args.seed)
            check_list = rng.sample(suffix_records_for_s0_check, args.full_s0_sample)
        for h_toks, s_toks, exp_fen in check_list:
            replay_moves_strict(s0, h_toks + s_toks, exp_fen)
            stats["gap_s0_spotcheck"] += 1

    if args.out_verified_seeds:
        outp = Path(args.out_verified_seeds)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text("\n".join(verified_targets) + "\n", encoding="utf-8")

    dt = time.perf_counter() - t0
    print("=== V-Q Layer 2: 100% Independent python-chess Proof-Game & Suffix Replay ===")
    for k, v in stats.items():
        print(f"  {k:<22s}: {v:,}")
    print(f"  unique_verified_fens  : {len(verified_targets):,}")
    print(f"  elapsed_s             : {dt:.2f}")
    print("LAYER 2 VERDICT: PASS (0 null moves, 0 illegal plies, 0 FEN mismatches)")


if __name__ == "__main__":
    main()
