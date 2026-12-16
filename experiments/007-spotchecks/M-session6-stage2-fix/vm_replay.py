"""V-M (session 6 review): independent replay of every `legal:` proof game in a pipeline run directory.

Own code (shares nothing with pipeline.py / retro.py except python-chess as the move generator):
  * every proof token must parse (python-chess parse_san) to a move that is in board.legal_moves; null moves
    ("--", "0000", "Z0", "@@@@", which parse_san accepts) are rejected explicitly;
  * the final 4-field FEN is built independently: placement + side to move from the board, castling rights from my
    own tracking of the move list (a right dies when its king moves or when anything moves from / to its rook's corner
    square), e.p. square only if the last move was a double pawn push AND a legal e.p. capture exists (D1);
    it is also compared with python-chess's own fen(en_passant='legal');
  * attribution: every line's 4-field FEN must equal the goal it is claimed for (its own first 4 fields), and every
    proved position in results/s2_results.txt (or the batch/retry/fallback finals) must be one of the selected
    candidates in s2/selected.tsv (by the 4-field FEN of the stage-1 line); fallback predecessor proofs are checked to
    end in the predecessor named in preds.tsv;
  * no stage-2 file may contain a line whose status is `illegal`;
  * the result is compared with the run's results/replay.tsv (if present).
Usage: python -I vm_replay.py <rundir> [<rundir> ...]
"""
import sys, os, glob
import chess

NULLS = {'--', '0000', 'Z0', '@@@@'}
CORNER = {chess.A1: 'Q', chess.H1: 'K', chess.A8: 'q', chess.H8: 'k'}


def fen4(line):
    return ' '.join(line.split()[:4])


def status(line):
    p = line.split()
    return p[6].rstrip(':') if len(p) > 6 else 'missing'


def replay(tokens):
    """Returns (my_fen4, python-chess fen4, error or None)."""
    b = chess.Board()
    rights = set('KQkq')
    last = None
    for t in tokens:
        if t in NULLS:
            return None, None, f'null move token {t!r}'
        try:
            m = b.parse_san(t)
        except Exception as e:  # noqa: BLE001
            return None, None, f'bad move {t!r}: {e}'
        if m == chess.Move.null() or m not in b.legal_moves:
            return None, None, f'not a legal move {t!r}'
        piece = b.piece_at(m.from_square)
        if piece.piece_type == chess.KING:
            rights -= ({'K', 'Q'} if piece.color == chess.WHITE else {'k', 'q'})
        for sq in (m.from_square, m.to_square):
            if sq in CORNER:
                rights.discard(CORNER[sq])
        last = (piece, m)
        b.push(m)
    cast = ''.join(c for c in 'KQkq' if c in rights) or '-'
    ep = '-'
    if last is not None:
        piece, m = last
        if piece.piece_type == chess.PAWN and abs(chess.square_rank(m.to_square) - chess.square_rank(m.from_square)) == 2:
            mid = (m.from_square + m.to_square) // 2
            if any(b.is_en_passant(x) for x in b.legal_moves) and b.ep_square == mid:
                ep = chess.square_name(mid)
    mine = f'{b.board_fen()} {"w" if b.turn else "b"} {cast} {ep}'
    pc = ' '.join(b.fen(en_passant='legal').split()[:4])
    return mine, pc, None


def check_line(line):
    p = line.split()
    if len(p) < 8 or p[6] != 'legal:' or p[7] != 'proof:':
        return False, 'not a legal: proof: line'
    mine, pc, err = replay(p[8:])
    if err:
        return False, err
    if mine != pc:
        return False, f'my FEN {mine} != python-chess {pc}'
    if mine != fen4(line):
        return False, f'ends in {mine}, not {fen4(line)}'
    return True, f'{len(p) - 8} plies'


