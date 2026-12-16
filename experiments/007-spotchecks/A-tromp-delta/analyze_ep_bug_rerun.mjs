// Experiment 004: Complete Analysis of Tromp's En Passant Opposing-Pair Discrepancy (Claim C6)
// 1. Exact audit of true m_cpr(P) vs reported m_rep(P) = m_full(P) across all 2,000,000 Tromp samples
//    (Texel.out.94903 + Texel.out.95544 + sortedRnd1mFENs).
// 2. Exact unranker & uniform sampler for the omitted slice DeltaU = U_full \ U_cpr
//    (size = 1,165,366,991,986,111,843,153,458,607,660,488,537,904,296), verified to match N_HEAD - N_CPR!
// 3. Samples n_delta = 10,000 uniform urpositions from DeltaU (fixed seed), runs sound static + 1-ply retro filter,
//    and exports survivors for native texelutil proofgame classification to compute the exact two-stratum unbiased
//    estimator of L = L_rank + L_omit = E[L_Tromp] + B_total!

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url'; // [007 rerun] added
const HERE = path.dirname(fileURLToPath(import.meta.url)); // [007 rerun] added
import {
  FAC,
  FP,
  fallingPower,
  mopps,
  ARMY_STATS,
  multFR,
  multEP,
  readFEN,
  writeFEN,
  mkOpps,
  urChoices,
  countAllChess,
} from '../../001-tromp-reproduction/tromp_cpr.mjs';
import { classifyStaticSound } from '../../002-pilot-pipeline/classifier.mjs';

const OUT_DIR = path.join(HERE, 'rerun_out'); // [007 rerun] redirected output
const REPO = path.resolve(HERE, '../../../external/ChessPositionRanking'); // [007 rerun] absolute
const N_CPR = 8726713169886222032347729969256422370854716254n;
const N_HEAD = 8727878536878208144190883427864082859392620550n;
const DELTA_N = N_HEAD - N_CPR;

const EMPTY = '.';
const PAWN_FREE = ',';
const EP_SYM = ':';
const PIECE_SYMBOLS = 'KQRBNkqrbn';

// Compute exact { minOpp, m_full, m_cpr, m_delta } for ANY 6-field position
export function exactEPStats(pos) {
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const cM = pos.castlings;
  const pop2 = (x) => (x & 1) + ((x >> 1) & 1);
  const wfr = pop2((cM >> 2) & 3);
  const bfr = pop2(cM & 3);
  const wfk = wfr === 0 ? 0 : 1;
  const bfk = bfr === 0 ? 0 : 1;
  const fxp = pos.enPassant === 0 ? 0 : 1;

  const syms = 'PpKQRBNkqrbn';
  const cnt = {};
  const initFix = [-fxp, -fxp, -wfk, 0, -wfr, 0, 0, -bfk, 0, -bfr, 0, 0];
  for (let i = 0; i < syms.length; i++) cnt[syms[i]] = initFix[i];
  for (const ch of diag) if (ch in cnt) cnt[ch]++;

  const wp = cnt['P'];
  const bp = cnt['p'];
  const [, wq, wr, wb, wn, , bq, br, bb, bn] = [
    cnt['K'], cnt['Q'], cnt['R'], cnt['B'], cnt['N'],
    cnt['k'], cnt['q'], cnt['r'], cnt['b'], cnt['n'],
  ];
  const wproms =
    Math.max(0, wq - 1) + Math.max(0, wr - (2 - wfr)) + Math.max(0, wb - 2) + Math.max(0, wn - 2);
  const bproms =
    Math.max(0, bq - 1) + Math.max(0, br - (2 - bfr)) + Math.max(0, bb - 2) + Math.max(0, bn - 2);
  const wtot = fxp + wfr + wp + 1 + wq + wr + wb + wn;
  const btot = fxp + bfr + bp + 1 + bq + br + bb + bn;
  const caps = 32 - wtot - btot;
  const maxuwp = 8 - fxp - bp - bproms + caps - wproms;
  const minOpp = Math.max(0, fxp + wp - maxuwp);

  const pep = pos.enPassant === 0 ? 0 : wtm ? pos.enPassant + 8 : pos.enPassant - 8;
  const allChoices = urChoices(wtm, pep, minOpp, diag);
  const m_full = allChoices.length;
  if (fxp === 0) {
    return { minOpp, m_full, m_cpr: m_full, m_delta: 0 };
  }
  let m_cpr = 0;
  for (const [wep, bep, oL] of allChoices) {
    const wf = wep % 8;
    const bf = bep % 8;
    // Choice is representable in Ranking.hs (cpr) iff every pair on wf ends at wep, and every pair on bf starts at bep!
    let ok = true;
    for (const [b, w] of oL) {
      const f = b % 8;
      if (f === wf && w !== wep) { ok = false; break; }
      if (f === bf && b !== bep) { ok = false; break; }
    }
    if (ok) m_cpr++;
  }
  return { minOpp, m_full, m_cpr, m_delta: m_full - m_cpr };
}

