// cert_engine.cpp -- Experiment 039: General Formally Sound Hard-Position Illegality Certifier
//
// Proves chess position illegality under DECISIONS.md D1 (4-field FEN, historical castling,
// strictly legal en passant) with ZERO hardcoded FENs or position-specific hacks.
//
// Architecture (all theorems formally proved in proofs.md):
//   Layer 0: Basic D1 legality + N1 (material, dead trapped bishops, sealed home-rank bishops,
//            capped opposing-file event bound) + N2 (per-color static-blocked pawn/prom assignment).
//   Layer 1: Direct Static Forced-Sealed-Promotion Routing (L1_FORCED_SEALED_PROM_ROUTING).
//   Layer 2: Clean-Room Exhaustive Proof-Kernel Enumerator (NO C12 tie bug, tracks all 16 pawn IDs,
//            includes pawnXPawn, pawnXPiece, pawnXPieceProm, pawnXPromPawn, pawnXPromPawnProm,
//            pieceXPawn [soundly covering pieceXPromPawn], pieceXPiece, and pre-capture-prom fwd proms)
//            coupled with:
//              - Exact 8-bit bitmask Rank-Interval & En-Passant-Safe CSP
//              - Temporal Precedence DAG (L1-L7) with exact cycle extraction
//              - Space-Time Entry Cage BFS (L8a: full [0,t*] and single-square [t0,t*])
//              - Post-Promotion Exit Cage + Exit-Cycle + Exact Max-Flow Promotion-Type Matching (L8b)
//              - Selective rank-domain case splitting when interval bounds alone do not refute
//   Layer 3: C9-Safe 1-Ply Retrograde Branching (when 0 <= k <= max_retro_branch legal predecessors).
//
// Outputs structured JSON certificates for every ILLEGAL verdict, or UNKNOWN (never guessing).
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
#include <unordered_set>
#include <algorithm>
#include <sstream>
#include <chrono>
#include <iostream>
#include <fstream>
#ifdef _WIN32
#include <windows.h>
#endif

// ============================================================================
// Basic Board Coordinates & Utilities (y=0 is rank 1 .. y=7 is rank 8, sq=y*8+x)
// ============================================================================
static const char EMPTY = '.';
static inline bool isW(char c) { return c >= 'A' && c <= 'Z'; }
static inline bool isB(char c) { return c >= 'a' && c <= 'z'; }
static inline bool onB(int x, int y) { return x >= 0 && x < 8 && y >= 0 && y < 8; }
static inline int mkSq(int x, int y) { return y * 8 + x; }
static inline int sqX(int sq) { return sq & 7; }
static inline int sqY(int sq) { return sq >> 3; }
static inline bool isLightSq(int sq) { return ((sqX(sq) + sqY(sq)) & 1) == 1; }
static inline bool isDarkSq(int sq) { return ((sqX(sq) + sqY(sq)) & 1) == 0; }
static inline int cheb(int a, int b) { return std::max(abs(sqX(a) - sqX(b)), abs(sqY(a) - sqY(b))); }

static std::string sqName(int sq) {
    if (sq < 0 || sq >= 64) return "-";
    std::string s(2, ' ');
    s[0] = (char)('a' + sqX(sq));
    s[1] = (char)('1' + sqY(sq));
    return s;
}

static const int DN[8][2] = {{2,1},{1,2},{-1,2},{-2,1},{-2,-1},{-1,-2},{1,-2},{2,-1}};
static const int DBQ[4][2] = {{1,1},{-1,1},{-1,-1},{1,-1}};
static const int DRQ[4][2] = {{1,0},{0,1},{-1,0},{0,-1}};
static const int DKQ[8][2] = {{1,0},{0,1},{-1,0},{0,-1},{1,1},{-1,1},{-1,-1},{1,-1}};

// Start board in y=0 (rank 1) .. y=7 (rank 8) order
static const char* START_BOARD =
    "RNBQKBNR"
    "PPPPPPPP"
    "........"
    "........"
    "........"
    "........"
    "pppppppp"
    "rnbqkbnr";

enum PieceColor { WHITE = 0, BLACK = 1 };
enum PType { PT_Q = 0, PT_R = 1, PT_DB = 2, PT_LB = 3, PT_N = 4, PT_P = 5, PT_K = 6, PT_NONE = 7 };

static const char* ptName(int pt) {
    static const char* names[8] = {"Q", "R", "DB", "LB", "N", "P", "K", "-"};
    return (pt >= 0 && pt < 8) ? names[pt] : "?";
}

static std::string jsonEscape(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 8);
    for (char c : s) {
        if (c == '\\') out += "\\\\";
        else if (c == '"') out += "\\\"";
        else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else if (c == '\t') out += "\\t";
        else out += c;
    }
    return out;
}

struct Pos {
    char d[64];
    bool wtm = true;
    int castle = 0; // bit0 q, bit1 k, bit2 Q, bit3 K
    int ep = -1;    // -1 = none, else sq (y=5 for wtm, y=2 for btm)
};

static bool readFEN(const std::string& line, Pos& p) {
    std::istringstream iss(line);
    std::string board, stm, cs, eps;
    if (!(iss >> board >> stm >> cs >> eps)) return false;
    memset(p.d, EMPTY, 64);
    int y = 7, x = 0;
    for (char c : board) {
        if (c == '/') {
            if (x != 8 || y == 0) return false;
            y--; x = 0;
        } else if (c >= '1' && c <= '8') {
            x += (c - '0');
            if (x > 8) return false;
        } else {
            if (x >= 8 || y < 0) return false;
            if (!strchr("PNBRQKpnbrqk", c)) return false;
            p.d[mkSq(x, y)] = c;
            x++;
        }
    }
    if (y != 0 || x != 8) return false;
    if (stm == "w") p.wtm = true;
    else if (stm == "b") p.wtm = false;
    else return false;

    p.castle = 0;
    if (cs != "-") {
        for (char c : cs) {
            if (c == 'K') p.castle |= 8;
            else if (c == 'Q') p.castle |= 4;
            else if (c == 'k') p.castle |= 2;
            else if (c == 'q') p.castle |= 1;
            else return false;
        }
    }
    p.ep = -1;
    if (eps != "-") {
        if (eps.size() != 2) return false;
        int ex = eps[0] - 'a', ey = eps[1] - '1';
        if (!onB(ex, ey)) return false;
        p.ep = mkSq(ex, ey);
    }
    return true;
}

static std::string toFEN4(const Pos& p) {
    std::string s;
    for (int y = 7; y >= 0; y--) {
        int empty = 0;
        for (int x = 0; x < 8; x++) {
            char c = p.d[mkSq(x, y)];
            if (c == EMPTY) empty++;
            else {
                if (empty) { s += (char)('0' + empty); empty = 0; }
                s += c;
            }
        }
        if (empty) s += (char)('0' + empty);
        if (y > 0) s += '/';
    }
    s += p.wtm ? " w " : " b ";
    if (p.castle == 0) s += '-';
    else {
        if (p.castle & 8) s += 'K';
        if (p.castle & 4) s += 'Q';
        if (p.castle & 2) s += 'k';
        if (p.castle & 1) s += 'q';
    }
    s += ' ';
    s += (p.ep >= 0) ? sqName(p.ep) : "-";
    return s;
}

static inline bool isStartPos(const Pos& p) {
    return p.wtm && p.castle == 15 && p.ep == -1 && memcmp(p.d, START_BOARD, 64) == 0;
}

static inline int findSq(const char* d, char c) {
    for (int i = 0; i < 64; i++) if (d[i] == c) return i;
    return -1;
}

static bool isSquareAttacked(const char* d, int sq, bool byWhite) {
    int kx = sqX(sq), ky = sqY(sq);
    char P = byWhite ? 'P' : 'p', N = byWhite ? 'N' : 'n', B = byWhite ? 'B' : 'b',
         R = byWhite ? 'R' : 'r', Q = byWhite ? 'Q' : 'q', K = byWhite ? 'K' : 'k';
    int py = byWhite ? ky - 1 : ky + 1;
    if (py >= 0 && py < 8) {
        if (kx > 0 && d[mkSq(kx - 1, py)] == P) return true;
        if (kx < 7 && d[mkSq(kx + 1, py)] == P) return true;
    }
    for (auto& v : DN) {
        int x = kx + v[0], y = ky + v[1];
        if (onB(x, y) && d[mkSq(x, y)] == N) return true;
    }
    for (auto& v : DKQ) {
        int x = kx + v[0], y = ky + v[1];
        if (onB(x, y) && d[mkSq(x, y)] == K) return true;
    }
    for (auto& v : DBQ) {
        for (int i = 1;; i++) {
            int x = kx + i * v[0], y = ky + i * v[1];
            if (!onB(x, y)) break;
            char c = d[mkSq(x, y)];
            if (c != EMPTY) { if (c == B || c == Q) return true; break; }
        }
    }
    for (auto& v : DRQ) {
        for (int i = 1;; i++) {
            int x = kx + i * v[0], y = ky + i * v[1];
            if (!onB(x, y)) break;
            char c = d[mkSq(x, y)];
            if (c != EMPTY) { if (c == R || c == Q) return true; break; }
        }
    }
    return false;
}

static int countChecks(const char* d, int kingSq) {
    int kx = sqX(kingSq), ky = sqY(kingSq), n = 0;
    bool onW = (d[kingSq] == 'K');
    char P = onW ? 'p' : 'P', N = onW ? 'n' : 'N', B = onW ? 'b' : 'B',
         R = onW ? 'r' : 'R', Q = onW ? 'q' : 'Q';
    int py = onW ? ky + 1 : ky - 1;
    if (py >= 0 && py < 8) {
        if (kx > 0 && d[mkSq(kx - 1, py)] == P) n++;
        if (kx < 7 && d[mkSq(kx + 1, py)] == P) n++;
    }
    for (auto& v : DN) {
        int x = kx + v[0], y = ky + v[1];
        if (onB(x, y) && d[mkSq(x, y)] == N) n++;
    }
    for (auto& v : DBQ) {
        for (int i = 1;; i++) {
            int x = kx + i * v[0], y = ky + i * v[1];
            if (!onB(x, y)) break;
            char c = d[mkSq(x, y)];
            if (c != EMPTY) { if (c == B || c == Q) n++; break; }
        }
    }
    for (auto& v : DRQ) {
        for (int i = 1;; i++) {
            int x = kx + i * v[0], y = ky + i * v[1];
            if (!onB(x, y)) break;
            char c = d[mkSq(x, y)];
            if (c != EMPTY) { if (c == R || c == Q) n++; break; }
        }
    }
    return n;
}

static bool hasStrictlyLegalEP_sq(const char* d, bool wtm, int ep) {
    if (ep < 0) return true;
    int ex = sqX(ep), ey = sqY(ep);
    int capPawnSq, origSq;
    if (wtm) {
        if (ey != 5) return false;
        capPawnSq = mkSq(ex, 4);
        origSq = mkSq(ex, 6);
        if (d[ep] != EMPTY || d[origSq] != EMPTY || d[capPawnSq] != 'p') return false;
    } else {
        if (ey != 2) return false;
        capPawnSq = mkSq(ex, 3);
        origSq = mkSq(ex, 1);
        if (d[ep] != EMPTY || d[origSq] != EMPTY || d[capPawnSq] != 'P') return false;
    }
    char myP = wtm ? 'P' : 'p';
    int myKing = findSq(d, wtm ? 'K' : 'k');
    if (myKing < 0) return false;
    for (int df = -1; df <= 1; df += 2) {
        int fx = ex + df;
        if (fx < 0 || fx > 7) continue;
        int from = mkSq(fx, sqY(capPawnSq));
        if (d[from] != myP) continue;
        char t[64];
        memcpy(t, d, 64);
        t[from] = EMPTY; t[capPawnSq] = EMPTY; t[ep] = myP;
        if (!isSquareAttacked(t, myKing, !wtm)) return true;
    }
    return false;
}

static std::vector<int> moveNeighbors(int pt, int sq) {
    std::vector<int> out;
    int x = sqX(sq), y = sqY(sq);
    if (pt == PT_N) {
        for (auto& v : DN) if (onB(x + v[0], y + v[1])) out.push_back(mkSq(x + v[0], y + v[1]));
    } else if (pt == PT_DB || pt == PT_LB) {
        for (auto& v : DBQ) if (onB(x + v[0], y + v[1])) out.push_back(mkSq(x + v[0], y + v[1]));
    } else if (pt == PT_R) {
        for (auto& v : DRQ) if (onB(x + v[0], y + v[1])) out.push_back(mkSq(x + v[0], y + v[1]));
    } else if (pt == PT_Q || pt == PT_K) {
        for (auto& v : DKQ) if (onB(x + v[0], y + v[1])) out.push_back(mkSq(x + v[0], y + v[1]));
    }
    return out;
}

static bool isOrigSquareOf(int color, int pt, int sq) {
    if (color == WHITE) {
        if (pt == PT_K) return sq == mkSq(4, 0);
        if (pt == PT_Q) return sq == mkSq(3, 0);
        if (pt == PT_R) return sq == mkSq(0, 0) || sq == mkSq(7, 0);
        if (pt == PT_DB) return sq == mkSq(2, 0);
        if (pt == PT_LB) return sq == mkSq(5, 0);
        if (pt == PT_N) return sq == mkSq(1, 0) || sq == mkSq(6, 0);
    } else {
        if (pt == PT_K) return sq == mkSq(4, 7);
        if (pt == PT_Q) return sq == mkSq(3, 7);
        if (pt == PT_R) return sq == mkSq(0, 7) || sq == mkSq(7, 7);
        if (pt == PT_LB) return sq == mkSq(2, 7);
        if (pt == PT_DB) return sq == mkSq(5, 7);
        if (pt == PT_N) return sq == mkSq(1, 7) || sq == mkSq(6, 7);
    }
    return false;
}

static int charToPType(char c, int sq) {
    char lc = (char)(c | 0x20);
    if (lc == 'q') return PT_Q;
    if (lc == 'r') return PT_R;
    if (lc == 'b') return isLightSq(sq) ? PT_LB : PT_DB;
    if (lc == 'n') return PT_N;
    if (lc == 'p') return PT_P;
    if (lc == 'k') return PT_K;
    return PT_NONE;
}

// ============================================================================
// Static Board Info (Lemma 0.1 - 0.3 & N1/N2)
// ============================================================================
struct BoardInfo {
    int cnt[2][7]; // Q, R, DB, LB, N, P, K
    int tot[2], miss[2]; // miss[0]=bCaps (white missing), miss[1]=wCaps (black missing)
    int caps;
    bool blocked[64];       // Lemma 0.1 static obstacles (unmoved pawns + castling K/R + sealed orig bishops)
    bool unmovedPawn[2][8]; // [color][file]
    bool deadTrapB[2][2];   // [color][0=DB, 1=LB]: original bishop trapped & missing -> forced Piece x B
    int deadTrapCnt[2];     // white dead trapped bishops (bCaps spent), black dead trapped bishops (wCaps spent)
    int maxCapsPawn[2];     // [0]=maxW (bCaps - wDeadTrap), [1]=maxB (wCaps - bDeadTrap)
    bool sealedPromSq[2][8];// [color][file]: prom sq (f,7) for W / (f,0) for B diagonally sealed by enemy unmoved pawns
    int reqSealedB[2][2];   // [color][0=DB, 1=LB]
    int minPromB[2][2];     // [color][0=DB, 1=LB]
    int minPromOther[2];
    int minPromTot[2];
    int px[2];              // max dead pawns
    int minRooks[2];        // castling-locked rooks
    // Goal pawn columns (bottom to top, rank 2..7)
    int gColLen[8];
    int gColColor[8][6];
    int gColY[8][6];
    int gColCnt[2][8];
    int nOpp;
};

static void computeBoardInfo(const Pos& p, BoardInfo& bi) {
    memset(&bi, 0, sizeof bi);
    const char* d = p.d;
    for (int sq = 0; sq < 64; sq++) {
        char c = d[sq];
        if (c == EMPTY) continue;
        int col = isW(c) ? WHITE : BLACK;
        int pt = charToPType(c, sq);
        if (pt < 7) bi.cnt[col][pt]++;
    }
    for (int c = 0; c < 2; c++) {
        bi.tot[c] = 0;
        for (int t = 0; t < 7; t++) bi.tot[c] += bi.cnt[c][t];
        bi.miss[c] = 16 - bi.tot[c];
    }
    bi.caps = bi.miss[WHITE] + bi.miss[BLACK];

    for (int f = 0; f < 8; f++) {
        if (d[mkSq(f, 1)] == 'P') { bi.blocked[mkSq(f, 1)] = true; bi.unmovedPawn[WHITE][f] = true; }
        if (d[mkSq(f, 6)] == 'p') { bi.blocked[mkSq(f, 6)] = true; bi.unmovedPawn[BLACK][f] = true; }
    }
    if (p.castle & 8) { bi.blocked[mkSq(4, 0)] = bi.blocked[mkSq(7, 0)] = true; bi.minRooks[WHITE]++; }
    if (p.castle & 4) { bi.blocked[mkSq(4, 0)] = bi.blocked[mkSq(0, 0)] = true; bi.minRooks[WHITE]++; }
    if (p.castle & 2) { bi.blocked[mkSq(4, 7)] = bi.blocked[mkSq(7, 7)] = true; bi.minRooks[BLACK]++; }
    if (p.castle & 1) { bi.blocked[mkSq(4, 7)] = bi.blocked[mkSq(0, 7)] = true; bi.minRooks[BLACK]++; }

    // Trapped original bishops: if present on home square, permanently blocked; if absent, dead trapped!
    if (bi.unmovedPawn[WHITE][1] && bi.unmovedPawn[WHITE][3]) {
        if (d[mkSq(2, 0)] == 'B') bi.blocked[mkSq(2, 0)] = true;
        else { bi.deadTrapB[WHITE][0] = true; bi.deadTrapCnt[WHITE]++; }
    }
    if (bi.unmovedPawn[WHITE][4] && bi.unmovedPawn[WHITE][6]) {
        if (d[mkSq(5, 0)] == 'B') bi.blocked[mkSq(5, 0)] = true;
        else { bi.deadTrapB[WHITE][1] = true; bi.deadTrapCnt[WHITE]++; }
    }
    if (bi.unmovedPawn[BLACK][1] && bi.unmovedPawn[BLACK][3]) {
        if (d[mkSq(2, 7)] == 'b') bi.blocked[mkSq(2, 7)] = true;
        else { bi.deadTrapB[BLACK][1] = true; bi.deadTrapCnt[BLACK]++; }
    }
    if (bi.unmovedPawn[BLACK][4] && bi.unmovedPawn[BLACK][6]) {
        if (d[mkSq(5, 7)] == 'b') bi.blocked[mkSq(5, 7)] = true;
        else { bi.deadTrapB[BLACK][0] = true; bi.deadTrapCnt[BLACK]++; }
    }

    bi.maxCapsPawn[WHITE] = bi.miss[WHITE] - bi.deadTrapCnt[WHITE];
    bi.maxCapsPawn[BLACK] = bi.miss[BLACK] - bi.deadTrapCnt[BLACK];

    for (int f = 0; f < 8; f++) {
        bi.sealedPromSq[WHITE][f] = (f == 0 || bi.unmovedPawn[BLACK][f - 1]) && (f == 7 || bi.unmovedPawn[BLACK][f + 1]);
        bi.sealedPromSq[BLACK][f] = (f == 0 || bi.unmovedPawn[WHITE][f - 1]) && (f == 7 || bi.unmovedPawn[WHITE][f + 1]);
        if (bi.sealedPromSq[WHITE][f] && d[mkSq(f, 7)] == 'B') {
            bi.reqSealedB[WHITE][isLightSq(mkSq(f, 7)) ? 1 : 0]++;
        }
        if (bi.sealedPromSq[BLACK][f] && d[mkSq(f, 0)] == 'b') {
            bi.reqSealedB[BLACK][isLightSq(mkSq(f, 0)) ? 1 : 0]++;
        }
    }

    for (int c = 0; c < 2; c++) {
        int oDB = bi.deadTrapB[c][0] ? 0 : 1;
        int oLB = bi.deadTrapB[c][1] ? 0 : 1;
        bi.minPromB[c][0] = std::max(bi.reqSealedB[c][0], std::max(0, bi.cnt[c][PT_DB] - oDB));
        bi.minPromB[c][1] = std::max(bi.reqSealedB[c][1], std::max(0, bi.cnt[c][PT_LB] - oLB));
        bi.minPromOther[c] = std::max(0, bi.cnt[c][PT_Q] - 1) + std::max(0, bi.cnt[c][PT_R] - 2) + std::max(0, bi.cnt[c][PT_N] - 2);
        bi.minPromTot[c] = bi.minPromB[c][0] + bi.minPromB[c][1] + bi.minPromOther[c];
        bi.px[c] = 8 - bi.cnt[c][PT_P] - bi.minPromTot[c];
    }

    bi.nOpp = 0;
    for (int f = 0; f < 8; f++) {
        int n = 0;
        for (int y = 1; y <= 6; y++) {
            char ch = d[mkSq(f, y)];
            if (ch == 'P') { bi.gColColor[f][n] = WHITE; bi.gColY[f][n] = y; n++; bi.gColCnt[WHITE][f]++; }
            else if (ch == 'p') { bi.gColColor[f][n] = BLACK; bi.gColY[f][n] = y; n++; bi.gColCnt[BLACK][f]++; }
        }
        bi.gColLen[f] = n;
        for (int i = 0; i + 1 < n; i++) {
            if (bi.gColColor[f][i] == WHITE && bi.gColColor[f][i + 1] == BLACK) { bi.nOpp++; break; }
        }
    }
}

// ============================================================================
// Certificate / Result Structures
// ============================================================================
struct CertResult {
    bool illegal = false;
    std::string reason;
    std::string certJson; // valid JSON object when illegal == true, else "null"
};

struct Config {
    uint64_t maxNodes = 20000000ULL;
    uint64_t maxKernels = 200000ULL;
    int maxRetroBranch = 4;
    int maxRankBranches = 64;
    int maxClassesInCert = 64;
};

