// Exact FIDE chess move generator, legal move executor, perft validator, SAN proof-game verifier,
// and lightweight bounded heuristic beam search for constructive proof games.

import { readFEN, writeFEN } from '../001-tromp-reproduction/tromp_cpr.mjs';
import { isSquareAttacked } from './classifier.mjs';

const EMPTY = '.';
const isWhite = (ch) => ch >= 'A' && ch <= 'Z';
const isBlack = (ch) => ch >= 'a' && ch <= 'z';

export const START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

export function clonePos(pos) {
  return {
    diagram: pos.diagram.slice(),
    sideToMove: pos.sideToMove,
    castlings: pos.castlings,
    enPassant: pos.enPassant,
    num0: 0,
    num1: 1,
  };
}

// Compute strictly-legal EP square after a double push to `toSq` by `pushedWhite`
function computeStrictEpSquare(diag, nextWtm, epCand) {
  const capPawnSq = nextWtm ? epCand + 8 : epCand - 8;
  const myPawn = nextWtm ? 'P' : 'p';
  const myKingSq = diag.indexOf(nextWtm ? 'K' : 'k');
  const epFile = epCand % 8;
  for (const df of [-1, 1]) {
    const f = epFile + df;
    if (f < 0 || f > 7) continue;
    const fromSq = capPawnSq + df;
    if (diag[fromSq] !== myPawn) continue;
    const tmp = diag.slice();
    tmp[fromSq] = EMPTY;
    tmp[capPawnSq] = EMPTY;
    tmp[epCand] = myPawn;
    if (!isSquareAttacked(tmp, myKingSq, !nextWtm)) return epCand;
  }
  return 0;
}

