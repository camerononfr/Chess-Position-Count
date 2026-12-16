// Session 3, experiment 013: multi-label illegality features for uniform samples of Tromp's space.
// Every feature is computed INDEPENDENTLY (not first-match), so marginal shares can be measured.
// Usage: node features.mjs <fenFile> <startLine> <endLine> > out.tsv
//   fenFile: one FEN per line (6 fields; field 6 = Tromp multiplicity), optional tab + text after.
// Columns: see HEADER below. Feature semantics (all are necessary conditions for ILLEGALITY,
// i.e. 1 means "this rule says illegal"), except the descriptive columns marked (info).
import fs from 'node:fs';
import { readFEN, checksOn, mkOpps, trompResearch } from '../001-tromp-reproduction/tromp_cpr.mjs';
import { hasStrictlyLegalEP, hasPossibleLastMove } from '../002-pilot-pipeline/classifier.mjs';

const EMPTY = '.';
const isDark = (sq) => (((sq % 8) & 1) !== ((Math.floor(sq / 8)) & 1));

// Min captures needed to place pawns on their files from distinct start files (same DP as classifier.mjs)
function minPawnCapturesDP(pawns) {
  const n = pawns.length;
  if (n === 0) return 0;
  if (n > 8) return Infinity;
  const INF = 1e9;
  let dp = new Int32Array(256).fill(INF);
  dp[0] = 0;
  for (let i = 0; i < n; i++) {
    const { file, maxDist, fixedFile } = pawns[i];
    const next = new Int32Array(256).fill(INF);
    for (let mask = 0; mask < 256; mask++) {
      const cur = dp[mask];
      if (cur >= INF) continue;
      for (let s = 0; s < 8; s++) {
        if (mask & (1 << s)) continue;
        if (fixedFile !== undefined && s !== fixedFile) continue;
        const d = Math.abs(s - file);
        if (d > maxDist) continue;
        const nm = mask | (1 << s);
        if (cur + d < next[nm]) next[nm] = cur + d;
      }
    }
    dp = next;
  }
  let best = INF;
  for (let m = 0; m < 256; m++) if (dp[m] < best) best = dp[m];
  return best >= INF ? Infinity : best;
}

// Budget tests of classifier.mjs, parametrised by which refinements are on:
//   colour: count light/dark bishops separately (1 original bishop of each colour per side)
//   trapped: original bishop sealed by unmoved b/d or e/g pawns is unavailable unless still home
//   Returns {prom, capProm, opp} booleans (true = budget violated).
function budgets(diag, colour, trapped) {
  let wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0;
  let bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq];
    if (ch === EMPTY) continue;
    const dark = isDark(sq);
    switch (ch) {
      case 'P': wP++; break; case 'Q': wQ++; break; case 'R': wR++; break; case 'N': wN++; break;
      case 'B': wB++; if (dark) wDB++; else wLB++; break;
      case 'p': bP++; break; case 'q': bQ++; break; case 'r': bR++; break; case 'n': bN++; break;
      case 'b': bB++; if (dark) bDB++; else bLB++; break;
    }
  }
  const wTot = 1 + wP + wQ + wR + wB + wN, bTot = 1 + bP + bQ + bR + bB + bN;
  let wOrigDB = 1, wOrigLB = 1, bOrigLB = 1, bOrigDB = 1;
  if (trapped) {
    wOrigDB = (diag[49] === 'P' && diag[51] === 'P' && diag[58] !== 'B') ? 0 : 1;
    wOrigLB = (diag[52] === 'P' && diag[54] === 'P' && diag[61] !== 'B') ? 0 : 1;
    bOrigLB = (diag[9] === 'p' && diag[11] === 'p' && diag[2] !== 'b') ? 0 : 1;
    bOrigDB = (diag[12] === 'p' && diag[14] === 'p' && diag[5] !== 'b') ? 0 : 1;
  }
  const wBP = colour ? Math.max(0, wLB - wOrigLB) + Math.max(0, wDB - wOrigDB) : Math.max(0, wB - wOrigLB - wOrigDB);
  const bBP = colour ? Math.max(0, bLB - bOrigLB) + Math.max(0, bDB - bOrigDB) : Math.max(0, bB - bOrigLB - bOrigDB);
  const wProms = Math.max(0, wQ - 1) + Math.max(0, wR - 2) + wBP + Math.max(0, wN - 2);
  const bProms = Math.max(0, bQ - 1) + Math.max(0, bR - 2) + bBP + Math.max(0, bN - 2);
  const wpx = 8 - wP - wProms, bpx = 8 - bP - bProms;
  const caps = 32 - wTot - bTot;
  const maxuwp = bpx + caps - wProms, maxubp = wpx + caps - bProms;
  const prom = wpx < 0 || bpx < 0;
  const capProm = !prom && (maxuwp < 0 || maxubp < 0);
  let opp = false;
  if (!prom && !capProm) {
    const minopp = Math.max(0, wP - maxuwp);
    const nOppFiles = mkOpps(diag).filter((l) => l.length > 0).length;
    opp = nOppFiles < minopp;
  }
  return { prom, capProm, opp, any: prom || capProm || opp, wTot, bTot };
}

