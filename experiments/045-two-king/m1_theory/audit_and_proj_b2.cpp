// Milestone 1 Legal-Corpus Audit & 1,000,000-Draw Tromp HT Projection for Rule B2 / Set R_3
// Experiment: experiments/045-two-king/m1_theory/audit_and_proj_b2.cpp
//
// Part 1: Sweeps ALL 9 known-legal corpora from Experiment 044 (216,271+ legal positions:
//         Tromp 1M #1 & #2, pilot1e7 s2 legals, 022 pass1, pilot10k, 010 newly solved,
//         deltaU 89 C6-EP legals, Tromp 100kLegalFENs, 003 edge proof games), verifying
//         0 false exclusions across R_BC, R_0, R_0A, R_1, R_2, R_0B, R_0AB, R_1B, R_3
//         (plus all32 variants and flip-invariance of k_loc).
// Part 2: Full 1,000,000-draw Tromp Horvitz-Thompson unbiased projection (sortedRnd1mFENs)
//         computing HT estimates + SE for R_0, R_0A, R_1, R_2 (cross-checked against exact 044),
//         R_0B, R_0AB, R_1B, R_3 (all 32, case 000, other 31, case000-only B2, all32-rays),
//         representative s_k slices (a1, d4, and L-R pooled {a1,h1}, {d4,e4}), and exact
//         k_loc distribution inside R_2.
//
// Zero contact with big9e8 or 018-big-run. Built strictly out-of-tree under D:\tools\builds\twoking045\.

#define NOMINMAX
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }
static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }

struct Pos {
    char b[64];
    bool wtm = true;
    int cstl = 0;  // bit0=K, bit1=Q, bit2=k, bit3=q
    int ep_f = -1;
    int ep_r = -1;
};

static char swap_case(char ch) {
    if (ch >= 'A' && ch <= 'Z') return char(ch - 'A' + 'a');
    if (ch >= 'a' && ch <= 'z') return char(ch - 'a' + 'A');
    return ch;
}

static bool parse_fen(const std::string& s, Pos& p) {
    std::istringstream iss(s);
    std::string board, stm, cstl, ep;
    if (!(iss >> board >> stm >> cstl >> ep)) return false;
    if (stm != "w" && stm != "b") return false;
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
            if (r < 1 || r > 8 || f < 0 || f > 7) return false;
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
            else return false;
        }
    }
    if (ep == "-") {
        p.ep_f = -1;
        p.ep_r = -1;
    } else {
        if (ep.size() != 2 || ep[0] < 'a' || ep[0] > 'h' || (ep[1] != '3' && ep[1] != '6')) return false;
        p.ep_f = ep[0] - 'a';
        p.ep_r = ep[1] - '0';
    }
    return true;
}

static Pos flip_to_wtm(const Pos& p) {
    if (p.wtm) return p;
    Pos q;
    q.wtm = true;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r)
            q.b[sq_of(f, 9 - r)] = swap_case(p.b[sq_of(f, r)]);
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

