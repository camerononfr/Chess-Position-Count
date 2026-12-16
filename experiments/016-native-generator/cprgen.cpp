// cprgen.cpp -- session 4, experiment 016: fast native candidate generator for Tromp's cpr space.
//
// Exact port of
//   * experiments/001-tromp-reproduction/tromp_cpr.mjs  (unrank of Tromp's Ranking.hs space = the space `cpr`
//     ranks, size N = 8726713169886222032347729969256422370854716254; toPosition with num0/num1; FEN writer)
//   * experiments/013-illegality-causes/features.mjs + experiments/002-pilot-pipeline/classifier.mjs
//     (the sound cheap rules: adjK, ntmChk, tm3, trompDbl, epBad, cornerB, budColour, budTrapped, pawnCap, retro1)
// plus a seeded uniform rank sampler (xoshiro256** with jump-separated chunk streams).
//
// Integers: fixed 3x64-bit limbs (all ranks and sizes are < 2^160); every add/sub/mul is overflow-checked.
//
// Modes (see README.md):
//   cprgen size                                  print N, N/2 and the 36 per-(stm,case) sizes
//   cprgen unrank  <ranksFile>                   one decimal rank per line -> Tromp-format FEN (6 fields, num0 num1)
//   cprgen features <fenFile>                    6-field FENs -> TSV identical to features.mjs output
//   cprgen mults   <fenFile>                     6-field FENs -> "m_full m_cpr" per line
//   cprgen classify <fenFile>                    6-field FENs -> first rule that fires (generator order) or "survivor"
//   cprgen ranks   <seed> <chunk> <draws>        the ranks the sampler draws (for independent re-implementation)
//   cprgen gen     <seed> <chunk0> <nchunks> <drawsPerChunk> <threads> <outdir> [--all]
//                                                sample, unrank, apply the rules; write survivors per chunk
//   cprgen bench   <seed> <draws>                single-thread timing of sample+unrank+rules
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
#include <map>
#include <array>
#include <tuple>
#include <algorithm>
#include <thread>
#include <atomic>
#include <mutex>
#include <chrono>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

typedef unsigned __int128 u128;
static void die(const char* msg) { fprintf(stderr, "FATAL: %s\n", msg); fflush(stderr); exit(2); }

// ------------------------------------------------------------------------------------------------
// 192-bit unsigned integers
// ------------------------------------------------------------------------------------------------
struct U { uint64_t w[3]; };
static inline U uz() { U r; r.w[0] = r.w[1] = r.w[2] = 0; return r; }
static inline U uv(uint64_t x) { U r; r.w[0] = x; r.w[1] = r.w[2] = 0; return r; }
static inline bool isZ(const U& a) { return (a.w[0] | a.w[1] | a.w[2]) == 0; }
static inline int cmpU(const U& a, const U& b) {
  for (int i = 2; i >= 0; i--) if (a.w[i] != b.w[i]) return a.w[i] < b.w[i] ? -1 : 1;
  return 0;
}
static inline bool ltU(const U& a, const U& b) { return cmpU(a, b) < 0; }
static inline U addU(const U& a, const U& b) {
  U r; u128 c = 0;
  for (int i = 0; i < 3; i++) { c += (u128)a.w[i] + b.w[i]; r.w[i] = (uint64_t)c; c >>= 64; }
  if (c) die("add overflow");
  return r;
}
static inline U subU(const U& a, const U& b) {
  U r; uint64_t br = 0;
  for (int i = 0; i < 3; i++) {
    uint64_t ai = a.w[i], bi = b.w[i];
    uint64_t t = ai - bi - br;
    br = (ai < bi || (ai == bi && br)) ? 1 : 0;
    r.w[i] = t;
  }
  if (br) die("sub underflow");
  return r;
}
static inline U mulS(const U& a, uint64_t m) {
  U r; u128 c = 0;
  for (int i = 0; i < 3; i++) { c += (u128)a.w[i] * m; r.w[i] = (uint64_t)c; c >>= 64; }
  if (c) die("mul overflow");
  return r;
}
static U mulU(const U& a, const U& b) {
  uint64_t t[6] = {0, 0, 0, 0, 0, 0};
  for (int i = 0; i < 3; i++) {
    u128 c = 0;
    for (int j = 0; j < 3; j++) {
      c += (u128)a.w[i] * b.w[j] + t[i + j];
      t[i + j] = (uint64_t)c; c >>= 64;
    }
    t[i + 3] += (uint64_t)c;
  }
  if (t[3] | t[4] | t[5]) die("mulU overflow");
  U r; r.w[0] = t[0]; r.w[1] = t[1]; r.w[2] = t[2];
  return r;
}
// quotient of a / d (d > 0, 64-bit), remainder in *rem
static inline U divS(const U& a, uint64_t d, uint64_t* rem) {
  if (d == 0) die("division by zero");
  U q; u128 r = 0;
  for (int i = 2; i >= 0; i--) {
    u128 cur = (r << 64) | a.w[i];
    q.w[i] = (uint64_t)(cur / d);
    r = cur % d;
  }
  if (rem) *rem = (uint64_t)r;
  return q;
}
static inline int bitlen(const U& a) {
  for (int i = 2; i >= 0; i--) if (a.w[i]) return 64 * i + 64 - __builtin_clzll(a.w[i]);
  return 0;
}
static inline U shl1(const U& a, uint64_t inbit) {
  U r;
  r.w[2] = (a.w[2] << 1) | (a.w[1] >> 63);
  r.w[1] = (a.w[1] << 1) | (a.w[0] >> 63);
  r.w[0] = (a.w[0] << 1) | inbit;
  return r;
}
static void divU(const U& a, const U& b, U& q, U& r) {
  if (isZ(b)) die("division by zero (big)");
  if (b.w[1] == 0 && b.w[2] == 0) { uint64_t rr; q = divS(a, b.w[0], &rr); r = uv(rr); return; }
  q = uz(); r = uz();
  if (ltU(a, b)) { r = a; return; }
  int n = bitlen(a);
  for (int i = n - 1; i >= 0; i--) {
    uint64_t bit = (a.w[i >> 6] >> (i & 63)) & 1;
    if (r.w[2] >> 63) die("divU shift overflow");
    r = shl1(r, bit);
    if (!ltU(r, b)) { r = subU(r, b); q.w[i >> 6] |= (uint64_t)1 << (i & 63); }
  }
}
static inline uint64_t toSmall(const U& a) { if (a.w[1] | a.w[2]) die("toSmall: value too large"); return a.w[0]; }
static std::string toDec(U a) {
  if (isZ(a)) return "0";
  std::vector<uint64_t> parts;
  const uint64_t B = 1000000000000000000ULL;
  while (!isZ(a)) { uint64_t r; a = divS(a, B, &r); parts.push_back(r); }
  std::string s = std::to_string(parts.back());
  char buf[32];
  for (int i = (int)parts.size() - 2; i >= 0; i--) { snprintf(buf, sizeof buf, "%018llu", (unsigned long long)parts[i]); s += buf; }
  return s;
}
static bool fromDec(const char* s, U& out) {
  U a = uz(); bool any = false;
  for (; *s; s++) {
    if (*s == '\r' || *s == '\n' || *s == ' ' || *s == '\t') break;
    if (*s < '0' || *s > '9') return false;
    a = addU(mulS(a, 10), uv((uint64_t)(*s - '0'))); any = true;
  }
  out = a; return any;
}

// ------------------------------------------------------------------------------------------------
// Tables (tromp_cpr.mjs lines 7-143)
// ------------------------------------------------------------------------------------------------
static uint64_t FAC[21];
static U FPT[65][33];
static int64_t MOPPS[9][33][9];
static int FAKE_FAC[11];

static inline U fallingPower(int n, int k) {
  if (n < 0 || k < 0) return uz();
  if (k > 32) die("fallingPower k too large");
  return FPT[n][k];
}
static inline int64_t mopps(int p, int s, int n) {
  if (p < 0 || s < 0 || n < 0 || p > 8 || s > 32 || n > 8) return 0;
  return MOPPS[p][s][n];
}

struct ArmyStat {
  int tot, wpcs, p, proms, fp; uint64_t realFac;
  std::vector<std::array<int, 5>> armies;  // [k, q, r, b, n], in Haskell's (prepend) order
};
static std::vector<ArmyStat> ARMY[3][2];

static void initTables() {
  FAC[0] = 1;
  for (int i = 1; i <= 20; i++) FAC[i] = FAC[i - 1] * (uint64_t)i;
  for (int n = 0; n <= 64; n++) {
    FPT[n][0] = uv(1);
    for (int k = 0; k < 32; k++) FPT[n][k + 1] = (n - k > 0) ? mulS(FPT[n][k], (uint64_t)(n - k)) : uz();
  }
  memset(MOPPS, 0, sizeof MOPPS);
  for (int n = 0; n <= 8; n++) MOPPS[0][0][n] = 1;
  for (int p = 1; p <= 8; p++)
    for (int s = 0; s <= 32; s++)
      for (int n = 1; n <= 8; n++) {
        int64_t v = MOPPS[p][s][n - 1];
        int lim = std::min(s, 4);
        for (int i = 0; i <= lim; i++) v += (5 - i) * MOPPS[p - 1][s - i][n - 1];
        MOPPS[p][s][n] = v;
      }
  const int steps[10] = {0, 0100, 0010, 0200, 0002, 0110, 0001, 0300, 0020, 0102};
  FAKE_FAC[0] = 0;
  for (int i = 0; i < 10; i++) FAKE_FAC[i + 1] = FAKE_FAC[i] + steps[i];
  for (int fixr = 0; fixr <= 2; fixr++)
    for (int fixp = 0; fixp <= 1; fixp++) {
      int ur = 2 - fixr, k = ur / 2, np0 = 8 - fixp;
      std::map<std::tuple<int, int, int, int>, int> idx;
      std::vector<ArmyStat> list;
      for (int q = 0; q <= 1 + np0; q++) {
        int np1 = np0 - std::max(q - 1, 0);
        for (int r = 0; r <= ur + np1; r++) {
          int np2 = np1 - std::max(r - ur, 0);
          for (int b = 0; b <= 2 + np2; b++) {
            int np3 = np2 - std::max(b - 2, 0);
            for (int n = 0; n <= 2 + np3; n++) {
              int np4 = np3 - std::max(n - 2, 0);
              int proms = np0 - np4;
              for (int p = 0; p <= np4; p++) {
                int tot = fixr + fixp + p + 1 + q + r + b + n;
                int fp = FAKE_FAC[k] + FAKE_FAC[q] + FAKE_FAC[r] + FAKE_FAC[b] + FAKE_FAC[n];
                if (q > 20 || r > 20 || b > 20 || n > 20) die("army count");
                uint64_t rf = FAC[k] * FAC[q] * FAC[r] * FAC[b] * FAC[n];
                auto key = std::make_tuple(tot, p, proms, fp);
                auto it = idx.find(key);
                std::array<int, 5> pcs = {k, q, r, b, n};
                if (it == idx.end()) {
                  ArmyStat a; a.tot = tot; a.wpcs = k + q + r + b + n; a.p = p; a.proms = proms; a.fp = fp; a.realFac = rf;
                  a.armies.push_back(pcs);
                  idx[key] = (int)list.size(); list.push_back(a);
                } else {
                  list[it->second].armies.push_back(pcs);  // reversed below = Haskell's prepend order
                }
              }
            }
          }
        }
      }
      for (auto& a : list) std::reverse(a.armies.begin(), a.armies.end());
      std::sort(list.begin(), list.end(), [](const ArmyStat& x, const ArmyStat& y) {
        if (x.tot != y.tot) return x.tot < y.tot;
        if (x.p != y.p) return x.p < y.p;
        if (x.proms != y.proms) return x.proms < y.proms;
        return x.fp < y.fp;
      });
      ARMY[fixr][fixp] = list;
    }
}