// =========================================================================
// PART 1: Full audit of Tromp's 2M classified samples (Texel.out.94903 + Texel.out.95544)
// =========================================================================
console.log('=== PART 1: AUDIT OF ALL 2,000,000 TROMP SAMPLES (Texel.out.94903 & Texel.out.95544) ===');

function auditTexelFile(fileName, sampleSize) {
  const raw = fs.readFileSync(path.join(REPO, fileName), 'utf8').split(/\r?\n/);
  let nLines = 0, nLegal = 0, nIllegal = 0, nEpLegal = 0, nEpIllegal = 0;
  const affectedLegal = [];
  const affectedIllegal = [];
  const legalWeightsRep = [];
  const legalWeightsCpr = [];

  for (let li = 0; li < raw.length; li++) {
    const line = raw[li].trim();
    if (!line) continue;
    const parts = line.split(/\s+/);
    if (parts.length < 7 || (parts[6] !== 'legal:' && parts[6] !== 'illegal:')) continue;
    nLines++;
    const fen = parts.slice(0, 6).join(' ');
    const pos = readFEN(fen);
    const isLegal = parts[6] === 'legal:';
    const isEp = pos.enPassant !== 0;

    if (isLegal) {
      nLegal++;
      let mRep = pos.num1;
      let mCpr = mRep;
      if (isEp) {
        nEpLegal++;
        const st = exactEPStats(pos);
        if (st.m_full !== mRep) {
          console.warn(`  [WARN] m_full (${st.m_full}) != FEN num1 (${mRep}) at ${fileName}:${li + 1}`);
        }
        mCpr = st.m_cpr;
        if (st.m_cpr !== st.m_full) {
          affectedLegal.push({ line: li + 1, fen, ...st });
        }
      }
      legalWeightsRep.push(1 / mRep);
      legalWeightsCpr.push(1 / mCpr);
    } else {
      nIllegal++;
      if (isEp) {
        nEpIllegal++;
        const st = exactEPStats(pos);
        if (st.m_cpr !== st.m_full) {
          affectedIllegal.push({ line: li + 1, fen, reason: parts.slice(7).join(' '), ...st });
        }
      }
    }
  }

  const calc = (weights) => {
    const sum = weights.reduce((a, b) => a + b, 0);
    const mu = sum / sampleSize;
    let sq = (sampleSize - weights.length) * mu * mu;
    for (const w of weights) sq += (w - mu) ** 2;
    const se = Math.sqrt(sq / (sampleSize - 1) / sampleSize);
    return { mu, se, est: mu * Number(N_CPR), seN: se * Number(N_CPR), hw95: 1.959963984540054 * se * Number(N_CPR) };
  };

  return {
    fileName,
    sampleSize,
    nLines,
    nLegal,
    nIllegal,
    nEpLegal,
    nEpIllegal,
    affectedLegal,
    affectedIllegal,
    orig: calc(legalWeightsRep),
    cprCorrected: calc(legalWeightsCpr),
    legalWeightsRep,
    legalWeightsCpr,
  };
}

const a1 = auditTexelFile('Texel.out.94903', 1_000_000);
const a2 = auditTexelFile('Texel.out.95544', 1_000_000);

for (const a of [a1, a2]) {
  console.log(`\n[${a.fileName}] n=${a.sampleSize} | lines=${a.nLines} | legal=${a.nLegal} (EP=${a.nEpLegal}) | illegal=${a.nIllegal} (EP=${a.nEpIllegal})`);
  console.log(`  Affected legal (m_cpr != m_full):   ${a.affectedLegal.length}`);
  for (const x of a.affectedLegal) console.log('   ', x);
  console.log(`  Affected illegal (m_cpr != m_full): ${a.affectedIllegal.length}`);
  console.log(`  Orig est (1/m_rep):       ${a.orig.est.toExponential(6)} +- ${a.orig.hw95.toExponential(6)}`);
  console.log(`  Corrected L_rank (1/m_cpr): ${a.cprCorrected.est.toExponential(6)} +- ${a.cprCorrected.hw95.toExponential(6)}`);
}

