// Independent Mathematical Verifier (@verifier-math) C++20 Tool for Experiment 045
// Strictly independent clean implementation from SPEC_R3.md (zero shared code with @theorist or @builder).
//
// Part 1: Zero-false-exclusion audit across ALL 10 known-legal corpora (216,321+ FENs)
//         for R_0, R_0A, R_1, R_2, R_0B, R_0AB, R_1B, R_3, R_3_all32_rays, plus raw-vs-flip
//         k_loc invariance and EP branch uniqueness.
// Part 2: Independent 1,000,000-draw Tromp Horvitz-Thompson (sortedRnd1mFENs, 1/m_cpr)
//         validation of 044 baselines and projections + SE for R_0B, R_0AB, R_1B, R_3
//         (all 32, case 000, other 31, s_k = a1/d4/h1/e4, and k_loc distribution inside R_2).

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

struct Board4 {
    char sq[64];     // index = 8*(r-1) + f, f in 0..7, r in 1..8
    bool wtm = true;
    int cstl = 0;    // 1=K, 2=Q, 4=k, 8=q
    int ep_f = -1;
    int ep_r = -1;
};

static inline int idx_fr(int f, int r) { return 8 * (r - 1) + f; }
static inline bool is_light_sq(int f, int r) { return ((f + r) & 1) == 0; }

static inline char flip_case(char c) {
    if (c >= 'A' && c <= 'Z') return char(c - 'A' + 'a');
    if (c >= 'a' && c <= 'z') return char(c - 'a' + 'A');
    return c;
}

static bool parse_fen4(const std::string& line, Board4& out) {
    std::istringstream iss(line);
    std::string b, stm, cstl, ep;
    if (!(iss >> b >> stm >> cstl >> ep)) return false;
    if (stm != "w" && stm != "b") return false;
    std::memset(out.sq, '.', 64);
    int r = 8, f = 0;
    for (char ch : b) {
        if (ch == '/') {
            if (f != 8) return false;
            --r;
            f = 0;
        } else if (ch >= '1' && ch <= '8') {
            f += (ch - '0');
        } else {
            if (r < 1 || r > 8 || f < 0 || f > 7) return false;
            out.sq[idx_fr(f, r)] = ch;
            ++f;
        }
    }
    if (r != 1 || f != 8) return false;
    out.wtm = (stm == "w");
    out.cstl = 0;
    if (cstl != "-") {
        for (char ch : cstl) {
            if (ch == 'K') out.cstl |= 1;
            else if (ch == 'Q') out.cstl |= 2;
            else if (ch == 'k') out.cstl |= 4;
            else if (ch == 'q') out.cstl |= 8;
            else return false;
        }
    }
    if (ep == "-") {
        out.ep_f = -1;
        out.ep_r = -1;
    } else {
        if (ep.size() != 2 || ep[0] < 'a' || ep[0] > 'h' || (ep[1] != '3' && ep[1] != '6')) return false;
        out.ep_f = ep[0] - 'a';
        out.ep_r = ep[1] - '0';
    }
    return true;
}

static Board4 flip_board(const Board4& p) {
    Board4 q;
    q.wtm = !p.wtm;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r)
            q.sq[idx_fr(f, 9 - r)] = flip_case(p.sq[idx_fr(f, r)]);
    q.cstl = ((p.cstl & 3) << 2) | ((p.cstl >> 2) & 3);
    if (p.ep_f >= 0) {
        q.ep_f = p.ep_f;
        q.ep_r = 9 - p.ep_r;
    }
    return q;
}

// Compute k_loc and k_all directly on ANY raw position (WTM or BTM) without flipping first.
static void eval_stm_checks_raw(const Board4& p, int& k_loc_out, int& k_all_out) {
    char myK = p.wtm ? 'K' : 'k';
    char eP  = p.wtm ? 'p' : 'P';
    char eN  = p.wtm ? 'n' : 'N';
    char eB  = p.wtm ? 'b' : 'B';
    char eR  = p.wtm ? 'r' : 'R';
    char eQ  = p.wtm ? 'q' : 'Q';
    int pawn_dr = p.wtm ? +1 : -1;

    int kf = -1, kr = -1;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r)
            if (p.sq[idx_fr(f, r)] == myK) { kf = f; kr = r; }

    k_loc_out = 0;
    k_all_out = 0;
    if (kf < 0) return;

    // 1. Knights (always close-range)
    static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (int i = 0; i < 8; ++i) {
        int nf = kf + KN[i][0], nr = kr + KN[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8 && p.sq[idx_fr(nf, nr)] == eN) {
            k_loc_out++;
            k_all_out++;
        }
    }
    // 2. 8 compass rays (step == 1 is close-range, step >= 2 is distant; pawns live on diag step==1)
    static const int DR[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
    for (int d = 0; d < 8; ++d) {
        for (int step = 1; step <= 7; ++step) {
            int nf = kf + step * DR[d][0];
            int nr = kr + step * DR[d][1];
            if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
            char ch = p.sq[idx_fr(nf, nr)];
            if (ch != '.') {
                bool attacks = false;
                if (d < 4) {
                    if (ch == eQ || ch == eR) attacks = true;
                } else {
                    if (ch == eQ || ch == eB) attacks = true;
                    else if (step == 1 && DR[d][1] == pawn_dr && nr >= 2 && nr <= 7 && ch == eP) attacks = true;
                }
                if (attacks) {
                    k_all_out++;
                    if (step == 1) k_loc_out++;
                }
                break;
            }
        }
    }
}

