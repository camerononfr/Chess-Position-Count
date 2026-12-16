// Session 4, experiment 016: unrank a list of decimal ranks with the session-1 Node port (reference for cprgen).
// Usage: node node_unrank.mjs <ranksFile> > fens.txt
import fs from 'node:fs';
import { unrankFEN } from '../001-tromp-reproduction/tromp_cpr.mjs';
const lines = fs.readFileSync(process.argv[2], 'utf8').split(/\r?\n/).filter((l) => l.trim().length > 0);
const out = [];
for (const l of lines) out.push(unrankFEN(BigInt(l.trim())));
process.stdout.write(out.join('\n') + '\n');
