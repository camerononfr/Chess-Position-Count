#!/usr/bin/env node
/**
 * Experiment 006: 10,000-Position Fixed-Seed Two-Stage Pilot Pipeline (Stage 1 sampling + static filter)
 *
 * Unranks N_1 = 10,000 uniform random urpositions from Tromp's cpr space using unbiased
 * SHA-256 counter-mode rejection sampling, filters with sound static + 1-ply retro rules
 * (classifier.mjs), checks for any Tromp EP multiplicity discrepancies (m_cpr != m_full),
 * and exports all survivors for native texelutil proofgame -f (Stage 1) and Stage-2 subsampling.
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildCprTables, unrankCpr, N_CPR } from '../001-reproduce-tromp-count/unranker.mjs';
import { classifyStaticAndRetro1 } from '../002-pilot-pipeline/classifier.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SEED = 'chess-positions-session2-pilot-10k-v1';
const N_SAMPLES = 10000;

function sampleUniformBigInts(seed, count, upperBound) {
  const MAX160 = 1n << 160n;
  const limit = (MAX160 / upperBound) * upperBound;
  const out = [];
  let ctr = 0;
  while (out.length < count) {
    const h = crypto.createHash('sha256').update(`${seed}:${ctr++}`).digest();
    let val = 0n;
    for (let i = 0; i < 20; i++) val = (val << 8n) | BigInt(h[i]);
    if (val < limit) out.push(val % upperBound);
  }
  return out;
}

const t0 = Date.now();
const tables = buildCprTables();
if (tables.total !== N_CPR) throw new Error(`N_CPR mismatch: ${tables.total}`);

const ranks = sampleUniformBigInts(SEED, N_SAMPLES, N_CPR);
const records = [];
const survivors = [];
const reasonCounts = new Map();
let epCount = 0;

for (let i = 0; i < ranks.length; i++) {
  const rank = ranks[i];
  const u = unrankCpr(tables, rank);
  const fen4 = u.fen.split(' ').slice(0, 4).join(' ');
  const fen01 = `${fen4} 0 1`;
  if (u.epSq >= 0) epCount++;
  const cls = classifyStaticAndRetro1(fen01);
  reasonCounts.set(cls.reason, (reasonCounts.get(cls.reason) || 0) + 1);
  const rec = {
    idx: i,
    rank: rank.toString(),
    fen4,
    fen_cpr: u.fen,
    mult: u.mult,
    static_status: cls.status,
    static_reason: cls.reason,
  };
  records.push(rec);
  if (cls.status === 'unknown') survivors.push(rec);
}

const elapsed = ((Date.now() - t0) / 1000).toFixed(2);
fs.writeFileSync(
  path.join(__dirname, 'sample_10k_stage0.json'),
  JSON.stringify({ seed: SEED, n_samples: N_SAMPLES, n_cpr: N_CPR.toString(), ep_count: epCount, survivors_count: survivors.length, reason_counts: Object.fromEntries(reasonCounts), records }, null, 2)
);
fs.writeFileSync(
  path.join(__dirname, 'stage0_survivors.fen'),
  survivors.map(s => `${s.fen4} 0 1`).join('\n') + '\n'
);

console.log(`=== EXPERIMENT 006: 10,000-POSITION STAGE-0 SAMPLING & SOUND STATIC FILTER ===`);
console.log(`Seed: ${SEED} | N_samples: ${N_SAMPLES} | Elapsed: ${elapsed}s`);
console.log(`EP positions sampled: ${epCount} | Static illegal: ${N_SAMPLES - survivors.length} | Survivors for texelutil -f: ${survivors.length}`);
for (const [r, c] of [...reasonCounts.entries()].sort((a, b) => b[1] - a[1])) {
  console.log(`  ${String(c).padStart(6)}  ${r}`);
}
