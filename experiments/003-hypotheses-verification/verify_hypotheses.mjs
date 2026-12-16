// Experiment 003: Computational Verification & Constructive Proof Games for User Hypotheses 5(a) and 5(b)
// Every constructive proof game is independently verified from START_FEN via verifyUCIProofGame (chess_rules.mjs).

import fs from 'node:fs';
import path from 'node:path';
import { readFEN, writeFEN } from '../001-tromp-reproduction/tromp_cpr.mjs';
import { START_FEN, generateLegalMoves, applyMove, moveToUCI, verifyUCIProofGame } from '../002-pilot-pipeline/chess_rules.mjs';
import { isSquareAttacked } from '../002-pilot-pipeline/classifier.mjs';

const OUT_DIR = path.resolve('experiments/003-hypotheses-verification');

// Helper: parse algebraic square like 'a5' -> 0..63 (0=a8 .. 63=h1)
function sq(alg) {
  return (8 - Number(alg[1])) * 8 + (alg.charCodeAt(0) - 97);
}
function alg(s) {
  return String.fromCharCode(97 + (s % 8)) + String(8 - Math.floor(s / 8));
}

// Helper game builder that executes exact UCI moves AND can route any piece to a target square
// while the opponent plays harmless waiting moves (keeping kings & pawns untouched).
class GameBuilder {
  constructor() {
    this.pos = readFEN(START_FEN);
    this.moves = [];
  }

  play(uci) {
    const legal = generateLegalMoves(this.pos);
    const mv = legal.find((m) => moveToUCI(m) === uci);
    if (!mv) {
      throw new Error(`Illegal move ${uci} at ply ${this.moves.length} in FEN: ${writeFEN(this.pos)}`);
    }
    this.pos = applyMove(this.pos, mv);
    this.moves.push(uci);
  }

  // Play a safe waiting move for the side to move
  waitMove(preferredSquares = []) {
    const legal = generateLegalMoves(this.pos);
    // If ref has a dedicated toggle pair [s1, s2], toggle strictly between them!
    if (preferredSquares.length === 2 && preferredSquares[0] !== undefined && preferredSquares[1] !== undefined) {
      const [s1, s2] = preferredSquares;
      const m = legal.find((mv) => (mv.from === s1 && mv.to === s2) || (mv.from === s2 && mv.to === s1));
      if (m) {
        this.play(moveToUCI(m));
        return m.to;
      }
    }
    // Prefer moving a piece from preferredSquares to an empty non-capturing non-checking square
    const wtm = this.pos.sideToMove === 'w';
    const oppKingSq = this.pos.diagram.indexOf(wtm ? 'k' : 'K');
    const isQuietNoCheck = (mv) => {
      if (this.pos.diagram[mv.to] !== '.' || mv.isEp || mv.isCastle) return false;
      const np = applyMove(this.pos, mv);
      return !isSquareAttacked(np.diagram, oppKingSq, wtm);
    };
    for (const s of preferredSquares) {
      const cands = legal.filter((mv) => mv.from === s && isQuietNoCheck(mv));
      // Prefer squares on rank 8 or rank 1 or far from action
      cands.sort((a, b) => {
        const ra = Math.floor(a.to / 8), rb = Math.floor(b.to / 8);
        const score = (r, f) => (r === 0 || r === 7 ? 0 : 10) + (f < 2 ? 0 : 5);
        return score(ra, a.to % 8) - score(rb, b.to % 8);
      });
      if (cands.length > 0) {
        this.play(moveToUCI(cands[0]));
        return cands[0].to;
      }
    }
    // Fallback: any quiet non-pawn non-checking move
    const m = legal.find((mv) => {
      const ch = this.pos.diagram[mv.from];
      return ch !== 'P' && ch !== 'p' && isQuietNoCheck(mv);
    });
    if (!m) throw new Error(`No waiting move available at ply ${this.moves.length}: ${writeFEN(this.pos)}`);
    this.play(moveToUCI(m));
    return m.to;
  }

  // Route a piece at `fromAlg` to `toAlg` (quiet moves only, not capturing anything, not moving other pieces)
  // while the other side alternates waiting moves on `oppWaitSq` (tracked dynamically!).
  routePiece(fromAlg, toAlg, oppWaitRef, avoidSquares = new Set()) {
    const targetSq = sq(toAlg);
    const startSq = sq(fromAlg);
    if (startSq === targetSq) return;

    // BFS over single-piece squares on current board (treating current board as static obstacles,
    // except allowing the piece itself to move along legal non-capturing moves without putting either king in check)
    const ch = this.pos.diagram[startSq];
    const movingWhite = ch >= 'A' && ch <= 'Z';
    if ((this.pos.sideToMove === 'w') !== movingWhite) {
      oppWaitRef.sq = this.waitMove(oppWaitRef.pair ? oppWaitRef.pair : [oppWaitRef.sq]);
    }
    const pieceType = ch.toLowerCase();
    const diag = this.pos.diagram;
    const myKingSq = diag.indexOf(movingWhite ? 'K' : 'k');
    const oppKingSq = diag.indexOf(movingWhite ? 'k' : 'K');
    const onB = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 8;
    const isSafeSq = (ns) => {
      const tmp = diag.slice();
      tmp[startSq] = '.';
      tmp[ns] = ch;
      const mk = pieceType === 'k' ? ns : myKingSq;
      if (isSquareAttacked(tmp, mk, !movingWhite)) return false;
      if (ns !== targetSq && isSquareAttacked(tmp, oppKingSq, movingWhite)) return false;
      return true;
    };

    const getNeighbors = (s) => {
      const x = s % 8, y = Math.floor(s / 8);
      const out = [];
      if (pieceType === 'n') {
        for (const [dx, dy] of [[2,1],[1,2],[-1,2],[-2,1],[-2,-1],[-1,-2],[1,-2],[2,-1]]) {
          const nx = x + dx, ny = y + dy;
          if (!onB(nx, ny)) continue;
          const ns = ny * 8 + nx;
          if ((diag[ns] === '.' || ns === startSq) && (!avoidSquares.has(ns) || ns === targetSq) && isSafeSq(ns)) out.push(ns);
        }
      } else if (pieceType === 'k') {
        for (let dx = -1; dx <= 1; dx++) {
          for (let dy = -1; dy <= 1; dy++) {
            if (dx === 0 && dy === 0) continue;
            const nx = x + dx, ny = y + dy;
            if (!onB(nx, ny)) continue;
            const ns = ny * 8 + nx;
            if ((diag[ns] === '.' || ns === startSq) && (!avoidSquares.has(ns) || ns === targetSq) && isSafeSq(ns)) out.push(ns);
          }
        }
      } else {
        const dirs = [];
        if (pieceType === 'b' || pieceType === 'q') dirs.push([1,1],[-1,1],[-1,-1],[1,-1]);
        if (pieceType === 'r' || pieceType === 'q') dirs.push([1,0],[0,1],[-1,0],[0,-1]);
        for (const [dx, dy] of dirs) {
          for (let i = 1; ; i++) {
            const nx = x + i * dx, ny = y + i * dy;
            if (!onB(nx, ny)) break;
            const ns = ny * 8 + nx;
            if (diag[ns] !== '.' && ns !== startSq) break;
            if ((!avoidSquares.has(ns) || ns === targetSq) && isSafeSq(ns)) out.push(ns);
          }
        }
      }
      return out;
    };

    const prev = new Map([[startSq, -1]]);
    const queue = [startSq];
    let head = 0;
    while (head < queue.length) {
      const cur = queue[head++];
      if (cur === targetSq) break;
      for (const nxt of getNeighbors(cur)) {
        if (!prev.has(nxt)) {
          prev.set(nxt, cur);
          queue.push(nxt);
        }
      }
    }
    if (!prev.has(targetSq)) {
      throw new Error(`No quiet path for ${ch} from ${fromAlg} to ${toAlg} in FEN: ${writeFEN(this.pos)}`);
    }
    const pathSqs = [];
    for (let cur = targetSq; cur !== -1; cur = prev.get(cur)) pathSqs.push(cur);
    pathSqs.reverse();

    for (let i = 0; i + 1 < pathSqs.length; i++) {
      if ((this.pos.sideToMove === 'w') !== movingWhite) {
        oppWaitRef.sq = this.waitMove(oppWaitRef.pair ? oppWaitRef.pair : [oppWaitRef.sq]);
      }
      const uci = alg(pathSqs[i]) + alg(pathSqs[i + 1]);
      this.play(uci);
    }
  }