// Generate all strictly legal moves: { from, to, prom, isEp, isCastle }
export function generateLegalMoves(pos) {
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const myKingCh = wtm ? 'K' : 'k';
  const myKingSq = diag.indexOf(myKingCh);
  const onB = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 8;
  const isMine = wtm ? isWhite : isBlack;
  const isOpp = wtm ? isBlack : isWhite;
  const moves = [];

  const pushIfLegal = (from, to, prom = '', isEp = false, isCastle = false) => {
    const tmp = diag.slice();
    const piece = tmp[from];
    tmp[from] = EMPTY;
    if (isEp) {
      tmp[wtm ? to + 8 : to - 8] = EMPTY;
    } else if (isCastle) {
      const row = Math.floor(from / 8);
      if (to % 8 === 6) {
        tmp[row * 8 + 7] = EMPTY;
        tmp[row * 8 + 5] = wtm ? 'R' : 'r';
      } else {
        tmp[row * 8 + 0] = EMPTY;
        tmp[row * 8 + 3] = wtm ? 'R' : 'r';
      }
    }
    tmp[to] = prom ? (wtm ? prom.toUpperCase() : prom.toLowerCase()) : piece;
    const kSq = piece === myKingCh ? to : myKingSq;
    if (!isSquareAttacked(tmp, kSq, !wtm)) {
      moves.push({ from, to, prom, isEp, isCastle });
    }
  };

  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq];
    if (ch === EMPTY || !isMine(ch)) continue;
    const y = Math.floor(sq / 8);
    const x = sq % 8;
    const type = ch.toLowerCase();

    if (type === 'p') {
      const dir = wtm ? -1 : 1;
      const startRow = wtm ? 6 : 1;
      const promRow = wtm ? 0 : 7;
      const ny = y + dir;
      // Forward push
      if (ny >= 0 && ny < 8 && diag[ny * 8 + x] === EMPTY) {
        if (ny === promRow) {
          for (const pr of ['q', 'r', 'b', 'n']) pushIfLegal(sq, ny * 8 + x, pr);
        } else {
          pushIfLegal(sq, ny * 8 + x);
          if (y === startRow && diag[(y + 2 * dir) * 8 + x] === EMPTY) {
            pushIfLegal(sq, (y + 2 * dir) * 8 + x);
          }
        }
      }
      // Captures + EP
      for (const dx of [-1, 1]) {
        const nx = x + dx;
        if (nx < 0 || nx > 7 || ny < 0 || ny > 7) continue;
        const to = ny * 8 + nx;
        if (isOpp(diag[to])) {
          if (ny === promRow) {
            for (const pr of ['q', 'r', 'b', 'n']) pushIfLegal(sq, to, pr);
          } else {
            pushIfLegal(sq, to);
          }
        } else if (pos.enPassant !== 0 && to === pos.enPassant) {
          pushIfLegal(sq, to, '', true, false);
        }
      }
    } else if (type === 'n') {
      for (const [dx, dy] of [[2,1],[1,2],[-1,2],[-2,1],[-2,-1],[-1,-2],[1,-2],[2,-1]]) {
        const nx = x + dx, ny = y + dy;
        if (!onB(nx, ny)) continue;
        const to = ny * 8 + nx;
        if (!isMine(diag[to])) pushIfLegal(sq, to);
      }
    } else if (type === 'k') {
      for (let dx = -1; dx <= 1; dx++) {
        for (let dy = -1; dy <= 1; dy++) {
          if (dx === 0 && dy === 0) continue;
          const nx = x + dx, ny = y + dy;
          if (!onB(nx, ny)) continue;
          const to = ny * 8 + nx;
          if (!isMine(diag[to])) pushIfLegal(sq, to);
        }
      }
      // Castling
      const homeRow = wtm ? 7 : 0;
      const kBit = wtm ? 8 : 2;
      const qBit = wtm ? 4 : 1;
      if (sq === homeRow * 8 + 4 && !isSquareAttacked(diag, sq, !wtm)) {
        if ((pos.castlings & kBit) &&
            diag[homeRow * 8 + 5] === EMPTY && diag[homeRow * 8 + 6] === EMPTY &&
            diag[homeRow * 8 + 7] === (wtm ? 'R' : 'r') &&
            !isSquareAttacked(diag, homeRow * 8 + 5, !wtm) &&
            !isSquareAttacked(diag, homeRow * 8 + 6, !wtm)) {
          pushIfLegal(sq, homeRow * 8 + 6, '', false, true);
        }
        if ((pos.castlings & qBit) &&
            diag[homeRow * 8 + 3] === EMPTY && diag[homeRow * 8 + 2] === EMPTY &&
            diag[homeRow * 8 + 1] === EMPTY &&
            diag[homeRow * 8 + 0] === (wtm ? 'R' : 'r') &&
            !isSquareAttacked(diag, homeRow * 8 + 3, !wtm) &&
            !isSquareAttacked(diag, homeRow * 8 + 2, !wtm)) {
          pushIfLegal(sq, homeRow * 8 + 2, '', false, true);
        }
      }
    } else {
      const dirs = [];
      if (type === 'b' || type === 'q') dirs.push([1,1],[-1,1],[-1,-1],[1,-1]);
      if (type === 'r' || type === 'q') dirs.push([1,0],[0,1],[-1,0],[0,-1]);
      for (const [dx, dy] of dirs) {
        for (let i = 1; ; i++) {
          const nx = x + i * dx, ny = y + i * dy;
          if (!onB(nx, ny)) break;
          const to = ny * 8 + nx;
          if (isMine(diag[to])) break;
          pushIfLegal(sq, to);
          if (diag[to] !== EMPTY) break;
        }
      }
    }
  }
  return moves;
}

