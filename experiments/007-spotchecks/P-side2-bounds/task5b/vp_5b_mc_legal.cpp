/*
 * V-P (verifier-bounds) Clean-Room Task 5b Monte Carlo & Legal-Corpus Auditor
 * (experiments/007-spotchecks/P-side2-bounds/task5b/vp_5b_mc_legal.cpp)
 *
 * Independently evaluates on sortedRnd1mFENs (1,000,000 draws) and all 216,173
 * proven-legal / random-legal-game positions:
 *   - BC(head/cpr), adjK, localNTM, K_far
 *   - Exact A2 (Bonferroni-2 on all 18 castling/EP slices: case000, 15 noEP castling, 16 EP)
 *   - Clean-room 7-role Pawn-Column Chain Mode A (minK <= caps, caps <= 4)
 *   - Clean-room 7-role Pawn-Column Chain Mode B ((wMiss, bMiss) split, wM+bM <= 4)
 *     cross-checking naive O(8^2) interval DP against per-(wM,bM) minimized DFAs on EVERY row!
 *   - Phase 1 Combined target: Mode B on case 000 + A2 all-18 Bonf-2.
 *
 * Compute budget compliance: 1 thread, SetPriorityClass(BELOW_NORMAL_PRIORITY_CLASS).
 */

#include <windows.h>
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <random>
#include <sstream>
#include <string>
#include <vector>

using u64 = uint64_t;
using i64 = int64_t;

static constexpr double N_CPR = 8.726713169886222032347729969256422370854716254e45;

static inline bool sq_light(int f, int r) { return ((f + r) & 1) == 0; }

// =============================================================================
// 7-Role Pawn-Column Chain Abstraction (derived from 029 Theorem 3.1)
// =============================================================================
static constexpr uint8_t ROLE_MASKS[7] = {
    0b00000, // 0: OTHER
    0b01000, // 1: W_TGT {"WW","WWB","WBW"}
    0b10000, // 2: B_TGT {"BB","WBB","BWB"}
    0b01010, // 3: "W"
    0b10100, // 4: "B"
    0b11001, // 5: "WB"
    0b11110, // 6: ""
};

static inline int col_to_role(const std::string& col) {
    if (col.empty()) return 6;
    if (col == "WB") return 5;
    if (col == "W")  return 3;
    if (col == "B")  return 4;
    if (col == "WW" || col == "WWB" || col == "WBW") return 1;
    if (col == "BB" || col == "WBB" || col == "BWB") return 2;
    return 0;
}

// The 15 (wM, bM) pairs with wM + bM <= 4
static constexpr int PAIRS15_W[15] = {0, 0,1, 0,1,2, 0,1,2,3, 0,1,2,3,4};
static constexpr int PAIRS15_B[15] = {0, 1,0, 2,1,0, 3,2,1,0, 4,3,2,1,0};
static int PAIR_IDX[5][5];

static inline uint16_t shift_w_mask(uint16_t m) {
    uint16_t out = 0;
    for (int i = 0; i < 15; ++i) {
        if ((m >> i) & 1) {
            int w = PAIRS15_W[i], b = PAIRS15_B[i];
            if (w + 1 + b <= 4) out |= (uint16_t)(1u << PAIR_IDX[w + 1][b]);
        }
    }
    return out;
}
static inline uint16_t shift_b_mask(uint16_t m) {
    uint16_t out = 0;
    for (int i = 0; i < 15; ++i) {
        if ((m >> i) & 1) {
            int w = PAIRS15_W[i], b = PAIRS15_B[i];
            if (w + b + 1 <= 4) out |= (uint16_t)(1u << PAIR_IDX[w][b + 1]);
        }
    }
    return out;
}
static inline uint16_t shift1_mask(uint16_t m) { return shift_w_mask(m) | shift_b_mask(m); }
static inline uint16_t shift2_mask(uint16_t m) { return shift1_mask(shift1_mask(m)); }

static void init_pair_idx() {
    for (int w = 0; w < 5; ++w)
        for (int b = 0; b < 5; ++b) PAIR_IDX[w][b] = -1;
    for (int i = 0; i < 15; ++i) PAIR_IDX[PAIRS15_W[i]][PAIRS15_B[i]] = i;
}