// Mode A exact O(8^2) interval DP directly from SPEC_R3.md §2.3
static int eval_mode_a_mink(const Board4& p) {
    static const uint8_t RM[7] = {30, 25, 10, 20, 8, 16, 0};
    uint8_t rmask[8];
    for (int f = 0; f < 8; ++f) {
        std::string s;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.sq[idx_fr(f, r)];
            if (ch == 'P') s.push_back('W');
            else if (ch == 'p') s.push_back('B');
        }
        int idx = 6;
        if (s.empty()) idx = 0;
        else if (s == "WB") idx = 1;
        else if (s == "W") idx = 2;
        else if (s == "B") idx = 3;
        else if (s == "WW" || s == "WWB" || s == "WBW") idx = 4;
        else if (s == "BB" || s == "WBB" || s == "BWB") idx = 5;
        rmask[f] = RM[idx];
    }
    int dp[9];
    for (int i = 0; i <= 8; ++i) dp[i] = 99;
    dp[0] = 0;
    for (int L = 0; L < 8; ++L) {
        if (rmask[L] & 1) dp[L + 1] = std::min(dp[L + 1], dp[L]);
        if (rmask[L] & 6) dp[L + 1] = std::min(dp[L + 1], dp[L] + 1);
        if (L + 1 < 8) {
            bool c1 = ((rmask[L] & 4) && (rmask[L + 1] & 8)) ||
                      ((rmask[L + 1] & 4) && (rmask[L] & 8)) ||
                      ((rmask[L] & 2) && (rmask[L + 1] & 16)) ||
                      ((rmask[L + 1] & 2) && (rmask[L] & 16));
            if (c1) dp[L + 2] = std::min(dp[L + 2], dp[L] + 1);
        }
        for (int R = L + 1; R < 8; ++R) {
            int len = R - L + 1;
            int cost = (len == 2) ? 2 : (len - 1);
            dp[R + 1] = std::min(dp[R + 1], dp[L] + cost);
        }
    }
    return dp[8];
}

// Tromp cpr multiplicity (needed for 1M HT weighting 1/m_cpr on sortedRnd1mFENs)
static int64_t calc_m_cpr_wtm(const Board4& p) {
    int wK = 0, bK = 0, wP = 0, wQ = 0, wR = 0, wB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bN = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.sq[idx_fr(f, r)];
            if ((r == 1 || r == 8) && (ch == 'P' || ch == 'p')) return 0;
            switch (ch) {
                case 'K': wK++; break; case 'k': bK++; break;
                case 'P': wP++; break; case 'Q': wQ++; break;
                case 'R': wR++; break; case 'B': wB++; break; case 'N': wN++; break;
                case 'p': bP++; break; case 'q': bQ++; break;
                case 'r': bR++; break; case 'b': bB++; break; case 'n': bN++; break;
                default: break;
            }
        }
    }
    if (wK != 1 || bK != 1) return 0;
    if ((p.cstl & 3) && p.sq[idx_fr(4, 1)] != 'K') return 0;
    if ((p.cstl & 1) && p.sq[idx_fr(7, 1)] != 'R') return 0;
    if ((p.cstl & 2) && p.sq[idx_fr(0, 1)] != 'R') return 0;
    if ((p.cstl & 12) && p.sq[idx_fr(4, 8)] != 'k') return 0;
    if ((p.cstl & 4) && p.sq[idx_fr(7, 8)] != 'r') return 0;
    if ((p.cstl & 8) && p.sq[idx_fr(0, 8)] != 'r') return 0;
    int fixp = (p.ep_f >= 0) ? 1 : 0;
    if (fixp) {
        if (p.ep_r != 6) return 0;
        if (p.sq[idx_fr(p.ep_f, 5)] != 'p') return 0;
        if (p.sq[idx_fr(p.ep_f, 6)] != '.' || p.sq[idx_fr(p.ep_f, 7)] != '.') return 0;
    }
    int wTot = 1 + wP + wQ + wR + wB + wN;
    int bTot = 1 + bP + bQ + bR + bB + bN;
    if (wTot > 16 || bTot > 16) return 0;
    int caps = 32 - wTot - bTot;
    int Wp = std::max(wQ - 1, 0) + std::max(wR - 2, 0) + std::max(wB - 2, 0) + std::max(wN - 2, 0);
    int Bp = std::max(bQ - 1, 0) + std::max(bR - 2, 0) + std::max(bB - 2, 0) + std::max(bN - 2, 0);
    if (wP < fixp || bP < fixp) return 0;
    if (wP + Wp > 8 || bP + Bp > 8) return 0;
    int maxuwp = (8 - bP - Bp) + caps - Wp;
    int maxubp = (8 - wP - Wp) + caps - Bp;
    if (maxuwp < 0 || maxubp < 0) return 0;
    int minopp = std::max(0, wP - maxuwp);

    int base_pairs[8]{};
    for (int f = 0; f < 8; ++f) {
        char prev = 0;
        int cnt = 0;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.sq[idx_fr(f, r)];
            if (ch == 'P' || ch == 'p') {
                if (prev == 'P' && ch == 'p') cnt++;
                prev = ch;
            }
        }
        base_pairs[f] = cnt;
    }

    auto prod = [&](int wf, int bf) -> int64_t {
        int fc[8];
        for (int f = 0; f < 8; ++f) {
            if (fixp && f == wf) {
                char prev = 0; int prev_r = 0, c = 0;
                for (int r = 2; r <= 7; ++r) {
                    char ch = p.sq[idx_fr(f, r)];
                    if (ch == 'P' || ch == 'p') {
                        if (prev == 'P' && ch == 'p' && prev_r == 5) c++;
                        prev = ch; prev_r = r;
                    }
                }
                fc[f] = c;
            } else if (fixp && f == bf) {
                char prev = 0; int c = 0;
                for (int r = 2; r <= 7; ++r) {
                    char ch = p.sq[idx_fr(f, r)];
                    if (ch == 'P' || ch == 'p') {
                        if (prev == 'P' && ch == 'p' && r == 5) c++;
                        prev = ch;
                    }
                }
                fc[f] = c;
            } else {
                fc[f] = base_pairs[f];
            }
        }
        int64_t dp[9]{};
        dp[0] = 1;
        for (int f = 0; f < 8; ++f)
            for (int k = std::min(f + 1, minopp); k >= 1; --k)
                dp[k] += dp[k - 1] * fc[f];
        return dp[minopp];
    };

    if (!fixp) return prod(-1, -1);
    int64_t tot = 0;
    int bf = p.ep_f;
    if (bf > 0 && p.sq[idx_fr(bf - 1, 5)] == 'P') tot += prod(bf - 1, bf);
    if (bf < 7 && p.sq[idx_fr(bf + 1, 5)] == 'P') tot += prod(bf + 1, bf);
    return tot;
}