export function applyMove(pos, mv) {
  const diag = pos.diagram.slice();
  const wtm = pos.sideToMove === 'w';
  const piece = diag[mv.from];
  diag[mv.from] = EMPTY;
  if (mv.isEp) {
    diag[wtm ? mv.to + 8 : mv.to - 8] = EMPTY;
  } else if (mv.isCastle) {
    const row = Math.floor(mv.from / 8);
    if (mv.to % 8 === 6) {
      diag[row * 8 + 7] = EMPTY;
      diag[row * 8 + 5] = wtm ? 'R' : 'r';
    } else {
      diag[row * 8 + 0] = EMPTY;
      diag[row * 8 + 3] = wtm ? 'R' : 'r';
    }
  }
  diag[mv.to] = mv.prom ? (wtm ? mv.prom.toUpperCase() : mv.prom.toLowerCase()) : piece;

  let cM = pos.castlings;
  if (mv.from === 60 || mv.to === 60) cM &= ~12;
  if (mv.from === 63 || mv.to === 63) cM &= ~8;
  if (mv.from === 56 || mv.to === 56) cM &= ~4;
  if (mv.from === 4 || mv.to === 4) cM &= ~3;
  if (mv.from === 7 || mv.to === 7) cM &= ~2;
  if (mv.from === 0 || mv.to === 0) cM &= ~1;

  let ep = 0;
  if ((piece === 'P' || piece === 'p') && Math.abs(mv.to - mv.from) === 16) {
    const epCand = (mv.from + mv.to) >> 1;
    ep = computeStrictEpSquare(diag, !wtm, epCand);
  }

  return {
    diagram: diag,
    sideToMove: wtm ? 'b' : 'w',
    castlings: cM,
    enPassant: ep,
    num0: 0,
    num1: 1,
  };
}

export function perft(pos, depth) {
  if (depth === 0) return 1;
  const moves = generateLegalMoves(pos);
  if (depth === 1) return moves.length;
  let total = 0;
  for (const mv of moves) {
    total += perft(applyMove(pos, mv), depth - 1);
  }
  return total;
}

export function sqToAlg(sq) {
  return String.fromCharCode(97 + (sq % 8)) + String(8 - Math.floor(sq / 8));
}

export function moveToUCI(mv) {
  return sqToAlg(mv.from) + sqToAlg(mv.to) + (mv.prom || '');
}

export function pos4Equal(a, b) {
  if (a.sideToMove !== b.sideToMove || a.castlings !== b.castlings || a.enPassant !== b.enPassant) {
    return false;
  }
  for (let i = 0; i < 64; i++) {
    if (a.diagram[i] !== b.diagram[i]) return false;
  }
  return true;
}

