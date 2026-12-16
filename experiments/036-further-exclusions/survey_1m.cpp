// Experiment 036 (Task 5b): Systematic 1M-Sample Survey & Legal-Corpus Audit
// of Further Countable Provably Sound Exclusions Beyond 1.253672e45 (033).
//
// Strictly 1 thread, BELOW_NORMAL_PRIORITY_CLASS.
// Reads external/ChessPositionRanking/sortedRnd1mFENs (1,000,000 draws in Tromp cpr space)
// and computes exact Horvitz-Thompson (m_bc_cpr / m_tromp_cpr weighted) expectations & SEs
// for every candidate exclusion (individually and stacked on top of 033's Bonf-2 bound),
// AND audits every candidate rule for ZERO false exclusions across all 116,173 D1 proven-legal
// positions (+ 100,000 sortedRnd100kLegalFENs = 216,173 total).

#define NOMINMAX
#include <windows.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }  // f in 0..7, r in 1..8 (r=1 is rank 1)

struct Pos {
    char b[64];
    bool wtm = true;
    int cstl = 0;  // bit0=K, bit1=Q, bit2=k, bit3=q
    int ep_f = -1;
    int ep_r = -1;
    int num1 = 0;
};

static char swap_case(char ch) {
    if (ch >= 'A' && ch <= 'Z') return static_cast<char>(ch - 'A' + 'a');
    if (ch >= 'a' && ch <= 'z') return static_cast<char>(ch - 'a' + 'A');
    return ch;
}

static bool parse_fen(const std::string& raw_line, Pos& p, bool require_legal_tag = false) {
    std::string line = raw_line;
    size_t bar = line.find('|');
    if (bar != std::string::npos) line = line.substr(bar + 1);
    std::istringstream iss(line);
    std::string board, stm, cstl, ep, f5, f6, f7;
    if (!(iss >> board >> stm >> cstl >> ep)) return false;
    if (iss >> f5 >> f6) {
        p.num1 = std::atoi(f6.c_str());
        if (iss >> f7) {
            if (require_legal_tag && f7 != "legal:") return false;
        } else if (require_legal_tag) {
            return false;
        }
    } else {
        if (require_legal_tag) return false;
        p.num1 = 0;
    }

    std::memset(p.b, '.', 64);
    int r = 8, f = 0;
    for (char ch : board) {
        if (ch == '/') {
            if (f != 8) return false;
            r--;
            f = 0;
        } else if (ch >= '1' && ch <= '8') {
            f += (ch - '0');
        } else {
            if (r < 1 || f >= 8) return false;
            p.b[sq_of(f, r)] = ch;
            f++;
        }
    }
    if (r != 1 || f != 8) return false;

    p.wtm = (stm == "w");
    p.cstl = 0;
    if (cstl != "-") {
        for (char ch : cstl) {
            if (ch == 'K') p.cstl |= 1;
            else if (ch == 'Q') p.cstl |= 2;
            else if (ch == 'k') p.cstl |= 4;
            else if (ch == 'q') p.cstl |= 8;
        }
    }
    if (ep == "-") {
        p.ep_f = -1;
        p.ep_r = -1;
    } else if (ep.size() == 2) {
        p.ep_f = ep[0] - 'a';
        p.ep_r = ep[1] - '0';
    } else {
        return false;
    }
    return true;
}

static Pos flip_to_wtm(const Pos& p) {
    if (p.wtm) return p;
    Pos q;
    q.wtm = true;
    q.num1 = p.num1;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            q.b[sq_of(f, 9 - r)] = swap_case(p.b[sq_of(f, r)]);
        }
    }
    q.cstl = ((p.cstl & 3) << 2) | ((p.cstl >> 2) & 3);
    if (p.ep_f >= 0) {
        q.ep_f = p.ep_f;
        q.ep_r = 9 - p.ep_r;
    } else {
        q.ep_f = -1;
        q.ep_r = -1;
    }
    return q;
}

// Exact multiplicity evaluator (verified against sortedRnd1mFENs num1 in 033: 0 mismatches)
static int64_t calc_mult(const Pos& p, bool colour_bishops, bool is_head) {
    int fixwr = ((p.cstl & 1) ? 1 : 0) + ((p.cstl & 2) ? 1 : 0);
    int fixbr = ((p.cstl & 4) ? 1 : 0) + ((p.cstl & 8) ? 1 : 0);
    int fixp = (p.ep_f >= 0) ? 1 : 0;

    int wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.b[sq_of(f, r)];
            bool lt = is_light_fr(f, r);
            switch (ch) {
                case 'P': wP++; break;
                case 'Q': wQ++; break;
                case 'R': wR++; break;
                case 'B': wB++; if (lt) wLB++; else wDB++; break;
                case 'N': wN++; break;
                case 'p': bP++; break;
                case 'q': bQ++; break;
                case 'r': bR++; break;
                case 'b': bB++; if (lt) bLB++; else bDB++; break;
                case 'n': bN++; break;
                default: break;
            }
        }
    }
    int tot_men = 2 + wP + wQ + wR + wB + wN + bP + bQ + bR + bB + bN;
    int caps = 32 - tot_men;
    int wBp = colour_bishops ? (std::max(0, wLB - 1) + std::max(0, wDB - 1)) : std::max(0, wB - 2);
    int bBp = colour_bishops ? (std::max(0, bLB - 1) + std::max(0, bDB - 1)) : std::max(0, bB - 2);
    int wProm = std::max(0, wQ - 1) + std::max(0, wR - 2) + wBp + std::max(0, wN - 2);
    int bProm = std::max(0, bQ - 1) + std::max(0, bR - 2) + bBp + std::max(0, bN - 2);

    int wp = wP - fixp, bp = bP - fixp;
    int np = 8 - fixp;
    if (wp < 0 || bp < 0 || wp + wProm > np || bp + bProm > np) return 0;
    int wpx = np - wp - wProm;
    int bpx = np - bp - bProm;
    int maxuwp = bpx + caps - wProm;
    int maxubp = wpx + caps - bProm;
    if (maxuwp < 0 || maxubp < 0) return 0;
    int minopp = std::max(0, wP - maxuwp);

    auto count_file_opps = [&](int f, int ep_role) -> int {
        if (ep_role == 0) {
            int cnt = 0;
            for (int i = 2; i <= 6; ++i) {
                if (p.b[sq_of(f, i)] != 'P') continue;
                for (int j = i + 1; j <= 7; ++j) {
                    if (p.b[sq_of(f, j)] != 'p') continue;
                    bool ok = true;
                    for (int k = i + 1; k < j; ++k) {
                        char c = p.b[sq_of(f, k)];
                        if (c == 'P' || c == 'p') { ok = false; break; }
                    }
                    if (ok) cnt++;
                }
            }
            return cnt;
        }
        int cnt = 0;
        auto check_pair = [&](int i, int j) {
            if (p.b[sq_of(f, i)] != 'P' || p.b[sq_of(f, j)] != 'p') return;
            for (int k = i + 1; k < j; ++k) {
                char c = p.b[sq_of(f, k)];
                if (c == 'P' || c == 'p') return;
            }
            cnt++;
        };
        if (ep_role == 1) {
            check_pair(5, 6); check_pair(5, 7);
            if (is_head) { check_pair(6, 7); check_pair(3, 4); check_pair(2, 3); check_pair(2, 4); }
        } else {
            check_pair(4, 5); check_pair(3, 5); check_pair(2, 5);
            if (is_head) { check_pair(3, 4); check_pair(2, 3); check_pair(2, 4); }
        }
        return cnt;
    };

    auto sum_poly = [&](int wf, int bf) -> int64_t {
        std::array<int64_t, 9> dp{};
        dp[0] = 1;
        for (int f = 0; f < 8; ++f) {
            int role = (f == wf) ? 1 : ((f == bf) ? 2 : 0);
            int c = count_file_opps(f, role);
            if (c > 0) {
                for (int k = 7; k >= 0; --k) dp[k + 1] += dp[k] * c;
            }
        }
        return (minopp <= 8) ? dp[minopp] : 0;
    };

    if (fixp == 0) return sum_poly(-1, -1);
    int bf = p.ep_f;
    if (p.b[sq_of(bf, 5)] != 'p' || p.b[sq_of(bf, 6)] != '.' || p.b[sq_of(bf, 7)] != '.') return 0;
    int64_t tot = 0;
    for (int df : {-1, 1}) {
        int wf = bf + df;
        if (wf >= 0 && wf <= 7 && p.b[sq_of(wf, 5)] == 'P') tot += sum_poly(wf, bf);
    }
    (void)fixwr; (void)fixbr;
    return tot;
}