struct R3Eval {
    bool in_R_BC = false;
    bool in_R_0 = false;
    bool in_R_0A = false;
    bool in_R_1 = false;
    bool in_R_2 = false;
    bool in_R_0B = false;
    bool in_R_0AB = false;
    bool in_R_1B = false;
    bool in_R_3 = false;
    bool in_R_3_000only = false;
    bool in_R_3_all32_rays = false;
    bool is_case000 = false;
    bool flip_k_loc_ok = true;
    int ep_branches = 0;
    int k_loc = 0;
    int k_all = 0;
    int k_fix = 0;
    int k_fix_rook = 0;
    int k_fix_ep = 0;
    int k_far_ntm = 0;
    int sk_sq = -1;  // in WTM-flipped view
    int sK_sq = -1;  // in WTM-flipped view
};

static R3Eval eval_spec_r3(const Board4& raw) {
    R3Eval res;
    int kl_raw = 0, ka_raw = 0;
    eval_stm_checks_raw(raw, kl_raw, ka_raw);

    Board4 p = raw.wtm ? raw : flip_board(raw);
    int kl_wtm = 0, ka_wtm = 0;
    eval_stm_checks_raw(p, kl_wtm, ka_wtm);

    res.flip_k_loc_ok = (kl_raw == kl_wtm && ka_raw == ka_wtm);
    res.k_loc = kl_wtm;
    res.k_all = ka_wtm;
    res.is_case000 = (p.cstl == 0 && p.ep_f < 0);

    int wK = 0, bK = 0, wKf = -1, wKr = -1, bKf = -1, bKr = -1;
    int wP = 0, wQ = 0, wR = 0, wLB = 0, wDB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bLB = 0, bDB = 0, bN = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.sq[idx_fr(f, r)];
            if ((r == 1 || r == 8) && (ch == 'P' || ch == 'p')) return res;
            bool lt = is_light_sq(f, r);
            switch (ch) {
                case 'K': wK++; wKf = f; wKr = r; break;
                case 'k': bK++; bKf = f; bKr = r; break;
                case 'P': wP++; break; case 'Q': wQ++; break; case 'R': wR++; break;
                case 'B': if (lt) wLB++; else wDB++; break; case 'N': wN++; break;
                case 'p': bP++; break; case 'q': bQ++; break; case 'r': bR++; break;
                case 'b': if (lt) bLB++; else bDB++; break; case 'n': bN++; break;
                default: break;
            }
        }
    }
    if (wK != 1 || bK != 1) return res;
    res.sk_sq = idx_fr(bKf, bKr);
    res.sK_sq = idx_fr(wKf, wKr);

    // Fixed castling squares
    if ((p.cstl & 3) && p.sq[idx_fr(4, 1)] != 'K') return res;
    if ((p.cstl & 1) && p.sq[idx_fr(7, 1)] != 'R') return res;
    if ((p.cstl & 2) && p.sq[idx_fr(0, 1)] != 'R') return res;
    if ((p.cstl & 12) && p.sq[idx_fr(4, 8)] != 'k') return res;
    if ((p.cstl & 4) && p.sq[idx_fr(7, 8)] != 'r') return res;
    if ((p.cstl & 8) && p.sq[idx_fr(0, 8)] != 'r') return res;

    // Fixed EP structure + explicit Branch L / Branch R uniqueness check
    if (p.ep_f >= 0) {
        if (p.ep_r != 6) return res;
        if (p.sq[idx_fr(p.ep_f, 5)] != 'p') return res;
        if (p.sq[idx_fr(p.ep_f, 6)] != '.' || p.sq[idx_fr(p.ep_f, 7)] != '.') return res;
        int br = 0;
        if (p.ep_f == 0) {
            if (p.sq[idx_fr(1, 5)] == 'P') br++;
        } else if (p.ep_f == 7) {
            if (p.sq[idx_fr(6, 5)] == 'P') br++;
        } else {
            bool hasL = (p.sq[idx_fr(p.ep_f - 1, 5)] == 'P');
            bool hasR = (p.sq[idx_fr(p.ep_f + 1, 5)] == 'P');
            if (hasL) br++;               // Branch L
            if (hasR && !hasL) br++;      // Branch R (forbids 'P' on bf-1,5)
        }
        res.ep_branches = br;
        if (br == 0) return res;
    }

    // Fixed Black close-range attackers per SPEC_R3.md §4.2
    if ((p.cstl & 4) && ((wKf == 6 && wKr == 8) || (wKf == 7 && wKr == 7))) res.k_fix_rook++;
    if ((p.cstl & 8) && ((wKf == 0 && wKr == 7) || (wKf == 1 && wKr == 8))) res.k_fix_rook++;
    if (p.ep_f >= 0 && wKr == 4 && (wKf == p.ep_f - 1 || wKf == p.ep_f + 1)) res.k_fix_ep++;
    res.k_fix = res.k_fix_rook + res.k_fix_ep;

    int wTot = 1 + wP + wQ + wR + wLB + wDB + wN;
    int bTot = 1 + bP + bQ + bR + bLB + bDB + bN;
    if (wTot > 16 || bTot > 16) return res;
    int caps = 32 - wTot - bTot;
    int Wp = std::max(wQ - 1, 0) + std::max(wR - 2, 0) + std::max(wLB - 1, 0) +
             std::max(wDB - 1, 0) + std::max(wN - 2, 0);
    int Bp = std::max(bQ - 1, 0) + std::max(bR - 2, 0) + std::max(bLB - 1, 0) +
             std::max(bDB - 1, 0) + std::max(bN - 2, 0);
    if (wP + Wp > 8 || bP + Bp > 8) return res;
    if ((8 - bP - Bp) + caps - Wp < 0 || (8 - wP - Wp) + caps - Bp < 0) return res;
    int minopp = std::max(0, (wP + Wp) + (bP + Bp) - 8 - caps);

    int O = 0;
    for (int f = 0; f < 8; ++f) {
        bool seenW = false;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.sq[idx_fr(f, r)];
            if (ch == 'P') seenW = true;
            else if (ch == 'p' && seenW) { O++; break; }
        }
    }
    if (O < minopp) return res;
    res.in_R_BC = true;

    // Local NTM checks on s_k
    if (std::max(std::abs(wKf - bKf), std::abs(wKr - bKr)) <= 1) return res;
    if (bKr - 1 >= 2) {
        if (bKf - 1 >= 0 && p.sq[idx_fr(bKf - 1, bKr - 1)] == 'P') return res;
        if (bKf + 1 <= 7 && p.sq[idx_fr(bKf + 1, bKr - 1)] == 'P') return res;
    }
    static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (int i = 0; i < 8; ++i) {
        int nf = bKf + KN[i][0], nr = bKr + KN[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8 && p.sq[idx_fr(nf, nr)] == 'N') return res;
    }
    static const int DR[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
    for (int d = 0; d < 8; ++d) {
        int nf = bKf + DR[d][0], nr = bKr + DR[d][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8) {
            char ch = p.sq[idx_fr(nf, nr)];
            if (d < 4 && (ch == 'Q' || ch == 'R')) return res;
            if (d >= 4 && (ch == 'Q' || ch == 'B')) return res;
        }
    }
    res.in_R_0 = true;

    bool pass_modea = (eval_mode_a_mink(p) <= caps);
    res.in_R_0A = pass_modea;

    int kfar = 0;
    for (int d = 0; d < 8; ++d) {
        for (int step = 1; step <= 7; ++step) {
            int nf = bKf + step * DR[d][0], nr = bKr + step * DR[d][1];
            if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
            char ch = p.sq[idx_fr(nf, nr)];
            if (ch != '.') {
                if (step >= 2) {
                    if (d < 4 && (ch == 'Q' || ch == 'R')) kfar++;
                    if (d >= 4 && (ch == 'Q' || ch == 'B')) kfar++;
                }
                break;
            }
        }
    }
    res.k_far_ntm = kfar;
    res.in_R_1 = (!res.is_case000 || kfar == 0);
    res.in_R_2 = res.in_R_1 && pass_modea;

    bool pass_b2 = (res.k_loc <= 1);
    res.in_R_0B = res.in_R_0 && pass_b2;
    res.in_R_0AB = res.in_R_0A && pass_b2;
    res.in_R_1B = res.in_R_1 && pass_b2;
    res.in_R_3 = res.in_R_2 && pass_b2;
    res.in_R_3_000only = res.in_R_2 && (!res.is_case000 || pass_b2);
    res.in_R_3_all32_rays = (kfar == 0) && pass_modea && pass_b2;
    return res;
}