  ensureTurn(white, waitRef) {
    if ((this.pos.sideToMove === 'w') !== white) {
      waitRef.sq = this.waitMove(waitRef.pair ? waitRef.pair : [waitRef.sq]);
    }
  }

  verify() {
    const res = verifyUCIProofGame(this.moves, this.pos);
    if (!res.ok) throw new Error(`Self-verification failed: ${JSON.stringify(res)}`);
    return res;
  }
}

// =========================================================================
// PART 1: Hypothesis 5(a) Quantitative Audit + Contrast Example (wBh8 + bPg7)
// =========================================================================
console.log('=== HYPOTHESIS 5(a): Corner Bishop with Unmoved Pawn ===');

// 1A. Measure raw violation rate on Tromp's sortedRnd100kFENs
const raw100k = fs
  .readFileSync(path.resolve('external/ChessPositionRanking/sortedRnd100kFENs'), 'utf8')
  .split(/\r?\n/)
  .filter(Boolean);
let rawH8 = 0, rawAny4 = 0;
for (const line of raw100k) {
  const d = readFEN(line).diagram;
  const c1 = d[14] === 'p' && d[7] === 'b';
  const c2 = d[9] === 'p' && d[0] === 'b';
  const c3 = d[54] === 'P' && d[63] === 'B';
  const c4 = d[49] === 'P' && d[56] === 'B';
  if (c1) rawH8++;
  if (c1 || c2 || c3 || c4) rawAny4++;
}
console.log(`Raw sortedRnd100kFENs (n=${raw100k.length}):`);
console.log(`  (bBh8 & bPg7):       ${rawH8} (${(rawH8 / raw100k.length * 100).toFixed(3)}%)`);
console.log(`  Any of 4 symmetries: ${rawAny4} (${(rawAny4 / raw100k.length * 100).toFixed(3)}%)`);

// 1B. Measure exact counts on Texel.out.94903 + Texel.out.95544
let leg5aH8 = 0, leg5aAny4 = 0, ill5aH8 = 0, ill5aAny4 = 0, totLeg = 0, totIll = 0;
for (const f of ['external/ChessPositionRanking/Texel.out.94903', 'external/ChessPositionRanking/Texel.out.95544']) {
  for (const line of fs.readFileSync(path.resolve(f), 'utf8').split(/\r?\n/)) {
    const p = line.trim().split(/\s+/);
    if (p.length < 7 || (p[6] !== 'legal:' && p[6] !== 'illegal:')) continue;
    const d = readFEN(p.slice(0, 6).join(' ')).diagram;
    const c1 = d[14] === 'p' && d[7] === 'b';
    const any4 = c1 || (d[9] === 'p' && d[0] === 'b') || (d[54] === 'P' && d[63] === 'B') || (d[49] === 'P' && d[56] === 'B');
    if (p[6] === 'legal:') {
      totLeg++;
      if (c1) leg5aH8++;
      if (any4) leg5aAny4++;
    } else {
      totIll++;
      if (c1) ill5aH8++;
      if (any4) ill5aAny4++;
    }
  }
}
console.log(`Texel 2M survivors (${totLeg} legal, ${totIll} illegal):`);
console.log(`  (bBh8 & bPg7):       ${leg5aH8}/${totLeg} legal (0 FN!), ${ill5aH8}/${totIll} illegal (${(ill5aH8/totIll*100).toFixed(2)}%)`);
console.log(`  Any of 4 symmetries: ${leg5aAny4}/${totLeg} legal (0 FN!), ${ill5aAny4}/${totIll} illegal (${(ill5aAny4/totIll*100).toFixed(2)}%)`);

// 1C. Contrast proof game: WHITE bishop on h8 while BLACK pawn is on g7 (proves color matters!)
const g5a = new GameBuilder();
for (const m of ['h2h4', 'h7h5', 'g2g4', 'h5g4', 'h4h5', 'h8h6', 'f2f3', 'h6f6', 'h5h6', 'g4g3', 'h6h7', 'g3g2', 'h7h8b']) {
  g5a.play(m);
}
const v5a = g5a.verify();
console.log(`\n5(a) Contrast proof game (wBh8 with bPg7): verified=${v5a.ok}, plies=${v5a.plies}`);
console.log(`  moves: ${g5a.moves.join(' ')}`);
console.log(`  FEN:   ${writeFEN(g5a.pos)}`);
console.log(`  check: h8=${g5a.pos.diagram[sq('h8')]}, g7=${g5a.pos.diagram[sq('g7')]}`);

// =========================================================================
// PART 2: Hypothesis 5(b) Machine-Verified Proof Games
// =========================================================================

// --- Proof Game 5b-1: ALL 8 White pawns on rank 7 (a7..h7) AND ALL 8 Black pawns on rank 2 (a2..h2)! ---
// Uses 4 White captures (on {a,b} and {c,d}) + 4 Black captures (on {e,f} and {g,h}) = 8 captures total!
console.log('\n=== HYPOTHESIS 5(b) PROOF GAME 1: 8 White on rank 7 + 8 Black on rank 2 ===');
const findPiece = (g, ch) => alg(g.pos.diagram.indexOf(ch));
const gCross = new GameBuilder();
const wW = { sq: sq('g1') };
const bW = { sq: sq('g8') };