// Combined 2M stats
const allRep = [...a1.legalWeightsRep, ...a2.legalWeightsRep];
const allCpr = [...a1.legalWeightsCpr, ...a2.legalWeightsCpr];
const calc2M = (weights) => {
  const n = 2_000_000;
  const sum = weights.reduce((a, b) => a + b, 0);
  const mu = sum / n;
  let sq = (n - weights.length) * mu * mu;
  for (const w of weights) sq += (w - mu) ** 2;
  const se = Math.sqrt(sq / (n - 1) / n);
  return { mu, se, est: mu * Number(N_CPR), seN: se * Number(N_CPR), hw95: 1.959963984540054 * se * Number(N_CPR) };
};
const combOrig = calc2M(allRep);
const combCpr = calc2M(allCpr);
console.log(`\n[COMBINED 2M] legal=${allRep.length} (EP=${a1.nEpLegal + a2.nEpLegal})`);
console.log(`  Affected legal total:   ${a1.affectedLegal.length + a2.affectedLegal.length}`);
console.log(`  Affected illegal total: ${a1.affectedIllegal.length + a2.affectedIllegal.length}`);
console.log(`  Orig 2M est:      ${combOrig.est.toExponential(6)} +- ${combOrig.hw95.toExponential(6)} (SE ${combOrig.seN.toExponential(6)})`);
console.log(`  Corrected L_rank: ${combCpr.est.toExponential(6)} +- ${combCpr.hw95.toExponential(6)} (SE ${combCpr.seN.toExponential(6)})`);

// =========================================================================
// PART 2: Exact Unranker & Uniform Sampler for Omitted Slice DeltaU = U_full \ U_cpr
// =========================================================================
console.log('\n=== PART 2: EXACT UNRANKER & UNIFORM SAMPLER FOR OMITTED SLICE DeltaU ===');

// For White to move (row=24, rank 5 -> rank index 3 in 0..7 where 0=rank8, 1=rank7, 2=rank6, 3=rank5, 4=rank4, 5=rank3, 6=rank2):
// Exact list of concrete opposing pairs on White EP file (row 3 fixed 'P') and Black EP file (row 3 fixed 'p', rows 1 & 2 ':').
// Format: { tag, isNew, dopp, dw, db, ds, bRow, wRow } (bRow/wRow are 0..7 FEN row indices, null if dopp=0)
const WTM_WFILE_CASES = [
  { tag: 'none', isNew: false, dopp: 0, dw: 0, db: 0, ds: 0, bRow: null, wRow: null },
  { tag: '65',   isNew: false, dopp: 1, dw: 0, db: 1, ds: 0, bRow: 2, wRow: 3 },
  { tag: '75',   isNew: false, dopp: 1, dw: 0, db: 1, ds: 1, bRow: 1, wRow: 3 },
  { tag: '76',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 0, bRow: 1, wRow: 2 },
  { tag: '43',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 0, bRow: 4, wRow: 5 },
  { tag: '32',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 0, bRow: 5, wRow: 6 },
  { tag: '42',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 1, bRow: 4, wRow: 6 },
];
const WTM_BFILE_CASES = [
  { tag: 'none', isNew: false, dopp: 0, dw: 0, db: 0, ds: 0, bRow: null, wRow: null },
  { tag: '54',   isNew: false, dopp: 1, dw: 1, db: 0, ds: 0, bRow: 3, wRow: 4 },
  { tag: '53',   isNew: false, dopp: 1, dw: 1, db: 0, ds: 1, bRow: 3, wRow: 5 },
  { tag: '52',   isNew: false, dopp: 1, dw: 1, db: 0, ds: 2, bRow: 3, wRow: 6 },
  { tag: '43',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 0, bRow: 4, wRow: 5 },
  { tag: '32',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 0, bRow: 5, wRow: 6 },
  { tag: '42',   isNew: true,  dopp: 1, dw: 1, db: 1, ds: 1, bRow: 4, wRow: 6 },
];