static std::vector<std::string> load_texel_legals(const std::string& path, bool after_pipe = false) {
    std::ifstream in(path);
    if (!in) { std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str()); std::exit(2); }
    std::vector<std::string> out;
    std::string line;
    while (std::getline(in, line)) {
        if (line.find(" legal:") == std::string::npos) continue;
        if (after_pipe) {
            auto bar = line.find('|');
            if (bar != std::string::npos) line = line.substr(bar + 1);
        }
        out.push_back(line);
    }
    return out;
}

static std::vector<std::string> load_plain_fens(const std::string& path) {
    std::ifstream in(path);
    if (!in) { std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str()); std::exit(2); }
    std::vector<std::string> out;
    std::string line;
    while (std::getline(in, line))
        if (line.size() > 10) out.push_back(line);
    return out;
}

static std::vector<std::string> load_json_fens(const std::string& path) {
    std::ifstream in(path);
    if (!in) { std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str()); std::exit(2); }
    std::vector<std::string> out;
    std::string line;
    while (std::getline(in, line)) {
        auto pos = line.find("\"fen\":");
        if (pos == std::string::npos) continue;
        auto q1 = line.find('"', pos + 6);
        auto q2 = (q1 == std::string::npos) ? std::string::npos : line.find('"', q1 + 1);
        if (q2 != std::string::npos) out.push_back(line.substr(q1 + 1, q2 - q1 - 1));
    }
    return out;
}

