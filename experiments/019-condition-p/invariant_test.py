"""Session 4, experiment 019: computational tests of Lemma 1 (proof.md) and of condition P.

Lemma 1: along any legal game, O_t >= 8 - c_t - q_t, where O_t = number of files with an opposing pair (two pawns
consecutive among the pawns of the file, black above white), c_t = captures so far, q_t = pawn captures so far.
The proof shows more: each ply lowers O by at most 1 + [victim is a pawn] for a capture and by 0 otherwise.
This script checks both statements at every ply, and at the end of each game the three conditions of P with the
game's true promotion counts W, B:  wp+W <= 8, bp+B <= 8;  O >= wp+W+bp+B-8-c;  W <= q_b+c and B <= q_w+c.

  python -I invariant_test.py proofs <texel output files...>        # replay 'legal: proof: SAN...' lines
  python -I invariant_test.py random <n_games> <seed> [capture_bias]  # random legal games, captures preferred
"""
import sys, random
from multiprocessing import Pool
import chess


def opp_files(board):
    n = 0
    for f in range(8):
        seq = []
        for r in range(6, 0, -1):  # ranks 7 .. 2 (0-based 6 .. 1), top to bottom
            p = board.piece_at(chess.square(f, r))
            if p and p.piece_type == chess.PAWN:
                seq.append(p.color)
        if any(seq[i] == chess.BLACK and seq[i + 1] == chess.WHITE for i in range(len(seq) - 1)):
            n += 1
    return n


class Tracker:
    def __init__(self):
        self.board = chess.Board()
        self.O = 8
        self.c = self.q = 0
        self.qw = self.qb = 0
        self.W = self.B = 0
        self.violations = []

    def push(self, mv):
        b = self.board
        cap = b.is_capture(mv)
        victim_pawn = False
        if cap:
            if b.is_en_passant(mv):
                victim_pawn = True
                victim_color = not b.turn
            else:
                v = b.piece_at(mv.to_square)
                victim_pawn = v.piece_type == chess.PAWN
                victim_color = v.color
        if mv.promotion:
            if b.turn == chess.WHITE:
                self.W += 1
            else:
                self.B += 1
        b.push(mv)
        if cap:
            self.c += 1
            if victim_pawn:
                self.q += 1
                if victim_color == chess.WHITE:
                    self.qw += 1
                else:
                    self.qb += 1
        O = opp_files(b)
        allowed = (1 + (1 if victim_pawn else 0)) if cap else 0
        if self.O - O > allowed:
            self.violations.append(f'ply {b.ply()}: O fell {self.O}->{O} (allowed {allowed}) {mv.uci()} {b.fen()}')
        if O < 8 - self.c - self.q:
            self.violations.append(f'ply {b.ply()}: O={O} < 8-c-q={8 - self.c - self.q} {b.fen()}')
        self.O = O

    def final_checks(self):
        b = self.board
        wp = len(b.pieces(chess.PAWN, chess.WHITE))
        bp = len(b.pieces(chess.PAWN, chess.BLACK))
        men = len(b.piece_map())
        c = 32 - men
        out = []
        if c != self.c:
            out.append(f'capture count {self.c} != 32-men {c}')
        if self.qw != 8 - wp - self.W or self.qb != 8 - bp - self.B:
            out.append('pawn bookkeeping (Lemma 2) failed')
        if wp + self.W > 8 or bp + self.B > 8:
            out.append('F_true failed')
        minopp = wp + self.W + bp + self.B - 8 - c
        if self.O < minopp:
            out.append(f'O_true failed: O={self.O} minopp={minopp}')
        if self.W > self.qb + c or self.B > self.qw + c:
            out.append('G_true failed')
        return out, minopp


def check_proof(line):
    p = line.split()
    t = Tracker()
    try:
        for san in p[8:]:
            t.push(t.board.parse_san(san))
    except Exception as e:  # noqa: BLE001
        return (' '.join(p[:4]), ['replay error: ' + str(e)], 0, 0, 0)
    goal = ' '.join(p[:4])
    got = ' '.join(t.board.fen(en_passant='legal').split()[:4])
    fin, minopp = t.final_checks()
    errs = t.violations + fin + ([] if got == goal else [f'final {got} != {goal}'])
    return (goal, errs, len(p) - 8, t.O - max(0, minopp), t.W + t.B)


def random_game(args):
    seed, bias = args
    rng = random.Random(seed)
    t = Tracker()
    for _ in range(600):
        moves = list(t.board.legal_moves)
        if not moves or t.board.is_insufficient_material():
            break
        caps = [m for m in moves if t.board.is_capture(m)]
        proms = [m for m in moves if m.promotion]
        if proms and rng.random() < 0.5:
            mv = rng.choice(proms)
        elif caps and rng.random() < bias:
            mv = rng.choice(caps)
        else:
            mv = rng.choice(moves)
        t.push(mv)
    fin, minopp = t.final_checks()
    return (seed, t.violations + fin, t.board.ply(), t.O - max(0, minopp), t.W + t.B)


def report(results, label):
    bad = [r for r in results if r[1]]
    plies = sum(r[2] for r in results)
    slack0 = sum(1 for r in results if r[3] == 0)
    proms = sum(r[4] for r in results)
    print(f'{label}: {len(results)} games, {plies} plies checked, {proms} promotions; violations in {len(bad)} games; '
          f'final O - max(0,minopp_true) = 0 (tight) in {slack0} games')
    for r in bad[:20]:
        print('  ', r[0], r[1][:3])


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'proofs':
        lines = []
        for path in sys.argv[2:]:
            for l in open(path, encoding='utf-8', errors='replace'):
                p = l.split()
                if len(p) > 8 and p[6] == 'legal:' and p[7] == 'proof:':
                    lines.append(l)
        seen, uniq = set(), []
        for l in lines:
            k = ' '.join(l.split()[:4])
            if k not in seen:
                seen.add(k)
                uniq.append(l)
        with Pool(12) as pool:
            res = pool.map(check_proof, uniq, chunksize=64)
        report(res, f'proof games ({len(lines)} lines, {len(uniq)} distinct positions)')
    else:
        n, seed = int(sys.argv[2]), int(sys.argv[3])
        bias = float(sys.argv[4]) if len(sys.argv) > 4 else 0.7
        with Pool(12) as pool:
            res = pool.map(random_game, [(seed * 1000003 + i, bias) for i in range(n)], chunksize=32)
        report(res, f'random games (seed {seed}, capture bias {bias})')