function pawnCapBudget(diag, wTot, bTot) {
  const wl = [], bl = [];
  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq], row = Math.floor(sq / 8), file = sq % 8;
    if (ch === 'P') wl.push({ file, maxDist: 6 - row, fixedFile: row === 6 ? file : undefined });
    else if (ch === 'p') bl.push({ file, maxDist: row - 1, fixedFile: row === 1 ? file : undefined });
  }
  return minPawnCapturesDP(wl) > 16 - bTot || minPawnCapturesDP(bl) > 16 - wTot;
}

const chebyshev = (a, b) => Math.max(Math.abs((a % 8) - (b % 8)), Math.abs(Math.floor(a / 8) - Math.floor(b / 8)));

export const HEADER = [
  'idx', 'mult', 'tromp', // Tromp Legality.hs first-match reason (JS port, info)
  'adjK',                 // kings adjacent
  'ntmChk',               // side not to move in check (any)
  'ntmChkPN',             // ... by at least one pawn or knight (info)
  'ntmChkAdj',            // ... by at least one adjacent piece (distance 1, any type) (info)
  'ntmChkFar',            // ... only by sliders at distance >= 2 (info)
  'tmChecks',             // number of checkers of side to move (info)
  'tm3',                  // side to move in triple+ check
  'trompDbl',             // Tromp's 'Illegal Double Check' / 'Double Knight Check' (geometric double-check rules)
  'epBad',                // ep square set but no strictly legal ep capture
  'cornerB',              // bishop on a1/h1/a8/h8 behind its own unmoved b/g pawn
  'budColour',            // promotion/capture/opposing budget fails with bishop colours (no trapped-bishop rule)
  'budTrapped',           // ... fails with colours + trapped original bishops (superset of budColour)
  'pawnCap',              // pawn file displacement needs more captures than the enemy has lost
  'retro1',               // no possible last move (1-ply); only computed when adjK=ntmChk=tm3=0, else -1
];

export function features(fenLine, idx) {
  const fen = fenLine.split('\t')[0].trim();
  const pos = readFEN(fen);
  const diag = pos.diagram;
  const wk = diag.indexOf('K'), bk = diag.indexOf('k');
  const wtm = pos.sideToMove === 'w';
  const ktm = wtm ? wk : bk, kntm = wtm ? bk : wk;
  const adjK = chebyshev(wk, bk) <= 1 ? 1 : 0;
  const ntm = checksOn(diag, kntm);
  const tm = checksOn(diag, ktm);
  const ntmChk = ntm.length > 0 ? 1 : 0;
  const ntmChkPN = ntm.some(([ch]) => 'pPnN'.includes(ch)) ? 1 : 0;
  const ntmChkAdj = ntm.some(([, [x, y]]) => chebyshev(y * 8 + x, kntm) === 1) ? 1 : 0;
  const ntmChkFar = ntmChk && !ntmChkPN && !ntmChkAdj ? 1 : 0;
  const tm3 = tm.length >= 3 ? 1 : 0;
  const tr = trompResearch(pos);
  const trompDbl = /Illegal Double Check|Illegal Double Knight Check/.test(tr) ? 1 : 0;
  const epBad = pos.enPassant !== 0 && !hasStrictlyLegalEP(pos) ? 1 : 0;
  const cornerB = (diag[14] === 'p' && diag[7] === 'b') || (diag[9] === 'p' && diag[0] === 'b') ||
    (diag[54] === 'P' && diag[63] === 'B') || (diag[49] === 'P' && diag[56] === 'B') ? 1 : 0;
  const bc = budgets(diag, true, false);
  const bt = budgets(diag, true, true);
  const pawnCap = pawnCapBudget(diag, bt.wTot, bt.bTot) ? 1 : 0;
  let retro1 = -1;
  if (!adjK && !ntmChk && !tm3) retro1 = hasPossibleLastMove(pos) ? 0 : 1;
  return [idx, pos.num1, tr.split(/[\t(]/)[0].trim(), adjK, ntmChk, ntmChkPN, ntmChkAdj, ntmChkFar,
    tm.length, tm3, trompDbl, epBad, cornerB, bc.any ? 1 : 0, bt.any ? 1 : 0, pawnCap, retro1];
}

if (process.argv[1] && process.argv[1].endsWith('features.mjs')) {
  const [file, s, e] = process.argv.slice(2);
  const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/).filter((l) => l.trim().length > 0);
  const start = Number(s ?? 0), end = Math.min(Number(e ?? lines.length), lines.length);
  const out = [HEADER.join('\t')];
  for (let i = start; i < end; i++) out.push(features(lines[i], i).join('\t'));
  process.stdout.write(out.join('\n') + '\n');
}