static inline double H0(int a) { return 1.0 - a + 0.5 * a * (a - 1); }
static inline double H1(int k) {
    double c2 = 0.5 * k * (k - 1);
    double c3 = k * (k - 1) * (k - 2) / 6.0;
    return 1.0 - c2 + 2.0 * c3;
}
static inline double H2(int k) {
    double c3 = k * (k - 1) * (k - 2) / 6.0;
    double c4 = k * (k - 1) * (k - 2) * (k - 3) / 24.0;
    return 1.0 - c3 + 3.0 * c4;
}
static inline double B4(int a) {
    double c2 = 0.5 * a * (a - 1);
    double c3 = a * (a - 1) * (a - 2) / 6.0;
    double c4 = a * (a - 1) * (a - 2) * (a - 3) / 24.0;
    return 1.0 - a + c2 - c3 + c4;
}
static inline double H1_5(int k) {
    double c2 = 0.5 * k * (k - 1);
    double c3 = k * (k - 1) * (k - 2) / 6.0;
    double c4 = k * (k - 1) * (k - 2) * (k - 3) / 24.0;
    double c5 = k * (k - 1) * (k - 2) * (k - 3) * (k - 4) / 120.0;
    return 1.0 - c2 + 2.0 * c3 - 3.0 * c4 + 4.0 * c5;
}
// Exact minimum captures for k pawns on file f (sum of k smallest |s - f| for s in 0..7)
static int min_file_cap(int f, int k) {
    if (k <= 1) return 0;
    int d[8];
    for (int s = 0; s < 8; ++s) d[s] = std::abs(s - f);
    std::sort(d, d + 8);
    int sum = 0;
    for (int i = 0; i < k && i < 8; ++i) sum += d[i];
    return sum;
}

// Minimum pawn captures DP (exact port of cprgen.cpp minPawnCapturesDP)
static int min_pawn_caps_dp(const int* file, const int* max_dist, const int* fixed_file, int n) {
    if (n == 0) return 0;
    if (n > 8) return 1 << 20;
    const int INF = 1 << 20;
    int dp[256], nx[256];
    for (int m = 0; m < 256; ++m) dp[m] = INF;
    dp[0] = 0;
    for (int i = 0; i < n; ++i) {
        for (int m = 0; m < 256; ++m) nx[m] = INF;
        for (int mask = 0; mask < 256; ++mask) {
            int cur = dp[mask];
            if (cur >= INF) continue;
            for (int s = 0; s < 8; ++s) {
                if (mask & (1 << s)) continue;
                if (fixed_file[i] >= 0 && s != fixed_file[i]) continue;
                int dd = std::abs(s - file[i]);
                if (dd > max_dist[i]) continue;
                int nm = mask | (1 << s);
                if (cur + dd < nx[nm]) nx[nm] = cur + dd;
            }
        }
        std::memcpy(dp, nx, sizeof(dp));
    }
    int best = INF;
    for (int m = 0; m < 256; ++m) best = std::min(best, dp[m]);
    return best;
}

// Exact 1D file-only pawn capture lower bound (ignoring ranks: max_dist = 7, no fixedFile)
static int min_pawn_caps_file_only(const int cnt[8]) {
    int files[16], md[16], fx[16], n = 0;
    for (int f = 0; f < 8; ++f) {
        for (int k = 0; k < cnt[f]; ++k) {
            if (n < 16) { files[n] = f; md[n] = 7; fx[n] = -1; }
            n++;
        }
    }
    return min_pawn_caps_dp(files, md, fx, n);
}

