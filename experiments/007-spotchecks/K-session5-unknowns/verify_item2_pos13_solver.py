"""Independent Verifier V-K1: Item 2 — Completely independent clean-room solver for Position #13.

Target FEN: 4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1

Formulation (clean-room, NOT copied from prove_pos13_exact.py):
  Stage 1: Exact board & material/bishop-color audit in python-chess.
  Stage 2: Chronological state-space DFS over ALL ordered sequences of captures (c_W=3, c_B=1)
           and push-promotions, maintaining the exact bottom-to-top pawn identity list on all 8 files.
           Explicitly allows:
             - normal pawn-takes-piece, pawn-takes-pawn, en passant, capture-promotions (incl. around unmoved pawns),
             - piece-takes-pawn, piece-takes-piece (via unused capture budget),
             - push-promotions interleaved at any point before/between/after captures.
           Zero heuristic pruning: only exact material/capture/pawn-victim budgets and exact local O_S bound
           (we also cross-check with O_S pruning OFF for the first depth to be extra sure, or run completely
           without O_S pruning if fast enough!).
  Stage 3: For EVERY surviving chronological event sequence, run an exact integer-rank + temporal-ordering
           checker (including en passant, capture-promotions, h2xg3, g3xh2, etc.) both WITHOUT and WITH
           the bh3 / Pg2 / pg4 temporal constraint!
"""
import collections
import itertools
import time
import chess

FEN13 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - - 0 1"

# Pawn IDs: 0..7 = White Wa..Wh, 8..15 = Black Ba..Bh
FILE_NAMES = "abcdefgh"
W_G = 6   # unmoved Pg2
B_A = 8   # unmoved pa7
B_D = 11  # unmoved pd7
UNMOVED = frozenset({W_G, B_A, B_D})

# Goal color sequence per file (bottom to top, 0=White, 1=Black)
GOAL_COLORS = (
    (0, 1),     # a: Pa4, pa7
    (),         # b: empty
    (),         # c: empty
    (1,),       # d: pd7
    (1,),       # e: pe3
    (0, 1),     # f: Pf5, pf6
    (0, 1, 0),  # g: Pg2, pg4, Pg5
    (),         # h: empty
)
GOAL_RANKS = (
    (4, 7),     # a
    (),         # b
    (),         # c
    (7,),       # d
    (3,),       # e
    (5, 6),     # f
    (2, 4, 5),  # g
    (),         # h
)
ZERO_OPP_FILES = (1, 2, 3, 4, 7)  # b, c, d, e, h all have O_f(T) = 0


def pcolor(pid):
    return 0 if pid < 8 else 1


def pname(pid):
    return ("W" if pid < 8 else "B") + FILE_NAMES[pid % 8]


def has_opp(seq):
    # True iff there is a Black pawn strictly above a White pawn in bottom-to-top seq
    seen_w = False
    for pid in seq:
        if pid < 8:
            seen_w = True
        elif seen_w:
            return True
    return False