// Naive O(8^2) interval DP for Mode A (returns minK in 0..5)
static int eval_modeA_naive(const int roles[8]) {
    int dp[9];
    for (int i = 0; i <= 8; ++i) dp[i] = 5;
    dp[0] = 0;
    for (int r = 1; r <= 8; ++r) {
        uint8_t m0 = ROLE_MASKS[roles[r - 1]];
        if (m0 & 1) dp[r] = std::min(dp[r], dp[r - 1]);
        if ((m0 & 2) || (m0 & 4)) dp[r] = std::min(dp[r], dp[r - 1] + 1);
        if (r >= 2) {
            uint8_t mL = ROLE_MASKS[roles[r - 2]];
            bool ok1 = ((mL & 4) && (m0 & 8)) || ((mL & 8) && (m0 & 4))
                    || ((mL & 2) && (m0 & 16)) || ((mL & 16) && (m0 & 2));
            dp[r] = std::min(dp[r], dp[r - 2] + (ok1 ? 1 : 2));
        }
        for (int L = 0; L <= r - 3; ++L) {
            dp[r] = std::min(dp[r], dp[L] + (r - L - 1));
        }
        if (dp[r] > 5) dp[r] = 5;
    }
    return dp[8];
}

// Naive O(8^2) interval DP for Mode B (returns 15-bit mask of feasible (wM,bM) with wM+bM <= 4)
static uint16_t eval_modeB_naive(const int roles[8]) {
    uint16_t dp[9] = {};
    dp[0] = (uint16_t)((1u << 15) - 1u); // (0,0) dominates all 15 pairs
    for (int r = 1; r <= 8; ++r) {
        uint16_t cur = 0;
        uint8_t m0 = ROLE_MASKS[roles[r - 1]];
        if (m0 & 1) cur |= dp[r - 1];
        if (m0 & 2) cur |= shift_b_mask(dp[r - 1]);
        if (m0 & 4) cur |= shift_w_mask(dp[r - 1]);
        if (r >= 2) {
            uint8_t mL = ROLE_MASKS[roles[r - 2]];
            if (((mL & 4) && (m0 & 8)) || ((mL & 8) && (m0 & 4))) cur |= shift_b_mask(dp[r - 2]);
            if (((mL & 2) && (m0 & 16)) || ((mL & 16) && (m0 & 2))) cur |= shift_w_mask(dp[r - 2]);
            cur |= shift2_mask(dp[r - 2]);
        }
        for (int L = 0; L <= r - 3; ++L) {
            int k = (r - L) - 1;
            if (k <= 4) {
                uint16_t s = dp[L];
                for (int t = 0; t < k; ++t) s = shift1_mask(s);
                cur |= s;
            }
        }
        dp[r] = cur;
    }
    return dp[8];
}

// Per-bucket minimized binary DFA (for cross-checking against naive DP!)
struct MinBinaryDFA {
    int n_states[9];
    std::vector<std::array<uint16_t, 7>> trans[8];
    int fail_state = 1; // at layer 8: 0 = PASS, 1 = FAIL

    bool is_fail(const int roles[8]) const {
        int s = 0;
        for (int f = 0; f < 8; ++f) s = trans[f][s][roles[f]];
        return s == fail_state;
    }
};

static MinBinaryDFA g_bucket_dfa[15];