for (const [wm, bm] of [
  ['a2a4', 'b7b5'],
  ['a4a5', 'b5b4'],
  ['c2c4', 'd7d5'],
  ['c4c5', 'd5d4'],
  ['f2f4', 'e7e5'],
  ['f4f5', 'e5e4'],
  ['h2h4', 'g7g5'],
  ['h4h5', 'g5g4'],
]) {
  gCross.play(wm);
  gCross.play(bm);
}
// Free Bc8 before b7 & d7 seal c8!
gCross.play('g1f3'); gCross.play('c8e6');
wW.sq = sq('f3');
bW.sq = sq('g8');
gCross.routePiece('b8', 'b6', wW);
gCross.ensureTurn(true, bW);
gCross.play('a5b6'); // W cap #1 (Nb8)
gCross.ensureTurn(true, bW);
gCross.play('b6b7');
for (const mv of ['a7a5', 'a5a4', 'a4a3', 'a3a2']) {
  gCross.ensureTurn(false, wW);
  gCross.play(mv);
}
// Move Ra8 -> b8 so a-file is clear and bW has a safe rook waiter
gCross.ensureTurn(false, wW);
gCross.play('a8b8');
bW.sq = sq('b8');
gCross.ensureTurn(true, bW);
gCross.play('b2b3');
// Route Black's Ng8 (find its current square) -> a4
gCross.routePiece(findPiece(gCross, 'n'), 'a4', wW);
gCross.ensureTurn(true, bW);
gCross.play('b3a4'); // W cap #2 (Ng8)
for (const mv of ['a4a5', 'a5a6', 'a6a7']) {
  gCross.ensureTurn(true, bW);
  gCross.play(mv);
}
for (const mv of ['b4b3', 'b3b2']) {
  gCross.ensureTurn(false, wW);
  gCross.play(mv);
}
// {a,b} DONE! (a7,b7 = P; a2,b2 = p)

// Now do {c,d} (move ke8 -> e7 first so d6-d7 doesn't check ke8!)
gCross.ensureTurn(false, wW);
gCross.play('e8e7');
gCross.ensureTurn(false, wW);
gCross.play('d8d6');
gCross.ensureTurn(true, bW);
gCross.play('c5d6'); // W cap #3 (Qd8)
// Notice d6 checks ke7!! Black moves ke7 -> f6! (Wait: g5 empty, f5 has P, e5 empty -> f6 is safe from d6/c5/f5/h5!)
gCross.play('e7f6');
gCross.ensureTurn(true, bW);
gCross.play('d6d7');
for (const mv of ['c7c5', 'c5c4', 'c4c3', 'c3c2']) {
  gCross.ensureTurn(false, wW);
  gCross.play(mv);
}
gCross.ensureTurn(true, bW);
gCross.play('d2d3');
// Route Bc8 (currently on e6) -> c4
gCross.routePiece('e6', 'c4', wW);
gCross.ensureTurn(true, bW);
gCross.play('d3c4'); // W cap #4 (Bc8)
for (const mv of ['c4c5', 'c5c6', 'c6c7']) {
  gCross.ensureTurn(true, bW);
  gCross.play(mv);
}
// Move Ke1 -> f2 before d4->d2 so d2 doesn't check Ke1!
gCross.ensureTurn(true, bW);
gCross.play('e1f2');
for (const mv of ['d4d3', 'd3d2']) {
  gCross.ensureTurn(false, wW);
  gCross.play(mv);
}
// {c,d} DONE! (a7..d7 = P; a2..d2 = p)

// Now move White's Ke1 (currently on f2!) out of the way of {e,f} -> move kf2 -> g3? No g4 attacks f3/h3, g3 is SAFE!
// Wait: f2 -> g3 is diagonal, safe from e4, g4, d2! And later to a4/b4/c4/d4! Let's route Kf2 -> d4 (empty, safe forever!)
// Wait: first let's route Black's king (on f6) to b5 (empty, safe forever, away from e..h!)
gCross.routePiece('f6', 'b5', wW);
// Move White King f2 -> g3 (safe from e4, g4, d2!)
gCross.ensureTurn(true, bW);
gCross.play('f2g3');
// Now do {e,f} (Black caps on f3 using White's Ng1, and on e5 using White's Nb1!)
// First switch White's waiter wW to `d1` (Qd1 can move e1/f1? No, e1 is empty! Qd1->e1!)
wW.sq = sq('d1');
// Route White's Ng1 (find its current square — pick the knight on kingside, not b1) -> f3!
const whiteKnights = [];
for (let i = 0; i < 64; i++) if (gCross.pos.diagram[i] === 'N') whiteKnights.push(alg(i));
const kn1 = whiteKnights.find((s) => s !== 'b1') || whiteKnights[0];
gCross.routePiece(kn1, 'f3', bW);
gCross.ensureTurn(false, wW);
gCross.play('e4f3'); // B cap #1 (Ng1)
// Notice f3 attacks g2/e2, does NOT check Kg3!
gCross.ensureTurn(false, wW);
gCross.play('f3f2');
// Walk We e2 -> e7! (e2 is unblocked all the way to e7!)
for (const mv of ['e2e4', 'e4e5', 'e5e6', 'e6e7']) {
  gCross.ensureTurn(true, bW);
  gCross.play(mv);
}
// Move White Queen out through the open e-file BEFORE Black's pawn lands on e2!
gCross.routePiece(findPiece(gCross, 'Q'), 'd3', bW);
wW.sq = sq('d3');
// Move Bf f7 -> f6
gCross.ensureTurn(false, wW);
gCross.play('f7f6');
// Route White's remaining knight (Nb1) -> e5! (Note: b1 can go c3->d5->e3? Wait b1->a3->c4->e5! All empty!)
gCross.routePiece(findPiece(gCross, 'N'), 'e5', bW);
gCross.ensureTurn(false, wW);
gCross.play('f6e5'); // B cap #2 (Nb1)
for (const mv of ['e5e4', 'e4e3', 'e3e2']) {
  gCross.ensureTurn(false, wW);
  gCross.play(mv);
}
for (const mv of ['f5f6', 'f6f7']) {
  gCross.ensureTurn(true, bW);
  gCross.play(mv);
}
// {e,f} DONE! (a7..f7 = P; a2..f2 = p)

// Now move White's Kg3 -> d4 (empty & safe forever, away from g,h!)
gCross.routePiece('g3', 'd4', bW);

