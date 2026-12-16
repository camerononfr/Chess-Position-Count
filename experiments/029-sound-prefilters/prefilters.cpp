// prefilters.cpp -- Experiment 029: Modular, provably sound fast pre-stage-1 filters.
//
// Four modular NEW rules (none present in experiments/016-native-generator/cprgen.cpp):
//   N1 (N1_SEALED_CAP) : Sealed home-rank bishops (all 12 non-home back-rank squares), enemy-sealed
//                        promotion-rank bishop requirements, dead trapped original bishops (forced
//                        Piece x Piece captures reducing pawn-capture budgets), and capped opposing-file
//                        event bound.
//   N2 (N2_PAWN_PROM)  : Per-color static-blocked minimum-capture assignment of ALL surviving pawns +
//                        required promotions (sealed bishops, unsealed LB/DB, other promotions) against
//                        tightened pawn-capture budgets (bMiss - bDeadTrapB, wMiss - wDeadTrapB).
//   N3 (N3_CHAIN_DP)   : 8-file connected-component pawn-capture Chain DP with exact transitions for
//                        len=1 (k=0,1,2), len=2 (k=1,2), and len=3 (k=2) [two-phase fast-pass + lazy
//                        deduped k=2], and provably sound conservation/promotion relaxation for larger (len,k).
//   N4 (N4_RETRO_ENH)  : Enhanced sound 1-ply/2-ply retrograde check with typed un-captures (Q/R/B/N/P),
//                        strict EP-absence double-push rule (D1), EP-capture origin-empty + forced-EP
//                        2-ply check, full static predecessor pruning (N1-N3), and 2-ply retro with
//                        epUnknown=true on non-EP unmoves (respecting C9).
//
// Strictly single-threaded; sets BELOW_NORMAL_PRIORITY_CLASS at startup on Windows.

#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <array>
#include <map>
#include <algorithm>
#include <chrono>
#ifdef _WIN32
#include <windows.h>
#endif

static const char EMPTY = '.';
static inline bool isW(char c) { return c >= 'A' && c <= 'Z'; }
static inline bool isB(char c) { return c >= 'a' && c <= 'z'; }
static inline bool onB(int x, int y) { return x >= 0 && x < 8 && y >= 0 && y < 8; }
static inline bool isDark(int sq) { return ((sq % 8) & 1) != ((sq / 8) & 1); }
static inline int cheb(int a, int b) { return std::max(abs(a % 8 - b % 8), abs(a / 8 - b / 8)); }

static const int DN[8][2] = {{2,1},{1,2},{-1,2},{-2,1},{-2,-1},{-1,-2},{1,-2},{2,-1}};
static const int DBQ[4][2] = {{1,1},{-1,1},{-1,-1},{1,-1}};
static const int DRQ[4][2] = {{1,0},{0,1},{-1,0},{0,-1}};
static const char* START_BOARD = "rnbqkbnrpppppppp................................PPPPPPPPRNBQKBNR";

struct Pos {
    char d[64];
    bool wtm;
    int castle; // bit0 q, bit1 k, bit2 Q, bit3 K
    int ep;     // 0 = none, else sq (row 0 = rank 8 .. row 7 = rank 1)
};

static bool readFEN(const char* line, Pos& p) {
    char board[128], stm[8], cs[8], eps[8];
    if (sscanf(line, "%127s %7s %7s %7s", board, stm, cs, eps) < 4) return false;
    int i = 0;
    for (const char* c = board; *c; c++) {
        if (*c == '/') continue;
        if (*c >= '1' && *c <= '8') {
            for (int j = 0; j < *c - '0'; j++) { if (i >= 64) return false; p.d[i++] = EMPTY; }
        } else {
            if (i >= 64) return false; p.d[i++] = *c;
        }
    }
    if (i != 64) return false;
    p.wtm = (stm[0] == 'w');
    p.castle = 0;
    if (cs[0] != '-') {
        for (const char* c = cs; *c; c++) {
            if (*c == 'q') p.castle |= 1;
            else if (*c == 'k') p.castle |= 2;
            else if (*c == 'Q') p.castle |= 4;
            else if (*c == 'K') p.castle |= 8;
        }
    }
    p.ep = 0;
    if (eps[0] != '-') p.ep = (8 - (eps[1] - '0')) * 8 + (eps[0] - 'a');
    return true;
}

static inline bool isStartPos(const Pos& p) {
    return p.wtm && p.castle == 15 && p.ep == 0 && memcmp(p.d, START_BOARD, 64) == 0;
}

static inline int findSq(const char* d, char c) {
    for (int i = 0; i < 64; i++) if (d[i] == c) return i;
    return -1;
}

static bool isSquareAttacked(const char* d, int sq, bool byWhite) {
    int ky = sq / 8, kx = sq % 8;
    char P = byWhite ? 'P' : 'p', N = byWhite ? 'N' : 'n', B = byWhite ? 'B' : 'b',
         R = byWhite ? 'R' : 'r', Q = byWhite ? 'Q' : 'q', K = byWhite ? 'K' : 'k';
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
        char c = d[y * 8 + x]; if (c != EMPTY) { if (c == B || c == Q) return true; break; }
    }
    for (auto& v : DRQ) for (int i = 1;; i++) {
        int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
        char c = d[y * 8 + x]; if (c != EMPTY) { if (c == R || c == Q) return true; break; }
    }
    return false;
}

static int countChecks(const char* d, int kingSq) {
    int ky = kingSq / 8, kx = kingSq % 8, n = 0;
    bool onW = d[kingSq] == 'K';
    auto opp = [&](char c) -> char { return onW ? (char)(c | 0x20) : (char)(c & ~0x20); };
    int py = onW ? ky - 1 : ky + 1;
    if (py >= 0 && py < 8) {
        if (kx > 0 && d[py * 8 + kx - 1] == opp('p')) n++;
        if (kx < 7 && d[py * 8 + kx + 1] == opp('p')) n++;
    }
    for (auto& v : DN) { int x = kx + v[0], y = ky + v[1]; if (onB(x, y) && d[y * 8 + x] == opp('n')) n++; }
    for (auto& v : DBQ) for (int i = 1;; i++) {
        int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
        char c = d[y * 8 + x]; if (c != EMPTY) { if (c == opp('b') || c == opp('q')) n++; break; }
    }
    for (auto& v : DRQ) for (int i = 1;; i++) {
        int x = kx + i * v[0], y = ky + i * v[1]; if (!onB(x, y)) break;
        char c = d[y * 8 + x]; if (c != EMPTY) { if (c == opp('r') || c == opp('q')) n++; break; }
    }
    return n;
}

