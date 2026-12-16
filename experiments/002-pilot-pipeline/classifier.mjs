// Sound static & 1-ply retrograde illegality classifier + legal chess move generator/validator
// Every illegality rule here is mathematically proven necessary for reachability from the standard
// starting position under DECISIONS.md D1 (historical castling rights, strictly legal EP rights).

import { readFEN, checksOn, mkOpps } from '../001-tromp-reproduction/tromp_cpr.mjs';

const EMPTY = '.';
const isWhite = (ch) => ch >= 'A' && ch <= 'Z';
const isBlack = (ch) => ch >= 'a' && ch <= 'z';
const isDark = (sq) => (((sq % 8) & 1) !== ((Math.floor(sq / 8)) & 1));

// Check if square `sq` is attacked by color `byWhite` on board `diag` (including king attacks)
export function isSquareAttacked(diag, sq, byWhite) {
  const ky = Math.floor(sq / 8);
  const kx = sq % 8;
  const P = byWhite ? 'P' : 'p';
  const N = byWhite ? 'N' : 'n';
  const B = byWhite ? 'B' : 'b';
  const R = byWhite ? 'R' : 'r';
  const Q = byWhite ? 'Q' : 'q';
  const K = byWhite ? 'K' : 'k';
  const onB = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 8;

  // Pawns attacking (kx, ky): white pawns attack upward (y-1), so they sit at y+1
  const py = byWhite ? ky + 1 : ky - 1;
  if (py >= 0 && py < 8) {
    if (kx > 0 && diag[py * 8 + kx - 1] === P) return true;
    if (kx < 7 && diag[py * 8 + kx + 1] === P) return true;
  }
  // Knights
  const dN = [[2,1],[1,2],[-1,2],[-2,1],[-2,-1],[-1,-2],[1,-2],[2,-1]];
  for (const [dx, dy] of dN) {
    const x = kx + dx, y = ky + dy;
    if (onB(x, y) && diag[y * 8 + x] === N) return true;
  }
  // King
  for (let dx = -1; dx <= 1; dx++) {
    for (let dy = -1; dy <= 1; dy++) {
      if (dx === 0 && dy === 0) continue;
      const x = kx + dx, y = ky + dy;
      if (onB(x, y) && diag[y * 8 + x] === K) return true;
    }
  }
  // Bishops / Queens
  for (const [dx, dy] of [[1,1],[-1,1],[-1,-1],[1,-1]]) {
    for (let i = 1; ; i++) {
      const x = kx + i * dx, y = ky + i * dy;
      if (!onB(x, y)) break;
      const ch = diag[y * 8 + x];
      if (ch !== EMPTY) {
        if (ch === B || ch === Q) return true;
        break;
      }
    }
  }
  // Rooks / Queens
  for (const [dx, dy] of [[1,0],[0,1],[-1,0],[0,-1]]) {
    for (let i = 1; ; i++) {
      const x = kx + i * dx, y = ky + i * dy;
      if (!onB(x, y)) break;
      const ch = diag[y * 8 + x];
      if (ch !== EMPTY) {
        if (ch === R || ch === Q) return true;
        break;
      }
    }
  }
  return false;
}

// Strict legal en passant check (DECISIONS.md D1: matches Texel's TextIO::fixupEPSquare)
export function hasStrictlyLegalEP(pos) {
  const ep = pos.enPassant;
  if (ep === 0) return true;
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const epRow = Math.floor(ep / 8);
  const epFile = ep % 8;
  // White to move => ep on rank 6 (row 2), black pawn on row 3, origin row 1 empty
  // Black to move => ep on rank 3 (row 5), white pawn on row 4, origin row 6 empty
  if (wtm) {
    if (epRow !== 2 || diag[ep] !== EMPTY || diag[ep - 8] !== EMPTY || diag[ep + 8] !== 'p') {
      return false;
    }
  } else {
    if (epRow !== 5 || diag[ep] !== EMPTY || diag[ep + 8] !== EMPTY || diag[ep - 8] !== 'P') {
      return false;
    }
  }
  const capPawnSq = wtm ? ep + 8 : ep - 8;
  const myPawn = wtm ? 'P' : 'p';
  const myKingSq = diag.indexOf(wtm ? 'K' : 'k');
  for (const df of [-1, 1]) {
    const f = epFile + df;
    if (f < 0 || f > 7) continue;
    const fromSq = capPawnSq + df;
    if (diag[fromSq] !== myPawn) continue;
    // Simulate EP capture and check own king safety
    const tmp = diag.slice();
    tmp[fromSq] = EMPTY;
    tmp[capPawnSq] = EMPTY;
    tmp[ep] = myPawn;
    if (!isSquareAttacked(tmp, myKingSq, !wtm)) {
      return true;
    }
  }
  return false;
}