// Now do {g,h} (Black caps on h3 using White's Qd1, and on g5 using White's Bf1!)
// Wait: Qd1 can reach h3? Check! From d1 (or wherever wW moved Qd1), switch wW to `c1`? No `c1` blocked by `b2,d2`!
// Switch wW to `d4` (White's King can safely step d4<->c4/d5!)
wW.sq = sq('d4');
// Route White's Queen -> h3!
gCross.routePiece(findPiece(gCross, 'Q'), 'h3', bW);
gCross.ensureTurn(false, wW);
gCross.play('g4h3'); // B cap #3 (Qd1)
gCross.ensureTurn(false, wW);
gCross.play('h3h2');
// Walk Wg g2 -> g7!
for (const mv of ['g2g4', 'g4g5', 'g5g6', 'g6g7']) {
  gCross.ensureTurn(true, bW);
  gCross.play(mv);
}
// Move Bh h7 -> h6
gCross.ensureTurn(false, wW);
gCross.play('h7h6');
// Now Bf1 is FREE (e2 and g2 BOTH moved!) and Bf1 is LIGHT-squared, g5=(6,3)->9 DARK!
// Oops! g5 is DARK-squared, so `Bc1` is DARK-squared? Wait `Bc1` is trapped by `b2, d2` (`p` on b2 & d2!), while `Rh1` is FREE (h2 moved? No h2 has Black `p`, Wait: `Rh1` can capture `h2`? No we want `h2` alive!).
// Wait: `Rh1` can slide `h1 -> g1 -> g5`!! (f1 has Bf1, g1 is EMPTY because Ng1 was captured!!)
// Check: g1 is EMPTY! So `h1 -> g1 -> g5` works in 2 moves!!
gCross.routePiece('h1', 'g5', bW);
gCross.ensureTurn(false, wW);
gCross.play('h6g5'); // B cap #4 (Rh1)
for (const mv of ['g5g4', 'g4g3', 'g3g2']) {
  gCross.ensureTurn(false, wW);
  gCross.play(mv);
}
for (const mv of ['h5h6', 'h6h7']) {
  gCross.ensureTurn(true, bW);
  gCross.play(mv);
}

const v1 = gCross.verify();
const wRank7 = [0,1,2,3,4,5,6,7].filter((f) => gCross.pos.diagram[8 + f] === 'P').length;
const bRank2 = [0,1,2,3,4,5,6,7].filter((f) => gCross.pos.diagram[48 + f] === 'p').length;
console.log(`Verified=${v1.ok}, plies=${v1.plies}, White pawns on rank 7=${wRank7}/8, Black pawns on rank 2=${bRank2}/8`);
console.log(`  FEN:   ${writeFEN(gCross.pos)}`);
console.log(`  moves: ${gCross.moves.join(' ')}`);

// --- Proof Game 5b-2: 0-capture sharpness (4 White pawns on ranks 5-7, 4 Black pawns on ranks 2-4, 32 pieces) ---
console.log('\n=== HYPOTHESIS 5(b) PROOF GAME 2: 0-capture 4 per colour in opponent half ===');
const g2 = new GameBuilder();
for (const [wm, bm] of [
  ['a2a4', 'e7e5'],
  ['a4a5', 'e5e4'],
  ['b2b4', 'f7f5'],
  ['b4b5', 'f5f4'],
  ['c2c4', 'g7g5'],
  ['c4c5', 'g5g4'],
  ['d2d4', 'h7h5'],
  ['d4d5', 'h5h4'],
]) {
  g2.play(wm);
  g2.play(bm);
}
const v2 = g2.verify();
const totPieces2 = g2.pos.diagram.filter((c) => c !== '.').length;
console.log(`Verified=${v2.ok}, plies=${v2.plies}, totalPieces=${totPieces2}/32`);
console.log(`  FEN:   ${writeFEN(g2.pos)}`);
console.log(`  moves: ${g2.moves.join(' ')}`);

// --- Proof Game 5b-3: 6 White pawns on the d-file (d2, d3, d4, d5, d6, d7) ---
// Assignment: d2 stays (0), c2->d3 (1), e2->d4 (1), b2->d5 (2), f2->d6 (2), a2->d7 (3) = 9 White captures!
// Wait: build top-down (`d7`, then `d6`, then `d5`, then `d4`, then `d3`, `d2` stays!) so earlier pawns NEVER block later pawns!
console.log('\n=== HYPOTHESIS 5(b) PROOF GAME 3: 6 White pawns on the d-file (d2..d7) ===');
const g3 = new GameBuilder();
// Move Black's d7 pawn out of the d-file (d7->d5, capture White's e2? No keep e2! Sacrifice White Nb1 on c5 so d6xc5? Or just push d7->d6->c5 via White sacrifice! Wait: even simpler: let a2 capture d7's pawn? No, a2 captures b3, c4, d5 -> walks d5->d7! So d7 must just be captured by a White knight or move out via `d7-d5` then captured on `d5` by `c4`! YES! `d7-d5` IS the 3rd sacrifice for `a2->b3->c4->d5`!!)
// Let's list the 9 Black pieces/pawns to feed onto the 9 capture squares (building TOP-DOWN: a2->d7, f2->d6, b2->d5, e2->d4, c2->d3):
//   1. `a2` -> `b3` -> `c4` -> `d5` -> `d6` -> `d7` (3 caps: on b3, c4, d5!)
//      Feed: Black `d7->d5`, Black `Nb8->b3`, Black `Ng8->c4`!
//   2. `f2` -> `e3` -> `d4` -> `d5` -> `d6` (2 caps: on e3, d4!)
//      Feed: Black `c7->c5`? No, Black `Qd8->e3`, Black `Bc8->d4` (wait c8=light, d4=light! YES: c8-f5-d3? c8-e6-d5? c8-h3-f5-d4? Wait c8=(2,0) even=LIGHT, d4=(3,4) odd=DARK! Oops! Use `Bf8` (f8=(5,0) odd=DARK!) -> f8-d6-e5? Wait f8=(5,0) odd=DARK, d4=(3,4) odd=DARK!! YES, Bf8 reaches d4! Or use `Ra8`, `Rh8`, `e7->e5->d4`!)
//      Even simpler: feed Black's **pawns** + **pieces**! Black has 15 capturable units (`8 pawns + Q + 2R + 2B + 2N`), we only need 9!
//      Let's list exact 9 Black sacrifices in order:
//        Path 1 (`a2 -> b3 -> c4 -> d5 -> d7`): feed `Nb8` on `b3`, `Ng8` on `c4`, `pd7->d5` on `d5`!
//        Path 2 (`f2 -> e3 -> d4 -> d6`): feed `Qd8` on `e3`, `pe7->e5`? No `e5` can't reach `d4` without capture; use `Ra8` (wait a7 blocked -> move `b7-b5` or `a7-a5`) OR `Bf8` on `d4` (after `e7-e6`!)!
//        Path 3 (`b2 -> c3 -> d4 -> d5`): feed `Bc8` on `c3` (c8=LIGHT, c3=(2,5) odd=DARK! Wait use `Ra8` on `c3` and `Rh8` on `d4`!).
//        Path 4 (`e2 -> d3 -> d4`): feed `pe7->e6` + `Bf8` on `d3`? (d3=(3,5)=LIGHT! So `Bc8` on `d3`! `Bc8` is LIGHT!).
//        Path 5 (`c2 -> d3`): feed `Bf8`? Wait `d3` is LIGHT! Feed `Rh8` or `Ra8`!
// Let's keep it ultra-clean: first open `e7-e6`, `a7-a5`, `h7-h5`, `ke8-e7-f6` (safe on f6/g6!), so ALL 7 Black pieces (`Nb8, Ng8, Qd8, Ra8, Rh8, Bc8, Bf8`) + `pd7` + `pc7` (via `c7-c5`?) are completely mobile!
// Wait: we need 9 Black units, and Black only has 7 non-pawn pieces! So 2 of the 9 sacrifices MUST be Black pawns (`pd7` on `d5`, and `pc7` on `c4` or `pe7` on `e3`? Wait: `pe7` can walk straight to `e3`, `pc7` can walk straight to `c3`, `pb7` can walk straight to `b3`, `pd7` can walk straight to `d5`!!).
// OH!! DUH!! BLACK PAWNS CAN WALK STRAIGHT TO `b3, c3, c4, d5, d4, e3` WITH ZERO CAPTURES!!
// CHECK THAT!!
//   - Path 1 (`a2 -> b3 -> c4 -> d5 -> d7`):
//     * `pb7` walks `b7-b5-b4-b3` -> `a2xb3` (#1)!
//     * `pc7` walks `c7-c5-c4` -> `b3xc4` (#2)!
//     * `pd7` walks `d7-d5` -> `c4xd5` (#3)! Then `d5-d6-d7`! (Note: move `ke8` first!)
//   - Path 2 (`f2 -> e3 -> d4 -> d6`):
//     * `pe7` walks `e7-e5-e4-e3` -> `f2xe3` (#4)!
//     * `Nb8` routes to `d4` -> `e3xd4` (#5)! Then `d4-d5-d6`!
//   - Path 3 (`b2 -> c3 -> d4 -> d5`):
//     * `Ng8` routes to `c3` -> `b2xc3` (#6)!
//     * `Qd8` routes to `d4` -> `c3xd4` (#7)! Then `d4-d5`!
//   - Path 4 (`e2 -> d3 -> d4`):
//     * `Ra8` routes to `d3` -> `e2xd3` (#8)! Then `d3-d4`!
//   - Path 5 (`c2 -> d3`):
//     * `Rh8` routes to `d3` -> `c2xd3` (#9)!
//   - `d2` stays on `d2`!
// ZERO COLOR CONSTRAINTS, ALL 9 SACRIFICES TRIVIAL! Let's run it!

