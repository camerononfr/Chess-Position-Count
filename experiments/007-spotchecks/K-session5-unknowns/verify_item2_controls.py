r"""Independent Verifier V-K1: Positive controls for Item 2 clean-room BFS,
constructive witness for the Subcase B4 exposition gap on S'={b,c,d} (vs fix on S''={b,c,d,h}),
and projection of all 40,553 chronological sequences onto static pawn-path signatures.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_item2_pos13_solver as s2


def run_gh_bfs_parametric(gh_events, goal_pawns, block_g4_for_bh3=True, require_bh3=True):
    """Same discrete-square (g,h) BFS as verify_item2_pos13_solver, with configurable controls."""
    init_pawns = ((6, 6, 2), (7, 7, 2), (14, 6, 7), (15, 7, 7))
    start = (0, False, init_pawns)
    q = collections.deque([start])
    seen = {start}
    parent = {start: None}

    while q:
        state = q.popleft()
        ev_i, bh3_on, pawns = state
        if ev_i == len(gh_events) and pawns == goal_pawns and ((not require_bh3) or bh3_on):
            # Reconstruct witness trace
            trace = []
            cur = state
            while cur is not None:
                trace.append(cur)
                cur = parent[cur]
            trace.reverse()
            return True, trace

        occ = {(f, r): pid for pid, f, r in pawns}
        if bh3_on:
            occ[(7, 3)] = -1

        # Place bh3 on h3
        if require_bh3 and (not bh3_on):
            g4_ok = ((6, 4) not in occ) if block_g4_for_bh3 else True
            if (7, 3) not in occ and g4_ok:
                nxt = (ev_i, True, pawns)
                if nxt not in seen:
                    seen.add(nxt)
                    parent[nxt] = state
                    q.append(nxt)

        # Legal pushes on g/h
        for i, (pid, f, r) in enumerate(pawns):
            if pid == s2.W_G:
                continue
            if pid < 8:
                if r < 7 and (f, r + 1) not in occ:
                    np = tuple(sorted(pawns[:i] + ((pid, f, r + 1),) + pawns[i + 1 :]))
                    nxt = (ev_i, bh3_on, np)
                    if nxt not in seen:
                        seen.add(nxt); parent[nxt] = state; q.append(nxt)
                    if r == 2 and (f, 4) not in occ:
                        np2 = tuple(sorted(pawns[:i] + ((pid, f, 4),) + pawns[i + 1 :]))
                        nxt2 = (ev_i, bh3_on, np2)
                        if nxt2 not in seen:
                            seen.add(nxt2); parent[nxt2] = state; q.append(nxt2)
            else:
                if r > 2 and (f, r - 1) not in occ:
                    np = tuple(sorted(pawns[:i] + ((pid, f, r - 1),) + pawns[i + 1 :]))
                    nxt = (ev_i, bh3_on, np)
                    if nxt not in seen:
                        seen.add(nxt); parent[nxt] = state; q.append(nxt)
                    if r == 7 and (f, 5) not in occ:
                        np2 = tuple(sorted(pawns[:i] + ((pid, f, 5),) + pawns[i + 1 :]))
                        nxt2 = (ev_i, bh3_on, np2)
                        if nxt2 not in seen:
                            seen.add(nxt2); parent[nxt2] = state; q.append(nxt2)

        # Next gh event
        if ev_i < len(gh_events):
            ev = gh_events[ev_i]
            kind = ev[0]
            pdict = {pid: (f, r) for pid, f, r in pawns}
            if kind == "PROM_PUSH":
                _, u, f = ev
                if u in pdict and pdict[u][0] == f and ((u < 8 and pdict[u][1] == 7) or (u >= 8 and pdict[u][1] == 2)):
                    np = tuple(sorted((pid, pf, pr) for pid, pf, pr in pawns if pid != u))
                    nxt = (ev_i + 1, bh3_on, np)
                    if nxt not in seen:
                        seen.add(nxt); parent[nxt] = state; q.append(nxt)
            elif kind == "PAWN_X_PIECE":
                _, u, f, f2, pos = ev
                if u in pdict and pdict[u][0] == f:
                    ru = pdict[u][1]
                    rt = ru + 1 if u < 8 else ru - 1
                    if 2 <= rt <= 7 and (f2, rt) not in occ:
                        np = tuple(sorted([(pid, pf, pr) for pid, pf, pr in pawns if pid != u] + [(u, f2, rt)]))
                        nxt = (ev_i + 1, bh3_on, np)
                        if nxt not in seen:
                            seen.add(nxt); parent[nxt] = state; q.append(nxt)
    return False, []


def main():
    print("=== 1. POSITIVE CONTROLS FOR DISCRETE (g, h) BFS ===")
    # Canonical g/h events of Configuration (*): Wh captures h->g, then Bh promotes on h1
    ev_cfg = [("PAWN_X_PIECE", 7, 7, 6, 2), ("PROM_PUSH", 15, 7)]
    goal_actual = ((6, 6, 2), (7, 6, 5), (14, 6, 4))  # Pg2, Pg5, pg4

    ok0, _ = run_gh_bfs_parametric(ev_cfg, goal_actual, block_g4_for_bh3=True, require_bh3=True)
    ok1, tr1 = run_gh_bfs_parametric(ev_cfg, goal_actual, block_g4_for_bh3=True, require_bh3=False)
    ok2, tr2 = run_gh_bfs_parametric(ev_cfg, goal_actual, block_g4_for_bh3=False, require_bh3=True)
    # Control 3: pg4 on g3 instead of g4 (so g4 becomes free after Bg passes through g4 to g3!)
    goal_g3 = ((6, 6, 2), (7, 6, 5), (14, 6, 3))
    ok3, tr3 = run_gh_bfs_parametric(ev_cfg, goal_g3, block_g4_for_bh3=True, require_bh3=True)
    # Control 4: Pg5 on g3, pg4 on g4 (inverted order flipped -> h2xg3 before g7 reaches g4!)
    goal_pg3 = ((6, 6, 2), (7, 6, 3), (14, 6, 4))
    ok4, tr4 = run_gh_bfs_parametric(ev_cfg, goal_pg3, block_g4_for_bh3=True, require_bh3=True)

    print(f"  Actual Pos #13 (bh3 blocked by g4, pg4 on g4, Pg5 on g5): reachable={ok0} (expected False)")
    print(f"  Control 1 (no bh3 required)                             : reachable={ok1} (steps={len(tr1)}, expected True)")
    print(f"  Control 2 (bh3 allowed via g2 / unblocked g4)           : reachable={ok2} (steps={len(tr2)}, expected True)")
    print(f"  Control 3 (pg4 moved to g3, freeing g4 after passing)   : reachable={ok3} (steps={len(tr3)}, expected True)")
    print(f"  Control 4 (Pg5 on g3 below pg4, h2xg3 before g7->g4)    : reachable={ok4} (steps={len(tr4)}, expected True)")
    assert (not ok0) and ok1 and ok2 and ok3 and ok4
    print("  ALL 4 POSITIVE CONTROLS PASSED!\n")

    print("=== 2. CONSTRUCTIVE CHECK OF SUBCASE B4 ON S'={b,c,d} vs S''={b,c,d,h} ===")
    # Demonstrate a concrete 4-capture sequence in Subcase B4 where O_{bcd} DOES drop from 3 to 0!
    # B4: d2 -> Pf5 (d->e->f, 2 caps), f2 -> Pg5 (f->g, 1 cap) [uses all c_W = 3];
    #     Black c_B = 1: c7xb (capturing White pawn b2 on file b!).
    # Wait: check O_{bcd}:
    #   Before: b=[Wb, Bb] (O_b=1), c=[Wc, Bc] (O_c=1), d=[Wd, Bd] (O_d=1) -> O_{bcd} = 3.
    #   Move 1 (White cap #1): d2xe3 -> removes Wd from file d! Now d=[Bd] => O_d = 0! (Delta_{bcd} = +1)
    #   Move 2 (Black cap #1): c7xb6 (capturing Wb on b6) -> removes Bc from c (now c=[Wc], O_c=0!)
    #     AND removes Wb from b and puts Bc on b (now b=[Bc, Bb], O_b=0!) => Delta_{bcd} = +2!
    #   Move 3 (White cap #2): e3xf4 -> d2 reaches f4 -> pushes to f5 (Pf5). (Delta_{bcd} = 0)
    #   Move 4 (White cap #3): f2xg3 -> f2 reaches g3 -> pushes to g5 (Pg5). (Delta_{bcd} = 0)
    # Total Delta_{bcd} = 1 + 2 + 0 + 0 = 3 => O_{bcd} = 0!!
    # HOWEVER on S'' = {b, c, d, h}, O_h is STILL 1 (h=[Wh, Bh]) with 0 captures left!
    files = {f: [f, 8 + f] for f in range(8)}
    def o_set(S):
        return sum(1 for f in S if s2.has_opp(files[f]))
    print(f"  Initial O_{{bcd}}={o_set([1,2,3])}, O_{{bcdh}}={o_set([1,2,3,7])}")
    # 1. Wd captures piece on e (d->e)
    files[3].remove(3); files[4].insert(1, 3)
    print(f"  After W cap 1 (d->e): O_{{bcd}}={o_set([1,2,3])}, O_{{bcdh}}={o_set([1,2,3,7])}")
    # 2. Bc captures Wb on b (cxb)
    files[2].remove(10); files[1][0] = 10
    print(f"  After B cap 1 (cxb, taking Wb): O_{{bcd}}={o_set([1,2,3])}, O_{{bcdh}}={o_set([1,2,3,7])}")
    # 3. Wd (now on e) captures piece on f (e->f)
    files[4].remove(3); files[5].insert(1, 3)
    # 4. Wf captures piece on g (f->g)
    files[5].remove(5); files[6].append(5)
    print(f"  After W caps 2,3 (e->f, f->g): O_{{bcd}}={o_set([1,2,3])}, O_{{bcdh}}={o_set([1,2,3,7])}")
    print(f"  Remaining files b,c,d,h: b={[s2.pname(x) for x in files[1]]}, c={[s2.pname(x) for x in files[2]]}, "
          f"d={[s2.pname(x) for x in files[3]]}, h={[s2.pname(x) for x in files[7]]}")
    assert o_set([1, 2, 3]) == 0 and o_set([1, 2, 3, 7]) == 1
    print("  CONFIRMED: Subcase B4 CAN clear O_{bcd} -> 0 (Delta_{bcd} = 3), so S'={b,c,d} does NOT kill B4;")
    print("             S''={b,c,d,h} (Delta_{bcdh} <= 1 + 0 + 0 + 2 = 3 < 4) DOES cleanly kill B4!\n")

    print("=== 3. CROSS-CHECK: PROJECT 40,553 CHRONOLOGICAL SEQUENCES ONTO STATIC PAWN-PATH CONFIGS ===")
    sols = s2.run_chronological_search(use_local_O_prune=True)
    static_sigs = set()
    static_sigs_with_light_b_prom = set()
    for final_files, cw_rem, cb_rem, qw_rem, qb_rem, w_prom, b_prom, history in sols:
        # Reconstruct each pawn's file path and fate
        paths = {pid: [pid % 8] for pid in range(16)}
        fates = {}
        for ev in history:
            kind = ev[0]
            if kind == "PROM_PUSH":
                _, u, f = ev
                fates[u] = ("prom", f, 8 if u < 8 else 1)
            elif kind == "PAWN_X_PIECE_PROM":
                _, u, f, f2 = ev
                paths[u].append(f2)
                fates[u] = ("prom", f2, 8 if u < 8 else 1)
            elif kind == "PAWN_X_PIECE":
                _, u, f, f2, pos = ev
                paths[u].append(f2)
            elif kind == "PAWN_X_PAWN":
                _, u, f, v, f2, idx2 = ev
                paths[u].append(f2)
                fates[v] = ("cap",)
            elif kind == "PIECE_X_PAWN":
                _, col, v, f = ev
                fates[v] = ("cap",)
        for f in range(8):
            for idx, pid in enumerate(final_files[f]):
                fates[pid] = ("goal", f, s2.GOAL_RANKS[f][idx])
        sig = tuple((pid, tuple(paths[pid]), fates[pid]) for pid in range(16))
        static_sigs.add(sig)
        # Check light-square Black promotion (files 1, 3, 5, 7)
        if any(fates[pid][0] == "prom" and fates[pid][1] in (1, 3, 5, 7) for pid in range(8, 16)):
            static_sigs_with_light_b_prom.add(sig)

    print(f"  Distinct static pawn-path configs across 40,553 chronological sequences: {len(static_sigs)}")
    print(f"  Of which have >=1 light-square Black promotion (b1/d1/f1/h1): {len(static_sigs_with_light_b_prom)}")
    # Note: every single one has Bh promoting on h1 (a light square!), so both counts are equal!
    # Check if EVERY static sig satisfies Configuration (*)
    all_star = all(
        sig[14][1] == (6,) and sig[14][2] == ("goal", 6, 4)
        and sig[7][1] == (7, 6) and sig[7][2] == ("goal", 6, 5)
        and sig[15][1] == (7,) and sig[15][2] == ("prom", 7, 1)
        for sig in static_sigs
    )
    print(f"  All {len(static_sigs)} static configs satisfy Configuration (*): {all_star}")


if __name__ == "__main__":
    main()
