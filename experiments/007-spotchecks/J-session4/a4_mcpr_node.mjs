// V-J Part A.4: count in-space urpositions of each position with the session-1 Node port of Tromp's Ranking.hs.
// For a 6-field FEN with multiplicity num1, try every num0 = 0..num1-1: rankFEN (throws for urpositions outside
// cpr's space, like Tromp's `cpr rank`), then unrankFEN(rank) must give back exactly the same 6-field FEN.
// m_cpr_node = number of num0 that round-trip. Independent of cprgen's multiplicities() code.
// Usage: node a4_mcpr_node.mjs <fenFile> [maxLines] > out.txt     (prints "num1 m_cpr_node errors" per line)
import fs from 'node:fs';
import { rankFEN, unrankFEN } from '../../001-tromp-reproduction/tromp_cpr.mjs';

const N = 8726713169886222032347729969256422370854716254n;
const lines = fs.readFileSync(process.argv[2], 'utf8').split(/\r?\n/).filter((l) => l.trim().length > 0);
const maxL = Math.min(lines.length, Number(process.argv[3] ?? lines.length));
const out = [];
for (let i = 0; i < maxL; i++) {
  const f = lines[i].trim().split(/\s+/);
  const num1 = Number(f[5]);
  let ok = 0;
  const errs = [];
  for (let k = 0; k < num1; k++) {
    const fen = `${f[0]} ${f[1]} ${f[2]} ${f[3]} ${k} ${num1}`;
    try {
      const r = rankFEN(fen);
      if (r < 0n || r >= N) { errs.push(`k${k}:range`); continue; }
      const back = unrankFEN(r);
      if (back === fen) ok++; else errs.push(`k${k}:roundtrip`);
    } catch (e) {
      errs.push(`k${k}:${String(e.message).split(':')[0].replace(/\s+/g, '_')}`);
    }
  }
  out.push(`${num1} ${ok} ${errs.join(',') || '-'}`);
}
process.stdout.write(out.join('\n') + '\n');
