import fs from 'node:fs';
import path from 'node:path';
import {
  countAllChess,
  countNoProms,
  getCPRTable,
  unrankFEN,
  rankFEN,
  readFEN,
  fromPosition,
  rankUR,
  trompResearch,
} from './tromp_cpr.mjs';

const REPO = path.resolve('external/ChessPositionRanking');
const EXPECTED_TOTAL = 8726713169886222032347729969256422370854716254n;
const EXPECTED_NOPROMS = 2891398339895958031893456691621753206624n;

const EXPECTED_BREAKDOWN = [
  '4317116501858047620299900728599356147494556640',
  '31999595200733582973106880061728861929069928',
  '6922142764395483618137561107749568789790148',
  '54444384271688044810990508417111948991768',
  '136530769984693307040227830128737122354029',
  '1035365889143551932685537903363800096422',
  '6922142764395483618137561107749568789790148',
  '54308353407259673025385006313129004055128',
  '11745419798256512510493235052589222172668',
  '98172517157950055940864091510815802248',
  '235958281122206691085936171885340863152',
  '1903336650826558863672909067902430108',
  '136530769984693307040227830128737122354029',
  '1028637537652354045548219736317757984742',
  '235958281122206691085936171885340863152',
  '1895642836539897140574420164647093916',
  '4729971278292293446735355275667009679',
  '36635290891989131864827262732080222',
];

function readLines(relPath) {
  return fs
    .readFileSync(path.join(REPO, relPath), 'utf8')
    .split(/\r?\n/)
    .filter((l) => l.length > 0);
}

const t0 = performance.now();
console.log('=== 1. CountChess Reproduction (cpr / Ranking.hs formula) ===');
const cprCount = countAllChess(false);
let subMatches = 0;
cprCount.breakdown.forEach((b, i) => {
  const ok = b.count.toString() === EXPECTED_BREAKDOWN[i];
  if (ok) subMatches++;
  console.log(
    `fixwr=${b.fixwr} fixbr=${b.fixbr} ep=${b.ep} ${b.count.toString()} ${ok ? '[MATCH]' : '[DIFF: ' + EXPECTED_BREAKDOWN[i] + ']'}`
  );
});
console.log(`whiteToMove (cpr): ${cprCount.whiteToMove}`);
console.log(`total (cpr):       ${cprCount.total}`);
console.log(`expected:          ${EXPECTED_TOTAL}`);
console.log(`18/18 sub-counts match: ${subMatches}/18 | total match: ${cprCount.total === EXPECTED_TOTAL}`);

console.log('\n=== 2. CountChess HEAD e7882b7 Formula (with epWxBw / epWxBb non-EP pairs) ===');
const headCount = countAllChess(true);
headCount.breakdown.forEach((b, i) => {
  const diff = b.count - cprCount.breakdown[i].count;
  if (diff !== 0n) {
    console.log(`fixwr=${b.fixwr} fixbr=${b.fixbr} ep=${b.ep} ${b.count} (+${diff})`);
  }
});
const deltaTotal = headCount.total - cprCount.total;
const relDelta = Number(deltaTotal) / Number(cprCount.total);
console.log(`total (HEAD e7882b7): ${headCount.total}`);
console.log(`delta (HEAD - cpr):   +${deltaTotal} (${(relDelta * 100).toFixed(6)}%)`);

console.log('\n=== 3. CountNoProms Reproduction ===');
const noProms = countNoProms();
console.log(`noproms:  ${noProms}`);
console.log(`expected: ${EXPECTED_NOPROMS} | match: ${noProms === EXPECTED_NOPROMS}`);

console.log('\n=== 4. CPR Bijection Table Build ===');
const tTbl0 = performance.now();
const tbl = getCPRTable();
const tTbl1 = performance.now();
console.log(`CPRTable totalSize: ${tbl.totalSize} | match: ${tbl.totalSize === EXPECTED_TOTAL} (${(tTbl1 - tTbl0).toFixed(1)} ms)`);

