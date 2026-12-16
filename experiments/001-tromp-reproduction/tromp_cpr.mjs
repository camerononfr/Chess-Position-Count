// Exact BigInt port of John Tromp's ChessPositionRanking (HEAD e7882b7):
// - CountChess.hs (both the original cpr/Ranking.hs EP formula AND the updated e7882b7 CountChess.hs EP formula)
// - CountNoProms.hs
// - Chess/Position.hs + Chess/Position/Ranking.hs + Data/Ranking.hs (exact 14-stage rank/unrank bijection)
// - Legality.hs (fast static legality filter)

// ---- Precomputed tables ----

export const FAC = new Array(65);
FAC[0] = 1n;
for (let i = 1; i <= 64; i++) FAC[i] = FAC[i - 1] * BigInt(i);

export const FP = Array.from({ length: 65 }, () => new Array(29).fill(0n));
for (let n = 0; n <= 64; n++) {
  FP[n][0] = 1n;
  for (let k = 0; k < 28; k++) {
    FP[n][k + 1] = FP[n][k] * BigInt(n - k);
  }
}

export function fallingPower(n, k) {
  if (n < 0 || k < 0) return 0n;
  return FP[n][k];
}

// choose2(n, k1, k2) = n! / (k1! k2! (n-k1-k2)!)
const CHOOSE2 = Array.from({ length: 49 }, () =>
  Array.from({ length: 9 }, () => new Array(9).fill(0n))
);
CHOOSE2[0][0][0] = 1n;
for (let n = 1; n <= 48; n++) {
  for (let k1 = 0; k1 <= Math.min(n, 8); k1++) {
    for (let k2 = 0; k2 <= Math.min(n - k1, 8); k2++) {
      let v = CHOOSE2[n - 1][k1][k2];
      if (k1 > 0) v += CHOOSE2[n - 1][k1 - 1][k2];
      if (k2 > 0) v += CHOOSE2[n - 1][k1][k2 - 1];
      CHOOSE2[n][k1][k2] = v;
    }
  }
}
export function choose2(n, k1, k2) {
  if (n === 0 && k1 === 0 && k2 === 0) return 1n;
  if (n < 0 || k1 < 0 || k2 < 0 || k1 + k2 > n) return 0n;
  return CHOOSE2[n][k1][k2];
}

// mopps[p][s][n]: ways for p opposing pairs to sandwich s squares in n files
export const MOPPS = Array.from({ length: 9 }, () =>
  Array.from({ length: 33 }, () => new Array(9).fill(0))
);
for (let n = 0; n <= 8; n++) MOPPS[0][0][n] = 1;
for (let p = 1; p <= 8; p++) {
  for (let s = 0; s <= 32; s++) {
    for (let n = 1; n <= 8; n++) {
      let v = MOPPS[p][s][n - 1];
      const lim = Math.min(s, 4);
      for (let i = 0; i <= lim; i++) {
        v += (5 - i) * MOPPS[p - 1][s - i][n - 1];
      }
      MOPPS[p][s][n] = v;
    }
  }
}

export function mopps(p, s, n) {
  if (p < 0 || s < 0 || n < 0 || p > 8 || s > 32 || n > 8) return 0;
  return MOPPS[p][s][n];
}

// ---- Exact facProd bit-packing (Ranking.hs:187-191) ----
const FAKE_FAC = [0];
const FAKE_STEPS = [0, 0o100, 0o010, 0o200, 0o002, 0o110, 0o001, 0o300, 0o020, 0o102];
for (let i = 0; i < FAKE_STEPS.length; i++) {
  FAKE_FAC.push(FAKE_FAC[i] + FAKE_STEPS[i]);
}
export function facProd(xs) {
  let s = 0;
  for (const x of xs) s += FAKE_FAC[x];
  return s;
}

// ---- Armies & ArmyStats (matching Haskell Data.Map exact ordering & M.fromListWith (++) reversal!) ----
function generateArmies(fixr, fixp) {
  const ur = 2 - fixr;
  const k = Math.floor(ur / 2);
  const np0 = 8 - fixp;
  const res = [];
  for (let q = 0; q <= 1 + np0; q++) {
    const np1 = np0 - Math.max(q - 1, 0);
    for (let r = 0; r <= ur + np1; r++) {
      const np2 = np1 - Math.max(r - ur, 0);
      for (let b = 0; b <= 2 + np2; b++) {
        const np3 = np2 - Math.max(b - 2, 0);
        for (let n = 0; n <= 2 + np3; n++) {
          const np4 = np3 - Math.max(n - 2, 0);
          const proms = np0 - np4;
          for (let p = 0; p <= np4; p++) {
            const pcs = [k, q, r, b, n];
            const tot = fixr + fixp + p + 1 + q + r + b + n;
            const fp = facProd(pcs);
            const realFac = FAC[k] * FAC[q] * FAC[r] * FAC[b] * FAC[n];
            res.push({ tot, wpcs: k + q + r + b + n, p, proms, fp, realFac, pcs });
          }
        }
      }
    }
  }
  return res;
}

function cmpArmyStat(a, b) {
  if (a.tot !== b.tot) return a.tot - b.tot;
  if (a.p !== b.p) return a.p - b.p;
  if (a.proms !== b.proms) return a.proms - b.proms;
  return a.fp - b.fp;
}

// Precompute sorted armyStats arrays matching Haskell M.Map ArmyStat [[Int]]
export const ARMY_STATS = Array.from({ length: 3 }, () => new Array(2));
for (let fr = 0; fr <= 2; fr++) {
  for (let fp = 0; fp <= 1; fp++) {
    const map = new Map();
    for (const a of generateArmies(fr, fp)) {
      const key = `${a.tot},${a.p},${a.proms},${a.fp}`;
      if (!map.has(key)) {
        map.set(key, {
          stat: { tot: a.tot, wpcs: a.wpcs, p: a.p, proms: a.proms, fp: a.fp, realFac: a.realFac },
          armies: [a.pcs],
        });
      } else {
        // Haskell M.fromListWith (++) folds left using new ++ old -> prepends!
        map.get(key).armies.unshift(a.pcs);
      }
    }
    const list = Array.from(map.values()).sort((x, y) => cmpArmyStat(x.stat, y.stat));
    const idxByKey = new Map();
    list.forEach((entry, idx) => {
      const s = entry.stat;
      idxByKey.set(`${s.tot},${s.p},${s.proms},${s.fp}`, idx);
    });
    ARMY_STATS[fr][fp] = { list, idxByKey };
  }
}

// ---- CountChess.hs exact counts (BOTH Ranking.hs/cpr version AND e7882b7 CountChess.hs version) ----

// Original CountChess / Ranking.hs EP opposition cases (only involving wep/bep directly):
// For white to move, wep is on rank 5 (row 3 -> 0..1 black pawns above: rank 6 or 7 => ds=0,1)
// bep is on rank 5 (row 3 -> white pawn below: rank 4, 3, or 2 => ds=0,1,2)
const EP_WX_BW_CPR = [
  [0, 0, 0, 0, 1],
  [1, 0, 1, 0, 1], // (6,5) -> black on rank 6, wep on rank 5 (ds=0)
  [1, 0, 1, 1, 1], // (7,5) -> black on rank 7, wep on rank 5 (ds=1)
];
const EP_WX_BB_CPR = [
  [0, 0, 0, 0, 1],
  [1, 1, 0, 0, 1], // (5,4) -> bep on rank 5, white on rank 4 (ds=0)
  [1, 1, 0, 1, 1], // (5,3) -> bep on rank 5, white on rank 3 (ds=1)
  [1, 1, 0, 2, 1], // (5,2) -> bep on rank 5, white on rank 2 (ds=2)
];

