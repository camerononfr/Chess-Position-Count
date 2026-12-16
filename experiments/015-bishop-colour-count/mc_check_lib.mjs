import { urChoices } from '../001-tromp-reproduction/tromp_cpr.mjs';
const isDark = (sq) => (((sq % 8) & 1) !== ((Math.floor(sq / 8)) & 1));
const pop2 = (x) => (x & 1) + ((x >> 1) & 1);
// copy of mults() from mc_check.mjs
function mults(pos, colour) {
  const diag = pos.diagram;
  const wtm = pos.sideToMove === 'w';
  const cM = pos.castlings;
  const wfr = pop2((cM >> 2) & 3), bfr = pop2(cM & 3);
  const fxp = pos.enPassant === 0 ? 0 : 1;
  const c = { P: -fxp, p: -fxp, Q: 0, R: -wfr, N: 0, q: 0, r: -bfr, n: 0, BL: 0, BD: 0, bL: 0, bD: 0 };
  for (let sq = 0; sq < 64; sq++) {
    const ch = diag[sq];
    if (ch === 'B') c[isDark(sq) ? 'BD' : 'BL']++;
    else if (ch === 'b') c[isDark(sq) ? 'bD' : 'bL']++;
    else if (ch in c) c[ch]++;
  }
  const wb = c.BL + c.BD, bb = c.bL + c.bD;
  const wbp = colour ? Math.max(0, c.BL - 1) + Math.max(0, c.BD - 1) : Math.max(0, wb - 2);
  const bbp = colour ? Math.max(0, c.bL - 1) + Math.max(0, c.bD - 1) : Math.max(0, bb - 2);
  const wproms = Math.max(0, c.Q - 1) + Math.max(0, c.R - (2 - wfr)) + wbp + Math.max(0, c.N - 2);
  const bproms = Math.max(0, c.q - 1) + Math.max(0, c.r - (2 - bfr)) + bbp + Math.max(0, c.n - 2);
  const wp = c.P, bp = c.p;
  const np = 8 - fxp;
  if (wp + wproms > np || bp + bproms > np) return 0;
  const wtot = fxp + wfr + wp + 1 + c.Q + c.R + wb + c.N;
  const btot = fxp + bfr + bp + 1 + c.q + c.r + bb + c.n;
  const caps = 32 - wtot - btot;
  const maxuwp = np - bp - bproms + caps - wproms;
  const maxubp = np - wp - wproms + caps - bproms;
  if (maxuwp < 0 || maxubp < 0) return 0;
  const minOpp = fxp + wp - maxuwp;
  const pep = pos.enPassant === 0 ? 0 : wtm ? pos.enPassant + 8 : pos.enPassant - 8;
  return urChoices(wtm, pep, minOpp, diag).length;
}
export const multsExport = mults;