def main(run):
    print(f'=== {run}')
    sel_path = os.path.join(run, 's2', 'selected.tsv')
    selected = set()
    if os.path.exists(sel_path):
        for l in open(sel_path, encoding='utf-8'):
            if l.strip():
                selected.add(fen4(l.rstrip('\n').split('\t', 4)[4]))
    print(f'selected candidates: {len(selected)}')
    files = sorted(glob.glob(os.path.join(run, 's2', 'batches', '*', 'final.txt')))
    files += sorted(glob.glob(os.path.join(run, 's2', 'retry_seed*', '*', 'final.txt')))
    fb_final = sorted(glob.glob(os.path.join(run, 's2', 'fallback', '*', 'final.txt')))
    fb_pred = sorted(glob.glob(os.path.join(run, 's2', 'fallback', '*', 'p*', 'final.txt')))
    res = os.path.join(run, 'results', 's2_results.txt')
    groups = [('stage-2 batches + retries', files), ('fallback finals', fb_final), ('fallback predecessor runs', fb_pred)]
    if os.path.exists(res):
        groups.append(('results/s2_results.txt', [res]))
    bad = 0
    mine_res = {}
    for name, fl in groups:
        n_lines = n_legal = n_ok = n_illegal = 0
        stat = {}
        for f in fl:
            for l in open(f, encoding='utf-8'):
                l = l.strip()
                if not l:
                    continue
                n_lines += 1
                s = status(l)
                stat[s] = stat.get(s, 0) + 1
                if s == 'illegal':
                    n_illegal += 1
                    bad += 1
                    print(f'  ILLEGAL STATUS in {f}: {l[:120]}')
                if s != 'legal':
                    continue
                n_legal += 1
                ok, info = check_line(l)
                if name == 'fallback predecessor runs':
                    # the predecessor run must be for the predecessor named in preds.tsv at that index
                    fdir = os.path.dirname(os.path.dirname(f))
                    i = int(os.path.basename(os.path.dirname(f))[1:])
                    preds = [x.split('\t')[0] for x in open(os.path.join(fdir, 'preds.tsv'), encoding='utf-8') if x.strip()]
                    if preds[i] != fen4(l):
                        ok, info = False, f'predecessor run {f} is for {fen4(l)}, preds.tsv says {preds[i]}'
                elif selected and fen4(l) not in selected:
                    ok, info = False, f'proved position is not a selected candidate: {fen4(l)}'
                if ok:
                    n_ok += 1
                else:
                    bad += 1
                    print(f'  FAIL {os.path.relpath(f, run)}: {fen4(l)}: {info}')
                if name == 'results/s2_results.txt':
                    mine_res[fen4(l)] = ok
                elif name != 'fallback predecessor runs' and not os.path.exists(res):
                    mine_res[fen4(l)] = mine_res.get(fen4(l), False) or ok
        print(f'{name}: {len(fl)} files, {n_lines} lines, statuses {stat}; legal lines {n_legal}, replayed OK {n_ok}; '
              f'illegal statuses {n_illegal}')
    rp = os.path.join(run, 'results', 'replay.tsv')
    if os.path.exists(rp):
        theirs = {}
        for l in open(rp, encoding='utf-8'):
            p = l.rstrip('\n').split('\t')
            if len(p) == 3:
                theirs[p[0]] = p[1] == 'OK'
        if mine_res:
            agree = mine_res == theirs
            print(f'replay.tsv: {len(theirs)} entries ({sum(theirs.values())} OK); mine on s2_results.txt: {len(mine_res)} '
                  f'({sum(mine_res.values())} OK); identical verdicts: {agree}')
            if not agree:
                bad += 1
        else:
            print(f'replay.tsv: {len(theirs)} entries ({sum(theirs.values())} OK) (no s2_results.txt to compare)')
    print(f'RESULT {run}:', 'PASS' if bad == 0 else f'FAIL ({bad} problems)')
    return bad


if __name__ == '__main__':
    tot = sum(main(r) for r in sys.argv[1:])
    print('OVERALL:', 'PASS' if tot == 0 else f'FAIL ({tot})')
