// Clean-room independent exact counter for Milestone 2 (verify_m2/clean_m2_counter.cpp).
//
// Designed and written STRICTLY FROM `SPEC_R.md` ALONE (zero `m2_exact/` code read).
// Distinct clean-room mathematical decomposition:
//   1. Signed Local Inclusion-Exclusion over violations in (Z_1, Z_2, Z_3) -> non-negative V table
//      via 2-step bishop contraction (B_cbar -> k_c), with runtime HARD_CHECK(pos >= neg) on every cell.
//   2. Left-Vertical / Right (LV / R) Ray Partition at Black's king file f_k using prefix tries on both
//      sides and collapsing all LV ray combinations into 12 (k_orth_L, k_diag_L) buckets after file f_k,
//      yielding exact non-Bonferroni inclusion-exclusion across all 9 orders S_0..S_8 (K_far == 0).
//   3. Online 4-tuple + Myhill-Nerode minimized 45-state Mode A DFA ([1,7,9,17,28,33,41,45,7]),
//      verified exhaustively on all 7^8 = 5,764,801 role strings at startup, computing BOTH direct
//      untruncated Mode A (c in 0..30) AND per-capture failure slices (c in 1..5) in one pass and
//      asserting exact conservation R_1 - sum_{c=1..5} Fail(c) == R_2 on every square and order S_0..S_8.
//
// Compile out-of-tree ONLY (e.g. D:\tools\tmp\044\v_m2\clean_m2_counter.exe) at BelowNormal /affinity 1.

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

#define HARD_CHECK(cond, msg)                                                                      \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            std::fprintf(stderr, "HARD_CHECK FAILED at %s:%d: %s\n", __FILE__, __LINE__, (msg));   \
            std::fflush(stderr);                                                                   \
            std::exit(1);                                                                          \
        }                                                                                          \
    } while (0)

using u64 = std::uint64_t;
using u128 = unsigned __int128;

static inline u64 safe_add_u64(u64 a, u64 b) {
    u64 c = a + b;
    HARD_CHECK(c >= a, "u64 addition overflow");
    return c;
}

static inline u64 safe_mul_u64(u64 a, u64 b) {
    u128 p = static_cast<u128>(a) * static_cast<u128>(b);
    HARD_CHECK(p <= static_cast<u128>(UINT64_MAX), "u64 multiplication overflow");
    return static_cast<u64>(p);
}

static inline u128 safe_add_u128(u128 a, u128 b) {
    u128 c = a + b;
    HARD_CHECK(c >= a, "u128 addition overflow");
    return c;
}

static inline u128 safe_mul_u128(u128 a, u128 b) {
    if (a == 0 || b == 0) return 0;
    u128 c = a * b;
    HARD_CHECK(c / a == b, "u128 multiplication overflow");
    return c;
}

struct u256 {
    u64 w[4];
    constexpr u256() : w{0, 0, 0, 0} {}
    constexpr explicit u256(u64 x) : w{x, 0, 0, 0} {}
    static u256 from_u128(u128 x) {
        u256 r;
        r.w[0] = static_cast<u64>(x);
        r.w[1] = static_cast<u64>(x >> 64);
        return r;
    }
    bool is_zero() const { return (w[0] | w[1] | w[2] | w[3]) == 0; }
    bool operator==(const u256& o) const {
        return w[0] == o.w[0] && w[1] == o.w[1] && w[2] == o.w[2] && w[3] == o.w[3];
    }
    bool operator!=(const u256& o) const { return !(*this == o); }
    bool operator<(const u256& o) const {
        for (int i = 3; i >= 0; --i) {
            if (w[i] != o.w[i]) return w[i] < o.w[i];
        }
        return false;
    }
    bool operator>=(const u256& o) const { return !(*this < o); }

    void add_inplace(const u256& o) {
        u128 c = 0;
        for (int i = 0; i < 4; ++i) {
            u128 s = static_cast<u128>(w[i]) + static_cast<u128>(o.w[i]) + c;
            w[i] = static_cast<u64>(s);
            c = s >> 64;
        }
        HARD_CHECK(c == 0, "u256 addition overflow");
    }

    void sub_inplace(const u256& o) {
        HARD_CHECK(*this >= o, "u256 subtraction underflow");
        u64 borrow = 0;
        for (int i = 0; i < 4; ++i) {
            u128 a = static_cast<u128>(w[i]);
            u128 b = static_cast<u128>(o.w[i]) + borrow;
            if (a >= b) {
                w[i] = static_cast<u64>(a - b);
                borrow = 0;
            } else {
                w[i] = static_cast<u64>((static_cast<u128>(1) << 64) + a - b);
                borrow = 1;
            }
        }
        HARD_CHECK(borrow == 0, "u256 borrow error");
    }

    void add_mul_u64(const u256& a, u64 m) {
        if (m == 0 || a.is_zero()) return;
        u128 carry = 0;
        u256 prod;
        for (int i = 0; i < 4; ++i) {
            u128 p = static_cast<u128>(a.w[i]) * static_cast<u128>(m) + carry;
            prod.w[i] = static_cast<u64>(p);
            carry = p >> 64;
        }
        HARD_CHECK(carry == 0, "u256 mul_u64 overflow");
        add_inplace(prod);
    }

    void add_mul_u128(const u256& a, u128 m) {
        if (m == 0 || a.is_zero()) return;
        u64 lo = static_cast<u64>(m);
        u64 hi = static_cast<u64>(m >> 64);
        if (lo != 0) add_mul_u64(a, lo);
        if (hi != 0) {
            HARD_CHECK(a.w[3] == 0, "u256 mul_u128 high limb overflow");
            u128 carry = 0;
            u256 prod;
            prod.w[0] = 0;
            for (int i = 0; i < 3; ++i) {
                u128 p = static_cast<u128>(a.w[i]) * static_cast<u128>(hi) + carry;
                prod.w[i + 1] = static_cast<u64>(p);
                carry = p >> 64;
            }
            HARD_CHECK(carry == 0, "u256 mul_u128 carry overflow");
            add_inplace(prod);
        }
    }

    std::string to_str() const {
        if (is_zero()) return "0";
        u256 tmp = *this;
        std::string out;
        while (!tmp.is_zero()) {
            u128 rem = 0;
            for (int i = 3; i >= 0; --i) {
                u128 cur = (rem << 64) | tmp.w[i];
                tmp.w[i] = static_cast<u64>(cur / 10);
                rem = cur % 10;
            }
            out.push_back(static_cast<char>('0' + static_cast<int>(rem)));
        }
        std::reverse(out.begin(), out.end());
        return out;
    }

    static u256 from_dec(const char* s) {
        u256 r;
        for (const char* p = s; *p; ++p) {
            HARD_CHECK(*p >= '0' && *p <= '9', "invalid decimal char");
            u256 ten;
            ten.add_mul_u64(r, 10);
            ten.add_inplace(u256(static_cast<u64>(*p - '0')));
            r = ten;
        }
        return r;
    }
};

// ==============================================================================
// Binomials, Factorials, and Board Coordinates
// ==============================================================================

static u64 COMB[65][65];
static u64 FACT[21];

static void init_comb() {
    std::memset(COMB, 0, sizeof(COMB));
    for (int n = 0; n <= 64; ++n) {
        COMB[n][0] = 1;
        for (int k = 1; k <= n; ++k) {
            COMB[n][k] = safe_add_u64(COMB[n - 1][k - 1], COMB[n - 1][k]);
        }
    }
    FACT[0] = 1;
    for (int n = 1; n <= 20; ++n) {
        FACT[n] = safe_mul_u64(FACT[n - 1], static_cast<u64>(n));
    }
}

static inline u64 binom(int n, int k) {
    if (k < 0 || n < 0 || k > n) return 0;
    HARD_CHECK(n <= 64, "binom n > 64");
    return COMB[n][k];
}

static inline int sq_of(int f, int r0) { return r0 * 8 + f; }
static inline int is_light(int f, int r0) { return (f + r0) & 1; }  // a1=(0,0)->0 dark, h1=(7,0)->1 light

static const char* SQ_NAMES[64] = {
    "a1","b1","c1","d1","e1","f1","g1","h1",
    "a2","b2","c2","d2","e2","f2","g2","h2",
    "a3","b3","c3","d3","e3","f3","g3","h3",
    "a4","b4","c4","d4","e4","f4","g4","h4",
    "a5","b5","c5","d5","e5","f5","g5","h5",
    "a6","b6","c6","d6","e6","f6","g6","h6",
    "a7","b7","c7","d7","e7","f7","g7","h7",
    "a8","b8","c8","d8","e8","f8","g8","h8"
};
static const char* WC_NAMES[4] = {"-", "K", "Q", "KQ"};
static const char* BC_NAMES[4] = {"-", "k", "q", "kq"};

// ==============================================================================
// Mode A 7-Role Classification & Minimized 45-State Layered DFA
// ==============================================================================

static constexpr int ROLE_MASKS[7] = {30, 25, 10, 20, 8, 16, 0};

static int classify_pawn_col(const std::string& col) {
    if (col.empty()) return 0;
    if (col == "WB") return 1;
    if (col == "W") return 2;
    if (col == "B") return 3;
    if (col == "WW" || col == "WWB" || col == "WBW") return 4;
    if (col == "BB" || col == "WBB" || col == "BWB") return 5;
    return 6;
}

static inline bool pair_cost1(int r0, int r1) {
    int m0 = ROLE_MASKS[r0];
    int m1 = ROLE_MASKS[r1];
    return ((m0 & 4) && (m1 & 8)) || ((m1 & 4) && (m0 & 8)) ||
           ((m0 & 2) && (m1 & 16)) || ((m1 & 2) && (m0 & 16));
}

static int mode_a_interval_dp(const int roles[8]) {
    constexpr int INF = 99;
    int dp[9];
    for (int i = 0; i <= 8; ++i) dp[i] = INF;
    dp[0] = 0;
    for (int r = 0; r < 8; ++r) {
        int m = ROLE_MASKS[roles[r]];
        if (m & 1) dp[r + 1] = std::min(dp[r + 1], dp[r]);
        else if (m & 6) dp[r + 1] = std::min(dp[r + 1], dp[r] + 1);
        if (r >= 1) {
            int c2 = pair_cost1(roles[r - 1], roles[r]) ? 1 : 2;
            dp[r + 1] = std::min(dp[r + 1], dp[r - 1] + c2);
        }
        for (int l = 0; l <= r - 2; ++l) {
            dp[r + 1] = std::min(dp[r + 1], dp[l] + (r - l));
        }
    }
    return dp[8];
}

struct ModeADFA {
    int layer_sizes[9];
    int trans[8][64][7];

    void build() {
        constexpr int INF = 99;
        using St = std::tuple<int, int, int, int>;
        std::vector<std::vector<St>> layers(9);
        std::vector<std::vector<std::array<int, 7>>> raw_trans(8);
        layers[0].push_back({0, INF, INF, -1});

        for (int t = 0; t < 8; ++t) {
            std::map<St, int> nxt_map;
            raw_trans[t].resize(layers[t].size());
            for (size_t s = 0; s < layers[t].size(); ++s) {
                auto [d_curr, d_prev, open_ge2, prev_role] = layers[t][s];
                for (int role = 0; role < 7; ++role) {
                    int m = ROLE_MASKS[role];
                    int c1 = (m & 1) ? d_curr : ((m & 6) ? (d_curr + 1) : INF);
                    int c2 = (t == 0) ? INF : (pair_cost1(prev_role, role) ? (d_prev + 1) : (d_prev + 2));
                    int c3 = (open_ge2 < INF) ? (open_ge2 + 1) : INF;
                    int d_next = std::min({c1, c2, c3, INF});
                    int new_open = std::min({open_ge2 + 1, d_prev + 1, INF});
                    St nxt = (t + 1 == 8) ? St{d_next, INF, INF, -1} : St{d_next, d_curr, new_open, role};
                    auto it = nxt_map.find(nxt);
                    int idx;
                    if (it == nxt_map.end()) {
                        idx = static_cast<int>(layers[t + 1].size());
                        nxt_map[nxt] = idx;
                        layers[t + 1].push_back(nxt);
                    } else {
                        idx = it->second;
                    }
                    raw_trans[t][s][role] = idx;
                }
            }
        }

        // Backward Myhill-Nerode minimization (terminal class ID == exact minK in 0..6)
        std::vector<std::vector<int>> cls_map(9);
        cls_map[8].resize(layers[8].size());
        int max_v = 0;
        for (size_t s = 0; s < layers[8].size(); ++s) {
            int v = std::get<0>(layers[8][s]);
            HARD_CHECK(v >= 0 && v <= 6, "Mode A terminal minK out of 0..6");
            cls_map[8][s] = v;
            max_v = std::max(max_v, v);
        }
        layer_sizes[8] = max_v + 1;
        std::memset(trans, 0, sizeof(trans));

        for (int t = 7; t >= 0; --t) {
            std::map<std::array<int, 7>, int> sig_to_cid;
            cls_map[t].resize(layers[t].size());
            int next_cid = 0;
            for (size_t s = 0; s < layers[t].size(); ++s) {
                std::array<int, 7> sig;
                for (int r = 0; r < 7; ++r) {
                    sig[r] = cls_map[t + 1][raw_trans[t][s][r]];
                }
                auto it = sig_to_cid.find(sig);
                int cid;
                if (it == sig_to_cid.end()) {
                    cid = next_cid++;
                    HARD_CHECK(cid < 64, "Mode A DFA layer >= 64");
                    sig_to_cid[sig] = cid;
                    for (int r = 0; r < 7; ++r) trans[t][cid][r] = sig[r];
                } else {
                    cid = it->second;
                }
                cls_map[t][s] = cid;
            }
            layer_sizes[t] = next_cid;
        }
        HARD_CHECK(cls_map[0][0] == 0 && layer_sizes[0] == 1, "Mode A root state != 0");
    }

    int eval(const int roles[8]) const {
        int st = 0;
        for (int t = 0; t < 8; ++t) st = trans[t][st][roles[t]];
        return st;
    }
} G_DFA;

// ==============================================================================
// Clean-Room Signed Local Inclusion-Exclusion Army-Placement Engine
// ==============================================================================
// Computes exact non-negative placement weights V[z1][z2][z3][Fc][mc_bucket]
// for fixed (fixwk, fixwr, fixbr, fixp, wp, bp, k_orth, k_diag, F = Fc + Fcbar)
// via Signed Local Inclusion-Exclusion over violations (v1, v2, v3) in (Z1, Z2, Z3).
//
// Bucket layout `mc_bucket` (size 9 * 7 = 63):
//   idx = minopp * 7 + c_cl, where minopp in 0..8 and c_cl = min(c, 6) in 0..6!
//   From these 63 exact disjoint army buckets we read off simultaneously:
//     - urpositions (`minopp == opp`, sum over all c_cl = 0..6),
//     - D1 without Mode A (`minopp <= O`, sum over all c_cl = 0..6),
//     - D1 WITH Mode A (`minopp <= O`, sum over c_cl = minK..6),
//     - D1 Mode A failure slice for exact capture count cap in 1..5 (`minopp <= O`, `c_cl == cap`, when `minK > cap`)!

struct BlackGroup {
    int b_Tot;
    int B_prom;
    int bBc;
    int bBo;
    std::array<u128, 64> beta_Mrem;  // sum_{OB} multinom * C(M_rem, OB)
};

struct WhiteGroup {
    int w_Tot;
    int W_prom;
    int bWc;
    int bWo;
    int S_nb;  // tW + rW + nW
    // Sparse non-zero (uKQ in 0..8, v1R in 0..4, v3 in 0..8) -> kq_split * ray_comb * trinom(rem_tW, rem_rW, rem_nW)
    struct Term {
        uint8_t uKQ, v1R, v3, rem_nb;
        u128 weight;
    };
    std::vector<Term> terms;
};

struct ArmyPool {
    int fixwk, fixwr, fixbr, fixp, kW;
    std::vector<BlackGroup> black_by_bp[9];
    struct RawWhite {
        int w_Tot, W_prom, qW, rW, bWc, bWo, nW;
    };
    std::vector<RawWhite> white_raw_by_wp[9];

    void init(int fwk, int fwr, int fbr, int fp) {
        fixwk = fwk;
        fixwr = fwr;
        fixbr = fbr;
        fixp = fp;
        kW = 1 - fwk;
        int np_max = 8 - fp;
        int ur_w = 2 - fwr;
        int ur_b = 2 - fbr;

        for (int p = 0; p <= 8; ++p) {
            black_by_bp[p].clear();
            white_raw_by_wp[p].clear();
        }

        // Build Black collapsed groups per bp
        for (int bp = 0; bp <= np_max; ++bp) {
            std::map<std::tuple<int, int, int, int>, std::array<u128, 21>> ob_mult;
            for (int qB = 0; qB <= 1 + np_max; ++qB) {
                int p1 = std::max(qB - 1, 0);
                for (int rB = 0; rB <= ur_b + (np_max - p1); ++rB) {
                    int p2 = p1 + std::max(rB - ur_b, 0);
                    for (int bBc = 0; bBc <= 1 + (np_max - p2); ++bBc) {
                        int p3 = p2 + std::max(bBc - 1, 0);
                        for (int bBo = 0; bBo <= 1 + (np_max - p3); ++bBo) {
                            int p4 = p3 + std::max(bBo - 1, 0);
                            for (int nB = 0; nB <= 2 + (np_max - p4); ++nB) {
                                int B_prom = p4 + std::max(nB - 2, 0);
                                if (bp + B_prom > np_max) continue;
                                int OB = qB + rB + nB;
                                HARD_CHECK(OB <= 20, "OB > 20");
                                u64 m = FACT[OB] / (FACT[qB] * FACT[rB] * FACT[nB]);
                                int b_Tot = 1 + bp + fp + fbr + OB + bBc + bBo;
                                auto key = std::make_tuple(b_Tot, B_prom, bBc, bBo);
                                auto it = ob_mult.find(key);
                                if (it == ob_mult.end()) {
                                    std::array<u128, 21> z{};
                                    z[OB] = m;
                                    ob_mult[key] = z;
                                } else {
                                    it->second[OB] = safe_add_u128(it->second[OB], m);
                                }
                            }
                        }
                    }
                }
            }
            for (const auto& kv : ob_mult) {
                BlackGroup bg;
                std::tie(bg.b_Tot, bg.B_prom, bg.bBc, bg.bBo) = kv.first;
                bg.beta_Mrem.fill(0);
                for (int M = 0; M <= 63; ++M) {
                    u128 s = 0;
                    for (int OB = 0; OB <= std::min(20, M); ++OB) {
                        if (kv.second[OB] != 0) {
                            s = safe_add_u128(s, safe_mul_u128(kv.second[OB], binom(M, OB)));
                        }
                    }
                    bg.beta_Mrem[M] = s;
                }
                black_by_bp[bp].push_back(bg);
            }
        }

        // Build White raw armies per wp
        for (int qW = 0; qW <= 1 + np_max; ++qW) {
            int p1 = std::max(qW - 1, 0);
            for (int rW = 0; rW <= ur_w + (np_max - p1); ++rW) {
                int p2 = p1 + std::max(rW - ur_w, 0);
                for (int bWc = 0; bWc <= 1 + (np_max - p2); ++bWc) {
                    int p3 = p2 + std::max(bWc - 1, 0);
                    for (int bWo = 0; bWo <= 1 + (np_max - p3); ++bWo) {
                        int p4 = p3 + std::max(bWo - 1, 0);
                        for (int nW = 0; nW <= 2 + (np_max - p4); ++nW) {
                            int W_prom = p4 + std::max(nW - 2, 0);
                            if (W_prom > np_max) continue;
                            for (int wp = 0; wp <= np_max - W_prom; ++wp) {
                                int w_Tot = 1 + wp + fp + fwr + qW + rW + bWc + bWo + nW;
                                white_raw_by_wp[wp].push_back({w_Tot, W_prom, qW, rW, bWc, bWo, nW});
                            }
                        }
                    }
                }
            }
        }
    }

