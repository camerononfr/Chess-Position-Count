// Every proven-legal position must have refined multiplicity m' >= 1 (zero false rejections).
// Usage: node legal_corpus_check.mjs <file with 'FEN(6 fields) legal: ...' lines or plain 4/6-field FENs> ...
import fs from 'node:fs';
import { readFEN } from '../001-tromp-reproduction/tromp_cpr.mjs';
import { multsExport } from './mc_check_lib.mjs';
let tot = 0, zero = 0;
for (const file of process.argv.slice(2)) {
  for (const l of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const p = l.trim().split(/\s+/);
    if (p.length < 4) continue;
    if (p.length >= 7 && p[6] !== 'legal:') continue;
    const fen = p.slice(0, 4).join(' ') + ' 0 1';
    const pos = readFEN(fen);
    tot++;
    if (multsExport(pos, true) === 0) { zero++; console.log('ZERO', fen); }
  }
}
console.log(`legal positions checked: ${tot}; refined multiplicity 0: ${zero}`);
