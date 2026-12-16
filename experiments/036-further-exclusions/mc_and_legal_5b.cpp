// Experiment 036 (Task 5b): Full 1,000,000-Draw Exact Horvitz-Thompson Monte Carlo Validation,
// 4-Feature Zero-Ranker Control-Variate Variance Reduction Audit, and Zero-False-Exclusion Audit
// on ALL 216,173 Legal Positions (116,173 D1 Proven-Legal + 100,000 Random Legal Games).
//
// Reads exact cpr constants from a combine_and_verify_5b_output.txt file (or skips z-scores if omitted).
// Hard rules: SetPriorityClass(BELOW_NORMAL_PRIORITY_CLASS), strictly 1 thread.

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
#include <map>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>

static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }

struct Pos {
    char b[64];
    bool wtm = true;
    int cstl = 0;  // 1=K, 2=Q, 4=k, 8=q
    int ep_f = -1, ep_r = -1;
};

static char swap_case(char c) {
    if (c >= 'A' && c <= 'Z') return static_cast<char>(c - 'A' + 'a');
    if (c >= 'a' && c <= 'z') return static_cast<char>(c - 'a' + 'A');
    return c;
}

static bool parse_fen(const std::string& raw, Pos& p, std::string* fen4_out = nullptr,
                      bool req_legal = false, bool req_pass1_legal = false) {
    std::string line = raw;
    if (req_pass1_legal && line.find("] legal ") == std::string::npos) return false;
    size_t bar = line.find('|');
    if (bar != std::string::npos) line = line.substr(bar + 1);
    std::istringstream iss(line);
    std::string bd, s, cs, ep, f5, f6, f7;
    if (!(iss >> bd >> s >> cs >> ep)) return false;
    if (req_legal) {
        if (!(iss >> f5 >> f6 >> f7) || f7 != "legal:") return false;
    }
    if (fen4_out) *fen4_out = bd + " " + s + " " + cs + " " + ep;
    std::memset(p.b, '.', 64);
    int r = 8, f = 0;
    for (char c : bd) {
        if (c == '/') { if (f != 8) return false; r--; f = 0; }
        else if (c >= '1' && c <= '8') f += (c - '0');
        else { if (r < 1 || f >= 8) return false; p.b[sq_of(f, r)] = c; f++; }
    }
    if (r != 1 || f != 8) return false;
    p.wtm = (s == "w");
    p.cstl = 0;
    if (cs != "-") {
        for (char c : cs) {
            if (c == 'K') p.cstl |= 1;
            else if (c == 'Q') p.cstl |= 2;
            else if (c == 'k') p.cstl |= 4;
            else if (c == 'q') p.cstl |= 8;
        }
    }
    if (ep == "-") { p.ep_f = p.ep_r = -1; }
    else { p.ep_f = ep[0] - 'a'; p.ep_r = ep[1] - '0'; }
    return true;
}

static Pos flip_to_wtm(const Pos& p) {
    if (p.wtm) return p;
    Pos q;
    q.wtm = true;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r) q.b[sq_of(f, 9 - r)] = swap_case(p.b[sq_of(f, r)]);
    q.cstl = ((p.cstl & 3) << 2) | ((p.cstl >> 2) & 3);
    q.ep_f = p.ep_f;
    q.ep_r = (p.ep_f >= 0) ? (9 - p.ep_r) : -1;
    return q;
}