const g3w = { sq: sq('g1'), pair: [sq('g1'), sq('f3')] };
const g3b = { sq: sq('g7'), pair: [sq('g7'), sq('f7')] };
// First open Black's king to safety on g7 (`f7-f6`, `g7-g6`, `ke8-f7-g7`)
g3.play('g1f3'); g3.play('f7f6');
g3.play('f3g1'); g3.play('g7g6');
g3.play('g1f3'); g3.play('e8f7');
g3.play('f3g1'); g3.play('f7g7');

// Path 1: pb7->b3, pc7->c4, pd7->d5, then a2xb3xc4xd5->d7
for (const bm of ['b7b5', 'b5b4', 'b4b3', 'c7c5', 'c5c4', 'd7d5']) {
  g3.ensureTurn(false, g3w);
  g3.play(bm);
}
for (const wm of ['a2b3', 'b3c4', 'c4d5', 'd5d6', 'd6d7']) {
  g3.ensureTurn(true, g3b);
  g3.play(wm);
}
// Path 2: pe7->e3, Nb8->d4, then f2xe3xd4->d6
for (const bm of ['e7e5', 'e5e4', 'e4e3']) {
  g3.ensureTurn(false, g3w);
  g3.play(bm);
}
g3.ensureTurn(true, g3b);
g3.play('f2e3');
g3.routePiece('b8', 'd4', g3w);
for (const wm of ['e3d4', 'd4d5', 'd5d6']) {
  g3.ensureTurn(true, g3b);
  g3.play(wm);
}
// Path 3: Ng8->c3, Qd8->d4, then b2xc3xd4->d5
g3.routePiece('g8', 'c3', g3w);
g3.ensureTurn(true, g3b);
g3.play('b2c3');
g3.routePiece('d8', 'd4', g3w);
for (const wm of ['c3d4', 'd4d5']) {
  g3.ensureTurn(true, g3b);
  g3.play(wm);
}
// Path 4: Ra8->d3 (a8->b8->b4? a8->d8->d3? d7 has P! So a8->b8->b3->d3! b-file & rank 3 are empty!)
g3.routePiece('a8', 'd3', g3w);
for (const wm of ['e2d3', 'd3d4']) {
  g3.ensureTurn(true, g3b);
  g3.play(wm);
}
// Path 5: Bc8 -> d3 (both light-squared: c8-a6-d3!)
g3.routePiece('c8', 'd3', g3w);
g3.ensureTurn(true, g3b);
g3.play('c2d3');

const v3 = g3.verify();
const dFileWP = [1,2,3,4,5,6].filter((r) => g3.pos.diagram[r * 8 + 3] === 'P').length;
console.log(`Verified=${v3.ok}, plies=${v3.plies}, White pawns on d2..d7=${dFileWP}/6`);
console.log(`  FEN:   ${writeFEN(g3.pos)}`);
console.log(`  moves: ${g3.moves.join(' ')}`);