// Updated CountChess.hs at HEAD e7882b7 (lines 91-104), adding non-EP pairs on EP files:
const EP_WX_BW_E788 = [
  [0, 0, 0, 0, 1],
  [1, 1, 1, 0, 3], // 76, 43, 32
  [1, 1, 1, 1, 1], // 42
  [1, 0, 1, 0, 1], // 65
  [1, 0, 1, 1, 1], // 75
];
const EP_WX_BB_E788 = [
  [0, 0, 0, 0, 1],
  [1, 1, 1, 0, 2], // 43, 32
  [1, 1, 1, 1, 1], // 42
  [1, 1, 0, 0, 1], // 54
  [1, 1, 0, 1, 1], // 53
  [1, 1, 0, 2, 1], // 52
];

function pawnsCount(fixp, wp, bp, opp, useHeadFix) {
  if (fixp === 0) {
    let total = 0n;
    for (let s = 0; s <= 4 * opp; s++) {
      const m = mopps(opp, s, 8);
      if (m !== 0) {
        total += BigInt(m) * choose2(48 - 2 * opp - s, wp - opp, bp - opp);
      }
    }
    return total;
  }
  const epW = useHeadFix ? EP_WX_BW_E788 : EP_WX_BW_CPR;
  const epB = useHeadFix ? EP_WX_BB_E788 : EP_WX_BB_CPR;
  let total = 0n;
  for (const [o1, w1, b1, s1, m1] of epW) {
    for (const [o2, w2, b2, s2, m2] of epB) {
      const dop = o1 + o2;
      const dw = w1 + w2;
      const db = b1 + b2;
      const ds = s1 + s2;
      if (dop <= opp && dw <= wp && db <= bp) {
        const opp2 = opp - dop;
        let sub = 0n;
        for (let s = 0; s <= 4 * opp2; s++) {
          const m = mopps(opp2, s, 6);
          if (m !== 0) {
            sub += BigInt(m) * choose2(44 - dw - db - 2 * opp2 - ds - s, wp - dw - opp2, bp - db - opp2);
          }
        }
        total += BigInt(m1 * m2) * sub;
      }
    }
  }
  return total;
}

export function countCase(fixwr, fixbr, fixp, useHeadFix = false) {
  const np = 8 - fixp;
  const fixwk = fixwr !== 0 ? 1 : 0;
  const fixbk = fixbr !== 0 ? 1 : 0;
  const wList = ARMY_STATS[fixwr][fixp].list;
  const bList = ARMY_STATS[fixbr][fixp].list;
  let total = 0n;
  for (const wEntry of wList) {
    const ws = wEntry.stat;
    const wmul = BigInt(wEntry.armies.length);
    const wpx = np - ws.p - ws.proms;
    for (const bEntry of bList) {
      const bs = bEntry.stat;
      const bmul = BigInt(bEntry.armies.length);
      const bpx = np - bs.p - bs.proms;
      const caps = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr - ws.p - bs.p - ws.wpcs - bs.wpcs;
      const maxuwp = bpx + caps - ws.proms;
      const maxubp = wpx + caps - bs.proms;
      if (maxuwp < 0 || maxubp < 0) continue;
      const minopp = Math.max(0, fixp + ws.p - maxuwp);
      const space = 64 - 4 * fixp - fixwk - fixbk - fixwr - fixbr - ws.p - bs.p;
      const pCnt = pawnsCount(fixp, ws.p, bs.p, minopp, useHeadFix);
      if (pCnt === 0n) continue;
      const pcWays = (pCnt * FP[space][ws.wpcs + bs.wpcs]) / (ws.realFac * bs.realFac);
      total += wmul * bmul * pcWays;
    }
  }
  return total;
}

export function multFR(fr) {
  return fr === 1 ? 2n : 1n;
}
export function multEP(ep) {
  return ep === 1 ? 14n : 1n;
}

export function countAllChess(useHeadFix = false) {
  const breakdown = [];
  let whiteToMove = 0n;
  for (let fwr = 0; fwr <= 2; fwr++) {
    for (let fbr = 0; fbr <= 2; fbr++) {
      for (let ep = 0; ep <= 1; ep++) {
        const mul = multFR(fwr) * multFR(fbr) * multEP(ep);
        const cnt = countCase(fwr, fbr, ep, useHeadFix) * mul;
        breakdown.push({ fixwr: fwr, fixbr: fbr, ep, count: cnt });
        whiteToMove += cnt;
      }
    }
  }
  return { breakdown, whiteToMove, total: 2n * whiteToMove };
}

// ---- CountNoProms.hs exact reproduction ----
export function countNoProms() {
  const armies = [];
  for (let q = 0; q <= 1; q++)
    for (let r = 0; r <= 2; r++)
      for (let b = 0; b <= 2; b++)
        for (let n = 0; n <= 2; n++)
          for (let p = 0; p <= 8; p++)
            armies.push({
              pcs: 1 + q + r + b + n,
              p,
              b,
              prod: FAC[q] * FAC[r] * FAC[b] * FAC[n],
            });
  let total = 0n;
  for (const wa of armies) {
    const wpx = 8 - wa.p;
    for (const ba of armies) {
      const bpx = 8 - ba.p;
      const caps = 32 - wa.p - ba.p - wa.pcs - ba.pcs;
      const maxuwp = bpx + caps;
      const maxubp = wpx + caps;
      if (maxuwp < 0 || maxubp < 0) continue;
      const minopp = Math.max(0, wa.p - maxuwp);
      const space = 64 - wa.p - ba.p;
      const cnt = (pawnsCount(0, wa.p, ba.p, minopp, false) * FP[space][wa.pcs + ba.pcs]) / (wa.prod * ba.prod);
      const spc = BigInt(space);
      const bpairs = Math.max(0, wa.b - 1) + Math.max(0, ba.b - 1);
      if (bpairs === 0) total += cnt;
      else if (bpairs === 1) total += (cnt * (spc + 1n)) / (2n * (spc - 1n));
      else total += (cnt * (spc + 1n)) / (4n * (spc - 3n));
    }
  }
  return total;
}

// ---- Full 14-stage ChessPositionRanking bijection (exact match to Chess/Position/Ranking.hs) ----

const EMPTY = '.';
const PAWN_FREE = ',';
const EP_SYM = ':';
const PIECE_SYMBOLS = 'KQRBNkqrbn';

// Precompute prefix sums for the outer non-uniform layers so unrank/rank is super fast!
// Outer tree:
//   sideToMove (0..1, uniform size = whiteToMoveSize)
//     case (0..17, non-uniform)
//       wArmyStat x bArmyStat (uniform? Wait: in Ranking.hs, wArmyStat `composeURI` bArmyStat is bound by composeRI to guardRanking!)
//       Wait: let's match exact precedence of Ranking.hs:445!
//       sideToMove `composeURI` (
//         case `composeRI` (
//           (wArmyStat `composeURI` bArmyStat) `composeRI` (
//             guard `composeRI` (
//               (enPassant `composeURI` (epOpp `composeURI` sandwich)) `composeRI` (
//                 oppose `composeURI` (pawn `composeURI` (castle `composeURI` (wArmy `composeURI` (bArmy `composeURI` piece))))
//               )
//             )
//           )
//         )
//       )
// Because composeURI uses quotient/remainder with outer most-significant, and composeRI concatenates blocks in outer order,
// ALL 14 stages are strictly lexicographic (most-significant -> least-significant) in the exact order listed!
// Let's verify: in `bindUR`: rank = rank_a * sizeRb + rank_b (lexicographic!).
// In `bindR`: rank = sum_{j < rank_a} size(arb(j)) + rank_b (lexicographic!).
// So the global order is purely lexicographic over stages 1..14!

