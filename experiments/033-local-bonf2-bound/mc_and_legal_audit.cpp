// Monte Carlo cross-check on Tromp's 1M sample (sortedRnd1mFENs) AND
// Zero-false-exclusion audit on all 116,173 D1 proven-legal positions (+ 100k random games).
//
// Computes exact urposition multiplicities (both cpr and head EP tables, both tromp and colour
// bishop rules), adjK, localNTM, and K_far on every position, verifying:
// 1. m_tromp_head == num1 on all 1,000,000 draws of sortedRnd1mFENs (0 mismatches).
// 2. Empirical Horvitz-Thompson means on sortedRnd1mFENs match our exact C++ integer counts
//    N_BC(cpr), N_adjK(cpr), N_local(cpr), S1(cpr), S2(cpr), N_bonf2(cpr) (both case 000 and
//    full 18-case space) within sampling error, with exact z-scores.
// 3. 0 false exclusions across all 116,173 D1 proven-legal positions and 100,000 random games.

#define NOMINMAX
#include <windows.h>

#include <algorithm>
#include <array>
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
static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }  // f in 0..7, r in 1..8

struct Pos {
    char b[64];       // indexed by sq_of(f, r), '.' for empty
    bool wtm = true;
    int cstl = 0;     // bit0=K, bit1=Q, bit2=k, bit3=q
    int ep_f = -1;    // 0..7 if ep set, else -1
    int ep_r = -1;    // 6 if wtm, 3 if btm
    int num1 = 0;     // field 6 if present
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
    } else {
        p.ep_f = ep[0] - 'a';
        p.ep_r = ep[1] - '0';
    }
    return true;
}

// Normalize to WTM via exact flip bijection (vertical mirror + colour swap)
static Pos normalize_wtm(const Pos& in) {
    if (in.wtm) return in;
    Pos out;
    out.wtm = true;
    out.num1 = in.num1;
    for (int r = 1; r <= 8; ++r) {
        for (int f = 0; f < 8; ++f) {
            out.b[sq_of(f, 9 - r)] = swap_case(in.b[sq_of(f, r)]);
        }
    }
    out.cstl = ((in.cstl & 3) << 2) | ((in.cstl >> 2) & 3);
    if (in.ep_f >= 0) {
        out.ep_f = in.ep_f;
        out.ep_r = 9 - in.ep_r;  // rank 3 -> rank 6
    } else {
        out.ep_f = -1;
        out.ep_r = -1;
    }
    return out;
}

