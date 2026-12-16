// Experiment 009: 10,000-position fixed-seed pilot, stage 0 (sample + sound static filter).
// Seed is the one pre-declared (but never run) in experiments/006-pilot-10k/sample_stage1_10k.mjs.
// Sampling and classification code are the session-1 modules (experiments/001, 002), unchanged.
// Usage (from repo root): node experiments/009-pilot-10k/stage0_sample.mjs <outdir>
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { getCPRTable, unrankFEN, readFEN } from '../../001-tromp-reproduction/tromp_cpr.mjs';
import { classifyStaticSound } from '../../002-pilot-pipeline/classifier.mjs';

const SEED = 'chess-positions-session2-pilot-10k-v1';
const SAMPLE_SIZE = 10000;
const outDir = process.argv[2];
if (!outDir) throw new Error('usage: stage0_sample.mjs <outdir>');
fs.mkdirSync(outDir, { recursive: true });

function sampleUniformBigInts(seed, count, limit) {   // same scheme as experiments/002 run_pilot.mjs
  const TWO_160 = 1n << 160n;
  const maxAccepted = (TWO_160 / limit) * limit;
  const results = [];
  let counter = 0n, rejected = 0;
  while (results.length < count) {
    const h = crypto.createHash('sha256').update(`${seed}:${counter.toString()}`).digest();
    counter++;
    let val = 0n;
    for (let i = 0; i < 20; i++) val = (val << 8n) | BigInt(h[i]);
    if (val >= maxAccepted) { rejected++; continue; }
    results.push(val % limit);
  }
  return { ranks: results, rejected };
}

const t0 = Date.now();
const N = getCPRTable().totalSize;
if (N !== 8726713169886222032347729969256422370854716254n) throw new Error('N mismatch ' + N);
const { ranks, rejected } = sampleUniformBigInts(SEED, SAMPLE_SIZE, N);
const rows = ['idx\trank\tfen\tmult\tstatus\treason'];
const surv = [];
const reasons = {};
for (let i = 0; i < ranks.length; i++) {
  const fen = unrankFEN(ranks[i]);
  const pos = readFEN(fen);
  const res = classifyStaticSound(pos);
  const fen4 = fen.split(' ').slice(0, 4).join(' ');
  rows.push([i, ranks[i].toString(), fen4, pos.num1, res.status, res.reason].join('\t'));
  reasons[`${res.status}: ${res.reason}`] = (reasons[`${res.status}: ${res.reason}`] || 0) + 1;
  if (res.status === 'unknown') surv.push(`${fen4} 0 1`);
  if (res.status === 'legal') throw new Error('static classifier never returns legal');
}
fs.writeFileSync(path.join(outDir, 'sample_10k_stage0.tsv'), rows.join('\n') + '\n');
fs.writeFileSync(path.join(outDir, 'survivors.fen'), surv.join('\n') + '\n');
console.log(`seed=${SEED} n=${SAMPLE_SIZE} sha_rejections=${rejected} survivors=${surv.length} time=${((Date.now()-t0)/1000).toFixed(1)}s`);
for (const [k, v] of Object.entries(reasons).sort((a, b) => b[1] - a[1])) console.log(String(v).padStart(6), k);