function epOpptions(fixp, wp, bp, mo) {
  if (fixp === 0) return [[0, 0]];
  const maxMo = Math.max(0, mo);
  const res = [];
  for (let wopp = Math.max(0, mo - wp); wopp <= 1; wopp++) {
    for (let bopp = Math.max(0, mo - bp); bopp <= 1; bopp++) {
      if (wopp + bopp <= maxMo) res.push([wopp, bopp]);
    }
  }
  return res;
}

function epRCase(wtm, wep, bep, wopp, bopp, p, s) {
  // Note: Ranking.hs:364-368 uses bep `div` 8 and wep `div` 8 (independent of wtm except via row of wep/bep!)
  const brow = Math.floor(bep / 8);
  const wrow = Math.floor(wep / 8);
  const epopp = (dp, ds) => (ds > s ? 0n : BigInt(mopps(p - dp, s - ds, 6)));
  if (wopp === 0 && bopp === 0) {
    return [{ pairs: [], sz: epopp(0, 0) }];
  }
  if (wopp === 0 && bopp === 1) {
    const out = [];
    for (let ds = 0; ds <= 5 - brow; ds++) {
      out.push({ pairs: [[bep, bep + 8 + ds * 8]], sz: epopp(1, ds) });
    }
    return out;
  }
  if (wopp === 1 && bopp === 0) {
    const out = [];
    for (let ds = 0; ds <= wrow - 2; ds++) {
      out.push({ pairs: [[wep - 8 - 8 * ds, wep]], sz: epopp(1, ds) });
    }
    return out;
  }
  // wopp === 1 && bopp === 1
  const out = [];
  for (let dr1 = 1; dr1 <= 6 - brow; dr1++) {
    for (let dr2 = 1; dr2 <= wrow - 1; dr2++) {
      const p1 = [bep, bep + dr1 * 8];
      const p2 = [wep - 8 * dr2, wep];
      const pairs = (p1[0] % 8) < (p2[0] % 8) ? [p1, p2] : [p2, p1];
      out.push({ pairs, sz: epopp(2, dr1 + dr2 - 2) });
    }
  }
  return out;
}

function opposeSize(ep, wtm, wep, bep, wopp, bopp, mo, s) {
  const p = Math.max(0, mo);
  if (ep === 0) return BigInt(mopps(p, s, 8));
  let total = 0n;
  for (const item of epRCase(wtm, wep, bep, wopp, bopp, p, s)) total += item.sz;
  return total;
}

function pawnSize(ep, mo, wopp, bopp, s, wp, bp) {
  const p = Math.max(0, mo);
  const wpOpp = p - wopp;
  const bpOpp = p - bopp;
  const wp2 = wp - wpOpp;
  const bp2 = bp - bpOpp;
  const pspace = 48 - 4 * ep - wpOpp - bpOpp - s;
  if (wp2 < 0 || bp2 < 0 || pspace < wp2 + bp2) return 0n;
  return fallingPower(pspace, wp2 + bp2) / (FAC[wp2] * FAC[bp2]);
}

function pieceSize(ep, wStat, bStat) {
  // All armies in wStat / bStat share sum(pcs) = wStat.wpcs + bStat.wpcs and product(fac) = wStat.realFac * bStat.realFac
  const sumPcs = wStat.wpcs + bStat.wpcs;
  const emptySpace = 64 - 2 * ep - wStat.tot - bStat.tot;
  const pcspace = emptySpace + sumPcs;
  return fallingPower(pcspace, sumPcs) / (wStat.realFac * bStat.realFac);
}

// Compute inner subtree size for a fixed (case, wIdx, bIdx)
// Note: by symmetry, enPassant choice (0..13) has the SAME inner size for any wtm, because wep and bep
// are both on row 3 (when wtm) or row 4 (when !wtm), Wait: let's check if wtm changes epRCase sizes!
// When wtm=True: row=24 => rowIdx=3: 5-brow=2 (ds=0,1,2), wrow-2=1 (ds=0,1).
// When wtm=False: row=32 => rowIdx=4: 5-brow=1 (ds=0,1), wrow-2=2 (ds=0,1,2).
// Wait! Notice in Ranking.hs:
//   sideToMoveRanking `composeURI` (caseRanking `composeRI` ...)
// In `bindUR`, sizeRb is computed ONLY at `unrank ra 0` (wtm=True)!
// WAIT A SECOND! Does `wtm=False` actually have the SAME size for every `(wArmyStat, bArmyStat)`?!
// Look closely! For a FIXED `(wArmyStat, bArmyStat)` with `wp != bp`, swapping row 3 <-> row 4 swaps the max ds of bopp vs wopp!
// Wait: in `epOppRanking`, `wopp` uses `wp` and `bopp` uses `bp`!
// Let's check! `sideToMoveRanking` is OUTERMOST, so its inner size is the SUM over ALL `(wArmyStat, bArmyStat)` —
// which IS symmetric between White and Black (`wp <-> bp`, `wopp <-> bopp`, `row 3 <-> row 4`), so the TOTAL size for `wtm=False` equals `wtm=True`!
// HOWEVER, for a specific `(wArmyStat, bArmyStat)` when `wtm=False`, the individual block size uses `row=32` (`wrow=4, brow=4`)!
// GOOD CATCH! We MUST compute the per-case table separately for `wtm = true` and `wtm = false` (takes <100ms total)!

class CPRTable {
  constructor() {
    this.byStm = [this._buildStm(true), this._buildStm(false)];
    if (this.byStm[0].total !== this.byStm[1].total) {
      throw new Error(`STM symmetry mismatch: ${this.byStm[0].total} vs ${this.byStm[1].total}`);
    }
    this.halfSize = this.byStm[0].total;
    this.totalSize = this.halfSize * 2n;
  }

