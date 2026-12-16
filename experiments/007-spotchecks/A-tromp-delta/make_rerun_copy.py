"""Create analyze_ep_bug_rerun.mjs from 004's analyze_ep_bug.mjs: redirect imports/outputs into
this folder and record every DeltaU draw + classifier verdict. No logic changes."""
src = open("../../004-tromp-ep-bug/analyze_ep_bug.mjs", encoding="utf-8").read()
BS = chr(92)
reps = [
 ("from '../001-tromp-reproduction/tromp_cpr.mjs'", "from '../../001-tromp-reproduction/tromp_cpr.mjs'"),
 ("from '../002-pilot-pipeline/classifier.mjs'", "from '../../002-pilot-pipeline/classifier.mjs'"),
 ("import path from 'node:path';", "import path from 'node:path';\nimport { fileURLToPath } from 'node:url'; // [007 rerun] added\nconst HERE = path.dirname(fileURLToPath(import.meta.url)); // [007 rerun] added"),
 ("const OUT_DIR = path.resolve('experiments/004-tromp-ep-bug');", "const OUT_DIR = path.join(HERE, 'rerun_out'); // [007 rerun] redirected output"),
 ("const REPO = path.resolve('external/ChessPositionRanking');", "const REPO = path.resolve(HERE, '../../../external/ChessPositionRanking'); // [007 rerun] absolute"),
 ("const dReasons = {};", "const dReasons = {};\nconst allDraws = []; // [007 rerun] added"),
 ("  dReasons[k] = (dReasons[k] || 0) + 1;", "  dReasons[k] = (dReasons[k] || 0) + 1;\n  allDraws.push({ idx: i, rank: deltaRanks[i].toString(), fen: writeFEN(pos), status: res.status, reason: res.reason, ...stats }); // [007 rerun] added"),
 ("console.log(`" + BS + "nExported", "fs.writeFileSync(path.join(OUT_DIR, 'delta_10k_all_draws.json'), JSON.stringify(allDraws)); // [007 rerun] added\nconsole.log(`" + BS + "nExported"),
]
for a, b in reps:
    assert src.count(a) == 1, repr(a)
    src = src.replace(a, b)
open("analyze_ep_bug_rerun.mjs", "w", encoding="utf-8", newline="\n").write(src)
print("ok")