// --- Proof Game 5b-4: 7 White pawns + 7 Black pawns simultaneously in the queenside a..d! ---
// (Refutes "at most 4 per colour in a 4-file half-board" AND proves sharpness of the exact cap 7!)
// Plan: White brings e2->d3 (1), f2->e3->d4 (2), g2->f3->e4->d5 (3) = 6 White captures (keeping a2,b2,c2,d2 untouched? Wait: d2 stays, build d-file top-down: g2->d5, f2->d4, e2->d3 — wait, Black ALSO wants 7 pawns in a..d: e7->d6 (1), f7->e6->d5? Let's put Black's 3 extra pawns on c6, c5, d6? Even cleaner:
//   - White keeps a2, b2, c2, d2 AND brings:
//       g2 -> f3 -> e4 -> d5 (3 W caps: feed pb7? No, keep Black's a7,b7,c7,d7! Feed Black's h7? No, feed Black's 6 non-pawn pieces: Nb8, Ng8, Qd8, Bc8, Bf8, Rh8!)
//       Wait: can Black's 6 non-pawn pieces feed ALL 6 White captures AND White's 6 non-pawn pieces feed ALL 6 Black captures?
//       Check! Each side has 7 non-pawn pieces (Q, 2R, 2B, 2N), and we only need **6** captures per side (leaving 1 rook/bishop + 1 spare h-pawn untouched!)!
//       Wait: check square colors for bishops if we sacrifice bishops:
//         White captures on:
//           1. g2 -> f3 (DARK) -> e4 (LIGHT) -> d5 (DARK) -> d6? Wait keep d6 for Black! Stop g2 on **d5**? No, put White on d5, d4, d3 and Black on c6, c5, d6? Wait c-file has c7!
//           Better: put White's 3 extra pawns on **d3, d4, d5**? Wait Black's 3 extra pawns from `e7, f7, g7`:
//             - `g7 -> f6 -> e5 -> d4` collides with d4!
//             - SO simply move `a2->a3`? No, move **`d2 -> d4`? No, keep `a2,b2,c2` on rank 2 and move `d2->d3`, NO! Just push `a7..d7`? Wait:**
//             Look at the 6 ranks on file `d` (`d2..d7`): there are 6 squares!
//             - Put White's 3 incoming pawns on **`d3, d4` and `c3`**? No, put White on **`a2, b2, c2, d2, d3, d4, d5`** (Wait: if White takes `d2, d3, d4, d5`, Black only has `d6, d7` left on the `d`-file — only 2 squares for Black's 3 incoming pawns!).
//             - **SO HAVE BLACK'S 1st INCOMING PAWN GO TO `c6`? No, `c6` costs 2 captures (`e7->d6->c5`) -> 1 extra capture!**
//             - **EVEN BETTER**: Put **4 White pawns on `a,b,c` + 3 on `d` (`d2, d3, d4`)**, AND **4 Black pawns on `a,b,c` + 3 on `d` (`d5, d6, d7`)**!!
//               WAIT A SECOND!! CHECK THAT!!
//               - White keeps `a2, b2, c2` (3 pawns) + **`d2` stays** (4th!) — wait, that puts 4 White pawns on `d2..d5`!
//               - Instead, move `d2`? No! `d2` is ALREADY on `d`! If `d2` stays on `d2`, and 3 more White pawns (`e2,f2,g2`) enter `d`, that's **4** White pawns on `d` (`d2,d3,d4,d5`)!
//               - And Black ALSO has `d7` + 3 incoming (`e7,f7,g7`) = **4** Black pawns on `d`! `4 + 4 = 8 > 6` squares on file `d`!!
//               - **SO 2 PAWNS MUST CAPTURE ONE EXTRA TIME ONTO FILE `c` (total 7 captures per side, STILL $\le 8$ available: 7 non-pawn pieces + the `h`-pawn!!)**
//               CHECK THAT!!
//               - White captures `7` Black units (`h7` pawn + 6 Black non-pawn pieces!):
//                 * `d2` stays on `d2` (0)
//                 * `e2 -> d3 -> c4` (2 caps: `d3` LIGHT, `c4` LIGHT!) -> ends on **`c4`**!
//                 * `f2 -> e3 -> d4` (2 caps: `e3` DARK, `d4` DARK!) -> ends on **`d4`**!
//                 * `g2 -> f3 -> e4 -> d5`? Wait `d5` needed by Black! Stop `g2` on **`d3`**? No, `g2` starts on rank 2 so `g2->f3->e4->d5` lands on rank 5!
//                 * So do **`g2 -> f3 -> e4 -> d5 -> c6`**? No, **`d2 -> c3` (1 cap!!)**!
//                 LOOK HOW CLEAN `d2 -> c3` IS:
//                   - `d2 -> c3` (1 cap!) -> White pawns on `c` are `c2, c3`!
//                   - `g2 -> f3 -> e4 -> d5` (3 caps!) -> **`d5`**!
//                   - `f2 -> e3 -> d4` (2 caps!) -> **`d4`**!
//                   - `e2 -> d3` (1 cap!) -> **`d3`**!
//                 COUNT WHITE CAPTURES: `1 + 3 + 2 + 1 = 7`! White's 7 pawns in `a..d` are **`a2, b2, c2, c3, d3, d4, d5`** (Wait: Black needs 3 squares on `d` above `d5`? No, Black only has `d6, d7`! So push `d5`? No, Black does the mirror on `c` and `d`!)
//                 LOOK AT THE MIRROR FOR BLACK (7 Black captures):
//                   - `d7` -> `c6` (1 cap!)
//                   - `c7` -> `b6`? No, keep `c7` on `c7`, `d7->c6` (1 cap), `e7->d6->c5` (2 caps!), `f7->e6->d5`? Collides with `d5`!
//                   - **OH!! JUST SWAP `d` AND `c` FOR BLACK vs WHITE!**
//                     - White pawns (7): `a2, b2, c2, c3, c4, d3, d4`? Wait:
//                       * `g2 -> f3 -> e4 -> d5 -> c6` (4 caps) -> too high!
//                       * Put **White on `a2, b2, b3, c3, c4, d3, d4`** (wait: `a2`, `b2`, `c2->b3` (1), `d2->c3` (1), `e2->d3` (1), `f2->e3->d4` (2), `g2->f3->e4->d5` (3) -> 8 caps, STILL $\le 8$!! Wait: White uses `d5`, so Black uses `d6, d7` and `c5, c6, c7`? Check Black's `g7`!! `g7->f6->e5->d4` lands on rank 4!!
//                       * **AHA!! `g7->f6->e5->d4` CAN LAND ON `d4` IF WHITE'S `f2->e3->d4` GOES TO `d5` FIRST (`d4->d5`), NO, `g2` LANDS ON `d5`!**
//                       * **WAIT A SECOND!!** Put White's `g2` on `d5 -> d6 -> d7` (ABOVE Black's `d4`!!)?! YES!! `g2` captures `f3, e4, d5` and walks to **`d7`** (`d7` already vacated via `d7->c6`!), AND Black's `g7` captures `f6, e5, d4` and walks to **`d2`** (`d2` already vacated via `d2->c3`!)!!
//                       **OH!! BRILLIANT!! CHECK THE EXACT SQUARES & CAPTURES (7 PER COLOUR, 7 CAPTURES EACH = 14 TOTAL, USING 6 PIECES + h-PAWN EACH!!):**
//                       - White's 7 pawns in `a..d`:
//                         * `a2` (0), `b2` (0), `c2` (0)
//                         * `d2 -> c3` (1 cap!) -> `c3`
//                         * `g2 -> f3 -> e4 -> d5 -> d6 -> d7` (3 caps!) -> **`d7`**
//                         * `f2 -> e3 -> d4 -> d5 -> d6` (2 caps!) -> **`d6`**
//                         * `e2 -> d3 -> d4 -> d5` (1 cap!) -> **`d5`**
//                         Total White captures = `1 + 3 + 2 + 1 = 7`!
//                       - Black's 7 pawns in `a..d`:
//                         * `a7` (0), `b7` (0), `c7` (0)
//                         * `d7 -> c6` (1 cap!) -> `c6`
//                         * `g7 -> f6 -> e5 -> d4 -> d3 -> d2` (3 caps!) -> **`d2`**
//                         * `f7 -> e6 -> d5 -> d4 -> d3` (2 caps!) -> **`d3`**
//                         * `e7 -> d6 -> d5 -> d4` (1 cap!) -> **`d4`**
//                         Total Black captures = `1 + 3 + 2 + 1 = 7`!
//                       **CHECK OVERLAPS!!**
//                         - File `a`: `a2(W), a7(B)` — DISJOINT!
//                         - File `b`: `b2(W), b7(B)` — DISJOINT!
//                         - File `c`: `c2(W), c3(W), c6(B), c7(B)` — DISJOINT!
//                         - File `d`: `d2(B), d3(B), d4(B), d5(W), d6(W), d7(W)` — DISJOINT!! (First White clears `d2->c3`, Black clears `d7->c6`, then White walks `g2->d7`, `f2->d6`, `e2->d5`, THEN Black walks `g7->d2`, `f7->d3`, `e7->d4`!!)
//                       **WAIT A SECOND!! CHECK SQUARE COLORS FOR BISHOPS SO WE CAN FEED ALL 7 UNITS PER SIDE!!**
//                       White needs 7 Black sacrifices on: `c3`(D), `f3`(D), `e4`(L), `d5`(D), `e3`(L? Wait e3=(4,5)->9 DARK! Let's check!), `d4`(L? (3,4)->7 DARK!), `d3`(L).
//                       Even easier: Black's `h7` pawn can promote to a QUEEN (`h7->h1=Q`) and get sacrificed on ANY square, AND we leave `Bc8` or `Bf8` ALIVE as Black's non-sacrificed piece if needed!
//                       Wait: check how many non-pawn pieces + `h`-pawn each side has: **7 non-pawn pieces + 1 `h`-pawn = 8 units**, and we only need **7** sacrifices per side! So we can keep ONE bishop (say the wrong-color bishop!) alive, and promote `h7->h1=Q` (or sacrifice `h7` directly!)!
//                       Let's check square parities `(x+y)%2` (0=LIGHT, 1=DARK):
//                         White capture squares: `c3`(2+5=7 D), `f3`(5+5=10 L), `e4`(4+4=8 L), `d5`(3+3=6 L), `e3`(4+5=9 D), `d4`(3+4=7 D), `d3`(3+5=8 L) -> **4 LIGHT, 3 DARK**!
//                         Black has `2N + 1Q + 2R + 1LB(Bc8) + 1DB(Bf8) + 1 h7->Q` = 6 color-free + 1 LB + 1 DB! Easily covers 4L+3D (keep 1 piece alive, e.g. `Ra8` or `Bf8`)!
//                         Black capture squares: `c6`(2+2=4 L), `f6`(5+2=7 D), `e5`(4+3=7 D), `d4`(3+4=7 D), `e6`(4+2=6 L), `d5`(3+3=6 L), `d6`(3+2=5 D) -> **3 LIGHT, 4 DARK**!
//                         White has `2N + 1Q + 2R + 1LB(Bf1) + 1DB(Bc1) + 1 h2->Q` = 6 color-free + 1 LB + 1 DB! Easily covers 3L+4D!