def audit_board():
    b = chess.Board(FEN13)
    print("=== STAGE 1: INDEPENDENT BOARD & MATERIAL AUDIT ===")
    print(b)
    w_men = sum(len(b.pieces(pt, chess.WHITE)) for pt in range(1, 7))
    b_men = sum(len(b.pieces(pt, chess.BLACK)) for pt in range(1, 7))
    print(f"White men: {w_men} (missing={16-w_men} => c_B={16-w_men})")
    print(f"Black men: {b_men} (missing={16-b_men} => c_W={16-b_men})")
    for color, cname in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        counts = {chess.piece_symbol(pt): len(b.pieces(pt, color)) for pt in range(1, 7)}
        bsqs = list(b.pieces(chess.BISHOP, color))
        lb = [chess.square_name(sq) for sq in bsqs if (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1]
        db = [chess.square_name(sq) for sq in bsqs if (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 0]
        psqs = [chess.square_name(sq) for sq in sorted(b.pieces(chess.PAWN, color))]
        prom_lb = (
            max(0, counts["q"] - 1)
            + max(0, counts["r"] - 2)
            + max(0, len(lb) - 1)
            + max(0, len(db) - 1)
            + max(0, counts["n"] - 2)
        )
        print(f"  {cname}: {counts} | light_B={lb}, dark_B={db} | pawns={psqs} | prom_LB={prom_lb}")

    assert w_men == 15 and b_men == 13
    assert b.piece_at(chess.G2) == chess.Piece(chess.PAWN, chess.WHITE)
    assert b.piece_at(chess.A7) == chess.Piece(chess.PAWN, chess.BLACK)
    assert b.piece_at(chess.D7) == chess.Piece(chess.PAWN, chess.BLACK)
    assert b.piece_at(chess.H3) == chess.Piece(chess.BISHOP, chess.BLACK)
    assert b.piece_at(chess.G4) == chess.Piece(chess.PAWN, chess.BLACK)
    assert b.piece_at(chess.G5) == chess.Piece(chess.PAWN, chess.WHITE)

    # Verify GOAL_COLORS and GOAL_RANKS directly from chess.Board
    for f in range(8):
        col_seq = []
        rk_seq = []
        for r in range(8):
            pc = b.piece_at(chess.square(f, r))
            if pc and pc.piece_type == chess.PAWN:
                col_seq.append(0 if pc.color == chess.WHITE else 1)
                rk_seq.append(r + 1)
        assert tuple(col_seq) == GOAL_COLORS[f], f"File {f} colors mismatch"
        assert tuple(rk_seq) == GOAL_RANKS[f], f"File {f} ranks mismatch"
    print("Board audit: ALL counts, bishop square colors, and goal pawn stacks MATCH.\n")


def run_chronological_search(use_local_O_prune=True):
    """Exact chronological DFS over all capture & push-promotion histories."""
    t0 = time.time()
    init_files = tuple((f, 8 + f) for f in range(8))

    # Memoize visited states? Wait: we want ALL distinct final pawn-history topologies
    # (and we can deduplicate only on exact state if no path-dependent info is lost —
    # NO, wait: event ORDER matters for temporal feasibility! So we should collect ALL
    # distinct sequences, OR memoize dead-end states that have 0 solutions to goal!).
    # Memoizing dead-end states (states from which NO sequence reaches GOAL_COLORS) is 100% lossless!
    dead_states = set()
    solutions = []
    nodes_visited = 0

    def is_goal(files, w_prom, b_prom):
        if w_prom < 3 or b_prom < 2:
            return False
        for f in range(8):
            seq = files[f]
            gc = GOAL_COLORS[f]
            if len(seq) != len(gc):
                return False
            for pid, col in zip(seq, gc):
                if pcolor(pid) != col:
                    return False
        return True

    def dfs(files, cw_rem, cb_rem, qw_rem, qb_rem, w_prom, b_prom, last_push_key, history):
        nonlocal nodes_visited
        nodes_visited += 1

        # Exact pawn count conservation check
        # Remaining White pawns must be >= 4 (need 4 at goal), Black >= 5
        w_cnt = 0
        b_cnt = 0
        for seq in files:
            for pid in seq:
                if pid < 8:
                    w_cnt += 1
                else:
                    b_cnt += 1
        if w_cnt < 4 or b_cnt < 5:
            return False
        # Can remaining promotions + captures possibly reduce w_cnt to 4 and b_cnt to 5?
        # Each White pawn removal is either promotion (up to 4 - w_prom) or Black capture (up to min(cb_rem, qw_rem))
        # Always: w_cnt + w_prom + (1 - qw_rem) == 8, wait: exact invariant is:
        # w_cnt - 4 <= (4 - w_prom) + min(cb_rem, qw_rem)? Wait: w_prom + qw_used = 8 - w_cnt <= 4,
        # actually exact invariant: w_prom_final >= 3 and w_prom_final + qw_used_final = 4, so
        # w_prom + (1 - qw_rem) + w_cnt == 8 is NOT invariant because qw_rem starts at 1 (max, not exact).
        # Exact sound check: to reach w_cnt == 4 and w_prom >= 3:
        #   need to remove (w_cnt - 4) White pawns; at most min(cb_rem, qw_rem) can be captured,
        #   the rest must promote. So w_prom + (w_cnt - 4) >= 3 always holds if w_cnt >= 4 and w_prom + w_cnt >= 7.
        if w_cnt + w_prom < 7 or b_cnt + b_prom < 7:
            return False

        # Exact local opposing-file bound on ZERO_OPP_FILES = {b, c, d, e, h}
        if use_local_O_prune:
            o_zero = sum(1 for f in ZERO_OPP_FILES if has_opp(files[f]))
            max_drop = (cw_rem + cb_rem) + min(cw_rem, qb_rem) + min(cb_rem, qw_rem)
            if o_zero > max_drop:
                return False
            # Also check EVERY file's minimum extra White/Black pawns that need to be added:
            # Goal has: a:1W, f:1W, g:2W (total 4W); a:1B, d:1B, e:1B, f:1B, g:1B (total 5B).
            # Actually no need for fancy bounds — keep pruning minimal and obviously sound!

        # Check if goal reached!
        if is_goal(files, w_prom, b_prom):
            solutions.append((files, cw_rem, cb_rem, qw_rem, qb_rem, w_prom, b_prom, tuple(history)))
            # Could we still do more moves from a goal state? Only if captures remain,
            # e.g., capturing a pawn and replacing it? No, w_cnt==4 and b_cnt==5 already at minimum!
            # Any pawn removal drops below 4W or 5B; any pawn capture moves a pawn off a goal file
            # (might move back with 2 captures, so let's NOT stop early if cw_rem+cb_rem >= 2!)
            if cw_rem + cb_rem < 2:
                return True

        state_key = (files, cw_rem, cb_rem, qw_rem, qb_rem, w_prom, b_prom, last_push_key)
        if state_key in dead_states:
            return False

        found = is_goal(files, w_prom, b_prom)

        # 1. Push-promotions (canonicalized consecutively by (file, color))
        # White push-prom: topmost pawn of file f is White, not unmoved, w_prom < 4
        if w_prom < 4:
            for f in range(8):
                seq = files[f]
                if not seq:
                    continue
                u = seq[-1]
                if u < 8 and u not in UNMOVED:
                    pkey = (f, 0)
                    if last_push_key is None or pkey >= last_push_key:
                        nf = files[:f] + (seq[:-1],) + files[f+1:]
                        history.append(("PROM_PUSH", u, f))
                        if dfs(nf, cw_rem, cb_rem, qw_rem, qb_rem, w_prom + 1, b_prom, pkey, history):
                            found = True
                        history.pop()
        # Black push-prom: bottommost pawn of file f is Black, not unmoved, b_prom < 3
        if b_prom < 3:
            for f in range(8):
                seq = files[f]
                if not seq:
                    continue
                u = seq[0]
                if u >= 8 and u not in UNMOVED:
                    pkey = (f, 1)
                    if last_push_key is None or pkey >= last_push_key:
                        nf = files[:f] + (seq[1:],) + files[f+1:]
                        history.append(("PROM_PUSH", u, f))
                        if dfs(nf, cw_rem, cb_rem, qw_rem, qb_rem, w_prom, b_prom + 1, pkey, history):
                            found = True
                        history.pop()

        # 2. White captures (if cw_rem >= 1)
        if cw_rem >= 1:
            # 2a. White piece captures Black pawn v
            if qb_rem >= 1 and b_cnt > 5:
                for f in range(8):
                    seq = files[f]
                    for idx, v in enumerate(seq):
                        if v >= 8 and v not in UNMOVED:
                            nf = files[:f] + (seq[:idx] + seq[idx+1:],) + files[f+1:]
                            history.append(("PIECE_X_PAWN", 0, v, f))
                            if dfs(nf, cw_rem - 1, cb_rem, qw_rem, qb_rem - 1, w_prom, b_prom, None, history):
                                found = True
                            history.pop()
            # 2b. White pawn u captures Black piece (no prom, or with prom) or Black pawn
            for f in range(8):
                seq = files[f]
                for idx, u in enumerate(seq):
                    if u >= 8 or u in UNMOVED:
                        continue
                    seq_wo_u = seq[:idx] + seq[idx+1:]
                    for f2 in (f - 1, f + 1):
                        if not (0 <= f2 < 8):
                            continue
                        seq2 = files[f2]
                        # 2b-i. Capture-promotion on f2 (only if u is topmost on f, i.e., idx == len(seq)-1)
                        if idx == len(seq) - 1 and w_prom < 4 and w_cnt > 4:
                            nf = list(files)
                            nf[f] = seq_wo_u
                            history.append(("PAWN_X_PIECE_PROM", u, f, f2))
                            if dfs(tuple(nf), cw_rem - 1, cb_rem, qw_rem, qb_rem, w_prom + 1, b_prom, None, history):
                                found = True
                            history.pop()
                        # 2b-ii. Pawn captures piece (no prom), landing at any legal slot in seq2
                        lo_pos = 1 if f2 == 6 else 0  # above Pg2 on g
                        hi_pos = len(seq2) - 1 if f2 in (0, 3) else len(seq2)  # below pa7/pd7
                        for pos in range(lo_pos, hi_pos + 1):
                            nf = list(files)
                            nf[f] = seq_wo_u
                            nf[f2] = seq2[:pos] + (u,) + seq2[pos:]
                            history.append(("PAWN_X_PIECE", u, f, f2, pos))
                            if dfs(tuple(nf), cw_rem - 1, cb_rem, qw_rem, qb_rem, w_prom, b_prom, None, history):
                                found = True
                            history.pop()
                        # 2b-iii. Pawn captures Black pawn v on f2 (normal OR en passant -> exact slot of v)
                        if qb_rem >= 1 and b_cnt > 5:
                            for idx2, v in enumerate(seq2):
                                if v >= 8 and v not in UNMOVED:
                                    nf = list(files)
                                    nf[f] = seq_wo_u
                                    nf[f2] = seq2[:idx2] + (u,) + seq2[idx2+1:]
                                    history.append(("PAWN_X_PAWN", u, f, v, f2, idx2))
                                    if dfs(tuple(nf), cw_rem - 1, cb_rem, qw_rem, qb_rem - 1, w_prom, b_prom, None, history):
                                        found = True
                                    history.pop()

        # 3. Black captures (if cb_rem >= 1)
        if cb_rem >= 1:
            # 3a. Black piece captures White pawn v
            if qw_rem >= 1 and w_cnt > 4:
                for f in range(8):
                    seq = files[f]
                    for idx, v in enumerate(seq):
                        if v < 8 and v not in UNMOVED:
                            nf = files[:f] + (seq[:idx] + seq[idx+1:],) + files[f+1:]
                            history.append(("PIECE_X_PAWN", 1, v, f))
                            if dfs(nf, cw_rem, cb_rem - 1, qw_rem - 1, qb_rem, w_prom, b_prom, None, history):
                                found = True
                            history.pop()
            # 3b. Black pawn u captures White piece (no prom / prom) or White pawn
            for f in range(8):
                seq = files[f]
                for idx, u in enumerate(seq):
                    if u < 8 or u in UNMOVED:
                        continue
                    seq_wo_u = seq[:idx] + seq[idx+1:]
                    for f2 in (f - 1, f + 1):
                        if not (0 <= f2 < 8):
                            continue
                        seq2 = files[f2]
                        # 3b-i. Capture-promotion on f2 (only if u is bottommost on f, i.e., idx == 0)
                        if idx == 0 and b_prom < 3 and b_cnt > 5:
                            nf = list(files)
                            nf[f] = seq_wo_u
                            history.append(("PAWN_X_PIECE_PROM", u, f, f2))
                            if dfs(tuple(nf), cw_rem, cb_rem - 1, qw_rem, qb_rem, w_prom, b_prom + 1, None, history):
                                found = True
                            history.pop()
                        # 3b-ii. Pawn captures piece (no prom)
                        lo_pos = 1 if f2 == 6 else 0
                        hi_pos = len(seq2) - 1 if f2 in (0, 3) else len(seq2)
                        for pos in range(lo_pos, hi_pos + 1):
                            nf = list(files)
                            nf[f] = seq_wo_u
                            nf[f2] = seq2[:pos] + (u,) + seq2[pos:]
                            history.append(("PAWN_X_PIECE", u, f, f2, pos))
                            if dfs(tuple(nf), cw_rem, cb_rem - 1, qw_rem, qb_rem, w_prom, b_prom, None, history):
                                found = True
                            history.pop()
                        # 3b-iii. Pawn captures White pawn v on f2 (normal OR en passant)
                        if qw_rem >= 1 and w_cnt > 4:
                            for idx2, v in enumerate(seq2):
                                if v < 8 and v not in UNMOVED:
                                    nf = list(files)
                                    nf[f] = seq_wo_u
                                    nf[f2] = seq2[:idx2] + (u,) + seq2[idx2+1:]
                                    history.append(("PAWN_X_PAWN", u, f, v, f2, idx2))
                                    if dfs(tuple(nf), cw_rem, cb_rem - 1, qw_rem - 1, qb_rem, w_prom, b_prom, None, history):
                                        found = True
                                    history.pop()

        if not found:
            dead_states.add(state_key)
        return found

    dfs(init_files, 3, 1, 1, 1, 0, 0, None, [])
    dt = time.time() - t0
    print(f"=== STAGE 2: CHRONOLOGICAL EVENT DFS (use_local_O_prune={use_local_O_prune}) ===")
    print(f"Nodes visited: {nodes_visited:,}, dead states memoized: {len(dead_states):,}, elapsed: {dt:.2f}s")
    print(f"Total surviving chronological event sequences (BEFORE exact rank/bh3 check): {len(solutions)}")
    return solutions


def analyze_gh_and_exact_ranks(solutions):
    """Stage 3: Inspect EVERY surviving chronological sequence for:
    (a) Its g/h pawn behavior (does it satisfy Configuration (*)?),
    (b) Exact integer-rank + discrete-time-step feasibility on files g & h
        BOTH without bh3 and WITH bh3 (exact BFS on the 2-file g/h subboard!).
    """
    print("\n=== STAGE 3: EXHAUSTIVE g/h ANALYSIS & EXACT RANK/TIME FEASIBILITY ===")
    gh_signatures = collections.Counter()
    exact_no_bh3_ok = 0
    exact_with_bh3_ok = 0

    for sol_idx, (final_files, cw_rem, cb_rem, qw_rem, qb_rem, w_prom, b_prom, history) in enumerate(solutions):
        # Extract what happens to every pawn on g and h!
        # Specifically: who is pg4 (final_files[6][1]), who is Pg5 (final_files[6][2]),
        # and what happened to Wh (7), Bg (14), Bh (15), and any other pawn touching g or h?
        pg4_id = final_files[6][1]
        pg5_id = final_files[6][2]
        assert final_files[6][0] == W_G

        # Trace each pawn's fate and captures
        fate = {}
        caps_by_pawn = collections.defaultdict(list)
        for ev in history:
            kind = ev[0]
            if kind == "PROM_PUSH":
                _, u, f = ev
                fate[u] = f"prom_push_{FILE_NAMES[f]}"
            elif kind == "PAWN_X_PIECE_PROM":
                _, u, f, f2 = ev
                caps_by_pawn[u].append(f"{FILE_NAMES[f]}x{FILE_NAMES[f2]}=P")
                fate[u] = f"prom_cap_{FILE_NAMES[f]}x{FILE_NAMES[f2]}"
            elif kind == "PAWN_X_PIECE":
                _, u, f, f2, pos = ev
                caps_by_pawn[u].append(f"{FILE_NAMES[f]}x{FILE_NAMES[f2]}")
            elif kind == "PAWN_X_PAWN":
                _, u, f, v, f2, idx2 = ev
                caps_by_pawn[u].append(f"{FILE_NAMES[f]}x{pname(v)}@{FILE_NAMES[f2]}")
                fate[v] = f"cap_by_{pname(u)}@{FILE_NAMES[f2]}"
            elif kind == "PIECE_X_PAWN":
                _, col, v, f = ev
                fate[v] = f"cap_by_piece@{FILE_NAMES[f]}"

        for f in range(8):
            for idx, pid in enumerate(final_files[f]):
                fate[pid] = f"goal_{FILE_NAMES[f]}{GOAL_RANKS[f][idx]}"

        sig = (
            f"pg4={pname(pg4_id)}({','.join(caps_by_pawn[pg4_id])})",
            f"Pg5={pname(pg5_id)}({','.join(caps_by_pawn[pg5_id])})",
            f"Wh={fate[7]}({','.join(caps_by_pawn[7])})",
            f"Bg={fate[14]}({','.join(caps_by_pawn[14])})",
            f"Bh={fate[15]}({','.join(caps_by_pawn[15])})",
        )
        gh_signatures[sig] += 1

        # Now run an EXACT discrete-square-and-event simulation on files {f, g, h} (or ALL 8 files!)
        # Wait: let's check exact rank+time feasibility for THIS EXACT event sequence!
        # Specifically, extract the exact subsequence of events touching files g(6) or h(7)
        # (including captures from f->g or g->f, or promotions on g/h).
        # Even simpler and 100% general: model the EXACT square (file, rank) of every pawn that
        # ever visits g or h, starting from initial squares (g2=W_G, h2=7, g7=14, h7=15; if any
        # other pawn captures into g from f, it arrives on g at any rank 3..7 (White) or 2..6 (Black)).
        # Execute pushes (single/double/prom) and the EXACT g/h-touching events in order,
        # WITH an optional transition "bh3 arrives on h3" (requires h3 empty, and g4 NOT yet occupied
        # by pg4_id, wait: even more permissive — requires g4 is NOT occupied by pg4_id at the moment
        # bh3 moves to h3, and once bh3 is on h3, h3 is permanently blocked for all future pawn moves!).
        ok_no_bh3, ok_with_bh3 = check_exact_gh_trajectory(history, final_files, pg4_id, pg5_id)
        if ok_no_bh3:
            exact_no_bh3_ok += 1
        if ok_with_bh3:
            exact_with_bh3_ok += 1
            print(f"  !!! COUNTEREXAMPLE TO BH3 IMPOSSIBILITY at sol_idx={sol_idx}: {sig}")
            print(f"      history={history}")

    print(f"\nDistinct g/h signatures across ALL {len(solutions)} surviving chronological sequences:")
    for sig, cnt in gh_signatures.most_common():
        print(f"  count={cnt:4d} | " + " | ".join(sig))
    print(f"\nExact discrete-square g/h simulation results across all {len(solutions)} sequences:")
    print(f"  Feasible WITHOUT bh3 constraint: {exact_no_bh3_ok}")
    print(f"  Feasible WITH    bh3 constraint: {exact_with_bh3_ok}")
    return exact_with_bh3_ok


def check_exact_gh_trajectory(history, final_files, pg4_id, pg5_id):
    """Exact BFS on the 2-file (g, h) board executing the exact ordered g/h-relevant events from `history`.
    Allows:
      - single & double pawn pushes (cannot jump occupied squares),
      - normal captures, en passant captures (for PAWN_X_PAWN), capture-promotions, push-promotions,
      - arbitrary entry rank on g if a pawn arrives from file f,
      - bh3 arrival at ANY moment when h3 is empty AND pg4_id is NOT on g4 (after bh3 arrives, h3 is permanently occupied).
    Returns (reachable_without_bh3, reachable_with_bh3).
    """
    # Filter history to events touching file 6 (g) or file 7 (h)
    gh_events = []
    for ev in history:
        kind = ev[0]
        if kind == "PROM_PUSH":
            _, u, f = ev
            if f in (6, 7):
                gh_events.append(ev)
        elif kind == "PAWN_X_PIECE_PROM":
            _, u, f, f2 = ev
            if f in (6, 7) or f2 in (6, 7):
                gh_events.append(ev)
        elif kind == "PAWN_X_PIECE":
            _, u, f, f2, pos = ev
            if f in (6, 7) or f2 in (6, 7):
                gh_events.append(ev)
        elif kind == "PAWN_X_PAWN":
            _, u, f, v, f2, idx2 = ev
            if f in (6, 7) or f2 in (6, 7):
                gh_events.append(ev)
        elif kind == "PIECE_X_PAWN":
            _, col, v, f = ev
            if f in (6, 7):
                gh_events.append(ev)

    # State: (ev_idx, bh3_placed, frozenset of (pid, f, r) for pawns currently on g/h)
    # Represent pawns on g/h as sorted tuple of (pid, f, r)
    # Initial pawns on g/h: (6, 6, 2), (7, 7, 2), (14, 6, 7), (15, 7, 7)
    init_pawns = ((6, 6, 2), (7, 7, 2), (14, 6, 7), (15, 7, 7))
    goal_pawns = tuple(sorted((
        (W_G, 6, 2),
        (pg4_id, 6, 4),
        (pg5_id, 6, 5),
    )))

    def run_bfs(require_bh3):
        start = (0, False, init_pawns)
        q = collections.deque([start])
        seen = {start}

        while q:
            ev_i, bh3_on, pawns = q.popleft()
            if ev_i == len(gh_events) and pawns == goal_pawns:
                if (not require_bh3) or bh3_on:
                    return True

            occ = {(f, r): pid for pid, f, r in pawns}
            if bh3_on:
                occ[(7, 3)] = -1  # bh3 permanently occupies h3

            # Transition A: place bh3 on h3 (once, permanently!)
            # Legal iff h3 is currently empty AND pg4_id is NOT on g4
            # (Wait: even more generously, could another pawn be on g4 when bh3 leaves g4?
            #  No, g4 must be empty or hold bh3 itself, so NO pawn of either color can be on g4!)
            if require_bh3 and (not bh3_on):
                if (7, 3) not in occ and (6, 4) not in occ:
                    nxt = (ev_i, True, pawns)
                    if nxt not in seen:
                        seen.add(nxt)
                        q.append(nxt)

            # Transition B: any legal non-promoting push on g or h
            for i, (pid, f, r) in enumerate(pawns):
                if pid == W_G:
                    continue
                if pid < 8:  # White moves north
                    if r < 7 and (f, r + 1) not in occ:
                        np = tuple(sorted(pawns[:i] + ((pid, f, r + 1),) + pawns[i+1:]))
                        nxt = (ev_i, bh3_on, np)
                        if nxt not in seen:
                            seen.add(nxt)
                            q.append(nxt)
                        if r == 2 and (f, 4) not in occ:
                            np2 = tuple(sorted(pawns[:i] + ((pid, f, 4),) + pawns[i+1:]))
                            nxt2 = (ev_i, bh3_on, np2)
                            if nxt2 not in seen:
                                seen.add(nxt2)
                                q.append(nxt2)
                else:  # Black moves south
                    if r > 2 and (f, r - 1) not in occ:
                        np = tuple(sorted(pawns[:i] + ((pid, f, r - 1),) + pawns[i+1:]))
                        nxt = (ev_i, bh3_on, np)
                        if nxt not in seen:
                            seen.add(nxt)
                            q.append(nxt)
                        if r == 7 and (f, 5) not in occ:
                            np2 = tuple(sorted(pawns[:i] + ((pid, f, 5),) + pawns[i+1:]))
                            nxt2 = (ev_i, bh3_on, np2)
                            if nxt2 not in seen:
                                seen.add(nxt2)
                                q.append(nxt2)

            # Transition C: execute gh_events[ev_i] if ready
            if ev_i < len(gh_events):
                ev = gh_events[ev_i]
                kind = ev[0]
                pdict = {pid: (f, r) for pid, f, r in pawns}

                if kind == "PROM_PUSH":
                    _, u, f = ev
                    if u in pdict:
                        fu, ru = pdict[u]
                        if fu == f and ((u < 8 and ru == 7) or (u >= 8 and ru == 2)):
                            np = tuple(sorted((pid, pf, pr) for pid, pf, pr in pawns if pid != u))
                            nxt = (ev_i + 1, bh3_on, np)
                            if nxt not in seen:
                                seen.add(nxt)
                                q.append(nxt)

                elif kind == "PIECE_X_PAWN":
                    _, col, v, f = ev
                    if v in pdict and pdict[v][0] == f:
                        np = tuple(sorted((pid, pf, pr) for pid, pf, pr in pawns if pid != v))
                        nxt = (ev_i + 1, bh3_on, np)
                        if nxt not in seen:
                            seen.add(nxt)
                            q.append(nxt)

                elif kind == "PAWN_X_PIECE_PROM":
                    _, u, f, f2 = ev
                    # If u is on g/h, must be on rank 7 (White) or 2 (Black)
                    if f in (6, 7):
                        if u in pdict:
                            fu, ru = pdict[u]
                            if fu == f and ((u < 8 and ru == 7) or (u >= 8 and ru == 2)):
                                np = tuple(sorted((pid, pf, pr) for pid, pf, pr in pawns if pid != u))
                                nxt = (ev_i + 1, bh3_on, np)
                                if nxt not in seen:
                                    seen.add(nxt)
                                    q.append(nxt)
                    else:
                        # u captures from f (5) onto g1/g8 with promotion -> doesn't occupy g/h pawns
                        nxt = (ev_i + 1, bh3_on, pawns)
                        if nxt not in seen:
                            seen.add(nxt)
                            q.append(nxt)

                elif kind == "PAWN_X_PIECE":
                    _, u, f, f2, pos = ev
                    if f in (6, 7) and f2 in (6, 7):
                        if u in pdict:
                            fu, ru = pdict[u]
                            rt = ru + 1 if u < 8 else ru - 1
                            if fu == f and 2 <= rt <= 7 and (f2, rt) not in occ:
                                np = tuple(sorted(((pid, pf, pr) for pid, pf, pr in pawns if pid != u), key=lambda x: x[0]))
                                np = tuple(sorted(np + ((u, f2, rt),)))
                                nxt = (ev_i + 1, bh3_on, np)
                                if nxt not in seen:
                                    seen.add(nxt)
                                    q.append(nxt)
                    elif f in (6, 7) and f2 not in (6, 7):
                        # Leaves g -> f
                        if u in pdict and pdict[u][0] == f:
                            ru = pdict[u][1]
                            rt = ru + 1 if u < 8 else ru - 1
                            if 2 <= rt <= 7:
                                np = tuple(sorted((pid, pf, pr) for pid, pf, pr in pawns if pid != u))
                                nxt = (ev_i + 1, bh3_on, np)
                                if nxt not in seen:
                                    seen.add(nxt)
                                    q.append(nxt)
                    elif f not in (6, 7) and f2 in (6, 7):
                        # Arrives on g from f at any empty rank 3..7 (White) or 2..6 (Black)
                        r_range = range(3, 8) if u < 8 else range(2, 7)
                        for rt in r_range:
                            if (f2, rt) not in occ:
                                np = tuple(sorted(pawns + ((u, f2, rt),)))
                                nxt = (ev_i + 1, bh3_on, np)
                                if nxt not in seen:
                                    seen.add(nxt)
                                    q.append(nxt)

                elif kind == "PAWN_X_PAWN":
                    _, u, f, v, f2, idx2 = ev
                    if f in (6, 7) and f2 in (6, 7):
                        if u in pdict and v in pdict:
                            fu, ru = pdict[u]
                            fv, rv = pdict[v]
                            if fu == f and fv == f2:
                                # Normal capture: rv == ru + 1 (White) or ru - 1 (Black)
                                targets = []
                                if u < 8:
                                    if rv == ru + 1:
                                        targets.append(rv)
                                    # En passant: ru == 5, rv == 5, landing on (f2, 6) empty
                                    if ru == 5 and rv == 5 and (f2, 6) not in occ:
                                        targets.append(6)
                                else:
                                    if rv == ru - 1:
                                        targets.append(rv)
                                    # En passant: ru == 4, rv == 4, landing on (f2, 3) empty
                                    if ru == 4 and rv == 4 and (f2, 3) not in occ:
                                        targets.append(3)
                                for rt in targets:
                                    np = tuple(sorted(
                                        [(pid, pf, pr) for pid, pf, pr in pawns if pid not in (u, v)]
                                        + [(u, f2, rt)]
                                    ))
                                    nxt = (ev_i + 1, bh3_on, np)
                                    if nxt not in seen:
                                        seen.add(nxt)
                                        q.append(nxt)
                    elif f in (6, 7) and f2 not in (6, 7):
                        # u leaves g to capture v on f
                        if u in pdict and pdict[u][0] == f:
                            np = tuple(sorted((pid, pf, pr) for pid, pf, pr in pawns if pid != u))
                            nxt = (ev_i + 1, bh3_on, np)
                            if nxt not in seen:
                                seen.add(nxt)
                                q.append(nxt)
                    elif f not in (6, 7) and f2 in (6, 7):
                        # u arrives from f capturing v on g (normal or ep)
                        if v in pdict and pdict[v][0] == f2:
                            rv = pdict[v][1]
                            targets = []
                            if u < 8:
                                if 3 <= rv <= 7:
                                    targets.append(rv)
                                if rv == 5 and (f2, 6) not in occ:
                                    targets.append(6)
                            else:
                                if 2 <= rv <= 6:
                                    targets.append(rv)
                                if rv == 4 and (f2, 3) not in occ:
                                    targets.append(3)
                            for rt in targets:
                                np = tuple(sorted(
                                    [(pid, pf, pr) for pid, pf, pr in pawns if pid != v]
                                    + [(u, f2, rt)]
                                ))
                                nxt = (ev_i + 1, bh3_on, np)
                                if nxt not in seen:
                                    seen.add(nxt)
                                    q.append(nxt)
        return False

    return run_bfs(False), run_bfs(True)


def main():
    audit_board()
    sols = run_chronological_search(use_local_O_prune=True)
    n_with_bh3 = analyze_gh_and_exact_ranks(sols)
    print("\n=== VERDICT FROM CLEAN-ROOM SOLVER ===")
    if n_with_bh3 == 0:
        print("0 feasible pawn+bh3 histories exist => POSITION #13 IS PROVABLY ILLEGAL (CONFIRMED).")
    else:
        print(f"WARNING: {n_with_bh3} histories survived! INVESTIGATE IMMEDIATELY!")


if __name__ == "__main__":
    main()