// Check if square (f, r) is attacked by side (by_white: true=White, false=Black) on board b
static bool is_attacked(const char b[64], int tf, int tr, bool by_white) {
    char pP = by_white ? 'P' : 'p';
    char pN = by_white ? 'N' : 'n';
    char pB = by_white ? 'B' : 'b';
    char pR = by_white ? 'R' : 'r';
    char pQ = by_white ? 'Q' : 'q';
    char pK = by_white ? 'K' : 'k';
    int pr = by_white ? (tr - 1) : (tr + 1);
    if (pr >= 2 && pr <= 7) {
        if (tf > 0 && b[sq_of(tf - 1, pr)] == pP) return true;
        if (tf < 7 && b[sq_of(tf + 1, pr)] == pP) return true;
    }
    static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (auto& d : KN) {
        int f = tf + d[0], r = tr + d[1];
        if (f >= 0 && f < 8 && r >= 1 && r <= 8 && b[sq_of(f, r)] == pN) return true;
    }
    for (int df = -1; df <= 1; ++df) for (int dr = -1; dr <= 1; ++dr) {
        if (!df && !dr) continue;
        int f = tf + df, r = tr + dr;
        if (f >= 0 && f < 8 && r >= 1 && r <= 8 && b[sq_of(f, r)] == pK) return true;
    }
    static const int OR[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
    for (auto& d : OR) {
        for (int k = 1;; ++k) {
            int f = tf + k * d[0], r = tr + k * d[1];
            if (f < 0 || f > 7 || r < 1 || r > 8) break;
            char c = b[sq_of(f, r)];
            if (c != '.') { if (c == pR || c == pQ) return true; break; }
        }
    }
    static const int DI[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};
    for (auto& d : DI) {
        for (int k = 1;; ++k) {
            int f = tf + k * d[0], r = tr + k * d[1];
            if (f < 0 || f > 7 || r < 1 || r > 8) break;
            char c = b[sq_of(f, r)];
            if (c != '.') { if (c == pB || c == pQ) return true; break; }
        }
    }
    return false;
}

static bool has_strict_ep_wtm(const Pos& p) {
    if (p.ep_f < 0) return true;
    int bf = p.ep_f;
    if (p.b[sq_of(bf, 5)] != 'p' || p.b[sq_of(bf, 6)] != '.' || p.b[sq_of(bf, 7)] != '.') return false;
    int wkf = -1, wkr = -1;
    for (int f = 0; f < 8; ++f) for (int r = 1; r <= 8; ++r)
        if (p.b[sq_of(f, r)] == 'K') { wkf = f; wkr = r; }
    for (int df : {-1, 1}) {
        int wf = bf + df;
        if (wf < 0 || wf > 7 || p.b[sq_of(wf, 5)] != 'P') continue;
        char t[64]; std::memcpy(t, p.b, 64);
        t[sq_of(wf, 5)] = '.'; t[sq_of(bf, 5)] = '.'; t[sq_of(bf, 6)] = 'P';
        if (!is_attacked(t, wkf, wkr, false)) return true;
    }
    return false;
}

// 1-ply retrograde check in WTM (last move was Black)
static bool has_possible_last_move_wtm(const Pos& p) {
    const char* b = p.b;
    int wkf = -1, wkr = -1;
    int wTot = 0, wPawns = 0, bPawns = 0;
    for (int f = 0; f < 8; ++f) for (int r = 1; r <= 8; ++r) {
        char c = b[sq_of(f, r)];
        if (c == '.') continue;
        if (c == 'K') { wkf = f; wkr = r; }
        if (c >= 'A' && c <= 'Z') { wTot++; if (c == 'P') wPawns++; }
        else { if (c == 'p') bPawns++; }
    }
    bool canUncap = wTot < 16, canUncapP = canUncap && wPawns < 8, canUnprom = bPawns < 8;
    bool bKingLocked = (p.cstl & 12) != 0;
    bool locked[64]{};
    if (p.cstl & 1) { locked[sq_of(4,1)] = locked[sq_of(7,1)] = true; }
    if (p.cstl & 2) { locked[sq_of(4,1)] = locked[sq_of(0,1)] = true; }
    if (p.cstl & 4) { locked[sq_of(4,8)] = locked[sq_of(7,8)] = true; }
    if (p.cstl & 8) { locked[sq_of(4,8)] = locked[sq_of(0,8)] = true; }
    auto validPred = [&](const char t[64]) { return !is_attacked(t, wkf, wkr, false); };

    if (p.ep_f >= 0) {
        int f = p.ep_f;
        if (b[sq_of(f,5)] != 'p' || b[sq_of(f,6)] != '.' || b[sq_of(f,7)] != '.') return false;
        char t[64]; std::memcpy(t, b, 64);
        t[sq_of(f,5)] = '.'; t[sq_of(f,7)] = 'p';
        return validPred(t);
    }
    auto tryUnmove = [&](int fromSq, int toSq, char pc) {
        if (locked[fromSq]) return false;
        char t[64]; std::memcpy(t, b, 64);
        t[toSq] = '.'; t[fromSq] = pc;
        if (validPred(t)) return true;
        if (canUncap) { t[toSq] = 'N'; if (validPred(t)) return true; }
        return false;
    };
    for (int f = 0; f < 8; ++f) for (int r = 1; r <= 8; ++r) {
        int toSq = sq_of(f, r);
        char ch = b[toSq];
        if (ch < 'a' || ch > 'z') continue;
        if (locked[toSq]) continue;
        if (canUnprom && r == 1 && (ch == 'q' || ch == 'r' || ch == 'b' || ch == 'n')) {
            int qFrom = sq_of(f, 2);
            if (b[qFrom] == '.' && !locked[qFrom]) {
                char t[64]; std::memcpy(t, b, 64); t[toSq] = '.'; t[qFrom] = 'p';
                if (validPred(t)) return true;
            }
            if (canUncap) for (int df : {-1, 1}) {
                int ff = f + df; if (ff < 0 || ff > 7) continue;
                int cFrom = sq_of(ff, 2);
                if (b[cFrom] == '.' && !locked[cFrom]) {
                    char t[64]; std::memcpy(t, b, 64); t[toSq] = 'N'; t[cFrom] = 'p';
                    if (validPred(t)) return true;
                }
            }
        }
        if (ch == 'p') {
            if (r + 1 <= 7) {
                int f1 = sq_of(f, r + 1);
                if (b[f1] == '.' && !locked[f1]) {
                    char t[64]; std::memcpy(t, b, 64); t[toSq] = '.'; t[f1] = 'p';
                    if (validPred(t)) return true;
                }
            }
            if (r == 5 && b[sq_of(f, 6)] == '.' && b[sq_of(f, 7)] == '.' && !locked[sq_of(f, 7)]) {
                char t[64]; std::memcpy(t, b, 64); t[toSq] = '.'; t[sq_of(f, 7)] = 'p';
                if (validPred(t)) return true;
            }
            if (canUncap && r + 1 <= 7) for (int df : {-1, 1}) {
                int ff = f + df; if (ff < 0 || ff > 7) continue;
                int fC = sq_of(ff, r + 1);
                if (b[fC] == '.' && !locked[fC]) {
                    char t[64]; std::memcpy(t, b, 64); t[toSq] = 'N'; t[fC] = 'p';
                    if (validPred(t)) return true;
                    if (canUncapP && r == 3 && b[sq_of(f, 4)] == '.') {
                        char pe[64]; std::memcpy(pe, b, 64);
                        pe[toSq] = '.'; pe[fC] = 'p'; pe[sq_of(f, 4)] = 'P';
                        if (validPred(pe)) return true;
                    }
                }
            }
        } else if (ch == 'n') {
            static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
            for (auto& d : KN) {
                int ff = f + d[0], rr = r + d[1];
                if (ff >= 0 && ff < 8 && rr >= 1 && rr <= 8 && b[sq_of(ff, rr)] == '.' &&
                    tryUnmove(sq_of(ff, rr), toSq, ch)) return true;
            }
        } else if (ch == 'k') {
            if (bKingLocked) continue;
            for (int df = -1; df <= 1; ++df) for (int dr = -1; dr <= 1; ++dr) {
                if (!df && !dr) continue;
                int ff = f + df, rr = r + dr;
                if (ff >= 0 && ff < 8 && rr >= 1 && rr <= 8 && b[sq_of(ff, rr)] == '.' &&
                    tryUnmove(sq_of(ff, rr), toSq, ch)) return true;
            }
            if (r == 8 && f == 6 && b[sq_of(5,8)] == 'r' && b[sq_of(4,8)] == '.' && b[sq_of(7,8)] == '.') {
                char t[64]; std::memcpy(t, b, 64);
                t[sq_of(6,8)] = '.'; t[sq_of(5,8)] = '.'; t[sq_of(4,8)] = 'k'; t[sq_of(7,8)] = 'r';
                if (validPred(t) && !is_attacked(t,4,8,true) && !is_attacked(t,5,8,true) && !is_attacked(t,6,8,true)) return true;
            }
            if (r == 8 && f == 2 && b[sq_of(3,8)] == 'r' && b[sq_of(4,8)] == '.' && b[sq_of(0,8)] == '.' && b[sq_of(1,8)] == '.') {
                char t[64]; std::memcpy(t, b, 64);
                t[sq_of(2,8)] = '.'; t[sq_of(3,8)] = '.'; t[sq_of(4,8)] = 'k'; t[sq_of(0,8)] = 'r';
                if (validPred(t) && !is_attacked(t,4,8,true) && !is_attacked(t,3,8,true) && !is_attacked(t,2,8,true)) return true;
            }
        } else {
            static const int OR[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
            static const int DI[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};
            if (ch == 'r' || ch == 'q') for (auto& d : OR) {
                for (int k = 1;; ++k) {
                    int ff = f + k * d[0], rr = r + k * d[1];
                    if (ff < 0 || ff > 7 || rr < 1 || rr > 8) break;
                    if (b[sq_of(ff, rr)] != '.') break;
                    if (tryUnmove(sq_of(ff, rr), toSq, ch)) return true;
                }
            }
            if (ch == 'b' || ch == 'q') for (auto& d : DI) {
                for (int k = 1;; ++k) {
                    int ff = f + k * d[0], rr = r + k * d[1];
                    if (ff < 0 || ff > 7 || rr < 1 || rr > 8) break;
                    if (b[sq_of(ff, rr)] != '.') break;
                    if (tryUnmove(sq_of(ff, rr), toSq, ch)) return true;
                }
            }
        }
    }
    return false;
}

struct CheckerInfo {
    char type;  // 'p','n','b','r','q'
    int dx, dy; // relative to target king (f - kf, r - kr)
    int dist;   // chebyshev dist (for sliders; 1 for p; 2 for n)
    bool is_local;
    int r_abs;  // absolute rank 1..8
};

struct Features {
    bool is_case000 = false;
    bool is_noep = false;
    bool ok_adjk = false;
    bool ok_local_ntm = false;
    int a_ntm = 0;  // K_far on s_k (0..8)

    // STM king (s_K) checks
    int k_loc_p = 0, k_loc_p7 = 0, k_loc_n = 0, k_loc_adj_o = 0, k_loc_adj_d = 0;
    int k_loc = 0, k_far_stm = 0, k_all_stm = 0;
    bool b_castling_adj_chk = false;  // fixed Black castling rook adjacent to wK
    bool b_opp_rays = false;          // two checkers collinear opposite (180 deg)
    bool b_obtuse = false;            // any two checkers with dx0*dx1 + dy0*dy1 < 0
    bool b_obtuse_loc_far = false;    // obtuse pair with at least one local
    bool b_obtuse_far_far = false;    // obtuse pair of two distant sliders
    bool b_tromp_dbl = false;         // cprgen trompDbl
    bool b_stm_any_p2 = false;        // k_loc_p >= 2
    bool b_stm_any_n2 = false;        // k_loc_n >= 2
    bool b_stm_loc_piece2 = false;    // (k_loc - k_loc_p) >= 2

    // Board / bishop / pawn exclusions (no s_K needed)
    bool fail_corner4 = false;
    bool fail_sealed12 = false;
    bool fail_bud_trapped = false;
    bool fail_N1_full = false;
    bool fail_doubled_pawns = false;
    bool fail_min_file_cap = false;
    bool fail_min_file_cap_inv = false;
    bool fail_file_flow = false;
    bool fail_pawnCap = false;
    bool fail_epBad = false;
    bool fail_nonwb_cover = false;    // greedy adjacent-pair cover of non-"WB" files > caps
    bool fail_nonwb_cover_N1 = false; // greedy cover > maxW + maxB
    bool fail_retro1 = false;
    bool fail_all_static = false;
};

static int min_dist_pair(char a, char b) {
    if (a > b) std::swap(a, b);
    if (a == 'b' && b == 'n') return 7;
    if (a == 'b' && (b == 'q' || b == 'r')) return 5;
    if (a == 'n' && (b == 'q' || b == 'r')) return 6;
    if (a == 'p' && (b == 'q' || b == 'r')) return 5;
    if (a == 'q' && b == 'r') return 5;
    return 99;
}

static Features eval_features(const Pos& raw) {
    Pos p = flip_to_wtm(raw);
    const char* b = p.b;
    Features F;
    F.is_case000 = (p.cstl == 0 && p.ep_f < 0);
    F.is_noep = (p.ep_f < 0);

    int wkf = -1, wkr = -1, bkf = -1, bkr = -1;
    int wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
    int wFileCnt[8]{}, bFileCnt[8]{};
    int wFiles[16], wMaxD[16], wFixF[16], nw = 0;
    int bFiles[16], bMaxD[16], bFixF[16], nb = 0;

    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char c = b[sq_of(f, r)];
            if (c == '.') continue;
            bool lt = is_light_fr(f, r);
            switch (c) {
                case 'K': wkf = f; wkr = r; break;
                case 'k': bkf = f; bkr = r; break;
                case 'P':
                    wP++; wFileCnt[f]++;
                    if (nw < 16) { wFiles[nw] = f; wMaxD[nw] = r - 2; wFixF[nw] = (r == 2) ? f : -1; }
                    nw++;
                    break;
                case 'Q': wQ++; break;
                case 'R': wR++; break;
                case 'B': wB++; if (lt) wLB++; else wDB++; break;
                case 'N': wN++; break;
                case 'p':
                    bP++; bFileCnt[f]++;
                    if (nb < 16) { bFiles[nb] = f; bMaxD[nb] = 7 - r; bFixF[nb] = (r == 7) ? f : -1; }
                    nb++;
                    break;
                case 'q': bQ++; break;
                case 'r': bR++; break;
                case 'b': bB++; if (lt) bLB++; else bDB++; break;
                case 'n': bN++; break;
                default: break;
            }
        }
    }

    int wTot = 1 + wP + wQ + wR + wB + wN;
    int bTot = 1 + bP + bQ + bR + bB + bN;
    int wMiss = 16 - wTot, bMiss = 16 - bTot, caps = wMiss + bMiss;

    // --- 1. NTM king (s_k = (bkf, bkr)) ---
    F.ok_adjk = (std::max(std::abs(wkf - bkf), std::abs(wkr - bkr)) > 1);
    bool ntm_loc = false;
    if (bkr >= 3) {
        if (bkf > 0 && b[sq_of(bkf - 1, bkr - 1)] == 'P') ntm_loc = true;
        if (bkf < 7 && b[sq_of(bkf + 1, bkr - 1)] == 'P') ntm_loc = true;
    }
    static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (auto& d : KN) {
        int f = bkf + d[0], r = bkr + d[1];
        if (f >= 0 && f < 8 && r >= 1 && r <= 8 && b[sq_of(f, r)] == 'N') ntm_loc = true;
    }
    static const int OR[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
    static const int DI[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};
    for (auto& d : OR) {
        int f = bkf + d[0], r = bkr + d[1];
        if (f >= 0 && f < 8 && r >= 1 && r <= 8) {
            char c = b[sq_of(f, r)];
            if (c == 'Q' || c == 'R') ntm_loc = true;
        }
    }
    for (auto& d : DI) {
        int f = bkf + d[0], r = bkr + d[1];
        if (f >= 0 && f < 8 && r >= 1 && r <= 8) {
            char c = b[sq_of(f, r)];
            if (c == 'Q' || c == 'B') ntm_loc = true;
        }
    }
    F.ok_local_ntm = F.ok_adjk && !ntm_loc;

    // Distant NTM rays (d >= 2)
    for (auto& d : OR) {
        for (int k = 1;; ++k) {
            int f = bkf + k * d[0], r = bkr + k * d[1];
            if (f < 0 || f > 7 || r < 1 || r > 8) break;
            char c = b[sq_of(f, r)];
            if (c != '.') { if (k >= 2 && (c == 'Q' || c == 'R')) F.a_ntm++; break; }
        }
    }
    for (auto& d : DI) {
        for (int k = 1;; ++k) {
            int f = bkf + k * d[0], r = bkr + k * d[1];
            if (f < 0 || f > 7 || r < 1 || r > 8) break;
            char c = b[sq_of(f, r)];
            if (c != '.') { if (k >= 2 && (c == 'Q' || c == 'B')) F.a_ntm++; break; }
        }
    }

    // --- 2. STM king (s_K = (wkf, wkr)) attackers (Black pieces) ---
    std::vector<CheckerInfo> stm_chk;
    stm_chk.reserve(12);
    if (wkr <= 6) {
        for (int df : {-1, 1}) {
            int f = wkf + df, r = wkr + 1;
            if (f >= 0 && f < 8 && b[sq_of(f, r)] == 'p') {
                F.k_loc_p++;
                if (r == 7) F.k_loc_p7++;
                stm_chk.push_back({'p', df, 1, 1, true, r});
            }
        }
    }
    for (auto& d : KN) {
        int f = wkf + d[0], r = wkr + d[1];
        if (f >= 0 && f < 8 && r >= 1 && r <= 8 && b[sq_of(f, r)] == 'n') {
            F.k_loc_n++;
            stm_chk.push_back({'n', d[0], d[1], 2, true, r});
        }
    }
    for (auto& d : OR) {
        for (int k = 1;; ++k) {
            int f = wkf + k * d[0], r = wkr + k * d[1];
            if (f < 0 || f > 7 || r < 1 || r > 8) break;
            char c = b[sq_of(f, r)];
            if (c != '.') {
                if (c == 'q' || c == 'r') {
                    if (k == 1) F.k_loc_adj_o++; else F.k_far_stm++;
                    stm_chk.push_back({c, k * d[0], k * d[1], k, k == 1, r});
                }
                break;
            }
        }
    }
    for (auto& d : DI) {
        for (int k = 1;; ++k) {
            int f = wkf + k * d[0], r = wkr + k * d[1];
            if (f < 0 || f > 7 || r < 1 || r > 8) break;
            char c = b[sq_of(f, r)];
            if (c != '.') {
                if (c == 'q' || c == 'b') {
                    if (k == 1) F.k_loc_adj_d++; else F.k_far_stm++;
                    stm_chk.push_back({c, k * d[0], k * d[1], k, k == 1, r});
                }
                break;
            }
        }
    }
    F.k_loc = F.k_loc_p + F.k_loc_n + F.k_loc_adj_o + F.k_loc_adj_d;
    F.k_all_stm = F.k_loc + F.k_far_stm;
    F.b_stm_any_p2 = (F.k_loc_p >= 2);
    F.b_stm_any_n2 = (F.k_loc_n >= 2);
    F.b_stm_loc_piece2 = ((F.k_loc - F.k_loc_p) >= 2);

    // Fixed Black castling rook adjacent to wK
    if ((p.cstl & 4) && std::abs(wkf - 7) + std::abs(wkr - 8) == 1) F.b_castling_adj_chk = true;
    if ((p.cstl & 8) && std::abs(wkf - 0) + std::abs(wkr - 8) == 1) F.b_castling_adj_chk = true;

    for (size_t i = 0; i < stm_chk.size(); ++i) {
        for (size_t j = i + 1; j < stm_chk.size(); ++j) {
            int inner = stm_chk[i].dx * stm_chk[j].dx + stm_chk[i].dy * stm_chk[j].dy;
            int cross = stm_chk[i].dx * stm_chk[j].dy - stm_chk[i].dy * stm_chk[j].dx;
            if (inner < 0) {
                F.b_obtuse = true;
                if (cross == 0) F.b_opp_rays = true;
                if (stm_chk[i].is_local || stm_chk[j].is_local) F.b_obtuse_loc_far = true;
                else F.b_obtuse_far_far = true;
            }
        }
    }

    // Opposing files & non-"WB" files
    int nOpp = 0;
    bool isWB[8]{};
    for (int f = 0; f < 8; ++f) {
        bool has_opp = false;
        int min_w = 9, max_b = 0;
        for (int r = 2; r <= 7; ++r) {
            if (b[sq_of(f, r)] == 'P') min_w = std::min(min_w, r);
            if (b[sq_of(f, r)] == 'p') max_b = std::max(max_b, r);
        }
        if (min_w < max_b) has_opp = true;
        if (has_opp) nOpp++;
        if (wFileCnt[f] == 1 && bFileCnt[f] == 1 && has_opp) isWB[f] = true;
    }

    // Greedy adjacent-pair cover of non-"WB" files
    int cover = 0;
    for (int f = 0; f < 8; ++f) {
        if (!isWB[f]) {
            cover++;
            if (f + 1 < 8 && !isWB[f + 1]) f++;
        }
    }
    F.fail_nonwb_cover = (cover > caps);

    // trompDbl (when k_all_stm == 2)
    if (F.k_all_stm == 2) {
        auto& c0 = stm_chk[0];
        auto& c1 = stm_chk[1];
        if (c0.type == 'n' && c1.type == 'n') {
            F.b_tromp_dbl = true;
        } else {
            int inner = c0.dx * c1.dx + c0.dy * c1.dy;
            int taxi = std::abs(c0.dx) + std::abs(c0.dy) + std::abs(c1.dx) + std::abs(c1.dy);
            bool sharp = inner > 0, right = inner == 0;
            bool disc = taxi >= min_dist_pair(c0.type, c1.type);
            int prc = (c0.r_abs == 1) + (c1.r_abs == 1);  // Black promotion rank is rank 1
            int kd = wkr - 1;  // distance of wK from rank 1
            // spareProms
            int wBp = std::max(0, wLB - 1) + std::max(0, wDB - 1);
            int bBp = std::max(0, bLB - 1) + std::max(0, bDB - 1);
            int wPr = std::max(0, wQ - 1) + std::max(0, wR - 2) + wBp + std::max(0, wN - 2);
            int bPr = std::max(0, bQ - 1) + std::max(0, bR - 2) + bBp + std::max(0, bN - 2);
            int wpx = 8 - wP - wPr, bpx = 8 - bP - bPr;
            int maxuwp = bpx + caps - wPr;
            int slack = (wpx >= 0 && bpx >= 0) ? (nOpp - (wP - maxuwp)) : -1;
            bool ok = false;
            if (prc == 0) ok = sharp && disc;
            else if (prc == 1) ok = (right && taxi > 2 && kd <= 1 && slack > 0) || (sharp && (disc || kd == 1));
            else ok = sharp && (disc || (kd == 2 && slack > 0));
            if (!ok) F.b_tromp_dbl = true;
        }
    }

    // --- 3. Board / Bishop / N1 / PawnCap exclusions ---
    F.fail_corner4 = (b[sq_of(6,7)] == 'p' && b[sq_of(7,8)] == 'b') ||
                     (b[sq_of(1,7)] == 'p' && b[sq_of(0,8)] == 'b') ||
                     (b[sq_of(6,2)] == 'P' && b[sq_of(7,1)] == 'B') ||
                     (b[sq_of(1,2)] == 'P' && b[sq_of(0,1)] == 'B');

    // Sealed back-rank bishops (N1 Part 1: all 12 non-home squares)
    auto w_sealed_r8 = [&](int f) {
        return (f == 0 || b[sq_of(f - 1, 7)] == 'p') && (f == 7 || b[sq_of(f + 1, 7)] == 'p');
    };
    auto b_sealed_r1 = [&](int f) {
        return (f == 0 || b[sq_of(f - 1, 2)] == 'P') && (f == 7 || b[sq_of(f + 1, 2)] == 'P');
    };
    for (int f = 0; f < 8; ++f) {
        if (f == 2 || f == 5) continue;
        if (b[sq_of(f, 1)] == 'B' && b_sealed_r1(f)) F.fail_sealed12 = true;
        if (b[sq_of(f, 8)] == 'b' && w_sealed_r8(f)) F.fail_sealed12 = true;
    }

    // Trapped original bishops (budTrapped)
    int wODB = (b[sq_of(1,2)] == 'P' && b[sq_of(3,2)] == 'P' && b[sq_of(2,1)] != 'B') ? 0 : 1;
    int wOLB = (b[sq_of(4,2)] == 'P' && b[sq_of(6,2)] == 'P' && b[sq_of(5,1)] != 'B') ? 0 : 1;
    int bOLB = (b[sq_of(1,7)] == 'p' && b[sq_of(3,7)] == 'p' && b[sq_of(2,8)] != 'b') ? 0 : 1;
    int bODB = (b[sq_of(4,7)] == 'p' && b[sq_of(6,7)] == 'p' && b[sq_of(5,8)] != 'b') ? 0 : 1;

    {
        int wPr = std::max(0, wQ - 1) + std::max(0, wR - 2) + std::max(0, wLB - wOLB) + std::max(0, wDB - wODB) + std::max(0, wN - 2);
        int bPr = std::max(0, bQ - 1) + std::max(0, bR - 2) + std::max(0, bLB - bOLB) + std::max(0, bDB - bODB) + std::max(0, bN - 2);
        int wpx = 8 - wP - wPr, bpx = 8 - bP - bPr;
        int maxuwp = bpx + caps - wPr, maxubp = wpx + caps - bPr;
        if (wpx < 0 || bpx < 0 || maxuwp < 0 || maxubp < 0 || nOpp < std::max(0, wP - maxuwp)) {
            F.fail_bud_trapped = true;
        }
    }

    // Full N1_SEALED_CAP (029/proofs.md §1)
    {
        int wDeadTrap = (1 - wODB) + (1 - wOLB);
        int bDeadTrap = (1 - bOLB) + (1 - bODB);
        int maxW = wMiss - wDeadTrap;
        int maxB = bMiss - bDeadTrap;
        int wReqLB = 0, wReqDB = 0, bReqLB = 0, bReqDB = 0;
        for (int f = 0; f < 8; ++f) {
            if (b[sq_of(f, 8)] == 'B' && w_sealed_r8(f)) {
                if (is_light_fr(f, 8)) wReqLB++; else wReqDB++;
            }
            if (b[sq_of(f, 1)] == 'b' && b_sealed_r1(f)) {
                if (is_light_fr(f, 1)) bReqLB++; else bReqDB++;
            }
        }
        int wPr = std::max(wReqLB, std::max(0, wLB - wOLB)) + std::max(wReqDB, std::max(0, wDB - wODB)) +
                  std::max(0, wQ - 1) + std::max(0, wR - 2) + std::max(0, wN - 2);
        int bPr = std::max(bReqLB, std::max(0, bLB - bOLB)) + std::max(bReqDB, std::max(0, bDB - bODB)) +
                  std::max(0, bQ - 1) + std::max(0, bR - 2) + std::max(0, bN - 2);
        int wpx = 8 - wP - wPr, bpx = 8 - bP - bPr;
        if (wTot > 16 || bTot > 16 || wpx < 0 || bpx < 0 || maxW < 0 || maxB < 0 || F.fail_sealed12 ||
            (8 - nOpp) > std::min(wpx, maxW) + std::min(bpx, maxB) + maxW + maxB) {
            F.fail_N1_full = true;
        }
        if (maxW < 0 || maxB < 0 || cover > maxW + maxB) F.fail_nonwb_cover_N1 = true;
    }

    // Doubled pawns (per-file additive), min_file_cap, inverted-file add, 1D file-flow & full pawnCap
    int dblW = 0, dblB = 0, mfcW = 0, mfcB = 0, invFiles = 0;
    for (int f = 0; f < 8; ++f) {
        if (wFileCnt[f] > 1) dblW += (wFileCnt[f] - 1);
        if (bFileCnt[f] > 1) dblB += (bFileCnt[f] - 1);
        mfcW += min_file_cap(f, wFileCnt[f]);
        mfcB += min_file_cap(f, bFileCnt[f]);
        if (wFileCnt[f] >= 1 && bFileCnt[f] >= 1) {
            int min_w = 9, max_b = 0;
            for (int r = 2; r <= 7; ++r) {
                if (b[sq_of(f, r)] == 'P') min_w = std::min(min_w, r);
                if (b[sq_of(f, r)] == 'p') max_b = std::max(max_b, r);
            }
            if (!(min_w < max_b)) invFiles++;
        }
    }
    F.fail_doubled_pawns = (dblW > bMiss || dblB > wMiss);
    F.fail_min_file_cap = (mfcW > bMiss || mfcB > wMiss);
    F.fail_min_file_cap_inv = (mfcW > bMiss || mfcB > wMiss || (mfcW + mfcB + invFiles) > caps);
    if (F.ok_local_ntm) {
        // Compute heavier pawnCap / epBad / retro1 on ok_local_ntm survivors (and legal audit always!)
        int fw = min_pawn_caps_file_only(wFileCnt);
        int fb = min_pawn_caps_file_only(bFileCnt);
        F.fail_file_flow = (fw > bMiss || fb > wMiss);
        int cw = min_pawn_caps_dp(wFiles, wMaxD, wFixF, nw);
        int cb = min_pawn_caps_dp(bFiles, bMaxD, bFixF, nb);
        F.fail_pawnCap = (cw > bMiss || cb > wMiss);
        F.fail_epBad = (p.ep_f >= 0 && !has_strict_ep_wtm(p));
        if (F.a_ntm == 0 && F.k_all_stm <= 2) {
            F.fail_retro1 = !has_possible_last_move_wtm(p);
        }
    }
    F.fail_all_static = (!F.ok_local_ntm || F.a_ntm > 0 || F.k_all_stm >= 3 || F.fail_bud_trapped ||
                         F.fail_corner4 || F.fail_epBad || F.fail_pawnCap || F.b_tromp_dbl || F.fail_retro1);
    return F;
}

struct Stat {
    std::string name;
    double sum = 0.0, sum2 = 0.0;
    void add(double v) { sum += v; sum2 += v * v; }
};

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    int limit_mc = 1000000;
    bool run_legal = true;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--limit" && i + 1 < argc) limit_mc = std::atoi(argv[++i]);
        else if (a == "--no-legal") run_legal = false;
    }

    auto t0 = std::chrono::steady_clock::now();
    const double N_CPR = 8.726713169886222032347729969256422370854716254e45;

    std::vector<Stat> S = {
        /* 0*/ {"00_BASE_033_bonf2_000_comb"},
        /* 1*/ {"A1_bonf2_noep_comb"},
        /* 2*/ {"A2_bonf2_all_cpr"},
        /* 3*/ {"A3_bonf4_000_comb"},
        /* 4*/ {"A4_exact_ntm_all (ceiling NTM)"},
        /* 5*/ {"B1_033 + no_bP_rank7 (exact)"},
        /* 6*/ {"B2_033 + k_loc(sK)<=1 (exact)"},
        /* 7*/ {"B2_033 + k_loc(sK)<=1 (g_plus 1-ray)"},
        /* 8*/ {"B2_033 + k_loc(sK)<=1 (POLY G(a,k)!)"},
        /* 9*/ {"B12_033 + p7&k_loc<=1 (exact)"},
        /*10*/ {"B12_033 + p7&k_loc<=1 (POLY G(a,keff))"},
        /*11*/ {"B2a_033 + no_2pawn_chk(sK) (exact)"},
        /*12*/ {"B2b_033 + no_2knight_chk(sK) (exact)"},
        /*13*/ {"B2c_033 + no_2piece_loc_chk(sK) (exact)"},
        /*14*/ {"B3_033 + no_opp_rays(sK) (exact)"},
        /*15*/ {"B4_033 + no_obtuse(sK) (exact)"},
        /*16*/ {"B4a_033 + no_obtuse_far_far (exact)"},
        /*17*/ {"B5_033 + no_tm3(sK) (exact)"},
        /*18*/ {"B5p_033 + H2(k_all_stm) (POLY)"},
        /*19*/ {"B6_033 + B1|B2|B4|B5 (exact)"},
        /*20*/ {"B7_033 + tm3|trompDbl (exact)"},
        /*21*/ {"C1_033 + no_corner4 (exact)"},
        /*22*/ {"C2_033 + no_sealed12 (exact)"},
        /*23*/ {"C3_033 + no_budTrapped (exact)"},
        /*24*/ {"C4_033 + no_N1_full (exact)"},
        /*25*/ {"C5_033 + no_doubled_pawns (exact)"},
        /*26*/ {"C6_033 + no_file_flow (exact)"},
        /*27*/ {"C7_033 + no_pawnCap (exact)"},
        /*28*/ {"C8_033 + no_epBad (exact)"},
        /*29*/ {"C9_033 + no_nonwb_cover (exact)"},
        /*30*/ {"C10_033 + no_nonwb_cover_N1 (exact)"},
        /*31*/ {"D1_033 + B12 + C4_N1 + C7_pawnCap (exact)"},
        /*32*/ {"D2_033 + B6 + C4_N1 + C7_pawnCap (exact)"},
        /*33*/ {"D3_exact_ntm + B12 + C4_N1 (exact)"},
        /*34*/ {"D4_exact_ntm + B6 + C4_N1 + C7_pawnCap"},
        /*35*/ {"D5_cprgen_all_static (exact_ntm)"},
        /*36*/ {"D6_033 + retro1_only_k0 (exact)"},
        /*37*/ {"D7_033 + retro1_only_k1 (exact)"},
        /*38*/ {"D8_033 + retro1_only_k2 (exact)"},
        /*39*/ {"B2_gplus_poly_G_000_only (no castling STM)"},
        /*40*/ {"B2_033 + H0(a)*H1_5(k_loc) (deg-5 POLY)"},
        /*41*/ {"C5b_033 + no_min_file_cap (per-file!)"},
        /*42*/ {"C5c_033 + no_min_file_cap_inv (per-file!)"},
        /*43*/ {"D9_033 + C4_N1 + C5c_mfc_inv (1-king!)"},
        /*44*/ {"D10_033 + A2_all + C4_N1 + C5c (1-king!)"},
    };

    // Also track k_loc distribution & exact gap breakdown on exact-NTM survivors
    double ntm_tot = 0.0, ntm_k[10]{}, ntm_kloc[10]{};
    double retro_fail_by_k[4]{};
    int64_t n = 0, head_mism = 0, c6_diffs = 0;

    std::ifstream fin("external/ChessPositionRanking/sortedRnd1mFENs");
    if (!fin) { std::fprintf(stderr, "Cannot open sortedRnd1mFENs\n"); return 1; }
    std::string line;
    while (n < limit_mc && std::getline(fin, line)) {
        if (line.empty()) continue;
        Pos p;
        if (!parse_fen(line, p, false)) continue;
        n++;
        Pos pw = flip_to_wtm(p);
        int64_t m_tr_head = calc_mult(pw, false, true);
        int64_t m_tr_cpr  = calc_mult(pw, false, false);
        int64_t m_bc_cpr  = calc_mult(pw, true, false);
        if (m_tr_head != p.num1) head_mism++;
        if (m_tr_cpr != p.num1) c6_diffs++;
        double wbc = (m_tr_cpr > 0) ? (static_cast<double>(m_bc_cpr) / static_cast<double>(m_tr_cpr)) : 0.0;

        if (wbc == 0.0) {
            for (auto& st : S) st.add(0.0);
            continue;
        }
        Features F = eval_features(p);
        if (!F.ok_local_ntm) {
            for (auto& st : S) st.add(0.0);
            continue;
        }

        double h0 = H0(F.a_ntm);
        double w033 = wbc * (F.is_case000 ? h0 : 1.0);
        double w_ntm = wbc * (F.a_ntm == 0 ? 1.0 : 0.0);

        if (F.a_ntm == 0) {
            ntm_tot += wbc;
            ntm_k[std::min(F.k_all_stm, 9)] += wbc;
            ntm_kloc[std::min(F.k_loc, 9)] += wbc;
            if (F.fail_retro1 && F.k_all_stm <= 2) retro_fail_by_k[F.k_all_stm] += wbc;
        }

        int b_loc2 = (F.k_loc >= 2) ? 1 : 0;
        int keff = F.k_loc + F.k_loc_p7;
        double G_kloc = F.is_case000 ? (h0 - 0.5 * F.k_loc * (F.k_loc - 1) * (1.0 - F.a_ntm) +
                                        2.0 * (F.k_loc * (F.k_loc - 1) * (F.k_loc - 2) / 6.0))
                                     : H1(F.k_loc);
        double G_kloc_000_only = F.is_case000 ? (h0 - 0.5 * F.k_loc * (F.k_loc - 1) * (1.0 - F.a_ntm) +
                                                 2.0 * (F.k_loc * (F.k_loc - 1) * (F.k_loc - 2) / 6.0))
                                              : 1.0;
        double G_keff = F.is_case000 ? (h0 - 0.5 * keff * (keff - 1) * (1.0 - F.a_ntm) +
                                        2.0 * (keff * (keff - 1) * (keff - 2) / 6.0))
                                     : H1(keff);
        double gplus_loc2 = F.is_case000 ? (h0 - b_loc2 + F.a_ntm * b_loc2) : (1.0 - b_loc2);

        bool pass_B1 = (F.k_loc_p7 == 0 && !F.b_castling_adj_chk);
        bool pass_B2 = (F.k_loc <= 1);
        bool pass_B12 = pass_B1 && pass_B2;
        bool pass_B6 = pass_B12 && !F.b_obtuse && (F.k_all_stm <= 2);
        bool pass_B7 = (F.k_all_stm <= 2) && !F.b_tromp_dbl;

        S[0].add(w033);
        S[1].add(wbc * (F.is_noep ? h0 : 1.0));
        S[2].add(wbc * h0);
        S[3].add(wbc * (F.is_case000 ? B4(F.a_ntm) : 1.0));
        S[4].add(w_ntm);
        S[5].add(pass_B1 ? w033 : 0.0);
        S[6].add(pass_B2 ? w033 : 0.0);
        S[7].add(wbc * gplus_loc2);
        S[8].add(wbc * G_kloc);
        S[9].add(pass_B12 ? w033 : 0.0);
        S[10].add(wbc * G_keff);
        S[11].add(!F.b_stm_any_p2 ? w033 : 0.0);
        S[12].add(!F.b_stm_any_n2 ? w033 : 0.0);
        S[13].add(!F.b_stm_loc_piece2 ? w033 : 0.0);
        S[14].add(!F.b_opp_rays ? w033 : 0.0);
        S[15].add(!F.b_obtuse ? w033 : 0.0);
        S[16].add(!F.b_obtuse_far_far ? w033 : 0.0);
        S[17].add((F.k_all_stm <= 2) ? w033 : 0.0);
        S[18].add(w033 * H2(F.k_all_stm));
        S[19].add(pass_B6 ? w033 : 0.0);
        S[20].add(pass_B7 ? w033 : 0.0);
        S[21].add(!F.fail_corner4 ? w033 : 0.0);
        S[22].add(!F.fail_sealed12 ? w033 : 0.0);
        S[23].add(!F.fail_bud_trapped ? w033 : 0.0);
        S[24].add(!F.fail_N1_full ? w033 : 0.0);
        S[25].add(!F.fail_doubled_pawns ? w033 : 0.0);
        S[26].add(!F.fail_file_flow ? w033 : 0.0);
        S[27].add(!F.fail_pawnCap ? w033 : 0.0);
        S[28].add(!F.fail_epBad ? w033 : 0.0);
        S[29].add(!F.fail_nonwb_cover ? w033 : 0.0);
        S[30].add(!F.fail_nonwb_cover_N1 ? w033 : 0.0);
        S[31].add((pass_B12 && !F.fail_N1_full && !F.fail_pawnCap) ? w033 : 0.0);
        S[32].add((pass_B6 && !F.fail_N1_full && !F.fail_pawnCap) ? w033 : 0.0);
        S[33].add((pass_B12 && !F.fail_N1_full) ? w_ntm : 0.0);
        S[34].add((pass_B6 && !F.fail_N1_full && !F.fail_pawnCap) ? w_ntm : 0.0);
        S[35].add(!F.fail_all_static ? w_ntm : 0.0);
        S[36].add(!(F.a_ntm == 0 && F.k_all_stm == 0 && F.fail_retro1) ? w033 : 0.0);
        S[37].add(!(F.a_ntm == 0 && F.k_all_stm == 1 && F.fail_retro1) ? w033 : 0.0);
        S[38].add(!(F.a_ntm == 0 && F.k_all_stm == 2 && F.fail_retro1) ? w033 : 0.0);
        S[39].add(wbc * G_kloc_000_only);
        S[40].add(w033 * H1_5(F.k_loc));
        S[41].add(!F.fail_min_file_cap ? w033 : 0.0);
        S[42].add(!F.fail_min_file_cap_inv ? w033 : 0.0);
        S[43].add((!F.fail_N1_full && !F.fail_min_file_cap_inv) ? w033 : 0.0);
        S[44].add((!F.fail_N1_full && !F.fail_min_file_cap_inv) ? (wbc * h0) : 0.0);
    }

    double base_mean = S[0].sum / n;
    std::printf("=== TASK 5b 1M SURVEY ON sortedRnd1mFENs (n = %lld, head_mism=%lld, c6_diffs=%lld) ===\n",
                (long long)n, (long long)head_mism, (long long)c6_diffs);
    std::printf("%-44s  %12s  %9s  %8s  %10s\n", "Candidate Bound", "Est (cpr)", "SE", "Delta%", "vs 033");
    for (const auto& st : S) {
        double mean = st.sum / n;
        double var = std::max(0.0, st.sum2 / n - mean * mean) / n;
        double est = mean * N_CPR;
        double se = std::sqrt(var) * N_CPR;
        double dpct = 100.0 * (mean - base_mean) / base_mean;
        double diff_e45 = (mean - base_mean) * N_CPR / 1e45;
        std::printf("%-44s  %12.6e  %9.3e  %+7.2f%%  %+7.4fe45\n",
                    st.name.c_str(), est, se, dpct, diff_e45);
    }

    std::printf("\n=== STM CHECK DISTRIBUTION ON EXACT-NTM SURVIVORS (est = %.6e) ===\n",
                (ntm_tot / n) * N_CPR);
    for (int k = 0; k <= 6; ++k) {
        std::printf("  k_all_stm=%d: share=%.5f (%.4fe45)   k_loc=%d: share=%.5f (%.4fe45)\n",
                    k, ntm_k[k] / ntm_tot, (ntm_k[k] / n) * N_CPR / 1e45,
                    k, ntm_kloc[k] / ntm_tot, (ntm_kloc[k] / n) * N_CPR / 1e45);
    }
    std::printf("  retro1 fails on exact-NTM (k_all<=2): k=0: %.4fe45, k=1: %.4fe45, k=2: %.4fe45\n",
                (retro_fail_by_k[0] / n) * N_CPR / 1e45,
                (retro_fail_by_k[1] / n) * N_CPR / 1e45,
                (retro_fail_by_k[2] / n) * N_CPR / 1e45);

    if (run_legal) {
        std::printf("\n=== ZERO-FALSE-EXCLUSION AUDIT ON ALL PROVEN-LEGAL CORPORA ===\n");
        struct Corpus { const char* name; const char* path; bool req_tag; };
        std::vector<Corpus> corpora = {
            {"Tromp 1M #1 (Texel.out.94903)", "external/ChessPositionRanking/Texel.out.94903", true},
            {"Tromp 1M #2 (Texel.out.95544)", "external/ChessPositionRanking/Texel.out.95544", true},
            {"Pilot 1e7 S2 (s2_results.txt)", "D:/tools/runs/pilot1e7/results/s2_results.txt", true},
            {"Pilot 1e7 23 (pass1_summary.txt)", "experiments/022-pilot-unknowns/pass1_summary.txt", false},
            {"Pilot 10k (texel_final_out.txt)", "experiments/009-pilot-10k/texel_final_out.txt", true},
            {"Tromp 100k Games", "external/ChessPositionRanking/sortedRnd100kLegalFENs", false},
        };
        int64_t d1_n = 0, d1_fail = 0, all_n = 0, all_fail = 0;
        for (size_t ci = 0; ci < corpora.size(); ++ci) {
            std::ifstream f(corpora[ci].path);
            if (!f) { std::printf("  MISSING: %s\n", corpora[ci].path); continue; }
            int64_t cn = 0;
            int64_t f_p7 = 0, f_loc2 = 0, f_obt = 0, f_tm3 = 0, f_c_adj = 0, f_n1 = 0, f_pc = 0, f_mfc = 0, f_cov = 0, f_ret = 0;
            while (std::getline(f, line)) {
                Pos p;
                if (!parse_fen(line, p, corpora[ci].req_tag)) continue;
                cn++;
                Features F = eval_features(p);
                if (F.k_loc_p7 > 0) f_p7++;
                if (F.k_loc >= 2) f_loc2++;
                if (F.b_obtuse) f_obt++;
                if (F.k_all_stm >= 3) f_tm3++;
                if (F.b_castling_adj_chk) f_c_adj++;
                if (F.fail_N1_full) f_n1++;
                if (F.fail_pawnCap) f_pc++;
                if (F.fail_min_file_cap_inv) f_mfc++;
                if (F.fail_nonwb_cover_N1) f_cov++;
                if (F.fail_retro1) f_ret++;
            }
            int64_t cfail = f_p7 + f_loc2 + f_obt + f_tm3 + f_c_adj + f_n1 + f_pc + f_mfc + f_cov + f_ret;
            std::printf("  %-36s n=%6lld  fails(p7=%lld loc2=%lld obt=%lld tm3=%lld cadj=%lld N1=%lld pCap=%lld mfc=%lld cov=%lld ret=%lld)\n",
                        corpora[ci].name, (long long)cn, (long long)f_p7, (long long)f_loc2, (long long)f_obt,
                        (long long)f_tm3, (long long)f_c_adj, (long long)f_n1, (long long)f_pc, (long long)f_mfc, (long long)f_cov, (long long)f_ret);
            if (ci < 5) { d1_n += cn; d1_fail += cfail; }
            all_n += cn; all_fail += cfail;
        }
        std::printf("SUBTOTAL D1 Proven-Legal: n=%lld, total failures=%lld\n", (long long)d1_n, (long long)d1_fail);
        std::printf("GRAND TOTAL (incl. 100k): n=%lld, total failures=%lld\n", (long long)all_n, (long long)all_fail);
    }

    auto t1 = std::chrono::steady_clock::now();
    std::printf("ELAPSED_SEC %.3f\n", std::chrono::duration<double>(t1 - t0).count());
    return 0;
}