// Color+rank mirror helper: takes a White-to-move Position and mirrors to Black-to-move!
// Wait: White-to-move and Black-to-move in DeltaU are exact 1-to-1 mirror images!
// Mirror: row r -> 7-r, file unchanged, swap case of every piece char, flip w <-> b, swap castle bits (K<->k, Q<->q), ep sq (r,f)->(7-r,f)!
function mirrorPosition(pos) {
  const diag = new Array(64);
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const ch = pos.diagram[r * 8 + f];
      const mch = ch === EMPTY ? EMPTY : ch >= 'A' && ch <= 'Z' ? ch.toLowerCase() : ch.toUpperCase();
      diag[(7 - r) * 8 + f] = mch;
    }
  }
  const c = pos.castlings;
  const mc = ((c & 3) << 2) | ((c >> 2) & 3);
  const ep = pos.enPassant === 0 ? 0 : (7 - Math.floor(pos.enPassant / 8)) * 8 + (pos.enPassant % 8);
  return {
    diagram: diag,
    sideToMove: pos.sideToMove === 'w' ? 'b' : 'w',
    castlings: mc,
    enPassant: ep,
    num0: pos.num0,
    num1: pos.num1,
  };
}

// Build exact DeltaU index table (White-to-move half, then ×2 via mirror!)
const deltaBlocks = [];
let deltaHalfTotal = 0n;

for (let fwr = 0; fwr <= 2; fwr++) {
  for (let fbr = 0; fbr <= 2; fbr++) {
    const castleSz = multFR(fwr) * multFR(fbr);
    const wList = ARMY_STATS[fwr][1].list;
    const bList = ARMY_STATS[fbr][1].list;
    for (let wi = 0; wi < wList.length; wi++) {
      const wEntry = wList[wi];
      const ws = wEntry.stat;
      const wmul = BigInt(wEntry.armies.length);
      const wpx = 7 - ws.p - ws.proms;
      for (let bi = 0; bi < bList.length; bi++) {
        const bEntry = bList[bi];
        const bs = bEntry.stat;
        const bmul = BigInt(bEntry.armies.length);
        const bpx = 7 - bs.p - bs.proms;
        const caps = 32 - ws.tot - bs.tot;
        const maxuwp = bpx + caps - ws.proms;
        const maxubp = wpx + caps - bs.proms;
        if (maxuwp < 0 || maxubp < 0) continue;
        const opp = Math.max(0, 1 + ws.p - maxuwp);
        if (opp === 0) continue; // DeltaU requires at least 1 non-EP pair on an EP file -> opp >= 1!

        const emptySpace = 64 - 2 - ws.tot - bs.tot;
        const sumPcs = ws.wpcs + bs.wpcs;
        const pcSz = fallingPower(emptySpace + sumPcs, sumPcs) / (ws.realFac * bs.realFac);
        const tailSz = castleSz * wmul * bmul * pcSz;

        let pairDelta = 0n;
        for (const wc of WTM_WFILE_CASES) {
          for (const bc of WTM_BFILE_CASES) {
            if (!wc.isNew && !bc.isNew) continue; // strictly DeltaU = U_full \ U_cpr!
            const dop = wc.dopp + bc.dopp;
            const dw = wc.dw + bc.dw;
            const db = wc.db + bc.db;
            const ds = wc.ds + bc.ds;
            if (dop > opp || dw > ws.p || db > bs.p) continue;
            const opp2 = opp - dop;
            const wpRem = ws.p - dw - opp2;
            const bpRem = bs.p - db - opp2;
            if (wpRem < 0 || bpRem < 0) continue;
            for (let s = 0; s <= 4 * opp2; s++) {
              const m = mopps(opp2, s, 6);
              if (m === 0) continue;
              const pspace = 44 - dw - db - 2 * opp2 - ds - s;
              if (pspace < wpRem + bpRem) continue;
              const pSz = fallingPower(pspace, wpRem + bpRem) / (FAC[wpRem] * FAC[bpRem]);
              pairDelta += BigInt(m) * pSz;
            }
          }
        }
        if (pairDelta > 0n) {
          const blkSz = 14n * pairDelta * tailSz;
          deltaBlocks.push({
            offset: deltaHalfTotal,
            size: blkSz,
            fwr, fbr, wi, bi, opp, pcSz, tailSz,
          });
          deltaHalfTotal += blkSz;
        }
      }
    }
  }
}