static uint8_t classify_col(const char* s, int len) {
    auto eq = [&](const char* t) { return static_cast<int>(std::strlen(t)) == len && std::memcmp(s, t, len) == 0; };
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

static int64_t calc_mult_cpr(const Pos& p, bool cb) {
    int fixp = (p.ep_f >= 0) ? 1 : 0;
    int wP = 0, wQ = 0, wR = 0, wB = 0, wLB = 0, wDB = 0, wN = 0;
    int bP = 0, bQ = 0, bR = 0, bB = 0, bLB = 0, bDB = 0, bN = 0;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r) {
            char c = p.b[sq_of(f, r)];
            bool lt = is_light_fr(f, r);
            switch (c) {
                case 'P': wP++; break; case 'Q': wQ++; break; case 'R': wR++; break; case 'N': wN++; break;
                case 'B': wB++; if (lt) wLB++; else wDB++; break;
                case 'p': bP++; break; case 'q': bQ++; break; case 'r': bR++; break; case 'n': bN++; break;
                case 'b': bB++; if (lt) bLB++; else bDB++; break;
            }
        }
    int caps = 32 - (2 + wP + wQ + wR + wB + wN + bP + bQ + bR + bB + bN);
    int wBp = cb ? (std::max(0, wLB - 1) + std::max(0, wDB - 1)) : std::max(0, wB - 2);
    int bBp = cb ? (std::max(0, bLB - 1) + std::max(0, bDB - 1)) : std::max(0, bB - 2);
    int wPr = std::max(0, wQ - 1) + std::max(0, wR - 2) + wBp + std::max(0, wN - 2);
    int bPr = std::max(0, bQ - 1) + std::max(0, bR - 2) + bBp + std::max(0, bN - 2);
    int wp = wP - fixp, bp = bP - fixp, np = 8 - fixp;
    if (wp < 0 || bp < 0 || wp + wPr > np || bp + bPr > np) return 0;
    int maxuwp = (np - bp - bPr) + caps - wPr, maxubp = (np - wp - wPr) + caps - bPr;
    if (maxuwp < 0 || maxubp < 0) return 0;
    int minopp = std::max(0, wP - maxuwp);

    auto cf = [&](int f, int role) {
        int cnt = 0;
        auto chk = [&](int i, int j) {
            if (p.b[sq_of(f, i)] != 'P' || p.b[sq_of(f, j)] != 'p') return;
            for (int k = i + 1; k < j; ++k)
                if (p.b[sq_of(f, k)] == 'P' || p.b[sq_of(f, k)] == 'p') return;
            cnt++;
        };
        if (role == 0) {
            for (int i = 2; i <= 6; ++i) for (int j = i + 1; j <= 7; ++j) chk(i, j);
        } else if (role == 1) {
            chk(5, 6); chk(5, 7);
        } else {
            chk(4, 5); chk(3, 5); chk(2, 5);
        }
        return cnt;
    };
    auto sp = [&](int wf, int bf) {
        int64_t dp[9]{};
        dp[0] = 1;
        for (int f = 0; f < 8; ++f) {
            int c = cf(f, f == wf ? 1 : (f == bf ? 2 : 0));
            if (c) for (int k = 7; k >= 0; --k) dp[k + 1] += dp[k] * c;
        }
        return minopp <= 8 ? dp[minopp] : 0;
    };
    if (!fixp) return sp(-1, -1);
    int bf = p.ep_f;
    if (p.b[sq_of(bf, 5)] != 'p' || p.b[sq_of(bf, 6)] != '.' || p.b[sq_of(bf, 7)] != '.') return 0;
    int64_t tot = 0;
    for (int df : {-1, 1}) {
        int wf = bf + df;
        if (wf >= 0 && wf <= 7 && p.b[sq_of(wf, 5)] == 'P') tot += sp(wf, bf);
    }
    return tot;
}