// Direct k_loc on raw (WTM or BTM) position per SPEC_R3.md §3.2
static int compute_k_loc_raw(const Pos& p) {
    char king_ch = p.wtm ? 'K' : 'k';
    char e_p = p.wtm ? 'p' : 'P';
    char e_n = p.wtm ? 'n' : 'N';
    char e_b = p.wtm ? 'b' : 'B';
    char e_r = p.wtm ? 'r' : 'R';
    char e_q = p.wtm ? 'q' : 'Q';
    int pawn_dr = p.wtm ? +1 : -1;

    int kf = -1, kr = -1;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r)
            if (p.b[sq_of(f, r)] == king_ch) { kf = f; kr = r; }
    if (kf < 0) return -1;

    int kloc = 0;
    static const int ORTH[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
    for (int i = 0; i < 4; ++i) {
        int nf = kf + ORTH[i][0], nr = kr + ORTH[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8) {
            char ch = p.b[sq_of(nf, nr)];
            if (ch == e_q || ch == e_r) kloc++;
        }
    }
    static const int DIAG[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};
    for (int i = 0; i < 4; ++i) {
        int nf = kf + DIAG[i][0], nr = kr + DIAG[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8) {
            char ch = p.b[sq_of(nf, nr)];
            if (ch == e_q || ch == e_b) kloc++;
            else if (ch == e_p && DIAG[i][1] == pawn_dr && nr >= 2 && nr <= 7) kloc++;
        }
    }
    static const int KND[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (int i = 0; i < 8; ++i) {
        int nf = kf + KND[i][0], nr = kr + KND[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8) {
            if (p.b[sq_of(nf, nr)] == e_n) kloc++;
        }
    }
    return kloc;
}

static constexpr uint8_t ROLE_MASKS[7] = {30, 25, 10, 20, 8, 16, 0};

static uint8_t classify_col_idx(const char* col, int len) {
    if (len == 0) return 0;
    if (len == 1) return (col[0] == 'W') ? 2 : 3;
    if (len == 2) {
        if (col[0] == 'W' && col[1] == 'B') return 1;
        if (col[0] == 'W' && col[1] == 'W') return 4;
        if (col[0] == 'B' && col[1] == 'B') return 5;
        return 6;
    }
    if (len == 3) {
        if (col[0] == 'W' && col[1] == 'W' && col[2] == 'B') return 4;
        if (col[0] == 'W' && col[1] == 'B' && col[2] == 'W') return 4;
        if (col[0] == 'W' && col[1] == 'B' && col[2] == 'B') return 5;
        if (col[0] == 'B' && col[1] == 'W' && col[2] == 'B') return 5;
        return 6;
    }
    return 6;
}

static int compute_mode_a_mink(const Pos& p) {
    uint8_t role[8];
    for (int f = 0; f < 8; ++f) {
        char col[6];
        int len = 0;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.b[sq_of(f, r)];
            if (ch == 'P') col[len++] = 'W';
            else if (ch == 'p') col[len++] = 'B';
        }
        role[f] = ROLE_MASKS[classify_col_idx(col, len)];
    }
    int dp[9];
    for (int i = 0; i <= 8; ++i) dp[i] = 99;
    dp[0] = 0;
    for (int L = 0; L < 8; ++L) {
        if (role[L] & 1) dp[L + 1] = std::min(dp[L + 1], dp[L]);
        if (role[L] & 6) dp[L + 1] = std::min(dp[L + 1], dp[L] + 1);
        if (L + 1 < 8) {
            bool k1b = ((role[L] & 4) && (role[L + 1] & 8)) || ((role[L + 1] & 4) && (role[L] & 8));
            bool k1w = ((role[L] & 2) && (role[L + 1] & 16)) || ((role[L + 1] & 2) && (role[L] & 16));
            if (k1b || k1w) dp[L + 2] = std::min(dp[L + 2], dp[L] + 1);
        }
        for (int R = L + 1; R < 8; ++R) {
            int len = R - L + 1;
            dp[R + 1] = std::min(dp[R + 1], dp[L] + (len == 2 ? 2 : (len - 1)));
        }
    }
    return dp[8];
}

// Compute Tromp cpr multiplicity (for HT 1/m_cpr on sortedRnd1mFENs)
static int64_t calc_tromp_cpr_mult(const Pos& p) {
    int wK = 0, bK = 0;
    int wP = 0, wQ = 0, wR = 0, wB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bN = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.b[sq_of(f, r)];
            if ((r == 1 || r == 8) && (ch == 'P' || ch == 'p')) return 0;
            switch (ch) {
                case 'K': wK++; break;
                case 'k': bK++; break;
                case 'P': wP++; break;
                case 'Q': wQ++; break;
                case 'R': wR++; break;
                case 'B': wB++; break;
                case 'N': wN++; break;
                case 'p': bP++; break;
                case 'q': bQ++; break;
                case 'r': bR++; break;
                case 'b': bB++; break;
                case 'n': bN++; break;
                default: break;
            }
        }
    }
    if (wK != 1 || bK != 1) return 0;
    if ((p.cstl & 3) && p.b[sq_of(4, 1)] != 'K') return 0;
    if ((p.cstl & 1) && p.b[sq_of(7, 1)] != 'R') return 0;
    if ((p.cstl & 2) && p.b[sq_of(0, 1)] != 'R') return 0;
    if ((p.cstl & 12) && p.b[sq_of(4, 8)] != 'k') return 0;
    if ((p.cstl & 4) && p.b[sq_of(7, 8)] != 'r') return 0;
    if ((p.cstl & 8) && p.b[sq_of(0, 8)] != 'r') return 0;

    int fixp = (p.ep_f >= 0) ? 1 : 0;
    if (fixp) {
        if (p.ep_r != 6) return 0;
        if (p.b[sq_of(p.ep_f, 5)] != 'p') return 0;
        if (p.b[sq_of(p.ep_f, 6)] != '.' || p.b[sq_of(p.ep_f, 7)] != '.') return 0;
    }

    int wTot = 1 + wP + wQ + wR + wB + wN;
    int bTot = 1 + bP + bQ + bR + bB + bN;
    if (wTot > 16 || bTot > 16) return 0;
    int caps = 32 - wTot - bTot;
    int Wp = std::max(wQ - 1, 0) + std::max(wR - 2, 0) + std::max(wN - 2, 0) + std::max(wB - 2, 0);
    int Bp = std::max(bQ - 1, 0) + std::max(bR - 2, 0) + std::max(bN - 2, 0) + std::max(bB - 2, 0);
    if (wP < fixp || bP < fixp) return 0;
    if (wP + Wp > 8 || bP + Bp > 8) return 0;
    int maxuwp = (8 - bP - Bp) + caps - Wp;
    int maxubp = (8 - wP - Wp) + caps - Bp;
    if (maxuwp < 0 || maxubp < 0) return 0;
    int minopp = std::max(0, wP - maxuwp);

    int pair_cnt[8]{};
    for (int f = 0; f < 8; ++f) {
        char prev = 0;
        int cnt = 0;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.b[sq_of(f, r)];
            if (ch == 'P' || ch == 'p') {
                if (prev == 'P' && ch == 'p') cnt++;
                prev = ch;
            }
        }
        pair_cnt[f] = cnt;
    }

    auto sum_prod = [&](int wf, int bf) -> int64_t {
        int fc[8];
        for (int f = 0; f < 8; ++f) {
            if (fixp && f == wf) {
                char prev = 0;
                int prev_r = 0, c = 0;
                for (int r = 2; r <= 7; ++r) {
                    char ch = p.b[sq_of(f, r)];
                    if (ch == 'P' || ch == 'p') {
                        if (prev == 'P' && ch == 'p' && prev_r == 5) c++;
                        prev = ch;
                        prev_r = r;
                    }
                }
                fc[f] = c;
            } else if (fixp && f == bf) {
                char prev = 0;
                int c = 0;
                for (int r = 2; r <= 7; ++r) {
                    char ch = p.b[sq_of(f, r)];
                    if (ch == 'P' || ch == 'p') {
                        if (prev == 'P' && ch == 'p' && r == 5) c++;
                        prev = ch;
                    }
                }
                fc[f] = c;
            } else {
                fc[f] = pair_cnt[f];
            }
        }
        int64_t dp[9]{};
        dp[0] = 1;
        for (int f = 0; f < 8; ++f)
            for (int k = std::min(f + 1, minopp); k >= 1; --k)
                dp[k] += dp[k - 1] * fc[f];
        return dp[minopp];
    };

    if (!fixp) return sum_prod(-1, -1);
    int bf = p.ep_f;
    int64_t tot = 0;
    if (bf > 0 && p.b[sq_of(bf - 1, 5)] == 'P') tot += sum_prod(bf - 1, bf);
    if (bf < 7 && p.b[sq_of(bf + 1, 5)] == 'P') tot += sum_prod(bf + 1, bf);
    return tot;
}

