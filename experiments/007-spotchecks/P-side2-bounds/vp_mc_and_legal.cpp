/*
 * V-P (verifier-bounds) Clean-Room Monte Carlo & Legal-Corpus Auditor (vp_mc_and_legal.cpp)
 *
 * Completely independent FEN parser, multiplicity calculator (m_tromp & m_BC for both
 * 'cpr' and 'head' EP tables), and check/ray feature extractor.
 *
 * Modes:
 *   --mc <sortedRnd1mFENs> [--spot <out.tsv>]
 *       Evaluates all 1,000,000 draws of Tromp's uniform cpr sample, computing unbiased
 *       empirical estimates + SEs + 95% CIs for N_BC, N_adjK, N_local, S1, S2, Bonf2,
 *       K_far==0 (both full space and case-000 no-castling/no-EP slice, plus hybrid).
 *       Verifies m_tromp(head) == num1 on all 1,000,000 rows and optionally dumps
 *       5,000 strided rows for independent python-chess cross-checking.
 *   --legal <file1> [<file2> ...]
 *       Reads 'FEN(6 fields) legal: ...' lines (stdin if '-'), checks 0 false exclusions
 *       under BC(head), adjK, local NTM check, and distant NTM check (K_far == 0).
 *
 * Compute budget compliance: 1 thread, SetPriorityClass(BELOW_NORMAL_PRIORITY_CLASS).
 */

#include <windows.h>
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using u64 = uint64_t;
using i64 = int64_t;

static constexpr double N_CPR = 8.726713169886222032347729969256422370854716254e45;

static inline bool sq_light(int f, int r) { return ((f + r) & 1) == 0; }

struct PosInfo {
    char b[8][9]; // [f in 0..7][r in 1..8], '.' if empty
    char stm;     // 'w' or 'b'
    std::string cas;
    std::string ep;
    int wkf, wkr, bkf, bkr;
};

static bool parse_fen4(const std::string& board_s, const std::string& stm_s,
                       const std::string& cas_s, const std::string& ep_s, PosInfo& p) {
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r) p.b[f][r] = '.';
    p.wkf = p.wkr = p.bkf = p.bkr = -1;
    int r = 8, f = 0;
    for (char ch : board_s) {
        if (ch == '/') {
            if (f != 8) return false;
            --r; f = 0;
        } else if (ch >= '1' && ch <= '8') {
            f += (ch - '0');
        } else {
            if (f >= 8 || r < 1) return false;
            p.b[f][r] = ch;
            if (ch == 'K') { p.wkf = f; p.wkr = r; }
            else if (ch == 'k') { p.bkf = f; p.bkr = r; }
            ++f;
        }
    }
    if (r != 1 || f != 8) return false;
    if (stm_s.size() != 1 || (stm_s[0] != 'w' && stm_s[0] != 'b')) return false;
    p.stm = stm_s[0];
    p.cas = cas_s;
    p.ep = ep_s;
    return (p.wkf >= 0 && p.bkf >= 0);
}

static u64 esym(const int c[8], int k) {
    if (k < 0 || k > 8) return 0;
    u64 e[9] = {};
    e[0] = 1;
    for (int f = 0; f < 8; ++f) {
        for (int j = k; j >= 1; --j) {
            e[j] += e[j - 1] * (u64)c[f];
        }
    }
    return e[k];
}