const deltaFullTotal = deltaHalfTotal * 2n;
console.log(`DeltaU computed total: ${deltaFullTotal}`);
console.log(`Expected (N_HEAD-N_CPR): ${DELTA_N}`);
console.log(`EXACT MATCH: ${deltaFullTotal === DELTA_N} (blocks=${deltaBlocks.length})`);
if (deltaFullTotal !== DELTA_N) throw new Error('DeltaU size mismatch!');

// Multinomial & opposing unrank helpers (matching tromp_cpr.mjs)
function multinomialUnrank(itemCounts, totalSize, idx) {
  const counts = itemCounts.map((x) => x[1]);
  const items = itemCounts.map((x) => x[0]);
  let n = counts.reduce((a, b) => a + b, 0);
  let size = totalSize;
  let rem = idx;
  const out = new Array(n);
  for (let pos = 0; pos < n; pos++) {
    const curN = BigInt(n - pos);
    for (let j = 0; j < items.length; j++) {
      const cnt = counts[j];
      if (cnt === 0) continue;
      const sz = (size * BigInt(cnt)) / curN;
      if (rem < sz) {
        out[pos] = items[j];
        counts[j]--;
        size = sz;
        break;
      }
      rem -= sz;
    }
  }
  return out;
}

function fileOpps(f, s) {
  const res = [];
  for (let b = f + 8; b <= f + 40; b += 8) {
    const wMax = Math.min(b + 8 + s * 8, f + 48);
    for (let w = b + 8; w <= wMax; w += 8) res.push([b, w]);
  }
  return res;
}

function placeOpp(files, p, s, idx) {
  const out = [];
  let rem = idx, curP = p, curS = s;
  for (let fi = 0; fi < files.length; fi++) {
    if (curP === 0) break;
    const f = files[fi];
    const n = files.length - fi - 1;
    const size0 = BigInt(mopps(curP, curS, n));
    if (rem < size0) continue;
    rem -= size0;
    for (const [b, w] of fileOpps(f, curS)) {
      const s2 = curS - Math.floor((w - 8 - b) / 8);
      const size2 = BigInt(mopps(curP - 1, s2, n));
      if (rem < size2) {
        out.push([b, w]);
        curP--;
        curS = s2;
        break;
      }
      rem -= size2;
    }
  }
  return out;
}