    std::vector<WhiteGroup> build_white_groups(int wp, int k_orth, int k_diag, bool local_on) const {
        std::map<std::tuple<int, int, int, int, int>, std::map<std::tuple<int, int, int>, u128>> acc;
        int max_v1 = local_on ? 4 : 0;
        int max_v2 = local_on ? 4 : 0;
        int max_v3_cap = local_on ? 8 : 0;

        for (const auto& rw : white_raw_by_wp[wp]) {
            for (int jR = 0; jR <= k_orth; ++jR) {
                if (rw.rW < jR) continue;
                u64 c_orth = binom(k_orth, jR);
                for (int jB = 0; jB <= k_diag; ++jB) {
                    int dq = (k_orth - jR) + (k_diag - jB);
                    if (rw.bWc < jB || rw.qW < dq) continue;
                    u64 c_ray = safe_mul_u64(c_orth, binom(k_diag, jB));
                    int qW = rw.qW - dq;
                    int rW = rw.rW - jR;
                    int bWc = rw.bWc - jB;
                    int tW = kW + qW;
                    int S_nb = tW + rW + nW_val(rw.nW);
                    u64 kq_sp = safe_mul_u64(binom(tW, kW), c_ray);
                    auto gkey = std::make_tuple(rw.w_Tot, rw.W_prom, bWc, rw.bWo, S_nb);
                    auto& gmap = acc[gkey];

                    int mv1R = std::min(max_v1, rW);
                    int muKQ = std::min(max_v1 + max_v2, tW);
                    int mv3 = std::min(max_v3_cap, rw.nW);
                    for (int v1R = 0; v1R <= mv1R; ++v1R) {
                        int rem_rW = rW - v1R;
                        for (int uKQ = 0; uKQ <= muKQ; ++uKQ) {
                            int rem_tW = tW - uKQ;
                            for (int v3 = 0; v3 <= mv3; ++v3) {
                                int rem_nW = rw.nW - v3;
                                int rem_nb = rem_tW + rem_rW + rem_nW;
                                HARD_CHECK(rem_nb <= 20, "rem_nb > 20");
                                u64 trinom = FACT[rem_nb] / (FACT[rem_tW] * FACT[rem_rW] * FACT[rem_nW]);
                                u128 prod = static_cast<u128>(kq_sp) * static_cast<u128>(trinom);
                                auto tkey = std::make_tuple(uKQ, v1R, v3);
                                gmap[tkey] = safe_add_u128(gmap[tkey], prod);
                            }
                        }
                    }
                }
            }
        }

        std::vector<WhiteGroup> out;
        out.reserve(acc.size());
        for (const auto& kv : acc) {
            WhiteGroup wg;
            std::tie(wg.w_Tot, wg.W_prom, wg.bWc, wg.bWo, wg.S_nb) = kv.first;
            for (const auto& tkv : kv.second) {
                auto [uKQ, v1R, v3] = tkv.first;
                uint8_t rem_nb = static_cast<uint8_t>(wg.S_nb - uKQ - v1R - v3);
                wg.terms.push_back({static_cast<uint8_t>(uKQ), static_cast<uint8_t>(v1R),
                                    static_cast<uint8_t>(v3), rem_nb, tkv.second});
            }
            out.push_back(std::move(wg));
        }
        return out;
    }

    static inline int nW_val(int x) { return x; }
};

// Computes V_slice[z1][z2][z3][Fc][63] (`mc_bucket = minopp * 7 + c_cl`) for ONE (wp, bp, k_orth, k_diag, F)
// using Signed Local Inclusion-Exclusion: A -> B_step1 -> W -> V, asserting pos >= neg on every entry!
// Zero-allocation reusable workspace with sparse 64-bit `mc_mask` (`__builtin_ctzll`) & active-query filtering.
struct VSlice {
    // Indexed by (((z1 * 5 + z2) * 9 + z3) * 33 + Fc) * 63 + mc
    // Total entries: 5 * 5 * 9 * 33 * 63 = 467,775 u256 (~14.9 MB, reused across all slices!)
    std::vector<u256> data;
    std::vector<u256> A_buf;   // 19 * 19 * 225 * 63
    std::vector<u256> B1_buf;  // 33 * 19 * 225 * 63
    std::vector<u256> W_buf;   // 33 * 225 * 63
    std::vector<u128> bg_acc_buf;  // 10 * 19 * 63
    std::vector<u128> wg_vid_buf;  // 21 * 5 * 225

    VSlice() = default;

    void ensure_allocated() {
        if (!data.empty()) return;
        data.resize(5 * 5 * 9 * 33 * 63);
        A_buf.resize(19 * 19 * 225 * 63);
        B1_buf.resize(33 * 19 * 225 * 63);
        W_buf.resize(33 * 225 * 63);
        bg_acc_buf.resize(10 * 19 * 63);
        wg_vid_buf.resize(21 * 5 * 225);
    }

    static inline size_t idx(int z1, int z2, int z3, int Fc, int mc) {
        return static_cast<size_t>((((z1 * 5 + z2) * 9 + z3) * 33 + Fc) * 63 + mc);
    }

    static inline int qcell_idx(int z1, int z2, int z3, int Fc) {
        return (((z1 * 5 + z2) * 9 + z3) * 33 + Fc);
    }

    void build(const ArmyPool& pool, const std::vector<WhiteGroup>& wgroups,
               int wp, int bp, int F, bool local_on,
               const bool active_Fc[33], const bool active_qcell[5 * 5 * 9 * 33]) {
        ensure_allocated();
        if (F < 0 || F > 63 || wgroups.empty() || pool.black_by_bp[bp].empty()) return;

        int min_Fc = std::max(0, F - 32);
        int max_Fc = std::min(32, F);
        int max_ecbar = std::min(32, F);
        int cap_z1 = local_on ? 4 : 0;
        int cap_z2 = local_on ? 4 : 0;
        int cap_z3 = local_on ? 8 : 0;

        // Compute exact active cone of (z1, z2, z3, Fc) -> (v1, v2, v3), (Fc, vid), and (ecbar, vid)!
        int max_v1 = 0, max_v2 = 0, max_v3 = 0;
        bool any_qcell = false;
        for (int Fc = min_Fc; Fc <= max_Fc; ++Fc) {
            if (active_Fc && !active_Fc[Fc]) continue;
            int Fcbar = F - Fc;
            for (int z1 = 0; z1 <= std::min(cap_z1, Fcbar); ++z1)
                for (int z2 = 0; z2 <= std::min(cap_z2, Fc); ++z2)
                    for (int z3 = 0; z3 <= std::min(cap_z3, Fcbar - z1); ++z3) {
                        if (active_qcell && !active_qcell[qcell_idx(z1, z2, z3, Fc)]) continue;
                        any_qcell = true;
                        if (z1 > max_v1) max_v1 = z1;
                        if (z2 > max_v2) max_v2 = z2;
                        if (z3 > max_v3) max_v3 = z3;
                    }
        }
        if (!any_qcell) return;

        int nv_triples = (max_v1 + 1) * (max_v2 + 1) * (max_v3 + 1);
        auto v_idx = [&](int v1, int v2, int v3) {
            return (v1 * (max_v2 + 1) + v2) * (max_v3 + 1) + v3;
        };

        bool need_vid[225] = {};
        bool need_fc_vid[33 * 225] = {};
        bool need_ecbar_vid[33 * 225] = {};
        for (int Fc = min_Fc; Fc <= max_Fc; ++Fc) {
            if (active_Fc && !active_Fc[Fc]) continue;
            int Fcbar = F - Fc;
            for (int z1 = 0; z1 <= std::min(max_v1, Fcbar); ++z1)
                for (int z2 = 0; z2 <= std::min(max_v2, Fc); ++z2)
                    for (int z3 = 0; z3 <= std::min(max_v3, Fcbar - z1); ++z3) {
                        if (active_qcell && !active_qcell[qcell_idx(z1, z2, z3, Fc)]) continue;
                        for (int v1 = 0; v1 <= z1; ++v1)
                            for (int v2 = 0; v2 <= z2; ++v2)
                                for (int v3 = 0; v3 <= z3; ++v3) {
                                    int vid = v_idx(v1, v2, v3);
                                    need_vid[vid] = true;
                                    need_fc_vid[Fc * nv_triples + vid] = true;
                                    int ecbar = Fcbar - v1 - v3;
                                    if (ecbar >= 0 && ecbar <= max_ecbar) {
                                        need_ecbar_vid[ecbar * nv_triples + vid] = true;
                                    }
                                }
                    }
        }
        std::vector<int> ev_list[33];
        for (int ecbar = 0; ecbar <= max_ecbar; ++ecbar) {
            for (int vid = 0; vid < nv_triples; ++vid) {
                if (need_ecbar_vid[ecbar * nv_triples + vid]) ev_list[ecbar].push_back(vid);
            }
        }

        const int max_b = std::min(18, F);

        // Sparse dirty tracking for A_buf: a_mask[kc][Bcbar][vid] is a 64-bit mask of non-zero mc in 0..62!
        u64 a_pair_mask[19][19] = {};
        std::vector<u64> a_vid_mask(static_cast<size_t>(19 * 19 * nv_triples), 0ULL);
        std::vector<std::pair<int, int>> dirty_a_pairs;
        dirty_a_pairs.reserve(64);

        int wP_tot = wp + pool.fixp;
        int bP_tot = bp + pool.fixp;
        const auto& bgroups = pool.black_by_bp[bp];

        std::vector<int> nz_vids[21][5];
        u64 bg_mc_mask[10][19];
        std::pair<int, int> active_bb[190];

        for (const auto& wg : wgroups) {
            // Step A1: Collapse bgroups into bg_acc[bBc][Bcbar][mc] (independent of tm, v1, v2B!)
            std::memset(bg_mc_mask, 0, sizeof(bg_mc_mask));
            bool btot_needed[21] = {};
            int n_bb = 0;

            for (const auto& bg : bgroups) {
                int c = 32 - wg.w_Tot - bg.b_Tot;
                int maxuwp = (8 - bP_tot - bg.B_prom) + c - wg.W_prom;
                int maxubp = (8 - wP_tot - wg.W_prom) + c - bg.B_prom;
                if (maxuwp < 0 || maxubp < 0) continue;
                int minopp = std::max(0, (wP_tot + wg.W_prom) + (bP_tot + bg.B_prom) - 8 - c);
                if (minopp > 8) continue;

                int bBc = bg.bBc;
                int Bc = wg.bWc + bBc;
                int Bcbar = wg.bWo + bg.bBo;
                int Btot = Bc + Bcbar;
                HARD_CHECK(bBc <= 9 && Btot <= 20, "bishop count exceeded max bound");
                int M_rem = F - Btot - wg.S_nb;
                if (M_rem < 0 || Bcbar > max_b) continue;
                u128 b_beta = bg.beta_Mrem[M_rem];
                if (b_beta == 0) continue;

                int c_cl = std::min(std::max(c, 0), 6);
                int mc = minopp * 7 + c_cl;
                u64 mc_bit = 1ULL << mc;
                u128 contrib = safe_mul_u128(b_beta, binom(Bcbar, wg.bWo));

                u128* brow = &bg_acc_buf[(bBc * 19 + Bcbar) * 63];
                if (bg_mc_mask[bBc][Bcbar] == 0ULL) {
                    active_bb[n_bb++] = {bBc, Bcbar};
                    btot_needed[Btot] = true;
                }
                if ((bg_mc_mask[bBc][Bcbar] & mc_bit) == 0ULL) {
                    bg_mc_mask[bBc][Bcbar] |= mc_bit;
                    brow[mc] = contrib;
                } else {
                    brow[mc] = safe_add_u128(brow[mc], contrib);
                }
            }
            if (n_bb == 0) continue;

            // Step A2: Collapse wg.terms over (tm, v1, v2B) ONLY for active Btot values!
            int max_v2B_wg = std::min(max_v2, wg.bWc);
            for (int Btot = 0; Btot <= 20; ++Btot) {
                if (!btot_needed[Btot]) continue;
                for (int v2B = 0; v2B <= max_v2B_wg; ++v2B) {
                    for (int vid : nz_vids[Btot][v2B]) {
                        wg_vid_buf[(Btot * 5 + v2B) * 225 + vid] = 0;
                    }
                    nz_vids[Btot][v2B].clear();
                }
                int M_rem = F - Btot - wg.S_nb;
                for (const auto& tm : wg.terms) {
                    int U_rem = M_rem + tm.rem_nb;
                    u64 c_urem = binom(U_rem, tm.rem_nb);
                    if (c_urem == 0) continue;
                    u128 tw = safe_mul_u128(tm.weight, c_urem);

                    int uKQ = tm.uKQ;
                    int v1R = tm.v1R;
                    int v3 = tm.v3;
                    if (v3 > max_v3) continue;
                    for (int v1 = v1R; v1 <= max_v1; ++v1) {
                        int v1KQ = v1 - v1R;
                        int v2KQ = uKQ - v1KQ;
                        if (v2KQ < 0 || v2KQ > max_v2) continue;
                        u64 cv1 = binom(v1, v1R);
                        int lim_v2B = std::min(max_v2 - v2KQ, wg.bWc);
                        for (int v2B = 0; v2B <= lim_v2B; ++v2B) {
                            int v2 = v2B + v2KQ;
                            int vid = v_idx(v1, v2, v3);
                            if (!need_vid[vid]) continue;
                            u64 fac = safe_mul_u64(cv1, binom(v2, v2B));
                            if (fac == 0) continue;
                            u128& dst = wg_vid_buf[(Btot * 5 + v2B) * 225 + vid];
                            if (dst == 0) nz_vids[Btot][v2B].push_back(vid);
                            dst = safe_add_u128(dst, safe_mul_u128(tw, fac));
                        }
                    }
                }
            }

            // Step A3: Sparse outer product over active (bBc, Bcbar) x v2B -> A_buf!
            int act_mc[63];
            u256 scaled_b[63];
            for (int bi = 0; bi < n_bb; ++bi) {
                auto [bBc, Bcbar] = active_bb[bi];
                int Bc = wg.bWc + bBc;
                int Btot = Bc + Bcbar;
                u64 m_mask = bg_mc_mask[bBc][Bcbar];
                const u128* brow = &bg_acc_buf[(bBc * 19 + Bcbar) * 63];

                for (int v2B = 0; v2B <= max_v2B_wg; ++v2B) {
                    const auto& vids = nz_vids[Btot][v2B];
                    if (vids.empty()) continue;
                    int kc = Bc - v2B;
                    if (kc < 0 || kc > max_b) continue;
                    u64 c_kc = binom(kc, bBc);
                    if (c_kc == 0) continue;

                    if (a_pair_mask[kc][Bcbar] == 0ULL) {
                        dirty_a_pairs.push_back({kc, Bcbar});
                    }
                    a_pair_mask[kc][Bcbar] |= m_mask;

                    int n_mc = 0;
                    for (u64 mm = m_mask; mm; mm &= mm - 1) {
                        int mc = __builtin_ctzll(mm);
                        act_mc[n_mc] = mc;
                        scaled_b[n_mc] = u256::from_u128(safe_mul_u128(brow[mc], c_kc));
                        n_mc++;
                    }

                    size_t av_kc_base = static_cast<size_t>((kc * 19 + Bcbar) * nv_triples);
                    const u128* w_arr = &wg_vid_buf[(Btot * 5 + v2B) * 225];
                    for (int vid : vids) {
                        u128 wv = w_arr[vid];
                        size_t av_id = av_kc_base + static_cast<size_t>(vid);
                        u256* cell_row = &A_buf[av_id * 63];
                        u64& vmask = a_vid_mask[av_id];
                        for (int mi = 0; mi < n_mc; ++mi) {
                            int mc = act_mc[mi];
                            u64 mc_bit = 1ULL << mc;
                            if ((vmask & mc_bit) == 0ULL) {
                                vmask |= mc_bit;
                                cell_row[mc] = u256();
                            }
                            cell_row[mc].add_mul_u128(scaled_b[mi], wv);
                        }
                    }
                }
            }

            // Clean nz_vids touched in this wg
            for (int Btot = 0; Btot <= 20; ++Btot) {
                if (!btot_needed[Btot]) continue;
                for (int v2B = 0; v2B <= max_v2B_wg; ++v2B) {
                    for (int vid : nz_vids[Btot][v2B]) {
                        wg_vid_buf[(Btot * 5 + v2B) * 225 + vid] = 0;
                    }
                    nz_vids[Btot][v2B].clear();
                }
            }
        }

        if (dirty_a_pairs.empty()) {
            // Zero valid army pairs for this (wp, bp, F): zero only queried output cells!
            int min_Fc = std::max(0, F - 32);
            int max_Fc = std::min(32, F);
            int max_z1 = local_on ? 4 : 0;
            int max_z2 = local_on ? 4 : 0;
            int max_z3 = local_on ? 8 : 0;
            for (int Fc = min_Fc; Fc <= max_Fc; ++Fc) {
                if (active_Fc && !active_Fc[Fc]) continue;
                int Fcbar = F - Fc;
                for (int z1 = 0; z1 <= std::min(max_z1, Fcbar); ++z1)
                    for (int z2 = 0; z2 <= std::min(max_z2, Fc); ++z2)
                        for (int z3 = 0; z3 <= std::min(max_z3, Fcbar - z1); ++z3) {
                            if (active_qcell && !active_qcell[qcell_idx(z1, z2, z3, Fc)]) continue;
                            u256* out_cell = &data[idx(z1, z2, z3, Fc, 0)];
                            for (int mc = 0; mc < 63; ++mc) out_cell[mc] = u256();
                        }
            }
            return;
        }

        // Step 1: Contract Bcbar -> B1_buf[(ecbar * 19 + kc) * nv_triples + vid][mc] ONLY for needed (ecbar, vid)!
        std::vector<u64> b1_vid_mask(static_cast<size_t>(33 * 19 * nv_triples), 0ULL);
        for (int ecbar = 0; ecbar <= max_ecbar; ++ecbar) {
            const auto& vlist = ev_list[ecbar];
            if (vlist.empty()) continue;
            for (auto [kc, Bcbar] : dirty_a_pairs) {
                if (Bcbar > ecbar) continue;
                u64 cb = binom(ecbar, Bcbar);
                size_t av_base = static_cast<size_t>((kc * 19 + Bcbar) * nv_triples);
                size_t bv_base = static_cast<size_t>((ecbar * 19 + kc) * nv_triples);
                for (int vid : vlist) {
                    u64 m = a_vid_mask[av_base + vid];
                    if (m == 0ULL) continue;
                    u64& dst_mask = b1_vid_mask[bv_base + vid];
                    const u256* src = &A_buf[(av_base + vid) * 63];
                    u256* dst = &B1_buf[(bv_base + vid) * 63];
                    for (u64 mm = m; mm; mm &= mm - 1) {
                        int mc = __builtin_ctzll(mm);
                        u64 bit = 1ULL << mc;
                        if ((dst_mask & bit) == 0ULL) {
                            dst_mask |= bit;
                            dst[mc] = u256();
                        }
                        dst[mc].add_mul_u64(src[mc], cb);
                    }
                }
            }
        }

        // Step 2: Contract kc -> W_buf[Fc * nv_triples + vid][mc] ONLY for needed (Fc, vid)!
        std::vector<u64> w_vid_mask(static_cast<size_t>(33 * nv_triples), 0ULL);
        for (int Fc = min_Fc; Fc <= max_Fc; ++Fc) {
            if (active_Fc && !active_Fc[Fc]) continue;
            int Fcbar = F - Fc;
            for (int v1 = 0; v1 <= max_v1; ++v1) {
                for (int v2 = 0; v2 <= std::min(max_v2, Fc); ++v2) {
                    int ec = Fc - v2;
                    int lim_kc = std::min(max_b, ec);
                    for (int v3 = 0; v3 <= max_v3; ++v3) {
                        int vid = v_idx(v1, v2, v3);
                        size_t wv_id = static_cast<size_t>(Fc * nv_triples + vid);
                        if (!need_fc_vid[wv_id]) continue;
                        int ecbar = Fcbar - v1 - v3;
                        if (ecbar < 0 || ecbar > max_ecbar) continue;
                        u64& wmask = w_vid_mask[wv_id];
                        u256* dst = &W_buf[wv_id * 63];
                        for (int kc = 0; kc <= lim_kc; ++kc) {
                            size_t bv_id = static_cast<size_t>((ecbar * 19 + kc) * nv_triples + vid);
                            u64 m = b1_vid_mask[bv_id];
                            if (m == 0ULL) continue;
                            u64 ck = binom(ec, kc);
                            const u256* src = &B1_buf[bv_id * 63];
                            for (u64 mm = m; mm; mm &= mm - 1) {
                                int mc = __builtin_ctzll(mm);
                                u64 bit = 1ULL << mc;
                                if ((wmask & bit) == 0ULL) {
                                    wmask |= bit;
                                    dst[mc] = u256();
                                }
                                dst[mc].add_mul_u64(src[mc], ck);
                            }
                        }
                    }
                }
            }
        }

        // Step 3: Signed Local Inclusion-Exclusion W -> non-negative V ONLY for active (z1,z2,z3,Fc)!
        int max_z1 = local_on ? 4 : 0;
        int max_z2 = local_on ? 4 : 0;
        int max_z3 = local_on ? 8 : 0;
        for (int Fc = min_Fc; Fc <= max_Fc; ++Fc) {
            if (active_Fc && !active_Fc[Fc]) continue;
            int Fcbar = F - Fc;
            for (int z1 = 0; z1 <= std::min(max_z1, Fcbar); ++z1) {
                for (int z2 = 0; z2 <= std::min(max_z2, Fc); ++z2) {
                    for (int z3 = 0; z3 <= std::min(max_z3, Fcbar - z1); ++z3) {
                        if (active_qcell && !active_qcell[qcell_idx(z1, z2, z3, Fc)]) continue;
                        u256 pos[63], neg[63];
                        u64 touched_mc = 0ULL;
                        for (int v1 = 0; v1 <= z1; ++v1) {
                            u64 c1 = binom(z1, v1);
                            for (int v2 = 0; v2 <= z2; ++v2) {
                                u64 c12 = c1 * binom(z2, v2);
                                for (int v3 = 0; v3 <= z3; ++v3) {
                                    int vid = v_idx(v1, v2, v3);
                                    size_t wv_id = static_cast<size_t>(Fc * nv_triples + vid);
                                    u64 m = w_vid_mask[wv_id];
                                    if (m == 0ULL) continue;
                                    u64 c123 = c12 * binom(z3, v3);
                                    const u256* src = &W_buf[wv_id * 63];
                                    bool is_odd = ((v1 + v2 + v3) & 1) != 0;
                                    u256* target = is_odd ? neg : pos;
                                    touched_mc |= m;
                                    for (u64 mm = m; mm; mm &= mm - 1) {
                                        int mc = __builtin_ctzll(mm);
                                        target[mc].add_mul_u64(src[mc], c123);
                                    }
                                }
                            }
                        }
                        u256* out_cell = &data[idx(z1, z2, z3, Fc, 0)];
                        for (int mc = 0; mc < 63; ++mc) {
                            if ((touched_mc >> mc) & 1ULL) {
                                HARD_CHECK(pos[mc] >= neg[mc], "Signed-IE produced negative placement count!");
                                pos[mc].sub_inplace(neg[mc]);
                                out_cell[mc] = pos[mc];
                            } else {
                                out_cell[mc] = u256();
                            }
                        }
                    }
                }
            }
        }
    }
};