static inline uint64_t multFR(int fr) { return fr == 1 ? 2 : 1; }
static inline uint64_t multEP(int ep) { return ep == 1 ? 14 : 1; }

// ------------------------------------------------------------------------------------------------
// Opposition helpers (tromp_cpr.mjs 334-406, 579-660)
// ------------------------------------------------------------------------------------------------
struct Pair { int b, w; };  // black pawn square, white pawn square (b < w numerically; row 0 = rank 8)
struct EPItem { Pair pr[2]; int np; int64_t sz; };

static void epOpptions(int fixp, int wp, int bp, int mo, int out[4][2], int& cnt) {
  cnt = 0;
  if (fixp == 0) { out[0][0] = 0; out[0][1] = 0; cnt = 1; return; }
  int maxMo = std::max(0, mo);
  for (int wopp = std::max(0, mo - wp); wopp <= 1; wopp++)
    for (int bopp = std::max(0, mo - bp); bopp <= 1; bopp++)
      if (wopp + bopp <= maxMo) { out[cnt][0] = wopp; out[cnt][1] = bopp; cnt++; }
}
static int epRCase(int wep, int bep, int wopp, int bopp, int p, int s, EPItem* out) {
  int brow = bep / 8, wrow = wep / 8, n = 0;
  auto epopp = [&](int dp, int ds) -> int64_t { return ds > s ? 0 : mopps(p - dp, s - ds, 6); };
  if (wopp == 0 && bopp == 0) { out[0].np = 0; out[0].sz = epopp(0, 0); return 1; }
  if (wopp == 0 && bopp == 1) {
    for (int ds = 0; ds <= 5 - brow; ds++) { out[n].np = 1; out[n].pr[0] = {bep, bep + 8 + ds * 8}; out[n].sz = epopp(1, ds); n++; }
    return n;
  }
  if (wopp == 1 && bopp == 0) {
    for (int ds = 0; ds <= wrow - 2; ds++) { out[n].np = 1; out[n].pr[0] = {wep - 8 - 8 * ds, wep}; out[n].sz = epopp(1, ds); n++; }
    return n;
  }
  for (int dr1 = 1; dr1 <= 6 - brow; dr1++)
    for (int dr2 = 1; dr2 <= wrow - 1; dr2++) {
      Pair p1 = {bep, bep + dr1 * 8}, p2 = {wep - 8 * dr2, wep};
      out[n].np = 2;
      if ((p1.b % 8) < (p2.b % 8)) { out[n].pr[0] = p1; out[n].pr[1] = p2; } else { out[n].pr[0] = p2; out[n].pr[1] = p1; }
      out[n].sz = epopp(2, dr1 + dr2 - 2); n++;
    }
  return n;
}
static int64_t opposeSize(int ep, int wep, int bep, int wopp, int bopp, int mo, int s) {
  int p = std::max(0, mo);
  if (ep == 0) return mopps(p, s, 8);
  EPItem items[64]; int n = epRCase(wep, bep, wopp, bopp, p, s, items);
  int64_t t = 0; for (int i = 0; i < n; i++) t += items[i].sz;
  return t;
}
static U pawnSize(int ep, int mo, int wopp, int bopp, int s, int wp, int bp) {
  int p = std::max(0, mo);
  int wpOpp = p - wopp, bpOpp = p - bopp, wp2 = wp - wpOpp, bp2 = bp - bpOpp;
  int pspace = 48 - 4 * ep - wpOpp - bpOpp - s;
  if (wp2 < 0 || bp2 < 0 || pspace < wp2 + bp2) return uz();
  uint64_t rem;
  U q = divS(fallingPower(pspace, wp2 + bp2), FAC[wp2] * FAC[bp2], &rem);
  if (rem) die("pawnSize not exact");
  return q;
}
static U pieceSize(int ep, const ArmyStat& ws, const ArmyStat& bs) {
  int sumPcs = ws.wpcs + bs.wpcs;
  int emptySpace = 64 - 2 * ep - ws.tot - bs.tot;
  int pcspace = emptySpace + sumPcs;
  if (pcspace < 0) return uz();
  uint64_t rem;
  U q = divS(fallingPower(pcspace, sumPcs), ws.realFac * bs.realFac, &rem);
  if (rem) die("pieceSize not exact");
  return q;
}

// ------------------------------------------------------------------------------------------------
// The cpr table (tromp_cpr.mjs 424-507). Ep=0 cases are identical for both sides to move and shared.
// ------------------------------------------------------------------------------------------------
struct CaseData { int fixwr, fixbr, ep, nW, nB; U offset, size; const std::vector<U>* off; };
struct StmData { CaseData cases[18]; U total; };
static StmData STM[2];
static U HALF, TOTAL;
static std::vector<U> OFFSTORE[2][18];

static U sumOppPawnMemo[2][2][9][9][10];
static bool sumOppPawnHave[2][2][9][9][10];

static U sumOppPawn(int ep, bool wtm, int wp, int bp, int mo) {
  int moc = std::max(0, mo);
  if (moc > 9) die("mo out of range");
  int si = wtm ? 0 : 1;
  if (sumOppPawnHave[ep][si][wp][bp][moc]) return sumOppPawnMemo[ep][si][wp][bp][moc];
  int row = wtm ? 24 : 32, refWep = row, refBep = row + 1;
  int oppts[4][2], no; epOpptions(ep, wp, bp, mo, oppts, no);
  int maxS = 4 * moc;
  U tot = uz();
  for (int o = 0; o < no; o++)
    for (int s = 0; s <= maxS; s++) {
      int64_t oSz = opposeSize(ep, refWep, refBep, oppts[o][0], oppts[o][1], mo, s);
      if (oSz != 0) tot = addU(tot, mulS(pawnSize(ep, mo, oppts[o][0], oppts[o][1], s, wp, bp), (uint64_t)oSz));
    }
  sumOppPawnMemo[ep][si][wp][bp][moc] = tot; sumOppPawnHave[ep][si][wp][bp][moc] = true;
  return tot;
}

static void buildTables() {
  for (int si = 0; si < 2; si++) {
    bool wtm = si == 0;
    U stmTotal = uz();
    for (int ci = 0; ci < 18; ci++) {
      int fixwr = ci / 6, fixbr = (ci / 2) % 3, ep = ci % 2, np = 8 - ep;
      CaseData& cd = STM[si].cases[ci];
      cd.fixwr = fixwr; cd.fixbr = fixbr; cd.ep = ep;
      const auto& wl = ARMY[fixwr][ep];
      const auto& bl = ARMY[fixbr][ep];
      cd.nW = (int)wl.size(); cd.nB = (int)bl.size();
      if (ep == 0 && si == 1) {  // identical to White to move
        cd.off = STM[0].cases[ci].off; cd.size = STM[0].cases[ci].size;
      } else {
        std::vector<U>& off = OFFSTORE[si][ci];
        off.assign((size_t)cd.nW * cd.nB + 1, uz());
        U caseTotal = uz();
        uint64_t castleSz = multFR(fixwr) * multFR(fixbr), epSz = multEP(ep);
        for (int wi = 0; wi < cd.nW; wi++) {
          const ArmyStat& ws = wl[wi];
          int wpx = np - ws.p - ws.proms;
          for (int bi = 0; bi < cd.nB; bi++) {
            const ArmyStat& bs = bl[bi];
            int bpx = np - bs.p - bs.proms;
            int caps = 32 - ws.tot - bs.tot;
            int maxuwp = bpx + caps - ws.proms, maxubp = wpx + caps - bs.proms;
            if (maxuwp >= 0 && maxubp >= 0) {
              int mo = ep + ws.p - maxuwp;
              U sop = sumOppPawn(ep, wtm, ws.p, bs.p, mo);
              if (!isZ(sop)) {
                U tail = mulS(pieceSize(ep, ws, bs), castleSz * (uint64_t)ws.armies.size() * (uint64_t)bs.armies.size());
                caseTotal = addU(caseTotal, mulS(mulU(sop, tail), epSz));
              }
            }
            off[(size_t)wi * cd.nB + bi + 1] = caseTotal;
          }
        }
        cd.off = &off; cd.size = caseTotal;
      }
      cd.offset = stmTotal;
      stmTotal = addU(stmTotal, cd.size);
    }
    STM[si].total = stmTotal;
  }
  if (cmpU(STM[0].total, STM[1].total) != 0) die("STM symmetry mismatch");
  HALF = STM[0].total; TOTAL = addU(HALF, HALF);
}

// ------------------------------------------------------------------------------------------------
// Multinomial unrank (Data/Ranking.hs; tromp_cpr.mjs 528-552)
// ------------------------------------------------------------------------------------------------
static void multinomialUnrank(const char* items, int* counts, int nItems, U size, U rem, char* out, int n) {
  for (int pos = 0; pos < n; pos++) {
    uint64_t curN = (uint64_t)(n - pos);
    bool placed = false;
    for (int j = 0; j < nItems; j++) {
      if (counts[j] == 0) continue;
      uint64_t r;
      U sz = divS(mulS(size, (uint64_t)counts[j]), curN, &r);
      if (ltU(rem, sz)) { out[pos] = items[j]; counts[j]--; size = sz; placed = true; break; }
      rem = subU(rem, sz);
    }
    if (!placed) die("multinomialUnrank failed");
  }
}

