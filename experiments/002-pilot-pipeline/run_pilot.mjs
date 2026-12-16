// Experiment 002: 1,000-Position Fixed-Seed Pilot Pipeline
// 1. Unrank 1,000 i.i.d. uniform ranks in [0, N-1] via SHA-256 rejection sampling (zero modulo bias).
// 2. Classify each position via sound static + 1-ply retrograde checks (validated 0/112,754 FN on Texel legal sets).
// 3. Attempt automated constructive proof-game search (if enabled) with strict FIDE move-replay verification.
// 4. Compute honest partial-identification Horvitz-Thompson bounds & 95% confidence interval.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { getCPRTable, unrankFEN, readFEN } from '../001-tromp-reproduction/tromp_cpr.mjs';
import { classifyStaticSound } from './classifier.mjs';
import { START_FEN, perft, verifySANProofGame, boundedBeamProofSearch } from './chess_rules.mjs';

const SEED = 'chess-positions-session1-pilot-1000-v1';
const SAMPLE_SIZE = 1000;
const OUT_DIR = path.resolve('experiments/002-pilot-pipeline');

// Unbiased uniform BigInt in [0, limit-1] using SHA-256 counter + rejection sampling
function sampleUniformBigInts(seed, count, limit) {
  // limit < 2^153; use 160-bit (20-byte) slices from SHA-256 digests with rejection >= floor(2^160 / limit) * limit
  const TWO_160 = 1n << 160n;
  const maxAccepted = (TWO_160 / limit) * limit;
  const results = [];
  let counter = 0n;
  let rejected = 0;
  while (results.length < count) {
    const h = crypto.createHash('sha256').update(`${seed}:${counter.toString()}`).digest();
    counter++;
    // Take first 20 bytes as big-endian unsigned 160-bit integer
    let val = 0n;
    for (let i = 0; i < 20; i++) {
      val = (val << 8n) | BigInt(h[i]);
    }
    if (val >= maxAccepted) {
      rejected++;
      continue;
    }
    results.push(val % limit);
  }
  return { ranks: results, shaCalls: Number(counter), rejected };
}

function computeHTStats(weights, n, N_num) {
  // weights: array of 1/m for included positions (zeros for excluded)
  let sum = 0;
  for (const w of weights) sum += w;
  const mu = sum / n;
  let sq = (n - weights.length) * (0 - mu) ** 2;
  for (const w of weights) sq += (w - mu) ** 2;
  const variance = sq / (n - 1);
  const se = Math.sqrt(variance / n);
  const z95 = 1.959963984540054;
  return {
    count: weights.length,
    sumInvMult: sum,
    mu,
    est: mu * N_num,
    se: se * N_num,
    ciLo: Math.max(0, (mu - z95 * se) * N_num),
    ciHi: (mu + z95 * se) * N_num,
  };
}

const t0 = performance.now();

// Pipeline self-checks: perft(1..3) + Texel.out.5 SAN proof replay + beam prover smoke test
const startPos = readFEN(START_FEN);
const perftOk = perft(startPos, 1) === 20 && perft(startPos, 2) === 400 && perft(startPos, 3) === 8902;
const texel5Lines = fs
  .readFileSync(path.resolve('external/ChessPositionRanking/Texel.out.5'), 'utf8')
  .split(/\r?\n/)
  .filter((l) => l.includes(' legal: proof: '));
let texel5Ok = 0;
for (const l of texel5Lines) {
  const idx = l.indexOf(' legal: proof: ');
  const res = verifySANProofGame(l.slice(idx + 15).trim().split(/\s+/), readFEN(l.slice(0, idx)));
  if (res.ok) texel5Ok++;
}
const smokeTarget = readFEN('r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 0 1');
const smokeRes = boundedBeamProofSearch(smokeTarget, { beamWidth: 40, maxPlies: 8, maxMs: 500 });
console.log(`Self-checks: perft(1..3)=${perftOk} | Texel.out.5 replay=${texel5Ok}/${texel5Lines.length} | beam_smoke=${smokeRes.found} (${smokeRes.moves?.join(' ')})`);
if (!perftOk || texel5Ok !== texel5Lines.length || !smokeRes.found) {
  throw new Error('Pipeline self-check failed');
}

const tbl = getCPRTable();
const N = tbl.totalSize;
const N_num = Number(N);

console.log(`Seed: ${SEED}`);
console.log(`N (cpr): ${N}`);
console.log(`Sampling ${SAMPLE_SIZE} uniform ranks in [0, N-1]...`);