static bool hasStrictlyLegalEP_sq(const char* d, bool wtm, int ep) {
    if (ep == 0) return true;
    int epRow = ep / 8, epFile = ep % 8;
    if (wtm) { if (epRow != 2 || d[ep] != EMPTY || d[ep - 8] != EMPTY || d[ep + 8] != 'p') return false; }
    else { if (epRow != 5 || d[ep] != EMPTY || d[ep + 8] != EMPTY || d[ep - 8] != 'P') return false; }
    int capPawnSq = wtm ? ep + 8 : ep - 8;
    char myPawn = wtm ? 'P' : 'p';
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

// -----------------------------------------------------------------------------
// Static Board Info
// -----------------------------------------------------------------------------
struct BoardInfo {
    int wQ, wR, wLB, wDB, wN, wP, wTot, wMiss;
    int bQ, bR, bLB, bDB, bN, bP, bTot, bMiss;
    int caps;
    bool blocked[64];
    int wOLB, wODB, bOLB, bODB;
    int wDeadTrapB, bDeadTrapB;
    int maxW, maxB; // pawn-involving capture caps: wMiss - wDeadTrapB, bMiss - bDeadTrapB
    int wReqLB_sealed, wReqDB_sealed, bReqLB_sealed, bReqDB_sealed;
    bool wSealedPromSq[8], bSealedPromSq[8];
    int wLB_prom, wDB_prom, wOther_prom, wProm;
    int bLB_prom, bDB_prom, bOther_prom, bProm;
    int wpx, bpx;
    char col[8][6];
    int colLen[8];
    int colW[8], colB[8];
    int nOpp;
};

static void computeBoardInfo(const Pos& p, BoardInfo& bi) {
    memset(&bi, 0, sizeof bi);
    const char* d = p.d;
    for (int sq = 0; sq < 64; sq++) {
        char c = d[sq]; if (c == EMPTY) continue;
        bool dk = isDark(sq);
        switch (c) {
            case 'Q': bi.wQ++; break; case 'R': bi.wR++; break; case 'N': bi.wN++; break; case 'P': bi.wP++; break;
            case 'B': if (dk) bi.wDB++; else bi.wLB++; break;
            case 'q': bi.bQ++; break; case 'r': bi.bR++; break; case 'n': bi.bN++; break; case 'p': bi.bP++; break;
            case 'b': if (dk) bi.bDB++; else bi.bLB++; break;
        }
    }
    bi.wTot = 1 + bi.wQ + bi.wR + bi.wLB + bi.wDB + bi.wN + bi.wP;
    bi.bTot = 1 + bi.bQ + bi.bR + bi.bLB + bi.bDB + bi.bN + bi.bP;
    bi.wMiss = 16 - bi.wTot;
    bi.bMiss = 16 - bi.bTot;
    bi.caps = bi.wMiss + bi.bMiss;

    for (int f = 0; f < 8; f++) {
        if (d[48 + f] == 'P') bi.blocked[48 + f] = true;
        if (d[8 + f] == 'p') bi.blocked[8 + f] = true;
    }
    if (p.castle & 8) { bi.blocked[60] = bi.blocked[63] = true; }
    if (p.castle & 4) { bi.blocked[60] = bi.blocked[56] = true; }
    if (p.castle & 2) { bi.blocked[4] = bi.blocked[7] = true; }
    if (p.castle & 1) { bi.blocked[4] = bi.blocked[0] = true; }

    bi.wODB = (bi.blocked[49] && bi.blocked[51] && d[58] != 'B') ? 0 : 1;
    bi.wOLB = (bi.blocked[52] && bi.blocked[54] && d[61] != 'B') ? 0 : 1;
    bi.bOLB = (bi.blocked[9]  && bi.blocked[11] && d[2]  != 'b') ? 0 : 1;
    bi.bODB = (bi.blocked[12] && bi.blocked[14] && d[5]  != 'b') ? 0 : 1;
    bi.wDeadTrapB = (1 - bi.wODB) + (1 - bi.wOLB);
    bi.bDeadTrapB = (1 - bi.bOLB) + (1 - bi.bODB);
    bi.maxW = bi.wMiss - bi.wDeadTrapB;
    bi.maxB = bi.bMiss - bi.bDeadTrapB;

    for (int f = 0; f < 8; f++) {
        bi.wSealedPromSq[f] = (f == 0 || bi.blocked[8 + f - 1]) && (f == 7 || bi.blocked[8 + f + 1]);
        bi.bSealedPromSq[f] = (f == 0 || bi.blocked[48 + f - 1]) && (f == 7 || bi.blocked[48 + f + 1]);
        if (bi.wSealedPromSq[f] && d[f] == 'B') {
            if (isDark(f)) bi.wReqDB_sealed++; else bi.wReqLB_sealed++;
        }
        if (bi.bSealedPromSq[f] && d[56 + f] == 'b') {
            if (isDark(56 + f)) bi.bReqDB_sealed++; else bi.bReqLB_sealed++;
        }
    }
    bi.wLB_prom = std::max(bi.wReqLB_sealed, std::max(0, bi.wLB - bi.wOLB));
    bi.wDB_prom = std::max(bi.wReqDB_sealed, std::max(0, bi.wDB - bi.wODB));
    bi.wOther_prom = std::max(0, bi.wQ - 1) + std::max(0, bi.wR - 2) + std::max(0, bi.wN - 2);
    bi.wProm = bi.wLB_prom + bi.wDB_prom + bi.wOther_prom;

    bi.bLB_prom = std::max(bi.bReqLB_sealed, std::max(0, bi.bLB - bi.bOLB));
    bi.bDB_prom = std::max(bi.bReqDB_sealed, std::max(0, bi.bDB - bi.bODB));
    bi.bOther_prom = std::max(0, bi.bQ - 1) + std::max(0, bi.bR - 2) + std::max(0, bi.bN - 2);
    bi.bProm = bi.bLB_prom + bi.bDB_prom + bi.bOther_prom;

    bi.wpx = 8 - bi.wP - bi.wProm;
    bi.bpx = 8 - bi.bP - bi.bProm;

    bi.nOpp = 0;
    for (int f = 0; f < 8; f++) {
        int n = 0;
        for (int r = 6; r >= 1; r--) {
            char c = d[r * 8 + f];
            if (c == 'P') { bi.col[f][n++] = 'W'; bi.colW[f]++; }
            else if (c == 'p') { bi.col[f][n++] = 'B'; bi.colB[f]++; }
        }
        bi.colLen[f] = n;
        for (int i = 0; i + 1 < n; i++) {
            if (bi.col[f][i] == 'W' && bi.col[f][i + 1] == 'B') { bi.nOpp++; break; }
        }
    }
}

// -----------------------------------------------------------------------------
// RULE N1: Sealed Back-Rank Bishops, Sealed-Prom Budget, Dead Trapped Bishops, & Capped Opposing Events
// -----------------------------------------------------------------------------
static bool ruleN1_SealedAndCapped(const Pos& p, const BoardInfo& bi) {
    if (bi.wTot > 16 || bi.bTot > 16 || bi.wpx < 0 || bi.bpx < 0) return true;
    if (bi.maxW < 0 || bi.maxB < 0) return true;
    const char* d = p.d;
    for (int f = 0; f < 8; f++) {
        if (f != 2 && f != 5 && d[56 + f] == 'B' && bi.bSealedPromSq[f]) return true;
        if (f != 2 && f != 5 && d[f] == 'b' && bi.wSealedPromSq[f]) return true;
    }
    int maxEvents = std::min(bi.wpx, bi.maxW) + std::min(bi.bpx, bi.maxB) + bi.maxW + bi.maxB;
    if (8 - bi.nOpp > maxEvents) return true;
    return false;
}

// -----------------------------------------------------------------------------
// RULE N2: Per-Color Static-Blocked Pawn + Promotion + Bishop-Color Assignment
// -----------------------------------------------------------------------------
static bool ruleN2_PawnPromCap(const Pos& p, const BoardInfo& bi) {
    const int INF = 100;
    const char* d = p.d;
    for (int ci = 0; ci < 2; ci++) {
        bool white = (ci == 0);
        int maxCaps = white ? bi.maxB : bi.maxW;
        if (maxCaps < 0) return true;
        int dist[8][8][8];
        for (int s = 0; s < 8; s++) {
            for (int r = 0; r < 8; r++) for (int f = 0; f < 8; f++) dist[s][r][f] = INF;
            if (white) {
                dist[s][6][s] = 0;
                for (int r = 5; r >= 0; r--) {
                    for (int f = 0; f < 8; f++) {
                        if (bi.blocked[r * 8 + f]) continue;
                        int best = dist[s][r + 1][f];
                        if (f > 0) best = std::min(best, dist[s][r + 1][f - 1] + 1);
                        if (f < 7) best = std::min(best, dist[s][r + 1][f + 1] + 1);
                        dist[s][r][f] = best;
                    }
                }
            } else {
                dist[s][1][s] = 0;
                for (int r = 2; r <= 7; r++) {
                    for (int f = 0; f < 8; f++) {
                        if (bi.blocked[r * 8 + f]) continue;
                        int best = dist[s][r - 1][f];
                        if (f > 0) best = std::min(best, dist[s][r - 1][f - 1] + 1);
                        if (f < 7) best = std::min(best, dist[s][r - 1][f + 1] + 1);
                        dist[s][r][f] = best;
                    }
                }
            }
        }
        int promRow = white ? 0 : 7, startRow = white ? 6 : 1;
        char myP = white ? 'P' : 'p', myB = white ? 'B' : 'b';
        int items[16][8], nItems = 0;
        for (int sq = 8; sq < 56; sq++) {
            if (d[sq] != myP) continue;
            int r = sq / 8, f = sq % 8;
            if (nItems >= 8) return true;
            for (int s = 0; s < 8; s++) items[nItems][s] = (r == startRow) ? (s == f ? 0 : INF) : dist[s][r][f];
            nItems++;
        }
        const bool* sealed = white ? bi.wSealedPromSq : bi.bSealedPromSq;
        for (int f = 0; f < 8; f++) {
            int psq = promRow * 8 + f;
            if (sealed[f] && d[psq] == myB) {
                if (nItems >= 8) return true;
                for (int s = 0; s < 8; s++) items[nItems][s] = dist[s][promRow][f];
                nItems++;
            }
        }
        int costLB[8], costDB[8], costAny[8];
        for (int s = 0; s < 8; s++) {
            costLB[s] = costDB[s] = costAny[s] = INF;
            for (int f = 0; f < 8; f++) {
                int psq = promRow * 8 + f;
                if (bi.blocked[psq]) continue;
                int c = dist[s][promRow][f];
                if (c < costAny[s]) costAny[s] = c;
                if (!sealed[f]) {
                    if (isDark(psq)) { if (c < costDB[s]) costDB[s] = c; }
                    else { if (c < costLB[s]) costLB[s] = c; }
                }
            }
        }
        int remLB = (white ? bi.wLB_prom - bi.wReqLB_sealed : bi.bLB_prom - bi.bReqLB_sealed);
        int remDB = (white ? bi.wDB_prom - bi.wReqDB_sealed : bi.bDB_prom - bi.bReqDB_sealed);
        int nOther = white ? bi.wOther_prom : bi.bOther_prom;
        for (int k = 0; k < remLB; k++) { if (nItems >= 8) return true; memcpy(items[nItems++], costLB, sizeof costLB); }
        for (int k = 0; k < remDB; k++) { if (nItems >= 8) return true; memcpy(items[nItems++], costDB, sizeof costDB); }
        for (int k = 0; k < nOther; k++) { if (nItems >= 8) return true; memcpy(items[nItems++], costAny, sizeof costAny); }

        int dp[256], ndp[256];
        for (int m = 0; m < 256; m++) dp[m] = INF;
        dp[0] = 0;
        for (int i = 0; i < nItems; i++) {
            for (int m = 0; m < 256; m++) ndp[m] = INF;
            for (int mask = 0; mask < 256; mask++) {
                int cur = dp[mask];
                if (cur > maxCaps) continue;
                for (int s = 0; s < 8; s++) {
                    if (mask & (1 << s)) continue;
                    int v = cur + items[i][s];
                    if (v < ndp[mask | (1 << s)]) ndp[mask | (1 << s)] = v;
                }
            }
            memcpy(dp, ndp, sizeof dp);
        }
        int best = INF;
        for (int m = 0; m < 256; m++) if (dp[m] < best) best = dp[m];
        if (best > maxCaps) return true;
    }
    return false;
}

// -----------------------------------------------------------------------------
// RULE N3: Optimized 8-File Connected-Component Chain DP (Fast-Pass K1 + Lazy Deduped K2)
// -----------------------------------------------------------------------------
struct CompOpt {
    uint8_t wUsed, bUsed;
    uint8_t wTot, wLB, wDB;
    uint8_t bTot, bLB, bDB;
};

static int G_MAX_OPT = 0, G_MAX_DEDUP = 0;

struct OptList {
    CompOpt a[256];
    int n = 0;
    void add(const CompOpt& o) {
        for (int i = 0; i < n; i++) {
            const auto& e = a[i];
            if (e.wUsed == o.wUsed && e.bUsed == o.bUsed &&
                e.wTot >= o.wTot && e.wLB >= o.wLB && e.wDB >= o.wDB &&
                e.bTot >= o.bTot && e.bLB >= o.bLB && e.bDB >= o.bDB) return;
        }
        for (int i = 0; i < n; ) {
            const auto& e = a[i];
            if (o.wUsed == e.wUsed && o.bUsed == e.bUsed &&
                o.wTot >= e.wTot && o.wLB >= e.wLB && o.wDB >= e.wDB &&
                o.bTot >= e.bTot && o.bLB >= e.bLB && o.bDB >= e.bDB) {
                a[i] = a[--n];
            } else i++;
        }
        if (n >= 256) { fprintf(stderr, "FATAL: OptList overflow\n"); exit(3); }
        a[n++] = o;
        if (n > G_MAX_OPT) G_MAX_OPT = n;
    }
};

static inline void forwardPromCaps(const Pos& p, const BoardInfo& bi, int f, bool white, int cnt,
                                   bool allowThroughUnmovedEnemy,
                                   int& outTot, int& outLB, int& outDB) {
    outTot = outLB = outDB = 0;
    if (cnt <= 0) return;
    int promRow = white ? 0 : 7;
    int preRow = white ? 1 : 6;
    int psq = promRow * 8 + f;
    if (bi.blocked[psq]) return;
    if (!allowThroughUnmovedEnemy && bi.blocked[preRow * 8 + f]) return;
    outTot = cnt;
    bool sealed = white ? bi.wSealedPromSq[f] : bi.bSealedPromSq[f];
    char myB = white ? 'B' : 'b';
    int bMax = sealed ? (p.d[psq] == myB ? 1 : 0) : cnt;
    if (isDark(psq)) outDB = bMax; else outLB = bMax;
}

static bool matchColByProms(const Pos& p, const BoardInfo& bi, int f, const char* st, int stLen,
                            int& wTot, int& wLB, int& wDB, int& bTot, int& bLB, int& bDB) {
    int gLen = bi.colLen[f];
    if (gLen > stLen) return false;
    bool found = false;
    wTot = wLB = wDB = bTot = bLB = bDB = 0;
    for (int offs = 0; offs + gLen <= stLen; offs++) {
        bool ok = true;
        for (int i = 0; i < gLen; i++) if (st[offs + i] != bi.col[f][i]) { ok = false; break; }
        if (!ok) continue;
        int nB = 0;
        for (int i = 0; i < offs; i++) { if (st[i] != 'B') { ok = false; break; } nB++; }
        if (!ok) continue;
        int nW = 0;
        for (int i = offs + gLen; i < stLen; i++) { if (st[i] != 'W') { ok = false; break; } nW++; }
        if (!ok) continue;
        int wt, wlb, wdb, bt, blb, bdb;
        forwardPromCaps(p, bi, f, true, nW, false, wt, wlb, wdb);
        forwardPromCaps(p, bi, f, false, nB, false, bt, blb, bdb);
        if (wt < nW || bt < nB) continue;
        if (!found) {
            found = true; wTot = wt; wLB = wlb; wDB = wdb; bTot = bt; bLB = blb; bDB = bdb;
        } else {
            wTot = std::max(wTot, wt); wLB = std::max(wLB, wlb); wDB = std::max(wDB, wdb);
            bTot = std::max(bTot, bt); bLB = std::max(bLB, blb); bDB = std::max(bDB, bdb);
        }
    }
    return found;
}

struct SmallState {
    char c[3][5];
    uint8_t sz[3];
    uint8_t wUsed, bUsed;
    uint8_t wTot, wLB, wDB;
    uint8_t bTot, bLB, bDB;
    uint8_t sealedUsedW, sealedUsedB;
};

static inline uint32_t encodeCol(const char* c, uint8_t sz) {
    uint32_t v = sz;
    for (int i = 0; i < sz; i++) v = (v << 1) | (c[i] == 'W' ? 1u : 0u);
    return v;
}
static inline uint64_t stateKey(const SmallState& s, int len) {
    uint64_t k = 0;
    for (int j = 0; j < len; j++) k = (k << 9) | encodeCol(s.c[j], s.sz[j]);
    k = (k << 4) | s.wUsed;
    k = (k << 4) | s.bUsed;
    k = (k << 3) | s.sealedUsedW;
    k = (k << 3) | s.sealedUsedB;
    return k;
}

static inline void recordProm(const Pos& p, const BoardInfo& bi, int L, int j, bool white, bool allowThru, SmallState& st) {
    int f = L + j;
    int wt, wlb, wdb;
    forwardPromCaps(p, bi, f, white, 1, allowThru, wt, wlb, wdb);
    if (wt == 0) return;
    if (white) {
        st.wTot++;
        if (bi.wSealedPromSq[f]) {
            if (!(st.sealedUsedW & (1 << j))) { st.sealedUsedW |= (1 << j); st.wLB += wlb; st.wDB += wdb; }
        } else { st.wLB += wlb; st.wDB += wdb; }
    } else {
        st.bTot++;
        if (bi.bSealedPromSq[f]) {
            if (!(st.sealedUsedB & (1 << j))) { st.sealedUsedB |= (1 << j); st.bLB += wlb; st.bDB += wdb; }
        } else { st.bLB += wlb; st.bDB += wdb; }
    }
}

static inline bool canMoveIdx(const BoardInfo& bi, int f, int idx, int len) {
    if (idx == 0 && bi.blocked[48 + f]) return false;
    if (idx == len - 1 && bi.blocked[8 + f]) return false;
    return true;
}
static inline bool canInsertIdx(const BoardInfo& bi, int f, int idx, int len) {
    if (idx == 0 && bi.blocked[48 + f]) return false;
    if (idx == len && bi.blocked[8 + f]) return false;
    return true;
}
static inline void removeAt(char* arr, uint8_t& len, int idx) {
    for (int i = idx; i + 1 < len; i++) arr[i] = arr[i + 1];
    len--;
}
static inline void insertAt(char* arr, uint8_t& len, int idx, char ch) {
    for (int i = len; i > idx; i--) arr[i] = arr[i - 1];
    arr[idx] = ch;
    len++;
}

static void finalizeSmall(const Pos& p, const BoardInfo& bi, int L, int len, const SmallState& st, OptList& out) {
    int wt = st.wTot, wl = st.wLB, wd = st.wDB;
    int bt = st.bTot, bl = st.bLB, bd = st.bDB;
    for (int j = 0; j < len; j++) {
        int f = L + j;
        int a, b, c, d, e, g;
        if (!matchColByProms(p, bi, f, st.c[j], st.sz[j], a, b, c, d, e, g)) return;
        wt += a; if (bi.wSealedPromSq[f] && (st.sealedUsedW & (1 << j))) { b = c = 0; } wl += b; wd += c;
        bt += d; if (bi.bSealedPromSq[f] && (st.sealedUsedB & (1 << j))) { e = g = 0; } bl += e; bd += g;
    }
    out.add({st.wUsed, st.bUsed, (uint8_t)wt, (uint8_t)wl, (uint8_t)wd, (uint8_t)bt, (uint8_t)bl, (uint8_t)bd});
}

template<typename Fn>
static void applyEdgeCapture(const Pos& p, const BoardInfo& bi, int L, int j0, int j1,
                             int maxW, int maxB, const SmallState& base, Fn&& cb) {
    int dirs[2][2] = {{j0, j1}, {j1, j0}};
    for (int di = 0; di < 2; di++) {
        int s = dirs[di][0], t = dirs[di][1];
        int fs = L + s, ft = L + t;
        int ns = base.sz[s], nt = base.sz[t];
        for (int idx = 0; idx < ns; idx++) {
            if (!canMoveIdx(bi, fs, idx, ns)) continue;
            char pc = base.c[s][idx];
            bool white = (pc == 'W');
            if (white && base.bUsed + 1 > maxB) continue;
            if (!white && base.wUsed + 1 > maxW) continue;
            char enemy = white ? 'B' : 'W';
            for (int tidx = 0; tidx < nt; tidx++) {
                if (base.c[t][tidx] != enemy || !canMoveIdx(bi, ft, tidx, nt)) continue;
                SmallState nx = base;
                removeAt(nx.c[s], nx.sz[s], idx);
                nx.c[t][tidx] = pc;
                if (white) nx.bUsed++; else nx.wUsed++;
                cb(nx);
            }
            if (nt < 5) {
                for (int ins = 0; ins <= nt; ins++) {
                    if (!canInsertIdx(bi, ft, ins, nt)) continue;
                    SmallState nx = base;
                    removeAt(nx.c[s], nx.sz[s], idx);
                    insertAt(nx.c[t], nx.sz[t], ins, pc);
                    if (white) nx.bUsed++; else nx.wUsed++;
                    cb(nx);
                }
            }
            bool isFront = white ? (idx == ns - 1) : (idx == 0);
            int promSq = (white ? 0 : 56) + ft;
            if (isFront && !bi.blocked[promSq]) {
                SmallState nx = base;
                removeAt(nx.c[s], nx.sz[s], idx);
                if (white) nx.bUsed++; else nx.wUsed++;
                recordProm(p, bi, L, t, white, true, nx);
                cb(nx);
            }
        }
    }
}

template<typename Fn>
static void applyPieceXPawn(const BoardInfo& bi, int L, int j, int maxW, int maxB, const SmallState& base, Fn&& cb) {
    int fj = L + j;
    int nj = base.sz[j];
    for (int idx = 0; idx < nj; idx++) {
        if (!canMoveIdx(bi, fj, idx, nj)) continue;
        bool victimW = (base.c[j][idx] == 'W');
        if (victimW && base.wUsed + 1 > maxW) continue;
        if (!victimW && base.bUsed + 1 > maxB) continue;
        SmallState nx = base;
        removeAt(nx.c[j], nx.sz[j], idx);
        if (victimW) nx.wUsed++; else nx.bUsed++;
        cb(nx);
    }
}

template<typename Fn>
static void withIntermediatePromsCols(const Pos& p, const BoardInfo& bi, int L, int jLo, int jHi,
                                      const SmallState& st, Fn&& cb) {
    cb(st);
    for (int j = jLo; j <= jHi; j++) {
        int f = L + j;
        int n = st.sz[j];
        if (n == 0) continue;
        if (st.c[j][n - 1] == 'W' && canMoveIdx(bi, f, n - 1, n) && !bi.blocked[f] && !bi.blocked[8 + f]) {
            SmallState nx = st; nx.sz[j]--;
            recordProm(p, bi, L, j, true, false, nx);
            withIntermediatePromsCols(p, bi, L, j, jHi, nx, cb);
        }
        if (st.c[j][0] == 'B' && canMoveIdx(bi, f, 0, n) && !bi.blocked[56 + f] && !bi.blocked[48 + f]) {
            SmallState nx = st; removeAt(nx.c[j], nx.sz[j], 0);
            recordProm(p, bi, L, j, false, false, nx);
            withIntermediatePromsCols(p, bi, L, j, jHi, nx, cb);
        }
    }
}

struct DedupPool {
    SmallState st[256];
    uint64_t key[256];
    int n = 0;
    void add(const SmallState& s, int len) {
        uint64_t k = stateKey(s, len);
        for (int i = 0; i < n; i++) {
            if (key[i] == k) {
                if (st[i].wTot >= s.wTot && st[i].wLB >= s.wLB && st[i].wDB >= s.wDB &&
                    st[i].bTot >= s.bTot && st[i].bLB >= s.bLB && st[i].bDB >= s.bDB) return;
                if (s.wTot >= st[i].wTot && s.wLB >= st[i].wLB && s.wDB >= st[i].wDB &&
                    s.bTot >= st[i].bTot && s.bLB >= st[i].bLB && s.bDB >= st[i].bDB) {
                    st[i] = s; return;
                }
            }
        }
        if (n >= 256) { fprintf(stderr, "FATAL: DedupPool overflow\n"); exit(3); }
        st[n] = s; key[n] = k; n++;
        if (n > G_MAX_DEDUP) G_MAX_DEDUP = n;
    }
};

static void buildLen1(const Pos& p, const BoardInfo& bi, int f, int maxW, int maxB, OptList& opts) {
    opts.n = 0;
    if (bi.colW[f] > 1 || bi.colB[f] > 1) return;
    if (bi.colLen[f] == 2 && bi.col[f][0] == 'W' && bi.col[f][1] == 'B')
        opts.add({0, 0, 0, 0, 0, 0, 0, 0});
    if (maxB >= 1 && !bi.blocked[8 + f]) {
        int wt, wlb, wdb, bt, blb, bdb;
        if (matchColByProms(p, bi, f, "W", 1, wt, wlb, wdb, bt, blb, bdb))
            opts.add({0, 1, (uint8_t)wt, (uint8_t)wlb, (uint8_t)wdb, 0, 0, 0});
    }
    if (maxW >= 1 && !bi.blocked[48 + f]) {
        int wt, wlb, wdb, bt, blb, bdb;
        if (matchColByProms(p, bi, f, "B", 1, wt, wlb, wdb, bt, blb, bdb))
            opts.add({1, 0, 0, 0, 0, (uint8_t)bt, (uint8_t)blb, (uint8_t)bdb});
    }
    if (maxW >= 1 && maxB >= 1 && !bi.blocked[48 + f] && !bi.blocked[8 + f] && bi.colLen[f] == 0)
        opts.add({1, 1, 0, 0, 0, 0, 0, 0});
}

static void buildLen2K1(const Pos& p, const BoardInfo& bi, int L, int maxW, int maxB, OptList& opts) {
    opts.n = 0;
    int wIn = bi.colW[L] + bi.colW[L + 1], bIn = bi.colB[L] + bi.colB[L + 1];
    if (wIn > 2 || bIn > 2 || maxW + maxB < 1) return;
    SmallState init{};
    for (int j = 0; j < 2; j++) { init.c[j][0] = 'W'; init.c[j][1] = 'B'; init.sz[j] = 2; }
    applyEdgeCapture(p, bi, L, 0, 1, maxW, maxB, init, [&](const SmallState& s1) {
        finalizeSmall(p, bi, L, 2, s1, opts);
    });
}

static void addGeneralRelaxation(const Pos& p, const BoardInfo& bi, int L, int R, int minK,
                                 int maxW, int maxB, OptList& opts) {
    int len = R - L + 1;
    if (minK > maxW + maxB) return;
    int wIn = 0, bIn = 0;
    for (int f = L; f <= R; f++) { wIn += bi.colW[f]; bIn += bi.colB[f]; }
    if (wIn > len || bIn > len) return;

    bool wHasPromSq = false, wHasUnsealedLB = false, wHasUnsealedDB = false;
    int wSealedLB = 0, wSealedDB = 0;
    bool bHasPromSq = false, bHasUnsealedLB = false, bHasUnsealedDB = false;
    int bSealedLB = 0, bSealedDB = 0;
    int excessColW = 0, excessColB = 0;
    for (int f = L; f <= R; f++) {
        if (!bi.blocked[f]) {
            wHasPromSq = true;
            if (!bi.wSealedPromSq[f]) { if (isDark(f)) wHasUnsealedDB = true; else wHasUnsealedLB = true; }
            else if (p.d[f] == 'B') { if (isDark(f)) wSealedDB++; else wSealedLB++; }
        }
        if (!bi.blocked[56 + f]) {
            bHasPromSq = true;
            if (!bi.bSealedPromSq[f]) { if (isDark(56 + f)) bHasUnsealedDB = true; else bHasUnsealedLB = true; }
            else if (p.d[56 + f] == 'b') { if (isDark(56 + f)) bSealedDB++; else bSealedLB++; }
        }
        if (bi.colW[f] > 1) excessColW += bi.colW[f] - 1;
        if (bi.colB[f] > 1) excessColB += bi.colB[f] - 1;
    }
    int wMaxP = wHasPromSq ? (len - wIn) : 0;
    int bMaxP = bHasPromSq ? (len - bIn) : 0;

    for (int wu = excessColB; wu <= maxW; wu++) {
        int buMin = std::max(excessColW, minK - wu);
        if (buMin > maxB) continue;
        int buList[2] = {buMin, (buMin == 0 && maxB >= 1) ? 1 : -1};
        for (int bi_idx = 0; bi_idx < 2; bi_idx++) {
            int bu = buList[bi_idx];
            if (bu < 0) continue;
            int wT = wMaxP, wL = wHasUnsealedLB ? wMaxP : std::min(wMaxP, wSealedLB),
                wD = wHasUnsealedDB ? wMaxP : std::min(wMaxP, wSealedDB);
            if (bu == 0) {
                int wt0 = 0, wl0 = 0, wd0 = 0;
                for (int f = L; f <= R; f++) {
                    if (bi.colW[f] == 0 && !bi.blocked[f] && !bi.blocked[8 + f]) {
                        int a, b, c; forwardPromCaps(p, bi, f, true, 1, false, a, b, c);
                        wt0 += a; wl0 += b; wd0 += c;
                    }
                }
                wT = std::min(wT, wt0); wL = std::min(wL, wl0); wD = std::min(wD, wd0);
            }
            int bT = bMaxP, bL = bHasUnsealedLB ? bMaxP : std::min(bMaxP, bSealedLB),
                bD = bHasUnsealedDB ? bMaxP : std::min(bMaxP, bSealedDB);
            if (wu == 0) {
                int bt0 = 0, bl0 = 0, bd0 = 0;
                for (int f = L; f <= R; f++) {
                    if (bi.colB[f] == 0 && !bi.blocked[56 + f] && !bi.blocked[48 + f]) {
                        int a, b, c; forwardPromCaps(p, bi, f, false, 1, false, a, b, c);
                        bt0 += a; bl0 += b; bd0 += c;
                    }
                }
                bT = std::min(bT, bt0); bL = std::min(bL, bl0); bD = std::min(bD, bd0);
            }
            opts.add({(uint8_t)wu, (uint8_t)bu, (uint8_t)wT, (uint8_t)wL, (uint8_t)wD,
                                                (uint8_t)bT, (uint8_t)bL, (uint8_t)bD});
        }
    }
}

static void extendLen2Full(const Pos& p, const BoardInfo& bi, int L, int maxW, int maxB,
                           bool exactK2, OptList& opts) {
    int wIn = bi.colW[L] + bi.colW[L + 1], bIn = bi.colB[L] + bi.colB[L + 1];
    if (wIn > 2 || bIn > 2) return;
    if (!exactK2) {
        addGeneralRelaxation(p, bi, L, L + 1, 2, maxW, maxB, opts);
        return;
    }
    if (maxW + maxB >= 2) {
        SmallState init{};
        for (int j = 0; j < 2; j++) { init.c[j][0] = 'W'; init.c[j][1] = 'B'; init.sz[j] = 2; }
        DedupPool edgeFirst, loopFirst;
        applyEdgeCapture(p, bi, L, 0, 1, maxW, maxB, init, [&](const SmallState& s1) {
            withIntermediatePromsCols(p, bi, L, 0, 1, s1, [&](const SmallState& s1p) {
                edgeFirst.add(s1p, 2);
            });
        });
        for (int j = 0; j < 2; j++) {
            applyPieceXPawn(bi, L, j, maxW, maxB, init, [&](const SmallState& s1) {
                withIntermediatePromsCols(p, bi, L, 0, 1, s1, [&](const SmallState& s1p) {
                    loopFirst.add(s1p, 2);
                });
            });
        }
        for (int i = 0; i < edgeFirst.n; i++) {
            const SmallState& s1p = edgeFirst.st[i];
            applyEdgeCapture(p, bi, L, 0, 1, maxW, maxB, s1p, [&](const SmallState& s2) {
                finalizeSmall(p, bi, L, 2, s2, opts);
            });
            for (int j = 0; j < 2; j++) {
                applyPieceXPawn(bi, L, j, maxW, maxB, s1p, [&](const SmallState& s2) {
                    finalizeSmall(p, bi, L, 2, s2, opts);
                });
            }
        }
        for (int i = 0; i < loopFirst.n; i++) {
            applyEdgeCapture(p, bi, L, 0, 1, maxW, maxB, loopFirst.st[i], [&](const SmallState& s2) {
                finalizeSmall(p, bi, L, 2, s2, opts);
            });
        }
    }
    addGeneralRelaxation(p, bi, L, L + 1, 3, maxW, maxB, opts);
}

static void buildLen3Full(const Pos& p, const BoardInfo& bi, int L, int maxW, int maxB,
                          bool exactK2, OptList& opts) {
    opts.n = 0;
    int wIn = bi.colW[L] + bi.colW[L + 1] + bi.colW[L + 2];
    int bIn = bi.colB[L] + bi.colB[L + 1] + bi.colB[L + 2];
    if (wIn > 3 || bIn > 3 || maxW + maxB < 2) return;
    if (!exactK2) {
        addGeneralRelaxation(p, bi, L, L + 2, 2, maxW, maxB, opts);
        return;
    }
    // Exact k=2 on [L, L+1, L+2]: Order 0 = edge (0,1) then (1,2); Order 1 = edge (1,2) then (0,1).
    // CRITICAL OPTIMIZATION (100% exact): after Step 1 on (0,1), file 0 is NEVER touched by Step 2,
    // so we immediately match file 0 against goal[L+0] and ONLY enumerate intermediate proms on middle file 1!
    SmallState init{};
    for (int j = 0; j < 3; j++) { init.c[j][0] = 'W'; init.c[j][1] = 'B'; init.sz[j] = 2; }
    int edges[2][2] = {{0, 1}, {1, 2}};
    int outer[2] = {0, 2};
    for (int first = 0; first < 2; first++) {
        int e1a = edges[first][0], e1b = edges[first][1];
        int e2a = edges[1 - first][0], e2b = edges[1 - first][1];
        int outJ = outer[first];
        int outF = L + outJ;
        DedupPool midPool;
        applyEdgeCapture(p, bi, L, e1a, e1b, maxW, maxB, init, [&](const SmallState& s1) {
            // Quick check: outer file `outJ` MUST already be matchable by forward proms!
            int a, b, c, d, e, g;
            if (!matchColByProms(p, bi, outF, s1.c[outJ], s1.sz[outJ], a, b, c, d, e, g)) return;
            // Only intermediate proms on middle file j=1 affect Step 2!
            withIntermediatePromsCols(p, bi, L, 1, 1, s1, [&](const SmallState& s1p) {
                midPool.add(s1p, 3);
            });
        });
        for (int i = 0; i < midPool.n; i++) {
            applyEdgeCapture(p, bi, L, e2a, e2b, maxW, maxB, midPool.st[i], [&](const SmallState& s2) {
                finalizeSmall(p, bi, L, 3, s2, opts);
            });
        }
    }
    addGeneralRelaxation(p, bi, L, L + 2, 3, maxW, maxB, opts);
}

static bool ruleN3_ChainDP(const Pos& p, const BoardInfo& bi, bool exactK2 = true) {
    int maxW = bi.maxW, maxB = bi.maxB;
    if (maxW < 0 || maxB < 0) return true;

    // O(1) quick-reject: greedy adjacent-pair cover of incomplete columns (not == "WB")
    int minPairCaps = 0;
    for (int f = 0; f < 8; f++) {
        bool complete = (bi.colLen[f] == 2 && bi.col[f][0] == 'W' && bi.col[f][1] == 'B');
        if (!complete) { minPairCaps++; f++; }
    }
    if (minPairCaps > maxW + maxB) return true;

    // PHASE A (Ultra-fast ~1.5 us): build ONLY len=1 and len=2(k=1), run DFS!
    // If a solution exists using only len=1 and len=2(k=1), immediately ACCEPT (return false)!
    OptList comp[8][8];
    bool builtFull[8][8];
    memset(builtFull, 0, sizeof builtFull);
    for (int f = 0; f < 8; f++) { buildLen1(p, bi, f, maxW, maxB, comp[f][f]); builtFull[f][f] = true; }
    for (int f = 0; f < 7; f++) { buildLen2K1(p, bi, f, maxW, maxB, comp[f][f + 1]); }

    struct FastSolver {
        const BoardInfo& bi;
        OptList (*comp)[8];
        int maxW, maxB;
        bool dfsA(int f, int wu, int bu, int wt, int wl, int wd, int bt, int bl, int bd) {
            if (f == 8) {
                return wt >= bi.wProm && wl >= bi.wLB_prom && wd >= bi.wDB_prom &&
                       bt >= bi.bProm && bl >= bi.bLB_prom && bd >= bi.bDB_prom;
            }
            int rem = 8 - f;
            if (wt + rem < bi.wProm || wl + rem < bi.wLB_prom || wd + rem < bi.wDB_prom) return false;
            if (bt + rem < bi.bProm || bl + rem < bi.bLB_prom || bd + rem < bi.bDB_prom) return false;
            for (int R = f; R <= std::min(7, f + 1); R++) {
                const OptList& ol = comp[f][R];
                for (int i = 0; i < ol.n; i++) {
                    const CompOpt& o = ol.a[i];
                    if (wu + o.wUsed > maxW || bu + o.bUsed > maxB) continue;
                    if (dfsA(R + 1, wu + o.wUsed, bu + o.bUsed,
                             wt + o.wTot, wl + o.wLB, wd + o.wDB,
                             bt + o.bTot, bl + o.bLB, bd + o.bDB)) return true;
                }
            }
            return false;
        }
    } fastS{bi, comp, maxW, maxB};
    if (fastS.dfsA(0, 0, 0, 0, 0, 0, 0, 0, 0)) return false;

    // PHASE B (Lazy): extend len>=2 on demand ONLY when visited by DFS!
    struct FullSolver {
        const Pos& p;
        const BoardInfo& bi;
        OptList (*comp)[8];
        bool (*builtFull)[8];
        int maxW, maxB;
        bool exactK2;
        void ensure(int L, int R) {
            if (builtFull[L][R]) return;
            builtFull[L][R] = true;
            int len = R - L + 1;
            if (len == 2) extendLen2Full(p, bi, L, maxW, maxB, exactK2, comp[L][R]);
            else if (len == 3) buildLen3Full(p, bi, L, maxW, maxB, exactK2, comp[L][R]);
            else { comp[L][R].n = 0; addGeneralRelaxation(p, bi, L, R, len - 1, maxW, maxB, comp[L][R]); }
        }
        bool dfsB(int f, int wu, int bu, int wt, int wl, int wd, int bt, int bl, int bd) {
            if (f == 8) {
                return wt >= bi.wProm && wl >= bi.wLB_prom && wd >= bi.wDB_prom &&
                       bt >= bi.bProm && bl >= bi.bLB_prom && bd >= bi.bDB_prom;
            }
            int rem = 8 - f;
            if (wt + rem < bi.wProm || wl + rem < bi.wLB_prom || wd + rem < bi.wDB_prom) return false;
            if (bt + rem < bi.bProm || bl + rem < bi.bLB_prom || bd + rem < bi.bDB_prom) return false;
            int remCaps = (maxW - wu) + (maxB - bu);
            for (int R = f; R < 8; R++) {
                int len = R - f + 1;
                if (len - 1 > remCaps) break;
                ensure(f, R);
                const OptList& ol = comp[f][R];
                for (int i = 0; i < ol.n; i++) {
                    const CompOpt& o = ol.a[i];
                    if (wu + o.wUsed > maxW || bu + o.bUsed > maxB) continue;
                    if (dfsB(R + 1, wu + o.wUsed, bu + o.bUsed,
                             wt + o.wTot, wl + o.wLB, wd + o.wDB,
                             bt + o.bTot, bl + o.bLB, bd + o.bDB)) return true;
                }
            }
            return false;
        }
    } fullS{p, bi, comp, builtFull, maxW, maxB, exactK2};

    return !fullS.dfsB(0, 0, 0, 0, 0, 0, 0, 0, 0);
}

// -----------------------------------------------------------------------------
// Static predecessor test + 2-ply simple retro + RULE N4
// -----------------------------------------------------------------------------
static bool predStaticallyIllegal(const Pos& pred, bool useChainDP) {
    if (isStartPos(pred)) return false;
    const char* d = pred.d;
    int wk = findSq(d, 'K'), bk = findSq(d, 'k');
    if (wk < 0 || bk < 0) return true;
    if (cheb(wk, bk) <= 1) return true;
    int ktm = pred.wtm ? wk : bk;
    int kntm = pred.wtm ? bk : wk;
    if (isSquareAttacked(d, kntm, pred.wtm)) return true;
    if (countChecks(d, ktm) >= 3) return true;

    BoardInfo bi;
    computeBoardInfo(pred, bi);
    if (ruleN1_SealedAndCapped(pred, bi)) return true;
    if (ruleN2_PawnPromCap(pred, bi)) return true;
    if (useChainDP && ruleN3_ChainDP(pred, bi, true)) return true;
    return false;
}

static bool hasAnySimpleLastMove(const Pos& pos, bool epUnknown) {
    if (isStartPos(pos)) return true;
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
    if (cM & 8) locked[60] = locked[63] = true;
    if (cM & 4) locked[60] = locked[56] = true;
    if (cM & 2) locked[4] = locked[7] = true;
    if (cM & 1) locked[4] = locked[0] = true;
    auto validPred = [&](const char* pred) { return !isSquareAttacked(pred, stmKing, lastWhite); };

    if (!epUnknown && pos.ep != 0) {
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
                        int capOrigSq = (ty - back) * 8 + tx;
                        if (d[capPawnSq] == EMPTY && d[capOrigSq] == EMPTY) {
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
            if (ty == home && tx == 2 && d[home * 8 + 3] == myRook && d[home * 8 + 4] == EMPTY && d[home * 8 + 0] == EMPTY && d[home * 8 + 1] == EMPTY) {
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

static bool ruleN4_EnhancedRetro(const Pos& pos, bool posAlreadyPassedN123, bool useChainOnPred = true) {
    if (isStartPos(pos)) return false;
    const char* d = pos.d; bool wtm = pos.wtm, lastWhite = !wtm;
    int stmKing = findSq(d, wtm ? 'K' : 'k');
    int lastKing = findSq(d, lastWhite ? 'K' : 'k');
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
    if (cM & 8) locked[60] = locked[63] = true;
    if (cM & 4) locked[60] = locked[56] = true;
    if (cM & 2) locked[4] = locked[7] = true;
    if (cM & 1) locked[4] = locked[0] = true;

    auto checkPredFull = [&](const Pos& pred, bool epKnown) -> bool {
        if (isStartPos(pred)) return true;
        if (isSquareAttacked(pred.d, stmKing, lastWhite)) return false;
        if (predStaticallyIllegal(pred, useChainOnPred)) return false;
        if (!hasAnySimpleLastMove(pred, !epKnown)) return false;
        return true;
    };

    auto checkPredQuietNonPawn = [&](const Pos& pred, char pc, int fromSq) -> bool {
        if (isStartPos(pred)) return true;
        if (isSquareAttacked(pred.d, stmKing, lastWhite)) return false;
        int lk = (pc == 'K' || pc == 'k') ? fromSq : lastKing;
        if (countChecks(pred.d, lk) >= 3) return false;
        if (!posAlreadyPassedN123 || pc == 'B' || pc == 'b') {
            if (predStaticallyIllegal(pred, useChainOnPred)) return false;
        }
        if (!hasAnySimpleLastMove(pred, true)) return false;
        return true;
    };

    if (pos.ep != 0) {
        int ep = pos.ep, toSq = wtm ? ep + 8 : ep - 8, fromSq = wtm ? ep - 8 : ep + 8;
        char moved = lastWhite ? 'P' : 'p';
        if (d[toSq] != moved || d[ep] != EMPTY || d[fromSq] != EMPTY) return true;
        Pos pred = pos; pred.wtm = !wtm; pred.ep = 0;
        pred.d[toSq] = EMPTY; pred.d[fromSq] = moved;
        return !checkPredFull(pred, false);
    }

    // PASS 1: Quiet non-pawn unmoves first
    for (int toSq = 0; toSq < 64; toSq++) {
        char ch = d[toSq]; if (ch == EMPTY) continue;
        if (lastWhite ? !isW(ch) : !isB(ch)) continue;
        if (locked[toSq]) continue;
        char type = (char)(ch | 0x20);
        if (type == 'p') continue;
        int ty = toSq / 8, tx = toSq % 8;
        if (type == 'n') {
            for (auto& v : DN) {
                int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
                int from = fy * 8 + fx; if (d[from] != EMPTY || locked[from]) continue;
                Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[toSq] = EMPTY; pred.d[from] = ch;
                if (checkPredQuietNonPawn(pred, ch, from)) return false;
            }
        } else if (type == 'k') {
            if (lastKingLocked) continue;
            for (int dx = -1; dx <= 1; dx++) for (int dy = -1; dy <= 1; dy++) {
                if (!dx && !dy) continue;
                int fx = tx + dx, fy = ty + dy; if (!onB(fx, fy)) continue;
                int from = fy * 8 + fx; if (d[from] != EMPTY || locked[from]) continue;
                Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[toSq] = EMPTY; pred.d[from] = ch;
                if (checkPredQuietNonPawn(pred, ch, from)) return false;
            }
        } else {
            int dirs[8][2], nd = 0;
            if (type == 'b' || type == 'q') for (auto& v : DBQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            if (type == 'r' || type == 'q') for (auto& v : DRQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            for (int k = 0; k < nd; k++) for (int i = 1;; i++) {
                int fx = tx + i * dirs[k][0], fy = ty + i * dirs[k][1]; if (!onB(fx, fy)) break;
                int from = fy * 8 + fx; if (d[from] != EMPTY) break;
                if (locked[from]) continue;
                Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[toSq] = EMPTY; pred.d[from] = ch;
                if (checkPredQuietNonPawn(pred, ch, from)) return false;
            }
        }
    }

    // PASS 2: Irreversible unmoves (typed captures, pawns, promotions, castling, EP)
    const char stmCapChars[5] = { wtm ? 'Q' : 'q', wtm ? 'R' : 'r', wtm ? 'B' : 'b', wtm ? 'N' : 'n', wtm ? 'P' : 'p' };
    auto tryUncapture = [&](int fromSq, int toSq, char pc) -> bool {
        if (!canUncapture || locked[fromSq]) return false;
        Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[fromSq] = pc;
        int tr = toSq / 8;
        int nTypes = (tr >= 1 && tr <= 6 && canUncapturePawn) ? 5 : 4;
        for (int ti = 0; ti < nTypes; ti++) {
            pred.d[toSq] = stmCapChars[ti];
            if (checkPredFull(pred, false)) return true;
        }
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
                Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[toSq] = EMPTY; pred.d[qFrom] = myPawn;
                if (checkPredFull(pred, false)) return false;
            }
            if (canUncapture) for (int df = -1; df <= 1; df += 2) {
                int fx = tx + df; if (fx < 0 || fx > 7) continue;
                int cFrom = prePromRow * 8 + fx;
                if (d[cFrom] == EMPTY && !locked[cFrom]) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[cFrom] = myPawn;
                    for (int ti = 0; ti < 4; ti++) {
                        pred.d[toSq] = stmCapChars[ti];
                        if (checkPredFull(pred, false)) return false;
                    }
                }
            }
        }
        if (type == 'p') {
            int fy1 = ty + back;
            if (fy1 >= 1 && fy1 <= 6) {
                int from1 = fy1 * 8 + tx;
                if (d[from1] == EMPTY && !locked[from1]) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[toSq] = EMPTY; pred.d[from1] = myPawn;
                    if (checkPredFull(pred, false)) return false;
                }
            }
            int dblToRow = lastWhite ? 4 : 3;
            if (ty == dblToRow) {
                int mid = (ty + back) * 8 + tx, orig = (ty + 2 * back) * 8 + tx;
                if (d[mid] == EMPTY && d[orig] == EMPTY && !locked[orig] && !hasStrictlyLegalEP_sq(d, wtm, mid)) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[toSq] = EMPTY; pred.d[orig] = myPawn;
                    if (checkPredFull(pred, false)) return false;
                }
            }
            if (canUncapture && fy1 >= 1 && fy1 <= 6) for (int df = -1; df <= 1; df += 2) {
                int fx = tx + df; if (fx < 0 || fx > 7) continue;
                int fromC = fy1 * 8 + fx;
                if (d[fromC] == EMPTY && !locked[fromC]) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = 0; pred.d[fromC] = myPawn;
                    int nTypes = canUncapturePawn ? 5 : 4;
                    for (int ti = 0; ti < nTypes; ti++) {
                        pred.d[toSq] = stmCapChars[ti];
                        if (checkPredFull(pred, false)) return false;
                    }
                    int epCapRow = lastWhite ? 2 : 5;
                    if (canUncapturePawn && ty == epCapRow) {
                        int capPawnSq = (ty + back) * 8 + tx;
                        int capOrigSq = (ty - back) * 8 + tx;
                        if (d[capPawnSq] == EMPTY && d[capOrigSq] == EMPTY) {
                            Pos pe = pos; pe.wtm = !wtm; pe.ep = toSq;
                            pe.d[toSq] = EMPTY; pe.d[fromC] = myPawn; pe.d[capPawnSq] = wtm ? 'P' : 'p';
                            if (checkPredFull(pe, true)) return false;
                        }
                    }
                }
            }
        } else if (type == 'n') {
            for (auto& v : DN) {
                int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
                int from = fy * 8 + fx; if (d[from] == EMPTY && tryUncapture(from, toSq, ch)) return false;
            }
        } else if (type == 'k') {
            if (lastKingLocked) continue;
            for (int dx = -1; dx <= 1; dx++) for (int dy = -1; dy <= 1; dy++) {
                if (!dx && !dy) continue;
                int fx = tx + dx, fy = ty + dy; if (!onB(fx, fy)) continue;
                int from = fy * 8 + fx; if (d[from] == EMPTY && tryUncapture(from, toSq, ch)) return false;
            }
            int home = lastWhite ? 7 : 0; char myRook = lastWhite ? 'R' : 'r';
            if (ty == home && tx == 6 && d[home * 8 + 5] == myRook && d[home * 8 + 4] == EMPTY && d[home * 8 + 7] == EMPTY) {
                Pos pred = pos; pred.wtm = !wtm; pred.ep = 0;
                pred.d[home * 8 + 6] = EMPTY; pred.d[home * 8 + 5] = EMPTY;
                pred.d[home * 8 + 4] = ch; pred.d[home * 8 + 7] = myRook;
                if (!isSquareAttacked(pred.d, home * 8 + 4, wtm) && !isSquareAttacked(pred.d, home * 8 + 5, wtm) &&
                    !isSquareAttacked(pred.d, home * 8 + 6, wtm) && checkPredFull(pred, false)) return false;
            }
            if (ty == home && tx == 2 && d[home * 8 + 3] == myRook && d[home * 8 + 4] == EMPTY &&
                d[home * 8 + 0] == EMPTY && d[home * 8 + 1] == EMPTY) {
                Pos pred = pos; pred.wtm = !wtm; pred.ep = 0;
                pred.d[home * 8 + 2] = EMPTY; pred.d[home * 8 + 3] = EMPTY;
                pred.d[home * 8 + 4] = ch; pred.d[home * 8 + 0] = myRook;
                if (!isSquareAttacked(pred.d, home * 8 + 4, wtm) && !isSquareAttacked(pred.d, home * 8 + 3, wtm) &&
                    !isSquareAttacked(pred.d, home * 8 + 2, wtm) && checkPredFull(pred, false)) return false;
            }
        } else {
            int dirs[8][2], nd = 0;
            if (type == 'b' || type == 'q') for (auto& v : DBQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            if (type == 'r' || type == 'q') for (auto& v : DRQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            for (int k = 0; k < nd; k++) for (int i = 1;; i++) {
                int fx = tx + i * dirs[k][0], fy = ty + i * dirs[k][1]; if (!onB(fx, fy)) break;
                int from = fy * 8 + fx; if (d[from] != EMPTY) break;
                if (tryUncapture(from, toSq, ch)) return false;
            }
        }
    }
    return true;
}

static const char* RULE_NAMES[5] = {"PASS", "N1_SEALED_CAP", "N2_PAWN_PROM", "N3_CHAIN_DP", "N4_RETRO_ENH"};

static int runPipelineFast(const Pos& p) {
    BoardInfo bi; computeBoardInfo(p, bi);
    if (ruleN1_SealedAndCapped(p, bi)) return 1;
    if (ruleN2_PawnPromCap(p, bi)) return 2;
    if (ruleN3_ChainDP(p, bi, true)) return 3;
    if (ruleN4_EnhancedRetro(p, true, true)) return 4;
    return 0;
}

static double nowSec() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

int main(int argc, char** argv) {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
    std::string mode = (argc >= 2) ? argv[1] : "eval-pilot";
    char line[4096];

    if (mode == "classify-file" && argc >= 3) {
        FILE* f = fopen(argv[2], "rb");
        if (!f) { fprintf(stderr, "Cannot open %s\n", argv[2]); return 1; }
        int idx = 0;
        while (fgets(line, sizeof line, f)) {
            if (line[0] == '\n' || line[0] == '\r' || line[0] == 0) continue;
            Pos p; if (!readFEN(line, p)) continue;
            double t0 = nowSec();
            int r = runPipelineFast(p);
            double us = (nowSec() - t0) * 1e6;
            // Also compute independent flags
            BoardInfo bi; computeBoardInfo(p, bi);
            int f1 = ruleN1_SealedAndCapped(p, bi) ? 1 : 0;
            int f2 = ruleN2_PawnPromCap(p, bi) ? 1 : 0;
            int f3a = ruleN3_ChainDP(p, bi, false) ? 1 : 0;
            int f3b = ruleN3_ChainDP(p, bi, true) ? 1 : 0;
            int f4a = ruleN4_EnhancedRetro(p, false, false) ? 1 : 0;
            int f4b = (r != 0) ? 1 : 0;
            printf("%d\t%d\t%s\t%.2f\t%d\t%d\t%d\t%d\t%d\t%d\n", idx++, r, RULE_NAMES[r], us, f1, f2, f3a, f3b, f4a, f4b);
        }
        fclose(f);
        return 0;
    }

    if (mode == "eval-pilot") {
        int nChunks = (argc >= 3) ? atoi(argv[2]) : 10;
        bool doAblation = (argc >= 4 && std::string(argv[3]) == "--ablation");
        std::vector<Pos> survPos;
        std::vector<bool> survIll;
        std::vector<std::string> survReason;
        survPos.reserve((size_t)nChunks * 8400);
        for (int ci = 0; ci < nChunks; ci++) {
            char fn[256]; snprintf(fn, sizeof fn, "D:\\tools\\runs\\pilot1e7\\s1\\c%06d.s1.txt", ci);
            FILE* f = fopen(fn, "rb");
            if (!f) { fprintf(stderr, "Cannot open %s\n", fn); return 1; }
            while (fgets(line, sizeof line, f)) {
                char* pIll = strstr(line, " illegal: ");
                char* pUnk = strstr(line, " unknown: ");
                if (!pIll && !pUnk) continue;
                Pos p; if (!readFEN(line, p)) continue;
                survPos.push_back(p);
                survIll.push_back(pIll != nullptr);
                if (pIll) {
                    char* r = pIll + 10;
                    char* nl = strpbrk(r, "\r\n"); if (nl) *nl = 0;
                    char* fr = strstr(r, " forced:");
                    survReason.push_back(fr ? (std::string(r, fr - r) + " [forced]") : std::string(r));
                } else {
                    survReason.push_back("unknown");
                }
            }
            fclose(f);
        }

        double t0 = nowSec();
        long firstHit[5] = {0}, unkHit = 0;
        std::map<std::string, std::array<long, 6>> byReasonFirst;
        for (size_t i = 0; i < survPos.size(); i++) {
            int r = runPipelineFast(survPos[i]);
            firstHit[r]++;
            if (r != 0 && !survIll[i]) unkHit++;
            auto& a = byReasonFirst[survReason[i]];
            a[0]++;
            if (r != 0) { a[r]++; a[5]++; }
        }
        double dt = nowSec() - t0;
        long totSurv = (long)survPos.size();
        long totIll = 0; for (bool b : survIll) if (b) totIll++;
        long totUnk = totSurv - totIll;
        long totCaught = totSurv - firstHit[0];

        printf("=== PIPELINE EVAL on pilot1e7 chunks 0..%d (%ld surv: %ld ill, %ld unk) ===\n",
               nChunks - 1, totSurv, totIll, totUnk);
        printf("Total runtime: %.3f s  (%.2f us/pos, %.0f pos/s)\n", dt, 1e6 * dt / totSurv, totSurv / dt);
        printf("Union rejected: %ld / %ld stage-1 illegals (%.2f%%), %.2f%% of cprgen survivors; unknown hits = %ld\n",
               totCaught, totIll, 100.0 * totCaught / totIll, 100.0 * totCaught / totSurv, unkHit);
        printf("First-match breakdown:\n");
        for (int k = 1; k <= 4; k++) {
            printf("  %-15s: %7ld (%5.2f%% of ill, %5.2f%% of surv)\n",
                   RULE_NAMES[k], firstHit[k], 100.0 * firstHit[k] / totIll, 100.0 * firstHit[k] / totSurv);
        }
        printf("  %-15s: %7ld (%5.2f%% of surv)\n", "PASS", firstHit[0], 100.0 * firstHit[0] / totSurv);
        printf("\nBy Stage-1 Reason (first-match):\n");
        for (auto& kv : byReasonFirst) {
            auto& a = kv.second;
            printf("  %-42s tot=%7ld | rej=%7ld (%5.1f%%) | N1=%ld N2=%ld N3=%ld N4=%ld\n",
                   kv.first.c_str(), a[0], a[5], 100.0 * a[5] / a[0], a[1], a[2], a[3], a[4]);
        }

        if (doAblation) {
            // Independent marginal + timing per rule!
            const char* abNames[6] = {"N1_SEALED_CAP", "N2_PAWN_PROM", "N3a_CHAIN_K1", "N3b_CHAIN_K2", "N4a_RETRO_NO_CHAIN", "N4b_RETRO_FULL"};
            long abIll[6] = {0}, abUnk[6] = {0};
            double abSec[6] = {0};
            for (int k = 0; k < 6; k++) {
                double ts = nowSec();
                for (size_t i = 0; i < survPos.size(); i++) {
                    const Pos& p = survPos[i];
                    bool hit = false;
                    if (k == 0) { BoardInfo bi; computeBoardInfo(p, bi); hit = ruleN1_SealedAndCapped(p, bi); }
                    else if (k == 1) { BoardInfo bi; computeBoardInfo(p, bi); hit = ruleN2_PawnPromCap(p, bi); }
                    else if (k == 2) { BoardInfo bi; computeBoardInfo(p, bi); hit = ruleN3_ChainDP(p, bi, false); }
                    else if (k == 3) { BoardInfo bi; computeBoardInfo(p, bi); hit = ruleN3_ChainDP(p, bi, true); }
                    else if (k == 4) { hit = ruleN4_EnhancedRetro(p, false, false); }
                    else if (k == 5) { hit = (runPipelineFast(p) != 0); }
                    if (hit) { if (survIll[i]) abIll[k]++; else abUnk[k]++; }
                }
                abSec[k] = nowSec() - ts;
            }
            printf("\n=== MARGINAL ABLATION & PER-RULE TIMING (chunks 0..%d) ===\n", nChunks - 1);
            for (int k = 0; k < 6; k++) {
                printf("  %-20s: ill=%7ld (%5.2f%% of ill, %5.2f%% of surv) unk=%ld | %.2f us/pos (%.3fs)\n",
                       abNames[k], abIll[k], 100.0 * abIll[k] / totIll, 100.0 * abIll[k] / totSurv,
                       abUnk[k], 1e6 * abSec[k] / totSurv, abSec[k]);
            }
        }
        return 0;
    }

    if (mode == "verify-file" && argc >= 3) {
        FILE* f = fopen(argv[2], "rb");
        if (!f) { fprintf(stderr, "Cannot open %s\n", argv[2]); return 1; }
        double ts = nowSec();
        long n = 0, rej = 0, byR[5] = {0};
        while (fgets(line, sizeof line, f)) {
            if (line[0] == '\n' || line[0] == '\r' || line[0] == 0) continue;
            Pos p; if (!readFEN(line, p)) continue;
            n++;
            int r = runPipelineFast(p);
            byR[r]++;
            if (r != 0) {
                rej++;
                if (rej <= 10) {
                    char* nl = strpbrk(line, "\r\n"); if (nl) *nl = 0;
                    printf("  FALSE REJ (%s): %.120s\n", RULE_NAMES[r], line);
                }
            }
        }
        fclose(f);
        printf("File %s: n=%ld  FALSE_REJ=%ld (N1=%ld N2=%ld N3=%ld N4=%ld) | %.3fs (%.2f us/pos) | maxOpt=%d maxDedup=%d\n",
               argv[2], n, rej, byR[1], byR[2], byR[3], byR[4], nowSec() - ts, n ? 1e6 * (nowSec() - ts) / n : 0.0, G_MAX_OPT, G_MAX_DEDUP);
        return 0;
    }

    if (mode == "verify-legal") {
        auto testFile = [&](const char* path, const char* matchTok, const char* splitAfter, const char* label) {
            FILE* f = fopen(path, "rb");
            if (!f) { fprintf(stderr, "Cannot open %s\n", path); return; }
            double ts = nowSec();
            long n = 0, rej = 0, byR[5] = {0};
            while (fgets(line, sizeof line, f)) {
                if (matchTok && !strstr(line, matchTok)) continue;
                const char* fenPtr = line;
                if (splitAfter) {
                    const char* sp = strstr(line, splitAfter);
                    if (!sp) continue;
                    fenPtr = sp + strlen(splitAfter);
                    while (*fenPtr == ' ') fenPtr++;
                }
                Pos p; if (!readFEN(fenPtr, p)) continue;
                n++;
                int r = runPipelineFast(p);
                byR[r]++;
                if (r != 0) {
                    rej++;
                    if (rej <= 10) {
                        char* nl = strpbrk(line, "\r\n"); if (nl) *nl = 0;
                        printf("  FALSE REJ (%s, %s): %.120s\n", label, RULE_NAMES[r], fenPtr);
                    }
                }
            }
            fclose(f);
            printf("  %-34s: n=%7ld  FALSE_REJ=%ld (N1=%ld N2=%ld N3=%ld N4=%ld) | %.3fs (%.2f us/pos)\n",
                   label, n, rej, byR[1], byR[2], byR[3], byR[4], nowSec() - ts, n ? 1e6 * (nowSec() - ts) / n : 0.0);
        };
        printf("=== ZERO FALSE REJECTION VERIFICATION (ALL PROVEN-LEGAL CORPORA) ===\n");
        testFile("external\\ChessPositionRanking\\Texel.out.94903", " legal:", nullptr, "Tromp 1M #1 (Texel.out.94903)");
        testFile("external\\ChessPositionRanking\\Texel.out.95544", " legal:", nullptr, "Tromp 1M #2 (Texel.out.95544)");
        testFile("D:\\tools\\runs\\pilot1e7\\results\\s2_results.txt", " legal:", nullptr, "Pilot 1e7 Stage-2 (s2_results)");
        testFile("experiments\\022-pilot-unknowns\\pass1_summary.txt", " legal:", "|", "Pilot 1e7 Resolved 23 (022)");
        testFile("experiments\\009-pilot-10k\\texel_final_out.txt", " legal:", nullptr, "Pilot 10k Legal (009)");
        if (argc >= 3 && std::string(argv[2]) == "--with-100k-games") {
            testFile("external\\ChessPositionRanking\\sortedRnd100kLegalFENs", nullptr, nullptr, "Tromp 100k Random Games");
        }
        if (argc >= 3 && std::string(argv[2]) == "--with-1m-games") {
            testFile("external\\ChessPositionRanking\\sortedRnd1mLegalFENs", nullptr, nullptr, "Tromp 1M Random Games");
        }
        printf("Peak stack usage: maxOptList=%d/256, maxDedupPool=%d/256\n", G_MAX_OPT, G_MAX_DEDUP);
        return 0;
    }

    fprintf(stderr, "Usage: prefilters [eval-pilot [nChunks] [--ablation] | verify-legal [--with-1m-games] | classify-file <fenFile>]\n");
    return 1;
}