static void fileOpps(int f, int s, Pair* out, int& n) {
  n = 0;
  for (int b = f + 8; b <= f + 40; b += 8) {
    int wMax = std::min(b + 8 + s * 8, f + 48);
    for (int w = b + 8; w <= wMax; w += 8) out[n++] = {b, w};
  }
}
static int placeOpp(const int* files, int nFiles, int p, int s, U idx, Pair* out) {
  int no = 0; U rem = idx; int curP = p, curS = s;
  for (int fi = 0; fi < nFiles; fi++) {
    if (curP == 0) break;
    int f = files[fi], n = nFiles - fi - 1;
    U size0 = uv((uint64_t)mopps(curP, curS, n));
    if (ltU(rem, size0)) continue;
    rem = subU(rem, size0);
    Pair fo[64]; int nfo; fileOpps(f, curS, fo, nfo);
    bool done = false;
    for (int k = 0; k < nfo; k++) {
      int s2 = curS - (fo[k].w - 8 - fo[k].b) / 8;
      U size2 = uv((uint64_t)mopps(curP - 1, s2, n));
      if (ltU(rem, size2)) { out[no++] = fo[k]; curP--; curS = s2; done = true; break; }
      rem = subU(rem, size2);
    }
    if (!done) die("placeOpp failed");
  }
  return no;
}

// ------------------------------------------------------------------------------------------------
// Positions
// ------------------------------------------------------------------------------------------------
static const char EMPTY = '.', PAWN_FREE = ',', EP_SYM = ':';
static const char* PIECE_SYMBOLS = "KQRBNkqrbn";

struct Pos {
  char d[64];
  bool wtm;
  int castle;   // bit0 q, bit1 k, bit2 Q, bit3 K
  int ep;       // 0 = none, else square index (row*8+file, row 0 = rank 8)
  int num0, num1;
};

struct UR {
  bool wtm; int fixwr, fixbr, fixp; const ArmyStat* ws; const ArmyStat* bs; int minOpp;
  int wEP, bEP, wEPOpp, bEPOpp, oppSep;
  Pair opp[8]; int nOpp;
  char pawnStr[48]; int nPawnStr;
  int castleMap;
  int pieceCnts[10];
  char pieceStr[64]; int nPieceStr;
};

static int findBlock(const std::vector<U>& off, const U& target) {
  int lo = 0, hi = (int)off.size() - 2;
  while (lo < hi) { int mid = (lo + hi + 1) >> 1; if (!ltU(target, off[mid])) lo = mid; else hi = mid - 1; }
  return lo;
}

static void unrankUR(const U& r, UR& ur) {
  if (!ltU(r, TOTAL)) die("rank out of bounds");
  bool wtm = ltU(r, HALF);
  U rem = wtm ? r : subU(r, HALF);
  const StmData& sd = STM[wtm ? 0 : 1];
  const CaseData* cd = nullptr;
  for (int ci = 0; ci < 18; ci++) {
    const CaseData& c = sd.cases[ci];
    if (ltU(rem, addU(c.offset, c.size))) { cd = &c; rem = subU(rem, c.offset); break; }
  }
  if (!cd) die("case not found");
  int fixwr = cd->fixwr, fixbr = cd->fixbr, ep = cd->ep, nB = cd->nB;
  const std::vector<U>& off = *cd->off;
  int pairIdx = findBlock(off, rem);
  rem = subU(rem, off[pairIdx]);
  int wi = pairIdx / nB, bi = pairIdx % nB;
  const ArmyStat& ws = ARMY[fixwr][ep][wi];
  const ArmyStat& bs = ARMY[fixbr][ep][bi];
  int np = 8 - ep, caps = 32 - ws.tot - bs.tot, bpx = np - bs.p - bs.proms;
  int maxuwp = bpx + caps - ws.proms;
  int minOpp = ep + ws.p - maxuwp;
  uint64_t mwr = multFR(fixwr), mbr = multFR(fixbr);
  uint64_t wA = ws.armies.size(), bA = bs.armies.size();
  U pcSz = pieceSize(ep, ws, bs);
  U tailSz = mulS(pcSz, mwr * mbr * wA * bA);
  uint64_t epSz = multEP(ep);
  uint64_t rr;
  U perEpBlock = divS(subU(off[pairIdx + 1], off[pairIdx]), epSz, &rr);
  if (rr) die("perEpBlock not exact");
  U q, rm; divU(rem, perEpBlock, q, rm);
  int epIdx = (int)toSmall(q); rem = rm;
  int wEP = 0, bEP = 0;
  if (ep == 1) {
    int i7 = epIdx / 2, i2 = epIdx % 2, row = wtm ? 24 : 32;
    wEP = row + i7 + i2; bEP = row + i7 + 1 - i2;
  }
  int oppts[4][2], no; epOpptions(ep, ws.p, bs.p, minOpp, oppts, no);
  int maxS = 4 * std::max(0, minOpp);
  int wEPOpp = 0, bEPOpp = 0, oppSep = 0; U pSz = uz(); bool found = false;
  for (int o = 0; o < no && !found; o++)
    for (int s = 0; s <= maxS; s++) {
      int64_t oS = opposeSize(ep, wEP, bEP, oppts[o][0], oppts[o][1], minOpp, s);
      if (oS == 0) continue;
      U curP = pawnSize(ep, minOpp, oppts[o][0], oppts[o][1], s, ws.p, bs.p);
      U blk = mulU(mulS(curP, (uint64_t)oS), tailSz);
      if (ltU(rem, blk)) { wEPOpp = oppts[o][0]; bEPOpp = oppts[o][1]; oppSep = s; pSz = curP; found = true; break; }
      rem = subU(rem, blk);
    }
  if (!found) die("oppose block not found");
  U afterOppSz = mulU(pSz, tailSz);
  U oppIdx, pawnIdx; divU(rem, afterOppSz, oppIdx, rm); rem = rm;
  divU(rem, tailSz, pawnIdx, rm); rem = rm;
  U afterCastleSz = mulS(pcSz, wA * bA);
  divU(rem, afterCastleSz, q, rm); int castleIdx = (int)toSmall(q); rem = rm;
  U afterWArmySz = mulS(pcSz, bA);
  divU(rem, afterWArmySz, q, rm); int wArmyIdx = (int)toSmall(q); rem = rm;
  divU(rem, pcSz, q, rm); int bArmyIdx = (int)toSmall(q); U pieceIdx = rm;

  int p = std::max(0, minOpp);
  ur.nOpp = 0;
  if (ep == 0) {
    int files[8] = {0, 1, 2, 3, 4, 5, 6, 7};
    ur.nOpp = placeOpp(files, 8, p, oppSep, oppIdx, ur.opp);
  } else {
    EPItem items[64]; int ni = epRCase(wEP, bEP, wEPOpp, bEPOpp, p, oppSep, items);
    U r2 = oppIdx; const EPItem* ch = nullptr;
    for (int i = 0; i < ni; i++) {
      U sz = uv((uint64_t)items[i].sz);
      if (ltU(r2, sz)) { ch = &items[i]; break; }
      r2 = subU(r2, sz);
    }
    if (!ch) die("epRCase choice not found");
    int wf = wEP % 8, bf = bEP % 8, fs[8], nfs = 0;
    for (int f = 0; f < 8; f++) if (f != wf && f != bf) fs[nfs++] = f;
    int p2 = p - ch->np, s2 = oppSep;
    for (int i = 0; i < ch->np; i++) s2 -= (ch->pr[i].w - 8 - ch->pr[i].b) / 8;
    Pair rest[8]; int nr = placeOpp(fs, nfs, p2, s2, r2, rest);
    // mergeOpps by file of the black square
    int i = 0, j = 0;
    while (i < ch->np && j < nr) {
      if ((ch->pr[i].b % 8) < (rest[j].b % 8)) ur.opp[ur.nOpp++] = ch->pr[i++]; else ur.opp[ur.nOpp++] = rest[j++];
    }
    while (i < ch->np) ur.opp[ur.nOpp++] = ch->pr[i++];
    while (j < nr) ur.opp[ur.nOpp++] = rest[j++];
  }
  int wpOpp = p - wEPOpp, bpOpp = p - bEPOpp, wp2 = ws.p - wpOpp, bp2 = bs.p - bpOpp;
  int pspace = 48 - 4 * ep - wpOpp - bpOpp - oppSep;
  {
    const char items[3] = {EMPTY, 'P', 'p'};
    int counts[3] = {pspace - wp2 - bp2, wp2, bp2};
    multinomialUnrank(items, counts, 3, pSz, pawnIdx, ur.pawnStr, pspace);
    ur.nPawnStr = pspace;
  }
  int wci = castleIdx / (int)mbr, bci = castleIdx % (int)mbr;
  auto fCM = [](int fr, int idx) { return fr == 0 ? 0 : fr == 1 ? 1 + idx : 3; };
  ur.castleMap = (fCM(fixwr, wci) << 2) | fCM(fixbr, bci);
  for (int k = 0; k < 5; k++) { ur.pieceCnts[k] = ws.armies[wArmyIdx][k]; ur.pieceCnts[5 + k] = bs.armies[bArmyIdx][k]; }
  int emptySpace = 64 - 2 * ep - ws.tot - bs.tot;
  {
    char items[11]; int counts[11]; items[0] = EMPTY; counts[0] = emptySpace; int n = emptySpace;
    for (int k = 0; k < 10; k++) { items[k + 1] = PIECE_SYMBOLS[k]; counts[k + 1] = ur.pieceCnts[k]; n += ur.pieceCnts[k]; }
    multinomialUnrank(items, counts, 11, pcSz, pieceIdx, ur.pieceStr, n);
    ur.nPieceStr = n;
  }
  ur.wtm = wtm; ur.fixwr = fixwr; ur.fixbr = fixbr; ur.fixp = ep; ur.ws = &ws; ur.bs = &bs; ur.minOpp = minOpp;
  ur.wEP = wEP; ur.bEP = bEP; ur.wEPOpp = wEPOpp; ur.bEPOpp = bEPOpp; ur.oppSep = oppSep;
}

