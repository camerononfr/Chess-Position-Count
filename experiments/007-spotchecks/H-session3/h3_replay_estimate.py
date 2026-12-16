"""V-H, items H3(a) and H3(b).
(a) Replay every 'legal: proof:' line of the given texel output files from the standard start with python-chess
    (each SAN must parse to a legal move); the final 4-field FEN (e.p. only if a legal e.p. capture exists, D1)
    must equal the claimed position.
(b) Recompute the 10k-pilot estimate from sample_10k_stage0.tsv: a draw is legal only if a proof game for its
    position replayed OK in (a); L = N/n * sum_legal 1/m, SE from the sample sd (n-1), 95% CI with 1.959964.
    m is the tsv's multiplicity; we also recompute m with our own mult.py (head = urChoices count, cpr = rankable).
Usage: python -I h3_replay_estimate.py <sample_10k_stage0.tsv> <proof files...>
"""
import sys, os, math
from fractions import Fraction
import chess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mult import multiplicity

N = 8726713169886222032347729969256422370854716254
key4 = lambda s: ' '.join(s.split()[:4])

def replay(sans):
    b = chess.Board()
    for tok in sans:
        mv = b.parse_san(tok)
        if mv not in b.legal_moves:
            raise ValueError(f'illegal move {tok}')
        b.push(mv)
    return key4(b.fen(en_passant='legal')), len(sans)

tsv, *proof_files = sys.argv[1:]
proven = {}
texel_verdict = {}
for path in proof_files:
    ok = bad = 0
    for line in open(path, encoding='utf-8'):
        p = line.split()
        if len(p) < 7:
            continue
        goal = key4(line)
        if p[6] != 'legal:':
            texel_verdict.setdefault(goal, p[6].rstrip(':'))
            continue
        assert p[7] == 'proof:'
        try:
            got, plies = replay(p[8:])
        except Exception as e:  # noqa: BLE001
            bad += 1
            print(f'  BAD {goal}: {e}')
            continue
        if got == goal:
            ok += 1
            proven[goal] = plies
            if 'unknowns' in path:
                print(f'  OK  {plies:4d} plies  {goal}   ({os.path.basename(path)})')
        else:
            bad += 1
            print(f'  BAD final {got} != {goal}')
    print(f'{path}: replayed OK {ok}, failed {bad}')

rows = [l.rstrip('\n').split('\t') for l in open(tsv, encoding='utf-8')][1:]
n = len(rows)
S = Fraction(0); S2 = Fraction(0); Sc = Fraction(0); S2c = Fraction(0)
nlegal = nunknown = nill = 0; mism_head = mism_cpr = 0
for r in rows:
    fen, m, st = r[2], int(r[3]), r[4]
    k = key4(fen)
    mh = multiplicity(k, 'tromp', 'head')
    mc = multiplicity(k, 'tromp', 'cpr')
    mism_head += mh != m
    mism_cpr += mc != m
    if st == 'illegal':
        nill += 1
    elif k in proven:
        nlegal += 1
        S += Fraction(1, m); S2 += Fraction(1, m * m)
        Sc += Fraction(1, mc); S2c += Fraction(1, mc * mc)
    elif texel_verdict.get(k) == 'illegal':
        nill += 1
    else:
        nunknown += 1
print(f'n={n}: legal {nlegal}, illegal {nill}, unknown {nunknown}')
print(f'own multiplicity vs tsv mult: head-rule mismatches {mism_head}, cpr-rule mismatches {mism_cpr}')
for label, s, s2 in (('tsv m', S, S2), ('own cpr m', Sc, S2c)):
    mean = s / n
    var = (s2 - n * mean * mean) / (n - 1)
    L = N * float(mean)
    se = N * math.sqrt(float(var) / n)
    print(f'{label:10s} sum 1/m = {s}  L = {L:.6e}  SE = {se:.6e}  95% CI [{L - 1.959964 * se:.6e}, {L + 1.959964 * se:.6e}]')