struct EvalRes {
    bool in_R_BC = false;
    bool in_R_0 = false;
    bool in_R_0A = false;
    bool in_R_1 = false;
    bool in_R_2 = false;
    bool in_R_0B = false;
    bool in_R_0AB = false;
    bool in_R_1B = false;
    bool in_R_3 = false;
    bool in_R_1B_all32 = false;
    bool in_R_3_all32 = false;
    bool is_case000 = false;
    bool flip_ok = true;
    int k_loc = -1;
    int k_fix = 0;
    int k_far = 0;
    int sk_sq = -1;  // WTM black king square 0..63
    int sK_sq = -1;  // WTM white king square 0..63
};

static EvalRes eval_spec_r3(const Pos& raw) {
    Pos p = flip_to_wtm(raw);
    EvalRes res;
    res.is_case000 = (p.cstl == 0 && p.ep_f < 0);

    int wK = 0, bK = 0, wKf = -1, wKr = -1, bKf = -1, bKr = -1;
    int wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.b[sq_of(f, r)];
            if ((r == 1 || r == 8) && (ch == 'P' || ch == 'p')) return res;
            bool lt = is_light_fr(f, r);
            switch (ch) {
                case 'K': wK++; wKf = f; wKr = r; break;
                case 'k': bK++; bKf = f; bKr = r; break;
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
    if (wK != 1 || bK != 1) return res;
    res.sk_sq = sq_of(bKf, bKr);
    res.sK_sq = sq_of(wKf, wKr);

    // Check flip invariance of k_loc directly on raw vs flipped WTM
    int kloc_raw = compute_k_loc_raw(raw);
    int kloc_wtm = compute_k_loc_raw(p);
    res.flip_ok = (kloc_raw == kloc_wtm);
    res.k_loc = kloc_wtm;

    // k_fix per SPEC_R3.md §4.2
    int kfix = 0;
    if ((p.cstl & 4) && ((wKf == 6 && wKr == 8) || (wKf == 7 && wKr == 7))) kfix++;
    if ((p.cstl & 8) && ((wKf == 1 && wKr == 8) || (wKf == 0 && wKr == 7))) kfix++;
    if (p.ep_f >= 0 && wKr == 4 && (wKf == p.ep_f - 1 || wKf == p.ep_f + 1)) kfix++;
    res.k_fix = kfix;

    if ((p.cstl & 3) && p.b[sq_of(4, 1)] != 'K') return res;
    if ((p.cstl & 1) && p.b[sq_of(7, 1)] != 'R') return res;
    if ((p.cstl & 2) && p.b[sq_of(0, 1)] != 'R') return res;
    if ((p.cstl & 12) && p.b[sq_of(4, 8)] != 'k') return res;
    if ((p.cstl & 4) && p.b[sq_of(7, 8)] != 'r') return res;
    if ((p.cstl & 8) && p.b[sq_of(0, 8)] != 'r') return res;

    if (p.ep_f >= 0) {
        if (p.ep_r != 6) return res;
        if (p.b[sq_of(p.ep_f, 5)] != 'p') return res;
        if (p.b[sq_of(p.ep_f, 6)] != '.' || p.b[sq_of(p.ep_f, 7)] != '.') return res;
        bool has_cap = (p.ep_f > 0 && p.b[sq_of(p.ep_f - 1, 5)] == 'P') ||
                       (p.ep_f < 7 && p.b[sq_of(p.ep_f + 1, 5)] == 'P');
        if (!has_cap) return res;
    }

    int wTot = 1 + wP + wQ + wR + wB + wN;
    int bTot = 1 + bP + bQ + bR + bB + bN;
    if (wTot > 16 || bTot > 16) return res;
    int caps = 32 - wTot - bTot;
    int Wp = std::max(wQ - 1, 0) + std::max(wR - 2, 0) + std::max(wN - 2, 0) +
             std::max(wLB - 1, 0) + std::max(wDB - 1, 0);
    int Bp = std::max(bQ - 1, 0) + std::max(bR - 2, 0) + std::max(bN - 2, 0) +
             std::max(bLB - 1, 0) + std::max(bDB - 1, 0);
    if (wP + Wp > 8 || bP + Bp > 8) return res;
    if ((8 - bP - Bp) + caps - Wp < 0 || (8 - wP - Wp) + caps - Bp < 0) return res;
    int minopp = std::max(0, (wP + Wp) + (bP + Bp) - 8 - caps);

    int opp_files = 0;
    for (int f = 0; f < 8; ++f) {
        bool seen_w = false, has_opp = false;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.b[sq_of(f, r)];
            if (ch == 'P') seen_w = true;
            else if (ch == 'p' && seen_w) { has_opp = true; break; }
        }
        if (has_opp) opp_files++;
    }
    if (opp_files < minopp) return res;
    res.in_R_BC = true;

    // Local NTM legality on black king (bKf, bKr)
    if (std::max(std::abs(wKf - bKf), std::abs(wKr - bKr)) <= 1) return res;
    if (bKr - 1 >= 2) {
        if (bKf - 1 >= 0 && p.b[sq_of(bKf - 1, bKr - 1)] == 'P') return res;
        if (bKf + 1 <= 7 && p.b[sq_of(bKf + 1, bKr - 1)] == 'P') return res;
    }
    static const int KND[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (int i = 0; i < 8; ++i) {
        int nf = bKf + KND[i][0], nr = bKr + KND[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8 && p.b[sq_of(nf, nr)] == 'N') return res;
    }
    static const int DIRS[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
    for (int d = 0; d < 8; ++d) {
        int nf = bKf + DIRS[d][0], nr = bKr + DIRS[d][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8) {
            char ch = p.b[sq_of(nf, nr)];
            if (d < 4 && (ch == 'Q' || ch == 'R')) return res;
            if (d >= 4 && (ch == 'Q' || ch == 'B')) return res;
        }
    }
    res.in_R_0 = true;

    bool pass_modea = (compute_mode_a_mink(p) <= caps);
    res.in_R_0A = pass_modea;

    int kfar = 0;
    for (int d = 0; d < 8; ++d) {
        for (int step = 1; step <= 7; ++step) {
            int nf = bKf + step * DIRS[d][0];
            int nr = bKr + step * DIRS[d][1];
            if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
            char ch = p.b[sq_of(nf, nr)];
            if (ch != '.') {
                if (step >= 2) {
                    if (d < 4 && (ch == 'Q' || ch == 'R')) kfar++;
                    if (d >= 4 && (ch == 'Q' || ch == 'B')) kfar++;
                }
                break;
            }
        }
    }
    res.k_far = kfar;
    res.in_R_1 = (!res.is_case000 || kfar == 0);
    res.in_R_2 = res.in_R_1 && pass_modea;

    bool pass_b2 = (res.k_loc <= 1);
    res.in_R_0B = res.in_R_0 && pass_b2;
    res.in_R_0AB = res.in_R_0A && pass_b2;
    res.in_R_1B = res.in_R_1 && pass_b2;
    res.in_R_3 = res.in_R_2 && pass_b2;
    res.in_R_1B_all32 = (kfar == 0) && pass_b2;
    res.in_R_3_all32 = (kfar == 0) && pass_modea && pass_b2;
    return res;
}

struct CorpusStats {
    int64_t total = 0;
    int64_t fail_r2 = 0, fail_r0b = 0, fail_r0ab = 0, fail_r1b = 0, fail_r3 = 0;
    int64_t fail_r1b_all32 = 0, fail_r3_all32 = 0;
    int64_t kloc0 = 0, kloc1 = 0, kloc2p = 0, kfix1 = 0;
    int64_t flip_err = 0, parse_err = 0;
};

static void audit_fen_list(const std::string& label, const std::vector<std::string>& fens,
                           CorpusStats& tot_all) {
    CorpusStats st;
    for (const auto& fen : fens) {
        Pos p;
        if (!parse_fen(fen, p)) {
            st.parse_err++;
            continue;
        }
        st.total++;
        EvalRes er = eval_spec_r3(p);
        if (!er.flip_ok) st.flip_err++;
        if (er.k_loc == 0) st.kloc0++;
        else if (er.k_loc == 1) st.kloc1++;
        else st.kloc2p++;
        if (er.k_fix >= 1) st.kfix1++;

        if (!er.in_R_2) st.fail_r2++;
        if (!er.in_R_0B) st.fail_r0b++;
        if (!er.in_R_0AB) st.fail_r0ab++;
        if (!er.in_R_1B) st.fail_r1b++;
        if (!er.in_R_3) {
            st.fail_r3++;
            if (st.fail_r3 <= 5)
                std::printf("  [FALSE_EXCL] %s: %s (R2=%d kloc=%d kfix=%d kfar=%d)\n",
                            label.c_str(), fen.c_str(), er.in_R_2, er.k_loc, er.k_fix, er.k_far);
        }
        if (!er.in_R_1B_all32) st.fail_r1b_all32++;
        if (!er.in_R_3_all32) st.fail_r3_all32++;
    }
    std::printf("CORPUS %-26s N=%7lld | fail: R2=%lld R0B=%lld R0AB=%lld R1B=%lld R3=%lld (all32: R1B=%lld R3=%lld) | kloc(0/1/2+)=%lld/%lld/%lld kfix1=%lld flip_err=%lld\n",
                label.c_str(), (long long)st.total,
                (long long)st.fail_r2, (long long)st.fail_r0b, (long long)st.fail_r0ab,
                (long long)st.fail_r1b, (long long)st.fail_r3,
                (long long)st.fail_r1b_all32, (long long)st.fail_r3_all32,
                (long long)st.kloc0, (long long)st.kloc1, (long long)st.kloc2p,
                (long long)st.kfix1, (long long)st.flip_err);

    tot_all.total += st.total;
    tot_all.fail_r2 += st.fail_r2;
    tot_all.fail_r0b += st.fail_r0b;
    tot_all.fail_r0ab += st.fail_r0ab;
    tot_all.fail_r1b += st.fail_r1b;
    tot_all.fail_r3 += st.fail_r3;
    tot_all.fail_r1b_all32 += st.fail_r1b_all32;
    tot_all.fail_r3_all32 += st.fail_r3_all32;
    tot_all.kloc0 += st.kloc0;
    tot_all.kloc1 += st.kloc1;
    tot_all.kloc2p += st.kloc2p;
    tot_all.kfix1 += st.kfix1;
    tot_all.flip_err += st.flip_err;
    tot_all.parse_err += st.parse_err;
}

static std::vector<std::string> load_texel_legals(const std::string& path) {
    std::ifstream in(path);
    if (!in) {
        std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str());
        std::exit(2);
    }
    std::vector<std::string> res;
    std::string line;
    while (std::getline(in, line)) {
        if (line.find(" legal:") != std::string::npos) {
            auto bar = line.find(" | ");
            if (bar != std::string::npos) res.push_back(line.substr(bar + 3));
            else res.push_back(line);
        }
    }
    return res;
}

static std::vector<std::string> load_plain_fens(const std::string& path) {
    std::ifstream in(path);
    if (!in) {
        std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str());
        std::exit(2);
    }
    std::vector<std::string> res;
    std::string line;
    while (std::getline(in, line)) {
        if (line.size() > 10) res.push_back(line);
    }
    return res;
}