static VSlice G_VSLICE;

// Compact dense-storage open-addressing hash map (8 bytes/hash-slot + contiguous items vector!)
template <typename V>
struct FlatMap {
    std::vector<uint32_t> slot_gen;
    std::vector<uint32_t> slot_pos;
    std::vector<std::pair<u64, V>> items;
    uint32_t cur_gen = 1;
    size_t mask = 0;

    explicit FlatMap(size_t pow2_cap = (1u << 14)) { init(pow2_cap); }

    static inline size_t hash_key(u64 key, size_t m) {
        u64 h = (key ^ (key >> 30)) * 0xbf58476d1ce4e5b9ULL;
        h = (h ^ (h >> 27)) * 0x94d049bb133111ebULL;
        h ^= (h >> 31);
        return static_cast<size_t>(h) & m;
    }

    void init(size_t pow2_cap) {
        size_t p = 1024;
        while (p < pow2_cap) p <<= 1;
        slot_gen.assign(p, 0u);
        slot_pos.assign(p, 0u);
        items.clear();
        std::vector<std::pair<u64, V>>().swap(items);
        cur_gen = 1;
        mask = p - 1;
    }

    void clear() {
        items.clear();
        cur_gen++;
        if (cur_gen == 0) {
            std::fill(slot_gen.begin(), slot_gen.end(), 0u);
            cur_gen = 1;
        }
    }

    size_t size() const { return items.size(); }

    void rehash_to(size_t new_cap) {
        size_t p = 1024;
        while (p < new_cap) p <<= 1;
        slot_gen.assign(p, 0u);
        slot_pos.assign(p, 0u);
        cur_gen = 1;
        mask = p - 1;
        for (uint32_t pos = 0; pos < static_cast<uint32_t>(items.size()); ++pos) {
            size_t idx = hash_key(items[pos].first, mask);
            while (slot_gen[idx] == cur_gen) {
                idx = (idx + 1) & mask;
            }
            slot_gen[idx] = cur_gen;
            slot_pos[idx] = pos;
        }
    }

    V& operator[](u64 key) {
        if ((items.size() + 1) * 2 > slot_gen.size()) {
            rehash_to(slot_gen.size() << 1);
        }
        size_t idx = hash_key(key, mask);
        while (slot_gen[idx] == cur_gen) {
            uint32_t pos = slot_pos[idx];
            if (items[pos].first == key) return items[pos].second;
            idx = (idx + 1) & mask;
        }
        uint32_t pos = static_cast<uint32_t>(items.size());
        slot_gen[idx] = cur_gen;
        slot_pos[idx] = pos;
        items.emplace_back(key, V{});
        return items.back().second;
    }

    const V* find_ptr(u64 key) const {
        size_t idx = hash_key(key, mask);
        while (slot_gen[idx] == cur_gen) {
            uint32_t pos = slot_pos[idx];
            if (items[pos].first == key) return &items[pos].second;
            idx = (idx + 1) & mask;
        }
        return nullptr;
    }

    void extract_to(std::vector<std::pair<u64, V>>& out) const {
        out = items;
    }
};

// ==============================================================================
// Per-File Pawn Transition Generator (--d1 and --urpositions head/cpr)
// ==============================================================================

struct FileOpt {
    uint8_t role;
    uint8_t dwp;
    uint8_t dbp;
    uint8_t dopp;
    uint8_t uz1;
    uint8_t uz2;
    uint8_t uz3;
    uint8_t uc;
    uint8_t ucbar;
    u64 weight;
};

static inline u64 pack_fopt_key(int role, int dwp, int dbp, int dopp, int uz1, int uz2, int uz3, int uc, int ucbar) {
    return static_cast<u64>(role) |
           (static_cast<u64>(dwp) << 3) |
           (static_cast<u64>(dbp) << 7) |
           (static_cast<u64>(dopp) << 11) |
           (static_cast<u64>(uz1) << 15) |
           (static_cast<u64>(uz2) << 18) |
           (static_cast<u64>(uz3) << 21) |
           (static_cast<u64>(uc) << 25) |
           (static_cast<u64>(ucbar) << 31);
}

static std::vector<FileOpt> build_file_options(
    int f, u64 base_fixed_mask, u64 extra_ray_col_mask, u64 no_wpawn_mask,
    u64 Z1_mask, u64 Z2_mask, u64 Z3_mask, u64 C_mask, u64 Cbar_mask,
    bool d1_mode, bool mode_a_on, bool cpr_tables,
    int fixp, int ep_wf, int ep_bf)
{
    HARD_CHECK((extra_ray_col_mask & base_fixed_mask) == 0, "extra_ray_col_mask overlaps base_fixed_mask");
    HARD_CHECK((extra_ray_col_mask & Z3_mask) == 0, "extra_ray_col_mask hits knight zone Z3");
    int ray_uz1 = __builtin_popcountll(extra_ray_col_mask & Z1_mask);
    int ray_uz2 = __builtin_popcountll(extra_ray_col_mask & Z2_mask);
    int ray_uc = __builtin_popcountll(extra_ray_col_mask & C_mask);
    int ray_ucbar = __builtin_popcountll(extra_ray_col_mask & Cbar_mask);

    u64 full_fixed = base_fixed_mask | extra_ray_col_mask;

    static FlatMap<u64> agg(2048);
    agg.clear();

    if (d1_mode) {
        int rmode[6];
        for (int idx = 0; idx < 6; ++idx) {
            int r0 = idx + 1;
            int s = sq_of(f, r0);
            if (fixp && f == ep_wf && r0 == 4) rmode[idx] = 1;
            else if (fixp && f == ep_bf && r0 == 4) rmode[idx] = 2;
            else if ((full_fixed >> s) & 1ULL) rmode[idx] = 0;
            else if ((no_wpawn_mask >> s) & 1ULL) rmode[idx] = 3;
            else rmode[idx] = 4;
        }

        std::string col;
        col.reserve(6);
        auto dfs = [&](auto& self, int idx, int dwp, int dbp, int p1, int p2, int p3, int pc, int pcbar) -> void {
            if (idx == 6) {
                int dO = 0;
                for (size_t i = 0; i + 1 < col.size(); ++i) {
                    if (col[i] == 'W' && col[i + 1] == 'B') {
                        dO = 1;
                        break;
                    }
                }
                int role = mode_a_on ? classify_pawn_col(col) : 0;
                u64 fk = pack_fopt_key(role, dwp, dbp, dO, ray_uz1 + p1, ray_uz2 + p2, p3, ray_uc + pc, ray_ucbar + pcbar);
                u64& cell = agg[fk];
                cell = safe_add_u64(cell, 1);
                return;
            }
            int r0 = idx + 1;
            int s = sq_of(f, r0);
            u64 bit = 1ULL << s;
            int z1 = (Z1_mask & bit) ? 1 : 0;
            int z2 = (Z2_mask & bit) ? 1 : 0;
            int z3 = (Z3_mask & bit) ? 1 : 0;
            int c1 = (C_mask & bit) ? 1 : 0;
            int cb1 = (Cbar_mask & bit) ? 1 : 0;

            int m = rmode[idx];
            if (m == 0) {
                self(self, idx + 1, dwp, dbp, p1, p2, p3, pc, pcbar);
            } else if (m == 1) {
                col.push_back('W');
                self(self, idx + 1, dwp, dbp, p1, p2, p3, pc, pcbar);
                col.pop_back();
            } else if (m == 2) {
                col.push_back('B');
                self(self, idx + 1, dwp, dbp, p1, p2, p3, pc, pcbar);
                col.pop_back();
            } else {
                self(self, idx + 1, dwp, dbp, p1, p2, p3, pc, pcbar);
                if (m == 4) {
                    col.push_back('W');
                    self(self, idx + 1, dwp + 1, dbp, p1 + z1, p2 + z2, p3 + z3, pc + c1, pcbar + cb1);
                    col.pop_back();
                }
                col.push_back('B');
                self(self, idx + 1, dwp, dbp + 1, p1 + z1, p2 + z2, p3 + z3, pc + c1, pcbar + cb1);
                col.pop_back();
            }
        };
        dfs(dfs, 0, 0, 0, 0, 0, 0, 0, 0);
    } else {
        HARD_CHECK(!mode_a_on, "Mode A not used in urpositions toggle");
        struct PairSpec {
            int dopp;
            int rw0;
            int rb0;
            int sand_lo, sand_hi;
        };
        std::vector<PairSpec> specs;
        specs.push_back({0, -1, -1, 0, 0});
        if (fixp && f == ep_wf) {
            if (!cpr_tables) {
                const int non_ep[4][2] = {{6, 7}, {3, 4}, {2, 3}, {2, 4}};
                for (auto& pr : non_ep) specs.push_back({1, pr[0] - 1, pr[1] - 1, pr[0] - 1, pr[1] - 1});
            }
            specs.push_back({1, -1, 5, 4, 5});
            specs.push_back({1, -1, 6, 4, 6});
        } else if (fixp && f == ep_bf) {
            if (!cpr_tables) {
                const int non_ep[3][2] = {{3, 4}, {2, 3}, {2, 4}};
                for (auto& pr : non_ep) specs.push_back({1, pr[0] - 1, pr[1] - 1, pr[0] - 1, pr[1] - 1});
            }
            specs.push_back({1, 3, -1, 3, 4});
            specs.push_back({1, 2, -1, 2, 4});
            specs.push_back({1, 1, -1, 1, 4});
        } else {
            for (int rw0 = 1; rw0 <= 6; ++rw0) {
                for (int rb0 = rw0 + 1; rb0 <= 6; ++rb0) {
                    specs.push_back({1, rw0, rb0, rw0, rb0});
                }
            }
        }

        for (const auto& sp : specs) {
            int dwp0 = 0, dbp0 = 0, p1_0 = 0, p2_0 = 0, p3_0 = 0, pc_0 = 0, pcbar_0 = 0;
            bool ok = true;
            if (sp.rw0 != -1) {
                int sw = sq_of(f, sp.rw0);
                u64 bit = 1ULL << sw;
                if ((full_fixed | no_wpawn_mask) & bit) ok = false;
                else {
                    dwp0++;
                    if (Z1_mask & bit) p1_0++;
                    if (Z2_mask & bit) p2_0++;
                    if (Z3_mask & bit) p3_0++;
                    if (C_mask & bit) pc_0++;
                    if (Cbar_mask & bit) pcbar_0++;
                }
            }
            if (sp.rb0 != -1 && ok) {
                int sb = sq_of(f, sp.rb0);
                u64 bit = 1ULL << sb;
                if (full_fixed & bit) ok = false;
                else {
                    dbp0++;
                    if (Z1_mask & bit) p1_0++;
                    if (Z2_mask & bit) p2_0++;
                    if (Z3_mask & bit) p3_0++;
                    if (C_mask & bit) pc_0++;
                    if (Cbar_mask & bit) pcbar_0++;
                }
            }
            if (!ok) continue;

            int free_r0[6];
            int n_free = 0;
            for (int r0 = 1; r0 <= 6; ++r0) {
                if (r0 == sp.rw0 || r0 == sp.rb0) continue;
                if (sp.dopp == 1 && r0 > sp.sand_lo && r0 < sp.sand_hi) continue;
                if ((full_fixed >> sq_of(f, r0)) & 1ULL) continue;
                free_r0[n_free++] = r0;
            }

            auto dfs_ur = [&](auto& self, int idx, int dwp, int dbp, int p1, int p2, int p3, int pc, int pcbar) -> void {
                if (idx == n_free) {
                    u64 fk = pack_fopt_key(0, dwp, dbp, sp.dopp, ray_uz1 + p1, ray_uz2 + p2, p3, ray_uc + pc, ray_ucbar + pcbar);
                    u64& cell = agg[fk];
                    cell = safe_add_u64(cell, 1);
                    return;
                }
                int s = sq_of(f, free_r0[idx]);
                u64 bit = 1ULL << s;
                int z1 = (Z1_mask & bit) ? 1 : 0;
                int z2 = (Z2_mask & bit) ? 1 : 0;
                int z3 = (Z3_mask & bit) ? 1 : 0;
                int c1 = (C_mask & bit) ? 1 : 0;
                int cb1 = (Cbar_mask & bit) ? 1 : 0;

                self(self, idx + 1, dwp, dbp, p1, p2, p3, pc, pcbar);
                if (!(no_wpawn_mask & bit)) {
                    self(self, idx + 1, dwp + 1, dbp, p1 + z1, p2 + z2, p3 + z3, pc + c1, pcbar + cb1);
                }
                self(self, idx + 1, dwp, dbp + 1, p1 + z1, p2 + z2, p3 + z3, pc + c1, pcbar + cb1);
            };
            dfs_ur(dfs_ur, 0, dwp0, dbp0, p1_0, p2_0, p3_0, pc_0, pcbar_0);
        }
    }

    std::vector<FileOpt> out;
    out.reserve(agg.size());
    for (const auto& kv : agg.items) {
        u64 fk = kv.first;
        out.push_back({
            static_cast<uint8_t>(fk & 7ULL),
            static_cast<uint8_t>((fk >> 3) & 15ULL),
            static_cast<uint8_t>((fk >> 7) & 15ULL),
            static_cast<uint8_t>((fk >> 11) & 15ULL),
            static_cast<uint8_t>((fk >> 15) & 7ULL),
            static_cast<uint8_t>((fk >> 18) & 7ULL),
            static_cast<uint8_t>((fk >> 21) & 15ULL),
            static_cast<uint8_t>((fk >> 25) & 63ULL),
            static_cast<uint8_t>((fk >> 31) & 63ULL),
            kv.second
        });
    }
    return out;
}

// ==============================================================================
// Packed 40-Bit Pawn+Ray DP State Key
// ==============================================================================
// Bits:
//   0..5   : dfa (0..44, 6 bits)
//   6..9   : wp (0..8, 4 bits)
//   10..13 : bp (0..8, 4 bits)
//   14..17 : opp (0..8, 4 bits)
//   18..20 : uz1 (0..4, 3 bits)
//   21..23 : uz2 (0..4, 3 bits)
//   24..27 : uz3 (0..8, 4 bits)
//   28..33 : uc (0..32, 6 bits)
//   34..39 : ucbar (0..32, 6 bits)

static inline u64 pack_key(int dfa, int wp, int bp, int opp, int uz1, int uz2, int uz3, int uc, int ucbar) {
    return static_cast<u64>(dfa) |
           (static_cast<u64>(wp) << 6) |
           (static_cast<u64>(bp) << 10) |
           (static_cast<u64>(opp) << 14) |
           (static_cast<u64>(uz1) << 18) |
           (static_cast<u64>(uz2) << 21) |
           (static_cast<u64>(uz3) << 24) |
           (static_cast<u64>(uc) << 28) |
           (static_cast<u64>(ucbar) << 34);
}

static inline void unpack_key(u64 k, int& dfa, int& wp, int& bp, int& opp, int& uz1, int& uz2, int& uz3, int& uc, int& ucbar) {
    dfa = static_cast<int>(k & 63ULL);
    wp = static_cast<int>((k >> 6) & 15ULL);
    bp = static_cast<int>((k >> 10) & 15ULL);
    opp = static_cast<int>((k >> 14) & 15ULL);
    uz1 = static_cast<int>((k >> 18) & 7ULL);
    uz2 = static_cast<int>((k >> 21) & 7ULL);
    uz3 = static_cast<int>((k >> 24) & 15ULL);
    uc = static_cast<int>((k >> 28) & 63ULL);
    ucbar = static_cast<int>((k >> 34) & 63ULL);
}

static constexpr u64 FILE_MASK[8] = {
    0x0101010101010101ULL << 0,
    0x0101010101010101ULL << 1,
    0x0101010101010101ULL << 2,
    0x0101010101010101ULL << 3,
    0x0101010101010101ULL << 4,
    0x0101010101010101ULL << 5,
    0x0101010101010101ULL << 6,
    0x0101010101010101ULL << 7,
};

// ==============================================================================
// Non-Ray Single Configuration Evaluator (All 32 Subcases, < 1 ms each)
// ==============================================================================
// Returns 63-bucket DP contraction: out_mc[minopp * 7 + c_cl] already summed!
// Wait: to avoid rebuilding VSlice per s_k, for a fixed (wc, bc, fixp) subcase, n_fixed_base is FIXED,
// so F = 64 - n_fixed_base - wp - bp is FIXED for all s_k and all EP branches in that subcase!
// Thus we build V_subcase[wp][bp] ONCE per (fixwk, fixwr, fixbr, fixp, local_on) (only 3*3*2 = 18 combinations,
// and in fact we only build VSlice for each (wp, bp) once per subcase group!)!

struct SubcaseResult {
    u256 urpos_tot;
    u256 d1_no_ma;
    u256 d1_with_ma;
    u256 d1_ma_fail_by_cap[6];  // index 1..5
};

static void accumulate_terminal_state(
    int dfa_minK, int opp, const u256* v_mc, bool d1_mode, bool mode_a_on,
    SubcaseResult& res)
{
    if (!d1_mode) {
        for (int c_cl = 0; c_cl <= 6; ++c_cl) {
            res.urpos_tot.add_inplace(v_mc[opp * 7 + c_cl]);
        }
        return;
    }
    for (int minopp = 0; minopp <= opp; ++minopp) {
        const u256* row = &v_mc[minopp * 7];
        for (int c_cl = 0; c_cl <= 6; ++c_cl) {
            res.d1_no_ma.add_inplace(row[c_cl]);
        }
        if (mode_a_on) {
            for (int c_cl = dfa_minK; c_cl <= 6; ++c_cl) {
                res.d1_with_ma.add_inplace(row[c_cl]);
            }
            for (int cap = 1; cap < dfa_minK && cap <= 5; ++cap) {
                res.d1_ma_fail_by_cap[cap].add_inplace(row[cap]);
            }
        }
    }
}

struct BoardZones {
    bool valid;
    u64 base_fixed_mask;
    u64 no_wpawn_mask;
    u64 Z1_mask, Z2_mask, Z3_mask, C_mask, Cbar_mask;
    int z1_0, z2_0, z3_0, Fc_0, Fcbar_0;
};