// mkOpps (Position.hs 117-120): per file, the adjacent (black above, white below) pawn pairs, top to bottom
struct FileOpps { Pair pr[3]; int n; };
static void mkOpps(const char* d, FileOpps* fo) {
  for (int f = 0; f < 8; f++) {
    char ch[6]; int sq[6], k = 0;
    for (int co = 8 + f; co <= 48 + f; co += 8) if (d[co] == 'p' || d[co] == 'P') { ch[k] = d[co]; sq[k] = co; k++; }
    fo[f].n = 0;
    for (int i = 0; i + 1 < k; i++) if (ch[i] == 'p' && ch[i + 1] == 'P') fo[f].pr[fo[f].n++] = {sq[i], sq[i + 1]};
  }
}
// number of opposing lists choosing exactly mo of the files start..7 (one listed pair per chosen file)
static uint64_t countLists(const int* nopt, int mo, int start) {
  if (mo == 0) return 1;
  if (start >= 8) return 0;
  return countLists(nopt, mo, start + 1) + (uint64_t)nopt[start] * countLists(nopt, mo - 1, start + 1);
}
// index of list L (sorted by file) in mkOppLists' enumeration order
static int64_t rankList(const FileOpps* fo, const int* nopt, const Pair* L, int nL, int mo, int start) {
  if (mo == 0) return nL == 0 ? 0 : -1;
  if (start >= 8) return -1;
  if (nL == 0 || (L[0].b % 8) != start) return rankList(fo, nopt, L, nL, mo, start + 1);
  int j = -1;
  for (int k = 0; k < fo[start].n; k++) if (fo[start].pr[k].b == L[0].b && fo[start].pr[k].w == L[0].w) j = k;
  if (j < 0) return -1;
  int64_t sub = rankList(fo, nopt, L + 1, nL - 1, mo - 1, start + 1);
  if (sub < 0) return -1;
  return (int64_t)countLists(nopt, mo, start + 1) + (int64_t)j * (int64_t)countLists(nopt, mo - 1, start + 1) + sub;
}

// urChoices eps list (tromp_cpr.mjs 739-753)
static int epsList(bool wtm, int pep, const char* d, int eps[2][2]) {
  if (pep == 0) { eps[0][0] = 0; eps[0][1] = 0; return 1; }
  int f = pep % 8, n = 0;
  if (wtm) {
    if (f > 0 && d[pep - 1] == 'P') { eps[n][0] = pep - 1; eps[n][1] = pep; n++; }
    if (f < 7 && d[pep + 1] == 'P') { eps[n][0] = pep + 1; eps[n][1] = pep; n++; }
  } else {
    if (f > 0 && d[pep - 1] == 'p') { eps[n][0] = pep; eps[n][1] = pep - 1; n++; }
    if (f < 7 && d[pep + 1] == 'p') { eps[n][0] = pep; eps[n][1] = pep + 1; n++; }
  }
  return n;
}

// Multiplicities of a diagram: m_full = |urChoices| (what cpr reports as num1) and m_cpr = the number of
// those urpositions that lie in cpr's space (on the two e.p. files only pairs using the e.p. pawns, C6).
static void multiplicities(bool wtm, int pep, int minOpp, const char* d, uint64_t& mFull, uint64_t& mCpr) {
  FileOpps fo[8]; mkOpps(d, fo);
  int nopt[8]; for (int f = 0; f < 8; f++) nopt[f] = fo[f].n;
  int eps[2][2]; int ne = epsList(wtm, pep, d, eps);
  int mo = std::max(0, minOpp);
  mFull = (uint64_t)ne * countLists(nopt, mo, 0);
  if (pep == 0) { mCpr = mFull; return; }
  mCpr = 0;
  for (int e = 0; e < ne; e++) {
    int wep = eps[e][0], bep = eps[e][1], wf = wep % 8, bf = bep % 8;
    int no2[8];
    for (int f = 0; f < 8; f++) {
      if (f == wf) { int c = 0; for (int k = 0; k < fo[f].n; k++) if (fo[f].pr[k].w == wep) c++; no2[f] = c; }
      else if (f == bf) { int c = 0; for (int k = 0; k < fo[f].n; k++) if (fo[f].pr[k].b == bep) c++; no2[f] = c; }
      else no2[f] = fo[f].n;
    }
    mCpr += countLists(no2, mo, 0);
  }
}

static void toPosition(const UR& ur, Pos& pos, uint64_t* mCprOut) {
  char d[64];
  for (int i = 0; i < 64; i++) d[i] = EMPTY;
  // fixDiagram
  static const int ksq[4] = {4, 4, 60, 60}; static const char kch[4] = {'k', 'k', 'K', 'K'};
  static const int rsq[4] = {0, 7, 56, 63}; static const char rch[4] = {'r', 'r', 'R', 'R'};
  for (int b = 0; b < 4; b++) if ((ur.castleMap >> b) & 1) d[ksq[b]] = kch[b];
  for (int b = 0; b < 4; b++) if ((ur.castleMap >> b) & 1) d[rsq[b]] = rch[b];
  if (ur.fixp == 1) {
    d[ur.wEP] = 'P'; d[ur.bEP] = 'p';
    int c = ur.wtm ? ur.bEP - 16 : ur.wEP + 8;
    d[c] = EP_SYM; d[c + 8] = EP_SYM;
  }
  // oppDiagram
  for (int i = 0; i < ur.nOpp; i++) {
    d[ur.opp[i].b] = 'p'; d[ur.opp[i].w] = 'P';
    for (int sq = ur.opp[i].b + 8; sq <= ur.opp[i].w - 8; sq += 8) d[sq] = PAWN_FREE;
  }
  // pawnDiagram
  int pi = 0;
  for (int sq = 8; sq <= 55; sq++) if (d[sq] == EMPTY) { if (pi >= ur.nPawnStr) die("pawnString short"); d[sq] = ur.pawnStr[pi++]; }
  if (pi != ur.nPawnStr) die("pawnString length");
  // pieces
  pi = 0;
  for (int sq = 0; sq < 64; sq++) if (d[sq] == EMPTY || d[sq] == PAWN_FREE) { if (pi >= ur.nPieceStr) die("pieceString short"); d[sq] = ur.pieceStr[pi++]; }
  if (pi != ur.nPieceStr) die("pieceString length");
  int ep = ur.fixp == 0 ? 0 : ur.wtm ? ur.bEP - 8 : ur.wEP + 8;
  if (ur.fixp == 1) { d[ep] = EMPTY; d[ur.wtm ? ep - 8 : ep + 8] = EMPTY; }
  for (int i = 0; i < 64; i++) if (d[i] == EP_SYM || d[i] == PAWN_FREE) die("leftover symbol");
  memcpy(pos.d, d, 64);
  pos.wtm = ur.wtm; pos.castle = ur.castleMap; pos.ep = ep;
  // num0 / num1
  int pep = ur.wtm ? ur.bEP : ur.wEP;
  FileOpps fo[8]; mkOpps(d, fo);
  int nopt[8]; for (int f = 0; f < 8; f++) nopt[f] = fo[f].n;
  int eps[2][2]; int ne = epsList(ur.wtm, pep, d, eps);
  int mo = std::max(0, ur.minOpp);
  uint64_t nl = countLists(nopt, mo, 0);
  int ei = -1; for (int e = 0; e < ne; e++) if (eps[e][0] == ur.wEP && eps[e][1] == ur.bEP) ei = e;
  if (ei < 0) die("URPosition not found in urChoices (eps)");
  int64_t li = rankList(fo, nopt, ur.opp, ur.nOpp, mo, 0);
  if (li < 0) die("URPosition not found in urChoices (opps)");
  pos.num0 = (int)((uint64_t)ei * nl + (uint64_t)li);
  pos.num1 = (int)((uint64_t)ne * nl);
  if (mCprOut) { uint64_t mf; multiplicities(ur.wtm, pep, ur.minOpp, d, mf, *mCprOut); if (mf != (uint64_t)pos.num1) die("m_full mismatch"); }
}

static std::string boardFEN(const char* d) {
  std::string s;
  for (int r = 0; r < 8; r++) {
    int emp = 0;
    for (int c = 0; c < 8; c++) {
      char ch = d[r * 8 + c];
      if (ch == EMPTY) emp++;
      else { if (emp) { s += char('0' + emp); emp = 0; } s += ch; }
    }
    if (emp) s += char('0' + emp);
    if (r < 7) s += '/';
  }
  return s;
}
static std::string fen4(const Pos& p) {
  std::string s = boardFEN(p.d);
  s += p.wtm ? " w " : " b ";
  if (p.castle == 0) s += "-";
  else { if (p.castle & 8) s += 'K'; if (p.castle & 4) s += 'Q'; if (p.castle & 2) s += 'k'; if (p.castle & 1) s += 'q'; }
  s += ' ';
  if (p.ep == 0) s += "-";
  else { s += char('a' + p.ep % 8); s += char('0' + (8 - p.ep / 8)); }
  return s;
}
static std::string trompFEN(const Pos& p) { return fen4(p) + " " + std::to_string(p.num0) + " " + std::to_string(p.num1); }

static bool readFEN(const char* line, Pos& p) {
  // 6 fields: board stm castles ep n0 n1 (n0 n1 may be move counters; we keep them as numbers)
  char board[128], stm[8], cs[8], eps[8]; int n0 = 0, n1 = 0;
  int k = sscanf(line, "%127s %7s %7s %7s %d %d", board, stm, cs, eps, &n0, &n1);
  if (k < 4) return false;
  int i = 0;
  for (const char* c = board; *c; c++) {
    if (*c == '/') continue;
    if (*c >= '1' && *c <= '8') { for (int j = 0; j < *c - '0'; j++) { if (i >= 64) return false; p.d[i++] = EMPTY; } }
    else { if (i >= 64) return false; p.d[i++] = *c; }
  }
  if (i != 64) return false;
  p.wtm = stm[0] == 'w';
  p.castle = 0;
  if (cs[0] != '-') for (const char* c = cs; *c; c++) {
    if (*c == 'q') p.castle |= 1; else if (*c == 'k') p.castle |= 2; else if (*c == 'Q') p.castle |= 4; else if (*c == 'K') p.castle |= 8; else return false;
  }
  p.ep = 0;
  if (eps[0] != '-') p.ep = (8 - (eps[1] - '0')) * 8 + (eps[0] - 'a');
  p.num0 = n0; p.num1 = n1;
  return true;
}