// Solve small symmetric positive-definite linear system A x = b (Gaussian elimination with pivoting)
static std::vector<double> solve_lin(std::vector<std::vector<double>> A, std::vector<double> b) {
    int n = static_cast<int>(b.size());
    for (int i = 0; i < n; ++i) {
        int piv = i;
        for (int j = i + 1; j < n; ++j)
            if (std::fabs(A[j][i]) > std::fabs(A[piv][i])) piv = j;
        std::swap(A[i], A[piv]);
        std::swap(b[i], b[piv]);
        double d = A[i][i];
        if (std::fabs(d) < 1e-30) continue;
        for (int j = i; j < n; ++j) A[i][j] /= d;
        b[i] /= d;
        for (int r = 0; r < n; ++r) {
            if (r == i) continue;
            double f = A[r][i];
            for (int j = i; j < n; ++j) A[r][j] -= f * A[i][j];
            b[r] -= f * b[i];
        }
    }
    return b;
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    auto t0 = std::chrono::steady_clock::now();

    // Optional exact cpr constants passed via --key val
    std::map<std::string, double> exact_cpr;
    for (int i = 1; i + 1 < argc; i += 2) {
        std::string k = argv[i];
        if (k.size() > 2 && k[0] == '-' && k[1] == '-') exact_cpr[k.substr(2)] = std::stod(argv[i + 1]);
    }

    // ------------------------------------------------------------------------
    // PART 1: Zero-False-Exclusion Audit on ALL 216,173 Legal Positions
    // Checks BOTH A2 (local + distant NTM check across all 18 cases) AND Mode B (wM+bM<=4 & all)!
    // ------------------------------------------------------------------------
    struct Corpus { const char* name; const char* path; bool req_leg; bool req_p1; };
    std::vector<Corpus> corpora = {
        {"Tromp 1M #1 (Texel.out.94903)",    "external/ChessPositionRanking/Texel.out.94903", true, false},
        {"Tromp 1M #2 (Texel.out.95544)",    "external/ChessPositionRanking/Texel.out.95544", true, false},
        {"Pilot 1e7 S2 (s2_results.txt)",    "D:/tools/runs/pilot1e7/results/s2_results.txt", true, false},
        {"Pilot 1e7 23 (pass1_summary.txt)", "experiments/022-pilot-unknowns/pass1_summary.txt", false, true},
        {"Pilot 10k (texel_final_out.txt)",  "experiments/009-pilot-10k/texel_final_out.txt", true, false},
        {"Tromp 100k Games",                 "external/ChessPositionRanking/sortedRnd100kLegalFENs", false, false},
    };

    auto eval_ntm_and_modeb = [](const Pos& pw, bool& adjk, bool& loc_chk, int& far_rays,
                                 bool& mb_fail_le4, bool& mb_fail_all) {
        const char* b = pw.b;
        int wkf = -1, wkr = -1, bkf = -1, bkr = -1, wTot = 0, bTot = 0;
        char col[8][6]{};
        int clen[8]{};
        for (int fl = 0; fl < 8; ++fl)
            for (int r = 1; r <= 8; ++r) {
                char c = b[sq_of(fl, r)];
                if (c == 'K') { wkf = fl; wkr = r; }
                else if (c == 'k') { bkf = fl; bkr = r; }
                if (c >= 'A' && c <= 'Z') { wTot++; if (c == 'P') col[fl][clen[fl]++] = 'W'; }
                else if (c >= 'a' && c <= 'z') { bTot++; if (c == 'p') col[fl][clen[fl]++] = 'B'; }
            }
        adjk = (std::max(std::abs(wkf - bkf), std::abs(wkr - bkr)) <= 1);
        loc_chk = false;
        if (bkr >= 3) {
            if (bkf > 0 && b[sq_of(bkf - 1, bkr - 1)] == 'P') loc_chk = true;
            if (bkf < 7 && b[sq_of(bkf + 1, bkr - 1)] == 'P') loc_chk = true;
        }
        static const int KN[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
        static const int OR[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
        static const int DI[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};
        for (auto& d : KN) { int fl = bkf + d[0], r = bkr + d[1]; if (fl >= 0 && fl < 8 && r >= 1 && r <= 8 && b[sq_of(fl, r)] == 'N') loc_chk = true; }
        for (auto& d : OR) { int fl = bkf + d[0], r = bkr + d[1]; if (fl >= 0 && fl < 8 && r >= 1 && r <= 8 && (b[sq_of(fl, r)] == 'Q' || b[sq_of(fl, r)] == 'R')) loc_chk = true; }
        for (auto& d : DI) { int fl = bkf + d[0], r = bkr + d[1]; if (fl >= 0 && fl < 8 && r >= 1 && r <= 8 && (b[sq_of(fl, r)] == 'Q' || b[sq_of(fl, r)] == 'B')) loc_chk = true; }
        far_rays = 0;
        for (auto& d : OR)
            for (int k = 1;; ++k) {
                int fl = bkf + k * d[0], r = bkr + k * d[1];
                if (fl < 0 || fl > 7 || r < 1 || r > 8) break;
                char c = b[sq_of(fl, r)];
                if (c != '.') { if (k >= 2 && (c == 'Q' || c == 'R')) far_rays++; break; }
            }
        for (auto& d : DI)
            for (int k = 1;; ++k) {
                int fl = bkf + k * d[0], r = bkr + k * d[1];
                if (fl < 0 || fl > 7 || r < 1 || r > 8) break;
                char c = b[sq_of(fl, r)];
                if (c != '.') { if (k >= 2 && (c == 'Q' || c == 'B')) far_rays++; break; }
            }
        int wM = 16 - wTot, bM = 16 - bTot;
        uint8_t role[8];
        for (int fl = 0; fl < 8; ++fl) role[fl] = classify_col(col[fl], clen[fl]);
        mb_fail_all = modeB_fail(role, wM, bM);
        mb_fail_le4 = (wM + bM <= 4) && mb_fail_all;
    };

    std::unordered_set<std::string> legal_1m;
    legal_1m.reserve(80000);
    std::string line;
    int64_t d1_n = 0, d1_fail = 0, tot_n = 0, tot_fail = 0;

    std::printf("=== PART 1: ZERO-FALSE-EXCLUSION AUDIT (A2 + MODE B) ON 216,173 LEGAL POSITIONS ===\n");
    for (size_t ci = 0; ci < corpora.size(); ++ci) {
        std::ifstream f(corpora[ci].path);
        if (!f.is_open()) {
            std::fprintf(stderr, "FATAL: cannot open legal corpus %s\n", corpora[ci].path);
            return 1;
        }
        int64_t cn = 0, fa2 = 0, fmb4 = 0, fmba = 0;
        while (std::getline(f, line)) {
            Pos p;
            std::string fen4;
            if (!parse_fen(line, p, &fen4, corpora[ci].req_leg, corpora[ci].req_p1)) continue;
            if (ci == 0) legal_1m.insert(fen4);
            cn++;
            Pos pw = flip_to_wtm(p);
            bool adjk = false, loc = false, mb4 = false, mba = false;
            int nfar = 0;
            eval_ntm_and_modeb(pw, adjk, loc, nfar, mb4, mba);
            if (adjk || loc || nfar > 0) fa2++;
            if (mb4) fmb4++;
            if (mba) fmba++;
        }
        if (cn == 0) {
            std::fprintf(stderr, "FATAL: 0 positions parsed from %s\n", corpora[ci].path);
            return 1;
        }
        std::printf("  %-34s n=%6lld  fails(A2_ntm=%lld, ModeB_le4=%lld, ModeB_all=%lld)\n",
                    corpora[ci].name, static_cast<long long>(cn), static_cast<long long>(fa2),
                    static_cast<long long>(fmb4), static_cast<long long>(fmba));
        if (ci < 5) { d1_n += cn; d1_fail += fa2 + fmb4 + fmba; }
        tot_n += cn;
        tot_fail += fa2 + fmb4 + fmba;
    }
    std::printf("SUBTOTAL D1 Proven-Legal: n=%lld, fails=%lld | GRAND TOTAL: n=%lld, fails=%lld\n\n",
                static_cast<long long>(d1_n), static_cast<long long>(d1_fail),
                static_cast<long long>(tot_n), static_cast<long long>(tot_fail));

    // ------------------------------------------------------------------------
    // PART 2: Full 1,000,000-Draw Exact HT Monte Carlo Validation & 4-Feature CV Audit
    // ------------------------------------------------------------------------
    const double N_CPR = 8.726713169886222032347729969256422370854716254e45;
    enum Metric {
        M_A2_O17_U = 0, M_A2_O17_S1, M_A2_O17_S2, M_A2_O17_B2,
        M_A2_ALL18_B2,
        M_MB_FAIL_U, M_MB_FAIL_S1, M_MB_FAIL_S2, M_MB_FAIL_B2,
        M_MB_PASS_000_B2,
        M_COMB_036_B2,
        M_BASE_033_B2,
        M_COUNT
    };
    static const char* MNAMES[M_COUNT] = {
        "a2_o17_U", "a2_o17_S1", "a2_o17_S2", "a2_o17_B2",
        "a2_all18_B2",
        "mb_fail_U", "mb_fail_S1", "mb_fail_S2", "mb_fail_B2",
        "mb_pass_000_B2",
        "comb_036_B2",
        "base_033_B2"
    };
    double sum1[M_COUNT]{}, sum2[M_COUNT]{};

    // Control-variate moments on 1M draws:
    // Y = 1_{legal} * (1 / m_tromp_cpr) * N_CPR? Wait: Tromp 1M sample draws uniformly from the
    // urposition space (so each draw u has weight 1/m_tromp_cpr for a unique position x, and E[1/m_tromp * 1_{legal}] * N_CPR = |L|!).
    // More directly, for any zero-ranker feature Z(u) whose exact urposition sum E[Z]*N_CPR is KNOWN:
    //   Z0 = wbc * 1_{local}
    //   Z1 = wbc * 1_{000 & local} * far_rays
    //   Z2 = wbc * 1_{000 & local} * C(far_rays, 2)
    //   Z3 = wbc * 1_{000 & local & mb_fail_le4} * H0(far_rays)   [4th CV: Mode B!]
    //   Z4 = wbc * 1_{o17 & local} * (far_rays - C(far_rays, 2))  [5th CV: A2 other17!]
    // Target Y = (1_{legal} / m_tromp_cpr) (exact Horvitz-Thompson estimator of |L| / N_CPR!).
    constexpr int NCV = 5;
    double y_sum = 0, y_sum2 = 0;
    double z_sum[NCV]{}, yz_sum[NCV]{}, zz_sum[NCV][NCV]{};

    std::ifstream fin("external/ChessPositionRanking/sortedRnd1mFENs");
    if (!fin.is_open()) {
        std::fprintf(stderr, "FATAL: cannot open external/ChessPositionRanking/sortedRnd1mFENs\n");
        return 1;
    }
    int64_t n = 0, n_leg_hit = 0;
    while (std::getline(fin, line)) {
        if (line.empty()) continue;
        Pos p;
        std::string fen4;
        if (!parse_fen(line, p, &fen4)) continue;
        n++;
        bool is_leg = (legal_1m.find(fen4) != legal_1m.end());
        if (is_leg) n_leg_hit++;

        Pos pw = flip_to_wtm(p);
        int64_t m_tr = calc_mult_cpr(pw, false);
        int64_t m_bc = calc_mult_cpr(pw, true);
        double y = (is_leg && m_tr > 0) ? (1.0 / static_cast<double>(m_tr)) : 0.0;

        double vals[M_COUNT]{};
        double zv[NCV]{};

        if (m_tr > 0 && m_bc > 0) {
            double wbc = static_cast<double>(m_bc) / static_cast<double>(m_tr);
            bool adjk = false, loc = false, mb4 = false, mba = false;
            int a = 0;
            eval_ntm_and_modeb(pw, adjk, loc, a, mb4, mba);
            if (!adjk && !loc) {
                bool is000 = (pw.cstl == 0 && pw.ep_f < 0);
                double s1 = static_cast<double>(a);
                double s2 = 0.5 * a * (a - 1);
                double h0 = 1.0 - s1 + s2;
                if (!is000) {
                    vals[M_A2_O17_U] = wbc;
                    vals[M_A2_O17_S1] = wbc * s1;
                    vals[M_A2_O17_S2] = wbc * s2;
                    vals[M_A2_O17_B2] = wbc * h0;
                    vals[M_A2_ALL18_B2] = wbc * h0;
                    vals[M_COMB_036_B2] = wbc * h0;
                    vals[M_BASE_033_B2] = wbc;
                } else {
                    vals[M_A2_ALL18_B2] = wbc * h0;
                    vals[M_BASE_033_B2] = wbc * h0;
                    if (mb4) {
                        vals[M_MB_FAIL_U] = wbc;
                        vals[M_MB_FAIL_S1] = wbc * s1;
                        vals[M_MB_FAIL_S2] = wbc * s2;
                        vals[M_MB_FAIL_B2] = wbc * h0;
                    } else {
                        vals[M_MB_PASS_000_B2] = wbc * h0;
                        vals[M_COMB_036_B2] = wbc * h0;
                    }
                }
                zv[0] = wbc;
                if (is000) {
                    zv[1] = wbc * s1;
                    zv[2] = wbc * s2;
                    if (mb4) zv[3] = wbc * h0;
                } else {
                    zv[4] = wbc * (s1 - s2);
                }
            }
        }

        for (int m = 0; m < M_COUNT; ++m) {
            sum1[m] += vals[m];
            sum2[m] += vals[m] * vals[m];
        }
        y_sum += y;
        y_sum2 += y * y;
        for (int i = 0; i < NCV; ++i) {
            z_sum[i] += zv[i];
            yz_sum[i] += y * zv[i];
            for (int j = i; j < NCV; ++j) zz_sum[i][j] += zv[i] * zv[j];
        }
    }
    for (int i = 0; i < NCV; ++i) for (int j = 0; j < i; ++j) zz_sum[i][j] = zz_sum[j][i];

    std::printf("=== PART 2: FULL 1,000,000-DRAW EXACT HT MONTE CARLO CHECK (n=%lld, legal_hits=%lld) ===\n",
                static_cast<long long>(n), static_cast<long long>(n_leg_hit));
    std::printf("  %-16s  %14s  %13s  %14s  %8s\n", "Metric", "MC_HT_Mean", "MC_SE", "Exact_CPR", "z-score");
    for (int m = 0; m < M_COUNT; ++m) {
        double mean = sum1[m] / n;
        double var = (sum2[m] / n) - mean * mean;
        double est = mean * N_CPR;
        double se = std::sqrt(std::max(0.0, var) / n) * N_CPR;
        auto it = exact_cpr.find(MNAMES[m]);
        if (it != exact_cpr.end()) {
            double z = (se > 0) ? ((est - it->second) / se) : 0.0;
            std::printf("  %-16s  %14.6e  %13.4e  %14.6e  %+7.2f\n", MNAMES[m], est, se, it->second, z);
        } else {
            std::printf("  %-16s  %14.6e  %13.4e  %14s  %8s\n", MNAMES[m], est, se, "(not given)", "-");
        }
    }

    // Part 3: Control-Variate Variance Reduction Audit (3-feat 033 vs 4-feat +ModeB vs 5-feat +ModeB+A2)
    double y_mean = y_sum / n;
    double var_y = (y_sum2 / n) - y_mean * y_mean;
    auto eval_cv = [&](const char* label, const std::vector<int>& idxs) {
        int k = static_cast<int>(idxs.size());
        std::vector<std::vector<double>> C(k, std::vector<double>(k, 0.0));
        std::vector<double> c(k, 0.0);
        for (int i = 0; i < k; ++i) {
            int ii = idxs[i];
            double mi = z_sum[ii] / n;
            c[i] = (yz_sum[ii] / n) - y_mean * mi;
            for (int j = 0; j < k; ++j) {
                int jj = idxs[j];
                double mj = z_sum[jj] / n;
                C[i][j] = (zz_sum[ii][jj] / n) - mi * mj;
            }
        }
        auto beta = solve_lin(C, c);
        double explained = 0.0;
        for (int i = 0; i < k; ++i) explained += beta[i] * c[i];
        double r2 = explained / var_y;
        double vr = 1.0 / (1.0 - r2);
        std::printf("  %-44s  R2=%7.4f  VR=%6.3fx  SE_ratio=%6.4f\n",
                    label, r2, vr, std::sqrt(1.0 - r2));
    };
    std::printf("\n=== PART 3: ZERO-RANKER CONTROL-VARIATE VARIANCE REDUCTION ON 1M LEGAL INDICATOR ===\n");
    std::printf("  HT raw |L| est = %.6e +/- %.4e (1-sigma)\n", y_mean * N_CPR, std::sqrt(var_y / n) * N_CPR);
    eval_cv("1-feat (033 local only: Z0)",               {0});
    eval_cv("3-feat (033 Bonf-2: Z0, S1_000, S2_000)",   {0, 1, 2});
    eval_cv("4-feat (036 +ModeB: Z0, S1, S2, B2_fail)",  {0, 1, 2, 3});
    eval_cv("5-feat (036 +ModeB +A2_o17: Z0..Z4)",       {0, 1, 2, 3, 4});

    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("\nELAPSED_SEC %.3f\n", sec);
    return 0;
}