// Compute Tromp/BC urposition multiplicity for rule_colour in {false=tromp, true=colour}
// and head_ep in {false=cpr, true=head}.
static u64 compute_mult(const PosInfo& p, bool rule_colour, bool head_ep) {
    bool hasK = p.cas.find('K') != std::string::npos;
    bool hasQ = p.cas.find('Q') != std::string::npos;
    bool hask = p.cas.find('k') != std::string::npos;
    bool hasq = p.cas.find('q') != std::string::npos;
    int fixwr = (int)hasK + (int)hasQ;
    int fixbr = (int)hask + (int)hasq;

    if (fixwr && p.b[4][1] != 'K') return 0;
    if (hasK && p.b[7][1] != 'R') return 0;
    if (hasQ && p.b[0][1] != 'R') return 0;
    if (fixbr && p.b[4][8] != 'k') return 0;
    if (hask && p.b[7][8] != 'r') return 0;
    if (hasq && p.b[0][8] != 'r') return 0;

    int fixp = (p.ep == "-") ? 0 : 1;

    int wP = 0, bP = 0, wQ = 0, wR = 0, wBL = 0, wBD = 0, wN = 0, wK = 0;
    int bQ = 0, bR = 0, bBL = 0, bBD = 0, bN = 0, bK = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            char ch = p.b[f][r];
            if (ch == '.') continue;
            if ((ch == 'P' || ch == 'p') && (r == 1 || r == 8)) return 0;
            bool lt = sq_light(f, r);
            switch (ch) {
                case 'P': ++wP; break; case 'p': ++bP; break;
                case 'Q': ++wQ; break; case 'q': ++bQ; break;
                case 'R': ++wR; break; case 'r': ++bR; break;
                case 'B': if (lt) ++wBL; else ++wBD; break;
                case 'b': if (lt) ++bBL; else ++bBD; break;
                case 'N': ++wN; break; case 'n': ++bN; break;
                case 'K': ++wK; break; case 'k': ++bK; break;
                default: return 0;
            }
        }
    }
    if (wK != 1 || bK != 1) return 0;

    auto proms = [&](int Q, int R, int BL, int BD, int N) {
        int bp = rule_colour ? (std::max(BL - 1, 0) + std::max(BD - 1, 0)) : std::max(BL + BD - 2, 0);
        return std::max(Q - 1, 0) + std::max(R - 2, 0) + bp + std::max(N - 2, 0);
    };
    int wpr = proms(wQ, wR, wBL, wBD, wN);
    int bpr = proms(bQ, bR, bBL, bBD, bN);
    int wp = wP - fixp, bp = bP - fixp;
    int np = 8 - fixp;
    if (wp < 0 || bp < 0 || wp + wpr > np || bp + bpr > np) return 0;

    int menW = wK + wQ + wR + wBL + wBD + wN + wP;
    int menB = bK + bQ + bR + bBL + bBD + bN + bP;
    int caps = 32 - menW - menB;
    int maxuwp = (np - bp - bpr) + caps - wpr;
    int maxubp = (np - wp - wpr) + caps - bpr;
    if (maxuwp < 0 || maxubp < 0) return 0;
    int minopp = std::max(0, fixp + wp - maxuwp);

    // EP capturer choices: vector of (ep_f1, ep_r1, ep_f2, ep_r2)
    struct EpChoice { int f1, r1, f2, r2; }; // -1 if none
    std::vector<EpChoice> choices;
    if (fixp == 0) {
        choices.push_back({-1, -1, -1, -1});
    } else {
        if (p.ep.size() != 2) return 0;
        int x = p.ep[0] - 'a';
        int er = p.ep[1] - '0';
        if (x < 0 || x >= 8) return 0;
        if (p.stm == 'w') {
            if (er != 6) return 0;
            if (p.b[x][5] != 'p' || p.b[x][6] != '.' || p.b[x][7] != '.') return 0;
            for (int wf : {x - 1, x + 1}) {
                if (wf >= 0 && wf < 8 && p.b[wf][5] == 'P') {
                    choices.push_back({wf, 5, x, 5});
                }
            }
        } else {
            if (er != 3) return 0;
            if (p.b[x][4] != 'P' || p.b[x][3] != '.' || p.b[x][2] != '.') return 0;
            for (int bf : {x - 1, x + 1}) {
                if (bf >= 0 && bf < 8 && p.b[bf][4] == 'p') {
                    choices.push_back({x, 4, bf, 4});
                }
            }
        }
    }

    u64 total = 0;
    for (const auto& ch : choices) {
        int c[8] = {};
        for (int f = 0; f < 8; ++f) {
            int pranks[6];
            char pcols[6];
            int npf = 0;
            for (int r = 2; r <= 7; ++r) {
                char x = p.b[f][r];
                if (x == 'P' || x == 'p') {
                    pranks[npf] = r;
                    pcols[npf] = x;
                    ++npf;
                }
            }
            int cnt = 0;
            for (int i = 0; i + 1 < npf; ++i) {
                if (pcols[i] == 'P' && pcols[i + 1] == 'p') {
                    if (!head_ep && (f == ch.f1 || f == ch.f2)) {
                        int req_r = (f == ch.f1) ? ch.r1 : ch.r2;
                        if (pranks[i] != req_r && pranks[i + 1] != req_r) continue;
                    }
                    ++cnt;
                }
            }
            c[f] = cnt;
        }
        total += esym(c, minopp);
    }
    return total;
}

