# V-G item E: random whole-leaf test of isGoal (original) vs an exact per-offset goal test.
# Mirrors ProofKernel::isGoal (proofkernel.cpp:486-531) on synthetic leaf states built from the
# computeGoalData re-implementation in enum_goaldata.py.
#   mode "leaf": each colour's total surplus is 0 (remainingCaptures[c] == 0, the leaf invariant)
#   mode "rcB=+1": black keeps one surplus unit (remainingCaptures = {W:0, B:+1}, i.e.
#                remainingMoves == 1). search() never calls isGoal there (only at remainingMoves
#                == 0, proofkernel.cpp:257); this is a negative control showing that the harness
#                does find exact-accepts-tied cases once the leaf invariant is dropped.
# Run: D:\tools\venv\Scripts\python.exe -I leaf_sim.py > raw/leaf_sim.txt
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enum_goaldata import (WHITE, BLACK, NCONF, n_pawns, compute_goal_data_entry,  # noqa: E402
                           count_colour)

Q, R, DB, LB, N, P = range(6)
DARK, LIGHT = 0, 1


def prom_square(x, c):            # PawnColumn::PawnColumn (proofkernel.cpp:310-314)
    even = x % 2 == 0
    if c == WHITE:
        return LIGHT if even else DARK
    return DARK if even else LIGHT


def is_goal(cols, excess, choose):
    """choose(i, col) -> (nPromW, nPromB) for column i (raw, before the bishop limit)."""
    for c in (WHITE, BLACK):
        need = max(0, -excess[c][Q]) + max(0, -excess[c][R]) + max(0, -excess[c][N])
        nd = sum(1 for x, col in enumerate(cols) if col['bishReq'][c] and prom_square(x, c) == DARK)
        nl = sum(1 for x, col in enumerate(cols) if col['bishReq'][c] and prom_square(x, c) == LIGHT)
        nd = max(nd, -excess[c][DB])
        nl = max(nl, -excess[c][LB])
        need += nd + nl
        avail = ad = al = 0
        for x, col in enumerate(cols):
            v = choose(x, col)[c]
            if v < 0:
                return False
            avail += v
            vb = min(v, col['bishLim'][c])
            if vb == 0 and col['bishReq'][c]:
                return False
            if prom_square(x, c) == DARK:
                ad += vb
            else:
                al += vb
        if avail < need or ad < nd or al < nl:
            return False
    return True


def exact_goal(cols, excess):
    import itertools
    opt_lists = []
    for col in cols:
        e = col['e']
        if e['unique']:
            opt_lists.append([(e['nPromW'], e['nPromB'])])
        else:
            opt_lists.append([(min(wp, e['maxW']), min(bp, e['maxB'])) for _, wp, bp in e['opts']])
    for combo in itertools.product(*opt_lists):
        if is_goal(cols, excess, lambda x, col, combo=combo: combo[x]):
            return True
    return False


def main():
    rng = random.Random("V-G-leaf-sim-2026-12-03")
    # pools of (goal, data) pairs per mask
    tied_pool = {m: [] for m in range(4)}
    complete_pool = {m: [] for m in range(4)}
    for m in range(4):
        for g in range(1, NCONF):
            for d in range(1, NCONF):
                if n_pawns(d) > 5:
                    continue
                e = compute_goal_data_entry(g, m, d)
                if not e['unique']:
                    tied_pool[m].append((g, d, e))
                elif e['complete']:
                    complete_pool[m].append((g, d, e))
    results = {}
    for mode in ("leaf", "rcB=+1"):
        trials = 200000
        stats = dict(trials=0, orig_accept=0, exact_accept=0, tied_leaves=0,
                     exact_accept_tied=0, orig_accept_tied=0)
        example = None
        for _ in range(trials):
            cols = []
            n_tied = rng.choice([1, 1, 2])
            tied_files = rng.sample(range(8), n_tied)
            for x in range(8):
                m = rng.randrange(4)
                pool = tied_pool[m] if x in tied_files else complete_pool[m]
                g, d, e = rng.choice(pool)
                bishReq = [rng.random() < 0.03, rng.random() < 0.03]
                bishLim = [rng.choice([0, 1, 7, 7, 7, 7, 7]), rng.choice([0, 1, 7, 7, 7, 7, 7])]
                cols.append(dict(g=g, d=d, e=e, bishReq=bishReq, bishLim=bishLim))
            excess = [[0] * 6, [0] * 6]
            for c in (WHITE, BLACK):
                excess[c][P] = sum(count_colour(col['d'], c) - count_colour(col['g'], c) for col in cols)
                target = -excess[c][P] + (1 if (mode == "rcB=+1" and c == BLACK) else 0)
                # random non-pawn excesses summing to target (sum over all p = rc[c]):
                # spread the deficit over the 5 piece types, sometimes add a (+1,-1) swap
                vals = [0] * 5
                if target <= 0:
                    for _ in range(-target):
                        vals[rng.randrange(5)] -= 1
                else:
                    for _ in range(target):
                        vals[rng.randrange(5)] += 1
                if rng.random() < 0.3:
                    a, b = rng.sample(range(5), 2)
                    vals[a] += 1
                    vals[b] -= 1
                for p, v in zip((Q, R, DB, LB, N), vals):
                    excess[c][p] = v
            stats['trials'] += 1
            o = is_goal(cols, excess, lambda x, col: (col['e']['nPromW'], col['e']['nPromB']))
            ex = exact_goal(cols, excess)
            stats['orig_accept'] += o
            stats['exact_accept'] += ex
            stats['tied_leaves'] += 1
            stats['orig_accept_tied'] += o
            stats['exact_accept_tied'] += ex
            if ex and example is None:
                example = (cols, excess)
        results[mode] = (stats, example)

    def show(d):
        return ''.join('B' if (d >> i) & 1 else 'W' for i in range(n_pawns(d))) or '-'

    for mode, (stats, example) in results.items():
        print(f"mode={mode}: {stats}")
        if example:
            cols, excess = example
            print("  first exact-accepted leaf with a tied file:")
            for x, col in enumerate(cols):
                e = col['e']
                tag = "TIED" if not e['unique'] else "    "
                print(f"   file {'abcdefgh'[x]} {tag} data={show(col['d']):6s} goal={show(col['g']):6s} "
                      f"maxW={e['maxW']} maxB={e['maxB']} opts={e['opts']} nProm=({e['nPromW']},{e['nPromB']}) "
                      f"bishReq={col['bishReq']} bishLim={col['bishLim']}")
            print(f"   excess W(Q,R,DB,LB,N,P)={excess[0]}  B={excess[1]}  "
                  f"rc=({sum(excess[0])},{sum(excess[1])})")


if __name__ == "__main__":
    main()