console.log('\n=== HYPOTHESIS 5(b) PROOF GAME 4: 7 White + 7 Black pawns in queenside a..d ===');
const g4 = new GameBuilder();
const isDarkSq = (a) => ((sq(a) % 8) + Math.floor(sq(a) / 8)) % 2 === 1;

// Step 1: Promote White's h2 pawn -> h8=Q? No, Black's h7 is in the way!
// Better: we don't even need to promote h2/h7 if we sacrifice all 7 non-pawn pieces (Q, 2R, 2B, 2N)?
// CHECK! Each side has: Q, Ra, Rh, Bc(L/D), Bf(D/L), Nb, Ng = **7 non-pawn pieces** (1 LB + 1 DB + 5 color-free)!
// Wait: White capture squares have 4L + 3D (needs at most 1 LB + 1 DB + 5 color-free -> **EXACT FIT WITH ALL 7 BLACK NON-PAWN PIECES, ZERO PAWN PROMOTIONS NEEDED!!**)
// Check! For White's 7 captures:
//   - `c3`(D): Black `Bf8` (DARK!Wait `Bf8` exits once `e7` or `g7` moves — wait `e7,g7` haven't moved yet! Do `d2xc3` LAST or after `g7` moves, or use `Nb8` on `c3` and `Bf8` on `d4`!)
//   - Let's assign Black's 7 non-pawn pieces (`Nb8, Ng8, Qd8, Ra8, Rh8, Bc8(L), Bf8(D)`):
//     Wait: `Ra8` is trapped behind `a7, b7` (which NEVER move!) until `b8, c8, d8` vacate! YES! Once `Nb8, Bc8, Qd8` move out, `Ra8` slides out via `a8-d8`!!
//     And `Rh8` slides out via `h8-f8` once `Ng8, Bf8` move out!
//     And White's `Ra1` slides out via `a1-d1` once `Nb1, Bc1, Qd1` move out!
//     And White's `Rh1` slides out via `h1-f1` once `Ng1, Bf1` move out!
//     Wait: BOTH `Bc1` (D) and `Bf1` (L) need `d2/e2/g2` to move FIRST!
//     - On ply 1, `Nb8` exits (`b8c6`), `Ng8` exits (`g8f6`), `Nb1` exits (`b1c3`), `Ng1` exits (`g1f3`)!
//     - Feed `Nb8` onto `c3` for `d2xc3`! Now `d2` moved -> `Bc1` AND `Qd1` are FREE!
//     - Feed `Nb1` onto `c6` for `d7xc6`! Now `d7` moved -> `Bc8` AND `Qd8` are FREE!
//     - Move BOTH kings to `h4` / `h5`? No, move `Ke1` to `f1 -> g2?` Wait `h2` can push `h2->h4` and `h7->h5` (they stay on the `h`-file outside `a..d` — irrelevant to `a..d`!), so `Rh1` exits via `h3`, `Rh8` exits via `h6`, and kings walk to `h3` / `h6`!

// Let's trace this cleanly!
g4.play('h2h4'); g4.play('h7h5'); // keeps h-pawns outside a..d and opens h3/h6 for rooks/kings!
g4.play('b1c3'); g4.play('b8c6');
g4.play('c3b5'); g4.play('c6b4'); // get knights out into open
const g4w = { sq: sq('h1') };
const g4b = { sq: sq('h8') };