// Exact multiplicity on WTM-normalized position
static int64_t calc_mult(const Pos& p, bool colour_rule, bool head_tables) {
    int fixwr = ((p.cstl & 1) ? 1 : 0) + ((p.cstl & 2) ? 1 : 0);
    int fixbr = ((p.cstl & 4) ? 1 : 0) + ((p.cstl & 8) ? 1 : 0);
    int fixp = (p.ep_f >= 0) ? 1 : 0;

    int wP = -fixp, bP = -fixp;
    int wQ = 0, wR = -fixwr, wLB = 0, wDB = 0, wN = 0;
    int bQ = 0, bR = -fixbr, bLB = 0, bDB = 0, bN = 0;

    for (int r = 1; r <= 8; ++r) {
        for (int f = 0; f < 8; ++f) {
            char ch = p.b[sq_of(f, r)];
            bool lt = is_light_fr(f, r);
            switch (ch) {
                case 'P': wP++; break;
                case 'p': bP++; break;
                case 'Q': wQ++; break;
                case 'q': bQ++; break;
                case 'R': wR++; break;
                case 'r': bR++; break;
                case 'N': wN++; break;
                case 'n': bN++; break;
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

    // Count consecutive opposing pairs (P below p) per file
    // Also record pairs using specific rank 5 white or black pawn for cpr EP filtering
    struct Pair { int wr, br; };
    std::array<std::vector<Pair>, 8> file_pairs;
    for (int f = 0; f < 8; ++f) {
        int last_w = -1;
        for (int r = 2; r <= 7; ++r) {
            char ch = p.b[sq_of(f, r)];
            if (ch == 'P') {
                last_w = r;
            } else if (ch == 'p') {
                if (last_w != -1) {
                    file_pairs[f].push_back({last_w, r});
                    last_w = -1;
                }
            }
        }
    }

    auto poly_coeff = [&](const std::array<int, 8>& cnts, int k) -> int64_t {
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

    if (fixp == 0) {
        std::array<int, 8> cnts{};
        for (int f = 0; f < 8; ++f) cnts[f] = static_cast<int>(file_pairs[f].size());
        return poly_coeff(cnts, minOpp);
    }

    // fixp == 1 (WTM: black pawn at (bf, 5), (bf, 6) and (bf, 7) empty)
    int bf = p.ep_f;
    if (p.ep_r != 6 || p.b[sq_of(bf, 5)] != 'p' || p.b[sq_of(bf, 6)] != '.' ||
        p.b[sq_of(bf, 7)] != '.') {
        return 0;
    }
    int64_t total = 0;
    for (int df : {-1, 1}) {
        int wf = bf + df;
        if (wf < 0 || wf > 7) continue;
        if (p.b[sq_of(wf, 5)] != 'P') continue;
        std::array<int, 8> cnts{};
        for (int f = 0; f < 8; ++f) {
            if (head_tables || (f != wf && f != bf)) {
                cnts[f] = static_cast<int>(file_pairs[f].size());
            } else if (f == wf) {
                int c = 0;
                for (const auto& pr : file_pairs[f]) if (pr.wr == 5) c++;
                cnts[f] = c;
            } else {
                int c = 0;
                for (const auto& pr : file_pairs[f]) if (pr.br == 5) c++;
                cnts[f] = c;
            }
        }
        total += poly_coeff(cnts, minOpp);
    }
    return total;
}

struct AttackInfo {
    bool adjK = false;
    bool localNTM = false;
    int k_far = 0;
};

static AttackInfo analyze_attacks_wtm(const Pos& p) {
    int wkf = -1, wkr = -1, bkf = -1, bkr = -1;
    for (int r = 1; r <= 8; ++r) {
        for (int f = 0; f < 8; ++f) {
            char ch = p.b[sq_of(f, r)];
            if (ch == 'K') { wkf = f; wkr = r; }
            else if (ch == 'k') { bkf = f; bkr = r; }
        }
    }
    AttackInfo info;
    if (std::max(std::abs(wkf - bkf), std::abs(wkr - bkr)) <= 1) info.adjK = true;

    // Local White pawn check on bK: (bkf +- 1, bkr - 1)
    if (bkr >= 3) {
        if (bkf > 0 && p.b[sq_of(bkf - 1, bkr - 1)] == 'P') info.localNTM = true;
        if (bkf < 7 && p.b[sq_of(bkf + 1, bkr - 1)] == 'P') info.localNTM = true;
    }

    // Local White knight check on bK
    static const int NDF[8] = {1, 2, 2, 1, -1, -2, -2, -1};
    static const int NDR[8] = {2, 1, -1, -2, -2, -1, 1, 2};
    for (int i = 0; i < 8; ++i) {
        int nf = bkf + NDF[i], nr = bkr + NDR[i];
        if (nf >= 0 && nf < 8 && nr >= 1 && nr <= 8 && p.b[sq_of(nf, nr)] == 'N') {
            info.localNTM = true;
        }
    }

    // 8 rays: adjacent sliders (d=1) -> localNTM; distant sliders (d>=2) -> k_far
    static const int DF[8] = {1, -1, 0, 0, 1, 1, -1, -1};
    static const int DR[8] = {0, 0, 1, -1, 1, -1, 1, -1};
    for (int ray = 0; ray < 8; ++ray) {
        bool is_orth = (ray < 4);
        for (int d = 1; d <= 7; ++d) {
            int nf = bkf + DF[ray] * d;
            int nr = bkr + DR[ray] * d;
            if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
            char ch = p.b[sq_of(nf, nr)];
            if (ch != '.') {
                bool attacks = (ch == 'Q') || (is_orth && ch == 'R') || (!is_orth && ch == 'B');
                if (attacks) {
                    if (d == 1) info.localNTM = true;
                    else info.k_far++;
                }
                break;
            }
        }
    }
    return info;
}

struct StatAcc {
    double s = 0.0;
    double s2 = 0.0;
    int64_t n = 0;
    void add(double x) {
        s += x;
        s2 += x * x;
        n++;
    }
    double mean() const { return s / static_cast<double>(n); }
    double se() const {
        double m = mean();
        double v = (s2 - static_cast<double>(n) * m * m) / static_cast<double>(n - 1);
        return std::sqrt(std::max(0.0, v) / static_cast<double>(n));
    }
};

static void run_mc(const std::string& path, const std::vector<std::pair<std::string, double>>& exact_refs) {
    constexpr double N_CPR = 8.726713169886222032347729969256422370854716254e45;
    std::ifstream ifs(path);
    if (!ifs) {
        std::fprintf(stderr, "Cannot open %s\n", path.c_str());
        std::exit(1);
    }

    int64_t n = 0, mm_head = 0, diff_cpr = 0, zero_cpr = 0;
    StatAcc a_bc, a_adjk, a_local, a_s1_all, a_s2_all, a_b2_all;
    StatAcc a_local_000, a_s1_000, a_s2_000, a_b2_000, a_b2_comb;
    StatAcc a_local_noep, a_s1_noep, a_s2_noep, a_b2_noep, a_b2_noep_comb;

    std::string line;
    while (std::getline(ifs, line)) {
        if (line.empty()) continue;
        Pos raw;
        if (!parse_fen(line, raw, false)) continue;
        Pos p = normalize_wtm(raw);
        int64_t m_th = calc_mult(p, false, true);
        int64_t m_tc = calc_mult(p, false, false);
        int64_t m_bc = calc_mult(p, true, false);
        if (m_th != raw.num1) mm_head++;
        if (m_tc != raw.num1) diff_cpr++;
        if (m_tc == 0) {
            zero_cpr++;
            continue;
        }

        // Exact HT weight for cpr space: draw probability is m_cpr / N_cpr
        double z_bc = static_cast<double>(m_bc) / static_cast<double>(m_tc);
        AttackInfo att = analyze_attacks_wtm(p);
        bool ok_adjk = !att.adjK;
        bool ok_loc = !att.adjK && !att.localNTM;
        bool is_000 = (p.cstl == 0 && p.ep_f < 0);
        bool is_noep = (p.ep_f < 0);

        double z_adjk = ok_adjk ? z_bc : 0.0;
        double z_loc = ok_loc ? z_bc : 0.0;
        double k1 = static_cast<double>(att.k_far);
        double k2 = static_cast<double>(att.k_far * (att.k_far - 1) / 2);
        double z_s1 = z_loc * k1;
        double z_s2 = z_loc * k2;
        double z_b2 = z_loc * (1.0 - k1 + k2);

        a_bc.add(z_bc);
        a_adjk.add(z_adjk);
        a_local.add(z_loc);
        a_s1_all.add(z_s1);
        a_s2_all.add(z_s2);
        a_b2_all.add(z_b2);

        a_local_000.add(is_000 ? z_loc : 0.0);
        a_s1_000.add(is_000 ? z_s1 : 0.0);
        a_s2_000.add(is_000 ? z_s2 : 0.0);
        a_b2_000.add(is_000 ? z_b2 : 0.0);
        a_b2_comb.add(is_000 ? z_b2 : z_loc);

        a_local_noep.add(is_noep ? z_loc : 0.0);
        a_s1_noep.add(is_noep ? z_s1 : 0.0);
        a_s2_noep.add(is_noep ? z_s2 : 0.0);
        a_b2_noep.add(is_noep ? z_b2 : 0.0);
        a_b2_noep_comb.add(is_noep ? z_b2 : z_loc);
        n++;
    }

    std::printf("=== MONTE CARLO CHECK ON sortedRnd1mFENs (n = %lld) ===\n", static_cast<long long>(n));
    std::printf("m_tromp_head != num1 mismatches: %lld (must be 0)\n", static_cast<long long>(mm_head));
    std::printf("m_tromp_cpr  != num1 (C6 slice): %lld (expected 16)\n", static_cast<long long>(diff_cpr));
    std::printf("m_tromp_cpr  == 0:               %lld (must be 0)\n\n", static_cast<long long>(zero_cpr));

    auto find_ref = [&](const std::string& key) -> double {
        for (const auto& kv : exact_refs) if (kv.first == key) return kv.second;
        return -1.0;
    };

    auto report = [&](const std::string& label, const StatAcc& acc) {
        double est = acc.mean() * N_CPR;
        double se = acc.se() * N_CPR;
        double lo = est - 1.96 * se;
        double hi = est + 1.96 * se;
        double ex = find_ref(label);
        if (ex >= 0.0) {
            double z = (est - ex) / se;
            std::printf("%-18s est=%13.6e  SE=%9.3e  95%%CI=[%13.6e, %13.6e]  exact=%13.6e  z=%+6.2f\n",
                        label.c_str(), est, se, lo, hi, ex, z);
        } else {
            std::printf("%-18s est=%13.6e  SE=%9.3e  95%%CI=[%13.6e, %13.6e]\n",
                        label.c_str(), est, se, lo, hi);
        }
    };

    report("N_bc_cpr", a_bc);
    report("N_adjk_cpr", a_adjk);
    report("N_local_cpr", a_local);
    report("N_local_000", a_local_000);
    report("S1_000", a_s1_000);
    report("S2_000", a_s2_000);
    report("B2_000", a_b2_000);
    report("N_bonf2_000_comb", a_b2_comb);
    report("S1_noep", a_s1_noep);
    report("S2_noep", a_s2_noep);
    report("N_bonf2_noep_comb", a_b2_noep_comb);
    report("S1_all_cpr", a_s1_all);
    report("S2_all_cpr", a_s2_all);
    report("N_bonf2_all_cpr", a_b2_all);
}

static void run_legal_audit() {
    struct Corpus {
        std::string name;
        std::string path;
        bool require_legal_tag;
    };
    const std::vector<Corpus> corpora = {
        {"Tromp 1M #1 (Texel.out.94903)",
         R"(c:\Users\eljay\Music\Chess Positions\external\ChessPositionRanking\Texel.out.94903)",
         true},
        {"Tromp 1M #2 (Texel.out.95544)",
         R"(c:\Users\eljay\Music\Chess Positions\external\ChessPositionRanking\Texel.out.95544)",
         true},
        {"Pilot 1e7 Stage-2 (s2_results.txt)",
         R"(D:\tools\runs\pilot1e7\results\s2_results.txt)",
         true},
        {"Pilot 1e7 Resolved 23 (pass1_summary.txt)",
         R"(c:\Users\eljay\Music\Chess Positions\experiments\022-pilot-unknowns\pass1_summary.txt)",
         true},
        {"Pilot 10k Legal (texel_final_out.txt)",
         R"(c:\Users\eljay\Music\Chess Positions\experiments\009-pilot-10k\texel_final_out.txt)",
         true},
        {"Tromp 100k Random Legal Games (sortedRnd100kLegalFENs)",
         R"(c:\Users\eljay\Music\Chess Positions\external\ChessPositionRanking\sortedRnd100kLegalFENs)",
         false},
    };

    std::printf("\n=== ZERO-FALSE-EXCLUSION AUDIT ON PROVEN-LEGAL CORPORA ===\n");
    int64_t tot_d1 = 0, fail_d1 = 0;
    int64_t tot_all = 0, fail_all = 0;

    for (size_t ci = 0; ci < corpora.size(); ++ci) {
        const auto& c = corpora[ci];
        std::ifstream ifs(c.path);
        if (!ifs) {
            std::fprintf(stderr, "ERROR: cannot open %s\n", c.path.c_str());
            std::exit(1);
        }
        int64_t n = 0, f_bc = 0, f_adjk = 0, f_loc = 0, f_far = 0;
        std::string line;
        while (std::getline(ifs, line)) {
            if (line.empty()) continue;
            Pos raw;
            if (!parse_fen(line, raw, c.require_legal_tag)) continue;
            Pos p = normalize_wtm(raw);
            n++;
            int64_t m_bh = calc_mult(p, true, true);
            AttackInfo att = analyze_attacks_wtm(p);
            if (m_bh < 1) {
                f_bc++;
                std::printf("  FAIL_BC_HEAD: %s\n", line.c_str());
            }
            if (att.adjK) {
                f_adjk++;
                std::printf("  FAIL_ADJK: %s\n", line.c_str());
            }
            if (att.localNTM) {
                f_loc++;
                std::printf("  FAIL_LOCAL: %s\n", line.c_str());
            }
            if (att.k_far > 0) {
                f_far++;
                std::printf("  FAIL_FAR: %s\n", line.c_str());
            }
        }
        int64_t any_fail = f_bc + f_adjk + f_loc + f_far;
        std::printf("  %-56s n=%7lld  fail(bc=%lld, adjK=%lld, local=%lld, far=%lld)\n",
                    c.name.c_str(), static_cast<long long>(n), static_cast<long long>(f_bc),
                    static_cast<long long>(f_adjk), static_cast<long long>(f_loc),
                    static_cast<long long>(f_far));
        if (ci < 5) {
            tot_d1 += n;
            fail_d1 += any_fail;
        }
        tot_all += n;
        fail_all += any_fail;
    }
    std::printf("SUBTOTAL D1 Proven-Legal Corpora: n=%lld, total failures=%lld\n",
                static_cast<long long>(tot_d1), static_cast<long long>(fail_d1));
    std::printf("GRAND TOTAL (incl. 100k games):   n=%lld, total failures=%lld\n",
                static_cast<long long>(tot_all), static_cast<long long>(fail_all));
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    std::vector<std::pair<std::string, double>> refs;
    for (int i = 1; i + 1 < argc; i += 2) {
        refs.emplace_back(argv[i], std::atof(argv[i + 1]));
    }
    run_mc(R"(c:\Users\eljay\Music\Chess Positions\external\ChessPositionRanking\sortedRnd1mFENs)",
           refs);
    run_legal_audit();
    return 0;
}