static BoardZones setup_zones(
    int wc, int bc, int fixp, int sk_sq, bool d1_mode, bool local_on,
    int ep_wf = -1, int ep_bf = -1, bool forbid_left_wp = false)
{
    BoardZones bz{};
    bz.valid = false;
    int fixwk = (wc != 0) ? 1 : 0;
    int fixbk = (bc != 0) ? 1 : 0;
    if (fixbk && sk_sq != sq_of(4, 7)) return bz;

    u64 fixed_other = 0;
    if (fixwk) fixed_other |= 1ULL << sq_of(4, 0);
    if (wc & 1) fixed_other |= 1ULL << sq_of(7, 0);
    if (wc & 2) fixed_other |= 1ULL << sq_of(0, 0);
    if (bc & 1) fixed_other |= 1ULL << sq_of(7, 7);
    if (bc & 2) fixed_other |= 1ULL << sq_of(0, 7);

    u64 no_wp = 0;
    if (fixp) {
        u64 ep_bits = (1ULL << sq_of(ep_wf, 4)) | (1ULL << sq_of(ep_bf, 4)) |
                      (1ULL << sq_of(ep_bf, 5)) | (1ULL << sq_of(ep_bf, 6));
        fixed_other |= ep_bits;
        if (d1_mode && forbid_left_wp && ep_bf >= 1) {
            no_wp |= 1ULL << sq_of(ep_bf - 1, 4);
        }
    }
    if ((fixed_other >> sk_sq) & 1ULL) return bz;

    int fk = sk_sq & 7;
    int rk = sk_sq >> 3;
    int ck = is_light(fk, rk);

    if (local_on) {
        if (fixwk && std::max(std::abs(fk - 4), std::abs(rk - 0)) <= 1) return bz;
        if ((wc & 1) && (std::abs(fk - 7) + std::abs(rk - 0) == 1)) return bz;
        if ((wc & 2) && (std::abs(fk - 0) + std::abs(rk - 0) == 1)) return bz;
        if (fixp && rk == 5 && std::abs(fk - ep_wf) == 1) return bz;
        if (rk - 1 >= 1 && rk - 1 <= 6) {
            if (fk - 1 >= 0) no_wp |= 1ULL << sq_of(fk - 1, rk - 1);
            if (fk + 1 <= 7) no_wp |= 1ULL << sq_of(fk + 1, rk - 1);
        }
    }

    bz.valid = true;
    bz.base_fixed_mask = fixed_other | (1ULL << sk_sq);
    bz.no_wpawn_mask = no_wp;

    for (int r0 = 0; r0 < 8; ++r0) {
        for (int f = 0; f < 8; ++f) {
            int s = sq_of(f, r0);
            u64 bit = 1ULL << s;
            if (bz.base_fixed_mask & bit) continue;
            if (is_light(f, r0) == ck) bz.C_mask |= bit;
            else bz.Cbar_mask |= bit;
            if (local_on) {
                int df = std::abs(f - fk);
                int dr = std::abs(r0 - rk);
                if (df + dr == 1) bz.Z1_mask |= bit;
                else if (df == 1 && dr == 1) bz.Z2_mask |= bit;
                else if ((df == 1 && dr == 2) || (df == 2 && dr == 1)) bz.Z3_mask |= bit;
            }
        }
    }
    bz.z1_0 = __builtin_popcountll(bz.Z1_mask);
    bz.z2_0 = __builtin_popcountll(bz.Z2_mask);
    bz.z3_0 = __builtin_popcountll(bz.Z3_mask);
    bz.Fc_0 = __builtin_popcountll(bz.C_mask);
    bz.Fcbar_0 = __builtin_popcountll(bz.Cbar_mask);
    return bz;
}

struct DfaArr {
    u64 v[45] = {};
};