struct CheckFeats {
    bool adjK;
    bool localNTM; // pawn, knight, or adjacent Q/R/B attacking NTM king (NOT counting king!)
    int k_far;     // number of rays with distant (d >= 2) Q/R/B check on NTM king
};

static CheckFeats eval_checks(const PosInfo& p) {
    CheckFeats cf{};
    cf.adjK = (std::max(std::abs(p.wkf - p.bkf), std::abs(p.wkr - p.bkr)) == 1);

    // Side NOT to move king
    bool wtm = (p.stm == 'w');
    int kf = wtm ? p.bkf : p.wkf;
    int kr = wtm ? p.bkr : p.wkr;
    char attP = wtm ? 'P' : 'p';
    char attN = wtm ? 'N' : 'n';
    char attB = wtm ? 'B' : 'b';
    char attR = wtm ? 'R' : 'r';
    char attQ = wtm ? 'Q' : 'q';

    // Pawn attacks on NTM king
    int pr = wtm ? (kr - 1) : (kr + 1);
    if (pr >= 1 && pr <= 8) {
        if (kf - 1 >= 0 && p.b[kf - 1][pr] == attP) cf.localNTM = true;
        if (kf + 1 < 8  && p.b[kf + 1][pr] == attP) cf.localNTM = true;
    }

    // Knight attacks on NTM king
    static const int KDF[8] = {-2, -2, -1, -1, 1, 1, 2, 2};
    static const int KDR[8] = {-1, 1, -2, 2, -2, 2, -1, 1};
    for (int i = 0; i < 8; ++i) {
        int nf = kf + KDF[i], nr = kr + KDR[i];
        if (nf >= 0 && nf < 8 && nr >= 1 && nr <= 8 && p.b[nf][nr] == attN) cf.localNTM = true;
    }

    // 8 rays: 4 orth + 4 diag
    static const int RDF[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int RDR[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    cf.k_far = 0;
    for (int ri = 0; ri < 8; ++ri) {
        bool orth = (ri < 4);
        int d = 1;
        while (true) {
            int nf = kf + RDF[ri] * d, nr = kr + RDR[ri] * d;
            if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
            char ch = p.b[nf][nr];
            if (ch != '.') {
                bool is_att = (ch == attQ) || (orth ? (ch == attR) : (ch == attB));
                if (is_att) {
                    if (d == 1) cf.localNTM = true;
                    else ++cf.k_far;
                }
                break;
            }
            ++d;
        }
    }
    return cf;
}

struct Stat {
    std::string name;
    double sum = 0.0;
    double sum2 = 0.0;
    void add(double x) { sum += x; sum2 += x * x; }
    void print(u64 n) const {
        double mean = sum / (double)n;
        double var = std::max(0.0, sum2 / (double)n - mean * mean);
        double se_m = std::sqrt(var / (double)n);
        double est = N_CPR * mean;
        double se = N_CPR * se_m;
        double lo = est - 1.96 * se;
        double hi = est + 1.96 * se;
        std::printf("  %-24s mean=%10.7f  est=%14.6e  SE=%11.4e  95%%CI=[%13.6e, %13.6e]\n",
                    name.c_str(), mean, est, se, lo, hi);
    }
};

static int run_mc(const std::string& path, const std::string& spot_path) {
    auto t0 = std::chrono::steady_clock::now();
    std::ifstream in(path);
    if (!in) { std::cerr << "Cannot open " << path << "\n"; return 1; }
    std::ofstream spot;
    if (!spot_path.empty()) {
        spot.open(spot_path);
        spot << "row\tfen4\tnum1\tm_tromp_head\tm_tromp_cpr\tm_bc_cpr\tadjK\tlocalNTM\tk_far\n";
    }

    Stat s_bc{"N_BC(cpr)"}, s_adjk{"N_adjK(cpr)"}, s_loc{"N_local(cpr)"},
         s_s1{"S1(cpr,all)"}, s_s2{"S2(cpr,all)"}, s_b2{"N_bonf2(cpr,all)"},
         s_exact_ntm{"N_ntm0(cpr,all)"},
         s_loc000{"U_local(000)"}, s_s1_000{"S1(000)"}, s_s2_000{"S2(000)"},
         s_b2_000{"Bonf2(000)"}, s_ntm0_000{"Exact_ntm0(000)"},
         s_hybrid{"N_hybrid(Bonf2_000+Loc17)"},
         s_loc_other17{"N_local(other17)"}, s_s1_other17{"S1(other17)"}, s_s2_other17{"S2(other17)"};

    u64 n = 0, num1_mismatch = 0, c6_diff = 0, zero_mcpr = 0;
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream iss(line);
        std::string b, stm, cas, ep, s_num0, s_num1;
        if (!(iss >> b >> stm >> cas >> ep >> s_num0 >> s_num1)) continue;
        ++n;
        u64 num1 = std::stoull(s_num1);
        PosInfo p;
        bool ok = parse_fen4(b, stm, cas, ep, p);
        assert(ok);

        u64 m_th = compute_mult(p, false, true);
        u64 m_tc = compute_mult(p, false, false);
        u64 m_bc = compute_mult(p, true, false);
        if (m_th != num1) ++num1_mismatch;
        if (m_tc != m_th) ++c6_diff;
        if (m_tc == 0) { ++zero_mcpr; continue; }

        CheckFeats cf = eval_checks(p);
        double z_bc = (double)m_bc / (double)m_tc;
        double z_adjk = (!cf.adjK) ? z_bc : 0.0;
        double z_loc = (!cf.adjK && !cf.localNTM) ? z_bc : 0.0;
        double kf = (double)cf.k_far;
        double kf2 = (double)(cf.k_far * (cf.k_far - 1) / 2);
        double bonf2_fac = 1.0 - kf + kf2;
        double ntm0_fac = (cf.k_far == 0) ? 1.0 : 0.0;
        bool is000 = (cas == "-" && ep == "-");

        s_bc.add(z_bc);
        s_adjk.add(z_adjk);
        s_loc.add(z_loc);
        s_s1.add(z_loc * kf);
        s_s2.add(z_loc * kf2);
        s_b2.add(z_loc * bonf2_fac);
        s_exact_ntm.add(z_loc * ntm0_fac);

        if (is000) {
            s_loc000.add(z_loc);
            s_s1_000.add(z_loc * kf);
            s_s2_000.add(z_loc * kf2);
            s_b2_000.add(z_loc * bonf2_fac);
            s_ntm0_000.add(z_loc * ntm0_fac);
            s_hybrid.add(z_loc * bonf2_fac);
            s_loc_other17.add(0.0);
            s_s1_other17.add(0.0);
            s_s2_other17.add(0.0);
        } else {
            s_loc000.add(0.0);
            s_s1_000.add(0.0);
            s_s2_000.add(0.0);
            s_b2_000.add(0.0);
            s_ntm0_000.add(0.0);
            s_hybrid.add(z_loc);
            s_loc_other17.add(z_loc);
            s_s1_other17.add(z_loc * kf);
            s_s2_other17.add(z_loc * kf2);
        }

        if (spot.is_open() && (n % 200 == 0)) {
            spot << n << '\t' << b << ' ' << stm << ' ' << cas << ' ' << ep << '\t'
                 << num1 << '\t' << m_th << '\t' << m_tc << '\t' << m_bc << '\t'
                 << (int)cf.adjK << '\t' << (int)cf.localNTM << '\t' << cf.k_far << '\n';
        }
    }

    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("=== V-P Clean-Room Full 1M Monte Carlo Audit (n=%llu, %.2fs) ===\n",
                (unsigned long long)n, sec);
    std::printf("  m_tromp(head) != num1 : %llu\n", (unsigned long long)num1_mismatch);
    std::printf("  m_tromp(cpr) != head  : %llu (C6 EP slice; V-H reference = 16)\n", (unsigned long long)c6_diff);
    std::printf("  m_tromp(cpr) == 0     : %llu\n", (unsigned long long)zero_mcpr);
    s_bc.print(n);
    s_adjk.print(n);
    s_loc.print(n);
    s_s1.print(n);
    s_s2.print(n);
    s_b2.print(n);
    s_exact_ntm.print(n);
    std::printf("  --- Case 000 (no-castling, no-EP) & Complement (17 castling/EP slices) ---\n");
    s_loc000.print(n);
    s_s1_000.print(n);
    s_s2_000.print(n);
    s_b2_000.print(n);
    s_ntm0_000.print(n);
    s_loc_other17.print(n);
    s_s1_other17.print(n);
    s_s2_other17.print(n);
    s_hybrid.print(n);
    return 0;
}

static int run_legal(const std::vector<std::string>& paths) {
    auto t0 = std::chrono::steady_clock::now();
    u64 tot_legal = 0, fail_bc = 0, fail_adjk = 0, fail_loc = 0, fail_far = 0;

    auto process_stream = [&](std::istream& in, const std::string& label) {
        u64 cnt = 0, f_bc = 0, f_ak = 0, f_loc = 0, f_far = 0;
        std::string line;
        while (std::getline(in, line)) {
            if (line.find(" legal:") == std::string::npos) continue;
            std::istringstream iss(line);
            std::string b, stm, cas, ep, hm, fm, verdict;
            if (!(iss >> b >> stm >> cas >> ep >> hm >> fm >> verdict)) continue;
            if (verdict != "legal:") continue;
            ++cnt;
            PosInfo p;
            bool ok = parse_fen4(b, stm, cas, ep, p);
            assert(ok);
            u64 m_bh = compute_mult(p, true, true);
            CheckFeats cf = eval_checks(p);
            if (m_bh == 0) { ++f_bc; std::cerr << "FAIL BC(head): " << b << " " << stm << " " << cas << " " << ep << "\n"; }
            if (cf.adjK)   { ++f_ak; std::cerr << "FAIL adjK: " << b << " " << stm << " " << cas << " " << ep << "\n"; }
            if (cf.localNTM) { ++f_loc; std::cerr << "FAIL localNTM: " << b << " " << stm << " " << cas << " " << ep << "\n"; }
            if (cf.k_far > 0) { ++f_far; std::cerr << "FAIL farNTM: " << b << " " << stm << " " << cas << " " << ep << "\n"; }
        }
        std::printf("  %-52s n=%6llu  fail_BC=%llu  fail_adjK=%llu  fail_local=%llu  fail_far=%llu\n",
                    label.c_str(), (unsigned long long)cnt,
                    (unsigned long long)f_bc, (unsigned long long)f_ak,
                    (unsigned long long)f_loc, (unsigned long long)f_far);
        tot_legal += cnt; fail_bc += f_bc; fail_adjk += f_ak; fail_loc += f_loc; fail_far += f_far;
    };

    std::printf("=== V-P Clean-Room Proven-Legal Corpus Zero-False-Exclusion Audit ===\n");
    for (const auto& path : paths) {
        if (path == "-") {
            process_stream(std::cin, "<stdin>");
        } else {
            std::ifstream in(path);
            if (!in) { std::cerr << "Cannot open " << path << "\n"; return 1; }
            process_stream(in, path);
        }
    }
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("  TOTAL: n=%llu  fail_BC=%llu  fail_adjK=%llu  fail_local=%llu  fail_far=%llu  [%.2fs]\n",
                (unsigned long long)tot_legal, (unsigned long long)fail_bc,
                (unsigned long long)fail_adjk, (unsigned long long)fail_loc,
                (unsigned long long)fail_far, sec);
    return (fail_bc + fail_adjk + fail_loc + fail_far == 0) ? 0 : 2;
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    if (argc < 3) {
        std::cerr << "Usage: vp_mc_and_legal --mc <fens> [--spot <out.tsv>] | --legal <files...>\n";
        return 1;
    }
    std::string cmd = argv[1];
    if (cmd == "--mc") {
        std::string fens = argv[2];
        std::string spot;
        for (int i = 3; i + 1 < argc; ++i)
            if (std::string(argv[i]) == "--spot") spot = argv[i + 1];
        return run_mc(fens, spot);
    } else if (cmd == "--legal") {
        std::vector<std::string> files;
        for (int i = 2; i < argc; ++i) files.push_back(argv[i]);
        return run_legal(files);
    }
    std::cerr << "Unknown cmd: " << cmd << "\n";
    return 1;
}