static std::vector<std::string> load_json_fens(const std::string& path) {
    std::ifstream in(path);
    if (!in) {
        std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str());
        std::exit(2);
    }
    std::vector<std::string> res;
    std::string line;
    while (std::getline(in, line)) {
        auto pos = line.find("\"fen\":");
        if (pos == std::string::npos) continue;
        auto q1 = line.find('"', pos + 6);
        if (q1 == std::string::npos) continue;
        auto q2 = line.find('"', q1 + 1);
        if (q2 == std::string::npos) continue;
        res.push_back(line.substr(q1 + 1, q2 - q1 - 1));
    }
    return res;
}

struct HTAcc {
    std::string name;
    double scale = 1.0;  // 1.0 for full 2*WTM, 0.5 for WTM single-sq, 0.25 for L-R pooled 2-sq WTM
    double ref = -1.0;   // exact 044 reference if known
    double sum = 0.0;
    double sum2 = 0.0;
    int64_t raw_hits = 0;
    void add(double w) {
        if (w != 0.0) {
            raw_hits++;
            sum += w;
            sum2 += w * w;
        }
    }
};

int main() {
    auto t0 = std::chrono::steady_clock::now();
    std::printf("=== PART 1: ZERO-FALSE-EXCLUSION AUDIT ACROSS ALL 9 KNOWN-LEGAL CORPORA ===\n");
    CorpusStats tot_all;

    audit_fen_list("Tromp_1M_1_Texel94903", load_texel_legals("external/ChessPositionRanking/Texel.out.94903"), tot_all);
    audit_fen_list("Tromp_1M_2_Texel95544", load_texel_legals("external/ChessPositionRanking/Texel.out.95544"), tot_all);
    audit_fen_list("pilot1e7_s2_results", load_texel_legals("D:/tools/runs/pilot1e7/results/s2_results.txt"), tot_all);
    audit_fen_list("pilot1e7_022_pass1", load_texel_legals("experiments/022-pilot-unknowns/pass1_summary.txt"), tot_all);
    audit_fen_list("pilot10k_009_final", load_texel_legals("experiments/009-pilot-10k/texel_final_out.txt"), tot_all);
    {
        auto v1 = load_texel_legals("experiments/010-loose-ends/unknowns/round1_seed1_final.txt");
        auto v2 = load_texel_legals("experiments/010-loose-ends/unknowns/round2_seed5_final.txt");
        v1.insert(v1.end(), v2.begin(), v2.end());
        audit_fen_list("pilot10k_010_newly_solved", v1, tot_all);
    }
    audit_fen_list("deltaU_004_C6_EP_legals", load_texel_legals("experiments/004-tromp-ep-bug/delta_10k_texel_out.txt"), tot_all);
    audit_fen_list("Tromp_100k_LegalFENs", load_plain_fens("external/ChessPositionRanking/sortedRnd100kLegalFENs"), tot_all);
    audit_fen_list("003_edge_proof_games", load_json_fens("experiments/003-hypotheses-verification/proof_games.json"), tot_all);

    std::printf("TOTAL  %-26s N=%7lld | fail: R2=%lld R0B=%lld R0AB=%lld R1B=%lld R3=%lld (all32: R1B=%lld R3=%lld) | kloc(0/1/2+)=%lld/%lld/%lld kfix1=%lld flip_err=%lld parse_err=%lld\n\n",
                "ALL_9_CORPORA", (long long)tot_all.total,
                (long long)tot_all.fail_r2, (long long)tot_all.fail_r0b, (long long)tot_all.fail_r0ab,
                (long long)tot_all.fail_r1b, (long long)tot_all.fail_r3,
                (long long)tot_all.fail_r1b_all32, (long long)tot_all.fail_r3_all32,
                (long long)tot_all.kloc0, (long long)tot_all.kloc1, (long long)tot_all.kloc2p,
                (long long)tot_all.kfix1, (long long)tot_all.flip_err, (long long)tot_all.parse_err);

    std::printf("=== PART 2: 1,000,000-DRAW TROMP HT PROJECTION FOR R_0B, R_0AB, R_1B, R_3 (sortedRnd1mFENs) ===\n");
    std::ifstream in1m("external/ChessPositionRanking/sortedRnd1mFENs");
    if (!in1m) {
        std::fprintf(stderr, "ERROR: cannot open external/ChessPositionRanking/sortedRnd1mFENs\n");
        return 2;
    }

    constexpr double U_TROMP = 8.726713169886222032347729969256422370854716254e45;
    std::vector<HTAcc> accs = {
        // 044 baseline cross-checks (full 2*WTM)
        {"R_0_all32",            1.0, 1.9983016509930324e45},
        {"R_0A_all32",           1.0, 1.6343005789810944e45},
        {"R_1_all32",            1.0, 1.2155628754696558e45},
        {"R_2_all32",            1.0, 9.8527721458786205e44},
        // New 045 B2 sets (full 2*WTM, all 32)
        {"R_0B_all32",           1.0, -1.0},
        {"R_0AB_all32",          1.0, -1.0},
        {"R_1B_all32",           1.0, -1.0},
        {"R_3_all32",            1.0, -1.0},
        // case 000 vs other 31 subtotals (full 2*WTM)
        {"R_0B_case000",         1.0, -1.0},
        {"R_0B_other31",         1.0, -1.0},
        {"R_0AB_case000",        1.0, -1.0},
        {"R_0AB_other31",        1.0, -1.0},
        {"R_1B_case000",         1.0, -1.0},
        {"R_1B_other31",         1.0, -1.0},
        {"R_3_case000",          1.0, -1.0},
        {"R_3_other31",          1.0, -1.0},
        {"R_3_000only_comb",     1.0, -1.0},
        {"R_3_all32_rays",       1.0, -1.0},
        // Representative s_k slices on case 000 (WTM, exact 044 refs for R_0/R_1/R_2!)
        {"c000_WTM_a1_R0",       0.5, 2.8462665081954909e43},
        {"c000_WTM_a1_R2",       0.5, 1.5286673519539301e43},
        {"c000_WTM_a1_R0B",      0.5, -1.0},
        {"c000_WTM_a1_R3",       0.5, -1.0},
        {"c000_WTM_a1h1_R2",     0.25, 1.5286673519539301e43},
        {"c000_WTM_a1h1_R0B",    0.25, -1.0},
        {"c000_WTM_a1h1_R0AB",   0.25, -1.0},
        {"c000_WTM_a1h1_R1B",    0.25, -1.0},
        {"c000_WTM_a1h1_R3",     0.25, -1.0},
        {"c000_WTM_d4_R0",       0.5, 1.0474210169350545e43},
        {"c000_WTM_d4_R2",       0.5, 3.7898863325793262e42},
        {"c000_WTM_d4_R0B",      0.5, -1.0},
        {"c000_WTM_d4_R3",       0.5, -1.0},
        {"c000_WTM_d4e4_R2",     0.25, 3.7898863325793262e42},
        {"c000_WTM_d4e4_R0B",    0.25, -1.0},
        {"c000_WTM_d4e4_R0AB",   0.25, -1.0},
        {"c000_WTM_d4e4_R1B",    0.25, -1.0},
        {"c000_WTM_d4e4_R3",     0.25, -1.0},
        // k_loc distribution inside R_2 (full 2*WTM)
        {"R2_kloc_0",            1.0, -1.0},
        {"R2_kloc_1",            1.0, -1.0},
        {"R2_kloc_2",            1.0, -1.0},
        {"R2_kloc_3",            1.0, -1.0},
        {"R2_kloc_4plus",        1.0, -1.0},
        {"R2_removed_by_B2",     1.0, -1.0},
    };

    const int sq_a1 = sq_of(0, 1), sq_h1 = sq_of(7, 1);
    const int sq_d4 = sq_of(3, 4), sq_e4 = sq_of(4, 4);

    int64_t N = 0, bad_m = 0, flip_err_1m = 0;
    std::string line;
    while (std::getline(in1m, line)) {
        if (line.size() < 10) continue;
        Pos raw;
        if (!parse_fen(line, raw)) continue;
        N++;
        Pos p = flip_to_wtm(raw);
        int64_t m_cpr = calc_tromp_cpr_mult(p);
        if (m_cpr <= 0) { bad_m++; continue; }
        double inv_m = 1.0 / double(m_cpr);

        EvalRes er = eval_spec_r3(raw);
        if (!er.flip_ok) flip_err_1m++;

        if (er.in_R_0)   accs[0].add(inv_m);
        if (er.in_R_0A)  accs[1].add(inv_m);
        if (er.in_R_1)   accs[2].add(inv_m);
        if (er.in_R_2)   accs[3].add(inv_m);

        if (er.in_R_0B)  accs[4].add(inv_m);
        if (er.in_R_0AB) accs[5].add(inv_m);
        if (er.in_R_1B)  accs[6].add(inv_m);
        if (er.in_R_3)   accs[7].add(inv_m);

        if (er.is_case000) {
            if (er.in_R_0B)  accs[8].add(inv_m);
            if (er.in_R_0AB) accs[10].add(inv_m);
            if (er.in_R_1B)  accs[12].add(inv_m);
            if (er.in_R_3)   accs[14].add(inv_m);
            if (er.in_R_3)   accs[16].add(inv_m);
        } else {
            if (er.in_R_0B)  accs[9].add(inv_m);
            if (er.in_R_0AB) accs[11].add(inv_m);
            if (er.in_R_1B)  accs[13].add(inv_m);
            if (er.in_R_3)   accs[15].add(inv_m);
            if (er.in_R_2)   accs[16].add(inv_m);
        }
        if (er.in_R_3_all32) accs[17].add(inv_m);

        if (er.is_case000) {
            if (er.sk_sq == sq_a1) {
                if (er.in_R_0)  accs[18].add(inv_m);
                if (er.in_R_2)  accs[19].add(inv_m);
                if (er.in_R_0B) accs[20].add(inv_m);
                if (er.in_R_3)  accs[21].add(inv_m);
            }
            if (er.sk_sq == sq_a1 || er.sk_sq == sq_h1) {
                if (er.in_R_2)   accs[22].add(inv_m);
                if (er.in_R_0B)  accs[23].add(inv_m);
                if (er.in_R_0AB) accs[24].add(inv_m);
                if (er.in_R_1B)  accs[25].add(inv_m);
                if (er.in_R_3)   accs[26].add(inv_m);
            }
            if (er.sk_sq == sq_d4) {
                if (er.in_R_0)  accs[27].add(inv_m);
                if (er.in_R_2)  accs[28].add(inv_m);
                if (er.in_R_0B) accs[29].add(inv_m);
                if (er.in_R_3)  accs[30].add(inv_m);
            }
            if (er.sk_sq == sq_d4 || er.sk_sq == sq_e4) {
                if (er.in_R_2)   accs[31].add(inv_m);
                if (er.in_R_0B)  accs[32].add(inv_m);
                if (er.in_R_0AB) accs[33].add(inv_m);
                if (er.in_R_1B)  accs[34].add(inv_m);
                if (er.in_R_3)   accs[35].add(inv_m);
            }
        }

        if (er.in_R_2) {
            if (er.k_loc == 0) accs[36].add(inv_m);
            else if (er.k_loc == 1) accs[37].add(inv_m);
            else if (er.k_loc == 2) accs[38].add(inv_m);
            else if (er.k_loc == 3) accs[39].add(inv_m);
            else if (er.k_loc >= 4) accs[40].add(inv_m);
            if (er.k_loc >= 2) accs[41].add(inv_m);
        }
    }

    std::printf("N_1M=%lld  bad_m_cpr=%lld  flip_err_1m=%lld\n", (long long)N, (long long)bad_m, (long long)flip_err_1m);
    std::printf("%-22s %9s %15s %12s | %15s %8s %7s\n",
                "SET", "RAW_HITS", "HT_ESTIMATE", "HT_SE", "EXACT_044_REF", "REL_DIFF", "Z_SCORE");
    double est_r2 = 0.0, est_r3 = 0.0, est_rem = 0.0, se_rem = 0.0;
    for (const auto& a : accs) {
        double mean = a.sum / double(N);
        double var = (a.sum2 - a.sum * a.sum / double(N)) / (double(N) * double(N - 1));
        double est = a.scale * U_TROMP * mean;
        double se = a.scale * U_TROMP * std::sqrt(std::max(0.0, var));
        if (a.name == "R_2_all32") est_r2 = est;
        if (a.name == "R_3_all32") est_r3 = est;
        if (a.name == "R2_removed_by_B2") { est_rem = est; se_rem = se; }

        if (a.ref > 0.0) {
            double rel = (est - a.ref) / a.ref * 100.0;
            double z = (se > 0.0) ? (est - a.ref) / se : 0.0;
            std::printf("%-22s %9lld %15.6e %12.4e | %15.6e %+7.3f%% %+6.2f\n",
                        a.name.c_str(), (long long)a.raw_hits, est, se, a.ref, rel, z);
        } else {
            std::printf("%-22s %9lld %15.6e %12.4e | %15s %8s %7s\n",
                        a.name.c_str(), (long long)a.raw_hits, est, se, "-", "-", "-");
        }
    }

    // Ratio-anchored projection onto exact |R_2| = 9.8527721458786205e44
    constexpr double EXACT_R2 = 9.8527721458786205e44;
    double frac_pass = est_r3 / est_r2;
    double frac_cut = est_rem / est_r2;
    double proj_r3_ratio = EXACT_R2 * frac_pass;
    double proj_r3_diff = EXACT_R2 - est_rem;
    constexpr double OSTERLUND = 4.823692e44;
    std::printf("\n=== SUMMARY PROJECTIONS (ESTIMATED FROM 1M TROMP SAMPLE) ===\n");
    std::printf("Direct HT |R_3|            = %.6e\n", est_r3);
    std::printf("B2 cut fraction inside R_2 = -%.4f%%  (removed = %.6e +/- %.4e)\n", frac_cut * 100.0, est_rem, se_rem);
    std::printf("Ratio-anchored |R_3|       = %.6e  (%.4fx Osterlund 4.823692e44)\n", proj_r3_ratio, proj_r3_ratio / OSTERLUND);
    std::printf("Diff-anchored  |R_3|       = %.6e  (%.4fx Osterlund 4.823692e44)\n", proj_r3_diff, proj_r3_diff / OSTERLUND);

    double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("ELAPSED_SEC %.3f\n", el);
    return (tot_all.fail_r3 == 0 && tot_all.flip_err == 0 && tot_all.parse_err == 0 && bad_m == 0 && flip_err_1m == 0) ? 0 : 1;
}