// Minimum-cost bipartite matching (Hungarian / exact DP over bitmask of 8 starting files, nPawns <= 8)
// Matches `pawns` (array of { file, maxDist }) to distinct starting files in 0..7 with cost |s - file| <= maxDist.
// Returns minimum total captures needed, or Infinity if infeasible!
function minPawnCapturesDP(pawns) {
  const n = pawns.length;
  if (n === 0) return 0;
  if (n > 8) return Infinity;
  // DP over starting files s = 0..7? Better: DP over mask of used starting files (size 256) iterating pawn by pawn!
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
        const nmask = mask | (1 << s);
        const val = cur + d;
        if (val < next[nmask]) next[nmask] = val;
      }
    }
    dp = next;
  }
  let best = INF;
  for (let mask = 0; mask < 256; mask++) {
    if (dp[mask] < best) best = dp[mask];
  }
  return best >= INF ? Infinity : best;
}

// Sound blocked-corner & trapped-original-bishop promotion accounting:
// 1. Any white pawn on rank 2 (row 6) has NEVER moved since move 0; any black pawn on rank 7 (row 1) has NEVER moved.
// 2. Corner bishop impossibility (Hypothesis 5a and its 3 symmetries):
//    - Black pawn on g7 (sq 14) => no black bishop on h8 (sq 7)
//    - Black pawn on b7 (sq 9)  => no black bishop on a8 (sq 0)
//    - White pawn on g2 (sq 54) => no white bishop on h1 (sq 63)
//    - White pawn on b2 (sq 49) => no white bishop on a1 (sq 56)
// 3. Trapped original bishop:
//    - If white pawns on b2 (49) and d2 (51), c1 (58) has been diagonally sealed since move 0.
//      If diag[58] !== 'B', White's original dark-squared bishop NEVER escaped c1 (it was captured on c1),
//      so ALL surviving white dark-squared bishops MUST be promoted!
//    - Symmetrically: e2(52)&g2(54) seals f1(61, light); b7(9)&d7(11) seals c8(2, light); e7(12)&g7(14) seals f8(5, dark).
function checkTrappedAndMaterial(pos) {
  const diag = pos.diagram;
  const cM = pos.castlings;

  // Castling rights require king & rook on home squares
  if ((cM & 8) && (diag[60] !== 'K' || diag[63] !== 'R')) return 'Illegal Castling Missing Piece';
  if ((cM & 4) && (diag[60] !== 'K' || diag[56] !== 'R')) return 'Illegal Castling Missing Piece';
  if ((cM & 2) && (diag[4] !== 'k' || diag[7] !== 'r')) return 'Illegal Castling Missing Piece';
  if ((cM & 1) && (diag[4] !== 'k' || diag[0] !== 'r')) return 'Illegal Castling Missing Piece';

  // Hypothesis 5(a) and symmetries: trapped corner bishops of same color
  if (diag[14] === 'p' && diag[7] === 'b') return 'Illegal Corner Bishop (bBh8 with bPg7)';
  if (diag[9] === 'p' && diag[0] === 'b') return 'Illegal Corner Bishop (bBa8 with bPb7)';
  if (diag[54] === 'P' && diag[63] === 'B') return 'Illegal Corner Bishop (wBh1 with wPg2)';
  if (diag[49] === 'P' && diag[56] === 'B') return 'Illegal Corner Bishop (wBa1 with wPb2)';

  // Count pieces & pawn coordinates
  let wP = 0, wQ = 0, wR = 0, wLB = 0, wDB = 0, wN = 0, wK = 0;
  let bP = 0, bQ = 0, bR = 0, bLB = 0, bDB = 0, bN = 0, bK = 0;
  const wPawnList = [];
  const bPawnList = [];

  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq];
    if (ch === EMPTY) continue;
    const row = Math.floor(sq / 8); // 0=rank8 .. 7=rank1
    const file = sq % 8;
    const dark = isDark(sq);
    switch (ch) {
      case 'K': wK++; break;
      case 'Q': wQ++; break;
      case 'R': wR++; break;
      case 'B': if (dark) wDB++; else wLB++; break;
      case 'N': wN++; break;
      case 'P':
        if (row === 0 || row === 7) return 'Illegal Pawn on Rank 1/8';
        wP++;
        wPawnList.push({ file, maxDist: 6 - row, fixedFile: row === 6 ? file : undefined });
        break;
      case 'k': bK++; break;
      case 'q': bQ++; break;
      case 'r': bR++; break;
      case 'b': if (dark) bDB++; else bLB++; break;
      case 'n': bN++; break;
      case 'p':
        if (row === 0 || row === 7) return 'Illegal Pawn on Rank 1/8';
        bP++;
        bPawnList.push({ file, maxDist: row - 1, fixedFile: row === 1 ? file : undefined });
        break;
    }
  }
  if (wK !== 1 || bK !== 1) return 'Illegal King Count';

  const wTot = wK + wQ + wR + wLB + wDB + wN + wP;
  const bTot = bK + bQ + bR + bLB + bDB + bN + bP;
  if (wTot > 16 || bTot > 16) return 'Illegal Too Many Pieces';

  // Trapped original bishop check
  const wOrigDBAvail = (diag[49] === 'P' && diag[51] === 'P' && diag[58] !== 'B') ? 0 : 1;
  const wOrigLBAvail = (diag[52] === 'P' && diag[54] === 'P' && diag[61] !== 'B') ? 0 : 1;
  const bOrigLBAvail = (diag[9] === 'p' && diag[11] === 'p' && diag[2] !== 'b') ? 0 : 1;
  const bOrigDBAvail = (diag[12] === 'p' && diag[14] === 'p' && diag[5] !== 'b') ? 0 : 1;

  // Original rook availability: if a rook is fixed by castling, it MUST be an original rook (already counted in wR)
  const wProms =
    Math.max(0, wQ - 1) +
    Math.max(0, wR - 2) +
    Math.max(0, wLB - wOrigLBAvail) +
    Math.max(0, wDB - wOrigDBAvail) +
    Math.max(0, wN - 2);
  const bProms =
    Math.max(0, bQ - 1) +
    Math.max(0, bR - 2) +
    Math.max(0, bLB - bOrigLBAvail) +
    Math.max(0, bDB - bOrigDBAvail) +
    Math.max(0, bN - 2);

  const wpx = 8 - wP - wProms; // max white pawns captured
  const bpx = 8 - bP - bProms; // max black pawns captured
  if (wpx < 0 || bpx < 0) return 'Illegal Promotion Budget Exceeded';

  // Tromp opposing-file lower bound with exact LB/DB & trapped-bishop promotions
  const caps = 32 - wTot - bTot;
  const maxuwp = bpx + caps - wProms;
  const maxubp = wpx + caps - bProms;
  if (maxuwp < 0 || maxubp < 0) return 'Illegal Capture-Promotion Budget';
  const minopp = Math.max(0, wP - maxuwp);
  const nOppFiles = mkOpps(diag).filter((l) => l.length > 0).length;
  if (nOppFiles < minopp) return 'Illegal Opposing Pawn Budget';

  // Exact pawn-capture assignment lower bound against opponent's missing pieces!
  // Every capture by a white pawn removes a black piece/pawn, so minWhitePawnCaps <= 16 - bTot.
  // Moreover, if black has an original trapped bishop missing (not on its home square), that's already part of 16 - bTot.
  // Even tighter: any pawn of white that must reach its current square via captures needs >= minWCaps captures.
  const minWCaps = minPawnCapturesDP(wPawnList);
  const minBCaps = minPawnCapturesDP(bPawnList);
  const bMissing = 16 - bTot;
  const wMissing = 16 - wTot;
  if (minWCaps > bMissing) return 'Illegal White Pawn Capture Budget';
  if (minBCaps > wMissing) return 'Illegal Black Pawn Capture Budget';

  // Also: an unmoved pawn on rank 7 (black) blocks any white pawn on the SAME file from promoting without capturing off the file!
  // Wait: let's keep only the 100% bulletproof check above + check combined captures!
  // Combined check: wait - minWCaps + minBCaps <= caps is automatically implied by minWCaps <= bMissing and minBCaps <= wMissing since bMissing + wMissing = caps.
  // What about pawns on the SAME file with an unmoved enemy pawn? Already covered if we check promotions? Leave to proof kernel for now.

  return null;
}