// Parse & verify a SAN move list from START_FEN against a target 4-field FEN
export function verifySANProofGame(sanMoves, goalPos) {
  let pos = readFEN(START_FEN);
  for (let i = 0; i < sanMoves.length; i++) {
    const raw = sanMoves[i].replace(/[+#!?]+$/g, '');
    const legal = generateLegalMoves(pos);
    let matched = null;

    if (raw === 'O-O' || raw === '0-0') {
      matched = legal.find((m) => m.isCastle && m.to % 8 === 6);
    } else if (raw === 'O-O-O' || raw === '0-0-0') {
      matched = legal.find((m) => m.isCastle && m.to % 8 === 2);
    } else {
      const m = raw.match(/^([NBRQK])?([a-h])?([1-8])?x?([a-h][1-8])(?:=?([QRBN]))?$/);
      if (!m) return { ok: false, error: `Cannot parse SAN move ${i}: ${sanMoves[i]}` };
      const [, pieceChar, disFile, disRank, toStr, promChar] = m;
      const wantType = (pieceChar || 'P').toLowerCase();
      const toSq = (8 - Number(toStr[1])) * 8 + (toStr.charCodeAt(0) - 97);
      const wantProm = (promChar || '').toLowerCase();
      const cands = legal.filter((mv) => {
        if (mv.to !== toSq) return false;
        if (pos.diagram[mv.from].toLowerCase() !== wantType) return false;
        if (mv.prom !== wantProm) return false;
        if (disFile && mv.from % 8 !== disFile.charCodeAt(0) - 97) return false;
        if (disRank && 8 - Math.floor(mv.from / 8) !== Number(disRank)) return false;
        return true;
      });
      if (cands.length !== 1) {
        return { ok: false, error: `Ambiguous/illegal SAN move ${i} (${sanMoves[i]}): ${cands.length} matches` };
      }
      matched = cands[0];
    }
    if (!matched) return { ok: false, error: `Illegal move ${i}: ${sanMoves[i]}` };
    pos = applyMove(pos, matched);
  }
  const exactMatch = pos4Equal(pos, goalPos);
  return { ok: exactMatch, finalFen: writeFEN(pos), plies: sanMoves.length };
}

// Verify a UCI move list from START_FEN against a target 4-field FEN
export function verifyUCIProofGame(uciMoves, goalPos) {
  let pos = readFEN(START_FEN);
  for (let i = 0; i < uciMoves.length; i++) {
    const uci = uciMoves[i];
    const legal = generateLegalMoves(pos);
    const matched = legal.find((m) => moveToUCI(m) === uci);
    if (!matched) return { ok: false, error: `Illegal UCI move ${i}: ${uci}` };
    pos = applyMove(pos, matched);
  }
  return { ok: pos4Equal(pos, goalPos), finalFen: writeFEN(pos), plies: uciMoves.length };
}

// Lightweight bounded heuristic beam search for constructive proof games (for easy/short targets).
// Any found sequence is independently re-verified via verifyUCIProofGame before returning.
export function boundedBeamProofSearch(goalPos, { beamWidth = 32, maxPlies = 80, maxMs = 150 } = {}) {
  const start = readFEN(START_FEN);
  if (pos4Equal(start, goalPos)) return { found: true, moves: [] };

  const goalCnt = {};
  const goalDiag = goalPos.diagram;
  for (const ch of goalDiag) {
    if (ch !== EMPTY) goalCnt[ch] = (goalCnt[ch] || 0) + 1;
  }

  const scorePos = (pos) => {
    const d = pos.diagram;
    const cnt = {};
    let exactMatches = 0;
    let totalPieces = 0;
    for (let i = 0; i < 64; i++) {
      const ch = d[i];
      if (ch !== EMPTY) {
        totalPieces++;
        cnt[ch] = (cnt[ch] || 0) + 1;
        if (ch === goalDiag[i]) exactMatches++;
      }
    }
    // Never allow fewer total pieces than goal (captures are irreversible!)
    let goalTot = 0;
    let matDiff = 0;
    const types = 'PQRBNpqrbn';
    for (const t of types) {
      const g = goalCnt[t] || 0;
      const c = cnt[t] || 0;
      goalTot += g;
      matDiff += Math.abs(g - c);
    }
    goalTot += 2;
    if (totalPieces < goalTot) return -1e9;
    // Also can't have fewer pawns of a color than goal pawns (pawns can't be un-captured or un-promoted!)
    if ((cnt['P'] || 0) < (goalCnt['P'] || 0) || (cnt['p'] || 0) < (goalCnt['p'] || 0)) return -1e9;
    return exactMatches * 10 - matDiff * 12 + (pos.castlings === goalPos.castlings ? 3 : 0);
  };

  const deadline = performance.now() + maxMs;
  let beam = [{ pos: start, moves: [], score: scorePos(start) }];
  const seen = new Set([writeFEN(start).split(' ').slice(0, 4).join(' ')]);

  for (let ply = 1; ply <= maxPlies; ply++) {
    if (performance.now() > deadline || beam.length === 0) break;
    const next = [];
    for (const node of beam) {
      if (performance.now() > deadline) break;
      const moves = generateLegalMoves(node.pos);
      for (const mv of moves) {
        const np = applyMove(node.pos, mv);
        if (pos4Equal(np, goalPos)) {
          const seq = [...node.moves, moveToUCI(mv)];
          const check = verifyUCIProofGame(seq, goalPos);
          if (check.ok) return { found: true, moves: seq };
        }
        const sc = scorePos(np);
        if (sc <= -1e8) continue;
        const key = writeFEN(np).split(' ').slice(0, 4).join(' ');
        if (seen.has(key)) continue;
        seen.add(key);
        next.push({ pos: np, moves: [...node.moves, moveToUCI(mv)], score: sc });
      }
    }
    next.sort((a, b) => b.score - a.score);
    beam = next.slice(0, beamWidth);
  }
  return { found: false, moves: null };
}
