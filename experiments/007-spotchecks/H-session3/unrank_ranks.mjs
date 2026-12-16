// V-H: unrank a file of ranks with the session-1 port (tromp_cpr.mjs); prints one 6-field FEN per line.
import fs from 'node:fs';
import { unrankFEN } from '../../001-tromp-reproduction/tromp_cpr.mjs';
const out = [];
for (const l of fs.readFileSync(process.argv[2], 'utf8').split(/\r?\n/)) {
  if (!l.trim()) continue;
  out.push(unrankFEN(BigInt(l.trim())));
}
fs.writeFileSync(process.argv[3], out.join('\n') + '\n');
console.log(`unranked ${out.length}`);