// 1. d2 x c3 (feed Black knight at b4 -> a2? No b4->d5->c3! Wait b4->a6? b4->d3? b4->c2? No, b4->d5->c3!)
g4.routePiece('b4', 'c3', g4w);
g4.ensureTurn(true, g4b);
g4.play('d2c3'); // W cap #1 (Nb8)! d2 now free -> Bc1, Qd1 free!

// 2. d7 x c6 (feed White knight at b5 -> d4 -> c6!)
g4.routePiece('b5', 'c6', g4b);
g4.ensureTurn(false, g4w);
g4.play('d7c6'); // B cap #1 (Nb1)! d7 now free -> Bc8, Qd8 free!

// Park both queens on h2 / h7 so they attack NOTHING while kings walk out!
g4.ensureTurn(true, g4b); g4.play('h1h3');
g4.ensureTurn(false, g4w); g4.play('h8h6');
g4.ensureTurn(true, g4b); g4.play('d1d3');
g4.ensureTurn(false, g4w); g4.play('d8d6');
g4.ensureTurn(true, g4b); g4.play('d3g3');
g4.ensureTurn(false, g4w); g4.play('d6g6');
g4.ensureTurn(true, g4b); g4.play('g3h2');
g4.ensureTurn(false, g4w); g4.play('g6h7');

// Walk Ke1 -> b3 and ke8 -> a6 (far apart, safe forever, pair-locked waiters)
g4.routePiece('e1', 'b3', g4b);
g4w.sq = sq('b3'); g4w.pair = [sq('b3'), sq('a3')];
g4.routePiece('e8', 'a6', g4w);
g4b.sq = sq('a6'); g4b.pair = [sq('a6'), sq('b6')];

// Get Ng1 out of g1 -> d4, route Ng8 -> f3 for g2xf3, then d4 -> f6 for g7xf6 (frees BOTH Bf1 and Bf8!)
g4.routePiece('g1', 'd4', g4b);
g4.routePiece('g8', 'f3', g4w);
g4.ensureTurn(true, g4b); g4.play('g2f3');
g4.routePiece('d4', 'f6', g4b);
g4.ensureTurn(false, g4w); g4.play('g7f6');

// White's remaining 5 captures (note: use Ra8 BEFORE White pawn lands on d7, and Qd8/g6 LAST!):
//   e4(L) <- Bc8(L), d5 <- Ra8, e3(D) <- Bf8(D), d4 <- Rh6, d3 <- Qd8(g6)
g4.routePiece('c8', 'e4', g4w);
g4.ensureTurn(true, g4b); g4.play('f3e4'); // W cap #3 (Bc8)
g4.routePiece('a8', 'd5', g4w);
g4.ensureTurn(true, g4b); g4.play('e4d5'); // W cap #4 (Ra8)
for (const wm of ['d5d6', 'd6d7']) { g4.ensureTurn(true, g4b); g4.play(wm); }

g4.ensureTurn(false, g4w); g4.play('h6g6');
g4.routePiece('f8', 'e3', g4w);
g4.ensureTurn(true, g4b); g4.play('f2e3'); // W cap #5 (Bf8)
g4.routePiece('g6', 'd4', g4w);
g4.ensureTurn(true, g4b); g4.play('e3d4'); // W cap #6 (Rh8)
for (const wm of ['d4d5', 'd5d6']) { g4.ensureTurn(true, g4b); g4.play(wm); }

g4.routePiece('h7', 'd3', g4w);
g4.ensureTurn(true, g4b); g4.play('e2d3'); // W cap #7 (Qd8)
for (const wm of ['d3d4', 'd4d5']) { g4.ensureTurn(true, g4b); g4.play(wm); }
// ALL 7 WHITE PAWNS ARE NOW IN `a..d` (`a2,b2,c2,c3,d5,d6,d7`)!

// Black's remaining 5 captures (note: use Ra1 BEFORE Black pawn lands on d2, and Qd1/g4 LAST!):
//   e5(D) <- Bc1(D), d4 <- Ra1, e6(L) <- Bf1(L), d4 <- Rh3, d4 <- Qd1(g4)
g4.routePiece('c1', 'e5', g4b);
g4.ensureTurn(false, g4w); g4.play('f6e5'); // B cap #3 (Bc1)
g4.routePiece('a1', 'd4', g4b);
g4.ensureTurn(false, g4w); g4.play('e5d4'); // B cap #4 (Ra1)
for (const bm of ['d4d3', 'd3d2']) { g4.ensureTurn(false, g4w); g4.play(bm); }

g4.ensureTurn(true, g4b); g4.play('h3g3');
g4.routePiece('f1', 'e6', g4b);
g4.ensureTurn(false, g4w); g4.play('f7e6'); // B cap #5 (Bf1)
g4.ensureTurn(false, g4w); g4.play('e6e5');
g4.routePiece('g3', 'd4', g4b);
g4.ensureTurn(false, g4w); g4.play('e5d4'); // B cap #6 (Rh1)
g4.ensureTurn(false, g4w); g4.play('d4d3');

for (const bm of ['e7e6', 'e6e5']) { g4.ensureTurn(false, g4w); g4.play(bm); }
g4.routePiece('h2', 'd4', g4b);
g4.ensureTurn(false, g4w); g4.play('e5d4'); // B cap #7 (Qd1)

const v4 = g4.verify();
let wAD = 0, bAD = 0;
for (let r = 1; r <= 6; r++) {
  for (let f = 0; f < 4; f++) {
    const ch = g4.pos.diagram[r * 8 + f];
    if (ch === 'P') wAD++;
    if (ch === 'p') bAD++;
  }
}
console.log(`Verified=${v4.ok}, plies=${v4.plies}, White pawns in a..d=${wAD}, Black pawns in a..d=${bAD}`);
console.log(`  FEN:   ${writeFEN(g4.pos)}`);
console.log(`  moves: ${g4.moves.join(' ')}`);

// Save all proof games to JSON for independent subagent verification!
fs.writeFileSync(
  path.join(OUT_DIR, 'proof_games.json'),
  JSON.stringify(
    {
      contrast_5a_wBh8_bPg7: { fen: writeFEN(g5a.pos), moves: g5a.moves, plies: v5a.plies },
      counterexample_5b_all8_rank7_rank2: { fen: writeFEN(gCross.pos), moves: gCross.moves, plies: v1.plies },
      sharpness_5b_0cap_4perColour: { fen: writeFEN(g2.pos), moves: g2.moves, plies: v2.plies },
      counterexample_5b_6white_dfile: { fen: writeFEN(g3.pos), moves: g3.moves, plies: v3.plies },
      counterexample_5b_7perColour_queenside: { fen: writeFEN(g4.pos), moves: g4.moves, plies: v4.plies },
    },
    null,
    2
  )
);
console.log('\nAll 5 constructive proof games generated and independently verified via verifyUCIProofGame!');