// 1-ply Sound Retrograde Check: does there exist ANY valid predecessor move by `!stm`?
// Crucial soundness requirement: must NOT miss ANY legal chess move (quiet, capture of ANY missing piece,
// promotion of any piece if opponent has <8 pawns, castling if relevant castling rights are clear, EP capture).
export function hasPossibleLastMove(pos) {
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const lastWhite = !wtm; // side that just moved
  const stmKingSq = diag.indexOf(wtm ? 'K' : 'k');
  const prevKingSq = diag.indexOf(lastWhite ? 'K' : 'k');
  const cM = pos.castlings;

  // Compute missing pieces of the side to move (eligible to have been captured on the last move!)
  let stmTot = 0;
  let stmPawns = 0;
  let lastPawns = 0;
  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq];
    if (ch === EMPTY) continue;
    if (wtm ? isWhite(ch) : isBlack(ch)) {
      stmTot++;
      if (ch === 'P' || ch === 'p') stmPawns++;
    } else {
      if (ch === 'P' || ch === 'p') lastPawns++;
    }
  }
  const canUncapture = stmTot < 16;
  const canUncapturePawn = canUncapture && stmPawns < 8;
  // Un-promotion requires lastWhite to have < 8 pawns (Wait: promoting removes a pawn of lastWhite, so lastWhite currently has <= 7 pawns!)
  const canUnpromote = lastPawns < 8;

  // Which squares are FIXED (cannot have been moved TO or FROM on the last move) by castling rights?
  // Remember: castling right for K/Q means e1 and h1/a1 NEVER moved and were NEVER captured!
  // Even more: the side that JUST moved (`lastWhite`) CANNOT have moved its king if it still has castling rights,
  // and cannot have moved a rook that still has its castling right!
  const lastKingLocked = lastWhite ? (cM & 12) !== 0 : (cM & 3) !== 0;
  const lockedSquares = new Set();
  if (cM & 8) { lockedSquares.add(60); lockedSquares.add(63); }
  if (cM & 4) { lockedSquares.add(60); lockedSquares.add(56); }
  if (cM & 2) { lockedSquares.add(4); lockedSquares.add(7); }
  if (cM & 1) { lockedSquares.add(4); lockedSquares.add(0); }

  // Helper: test if a predecessor board `pred` is valid (stm's king must NOT be in check on `pred`!)
  // Wait: on `pred`, it was `lastWhite`'s turn to move, so `stm`'s king (`stmKingSq`) CANNOT be attacked by `lastWhite`!
  const validPred = (pred) => !isSquareAttacked(pred, stmKingSq, lastWhite);

  // Case 1: En passant square is set -> the ONLY possible last move is that exact double pawn push!
  if (pos.enPassant !== 0) {
    const ep = pos.enPassant;
    const toSq = wtm ? ep + 8 : ep - 8;
    const fromSq = wtm ? ep - 8 : ep + 8;
    const movedPawn = lastWhite ? 'P' : 'p';
    if (diag[toSq] !== movedPawn || diag[ep] !== EMPTY || diag[fromSq] !== EMPTY) return false;
    const pred = diag.slice();
    pred[toSq] = EMPTY;
    pred[fromSq] = movedPawn;
    return validPred(pred);
  }

  // Build list of candidate un-captured pieces (on `toSq` when unmoving a piece from `toSq` back to `fromSq`)
  // Notice: un-capturing a piece on `toSq` can ONLY help by BLOCKING an attack on `stmKingSq`!
  // Any non-pawn piece (e.g. a knight/queen/etc.) blocks rays identically! Only pawn differs because a pawn can't be on rank 1/8.
  // So for checking whether SOME valid predecessor exists where `!isSquareAttacked(pred, stmKingSq, lastWhite)`,
  // the piece type placed back on `toSq` ONLY affects whether `toSq` is occupied (blocking `lastWhite`'s sliders)!
  // Because it's a `stm` piece, it NEVER attacks `stmKingSq` itself!
  // WAIT A SECOND! Verify that!
  // On `pred`, `validPred(pred)` ONLY checks `!isSquareAttacked(pred, stmKingSq, lastWhite)`!
  // Replacing `toSq` with ANY `stm` piece (say `'N'` or `'n'`) has the EXACT SAME effect on `isSquareAttacked(pred, stmKingSq, lastWhite)` as any other `stm` piece (it merely blocks sliding rays of `lastWhite` passing through `toSq`)!
  // Wait: what if `toSq` is on rank 1/8 and the ONLY missing `stm` piece is a pawn? Could `stm` have captured a pawn on rank 1/8? No, pawns can't be on rank 1/8!
  // Wait: can we check if `stm` has a missing NON-PAWN piece? Yes, if `stmTot < 16`, wait: a pawn could have promoted and been captured as a piece, so ANY missing `stm` piece could have been captured as a non-pawn piece UNLESS `stm` already has 15 non-pawn pieces (impossible since `stmTot < 16` means at least 1 missing slot; if `stmPawns == 8`, at least 1 original non-pawn piece is missing!). So whenever `canUncapture` is true (`stmTot < 16`), a non-pawn piece of `stm` is ALWAYS legally uncapturable on ANY square `0..63` (except a square locked by `stm`'s castling rights — wait, lockedSquares already can't hold a `lastWhite` piece!).
  const dummyStmPiece = wtm ? 'N' : 'n';

  const tryUnmove = (fromSq, toSq, pieceOnFrom) => {
    if (lockedSquares.has(fromSq)) return false;
    // Try quiet unmove (empty toSq)
    const pred = diag.slice();
    pred[toSq] = EMPTY;
    pred[fromSq] = pieceOnFrom;
    if (validPred(pred)) return true;
    // Try capture unmove (stm piece was on toSq)
    if (canUncapture) {
      pred[toSq] = dummyStmPiece;
      if (validPred(pred)) return true;
    }
    return false;
  };

  // Try unmoving every piece belonging to `lastWhite`
  const onB = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 8;
  const promRow = lastWhite ? 0 : 7; // rank 8 for white, rank 1 for black
  const prePromRow = lastWhite ? 1 : 6; // rank 7 for white, rank 2 for black
  const pawnStepBack = lastWhite ? 1 : -1; // row delta going backward for lastWhite's pawn (white moves row-- so back is row+1)
  const myPawn = lastWhite ? 'P' : 'p';

  for (let toSq = 0; toSq < 64; toSq++) {
    const ch = diag[toSq];
    if (ch === EMPTY) continue;
    if (lastWhite ? !isWhite(ch) : !isBlack(ch)) continue;
    if (lockedSquares.has(toSq)) continue; // piece locked by castling rights could not have moved!

    const ty = Math.floor(toSq / 8);
    const tx = toSq % 8;
    const type = ch.toLowerCase();

    // 1. Un-promotions (Q, R, B, N on promotion rank)
    if (canUnpromote && ty === promRow && (type === 'q' || type === 'r' || type === 'b' || type === 'n')) {
      // Quiet push promotion from (tx, prePromRow)
      const qFrom = prePromRow * 8 + tx;
      if (diag[qFrom] === EMPTY && !lockedSquares.has(qFrom)) {
        const pred = diag.slice();
        pred[toSq] = EMPTY;
        pred[qFrom] = myPawn;
        if (validPred(pred)) return true;
      }
      // Capture promotion from (tx +/- 1, prePromRow)
      if (canUncapture) {
        for (const df of [-1, 1]) {
          const fx = tx + df;
          if (fx < 0 || fx > 7) continue;
          const cFrom = prePromRow * 8 + fx;
          if (diag[cFrom] === EMPTY && !lockedSquares.has(cFrom)) {
            const pred = diag.slice();
            pred[toSq] = dummyStmPiece;
            pred[cFrom] = myPawn;
            if (validPred(pred)) return true;
          }
        }
      }
    }

    // 2. Normal unmoves by piece type
    if (type === 'p') {
      const fy1 = ty + pawnStepBack;
      // Single push back (quiet only)
      if (fy1 >= 1 && fy1 <= 6) {
        const from1 = fy1 * 8 + tx;
        if (diag[from1] === EMPTY && !lockedSquares.has(from1)) {
          const pred = diag.slice();
          pred[toSq] = EMPTY;
          pred[from1] = myPawn;
          if (validPred(pred)) return true;
        }
      }
      // Double push back (white: row 4 -> row 6; black: row 3 -> row 1), quiet only
      // Note: double push is valid with ep == 0 ONLY if no strictly legal EP capture would exist on `pos`!
      // Wait: if an adjacent enemy pawn exists, could it be pinned so EP wasn't legal? YES! So allowing double push
      // here unconditionally (when intervening & origin squares are empty) is 100% SOUND (never false negative)!
      const dblToRow = lastWhite ? 4 : 3;
      if (ty === dblToRow) {
        const midSq = (ty + pawnStepBack) * 8 + tx;
        const origSq = (ty + 2 * pawnStepBack) * 8 + tx;
        if (diag[midSq] === EMPTY && diag[origSq] === EMPTY && !lockedSquares.has(origSq)) {
          const pred = diag.slice();
          pred[toSq] = EMPTY;
          pred[origSq] = myPawn;
          if (validPred(pred)) return true;
        }
      }
      // Diagonal pawn capture back (requires canUncapture)
      if (canUncapture && fy1 >= 1 && fy1 <= 6) {
        for (const df of [-1, 1]) {
          const fx = tx + df;
          if (fx < 0 || fx > 7) continue;
          const fromC = fy1 * 8 + fx;
          if (diag[fromC] === EMPTY && !lockedSquares.has(fromC)) {
            // Normal diagonal capture
            const pred = diag.slice();
            pred[toSq] = dummyStmPiece;
            pred[fromC] = myPawn;
            if (validPred(pred)) return true;

            // En passant capture back! (white captured on rank 6 -> row 2; black captured on rank 3 -> row 5)
            const epCapRow = lastWhite ? 2 : 5;
            if (canUncapturePawn && ty === epCapRow) {
              const capPawnSq = (ty + pawnStepBack) * 8 + tx; // square of captured enemy pawn (rank 5 / 4)
              if (diag[capPawnSq] === EMPTY) {
                const predEP = diag.slice();
                predEP[toSq] = EMPTY;
                predEP[fromC] = myPawn;
                predEP[capPawnSq] = wtm ? 'P' : 'p';
                if (validPred(predEP)) return true;
              }
            }
          }
        }
      }
    } else if (type === 'n') {
      for (const [dx, dy] of [[2,1],[1,2],[-1,2],[-2,1],[-2,-1],[-1,-2],[1,-2],[2,-1]]) {
        const fx = tx + dx, fy = ty + dy;
        if (!onB(fx, fy)) continue;
        const fromSq = fy * 8 + fx;
        if (diag[fromSq] === EMPTY && tryUnmove(fromSq, toSq, ch)) return true;
      }
    } else if (type === 'k') {
      if (lastKingLocked) continue;
      for (let dx = -1; dx <= 1; dx++) {
        for (let dy = -1; dy <= 1; dy++) {
          if (dx === 0 && dy === 0) continue;
          const fx = tx + dx, fy = ty + dy;
          if (!onB(fx, fy)) continue;
          const fromSq = fy * 8 + fx;
          if (diag[fromSq] !== EMPTY) continue;
          // Predecessor kings cannot be adjacent (validPred already checks king-king attack!)
          if (tryUnmove(fromSq, toSq, ch)) return true;
        }
      }
      // Un-castling! (Only possible if lastWhite has NO castling rights now, king & rook on castled squares,
      // original squares empty, and transit squares not attacked by stm!)
      const homeRow = lastWhite ? 7 : 0;
      const myRook = lastWhite ? 'R' : 'r';
      if (ty === homeRow && tx === 6 && diag[homeRow * 8 + 5] === myRook &&
          diag[homeRow * 8 + 4] === EMPTY && diag[homeRow * 8 + 7] === EMPTY) {
        const pred = diag.slice();
        pred[homeRow * 8 + 6] = EMPTY;
        pred[homeRow * 8 + 5] = EMPTY;
        pred[homeRow * 8 + 4] = ch;
        pred[homeRow * 8 + 7] = myRook;
        if (validPred(pred) &&
            !isSquareAttacked(pred, homeRow * 8 + 4, wtm) &&
            !isSquareAttacked(pred, homeRow * 8 + 5, wtm) &&
            !isSquareAttacked(pred, homeRow * 8 + 6, wtm)) {
          return true;
        }
      }
      if (ty === homeRow && tx === 2 && diag[homeRow * 8 + 3] === myRook &&
          diag[homeRow * 8 + 4] === EMPTY && diag[homeRow * 8 + 0] === EMPTY && diag[homeRow * 8 + 1] === EMPTY) {
        const pred = diag.slice();
        pred[homeRow * 8 + 2] = EMPTY;
        pred[homeRow * 8 + 3] = EMPTY;
        pred[homeRow * 8 + 4] = ch;
        pred[homeRow * 8 + 0] = myRook;
        if (validPred(pred) &&
            !isSquareAttacked(pred, homeRow * 8 + 4, wtm) &&
            !isSquareAttacked(pred, homeRow * 8 + 3, wtm) &&
            !isSquareAttacked(pred, homeRow * 8 + 2, wtm)) {
          return true;
        }
      }
    } else {
      const dirs = [];
      if (type === 'b' || type === 'q') dirs.push([1,1],[-1,1],[-1,-1],[1,-1]);
      if (type === 'r' || type === 'q') dirs.push([1,0],[0,1],[-1,0],[0,-1]);
      for (const [dx, dy] of dirs) {
        for (let i = 1; ; i++) {
          const fx = tx + i * dx, fy = ty + i * dy;
          if (!onB(fx, fy)) break;
          const fromSq = fy * 8 + fx;
          if (diag[fromSq] !== EMPTY) break;
          if (tryUnmove(fromSq, toSq, ch)) return true;
        }
      }
    }
  }
  return false;
}