const { ranks, shaCalls, rejected } = sampleUniformBigInts(SEED, SAMPLE_SIZE, N);
console.log(`Generated ${ranks.length} ranks (${shaCalls} SHA-256 calls, ${rejected} rejection draws).`);

const rows = [];
const reasonCounts = {};
const legalWeights = [];
const unknownWeights = [];
const survivorDetails = [];

for (let i = 0; i < ranks.length; i++) {
  const r = ranks[i];
  const fen = unrankFEN(r);
  const pos = readFEN(fen);
  const mult = pos.num1;
  let res = classifyStaticSound(pos);
  if (res.status === 'unknown') {
    const beam = boundedBeamProofSearch(pos, { beamWidth: 32, maxPlies: 60, maxMs: 100 });
    if (beam.found) {
      res = { status: 'legal', reason: `Verified proof game (${beam.moves.length} plies): ${beam.moves.join(' ')}` };
    }
  }
  rows.push({ idx: i, rank: r.toString(), fen, mult, status: res.status, reason: res.reason });
  const key = `${res.status}: ${res.reason}`;
  reasonCounts[key] = (reasonCounts[key] || 0) + 1;

  if (res.status === 'legal') {
    legalWeights.push(1 / mult);
  } else if (res.status === 'unknown') {
    unknownWeights.push(1 / mult);
    // Count pieces/pawns/caps for inspection
    const diag = pos.diagram;
    let wp = 0, bp = 0, tot = 0;
    for (const ch of diag) {
      if (ch !== '.') {
        tot++;
        if (ch === 'P') wp++;
        if (ch === 'p') bp++;
      }
    }
    survivorDetails.push({ idx: i, fen, mult, tot, caps: 32 - tot, wp, bp, ep: pos.enPassant !== 0, castles: pos.castlings });
  }
}

const t1 = performance.now();

// Write raw sample & classifications
const tsvLines = ['idx\trank\tfen\tmult\tstatus\treason'];
for (const row of rows) {
  tsvLines.push(`${row.idx}\t${row.rank}\t${row.fen}\t${row.mult}\t${row.status}\t${row.reason}`);
}
fs.writeFileSync(path.join(OUT_DIR, 'sample_1000.tsv'), tsvLines.join('\n') + '\n', 'utf8');

const nLegal = legalWeights.length;
const nUnknown = unknownWeights.length;
const nIllegal = SAMPLE_SIZE - nLegal - nUnknown;

// Partial identification Horvitz-Thompson bounds:
// Lower scenario: all unknown are illegal -> only proven legal contribute
// Upper scenario: all unknown are legal -> proven legal + unknown contribute
const lowerStats = computeHTStats(legalWeights, SAMPLE_SIZE, N_num);
const upperStats = computeHTStats([...legalWeights, ...unknownWeights], SAMPLE_SIZE, N_num);

console.log('\n=== Classification Summary ===');
console.log(`Total sampled: ${SAMPLE_SIZE}`);
console.log(`  legal:   ${nLegal}`);
console.log(`  illegal: ${nIllegal} (${((nIllegal / SAMPLE_SIZE) * 100).toFixed(1)}%)`);
console.log(`  unknown: ${nUnknown} (${((nUnknown / SAMPLE_SIZE) * 100).toFixed(1)}%)`);
console.log('\nBreakdown by reason:');
for (const [k, v] of Object.entries(reasonCounts).sort((a, b) => b[1] - a[1])) {
  console.log(`  ${String(v).padStart(4)}  ${k}`);
}

console.log('\n=== Honest Partial-Identification Estimate & 95% CI ===');
console.log(`Lower bound point est (legal only):          ${lowerStats.est.toExponential(4)} (SE ${lowerStats.se.toExponential(4)})`);
console.log(`Upper bound point est (legal + unknown):     ${upperStats.est.toExponential(4)} (SE ${upperStats.se.toExponential(4)})`);
console.log(`Honest 95% partial-identification interval:  [${lowerStats.ciLo.toExponential(4)}, ${upperStats.ciHi.toExponential(4)}]`);

// Also show easiest survivors (fewest captures / most pawns)
survivorDetails.sort((a, b) => (b.wp + b.bp) - (a.wp + a.bp) || a.caps - b.caps);
console.log('\nTop 10 survivors with most pawns remaining:');
for (const s of survivorDetails.slice(0, 10)) {
  console.log(`  idx=${s.idx} tot=${s.tot} caps=${s.caps} wp=${s.wp} bp=${s.bp} mult=${s.mult} fen=${s.fen}`);
}
console.log(`\nRuntime: ${((t1 - t0) / 1000).toFixed(2)} s`);
