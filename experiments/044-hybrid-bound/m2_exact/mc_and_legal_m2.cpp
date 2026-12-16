// Standalone Milestone 2 Verification Tool (SPEC_R.md):
//   1. Zero-false-exclusion audit of R_BC, R_0, R_0A, R_1, R_2 (and R_1_all32, R_2_all32)
//      across ALL 9 known-legal corpora (216,173+ distinct legal chess positions,
//      including deltaU 89 C6-EP legal positions and 003 edge proof games).
//   2. 1,000,000-draw Tromp sortedRnd1mFENs Horvitz-Thompson unbiased validation
//      comparing exact computed sizes against 1M MC estimates and z-scores.
//
// Zero shared DP code with hybrid_counter.cpp: implements every rule directly from
// 4-field FEN strings per SPEC_R.md.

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

// Compute Tromp multiplicity in U_Tromp (colour_bishops=false, is_head=false) or U_BC_head (true, true)
static int64_t calc_tromp_mult(const Pos& p, bool colour_bishops, bool is_head) {
    int wK = 0, bK = 0;
    int wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.b[sq_of(f, r)];
            if ((r == 1 || r == 8) && (ch == 'P' || ch == 'p')) return 0;
            bool lt = is_light_fr(f, r);
            switch (ch) {
                case 'K': wK++; break;
                case 'k': bK++; break;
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

    int Wp = std::max(wQ - 1, 0) + std::max(wR - 2, 0) + std::max(wN - 2, 0) +
             (colour_bishops ? (std::max(wLB - 1, 0) + std::max(wDB - 1, 0)) : std::max(wB - 2, 0));
    int Bp = std::max(bQ - 1, 0) + std::max(bR - 2, 0) + std::max(bN - 2, 0) +
             (colour_bishops ? (std::max(bLB - 1, 0) + std::max(bDB - 1, 0)) : std::max(bB - 2, 0));

    if (wP < fixp || bP < fixp) return 0;
    if (wP + Wp > 8 || bP + Bp > 8) return 0;
    int wpx = 8 - wP - Wp;
    int bpx = 8 - bP - Bp;
    int maxuwp = bpx + caps - Wp;
    int maxubp = wpx + caps - Bp;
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
            if (fixp && !is_head && f == wf) {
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
            } else if (fixp && !is_head && f == bf) {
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
    bool in_R_1_all32 = false;
    bool in_R_2_all32 = false;
    bool is_case000 = false;
    int k_far = 0;
    int caps = 0;
    int mink = 0;
};

static EvalRes eval_spec_r(const Pos& raw) {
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
    res.caps = caps;

    int Wp = std::max(wQ - 1, 0) + std::max(wR - 2, 0) + std::max(wN - 2, 0) +
             std::max(wLB - 1, 0) + std::max(wDB - 1, 0);
    int Bp = std::max(bQ - 1, 0) + std::max(bR - 2, 0) + std::max(bN - 2, 0) +
             std::max(bLB - 1, 0) + std::max(bDB - 1, 0);
    if (wP + Wp > 8 || bP + Bp > 8) return res;
    int maxuwp = (8 - bP - Bp) + caps - Wp;
    int maxubp = (8 - wP - Wp) + caps - Bp;
    if (maxuwp < 0 || maxubp < 0) return res;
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
    // White pawn attacking (bKf, bKr): from (bKf +- 1, bKr - 1)
    if (bKr - 1 >= 2) {
        if (bKf - 1 >= 0 && p.b[sq_of(bKf - 1, bKr - 1)] == 'P') return res;
        if (bKf + 1 <= 7 && p.b[sq_of(bKf + 1, bKr - 1)] == 'P') return res;
    }
    // White knight attacking (bKf, bKr)
    static const int KND[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
    for (int i = 0; i < 8; ++i) {
        int nf = bKf + KND[i][0], nr = bKr + KND[i][1];
        if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8 && p.b[sq_of(nf, nr)] == 'N') return res;
    }
    // Adjacent white sliders (d=1)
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

    // Mode A
    res.mink = compute_mode_a_mink(p);
    bool pass_modea = (res.mink <= caps);
    res.in_R_0A = pass_modea;

    // Distant slider checks K_far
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
    res.in_R_1_all32 = (kfar == 0);
    res.in_R_2_all32 = (kfar == 0) && pass_modea;
    res.in_R_1 = (!res.is_case000 || kfar == 0);
    res.in_R_2 = res.in_R_1 && pass_modea;
    return res;
}

struct CorpusStats {
    int64_t total = 0;
    int64_t fail_bc = 0, fail_r0 = 0, fail_r0a = 0, fail_r1 = 0, fail_r2 = 0;
    int64_t fail_r1_all32 = 0, fail_r2_all32 = 0;
    int64_t parse_err = 0;
};

static void audit_fen_list(const std::string& label, const std::vector<std::string>& fens,
                           CorpusStats& tot_all) {
    CorpusStats st;
    for (const auto& fen : fens) {
        Pos p;
        if (!parse_fen(fen, p)) {
            st.parse_err++;
            std::printf("  [PARSE_ERR] %s: %s\n", label.c_str(), fen.c_str());
            continue;
        }
        st.total++;
        EvalRes er = eval_spec_r(p);
        if (!er.in_R_BC) st.fail_bc++;
        if (!er.in_R_0) st.fail_r0++;
        if (!er.in_R_0A) st.fail_r0a++;
        if (!er.in_R_1) st.fail_r1++;
        if (!er.in_R_2) {
            st.fail_r2++;
            if (st.fail_r2 <= 5)
                std::printf("  [FALSE_EXCL] %s: %s (BC=%d R0=%d R0A=%d R1=%d kfar=%d caps=%d mink=%d)\n",
                            label.c_str(), fen.c_str(), er.in_R_BC, er.in_R_0, er.in_R_0A, er.in_R_1,
                            er.k_far, er.caps, er.mink);
        }
        if (!er.in_R_1_all32) st.fail_r1_all32++;
        if (!er.in_R_2_all32) st.fail_r2_all32++;
    }
    std::printf("CORPUS %-28s N=%7lld | fail: BC=%lld R0=%lld R0A=%lld R1=%lld R2=%lld (all32: R1=%lld R2=%lld) parse_err=%lld\n",
                label.c_str(), (long long)st.total,
                (long long)st.fail_bc, (long long)st.fail_r0, (long long)st.fail_r0a,
                (long long)st.fail_r1, (long long)st.fail_r2,
                (long long)st.fail_r1_all32, (long long)st.fail_r2_all32, (long long)st.parse_err);
    tot_all.total += st.total;
    tot_all.fail_bc += st.fail_bc;
    tot_all.fail_r0 += st.fail_r0;
    tot_all.fail_r0a += st.fail_r0a;
    tot_all.fail_r1 += st.fail_r1;
    tot_all.fail_r2 += st.fail_r2;
    tot_all.fail_r1_all32 += st.fail_r1_all32;
    tot_all.fail_r2_all32 += st.fail_r2_all32;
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

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    SetProcessAffinityMask(GetCurrentProcess(), 1);

    std::map<std::string, double> refs;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        auto eq = a.find('=');
        if (eq != std::string::npos) {
            refs[a.substr(0, eq)] = std::strtod(a.substr(eq + 1).c_str(), nullptr);
        }
    }

    auto t0 = std::chrono::steady_clock::now();
    std::printf("=== PART 1: ZERO-FALSE-EXCLUSION AUDIT ACROSS ALL KNOWN-LEGAL CORPORA ===\n");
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

    std::printf("TOTAL  %-28s N=%7lld | fail: BC=%lld R0=%lld R0A=%lld R1=%lld R2=%lld (all32: R1=%lld R2=%lld) parse_err=%lld\n\n",
                "ALL_9_CORPORA", (long long)tot_all.total,
                (long long)tot_all.fail_bc, (long long)tot_all.fail_r0, (long long)tot_all.fail_r0a,
                (long long)tot_all.fail_r1, (long long)tot_all.fail_r2,
                (long long)tot_all.fail_r1_all32, (long long)tot_all.fail_r2_all32, (long long)tot_all.parse_err);

    std::printf("=== PART 2: 1M TROMP HORVITZ-THOMPSON AGREEMENT CHECK (sortedRnd1mFENs) ===\n");
    std::ifstream in1m("external/ChessPositionRanking/sortedRnd1mFENs");
    if (!in1m) {
        std::fprintf(stderr, "ERROR: cannot open external/ChessPositionRanking/sortedRnd1mFENs\n");
        return 2;
    }

    constexpr double U_TROMP = 8.726713169886222032347729969256422370854716254e45;
    std::vector<HTAcc> accs = {
        {"UR_BC_HEAD"},
        {"UR_LOCAL_HEAD"},
        {"D1_R_BC"},
        {"D1_R_0_LOCAL"},
        {"D1_R_0A_LOCAL_MODEA"},
        {"D1_R_1_EXACT_NTM"},
        {"D1_R_2_EXACT_NTM_MODEA"},
        {"D1_R_1_ALL32"},
        {"D1_R_2_ALL32"},
        {"D1_CASE000_R0"},
        {"D1_CASE000_R1"},
        {"D1_CASE000_R2"},
    };

    int64_t N = 0, bad_m = 0;
    std::string line;
    while (std::getline(in1m, line)) {
        if (line.size() < 10) continue;
        Pos raw;
        if (!parse_fen(line, raw)) continue;
        N++;
        Pos p = flip_to_wtm(raw);
        int64_t m_cpr = calc_tromp_mult(p, false, false);
        if (m_cpr <= 0) { bad_m++; continue; }
        double inv_m = 1.0 / double(m_cpr);

        int64_t m_bc_head = calc_tromp_mult(p, true, true);
        EvalRes er = eval_spec_r(raw);

        if (m_bc_head > 0) {
            double w_ur = double(m_bc_head) * inv_m;
            accs[0].add(w_ur);
            if (er.in_R_0) accs[1].add(w_ur);
        }
        if (er.in_R_BC) accs[2].add(inv_m);
        if (er.in_R_0) accs[3].add(inv_m);
        if (er.in_R_0A) accs[4].add(inv_m);
        if (er.in_R_1) accs[5].add(inv_m);
        if (er.in_R_2) accs[6].add(inv_m);
        if (er.in_R_1_all32) accs[7].add(inv_m);
        if (er.in_R_2_all32) accs[8].add(inv_m);
        if (er.is_case000) {
            if (er.in_R_0) accs[9].add(inv_m);
            if (er.in_R_1) accs[10].add(inv_m);
            if (er.in_R_2) accs[11].add(inv_m);
        }
    }
    std::printf("N_1M=%lld  bad_m_cpr=%lld\n", (long long)N, (long long)bad_m);
    std::printf("%-24s %10s %16s %13s | %16s %8s %8s\n",
                "SET", "RAW_HITS", "HT_ESTIMATE", "HT_SE", "EXACT_REF", "REL_DIFF", "Z_SCORE");
    for (const auto& a : accs) {
        double mean = a.sum / double(N);
        double var = (a.sum2 - a.sum * a.sum / double(N)) / (double(N) * double(N - 1));
        double est = U_TROMP * mean;
        double se = U_TROMP * std::sqrt(std::max(0.0, var));
        auto it = refs.find(a.name);
        if (it != refs.end()) {
            double ref = it->second;
            double rel = (est - ref) / ref * 100.0;
            double z = (se > 0.0) ? (est - ref) / se : 0.0;
            std::printf("%-24s %10lld %16.6e %13.4e | %16.6e %+7.3f%% %+7.2f\n",
                        a.name.c_str(), (long long)a.raw_hits, est, se, ref, rel, z);
        } else {
            std::printf("%-24s %10lld %16.6e %13.4e | %16s %8s %8s\n",
                        a.name.c_str(), (long long)a.raw_hits, est, se, "-", "-", "-");
        }
    }
    double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("ELAPSED_SEC %.3f\n", el);
    return (tot_all.fail_r2 == 0 && tot_all.parse_err == 0 && bad_m == 0) ? 0 : 1;
}