struct CorpusSum {
    int64_t n = 0, parse_err = 0, flip_err = 0, ep_br_err = 0, kfix_err = 0;
    int64_t fail_r2 = 0, fail_b2 = 0, fail_r0b = 0, fail_r0ab = 0, fail_r1b = 0, fail_r3 = 0, fail_r3_all32 = 0;
    int64_t kloc0 = 0, kloc1 = 0, kloc2p = 0;
    int64_t dbl_checks = 0, dbl_checks_kloc1 = 0, ep_pos = 0, ep_kfix1 = 0, rook_kfix1 = 0;
};

static void run_corpus(const std::string& name, const std::vector<std::string>& fens, CorpusSum& tot) {
    CorpusSum c;
    for (const auto& s : fens) {
        Board4 b;
        if (!parse_fen4(s, b)) { c.parse_err++; continue; }
        c.n++;
        R3Eval e = eval_spec_r3(b);
        if (!e.flip_k_loc_ok) c.flip_err++;
        if (b.ep_f >= 0) {
            c.ep_pos++;
            if (e.ep_branches != 1) c.ep_br_err++;
        }
        if (e.k_fix > 1 || e.k_fix > e.k_loc) c.kfix_err++;
        if (e.k_fix_ep > 0) c.ep_kfix1++;
        if (e.k_fix_rook > 0) c.rook_kfix1++;
        if (e.k_loc == 0) c.kloc0++;
        else if (e.k_loc == 1) c.kloc1++;
        else c.kloc2p++;
        if (e.k_all >= 2) {
            c.dbl_checks++;
            if (e.k_loc == 1) c.dbl_checks_kloc1++;
        }
        if (!e.in_R_2) c.fail_r2++;
        if (e.k_loc > 1) c.fail_b2++;
        if (!e.in_R_0B) c.fail_r0b++;
        if (!e.in_R_0AB) c.fail_r0ab++;
        if (!e.in_R_1B) c.fail_r1b++;
        if (!e.in_R_3) {
            c.fail_r3++;
            if (c.fail_r3 <= 5) std::printf("  [FALSE_EXCL_R3] %s: %s (k_loc=%d R2=%d)\n", name.c_str(), s.c_str(), e.k_loc, e.in_R_2);
        }
        if (!e.in_R_3_all32_rays) c.fail_r3_all32++;
    }
    std::printf("CORPUS %-24s N=%7lld | fail: R2=%lld B2=%lld R3=%lld R3_all32=%lld | kloc=(0:%lld,1:%lld,2+:%lld) dbl=%lld(loc1:%lld) ep=%lld(kfix:%lld) rk_kfix=%lld err=(p:%lld,f:%lld,b:%lld,k:%lld)\n",
                name.c_str(), (long long)c.n, (long long)c.fail_r2, (long long)c.fail_b2,
                (long long)c.fail_r3, (long long)c.fail_r3_all32,
                (long long)c.kloc0, (long long)c.kloc1, (long long)c.kloc2p,
                (long long)c.dbl_checks, (long long)c.dbl_checks_kloc1,
                (long long)c.ep_pos, (long long)c.ep_kfix1, (long long)c.rook_kfix1,
                (long long)c.parse_err, (long long)c.flip_err, (long long)c.ep_br_err, (long long)c.kfix_err);
    tot.n += c.n; tot.parse_err += c.parse_err; tot.flip_err += c.flip_err;
    tot.ep_br_err += c.ep_br_err; tot.kfix_err += c.kfix_err;
    tot.fail_r2 += c.fail_r2; tot.fail_b2 += c.fail_b2;
    tot.fail_r0b += c.fail_r0b; tot.fail_r0ab += c.fail_r0ab;
    tot.fail_r1b += c.fail_r1b; tot.fail_r3 += c.fail_r3; tot.fail_r3_all32 += c.fail_r3_all32;
    tot.kloc0 += c.kloc0; tot.kloc1 += c.kloc1; tot.kloc2p += c.kloc2p;
    tot.dbl_checks += c.dbl_checks; tot.dbl_checks_kloc1 += c.dbl_checks_kloc1;
    tot.ep_pos += c.ep_pos; tot.ep_kfix1 += c.ep_kfix1; tot.rook_kfix1 += c.rook_kfix1;
}

