"""V-H, item H3(c): compare session 3's native-build outputs (D:\\tools\\tmp\\s3\\golden) with Tromp's golden files,
ignoring CR/LF differences. Reports line counts, identical / number of differing lines, sha256 of LF-normalised
content. Usage: python -I h3c_golden_diff.py <golden_out_dir> <ChessPositionRanking dir>"""
import sys, os, hashlib, time

out, repo = sys.argv[1:3]
pairs = []
for s in ('100', '1k', '10k'):
    pairs.append((f'testRnd{s}Ranks', f'sortedRnd{s}Ranks', 'randomRs (expected to differ: random-1.3.1 vs 1.1)'))
for s in ('100', '1k', '10k', '100k', '1m'):
    pairs.append((f'testRnd{s}FENs', f'sortedRnd{s}FENs', 'cpr unrank'))
    pairs.append((f'testRnd{s}FENsRanked', f'sortedRnd{s}Ranks', 'cpr rank'))
for s in ('100', '1k', '10k'):
    pairs.append((f'testRnd{s}Research', f'sortedRnd{s}Research', 'legal (Legality.hs)'))
pairs.append(('testRnd100kLegalFEN', 'sortedRnd100kLegalFENs', 'rank+unrank round trip'))
pairs.append(('testRnd1mLegalFEN', 'sortedRnd1mLegalFENs', 'rank+unrank round trip'))

def lines(path):
    with open(path, 'rb') as f:
        data = f.read().replace(b'\r\n', b'\n')
    return data, data.split(b'\n')

for got, exp, what in pairs:
    gp, ep = os.path.join(out, got), os.path.join(repo, exp)
    if not os.path.exists(gp):
        print(f'{got:24s} vs {exp:24s} [{what}]: output not present')
        continue
    age = time.time() - os.path.getmtime(gp)
    gd, gl = lines(gp)
    ed, el = lines(ep)
    ng, ne = len(gl) - (gl[-1] == b''), len(el) - (el[-1] == b'')
    if gd == ed:
        verdict = 'IDENTICAL'
    else:
        diff = sum(1 for a, b in zip(gl, el) if a != b) + abs(len(gl) - len(el))
        verdict = f'DIFFERENT ({diff} differing line positions)'
        if ng < ne:
            pre = all(a == b for a, b in zip(gl[:ng - 1], el[:ng - 1]))  # last line may be partial
            verdict += f'; output has {ng}/{ne} lines' + ('; all complete lines present match' if pre else '')
    note = f' (file modified {age:.0f}s ago: may still be being written)' if age < 300 else ''
    print(f'{got:24s} vs {exp:24s} [{what}]: {verdict}; lines {ng}/{ne}; '
          f'sha256(LF) {hashlib.sha256(gd).hexdigest()[:16]} / {hashlib.sha256(ed).hexdigest()[:16]}{note}')