// ============================================================================
// Layer 0: Basic D1 Checks + N1 + N2
// ============================================================================
static bool checkLayer0(const Pos& p, const BoardInfo& bi, CertResult& out) {
    auto mkStatic = [&](const std::string& ruleId, const std::string& detail) {
        out.illegal = true;
        out.reason = "STATIC_D1";
        std::ostringstream ss;
        ss << "{\"type\":\"STATIC_D1\",\"rule_id\":\"" << jsonEscape(ruleId)
           << "\",\"detail\":\"" << jsonEscape(detail) << "\"}";
        out.certJson = ss.str();
        return true;
    };

    if (bi.cnt[WHITE][PT_K] != 1 || bi.cnt[BLACK][PT_K] != 1)
        return mkStatic("D1_KING_COUNT", "Each side must have exactly one king");
    for (int f = 0; f < 8; f++) {
        if (p.d[mkSq(f, 0)] == 'P' || p.d[mkSq(f, 0)] == 'p' ||
            p.d[mkSq(f, 7)] == 'P' || p.d[mkSq(f, 7)] == 'p')
            return mkStatic("D1_PAWN_BACK_RANK", "Pawn on rank 1 or 8");
    }
    if ((p.castle & 8) && (p.d[mkSq(4, 0)] != 'K' || p.d[mkSq(7, 0)] != 'R'))
        return mkStatic("D1_CASTLE_PIECE", "Missing king or rook for K castling right");
    if ((p.castle & 4) && (p.d[mkSq(4, 0)] != 'K' || p.d[mkSq(0, 0)] != 'R'))
        return mkStatic("D1_CASTLE_PIECE", "Missing king or rook for Q castling right");
    if ((p.castle & 2) && (p.d[mkSq(4, 7)] != 'k' || p.d[mkSq(7, 7)] != 'r'))
        return mkStatic("D1_CASTLE_PIECE", "Missing king or rook for k castling right");
    if ((p.castle & 1) && (p.d[mkSq(4, 7)] != 'k' || p.d[mkSq(0, 7)] != 'r'))
        return mkStatic("D1_CASTLE_PIECE", "Missing king or rook for q castling right");

    int wk = findSq(p.d, 'K'), bk = findSq(p.d, 'k');
    if (cheb(wk, bk) <= 1)
        return mkStatic("D1_ADJACENT_KINGS", "Kings are adjacent: " + sqName(wk) + "," + sqName(bk));
    int kntm = p.wtm ? bk : wk;
    int ktm  = p.wtm ? wk : bk;
    if (isSquareAttacked(p.d, kntm, p.wtm))
        return mkStatic("D1_NTM_IN_CHECK", "Side not to move is in check at " + sqName(kntm));
    int nChk = countChecks(p.d, ktm);
    if (nChk >= 3)
        return mkStatic("D1_TRIPLE_CHECK", "Side to move in " + std::to_string(nChk) + "-fold check at " + sqName(ktm));
    if (p.ep >= 0 && !hasStrictlyLegalEP_sq(p.d, p.wtm, p.ep))
        return mkStatic("D1_ILLEGAL_EP", "En passant square " + sqName(p.ep) + " has no strictly legal EP capture or invalid geometry");

    if (bi.tot[WHITE] > 16 || bi.tot[BLACK] > 16 || bi.px[WHITE] < 0 || bi.px[BLACK] < 0 ||
        bi.maxCapsPawn[WHITE] < 0 || bi.maxCapsPawn[BLACK] < 0)
        return mkStatic("N1_MATERIAL_BUDGET", "Material, promotion, or dead-trapped-bishop budget exceeded");

    for (int f = 0; f < 8; f++) {
        if (f != 2 && f != 5 && p.d[mkSq(f, 0)] == 'B' && bi.sealedPromSq[BLACK][f])
            return mkStatic("N1_SEALED_HOME_BISHOP", "White bishop sealed on home rank at " + sqName(mkSq(f, 0)));
        if (f != 2 && f != 5 && p.d[mkSq(f, 7)] == 'b' && bi.sealedPromSq[WHITE][f])
            return mkStatic("N1_SEALED_HOME_BISHOP", "Black bishop sealed on home rank at " + sqName(mkSq(f, 7)));
    }
    int maxEvents = std::min(bi.px[WHITE], bi.maxCapsPawn[WHITE]) + std::min(bi.px[BLACK], bi.maxCapsPawn[BLACK])
                  + bi.maxCapsPawn[WHITE] + bi.maxCapsPawn[BLACK];
    if (8 - bi.nOpp > maxEvents)
        return mkStatic("N1_OPPOSING_EVENT_BOUND", "8 - nOpp=" + std::to_string(8 - bi.nOpp) + " > maxEvents=" + std::to_string(maxEvents));

    // N2: Per-color static-blocked minimum-capture pawn+prom assignment
    const int INF = 100;
    for (int c = 0; c < 2; c++) {
        int maxC = bi.maxCapsPawn[1 - c];
        int dist[8][8][8];
        for (int s = 0; s < 8; s++) {
            for (int y = 0; y < 8; y++) for (int x = 0; x < 8; x++) dist[s][y][x] = INF;
            if (c == WHITE) {
                dist[s][1][s] = 0;
                for (int y = 2; y <= 7; y++) {
                    for (int x = 0; x < 8; x++) {
                        if (bi.blocked[mkSq(x, y)]) continue;
                        int best = dist[s][y - 1][x];
                        if (x > 0) best = std::min(best, dist[s][y - 1][x - 1] + 1);
                        if (x < 7) best = std::min(best, dist[s][y - 1][x + 1] + 1);
                        dist[s][y][x] = best;
                    }
                }
            } else {
                dist[s][6][s] = 0;
                for (int y = 5; y >= 0; y--) {
                    for (int x = 0; x < 8; x++) {
                        if (bi.blocked[mkSq(x, y)]) continue;
                        int best = dist[s][y + 1][x];
                        if (x > 0) best = std::min(best, dist[s][y + 1][x - 1] + 1);
                        if (x < 7) best = std::min(best, dist[s][y + 1][x + 1] + 1);
                        dist[s][y][x] = best;
                    }
                }
            }
        }
        int promY = (c == WHITE) ? 7 : 0, startY = (c == WHITE) ? 1 : 6;
        char myP = (c == WHITE) ? 'P' : 'p', myB = (c == WHITE) ? 'B' : 'b';
        int items[16][8], nItems = 0;
        for (int sq = 8; sq < 56; sq++) {
            if (p.d[sq] != myP) continue;
            int x = sqX(sq), y = sqY(sq);
            for (int s = 0; s < 8; s++) items[nItems][s] = (y == startY) ? (s == x ? 0 : INF) : dist[s][y][x];
            nItems++;
        }
        for (int f = 0; f < 8; f++) {
            int psq = mkSq(f, promY);
            if (bi.sealedPromSq[c][f] && p.d[psq] == myB) {
                for (int s = 0; s < 8; s++) items[nItems][s] = dist[s][promY][f];
                nItems++;
            }
        }
        int costLB[8], costDB[8], costAny[8];
        for (int s = 0; s < 8; s++) {
            costLB[s] = costDB[s] = costAny[s] = INF;
            for (int f = 0; f < 8; f++) {
                int psq = mkSq(f, promY);
                if (bi.blocked[psq]) continue;
                int v = dist[s][promY][f];
                costAny[s] = std::min(costAny[s], v);
                if (!bi.sealedPromSq[c][f]) {
                    if (isLightSq(psq)) costLB[s] = std::min(costLB[s], v);
                    else costDB[s] = std::min(costDB[s], v);
                }
            }
        }
        int remDB = bi.minPromB[c][0] - bi.reqSealedB[c][0];
        int remLB = bi.minPromB[c][1] - bi.reqSealedB[c][1];
        for (int k = 0; k < remDB; k++) { memcpy(items[nItems++], costDB, sizeof costDB); }
        for (int k = 0; k < remLB; k++) { memcpy(items[nItems++], costLB, sizeof costLB); }
        for (int k = 0; k < bi.minPromOther[c]; k++) { memcpy(items[nItems++], costAny, sizeof costAny); }
        int dp[256], ndp[256];
        for (int m = 0; m < 256; m++) dp[m] = INF;
        dp[0] = 0;
        for (int i = 0; i < nItems; i++) {
            for (int m = 0; m < 256; m++) ndp[m] = INF;
            for (int mask = 0; mask < 256; mask++) {
                if (dp[mask] > maxC) continue;
                for (int s = 0; s < 8; s++) {
                    if (mask & (1 << s)) continue;
                    ndp[mask | (1 << s)] = std::min(ndp[mask | (1 << s)], dp[mask] + items[i][s]);
                }
            }
            memcpy(dp, ndp, sizeof dp);
        }
        int best = INF;
        for (int m = 0; m < 256; m++) best = std::min(best, dp[m]);
        if (best > maxC)
            return mkStatic("N2_PAWN_PROM_ASSIGN", std::string(c == WHITE ? "White" : "Black")
                            + " min pawn+prom captures " + std::to_string(best) + " > budget " + std::to_string(maxC));
    }
    return false;
}