function unrankDeltaU(rankVal) {
  const r = BigInt(rankVal);
  const wtm = r < deltaHalfTotal;
  let rem = wtm ? r : r - deltaHalfTotal;

  // Binary search deltaBlocks
  let lo = 0, hi = deltaBlocks.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (deltaBlocks[mid].offset <= rem) lo = mid;
    else hi = mid - 1;
  }
  const blk = deltaBlocks[lo];
  rem -= blk.offset;

  const { fwr, fbr, wi, bi, opp, pcSz, tailSz } = blk;
  const wEntry = ARMY_STATS[fwr][1].list[wi];
  const bEntry = ARMY_STATS[fbr][1].list[bi];
  const ws = wEntry.stat;
  const bs = bEntry.stat;

  // Pick EP placement 0..13
  const perEp = blk.size / 14n;
  const epIdx = Number(rem / perEp);
  rem = rem % perEp;
  const i7 = Math.floor(epIdx / 2);
  const i2 = epIdx % 2;
  const wf = i7 + i2;
  const bf = i7 + 1 - i2;
  const wEP = 24 + wf;
  const bEP = 24 + bf;

  // Pick (wc, bc, s)
  let chosenWC = null, chosenBC = null, chosenS = 0, chosenPSz = 0n, chosenOpp2 = 0, chosenM = 0n;
  outer: for (const wc of WTM_WFILE_CASES) {
    for (const bc of WTM_BFILE_CASES) {
      if (!wc.isNew && !bc.isNew) continue;
      const dop = wc.dopp + bc.dopp;
      const dw = wc.dw + bc.dw;
      const db = wc.db + bc.db;
      const ds = wc.ds + bc.ds;
      if (dop > opp || dw > ws.p || db > bs.p) continue;
      const opp2 = opp - dop;
      const wpRem = ws.p - dw - opp2;
      const bpRem = bs.p - db - opp2;
      if (wpRem < 0 || bpRem < 0) continue;
      for (let s = 0; s <= 4 * opp2; s++) {
        const m = BigInt(mopps(opp2, s, 6));
        if (m === 0n) continue;
        const pspace = 44 - dw - db - 2 * opp2 - ds - s;
        if (pspace < wpRem + bpRem) continue;
        const pSz = fallingPower(pspace, wpRem + bpRem) / (FAC[wpRem] * FAC[bpRem]);
        const subSz = m * pSz * tailSz;
        if (rem < subSz) {
          chosenWC = wc; chosenBC = bc; chosenS = s; chosenPSz = pSz; chosenOpp2 = opp2; chosenM = m;
          break outer;
        }
        rem -= subSz;
      }
    }
  }

  const oppIdx = rem / (chosenPSz * tailSz);
  rem = rem % (chosenPSz * tailSz);
  const pawnIdx = rem / tailSz;
  rem = rem % tailSz;

  const mwr = Number(multFR(fwr));
  const mbr = Number(multFR(fbr));
  const wArmiesSz = BigInt(wEntry.armies.length);
  const bArmiesSz = BigInt(bEntry.armies.length);

  const castleIdx = Number(rem / (wArmiesSz * bArmiesSz * pcSz));
  rem = rem % (wArmiesSz * bArmiesSz * pcSz);
  const wArmyIdx = Number(rem / (bArmiesSz * pcSz));
  rem = rem % (bArmiesSz * pcSz);
  const bArmyIdx = Number(rem / pcSz);
  const pieceIdx = rem % pcSz;

  const wci = Math.floor(castleIdx / mbr);
  const bci = castleIdx % mbr;
  const fCM = (fr, idx) => (fr === 0 ? 0 : fr === 1 ? 1 + idx : 3);
  const castleMap = (fCM(fwr, wci) << 2) | fCM(fbr, bci);

  // Build diagram for WTM
  const diag = new Array(64).fill(EMPTY);
  if (castleMap & 1) { diag[4] = 'k'; diag[0] = 'r'; }
  if (castleMap & 2) { diag[4] = 'k'; diag[7] = 'r'; }
  if (castleMap & 4) { diag[60] = 'K'; diag[56] = 'R'; }
  if (castleMap & 8) { diag[60] = 'K'; diag[63] = 'R'; }
  diag[wEP] = 'P';
  diag[bEP] = 'p';
  diag[bEP - 16] = EP_SYM;
  diag[bEP - 8] = EP_SYM;

  // Apply chosenWC and chosenBC opposing pairs
  const applyPair = (bSq, wSq) => {
    diag[bSq] = 'p';
    diag[wSq] = 'P';
    for (let sq = bSq + 8; sq <= wSq - 8; sq += 8) diag[sq] = PAWN_FREE;
  };
  if (chosenWC.dopp === 1) applyPair(chosenWC.bRow * 8 + wf, chosenWC.wRow * 8 + wf);
  if (chosenBC.dopp === 1) applyPair(chosenBC.bRow * 8 + bf, chosenBC.wRow * 8 + bf);

  const otherFiles = [0, 1, 2, 3, 4, 5, 6, 7].filter((f) => f !== wf && f !== bf);
  const otherOpps = placeOpp(otherFiles, chosenOpp2, chosenS, oppIdx);
  for (const [bSq, wSq] of otherOpps) applyPair(bSq, wSq);

  // Place free pawns
  const wpRem = ws.p - chosenWC.dw - chosenBC.dw - chosenOpp2;
  const bpRem = bs.p - chosenWC.db - chosenBC.db - chosenOpp2;
  const freePawnSquares = [];
  for (let sq = 8; sq <= 55; sq++) if (diag[sq] === EMPTY) freePawnSquares.push(sq);
  const pawnStr = multinomialUnrank(
    [[EMPTY, freePawnSquares.length - wpRem - bpRem], ['P', wpRem], ['p', bpRem]],
    chosenPSz,
    pawnIdx
  );
  for (let i = 0; i < freePawnSquares.length; i++) diag[freePawnSquares[i]] = pawnStr[i];

  // Place free pieces
  const pieceCnts = [...wEntry.armies[wArmyIdx], ...bEntry.armies[bArmyIdx]];
  const emptySpace = 64 - 2 - ws.tot - bs.tot;
  const pcCounts = [[EMPTY, emptySpace]];
  for (let j = 0; j < 10; j++) pcCounts.push([PIECE_SYMBOLS[j], pieceCnts[j]]);
  const pcStr = multinomialUnrank(pcCounts, pcSz, pieceIdx);
  let pi = 0;
  for (let sq = 0; sq < 64; sq++) {
    if (diag[sq] === EMPTY || diag[sq] === PAWN_FREE) diag[sq] = pcStr[pi++];
  }
  // Erase EP trail symbols
  diag[bEP - 16] = EMPTY;
  diag[bEP - 8] = EMPTY;

  let pos = {
    diagram: diag,
    sideToMove: 'w',
    castlings: castleMap,
    enPassant: bEP - 8,
    num0: 0,
    num1: 1,
  };
  if (!wtm) pos = mirrorPosition(pos);
  const st = exactEPStats(pos);
  pos.num1 = st.m_full;
  return { pos, stats: st };
}