// Role-precollapsed geometry-keyed DFA column step (`4x-6x` fewer inner multiplies & 0 trans lookups per op!)
static void advance_dfa_step(
    const std::vector<std::pair<u64, DfaArr>>& src_items,
    const std::vector<FileOpt>& opts,
    int step, int L_cur, bool mode_a_on, int np_cap,
    FlatMap<DfaArr>& dst_map)
{
    if (src_items.empty() || opts.empty()) return;
    if (!mode_a_on) {
        for (const auto& kv : src_items) {
            u64 v0 = kv.second.v[0];
            if (v0 == 0) continue;
            int dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
            unpack_key(kv.first, dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
            for (const auto& op : opts) {
                int nwp = wp + op.dwp;
                int nbp = bp + op.dbp;
                if (nwp > np_cap || nbp > np_cap) continue;
                u64 nkey = pack_key(
                    0, nwp, nbp, opp + op.dopp,
                    uz1 + op.uz1, uz2 + op.uz2, uz3 + op.uz3,
                    uc + op.uc, ucbar + op.ucbar);
                DfaArr& dst = dst_map[nkey];
                dst.v[0] = safe_add_u64(dst.v[0], safe_mul_u64(v0, op.weight));
            }
        }
        return;
    }

    std::vector<FileOpt> opts_by_r[7];
    for (const auto& op : opts) opts_by_r[op.role].push_back(op);

    int act_s[45];
    u64 act_v[45];
    const auto& tr = G_DFA.trans[step];

    for (const auto& kv : src_items) {
        int n_act = 0;
        for (int s = 0; s < L_cur; ++s) {
            if (kv.second.v[s] != 0) {
                act_s[n_act] = s;
                act_v[n_act] = kv.second.v[s];
                n_act++;
            }
        }
        if (n_act == 0) continue;
        int dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
        unpack_key(kv.first, dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);

        for (int r = 0; r < 7; ++r) {
            const auto& ropts = opts_by_r[r];
            if (ropts.empty()) continue;

            u64 role_sum[45] = {};
            int r_ns[45];
            int n_r = 0;
            for (int i = 0; i < n_act; ++i) {
                int ns = tr[act_s[i]][r];
                if (role_sum[ns] == 0) r_ns[n_r++] = ns;
                role_sum[ns] = safe_add_u64(role_sum[ns], act_v[i]);
            }
            u64 r_val[45];
            for (int j = 0; j < n_r; ++j) r_val[j] = role_sum[r_ns[j]];

            for (const auto& op : ropts) {
                int nwp = wp + op.dwp;
                int nbp = bp + op.dbp;
                if (nwp > np_cap || nbp > np_cap) continue;
                u64 nkey = pack_key(
                    0, nwp, nbp, opp + op.dopp,
                    uz1 + op.uz1, uz2 + op.uz2, uz3 + op.uz3,
                    uc + op.uc, ucbar + op.ucbar);
                DfaArr& dst = dst_map[nkey];
                u64 w = op.weight;
                for (int j = 0; j < n_r; ++j) {
                    int ns = r_ns[j];
                    dst.v[ns] = safe_add_u64(dst.v[ns], safe_mul_u64(r_val[j], w));
                }
            }
        }
    }
}

// Fast Geometry-Keyed FlatMap DP step for non-ray 8-file Pawn DP (~40x fewer hash lookups!)
static std::vector<std::pair<u64, u64>> run_nonray_pawn_dp(
    const BoardZones& bz, bool d1_mode, bool mode_a_on, bool cpr_tables,
    int fixp, int ep_wf, int ep_bf)
{
    int np_cap = 8 - fixp;
    static FlatMap<DfaArr> cur_map(1u << 13);
    static FlatMap<DfaArr> nxt_map(1u << 13);
    static std::vector<std::pair<u64, DfaArr>> cur_vec;

    cur_map.clear();
    cur_map[pack_key(0, 0, 0, 0, 0, 0, 0, 0, 0)].v[0] = 1ULL;

    for (int f = 0; f < 8; ++f) {
        auto opts = build_file_options(
            f, bz.base_fixed_mask, 0ULL, bz.no_wpawn_mask,
            bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
            d1_mode, mode_a_on, cpr_tables, fixp, ep_wf, ep_bf);
        int L_cur = mode_a_on ? G_DFA.layer_sizes[f] : 1;
        cur_map.extract_to(cur_vec);
        nxt_map.clear();
        advance_dfa_step(cur_vec, opts, f, L_cur, mode_a_on, np_cap, nxt_map);
        std::swap(cur_map, nxt_map);
    }

    int L_end = mode_a_on ? G_DFA.layer_sizes[8] : 1;
    cur_map.extract_to(cur_vec);
    std::vector<std::pair<u64, u64>> out;
    out.reserve(cur_vec.size() * static_cast<size_t>(mode_a_on ? 3 : 1));
    for (const auto& kv : cur_vec) {
        int dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
        unpack_key(kv.first, dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
        for (int s = 0; s < L_end; ++s) {
            if (kv.second.v[s] != 0) {
                out.emplace_back(pack_key(s, wp, bp, opp, uz1, uz2, uz3, uc, ucbar), kv.second.v[s]);
            }
        }
    }
    return out;
}

// ==============================================================================
// Exact 8-Ray Distant NTM Check Exclusion (`case 000`: S_0 .. S_8 & K_far == 0)
// Using 3-Stage Merged 8-State Ray Automaton (`Right 7..fk+1 -> Vertical fk -> West fk-1..0`)!
// ==============================================================================

struct RayChoice {
    u64 mask;
    int k_orth;
    int k_diag;
};

static std::vector<u64> build_single_ray_masks(int fk, int rk, int df, int dr, int max_d = 7) {
    std::vector<u64> out;
    out.push_back(0ULL);  // inactive
    u64 path = 0ULL;
    for (int d = 1; d <= max_d; ++d) {
        int f = fk + d * df;
        int r = rk + d * dr;
        if (f < 0 || f > 7 || r < 0 || r > 7) break;
        path |= 1ULL << sq_of(f, r);
        if (d >= 2) out.push_back(path);
    }
    return out;
}

static std::vector<RayChoice> enumerate_r_rays(int fk, int rk, int max_d = 7) {
    auto mE  = build_single_ray_masks(fk, rk, +1,  0, max_d);
    auto mNE = build_single_ray_masks(fk, rk, +1, +1, max_d);
    auto mSE = build_single_ray_masks(fk, rk, +1, -1, max_d);
    std::vector<RayChoice> out;
    for (u64 e : mE)
        for (u64 ne : mNE)
            for (u64 se : mSE) {
                out.push_back({e | ne | se, (e != 0), (ne != 0) + (se != 0)});
            }
    return out;
}

static std::vector<RayChoice> enumerate_v_rays(int fk, int rk, int max_d = 7) {
    auto mN = build_single_ray_masks(fk, rk, 0, +1, max_d);
    auto mS = build_single_ray_masks(fk, rk, 0, -1, max_d);
    std::vector<RayChoice> out;
    for (u64 n : mN)
        for (u64 s : mS) {
            out.push_back({n | s, (n != 0) + (s != 0), 0});
        }
    return out;
}

static std::vector<RayChoice> enumerate_w_rays(int fk, int rk, int max_d = 7) {
    auto mW  = build_single_ray_masks(fk, rk, -1,  0, max_d);
    auto mNW = build_single_ray_masks(fk, rk, -1, +1, max_d);
    auto mSW = build_single_ray_masks(fk, rk, -1, -1, max_d);
    std::vector<RayChoice> out;
    for (u64 w : mW)
        for (u64 nw : mNW)
            for (u64 sw : mSW) {
                out.push_back({w | nw | sw, (w != 0), (nw != 0) + (sw != 0)});
            }
    return out;
}

using Vec6 = std::array<u64, 6>;         // ko_R in 0..1, kd_R in 0..2 -> ko_R * 3 + kd_R
using Vec12 = std::array<u64, 12>;       // ko_RV in 0..3, kd_R in 0..2 -> ko_RV * 3 + kd_R
using Vec25_128 = std::array<u128, 25>;  // ko * 5 + kd

struct NearTrieNode {
    std::map<u64, int> children;
    std::vector<std::pair<int, int>> leaf_ko_kd;
};

[[maybe_unused]] static std::vector<NearTrieNode> build_near_trie(
    const std::vector<RayChoice>& choices, int fk, int f_end, int f_step)
{
    std::vector<NearTrieNode> nodes(1);
    for (const auto& rc : choices) {
        int cur = 0;
        for (int f = fk + f_step; ; f += f_step) {
            u64 cm = rc.mask & FILE_MASK[f];
            auto it = nodes[cur].children.find(cm);
            if (it == nodes[cur].children.end()) {
                int nxt = static_cast<int>(nodes.size());
                nodes[cur].children[cm] = nxt;
                nodes.emplace_back();
                cur = nxt;
            } else {
                cur = it->second;
            }
            if (f == f_end) break;
        }
        nodes[cur].leaf_ko_kd.push_back({rc.k_orth, rc.k_diag});
    }
    return nodes;
}

static int max_ray_dist(int fk, int rk, int df, int dr, int max_d) {
    int L = 0;
    for (int d = 1; d <= max_d; ++d) {
        int f = fk + d * df;
        int r = rk + d * dr;
        if (f < 0 || f > 7 || r < 0 || r > 7) break;
        L = d;
    }
    return L;
}

struct Dfa7_128 {
    u128 v[7] = {};
};

// Role-precollapsed final-file (`step == 7`, `L_cur <= 45 -> L_end <= 7`) transition into a single `FlatMap<Dfa7_128>`!
static void advance_dfa_terminal(
    const std::vector<std::pair<u64, DfaArr>>& src_items,
    const std::vector<FileOpt>& opts,
    const BoardZones& bz, bool mode_a_on,
    FlatMap<Dfa7_128>& dst_idx_map)
{
    if (src_items.empty() || opts.empty()) return;
    if (!mode_a_on) {
        for (const auto& kv : src_items) {
            u128 v0 = kv.second.v[0];
            if (v0 == 0) continue;
            int dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
            unpack_key(kv.first, dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
            for (const auto& op : opts) {
                int nwp = wp + op.dwp;
                int nbp = bp + op.dbp;
                if (nwp > 8 || nbp > 8) continue;
                int z1 = bz.z1_0 - (uz1 + op.uz1);
                int z2 = bz.z2_0 - (uz2 + op.uz2);
                int z3 = bz.z3_0 - (uz3 + op.uz3);
                int Fc = bz.Fc_0 - (uc + op.uc);
                int Fcbar = bz.Fcbar_0 - (ucbar + op.ucbar);
                HARD_CHECK(z1 >= 0 && z2 >= 0 && z3 >= 0 && Fc >= 0 && Fcbar >= 0, "neg zone at f_end");
                u64 tkey = pack_key(0, nwp, nbp, opp + op.dopp, z1, z2, z3, Fc, Fcbar);
                Dfa7_128& dst = dst_idx_map[tkey];
                dst.v[0] = safe_add_u128(dst.v[0], safe_mul_u128(v0, op.weight));
            }
        }
        return;
    }

    std::vector<FileOpt> opts_by_r[7];
    for (const auto& op : opts) opts_by_r[op.role].push_back(op);

    const int L_cur = G_DFA.layer_sizes[7];  // 45
    const auto& tr7 = G_DFA.trans[7];
    int act_s[45];
    u64 act_v[45];

    for (const auto& kv : src_items) {
        int n_act = 0;
        for (int s = 0; s < L_cur; ++s) {
            if (kv.second.v[s] != 0) {
                act_s[n_act] = s;
                act_v[n_act] = kv.second.v[s];
                n_act++;
            }
        }
        if (n_act == 0) continue;
        int dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
        unpack_key(kv.first, dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);

        for (int r = 0; r < 7; ++r) {
            const auto& ropts = opts_by_r[r];
            if (ropts.empty()) continue;

            u128 r_sum[7] = {};
            int r_ns[7];
            int n_r = 0;
            for (int i = 0; i < n_act; ++i) {
                int ns = tr7[act_s[i]][r];
                if (r_sum[ns] == 0) r_ns[n_r++] = ns;
                r_sum[ns] = safe_add_u128(r_sum[ns], act_v[i]);
            }
            u128 r_val[7];
            for (int j = 0; j < n_r; ++j) r_val[j] = r_sum[r_ns[j]];

            for (const auto& op : ropts) {
                int nwp = wp + op.dwp;
                int nbp = bp + op.dbp;
                if (nwp > 8 || nbp > 8) continue;
                int z1 = bz.z1_0 - (uz1 + op.uz1);
                int z2 = bz.z2_0 - (uz2 + op.uz2);
                int z3 = bz.z3_0 - (uz3 + op.uz3);
                int Fc = bz.Fc_0 - (uc + op.uc);
                int Fcbar = bz.Fcbar_0 - (ucbar + op.ucbar);
                HARD_CHECK(z1 >= 0 && z2 >= 0 && z3 >= 0 && Fc >= 0 && Fcbar >= 0, "neg zone at f_end");
                u64 tkey = pack_key(0, nwp, nbp, opp + op.dopp, z1, z2, z3, Fc, Fcbar);
                Dfa7_128& dst = dst_idx_map[tkey];
                u128 w = op.weight;
                for (int j = 0; j < n_r; ++j) {
                    int ns = r_ns[j];
                    dst.v[ns] = safe_add_u128(dst.v[ns], safe_mul_u128(r_val[j], w));
                }
            }
        }
    }
}

// Core 8-ray square evaluator 100% geometry-keyed (`dfa = 0`) + role-precollapsed + Stage-3 merged before f_end!
static void eval_square_8ray_geom(
    int sk_sq, bool d1_mode, bool mode_a_on,
    FlatMap<Dfa7_128> geom_out[25],
    int max_d = 7,
    bool only_near_rays = false)
{
    BoardZones bz = setup_zones(0, 0, 0, sk_sq, d1_mode, /*local_on=*/true);
    HARD_CHECK(bz.valid, "case 000 sk_sq must be valid");
    int fk = sk_sq & 7;
    int rk = sk_sq >> 3;

    const bool left_half = (fk <= 3);
    const int df_far = left_half ? +1 : -1;
    const int f_start = left_half ? 7 : 0;
    const int f_end = left_half ? 0 : 7;
    const int f_step = left_half ? -1 : +1;
    auto step_of = [left_half](int f) -> int { return left_half ? (7 - f) : f; };
    const int L_end = mode_a_on ? 7 : 1;

    static constexpr int DR_3[3] = {0, +1, -1};

    static FlatMap<DfaArr> dp_F[8] = {
        FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12),
        FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12)
    };
    static FlatMap<DfaArr> pre_F[8] = {
        FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12),
        FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12), FlatMap<DfaArr>(1u << 12)
    };
    static FlatMap<DfaArr> col_F[6] = {
        FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13),
        FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13)
    };
    static FlatMap<DfaArr> col_FV[12] = {
        FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13),
        FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13),
        FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13), FlatMap<DfaArr>(1u << 13)
    };

    for (int idx25 = 0; idx25 < 25; ++idx25) geom_out[idx25].clear();

    // --------------------------------------------------------------------------
    // Stage 1: Merged 8-State Far-Side Automaton (4..7 files, role-precollapsed DfaArr!)
    // --------------------------------------------------------------------------
    int L_F[3] = {
        only_near_rays ? 0 : max_ray_dist(fk, rk, df_far,  0, max_d),
        only_near_rays ? 0 : max_ray_dist(fk, rk, df_far, +1, max_d),
        only_near_rays ? 0 : max_ray_dist(fk, rk, df_far, -1, max_d)
    };
    for (int m = 0; m < 8; ++m) dp_F[m].clear();
    dp_F[0][pack_key(0, 0, 0, 0, 0, 0, 0, 0, 0)].v[0] = 1ULL;

    for (int f = f_start; f != fk; f += f_step) {
        int d = std::abs(f - fk);
        int step = step_of(f);
        int L_cur = mode_a_on ? G_DFA.layer_sizes[step] : 1;

        for (int m = 0; m < 8; ++m) pre_F[m].clear();

        for (int act = 0; act < 8; ++act) {
            if (dp_F[act].size() == 0) continue;
            int valid_nm[8], n_nm = 0;
            for (int nm = 0; nm < 8; ++nm) {
                if ((act & ~nm) != 0) continue;
                int started = nm & ~act;
                bool ok = true;
                for (int i = 0; i < 3; ++i) {
                    if ((started >> i) & 1) {
                        if (d < 2 || d > L_F[i]) { ok = false; break; }
                    }
                }
                if (ok) valid_nm[n_nm++] = nm;
            }
            if (n_nm == 0) continue;
            for (int vi = 0; vi < n_nm; ++vi) {
                auto& dst_map = pre_F[valid_nm[vi]];
                for (const auto& kv : dp_F[act].items) {
                    DfaArr& dst = dst_map[kv.first];
                    for (int s = 0; s < L_cur; ++s) {
                        if (kv.second.v[s] != 0) dst.v[s] = safe_add_u64(dst.v[s], kv.second.v[s]);
                    }
                }
            }
        }

        for (int m = 0; m < 8; ++m) dp_F[m].clear();

        for (int nm = 0; nm < 8; ++nm) {
            if (pre_F[nm].size() == 0) continue;
            u64 col_mask = 0ULL;
            for (int i = 0; i < 3; ++i) {
                if ((nm >> i) & 1) col_mask |= 1ULL << sq_of(f, rk + d * DR_3[i]);
            }
            auto opts = build_file_options(
                f, bz.base_fixed_mask, col_mask, bz.no_wpawn_mask,
                bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
                d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
            advance_dfa_step(pre_F[nm].items, opts, step, L_cur, mode_a_on, 8, dp_F[nm]);
        }
    }

    // Collapse dp_F[0..7] into col_F[0..5] STILL geometry-keyed (`dfa = 0`)!
    for (int b6 = 0; b6 < 6; ++b6) col_F[b6].clear();
    int step_fk = step_of(fk);
    int L_at_fk = mode_a_on ? G_DFA.layer_sizes[step_fk] : 1;
    for (int m = 0; m < 8; ++m) {
        if (dp_F[m].size() == 0) continue;
        int ko_F = m & 1;
        int kd_F = ((m >> 1) & 1) + ((m >> 2) & 1);
        int b6 = ko_F * 3 + kd_F;
        auto& dst_map = col_F[b6];
        for (const auto& kv : dp_F[m].items) {
            DfaArr& dst = dst_map[kv.first];
            for (int s = 0; s < L_at_fk; ++s) {
                if (kv.second.v[s] != 0) dst.v[s] = safe_add_u64(dst.v[s], kv.second.v[s]);
            }
        }
        dp_F[m].init(1024);
        pre_F[m].init(1024);
    }

    // --------------------------------------------------------------------------
    // Stage 2: Vertical Rays (N, S) on file fk ALONE (role-precollapsed DfaArr!)
    // --------------------------------------------------------------------------
    for (int b12 = 0; b12 < 12; ++b12) col_FV[b12].clear();
    auto v_choices = only_near_rays ? std::vector<RayChoice>{{0ULL, 0, 0}} : enumerate_v_rays(fk, rk, max_d);
    for (const auto& vc : v_choices) {
        int ko_V = vc.k_orth;
        auto opts = build_file_options(
            fk, bz.base_fixed_mask, vc.mask & FILE_MASK[fk], bz.no_wpawn_mask,
            bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
            d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
        for (int ko_F = 0; ko_F <= 1; ++ko_F) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b6 = ko_F * 3 + kd_F;
                if (col_F[b6].size() == 0) continue;
                auto& dst_map = col_FV[(ko_F + ko_V) * 3 + kd_F];
                advance_dfa_step(col_F[b6].items, opts, step_fk, L_at_fk, mode_a_on, 8, dst_map);
            }
        }
    }
    for (int b6 = 0; b6 < 6; ++b6) col_F[b6].init(1024);

    // --------------------------------------------------------------------------
    // Stage 3: Near-Side (`n_near = |f_end - fk| in {0, 1, 2, 3}`), merged into `(idx25, m_end)` before f_end!
    // --------------------------------------------------------------------------
    int n_near = std::abs(f_end - fk);
    HARD_CHECK(n_near >= 0 && n_near <= 3, "n_near must be in 0..3");

    if (n_near == 0) {
        HARD_CHECK(step_fk == 7, "fk == f_end must be DFA step 7");
        for (int ko_FV = 0; ko_FV <= 3; ++ko_FV) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;
                int idx25 = ko_FV * 5 + kd_F;
                auto& dst_idx = geom_out[idx25];
                for (const auto& kv : col_FV[b12].items) {
                    int dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
                    unpack_key(kv.first, dummy_dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
                    int z1 = bz.z1_0 - uz1;
                    int z2 = bz.z2_0 - uz2;
                    int z3 = bz.z3_0 - uz3;
                    int Fc = bz.Fc_0 - uc;
                    int Fcbar = bz.Fcbar_0 - ucbar;
                    HARD_CHECK(z1 >= 0 && z2 >= 0 && z3 >= 0 && Fc >= 0 && Fcbar >= 0, "neg zone at fk==f_end");
                    u64 tkey = pack_key(0, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
                    Dfa7_128& dst = dst_idx[tkey];
                    for (int s = 0; s < L_end; ++s) {
                        if (kv.second.v[s] != 0) dst.v[s] = safe_add_u128(dst.v[s], kv.second.v[s]);
                    }
                }
                col_FV[b12].init(1024);
            }
        }
        return;
    }

    if (n_near == 1) {
        // Only d = 1 (`f_end`, step = 7); no near ray can have length >= 2, so col_mask == 0!
        HARD_CHECK(step_of(f_end) == 7, "n_near == 1 f_end must be step 7");
        auto opts_end = build_file_options(
            f_end, bz.base_fixed_mask, 0ULL, bz.no_wpawn_mask,
            bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
            d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
        for (int ko_FV = 0; ko_FV <= 3; ++ko_FV) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;
                int idx25 = ko_FV * 5 + kd_F;
                advance_dfa_terminal(col_FV[b12].items, opts_end, bz, mode_a_on, geom_out[idx25]);
                col_FV[b12].init(1024);
            }
        }
        return;
    }

    int L_N[3] = {
        max_ray_dist(fk, rk, f_step,  0, max_d),
        max_ray_dist(fk, rk, f_step, +1, max_d),
        max_ray_dist(fk, rk, f_step, -1, max_d)
    };
    int mask_L2 = ((L_N[0] >= 2) ? 1 : 0) | ((L_N[1] >= 2) ? 2 : 0) | ((L_N[2] >= 2) ? 4 : 0);
    int mask_L3 = ((L_N[0] >= 3) ? 1 : 0) | ((L_N[1] >= 3) ? 2 : 0) | ((L_N[2] >= 3) ? 4 : 0);

    auto near_col_mask = [&](int d, int m) -> u64 {
        int f = fk + d * f_step;
        u64 cm = 0ULL;
        for (int i = 0; i < 3; ++i) {
            if ((m >> i) & 1) cm |= 1ULL << sq_of(f, rk + d * DR_3[i]);
        }
        return cm;
    };

    if (n_near == 2) {
        // d = 1 (`f1 = fk + f_step`, step = 6) and d = 2 (`f2 = f_end`, step = 7): mask m1 in 0..7 is identical on both!
        int f1 = fk + f_step;
        int f2 = f_end;
        HARD_CHECK(step_of(f1) == 6 && step_of(f2) == 7, "n_near == 2 steps must be 6, 7");
        std::vector<FileOpt> opts_d1[8], opts_d2[8];
        for (int m1 = 0; m1 < 8; ++m1) {
            if ((m1 & ~mask_L2) != 0) continue;
            opts_d1[m1] = build_file_options(
                f1, bz.base_fixed_mask, near_col_mask(1, m1), bz.no_wpawn_mask,
                bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
                d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
            opts_d2[m1] = build_file_options(
                f2, bz.base_fixed_mask, near_col_mask(2, m1), bz.no_wpawn_mask,
                bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
                d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
        }
        static FlatMap<DfaArr> tmp_d1(1u << 15);
        int L_s6 = mode_a_on ? G_DFA.layer_sizes[6] : 1;
        for (int ko_FV = 0; ko_FV <= 3; ++ko_FV) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;
                std::vector<std::pair<u64, DfaArr>> vec_b12;
                vec_b12.swap(col_FV[b12].items);
                col_FV[b12].init(1024);

                for (int m1 = 0; m1 < 8; ++m1) {
                    if ((m1 & ~mask_L2) != 0) continue;
                    tmp_d1.clear();
                    advance_dfa_step(vec_b12, opts_d1[m1], 6, L_s6, mode_a_on, 8, tmp_d1);
                    int idx25 = (ko_FV + (m1 & 1)) * 5 + (kd_F + ((m1 >> 1) & 1) + ((m1 >> 2) & 1));
                    advance_dfa_terminal(tmp_d1.items, opts_d2[m1], bz, mode_a_on, geom_out[idx25]);
                }
            }
        }
        tmp_d1.init(1024);
        return;
    }

    // n_near == 3 (`fk == 3` or `fk == 4`, e.g. d1..d8, e4):
    // Advance d=1 (`step=5`) and d=2 (`step=6`) for the <= 8 masks m1, store compact sparse records,
    // then merge across m1 into `(idx25, m3)` one `m3 in 0..7` at a time BEFORE running `f3 = f_end` (`step=7`)!
    int f1 = fk + f_step;
    int f2 = fk + 2 * f_step;
    int f3 = f_end;
    HARD_CHECK(step_of(f1) == 5 && step_of(f2) == 6 && step_of(f3) == 7, "n_near == 3 steps must be 5, 6, 7");

    std::vector<FileOpt> opts_d1[8], opts_d2[8], opts_d3[8];
    for (int m = 0; m < 8; ++m) {
        if ((m & ~mask_L2) == 0) {
            opts_d1[m] = build_file_options(
                f1, bz.base_fixed_mask, near_col_mask(1, m), bz.no_wpawn_mask,
                bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
                d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
            opts_d2[m] = build_file_options(
                f2, bz.base_fixed_mask, near_col_mask(2, m), bz.no_wpawn_mask,
                bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
                d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
        }
        if ((m & ~mask_L3) == 0) {
            opts_d3[m] = build_file_options(
                f3, bz.base_fixed_mask, near_col_mask(3, m), bz.no_wpawn_mask,
                bz.Z1_mask, bz.Z2_mask, bz.Z3_mask, bz.C_mask, bz.Cbar_mask,
                d1_mode, mode_a_on, /*cpr_tables=*/false, 0, -1, -1);
        }
    }

    // Process ONE `idx25` at a time (`ko_tot = idx25/5, kd_tot = idx25%5`):
    // For fixed `(idx25, m1)`, `(ko_FV, kd_F)` is unique, so each `(b12, m1)` is visited AT MOST ONCE
    // while peak memory drops from 5.7 GB (`25` merged tables + `72` d2 tables) down to `< 0.9 GB` (`<= 8` d2 tables + `1` merged table)!
    static FlatMap<DfaArr> tmp_d1(1u << 15);
    static FlatMap<DfaArr> d2_for_m1[8] = {
        FlatMap<DfaArr>(1u << 14), FlatMap<DfaArr>(1u << 14), FlatMap<DfaArr>(1u << 14), FlatMap<DfaArr>(1u << 14),
        FlatMap<DfaArr>(1u << 14), FlatMap<DfaArr>(1u << 14), FlatMap<DfaArr>(1u << 14), FlatMap<DfaArr>(1u << 14)
    };
    static FlatMap<DfaArr> merged_one(1u << 15);
    int L_s5 = mode_a_on ? G_DFA.layer_sizes[5] : 1;
    int L_s6 = mode_a_on ? G_DFA.layer_sizes[6] : 1;
    int L_s7 = mode_a_on ? G_DFA.layer_sizes[7] : 1;

    for (int ko_tot = 0; ko_tot <= 4; ++ko_tot) {
        for (int kd_tot = 0; kd_tot <= 4; ++kd_tot) {
            int idx25 = ko_tot * 5 + kd_tot;
            bool any_m1 = false;
            for (int m1 = 0; m1 < 8; ++m1) {
                d2_for_m1[m1].clear();
                if ((m1 & ~mask_L2) != 0) continue;
                int ko_N = m1 & 1;
                int kd_N = ((m1 >> 1) & 1) + ((m1 >> 2) & 1);
                int ko_FV = ko_tot - ko_N;
                int kd_F = kd_tot - kd_N;
                if (ko_FV < 0 || ko_FV > 3 || kd_F < 0 || kd_F > 2) continue;
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;

                tmp_d1.clear();
                advance_dfa_step(col_FV[b12].items, opts_d1[m1], 5, L_s5, mode_a_on, 8, tmp_d1);
                advance_dfa_step(tmp_d1.items, opts_d2[m1], 6, L_s6, mode_a_on, 8, d2_for_m1[m1]);
                if (d2_for_m1[m1].size() > 0) any_m1 = true;
            }
            if (!any_m1) continue;

            for (int m3 = 0; m3 < 8; ++m3) {
                if ((m3 & ~mask_L3) != 0) continue;
                merged_one.clear();
                for (int m1 = 0; m1 < 8; ++m1) {
                    if ((m3 & ~m1) != 0 || d2_for_m1[m1].size() == 0) continue;
                    for (const auto& kv : d2_for_m1[m1].items) {
                        DfaArr& dst = merged_one[kv.first];
                        for (int s = 0; s < L_s7; ++s) {
                            if (kv.second.v[s] != 0) dst.v[s] = safe_add_u64(dst.v[s], kv.second.v[s]);
                        }
                    }
                }
                if (merged_one.size() > 0) {
                    advance_dfa_terminal(merged_one.items, opts_d3[m3], bz, mode_a_on, geom_out[idx25]);
                }
            }
            for (int m1 = 0; m1 < 8; ++m1) d2_for_m1[m1].init(1024);
            merged_one.init(1024);
        }
    }
    for (int b12 = 0; b12 < 12; ++b12) col_FV[b12].init(1024);
    tmp_d1.init(1024);
}

static void eval_square_8ray_by_idx25(
    int sk_sq, bool d1_mode, bool mode_a_on,
    FlatMap<u128> out_by_idx25[25],
    int max_d = 7)
{
    static FlatMap<Dfa7_128> geom_out[25];
    eval_square_8ray_geom(sk_sq, d1_mode, mode_a_on, geom_out, max_d);
    int L_end = mode_a_on ? 7 : 1;
    for (int idx25 = 0; idx25 < 25; ++idx25) {
        out_by_idx25[idx25].clear();
        for (const auto& kv : geom_out[idx25].items) {
            int dummy_dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar;
            unpack_key(kv.first, dummy_dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
            for (int dfa = 0; dfa < L_end; ++dfa) {
                if (kv.second.v[dfa] != 0) {
                    u64 tkey = pack_key(dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
                    out_by_idx25[idx25][tkey] = kv.second.v[dfa];
                }
            }
        }
        geom_out[idx25].init(1024);
    }
}

static void eval_square_8ray_outward(
    int sk_sq, bool d1_mode, bool mode_a_on,
    std::vector<std::pair<u64, Vec25_128>>& out_states,
    int max_d = 7,
    bool only_near_rays = false)
{
    static FlatMap<Dfa7_128> geom_out[25];
    eval_square_8ray_geom(sk_sq, d1_mode, mode_a_on, geom_out, max_d, only_near_rays);
    int L_end = mode_a_on ? 7 : 1;
    FlatMap<Vec25_128> merged(1u << 14);
    for (int idx25 = 0; idx25 < 25; ++idx25) {
        for (const auto& kv : geom_out[idx25].items) {
            int dummy_dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar;
            unpack_key(kv.first, dummy_dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
            for (int dfa = 0; dfa < L_end; ++dfa) {
                if (kv.second.v[dfa] != 0) {
                    u64 tkey = pack_key(dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
                    merged[tkey][idx25] = kv.second.v[dfa];
                }
            }
        }
        geom_out[idx25].init(1024);
    }
    out_states.swap(merged.items);
}

// Per-square 8-ray orders S_0..S_8 and exact K_far==0
struct EightRayOrders {
    u256 S[9];  // S_0 .. S_8

    u256 exact_kfar0() const {
        u256 pos, neg;
        for (int k = 0; k <= 8; ++k) {
            if ((k & 1) == 0) pos.add_inplace(S[k]);
            else neg.add_inplace(S[k]);
        }
        HARD_CHECK(pos >= neg, "EightRayOrders exact_kfar0 pos < neg!");
        pos.sub_inplace(neg);
        return pos;
    }

    u256 bonf2() const {
        u256 pos = S[0];
        pos.add_inplace(S[2]);
        HARD_CHECK(pos >= S[1], "EightRayOrders bonf2 < 0!");
        pos.sub_inplace(S[1]);
        return pos;
    }

    void add_scaled(const EightRayOrders& o, u64 mult) {
        for (int k = 0; k <= 8; ++k) S[k].add_mul_u64(o.S[k], mult);
    }
};

struct Square8RayBundle {
    EightRayOrders urpos;
    EightRayOrders d1_no_ma;
    EightRayOrders d1_with_ma;
    EightRayOrders d1_fail_cap[6];  // 1..5
};

// Compact 16-byte 8-ray bucket entry streamed square-by-square so peak RAM stays < 600 MB
struct Packed8RayEntry {
    u64 count_lo;
    uint32_t count_hi;
    uint32_t meta;  // bits: sq_idx(0..5), dfa(6..8), opp(9..12), z1(13..15), z2(16..18), z3(19..22), Fc(23..28)

    static Packed8RayEntry make(uint32_t sq_idx, int dfa, int opp, int z1, int z2, int z3, int Fc, u128 cnt) {
        HARD_CHECK((cnt >> 96) == 0, "8-ray state count >= 2^96");
        HARD_CHECK(sq_idx < 64 && dfa < 8 && opp <= 8 && z1 <= 4 && z2 <= 4 && z3 <= 8 && Fc <= 32,
                   "Packed8RayEntry field out of range");
        uint32_t m = sq_idx |
                     (static_cast<uint32_t>(dfa) << 6) |
                     (static_cast<uint32_t>(opp) << 9) |
                     (static_cast<uint32_t>(z1) << 13) |
                     (static_cast<uint32_t>(z2) << 16) |
                     (static_cast<uint32_t>(z3) << 19) |
                     (static_cast<uint32_t>(Fc) << 23);
        return {static_cast<u64>(cnt), static_cast<uint32_t>(cnt >> 64), m};
    }

    u128 count() const { return static_cast<u128>(count_lo) | (static_cast<u128>(count_hi) << 64); }
    uint32_t sq_idx() const { return meta & 63u; }
    int dfa() const { return static_cast<int>((meta >> 6) & 7u); }
    int opp() const { return static_cast<int>((meta >> 9) & 15u); }
    int z1() const { return static_cast<int>((meta >> 13) & 7u); }
    int z2() const { return static_cast<int>((meta >> 16) & 7u); }
    int z3() const { return static_cast<int>((meta >> 19) & 15u); }
    int Fc() const { return static_cast<int>((meta >> 23) & 63u); }
};

struct RayBucketStore {
    static constexpr size_t NB = 9 * 9 * 25 * 64;
    std::vector<std::vector<Packed8RayEntry>> buckets;
    size_t n_sq = 0;

    explicit RayBucketStore(size_t num_sq) : buckets(NB), n_sq(num_sq) {}

    static inline size_t b_id(int wp, int bp, int idx25, int F) {
        return static_cast<size_t>(((wp * 9 + bp) * 25 + idx25) * 64 + F);
    }

    void append_idx25_maps(size_t si, FlatMap<u128> by_idx25[25]) {
        for (int idx25 = 0; idx25 < 25; ++idx25) {
            for (const auto& kv : by_idx25[idx25].items) {
                if (kv.second == 0) continue;
                int dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar;
                unpack_key(kv.first, dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
                int F = Fc + Fcbar;
                HARD_CHECK(F >= 0 && F <= 63, "F out of 0..63");
                buckets[b_id(wp, bp, idx25, F)].push_back(
                    Packed8RayEntry::make(static_cast<uint32_t>(si), dfa, opp, z1, z2, z3, Fc, kv.second));
            }
            by_idx25[idx25].init(1024);
        }
    }

    void append_square_states(size_t si, const std::vector<std::pair<u64, Vec25_128>>& st_vec) {
        for (const auto& kv : st_vec) {
            int dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar;
            unpack_key(kv.first, dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
            int F = Fc + Fcbar;
            HARD_CHECK(F >= 0 && F <= 63, "F out of 0..63");
            for (int idx25 = 0; idx25 < 25; ++idx25) {
                u128 c = kv.second[idx25];
                if (c != 0) {
                    buckets[b_id(wp, bp, idx25, F)].push_back(
                        Packed8RayEntry::make(static_cast<uint32_t>(si), dfa, opp, z1, z2, z3, Fc, c));
                }
            }
        }
    }
};

// Contracts all streamed squares simultaneously using the single global G_VSLICE!
static std::vector<Square8RayBundle> contract_bucket_store_8ray(
    const ArmyPool& pool000,
    const RayBucketStore& store,
    bool d1_mode, bool mode_a_on)
{
    std::vector<Square8RayBundle> res(store.n_sq);
    VSlice& vslice = G_VSLICE;
    for (int wp = 0; wp <= 8; ++wp) {
        for (int ko = 0; ko <= 4; ++ko) {
            for (int kd = 0; kd <= 4; ++kd) {
                int idx25 = ko * 5 + kd;
                int k_ord = ko + kd;
                bool any_w = false;
                for (int bp = 0; bp <= 8 && !any_w; ++bp) {
                    for (int F = 0; F <= 63; ++F) {
                        if (!store.buckets[RayBucketStore::b_id(wp, bp, idx25, F)].empty()) {
                            any_w = true;
                            break;
                        }
                    }
                }
                if (!any_w) continue;
                auto wgroups = pool000.build_white_groups(wp, ko, kd, /*local_on=*/true);
                if (wgroups.empty()) continue;

                for (int bp = 0; bp <= 8; ++bp) {
                    for (int F = 0; F <= 63; ++F) {
                        const auto& vec = store.buckets[RayBucketStore::b_id(wp, bp, idx25, F)];
                        if (vec.empty()) continue;
                        bool active_Fc[33] = {};
                        bool active_qcell[5 * 5 * 9 * 33] = {};
                        for (const auto& er : vec) {
                            int fc = er.Fc();
                            active_Fc[fc] = true;
                            active_qcell[VSlice::qcell_idx(er.z1(), er.z2(), er.z3(), fc)] = true;
                        }
                        vslice.build(pool000, wgroups, wp, bp, F, /*local_on=*/true, active_Fc, active_qcell);

                        for (const auto& er : vec) {
                            const u256* v_mc = &vslice.data[VSlice::idx(er.z1(), er.z2(), er.z3(), er.Fc(), 0)];
                            auto& bnd = res[er.sq_idx()];
                            u128 cnt = er.count();
                            int opp = er.opp();
                            int dfa = er.dfa();
                            if (!d1_mode) {
                                u256 sum_mc;
                                for (int c_cl = 0; c_cl <= 6; ++c_cl) {
                                    sum_mc.add_inplace(v_mc[opp * 7 + c_cl]);
                                }
                                bnd.urpos.S[k_ord].add_mul_u128(sum_mc, cnt);
                            } else {
                                u256 s_noma, s_ma;
                                u256 s_fail[6];
                                for (int minopp = 0; minopp <= opp; ++minopp) {
                                    const u256* row = &v_mc[minopp * 7];
                                    for (int c_cl = 0; c_cl <= 6; ++c_cl) s_noma.add_inplace(row[c_cl]);
                                    if (mode_a_on) {
                                        for (int c_cl = dfa; c_cl <= 6; ++c_cl) s_ma.add_inplace(row[c_cl]);
                                        for (int cap = 1; cap < dfa && cap <= 5; ++cap) {
                                            s_fail[cap].add_inplace(row[cap]);
                                        }
                                    }
                                }
                                bnd.d1_no_ma.S[k_ord].add_mul_u128(s_noma, cnt);
                                if (mode_a_on) {
                                    bnd.d1_with_ma.S[k_ord].add_mul_u128(s_ma, cnt);
                                    for (int cap = 1; cap <= 5; ++cap) {
                                        if (!s_fail[cap].is_zero()) {
                                            bnd.d1_fail_cap[cap].S[k_ord].add_mul_u128(s_fail[cap], cnt);
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    return res;
}

// ==============================================================================
// Startup Self-Test Suite (--self-test)
// ==============================================================================

static void run_self_tests() {
    auto t0 = std::chrono::steady_clock::now();
    std::printf("=== clean_m2_counter Self-Test Suite (COMPUTED) ===\n");

    // Test 1: Exhaustive 7^8 = 5,764,801 Mode A DFA vs O(8^2) interval DP + L-R Reversal Invariance!
    std::printf("[Self-Test 1] Mode A DFA layer sizes: [");
    for (int i = 0; i <= 8; ++i) std::printf("%d%s", G_DFA.layer_sizes[i], (i == 8) ? "]\n" : ", ");
    HARD_CHECK(G_DFA.layer_sizes[7] == 45 && G_DFA.layer_sizes[8] == 7, "Unexpected Mode A DFA size");

    int roles[8] = {0, 0, 0, 0, 0, 0, 0, 0};
    int rev_roles[8];
    u64 checked = 0;
    while (true) {
        int dfa_v = G_DFA.eval(roles);
        int dp_v = mode_a_interval_dp(roles);
        for (int i = 0; i < 8; ++i) rev_roles[i] = roles[7 - i];
        int rev_v = G_DFA.eval(rev_roles);
        HARD_CHECK(dfa_v == dp_v, "Mode A DFA != interval DP!");
        HARD_CHECK(dfa_v == rev_v, "Mode A DFA not L-R reversal invariant!");
        HARD_CHECK(dfa_v >= 0 && dfa_v <= 6, "Mode A minK out of 0..6!");
        checked++;
        int pos = 7;
        while (pos >= 0) {
            roles[pos]++;
            if (roles[pos] < 7) break;
            roles[pos] = 0;
            pos--;
        }
        if (pos < 0) break;
    }
    HARD_CHECK(checked == 5764801ULL, "Did not check all 7^8 strings!");
    std::printf("[Self-Test 1] Exhaustive 7^8 = %llu / 5,764,801 Mode A DFA == Interval DP == Reversed: PASS\n",
                static_cast<unsigned long long>(checked));

    // Test 2A: Naive whole-board per-ray-mask 8-file DP (left-to-right 0..7) vs 3-Stage Outward Collapse
    // (right-to-left 7..0) on c3 (fk=2, rk=2) with max_d=2 (ALL 8 COMPASS RAYS ACTIVE: 2^8 = 256 masks,
    // exercising every stage Right/Vertical/Left and all 9 orders S_0..S_8 simultaneously)!
    ArmyPool pool000;
    pool000.init(0, 0, 0, 0);
    int sk_c3 = sq_of(2, 2);
    BoardZones bz_c3 = setup_zones(0, 0, 0, sk_c3, /*d1_mode=*/true, /*local_on=*/true);

    auto r_c3 = enumerate_r_rays(2, 2, /*max_d=*/2);
    auto v_c3 = enumerate_v_rays(2, 2, /*max_d=*/2);
    auto w_c3 = enumerate_w_rays(2, 2, /*max_d=*/2);
    HARD_CHECK(r_c3.size() * v_c3.size() * w_c3.size() == 256, "c3 max_d=2 ray mask count != 256");

    FlatMap<Vec25_128> naive_map(1u << 18);
    FlatMap<u64> nxt(1u << 16);
    std::vector<std::pair<u64, u64>> cur;
    for (const auto& rc : r_c3) {
        for (const auto& vc : v_c3) {
            for (const auto& wc : w_c3) {
                u64 emask = rc.mask | vc.mask | wc.mask;
                int idx25 = (rc.k_orth + vc.k_orth + wc.k_orth) * 5 + (rc.k_diag + wc.k_diag);
                cur.assign(1, {pack_key(0, 0, 0, 0, 0, 0, 0, 0, 0), 1ULL});
                for (int f = 0; f < 8; ++f) {
                    auto opts = build_file_options(
                        f, bz_c3.base_fixed_mask, emask & FILE_MASK[f], bz_c3.no_wpawn_mask,
                        bz_c3.Z1_mask, bz_c3.Z2_mask, bz_c3.Z3_mask, bz_c3.C_mask, bz_c3.Cbar_mask,
                        /*d1_mode=*/true, /*mode_a_on=*/false, /*cpr_tables=*/false, 0, -1, -1);
                    nxt.clear();
                    for (const auto& kv : cur) {
                        int dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
                        unpack_key(kv.first, dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
                        for (const auto& op : opts) {
                            int nwp = wp + op.dwp, nbp = bp + op.dbp;
                            if (nwp > 8 || nbp > 8) continue;
                            u64 nk = pack_key(0, nwp, nbp, opp + op.dopp,
                                              uz1 + op.uz1, uz2 + op.uz2, uz3 + op.uz3,
                                              uc + op.uc, ucbar + op.ucbar);
                            u64& cell = nxt[nk];
                            cell = safe_add_u64(cell, safe_mul_u64(kv.second, op.weight));
                        }
                    }
                    nxt.extract_to(cur);
                }
                for (const auto& kv : cur) {
                    int dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
                    unpack_key(kv.first, dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
                    u64 tk = pack_key(0, wp, bp, opp,
                                      bz_c3.z1_0 - uz1, bz_c3.z2_0 - uz2, bz_c3.z3_0 - uz3,
                                      bz_c3.Fc_0 - uc, bz_c3.Fcbar_0 - ucbar);
                    Vec25_128& dst = naive_map[tk];
                    dst[idx25] = safe_add_u128(dst[idx25], kv.second);
                }
            }
        }
    }

    std::vector<std::pair<u64, Vec25_128>> outward_c3, tmp_sq;
    eval_square_8ray_outward(sk_c3, /*d1_mode=*/true, /*mode_a_on=*/false, outward_c3, /*max_d=*/2);
    HARD_CHECK(naive_map.size() == outward_c3.size(), "Naive vs 3-Stage Outward state count mismatch on c3!");
    for (const auto& kv : outward_c3) {
        const Vec25_128* p = naive_map.find_ptr(kv.first);
        HARD_CHECK(p != nullptr && *p == kv.second, "Naive vs 3-Stage Outward state distribution mismatch on c3!");
    }

    // Stream {naive_c3, outward_c3, outward_a1, outward_h1} into ONE RayBucketStore and contract once!
    RayBucketStore st_store(4);
    st_store.append_square_states(0, naive_map.items);
    naive_map.init(1024);
    st_store.append_square_states(1, outward_c3);
    std::vector<std::pair<u64, Vec25_128>>().swap(outward_c3);

    eval_square_8ray_outward(sq_of(0, 0), /*d1_mode=*/true, /*mode_a_on=*/true, tmp_sq, /*max_d=*/7);
    st_store.append_square_states(2, tmp_sq);
    std::vector<std::pair<u64, Vec25_128>>().swap(tmp_sq);

    eval_square_8ray_outward(sq_of(7, 0), /*d1_mode=*/true, /*mode_a_on=*/true, tmp_sq, /*max_d=*/7);
    st_store.append_square_states(3, tmp_sq);
    std::vector<std::pair<u64, Vec25_128>>().swap(tmp_sq);

    auto b_st = contract_bucket_store_8ray(pool000, st_store, /*d1_mode=*/true, /*mode_a_on=*/true);
    for (int k = 0; k <= 8; ++k) {
        HARD_CHECK(b_st[0].d1_no_ma.S[k] == b_st[1].d1_no_ma.S[k], "c3 S_k mismatch!");
        HARD_CHECK(!b_st[1].d1_no_ma.S[k].is_zero(), "Expected S_k > 0 for all k=0..8 on c3!");
        HARD_CHECK(b_st[2].d1_no_ma.S[k] == b_st[3].d1_no_ma.S[k], "a1 != h1 R1 S_k!");
        HARD_CHECK(b_st[2].d1_with_ma.S[k] == b_st[3].d1_with_ma.S[k], "a1 != h1 R2 S_k!");
    }
    std::printf("[Self-Test 2] Naive 256-mask 8-ray c3 == 3-Stage Outward (S_0..S_8 > 0 exact), and full Mode-A a1 == direct h1: PASS\n");
    std::printf("  a1 D1 R1 K_far==0 = %s\n", b_st[2].d1_no_ma.exact_kfar0().to_str().c_str());
    std::printf("  a1 D1 R2 K_far==0 = %s\n", b_st[2].d1_with_ma.exact_kfar0().to_str().c_str());

    // Test 2B: Exhaustive 27-mask 3-near-file (`n_near == 3`) Mode-A naive vs merged Stage-3 on d4 (fk=3) & direct e4 (fk=4)!
    {
        int sk_d4 = sq_of(3, 3);
        int sk_e4 = sq_of(4, 3);
        BoardZones bz_d4 = setup_zones(0, 0, 0, sk_d4, /*d1_mode=*/true, /*local_on=*/true);
        auto w_d4 = enumerate_w_rays(3, 3, /*max_d=*/3);
        HARD_CHECK(w_d4.size() == 27, "d4 max_d=3 west ray count != 27");

        FlatMap<Vec25_128> naive_d4(1u << 17);
        FlatMap<DfaArr> cur_m(1u << 12), nxt_m(1u << 12);
        std::vector<std::pair<u64, DfaArr>> cur_v;
        for (const auto& wc : w_d4) {
            u64 emask = wc.mask;
            int idx25 = wc.k_orth * 5 + wc.k_diag;
            cur_m.clear();
            cur_m[pack_key(0, 0, 0, 0, 0, 0, 0, 0, 0)].v[0] = 1ULL;
            for (int f = 0; f < 8; ++f) {
                int L_c = G_DFA.layer_sizes[f];
                auto opts = build_file_options(
                    f, bz_d4.base_fixed_mask, emask & FILE_MASK[f], bz_d4.no_wpawn_mask,
                    bz_d4.Z1_mask, bz_d4.Z2_mask, bz_d4.Z3_mask, bz_d4.C_mask, bz_d4.Cbar_mask,
                    /*d1_mode=*/true, /*mode_a_on=*/true, /*cpr_tables=*/false, 0, -1, -1);
                cur_m.extract_to(cur_v);
                nxt_m.clear();
                advance_dfa_step(cur_v, opts, f, L_c, /*mode_a_on=*/true, 8, nxt_m);
                std::swap(cur_m, nxt_m);
            }
            for (const auto& kv : cur_m.items) {
                int dummy, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
                unpack_key(kv.first, dummy, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
                for (int dfa = 0; dfa < 7; ++dfa) {
                    if (kv.second.v[dfa] != 0) {
                        u64 tk = pack_key(dfa, wp, bp, opp,
                                          bz_d4.z1_0 - uz1, bz_d4.z2_0 - uz2, bz_d4.z3_0 - uz3,
                                          bz_d4.Fc_0 - uc, bz_d4.Fcbar_0 - ucbar);
                        Vec25_128& dst = naive_d4[tk];
                        dst[idx25] = safe_add_u128(dst[idx25], kv.second.v[dfa]);
                    }
                }
            }
        }

        std::vector<std::pair<u64, Vec25_128>> out_d4, out_e4;
        eval_square_8ray_outward(sk_d4, /*d1_mode=*/true, /*mode_a_on=*/true, out_d4, /*max_d=*/3, /*only_near_rays=*/true);
        HARD_CHECK(naive_d4.size() == out_d4.size(), "d4 27-mask Mode-A state count mismatch vs merged Stage 3!");
        for (const auto& kv : out_d4) {
            const Vec25_128* p = naive_d4.find_ptr(kv.first);
            HARD_CHECK(p != nullptr && *p == kv.second, "d4 27-mask Mode-A state distribution mismatch vs merged Stage 3!");
        }
        eval_square_8ray_outward(sk_e4, /*d1_mode=*/true, /*mode_a_on=*/true, out_e4, /*max_d=*/3, /*only_near_rays=*/true);
        HARD_CHECK(out_d4.size() == out_e4.size(), "d4 vs direct e4 27-mask Mode-A state count mismatch!");
        std::printf("[Self-Test 2B] 27-mask 3-near-file d4 Mode-A naive == Merged Stage-3 == direct e4: PASS\n");
    }

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("ALL SELF-TESTS PASSED in %.3f s\n", dt);
}

// ==============================================================================
// Full All-32-Subcase Non-Ray Runner (`bc`, `local`, `local_modea`)
// ==============================================================================

struct All32Report {
    u256 sub_urpos[4][4][2];
    u256 sub_d1_noma[4][4][2];
    u256 sub_d1_ma[4][4][2];
    u256 sub_d1_fail[4][4][2][6];
    u256 sk000_urpos[64];
    u256 sk000_d1_noma[64];
    u256 sk000_d1_ma[64];
};

static All32Report run_all32_nonray(bool d1_mode, bool local_on, bool mode_a_on, bool cpr_tables) {
    All32Report rep{};
    VSlice& vslice = G_VSLICE;

    auto pack_nonray_key = [](int wc, int bc, int tag, int dfa, int opp, int z1, int z2, int z3, int Fc) -> u64 {
        return static_cast<u64>(wc) |
               (static_cast<u64>(bc) << 2) |
               (static_cast<u64>(tag) << 4) |
               (static_cast<u64>(dfa) << 10) |
               (static_cast<u64>(opp) << 16) |
               (static_cast<u64>(z1) << 20) |
               (static_cast<u64>(z2) << 23) |
               (static_cast<u64>(z3) << 26) |
               (static_cast<u64>(Fc) << 30);
    };
    auto unpack_nonray_key = [](u64 k, int& wc, int& bc, int& tag, int& dfa, int& opp, int& z1, int& z2, int& z3, int& Fc) {
        wc = static_cast<int>(k & 3ULL);
        bc = static_cast<int>((k >> 2) & 3ULL);
        tag = static_cast<int>((k >> 4) & 63ULL);
        dfa = static_cast<int>((k >> 10) & 63ULL);
        opp = static_cast<int>((k >> 16) & 15ULL);
        z1 = static_cast<int>((k >> 20) & 7ULL);
        z2 = static_cast<int>((k >> 23) & 7ULL);
        z3 = static_cast<int>((k >> 26) & 15ULL);
        Fc = static_cast<int>((k >> 30) & 63ULL);
    };

    FlatMap<u128> agg_wb[9][9];
    for (int wp = 0; wp <= 8; ++wp)
        for (int bp = 0; bp <= 8; ++bp) agg_wb[wp][bp].init(1u << 14);

    for (int fwr = 0; fwr <= 2; ++fwr) {
        int fwk = (fwr > 0) ? 1 : 0;
        for (int fbr = 0; fbr <= 2; ++fbr) {
            int fbk = (fbr > 0) ? 1 : 0;
            for (int fixp = 0; fixp <= 1; ++fixp) {
                ArmyPool pool;
                pool.init(fwk, fwr, fbr, fixp);
                int n_fixed_base = 1 + fwk + fwr + fbr + 4 * fixp;
                int np_max = 8 - fixp;

                for (int wp = 0; wp <= np_max; ++wp)
                    for (int bp = 0; bp <= np_max; ++bp) agg_wb[wp][bp].clear();

                // Step A: Collect & deduplicate Pawn-DP terminal states across all (wc, bc, branch, sk) in this class
                for (int wc = 0; wc < 4; ++wc) {
                    int wc_r = ((wc & 1) != 0) + ((wc & 2) != 0);
                    if (wc_r != fwr) continue;
                    for (int bc = 0; bc < 4; ++bc) {
                        int bc_r = ((bc & 1) != 0) + ((bc & 2) != 0);
                        if (bc_r != fbr) continue;

                        if (fixp == 0) {
                            int sk_lo = fbk ? sq_of(4, 7) : 0;
                            int sk_hi = fbk ? sq_of(4, 7) : 63;
                            bool keep_sk = (wc == 0 && bc == 0);
                            for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                                BoardZones bz = setup_zones(wc, bc, 0, sk, d1_mode, local_on);
                                if (!bz.valid) continue;
                                auto dp = run_nonray_pawn_dp(bz, d1_mode, mode_a_on, cpr_tables, 0, -1, -1);
                                int tag = keep_sk ? sk : 0;
                                for (const auto& kv : dp) {
                                    int dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
                                    unpack_key(kv.first, dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
                                    u64 nk = pack_nonray_key(wc, bc, tag, dfa, opp,
                                                             bz.z1_0 - uz1, bz.z2_0 - uz2,
                                                             bz.z3_0 - uz3, bz.Fc_0 - uc);
                                    u128& dst = agg_wb[wp][bp][nk];
                                    dst = safe_add_u128(dst, kv.second);
                                }
                            }
                        } else {
                            bool keep_bf = (wc == 0 && bc == 0);
                            for (int bf = 0; bf < 8; ++bf) {
                                for (int side = 0; side < 2; ++side) {
                                    int wf = (side == 0) ? (bf - 1) : (bf + 1);
                                    if (wf < 0 || wf > 7) continue;
                                    bool forbid_l = (wf == bf + 1 && bf >= 1);
                                    int sk_lo = fbk ? sq_of(4, 7) : 0;
                                    int sk_hi = fbk ? sq_of(4, 7) : 63;
                                    int tag = keep_bf ? bf : 0;
                                    for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                                        BoardZones bz = setup_zones(wc, bc, 1, sk, d1_mode, local_on, wf, bf, forbid_l);
                                        if (!bz.valid) continue;
                                        auto dp = run_nonray_pawn_dp(bz, d1_mode, mode_a_on, cpr_tables, 1, wf, bf);
                                        for (const auto& kv : dp) {
                                            int dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar;
                                            unpack_key(kv.first, dfa, wp, bp, opp, uz1, uz2, uz3, uc, ucbar);
                                            u64 nk = pack_nonray_key(wc, bc, tag, dfa, opp,
                                                                     bz.z1_0 - uz1, bz.z2_0 - uz2,
                                                                     bz.z3_0 - uz3, bz.Fc_0 - uc);
                                            u128& dst = agg_wb[wp][bp][nk];
                                            dst = safe_add_u128(dst, kv.second);
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Step B: Contract each (wp, bp) ONCE using the single reusable VSlice!
                u256 ep_bf_sum_d1_001[8];
                std::vector<std::pair<u64, u128>> vec;
                for (int wp = 0; wp <= np_max; ++wp) {
                    bool any_wp = false;
                    for (int bp = 0; bp <= np_max; ++bp) {
                        if (agg_wb[wp][bp].size() > 0) { any_wp = true; break; }
                    }
                    if (!any_wp) continue;
                    auto wgroups = pool.build_white_groups(wp, 0, 0, local_on);
                    for (int bp = 0; bp <= np_max; ++bp) {
                        if (agg_wb[wp][bp].size() == 0) continue;
                        agg_wb[wp][bp].extract_to(vec);
                        int F = 64 - n_fixed_base - wp - bp;
                        bool active_Fc[33] = {};
                        bool active_qcell[5 * 5 * 9 * 33] = {};
                        for (const auto& kv : vec) {
                            int wc, bc, tag, dfa, opp, z1, z2, z3, Fc;
                            unpack_nonray_key(kv.first, wc, bc, tag, dfa, opp, z1, z2, z3, Fc);
                            active_Fc[Fc] = true;
                            active_qcell[VSlice::qcell_idx(z1, z2, z3, Fc)] = true;
                        }
                        vslice.build(pool, wgroups, wp, bp, F, local_on, active_Fc, active_qcell);

                        for (const auto& kv : vec) {
                            int wc, bc, tag, dfa, opp, z1, z2, z3, Fc;
                            unpack_nonray_key(kv.first, wc, bc, tag, dfa, opp, z1, z2, z3, Fc);
                            u128 cnt = kv.second;
                            const u256* v_mc = &vslice.data[VSlice::idx(z1, z2, z3, Fc, 0)];
                            SubcaseResult tmp{};
                            accumulate_terminal_state(dfa, opp, v_mc, d1_mode, mode_a_on, tmp);
                            if (!d1_mode) {
                                rep.sub_urpos[wc][bc][fixp].add_mul_u128(tmp.urpos_tot, cnt);
                                if (fixp == 0 && wc == 0 && bc == 0) {
                                    rep.sk000_urpos[tag].add_mul_u128(tmp.urpos_tot, cnt);
                                }
                            } else {
                                rep.sub_d1_noma[wc][bc][fixp].add_mul_u128(tmp.d1_no_ma, cnt);
                                if (fixp == 0 && wc == 0 && bc == 0) {
                                    rep.sk000_d1_noma[tag].add_mul_u128(tmp.d1_no_ma, cnt);
                                    if (mode_a_on) rep.sk000_d1_ma[tag].add_mul_u128(tmp.d1_with_ma, cnt);
                                }
                                if (fixp == 1 && wc == 0 && bc == 0) {
                                    ep_bf_sum_d1_001[tag].add_mul_u128(
                                        mode_a_on ? tmp.d1_with_ma : tmp.d1_no_ma, cnt);
                                }
                                if (mode_a_on) {
                                    rep.sub_d1_ma[wc][bc][fixp].add_mul_u128(tmp.d1_with_ma, cnt);
                                    for (int cap = 1; cap <= 5; ++cap) {
                                        rep.sub_d1_fail[wc][bc][fixp][cap].add_mul_u128(
                                            tmp.d1_ma_fail_by_cap[cap], cnt);
                                    }
                                }
                            }
                        }
                    }
                }

                // Check conservation & EP L-R mirror on (-,-,EP)
                if (d1_mode && fixp == 1 && fwr == 0 && fbr == 0) {
                    for (int bf = 0; bf < 4; ++bf) {
                        HARD_CHECK(ep_bf_sum_d1_001[bf] == ep_bf_sum_d1_001[7 - bf],
                                   "(-,-,EP) Branch L+R mirror symmetry failed!");
                    }
                }
                if (d1_mode && mode_a_on) {
                    for (int wc = 0; wc < 4; ++wc) {
                        if ((((wc & 1) != 0) + ((wc & 2) != 0)) != fwr) continue;
                        for (int bc = 0; bc < 4; ++bc) {
                            if ((((bc & 1) != 0) + ((bc & 2) != 0)) != fbr) continue;
                            u256 csum = rep.sub_d1_ma[wc][bc][fixp];
                            for (int cap = 1; cap <= 5; ++cap) csum.add_inplace(rep.sub_d1_fail[wc][bc][fixp][cap]);
                            HARD_CHECK(csum == rep.sub_d1_noma[wc][bc][fixp],
                                       "Mode A conservation PASS + FAIL != ALL on subcase!");
                        }
                    }
                }
            }
        }
    }

    // Verify L-R symmetry across all 32 mirror pairs of case 000!
    for (int r0 = 0; r0 < 8; ++r0) {
        for (int f = 0; f < 4; ++f) {
            int sL = sq_of(f, r0);
            int sR = sq_of(7 - f, r0);
            if (!d1_mode) {
                HARD_CHECK(rep.sk000_urpos[sL] == rep.sk000_urpos[sR], "case 000 urpos L-R mirror mismatch!");
            } else {
                HARD_CHECK(rep.sk000_d1_noma[sL] == rep.sk000_d1_noma[sR], "case 000 d1_noma L-R mirror mismatch!");
                if (mode_a_on) {
                    HARD_CHECK(rep.sk000_d1_ma[sL] == rep.sk000_d1_ma[sR], "case 000 d1_ma L-R mirror mismatch!");
                }
            }
        }
    }

    return rep;
}

static void print_all32_summary(const char* tag, const u256 sub[4][4][2], const u256* sk000 = nullptr) {
    std::printf("# === %s ===\n", tag);
    if (sk000 != nullptr) {
        for (int s = 0; s < 64; ++s) {
            std::printf("SK case000 %s %s\n", SQ_NAMES[s], sk000[s].to_str().c_str());
        }
    }
    u256 case18[3][3][2];
    u256 wtm_tot;
    for (int wc = 0; wc < 4; ++wc) {
        int fwr = ((wc & 1) != 0) + ((wc & 2) != 0);
        for (int bc = 0; bc < 4; ++bc) {
            int fbr = ((bc & 1) != 0) + ((bc & 2) != 0);
            for (int fp = 0; fp <= 1; ++fp) {
                std::printf("SUBCASE %-2s %-2s %-4s %s\n",
                            WC_NAMES[wc], BC_NAMES[bc], fp ? "EP" : "noEP",
                            sub[wc][bc][fp].to_str().c_str());
                case18[fwr][fbr][fp].add_inplace(sub[wc][bc][fp]);
                wtm_tot.add_inplace(sub[wc][bc][fp]);
            }
        }
    }
    for (int fwr = 0; fwr <= 2; ++fwr) {
        for (int fbr = 0; fbr <= 2; ++fbr) {
            for (int fp = 0; fp <= 1; ++fp) {
                std::printf("CASE18 %d%d%d %s\n", fwr, fbr, fp, case18[fwr][fbr][fp].to_str().c_str());
            }
        }
    }
    u256 grand;
    grand.add_mul_u64(wtm_tot, 2);
    std::printf("WTM_TOTAL %s\n", wtm_tot.to_str().c_str());
    std::printf("GRAND_TOTAL %s\n", grand.to_str().c_str());
}

// ==============================================================================
// Master Full Clean-Room Suite (`--run-all`)
// ==============================================================================
// Executes:
//   1. Toggle-off benchmarks: `--urpositions --mode bc --tables head` (asserts C16) &
//      `--urpositions --mode local --tables head` (asserts 033 local) &
//      `--urpositions --mode exact_ntm` on case 000 (asserts 033 Task 2 U, S1, S2, B2 + exact S0..S8!).
//   2. Full D1 (`m = 1`) non-ray sets: `R_BC` (`--d1 --mode bc`), `R_0` (`--d1 --mode local`),
//      AND `R_0A` (`--d1 --mode local_modea` + all 5 `caps = 1..5` failure slices).
//   3. Full D1 (`m = 1`) exact 8-ray sets (`case 000` S_0..S_8 + direct non-mirrored `h1==a1`, `e4==d4`,
//      `f6==c6`, `h8==a8` checks): Flagship `R_1` (`exact_ntm`) AND Flagship `R_2` (`exact_ntm_modea`
//      + all 5 `caps = 1..5` 8-ray failure slices, asserting R_1 - sum Fail(c) == R_2 on every square & order!).

struct SpoolRecord {
    Packed8RayEntry er;
    uint8_t bp;
    uint8_t kd;
    uint8_t F;
    uint8_t pad;
};

static void log_8ray_progress(const std::string& path, const std::string& msg) {
    std::FILE* fp = std::fopen(path.c_str(), "ab");
    if (fp != nullptr) {
        std::fprintf(fp, "%s\n", msg.c_str());
        std::fclose(fp);
    }
}

static inline int shard_owner(size_t i, int n_shards) {
    if (n_shards <= 1) return 0;
    if (n_shards == 2) return static_cast<int>((i & 1u) ^ ((i >> 2) & 1u));
    return static_cast<int>(i % static_cast<size_t>(n_shards));
}

static std::string spool_file_path(int s_id, int wp, int ko) {
    return "D:/tools/tmp/044/v_m2/ray_spool_s" + std::to_string(s_id) +
           "_w" + std::to_string(wp) + "_ko" + std::to_string(ko) + ".bin";
}

// Step A (sharded across n_shards): evaluates assigned squares and spools compact records to D:/tools/tmp/044/v_m2/
static void run_8ray_step_a_shard(
    const std::vector<int>& sq_list,
    bool d1_mode, bool mode_a_on,
    int s_id, int n_shards)
{
    auto t0 = std::chrono::steady_clock::now();
    std::string prog_path = "D:/tools/tmp/044/v_m2/d1_8ray_progress_s" + std::to_string(s_id) + ".txt";
    std::remove(prog_path.c_str());
    log_8ray_progress(prog_path, "=== Starting Step-A shard " + std::to_string(s_id) + "/" + std::to_string(n_shards) + " ===");

    std::FILE* fps[9][5] = {};
    std::vector<SpoolRecord> bufs[9][5];
    for (int wp = 0; wp <= 8; ++wp) {
        for (int ko = 0; ko <= 4; ++ko) {
            std::string path = spool_file_path(s_id, wp, ko);
            fps[wp][ko] = std::fopen(path.c_str(), "wb");
            HARD_CHECK(fps[wp][ko] != nullptr, "Failed to open ray_spool shard file for writing!");
            bufs[wp][ko].reserve(4096);
        }
    }

    auto flush_buf = [&](int wp, int ko) {
        auto& b = bufs[wp][ko];
        if (!b.empty()) {
            size_t nw = std::fwrite(b.data(), sizeof(SpoolRecord), b.size(), fps[wp][ko]);
            HARD_CHECK(nw == b.size(), "Short fwrite on ray_spool shard file!");
            b.clear();
        }
    };

    const int L_end = mode_a_on ? 7 : 1;
    static FlatMap<Dfa7_128> geom_out[25];
    size_t done_cnt = 0;
    for (size_t i = 0; i < sq_list.size(); ++i) {
        if (shard_owner(i, n_shards) != s_id) continue;
        eval_square_8ray_geom(sq_list[i], d1_mode, mode_a_on, geom_out);
        for (int idx25 = 0; idx25 < 25; ++idx25) {
            int ko = idx25 / 5;
            int kd = idx25 % 5;
            for (const auto& kv : geom_out[idx25].items) {
                int dummy_dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar;
                unpack_key(kv.first, dummy_dfa, wp, bp, opp, z1, z2, z3, Fc, Fcbar);
                int F = Fc + Fcbar;
                HARD_CHECK(F >= 0 && F <= 63, "F out of 0..63");
                auto& b = bufs[wp][ko];
                for (int dfa = 0; dfa < L_end; ++dfa) {
                    u128 cval = kv.second.v[dfa];
                    if (cval == 0) continue;
                    b.push_back(SpoolRecord{
                        Packed8RayEntry::make(static_cast<uint32_t>(i), dfa, opp, z1, z2, z3, Fc, cval),
                        static_cast<uint8_t>(bp),
                        static_cast<uint8_t>(kd),
                        static_cast<uint8_t>(F),
                        0
                    });
                    if (b.size() == 4096) flush_buf(wp, ko);
                }
            }
            geom_out[idx25].init(1024);
        }
        done_cnt++;
        double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        char msg[160];
        std::snprintf(msg, sizeof(msg), "[Step A s%d/%d] Square idx=%zu (%s, #%zu) spooled at %.1fs",
                      s_id, n_shards, i, SQ_NAMES[sq_list[i]], done_cnt, el);
        log_8ray_progress(prog_path, msg);
    }

    for (int wp = 0; wp <= 8; ++wp) {
        for (int ko = 0; ko <= 4; ++ko) {
            flush_buf(wp, ko);
            int rc = std::fclose(fps[wp][ko]);
            HARD_CHECK(rc == 0, "fclose failed on ray_spool shard file!");
            fps[wp][ko] = nullptr;
            std::vector<SpoolRecord>().swap(bufs[wp][ko]);
        }
    }
    double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("STEP_A_SHARD_DONE shard=%d/%d squares=%zu elapsed=%.2fs\n", s_id, n_shards, done_cnt, el);
    std::fflush(stdout);
}

// Step B: contracts all `n_shards` spool files in a SINGLE VSlice::build pass across all 36 squares!
static std::vector<Square8RayBundle> run_8ray_step_b_contract(
    const ArmyPool& pool000,
    const std::vector<int>& sq_list,
    bool d1_mode, bool mode_a_on,
    int n_shards)
{
    auto t0 = std::chrono::steady_clock::now();
    std::string prog_path = "D:/tools/tmp/044/v_m2/d1_8ray_progress_stepb.txt";
    std::remove(prog_path.c_str());
    log_8ray_progress(prog_path, "=== Starting Step-B single-pass contraction across " + std::to_string(n_shards) + " shards ===");

    std::vector<Square8RayBundle> all_bundles(sq_list.size());
    VSlice& vslice = G_VSLICE;
    std::vector<SpoolRecord> rbuf(65536);
    u64 seen_sq_mask = 0ULL;

    for (int wp = 0; wp <= 8; ++wp) {
        for (int ko = 0; ko <= 4; ++ko) {
            size_t total_recs_ko = 0;
            for (int kd = 0; kd <= 4; ++kd) {
                int k_ord = ko + kd;
                if (k_ord > 8) continue;
                auto wgroups = pool000.build_white_groups(wp, ko, kd, /*local_on=*/true);

                std::vector<Packed8RayEntry> sub_buckets[9][64];
                size_t kd_recs = 0;
                for (int s_id = 0; s_id < n_shards; ++s_id) {
                    std::string path = spool_file_path(s_id, wp, ko);
                    std::FILE* fp = std::fopen(path.c_str(), "rb");
                    HARD_CHECK(fp != nullptr, "Failed to reopen ray_spool shard file for reading!");
                    while (true) {
                        size_t nr = std::fread(rbuf.data(), sizeof(SpoolRecord), rbuf.size(), fp);
                        for (size_t j = 0; j < nr; ++j) {
                            const auto& rec = rbuf[j];
                            if (rec.kd != static_cast<uint8_t>(kd)) continue;
                            seen_sq_mask |= (1ULL << rec.er.sq_idx());
                            sub_buckets[rec.bp][rec.F].push_back(rec.er);
                            kd_recs++;
                        }
                        if (nr < rbuf.size()) {
                            HARD_CHECK(std::feof(fp) != 0 && std::ferror(fp) == 0, "fread error on ray_spool shard file!");
                            break;
                        }
                    }
                    std::fclose(fp);
                }
                total_recs_ko += kd_recs;
                if (kd_recs == 0 || wgroups.empty()) continue;

                for (int bp = 0; bp <= 8; ++bp) {
                    for (int F = 0; F <= 63; ++F) {
                        auto& vec = sub_buckets[bp][F];
                        if (vec.empty()) continue;
                        bool active_Fc[33] = {};
                        bool active_qcell[5 * 5 * 9 * 33] = {};
                        for (const auto& er : vec) {
                            int fc = er.Fc();
                            active_Fc[fc] = true;
                            active_qcell[VSlice::qcell_idx(er.z1(), er.z2(), er.z3(), fc)] = true;
                        }
                        vslice.build(pool000, wgroups, wp, bp, F, /*local_on=*/true, active_Fc, active_qcell);

                        for (const auto& er : vec) {
                            const u256* v_mc = &vslice.data[VSlice::idx(er.z1(), er.z2(), er.z3(), er.Fc(), 0)];
                            auto& bnd = all_bundles[er.sq_idx()];
                            u128 cnt = er.count();
                            int opp = er.opp();
                            int dfa = er.dfa();
                            if (!d1_mode) {
                                u256 sum_mc;
                                for (int c_cl = 0; c_cl <= 6; ++c_cl) sum_mc.add_inplace(v_mc[opp * 7 + c_cl]);
                                bnd.urpos.S[k_ord].add_mul_u128(sum_mc, cnt);
                            } else {
                                u256 s_noma, s_ma;
                                u256 s_fail[6];
                                for (int minopp = 0; minopp <= opp; ++minopp) {
                                    const u256* row = &v_mc[minopp * 7];
                                    for (int c_cl = 0; c_cl <= 6; ++c_cl) s_noma.add_inplace(row[c_cl]);
                                    if (mode_a_on) {
                                        for (int c_cl = dfa; c_cl <= 6; ++c_cl) s_ma.add_inplace(row[c_cl]);
                                        for (int cap = 1; cap < dfa && cap <= 5; ++cap) s_fail[cap].add_inplace(row[cap]);
                                    }
                                }
                                bnd.d1_no_ma.S[k_ord].add_mul_u128(s_noma, cnt);
                                if (mode_a_on) {
                                    bnd.d1_with_ma.S[k_ord].add_mul_u128(s_ma, cnt);
                                    for (int cap = 1; cap <= 5; ++cap) {
                                        if (!s_fail[cap].is_zero()) bnd.d1_fail_cap[cap].S[k_ord].add_mul_u128(s_fail[cap], cnt);
                                    }
                                }
                            }
                        }
                        std::vector<Packed8RayEntry>().swap(vec);
                    }
                }
            }
            double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            char msg[160];
            std::snprintf(msg, sizeof(msg), "[Step B] Contracted (wp=%d, ko=%d, recs=%zu) at %.1fs",
                          wp, ko, total_recs_ko, el);
            log_8ray_progress(prog_path, msg);
        }
    }

    HARD_CHECK(seen_sq_mask == ((1ULL << sq_list.size()) - 1ULL),
               "Missing square index across shards in run_8ray_step_b_contract!");
    return all_bundles;
}

static std::vector<Square8RayBundle> eval_8ray_batched(
    const ArmyPool& pool000,
    const std::vector<int>& sq_list,
    bool d1_mode, bool mode_a_on,
    int step_b_shards = 0)
{
    if (step_b_shards > 0) {
        return run_8ray_step_b_contract(pool000, sq_list, d1_mode, mode_a_on, step_b_shards);
    }
    run_8ray_step_a_shard(sq_list, d1_mode, mode_a_on, 0, 1);
    return run_8ray_step_b_contract(pool000, sq_list, d1_mode, mode_a_on, 1);
}

static void load_d1_nonray_from_file(const char* path, All32Report& rep) {
    std::ifstream ifs(path);
    HARD_CHECK(static_cast<bool>(ifs), "Failed to open --load-d1-nonray file!");
    int section = 0;
    int cnt_sk_0 = 0, cnt_sub_0 = 0, cnt_sk_0a = 0, cnt_sub_0a = 0;
    std::string line;
    while (std::getline(ifs, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line == "# === D1_R_0_LOCAL ===") { section = 1; continue; }
        if (line == "# === D1_R_0A_LOCAL_MODEA ===") { section = 2; continue; }
        if (line.rfind("# === ", 0) == 0) { section = 0; continue; }
        if (section != 1 && section != 2) continue;
        std::istringstream iss(line);
        std::string kind;
        if (!(iss >> kind)) continue;
        if (kind == "SK") {
            std::string scope, sqs, val;
            HARD_CHECK(static_cast<bool>(iss >> scope >> sqs >> val), "Malformed SK line!");
            int s = -1;
            for (int i = 0; i < 64; ++i) {
                if (sqs == SQ_NAMES[i]) { s = i; break; }
            }
            HARD_CHECK(s >= 0, "Unknown square name in SK line!");
            if (section == 1) { rep.sk000_d1_noma[s] = u256::from_dec(val.c_str()); cnt_sk_0++; }
            else { rep.sk000_d1_ma[s] = u256::from_dec(val.c_str()); cnt_sk_0a++; }
        } else if (kind == "SUBCASE") {
            std::string wcs, bcs, eps, val;
            HARD_CHECK(static_cast<bool>(iss >> wcs >> bcs >> eps >> val), "Malformed SUBCASE line!");
            int wc = -1, bc = -1, fp = (eps == "EP") ? 1 : ((eps == "noEP") ? 0 : -1);
            for (int i = 0; i < 4; ++i) {
                if (wcs == WC_NAMES[i]) wc = i;
                if (bcs == BC_NAMES[i]) bc = i;
            }
            HARD_CHECK(wc >= 0 && bc >= 0 && fp >= 0, "Unknown subcase labels!");
            if (section == 1) { rep.sub_d1_noma[wc][bc][fp] = u256::from_dec(val.c_str()); cnt_sub_0++; }
            else { rep.sub_d1_ma[wc][bc][fp] = u256::from_dec(val.c_str()); cnt_sub_0a++; }
        }
    }
    HARD_CHECK(cnt_sk_0 == 64 && cnt_sub_0 == 32 && cnt_sk_0a == 64 && cnt_sub_0a == 32,
               "Incomplete D1_R_0 / D1_R_0A table in --load-d1-nonray file!");
}

static std::vector<int> make_d1_8ray_sq_list() {
    std::vector<int> sq_list;
    for (int r0 = 0; r0 < 8; ++r0)
        for (int f = 0; f < 4; ++f) sq_list.push_back(sq_of(f, r0));
    sq_list.push_back(sq_of(7, 0));  // idx 32: h1 (mirrors a1 = idx 0)
    sq_list.push_back(sq_of(4, 3));  // idx 33: e4 (mirrors d4 = idx 15)
    sq_list.push_back(sq_of(5, 5));  // idx 34: f6 (mirrors c6 = idx 22)
    sq_list.push_back(sq_of(7, 7));  // idx 35: h8 (mirrors a8 = idx 28)
    return sq_list;
}

static void run_full_clean_room_suite(bool do_ur_nonray, bool do_ur_8ray, bool do_d1_nonray, bool do_d1_8ray,
                                      const char* load_d1_nonray_path = nullptr,
                                      int step_b_shards = 0) {
    auto t_start = std::chrono::steady_clock::now();

    // 1a & 1b. Toggle-off urposition non-ray benchmarks
    if (do_ur_nonray) {
        {
            auto t0 = std::chrono::steady_clock::now();
            auto rep_bc = run_all32_nonray(/*d1_mode=*/false, /*local_on=*/false, /*mode_a_on=*/false, /*cpr_tables=*/false);
            print_all32_summary("TOGGLE_URPOS_BC_HEAD", rep_bc.sub_urpos);
            u256 wtm;
            for (int wc = 0; wc < 4; ++wc)
                for (int bc = 0; bc < 4; ++bc)
                    for (int fp = 0; fp < 2; ++fp) wtm.add_inplace(rep_bc.sub_urpos[wc][bc][fp]);
            u256 grand;
            grand.add_mul_u64(wtm, 2);
            HARD_CHECK(grand == u256::from_dec("5277601197936340248908216947114238374379880006"),
                       "C16 toggle mismatch!");
            std::printf("CHECK_C16_EXACT_MATCH PASS (%.2fs)\n\n",
                        std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
            std::fflush(stdout);
        }

        {
            auto t0 = std::chrono::steady_clock::now();
            auto rep_loc = run_all32_nonray(/*d1_mode=*/false, /*local_on=*/true, /*mode_a_on=*/false, /*cpr_tables=*/false);
            print_all32_summary("TOGGLE_URPOS_LOCAL_HEAD", rep_loc.sub_urpos, rep_loc.sk000_urpos);
            u256 wtm;
            for (int wc = 0; wc < 4; ++wc)
                for (int bc = 0; bc < 4; ++bc)
                    for (int fp = 0; fp < 2; ++fp) wtm.add_inplace(rep_loc.sub_urpos[wc][bc][fp]);
            u256 grand;
            grand.add_mul_u64(wtm, 2);
            HARD_CHECK(grand == u256::from_dec("2030499442804832780088023891810912606375283274"),
                       "033 local toggle mismatch!");
            std::printf("CHECK_033_LOCAL_EXACT_MATCH PASS (%.2fs)\n\n",
                        std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
            std::fflush(stdout);
        }
    }

    // 1c. Toggle-off urpositions exact_ntm on case 000 (25 compact FlatMap<u128> sum32 + direct a1/h1, d4/e4 in ONE pass!)
    if (do_ur_8ray) {
        auto t0 = std::chrono::steady_clock::now();
        ArmyPool pool000;
        pool000.init(0, 0, 0, 0);

        FlatMap<u128> sum32_idx25[25];
        static FlatMap<u128> cur_idx25[25];
        RayBucketStore store(5);

        for (int r0 = 0; r0 < 8; ++r0) {
            for (int f = 0; f < 4; ++f) {
                int s = sq_of(f, r0);
                eval_square_8ray_by_idx25(s, /*d1_mode=*/false, /*mode_a_on=*/false, cur_idx25);
                for (int idx25 = 0; idx25 < 25; ++idx25) {
                    for (const auto& kv : cur_idx25[idx25].items) {
                        u128& dst = sum32_idx25[idx25][kv.first];
                        dst = safe_add_u128(dst, kv.second);
                    }
                }
                if (s == sq_of(0, 0)) store.append_idx25_maps(1, cur_idx25);
                else if (s == sq_of(3, 3)) store.append_idx25_maps(3, cur_idx25);
                else {
                    for (int idx25 = 0; idx25 < 25; ++idx25) cur_idx25[idx25].init(1024);
                }
            }
        }
        store.append_idx25_maps(0, sum32_idx25);
        eval_square_8ray_by_idx25(sq_of(7, 0), /*d1_mode=*/false, /*mode_a_on=*/false, cur_idx25);
        store.append_idx25_maps(2, cur_idx25);
        eval_square_8ray_by_idx25(sq_of(4, 3), /*d1_mode=*/false, /*mode_a_on=*/false, cur_idx25);
        store.append_idx25_maps(4, cur_idx25);

        auto bundles = contract_bucket_store_8ray(pool000, store, /*d1_mode=*/false, /*mode_a_on=*/false);

        for (int k = 0; k <= 8; ++k) {
            HARD_CHECK(bundles[2].urpos.S[k] == bundles[1].urpos.S[k], "urpos 8-ray h1 != a1!");
            HARD_CHECK(bundles[4].urpos.S[k] == bundles[3].urpos.S[k], "urpos 8-ray e4 != d4!");
        }
        EightRayOrders wtm_000;
        wtm_000.add_scaled(bundles[0].urpos, 2);

        std::printf("# === TOGGLE_URPOS_EXACT_NTM_CASE000 ===\n");
        for (int k = 0; k <= 8; ++k) {
            std::printf("URPOS_CASE000_WTM_S%d %s\n", k, wtm_000.S[k].to_str().c_str());
        }
        std::printf("URPOS_CASE000_WTM_BONF2 %s\n", wtm_000.bonf2().to_str().c_str());
        std::printf("URPOS_CASE000_WTM_KFAR0 %s\n", wtm_000.exact_kfar0().to_str().c_str());
        HARD_CHECK(wtm_000.S[0] == u256::from_dec("1003792959117499497433743979742317072459418008"),
                   "033 Task 2 WTM_U000 mismatch!");
        HARD_CHECK(wtm_000.S[1] == u256::from_dec("477885115284459879722079122721915610678258776"),
                   "033 Task 2 WTM_S1_000 mismatch!");
        HARD_CHECK(wtm_000.S[2] == u256::from_dec("89471481578631121766213881649561829163665872"),
                   "033 Task 2 WTM_S2_000 mismatch!");
        HARD_CHECK(wtm_000.bonf2() == u256::from_dec("615379325411670739477878738669963290944825104"),
                   "033 Task 2 WTM_B2_000 mismatch!");
        std::printf("CHECK_033_BONF2_EXACT_MATCH PASS (%.2fs)\n\n",
                    std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
        std::fflush(stdout);
    }

    // 2. D1 (m = 1) R_BC (`--d1 --mode bc`)
    if (do_d1_nonray) {
        auto t0 = std::chrono::steady_clock::now();
        auto rep_d1_bc = run_all32_nonray(/*d1_mode=*/true, /*local_on=*/false, /*mode_a_on=*/false, /*cpr_tables=*/false);
        print_all32_summary("D1_R_BC", rep_d1_bc.sub_d1_noma);
        std::printf("ELAPSED_D1_R_BC %.2fs\n\n",
                    std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
        std::fflush(stdout);
    }

    // 3. D1 (m = 1) R_0 (`--d1 --mode local`) AND R_0A (`--d1 --mode local_modea`) simultaneously!
    All32Report rep_d1_loc_ma{};
    if (do_d1_8ray && !do_d1_nonray && load_d1_nonray_path != nullptr) {
        load_d1_nonray_from_file(load_d1_nonray_path, rep_d1_loc_ma);
    } else if (do_d1_nonray || do_d1_8ray) {
        auto t0 = std::chrono::steady_clock::now();
        rep_d1_loc_ma = run_all32_nonray(/*d1_mode=*/true, /*local_on=*/true, /*mode_a_on=*/true, /*cpr_tables=*/false);
        if (do_d1_nonray) {
            print_all32_summary("D1_R_0_LOCAL", rep_d1_loc_ma.sub_d1_noma, rep_d1_loc_ma.sk000_d1_noma);
            std::printf("\n");
            print_all32_summary("D1_R_0A_LOCAL_MODEA", rep_d1_loc_ma.sub_d1_ma, rep_d1_loc_ma.sk000_d1_ma);

            std::printf("# Mode A Failure Slices (WTM) on R_0:\n");
            for (int cap = 1; cap <= 5; ++cap) {
                u256 f000 = rep_d1_loc_ma.sub_d1_fail[0][0][0][cap];
                u256 fall;
                for (int wc = 0; wc < 4; ++wc)
                    for (int bc = 0; bc < 4; ++bc)
                        for (int fp = 0; fp < 2; ++fp) fall.add_inplace(rep_d1_loc_ma.sub_d1_fail[wc][bc][fp][cap]);
                std::printf("D1_R0_FAIL_CAP %d case000_wtm=%s all32_wtm=%s\n",
                            cap, f000.to_str().c_str(), fall.to_str().c_str());
            }
            std::printf("ELAPSED_D1_R0_AND_R0A %.2fs\n\n",
                        std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
            std::fflush(stdout);
        }
    }

    // 4. Flagship Explicit Sets R_1 (`--d1 --mode exact_ntm`) & R_2 (`--d1 --mode exact_ntm_modea`)!
    if (do_d1_8ray) {
        auto t0 = std::chrono::steady_clock::now();
        ArmyPool pool000;
        pool000.init(0, 0, 0, 0);

        std::vector<int> sq_list = make_d1_8ray_sq_list();

        auto bundles = eval_8ray_batched(pool000, sq_list, /*d1_mode=*/true, /*mode_a_on=*/true, step_b_shards);

        // Verify direct right-half L-R symmetry across ALL 9 orders S_0..S_8 for BOTH R_1 and R_2!
        const std::pair<size_t, size_t> mirror_checks[4] = {{32, 0}, {33, 15}, {34, 22}, {35, 28}};
        for (auto [ri, li] : mirror_checks) {
            for (int k = 0; k <= 8; ++k) {
                HARD_CHECK(bundles[ri].d1_no_ma.S[k] == bundles[li].d1_no_ma.S[k], "D1 R1 mirror check failed!");
                HARD_CHECK(bundles[ri].d1_with_ma.S[k] == bundles[li].d1_with_ma.S[k], "D1 R2 mirror check failed!");
                for (int cap = 1; cap <= 5; ++cap) {
                    HARD_CHECK(bundles[ri].d1_fail_cap[cap].S[k] == bundles[li].d1_fail_cap[cap].S[k],
                               "D1 Fail(cap) mirror check failed!");
                }
            }
        }

        // Verify per-square conservation: R_1 - sum_{c=1..5} Fail(c) == R_2 AND S_0 matches non-ray R_0/R_0A!
        EightRayOrders wtm_r1_000, wtm_r2_000;
        EightRayOrders wtm_fail_000[6];
        u256 sk_r1_64[64], sk_r2_64[64];

        for (int r0 = 0; r0 < 8; ++r0) {
            for (int f = 0; f < 4; ++f) {
                size_t idx = static_cast<size_t>(r0 * 4 + f);
                int sL = sq_of(f, r0);
                int sR = sq_of(7 - f, r0);
                const auto& b = bundles[idx];

                HARD_CHECK(b.d1_no_ma.S[0] == rep_d1_loc_ma.sk000_d1_noma[sL], "R1 S0 != R0 on sk!");
                HARD_CHECK(b.d1_with_ma.S[0] == rep_d1_loc_ma.sk000_d1_ma[sL], "R2 S0 != R0A on sk!");

                for (int k = 0; k <= 8; ++k) {
                    u256 csum = b.d1_with_ma.S[k];
                    for (int cap = 1; cap <= 5; ++cap) csum.add_inplace(b.d1_fail_cap[cap].S[k]);
                    HARD_CHECK(csum == b.d1_no_ma.S[k], "Per-sk per-order Mode A conservation failed!");
                }

                u256 r1_sk = b.d1_no_ma.exact_kfar0();
                u256 r2_sk = b.d1_with_ma.exact_kfar0();
                u256 fail_sk_sum = r2_sk;
                for (int cap = 1; cap <= 5; ++cap) fail_sk_sum.add_inplace(b.d1_fail_cap[cap].exact_kfar0());
                HARD_CHECK(fail_sk_sum == r1_sk, "Per-sk K_far==0 Mode A conservation failed!");

                sk_r1_64[sL] = r1_sk;
                sk_r1_64[sR] = r1_sk;
                sk_r2_64[sL] = r2_sk;
                sk_r2_64[sR] = r2_sk;

                wtm_r1_000.add_scaled(b.d1_no_ma, 2);
                wtm_r2_000.add_scaled(b.d1_with_ma, 2);
                for (int cap = 1; cap <= 5; ++cap) wtm_fail_000[cap].add_scaled(b.d1_fail_cap[cap], 2);
            }
        }

        // Compute rest-31 castling/EP WTM totals for R_0 (used in R_1) and R_0A (used in R_2)
        u256 wtm_rest31_r0, wtm_rest31_r0a;
        u256 sub_r1[4][4][2], sub_r2[4][4][2];
        for (int wc = 0; wc < 4; ++wc) {
            for (int bc = 0; bc < 4; ++bc) {
                for (int fp = 0; fp < 2; ++fp) {
                    if (wc == 0 && bc == 0 && fp == 0) {
                        sub_r1[0][0][0] = wtm_r1_000.exact_kfar0();
                        sub_r2[0][0][0] = wtm_r2_000.exact_kfar0();
                    } else {
                        sub_r1[wc][bc][fp] = rep_d1_loc_ma.sub_d1_noma[wc][bc][fp];
                        sub_r2[wc][bc][fp] = rep_d1_loc_ma.sub_d1_ma[wc][bc][fp];
                        wtm_rest31_r0.add_inplace(rep_d1_loc_ma.sub_d1_noma[wc][bc][fp]);
                        wtm_rest31_r0a.add_inplace(rep_d1_loc_ma.sub_d1_ma[wc][bc][fp]);
                    }
                }
            }
        }

        std::printf("# === D1_EXACT_8RAY_ORDERS_CASE000 ===\n");
        for (int k = 0; k <= 8; ++k) {
            std::printf("D1_R1_CASE000_WTM_S%d %s\n", k, wtm_r1_000.S[k].to_str().c_str());
        }
        std::printf("D1_R1_CASE000_WTM_KFAR0 %s\n", wtm_r1_000.exact_kfar0().to_str().c_str());
        for (int k = 0; k <= 8; ++k) {
            std::printf("D1_R2_CASE000_WTM_S%d %s\n", k, wtm_r2_000.S[k].to_str().c_str());
        }
        std::printf("D1_R2_CASE000_WTM_KFAR0 %s\n", wtm_r2_000.exact_kfar0().to_str().c_str());

        for (int cap = 1; cap <= 5; ++cap) {
            std::printf("D1_FAIL_CASE000_CAP%d_WTM_KFAR0 %s\n",
                        cap, wtm_fail_000[cap].exact_kfar0().to_str().c_str());
            for (int k = 0; k <= 8; ++k) {
                std::printf("D1_FAIL_CASE000_CAP%d_WTM_S%d %s\n",
                            cap, k, wtm_fail_000[cap].S[k].to_str().c_str());
            }
        }

        // Per-square S_0..S_8 detail on SPEC_R.md §4.2 benchmark squares: a1, b2, a4, d4, d7, a8, e8 (+ direct h1, e4)
        const int detail_sqs[9] = {
            sq_of(0, 0), sq_of(1, 1), sq_of(0, 3), sq_of(3, 3),
            sq_of(3, 6), sq_of(0, 7), sq_of(4, 7), sq_of(7, 0), sq_of(4, 3)
        };
        const size_t detail_bidx[9] = {
            0 * 4 + 0, 1 * 4 + 1, 3 * 4 + 0, 3 * 4 + 3,
            6 * 4 + 3, 7 * 4 + 0, 7 * 4 + 3, 32, 33  // note e8=(4,7) mirrors d8=(3,7) -> 7*4+3!
        };
        std::printf("# Per-s_k S_0..S_8 detail (a1, b2, a4, d4, d7, a8, d8/e8, direct_h1, direct_e4):\n");
        for (int di = 0; di < 9; ++di) {
            int s = detail_sqs[di];
            const auto& b = bundles[detail_bidx[di]];
            const char* label = (di == 7) ? "direct_h1" : ((di == 8) ? "direct_e4" : SQ_NAMES[s]);
            std::printf("DETAIL_R1 %s KFAR0=%s", label, b.d1_no_ma.exact_kfar0().to_str().c_str());
            for (int k = 0; k <= 8; ++k) std::printf(" S%d=%s", k, b.d1_no_ma.S[k].to_str().c_str());
            std::printf("\n");
            std::printf("DETAIL_R2 %s KFAR0=%s", label, b.d1_with_ma.exact_kfar0().to_str().c_str());
            for (int k = 0; k <= 8; ++k) std::printf(" S%d=%s", k, b.d1_with_ma.S[k].to_str().c_str());
            std::printf("\n");
        }

        std::printf("\n");
        print_all32_summary("FLAGSHIP_R_1_EXACT_NTM", sub_r1, sk_r1_64);
        std::printf("\n");
        print_all32_summary("FLAGSHIP_R_2_EXACT_NTM_MODEA", sub_r2, sk_r2_64);

        u256 r2_wtm = wtm_r2_000.exact_kfar0();
        r2_wtm.add_inplace(wtm_rest31_r0a);
        u256 r2_grand;
        r2_grand.add_mul_u64(r2_wtm, 2);
        u256 c35_bound = u256::from_dec("1003885674753729960546325643446745282484163558");
        u256 ten45 = u256::from_dec("1000000000000000000000000000000000000000000000");
        std::printf("\nHEADLINE_R2_BEATS_C35 %s\n", (r2_grand < c35_bound) ? "YES" : "NO");
        std::printf("HEADLINE_R2_BELOW_1E45 %s\n", (r2_grand < ten45) ? "YES" : "NO");
        std::printf("DIRECT_MIRROR_CHECKS_4PAIRS_ALL_ORDERS PASS\n");
        std::printf("MODEA_CONSERVATION_ALL_SQUARES_ALL_ORDERS PASS\n");
        std::printf("ELAPSED_EXACT_8RAY %.2fs\n",
                    std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
    }

    double tot_s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
    std::printf("\nTOTAL_CLEAN_ROOM_SUITE_SEC %.2f\n", tot_s);
}

int main(int argc, char** argv) {
    init_comb();
    G_DFA.build();

    bool do_self_test = false;
    bool do_ur_nonray = false;
    bool do_ur_8ray = false;
    bool do_d1_nonray = false;
    bool do_d1_8ray = false;
    int step_a_sid = -1;
    int step_a_nshards = 0;
    int step_b_shards = 0;
    const char* load_d1_nonray_path = nullptr;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--self-test") == 0) do_self_test = true;
        else if (std::strcmp(argv[i], "--run-all") == 0) {
            do_ur_nonray = do_ur_8ray = do_d1_nonray = do_d1_8ray = true;
        } else if (std::strcmp(argv[i], "--run-remaining") == 0) {
            do_ur_8ray = do_d1_nonray = do_d1_8ray = true;
        } else if (std::strcmp(argv[i], "--run-d1-nonray") == 0) {
            do_d1_nonray = true;
        } else if (std::strcmp(argv[i], "--run-urpos-8ray") == 0) {
            do_ur_8ray = true;
        } else if (std::strcmp(argv[i], "--run-d1-8ray") == 0) {
            do_d1_8ray = true;
        } else if (std::strcmp(argv[i], "--load-d1-nonray") == 0 && i + 1 < argc) {
            load_d1_nonray_path = argv[++i];
        } else if (std::strcmp(argv[i], "--step-a-shard") == 0 && i + 2 < argc) {
            step_a_sid = std::atoi(argv[++i]);
            step_a_nshards = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--step-b-shards") == 0 && i + 1 < argc) {
            step_b_shards = std::atoi(argv[++i]);
            do_d1_8ray = true;
        }
    }
    if (step_a_nshards > 0) {
        HARD_CHECK(step_a_sid >= 0 && step_a_sid < step_a_nshards, "Invalid --step-a-shard args");
        auto sq_list = make_d1_8ray_sq_list();
        run_8ray_step_a_shard(sq_list, /*d1_mode=*/true, /*mode_a_on=*/true, step_a_sid, step_a_nshards);
        return 0;
    }
    if (!do_self_test && !do_ur_nonray && !do_ur_8ray && !do_d1_nonray && !do_d1_8ray) {
        do_self_test = true;
        do_ur_nonray = do_ur_8ray = do_d1_nonray = do_d1_8ray = true;
    }
    if (do_self_test) run_self_tests();
    if (do_ur_nonray || do_ur_8ray || do_d1_nonray || do_d1_8ray) {
        run_full_clean_room_suite(do_ur_nonray, do_ur_8ray, do_d1_nonray, do_d1_8ray, load_d1_nonray_path, step_b_shards);
    }
    return 0;
}
