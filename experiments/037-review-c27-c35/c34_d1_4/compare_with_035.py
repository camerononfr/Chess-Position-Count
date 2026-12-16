"""Compare my independent C34 recounts with 035's saved summary (solve4_summary.json, retro_taxonomy.txt).
Prints MATCH / MISMATCH per compared integer.
"""
import json, re, os
HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, "..", "..", "035-exact-4man-count", "solve4_summary.json")))
fam = {f["name"]: f for f in S["families"]}

rows = {}
for line in open(os.path.join(HERE, "retro1_output.txt")):
    m = re.match(r"family K(\w)vK(\w) .* static wtm=(\d+) btm=(\d+) total=(\d+) \| no-1ply-predecessor wtm=(\d+) btm=(\d+) total=(\d+)", line)
    if m: rows[(m.group(1), m.group(2))] = (int(m.group(5)), int(m.group(8)))

res = []
def chk(label, mine, theirs):
    res.append(mine == theirs)
    print(f"{'MATCH   ' if mine == theirs else 'MISMATCH'} {label}: mine={mine} 035={theirs}")

for name, f in fam.items():
    m = re.fullmatch(r"K([QRBN])vK([QRBN])", name)
    if not m: continue
    x, y = m.group(1), m.group(2)
    if (x, y) not in rows: continue
    st, d1 = rows[(x, y)]
    if not f["sym"]:
        st2, d2 = rows[(y, x)]; st += st2; d1 += d2
    chk(f"{name} static (both colours)", st, f["static_full"])
    chk(f"{name} 1-ply unreachable", d1, f["u_1_full"])
    if f["u_2plus_full"] == 0:
        chk(f"{name} reached = static - U_1 (U_2+ = 0)", st - d1, f["reached_full"])

# depth-2 for KRvKB (my depth2_check found 20 per colour direction; Phi mirror doubles)
txt = open(os.path.join(HERE, "depth2_KRvKB_output.txt")).read()
m = re.search(r"dead at depth 2=(\d+)", txt)
if m:
    chk("KRvKB depth-2 unreachable (x2 colour mirror)", 2 * int(m.group(1)), fam["KRvKB"]["u_2plus_full"])
    chk("KRvKB reached = static - U_1 - U_2", fam["KRvKB"]["static_full"] - fam["KRvKB"]["u_1_full"] - 2 * int(m.group(1)), fam["KRvKB"]["reached_full"])

ep = open(os.path.join(HERE, "ep_castling_static_output.txt")).read()
m = re.search(r"static D1 e.p. positions = (\d+); pre-push illegal = (\d+); rest = (\d+)", ep)
chk("e.p. static", int(m.group(1)), S["ep_static_full"])
chk("e.p. pre-push illegal (U_1 EP)", int(m.group(2)), S["ep_u1_full"])
chk("e.p. reachable (static - U_1; 035: 0 deeper)", int(m.group(3)), S["ep_reached_full"])
m = re.search(r"static = (\d+); locked-only STM = (\d+); general STM = (\d+); rest = (\d+)", ep)
chk("castling static", int(m.group(1)), S["castling_static_full"])
chk("castling STM theorem", int(m.group(3)), S["castling_u_stm_full"])
cr = open(os.path.join(HERE, "castling_retro1_output.txt")).read()
m = re.search(r"no 1-ply predecessor=(\d+)  => 1-ply-alive=(\d+)", cr)
chk("castling 1-ply unreachable", int(m.group(1)), S["castling_u1_full"])
chk("castling reachable (035: 0 deeper)", int(m.group(2)), S["castling_reached_full"])
print(f"compared {len(res)} integers: {sum(res)} match, {len(res) - sum(res)} mismatch")