// ============================================================================
// Layer 1: Direct Static Forced-Sealed-Promotion Routing (handles O4, O5, O11)
// ============================================================================
static bool checkLayer1(const Pos& p, const BoardInfo& bi, CertResult& out) {
    // Theorem (Forced Sealed Promotion + Pre-Promotion Square Entry):
    // If rank-8 square psq=(f,7) holds 'B' and all diagonal neighbors (f+-1,6) are in BLOCKED
    // (unmoved enemy pawns), then 'B' MUST be created by a straight push preSq=(f,6) -> (f,7)=B
    // at ply t_prom (since (f+-1,6) are permanently occupied by Black pawns).
    // Hence preSq is occupied by that White pawn at t_prom-1, and psq is occupied by 'B' on [t_prom, T].
    // If preSq holds a surviving non-pawn piece X at ply T, then X must enter preSq at t_arr > t_prom
    // (note preSq=(f,6) is rank 7, NOT a promotion rank for either color!).
    // If EVERY move-neighbor v in N(X.type, preSq) is permanently occupied on [t_prom, T] because:
    //   - v in BLOCKED, OR
    //   - v == psq (occupied by 'B' on [t_prom, T]), OR
    //   - v holds a surviving enemy pawn on rank 6 (for W prom) / rank 3 (for B prom) whose ONLY
    //     non-BLOCKED home-rank predecessor is preSq (so that pawn is the original preSq pawn
    //     occupying preSq on [0, t_v-1] and v on [t_v, T], forcing t_v < t_prom - 1 < t_prom!),
    // then X can NEVER enter preSq after t_prom. Contradiction!
    for (int c = 0; c < 2; c++) {
        int promY = (c == WHITE) ? 7 : 0;
        int preY  = (c == WHITE) ? 6 : 1;
        int stepY = (c == WHITE) ? 5 : 2;
        char myB = (c == WHITE) ? 'B' : 'b';
        char oppP = (c == WHITE) ? 'p' : 'P';
        int opp = 1 - c;
        for (int f = 0; f < 8; f++) {
            int psq = mkSq(f, promY);
            if (!bi.sealedPromSq[c][f] || p.d[psq] != myB) continue;
            int preSq = mkSq(f, preY);
            char xch = p.d[preSq];
            if (xch == EMPTY || xch == 'P' || xch == 'p') continue;
            int xCol = isW(xch) ? WHITE : BLACK;
            int xPt  = charToPType(xch, preSq);
            auto nbrs = moveNeighbors(xPt, preSq);
            bool allBlocked = true;
            std::vector<std::pair<int, std::string>> nProofs;
            for (int v : nbrs) {
                if (bi.blocked[v]) {
                    nProofs.push_back({v, "BLOCKED"});
                } else if (v == psq) {
                    nProofs.push_back({v, "SEALED_PROM_SQUARE"});
                } else if (sqY(v) == stepY && p.d[v] == oppP) {
                    // Check if preSq is the UNIQUE non-BLOCKED home-rank predecessor of v for oppP
                    int vx = sqX(v);
                    bool uniqueFromPre = false;
                    int otherOpen = 0;
                    for (int df = -1; df <= 1; df++) {
                        int ux = vx + df;
                        if (ux < 0 || ux > 7) continue;
                        int usq = mkSq(ux, preY);
                        if (usq == preSq) uniqueFromPre = true;
                        else if (!bi.unmovedPawn[opp][ux]) otherOpen++;
                    }
                    if (uniqueFromPre && otherOpen == 0) {
                        nProofs.push_back({v, "ONE_STEP_HOME_PAWN_BEFORE_PROM"});
                    } else {
                        allBlocked = false; break;
                    }
                } else {
                    allBlocked = false; break;
                }
            }
            if (allBlocked && !nbrs.empty()) {
                out.illegal = true;
                out.reason = "FORCED_SEALED_PROM_ROUTING";
                std::ostringstream ss;
                ss << "{\"type\":\"FORCED_SEALED_PROM_ROUTING\",\"blocked_squares\":[";
                bool first = true;
                for (int sq = 0; sq < 64; sq++) if (bi.blocked[sq]) {
                    if (!first) ss << ",";
                    first = false;
                    ss << "\"" << sqName(sq) << "\"";
                }
                ss << "],\"sealed_prom\":{\"square\":\"" << sqName(psq)
                   << "\",\"color\":\"" << (c == WHITE ? "W" : "B")
                   << "\",\"piece\":\"B\",\"pre_square\":\"" << sqName(preSq) << "\",\"sealing_pawns\":[";
                bool fs = true;
                if (f > 0) { ss << "\"" << sqName(mkSq(f - 1, preY)) << "\""; fs = false; }
                if (f < 7) { if (!fs) ss << ","; ss << "\"" << sqName(mkSq(f + 1, preY)) << "\""; }
                ss << "]},\"trapped_piece\":{\"square\":\"" << sqName(preSq)
                   << "\",\"color\":\"" << (xCol == WHITE ? "W" : "B")
                   << "\",\"piece\":\"" << ptName(xPt) << "\"},\"neighbor_proofs\":[";
                for (size_t i = 0; i < nProofs.size(); i++) {
                    if (i) ss << ",";
                    ss << "{\"neighbor\":\"" << sqName(nProofs[i].first)
                       << "\",\"reason\":\"" << nProofs[i].second << "\"}";
                }
                ss << "]}";
                out.certJson = ss.str();
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Layer 2: Clean-Room Exhaustive ProofKernel + Rank-CSP + Space-Time Engine
// ============================================================================
enum PkMoveKind {
    PK_PXP = 0,          // pawn takes pawn
    PK_PXPC = 1,         // pawn takes non-pawn piece
    PK_PXPC_PROM = 2,    // pawn capture-promotes taking non-pawn piece
    PK_PXPROMP = 3,      // pawn takes forward-promoted pawn
    PK_PXPROMP_PROM = 4, // pawn capture-promotes taking forward-promoted pawn
    PK_PCXP = 5,         // piece takes pawn (or fwd-prom + piece takes prom pawn)
    PK_PCXPC = 6         // piece takes piece (canonicalized to end)
};

struct PkMove {
    PkMoveKind kind;
    int color;          // moving/capturing color
    int fromFile;       // -1 if not pawn move
    int fromIdx;        // index in fromFile column
    int toFile;         // -1 if pieceXpiece
    int toIdx;          // index in toFile column (-1 if prom)
    int taken;          // PType (PT_P for PXP/PCXP/PXPROMP)
    int prom;           // PType (PT_NONE if not prom)
    int otherPromFile;  // -1 unless PXPROMP / PXPROMP_PROM
    int otherPromIdx;   // -1 unless PXPROMP / PXPROMP_PROM (index in cols[otherPromFile])
    int nPreProms;      // number of same-color pawns ahead of fromIdx that fwd-promoted before cap-prom
};

static std::string pkMoveStr(const PkMove& m) {
    std::ostringstream ss;
    ss << (m.color == WHITE ? 'w' : 'b');
    if (m.fromFile >= 0) ss << 'P' << (char)('a' + m.fromFile) << m.fromIdx;
    ss << 'x';
    if (m.otherPromFile >= 0) ss << (char)('a' + m.otherPromFile) << m.otherPromIdx;
    else ss << ptName(m.taken);
    if (m.toFile >= 0) {
        ss << (char)('a' + m.toFile);
        if (m.prom != PT_NONE) ss << ptName(m.prom);
        else ss << m.toIdx;
    }
    if (m.nPreProms > 0) ss << "[pre" << m.nPreProms << "]";
    return ss.str();
}

struct ColState {
    uint8_t ids[16]; // pawn IDs 0..7 (W0..W7), 8..15 (B0..B7), bottom to top (up to all 16 pawns!)
    uint8_t n = 0;

    inline uint32_t colorCode() const {
        uint32_t v = (1u << n);
        for (int i = 0; i < n; i++) if (ids[i] >= 8) v |= (1u << i);
        return v;
    }
    inline int countColor(int c) const {
        int r = 0;
        for (int i = 0; i < n; i++) if ((ids[i] >= 8 ? BLACK : WHITE) == c) r++;
        return r;
    }
    inline void removeAt(int idx) {
        for (int i = idx; i + 1 < n; i++) ids[i] = ids[i + 1];
        n--;
    }
    inline void insertAt(int idx, uint8_t id) {
        for (int i = n; i > idx; i--) ids[i] = ids[i - 1];
        ids[idx] = id;
        n++;
    }
};

struct Obstruction {
    bool refuted = false;
    std::string reason;
    std::string witnessJson;
};

// ============================================================================
// Space-Time & Rank-CSP Checker for a Single Complete ProofKernel Leaf
// ============================================================================
struct KernelLeaf {
    std::vector<PkMove> moves;       // all moves (non-PxP first, then PxP)
    int nNonPxP = 0;                 // count of non-PxP moves (chronologically ordered)
    int pxpCount[2][5];              // [capturingColor][taken PType 0..4]
    int finalPieceCnt[2][6];         // after all captures
    int needFwd[2][5];               // exact required leaf forward promotions per (color, PType)
    int totalNeedFwd[2];
    int goalPawnSq[16];              // -1 if not surviving goal pawn, else goal sq
    bool isPromPawn[16];             // true if pawn promoted (cap-prom, leaf fwd-prom, or pre-prom)
    int promFile[16];                // promotion file (0..7) if isPromPawn
    int promFixedType[16];           // PT_NONE for fwd-prom, else fixed PType for cap-prom
    int promEventIdx[16];            // >=0 if cap-prom at moves[idx], -1 if leaf fwd-prom, -2 if pre-prom
    int promPreBeforeIdx[16];        // for pre-prom: event index it happened before
    bool isCapturedPawn[16];         // true if captured as pawn (PXP, PCXP, or PXPROMP)
    int capEventIdx[16];             // event index in 0..nNonPxP-1 where captured (or promoted-then-captured)
    bool isOtherPromVictim[16];      // true if victim of PXPROMP / PXPROMP_PROM
    std::vector<int> pawnEvents[16]; // list of non-PxP event indices where pawn moves (as capturer)
    // Replay snapshots at each non-PxP step i=0..nNonPxP-1
    std::vector<std::array<ColState, 8>> colsBefore;
    std::vector<std::array<ColState, 8>> colsAfter;
    std::vector<uint8_t> moverId;
    std::vector<uint8_t> victimId;   // 255 if non-pawn victim
    std::vector<uint8_t> otherPromId;// 255 if none
};

struct RankCSP {
    // 8-bit bitmask domain for each variable (bit y = rank y+1, y in 0..7)
    std::vector<uint8_t> dom;
    std::vector<std::string> varName;
    // Per pawn: ordered list of (eventIdx, varId) where eventIdx=-1 is START, 0..E-1 are moves, E is END
    std::vector<std::pair<int, int>> pawnVarChain[16];
    // Map (eventIdx, pawnId) -> preVarId, postVarId (-1 if untouched at step i)
    std::vector<std::array<int, 16>> preVar;
    std::vector<std::array<int, 16>> postVar;
    // Event-level constraints to propagate
    struct ColOrder { int vLo, vHi; int cLo, cHi; };
    struct EqStep { int vFrom, vTo; int delta; }; // vTo == vFrom + delta
    struct PxPCon { int vTo, vVic; int captColor; bool allowEP; };
    struct MonoCon { int vPrev, vNext; int color; };
    std::vector<ColOrder> colOrders;
    std::vector<EqStep> eqSteps;
    std::vector<PxPCon> pxpCons;
    std::vector<MonoCon> monoCons;

    int addVar(uint8_t initDom, const std::string& nm) {
        int id = (int)dom.size();
        dom.push_back(initDom);
        varName.push_back(nm);
        return id;
    }

    bool propagate(std::vector<uint8_t>& d, std::string& failMsg) const {
        bool changed = true;
        int iters = 0;
        while (changed) {
            changed = false;
            if (++iters > 64) break;
            for (const auto& mc : monoCons) {
                uint8_t a = d[mc.vPrev], b = d[mc.vNext];
                if (!a || !b) { failMsg = "empty domain"; return false; }
                uint8_t na = 0, nb = 0;
                for (int y1 = 0; y1 < 8; y1++) if (a & (1u << y1)) {
                    for (int y2 = 0; y2 < 8; y2++) if (b & (1u << y2)) {
                        if (mc.color == WHITE ? (y1 <= y2) : (y1 >= y2)) {
                            na |= (uint8_t)(1u << y1);
                            nb |= (uint8_t)(1u << y2);
                        }
                    }
                }
                if (na != a) { d[mc.vPrev] = na; changed = true; if (!na) { failMsg = "mono conflict " + varName[mc.vPrev] + "->" + varName[mc.vNext]; return false; } }
                if (nb != b) { d[mc.vNext] = nb; changed = true; if (!nb) { failMsg = "mono conflict " + varName[mc.vPrev] + "->" + varName[mc.vNext]; return false; } }
            }
            for (const auto& es : eqSteps) {
                uint8_t a = d[es.vFrom], b = d[es.vTo];
                uint8_t na = 0, nb = 0;
                for (int y1 = 0; y1 < 8; y1++) if (a & (1u << y1)) {
                    int y2 = y1 + es.delta;
                    if (y2 >= 0 && y2 < 8 && (b & (1u << y2))) {
                        na |= (uint8_t)(1u << y1);
                        nb |= (uint8_t)(1u << y2);
                    }
                }
                if (na != a) { d[es.vFrom] = na; changed = true; if (!na) { failMsg = "step conflict " + varName[es.vFrom] + "->" + varName[es.vTo]; return false; } }
                if (nb != b) { d[es.vTo] = nb; changed = true; if (!nb) { failMsg = "step conflict " + varName[es.vFrom] + "->" + varName[es.vTo]; return false; } }
            }
            for (const auto& pc : pxpCons) {
                uint8_t a = d[pc.vTo], b = d[pc.vVic];
                uint8_t na = 0, nb = 0;
                for (int yt = 0; yt < 8; yt++) if (a & (1u << yt)) {
                    for (int yv = 0; yv < 8; yv++) if (b & (1u << yv)) {
                        bool ok = (yv == yt);
                        if (!ok && pc.allowEP) {
                            if (pc.captColor == WHITE && yt == 5 && yv == 4) ok = true;
                            if (pc.captColor == BLACK && yt == 2 && yv == 3) ok = true;
                        }
                        if (ok) {
                            na |= (uint8_t)(1u << yt);
                            nb |= (uint8_t)(1u << yv);
                        }
                    }
                }
                if (na != a) { d[pc.vTo] = na; changed = true; if (!na) { failMsg = "pxp conflict " + varName[pc.vTo] + "=" + varName[pc.vVic]; return false; } }
                if (nb != b) { d[pc.vVic] = nb; changed = true; if (!nb) { failMsg = "pxp conflict " + varName[pc.vTo] + "=" + varName[pc.vVic]; return false; } }
            }
            for (const auto& co : colOrders) {
                uint8_t a = d[co.vLo], b = d[co.vHi];
                uint8_t na = 0, nb = 0;
                for (int y1 = 0; y1 < 8; y1++) if (a & (1u << y1)) {
                    for (int y2 = 0; y2 < 8; y2++) if (b & (1u << y2)) {
                        bool ok = (y1 < y2)
                               || (y1 == 7 && y2 == 7 && co.cLo == WHITE && co.cHi == WHITE)
                               || (y1 == 0 && y2 == 0 && co.cLo == BLACK && co.cHi == BLACK);
                        if (ok) {
                            na |= (uint8_t)(1u << y1);
                            nb |= (uint8_t)(1u << y2);
                        }
                    }
                }
                if (na != a) { d[co.vLo] = na; changed = true; if (!na) { failMsg = "col-order conflict " + varName[co.vLo] + "<" + varName[co.vHi]; return false; } }
                if (nb != b) { d[co.vHi] = nb; changed = true; if (!nb) { failMsg = "col-order conflict " + varName[co.vLo] + "<" + varName[co.vHi]; return false; } }
            }
        }
        return true;
    }
};

static inline int domLo(uint8_t m) { return __builtin_ctz((unsigned)m); }
static inline int domHi(uint8_t m) { return 31 - __builtin_clz((unsigned)m); }
static inline bool domFixed(uint8_t m) { return m && ((m & (m - 1)) == 0); }

static void buildRankCSP(const Pos& p, const BoardInfo& bi, const KernelLeaf& kl, RankCSP& csp) {
    int E = kl.nNonPxP;
    csp.preVar.assign(E, std::array<int, 16>());
    csp.postVar.assign(E, std::array<int, 16>());
    for (int i = 0; i < E; i++) {
        csp.preVar[i].fill(-1);
        csp.postVar[i].fill(-1);
    }

    auto pawnTag = [](int pid) {
        return std::string(pid < 8 ? "W" : "B") + (char)('a' + (pid & 7));
    };

    // Start variables at t=-1
    for (int pid = 0; pid < 16; pid++) {
        int hy = (pid < 8) ? 1 : 6;
        int v = csp.addVar((uint8_t)(1u << hy), pawnTag(pid) + "@start");
        csp.pawnVarChain[pid].push_back({-1, v});
    }

    auto canFwdPromFile = [&](int c, int f) -> bool {
        int promY = (c == WHITE) ? 7 : 0;
        int preY  = (c == WHITE) ? 6 : 1;
        return !bi.blocked[mkSq(f, promY)] && !bi.blocked[mkSq(f, preY)];
    };

    auto baseDomForPawn = [&](int pid, int fileNow, bool allowPromState) -> uint8_t {
        int c = (pid < 8) ? WHITE : BLACK;
        int f0 = pid & 7;
        if (bi.unmovedPawn[c][f0]) return (uint8_t)(1u << (c == WHITE ? 1 : 6));
        uint8_t mask = 0x7E; // ranks 2..7 (y=1..6)
        if (allowPromState && kl.isPromPawn[pid] && kl.promEventIdx[pid] < 0 &&
            kl.promFile[pid] == fileNow && canFwdPromFile(c, fileNow)) {
            mask |= (uint8_t)(1u << (c == WHITE ? 7 : 0));
        }
        // Also for pieceXPawn victims that could have promoted forward before being captured by a piece!
        if (allowPromState && kl.isCapturedPawn[pid] && !kl.isOtherPromVictim[pid]) {
            int ce = kl.capEventIdx[pid];
            if (ce >= 0 && kl.moves[ce].kind == PK_PCXP && kl.moves[ce].toFile == fileNow &&
                canFwdPromFile(c, fileNow)) {
                mask |= (uint8_t)(1u << (c == WHITE ? 7 : 0));
            }
        }
        // Also for PXPROMP / PXPROMP_PROM victims that promoted forward on otherPromFile before capture!
        if (allowPromState && kl.isCapturedPawn[pid] && kl.isOtherPromVictim[pid]) {
            int ce = kl.capEventIdx[pid];
            if (ce >= 0 && kl.moves[ce].otherPromFile == fileNow && canFwdPromFile(c, fileNow)) {
                mask |= (uint8_t)(1u << (c == WHITE ? 7 : 0));
            }
        }
        return mask;
    };

    auto linkPawnVar = [&](int pid, int evIdx, int v) {
        int prevV = csp.pawnVarChain[pid].back().second;
        csp.monoCons.push_back({prevV, v, pid < 8 ? WHITE : BLACK});
        csp.pawnVarChain[pid].push_back({evIdx, v});
    };

    int priorCaps[16] = {0};

    for (int i = 0; i < E; i++) {
        const PkMove& m = kl.moves[i];
        bool touched[8] = {false};
        if (m.fromFile >= 0) touched[m.fromFile] = true;
        if (m.toFile >= 0) touched[m.toFile] = true;
        if (m.otherPromFile >= 0) touched[m.otherPromFile] = true;

        // Create preVar for all pawns on touched files
        for (int f = 0; f < 8; f++) {
            if (!touched[f]) continue;
            const ColState& col = kl.colsBefore[i][f];
            for (int k = 0; k < col.n; k++) {
                int pid = col.ids[k];
                bool isMover = (pid == kl.moverId[i]);
                bool isVic   = (pid == kl.victimId[i]);
                bool isOth   = (pid == kl.otherPromId[i]);
                // Allow prom state (y=7/0) only if pawn is NOT the active mover (or non-PCXP victim)
                bool allowProm = !isMover && !(isVic && m.kind != PK_PCXP);
                uint8_t dm = baseDomForPawn(pid, f, allowProm);
                if (isOth) {
                    dm = (uint8_t)(1u << (pid < 8 ? 7 : 0));
                } else if (isMover && (m.kind == PK_PXPC_PROM || m.kind == PK_PXPROMP_PROM)) {
                    dm = (uint8_t)(1u << (m.color == WHITE ? 6 : 1));
                } else if (isMover) {
                    // non-promoting capture: W from y in 1..5, B from y in 2..6
                    dm &= (m.color == WHITE) ? 0x3Eu : 0x7Cu;
                }
                // Pre-proms ahead of mover on fromFile must already be at prom rank
                if (f == m.fromFile && m.nPreProms > 0 && pid != kl.otherPromId[i]) {
                    if ((m.color == WHITE && k > m.fromIdx) || (m.color == BLACK && k < m.fromIdx)) {
                        dm = (uint8_t)(1u << (m.color == WHITE ? 7 : 0));
                    }
                }
                int v = csp.addVar(dm, pawnTag(pid) + "@pre" + std::to_string(i));
                csp.preVar[i][pid] = v;
                linkPawnVar(pid, i, v);
            }
            // Column ordering before step i
            for (int k = 0; k + 1 < col.n; k++) {
                int p1 = col.ids[k], p2 = col.ids[k + 1];
                csp.colOrders.push_back({csp.preVar[i][p1], csp.preVar[i][p2],
                                         p1 < 8 ? WHITE : BLACK, p2 < 8 ? WHITE : BLACK});
            }
        }

        // Apply step i transition constraints
        if (m.fromFile >= 0) {
            int pm = kl.moverId[i];
            int vFrom = csp.preVar[i][pm];
            if (m.kind == PK_PXPC_PROM || m.kind == PK_PXPROMP_PROM) {
                int vTo = csp.addVar((uint8_t)(1u << (m.color == WHITE ? 7 : 0)),
                                     pawnTag(pm) + "@prom" + std::to_string(i));
                csp.postVar[i][pm] = vTo;
                csp.eqSteps.push_back({vFrom, vTo, m.color == WHITE ? 1 : -1});
                linkPawnVar(pm, i, vTo);
            } else {
                uint8_t toDm = (m.color == WHITE) ? 0x7Cu : 0x3Eu; // W lands y=2..6, B lands y=1..5
                if (m.kind == PK_PXPC && (m.taken == PT_DB || m.taken == PT_LB)) {
                    uint8_t colMask = 0;
                    for (int y = 1; y <= 6; y++) {
                        bool lt = isLightSq(mkSq(m.toFile, y));
                        if ((m.taken == PT_LB && lt) || (m.taken == PT_DB && !lt)) colMask |= (uint8_t)(1u << y);
                    }
                    toDm &= colMask;
                }
                // Cannot land on a BLOCKED square (unmoved pawn)
                for (int y = 1; y <= 6; y++) {
                    if (bi.blocked[mkSq(m.toFile, y)]) toDm &= (uint8_t)~(1u << y);
                }
                int vTo = csp.addVar(toDm, pawnTag(pm) + "@to" + std::to_string(i));
                csp.postVar[i][pm] = vTo;
                csp.eqSteps.push_back({vFrom, vTo, m.color == WHITE ? 1 : -1});
                linkPawnVar(pm, i, vTo);

                if (m.kind == PK_PXP) {
                    int pv = kl.victimId[i];
                    bool epOk = (priorCaps[pv] == 0);
                    csp.pxpCons.push_back({vTo, csp.preVar[i][pv], m.color, epOk});
                }
            }
            priorCaps[pm]++;
        }

        // Column ordering AFTER step i on toFile (creating postVar for bystanders so they can advance between pre and post?
        // WAIT: mover lands on toFile at the SAME ply as preVar! No bystander moves on ply i!
        // So bystanders on toFile have the EXACT SAME rank immediately before and after ply i -> reuse preVar!)
        if (m.toFile >= 0 && m.kind != PK_PXPC_PROM && m.kind != PK_PXPROMP_PROM && m.kind != PK_PCXP) {
            const ColState& colA = kl.colsAfter[i][m.toFile];
            for (int k = 0; k + 1 < colA.n; k++) {
                int p1 = colA.ids[k], p2 = colA.ids[k + 1];
                int v1 = (p1 == kl.moverId[i]) ? csp.postVar[i][p1] : csp.preVar[i][p1];
                int v2 = (p2 == kl.moverId[i]) ? csp.postVar[i][p2] : csp.preVar[i][p2];
                csp.colOrders.push_back({v1, v2, p1 < 8 ? WHITE : BLACK, p2 < 8 ? WHITE : BLACK});
            }
        }
    }

    // Goal constraints at t=E
    for (int pid = 0; pid < 16; pid++) {
        if (kl.goalPawnSq[pid] >= 0) {
            int gy = sqY(kl.goalPawnSq[pid]);
            int v = csp.addVar((uint8_t)(1u << gy), pawnTag(pid) + "@goal");
            linkPawnVar(pid, E, v);
        } else if (kl.isPromPawn[pid] && kl.promEventIdx[pid] < 0) {
            int py = (pid < 8) ? 7 : 0;
            int v = csp.addVar((uint8_t)(1u << py), pawnTag(pid) + "@promEnd");
            linkPawnVar(pid, E, v);
        }
    }
}

// ============================================================================
// Space-Time Precedence DAG + Cage BFS + Max-Flow Matching (L1 - L8)
// ============================================================================
struct DagEdge {
    int u, v;
    int w; // 0 for <=, 1 for <
    std::string lemma;
    std::string detail;
};

struct SpaceTimeDAG {
    std::vector<std::string> names;
    std::vector<DagEdge> edges;
    int addEv(const std::string& nm) {
        int id = (int)names.size();
        names.push_back(nm);
        return id;
    }
    void addEdge(int u, int v, int w, const std::string& lemma, const std::string& detail = "") {
        if (u < 0 || v < 0) return;
        edges.push_back({u, v, w, lemma, detail});
    }

    // Compute transitive closure: reach[u][v] (u <= v), strictR[u][v] (u < v).
    // Returns true if a strict positive-weight cycle exists, and fills cycleJson.
    bool analyze(std::vector<std::vector<bool>>& reach,
                 std::vector<std::vector<bool>>& strictR,
                 std::string& cycleJson) const {
        int N = (int)names.size();
        // Use Bellman-Ford with path tracking for exact positive-weight cycle detection
        // Equivalently: dist[v] = longest path weight; relax dist[v] = max(dist[v], dist[u] + w)
        // Initialize all dist = 0 to detect ANY positive-weight cycle anywhere in the graph!
        std::vector<int> dist(N, 0), par(N, -1), parEdge(N, -1);
        int cycNode = -1;
        for (int iter = 0; iter < N; iter++) {
            cycNode = -1;
            for (int ei = 0; ei < (int)edges.size(); ei++) {
                const auto& e = edges[ei];
                if (dist[e.u] + e.w > dist[e.v]) {
                    dist[e.v] = dist[e.u] + e.w;
                    par[e.v] = e.u;
                    parEdge[e.v] = ei;
                    cycNode = e.v;
                }
            }
            if (cycNode < 0) break;
        }
        if (cycNode >= 0) {
            // Walk back N steps to enter the cycle
            int x = cycNode;
            for (int i = 0; i < N; i++) x = par[x];
            std::vector<int> cycEdges;
            int cur = x;
            do {
                cycEdges.push_back(parEdge[cur]);
                cur = par[cur];
            } while (cur != x && (int)cycEdges.size() <= N + 1);
            std::reverse(cycEdges.begin(), cycEdges.end());
            std::ostringstream ss;
            ss << "{\"reason\":\"TEMPORAL_CYCLE\",\"cycle\":[";
            for (size_t i = 0; i < cycEdges.size(); i++) {
                if (i) ss << ",";
                const auto& e = edges[cycEdges[i]];
                ss << "{\"from\":\"" << jsonEscape(names[e.u])
                   << "\",\"to\":\"" << jsonEscape(names[e.v])
                   << "\",\"strict\":" << (e.w > 0 ? "true" : "false")
                   << ",\"lemma\":\"" << jsonEscape(e.lemma) << "\"";
                if (!e.detail.empty()) ss << ",\"detail\":\"" << jsonEscape(e.detail) << "\"";
                ss << "}";
            }
            ss << "]}";
            cycleJson = ss.str();
            return true;
        }

        // Compute exact reachability & strict reachability (N is typically 30..80)
        // Use Floyd-Warshall on max-weight (-1 = unreachable, 0 = <=, 1 = <)
        std::vector<std::vector<int8_t>> mx(N, std::vector<int8_t>(N, -1));
        for (int i = 0; i < N; i++) mx[i][i] = 0;
        for (const auto& e : edges) {
            if (e.w > mx[e.u][e.v]) mx[e.u][e.v] = (int8_t)e.w;
        }
        for (int k = 0; k < N; k++) {
            for (int i = 0; i < N; i++) {
                if (mx[i][k] < 0) continue;
                int8_t aik = mx[i][k];
                for (int j = 0; j < N; j++) {
                    if (mx[k][j] < 0) continue;
                    int8_t cand = (aik + mx[k][j] > 0) ? 1 : 0;
                    if (cand > mx[i][j]) mx[i][j] = cand;
                }
            }
        }
        reach.assign(N, std::vector<bool>(N, false));
        strictR.assign(N, std::vector<bool>(N, false));
        for (int i = 0; i < N; i++) {
            for (int j = 0; j < N; j++) {
                if (mx[i][j] >= 0) reach[i][j] = true;
                if (mx[i][j] > 0) strictR[i][j] = true;
            }
        }
        return false;
    }
};

// Tiny exact Dinic/Edmonds-Karp max flow for promotion-type matching (<= 40 nodes)
static int maxFlowSmall(int N, int S, int T, const std::vector<std::tuple<int,int,int>>& arcs) {
    std::vector<std::vector<int>> cap(N, std::vector<int>(N, 0));
    std::vector<std::vector<int>> adj(N);
    for (auto& [u, v, c] : arcs) {
        if (cap[u][v] == 0 && cap[v][u] == 0) { adj[u].push_back(v); adj[v].push_back(u); }
        cap[u][v] += c;
    }
    int flow = 0;
    while (true) {
        std::vector<int> par(N, -1);
        par[S] = S;
        std::vector<int> q = {S};
        for (size_t qi = 0; qi < q.size() && par[T] < 0; qi++) {
            int u = q[qi];
            for (int v : adj[u]) {
                if (par[v] < 0 && cap[u][v] > 0) {
                    par[v] = u;
                    q.push_back(v);
                }
            }
        }
        if (par[T] < 0) break;
        int aug = 1e9;
        for (int v = T; v != S; v = par[v]) aug = std::min(aug, cap[par[v]][v]);
        for (int v = T; v != S; v = par[v]) { cap[par[v]][v] -= aug; cap[v][par[v]] += aug; }
        flow += aug;
    }
    return flow;
}

static Obstruction checkSpaceTimeOnDomains(const Pos& p, const BoardInfo& bi,
                                           const KernelLeaf& kl, const RankCSP& csp,
                                           const std::vector<uint8_t>& dom) {
    Obstruction res;
    int E = kl.nNonPxP;
    SpaceTimeDAG dag;

    int evStart = dag.addEv("START");
    int evEnd   = dag.addEv("END");
    dag.addEdge(evStart, evEnd, 0, "L1_ENDPOINTS");

    std::vector<int> evCap(E, -1);
    for (int i = 0; i < E; i++) {
        evCap[i] = dag.addEv("cap" + std::to_string(i) + ":" + pkMoveStr(kl.moves[i]));
        dag.addEdge(evStart, evCap[i], 1, "L1_CAP_AFTER_START");
        dag.addEdge(evCap[i], evEnd, 0, "L1_CAP_BEFORE_END");
        if (i > 0) dag.addEdge(evCap[i - 1], evCap[i], 1, "L1_KERNEL_ORDER");
    }

    auto pawnTag = [](int pid) {
        return std::string(pid < 8 ? "W" : "B") + (char)('a' + (pid & 7));
    };

    // Pawn departure from home, goal arrival, promotion events
    int evLeave[16], evArrive[16], evProm[16];
    for (int pid = 0; pid < 16; pid++) {
        evLeave[pid] = evArrive[pid] = evProm[pid] = -1;
        int c = (pid < 8) ? WHITE : BLACK;
        int f0 = pid & 7;
        int hy = (c == WHITE) ? 1 : 6;
        if (!bi.unmovedPawn[c][f0]) {
            evLeave[pid] = dag.addEv("leave(" + pawnTag(pid) + "," + sqName(mkSq(f0, hy)) + ")");
            dag.addEdge(evStart, evLeave[pid], 1, "L2_LEAVE_AFTER_START");
            dag.addEdge(evLeave[pid], evEnd, 0, "L2_LEAVE_BEFORE_END");
        }
        if (kl.goalPawnSq[pid] >= 0 && !bi.unmovedPawn[c][f0]) {
            evArrive[pid] = dag.addEv("arrive(" + pawnTag(pid) + "," + sqName(kl.goalPawnSq[pid]) + ")");
            dag.addEdge(evStart, evArrive[pid], 1, "L2_ARRIVE_AFTER_START");
            dag.addEdge(evArrive[pid], evEnd, 0, "L2_ARRIVE_BEFORE_END");
        }
        if (kl.isPromPawn[pid]) {
            if (kl.promEventIdx[pid] >= 0) {
                evProm[pid] = evCap[kl.promEventIdx[pid]];
            } else {
                int psq = mkSq(kl.promFile[pid], c == WHITE ? 7 : 0);
                evProm[pid] = dag.addEv("prom(" + pawnTag(pid) + "," + sqName(psq) + ")");
                dag.addEdge(evStart, evProm[pid], 1, "L2_PROM_AFTER_START");
                dag.addEdge(evProm[pid], evEnd, 0, "L2_PROM_BEFORE_END");
                if (kl.promPreBeforeIdx[pid] >= 0) {
                    dag.addEdge(evProm[pid], evCap[kl.promPreBeforeIdx[pid]], 1, "L2_PREPROM_BEFORE_CAP");
                }
            }
        }
    }

    // Square occupancy tables (event IDs for non-X obstacles)
    // occUntil[sq]: (evId, ownerTag) -> sq occupied on [0, evId - 1]
    // occFrom[sq] : (evId, ownerTag) -> sq occupied on [evId, T]
    struct OccRec { int ev; int ownerId; }; // ownerId: 0..15 = pawn, 100..163 = goal piece on sq=ownerId-100, 200..203 = orig bishop
    std::vector<OccRec> occUntil[64], occFrom[64];

    for (int pid = 0; pid < 16; pid++) {
        int c = (pid < 8) ? WHITE : BLACK;
        int f0 = pid & 7;
        int hy = (c == WHITE) ? 1 : 6;
        int dir = (c == WHITE) ? 1 : -1;
        int hsq = mkSq(f0, hy);

        if (evLeave[pid] >= 0) {
            occUntil[hsq].push_back({evLeave[pid], pid});
        }
        if (evArrive[pid] >= 0) {
            occFrom[kl.goalPawnSq[pid]].push_back({evArrive[pid], pid});
        }

        // L2: link leave(pid) to first event / arrive / prom
        if (evLeave[pid] >= 0) {
            int firstEv = -1;
            if (!kl.pawnEvents[pid].empty()) firstEv = kl.pawnEvents[pid][0];
            if (kl.isCapturedPawn[pid] && kl.capEventIdx[pid] >= 0) {
                if (firstEv < 0 || kl.capEventIdx[pid] < firstEv) firstEv = kl.capEventIdx[pid];
            }
            if (firstEv >= 0) {
                int vPre = csp.preVar[firstEv][pid];
                if (vPre >= 0) {
                    uint8_t dm = dom[vPre];
                    if (domFixed(dm) && domLo(dm) == hy) {
                        dag.addEdge(evLeave[pid], evCap[firstEv], 0, "L2_LEAVE_AT_FIRST_EV");
                        dag.addEdge(evCap[firstEv], evLeave[pid], 0, "L2_LEAVE_AT_FIRST_EV");
                    } else if ((c == WHITE && domLo(dm) > hy) || (c == BLACK && domHi(dm) < hy)) {
                        dag.addEdge(evLeave[pid], evCap[firstEv], 1, "L2_LEAVE_BEFORE_FIRST_EV");
                    } else {
                        dag.addEdge(evLeave[pid], evCap[firstEv], 0, "L2_LEAVE_LE_FIRST_EV");
                    }
                }
            }
            if (evArrive[pid] >= 0) {
                int gy = sqY(kl.goalPawnSq[pid]);
                int distY = (gy - hy) * dir;
                if (distY == 1) {
                    // 1-step pawn! Exact equality!
                    dag.addEdge(evLeave[pid], evArrive[pid], 0, "L2_ONE_STEP_PAWN");
                    dag.addEdge(evArrive[pid], evLeave[pid], 0, "L2_ONE_STEP_PAWN");
                } else if (distY == 2 && kl.pawnEvents[pid].empty()) {
                    dag.addEdge(evLeave[pid], evArrive[pid], 0, "L2_DOUBLE_PUSH_SAFE");
                } else {
                    dag.addEdge(evLeave[pid], evArrive[pid], 1, "L2_LEAVE_BEFORE_ARRIVE");
                }
            }
            if (evProm[pid] >= 0) {
                dag.addEdge(evLeave[pid], evProm[pid], 1, "L2_LEAVE_BEFORE_PROM");
                if (kl.promEventIdx[pid] < 0) {
                    for (int ei : kl.pawnEvents[pid]) {
                        dag.addEdge(evCap[ei], evProm[pid], 1, "L2_CAP_BEFORE_PROM");
                    }
                }
            }
        }

        // L2: link arrive(pid) to last capture event
        if (evArrive[pid] >= 0 && !kl.pawnEvents[pid].empty()) {
            int lastEv = kl.pawnEvents[pid].back();
            int vPost = csp.postVar[lastEv][pid];
            int gy = sqY(kl.goalPawnSq[pid]);
            if (vPost >= 0) {
                uint8_t dm = dom[vPost];
                if (domFixed(dm) && domLo(dm) == gy) {
                    dag.addEdge(evCap[lastEv], evArrive[pid], 0, "L2_ARRIVE_AT_LAST_CAP");
                    dag.addEdge(evArrive[pid], evCap[lastEv], 0, "L2_ARRIVE_AT_LAST_CAP");
                } else if ((c == WHITE && domHi(dm) < gy) || (c == BLACK && domLo(dm) > gy)) {
                    dag.addEdge(evCap[lastEv], evArrive[pid], 1, "L2_LAST_CAP_BEFORE_ARRIVE");
                } else {
                    dag.addEdge(evCap[lastEv], evArrive[pid], 0, "L2_LAST_CAP_LE_ARRIVE");
                }
            }
        }
    }

    // L6: Original Bishop Occupancy Before Exit Opens (0 pieceXPiece condition!)
    struct OrigBInfo { int color, pt, hsq, d1, d2, d1Pid, d2Pid; };
    const OrigBInfo origBs[4] = {
        {WHITE, PT_DB, mkSq(2, 0), mkSq(1, 1), mkSq(3, 1), 1, 3},
        {WHITE, PT_LB, mkSq(5, 0), mkSq(4, 1), mkSq(6, 1), 4, 6},
        {BLACK, PT_LB, mkSq(2, 7), mkSq(1, 6), mkSq(3, 6), 8 + 1, 8 + 3},
        {BLACK, PT_DB, mkSq(5, 7), mkSq(4, 6), mkSq(6, 6), 8 + 4, 8 + 6}
    };
    int evLeaveOrigB[4] = {-1, -1, -1, -1};
    for (int bi_i = 0; bi_i < 4; bi_i++) {
        const auto& ob = origBs[bi_i];
        int opp = 1 - ob.color;
        if (kl.pxpCount[opp][ob.pt] > 0) continue; // could be captured on hsq by Piece x Piece!
        bool b1 = bi.blocked[ob.d1], b2 = bi.blocked[ob.d2];
        if (b1 && b2) continue; // already in BLOCKED if surviving, or deadTrapB if missing
        if (b1 || b2) {
            int openPid = b1 ? ob.d2Pid : ob.d1Pid;
            if (evLeave[openPid] >= 0) {
                evLeaveOrigB[bi_i] = dag.addEv("leaveOrigB(" + sqName(ob.hsq) + ")");
                dag.addEdge(evLeave[openPid], evLeaveOrigB[bi_i], 1, "L6_ORIG_BISHOP_EXIT_AFTER_PAWN",
                            "0 PxP of " + std::string(ptName(ob.pt)) + "; exit opens at " + dag.names[evLeave[openPid]]);
                dag.addEdge(evLeaveOrigB[bi_i], evEnd, 0, "L6_ORIG_BISHOP_LE_END");
                occUntil[ob.hsq].push_back({evLeaveOrigB[bi_i], 200 + bi_i});
                // Any promotion onto hsq must happen after B0 vacates hsq!
                for (int pid = 0; pid < 16; pid++) {
                    if (!kl.isPromPawn[pid] || evProm[pid] < 0) continue;
                    int pc = (pid < 8) ? WHITE : BLACK;
                    int psq = mkSq(kl.promFile[pid], pc == WHITE ? 7 : 0);
                    if (psq == ob.hsq) {
                        int w = (kl.promEventIdx[pid] >= 0 && kl.moves[kl.promEventIdx[pid]].taken == ob.pt) ? 0 : 1;
                        dag.addEdge(evLeaveOrigB[bi_i], evProm[pid], w, "L6_PROM_AFTER_ORIG_BISHOP",
                                    "Cannot promote on " + sqName(ob.hsq) + " before orig bishop vacates/is captured");
                    }
                }
            }
        }
    }

    // L3: Same-file pawn status at touched events
    for (int i = 0; i < E; i++) {
        for (int pid = 0; pid < 16; pid++) {
            int vPre = csp.preVar[i][pid];
            if (vPre < 0) continue;
            if (pid == kl.moverId[i] || pid == kl.victimId[i] || pid == kl.otherPromId[i]) continue;
            int c = (pid < 8) ? WHITE : BLACK;
            int hy = (c == WHITE) ? 1 : 6;
            int py = (c == WHITE) ? 7 : 0;
            uint8_t dm = dom[vPre];

            // Still on home square (and made no prior captures before i)?
            bool hasCapBefore = false, hasCapAfter = false;
            for (int ei : kl.pawnEvents[pid]) {
                if (ei < i) hasCapBefore = true;
                if (ei > i) hasCapAfter = true;
            }
            if (!hasCapBefore && evLeave[pid] >= 0 && domFixed(dm) && domLo(dm) == hy) {
                dag.addEdge(evCap[i], evLeave[pid], 1, "L3_STILL_ON_HOME_AT_CAP",
                            pawnTag(pid) + " still on " + sqName(mkSq(pid & 7, hy)) + " at cap" + std::to_string(i));
            }
            // Already on final goal square (and no captures after i)?
            if (!hasCapAfter && evArrive[pid] >= 0) {
                int gy = sqY(kl.goalPawnSq[pid]);
                if (domFixed(dm) && domLo(dm) == gy) {
                    dag.addEdge(evArrive[pid], evCap[i], 1, "L3_GOAL_BEFORE_CAP",
                                pawnTag(pid) + " already on " + sqName(kl.goalPawnSq[pid]) + " before cap" + std::to_string(i));
                }
            }
            // Already promoted / definitely not yet promoted (for leaf/pre fwd-prom)?
            if (kl.isPromPawn[pid] && kl.promEventIdx[pid] < 0 && evProm[pid] >= 0 && !hasCapAfter) {
                if (domFixed(dm) && domLo(dm) == py) {
                    dag.addEdge(evProm[pid], evCap[i], 1, "L3_PROM_BEFORE_CAP",
                                pawnTag(pid) + " must promote before cap" + std::to_string(i));
                } else if ((c == WHITE && domHi(dm) < 7) || (c == BLACK && domLo(dm) > 0)) {
                    dag.addEdge(evCap[i], evProm[pid], 1, "L3_CAP_BEFORE_PROM",
                                pawnTag(pid) + " not yet promoted at cap" + std::to_string(i));
                }
            }
        }
    }

    // Surviving non-pawn piece arrival events arr(X, sq)
    // A surviving non-pawn piece X on sq has an arrival event if:
    //   - it is NOT in BLOCKED, AND
    //   - we track arrSq[sq] for EVERY non-pawn, non-BLOCKED surviving piece (if it might be original on sq
    //     we only force arr > 0 if another unit occupied sq during the game; we NEVER force arr < t_occ
    //     if X could have stayed on sq from ply 0 or promoted directly onto sq!).
    int evArrPiece[64];
    bool canBeOrigOnSq[64], canBePromOnSq[64];
    for (int sq = 0; sq < 64; sq++) {
        evArrPiece[sq] = -1;
        canBeOrigOnSq[sq] = false;
        canBePromOnSq[sq] = false;
        char ch = p.d[sq];
        if (ch == EMPTY || ch == 'P' || ch == 'p' || bi.blocked[sq]) continue;
        int c = isW(ch) ? WHITE : BLACK;
        int pt = charToPType(ch, sq);
        evArrPiece[sq] = dag.addEv("arr(" + std::string(c == WHITE ? "W" : "B") + ptName(pt) + "," + sqName(sq) + ")");
        dag.addEdge(evStart, evArrPiece[sq], 0, "L5_ARR_GE_START");
        dag.addEdge(evArrPiece[sq], evEnd, 0, "L5_ARR_LE_END");
        occFrom[sq].push_back({evArrPiece[sq], 100 + sq});
        canBeOrigOnSq[sq] = isOrigSquareOf(c, pt, sq);
        // Can X be created directly by promotion on sq in this kernel?
        if (pt != PT_K && sqY(sq) == (c == WHITE ? 7 : 0)) {
            int f = sqX(sq);
            for (int pid = 0; pid < 16; pid++) {
                if (!kl.isPromPawn[pid] || (pid < 8 ? WHITE : BLACK) != c || kl.promFile[pid] != f) continue;
                if (kl.promFixedType[pid] == PT_NONE || kl.promFixedType[pid] == pt) {
                    canBePromOnSq[sq] = true;
                    break;
                }
            }
        }
    }

    // L5: Pre-capture square & promotion square occupancy force arr(X, sq) > event
    for (int i = 0; i < E; i++) {
        const PkMove& m = kl.moves[i];
        if (m.fromFile >= 0) {
            int pm = kl.moverId[i];
            int vFrom = csp.preVar[i][pm];
            if (vFrom >= 0 && domFixed(dom[vFrom])) {
                int fsq = mkSq(m.fromFile, domLo(dom[vFrom]));
                if (evArrPiece[fsq] >= 0) {
                    dag.addEdge(evCap[i], evArrPiece[fsq], 1, "L5_CAP_FROM_BEFORE_ARR",
                                "mover occupies " + sqName(fsq) + " at cap" + std::to_string(i) + "-1");
                    canBeOrigOnSq[fsq] = false; // forced to arrive AFTER cap i!
                }
            }
            int vTo = csp.postVar[i][pm];
            if (vTo >= 0 && domFixed(dom[vTo])) {
                int tsq = mkSq(m.toFile, domLo(dom[vTo]));
                if (evArrPiece[tsq] >= 0) {
                    bool isCreatedHere = (m.prom != PT_NONE &&
                                          (isW(p.d[tsq]) ? WHITE : BLACK) == m.color &&
                                          charToPType(p.d[tsq], tsq) == m.prom);
                    if (!isCreatedHere) {
                        dag.addEdge(evCap[i], evArrPiece[tsq], 1, "L5_CAP_TO_BEFORE_ARR",
                                    "mover lands on " + sqName(tsq) + " at cap" + std::to_string(i));
                        canBeOrigOnSq[tsq] = false;
                    }
                }
            }
        }
    }
    for (int pid = 0; pid < 16; pid++) {
        if (!kl.isPromPawn[pid] || kl.promEventIdx[pid] >= 0 || evProm[pid] < 0) continue;
        int c = (pid < 8) ? WHITE : BLACK;
        int pf = kl.promFile[pid];
        int psq = mkSq(pf, c == WHITE ? 7 : 0);
        int preSq = mkSq(pf, c == WHITE ? 6 : 1);
        if (evArrPiece[preSq] >= 0) {
            dag.addEdge(evProm[pid], evArrPiece[preSq], 1, "L5_PREPROM_BEFORE_ARR",
                        pawnTag(pid) + " occupies " + sqName(preSq) + " before promoting on " + sqName(psq));
            canBeOrigOnSq[preSq] = false;
        }
        if (evArrPiece[psq] >= 0) {
            int xCol = isW(p.d[psq]) ? WHITE : BLACK;
            int xPt = charToPType(p.d[psq], psq);
            if (xCol != c || xPt == PT_K) {
                dag.addEdge(evProm[pid], evArrPiece[psq], 1, "L5_PROM_SQ_BEFORE_ARR",
                            pawnTag(pid) + " promotes on " + sqName(psq) + " before enemy/king arrives");
                canBeOrigOnSq[psq] = false;
            }
        }
    }

    // L4: Pawn Passage Events along each contiguous same-file segment of each pawn!
    for (int pid = 0; pid < 16; pid++) {
        int c = (pid < 8) ? WHITE : BLACK;
        int dir = (c == WHITE) ? 1 : -1;
        int skippedY = (c == WHITE) ? 2 : 5; // rank 3 for W, rank 6 for B (double push can skip!)
        // Walk pawnVarChain[pid] tracking current file!
        // Reconstruct segments: start on f0 at y=homeY; each capture in pawnEvents[pid] shifts file.
        int curFile = pid & 7;
        // Collect ordered anchors (eventId, loY, hiY, isCapOrProm, file) along pawn's life
        struct Anchor { int evId; int loY, hiY; bool strictEnd; int f; };
        std::vector<Anchor> seg;
        int hy = (c == WHITE) ? 1 : 6;
        seg.push_back({evStart, hy, hy, false, curFile});

        auto flushSeg = [&]() {
            for (size_t s = 0; s + 1 < seg.size(); s++) {
                const auto& A = seg[s];
                const auto& B = seg[s + 1];
                if (A.f != B.f) continue;
                int f = A.f;
                // White moves up: guaranteed to cross all y with A.hiY < y < B.loY
                // Black moves down: guaranteed to cross all y with B.hiY < y < A.loY
                int yFirst = (c == WHITE) ? (A.hiY + 1) : (A.loY - 1);
                int yLast  = (c == WHITE) ? (B.loY - 1) : (B.hiY + 1);
                if ((c == WHITE && yFirst > yLast) || (c == BLACK && yFirst < yLast)) continue;
                for (int y = yFirst; (c == WHITE ? y <= yLast : y >= yLast); y += dir) {
                    int sq = mkSq(f, y);
                    int nextY = y + dir;
                    int nextSq = mkSq(f, nextY);
                    bool canDoubleSkip = (y == skippedY && f == (pid & 7) && (c == WHITE ? A.loY == 1 : A.hiY == 6));
                    // Only instantiate pass/step event if sq or nextSq has an interesting obstacle or piece!
                    bool hasObsHere = !occUntil[sq].empty() || !occFrom[sq].empty() || evArrPiece[sq] >= 0;
                    bool hasObsNext = (!canDoubleSkip && nextY >= 0 && nextY < 8 && !occUntil[nextSq].empty());
                    if (!hasObsHere && !hasObsNext) continue;

                    if (!canDoubleSkip && nextY >= 0 && nextY < 8) {
                        // Pawn MUST physically step sq -> nextSq at a single ply stepEv!
                        int stepEv = dag.addEv("step(" + pawnTag(pid) + "," + sqName(sq) + "->" + sqName(nextSq) + ")");
                        dag.addEdge(A.evId, stepEv, 1, "L4_STEP_AFTER_ANCHOR");
                        // If nextY == B.loY (W) / B.hiY (B) and B is arrive(pid), stepEv <= B.evId; else stepEv < B.evId!
                        bool exactEnd = (nextY == (c == WHITE ? B.loY : B.hiY)) && !B.strictEnd;
                        dag.addEdge(stepEv, B.evId, exactEnd ? 0 : 1, "L4_STEP_BEFORE_ANCHOR");
                        // sq must be free of surviving/arriving pieces until AFTER stepEv (pawn leaves sq at stepEv!)
                        for (const auto& oc : occFrom[sq]) {
                            if (oc.ownerId == pid) continue;
                            dag.addEdge(stepEv, oc.ev, 1, "L4_VACATE_BEFORE_PERM_OCC",
                                        pawnTag(pid) + " leaves " + sqName(sq) + " before permanent occupant");
                        }
                        // sq and nextSq must be free of initial occupants BEFORE stepEv!
                        for (const auto& oc : occUntil[sq]) {
                            if (oc.ownerId == pid) continue;
                            dag.addEdge(oc.ev, stepEv, 1, "L4_INIT_LEAVE_BEFORE_STEP",
                                        sqName(sq) + " vacated before " + pawnTag(pid) + " steps through");
                        }
                        for (const auto& oc : occUntil[nextSq]) {
                            if (oc.ownerId == pid) continue;
                            dag.addEdge(oc.ev, stepEv, 1, "L4_NEXT_VACATED_BEFORE_STEP",
                                        sqName(nextSq) + " vacated before " + pawnTag(pid) + " enters");
                        }
                    } else {
                        // Double-push-skippable square: pawn still requires sq EMPTY at passEv!
                        int passEv = dag.addEv("pass(" + pawnTag(pid) + "," + sqName(sq) + ")");
                        bool strictA = (A.evId != evStart); // or non-home
                        bool strictB = B.strictEnd || (c == WHITE ? B.loY > 3 : B.hiY < 4);
                        dag.addEdge(A.evId, passEv, strictA ? 1 : 0, "L4_PASS_AFTER_ANCHOR");
                        dag.addEdge(passEv, B.evId, strictB ? 1 : 0, "L4_PASS_BEFORE_ANCHOR");
                        for (const auto& oc : occFrom[sq]) {
                            if (oc.ownerId == pid) continue;
                            dag.addEdge(passEv, oc.ev, 1, "L4_PASS_BEFORE_PERM_OCC",
                                        pawnTag(pid) + " crosses " + sqName(sq) + " before permanent occupant");
                        }
                        for (const auto& oc : occUntil[sq]) {
                            if (oc.ownerId == pid) continue;
                            dag.addEdge(oc.ev, passEv, 1, "L4_INIT_LEAVE_BEFORE_PASS",
                                        sqName(sq) + " vacated before " + pawnTag(pid) + " crosses");
                        }
                    }
                }
            }
            seg.clear();
        };

        for (int i = 0; i < E; i++) {
            int vPre = csp.preVar[i][pid];
            if (vPre >= 0 && pid != kl.moverId[i] && pid != kl.victimId[i] && pid != kl.otherPromId[i]) {
                uint8_t dm = dom[vPre];
                // Only add anchor if pawn is on-board at step i
                if ((c == WHITE && domHi(dm) < 7) || (c == BLACK && domLo(dm) > 0)) {
                    seg.push_back({evCap[i], domLo(dm), domHi(dm), true, curFile});
                }
            }
            if (pid == kl.moverId[i]) {
                uint8_t dmF = dom[csp.preVar[i][pid]];
                seg.push_back({evCap[i], domLo(dmF), domHi(dmF), true, curFile});
                flushSeg();
                curFile = kl.moves[i].toFile;
                if (kl.moves[i].prom == PT_NONE) {
                    uint8_t dmT = dom[csp.postVar[i][pid]];
                    seg.push_back({evCap[i], domLo(dmT), domHi(dmT), true, curFile});
                }
            } else if (pid == kl.victimId[i]) {
                uint8_t dmV = dom[csp.preVar[i][pid]];
                seg.push_back({evCap[i], domLo(dmV), domHi(dmV), true, curFile});
                flushSeg();
            } else if (pid == kl.otherPromId[i]) {
                int py = (c == WHITE) ? 7 : 0;
                seg.push_back({evCap[i], py, py, true, curFile});
                flushSeg();
            }
        }
        if (kl.goalPawnSq[pid] >= 0 && evArrive[pid] >= 0) {
            int gy = sqY(kl.goalPawnSq[pid]);
            seg.push_back({evArrive[pid], gy, gy, false, curFile});
            flushSeg();
        } else if (kl.isPromPawn[pid] && kl.promEventIdx[pid] < 0 && evProm[pid] >= 0) {
            int py = (c == WHITE) ? 7 : 0;
            seg.push_back({evProm[pid], py, py, false, curFile});
            flushSeg();
        }
    }

    // L7: Entry-Before-Seal for surviving non-original, non-promoted-here pieces!
    // Add direct edges when all neighbors except <=1 are BLOCKED and the remaining neighbor has a
    // permanent pawn occFrom event (note: pawns are never castling partners of non-pawns, so strict < holds!).
    for (int sq = 0; sq < 64; sq++) {
        if (evArrPiece[sq] < 0 || canBeOrigOnSq[sq] || canBePromOnSq[sq]) continue;
        char ch = p.d[sq];
        int pt = charToPType(ch, sq);
        auto nbrs = moveNeighbors(pt, sq);
        int openNbr = -1, nOpen = 0;
        for (int v : nbrs) {
            if (bi.blocked[v]) continue;
            openNbr = v;
            nOpen++;
        }
        if (nOpen == 0) {
            // Statically sealed!
            res.refuted = true;
            res.reason = "SPACE_TIME_CAGE_ENTRY";
            res.witnessJson = "{\"reason\":\"SPACE_TIME_CAGE_ENTRY\",\"detail\":\"All move-neighbors of " + sqName(sq) + " are BLOCKED\"}";
            return res;
        }
        if (nOpen == 1) {
            // Every non-X permanent pawn occupancy on openNbr MUST start AFTER arr(X, sq)!
            for (const auto& oc : occFrom[openNbr]) {
                if (oc.ownerId < 16) { // surviving pawn!
                    dag.addEdge(evArrPiece[sq], oc.ev, 1, "L7_ENTRY_BEFORE_SEAL",
                                sqName(sq) + " sole non-blocked entry " + sqName(openNbr) + " sealed by " + dag.names[oc.ev]);
                }
            }
        }
    }

    // Run DAG transitive closure & cycle check!
    std::vector<std::vector<bool>> reach, strictR;
    std::string cycJson;
    if (dag.analyze(reach, strictR, cycJson)) {
        res.refuted = true;
        res.reason = "TEMPORAL_CYCLE";
        res.witnessJson = cycJson;
        return res;
    }

    // Second-pass L7 using transitive closure: if ALL neighbors of sq have permanent pawn/BLOCKED occFrom[v]
    // and one neighbor v* dominates all others (reach[occ(v)][occ(v*)]), add arr(X, sq) < occ(v*) and re-check!
    bool addedL7Pass2 = false;
    for (int sq = 0; sq < 64; sq++) {
        if (evArrPiece[sq] < 0 || canBeOrigOnSq[sq] || canBePromOnSq[sq]) continue;
        char ch = p.d[sq];
        int pt = charToPType(ch, sq);
        auto nbrs = moveNeighbors(pt, sq);
        std::vector<int> nOccEv;
        bool allHavePawnOrBlocked = true;
        for (int v : nbrs) {
            if (bi.blocked[v]) { nOccEv.push_back(evStart); continue; }
            int pev = -1;
            for (const auto& oc : occFrom[v]) if (oc.ownerId < 16) { pev = oc.ev; break; }
            if (pev < 0) { allHavePawnOrBlocked = false; break; }
            nOccEv.push_back(pev);
        }
        if (!allHavePawnOrBlocked || nOccEv.empty()) continue;
        // Find a dominating max event among nOccEv
        int domEv = -1;
        for (int cand : nOccEv) {
            bool ok = true;
            for (int oth : nOccEv) if (!reach[oth][cand]) { ok = false; break; }
            if (ok) { domEv = cand; break; }
        }
        if (domEv >= 0 && !strictR[evArrPiece[sq]][domEv]) {
            dag.addEdge(evArrPiece[sq], domEv, 1, "L7_ALL_NEIGHBORS_SEALED_BY",
                        sqName(sq) + " all neighbors sealed by " + dag.names[domEv]);
            addedL7Pass2 = true;
        }
    }
    if (addedL7Pass2) {
        if (dag.analyze(reach, strictR, cycJson)) {
            res.refuted = true;
            res.reason = "TEMPORAL_CYCLE";
            res.witnessJson = cycJson;
            return res;
        }
    }

    // Helper: check if edge (a, b) is blocked by non-ownerId obstacles over [t0, t1]
    // Returns blocking lemma string if blocked, else empty string.
    auto edgeBlockReason = [&](int a, int b, int t0, int t1, int selfOwnerId, bool allowOrigOnA) -> std::string {
        if (bi.blocked[b]) return "BLOCKED(" + sqName(b) + ")";
        if (bi.blocked[a] && !allowOrigOnA) return "BLOCKED(" + sqName(a) + ")";
        // b permanently occupied from <= t0 (covers [t0, t1])
        for (const auto& oc : occFrom[b]) {
            if (oc.ownerId == selfOwnerId) continue;
            if (oc.ownerId >= 100 && oc.ownerId < 200) continue; // only use pawns/blocked/sealed? Wait: non-pawn arr is valid if < t0 too, actually pawn+origB is plenty & super clean!
            if (reach[oc.ev][t0]) return "PERM_FROM_BEFORE_T0(" + sqName(b) + "," + dag.names[oc.ev] + ")";
        }
        // b occupied from 0 until > t1 (covers [0, t1])
        for (const auto& oc : occUntil[b]) {
            if (oc.ownerId == selfOwnerId) continue;
            if (strictR[t1][oc.ev]) return "INIT_UNTIL_AFTER_T1(" + sqName(b) + "," + dag.names[oc.ev] + ")";
        }
        // Overlap barrier across (a, b): a occupied on [0, tv-1] and b occupied on [tu, T] with tu <= tv!
        for (const auto& oa : occUntil[a]) {
            if (oa.ownerId == selfOwnerId) continue;
            for (const auto& ob : occFrom[b]) {
                if (ob.ownerId == selfOwnerId || (ob.ownerId >= 100 && ob.ownerId < 200)) continue;
                if (reach[ob.ev][oa.ev]) {
                    return "OVERLAP_BARRIER(" + sqName(a) + ":" + dag.names[oa.ev] + ">=" + sqName(b) + ":" + dag.names[ob.ev] + ")";
                }
            }
        }
        // Symmetric overlap barrier: b occupied on [0, tv-1] and a occupied on [tu, T] with tu <= tv!
        for (const auto& ob : occUntil[b]) {
            if (ob.ownerId == selfOwnerId) continue;
            for (const auto& oa : occFrom[a]) {
                if (oa.ownerId == selfOwnerId || (oa.ownerId >= 100 && oa.ownerId < 200)) continue;
                if (reach[oa.ev][ob.ev]) {
                    return "OVERLAP_BARRIER(" + sqName(b) + ":" + dag.names[ob.ev] + ">=" + sqName(a) + ":" + dag.names[oa.ev] + ")";
                }
            }
        }
        return "";
    };

    // Helper: BFS component from startSq over [t0, t1]
    auto bfsCage = [&](int startSq, int pt, int t0, int t1, int selfOwnerId,
                       std::vector<bool>& inR, std::vector<std::tuple<int,int,std::string>>& bBlocks) {
        inR.assign(64, false);
        bBlocks.clear();
        inR[startSq] = true;
        std::vector<int> q = {startSq};
        for (size_t qi = 0; qi < q.size(); qi++) {
            int u = q[qi];
            for (int v : moveNeighbors(pt, u)) {
                if (inR[v]) continue;
                std::string blk = edgeBlockReason(u, v, t0, t1, selfOwnerId, u == startSq);
                if (blk.empty()) {
                    inR[v] = true;
                    q.push_back(v);
                } else {
                    bBlocks.push_back({u, v, blk});
                }
            }
        }
    };

    // L8a (Part 1): Full-game [START, END] Entry Cage BFS for every surviving non-pawn piece!
    for (int sq = 0; sq < 64; sq++) {
        if (evArrPiece[sq] < 0) continue;
        char ch = p.d[sq];
        int c = isW(ch) ? WHITE : BLACK;
        int pt = charToPType(ch, sq);
        std::vector<bool> inR;
        std::vector<std::tuple<int,int,std::string>> bBlocks;
        bfsCage(sq, pt, evStart, evEnd, 100 + sq, inR, bBlocks);
        int rSize = 0;
        for (int s = 0; s < 64; s++) if (inR[s]) rSize++;
        if (rSize >= 20) continue; // fast skip open board
        int goalInR = 0, origInR = 0, promInR = 0;
        for (int s = 0; s < 64; s++) {
            if (!inR[s]) continue;
            if (p.d[s] != EMPTY && (isW(p.d[s]) ? WHITE : BLACK) == c && charToPType(p.d[s], s) == pt) goalInR++;
            if (isOrigSquareOf(c, pt, s)) origInR++;
        }
        if (pt != PT_K) {
            int promY = (c == WHITE) ? 7 : 0;
            for (int pid = 0; pid < 16; pid++) {
                if (!kl.isPromPawn[pid] || (pid < 8 ? WHITE : BLACK) != c) continue;
                int psq = mkSq(kl.promFile[pid], promY);
                if (!inR[psq]) continue;
                if (kl.promFixedType[pid] != PT_NONE && kl.promFixedType[pid] != pt) continue;
                if (pt == PT_LB && !isLightSq(psq)) continue;
                if (pt == PT_DB && !isDarkSq(psq)) continue;
                promInR++;
            }
        }
        if (goalInR > origInR + promInR) {
            res.refuted = true;
            res.reason = "SPACE_TIME_CAGE_ENTRY";
            std::ostringstream ss;
            ss << "{\"reason\":\"SPACE_TIME_CAGE_ENTRY\",\"piece\":{\"color\":\"" << (c == WHITE ? "W" : "B")
               << "\",\"type\":\"" << ptName(pt) << "\",\"square\":\"" << sqName(sq)
               << "\"},\"window\":[\"START\",\"END\"],\"component\":[";
            bool first = true;
            for (int s = 0; s < 64; s++) if (inR[s]) { if (!first) ss << ","; first = false; ss << "\"" << sqName(s) << "\""; }
            ss << "],\"goal_in_R\":" << goalInR << ",\"orig_in_R\":" << origInR << ",\"prom_in_R\":" << promInR
               << ",\"boundary_blocks\":[";
            for (size_t i = 0; i < bBlocks.size(); i++) {
                if (i) ss << ",";
                auto& [u, v, blk] = bBlocks[i];
                ss << "{\"from\":\"" << sqName(u) << "\",\"to\":\"" << sqName(v) << "\",\"lemma\":\"" << jsonEscape(blk) << "\"}";
            }
            ss << "]}";
            res.witnessJson = ss.str();
            return res;
        }
    }

    // L8a (Part 2): Captured Non-Pawn Victim Entry Check (e.g. O7: wR captured on f2 at e3xf2!)
    for (int i = 0; i < E; i++) {
        const PkMove& m = kl.moves[i];
        if (m.kind != PK_PXPC && m.kind != PK_PXPC_PROM) continue;
        int vColor = 1 - m.color;
        int vPt = m.taken;
        int pm = kl.moverId[i];
        int vTo = csp.postVar[i][pm];
        if (vTo < 0 || !domFixed(dom[vTo])) continue;
        int tsq = mkSq(m.toFile, domLo(dom[vTo]));
        // Check single-square sealed entry on [t0, evCap[i]] whenever tsq was occupied by an initial unit until t0 < evCap[i]!
        if (!isOrigSquareOf(vColor, vPt, tsq) && sqY(tsq) != (vColor == WHITE ? 7 : 0)) {
            for (const auto& oc : occUntil[tsq]) {
                if (!reach[oc.ev][evCap[i]]) continue;
                int t0 = oc.ev;
                // Check if EVERY move-neighbor of tsq for vPt is blocked throughout [t0, evCap[i]]!
                auto nbrs = moveNeighbors(vPt, tsq);
                bool allBlk = true;
                std::vector<std::pair<int, std::string>> bProofs;
                for (int v : nbrs) {
                    std::string blk = edgeBlockReason(tsq, v, t0, evCap[i], -1, true);
                    if (blk.empty()) { allBlk = false; break; }
                    bProofs.push_back({v, blk});
                }
                if (allBlk && !nbrs.empty()) {
                    res.refuted = true;
                    res.reason = "SPACE_TIME_CAGE_ENTRY";
                    std::ostringstream ss;
                    ss << "{\"reason\":\"SPACE_TIME_CAGE_ENTRY\",\"victim_event\":\"cap" << i << ":" << jsonEscape(pkMoveStr(m))
                       << "\",\"piece\":{\"color\":\"" << (vColor == WHITE ? "W" : "B")
                       << "\",\"type\":\"" << ptName(vPt) << "\",\"square\":\"" << sqName(tsq)
                       << "\"},\"window\":[\"" << jsonEscape(dag.names[t0]) << "\",\"" << jsonEscape(dag.names[evCap[i]])
                       << "\"],\"component\":[\"" << sqName(tsq) << "\"],\"boundary_blocks\":[";
                    for (size_t k = 0; k < bProofs.size(); k++) {
                        if (k) ss << ",";
                        ss << "{\"from\":\"" << sqName(tsq) << "\",\"to\":\"" << sqName(bProofs[k].first)
                           << "\",\"lemma\":\"" << jsonEscape(bProofs[k].second) << "\"}";
                    }
                    ss << "]}";
                    res.witnessJson = ss.str();
                    return res;
                }
            }
        }
    }

    // L8b: Post-Promotion Exit Cage + Exit-Cycle + Exact Max-Flow Promotion-Type Matching!
    // Part 1: Capture-promotions
    for (int i = 0; i < E; i++) {
        const PkMove& m = kl.moves[i];
        if (m.kind != PK_PXPC_PROM && m.kind != PK_PXPROMP_PROM) continue;
        int c = m.color, pt = m.prom;
        int psq = mkSq(m.toFile, c == WHITE ? 7 : 0);
        // Count captures of (c, pt) strictly after i (plus PxP captures of (c, pt))
        int remCaps = kl.pxpCount[1 - c][pt];
        for (int j = i + 1; j < E; j++) {
            const PkMove& mj = kl.moves[j];
            if (mj.color == 1 - c && (mj.kind == PK_PXPC || mj.kind == PK_PXPC_PROM) && mj.taken == pt) remCaps++;
        }
        std::vector<bool> inR;
        std::vector<std::tuple<int,int,std::string>> bBlocks;
        bfsCage(psq, pt, evCap[i], evEnd, -1, inR, bBlocks);
        int goalInR = 0;
        for (int s = 0; s < 64; s++) {
            if (inR[s] && p.d[s] != EMPTY && (isW(p.d[s]) ? WHITE : BLACK) == c && charToPType(p.d[s], s) == pt) goalInR++;
        }
        if (goalInR + remCaps < 1) {
            res.refuted = true;
            res.reason = "POST_PROM_TRAPPED";
            std::ostringstream ss;
            ss << "{\"reason\":\"POST_PROM_TRAPPED\",\"event\":\"cap" << i << ":" << jsonEscape(pkMoveStr(m))
               << "\",\"square\":\"" << sqName(psq) << "\",\"color\":\"" << (c == WHITE ? "W" : "B")
               << "\",\"type\":\"" << ptName(pt) << "\",\"goal_in_R\":" << goalInR << ",\"rem_caps\":" << remCaps << "}";
            res.witnessJson = ss.str();
            return res;
        }
    }

    // Part 2: Leaf + Pre-Capture Forward Promotions Exact Max-Flow Matching (O2, O3, O6!)
    for (int c = 0; c < 2; c++) {
        int mSlots = kl.totalNeedFwd[c];
        if (mSlots <= 0) continue;
        std::vector<int> slotPids;
        for (int pid = 0; pid < 16; pid++) {
            if (kl.isPromPawn[pid] && kl.promEventIdx[pid] < 0 && (pid < 8 ? WHITE : BLACK) == c) {
                slotPids.push_back(pid);
            }
        }
        if ((int)slotPids.size() < mSlots) {
            res.refuted = true;
            res.reason = "PROM_TYPE_MATCHING_UNSAT";
            res.witnessJson = "{\"reason\":\"PROM_TYPE_MATCHING_UNSAT\",\"detail\":\"Fewer forward prom slots than needed\"}";
            return res;
        }

        // Collect all surviving goal squares for each non-pawn type PT_Q..PT_N
        std::vector<int> goalSqs[5];
        for (int sq = 0; sq < 64; sq++) {
            if (p.d[sq] == EMPTY || (isW(p.d[sq]) ? WHITE : BLACK) != c) continue;
            int pt = charToPType(p.d[sq], sq);
            if (pt >= 0 && pt < 5) goalSqs[pt].push_back(sq);
        }

        // Build flow network:
        // 0 = S, 1..nS = slots, then goal-piece nodes (t, k), then type nodes (0..4), then T
        int nS = (int)slotPids.size();
        int S = 0;
        int baseSlot = 1;
        int curNode = baseSlot + nS;
        int goalNodeIdx[5][16];
        for (int t = 0; t < 5; t++) {
            for (size_t k = 0; k < goalSqs[t].size(); k++) goalNodeIdx[t][k] = curNode++;
        }
        int baseType = curNode;
        curNode += 5;
        int T = curNode++;

        std::vector<std::tuple<int,int,int>> arcs;
        for (int j = 0; j < nS; j++) arcs.push_back({S, baseSlot + j, 1});
        for (int t = 0; t < 5; t++) {
            if (kl.needFwd[c][t] > 0) arcs.push_back({baseType + t, T, kl.needFwd[c][t]});
            for (size_t k = 0; k < goalSqs[t].size(); k++) {
                arcs.push_back({goalNodeIdx[t][k], baseType + t, 1});
            }
        }

        // For certificate reporting
        std::vector<std::string> slotDetails;
        int promY = (c == WHITE) ? 7 : 0;
        for (int j = 0; j < nS; j++) {
            int pid = slotPids[j];
            int psq = mkSq(kl.promFile[pid], promY);
            int tProm = evProm[pid];
            std::ostringstream sd;
            sd << "{\"pawn\":\"" << pawnTag(pid) << "\",\"square\":\"" << sqName(psq) << "\",\"allowed\":[";
            bool firstA = true;
            std::vector<std::string> rejReasons;
            for (int t = 0; t < 5; t++) {
                if (kl.needFwd[c][t] <= 0) continue;
                if (t == PT_LB && !isLightSq(psq)) { rejReasons.push_back("LB:wrong_square_color"); continue; }
                if (t == PT_DB && !isDarkSq(psq))  { rejReasons.push_back("DB:wrong_square_color"); continue; }

                // Check Exit-Cycle if goal[psq] != (c, t) and goal[psq] is a surviving non-pawn piece X!
                bool exitCycle = false;
                std::string exitCycNote;
                bool staysOnPsq = (p.d[psq] != EMPTY && (isW(p.d[psq]) ? WHITE : BLACK) == c && charToPType(p.d[psq], psq) == t);
                if (!staysOnPsq && evArrPiece[psq] >= 0) {
                    // Promoted piece MUST exit psq at t_exit > tProm, and X arrives on psq at arr(X, psq) > t_exit!
                    // Check if EVERY move-neighbor v in N(t, psq) is blocked on [0, t_vac(v)-1]:
                    auto nbrs = moveNeighbors(t, psq);
                    int openCnt = 0, singleVacEv = -1;
                    bool hasFree = false;
                    for (int v : nbrs) {
                        if (bi.blocked[v]) continue;
                        int vacEv = -1;
                        for (const auto& oc : occUntil[v]) {
                            if (oc.ownerId == pid) continue;
                            vacEv = oc.ev;
                            break;
                        }
                        if (vacEv < 0) { hasFree = true; break; }
                        openCnt++;
                        singleVacEv = vacEv;
                    }
                    if (!hasFree) {
                        if (openCnt == 0) {
                            exitCycle = true;
                            exitCycNote = "all_exits_BLOCKED";
                        } else if (openCnt == 1) {
                            // Need singleVacEv < t_exit < arr(X, psq)!
                            // Contradiction if reach[arr(X, psq)][singleVacEv]!
                            if (reach[evArrPiece[psq]][singleVacEv]) {
                                exitCycle = true;
                                exitCycNote = "exit_cycle:" + dag.names[singleVacEv] + "<exit<" + dag.names[evArrPiece[psq]] + "<=" + dag.names[singleVacEv];
                            }
                        }
                    }
                }
                if (exitCycle) {
                    rejReasons.push_back(std::string(ptName(t)) + ":" + exitCycNote);
                    continue;
                }

                // Compute Exit Cage R_exit(psq, t) over [tProm, END]
                std::vector<bool> inR;
                std::vector<std::tuple<int,int,std::string>> bBlocks;
                bfsCage(psq, t, tProm, evEnd, -1, inR, bBlocks);
                int reachableGoals = 0;
                for (size_t k = 0; k < goalSqs[t].size(); k++) {
                    if (inR[goalSqs[t][k]]) {
                        arcs.push_back({baseSlot + j, goalNodeIdx[t][k], 1});
                        reachableGoals++;
                    }
                }
                if (reachableGoals > 0) {
                    if (!firstA) sd << ",";
                    firstA = false;
                    sd << "\"" << ptName(t) << "\"";
                } else {
                    std::string bstr;
                    for (size_t bi2 = 0; bi2 < bBlocks.size(); bi2++) {
                        if (bi2) bstr += ";";
                        bstr += std::get<2>(bBlocks[bi2]);
                    }
                    rejReasons.push_back(std::string(ptName(t)) + ":trapped_cage(" + bstr + ")");
                }
            }
            sd << "],\"rejected\":[";
            for (size_t ri = 0; ri < rejReasons.size(); ri++) {
                if (ri) sd << ",";
                sd << "\"" << jsonEscape(rejReasons[ri]) << "\"";
            }
            sd << "]}";
            slotDetails.push_back(sd.str());
        }

        int mf = maxFlowSmall(curNode, S, T, arcs);
        if (mf < mSlots) {
            res.refuted = true;
            res.reason = "PROM_TYPE_MATCHING_UNSAT";
            std::ostringstream ss;
            ss << "{\"reason\":\"PROM_TYPE_MATCHING_UNSAT\",\"color\":\"" << (c == WHITE ? "W" : "B")
               << "\",\"required_flow\":" << mSlots << ",\"max_flow\":" << mf << ",\"needed\":{";
            bool fn = true;
            for (int t = 0; t < 5; t++) if (kl.needFwd[c][t] > 0) {
                if (!fn) ss << ",";
                fn = false;
                ss << "\"" << ptName(t) << "\":" << kl.needFwd[c][t];
            }
            ss << "},\"slots\":[";
            for (size_t j = 0; j < slotDetails.size(); j++) {
                if (j) ss << ",";
                ss << slotDetails[j];
            }
            ss << "]}";
            res.witnessJson = ss.str();
            return res;
        }
    }

    return res; // Not refuted!
}

// ============================================================================
// Selective Rank-Domain Case Splitting (when interval bounds alone don't refute)
// ============================================================================
static Obstruction checkLeafWithRankSplit(const Pos& p, const BoardInfo& bi,
                                          const KernelLeaf& kl, const Config& cfg) {
    RankCSP csp;
    buildRankCSP(p, bi, kl, csp);
    std::vector<uint8_t> dom = csp.dom;
    std::string failMsg;
    if (!csp.propagate(dom, failMsg)) {
        return {true, "RANK_CSP_UNSAT", "{\"reason\":\"RANK_CSP_UNSAT\",\"detail\":\"" + jsonEscape(failMsg) + "\"}"};
    }

    // Fast path: check Space-Time directly on propagated interval domains (0 branching!)
    Obstruction ob0 = checkSpaceTimeOnDomains(p, bi, kl, csp, dom);
    if (ob0.refuted) return ob0;

    // Identify non-singleton capture-event variables (fromVar / toVar) to split on
    std::vector<int> splitVars;
    for (int i = 0; i < kl.nNonPxP; i++) {
        int pm = kl.moverId[i];
        if (kl.moves[i].fromFile >= 0 && csp.postVar[i][pm] >= 0) {
            int v = csp.postVar[i][pm];
            if (!domFixed(dom[v])) splitVars.push_back(v);
        }
        int pv = kl.victimId[i];
        if (pv < 16 && csp.preVar[i][pv] >= 0) {
            int v = csp.preVar[i][pv];
            if (!domFixed(dom[v])) splitVars.push_back(v);
        }
    }
    if (splitVars.empty()) return {false, "", ""};

    int branchesLeft = cfg.maxRankBranches;
    auto rec = [&](auto&& self, int idx, const std::vector<uint8_t>& curDom, std::string& outJson) -> bool {
        while (idx < (int)splitVars.size() && domFixed(curDom[splitVars[idx]])) idx++;
        if (idx >= (int)splitVars.size()) {
            Obstruction ob = checkSpaceTimeOnDomains(p, bi, kl, csp, curDom);
            if (ob.refuted) { outJson = ob.witnessJson; return true; }
            return false;
        }
        if (branchesLeft <= 0) return false;
        int v = splitVars[idx];
        uint8_t m = curDom[v];
        std::vector<std::pair<int, std::string>> subCerts;
        for (int y = 0; y < 8; y++) {
            if (!(m & (1u << y))) continue;
            if (branchesLeft <= 0) return false;
            branchesLeft--;
            std::vector<uint8_t> nd = curDom;
            nd[v] = (uint8_t)(1u << y);
            std::string fm;
            if (!csp.propagate(nd, fm)) {
                subCerts.push_back({y + 1, "{\"reason\":\"RANK_CSP_UNSAT\",\"detail\":\"" + jsonEscape(fm) + "\"}"});
                continue;
            }
            Obstruction ob = checkSpaceTimeOnDomains(p, bi, kl, csp, nd);
            if (ob.refuted) {
                subCerts.push_back({y + 1, ob.witnessJson});
                continue;
            }
            std::string sj;
            if (!self(self, idx + 1, nd, sj)) return false;
            subCerts.push_back({y + 1, sj});
        }
        std::ostringstream ss;
        ss << "{\"reason\":\"CASE_SPLIT_RANKS\",\"var\":\"" << jsonEscape(csp.varName[v]) << "\",\"branches\":[";
        for (size_t i = 0; i < subCerts.size(); i++) {
            if (i) ss << ",";
            ss << "{\"rank\":" << subCerts[i].first << ",\"obstruction\":" << subCerts[i].second << "}";
        }
        ss << "]}";
        outJson = ss.str();
        return true;
    };

    std::string splitJson;
    if (rec(rec, 0, dom, splitJson)) {
        return {true, "CASE_SPLIT_RANKS", splitJson};
    }
    return {false, "", ""};
}

// ============================================================================
// Exhaustive Clean-Room ProofKernel Enumerator
// ============================================================================
struct PKSearchState {
    const Pos& p;
    const BoardInfo& bi;
    const Config& cfg;

    ColState cols[8];
    int pieceCnt[2][6];
    int goalCnt[2][6];
    int remainingMoves;
    int remainingCaps[2]; // [c] = remaining captures of color c's pieces
    bool onlyPxP = false;
    int lastPxPKey = -1;

    bool canPromFwd[2][8];
    bool canPromCap[2][8]; // [c][toFile]
    uint32_t goalColCode[8];
    bool goalHasOpp[8];

    std::vector<PkMove> forcedDeadMoves;
    std::vector<PkMove> path;

    uint64_t nodes = 0;
    uint64_t totalKernels = 0;
    bool aborted = false;
    bool foundSurvivor = false;

    std::map<std::string, uint64_t> reasonCounts;
    struct ClassRec {
        std::string sampleMoves;
        std::string reason;
        std::string witnessJson;
        uint64_t count = 0;
    };
    std::map<std::string, ClassRec> refutedClasses;

    // Exact collision-free memoization ONLY for states that yield ZERO valid ProofKernel leaves (NO_KERNEL)!
    struct ExactStateKey {
        uint32_t colCode[8];
        uint8_t  pcnt[12];
        uint8_t  flags;     // bit0=onlyPxP, bits 1..5=(lastPxPKey+1)
        uint8_t  remMoves;
        bool operator==(const ExactStateKey& o) const {
            return memcmp(this, &o, sizeof(ExactStateKey)) == 0;
        }
    };
    struct Hasher {
        size_t operator()(const ExactStateKey& k) const {
            uint64_t h = 0x123456789abcdef0ULL;
            for (int f = 0; f < 8; f++) {
                h ^= (uint64_t)k.colCode[f] * (0x9e3779b97f4a7c15ULL + (uint64_t)f * 0xbf58476d1ce4e5b9ULL);
                h = (h ^ (h >> 30)) * 0xbf58476d1ce4e5b9ULL;
            }
            uint64_t tail = 0;
            for (int i = 0; i < 12; i++) tail = (tail << 4) | (uint64_t)(k.pcnt[i] & 15);
            tail ^= ((uint64_t)k.flags << 48) | ((uint64_t)k.remMoves << 56);
            h ^= tail * 0x94d049bb133111ebULL;
            return (size_t)(h ^ (h >> 31));
        }
    };
    std::unordered_set<ExactStateKey, Hasher> htNoKernel;

    PKSearchState(const Pos& p_, const BoardInfo& bi_, const Config& cfg_) : p(p_), bi(bi_), cfg(cfg_) {
        for (int f = 0; f < 8; f++) {
            cols[f].ids[0] = (uint8_t)f;      // W_f
            cols[f].ids[1] = (uint8_t)(8 + f);// B_f
            cols[f].n = 2;
            uint32_t gc = (1u << bi.gColLen[f]);
            bool seenW = false, hasOpp = false;
            for (int i = 0; i < bi.gColLen[f]; i++) {
                if (bi.gColColor[f][i] == BLACK) { gc |= (1u << i); if (seenW) hasOpp = true; }
                else seenW = true;
            }
            goalColCode[f] = gc;
            goalHasOpp[f] = hasOpp;
        }
        int initCnt[6] = {1, 2, 1, 1, 2, 8};
        for (int c = 0; c < 2; c++) {
            for (int t = 0; t < 6; t++) {
                pieceCnt[c][t] = initCnt[t];
                goalCnt[c][t] = bi.cnt[c][t];
            }
            remainingCaps[c] = bi.miss[c];
        }
        remainingMoves = bi.caps;

        for (int c = 0; c < 2; c++) {
            int promY = (c == WHITE) ? 7 : 0;
            int preY  = (c == WHITE) ? 6 : 1;
            for (int f = 0; f < 8; f++) {
                canPromCap[c][f] = !bi.blocked[mkSq(f, promY)];
                canPromFwd[c][f] = !bi.blocked[mkSq(f, promY)] && !bi.blocked[mkSq(f, preY)];
            }
        }

        // Apply forced dead trapped original bishop captures up front!
        for (int c = 0; c < 2; c++) {
            for (int b = 0; b < 2; b++) {
                if (bi.deadTrapB[c][b]) {
                    int pt = (b == 0) ? PT_DB : PT_LB;
                    PkMove dm{PK_PCXPC, 1 - c, -1, -1, -1, -1, pt, PT_NONE, -1, -1, 0};
                    forcedDeadMoves.push_back(dm);
                    pieceCnt[c][pt]--;
                    remainingCaps[c]--;
                    remainingMoves--;
                }
            }
        }
    }

    inline ExactStateKey getStateKey() const {
        ExactStateKey k;
        memset(&k, 0, sizeof k);
        for (int f = 0; f < 8; f++) k.colCode[f] = cols[f].colorCode();
        for (int c = 0; c < 2; c++)
            for (int t = 0; t < 6; t++) k.pcnt[c * 6 + t] = (uint8_t)pieceCnt[c][t];
        k.flags = (uint8_t)((onlyPxP ? 1u : 0u) | ((uint32_t)((lastPxPKey + 1) & 31) << 1));
        k.remMoves = (uint8_t)remainingMoves;
        return k;
    }

    // Check if column f can turn into goalCol[f] by forward promotions ONLY.
    // Returns unique offset >= 0 if complete, else -1.
    int findCompleteOffset(int f) const {
        const ColState& col = cols[f];
        int n = col.n, gn = bi.gColLen[f];
        if (gn > n) return -1;
        for (int offs = 0; offs + gn <= n; offs++) {
            bool ok = true;
            for (int i = 0; i < gn; i++) {
                if ((col.ids[offs + i] >= 8 ? BLACK : WHITE) != bi.gColColor[f][i]) { ok = false; break; }
            }
            if (!ok) continue;
            int nB = offs, nW = n - offs - gn;
            if (nB > 0 && !canPromFwd[BLACK][f]) continue;
            if (nW > 0 && !canPromFwd[WHITE][f]) continue;
            for (int i = 0; i < offs; i++) {
                if (col.ids[i] < 8) { ok = false; break; }
                if (i == n - 1 && bi.unmovedPawn[BLACK][f]) { ok = false; break; }
            }
            if (!ok) continue;
            for (int i = offs + gn; i < n; i++) {
                if (col.ids[i] >= 8) { ok = false; break; }
                if (i == 0 && bi.unmovedPawn[WHITE][f]) { ok = false; break; }
            }
            if (!ok) continue;
            return offs;
        }
        return -1;
    }

    inline bool canMoveColIdx(int f, int idx) const {
        int n = cols[f].n;
        if (idx == 0 && bi.unmovedPawn[WHITE][f] && cols[f].ids[0] == (uint8_t)f) return false;
        if (idx == n - 1 && bi.unmovedPawn[BLACK][f] && cols[f].ids[n - 1] == (uint8_t)(8 + f)) return false;
        return true;
    }

    inline bool canInsertColIdx(int f, int idx) const {
        int n = cols[f].n;
        if (idx == 0 && bi.unmovedPawn[WHITE][f]) return false;
        if (idx == n && bi.unmovedPawn[BLACK][f]) return false;
        return true;
    }

    bool goalPossible() const {
        if (remainingMoves < 0 || remainingCaps[WHITE] < 0 || remainingCaps[BLACK] < 0) return false;
        // 1. Greedy adjacent-pair cover of incomplete files
        int minM = 0;
        for (int f = 0; f < 8; f++) {
            if (findCompleteOffset(f) < 0) { minM++; f++; }
        }
        if (onlyPxP && minM > 0) return false;
        if (minM > remainingMoves) return false;

        // 2. Spare pawns & excess non-pawn check per color + C19 mid-search opposing-file potential bound (PROVEN)
        int spare[2], excNonP[2], dRem[2];
        for (int c = 0; c < 2; c++) {
            spare[c] = pieceCnt[c][PT_P] - goalCnt[c][PT_P];
            excNonP[c] = 0;
            for (int t = 0; t < 5; t++) {
                if (pieceCnt[c][t] < goalCnt[c][t]) spare[c] -= (goalCnt[c][t] - pieceCnt[c][t]);
                else if (pieceCnt[c][t] > goalCnt[c][t]) excNonP[c] += (pieceCnt[c][t] - goalCnt[c][t]);
            }
            if (spare[c] < 0) return false;
            if (excNonP[c] > remainingCaps[c]) return false;
            dRem[c] = std::min(spare[c], remainingCaps[c] - excNonP[c]);
        }
        // C19 Lemma 1 mid-search potential on S = {f : !goalHasOpp[f]}:
        // Every remaining capture drops O_S by <= 1 + [victim is a pawn].
        // Piece x Piece drops O_S by 0.
        int oMustDrop = 0;
        for (int f = 0; f < 8; f++) {
            if (goalHasOpp[f]) continue;
            bool seenW = false;
            for (int i = 0; i < cols[f].n; i++) {
                if (cols[f].ids[i] < 8) seenW = true;
                else if (seenW) { oMustDrop++; break; }
            }
        }
        if (onlyPxP && oMustDrop > 0) return false;
        if (oMustDrop > remainingMoves + dRem[WHITE] + dRem[BLACK]) return false;

        // 3. Per-color file-distance + bishop-color lower bound (sound!)
        for (int c = 0; c < 2; c++) {
            int needed[8], minD[8];
            int availIdx = -100;
            int maxBishProm[2] = {0, 0}; // 0=DB, 1=LB
            int promY = (c == WHITE) ? 7 : 0;
            for (int f = 0; f < 8; f++) {
                int diff = bi.gColCnt[c][f] - cols[f].countColor(c);
                needed[f] = diff;
                if (diff < 0) {
                    availIdx = f;
                    if (canPromFwd[c][f]) {
                        int psq = mkSq(f, promY);
                        int bCol = isLightSq(psq) ? 1 : 0;
                        int cap = bi.sealedPromSq[c][f] ? ((p.d[psq] == (c == WHITE ? 'B' : 'b')) ? 1 : 0) : -diff;
                        maxBishProm[bCol] += std::min(-diff, cap);
                    }
                }
                minD[f] = f - availIdx;
            }
            availIdx = 100;
            int minCapOpp = 0;
            for (int f = 7; f >= 0; f--) {
                if (needed[f] < 0) availIdx = f;
                else if (needed[f] > 0) minCapOpp += needed[f] * std::min(minD[f], availIdx - f);
            }
            int needDB = std::max(0, goalCnt[c][PT_DB] - pieceCnt[c][PT_DB]);
            int needLB = std::max(0, goalCnt[c][PT_LB] - pieceCnt[c][PT_LB]);
            minCapOpp = std::max(minCapOpp, needDB - maxBishProm[0]);
            minCapOpp = std::max(minCapOpp, needLB - maxBishProm[1]);
            if (minCapOpp > remainingCaps[1 - c]) return false;
        }
        return true;
    }

    // Evaluate a leaf (remainingMoves == 0)
    // Returns: 0 = not a valid PK leaf, 1 = valid leaf AND refuted, 2 = valid leaf SURVIVED!
    int evaluateLeaf() {
        for (int c = 0; c < 2; c++) {
            for (int t = 0; t < 5; t++) if (pieceCnt[c][t] > goalCnt[c][t]) return 0;
        }
        int offs[8];
        int promAvail[2] = {0, 0}, promAvailDB[2] = {0, 0}, promAvailLB[2] = {0, 0};
        for (int f = 0; f < 8; f++) {
            offs[f] = findCompleteOffset(f);
            if (offs[f] < 0) return 0;
            int nB = offs[f];
            int nW = cols[f].n - offs[f] - bi.gColLen[f];
            promAvail[WHITE] += nW;
            promAvail[BLACK] += nB;
            if (nW > 0) {
                int psq = mkSq(f, 7);
                int bMax = bi.sealedPromSq[WHITE][f] ? (p.d[psq] == 'B' ? 1 : 0) : nW;
                if (isLightSq(psq)) promAvailLB[WHITE] += bMax; else promAvailDB[WHITE] += bMax;
            }
            if (nB > 0) {
                int psq = mkSq(f, 0);
                int bMax = bi.sealedPromSq[BLACK][f] ? (p.d[psq] == 'b' ? 1 : 0) : nB;
                if (isLightSq(psq)) promAvailLB[BLACK] += bMax; else promAvailDB[BLACK] += bMax;
            }
        }
        for (int c = 0; c < 2; c++) {
            int needTot = 0;
            for (int t = 0; t < 5; t++) needTot += (goalCnt[c][t] - pieceCnt[c][t]);
            int needDB = goalCnt[c][PT_DB] - pieceCnt[c][PT_DB];
            int needLB = goalCnt[c][PT_LB] - pieceCnt[c][PT_LB];
            if (promAvail[c] != needTot) return 0;
            if (promAvailDB[c] < needDB || promAvailLB[c] < needLB) return 0;
            // Check sealed required bishop files have >= 1 forward promotion
            int promY = (c == WHITE) ? 7 : 0;
            char myB = (c == WHITE) ? 'B' : 'b';
            for (int f = 0; f < 8; f++) {
                if (bi.sealedPromSq[c][f] && p.d[mkSq(f, promY)] == myB) {
                    int nFwd = (c == WHITE) ? (cols[f].n - offs[f] - bi.gColLen[f]) : offs[f];
                    if (nFwd == 0) return 0; // Sealed rank-8/1 bishop MUST be forward-promoted!
                }
            }
        }

        // Valid ProofKernel leaf! Build KernelLeaf structure by replaying path cleanly
        totalKernels++;
        if (totalKernels > cfg.maxKernels) { aborted = true; return 2; }

        KernelLeaf kl;
        memset(kl.pxpCount, 0, sizeof kl.pxpCount);
        memset(kl.finalPieceCnt, 0, sizeof kl.finalPieceCnt);
        memset(kl.needFwd, 0, sizeof kl.needFwd);
        kl.totalNeedFwd[0] = kl.totalNeedFwd[1] = 0;
        for (int pid = 0; pid < 16; pid++) {
            kl.goalPawnSq[pid] = -1;
            kl.isPromPawn[pid] = false;
            kl.promFile[pid] = -1;
            kl.promFixedType[pid] = PT_NONE;
            kl.promEventIdx[pid] = -1;
            kl.promPreBeforeIdx[pid] = -1;
            kl.isCapturedPawn[pid] = false;
            kl.capEventIdx[pid] = -1;
            kl.isOtherPromVictim[pid] = false;
        }

        // Separate non-PxP and PxP moves
        for (const auto& dm : forcedDeadMoves) kl.pxpCount[dm.color][dm.taken]++;
        for (const auto& m : path) {
            if (m.kind == PK_PCXPC) kl.pxpCount[m.color][m.taken]++;
            else kl.moves.push_back(m);
        }
        kl.nNonPxP = (int)kl.moves.size();
        for (const auto& dm : forcedDeadMoves) kl.moves.push_back(dm);
        for (const auto& m : path) if (m.kind == PK_PCXPC) kl.moves.push_back(m);

        for (int c = 0; c < 2; c++) {
            for (int t = 0; t < 6; t++) kl.finalPieceCnt[c][t] = pieceCnt[c][t];
            for (int t = 0; t < 5; t++) {
                kl.needFwd[c][t] = goalCnt[c][t] - pieceCnt[c][t];
                kl.totalNeedFwd[c] += kl.needFwd[c][t];
            }
        }

        // Replay non-PxP moves from initial columns to populate exact pawn IDs & snapshots
        std::array<ColState, 8> sim;
        for (int f = 0; f < 8; f++) {
            sim[f].ids[0] = (uint8_t)f;
            sim[f].ids[1] = (uint8_t)(8 + f);
            sim[f].n = 2;
        }
        kl.colsBefore.resize(kl.nNonPxP);
        kl.colsAfter.resize(kl.nNonPxP);
        kl.moverId.assign(kl.nNonPxP, 255);
        kl.victimId.assign(kl.nNonPxP, 255);
        kl.otherPromId.assign(kl.nNonPxP, 255);

        for (int i = 0; i < kl.nNonPxP; i++) {
            const PkMove& m = kl.moves[i];
            kl.colsBefore[i] = sim;
            if (m.otherPromFile >= 0) {
                ColState& oc = sim[m.otherPromFile];
                int oidx = m.otherPromIdx;
                uint8_t opid = oc.ids[oidx];
                kl.otherPromId[i] = opid;
                kl.isCapturedPawn[opid] = true;
                kl.isOtherPromVictim[opid] = true;
                kl.capEventIdx[opid] = i;
                oc.removeAt(oidx);
            }
            if (m.fromFile >= 0) {
                ColState& fc = sim[m.fromFile];
                // Adjust index if otherPromFile == fromFile and removed below fromIdx
                int adjFrom = m.fromIdx;
                if (m.otherPromFile == m.fromFile && m.otherPromIdx < m.fromIdx) adjFrom--;
                // If nPreProms > 0, keep pawns at tip of fc (they may still be captured later!)
                // and record earliest capture-prom step they must precede if they survive!
                if (m.nPreProms > 0) {
                    if (m.color == WHITE) {
                        for (int k = adjFrom + 1; k < fc.n; k++) {
                            uint8_t ppid = fc.ids[k];
                            if (kl.promPreBeforeIdx[ppid] < 0) kl.promPreBeforeIdx[ppid] = i;
                        }
                    } else {
                        for (int k = 0; k < adjFrom; k++) {
                            uint8_t ppid = fc.ids[k];
                            if (kl.promPreBeforeIdx[ppid] < 0) kl.promPreBeforeIdx[ppid] = i;
                        }
                    }
                }
                uint8_t mpid = fc.ids[adjFrom];
                kl.moverId[i] = mpid;
                kl.pawnEvents[mpid].push_back(i);
                fc.removeAt(adjFrom);

                if (m.kind == PK_PXPC_PROM || m.kind == PK_PXPROMP_PROM) {
                    kl.isPromPawn[mpid] = true;
                    kl.promFile[mpid] = m.toFile;
                    kl.promFixedType[mpid] = m.prom;
                    kl.promEventIdx[mpid] = i;
                } else if (m.kind == PK_PXP) {
                    ColState& tc = sim[m.toFile];
                    uint8_t vpid = tc.ids[m.toIdx];
                    kl.victimId[i] = vpid;
                    kl.isCapturedPawn[vpid] = true;
                    kl.capEventIdx[vpid] = i;
                    tc.ids[m.toIdx] = mpid;
                } else {
                    ColState& tc = sim[m.toFile];
                    tc.insertAt(m.toIdx, mpid);
                }
            } else if (m.kind == PK_PCXP) {
                ColState& tc = sim[m.toFile];
                uint8_t vpid = tc.ids[m.toIdx];
                kl.victimId[i] = vpid;
                kl.isCapturedPawn[vpid] = true;
                kl.capEventIdx[vpid] = i;
                tc.removeAt(m.toIdx);
            }
            kl.colsAfter[i] = sim;
        }

        // Assign surviving goal pawns & leaf forward promotions from final sim columns!
        for (int f = 0; f < 8; f++) {
            int o = offs[f], gn = bi.gColLen[f];
            for (int k = 0; k < o; k++) {
                uint8_t pid = sim[f].ids[k];
                kl.isPromPawn[pid] = true;
                kl.promFile[pid] = f;
                kl.promEventIdx[pid] = -1;
            }
            for (int k = 0; k < gn; k++) {
                uint8_t pid = sim[f].ids[o + k];
                kl.goalPawnSq[pid] = mkSq(f, bi.gColY[f][k]);
            }
            for (int k = o + gn; k < sim[f].n; k++) {
                uint8_t pid = sim[f].ids[k];
                kl.isPromPawn[pid] = true;
                kl.promFile[pid] = f;
                kl.promEventIdx[pid] = -1;
            }
        }

        // Run Rank-CSP + Space-Time Routing!
        Obstruction ob = checkLeafWithRankSplit(p, bi, kl, cfg);
        if (!ob.refuted) {
            foundSurvivor = true;
            return 2;
        }

        reasonCounts[ob.reason]++;
        // Group certificate classes by (reason, witnessJson) for compact lossless summary!
        std::string ckey = ob.reason + "|" + ob.witnessJson;
        auto it = refutedClasses.find(ckey);
        if (it != refutedClasses.end()) {
            it->second.count++;
        } else if ((int)refutedClasses.size() < cfg.maxClassesInCert) {
            std::ostringstream ms;
            for (size_t i = 0; i < kl.moves.size(); i++) {
                if (i) ms << " ";
                ms << pkMoveStr(kl.moves[i]);
            }
            refutedClasses[ckey] = {ms.str(), ob.reason, ob.witnessJson, 1};
        }
        return 1;
    }

    // DFS returns: 0=NO_KERNEL, 1=ALL_REFUTED, 2=SURVIVOR_OR_ABORT
    int dfs() {
        nodes++;
        if (nodes > cfg.maxNodes) { aborted = true; return 2; }
        if (remainingMoves == 0) {
            return evaluateLeaf();
        }
        if (!goalPossible()) return 0;

        ExactStateKey hk = getStateKey();
        if (htNoKernel.count(hk)) return 0;

        bool anyValidKernel = false;

        // Precompute exact spare pawns per color (for exact child spare<0 pre-filtering) and incomplete-file flags (for O(1) move ordering)
        int spare[2];
        for (int c = 0; c < 2; c++) {
            spare[c] = pieceCnt[c][PT_P] - goalCnt[c][PT_P];
            for (int t = 0; t < 5; t++)
                if (pieceCnt[c][t] < goalCnt[c][t]) spare[c] -= (goalCnt[c][t] - pieceCnt[c][t]);
        }
        bool incFile[8];
        int nIncFiles = 0;
        for (int f = 0; f < 8; f++) {
            incFile[f] = (findCompleteOffset(f) < 0);
            if (incFile[f]) nIncFiles++;
        }

        // Generate all sound ProofKernel moves
        std::vector<PkMove> moves;
        moves.reserve(64);

        if (!onlyPxP) {
            // 1. Pawn takes pawn
            for (int f = 0; f < 8; f++) {
                const ColState& col = cols[f];
                for (int idx = 0; idx < col.n; idx++) {
                    if (!canMoveColIdx(f, idx)) continue;
                    int c = (col.ids[idx] >= 8) ? BLACK : WHITE;
                    int oc = 1 - c;
                    if (remainingCaps[oc] <= 0 || spare[oc] <= 0) continue;
                    for (int df = -1; df <= 1; df += 2) {
                        int nf = f + df;
                        if (nf < 0 || nf > 7) continue;
                        const ColState& ncol = cols[nf];
                        for (int tidx = 0; tidx < ncol.n; tidx++) {
                            if ((ncol.ids[tidx] >= 8 ? BLACK : WHITE) != oc) continue;
                            if (!canMoveColIdx(nf, tidx)) continue;
                            moves.push_back({PK_PXP, c, f, idx, nf, tidx, PT_P, PT_NONE, -1, -1, 0});
                        }
                    }
                }
            }

            // 2. Pawn takes non-pawn piece (normal & capture-promotion)
            for (int f = 0; f < 8; f++) {
                const ColState& col = cols[f];
                for (int idx = 0; idx < col.n; idx++) {
                    if (!canMoveColIdx(f, idx)) continue;
                    int c = (col.ids[idx] >= 8) ? BLACK : WHITE;
                    int oc = 1 - c;
                    if (remainingCaps[oc] <= 0) continue;
                    // Check if all pawns beyond idx on col[f] are same color & can fwd-promote
                    bool canReachProm = true;
                    int nPre = 0;
                    if (c == WHITE) {
                        nPre = col.n - 1 - idx;
                        if (nPre > 0) {
                            if (!canPromFwd[WHITE][f]) canReachProm = false;
                            for (int k = idx + 1; k < col.n && canReachProm; k++)
                                if (col.ids[k] >= 8) canReachProm = false;
                        }
                    } else {
                        nPre = idx;
                        if (nPre > 0) {
                            if (!canPromFwd[BLACK][f]) canReachProm = false;
                            for (int k = 0; k < idx && canReachProm; k++)
                                if (col.ids[k] < 8) canReachProm = false;
                        }
                    }
                    // Also cannot cap-prom from f if (f, preY) is blocked by enemy unmoved pawn!
                    if (bi.blocked[mkSq(f, c == WHITE ? 6 : 1)]) canReachProm = false;

                    for (int df = -1; df <= 1; df += 2) {
                        int nf = f + df;
                        if (nf < 0 || nf > 7) continue;
                        const ColState& ncol = cols[nf];
                        int promSq = mkSq(nf, c == WHITE ? 7 : 0);
                        bool promSqLight = isLightSq(promSq);
                        for (int t = 0; t < 5; t++) {
                            if (pieceCnt[oc][t] <= (t == PT_R ? bi.minRooks[oc] : 0)) continue;
                            if (pieceCnt[oc][t] <= goalCnt[oc][t] && spare[oc] <= 0) continue;
                            if (ncol.n < 16) {
                                for (int ins = 0; ins <= ncol.n; ins++) {
                                    if (!canInsertColIdx(nf, ins)) continue;
                                    moves.push_back({PK_PXPC, c, f, idx, nf, ins, t, PT_NONE, -1, -1, 0});
                                }
                            }
                            if (canReachProm && canPromCap[c][nf]) {
                                // Victim bishop must match promSq color!
                                if ((t == PT_LB && !promSqLight) || (t == PT_DB && promSqLight)) continue;
                                for (int pr = 0; pr < 5; pr++) {
                                    if ((pr == PT_LB && !promSqLight) || (pr == PT_DB && promSqLight)) continue;
                                    if (pieceCnt[c][pr] >= goalCnt[c][pr] && spare[c] <= 0) continue;
                                    moves.push_back({PK_PXPC_PROM, c, f, idx, nf, -1, t, pr, -1, -1, nPre});
                                }
                            }
                        }
                    }
                }
            }

            // 3. Pawn takes forward-promoted pawn (NO C12 tie bug; pop ANY movable oc pawn in the extreme oc run of pf!)
            for (int f = 0; f < 8; f++) {
                const ColState& col = cols[f];
                for (int idx = 0; idx < col.n; idx++) {
                    if (!canMoveColIdx(f, idx)) continue;
                    int c = (col.ids[idx] >= 8) ? BLACK : WHITE;
                    int oc = 1 - c;
                    if (remainingCaps[oc] <= 0 || spare[oc] <= 0) continue;

                    for (int pf = 0; pf < 8; pf++) {
                        if (!canPromFwd[oc][pf]) continue;
                        const ColState& pcol = cols[pf];
                        if (pcol.n == 0) continue;
                        int oStart = (oc == WHITE) ? (pcol.n - 1) : 0;
                        int oStep  = (oc == WHITE) ? -1 : 1;
                        for (int oidx = oStart; oidx >= 0 && oidx < pcol.n; oidx += oStep) {
                            if ((pcol.ids[oidx] >= 8 ? BLACK : WHITE) != oc) break;
                            if (!canMoveColIdx(pf, oidx)) continue;

                            // Effective index on f after removing oidx from pf
                            int effIdx = idx - ((pf == f && oidx < idx) ? 1 : 0);
                            int effN = col.n - ((pf == f) ? 1 : 0);
                            bool canReachProm = !bi.blocked[mkSq(f, c == WHITE ? 6 : 1)];
                            int nPre = 0;
                            if (canReachProm) {
                                if (c == WHITE) {
                                    nPre = effN - 1 - effIdx;
                                    if (nPre > 0) {
                                        if (!canPromFwd[WHITE][f]) canReachProm = false;
                                        for (int k = idx + 1; k < col.n && canReachProm; k++) {
                                            if (pf == f && k == oidx) continue;
                                            if (col.ids[k] >= 8) canReachProm = false;
                                        }
                                    }
                                } else {
                                    nPre = effIdx;
                                    if (nPre > 0) {
                                        if (!canPromFwd[BLACK][f]) canReachProm = false;
                                        for (int k = 0; k < idx && canReachProm; k++) {
                                            if (pf == f && k == oidx) continue;
                                            if (col.ids[k] < 8) canReachProm = false;
                                        }
                                    }
                                }
                            }

                            for (int df = -1; df <= 1; df += 2) {
                                int nf = f + df;
                                if (nf < 0 || nf > 7) continue;
                                const ColState& ncol = cols[nf];
                                int effNN = ncol.n - ((pf == nf) ? 1 : 0);
                                if (effNN < 16) {
                                    for (int ins = 0; ins <= effNN; ins++) {
                                        if (ins == 0 && bi.unmovedPawn[WHITE][nf]) continue;
                                        if (ins == effNN && bi.unmovedPawn[BLACK][nf]) continue;
                                        moves.push_back({PK_PXPROMP, c, f, idx, nf, ins, PT_P, PT_NONE, pf, oidx, 0});
                                    }
                                }
                                int promSq = mkSq(nf, c == WHITE ? 7 : 0);
                                bool promSqLight = isLightSq(promSq);
                                if (canReachProm && canPromCap[c][nf]) {
                                    for (int pr = 0; pr < 5; pr++) {
                                        if ((pr == PT_LB && !promSqLight) || (pr == PT_DB && promSqLight)) continue;
                                        if (pieceCnt[c][pr] >= goalCnt[c][pr] && spare[c] <= 0) continue;
                                        moves.push_back({PK_PXPROMP_PROM, c, f, idx, nf, -1, PT_P, pr, pf, oidx, nPre});
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // 4. Piece takes pawn (also soundly covers fwdProm + piece takes promPawn!)
            for (int f = 0; f < 8; f++) {
                const ColState& col = cols[f];
                for (int idx = 0; idx < col.n; idx++) {
                    if (!canMoveColIdx(f, idx)) continue;
                    int oc = (col.ids[idx] >= 8) ? BLACK : WHITE;
                    int c = 1 - oc;
                    if (remainingCaps[oc] <= 0 || spare[oc] <= 0) continue;
                    moves.push_back({PK_PCXP, c, -1, -1, f, idx, PT_P, PT_NONE, -1, -1, 0});
                }
            }
        }

        // 5. Piece takes piece (canonical non-decreasing order by (color*5 + taken); only if all files complete!)
        if (nIncFiles == 0) {
            for (int c = 0; c < 2; c++) {
                int oc = 1 - c;
                if (remainingCaps[oc] <= 0) continue;
                for (int t = 0; t < 5; t++) {
                    int key = c * 5 + t;
                    if (onlyPxP && key < lastPxPKey) continue;
                    if (pieceCnt[oc][t] <= (t == PT_R ? bi.minRooks[oc] : 0)) continue;
                    if (pieceCnt[oc][t] <= goalCnt[oc][t] && spare[oc] <= 0) continue;
                    moves.push_back({PK_PCXPC, c, -1, -1, -1, -1, t, PT_NONE, -1, -1, 0});
                }
            }
        }

        // O(1) move ordering: prioritize moves fixing 2 incomplete files first so legal positions exit immediately!
        if (remainingMoves >= 2 && moves.size() > 1) {
            auto scoreMove = [&](const PkMove& m) -> int {
                int s = 0;
                if (m.fromFile >= 0 && incFile[m.fromFile]) s -= 20;
                if (m.toFile >= 0 && incFile[m.toFile]) s -= 20;
                static const int kBias[7] = {-6, -4, -1, 4, 6, -2, 10};
                s += kBias[m.kind];
                return s;
            };
            std::stable_sort(moves.begin(), moves.end(), [&](const PkMove& a, const PkMove& b) {
                return scoreMove(a) < scoreMove(b);
            });
        }

        for (const PkMove& m : moves) {
            // Save undo state (fast fixed-size stack copy)
            ColState savedCols[3];
            int savedF[3], nSaved = 0;
            auto saveCol = [&](int f) {
                for (int k = 0; k < nSaved; k++) if (savedF[k] == f) return;
                savedF[nSaved] = f; savedCols[nSaved] = cols[f]; nSaved++;
            };
            int savedCnt[2][6]; memcpy(savedCnt, pieceCnt, sizeof savedCnt);
            bool savedOnly = onlyPxP;
            int savedLastPxP = lastPxPKey;

            // Apply move m
            int oc = 1 - m.color;
            if (m.otherPromFile >= 0) {
                saveCol(m.otherPromFile);
                cols[m.otherPromFile].removeAt(m.otherPromIdx);
                pieceCnt[oc][PT_P]--;
            } else {
                pieceCnt[oc][m.taken]--;
            }
            remainingMoves--;
            remainingCaps[oc]--;

            if (m.fromFile >= 0) {
                saveCol(m.fromFile);
                int adjFrom = m.fromIdx;
                if (m.otherPromFile == m.fromFile && m.otherPromIdx < m.fromIdx) adjFrom--;
                // Keep nPreProms pawns at tip of cols[m.fromFile] so they can still be captured later!
                uint8_t mpid = cols[m.fromFile].ids[adjFrom];
                cols[m.fromFile].removeAt(adjFrom);
                if (m.prom != PT_NONE) {
                    pieceCnt[m.color][m.prom]++;
                    pieceCnt[m.color][PT_P]--;
                } else {
                    saveCol(m.toFile);
                    if (m.kind == PK_PXP) cols[m.toFile].ids[m.toIdx] = mpid;
                    else cols[m.toFile].insertAt(m.toIdx, mpid);
                }
            } else if (m.kind == PK_PCXP) {
                saveCol(m.toFile);
                cols[m.toFile].removeAt(m.toIdx);
            } else if (m.kind == PK_PCXPC) {
                onlyPxP = true;
                lastPxPKey = m.color * 5 + m.taken;
            }
            path.push_back(m);

            int r = dfs();

            // Undo
            path.pop_back();
            for (int k = 0; k < nSaved; k++) cols[savedF[k]] = savedCols[k];
            memcpy(pieceCnt, savedCnt, sizeof pieceCnt);
            onlyPxP = savedOnly;
            lastPxPKey = savedLastPxP;
            remainingMoves++;
            remainingCaps[oc]++;

            if (r == 2) return 2; // survivor or abort!
            if (r == 1) anyValidKernel = true;
        }

        if (!anyValidKernel) {
            if (htNoKernel.size() < 2000000ULL) htNoKernel.insert(hk);
            return 0;
        }
        return 1;
    }
};

static bool checkLayer2(const Pos& p, const BoardInfo& bi, const Config& cfg, CertResult& out) {
    PKSearchState st(p, bi, cfg);
    int r = st.dfs();
    if (st.aborted || st.foundSurvivor || r == 2) {
        out.illegal = false;
        out.reason = st.aborted ? "UNKNOWN_BUDGET_EXCEEDED" : "UNKNOWN_SURVIVING_WITNESS";
        out.certJson = "null";
        return false;
    }

    out.illegal = true;
    if (st.totalKernels == 0) {
        out.reason = "PROOF_KERNEL_EMPTY";
    } else if (st.reasonCounts.size() == 1) {
        out.reason = st.reasonCounts.begin()->first;
    } else {
        out.reason = "KERNEL_EXHAUSTION";
    }

    std::ostringstream ss;
    ss << "{\"type\":\"KERNEL_EXHAUSTION\",\"blocked_squares\":[";
    bool first = true;
    for (int sq = 0; sq < 64; sq++) if (bi.blocked[sq]) {
        if (!first) ss << ",";
        first = false;
        ss << "\"" << sqName(sq) << "\"";
    }
    ss << "],\"material\":{\"w_tot\":" << bi.tot[WHITE] << ",\"b_tot\":" << bi.tot[BLACK]
       << ",\"w_caps\":" << bi.miss[BLACK] << ",\"b_caps\":" << bi.miss[WHITE]
       << ",\"w_dead_trapped_bishops\":" << bi.deadTrapCnt[WHITE]
       << ",\"b_dead_trapped_bishops\":" << bi.deadTrapCnt[BLACK]
       << ",\"w_min_prom\":" << bi.minPromTot[WHITE] << ",\"b_min_prom\":" << bi.minPromTot[BLACK]
       << "},\"stats\":{\"pk_nodes\":" << st.nodes << ",\"total_kernels\":" << st.totalKernels
       << ",\"unique_classes\":" << st.refutedClasses.size() << ",\"aborted\":false},\"obstruction_breakdown\":{";
    bool fb = true;
    for (const auto& kv : st.reasonCounts) {
        if (!fb) ss << ",";
        fb = false;
        ss << "\"" << jsonEscape(kv.first) << "\":" << kv.second;
    }
    ss << "},\"refuted_classes\":[";
    bool fc = true;
    for (const auto& kv : st.refutedClasses) {
        if (!fc) ss << ",";
        fc = false;
        const auto& cr = kv.second;
        ss << "{\"count\":" << cr.count << ",\"sample_kernel\":\"" << jsonEscape(cr.sampleMoves)
           << "\",\"reason\":\"" << jsonEscape(cr.reason) << "\",\"obstruction\":" << cr.witnessJson << "}";
    }
    ss << "]}";
    out.certJson = ss.str();
    return true;
}

// ============================================================================
// Layer 3: C9-Safe 1-Ply Retrograde Branching (handles O17 & forced last moves)
// ============================================================================
struct RetroPred {
    Pos pred;
    std::string moveUci;
    std::string captured;
    bool epKnown;
};

static bool hasAnySimpleLastMove(const Pos& pos, bool epUnknown) {
    if (isStartPos(pos)) return true;
    const char* d = pos.d;
    bool wtm = pos.wtm, lastW = !wtm;
    int stmKing = findSq(d, wtm ? 'K' : 'k');
    if (stmKing < 0) return false;
    int stmTot = 0, stmP = 0, lastP = 0;
    for (int sq = 0; sq < 64; sq++) {
        char c = d[sq]; if (c == EMPTY) continue;
        if (wtm ? isW(c) : isB(c)) { stmTot++; if (c == 'P' || c == 'p') stmP++; }
        else { if (c == 'P' || c == 'p') lastP++; }
    }
    bool canUncap = stmTot < 16, canUncapP = canUncap && stmP < 8, canUnprom = lastP < 8;
    bool locked[64] = {false};
    if (pos.castle & 8) locked[mkSq(4,0)] = locked[mkSq(7,0)] = true;
    if (pos.castle & 4) locked[mkSq(4,0)] = locked[mkSq(0,0)] = true;
    if (pos.castle & 2) locked[mkSq(4,7)] = locked[mkSq(7,7)] = true;
    if (pos.castle & 1) locked[mkSq(4,7)] = locked[mkSq(0,7)] = true;
    bool lastKingLocked = lastW ? ((pos.castle & 12) != 0) : ((pos.castle & 3) != 0);
    auto validPred = [&](const char* pr) { return !isSquareAttacked(pr, stmKing, lastW); };

    if (!epUnknown && pos.ep >= 0) {
        int ep = pos.ep;
        int toSq = lastW ? ep + 8 : ep - 8;
        int fromSq = lastW ? ep - 8 : ep + 8;
        char mv = lastW ? 'P' : 'p';
        if (d[toSq] != mv || d[ep] != EMPTY || d[fromSq] != EMPTY) return false;
        char pr[64]; memcpy(pr, d, 64); pr[toSq] = EMPTY; pr[fromSq] = mv;
        return validPred(pr);
    }

    char dummy = wtm ? 'N' : 'n';
    auto tryUnmove = [&](int fromSq, int toSq, char pc) {
        if (locked[fromSq]) return false;
        char pr[64]; memcpy(pr, d, 64); pr[toSq] = EMPTY; pr[fromSq] = pc;
        if (validPred(pr)) return true;
        if (canUncap) { pr[toSq] = dummy; if (validPred(pr)) return true; }
        return false;
    };

    int promY = lastW ? 7 : 0, preY = lastW ? 6 : 1, back = lastW ? -1 : 1;
    char myP = lastW ? 'P' : 'p';
    for (int toSq = 0; toSq < 64; toSq++) {
        char ch = d[toSq]; if (ch == EMPTY) continue;
        if (lastW ? !isW(ch) : !isB(ch)) continue;
        if (locked[toSq]) continue;
        int tx = sqX(toSq), ty = sqY(toSq);
        char type = (char)(ch | 0x20);
        if (canUnprom && ty == promY && (type == 'q' || type == 'r' || type == 'b' || type == 'n')) {
            int qFrom = mkSq(tx, preY);
            if (d[qFrom] == EMPTY && !locked[qFrom]) {
                char pr[64]; memcpy(pr, d, 64); pr[toSq] = EMPTY; pr[qFrom] = myP;
                if (validPred(pr)) return true;
            }
            if (canUncap) for (int df = -1; df <= 1; df += 2) {
                int fx = tx + df; if (fx < 0 || fx > 7) continue;
                int cFrom = mkSq(fx, preY);
                if (d[cFrom] == EMPTY && !locked[cFrom]) {
                    char pr[64]; memcpy(pr, d, 64); pr[toSq] = dummy; pr[cFrom] = myP;
                    if (validPred(pr)) return true;
                }
            }
        }
        if (type == 'p') {
            int fy1 = ty + back;
            if (fy1 >= 1 && fy1 <= 6) {
                int f1 = mkSq(tx, fy1);
                if (d[f1] == EMPTY && !locked[f1]) {
                    char pr[64]; memcpy(pr, d, 64); pr[toSq] = EMPTY; pr[f1] = myP;
                    if (validPred(pr)) return true;
                }
            }
            int dblToY = lastW ? 3 : 4;
            if (ty == dblToY) {
                int mid = mkSq(tx, ty + back), orig = mkSq(tx, ty + 2 * back);
                if (d[mid] == EMPTY && d[orig] == EMPTY && !locked[orig]) {
                    char pr[64]; memcpy(pr, d, 64); pr[toSq] = EMPTY; pr[orig] = myP;
                    if (validPred(pr)) return true;
                }
            }
            if (canUncap && fy1 >= 1 && fy1 <= 6) for (int df = -1; df <= 1; df += 2) {
                int fx = tx + df; if (fx < 0 || fx > 7) continue;
                int fC = mkSq(fx, fy1);
                if (d[fC] == EMPTY && !locked[fC]) {
                    char pr[64]; memcpy(pr, d, 64); pr[toSq] = dummy; pr[fC] = myP;
                    if (validPred(pr)) return true;
                    int epY = lastW ? 5 : 2;
                    if (canUncapP && ty == epY) {
                        int capPSq = mkSq(tx, ty + back), capOSq = mkSq(tx, ty - back);
                        if (d[capPSq] == EMPTY && d[capOSq] == EMPTY) {
                            char pe[64]; memcpy(pe, d, 64); pe[toSq] = EMPTY; pe[fC] = myP; pe[capPSq] = wtm ? 'P' : 'p';
                            if (validPred(pe)) return true;
                        }
                    }
                }
            }
        } else if (type == 'n') {
            for (auto& v : DN) {
                int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
                int fr = mkSq(fx, fy); if (d[fr] == EMPTY && tryUnmove(fr, toSq, ch)) return true;
            }
        } else if (type == 'k') {
            if (lastKingLocked) continue;
            for (auto& v : DKQ) {
                int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
                int fr = mkSq(fx, fy); if (d[fr] == EMPTY && tryUnmove(fr, toSq, ch)) return true;
            }
            int hy = lastW ? 0 : 7; char myR = lastW ? 'R' : 'r';
            if (ty == hy && tx == 6 && d[mkSq(5,hy)] == myR && d[mkSq(4,hy)] == EMPTY && d[mkSq(7,hy)] == EMPTY) {
                char pr[64]; memcpy(pr, d, 64);
                pr[mkSq(6,hy)] = EMPTY; pr[mkSq(5,hy)] = EMPTY; pr[mkSq(4,hy)] = ch; pr[mkSq(7,hy)] = myR;
                if (validPred(pr) && !isSquareAttacked(pr, mkSq(4,hy), wtm) &&
                    !isSquareAttacked(pr, mkSq(5,hy), wtm) && !isSquareAttacked(pr, mkSq(6,hy), wtm)) return true;
            }
            if (ty == hy && tx == 2 && d[mkSq(3,hy)] == myR && d[mkSq(4,hy)] == EMPTY &&
                d[mkSq(0,hy)] == EMPTY && d[mkSq(1,hy)] == EMPTY) {
                char pr[64]; memcpy(pr, d, 64);
                pr[mkSq(2,hy)] = EMPTY; pr[mkSq(3,hy)] = EMPTY; pr[mkSq(4,hy)] = ch; pr[mkSq(0,hy)] = myR;
                if (validPred(pr) && !isSquareAttacked(pr, mkSq(4,hy), wtm) &&
                    !isSquareAttacked(pr, mkSq(3,hy), wtm) && !isSquareAttacked(pr, mkSq(2,hy), wtm)) return true;
            }
        } else {
            int dirs[8][2], nd = 0;
            if (type == 'b' || type == 'q') for (auto& v : DBQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            if (type == 'r' || type == 'q') for (auto& v : DRQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            for (int k = 0; k < nd; k++) for (int i = 1;; i++) {
                int fx = tx + i * dirs[k][0], fy = ty + i * dirs[k][1]; if (!onB(fx, fy)) break;
                int fr = mkSq(fx, fy); if (d[fr] != EMPTY) break;
                if (tryUnmove(fr, toSq, ch)) return true;
            }
        }
    }
    return false;
}

static bool genRetroPredecessors(const Pos& pos, int maxKeep, std::vector<RetroPred>& preds, bool& hitStartPos) {
    preds.clear();
    hitStartPos = false;
    if (isStartPos(pos)) { hitStartPos = true; return false; }

    const char* d = pos.d;
    bool wtm = pos.wtm, lastW = !wtm;
    int stmTot = 0, stmP = 0, lastP = 0;
    for (int sq = 0; sq < 64; sq++) {
        char c = d[sq]; if (c == EMPTY) continue;
        if (wtm ? isW(c) : isB(c)) { stmTot++; if (c == 'P' || c == 'p') stmP++; }
        else { if (c == 'P' || c == 'p') lastP++; }
    }
    bool canUncap = stmTot < 16, canUncapP = canUncap && stmP < 8, canUnprom = lastP < 8;
    bool locked[64] = {false};
    if (pos.castle & 8) locked[mkSq(4,0)] = locked[mkSq(7,0)] = true;
    if (pos.castle & 4) locked[mkSq(4,0)] = locked[mkSq(0,0)] = true;
    if (pos.castle & 2) locked[mkSq(4,7)] = locked[mkSq(7,7)] = true;
    if (pos.castle & 1) locked[mkSq(4,7)] = locked[mkSq(0,7)] = true;
    bool lastKingLocked = lastW ? ((pos.castle & 12) != 0) : ((pos.castle & 3) != 0);

    auto pushPred = [&](const Pos& pred, const std::string& uci, const std::string& cap, bool epKnown) -> bool {
        if (isStartPos(pred)) { hitStartPos = true; return false; }
        BoardInfo pbi;
        computeBoardInfo(pred, pbi);
        CertResult dummy;
        if (checkLayer0(pred, pbi, dummy)) return true; // statically D1/N1/N2 illegal -> soundly pruned!
        if (!hasAnySimpleLastMove(pred, !epKnown)) return true; // 2-ply C9-safe check -> soundly pruned!
        preds.push_back({pred, uci, cap, epKnown});
        return (int)preds.size() <= maxKeep;
    };

    if (pos.ep >= 0) {
        int ep = pos.ep;
        int toSq = lastW ? ep + 8 : ep - 8;
        int fromSq = lastW ? ep - 8 : ep + 8;
        char mv = lastW ? 'P' : 'p';
        if (d[toSq] == mv && d[ep] == EMPTY && d[fromSq] == EMPTY && !locked[fromSq] && !locked[toSq]) {
            Pos pred = pos; pred.wtm = !wtm; pred.ep = -1;
            pred.d[toSq] = EMPTY; pred.d[fromSq] = mv;
            if (!pushPred(pred, sqName(fromSq) + sqName(toSq), "", false)) return false;
        }
        return true;
    }

    const char stmCapChars[5] = { wtm ? 'Q' : 'q', wtm ? 'R' : 'r', wtm ? 'B' : 'b', wtm ? 'N' : 'n', wtm ? 'P' : 'p' };
    auto tryAllUnmove = [&](int fromSq, int toSq, char pc) -> bool {
        if (locked[fromSq]) return true;
        Pos pred = pos; pred.wtm = !wtm; pred.ep = -1;
        pred.d[toSq] = EMPTY; pred.d[fromSq] = pc;
        if (!pushPred(pred, sqName(fromSq) + sqName(toSq), "", false)) return false;
        if (canUncap) {
            int ty = sqY(toSq);
            int nT = (ty >= 1 && ty <= 6 && canUncapP) ? 5 : 4;
            for (int ti = 0; ti < nT; ti++) {
                pred.d[toSq] = stmCapChars[ti];
                if (!pushPred(pred, sqName(fromSq) + sqName(toSq), std::string(1, stmCapChars[ti]), false)) return false;
            }
        }
        return true;
    };

    int promY = lastW ? 7 : 0, preY = lastW ? 6 : 1, back = lastW ? -1 : 1;
    char myP = lastW ? 'P' : 'p';

    for (int toSq = 0; toSq < 64; toSq++) {
        char ch = d[toSq]; if (ch == EMPTY) continue;
        if (lastW ? !isW(ch) : !isB(ch)) continue;
        if (locked[toSq]) continue;
        int tx = sqX(toSq), ty = sqY(toSq);
        char type = (char)(ch | 0x20);

        if (canUnprom && ty == promY && (type == 'q' || type == 'r' || type == 'b' || type == 'n')) {
            int qFrom = mkSq(tx, preY);
            if (d[qFrom] == EMPTY && !locked[qFrom]) {
                Pos pred = pos; pred.wtm = !wtm; pred.ep = -1; pred.d[toSq] = EMPTY; pred.d[qFrom] = myP;
                if (!pushPred(pred, sqName(qFrom) + sqName(toSq) + std::string(1, type), "", false)) return false;
            }
            if (canUncap) for (int df = -1; df <= 1; df += 2) {
                int fx = tx + df; if (fx < 0 || fx > 7) continue;
                int cFrom = mkSq(fx, preY);
                if (d[cFrom] == EMPTY && !locked[cFrom]) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = -1; pred.d[cFrom] = myP;
                    for (int ti = 0; ti < 4; ti++) {
                        pred.d[toSq] = stmCapChars[ti];
                        if (!pushPred(pred, sqName(cFrom) + sqName(toSq) + std::string(1, type),
                                      std::string(1, stmCapChars[ti]), false)) return false;
                    }
                }
            }
        }

        if (type == 'p') {
            int fy1 = ty + back;
            if (fy1 >= 1 && fy1 <= 6) {
                int f1 = mkSq(tx, fy1);
                if (d[f1] == EMPTY && !locked[f1]) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = -1; pred.d[toSq] = EMPTY; pred.d[f1] = myP;
                    if (!pushPred(pred, sqName(f1) + sqName(toSq), "", false)) return false;
                }
            }
            int dblToY = lastW ? 3 : 4;
            if (ty == dblToY) {
                int mid = mkSq(tx, ty + back), orig = mkSq(tx, ty + 2 * back);
                if (d[mid] == EMPTY && d[orig] == EMPTY && !locked[orig] && !hasStrictlyLegalEP_sq(d, wtm, mid)) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = -1; pred.d[toSq] = EMPTY; pred.d[orig] = myP;
                    if (!pushPred(pred, sqName(orig) + sqName(toSq), "", false)) return false;
                }
            }
            if (canUncap && fy1 >= 1 && fy1 <= 6) for (int df = -1; df <= 1; df += 2) {
                int fx = tx + df; if (fx < 0 || fx > 7) continue;
                int fC = mkSq(fx, fy1);
                if (d[fC] == EMPTY && !locked[fC]) {
                    Pos pred = pos; pred.wtm = !wtm; pred.ep = -1; pred.d[fC] = myP;
                    int nT = canUncapP ? 5 : 4;
                    for (int ti = 0; ti < nT; ti++) {
                        pred.d[toSq] = stmCapChars[ti];
                        if (!pushPred(pred, sqName(fC) + sqName(toSq), std::string(1, stmCapChars[ti]), false)) return false;
                    }
                    int epY = lastW ? 5 : 2;
                    if (canUncapP && ty == epY) {
                        int capPSq = mkSq(tx, ty + back), capOSq = mkSq(tx, ty - back);
                        if (d[capPSq] == EMPTY && d[capOSq] == EMPTY) {
                            Pos pe = pos; pe.wtm = !wtm; pe.ep = toSq;
                            pe.d[toSq] = EMPTY; pe.d[fC] = myP; pe.d[capPSq] = wtm ? 'P' : 'p';
                            if (!pushPred(pe, sqName(fC) + sqName(toSq) + "_ep", std::string(1, wtm ? 'P' : 'p'), true)) return false;
                        }
                    }
                }
            }
        } else if (type == 'n') {
            for (auto& v : DN) {
                int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
                int fr = mkSq(fx, fy);
                if (d[fr] == EMPTY && !tryAllUnmove(fr, toSq, ch)) return false;
            }
        } else if (type == 'k') {
            if (lastKingLocked) continue;
            for (auto& v : DKQ) {
                int fx = tx + v[0], fy = ty + v[1]; if (!onB(fx, fy)) continue;
                int fr = mkSq(fx, fy);
                if (d[fr] == EMPTY && !tryAllUnmove(fr, toSq, ch)) return false;
            }
            int hy = lastW ? 0 : 7; char myR = lastW ? 'R' : 'r';
            if (ty == hy && tx == 6 && d[mkSq(5,hy)] == myR && d[mkSq(4,hy)] == EMPTY && d[mkSq(7,hy)] == EMPTY) {
                Pos pred = pos; pred.wtm = !wtm; pred.ep = -1;
                pred.d[mkSq(6,hy)] = EMPTY; pred.d[mkSq(5,hy)] = EMPTY;
                pred.d[mkSq(4,hy)] = ch; pred.d[mkSq(7,hy)] = myR;
                if (!isSquareAttacked(pred.d, mkSq(4,hy), wtm) &&
                    !isSquareAttacked(pred.d, mkSq(5,hy), wtm) &&
                    !isSquareAttacked(pred.d, mkSq(6,hy), wtm)) {
                    if (!pushPred(pred, sqName(mkSq(4,hy)) + sqName(mkSq(6,hy)), "", false)) return false;
                }
            }
            if (ty == hy && tx == 2 && d[mkSq(3,hy)] == myR && d[mkSq(4,hy)] == EMPTY &&
                d[mkSq(0,hy)] == EMPTY && d[mkSq(1,hy)] == EMPTY) {
                Pos pred = pos; pred.wtm = !wtm; pred.ep = -1;
                pred.d[mkSq(2,hy)] = EMPTY; pred.d[mkSq(3,hy)] = EMPTY;
                pred.d[mkSq(4,hy)] = ch; pred.d[mkSq(0,hy)] = myR;
                if (!isSquareAttacked(pred.d, mkSq(4,hy), wtm) &&
                    !isSquareAttacked(pred.d, mkSq(3,hy), wtm) &&
                    !isSquareAttacked(pred.d, mkSq(2,hy), wtm)) {
                    if (!pushPred(pred, sqName(mkSq(4,hy)) + sqName(mkSq(2,hy)), "", false)) return false;
                }
            }
        } else {
            int dirs[8][2], nd = 0;
            if (type == 'b' || type == 'q') for (auto& v : DBQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            if (type == 'r' || type == 'q') for (auto& v : DRQ) { dirs[nd][0] = v[0]; dirs[nd][1] = v[1]; nd++; }
            for (int k = 0; k < nd; k++) for (int i = 1;; i++) {
                int fx = tx + i * dirs[k][0], fy = ty + i * dirs[k][1]; if (!onB(fx, fy)) break;
                int fr = mkSq(fx, fy); if (d[fr] != EMPTY) break;
                if (!tryAllUnmove(fr, toSq, ch)) return false;
            }
        }
    }
    return true;
}

// ============================================================================
// Top-Level Certify Function (Layers 0 -> 1 -> 2 -> 3)
// ============================================================================
static CertResult certifyDirect(const Pos& p, const Config& cfg) {
    CertResult out;
    if (isStartPos(p)) {
        out.illegal = false;
        out.reason = "UNKNOWN_START_POS";
        out.certJson = "null";
        return out;
    }
    BoardInfo bi;
    computeBoardInfo(p, bi);
    if (checkLayer0(p, bi, out)) return out;
    if (checkLayer1(p, bi, out)) return out;
    if (checkLayer2(p, bi, cfg, out)) return out;
    return out;
}

static CertResult certifyPosition(const Pos& p, const Config& cfg) {
    CertResult res = certifyDirect(p, cfg);
    if (res.illegal) return res;
    if (cfg.maxRetroBranch <= 0 || isStartPos(p)) return res;

    // Layer 3: C9-safe 1-ply retrograde branching if predecessor count <= maxRetroBranch
    std::vector<RetroPred> preds;
    bool hitStart = false;
    bool complete = genRetroPredecessors(p, cfg.maxRetroBranch, preds, hitStart);
    if (!complete || hitStart) return res;

    if (preds.empty()) {
        CertResult out;
        out.illegal = true;
        out.reason = "RETRO_1PLY";
        out.certJson = "{\"type\":\"RETRO_1PLY\",\"predecessor_count\":0,\"children\":[]}";
        return out;
    }

    std::vector<std::pair<RetroPred, CertResult>> solved;
    for (const auto& rp : preds) {
        CertResult cr = certifyDirect(rp.pred, cfg);
        if (!cr.illegal) return res; // At least one predecessor not refuted -> UNKNOWN
        solved.push_back({rp, cr});
    }

    CertResult out;
    out.illegal = true;
    out.reason = "RETRO_1PLY";
    std::ostringstream ss;
    ss << "{\"type\":\"RETRO_1PLY\",\"predecessor_count\":" << solved.size() << ",\"children\":[";
    for (size_t i = 0; i < solved.size(); i++) {
        if (i) ss << ",";
        const auto& rp = solved[i].first;
        const auto& cr = solved[i].second;
        ss << "{\"move_uci\":\"" << jsonEscape(rp.moveUci)
           << "\",\"captured\":" << (rp.captured.empty() ? "null" : ("\"" + jsonEscape(rp.captured) + "\""))
           << ",\"pred_fen4\":\"" << jsonEscape(toFEN4(rp.pred))
           << "\",\"verdict\":\"ILLEGAL\",\"reason\":\"" << jsonEscape(cr.reason)
           << "\",\"certificate\":" << cr.certJson << "}";
    }
    ss << "]}";
    out.certJson = ss.str();
    return out;
}

// ============================================================================
// Main CLI (reads FENs from file or stdin, emits JSON lines or sweep summary)
// ============================================================================
static double nowSec() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

int main(int argc, char** argv) {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
    Config cfg;
    std::string inputPath;
    std::string outPath;
    bool sweepMode = false; // in sweep mode, only prints summary + any ILLEGAL FENs (fast for 112k legals)
    int limitN = -1;

    for (int i = 1; i < argc; i++) {
        std::string a = argv[i];
        if (a == "--input" && i + 1 < argc) inputPath = argv[++i];
        else if (a == "--out" && i + 1 < argc) outPath = argv[++i];
        else if (a == "--max-nodes" && i + 1 < argc) cfg.maxNodes = std::stoull(argv[++i]);
        else if (a == "--max-kernels" && i + 1 < argc) cfg.maxKernels = std::stoull(argv[++i]);
        else if (a == "--max-retro" && i + 1 < argc) cfg.maxRetroBranch = std::stoi(argv[++i]);
        else if (a == "--max-rank-branches" && i + 1 < argc) cfg.maxRankBranches = std::stoi(argv[++i]);
        else if (a == "--sweep-legal") sweepMode = true;
        else if (a == "--limit" && i + 1 < argc) limitN = std::stoi(argv[++i]);
    }

    std::istream* in = &std::cin;
    std::ifstream fin;
    if (!inputPath.empty() && inputPath != "-") {
        fin.open(inputPath);
        if (!fin) { std::cerr << "ERROR: cannot open input " << inputPath << "\n"; return 1; }
        in = &fin;
    }

    std::ostream* out = &std::cout;
    std::ofstream fout;
    if (!outPath.empty() && outPath != "-") {
        fout.open(outPath);
        if (!fout) { std::cerr << "ERROR: cannot open output " << outPath << "\n"; return 1; }
        out = &fout;
    }

    double tStart = nowSec();
    std::string line;
    int idx = 0;
    long nTotal = 0, nIllegal = 0, nUnknown = 0, nBudget = 0;

    while (std::getline(*in, line)) {
        // Strip leading/trailing whitespace & comments
        size_t s0 = line.find_first_not_of(" \t\r\n");
        if (s0 == std::string::npos || line[s0] == '#') continue;
        std::string trimmed = line.substr(s0);
        // Extract first 4 whitespace-separated tokens as FEN4
        Pos p;
        if (!readFEN(trimmed, p)) continue;
        if (limitN >= 0 && nTotal >= limitN) break;

        double t0 = nowSec();
        CertResult r = certifyPosition(p, cfg);
        double ms = (nowSec() - t0) * 1000.0;

        nTotal++;
        if (r.illegal) nIllegal++;
        else {
            nUnknown++;
            if (r.reason == "UNKNOWN_BUDGET_EXCEEDED") nBudget++;
        }

        if (sweepMode) {
            if (r.illegal) {
                *out << "FALSE_ILLEGAL #" << idx << " fen4=\"" << toFEN4(p)
                     << "\" reason=" << r.reason << " cert=" << r.certJson << "\n";
                out->flush();
            }
        } else {
            *out << "{\"index\":" << idx
                 << ",\"fen4\":\"" << jsonEscape(toFEN4(p))
                 << "\",\"verdict\":\"" << (r.illegal ? "ILLEGAL" : "UNKNOWN")
                 << "\",\"elapsed_ms\":" << ms
                 << ",\"reason\":\"" << jsonEscape(r.reason)
                 << "\",\"certificate\":" << r.certJson << "}\n";
        }
        idx++;
    }

    double elapsed = nowSec() - tStart;
    if (sweepMode) {
        *out << "SWEEP_SUMMARY total=" << nTotal << " illegal=" << nIllegal
             << " unknown=" << nUnknown << " budget_exceeded=" << nBudget
             << " elapsed_sec=" << elapsed << " ms_per_pos=" << (nTotal ? (elapsed * 1000.0 / nTotal) : 0.0) << "\n";
    }
    return 0;
}