static void build_all_bucket_dfas() {
    struct RawState {
        uint16_t cur, prev, mge3;
        int8_t prole;
        bool operator<(const RawState& o) const {
            if (cur != o.cur) return cur < o.cur;
            if (prev != o.prev) return prev < o.prev;
            if (mge3 != o.mge3) return mge3 < o.mge3;
            return prole < o.prole;
        }
    };
    std::vector<RawState> layers[9];
    std::vector<std::array<int, 7>> raw_trans[8];
    std::map<RawState, int> mp[9];
    RawState init{(uint16_t)((1u << 15) - 1u), 0, 0, -1};
    mp[0][init] = 0;
    layers[0].push_back(init);

    for (int f = 0; f < 8; ++f) {
        raw_trans[f].resize(layers[f].size());
        for (size_t sid = 0; sid < layers[f].size(); ++sid) {
            RawState st = layers[f][sid];
            for (int x = 0; x < 7; ++x) {
                uint8_t mx = ROLE_MASKS[x];
                uint16_t nd = st.mge3;
                if (mx & 1) nd |= st.cur;
                if (mx & 2) nd |= shift_b_mask(st.cur);
                if (mx & 4) nd |= shift_w_mask(st.cur);
                if (f >= 1) {
                    uint8_t mL = ROLE_MASKS[st.prole];
                    if (((mL & 4) && (mx & 8)) || ((mL & 8) && (mx & 4))) nd |= shift_b_mask(st.prev);
                    if (((mL & 2) && (mx & 16)) || ((mL & 16) && (mx & 2))) nd |= shift_w_mask(st.prev);
                    nd |= shift2_mask(st.prev);
                }
                uint16_t nmge3 = (f >= 1) ? (shift1_mask(st.mge3) | shift2_mask(st.prev)) : 0;
                RawState nst = (f < 7) ? RawState{nd, st.cur, nmge3, (int8_t)x} : RawState{nd, 0, 0, -1};
                auto it = mp[f + 1].find(nst);
                int nid;
                if (it == mp[f + 1].end()) {
                    nid = (int)layers[f + 1].size();
                    mp[f + 1][nst] = nid;
                    layers[f + 1].push_back(nst);
                } else nid = it->second;
                raw_trans[f][sid][x] = nid;
            }
        }
    }

    for (int bi = 0; bi < 15; ++bi) {
        auto& dfa = g_bucket_dfa[bi];
        std::vector<int> cls[9];
        cls[8].resize(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) {
            cls[8][i] = ((layers[8][i].cur >> bi) & 1) ? 0 : 1; // 0=PASS, 1=FAIL
        }
        dfa.n_states[8] = 2;
        dfa.fail_state = 1;
        for (int f = 7; f >= 0; --f) {
            std::map<std::array<int, 7>, int> sig_id;
            cls[f].resize(layers[f].size());
            dfa.trans[f].clear();
            for (size_t sid = 0; sid < layers[f].size(); ++sid) {
                std::array<int, 7> sig;
                for (int x = 0; x < 7; ++x) sig[x] = cls[f + 1][raw_trans[f][sid][x]];
                auto it = sig_id.find(sig);
                int cid;
                if (it == sig_id.end()) {
                    cid = (int)sig_id.size();
                    sig_id[sig] = cid;
                    std::array<uint16_t, 7> row;
                    for (int x = 0; x < 7; ++x) row[x] = (uint16_t)sig[x];
                    dfa.trans[f].push_back(row);
                } else cid = it->second;
                cls[f][sid] = cid;
            }
            dfa.n_states[f] = (int)sig_id.size();
        }
        assert(dfa.n_states[0] == 1);
    }
}

// =============================================================================
// FEN Parser, Multiplicity & Features (from V-P's clean-room Task 1/2 engine)
// =============================================================================
struct PosInfo {
    char b[8][9];
    char stm;
    std::string cas;
    std::string ep;
    int wkf, wkr, bkf, bkr;
    int wTot, bTot;
};

