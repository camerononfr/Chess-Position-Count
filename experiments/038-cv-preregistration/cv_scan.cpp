// Experiment 038: Production Pre-Registered Control-Variate Scanner (`cv_scan.cpp`).
// Frozen Model: C3_p0_3f_B2o17_4f (4 exact-mean CPR features from C31/C32/C35):
//   Z[0] = Z_U_pass_000  = w_BC * 1[case000 & !adjK & !localNTM & !ModeB_fail_le4]
//   Z[1] = Z_S1_pass_000 = Z[0] * K_far
//   Z[2] = Z_S2_pass_000 = Z[0] * C(K_far, 2)
//   Z[3] = Z_B2_o17      = w_BC * 1[!case000 & !adjK & !localNTM] * (1 - K_far + C(K_far, 2))
// where w_BC = m_{BC,cpr}(x) / m_{cpr}(x), evaluated on WTM-normalized 4-field FENs.
//
// Modes:
//   cv_scan.exe scan      --outdir <run_dir> --cv-chunks <out_dir> [--threads <T>]
//                         [--priority below_normal|normal] [--chunk-start <c0>] [--chunk-end <c1>]
//   cv_scan.exe scan-fens --fens <fen_file> --texel <texel_out> --out <out_json>
//                         [--priority below_normal|normal]
//   cv_scan.exe eval-fens --fens <fen_file> --out <out_tsv>
//                         [--priority below_normal|normal]
//
// Strictly READ-ONLY on <run_dir>. Resumable per chunk via atomic .tmp -> rename writes.
// Zero warnings under g++ -O3 -std=c++17 -Wall -Wextra -static.

#define NOMINMAX
#ifdef _WIN32
#include <windows.h>
#include <direct.h>
#include <fcntl.h>
#include <io.h>
#else
#include <sys/stat.h>
#endif

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <tuple>
#include <unordered_set>
#include <vector>

typedef unsigned __int128 u128;

static void die(const char* msg) {
  std::fprintf(stderr, "FATAL: %s\n", msg);
  std::fflush(stderr);
  std::exit(2);
}
static void dieStr(const std::string& msg) { die(msg.c_str()); }

static void ensureDir(const std::string& dir) {
  if (dir.empty()) return;
  std::string cur;
  for (size_t i = 0; i < dir.size(); ++i) {
    char c = dir[i];
    cur += c;
    if (c == '/' || c == '\\' || i + 1 == dir.size()) {
      if (cur.size() == 2 && cur[1] == ':') continue;
      if (cur.size() == 3 && cur[1] == ':' && (cur[2] == '/' || cur[2] == '\\')) continue;
#ifdef _WIN32
      _mkdir(cur.c_str());
#else
      mkdir(cur.c_str(), 0755);
#endif
    }
  }
}

static bool fileExists(const std::string& p) {
  FILE* f = std::fopen(p.c_str(), "rb");
  if (f) { std::fclose(f); return true; }
  return false;
}

static void writeAtomic(const std::string& path, const std::string& data) {
  std::string tmp = path + ".tmp";
  FILE* f = std::fopen(tmp.c_str(), "wb");
  if (!f) dieStr("cannot open for write: " + tmp);
  if (!data.empty() && std::fwrite(data.data(), 1, data.size(), f) != data.size()) {
    std::fclose(f);
    dieStr("short write: " + tmp);
  }
  if (std::fflush(f) != 0) { std::fclose(f); dieStr("fflush failed: " + tmp); }
  std::fclose(f);
#ifdef _WIN32
  if (!MoveFileExA(tmp.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
    std::remove(path.c_str());
    if (std::rename(tmp.c_str(), path.c_str()) != 0) dieStr("atomic rename failed: " + path);
  }
#else
  if (std::rename(tmp.c_str(), path.c_str()) != 0) dieStr("atomic rename failed: " + path);
#endif
}

// ------------------------------------------------------------------------------------------------
// 192-bit unsigned integers (exact match to experiments/016-native-generator/cprgen.cpp)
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

// ------------------------------------------------------------------------------------------------
// cpr tables & unranker (exact copy from cprgen.cpp)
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
  std::vector<std::array<int, 5>> armies;
};
static std::vector<ArmyStat> ARMY[3][2];