struct HT {
    std::string label;
    double ref = -1.0;
    double sum = 0.0;
    double sum2 = 0.0;
    int64_t hits = 0;
    void add(double w) {
        if (w != 0.0) { hits++; sum += w; sum2 += w * w; }
    }
};

int main() {
    auto t0 = std::chrono::steady_clock::now();
    std::printf("=== PART 1: INDEPENDENT 10-CORPUS KNOWN-LEGAL AUDIT (SPEC_R3.md) ===\n");
    CorpusSum tot;
    run_corpus("Tromp_1M_1_94903", load_texel_legals("external/ChessPositionRanking/Texel.out.94903"), tot);
    run_corpus("Tromp_1M_2_95544", load_texel_legals("external/ChessPositionRanking/Texel.out.95544"), tot);
    run_corpus("Tromp_100k_LegalFENs", load_plain_fens("external/ChessPositionRanking/sortedRnd100kLegalFENs"), tot);
    run_corpus("pilot1e7_s2_2827", load_texel_legals("D:/tools/runs/pilot1e7/results/s2_results.txt"), tot);
    run_corpus("pilot1e7_022_u23", load_texel_legals("experiments/022-pilot-unknowns/pass1_summary.txt", true), tot);
    run_corpus("pilot10k_009_569", load_texel_legals("experiments/009-pilot-10k/texel_final_out.txt"), tot);
    {
        auto a = load_texel_legals("experiments/010-loose-ends/unknowns/round1_seed1_final.txt");
        auto b = load_texel_legals("experiments/010-loose-ends/unknowns/round2_seed5_final.txt");
        a.insert(a.end(), b.begin(), b.end());
        run_corpus("pilot10k_010_u4", a, tot);
    }
    run_corpus("deltaU_004_C6_89", load_texel_legals("experiments/004-tromp-ep-bug/delta_10k_texel_out.txt"), tot);
    run_corpus("pilot1k_002_50", load_texel_legals("experiments/002-pilot-pipeline/texel_79_out.txt"), tot);
    run_corpus("edge_003_proof_games", load_json_fens("experiments/003-hypotheses-verification/proof_games.json"), tot);

    std::printf("TOTAL  %-24s N=%7lld | fail: R2=%lld B2=%lld R0B=%lld R0AB=%lld R1B=%lld R3=%lld R3_all32=%lld\n",
                "ALL_10_CORPORA", (long long)tot.n,
                (long long)tot.fail_r2, (long long)tot.fail_b2,
                (long long)tot.fail_r0b, (long long)tot.fail_r0ab,
                (long long)tot.fail_r1b, (long long)tot.fail_r3, (long long)tot.fail_r3_all32);
    std::printf("LEGAL_STATS kloc=(0:%lld, 1:%lld, 2+:%lld) dbl_checks=%lld(kloc1=%lld) ep=%lld(kfix1=%lld) rook_kfix1=%lld errs=(parse:%lld,flip:%lld,epbr:%lld,kfix:%lld)\n\n",
                (long long)tot.kloc0, (long long)tot.kloc1, (long long)tot.kloc2p,
                (long long)tot.dbl_checks, (long long)tot.dbl_checks_kloc1,
                (long long)tot.ep_pos, (long long)tot.ep_kfix1, (long long)tot.rook_kfix1,
                (long long)tot.parse_err, (long long)tot.flip_err, (long long)tot.ep_br_err, (long long)tot.kfix_err);

    std::printf("=== PART 2: INDEPENDENT 1M TROMP HORVITZ-THOMPSON PROJECTIONS (sortedRnd1mFENs) ===\n");
    std::ifstream in1m("external/ChessPositionRanking/sortedRnd1mFENs");
    if (!in1m) { std::fprintf(stderr, "ERROR: cannot open sortedRnd1mFENs\n"); return 2; }

    constexpr double U_TROMP = 8.726713169886222032347729969256422370854716254e45;
    std::vector<HT> ht = {
        {"R_BC_all32",         5.199514917152395e45},
        {"R_0_all32",          1.998301650993032e45},
        {"R_0A_all32",         1.634300578981094e45},
        {"R_1_all32",          1.215562875469656e45},
        {"R_2_all32",          9.852772145878620e44},
        {"R_0_case000",        1.976445444920770e45},
        {"R_0A_case000",       1.617263912393930e45},
        {"R_1_case000",        1.193706669397394e45},
        {"R_2_case000",        9.682405480006972e44},
        // New 045 sets (2 * WTM = full D1)
        {"R_0B_all32",        -1.0},
        {"R_0B_case000",      -1.0},
        {"R_0B_other31",      -1.0},
        {"R_0AB_all32",       -1.0},
        {"R_0AB_case000",     -1.0},
        {"R_0AB_other31",     -1.0},
        {"R_1B_all32",        -1.0},
        {"R_1B_case000",      -1.0},
        {"R_1B_other31",      -1.0},
        {"R_3_all32",         -1.0},
        {"R_3_case000",       -1.0},
        {"R_3_other31",       -1.0},
        {"R_3_000only",       -1.0},
        {"R_3_all32_rays",    -1.0},
        // k_loc breakdown inside R_2 (all 32)
        {"R_2_kloc_0",        -1.0},
        {"R_2_kloc_1",        -1.0},
        {"R_2_kloc_2",        -1.0},
        {"R_2_kloc_3",        -1.0},
        {"R_2_kloc_4plus",    -1.0},
        // Representative case 000 s_k slices (2 * WTM, so divide by 2 for WTM; we also print WTM below)
        {"R_3_000_sk_a1_2x",  -1.0},
        {"R_3_000_sk_h1_2x",  -1.0},
        {"R_3_000_sk_d4_2x",  -1.0},
        {"R_3_000_sk_e4_2x",  -1.0},
        {"R_0B_000_sk_a1_2x", -1.0},
        {"R_0B_000_sk_d4_2x", -1.0},
        {"R_2_000_sk_a1_2x",   2.0 * 1.528667351953930e43},
        {"R_2_000_sk_d4_2x",   2.0 * 3.789886332579326e42},
    };

    const int sq_a1 = idx_fr(0, 1), sq_h1 = idx_fr(7, 1);
    const int sq_d4 = idx_fr(3, 4), sq_e4 = idx_fr(4, 4);

    int64_t N = 0, bad_m = 0, flip_err_1m = 0, kfix_err_1m = 0, kfix1_hits_r2 = 0, kfix1_hits_r3 = 0;
    std::string line;
    while (std::getline(in1m, line)) {
        if (line.size() < 10) continue;
        Board4 raw;
        if (!parse_fen4(line, raw)) continue;
        N++;
        Board4 p = raw.wtm ? raw : flip_board(raw);
        int64_t m_cpr = calc_m_cpr_wtm(p);
        if (m_cpr <= 0) { bad_m++; continue; }
        double w = 1.0 / double(m_cpr);

        R3Eval e = eval_spec_r3(raw);
        if (!e.flip_k_loc_ok) flip_err_1m++;
        if (e.k_fix > 1 || e.k_fix > e.k_loc) kfix_err_1m++;
        if (e.in_R_2 && e.k_fix == 1) kfix1_hits_r2++;
        if (e.in_R_3 && e.k_fix == 1) kfix1_hits_r3++;

        if (e.in_R_BC) ht[0].add(w);
        if (e.in_R_0)  ht[1].add(w);
        if (e.in_R_0A) ht[2].add(w);
        if (e.in_R_1)  ht[3].add(w);
        if (e.in_R_2)  ht[4].add(w);
        if (e.is_case000) {
            if (e.in_R_0)  ht[5].add(w);
            if (e.in_R_0A) ht[6].add(w);
            if (e.in_R_1)  ht[7].add(w);
            if (e.in_R_2)  ht[8].add(w);
        }

        if (e.in_R_0B) {
            ht[9].add(w);
            if (e.is_case000) ht[10].add(w); else ht[11].add(w);
        }
        if (e.in_R_0AB) {
            ht[12].add(w);
            if (e.is_case000) ht[13].add(w); else ht[14].add(w);
        }
        if (e.in_R_1B) {
            ht[15].add(w);
            if (e.is_case000) ht[16].add(w); else ht[17].add(w);
        }
        if (e.in_R_3) {
            ht[18].add(w);
            if (e.is_case000) ht[19].add(w); else ht[20].add(w);
        }
        if (e.in_R_3_000only) ht[21].add(w);
        if (e.in_R_3_all32_rays) ht[22].add(w);

        if (e.in_R_2) {
            if (e.k_loc == 0) ht[23].add(w);
            else if (e.k_loc == 1) ht[24].add(w);
            else if (e.k_loc == 2) ht[25].add(w);
            else if (e.k_loc == 3) ht[26].add(w);
            else ht[27].add(w);
        }

        if (e.is_case000) {
            if (e.in_R_3) {
                if (e.sk_sq == sq_a1) ht[28].add(w);
                if (e.sk_sq == sq_h1) ht[29].add(w);
                if (e.sk_sq == sq_d4) ht[30].add(w);
                if (e.sk_sq == sq_e4) ht[31].add(w);
            }
            if (e.in_R_0B) {
                if (e.sk_sq == sq_a1) ht[32].add(w);
                if (e.sk_sq == sq_d4) ht[33].add(w);
            }
            if (e.in_R_2) {
                if (e.sk_sq == sq_a1) ht[34].add(w);
                if (e.sk_sq == sq_d4) ht[35].add(w);
            }
        }
    }

    std::printf("N_1M=%lld bad_m=%lld flip_err=%lld kfix_err=%lld kfix1_in_R2=%lld kfix1_in_R3=%lld\n",
                (long long)N, (long long)bad_m, (long long)flip_err_1m, (long long)kfix_err_1m,
                (long long)kfix1_hits_r2, (long long)kfix1_hits_r3);
    std::printf("%-20s %9s %15s %12s | %15s %8s %7s\n",
                "SET", "RAW_HITS", "HT_ESTIMATE", "HT_SE", "EXACT_044_REF", "REL_DIFF", "Z_SCORE");
    auto calc_est = [&](const HT& a, double& est, double& se) {
        double mean = a.sum / double(N);
        double var = (a.sum2 - a.sum * a.sum / double(N)) / (double(N) * double(N - 1));
        est = U_TROMP * mean;
        se = U_TROMP * std::sqrt(std::max(0.0, var));
    };
    for (const auto& a : ht) {
        double est, se;
        calc_est(a, est, se);
        if (a.ref > 0.0) {
            double rel = (est - a.ref) / a.ref * 100.0;
            double z = (se > 0.0) ? (est - a.ref) / se : 0.0;
            std::printf("%-20s %9lld %15.6e %12.4e | %15.6e %+7.3f%% %+7.2f\n",
                        a.label.c_str(), (long long)a.hits, est, se, a.ref, rel, z);
        } else {
            std::printf("%-20s %9lld %15.6e %12.4e | %15s %8s %7s\n",
                        a.label.c_str(), (long long)a.hits, est, se, "-", "-", "-");
        }
    }

    // Ratio & B2 cut summary (using HT ratio scaled onto exact 044 baselines too!)
    double eR0, sR0, eR0A, sR0A, eR1, sR1, eR2, sR2;
    double eR0B, sR0B, eR0AB, sR0AB, eR1B, sR1B, eR3, sR3;
    calc_est(ht[1], eR0, sR0);   calc_est(ht[2], eR0A, sR0A);
    calc_est(ht[3], eR1, sR1);   calc_est(ht[4], eR2, sR2);
    calc_est(ht[9], eR0B, sR0B); calc_est(ht[12], eR0AB, sR0AB);
    calc_est(ht[15], eR1B, sR1B); calc_est(ht[18], eR3, sR3);

    std::printf("\n=== B2 REDUCTION RATIOS & RATIO-SCALED PROJECTIONS ONTO EXACT 044 INTEGERS ===\n");
    std::printf("  R_0B  / R_0  = %.6f (cut %+.3f%%) -> scaled onto exact |R_0|  = %.6e\n",
                eR0B / eR0, (eR0B / eR0 - 1.0) * 100.0, (eR0B / eR0) * ht[1].ref);
    std::printf("  R_0AB / R_0A = %.6f (cut %+.3f%%) -> scaled onto exact |R_0A| = %.6e\n",
                eR0AB / eR0A, (eR0AB / eR0A - 1.0) * 100.0, (eR0AB / eR0A) * ht[2].ref);
    std::printf("  R_1B  / R_1  = %.6f (cut %+.3f%%) -> scaled onto exact |R_1|  = %.6e\n",
                eR1B / eR1, (eR1B / eR1 - 1.0) * 100.0, (eR1B / eR1) * ht[3].ref);
    std::printf("  R_3   / R_2  = %.6f (cut %+.3f%%) -> scaled onto exact |R_2|  = %.6e (%.4fx Osterlund)\n",
                eR3 / eR2, (eR3 / eR2 - 1.0) * 100.0, (eR3 / eR2) * ht[4].ref,
                ((eR3 / eR2) * ht[4].ref) / 4.823692e44);
    double eR3_000, sR3_000, eR2_000, sR2_000;
    calc_est(ht[19], eR3_000, sR3_000); calc_est(ht[8], eR2_000, sR2_000);
    std::printf("  R_3(000)/R_2(000) = %.6f (cut %+.3f%%) -> scaled onto exact |R_2(000)| = %.6e\n",
                eR3_000 / eR2_000, (eR3_000 / eR2_000 - 1.0) * 100.0, (eR3_000 / eR2_000) * ht[8].ref);

    double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("ELAPSED_SEC %.3f\n", el);
    bool ok = (tot.fail_r3 == 0 && tot.fail_b2 == 0 && tot.fail_r3_all32 == 0 &&
               tot.parse_err == 0 && tot.flip_err == 0 && tot.ep_br_err == 0 && tot.kfix_err == 0 &&
               bad_m == 0 && flip_err_1m == 0 && kfix_err_1m == 0);
    std::printf("STATUS %s\n", ok ? "PASS" : "FAIL");
    return ok ? 0 : 1;
}