// minOpp of a position (tromp_cpr.mjs fromPosition 883-915)
static int positionMinOpp(const Pos& pos, int& pepOut) {
  const char* d = pos.d; int cM = pos.castle;
  auto pc2 = [](int x) { return (x & 1) + ((x >> 1) & 1); };
  int wfr = pc2((cM >> 2) & 3), bfr = pc2(cM & 3);
  int wfk = wfr ? 1 : 0, bfk = bfr ? 1 : 0, fxp = pos.ep ? 1 : 0;
  int cnt[128]; memset(cnt, 0, sizeof cnt);
  for (int i = 0; i < 64; i++) cnt[(unsigned char)d[i]]++;
  int wp = cnt['P'] - fxp, bp = cnt['p'] - fxp;
  int wq = cnt['Q'], wr = cnt['R'] - wfr, wb = cnt['B'], wn = cnt['N'];
  int bq = cnt['q'], br = cnt['r'] - bfr, bb = cnt['b'], bn = cnt['n'];
  (void)wfk; (void)bfk;
  int wproms = std::max(0, wq - 1) + std::max(0, wr - (2 - wfr)) + std::max(0, wb - 2) + std::max(0, wn - 2);
  int bproms = std::max(0, bq - 1) + std::max(0, br - (2 - bfr)) + std::max(0, bb - 2) + std::max(0, bn - 2);
  int wtot = fxp + wfr + wp + 1 + wq + wr + wb + wn;
  int btot = fxp + bfr + bp + 1 + bq + br + bb + bn;
  int caps = 32 - wtot - btot;
  int maxuwp = 8 - fxp - bp - bproms + caps - wproms;
  pepOut = pos.ep == 0 ? 0 : pos.wtm ? pos.ep + 8 : pos.ep - 8;
  return fxp + wp - maxuwp;
}

// ------------------------------------------------------------------------------------------------
// Rules (classifier.mjs, tromp_cpr.mjs Legality port, features.mjs)
// ------------------------------------------------------------------------------------------------
static inline bool isW(char c) { return c >= 'A' && c <= 'Z'; }
static inline bool isB(char c) { return c >= 'a' && c <= 'z'; }
static inline bool onB(int x, int y) { return x >= 0 && x < 8 && y >= 0 && y < 8; }
static inline bool isDark(int sq) { return ((sq % 8) & 1) != ((sq / 8) & 1); }
static const int DN[8][2] = {{2, 1}, {1, 2}, {-1, 2}, {-2, 1}, {-2, -1}, {-1, -2}, {1, -2}, {2, -1}};
static const int DBQ[4][2] = {{1, 1}, {-1, 1}, {-1, -1}, {1, -1}};
static const int DRQ[4][2] = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}};

static bool isSquareAttacked(const char* d, int sq, bool byWhite) {
  int ky = sq / 8, kx = sq % 8;
  char P = byWhite ? 'P' : 'p', N = byWhite ? 'N' : 'n', Bc = byWhite ? 'B' : 'b', R = byWhite ? 'R' : 'r',
       Q = byWhite ? 'Q' : 'q', K = byWhite ? 'K' : 'k';
  int py = byWhite ? ky + 1 : ky - 1;
  if (py >= 0 && py < 8) {
    if (kx > 0 && d[py * 8 + kx - 1] == P) return true;
    if (kx < 7 && d[py * 8 + kx + 1] == P) return true;
  }
  for (auto& v : DN) { int x = kx + v[0], y = ky + v[1]; if (onB(x, y) && d[y * 8 + x] == N) return true; }
  for (int dx = -1; dx <= 1; dx++) for (int dy = -1; dy <= 1; dy++) {
    if (!dx && !dy) continue;
    int x = kx + dx, y = ky + dy; if (onB(x, y) && d[y * 8 + x] == K) return true;
  }
  for (auto& v : DBQ) for (int i = 1;; i++) {
    int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
    char c = d[y * 8 + x]; if (c != EMPTY) { if (c == Bc || c == Q) return true; break; }
  }
  for (auto& v : DRQ) for (int i = 1;; i++) {
    int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
    char c = d[y * 8 + x]; if (c != EMPTY) { if (c == R || c == Q) return true; break; }
  }
  return false;
}

struct Checker { char ch; int x, y; };
static int checksOn(const char* d, int kingSq, Checker* out) {
  int ky = kingSq / 8, kx = kingSq % 8, n = 0;
  bool onW = d[kingSq] == 'K';
  auto opp = [&](char c) -> char { return onW ? (char)(c | 0x20) : (char)(c & ~0x20); };
  const int dPw[2][2] = {{-1, -1}, {1, -1}}, dPb[2][2] = {{1, 1}, {-1, 1}};
  const int (*dP)[2] = onW ? dPw : dPb;
  for (int i = 0; i < 2; i++) { int x = kx + dP[i][0], y = ky + dP[i][1]; if (onB(x, y) && d[y * 8 + x] == opp('p')) out[n++] = {d[y * 8 + x], x, y}; }
  for (auto& v : DN) { int x = kx + v[0], y = ky + v[1]; if (onB(x, y) && d[y * 8 + x] == opp('n')) out[n++] = {d[y * 8 + x], x, y}; }
  for (auto& v : DBQ) for (int i = 1;; i++) {
    int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
    char c = d[y * 8 + x]; if (c != EMPTY) { if (c == opp('b') || c == opp('q')) out[n++] = {c, x, y}; break; }
  }
  for (auto& v : DRQ) for (int i = 1;; i++) {
    int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
    char c = d[y * 8 + x]; if (c != EMPTY) { if (c == opp('r') || c == opp('q')) out[n++] = {c, x, y}; break; }
  }
  return n;
}
static int findSq(const char* d, char c) { for (int i = 0; i < 64; i++) if (d[i] == c) return i; return -1; }
static int nOppFiles(const char* d) { FileOpps fo[8]; mkOpps(d, fo); int n = 0; for (int f = 0; f < 8; f++) if (fo[f].n) n++; return n; }

static int spareProms(const char* d) {
  int cnt[128], dc[128]; memset(cnt, 0, sizeof cnt); memset(dc, 0, sizeof dc);
  for (int sq = 0; sq < 64; sq++) { cnt[(unsigned char)d[sq]]++; if (isDark(sq)) dc[(unsigned char)d[sq]]++; }
  int wp = cnt['P'], wq = cnt['Q'], wr = cnt['R'], wb = cnt['B'], wn = cnt['N'];
  int bp = cnt['p'], bq = cnt['q'], br = cnt['r'], bb = cnt['b'], bn = cnt['n'];
  auto bishopProms = [](int tot, int dark) { return (dark > 0 && tot - dark > 0) ? tot - 2 : tot - 1; };
  int pwb = bishopProms(wb, dc['B']), pbb = bishopProms(bb, dc['b']);
  int wproms = std::max(0, wq - 1) + std::max(0, wr - 2) + std::max(0, pwb) + std::max(0, wn - 2);
  int bproms = std::max(0, bq - 1) + std::max(0, br - 2) + std::max(0, pbb) + std::max(0, bn - 2);
  int tot = 2 + wp + wq + wr + wb + wn + bp + bq + br + bb + bn;
  int wpx = 8 - wp - wproms, bpx = 8 - bp - bproms, caps = 32 - tot;
  int maxuwp = bpx + caps - wproms;
  int minopp = wp - maxuwp;
  return (wpx >= 0 && bpx >= 0) ? nOppFiles(d) - minopp : -1;
}

enum TrompReason { T_ADJ, T_BOTH, T_NTM, T_TRIPLE, T_MONO, T_DBLKN, T_DBLILL, T_DBLDISC, T_SINGLE, T_NONE };
static const char* TROMP_NAMES[] = {"Illegal Adjacent Kings", "Illegal Both Kings in Check", "Illegal Side not to move in Check",
  "Illegal Triple Check", "Illegal Bishops Too Monochromatic", "Illegal Double Knight Check", "Illegal Double Check",
  "Discovered Double Check", "Single Check", "No Checks"};

static int minDistPair(const char* s) {
  // s: two sorted lowercase letters
  static const char* keys[] = {"bb", "bn", "bp", "bq", "br", "nn", "np", "nq", "nr", "pp", "pq", "pr", "qq", "qr", "rr"};
  static const int vals[] = {99, 7, 99, 5, 5, 99, 99, 6, 6, 99, 5, 5, 99, 5, 99};
  for (int i = 0; i < 15; i++) if (s[0] == keys[i][0] && s[1] == keys[i][1]) return vals[i];
  die("MIN_DIST key"); return 0;
}

static TrompReason trompResearch(const Pos& pos) {
  const char* d = pos.d;
  int wk = findSq(d, 'K'), bk = findSq(d, 'k');
  int ktm = pos.wtm ? wk : bk, kntm = pos.wtm ? bk : wk;
  int yk = ktm / 8, xk = ktm % 8, yn = kntm / 8, xn = kntm % 8;
  if (abs(xk - xn) <= 1 && abs(yk - yn) <= 1) return T_ADJ;
  Checker tm[16], ntm[16];
  int ntmN = checksOn(d, kntm, ntm), tmN = checksOn(d, ktm, tm);
  if (tmN > 0 && ntmN > 0) return T_BOTH;
  if (ntmN > 0) return T_NTM;
  if (tmN > 2) return T_TRIPLE;
  int slack = spareProms(d);
  if (slack < 0) return T_MONO;
  if (tmN == 2) {
    char a = (char)(tm[0].ch | 0x20), b = (char)(tm[1].ch | 0x20);
    char s[2] = {std::min(a, b), std::max(a, b)};
    if (s[0] == 'n' && s[1] == 'n') return T_DBLKN;
    int x0 = tm[0].x - xk, y0 = tm[0].y - yk, x1 = tm[1].x - xk, y1 = tm[1].y - yk;
    int inner = x0 * x1 + y0 * y1;
    int taxi = abs(x0) + abs(y0) + abs(x1) + abs(y1);
    bool sharp = inner > 0, right = inner == 0, disc = taxi >= minDistPair(s);
    int promY = pos.wtm ? 7 : 0;
    int prc = (tm[0].y == promY) + (tm[1].y == promY);
    int kd = pos.wtm ? 7 - yk : yk;
    bool ok = false;
    if (prc == 0) ok = sharp && disc;
    else if (prc == 1) ok = (right && taxi > 2 && kd <= 1 && slack > 0) || (sharp && (disc || kd == 1));
    else ok = sharp && (disc || (kd == 2 && slack > 0));
    return ok ? T_DBLDISC : T_DBLILL;
  }
  return tmN == 1 ? T_SINGLE : T_NONE;
}

