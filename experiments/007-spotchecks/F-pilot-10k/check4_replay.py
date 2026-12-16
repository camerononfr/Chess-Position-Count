"""Check 4: survivor/verdict bookkeeping and python-chess replay of every texel proof game.
Usage: python -I check4_replay.py <009 dir>
Writes per-row results to check4_rows.tsv in the current directory."""
import sys, os, collections, chess

exp = sys.argv[1]
rows = []
with open(os.path.join(exp, "sample_10k_stage0.tsv"), encoding="utf-8") as f:
    f.readline()
    for l in f:
        rows.append(l.rstrip("\r\n").split("\t"))
surv = [l.rstrip("\r\n") for l in open(os.path.join(exp, "survivors.fen"), encoding="utf-8") if l.strip()]
unk_rows = [r for r in rows if r[4] == "unknown"]
print(f"survivors.fen lines={len(surv)} distinct={len(set(surv))}; tsv 'unknown' rows={len(unk_rows)}")
print("survivors.fen == tsv unknown rows (same order, '<fen4> 0 1'):",
      surv == [r[2] + " 0 1" for r in unk_rows])

tex_lines = [l.rstrip("\r\n") for l in open(os.path.join(exp, "texel_final_out.txt"), encoding="utf-8") if l.strip()]
verdicts = collections.defaultdict(list)
for l in tex_lines:
    t = l.split(" ")
    verdicts[" ".join(t[:6])].append(t)
print(f"texel_final_out.txt non-blank lines={len(tex_lines)}; distinct 6-field FENs={len(verdicts)}")
missing = [s for s in surv if s not in verdicts]
multi = [s for s in surv if len(verdicts.get(s, [])) > 1]
extra = [k for k in verdicts if k not in set(surv)]
print(f"survivors without a verdict={len(missing)}; with >1 verdict={len(multi)}; verdict lines not in survivors={len(extra)}")
print("texel output order == survivors order:", [" ".join(l.split(" ")[:6]) for l in tex_lines] == surv)

split = collections.Counter()
ok = bad = 0
repl_issues = []
out = open("check4_rows.tsv", "w", newline="\n", encoding="utf-8")
out.write("idx\tfen4\tverdict\treplay\tplies\tfinal4\n")
idx_of = {r[2]: r[0] for r in unk_rows}
tgt_feats = collections.Counter()
for s in surv:
    t = verdicts[s][0]
    v = t[6]
    split[v] += 1
    fen4 = " ".join(s.split(" ")[:4])
    if v != "legal:":
        out.write(f"{idx_of[fen4]}\t{fen4}\t{v}\t-\t-\t-\n")
        continue
    assert t[7] == "proof:", t[:9]
    moves = [m for m in t[8:] if m]
    b = chess.Board()
    status, note = "PASS", ""
    try:
        for i, san in enumerate(moves):
            if b.is_game_over(claim_draw=False):
                status, note = "FAIL", f"game over before ply {i+1}: {b.outcome()}"
                break
            mv = b.parse_san(san)           # raises unless san names exactly one legal move
            b.push(mv)
    except Exception as e:
        status, note = "FAIL", f"{type(e).__name__}: {e}"
    final4 = " ".join(b.fen(en_passant="legal").split()[:4])
    if status == "PASS" and final4 != fen4:
        status, note = "FAIL", "final FEN differs"
    if status == "PASS" and (b.is_fivefold_repetition() or b.is_seventyfive_moves()):
        note = "final position is an automatic-draw state"
    if status == "PASS":
        ok += 1
    else:
        bad += 1
        repl_issues.append((idx_of[fen4], fen4, note))
    f = fen4.split()
    tgt_feats[("castling", f[2] != "-")] += 1
    tgt_feats[("ep", f[3] != "-")] += 1
    out.write(f"{idx_of[fen4]}\t{fen4}\t{v}\t{status}{(' ' + note) if note else ''}\t{len(moves)}\t{final4}\n")
out.close()
print("verdict split:", dict(split))
print(f"proof replays: PASS {ok}, FAIL {bad}")
for x in repl_issues:
    print("  FAIL", *x)
print("legal targets with castling rights / EP square:", dict(sorted(tgt_feats.items())))
