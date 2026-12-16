// Session 3, experiment 015: Monte Carlo cross-check of the bishop-colour count from Tromp's uniform 1M sample.
// A uniform draw from cpr's space hits position x with probability m(x)/N. The refined space counts x with
// multiplicity m'(x) = #urChoices with minOpp' (colour-refined promotions), or 0 if x fails the refined army
// guards. So N' = N * E[m'(x)/m(x)]  (exact up to the C6 slice, where cpr's m differs from urChoices; 0.013% of N).
// Usage: node mc_check.mjs <sortedRnd1mFENs>   -> prints mean, SE, N' estimate and 95% CI, plus tallies.
import fs from 'node:fs';
import { readFEN, urChoices } from '../001-tromp-reproduction/tromp_cpr.mjs';

const N = 8726713169886222032347729969256422370854716254;
const isDark = (sq) => (((sq % 8) & 1) !== ((Math.floor(sq / 8)) & 1));
const pop2 = (x) => (x & 1) + ((x >> 1) & 1);

function mults(pos, colour) {
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const cM = pos.castlings;
  const wfr = pop2((cM >> 2) & 3), bfr = pop2(cM & 3);
  const fxp = pos.enPassant === 0 ? 0 : 1;
  const c = { P: -fxp, p: -fxp, Q: 0, R: -wfr, N: 0, q: 0, r: -bfr, n: 0, BL: 0, BD: 0, bL: 0, bD: 0 };
  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq];
    if (ch === 'B') c[isDark(sq) ? 'BD' : 'BL']++;
    else if (ch === 'b') c[isDark(sq) ? 'bD' : 'bL']++;
    else if (ch in c) c[ch]++;
  }
  const wb = c.BL + c.BD, bb = c.bL + c.bD;
  const wbp = colour ? Math.max(0, c.BL - 1) + Math.max(0, c.BD - 1) : Math.max(0, wb - 2);
  const bbp = colour ? Math.max(0, c.bL - 1) + Math.max(0, c.bD - 1) : Math.max(0, bb - 2);
  const wproms = Math.max(0, c.Q - 1) + Math.max(0, c.R - (2 - wfr)) + wbp + Math.max(0, c.N - 2);
  const bproms = Math.max(0, c.q - 1) + Math.max(0, c.r - (2 - bfr)) + bbp + Math.max(0, c.n - 2);
  const wp = c.P, bp = c.p;
  const np = 8 - fxp;
  if (wp + wproms > np || bp + bproms > np) return 0;
  const wtot = fxp + wfr + wp + 1 + c.Q + c.R + wb + c.N;
  const btot = fxp + bfr + bp + 1 + c.q + c.r + bb + c.n;
  const caps = 32 - wtot - btot;
  const maxuwp = np - bp - bproms + caps - wproms;
  const maxubp = np - wp - wproms + caps - bproms;
  if (maxuwp < 0 || maxubp < 0) return 0;
  const minOpp = fxp + wp - maxuwp;
  const pep = pos.enPassant === 0 ? 0 : wtm ? pos.enPassant + 8 : pos.enPassant - 8;
  return urChoices(wtm, pep, minOpp, diag).length;
}

const lines = fs.readFileSync(process.argv[2], 'utf8').split(/\r?\n/).filter((l) => l.trim());
let n = 0, s = 0, s2 = 0, mismatchTromp = 0, zero = 0, up = 0, down = 0;
for (const l of lines) {
  const pos = readFEN(l.split('\t')[0]);
  const m = pos.num1;
  const mT = mults(pos, false);          // must reproduce cpr's reported multiplicity
  if (mT !== m) mismatchTromp++;
  const m2 = mults(pos, true);
  if (m2 === 0) zero++; else if (m2 > m) up++; else if (m2 < m) down++;
  const r = m2 / m;
  n++; s += r; s2 += r * r;
}
const mean = s / n, sd = Math.sqrt((s2 - n * mean * mean) / (n - 1)), se = sd / Math.sqrt(n);
console.log(`n=${n}  Tromp-rule multiplicity mismatches vs cpr num1: ${mismatchTromp}`);
console.log(`refined m'=0: ${zero}  m'>m: ${up}  0<m'<m: ${down}`);
console.log(`mean m'/m = ${mean.toFixed(6)}  SE ${se.toExponential(3)}`);
console.log(`N' estimate = ${(N * mean).toExponential(6)}  95% CI [${(N * (mean - 1.96 * se)).toExponential(6)}, ${(N * (mean + 1.96 * se)).toExponential(6)}]`);