function testRankFile(label, ranksFile, fensFile) {
  const ranks = readLines(ranksFile);
  const fens = readLines(fensFile);
  if (ranks.length !== fens.length) throw new Error(`Length mismatch in ${label}`);
  const ts = performance.now();
  let unrankOk = 0;
  let rankOk = 0;
  let firstErr = null;
  for (let i = 0; i < ranks.length; i++) {
    const r = BigInt(ranks[i]);
    const gotFen = unrankFEN(r);
    if (gotFen === fens[i]) {
      unrankOk++;
    } else if (!firstErr) {
      firstErr = { type: 'unrank', i, r: ranks[i], expected: fens[i], got: gotFen };
    }
    const gotRank = rankFEN(fens[i]);
    if (gotRank === r) {
      rankOk++;
    } else if (!firstErr) {
      firstErr = { type: 'rank', i, fen: fens[i], expected: ranks[i], got: gotRank.toString() };
    }
  }
  const te = performance.now();
  console.log(
    `${label}: n=${ranks.length} | unrank=${unrankOk}/${ranks.length} | rank=${rankOk}/${ranks.length} (${(te - ts).toFixed(1)} ms)`
  );
  if (firstErr) console.log('  FIRST ERROR:', firstErr);
  return { ok: unrankOk === ranks.length && rankOk === ranks.length };
}

console.log('\n=== 5. Golden Unrank & Rank Round-Trip Tests ===');
const r100 = testRankFile('sortedRnd100', 'sortedRnd100Ranks', 'sortedRnd100FENs');
const r1k = testRankFile('sortedRnd1k', 'sortedRnd1kRanks', 'sortedRnd1kFENs');
const r10k = testRankFile('sortedRnd10k', 'sortedRnd10kRanks', 'sortedRnd10kFENs');

console.log('\n=== 6. Legal FENs Round-Trip Test (first 5,000 of sortedRnd100kLegalFENs) ===');
const legalFens = readLines('sortedRnd100kLegalFENs').slice(0, 5000);
const tl0 = performance.now();
let legalOk = 0;
let firstLegalErr = null;
for (let i = 0; i < legalFens.length; i++) {
  const fen = legalFens[i];
  const r = rankFEN(fen);
  const back = unrankFEN(r);
  if (back === fen) legalOk++;
  else if (!firstLegalErr) firstLegalErr = { i, fen, r: r.toString(), back };
}
const tl1 = performance.now();
console.log(`sortedRnd100kLegalFENs[0..4999]: round-trip=${legalOk}/${legalFens.length} (${(tl1 - tl0).toFixed(1)} ms)`);
if (firstLegalErr) console.log('  FIRST ERROR:', firstLegalErr);

console.log('\n=== 7. Golden Legality.hs Tests ===');
function testResearch(label, fensFile, researchFile) {
  const fens = readLines(fensFile);
  const expected = readLines(researchFile);
  let ok = 0;
  let firstErr = null;
  for (let i = 0; i < fens.length; i++) {
    const got = `${fens[i]}\t ${trompResearch(readFEN(fens[i]))}`;
    if (got === expected[i]) ok++;
    else if (!firstErr) firstErr = { i, expected: expected[i], got };
  }
  console.log(`${label}: ${ok}/${fens.length} exact string match`);
  if (firstErr) console.log('  FIRST ERROR:', firstErr);
  return ok === fens.length;
}
const leg100 = testResearch('sortedRnd100Research', 'sortedRnd100FENs', 'sortedRnd100Research');
const leg1k = testResearch('sortedRnd1kResearch', 'sortedRnd1kFENs', 'sortedRnd1kResearch');

console.log('\n=== 8. Verification of Ranking.hs EP Multiplicity Bug Witness ===');
const witnessBase = '2N1B1r1/p3Np2/1Nq1pQQK/p2pP1p1/2brpb2/3P4/2knPP2/b2n4 w - d6';
for (let n0 = 0; n0 < 4; n0++) {
  const fen = `${witnessBase} ${n0} 4`;
  try {
    const ur = fromPosition(readFEN(fen));
    const r = rankUR(ur);
    const back = unrankFEN(r);
    console.log(`  n0=${n0}: oppList=${JSON.stringify(ur.oppList)} rank=${r} roundtripMatch=${back === fen}`);
  } catch (err) {
    console.log(`  n0=${n0}: CRASH as predicted -> ${err.message}`);
  }
}

console.log(`\nTotal runtime: ${((performance.now() - t0) / 1000).toFixed(2)} s`);
if (!r100.ok || !r1k.ok || !r10k.ok || legalOk !== legalFens.length || !leg100 || !leg1k) {
  process.exit(1);
}