  _buildStm(wtm) {
    const cases = [];
    let stmTotal = 0n;
    const row = wtm ? 24 : 32;
    // Reference wep, bep for size computation (only row = sq/8 matters for opposeSize!)
    const refWep = row;
    const refBep = row + 1;

    for (let caseIdx = 0; caseIdx < 18; caseIdx++) {
      const fixwr = Math.floor(caseIdx / 6);
      const fixbr = Math.floor(caseIdx / 2) % 3;
      const ep = caseIdx % 2;
      const np = 8 - ep;
      const castleSz = multFR(fixwr) * multFR(fixbr);
      const epSz = multEP(ep);
      const wList = ARMY_STATS[fixwr][ep].list;
      const bList = ARMY_STATS[fixbr][ep].list;
      const nB = bList.length;

      const pairOffsets = new Array(wList.length * nB + 1);
      pairOffsets[0] = 0n;
      let caseTotal = 0n;

      for (let wi = 0; wi < wList.length; wi++) {
        const wEntry = wList[wi];
        const ws = wEntry.stat;
        const wArmiesSz = BigInt(wEntry.armies.length);
        const wpx = np - ws.p - ws.proms;
        for (let bi = 0; bi < nB; bi++) {
          const bEntry = bList[bi];
          const bs = bEntry.stat;
          const bArmiesSz = BigInt(bEntry.armies.length);
          const bpx = np - bs.p - bs.proms;
          const caps = 32 - ws.tot - bs.tot;
          const maxuwp = bpx + caps - ws.proms;
          const maxubp = wpx + caps - bs.proms;
          let pairSz = 0n;
          if (maxuwp >= 0 && maxubp >= 0) {
            const mo = ep + ws.p - maxuwp;
            const tailUniform = castleSz * wArmiesSz * bArmiesSz * pieceSize(ep, ws, bs);
            const oppts = epOpptions(ep, ws.p, bs.p, mo);
            const maxS = 4 * Math.max(0, mo);
            let sumOppPawn = 0n;
            for (const [wopp, bopp] of oppts) {
              for (let s = 0; s <= maxS; s++) {
                const oSz = opposeSize(ep, wtm, refWep, refBep, wopp, bopp, mo, s);
                if (oSz !== 0n) {
                  const pSz = pawnSize(ep, mo, wopp, bopp, s, ws.p, bs.p);
                  sumOppPawn += oSz * pSz;
                }
              }
            }
            pairSz = epSz * sumOppPawn * tailUniform;
          }
          caseTotal += pairSz;
          pairOffsets[wi * nB + bi + 1] = caseTotal;
        }
      }
      cases.push({
        caseIdx,
        fixwr,
        fixbr,
        ep,
        offset: stmTotal,
        size: caseTotal,
        nW: wList.length,
        nB,
        pairOffsets,
      });
      stmTotal += caseTotal;
    }
    return { wtm, total: stmTotal, cases };
  }
}

let _cprTable = null;
export function getCPRTable() {
  if (!_cprTable) _cprTable = new CPRTable();
  return _cprTable;
}