const START_BOARD = 'rnbqkbnrpppppppp................................PPPPPPPPRNBQKBNR';

// Combined sound static + 1-ply retrograde classifier
// Returns { status: 'legal' | 'illegal' | 'unknown', reason: string }
export function classifyStaticSound(pos) {
  const diag = pos.diagram;
  if (
    pos.sideToMove === 'w' &&
    pos.castlings === 15 &&
    pos.enPassant === 0 &&
    diag.join('') === START_BOARD
  ) {
    return { status: 'legal', reason: 'Standard starting position (0 plies)' };
  }
  const wk = diag.indexOf('K');
  const bk = diag.indexOf('k');
  const wtm = pos.sideToMove === 'w';
  const ktm = wtm ? wk : bk;
  const kntm = wtm ? bk : wk;

  // 1. Adjacent kings
  if (Math.abs((wk % 8) - (bk % 8)) <= 1 && Math.abs(Math.floor(wk / 8) - Math.floor(bk / 8)) <= 1) {
    return { status: 'illegal', reason: 'Adjacent Kings' };
  }

  // 2. Side not to move in check (includes both kings in check)
  const ntmChecks = checksOn(diag, kntm);
  if (ntmChecks.length > 0) {
    const tmChecks = checksOn(diag, ktm);
    return { status: 'illegal', reason: tmChecks.length > 0 ? 'Both Kings in Check' : 'Side Not To Move in Check' };
  }

  // 3. Triple or higher check
  const tmChecks = checksOn(diag, ktm);
  if (tmChecks.length > 2) {
    return { status: 'illegal', reason: 'Triple+ Check' };
  }

  // 4. Strictly legal EP check (DECISIONS.md D1)
  if (pos.enPassant !== 0 && !hasStrictlyLegalEP(pos)) {
    return { status: 'illegal', reason: 'No Strictly Legal EP Capture' };
  }

  // 5. Material, promotion, trapped bishop, opposing pawn, and pawn-capture-budget checks
  const matReason = checkTrappedAndMaterial(pos);
  if (matReason) {
    return { status: 'illegal', reason: matReason };
  }

  // 6. 1-ply sound retrograde check (no possible last move — catches illegal double checks,
  //    impossible pawn checks, castling-locked checker paradoxes, impossible EP double-push checks, etc.)
  if (!hasPossibleLastMove(pos)) {
    return { status: 'illegal', reason: 'No Possible Last Move (1-ply retro)' };
  }

  return { status: 'unknown', reason: 'Passed sound static + 1-ply retro checks' };
}