static bool hasStrictlyLegalEP(const Pos& pos) {
  int ep = pos.ep; if (ep == 0) return true;
  const char* d = pos.d; bool wtm = pos.wtm;
  int epRow = ep / 8, epFile = ep % 8;
  if (wtm) { if (epRow != 2 || d[ep] != EMPTY || d[ep - 8] != EMPTY || d[ep + 8] != 'p') return false; }
  else { if (epRow != 5 || d[ep] != EMPTY || d[ep + 8] != EMPTY || d[ep - 8] != 'P') return false; }
  int capPawnSq = wtm ? ep + 8 : ep - 8; char myPawn = wtm ? 'P' : 'p';
  int myKing = findSq(d, wtm ? 'K' : 'k');
  for (int df = -1; df <= 1; df += 2) {
    int f = epFile + df; if (f < 0 || f > 7) continue;
    int from = capPawnSq + df; if (d[from] != myPawn) continue;
    char t[64]; memcpy(t, d, 64);
    t[from] = EMPTY; t[capPawnSq] = EMPTY; t[ep] = myPawn;
    if (!isSquareAttacked(t, myKing, !wtm)) return true;
  }
  return false;
}

static bool hasPossibleLastMove(const Pos& pos) {
  const char* d = pos.d; bool wtm = pos.wtm, lastWhite = !wtm;
  int stmKing = findSq(d, wtm ? 'K' : 'k');
  int cM = pos.castle;
  int stmTot = 0, stmPawns = 0, lastPawns = 0;
  for (int sq = 0; sq < 64; sq++) {
    char c = d[sq]; if (c == EMPTY) continue;
    if (wtm ? isW(c) : isB(c)) { stmTot++; if (c == 'P' || c == 'p') stmPawns++; }
    else { if (c == 'P' || c == 'p') lastPawns++; }
  }
  bool canUncapture = stmTot < 16, canUncapturePawn = canUncapture && stmPawns < 8, canUnpromote = lastPawns < 8;
  bool lastKingLocked = lastWhite ? (cM & 12) != 0 : (cM & 3) != 0;
  bool locked[64]; memset(locked, 0, sizeof locked);
  if (cM & 8) { locked[60] = locked[63] = true; }
  if (cM & 4) { locked[60] = locked[56] = true; }
  if (cM & 2) { locked[4] = locked[7] = true; }
  if (cM & 1) { locked[4] = locked[0] = true; }
  auto validPred = [&](const char* pred) { return !isSquareAttacked(pred, stmKing, lastWhite); };
  if (pos.ep != 0) {
    int ep = pos.ep, toSq = wtm ? ep + 8 : ep - 8, fromSq = wtm ? ep - 8 : ep + 8;
    char moved = lastWhite ? 'P' : 'p';
    if (d[toSq] != moved || d[ep] != EMPTY || d[fromSq] != EMPTY) return false;
    char pred[64]; memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[fromSq] = moved;
    return validPred(pred);
  }
  char dummy = wtm ? 'N' : 'n';
  auto tryUnmove = [&](int fromSq, int toSq, char pc) {
    if (locked[fromSq]) return false;
    char pred[64]; memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[fromSq] = pc;
    if (validPred(pred)) return true;
    if (canUncapture) { pred[toSq] = dummy; if (validPred(pred)) return true; }
    return false;
  };
  int promRow = lastWhite ? 0 : 7, prePromRow = lastWhite ? 1 : 6, back = lastWhite ? 1 : -1;
  char myPawn = lastWhite ? 'P' : 'p';
  for (int toSq = 0; toSq < 64; toSq++) {
    char ch = d[toSq]; if (ch == EMPTY) continue;
    if (lastWhite ? !isW(ch) : !isB(ch)) continue;
    if (locked[toSq]) continue;
    int ty = toSq / 8, tx = toSq % 8; char type = (char)(ch | 0x20);
    if (canUnpromote && ty == promRow && (type == 'q' || type == 'r' || type == 'b' || type == 'n')) {
      int qFrom = prePromRow * 8 + tx;
      if (d[qFrom] == EMPTY && !locked[qFrom]) {
        char pred[64]; memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[qFrom] = myPawn;
        if (validPred(pred)) return true;
      }
      if (canUncapture) for (int df = -1; df <= 1; df += 2) {
        int fx = tx + df; if (fx < 0 || fx > 7) continue;
        int cFrom = prePromRow * 8 + fx;
        if (d[cFrom] == EMPTY && !locked[cFrom]) {
          char pred[64]; memcpy(pred, d, 64); pred[toSq] = dummy; pred[cFrom] = myPawn;
          if (validPred(pred)) return true;
        }
      }
    }
    if (type == 'p') {
      int fy1 = ty + back;
      if (fy1 >= 1 && fy1 <= 6) {
        int from1 = fy1 * 8 + tx;
        if (d[from1] == EMPTY && !locked[from1]) {
          char pred[64]; memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[from1] = myPawn;
          if (validPred(pred)) return true;
        }
      }
      int dblToRow = lastWhite ? 4 : 3;
      if (ty == dblToRow) {
        int mid = (ty + back) * 8 + tx, orig = (ty + 2 * back) * 8 + tx;
        if (d[mid] == EMPTY && d[orig] == EMPTY && !locked[orig]) {
          char pred[64]; memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[orig] = myPawn;
          if (validPred(pred)) return true;
        }
      }
      if (canUncapture && fy1 >= 1 && fy1 <= 6) for (int df = -1; df <= 1; df += 2) {
        int fx = tx + df; if (fx < 0 || fx > 7) continue;
        int fromC = fy1 * 8 + fx;
        if (d[fromC] == EMPTY && !locked[fromC]) {
          char pred[64]; memcpy(pred, d, 64); pred[toSq] = dummy; pred[fromC] = myPawn;
          if (validPred(pred)) return true;
          int epCapRow = lastWhite ? 2 : 5;
          if (canUncapturePawn && ty == epCapRow) {
            int capPawnSq = (ty + back) * 8 + tx;
            if (d[capPawnSq] == EMPTY) {
              char pe[64]; memcpy(pe, d, 64); pe[toSq] = EMPTY; pe[fromC] = myPawn; pe[capPawnSq] = wtm ? 'P' : 'p';
              if (validPred(pe)) return true;
            }
          }
        }
      }
    } else if (type == 'n') {
      for (auto& v : DN) {
        int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
        int from = fy * 8 + fx; if (d[from] == EMPTY && tryUnmove(from, toSq, ch)) return true;
      }
    } else if (type == 'k') {
      if (lastKingLocked) continue;
      for (int dx = -1; dx <= 1; dx++) for (int dy = -1; dy <= 1; dy++) {
        if (!dx && !dy) continue;
        int fx = tx + dx, fy = ty + dy; if (!onB(fx, fy)) continue;
        int from = fy * 8 + fx; if (d[from] != EMPTY) continue;
        if (tryUnmove(from, toSq, ch)) return true;
      }
      int home = lastWhite ? 7 : 0; char myRook = lastWhite ? 'R' : 'r';
      if (ty == home && tx == 6 && d[home * 8 + 5] == myRook && d[home * 8 + 4] == EMPTY && d[home * 8 + 7] == EMPTY) {
        char pred[64]; memcpy(pred, d, 64);
        pred[home * 8 + 6] = EMPTY; pred[home * 8 + 5] = EMPTY; pred[home * 8 + 4] = ch; pred[home * 8 + 7] = myRook;
        if (validPred(pred) && !isSquareAttacked(pred, home * 8 + 4, wtm) && !isSquareAttacked(pred, home * 8 + 5, wtm) &&
            !isSquareAttacked(pred, home * 8 + 6, wtm)) return true;
      }
      if (ty == home && tx == 2 && d[home * 8 + 3] == myRook && d[home * 8 + 4] == EMPTY && d[home * 8 + 0] == EMPTY &&
          d[home * 8 + 1] == EMPTY) {
        char pred[64]; memcpy(pred, d, 64);
        pred[home * 8 + 2] = EMPTY; pred[home * 8 + 3] = EMPTY; pred[home * 8 + 4] = ch; pred[home * 8 + 0] = myRook;
        if (validPred(pred) && !isSquareAttacked(pred, home * 8 + 4, wtm) && !isSquareAttacked(pred, home * 8 + 3, wtm) &&
            !isSquareAttacked(pred, home * 8 + 2, wtm)) return true;
      }
    } else {
      int dirs[8][2], nd = 0;
      if (type == 'b' || type == 'q') for (auto& v : DBQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
      if (type == 'r' || type == 'q') for (auto& v : DRQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
      for (int k = 0; k < nd; k++) for (int i = 1;; i++) {
        int fx = tx + i * dirs[k][0], fy = ty + i * dirs[k][1]; if (!onB(fx, fy)) break;
        int from = fy * 8 + fx; if (d[from] != EMPTY) break;
        if (tryUnmove(from, toSq, ch)) return true;
      }
    }
  }
  return false;
}

static int minPawnCapturesDP(const int* file, const int* maxDist, const int* fixedFile, int n) {
  if (n == 0) return 0;
  if (n > 8) return 1 << 29;
  const int INF = 1000000000;
  static thread_local int dp[256], nx[256];
  for (int m = 0; m < 256; m++) dp[m] = INF;
  dp[0] = 0;
  for (int i = 0; i < n; i++) {
    for (int m = 0; m < 256; m++) nx[m] = INF;
    for (int mask = 0; mask < 256; mask++) {
      int cur = dp[mask]; if (cur >= INF) continue;
      for (int s = 0; s < 8; s++) {
        if (mask & (1 << s)) continue;
        if (fixedFile[i] >= 0 && s != fixedFile[i]) continue;
        int dd = abs(s - file[i]); if (dd > maxDist[i]) continue;
        int nm = mask | (1 << s); if (cur + dd < nx[nm]) nx[nm] = cur + dd;
      }
    }
    memcpy(dp, nx, sizeof dp);
  }
  int best = INF; for (int m = 0; m < 256; m++) best = std::min(best, dp[m]);
  return best >= INF ? (1 << 29) : best;
}

struct Budget { bool any; int wTot, bTot; };
static Budget budgets(const char* d, bool colour, bool trapped) {
  int wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0, bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
  for (int sq = 0; sq < 64; sq++) {
    char c = d[sq]; if (c == EMPTY) continue; bool dk = isDark(sq);
    switch (c) {
      case 'P': wP++; break; case 'Q': wQ++; break; case 'R': wR++; break; case 'N': wN++; break;
      case 'B': wB++; if (dk) wDB++; else wLB++; break;
      case 'p': bP++; break; case 'q': bQ++; break; case 'r': bR++; break; case 'n': bN++; break;
      case 'b': bB++; if (dk) bDB++; else bLB++; break;
    }
  }
  int wTot = 1 + wP + wQ + wR + wB + wN, bTot = 1 + bP + bQ + bR + bB + bN;
  int wODB = 1, wOLB = 1, bOLB = 1, bODB = 1;
  if (trapped) {
    wODB = (d[49] == 'P' && d[51] == 'P' && d[58] != 'B') ? 0 : 1;
    wOLB = (d[52] == 'P' && d[54] == 'P' && d[61] != 'B') ? 0 : 1;
    bOLB = (d[9] == 'p' && d[11] == 'p' && d[2] != 'b') ? 0 : 1;
    bODB = (d[12] == 'p' && d[14] == 'p' && d[5] != 'b') ? 0 : 1;
  }
  int wBP = colour ? std::max(0, wLB - wOLB) + std::max(0, wDB - wODB) : std::max(0, wB - wOLB - wODB);
  int bBP = colour ? std::max(0, bLB - bOLB) + std::max(0, bDB - bODB) : std::max(0, bB - bOLB - bODB);
  int wPr = std::max(0, wQ - 1) + std::max(0, wR - 2) + wBP + std::max(0, wN - 2);
  int bPr = std::max(0, bQ - 1) + std::max(0, bR - 2) + bBP + std::max(0, bN - 2);
  int wpx = 8 - wP - wPr, bpx = 8 - bP - bPr, caps = 32 - wTot - bTot;
  int maxuwp = bpx + caps - wPr, maxubp = wpx + caps - bPr;
  bool prom = wpx < 0 || bpx < 0;
  bool capProm = !prom && (maxuwp < 0 || maxubp < 0);
  bool opp = false;
  if (!prom && !capProm) { int minopp = std::max(0, wP - maxuwp); opp = nOppFiles(d) < minopp; }
  Budget b; b.any = prom || capProm || opp; b.wTot = wTot; b.bTot = bTot; return b;
}
static bool pawnCapBudget(const char* d, int wTot, int bTot) {
  int wf[16], wm[16], wx[16], nw = 0, bf[16], bm[16], bx[16], nb = 0;
  for (int sq = 0; sq < 64; sq++) {
    char c = d[sq]; int row = sq / 8, file = sq % 8;
    if (c == 'P') { if (nw < 16) { wf[nw] = file; wm[nw] = 6 - row; wx[nw] = row == 6 ? file : -1; } nw++; }
    else if (c == 'p') { if (nb < 16) { bf[nb] = file; bm[nb] = row - 1; bx[nb] = row == 1 ? file : -1; } nb++; }
  }
  int cw = nw > 8 ? (1 << 29) : minPawnCapturesDP(wf, wm, wx, nw);
  int cb = nb > 8 ? (1 << 29) : minPawnCapturesDP(bf, bm, bx, nb);
  return cw > 16 - bTot || cb > 16 - wTot;
}
static inline int cheb(int a, int b) { return std::max(abs(a % 8 - b % 8), abs(a / 8 - b / 8)); }

struct Feat {
  TrompReason tr; int adjK, ntmChk, ntmChkPN, ntmChkAdj, ntmChkFar, tmChecks, tm3, trompDbl, epBad, cornerB,
      budColour, budTrapped, pawnCap, retro1;
};
static void features(const Pos& pos, Feat& f) {
  const char* d = pos.d;
  int wk = findSq(d, 'K'), bk = findSq(d, 'k');
  int ktm = pos.wtm ? wk : bk, kntm = pos.wtm ? bk : wk;
  f.adjK = cheb(wk, bk) <= 1;
  Checker ntm[16], tm[16];
  int nN = checksOn(d, kntm, ntm), nT = checksOn(d, ktm, tm);
  f.ntmChk = nN > 0;
  f.ntmChkPN = 0; f.ntmChkAdj = 0;
  for (int i = 0; i < nN; i++) {
    char c = ntm[i].ch; if (c == 'p' || c == 'P' || c == 'n' || c == 'N') f.ntmChkPN = 1;
    if (cheb(ntm[i].y * 8 + ntm[i].x, kntm) == 1) f.ntmChkAdj = 1;
  }
  f.ntmChkFar = (f.ntmChk && !f.ntmChkPN && !f.ntmChkAdj) ? 1 : 0;
  f.tmChecks = nT; f.tm3 = nT >= 3;
  f.tr = trompResearch(pos);
  f.trompDbl = (f.tr == T_DBLILL || f.tr == T_DBLKN);
  f.epBad = (pos.ep != 0 && !hasStrictlyLegalEP(pos));
  f.cornerB = (d[14] == 'p' && d[7] == 'b') || (d[9] == 'p' && d[0] == 'b') || (d[54] == 'P' && d[63] == 'B') || (d[49] == 'P' && d[56] == 'B');
  Budget bc = budgets(d, true, false), bt = budgets(d, true, true);
  f.budColour = bc.any; f.budTrapped = bt.any;
  f.pawnCap = pawnCapBudget(d, bt.wTot, bt.bTot);
  f.retro1 = -1;
  if (!f.adjK && !f.ntmChk && !f.tm3) f.retro1 = hasPossibleLastMove(pos) ? 0 : 1;
}

// First-match classification for the generator (the same rule set; budTrapped implies budColour).
// Returns 0 = survivor, else 1 + index of the first rule that fires.
enum { R_ADJK = 1, R_NTMCHK, R_TM3, R_BUD, R_CORNER, R_EPBAD, R_PAWNCAP, R_TROMPDBL, R_RETRO1, R_COUNT };
static const char* RULE_NAMES[] = {"survivor", "adjK", "ntmChk", "tm3", "budTrapped", "cornerB", "epBad", "pawnCap", "trompDbl", "retro1"};
static int classifyFast(const Pos& pos) {
  const char* d = pos.d;
  int wk = findSq(d, 'K'), bk = findSq(d, 'k');
  if (wk < 0 || bk < 0) die("king missing");
  if (cheb(wk, bk) <= 1) return R_ADJK;
  int ktm = pos.wtm ? wk : bk, kntm = pos.wtm ? bk : wk;
  if (isSquareAttacked(d, kntm, pos.wtm)) return R_NTMCHK;  // kings are not adjacent, so a king never attacks here
  Checker tm[16]; int nT = checksOn(d, ktm, tm);
  if (nT >= 3) return R_TM3;
  Budget bt = budgets(d, true, true);
  if (bt.any) return R_BUD;
  if ((d[14] == 'p' && d[7] == 'b') || (d[9] == 'p' && d[0] == 'b') || (d[54] == 'P' && d[63] == 'B') || (d[49] == 'P' && d[56] == 'B')) return R_CORNER;
  if (pos.ep != 0 && !hasStrictlyLegalEP(pos)) return R_EPBAD;
  if (pawnCapBudget(d, bt.wTot, bt.bTot)) return R_PAWNCAP;
  if (nT == 2) { TrompReason tr = trompResearch(pos); if (tr == T_DBLILL || tr == T_DBLKN) return R_TROMPDBL; }
  if (!hasPossibleLastMove(pos)) return R_RETRO1;
  return 0;
}

// ------------------------------------------------------------------------------------------------
// Sampler: xoshiro256** (Blackman & Vigna), seeded by splitmix64; chunk c starts after c jumps of 2^128.
// A rank is three outputs r0 (low), r1, r2 (high, masked to the bit length of N), accepted if < N.
// ------------------------------------------------------------------------------------------------
struct Xoshiro {
  uint64_t s[4];
  static uint64_t rotl(uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
  uint64_t next() {
    uint64_t r = rotl(s[1] * 5, 7) * 9, t = s[1] << 17;
    s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t; s[3] = rotl(s[3], 45);
    return r;
  }
  void seed(uint64_t x) {
    for (int i = 0; i < 4; i++) {
      uint64_t z = (x += 0x9e3779b97f4a7c15ULL);
      z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
      s[i] = z ^ (z >> 31);
    }
  }
  void jump() {
    static const uint64_t J[] = {0x180ec6d33cfd0abaULL, 0xd5a61266f0c9392cULL, 0xa9582618e03fc9aaULL, 0x39abdc4529b1661cULL};
    uint64_t t0 = 0, t1 = 0, t2 = 0, t3 = 0;
    for (int i = 0; i < 4; i++)
      for (int b = 0; b < 64; b++) {
        if (J[i] & ((uint64_t)1 << b)) { t0 ^= s[0]; t1 ^= s[1]; t2 ^= s[2]; t3 ^= s[3]; }
        next();
      }
    s[0] = t0; s[1] = t1; s[2] = t2; s[3] = t3;
  }
};
static int NBITS = 0;
static U drawRank(Xoshiro& g, uint64_t& rejections) {
  int topBits = NBITS - 128;
  uint64_t mask = topBits >= 64 ? ~0ULL : (((uint64_t)1 << topBits) - 1);
  for (;;) {
    U r; r.w[0] = g.next(); r.w[1] = g.next(); r.w[2] = g.next() & mask;
    if (ltU(r, TOTAL)) return r;
    rejections++;
  }
}
static Xoshiro chunkGen(uint64_t seed, uint64_t chunk) {
  Xoshiro g; g.seed(seed);
  for (uint64_t c = 0; c < chunk; c++) g.jump();
  return g;
}

// ------------------------------------------------------------------------------------------------
// Modes
// ------------------------------------------------------------------------------------------------
static double nowSec() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
static void setup() {
  double t0 = nowSec();
  initTables(); buildTables();
  NBITS = bitlen(TOTAL);
  fprintf(stderr, "tables built in %.1f s; N = %s (%d bits)\n", nowSec() - t0, toDec(TOTAL).c_str(), NBITS);
}

static int modeSize() {
  printf("N %s\nhalf %s\n", toDec(TOTAL).c_str(), toDec(HALF).c_str());
  for (int si = 0; si < 2; si++) for (int ci = 0; ci < 18; ci++) {
    const CaseData& c = STM[si].cases[ci];
    printf("stm %c fixwr %d fixbr %d ep %d size %s\n", si == 0 ? 'w' : 'b', c.fixwr, c.fixbr, c.ep, toDec(c.size).c_str());
  }
  return 0;
}
static int modeUnrank(const char* file) {
  FILE* f = fopen(file, "rb"); if (!f) die("cannot open ranks file");
  char line[512]; std::string out; out.reserve(1 << 20);
  while (fgets(line, sizeof line, f)) {
    if (line[0] == '\n' || line[0] == '\r' || line[0] == 0) continue;
    U r; if (!fromDec(line, r)) die("bad rank line");
    UR ur; unrankUR(r, ur); Pos p; toPosition(ur, p, nullptr);
    out += trompFEN(p); out += '\n';
    if (out.size() > (1 << 20)) { fwrite(out.data(), 1, out.size(), stdout); out.clear(); }
  }
  fwrite(out.data(), 1, out.size(), stdout);
  fclose(f); return 0;
}
static int modeFeatures(const char* file) {
  FILE* f = fopen(file, "rb"); if (!f) die("cannot open FEN file");
  char line[1024]; std::string out;
  out += "idx\tmult\ttromp\tadjK\tntmChk\tntmChkPN\tntmChkAdj\tntmChkFar\ttmChecks\ttm3\ttrompDbl\tepBad\tcornerB\tbudColour\tbudTrapped\tpawnCap\tretro1\n";
  long idx = 0; char buf[512];
  while (fgets(line, sizeof line, f)) {
    if (line[0] == '\n' || line[0] == '\r' || line[0] == 0) continue;
    char* tab = strchr(line, '\t'); if (tab) *tab = 0;
    Pos p; if (!readFEN(line, p)) die("bad FEN");
    Feat ft; features(p, ft);
    snprintf(buf, sizeof buf, "%ld\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n", idx, p.num1, TROMP_NAMES[ft.tr],
             ft.adjK, ft.ntmChk, ft.ntmChkPN, ft.ntmChkAdj, ft.ntmChkFar, ft.tmChecks, ft.tm3, ft.trompDbl, ft.epBad, ft.cornerB,
             ft.budColour, ft.budTrapped, ft.pawnCap, ft.retro1);
    out += buf; idx++;
    if (out.size() > (1 << 20)) { fwrite(out.data(), 1, out.size(), stdout); out.clear(); }
  }
  fwrite(out.data(), 1, out.size(), stdout);
  fclose(f); return 0;
}
static int modeMults(const char* file) {
  FILE* f = fopen(file, "rb"); if (!f) die("cannot open FEN file");
  char line[1024];
  while (fgets(line, sizeof line, f)) {
    if (line[0] == '\n' || line[0] == '\r' || line[0] == 0) continue;
    char* tab = strchr(line, '\t'); if (tab) *tab = 0;
    Pos p; if (!readFEN(line, p)) die("bad FEN");
    int pep; int mo = positionMinOpp(p, pep);
    uint64_t mf, mc; multiplicities(p.wtm, pep, mo, p.d, mf, mc);
    printf("%llu %llu\n", (unsigned long long)mf, (unsigned long long)mc);
  }
  fclose(f); return 0;
}
static int modeClassify(const char* file) {
  FILE* f = fopen(file, "rb"); if (!f) die("cannot open FEN file");
  char line[1024]; std::string out;
  while (fgets(line, sizeof line, f)) {
    if (line[0] == '\n' || line[0] == '\r' || line[0] == 0) continue;
    char* tab = strchr(line, '\t'); if (tab) *tab = 0;
    Pos p; if (!readFEN(line, p)) die("bad FEN");
    out += RULE_NAMES[classifyFast(p)]; out += '\n';
    if (out.size() > (1 << 20)) { fwrite(out.data(), 1, out.size(), stdout); out.clear(); }
  }
  fwrite(out.data(), 1, out.size(), stdout);
  fclose(f); return 0;
}
static int modeRanks(uint64_t seed, uint64_t chunk, uint64_t draws) {
  Xoshiro g = chunkGen(seed, chunk); uint64_t rej = 0;
  for (uint64_t i = 0; i < draws; i++) printf("%s\n", toDec(drawRank(g, rej)).c_str());
  fprintf(stderr, "rejections %llu\n", (unsigned long long)rej);
  return 0;
}

struct ChunkStats { uint64_t draws = 0, rejections = 0, byRule[R_COUNT] = {0}; double secs = 0; };

static bool fileExists(const std::string& p) { FILE* f = fopen(p.c_str(), "rb"); if (f) { fclose(f); return true; } return false; }

// One chunk: writes <out>/c<chunk>.surv.tsv (+ .fen) and .stats atomically (tmp + rename). Skips done chunks.
static void runChunk(uint64_t seed, uint64_t chunk, uint64_t draws, const std::string& outdir, bool allDraws) {
  char base[1024]; snprintf(base, sizeof base, "%s/c%06llu", outdir.c_str(), (unsigned long long)chunk);
  std::string statsPath = std::string(base) + ".stats";
  if (fileExists(statsPath)) return;
  double t0 = nowSec();
  Xoshiro g = chunkGen(seed, chunk);
  ChunkStats st;
  std::string tsv, fen, all;
  for (uint64_t i = 0; i < draws; i++) {
    U r = drawRank(g, st.rejections);
    UR ur; unrankUR(r, ur);
    Pos p; uint64_t mCpr = 0; toPosition(ur, p, &mCpr);
    int cls = classifyFast(p);
    st.byRule[cls]++; st.draws++;
    if (allDraws) { all += std::to_string(i) + "\t" + toDec(r) + "\t" + trompFEN(p) + "\t" + RULE_NAMES[cls] + "\n"; }
    if (cls == 0) {
      std::string f4 = fen4(p);
      tsv += std::to_string(i) + "\t" + toDec(r) + "\t" + f4 + "\t" + std::to_string(p.num1) + "\t" + std::to_string(mCpr) + "\n";
      fen += f4 + " 0 1\n";
    }
  }
  st.secs = nowSec() - t0;
  auto writeAtomic = [&](const std::string& path, const std::string& data) {
    std::string tmp = path + ".tmp";
    FILE* f = fopen(tmp.c_str(), "wb"); if (!f) die("cannot write output");
    if (fwrite(data.data(), 1, data.size(), f) != data.size()) die("short write");
    fclose(f);
    remove(path.c_str());
    if (rename(tmp.c_str(), path.c_str()) != 0) die("rename failed");
  };
  writeAtomic(std::string(base) + ".surv.tsv", tsv);
  writeAtomic(std::string(base) + ".surv.fen", fen);
  if (allDraws) writeAtomic(std::string(base) + ".all.tsv", all);
  std::string s;
  s += "seed " + std::to_string(seed) + "\nchunk " + std::to_string(chunk) + "\ndraws " + std::to_string(st.draws) +
       "\nrank_rejections " + std::to_string(st.rejections) + "\n";
  for (int k = 0; k < R_COUNT; k++) s += std::string("rule_") + RULE_NAMES[k] + " " + std::to_string(st.byRule[k]) + "\n";
  char tb[64]; snprintf(tb, sizeof tb, "seconds %.3f\n", st.secs); s += tb;
  writeAtomic(statsPath, s);  // written last: its presence marks the chunk as complete
}
static int modeGen(uint64_t seed, uint64_t chunk0, uint64_t nchunks, uint64_t draws, int threads, const std::string& outdir, bool all) {
  std::atomic<uint64_t> next(0);
  std::vector<std::thread> ts;
  for (int t = 0; t < threads; t++) ts.emplace_back([&]() {
    for (;;) {
      uint64_t k = next++;
      if (k >= nchunks) break;
      runChunk(seed, chunk0 + k, draws, outdir, all);
    }
  });
  for (auto& t : ts) t.join();
  return 0;
}
static int modeBench(uint64_t seed, uint64_t draws) {
  Xoshiro g = chunkGen(seed, 0); uint64_t rej = 0, surv = 0, byRule[R_COUNT] = {0};
  double t0 = nowSec(), tU = 0, tR = 0;
  for (uint64_t i = 0; i < draws; i++) {
    double a = nowSec();
    U r = drawRank(g, rej); UR ur; unrankUR(r, ur); Pos p; uint64_t mc; toPosition(ur, p, &mc);
    double b = nowSec();
    int c = classifyFast(p); byRule[c]++; if (!c) surv++;
    tR += nowSec() - b; tU += b - a;
  }
  double t = nowSec() - t0;
  printf("draws %llu secs %.3f per_draw_us %.2f (unrank %.2f, rules %.2f) draws_per_sec %.0f survivors %llu (%.4f)\n",
         (unsigned long long)draws, t, 1e6 * t / draws, 1e6 * tU / draws, 1e6 * tR / draws, draws / t, (unsigned long long)surv,
         (double)surv / draws);
  for (int k = 0; k < R_COUNT; k++) printf("  %s %llu\n", RULE_NAMES[k], (unsigned long long)byRule[k]);
  return 0;
}

int main(int argc, char** argv) {
  if (argc < 2) { fprintf(stderr, "usage: see header of cprgen.cpp\n"); return 1; }
  std::string m = argv[1];
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);  // LF line endings on every platform
#endif
  setup();
  if (m == "classify" && argc >= 3) return modeClassify(argv[2]);
  if (m == "size") return modeSize();
  if (m == "unrank" && argc >= 3) return modeUnrank(argv[2]);
  if (m == "features" && argc >= 3) return modeFeatures(argv[2]);
  if (m == "mults" && argc >= 3) return modeMults(argv[2]);
  if (m == "ranks" && argc >= 5) return modeRanks(strtoull(argv[2], 0, 10), strtoull(argv[3], 0, 10), strtoull(argv[4], 0, 10));
  if (m == "gen" && argc >= 8) {
    bool all = argc >= 9 && std::string(argv[8]) == "--all";
    return modeGen(strtoull(argv[2], 0, 10), strtoull(argv[3], 0, 10), strtoull(argv[4], 0, 10), strtoull(argv[5], 0, 10),
                   atoi(argv[6]), argv[7], all);
  }
  if (m == "bench" && argc >= 4) return modeBench(strtoull(argv[2], 0, 10), strtoull(argv[3], 0, 10));
  fprintf(stderr, "bad arguments\n"); return 1;
}