static void initTables() {
  FAC[0] = 1;
  for (int i = 1; i <= 20; i++) FAC[i] = FAC[i - 1] * (uint64_t)i;
  for (int n = 0; n <= 64; n++) {
    FPT[n][0] = uv(1);
    for (int k = 0; k < 32; k++) FPT[n][k + 1] = (n - k > 0) ? mulS(FPT[n][k], (uint64_t)(n - k)) : uz();
  }
  std::memset(MOPPS, 0, sizeof MOPPS);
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
                uint64_t rf = FAC[k] * FAC[q] * FAC[r] * FAC[b] * FAC[n];
                auto key = std::make_tuple(tot, p, proms, fp);
                auto it = idx.find(key);
                std::array<int, 5> pcs = {k, q, r, b, n};
                if (it == idx.end()) {
                  ArmyStat a; a.tot = tot; a.wpcs = k + q + r + b + n; a.p = p; a.proms = proms; a.fp = fp; a.realFac = rf;
                  a.armies.push_back(pcs);
                  idx[key] = (int)list.size(); list.push_back(a);
                } else {
                  list[it->second].armies.push_back(pcs);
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

struct Pair { int b, w; };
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
      if (ep == 0 && si == 1) {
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

static const char EMPTY = '.', PAWN_FREE = ',', EP_SYM = ':';
static const char* PIECE_SYMBOLS = "KQRBNkqrbn";

struct Pos {
  char d[64];
  bool wtm;
  int castle;   // bit0 q, bit1 k, bit2 Q, bit3 K
  int ep;       // 0 = none, else row*8+file (row 0 = rank 8)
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

struct FileOpps { Pair pr[3]; int n; };
static void mkOpps(const char* d, FileOpps* fo) {
  for (int f = 0; f < 8; f++) {
    char ch[6]; int sq[6], k = 0;
    for (int co = 8 + f; co <= 48 + f; co += 8) if (d[co] == 'p' || d[co] == 'P') { ch[k] = d[co]; sq[k] = co; k++; }
    fo[f].n = 0;
    for (int i = 0; i + 1 < k; i++) if (ch[i] == 'p' && ch[i + 1] == 'P') fo[f].pr[fo[f].n++] = {sq[i], sq[i + 1]};
  }
}
static uint64_t countLists(const int* nopt, int mo, int start) {
  if (mo == 0) return 1;
  if (start >= 8) return 0;
  return countLists(nopt, mo, start + 1) + (uint64_t)nopt[start] * countLists(nopt, mo - 1, start + 1);
}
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
  static const int ksq[4] = {4, 4, 60, 60}; static const char kch[4] = {'k', 'k', 'K', 'K'};
  static const int rsq[4] = {0, 7, 56, 63}; static const char rch[4] = {'r', 'r', 'R', 'R'};
  for (int b = 0; b < 4; b++) if ((ur.castleMap >> b) & 1) d[ksq[b]] = kch[b];
  for (int b = 0; b < 4; b++) if ((ur.castleMap >> b) & 1) d[rsq[b]] = rch[b];
  if (ur.fixp == 1) {
    d[ur.wEP] = 'P'; d[ur.bEP] = 'p';
    int c = ur.wtm ? ur.bEP - 16 : ur.wEP + 8;
    d[c] = EP_SYM; d[c + 8] = EP_SYM;
  }
  for (int i = 0; i < ur.nOpp; i++) {
    d[ur.opp[i].b] = 'p'; d[ur.opp[i].w] = 'P';
    for (int sq = ur.opp[i].b + 8; sq <= ur.opp[i].w - 8; sq += 8) d[sq] = PAWN_FREE;
  }
  int pi = 0;
  for (int sq = 8; sq <= 55; sq++) if (d[sq] == EMPTY) { if (pi >= ur.nPawnStr) die("pawnString short"); d[sq] = ur.pawnStr[pi++]; }
  if (pi != ur.nPawnStr) die("pawnString length");
  pi = 0;
  for (int sq = 0; sq < 64; sq++) if (d[sq] == EMPTY || d[sq] == PAWN_FREE) { if (pi >= ur.nPieceStr) die("pieceString short"); d[sq] = ur.pieceStr[pi++]; }
  if (pi != ur.nPieceStr) die("pieceString length");
  int ep = ur.fixp == 0 ? 0 : ur.wtm ? ur.bEP - 8 : ur.wEP + 8;
  if (ur.fixp == 1) { d[ep] = EMPTY; d[ur.wtm ? ep - 8 : ep + 8] = EMPTY; }
  for (int i = 0; i < 64; i++) if (d[i] == EP_SYM || d[i] == PAWN_FREE) die("leftover symbol");
  std::memcpy(pos.d, d, 64);
  pos.wtm = ur.wtm; pos.castle = ur.castleMap; pos.ep = ep;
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
  if (mCprOut) {
    uint64_t mf; multiplicities(ur.wtm, pep, ur.minOpp, d, mf, *mCprOut);
    if (mf != (uint64_t)pos.num1) die("m_full mismatch");
  }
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

// ------------------------------------------------------------------------------------------------
// cprgen classifyFast (exact copy for independent survivor-stream verification)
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
  int cnt[128], dc[128]; std::memset(cnt, 0, sizeof cnt); std::memset(dc, 0, sizeof dc);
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
static int minDistPair(const char* s) {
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
  if (std::abs(xk - xn) <= 1 && std::abs(yk - yn) <= 1) return T_ADJ;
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
    int taxi = std::abs(x0) + std::abs(y0) + std::abs(x1) + std::abs(y1);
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
    char t[64]; std::memcpy(t, d, 64);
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
  bool locked[64]; std::memset(locked, 0, sizeof locked);
  if (cM & 8) { locked[60] = locked[63] = true; }
  if (cM & 4) { locked[60] = locked[56] = true; }
  if (cM & 2) { locked[4] = locked[7] = true; }
  if (cM & 1) { locked[4] = locked[0] = true; }
  auto validPred = [&](const char* pred) { return !isSquareAttacked(pred, stmKing, lastWhite); };
  if (pos.ep != 0) {
    int ep = pos.ep, toSq = wtm ? ep + 8 : ep - 8, fromSq = wtm ? ep - 8 : ep + 8;
    char moved = lastWhite ? 'P' : 'p';
    if (d[toSq] != moved || d[ep] != EMPTY || d[fromSq] != EMPTY) return false;
    char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[fromSq] = moved;
    return validPred(pred);
  }
  char dummy = wtm ? 'N' : 'n';
  auto tryUnmove = [&](int fromSq, int toSq, char pc) {
    if (locked[fromSq]) return false;
    char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[fromSq] = pc;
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
        char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[qFrom] = myPawn;
        if (validPred(pred)) return true;
      }
      if (canUncapture) for (int df = -1; df <= 1; df += 2) {
        int fx = tx + df; if (fx < 0 || fx > 7) continue;
        int cFrom = prePromRow * 8 + fx;
        if (d[cFrom] == EMPTY && !locked[cFrom]) {
          char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = dummy; pred[cFrom] = myPawn;
          if (validPred(pred)) return true;
        }
      }
    }
    if (type == 'p') {
      int fy1 = ty + back;
      if (fy1 >= 1 && fy1 <= 6) {
        int from1 = fy1 * 8 + tx;
        if (d[from1] == EMPTY && !locked[from1]) {
          char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[from1] = myPawn;
          if (validPred(pred)) return true;
        }
      }
      int dblToRow = lastWhite ? 4 : 3;
      if (ty == dblToRow) {
        int mid = (ty + back) * 8 + tx, orig = (ty + 2 * back) * 8 + tx;
        if (d[mid] == EMPTY && d[orig] == EMPTY && !locked[orig]) {
          char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = EMPTY; pred[orig] = myPawn;
          if (validPred(pred)) return true;
        }
      }
      if (canUncapture && fy1 >= 1 && fy1 <= 6) for (int df = -1; df <= 1; df += 2) {
        int fx = tx + df; if (fx < 0 || fx > 7) continue;
        int fromC = fy1 * 8 + fx;
        if (d[fromC] == EMPTY && !locked[fromC]) {
          char pred[64]; std::memcpy(pred, d, 64); pred[toSq] = dummy; pred[fromC] = myPawn;
          if (validPred(pred)) return true;
          int epCapRow = lastWhite ? 2 : 5;
          if (canUncapturePawn && ty == epCapRow) {
            int capPawnSq = (ty + back) * 8 + tx;
            if (d[capPawnSq] == EMPTY) {
              char pe[64]; std::memcpy(pe, d, 64); pe[toSq] = EMPTY; pe[fromC] = myPawn; pe[capPawnSq] = wtm ? 'P' : 'p';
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
        char pred[64]; std::memcpy(pred, d, 64);
        pred[home * 8 + 6] = EMPTY; pred[home * 8 + 5] = EMPTY; pred[home * 8 + 4] = ch; pred[home * 8 + 7] = myRook;
        if (validPred(pred) && !isSquareAttacked(pred, home * 8 + 4, wtm) && !isSquareAttacked(pred, home * 8 + 5, wtm) &&
            !isSquareAttacked(pred, home * 8 + 6, wtm)) return true;
      }
      if (ty == home && tx == 2 && d[home * 8 + 3] == myRook && d[home * 8 + 4] == EMPTY && d[home * 8 + 0] == EMPTY &&
          d[home * 8 + 1] == EMPTY) {
        char pred[64]; std::memcpy(pred, d, 64);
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
        int dd = std::abs(s - file[i]); if (dd > maxDist[i]) continue;
        int nm = mask | (1 << s); if (cur + dd < nx[nm]) nx[nm] = cur + dd;
      }
    }
    std::memcpy(dp, nx, sizeof dp);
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
static inline int cheb(int a, int b) { return std::max(std::abs(a % 8 - b % 8), std::abs(a / 8 - b / 8)); }

enum { R_ADJK = 1, R_NTMCHK, R_TM3, R_BUD, R_CORNER, R_EPBAD, R_PAWNCAP, R_TROMPDBL, R_RETRO1, R_COUNT };
static int classifyFast(const Pos& pos) {
  const char* d = pos.d;
  int wk = findSq(d, 'K'), bk = findSq(d, 'k');
  if (wk < 0 || bk < 0) die("king missing");
  if (cheb(wk, bk) <= 1) return R_ADJK;
  int ktm = pos.wtm ? wk : bk, kntm = pos.wtm ? bk : wk;
  if (isSquareAttacked(d, kntm, pos.wtm)) return R_NTMCHK;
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
// xoshiro256** sampler (exact copy from cprgen.cpp)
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
// Frozen 4-feature Control-Variate Evaluator (C3_p0_3f_B2o17_4f)
// ------------------------------------------------------------------------------------------------
static constexpr int NF = 4;
static const char* MODEL_ID = "C3_p0_3f_B2o17_4f";
static const char* FNAMES[NF] = {
  "Z_U_pass_000", "Z_S1_pass_000", "Z_S2_pass_000", "Z_B2_o17"
};

static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }
static inline char swap_case(char c) {
  if (c >= 'A' && c <= 'Z') return (char)(c - 'A' + 'a');
  if (c >= 'a' && c <= 'z') return (char)(c - 'a' + 'A');
  return c;
}

struct WtmBoard {
  char b[64];
  int cstl = 0;  // 1=K, 2=Q, 4=k, 8=q
  int ep_f = -1;
  int ep_r = -1;
  int num1 = 0;
};

static void posToWtmBoard(const Pos& p, WtmBoard& wb) {
  wb.num1 = p.num1;
  if (p.wtm) {
    for (int r = 1; r <= 8; ++r)
      for (int f = 0; f < 8; ++f) wb.b[sq_of(f, r)] = p.d[(8 - r) * 8 + f];
    wb.cstl = (((p.castle >> 3) & 1) << 0) | (((p.castle >> 2) & 1) << 1) |
              (((p.castle >> 1) & 1) << 2) | ((p.castle & 1) << 3);
    wb.ep_f = p.ep ? (p.ep % 8) : -1;
    wb.ep_r = p.ep ? (8 - p.ep / 8) : -1;
  } else {
    for (int r = 1; r <= 8; ++r)
      for (int f = 0; f < 8; ++f) wb.b[sq_of(f, 9 - r)] = swap_case(p.d[(8 - r) * 8 + f]);
    wb.cstl = (((p.castle >> 1) & 1) << 0) | ((p.castle & 1) << 1) |
              (((p.castle >> 3) & 1) << 2) | (((p.castle >> 2) & 1) << 3);
    wb.ep_f = p.ep ? (p.ep % 8) : -1;
    wb.ep_r = p.ep ? (p.ep / 8 + 1) : -1;
  }
}

static bool parseFenToWtm(const std::string& raw, WtmBoard& wb, std::string* fen4_out = nullptr) {
  std::istringstream iss(raw);
  std::string bd, s, cs, ep, f5, f6;
  if (!(iss >> bd >> s >> cs >> ep)) return false;
  int n1 = 0;
  if (iss >> f5 >> f6) n1 = std::atoi(f6.c_str());
  if (fen4_out) *fen4_out = bd + " " + s + " " + cs + " " + ep;
  Pos p;
  std::memset(p.d, '.', 64);
  int idx = 0;
  for (char c : bd) {
    if (c == '/') continue;
    if (c >= '1' && c <= '8') idx += (c - '0');
    else { if (idx >= 64) return false; p.d[idx++] = c; }
  }
  if (idx != 64) return false;
  p.wtm = (s == "w");
  p.castle = 0;
  if (cs != "-") {
    for (char c : cs) {
      if (c == 'q') p.castle |= 1;
      else if (c == 'k') p.castle |= 2;
      else if (c == 'Q') p.castle |= 4;
      else if (c == 'K') p.castle |= 8;
      else return false;
    }
  }
  p.ep = 0;
  if (ep != "-") p.ep = (8 - (ep[1] - '0')) * 8 + (ep[0] - 'a');
  p.num0 = 0; p.num1 = n1;
  posToWtmBoard(p, wb);
  return true;
}

static int64_t calc_mult_wtm(const WtmBoard& p, bool colour_rule, bool head_tables) {
  int fixwr = ((p.cstl & 1) ? 1 : 0) + ((p.cstl & 2) ? 1 : 0);
  int fixbr = ((p.cstl & 4) ? 1 : 0) + ((p.cstl & 8) ? 1 : 0);
  int fixp = (p.ep_f >= 0) ? 1 : 0;

  int wP = -fixp, bP = -fixp;
  int wQ = 0, wR = -fixwr, wLB = 0, wDB = 0, wN = 0;
  int bQ = 0, bR = -fixbr, bLB = 0, bDB = 0, bN = 0;
  for (int r = 1; r <= 8; ++r) {
    for (int f = 0; f < 8; ++f) {
      char ch = p.b[sq_of(f, r)];
      if (ch == '.') continue;
      bool lt = is_light_fr(f, r);
      switch (ch) {
        case 'P': wP++; break; case 'p': bP++; break;
        case 'Q': wQ++; break; case 'q': bQ++; break;
        case 'R': wR++; break; case 'r': bR++; break;
        case 'N': wN++; break; case 'n': bN++; break;
        case 'B': if (lt) wLB++; else wDB++; break;
        case 'b': if (lt) bLB++; else bDB++; break;
        default: break;
      }
    }
  }
  int wb = wLB + wDB, bb = bLB + bDB;
  int wbp = colour_rule ? (std::max(0, wLB - 1) + std::max(0, wDB - 1)) : std::max(0, wb - 2);
  int bbp = colour_rule ? (std::max(0, bLB - 1) + std::max(0, bDB - 1)) : std::max(0, bb - 2);
  int wproms = std::max(0, wQ - 1) + std::max(0, wR - (2 - fixwr)) + wbp + std::max(0, wN - 2);
  int bproms = std::max(0, bQ - 1) + std::max(0, bR - (2 - fixbr)) + bbp + std::max(0, bN - 2);
  int np = 8 - fixp;
  if (wP < 0 || bP < 0 || wR < 0 || bR < 0) return 0;
  if (wP + wproms > np || bP + bproms > np) return 0;

  int wtot = fixp + fixwr + wP + 1 + wQ + wR + wb + wN;
  int btot = fixp + fixbr + bP + 1 + bQ + bR + bb + bN;
  int caps = 32 - wtot - btot;
  int maxuwp = (np - bP - bproms) + caps - wproms;
  int maxubp = (np - wP - wproms) + caps - bproms;
  if (maxuwp < 0 || maxubp < 0) return 0;
  int minOpp = std::max(0, fixp + wP - maxuwp);

  struct OPair { int wr, br; };
  OPair fp[8][3];
  int fn[8]{};
  for (int f = 0; f < 8; ++f) {
    int last_w = -1;
    for (int r = 2; r <= 7; ++r) {
      char ch = p.b[sq_of(f, r)];
      if (ch == 'P') last_w = r;
      else if (ch == 'p') {
        if (last_w != -1) { fp[f][fn[f]++] = {last_w, r}; last_w = -1; }
      }
    }
  }
  auto poly_coeff = [&](const int cnts[8], int k) -> int64_t {
    if (k < 0 || k > 8) return 0;
    int64_t dp[9]{};
    dp[0] = 1;
    for (int f = 0; f < 8; ++f) {
      int c = cnts[f];
      if (c == 0) continue;
      for (int j = 8; j >= 1; --j) dp[j] += dp[j - 1] * c;
    }
    return dp[k];
  };
  if (fixp == 0) return poly_coeff(fn, minOpp);

  int bf = p.ep_f;
  if (p.ep_r != 6 || p.b[sq_of(bf, 5)] != 'p' || p.b[sq_of(bf, 6)] != '.' || p.b[sq_of(bf, 7)] != '.') return 0;
  int64_t total = 0;
  for (int df : {-1, 1}) {
    int wf = bf + df;
    if (wf < 0 || wf > 7 || p.b[sq_of(wf, 5)] != 'P') continue;
    int cnts[8];
    for (int f = 0; f < 8; ++f) {
      if (head_tables || (f != wf && f != bf)) cnts[f] = fn[f];
      else if (f == wf) { int c = 0; for (int i = 0; i < fn[f]; ++i) if (fp[f][i].wr == 5) c++; cnts[f] = c; }
      else { int c = 0; for (int i = 0; i < fn[f]; ++i) if (fp[f][i].br == 5) c++; cnts[f] = c; }
    }
    total += poly_coeff(cnts, minOpp);
  }
  return total;
}

static uint8_t classify_col(const char* s, int len) {
  auto eq = [&](const char* t) { return (int)std::strlen(t) == len && std::memcmp(s, t, len) == 0; };
  uint8_t m = 0;
  if (eq("WB")) m |= 1;
  if (eq("") || eq("W")) m |= 2;
  if (eq("") || eq("B")) m |= 4;
  if (eq("") || eq("W") || eq("WB") || eq("WW") || eq("WWB") || eq("WBW")) m |= 8;
  if (eq("") || eq("B") || eq("WB") || eq("BB") || eq("WBB") || eq("BWB")) m |= 16;
  return m;
}
static bool modeB_fail(const uint8_t role[8], int maxW, int maxB) {
  int dp[9][17];
  for (int i = 0; i <= 8; ++i) for (int w = 0; w <= 16; ++w) dp[i][w] = 99;
  dp[0][0] = 0;
  for (int L = 0; L < 8; ++L) {
    for (int wu = 0; wu <= maxW; ++wu) {
      int bu = dp[L][wu];
      if (bu > maxB) continue;
      if (role[L] & 1) dp[L + 1][wu] = std::min(dp[L + 1][wu], bu);
      if ((role[L] & 2) && bu + 1 <= maxB) dp[L + 1][wu] = std::min(dp[L + 1][wu], bu + 1);
      if ((role[L] & 4) && wu + 1 <= maxW) dp[L + 1][wu + 1] = std::min(dp[L + 1][wu + 1], bu);
      if (L + 1 < 8) {
        bool k1b = ((role[L] & 4) && (role[L + 1] & 8)) || ((role[L + 1] & 4) && (role[L] & 8));
        bool k1w = ((role[L] & 2) && (role[L + 1] & 16)) || ((role[L + 1] & 2) && (role[L] & 16));
        if (k1b && bu + 1 <= maxB) dp[L + 2][wu] = std::min(dp[L + 2][wu], bu + 1);
        if (k1w && wu + 1 <= maxW) dp[L + 2][wu + 1] = std::min(dp[L + 2][wu + 1], bu);
      }
      for (int R = L + 1; R < 8; ++R) {
        int len = R - L + 1;
        int minK = (len == 2) ? 2 : (len - 1);
        for (int dw = 0; dw <= minK && wu + dw <= maxW; ++dw) {
          int db = minK - dw;
          if (bu + db <= maxB) dp[R + 1][wu + dw] = std::min(dp[R + 1][wu + dw], bu + db);
        }
      }
    }
  }
  for (int wu = 0; wu <= maxW; ++wu) if (dp[8][wu] <= maxB) return false;
  return true;
}

// Fast 4-feature evaluator: short-circuits on adjK / localNTM BEFORE calc_mult_wtm(bc)!
// When known_m_cpr > 0 (during cprgen stream replay), skips recomputing m_tc on the ~77% zero draws,
// and verifies calc_mult_wtm(false, false) == known_m_cpr whenever !adjK && !localNTM.
static bool eval_cv4(const WtmBoard& pw, int64_t known_m_cpr, bool verify_m_cpr,
                     double z[NF], int64_t& m_tc_out, int64_t& m_bc_out) {
  z[0] = z[1] = z[2] = z[3] = 0.0;
  m_tc_out = known_m_cpr;
  m_bc_out = 0;

  const char* b = pw.b;
  int wkf = -1, wkr = -1, bkf = -1, bkr = -1, wTot = 0, bTot = 0;
  char col[8][6]{};
  int clen[8]{};
  for (int fl = 0; fl < 8; ++fl)
    for (int r = 1; r <= 8; ++r) {
      char c = b[sq_of(fl, r)];
      if (c == '.') continue;
      if (c == 'K') { wkf = fl; wkr = r; wTot++; }
      else if (c == 'k') { bkf = fl; bkr = r; bTot++; }
      else if (c >= 'A' && c <= 'Z') { wTot++; if (c == 'P') col[fl][clen[fl]++] = 'W'; }
      else if (c >= 'a' && c <= 'z') { bTot++; if (c == 'p') col[fl][clen[fl]++] = 'B'; }
    }
  if (wkf < 0 || bkf < 0) die("king missing in eval_cv4");
  if (std::max(std::abs(wkf - bkf), std::abs(wkr - bkr)) <= 1) return true;

  if (bkr >= 3) {
    if (bkf > 0 && b[sq_of(bkf - 1, bkr - 1)] == 'P') return true;
    if (bkf < 7 && b[sq_of(bkf + 1, bkr - 1)] == 'P') return true;
  }
  static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
  static const int OR[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
  static const int DI[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};
  for (auto& d : KN) {
    int fl = bkf + d[0], r = bkr + d[1];
    if (fl >= 0 && fl < 8 && r >= 1 && r <= 8 && b[sq_of(fl, r)] == 'N') return true;
  }
  int far_rays = 0;
  for (auto& d : OR) {
    for (int k = 1;; ++k) {
      int fl = bkf + k * d[0], r = bkr + k * d[1];
      if (fl < 0 || fl > 7 || r < 1 || r > 8) break;
      char c = b[sq_of(fl, r)];
      if (c != '.') {
        if (c == 'Q' || c == 'R') { if (k == 1) return true; far_rays++; }
        break;
      }
    }
  }
  for (auto& d : DI) {
    for (int k = 1;; ++k) {
      int fl = bkf + k * d[0], r = bkr + k * d[1];
      if (fl < 0 || fl > 7 || r < 1 || r > 8) break;
      char c = b[sq_of(fl, r)];
      if (c != '.') {
        if (c == 'Q' || c == 'B') { if (k == 1) return true; far_rays++; }
        break;
      }
    }
  }

  // Passed adjK & localNTM: now check Mode B on case 000 BEFORE computing m_bc if possible!
  bool is000 = (pw.cstl == 0 && pw.ep_f < 0);
  if (is000) {
    int wM = 16 - wTot, bM = 16 - bTot;
    if (wM + bM <= 4) {
      uint8_t role[8];
      for (int fl = 0; fl < 8; ++fl) role[fl] = classify_col(col[fl], clen[fl]);
      if (modeB_fail(role, wM, bM)) return true;
    }
  }

  int64_t m_tc = (known_m_cpr > 0 && !verify_m_cpr) ? known_m_cpr : calc_mult_wtm(pw, false, false);
  m_tc_out = m_tc;
  if (verify_m_cpr && known_m_cpr > 0 && m_tc != known_m_cpr) return false;
  if (m_tc <= 0) return true;
  int64_t m_bc = calc_mult_wtm(pw, true, false);
  m_bc_out = m_bc;
  if (m_bc <= 0) return true;

  double wbc = (double)m_bc / (double)m_tc;
  double s1 = (double)far_rays;
  double s2 = 0.5 * (double)far_rays * (double)(far_rays - 1);
  if (is000) {
    z[0] = wbc;
    z[1] = wbc * s1;
    z[2] = wbc * s2;
  } else {
    z[3] = wbc * (1.0 - s1 + s2);
  }
  return true;
}

// Neumaier compensated long-double summation
struct KSum {
  long double s = 0.0L, c = 0.0L;
  inline void add(long double x) {
    long double t = s + x;
    if (std::fabsl(s) >= std::fabsl(x)) c += (s - t) + x;
    else c += (x - t) + s;
    s = t;
  }
  inline double val() const { return (double)(s + c); }
};

struct ChunkAcc {
  uint64_t draws = 0, survivors = 0, candidates = 0, rank_rejections = 0, m_cpr_mismatches = 0;
  KSum sum_z[NF];
  KSum sum_zz[NF][NF];
  KSum sum_zw1[NF];
  KSum sum_w1, sum_w1_sq;
  inline void add(const double z[NF], double w1) {
    draws++;
    if (w1 != 0.0) {
      sum_w1.add(w1);
      sum_w1_sq.add(w1 * w1);
    }
    if (z[0] != 0.0) {
      long double z0 = z[0], z1 = z[1], z2 = z[2];
      sum_z[0].add(z0);
      sum_zz[0][0].add(z0 * z0);
      if (w1 != 0.0) sum_zw1[0].add(z0 * (long double)w1);
      if (z1 != 0.0L) {
        sum_z[1].add(z1);
        sum_zz[0][1].add(z0 * z1);
        sum_zz[1][1].add(z1 * z1);
        if (w1 != 0.0) sum_zw1[1].add(z1 * (long double)w1);
      }
      if (z2 != 0.0L) {
        sum_z[2].add(z2);
        sum_zz[0][2].add(z0 * z2);
        sum_zz[1][2].add(z1 * z2);
        sum_zz[2][2].add(z2 * z2);
        if (w1 != 0.0) sum_zw1[2].add(z2 * (long double)w1);
      }
    } else if (z[3] != 0.0) {
      long double z3 = z[3];
      sum_z[3].add(z3);
      sum_zz[3][3].add(z3 * z3);
      if (w1 != 0.0) sum_zw1[3].add(z3 * (long double)w1);
    }
  }
  void mirror() {
    for (int i = 0; i < NF; ++i)
      for (int j = 0; j < i; ++j) sum_zz[i][j] = sum_zz[j][i];
  }
};

static std::string formatChunkJson(uint64_t seed, int chunk_id, const ChunkAcc& acc, double secs) {
  std::ostringstream os;
  char buf[128];
  os << "{\n";
  os << "  \"schema_version\": \"1.0\",\n";
  os << "  \"model_id\": \"" << MODEL_ID << "\",\n";
  os << "  \"seed\": " << seed << ",\n";
  os << "  \"chunk\": " << chunk_id << ",\n";
  os << "  \"draws\": " << acc.draws << ",\n";
  os << "  \"rank_rejections\": " << acc.rank_rejections << ",\n";
  os << "  \"survivors\": " << acc.survivors << ",\n";
  os << "  \"candidates\": " << acc.candidates << ",\n";
  os << "  \"m_cpr_mismatches\": " << acc.m_cpr_mismatches << ",\n";
  os << "  \"feature_names\": [";
  for (int i = 0; i < NF; ++i) os << (i ? ", " : "") << "\"" << FNAMES[i] << "\"";
  os << "],\n";
  std::snprintf(buf, sizeof buf, "%.17g", acc.sum_w1.val());
  os << "  \"sum_w1\": " << buf << ",\n";
  std::snprintf(buf, sizeof buf, "%.17g", acc.sum_w1_sq.val());
  os << "  \"sum_w1_sq\": " << buf << ",\n";
  os << "  \"sum_z\": [";
  for (int i = 0; i < NF; ++i) {
    std::snprintf(buf, sizeof buf, "%.17g", acc.sum_z[i].val());
    os << (i ? ", " : "") << buf;
  }
  os << "],\n  \"sum_zw1\": [";
  for (int i = 0; i < NF; ++i) {
    std::snprintf(buf, sizeof buf, "%.17g", acc.sum_zw1[i].val());
    os << (i ? ", " : "") << buf;
  }
  os << "],\n  \"sum_zz\": [\n";
  for (int i = 0; i < NF; ++i) {
    os << "    [";
    for (int j = 0; j < NF; ++j) {
      std::snprintf(buf, sizeof buf, "%.17g", acc.sum_zz[i][j].val());
      os << (j ? ", " : "") << buf;
    }
    os << "]" << (i + 1 < NF ? "," : "") << "\n";
  }
  std::snprintf(buf, sizeof buf, "%.3f", secs);
  os << "  ],\n  \"seconds\": " << buf << "\n}\n";
  return os.str();
}

// Simple JSON uint64 field extractor for config.json (keys: seed, n_chunks, draws_per_chunk)
static uint64_t parseJsonUint(const std::string& content, const std::string& key) {
  std::string pat = "\"" + key + "\"";
  size_t pos = content.find(pat);
  if (pos == std::string::npos) dieStr("config.json missing key: " + key);
  pos = content.find(':', pos + pat.size());
  if (pos == std::string::npos) dieStr("config.json malformed around: " + key);
  pos++;
  while (pos < content.size() && (content[pos] == ' ' || content[pos] == '\t' || content[pos] == '\n' || content[pos] == '\r')) pos++;
  if (pos >= content.size() || content[pos] < '0' || content[pos] > '9') dieStr("config.json non-integer value for: " + key);
  return std::strtoull(content.c_str() + pos, nullptr, 10);
}

struct SurvRow { uint64_t draw; std::string fen4; uint64_t m_full, m_cpr; };
struct S1Row { std::string fen4; bool is_cand; };

static int modeScan(const std::string& outdir, const std::string& cv_dir,
                    int threads, int c_start, int c_end) {
  auto t0 = std::chrono::steady_clock::now();
  std::string cfg_path = outdir + "/config.json";
  std::ifstream cf(cfg_path);
  if (!cf.is_open()) dieStr("cannot open " + cfg_path);
  std::ostringstream ss;
  ss << cf.rdbuf();
  std::string cfg_txt = ss.str();

  uint64_t seed = parseJsonUint(cfg_txt, "seed");
  int n_chunks = (int)parseJsonUint(cfg_txt, "n_chunks");
  uint64_t draws_per_chunk = parseJsonUint(cfg_txt, "draws_per_chunk");
  if (c_start < 0) c_start = 0;
  if (c_end < 0 || c_end > n_chunks) c_end = n_chunks;
  if (c_start >= c_end) die("empty chunk range");
  if (threads < 1) threads = 1;
  ensureDir(cv_dir);

  initTables();
  buildTables();
  NBITS = bitlen(TOTAL);

  std::vector<int> todo;
  int skipped = 0;
  for (int c = c_start; c < c_end; ++c) {
    char cbuf[32];
    std::snprintf(cbuf, sizeof cbuf, "c%06d.cv.json", c);
    if (fileExists(cv_dir + "/" + cbuf)) skipped++;
    else todo.push_back(c);
  }
  std::printf("cv_scan: model=%s seed=%llu range=[%d,%d) draws/chunk=%llu threads=%d todo=%zu skipped=%d\n",
              MODEL_ID, (unsigned long long)seed, c_start, c_end, (unsigned long long)draws_per_chunk,
              threads, todo.size(), skipped);
  std::fflush(stdout);

  std::atomic<size_t> next_idx(0);
  std::atomic<size_t> done_cnt(0);
  std::mutex log_mu;

  auto worker = [&]() {
    for (;;) {
      size_t ti = next_idx++;
      if (ti >= todo.size()) break;
      int c = todo[ti];
      auto tc0 = std::chrono::steady_clock::now();
      char cbuf[32];
      std::snprintf(cbuf, sizeof cbuf, "c%06d", c);
      std::string surv_path = outdir + "/gen/" + cbuf + ".surv.tsv";
      std::string s1_path = outdir + "/s1/" + cbuf + ".s1.txt";
      std::string out_path = cv_dir + "/" + cbuf + ".cv.json";

      std::vector<SurvRow> surv;
      {
        std::ifstream sf(surv_path);
        if (!sf.is_open()) dieStr("cannot open " + surv_path);
        std::string line;
        while (std::getline(sf, line)) {
          if (line.empty()) continue;
          if (line.back() == '\r') line.pop_back();
          size_t t1 = line.find('\t');
          size_t t2 = line.find('\t', t1 + 1);
          size_t t3 = line.find('\t', t2 + 1);
          size_t t4 = line.find('\t', t3 + 1);
          if (t4 == std::string::npos) dieStr("bad surv.tsv line in " + surv_path);
          SurvRow r;
          r.draw = std::strtoull(line.c_str(), nullptr, 10);
          r.fen4 = line.substr(t2 + 1, t3 - t2 - 1);
          r.m_full = std::strtoull(line.c_str() + t3 + 1, nullptr, 10);
          r.m_cpr = std::strtoull(line.c_str() + t4 + 1, nullptr, 10);
          surv.push_back(std::move(r));
        }
      }
      std::vector<S1Row> s1;
      {
        std::ifstream f1(s1_path);
        if (!f1.is_open()) dieStr("cannot open " + s1_path);
        std::string line;
        while (std::getline(f1, line)) {
          if (line.empty()) continue;
          std::istringstream iss(line);
          std::string a, b, cs, ep, f5, f6, st;
          if (!(iss >> a >> b >> cs >> ep >> f5 >> f6 >> st)) dieStr("bad s1.txt line in " + s1_path);
          S1Row r;
          r.fen4 = a + " " + b + " " + cs + " " + ep;
          if (st == "unknown:" || st == "legal:") r.is_cand = true;
          else if (st == "illegal:") r.is_cand = false;
          else dieStr("unexpected s1 status in " + s1_path + ": " + st);
          s1.push_back(std::move(r));
        }
      }
      if (surv.size() != s1.size()) dieStr("surv.tsv vs s1.txt count mismatch on " + std::string(cbuf));
      for (size_t k = 0; k < surv.size(); ++k) {
        if (surv[k].fen4 != s1[k].fen4) dieStr("surv.tsv vs s1.txt FEN mismatch on " + std::string(cbuf));
      }

      Xoshiro g = chunkGen(seed, (uint64_t)c);
      ChunkAcc acc;
      size_t si = 0;
      for (uint64_t i = 0; i < draws_per_chunk; ++i) {
        U r = drawRank(g, acc.rank_rejections);
        UR ur; unrankUR(r, ur);
        Pos pos; uint64_t mCpr = 0;
        toPosition(ur, pos, &mCpr);
        int cls = classifyFast(pos);
        double w1 = 0.0;
        if (cls == 0) {
          if (si >= surv.size()) dieStr("extra survivor not in surv.tsv on " + std::string(cbuf));
          if (surv[si].draw != i) dieStr("survivor draw index mismatch on " + std::string(cbuf));
          std::string f4 = fen4(pos);
          if (surv[si].fen4 != f4) dieStr("survivor fen4 mismatch on " + std::string(cbuf));
          if (surv[si].m_full != (uint64_t)pos.num1 || surv[si].m_cpr != mCpr)
            dieStr("survivor multiplicity mismatch on " + std::string(cbuf));
          acc.survivors++;
          if (s1[si].is_cand) {
            acc.candidates++;
            w1 = 1.0 / (double)mCpr;
          }
          si++;
        }
        WtmBoard wb;
        posToWtmBoard(pos, wb);
        double z[NF]; int64_t m_tc = 0, m_bc = 0;
        if (!eval_cv4(wb, (int64_t)mCpr, true, z, m_tc, m_bc)) acc.m_cpr_mismatches++;
        acc.add(z, w1);
      }
      if (si != surv.size()) dieStr("missed survivor from surv.tsv on " + std::string(cbuf));
      if (acc.m_cpr_mismatches != 0) dieStr("m_cpr mismatch detected on " + std::string(cbuf));
      acc.mirror();
      double csec = std::chrono::duration<double>(std::chrono::steady_clock::now() - tc0).count();
      writeAtomic(out_path, formatChunkJson(seed, c, acc, csec));
      size_t dc = ++done_cnt;
      if (dc % 25 == 0 || dc == todo.size()) {
        std::lock_guard<std::mutex> lk(log_mu);
        double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("  progress: %zu/%zu chunks done (last=%s, %.1fs elapsed)\n", dc, todo.size(), cbuf, el);
        std::fflush(stdout);
      }
    }
  };

  std::vector<std::thread> ts;
  for (int t = 0; t < threads; ++t) ts.emplace_back(worker);
  for (auto& t : ts) t.join();
  double tot_sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
  std::printf("CV_SCAN_COMPLETE chunks_done=%zu skipped=%d elapsed_sec=%.3f\n", todo.size(), skipped, tot_sec);
  return 0;
}

static int modeScanFens(const std::string& fens_path, const std::string& texel_path, const std::string& out_json) {
  auto t0 = std::chrono::steady_clock::now();
  std::unordered_set<std::string> legal_set;
  legal_set.reserve(80000);
  {
    std::ifstream tf(texel_path);
    if (!tf.is_open()) dieStr("cannot open " + texel_path);
    std::string line;
    while (std::getline(tf, line)) {
      std::istringstream iss(line);
      std::string a, b, c, d, e, f, st;
      if (!(iss >> a >> b >> c >> d >> e >> f >> st)) continue;
      if (st == "legal:") legal_set.insert(a + " " + b + " " + c + " " + d);
    }
  }
  std::ifstream ff(fens_path);
  if (!ff.is_open()) dieStr("cannot open " + fens_path);
  ChunkAcc acc;
  int64_t mm_head = 0, diff_cpr = 0, zero_cpr = 0;
  std::string line;
  while (std::getline(ff, line)) {
    if (line.empty()) continue;
    WtmBoard wb; std::string f4;
    if (!parseFenToWtm(line, wb, &f4)) die("bad FEN in scan-fens");
    int64_t m_th = calc_mult_wtm(wb, false, true);
    int64_t m_tc = calc_mult_wtm(wb, false, false);
    if (m_th != wb.num1) mm_head++;
    if (m_tc != wb.num1) diff_cpr++;
    if (m_tc <= 0) { zero_cpr++; continue; }
    double z[NF]; int64_t dummy_tc = 0, dummy_bc = 0;
    if (!eval_cv4(wb, m_tc, true, z, dummy_tc, dummy_bc)) acc.m_cpr_mismatches++;
    bool is_leg = (legal_set.find(f4) != legal_set.end());
    if (is_leg) acc.candidates++;
    double w = is_leg ? (1.0 / (double)m_tc) : 0.0;
    acc.add(z, w);
  }
  acc.mirror();
  if (mm_head != 0 || zero_cpr != 0 || acc.m_cpr_mismatches != 0) die("scan-fens multiplicity check failed");
  double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
  writeAtomic(out_json, formatChunkJson(0, 0, acc, sec));
  std::printf("SCAN_FENS_COMPLETE draws=%llu legal=%llu mm_head=%lld diff_cpr=%lld sec=%.3f\n",
              (unsigned long long)acc.draws, (unsigned long long)acc.candidates,
              (long long)mm_head, (long long)diff_cpr, sec);
  return 0;
}

static int modeEvalFens(const std::string& fens_path, const std::string& out_tsv) {
  std::ifstream ff(fens_path);
  if (!ff.is_open()) dieStr("cannot open " + fens_path);
  std::ostringstream os;
  os << "fen4\tm_cpr\tm_bc_cpr\tZ_U_pass_000\tZ_S1_pass_000\tZ_S2_pass_000\tZ_B2_o17\n";
  std::string line;
  uint64_t n = 0;
  char buf[128];
  while (std::getline(ff, line)) {
    if (line.empty()) continue;
    WtmBoard wb; std::string f4;
    if (!parseFenToWtm(line, wb, &f4)) die("bad FEN in eval-fens");
    int64_t m_tc = calc_mult_wtm(wb, false, false);
    int64_t m_bc = calc_mult_wtm(wb, true, false);
    double z[NF]; int64_t dtc = 0, dbc = 0;
    eval_cv4(wb, m_tc, true, z, dtc, dbc);
    os << f4 << '\t' << m_tc << '\t' << m_bc;
    for (int i = 0; i < NF; ++i) {
      std::snprintf(buf, sizeof buf, "\t%.17g", z[i]);
      os << buf;
    }
    os << '\n';
    n++;
  }
  writeAtomic(out_tsv, os.str());
  std::printf("EVAL_FENS_COMPLETE n=%llu\n", (unsigned long long)n);
  return 0;
}

int main(int argc, char** argv) {
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  if (argc < 2) {
    std::fprintf(stderr, "Usage: cv_scan scan|scan-fens|eval-fens ...\n");
    return 1;
  }
  std::string mode = argv[1];
  std::string outdir, cv_dir, fens_path, texel_path, out_path, priority = "below_normal";
  int threads = 1, c_start = -1, c_end = -1;
  for (int i = 2; i < argc; ++i) {
    std::string a = argv[i];
    auto need = [&]() -> std::string {
      if (i + 1 >= argc) dieStr("missing value for " + a);
      return argv[++i];
    };
    if (a == "--outdir") outdir = need();
    else if (a == "--cv-chunks") cv_dir = need();
    else if (a == "--threads") threads = std::atoi(need().c_str());
    else if (a == "--priority") priority = need();
    else if (a == "--chunk-start") c_start = std::atoi(need().c_str());
    else if (a == "--chunk-end") c_end = std::atoi(need().c_str());
    else if (a == "--fens") fens_path = need();
    else if (a == "--texel") texel_path = need();
    else if (a == "--out") out_path = need();
    else dieStr("unknown argument: " + a);
  }
#ifdef _WIN32
  if (priority == "below_normal") SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
  if (mode == "scan") {
    if (outdir.empty() || cv_dir.empty()) die("scan requires --outdir and --cv-chunks");
    return modeScan(outdir, cv_dir, threads, c_start, c_end);
  }
  if (mode == "scan-fens") {
    if (fens_path.empty() || texel_path.empty() || out_path.empty())
      die("scan-fens requires --fens, --texel, --out");
    return modeScanFens(fens_path, texel_path, out_path);
  }
  if (mode == "eval-fens") {
    if (fens_path.empty() || out_path.empty()) die("eval-fens requires --fens and --out");
    return modeEvalFens(fens_path, out_path);
  }
  dieStr("unknown mode: " + mode);
  return 1;
}