static bool parse_fen4(const std::string& board_s, const std::string& stm_s,
                       const std::string& cas_s, const std::string& ep_s, PosInfo& p) {
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r) p.b[f][r] = '.';
    p.wkf = p.wkr = p.bkf = p.bkr = -1;
    p.wTot = p.bTot = 0;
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
            if (ch >= 'A' && ch <= 'Z') ++p.wTot;
            else if (ch >= 'a' && ch <= 'z') ++p.bTot;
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
    for (int f = 0; f < 8; ++f)
        for (int j = k; j >= 1; --j) e[j] += e[j - 1] * (u64)c[f];
    return e[k];
}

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
    int wp = wP - fixp, bp = bP - fixp, np = 8 - fixp;
    if (wp < 0 || bp < 0 || wp + wpr > np || bp + bpr > np) return 0;
    int caps = 32 - p.wTot - p.bTot;
    int maxuwp = (np - bp - bpr) + caps - wpr;
    int maxubp = (np - wp - wpr) + caps - bpr;
    if (maxuwp < 0 || maxubp < 0) return 0;
    int minopp = std::max(0, fixp + wp - maxuwp);

    struct EpChoice { int f1, r1, f2, r2; };
    std::vector<EpChoice> choices;
    if (fixp == 0) {
        choices.push_back({-1, -1, -1, -1});
    } else {
        if (p.ep.size() != 2) return 0;
        int x = p.ep[0] - 'a', er = p.ep[1] - '0';
        if (x < 0 || x >= 8) return 0;
        if (p.stm == 'w') {
            if (er != 6 || p.b[x][5] != 'p' || p.b[x][6] != '.' || p.b[x][7] != '.') return 0;
            for (int wf : {x - 1, x + 1})
                if (wf >= 0 && wf < 8 && p.b[wf][5] == 'P') choices.push_back({wf, 5, x, 5});
        } else {
            if (er != 3 || p.b[x][4] != 'P' || p.b[x][3] != '.' || p.b[x][2] != '.') return 0;
            for (int bf : {x - 1, x + 1})
                if (bf >= 0 && bf < 8 && p.b[bf][4] == 'p') choices.push_back({x, 4, bf, 4});
        }
    }
    u64 total = 0;
    for (const auto& ch : choices) {
        int c[8] = {};
        for (int f = 0; f < 8; ++f) {
            int pranks[6], npf = 0;
            char pcols[6];
            for (int r = 2; r <= 7; ++r) {
                char x = p.b[f][r];
                if (x == 'P' || x == 'p') { pranks[npf] = r; pcols[npf] = x; ++npf; }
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

struct Feats5b {
    bool adjK;
    bool localNTM;
    int k_far;
    bool fail_modeA;
    bool fail_modeB;
    int wMiss, bMiss;
};

static Feats5b eval_feats(const PosInfo& p) {
    Feats5b f{};
    f.adjK = (std::max(std::abs(p.wkf - p.bkf), std::abs(p.wkr - p.bkr)) == 1);
    bool wtm = (p.stm == 'w');
    int kf = wtm ? p.bkf : p.wkf, kr = wtm ? p.bkr : p.wkr;
    char attP = wtm ? 'P' : 'p', attN = wtm ? 'N' : 'n', attB = wtm ? 'B' : 'b',
         attR = wtm ? 'R' : 'r', attQ = wtm ? 'Q' : 'q';
    int pr = wtm ? (kr - 1) : (kr + 1);
    if (pr >= 1 && pr <= 8) {
        if (kf - 1 >= 0 && p.b[kf - 1][pr] == attP) f.localNTM = true;
        if (kf + 1 < 8  && p.b[kf + 1][pr] == attP) f.localNTM = true;
    }
    static const int KDF[8] = {-2,-2,-1,-1,1,1,2,2}, KDR[8] = {-1,1,-2,2,-2,2,-1,1};
    for (int i = 0; i < 8; ++i) {
        int nf = kf + KDF[i], nr = kr + KDR[i];
        if (nf >= 0 && nf < 8 && nr >= 1 && nr <= 8 && p.b[nf][nr] == attN) f.localNTM = true;
    }
    static const int RDF[8] = {-1,1,0,0,-1,-1,1,1}, RDR[8] = {0,0,-1,1,-1,1,-1,1};
    f.k_far = 0;
    for (int ri = 0; ri < 8; ++ri) {
        bool orth = (ri < 4);
        for (int d = 1; ; ++d) {
            int nf = kf + RDF[ri] * d, nr = kr + RDR[ri] * d;
            if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
            char ch = p.b[nf][nr];
            if (ch != '.') {
                if ((ch == attQ) || (orth ? (ch == attR) : (ch == attB))) {
                    if (d == 1) f.localNTM = true;
                    else ++f.k_far;
                }
                break;
            }
        }
    }

    // Mode A & Mode B directly on board's White/Black pawn columns (bottom-to-top ranks 2..7)
    f.wMiss = 16 - p.wTot;
    f.bMiss = 16 - p.bTot;
    int caps = f.wMiss + f.bMiss;
    if (f.wMiss < 0 || f.bMiss < 0) {
        f.fail_modeA = f.fail_modeB = true; // never happens in Tromp BC space (wTot<=16,bTot<=16)
        return f;
    }
    if (caps <= 4) {
        int roles[8];
        for (int fi = 0; fi < 8; ++fi) {
            std::string col;
            for (int r = 2; r <= 7; ++r) {
                char ch = p.b[fi][r];
                if (ch == 'P') col.push_back('W');
                else if (ch == 'p') col.push_back('B');
            }
            roles[fi] = col_to_role(col);
        }
        int minK = eval_modeA_naive(roles);
        f.fail_modeA = (minK > caps);
        uint16_t maskB = eval_modeB_naive(roles);
        int bi = PAIR_IDX[f.wMiss][f.bMiss];
        assert(bi >= 0 && bi < 15);
        bool fail_naive = !((maskB >> bi) & 1);
        bool fail_dfa = g_bucket_dfa[bi].is_fail(roles);
        assert(fail_naive == fail_dfa);
        f.fail_modeB = fail_naive;
    } else {
        f.fail_modeA = f.fail_modeB = false;
    }
    return f;
}

struct Stat {
    std::string name;
    double sum = 0.0, sum2 = 0.0;
    void add(double x) { sum += x; sum2 += x * x; }
    void print(u64 n) const {
        double mean = sum / (double)n;
        double var = std::max(0.0, sum2 / (double)n - mean * mean);
        double se_m = std::sqrt(var / (double)n);
        double est = N_CPR * mean, se = N_CPR * se_m;
        std::printf("  %-30s mean=%10.7f  est=%14.6e  SE=%11.4e  95%%CI=[%13.6e, %13.6e]\n",
                    name.c_str(), mean, est, se, est - 1.96 * se, est + 1.96 * se);
    }
};

static int run_self_test() {
    std::mt19937 rng(20261207);
    int roles[8];
    for (int t = 0; t < 10000; ++t) {
        for (int f = 0; f < 8; ++f) roles[f] = rng() % 7;
        uint16_t m = eval_modeB_naive(roles);
        int minA = eval_modeA_naive(roles);
        int minB = 5;
        for (int bi = 0; bi < 15; ++bi) {
            bool fn = !((m >> bi) & 1);
            bool fd = g_bucket_dfa[bi].is_fail(roles);
            assert(fn == fd);
            if (!fn) minB = std::min(minB, PAIRS15_W[bi] + PAIRS15_B[bi]);
        }
        assert(minA == minB);
    }
    std::cout << "SELF_TEST PASS: 15 per-bucket minimized DFAs match naive Mode B DP & Mode A on 10,000/10,000 random 8-file strings!\n";
    return 0;
}

static int run_mc(const std::string& path) {
    auto t0 = std::chrono::steady_clock::now();
    std::ifstream in(path);
    if (!in) { std::cerr << "Cannot open " << path << "\n"; return 1; }

    Stat s_033{"033_hybrid(B2_000+Loc17)"},
         s_a2_all{"A2_all18(B2_all)"},
         s_a2_noep15{"A2_castling15_noEP(B2)"},
         s_a2_ep16{"A2_EP16(B2)"},
         s_a2_other17{"A2_other17(B2)"},
         s_mA_u_fail{"ModeA_000_U_fail"},
         s_mA_s1_fail{"ModeA_000_S1_fail"},
         s_mA_s2_fail{"ModeA_000_S2_fail"},
         s_mA_b2_fail{"ModeA_000_B2_fail"},
         s_mA_b2_pass{"ModeA_000_B2_pass"},
         s_mB_u_fail{"ModeB_000_U_fail"},
         s_mB_s1_fail{"ModeB_000_S1_fail"},
         s_mB_s2_fail{"ModeB_000_S2_fail"},
         s_mB_b2_fail{"ModeB_000_B2_fail"},
         s_mB_b2_pass{"ModeB_000_B2_pass"},
         s_p1_comb{"Phase1_comb(ModeB_000+A2_17)"},
         s_p1_comb_A{"Phase1_combA(ModeA_000+A2_17)"};

    Stat s_bucket_b2_fail[15];
    for (int bi = 0; bi < 15; ++bi) {
        char buf[64];
        std::snprintf(buf, sizeof(buf), "ModeB_fail_B2(%d,%d)", PAIRS15_W[bi], PAIRS15_B[bi]);
        s_bucket_b2_fail[bi].name = buf;
    }

    u64 n = 0, num1_mis = 0, c6_diff = 0, zero_mcpr = 0;
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream iss(line);
        std::string b, stm, cas, ep, s0, s1;
        if (!(iss >> b >> stm >> cas >> ep >> s0 >> s1)) continue;
        ++n;
        u64 num1 = std::stoull(s1);
        PosInfo p;
        assert(parse_fen4(b, stm, cas, ep, p));
        u64 m_th = compute_mult(p, false, true);
        u64 m_tc = compute_mult(p, false, false);
        u64 m_bc = compute_mult(p, true, false);
        if (m_th != num1) ++num1_mis;
        if (m_tc != m_th) ++c6_diff;
        if (m_tc == 0) { ++zero_mcpr; continue; }

        double w_bc = (double)m_bc / (double)m_tc;
        Feats5b ft = eval_feats(p);
        double z_loc = (!ft.adjK && !ft.localNTM) ? w_bc : 0.0;
        double kf = (double)ft.k_far;
        double kf2 = kf * (kf - 1.0) * 0.5;
        double b2_fac = 1.0 - kf + kf2;
        bool is000 = (cas == "-" && ep == "-");
        bool isEP = (ep != "-");

        s_033.add(is000 ? (z_loc * b2_fac) : z_loc);
        s_a2_all.add(z_loc * b2_fac);
        s_a2_noep15.add((!is000 && !isEP) ? (z_loc * b2_fac) : 0.0);
        s_a2_ep16.add(isEP ? (z_loc * b2_fac) : 0.0);
        s_a2_other17.add(!is000 ? (z_loc * b2_fac) : 0.0);

        double mA_f = (is000 && ft.fail_modeA) ? z_loc : 0.0;
        double mB_f = (is000 && ft.fail_modeB) ? z_loc : 0.0;
        s_mA_u_fail.add(mA_f);
        s_mA_s1_fail.add(mA_f * kf);
        s_mA_s2_fail.add(mA_f * kf2);
        s_mA_b2_fail.add(mA_f * b2_fac);
        s_mA_b2_pass.add(is000 ? ((z_loc - mA_f) * b2_fac) : 0.0);

        s_mB_u_fail.add(mB_f);
        s_mB_s1_fail.add(mB_f * kf);
        s_mB_s2_fail.add(mB_f * kf2);
        s_mB_b2_fail.add(mB_f * b2_fac);
        s_mB_b2_pass.add(is000 ? ((z_loc - mB_f) * b2_fac) : 0.0);

        s_p1_comb.add((is000 ? (z_loc - mB_f) : z_loc) * b2_fac);
        s_p1_comb_A.add((is000 ? (z_loc - mA_f) : z_loc) * b2_fac);

        int bi_hit = (mB_f > 0.0) ? PAIR_IDX[ft.wMiss][ft.bMiss] : -1;
        for (int bi = 0; bi < 15; ++bi) {
            s_bucket_b2_fail[bi].add((bi == bi_hit) ? (mB_f * b2_fac) : 0.0);
        }
    }
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("=== V-P Clean-Room Task 5b 1M Monte Carlo Audit (n=%llu, %.2fs) ===\n",
                (unsigned long long)n, sec);
    std::printf("  m_tromp(head)!=num1 : %llu  |  C6 diff: %llu  |  m_cpr==0: %llu\n",
                (unsigned long long)num1_mis, (unsigned long long)c6_diff, (unsigned long long)zero_mcpr);
    s_033.print(n);
    s_a2_all.print(n);
    s_a2_noep15.print(n);
    s_a2_ep16.print(n);
    s_a2_other17.print(n);
    std::printf("  --- Mode A & Mode B on case 000 ---\n");
    s_mA_u_fail.print(n); s_mA_s1_fail.print(n); s_mA_s2_fail.print(n); s_mA_b2_fail.print(n); s_mA_b2_pass.print(n);
    s_mB_u_fail.print(n); s_mB_s1_fail.print(n); s_mB_s2_fail.print(n); s_mB_b2_fail.print(n); s_mB_b2_pass.print(n);
    std::printf("  --- Combined Phase 1 Target (cpr) ---\n");
    s_p1_comb.print(n);
    s_p1_comb_A.print(n);
    std::printf("  --- Mode B Per-(wM,bM) Breakdown (B2_fail on case 000) ---\n");
    for (int bi = 0; bi < 15; ++bi) s_bucket_b2_fail[bi].print(n);
    return 0;
}

static int run_legal(const std::vector<std::pair<std::string, bool>>& inputs) {
    // pair(path, is_raw_fen): is_raw_fen=false expects '6-field FEN legal: ...', true expects 4+ field FEN per line
    auto t0 = std::chrono::steady_clock::now();
    u64 tot = 0, f_bc = 0, f_ak = 0, f_loc = 0, f_far = 0, f_mA = 0, f_mB = 0;
    std::printf("=== V-P Clean-Room Task 5b Zero-False-Exclusion Legal Audit ===\n");
    for (const auto& [path, is_raw] : inputs) {
        std::ifstream in(path);
        if (!in) { std::cerr << "Cannot open " << path << "\n"; return 1; }
        u64 cnt = 0, bc = 0, ak = 0, loc = 0, cfar = 0, mA = 0, mB = 0;
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty()) continue;
            std::istringstream iss(line);
            std::string b, stm, cas, ep;
            if (!is_raw) {
                if (line.find(" legal:") == std::string::npos) continue;
                std::string hm, fm, verdict;
                if (!(iss >> b >> stm >> cas >> ep >> hm >> fm >> verdict)) continue;
                if (verdict != "legal:") continue;
            } else {
                if (!(iss >> b >> stm >> cas >> ep)) continue;
            }
            ++cnt;
            PosInfo p;
            assert(parse_fen4(b, stm, cas, ep, p));
            u64 m_bh = compute_mult(p, true, true);
            Feats5b ft = eval_feats(p);
            if (m_bh == 0) { ++bc; std::cerr << "FAIL BC: " << b << " " << stm << " " << cas << " " << ep << "\n"; }
            if (ft.adjK)   { ++ak; std::cerr << "FAIL adjK: " << b << "\n"; }
            if (ft.localNTM) { ++loc; std::cerr << "FAIL local: " << b << "\n"; }
            if (ft.k_far > 0) { ++cfar; std::cerr << "FAIL far: " << b << "\n"; }
            if (ft.fail_modeA) { ++mA; std::cerr << "FAIL modeA: " << b << " " << stm << " " << cas << " " << ep << "\n"; }
            if (ft.fail_modeB) { ++mB; std::cerr << "FAIL modeB: " << b << " " << stm << " " << cas << " " << ep << "\n"; }
        }
        std::printf("  %-52s n=%6llu  fail(BC=%llu adjK=%llu loc=%llu far=%llu mA=%llu mB=%llu)\n",
                    path.c_str(), (unsigned long long)cnt,
                    (unsigned long long)bc, (unsigned long long)ak, (unsigned long long)loc,
                    (unsigned long long)cfar, (unsigned long long)mA, (unsigned long long)mB);
        tot += cnt; f_bc += bc; f_ak += ak; f_loc += loc; f_far += cfar; f_mA += mA; f_mB += mB;
    }
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("  GRAND TOTAL: n=%llu  fail(BC=%llu adjK=%llu loc=%llu far=%llu mA=%llu mB=%llu)  [%.2fs]\n",
                (unsigned long long)tot, (unsigned long long)f_bc, (unsigned long long)f_ak,
                (unsigned long long)f_loc, (unsigned long long)f_far,
                (unsigned long long)f_mA, (unsigned long long)f_mB, sec);
    return (f_bc + f_ak + f_loc + f_far + f_mA + f_mB == 0) ? 0 : 2;
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    init_pair_idx();
    build_all_bucket_dfas();
    if (argc < 2) {
        std::cerr << "Usage: --self-test | --mc <sortedRnd1mFENs> | --legal <f1>... [--legal-raw <f>]\n";
        return 1;
    }
    std::string cmd = argv[1];
    if (cmd == "--self-test") return run_self_test();
    if (cmd == "--mc" && argc >= 3) return run_mc(argv[2]);
    if (cmd == "--legal") {
        std::vector<std::pair<std::string, bool>> inputs;
        bool raw = false;
        for (int i = 2; i < argc; ++i) {
            std::string a = argv[i];
            if (a == "--raw") { raw = true; continue; }
            if (a == "--tagged") { raw = false; continue; }
            inputs.push_back({a, raw});
        }
        return run_legal(inputs);
    }
    std::cerr << "Unknown cmd\n";
    return 1;
}