// Binary search: largest idx such that offsets[idx] <= target (with target < offsets[len-1])
function findBlock(offsets, target) {
  let lo = 0;
  let hi = offsets.length - 2;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (offsets[mid] <= target) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

// Multinomial unrank / rank (exact match to Data/Ranking.hs:17-45)
function multinomialUnrank(itemCounts, totalSize, idx) {
  const counts = itemCounts.map((x) => x[1]);
  const items = itemCounts.map((x) => x[0]);
  let n = 0;
  for (const c of counts) n += c;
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

function multinomialRank(itemCounts, totalSize, str) {
  const counts = itemCounts.map((x) => x[1]);
  const items = itemCounts.map((x) => x[0]);
  let n = str.length;
  let size = totalSize;
  let acc = 0n;
  for (let pos = 0; pos < n; pos++) {
    const ch = str[pos];
    const curN = BigInt(n - pos);
    for (let j = 0; j < items.length; j++) {
      const cnt = counts[j];
      if (cnt === 0) continue;
      const sz = (size * BigInt(cnt)) / curN;
      if (items[j] === ch) {
        counts[j]--;
        size = sz;
        break;
      }
      acc += sz;
    }
  }
  return acc;
}

// Opposing pairs helpers (Ranking.hs:350-399)
function fileOpps(f, s) {
  const res = [];
  for (let b = f + 8; b <= f + 40; b += 8) {
    const wMax = Math.min(b + 8 + s * 8, f + 48);
    for (let w = b + 8; w <= wMax; w += 8) {
      res.push([b, w]);
    }
  }
  return res;
}

function mergeOpps(xs, ys) {
  const out = [];
  let i = 0, j = 0;
  while (i < xs.length && j < ys.length) {
    if ((xs[i][0] % 8) < (ys[j][0] % 8)) out.push(xs[i++]);
    else out.push(ys[j++]);
  }
  while (i < xs.length) out.push(xs[i++]);
  while (j < ys.length) out.push(ys[j++]);
  return out;
}

function placeOpp(files, p, s, idx) {
  const out = [];
  let rem = idx;
  let curP = p;
  let curS = s;
  for (let fi = 0; fi < files.length; fi++) {
    if (curP === 0) break;
    const f = files[fi];
    const n = files.length - fi - 1;
    const size0 = BigInt(mopps(curP, curS, n));
    if (rem < size0) {
      continue;
    }
    rem -= size0;
    const fopps = fileOpps(f, curS);
    for (const [b, w] of fopps) {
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

function unplaceOpp(files, s, oL) {
  let acc = 0n;
  let curS = s;
  let oi = 0;
  for (let fi = 0; fi < files.length; fi++) {
    if (oi >= oL.length) break;
    const f = files[fi];
    const n = files.length - fi - 1;
    const p = oL.length - oi;
    const [b, w] = oL[oi];
    if (b % 8 !== f) continue;
    acc += BigInt(mopps(p, curS, n));
    const fopps = fileOpps(f, curS);
    for (const [fb, fw] of fopps) {
      const s2 = curS - Math.floor((fw - 8 - fb) / 8);
      if (fb === b && fw === w) {
        curS = s2;
        oi++;
        break;
      }
      acc += BigInt(mopps(p - 1, s2, n));
    }
  }
  if (oi !== oL.length) {
    throw new Error(`unplaceOpp failed: leftover opposing pairs ${JSON.stringify(oL.slice(oi))}`);
  }
  return acc;
}

// Diagram builders (Ranking.hs:145-164)
function filterMap(mask, arr) {
  const res = [];
  for (let i = 0; i < arr.length; i++) {
    if ((mask >> i) & 1) res.push(arr[i]);
  }
  return res;
}

function fixDiagram(ur) {
  const d = new Array(64).fill(EMPTY);
  for (const [sq, ch] of filterMap(ur.castleMap, [[4, 'k'], [4, 'k'], [60, 'K'], [60, 'K']])) d[sq] = ch;
  for (const [sq, ch] of filterMap(ur.castleMap, [[0, 'r'], [7, 'r'], [56, 'R'], [63, 'R']])) d[sq] = ch;
  if (ur.fixp === 1) {
    d[ur.wEP] = 'P';
    d[ur.bEP] = 'p';
    const c = ur.whiteToMove ? ur.bEP - 16 : ur.wEP + 8;
    d[c] = EP_SYM;
    d[c + 8] = EP_SYM;
  }
  return d;
}

function oppDiagram(ur) {
  const d = fixDiagram(ur);
  for (const [b, w] of ur.oppList) {
    d[b] = 'p';
    d[w] = 'P';
    for (let sq = b + 8; sq <= w - 8; sq += 8) d[sq] = PAWN_FREE;
  }
  return d;
}

function pawnDiagram(ur) {
  const d = oppDiagram(ur);
  let pi = 0;
  for (let sq = 8; sq <= 55; sq++) {
    if (d[sq] === EMPTY) d[sq] = ur.pawnString[pi++];
  }
  return d;
}

// mkOpps & mkOppLists & urChoices (Position.hs:117-120, Ranking.hs:81-96)
export function mkOpps(diag) {
  const files = [];
  for (let f = 0; f < 8; f++) {
    const fp = [];
    for (let co = 8 + f; co <= 48 + f; co += 8) {
      const ch = diag[co];
      if (ch === 'p' || ch === 'P') fp.push([ch, co]);
    }
    const opps = [];
    for (let i = 0; i + 1 < fp.length; i++) {
      if (fp[i][0] === 'p' && fp[i + 1][0] === 'P') {
        opps.push([fp[i][1], fp[i + 1][1]]);
      }
    }
    files.push(opps);
  }
  return files;
}

function mkOppLists(mo, fileOppsList, startIdx = 0) {
  if (mo === 0) return [[]];
  if (startIdx >= fileOppsList.length) return [];
  const res = mkOppLists(mo, fileOppsList, startIdx + 1);
  const f = fileOppsList[startIdx];
  if (f.length > 0) {
    const sub = mkOppLists(mo - 1, fileOppsList, startIdx + 1);
    for (const opp of f) {
      for (const rest of sub) {
        res.push([opp, ...rest]);
      }
    }
  }
  return res;
}

export function urChoices(wtm, pep, minOpp, diag) {
  let eps;
  if (pep === 0) {
    eps = [[0, 0]];
  } else {
    const epfile = pep % 8;
    eps = [];
    if (wtm) {
      if (epfile > 0 && diag[pep - 1] === 'P') eps.push([pep - 1, pep]);
      if (epfile < 7 && diag[pep + 1] === 'P') eps.push([pep + 1, pep]);
    } else {
      if (epfile > 0 && diag[pep - 1] === 'p') eps.push([pep, pep - 1]);
      if (epfile < 7 && diag[pep + 1] === 'p') eps.push([pep, pep + 1]);
    }
  }
  const oppLists = mkOppLists(Math.max(0, minOpp), mkOpps(diag));
  const choices = [];
  for (const [wep, bep] of eps) {
    for (const oL of oppLists) {
      choices.push([wep, bep, oL]);
    }
  }
  return choices;
}

function oppsEqual(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i][0] !== b[i][0] || a[i][1] !== b[i][1]) return false;
  }
  return true;
}

export function toPosition(ur) {
  const stm = ur.whiteToMove ? 'w' : 'b';
  const ep = ur.fixp === 0 ? 0 : ur.whiteToMove ? ur.bEP - 8 : ur.wEP + 8;
  const pDiag = pawnDiagram(ur);
  const diag = pDiag.slice();
  let pi = 0;
  for (let sq = 0; sq < 64; sq++) {
    if (pDiag[sq] === EMPTY || pDiag[sq] === PAWN_FREE) {
      diag[sq] = ur.pieceString[pi++];
    }
  }
  if (ur.fixp === 1) {
    diag[ep] = EMPTY;
    diag[ur.whiteToMove ? ep - 8 : ep + 8] = EMPTY;
  }
  const pep = ur.whiteToMove ? ur.bEP : ur.wEP;
  const choices = urChoices(ur.whiteToMove, pep, ur.minOpp, diag);
  let n0 = -1;
  for (let i = 0; i < choices.length; i++) {
    const [cw, cb, co] = choices[i];
    if (cw === ur.wEP && cb === ur.bEP && oppsEqual(co, ur.oppList)) {
      n0 = i;
      break;
    }
  }
  if (n0 < 0) throw new Error('URPosition not found in urChoices');
  return {
    diagram: diag,
    sideToMove: stm,
    castlings: ur.castleMap,
    enPassant: ep,
    num0: n0,
    num1: choices.length,
  };
}

export function writeFEN(pos) {
  const rows = [];
  for (let r = 0; r < 8; r++) {
    let s = '';
    let emp = 0;
    for (let c = 0; c < 8; c++) {
      const ch = pos.diagram[r * 8 + c];
      if (ch === EMPTY) {
        emp++;
      } else {
        if (emp > 0) {
          s += String(emp);
          emp = 0;
        }
        s += ch;
      }
    }
    if (emp > 0) s += String(emp);
    rows.push(s);
  }
  const board = rows.join('/');
  const castles =
    pos.castlings === 0
      ? '-'
      : filterMap(pos.castlings, ['q', 'k', 'Q', 'K']).reverse().join('');
  const ep =
    pos.enPassant === 0
      ? '-'
      : String.fromCharCode(97 + (pos.enPassant % 8)) + String(8 - Math.floor(pos.enPassant / 8));
  return `${board} ${pos.sideToMove} ${castles} ${ep} ${pos.num0} ${pos.num1}`;
}

export function readFEN(fen) {
  const parts = fen.trim().split(/\s+/);
  if (parts.length !== 6) throw new Error(`Not a 6-field FEN: ${fen}`);
  const [board, stm, castles, epStr, n0Str, n1Str] = parts;
  const diag = [];
  for (const ch of board) {
    if (ch === '/') continue;
    if (ch >= '1' && ch <= '8') {
      for (let i = 0; i < Number(ch); i++) diag.push(EMPTY);
    } else {
      diag.push(ch);
    }
  }
  if (diag.length !== 64) throw new Error(`Bad board length in FEN: ${fen}`);
  let cstl = 0;
  if (castles !== '-') {
    const order = 'qkQK';
    for (const ch of castles) {
      const idx = order.indexOf(ch);
      if (idx < 0) throw new Error(`Bad castle char: ${ch}`);
      cstl |= 1 << idx;
    }
  }
  let ep = 0;
  if (epStr !== '-') {
    const file = epStr.charCodeAt(0) - 97;
    const row = 8 - Number(epStr[1]);
    ep = row * 8 + file;
  }
  return {
    diagram: diag,
    sideToMove: stm,
    castlings: cstl,
    enPassant: ep,
    num0: Number(n0Str),
    num1: Number(n1Str),
  };
}

function popCount2(x) {
  return (x & 1) + ((x >> 1) & 1);
}

export function fromPosition(pos) {
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const cM = pos.castlings;
  const wfr = popCount2((cM >> 2) & 3);
  const bfr = popCount2(cM & 3);
  const wfk = wfr === 0 ? 0 : 1;
  const bfk = bfr === 0 ? 0 : 1;
  const fxp = pos.enPassant === 0 ? 0 : 1;

  const syms = 'PpKQRBNkqrbn';
  const cnt = {};
  const initFix = [-fxp, -fxp, -wfk, 0, -wfr, 0, 0, -bfk, 0, -bfr, 0, 0];
  for (let i = 0; i < syms.length; i++) cnt[syms[i]] = initFix[i];
  for (const ch of diag) {
    if (ch in cnt) cnt[ch]++;
  }
  const wp = cnt['P'];
  const bp = cnt['p'];
  const pccnts = [
    cnt['K'], cnt['Q'], cnt['R'], cnt['B'], cnt['N'],
    cnt['k'], cnt['q'], cnt['r'], cnt['b'], cnt['n'],
  ];
  const [, wq, wr, wb, wn, , bq, br, bb, bn] = pccnts;
  const wproms =
    Math.max(0, wq - 1) + Math.max(0, wr - (2 - wfr)) + Math.max(0, wb - 2) + Math.max(0, wn - 2);
  const bproms =
    Math.max(0, bq - 1) + Math.max(0, br - (2 - bfr)) + Math.max(0, bb - 2) + Math.max(0, bn - 2);
  const wtot = fxp + wfr + wp + 1 + wq + wr + wb + wn;
  const btot = fxp + bfr + bp + 1 + bq + br + bb + bn;
  const caps = 32 - wtot - btot;
  const maxuwp = 8 - fxp - bp - bproms + caps - wproms;
  const minOpp = fxp + wp - maxuwp;
  const pep = pos.enPassant === 0 ? 0 : wtm ? pos.enPassant + 8 : pos.enPassant - 8;

  const choices = urChoices(wtm, pep, minOpp, diag);
  const rnk = pos.num0 < pos.num1 && pos.num1 === choices.length ? pos.num0 : 0;
  const [wep, bep, oppList] = choices[rnk];
  const wEPOpp = oppList.filter(([, w]) => w === wep).length;
  const bEPOpp = oppList.filter(([b]) => b === bep).length;
  const oppSep = oppList.reduce((acc, [b, w]) => acc + Math.floor((w - 8 - b) / 8), 0);

  const ur = {
    whiteToMove: wtm,
    fixwr: wfr,
    fixbr: bfr,
    fixp: fxp,
    wArmyStat: { tot: wtot, p: wp, proms: wproms, fp: facProd([pccnts[0], wq, wr, wb, wn]) },
    bArmyStat: { tot: btot, p: bp, proms: bproms, fp: facProd([pccnts[5], bq, br, bb, bn]) },
    minOpp,
    wEP: wep,
    bEP: bep,
    wEPOpp,
    bEPOpp,
    oppSep,
    oppList,
    castleMap: cM,
    pieceCnts: pccnts,
    pawnString: [],
    pieceString: [],
  };

  const oDiag = oppDiagram(ur);
  for (let sq = 8; sq <= 55; sq++) {
    if (oDiag[sq] === EMPTY) {
      const ch = diag[sq];
      ur.pawnString.push(ch === 'P' || ch === 'p' ? ch : EMPTY);
    }
  }
  const fDiag = fixDiagram(ur);
  for (let sq = 0; sq < 64; sq++) {
    if (fDiag[sq] === EMPTY && diag[sq] !== 'P' && diag[sq] !== 'p') {
      ur.pieceString.push(diag[sq]);
    }
  }
  return ur;
}

// ---- unrank & rank ----

export function unrankUR(rankVal) {
  const r = BigInt(rankVal);
  const tbl = getCPRTable();
  if (r < 0n || r >= tbl.totalSize) throw new Error(`Rank out of bounds: ${r}`);

  // 1. sideToMove
  const wtm = r < tbl.halfSize;
  let rem = wtm ? r : r - tbl.halfSize;
  const stmData = tbl.byStm[wtm ? 0 : 1];

  // 2. caseRanking
  let cData = null;
  for (const c of stmData.cases) {
    if (rem < c.offset + c.size) {
      cData = c;
      rem -= c.offset;
      break;
    }
  }
  const { fixwr, fixbr, ep, nB, pairOffsets } = cData;
  const wList = ARMY_STATS[fixwr][ep].list;
  const bList = ARMY_STATS[fixbr][ep].list;

  // 3 & 4. wArmyStat & bArmyStat
  const pairIdx = findBlock(pairOffsets, rem);
  rem -= pairOffsets[pairIdx];
  const wi = Math.floor(pairIdx / nB);
  const bi = pairIdx % nB;
  const wEntry = wList[wi];
  const bEntry = bList[bi];
  const ws = wEntry.stat;
  const bs = bEntry.stat;

  // 5. guardRanking
  const np = 8 - ep;
  const caps = 32 - ws.tot - bs.tot;
  const bpx = np - bs.p - bs.proms;
  const maxuwp = bpx + caps - ws.proms;
  const minOpp = ep + ws.p - maxuwp;

  // Compute uniform tail sizes (stages 11..14)
  const mwr = Number(multFR(fixwr));
  const mbr = Number(multFR(fixbr));
  const castleSz = BigInt(mwr * mbr);
  const wArmiesSz = BigInt(wEntry.armies.length);
  const bArmiesSz = BigInt(bEntry.armies.length);
  const pcSz = pieceSize(ep, ws, bs);
  const tailSz = castleSz * wArmiesSz * bArmiesSz * pcSz;

  // 6, 7, 8: (enPassant, epOpp, sandwich) -> non-uniform over oppose * pawn * tail
  // Notice: enPassantRanking (size 1 or 14) is uniform over its subtree!
  const epSz = multEP(ep);
  const perEpBlock = (pairOffsets[pairIdx + 1] - pairOffsets[pairIdx]) / epSz;
  const epIdx = Number(rem / perEpBlock);
  rem = rem % perEpBlock;

  let wEP = 0, bEP = 0;
  if (ep === 1) {
    const i7 = Math.floor(epIdx / 2);
    const i2 = epIdx % 2;
    const row = wtm ? 24 : 32;
    wEP = row + i7 + i2;
    bEP = row + i7 + 1 - i2;
  }

  const oppts = epOpptions(ep, ws.p, bs.p, minOpp);
  const maxS = 4 * Math.max(0, minOpp);
  let wEPOpp = 0, bEPOpp = 0, oppSep = 0;
  let oSz = 0n, pSz = 0n;
  let found = false;
  for (const [wopp, bopp] of oppts) {
    for (let s = 0; s <= maxS; s++) {
      const curOSz = opposeSize(ep, wtm, wEP, bEP, wopp, bopp, minOpp, s);
      if (curOSz === 0n) continue;
      const curPSz = pawnSize(ep, minOpp, wopp, bopp, s, ws.p, bs.p);
      const blk = curOSz * curPSz * tailSz;
      if (rem < blk) {
        wEPOpp = wopp;
        bEPOpp = bopp;
        oppSep = s;
        oSz = curOSz;
        pSz = curPSz;
        found = true;
        break;
      }
      rem -= blk;
    }
    if (found) break;
  }

  // 9. opposeRanking, 10. pawnRanking, 11. castleRanking, 12. wArmy, 13. bArmy, 14. pieceRanking
  const afterOppSz = pSz * tailSz;
  const oppIdx = rem / afterOppSz;
  rem = rem % afterOppSz;

  const pawnIdx = rem / tailSz;
  rem = rem % tailSz;

  const afterCastleSz = wArmiesSz * bArmiesSz * pcSz;
  const castleIdx = Number(rem / afterCastleSz);
  rem = rem % afterCastleSz;

  const afterWArmySz = bArmiesSz * pcSz;
  const wArmyIdx = Number(rem / afterWArmySz);
  rem = rem % afterWArmySz;

  const bArmyIdx = Number(rem / pcSz);
  const pieceIdx = rem % pcSz;

  // Reconstruct oppList
  const p = Math.max(0, minOpp);
  let oppList;
  if (ep === 0) {
    oppList = placeOpp([0, 1, 2, 3, 4, 5, 6, 7], p, oppSep, oppIdx);
  } else {
    const cases = epRCase(wtm, wEP, bEP, wEPOpp, bEPOpp, p, oppSep);
    let r2 = oppIdx;
    let chosenPairs = [];
    for (const item of cases) {
      if (r2 < item.sz) {
        chosenPairs = item.pairs;
        break;
      }
      r2 -= item.sz;
    }
    const wf = wEP % 8;
    const bf = bEP % 8;
    const fs = [0, 1, 2, 3, 4, 5, 6, 7].filter((f) => f !== wf && f !== bf);
    const p2 = p - chosenPairs.length;
    const s2 = oppSep - chosenPairs.reduce((a, [b, w]) => a + Math.floor((w - 8 - b) / 8), 0);
    oppList = mergeOpps(chosenPairs, placeOpp(fs, p2, s2, r2));
  }

  // Reconstruct pawnString
  const wpOpp = p - wEPOpp;
  const bpOpp = p - bEPOpp;
  const wp2 = ws.p - wpOpp;
  const bp2 = bs.p - bpOpp;
  const pspace = 48 - 4 * ep - wpOpp - bpOpp - oppSep;
  const pawnString = multinomialUnrank(
    [[EMPTY, pspace - wp2 - bp2], ['P', wp2], ['p', bp2]],
    pSz,
    pawnIdx
  );

  // Reconstruct castleMap
  const wci = Math.floor(castleIdx / mbr);
  const bci = castleIdx % mbr;
  const fCM = (fr, idx) => (fr === 0 ? 0 : fr === 1 ? 1 + idx : 3);
  const castleMap = (fCM(fixwr, wci) << 2) | fCM(fixbr, bci);

  // Reconstruct pieceCnts & pieceString
  const pieceCnts = [...wEntry.armies[wArmyIdx], ...bEntry.armies[bArmyIdx]];
  const emptySpace = 64 - 2 * ep - ws.tot - bs.tot;
  const pcCounts = [[EMPTY, emptySpace]];
  for (let j = 0; j < 10; j++) pcCounts.push([PIECE_SYMBOLS[j], pieceCnts[j]]);
  const pieceString = multinomialUnrank(pcCounts, pcSz, pieceIdx);

  return {
    whiteToMove: wtm,
    fixwr,
    fixbr,
    fixp: ep,
    wArmyStat: ws,
    bArmyStat: bs,
    minOpp,
    wEP,
    bEP,
    wEPOpp,
    bEPOpp,
    oppSep,
    oppList,
    pawnString,
    castleMap,
    pieceCnts,
    pieceString,
  };
}

export function unrankFEN(rankVal) {
  return writeFEN(toPosition(unrankUR(rankVal)));
}

export function rankUR(ur) {
  const tbl = getCPRTable();
  const stmData = tbl.byStm[ur.whiteToMove ? 0 : 1];
  let acc = ur.whiteToMove ? 0n : tbl.halfSize;

  const caseIdx = 6 * ur.fixwr + 2 * ur.fixbr + ur.fixp;
  const cData = stmData.cases[caseIdx];
  acc += cData.offset;

  const wMap = ARMY_STATS[ur.fixwr][ur.fixp];
  const bMap = ARMY_STATS[ur.fixbr][ur.fixp];
  const ws = ur.wArmyStat;
  const bs = ur.bArmyStat;
  const wi = wMap.idxByKey.get(`${ws.tot},${ws.p},${ws.proms},${ws.fp}`);
  const bi = bMap.idxByKey.get(`${bs.tot},${bs.p},${bs.proms},${bs.fp}`);
  const wEntry = wMap.list[wi];
  const bEntry = bMap.list[bi];
  const pairIdx = wi * cData.nB + bi;
  acc += cData.pairOffsets[pairIdx];

  const ep = ur.fixp;
  const epSz = multEP(ep);
  const perEpBlock = (cData.pairOffsets[pairIdx + 1] - cData.pairOffsets[pairIdx]) / epSz;
  if (ep === 1) {
    const wf = ur.wEP % 8;
    const bf = ur.bEP % 8;
    const i7 = Math.floor((wf + bf) / 2);
    const i2 = wf - i7;
    acc += BigInt(i7 * 2 + i2) * perEpBlock;
  }

  const mwr = Number(multFR(ur.fixwr));
  const mbr = Number(multFR(ur.fixbr));
  const castleSz = BigInt(mwr * mbr);
  const wArmiesSz = BigInt(wEntry.armies.length);
  const bArmiesSz = BigInt(bEntry.armies.length);
  const pcSz = pieceSize(ep, wEntry.stat, bEntry.stat);
  const tailSz = castleSz * wArmiesSz * bArmiesSz * pcSz;

  const oppts = epOpptions(ep, ws.p, bs.p, ur.minOpp);
  const maxS = 4 * Math.max(0, ur.minOpp);
  let pSz = 0n;
  for (const [wopp, bopp] of oppts) {
    for (let s = 0; s <= maxS; s++) {
      const curOSz = opposeSize(ep, ur.whiteToMove, ur.wEP, ur.bEP, wopp, bopp, ur.minOpp, s);
      if (curOSz === 0n) continue;
      const curPSz = pawnSize(ep, ur.minOpp, wopp, bopp, s, ws.p, bs.p);
      if (wopp === ur.wEPOpp && bopp === ur.bEPOpp && s === ur.oppSep) {
        pSz = curPSz;
        break;
      }
      acc += curOSz * curPSz * tailSz;
    }
    if (pSz !== 0n) break;
  }

  // opposeRanking rank
  const p = Math.max(0, ur.minOpp);
  let oppIdx;
  if (ep === 0) {
    oppIdx = unplaceOpp([0, 1, 2, 3, 4, 5, 6, 7], ur.oppSep, ur.oppList);
  } else {
    const epOpps = [];
    const restOpps = [];
    for (const pair of ur.oppList) {
      if (pair[0] === ur.bEP || pair[1] === ur.wEP) epOpps.push(pair);
      else restOpps.push(pair);
    }
    const wf = ur.wEP % 8;
    const bf = ur.bEP % 8;
    const fs = [0, 1, 2, 3, 4, 5, 6, 7].filter((f) => f !== wf && f !== bf);
    const s2 = ur.oppSep - epOpps.reduce((a, [b, w]) => a + Math.floor((w - 8 - b) / 8), 0);
    const subIdx = unplaceOpp(fs, s2, restOpps);
    const cases = epRCase(ur.whiteToMove, ur.wEP, ur.bEP, ur.wEPOpp, ur.bEPOpp, p, ur.oppSep);
    oppIdx = subIdx;
    for (const item of cases) {
      if (oppsEqual(item.pairs, epOpps)) break;
      oppIdx += item.sz;
    }
  }
  acc += oppIdx * pSz * tailSz;

  // pawnRanking rank
  const wpOpp = p - ur.wEPOpp;
  const bpOpp = p - ur.bEPOpp;
  const wp2 = ws.p - wpOpp;
  const bp2 = bs.p - bpOpp;
  const pspace = 48 - 4 * ep - wpOpp - bpOpp - ur.oppSep;
  const pawnIdx = multinomialRank(
    [[EMPTY, pspace - wp2 - bp2], ['P', wp2], ['p', bp2]],
    pSz,
    ur.pawnString
  );
  acc += pawnIdx * tailSz;

  // castleRanking rank
  const wci = ur.fixwr === 1 ? (ur.castleMap >> 2) - 1 : 0;
  const bci = ur.fixbr === 1 ? (ur.castleMap & 3) - 1 : 0;
  const castleIdx = BigInt(wci * mbr + bci);
  acc += castleIdx * wArmiesSz * bArmiesSz * pcSz;

  // wArmy & bArmy ranks
  const wPcs = ur.pieceCnts.slice(0, 5);
  const bPcs = ur.pieceCnts.slice(5, 10);
  const arrEq = (a, b) => a.every((v, i) => v === b[i]);
  const wArmyIdx = BigInt(wEntry.armies.findIndex((a) => arrEq(a, wPcs)));
  const bArmyIdx = BigInt(bEntry.armies.findIndex((a) => arrEq(a, bPcs)));
  acc += wArmyIdx * bArmiesSz * pcSz;
  acc += bArmyIdx * pcSz;

  // pieceRanking rank
  const emptySpace = 64 - 2 * ep - ws.tot - bs.tot;
  const pcCounts = [[EMPTY, emptySpace]];
  for (let j = 0; j < 10; j++) pcCounts.push([PIECE_SYMBOLS[j], ur.pieceCnts[j]]);
  acc += multinomialRank(pcCounts, pcSz, ur.pieceString);

  return acc;
}

export function rankFEN(fen) {
  return rankUR(fromPosition(readFEN(fen)));
}

// ---- Exact port of Tromp's Legality.hs ----
const DARK_SQUARES = [];
for (let sq = 0; sq < 64; sq++) {
  const y = Math.floor(sq / 8);
  const x = sq % 8;
  if ((x & 1) !== (y & 1)) DARK_SQUARES.push(sq);
}

const MIN_DIST = {
  bb: 99, bn: 7, bp: 99, bq: 5, br: 5,
  nn: 99, np: 99, nq: 6, nr: 6,
  pp: 99, pq: 5, pr: 5,
  qq: 99, qr: 5, rr: 99,
};

function spareProms(diag) {
  const nk = 'PQRBNpqrbn';
  const cnt = {};
  const dcnt = {};
  for (const ch of nk) { cnt[ch] = 0; dcnt[ch] = 0; }
  for (const ch of diag) if (ch in cnt) cnt[ch]++;
  for (const sq of DARK_SQUARES) {
    const ch = diag[sq];
    if (ch in dcnt) dcnt[ch]++;
  }
  const [wp, wq, wr, wb, wn, bp, bq, br, bb, bn] = [...nk].map((c) => cnt[c]);
  const bishopProms = (tot, dark) => (dark > 0 && tot - dark > 0 ? tot - 2 : tot - 1);
  const pwb = bishopProms(wb, dcnt['B']);
  const pbb = bishopProms(bb, dcnt['b']);
  const wproms = Math.max(0, wq - 1) + Math.max(0, wr - 2) + Math.max(0, pwb) + Math.max(0, wn - 2);
  const bproms = Math.max(0, bq - 1) + Math.max(0, br - 2) + Math.max(0, pbb) + Math.max(0, bn - 2);
  const tot = 2 + wp + wq + wr + wb + wn + bp + bq + br + bb + bn;
  const wx = 15 - (wp + wq + wr + wb + wn);
  const bx = 15 - (bp + bq + br + bb + bn);
  const wpx = 8 - wp - wproms;
  const bpx = 8 - bp - bproms;
  const caps = 32 - tot;
  const maxuwp = bpx + caps - wproms;
  const maxubp = wpx + caps - bproms;
  const minopp = wp - maxuwp;
  const nOppFiles = mkOpps(diag).filter((l) => l.length > 0).length;
  const spare = wpx >= 0 && bpx >= 0 ? nOppFiles - minopp : -1;
  const stats =
    `\t wx ${wx} wp ${wp} wpr ${wproms} wpx ${wpx} maxuwp ${maxuwp} minopp ${minopp}` +
    `\t bx ${bx} bp ${bp} bpr ${bproms} bpx ${bpx} maxubp ${maxubp} minopp ${minopp}`;
  return { spare, stats };
}

export function checksOn(diag, kingSq) {
  const ky = Math.floor(kingSq / 8);
  const kx = kingSq % 8;
  const onW = diag[kingSq] === 'K';
  const opp = (c) => (onW ? c.toLowerCase() : c.toUpperCase());
  const dP = onW ? [[-1, -1], [1, -1]] : [[1, 1], [-1, 1]];
  const dN = [[2, 1], [1, 2], [-1, 2], [-2, 1], [-2, -1], [-1, -2], [1, -2], [2, -1]];
  const dBQ = [[1, 1], [-1, 1], [-1, -1], [1, -1]];
  const dRQ = [[1, 0], [0, 1], [-1, 0], [0, -1]];
  const onB = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 8;
  const res = [];
  for (const [dx, dy] of dP) {
    const x = kx + dx, y = ky + dy;
    if (onB(x, y) && diag[y * 8 + x] === opp('p')) res.push([diag[y * 8 + x], [x, y]]);
  }
  for (const [dx, dy] of dN) {
    const x = kx + dx, y = ky + dy;
    if (onB(x, y) && diag[y * 8 + x] === opp('n')) res.push([diag[y * 8 + x], [x, y]]);
  }
  for (const [dx, dy] of dBQ) {
    for (let i = 1; ; i++) {
      const x = kx + i * dx, y = ky + i * dy;
      if (!onB(x, y)) break;
      const ch = diag[y * 8 + x];
      if (ch !== EMPTY) {
        if (ch === opp('b') || ch === opp('q')) res.push([ch, [x, y]]);
        break;
      }
    }
  }
  for (const [dx, dy] of dRQ) {
    for (let i = 1; ; i++) {
      const x = kx + i * dx, y = ky + i * dy;
      if (!onB(x, y)) break;
      const ch = diag[y * 8 + x];
      if (ch !== EMPTY) {
        if (ch === opp('r') || ch === opp('q')) res.push([ch, [x, y]]);
        break;
      }
    }
  }
  return res;
}

export function trompResearch(pos) {
  const diag = pos.diagram;
  const wk = diag.indexOf('K');
  const bk = diag.indexOf('k');
  const wtm = pos.sideToMove === 'w';
  const ktm = wtm ? wk : bk;
  const kntm = wtm ? bk : wk;
  const yktm = Math.floor(ktm / 8), xktm = ktm % 8;
  const ykntm = Math.floor(kntm / 8), xkntm = kntm % 8;
  if (Math.abs(xktm - xkntm) <= 1 && Math.abs(yktm - ykntm) <= 1) return 'Illegal Adjacent Kings';

  const checksOnTM = checksOn(diag, ktm);
  const checksOnNTM = checksOn(diag, kntm);
  const tmInCheck = checksOnTM.length > 0;
  const ntmInCheck = checksOnNTM.length > 0;
  if (tmInCheck && ntmInCheck) return 'Illegal Both Kings in Check';
  if (ntmInCheck) return 'Illegal Side not to move in Check';

  const checkingpcs = checksOnTM.map(([ch]) => ch.toLowerCase()).sort().join('');
  if (checkingpcs.length > 2) return 'Illegal Triple Check';

  const { spare: slack, stats } = spareProms(diag);
  if (slack < 0) return 'Illegal Bishops Too Monochromatic' + stats;

  if (checkingpcs.length === 2) {
    if (checkingpcs === 'nn') return 'Illegal Double Knight Check';
    const [x0, y0] = [checksOnTM[0][1][0] - xktm, checksOnTM[0][1][1] - yktm];
    const [x1, y1] = [checksOnTM[1][1][0] - xktm, checksOnTM[1][1][1] - yktm];
    const innerProd = x0 * x1 + y0 * y1;
    const taxiCab = Math.abs(x0) + Math.abs(y0) + Math.abs(x1) + Math.abs(y1);
    const sharpAngle = innerProd > 0;
    const rightAngle = innerProd === 0;
    const discoverable = taxiCab >= MIN_DIST[checkingpcs];
    const promY = wtm ? 7 : 0;
    const promRowCheckers = checksOnTM.filter(([, [, y]]) => y === promY).length;
    const kDistToPromRow = wtm ? 7 - yktm : yktm;
    let promRowLegal = false;
    if (promRowCheckers === 0) {
      promRowLegal = sharpAngle && discoverable;
    } else if (promRowCheckers === 1) {
      promRowLegal =
        (rightAngle && taxiCab > 2 && kDistToPromRow <= 1 && slack > 0) ||
        (sharpAngle && (discoverable || kDistToPromRow === 1));
    } else if (promRowCheckers === 2) {
      promRowLegal = sharpAngle && (discoverable || (kDistToPromRow === 2 && slack > 0));
    }
    return promRowLegal ? 'Discovered Double Check' + stats : 'Illegal Double Check';
  }
  return (checkingpcs.length === 1 ? 'Single Check' : 'No Checks') + stats;
}