// Sample n_delta = 10,000 uniform urpositions from DeltaU!
const SEED_DELTA = 'tromp-ep-delta-slice-10k-v1';
const N_DELTA_SAMPLES = 10_000;
const TWO_144 = 1n << 144n; // DELTA_N < 2^140
const maxAcc = (TWO_144 / DELTA_N) * DELTA_N;
let ctr = 0n;
const deltaRanks = [];
while (deltaRanks.length < N_DELTA_SAMPLES) {
  const h = crypto.createHash('sha256').update(`${SEED_DELTA}:${ctr}`).digest();
  ctr++;
  let val = 0n;
  for (let i = 0; i < 18; i++) val = (val << 8n) | BigInt(h[i]);
  if (val >= maxAcc) continue;
  deltaRanks.push(val % DELTA_N);
}

let dIllegal = 0, dUnknown = 0, dOmitCand = 0;
const dSurvivors = [];
const dReasons = {};
const allDraws = []; // [007 rerun] added
for (let i = 0; i < deltaRanks.length; i++) {
  const { pos, stats } = unrankDeltaU(deltaRanks[i]);
  if (stats.m_delta <= 0) {
    throw new Error(`DeltaU sanity check failed at i=${i}: m_delta=${stats.m_delta}, fen=${writeFEN(pos)}`);
  }
  const res = classifyStaticSound(pos);
  const k = `${res.status}: ${res.reason}`;
  dReasons[k] = (dReasons[k] || 0) + 1;
  allDraws.push({ idx: i, rank: deltaRanks[i].toString(), fen: writeFEN(pos), status: res.status, reason: res.reason, ...stats }); // [007 rerun] added
  if (res.status === 'unknown' || res.status === 'legal') {
    dUnknown++;
    if (stats.m_cpr === 0) dOmitCand++;
    dSurvivors.push({
      idx: i,
      rank: deltaRanks[i].toString(),
      fen: writeFEN(pos),
      ...stats,
    });
  } else {
    dIllegal++;
  }
}

console.log(`\nSampled n_delta=${N_DELTA_SAMPLES} from DeltaU (seed=${SEED_DELTA}):`);
console.log(`  Sound-filter illegal: ${dIllegal} | Survivors for texelutil: ${dUnknown} (of which m_cpr==0: ${dOmitCand})`);
for (const [k, v] of Object.entries(dReasons).sort((a, b) => b[1] - a[1]).slice(0, 12)) {
  console.log(`    ${String(v).padStart(5)}  ${k}`);
}

fs.writeFileSync(
  path.join(OUT_DIR, 'delta_10k_survivors.json'),
  JSON.stringify(dSurvivors, null, 2)
);
fs.writeFileSync(
  path.join(OUT_DIR, 'delta_10k_survivors.fen'),
  dSurvivors.map((s) => s.fen).join('\n') + (dSurvivors.length ? '\n' : '')
);
fs.writeFileSync(
  path.join(OUT_DIR, 'tromp_2m_audit.json'),
  JSON.stringify(
    {
      sample1m_1: { ...a1, legalWeightsRep: undefined, legalWeightsCpr: undefined },
      sample1m_2: { ...a2, legalWeightsRep: undefined, legalWeightsCpr: undefined },
      combined_2m: { orig: combOrig, cprCorrected: combCpr },
      delta_sample: { seed: SEED_DELTA, n: N_DELTA_SAMPLES, illegal: dIllegal, survivors: dUnknown, omitCand: dOmitCand },
    },
    null,
    2
  )
);
fs.writeFileSync(path.join(OUT_DIR, 'delta_10k_all_draws.json'), JSON.stringify(allDraws)); // [007 rerun] added
console.log(`\nExported ${dSurvivors.length} DeltaU survivors to experiments/004-tromp-ep-bug/delta_10k_survivors.fen`);
