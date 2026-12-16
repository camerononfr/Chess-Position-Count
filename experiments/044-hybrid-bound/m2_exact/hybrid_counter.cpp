// Experiment 044 (Milestone 2): Exact 256-Bit Counter for Explicit, Zero-Bonferroni,
// Multiplicity-1 (m_R(x) = 1) D1-Position Supersets R_BC, R_0, R_0A, R_1, and R_2!
//
// Specification: experiments/044-hybrid-bound/m2_exact/SPEC_R.md
// Formal Proof:  experiments/044-hybrid-bound/m2_exact/SOUNDNESS_PROOF.md
//
// Modes:
//   --urpositions --mode bc    --tables head|cpr  (reproduces C16 digit-for-digit)
//   --urpositions --mode local --tables head|cpr  (reproduces 033 local digit-for-digit)
//   --urpositions --mode exact_ntm --scope case000 (reproduces 033 S0/S1/S2 + exact K_far==0)
//   --d1 --mode bc                                (exact |R_BC|, m=1, all 32 subcases)
//   --d1 --mode local                             (exact |R_0|,  m=1, all 32 subcases)
//   --d1 --mode local_modea                       (exact |R_0A|, m=1, all 32 subcases, non-neg DP)
//   --d1 --mode exact_ntm                         (Flagship |R_1|, m=1, case000 K_far==0 + 31 local)
//   --d1 --mode exact_ntm_modea                   (Flagship |R_2|, m=1, case000 K_far==0+ModeA + 31 local+ModeA)
//   --single-sq <sq>                              (spot-check any single case000 square)
//   --test-unit                                   (built-in u256, DFA, conservation, EP symmetry tests)
//
// Hard rules:
//   - Self-enforces BELOW_NORMAL_PRIORITY_CLASS and affinity mask 1 (logical CPU 0, 1 thread).
//   - Zero floating-point arithmetic in any exact count.
//   - Non-removable HARD_CHECK runtime overflow/underflow assertions on every integer op.

#define NOMINMAX
#include <windows.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <random>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

#define HARD_CHECK(cond, msg)                                                                  \
    do {                                                                                       \
        if (!(cond)) {                                                                         \
            std::fprintf(stderr, "FATAL CHECK FAILED (%s:%d): %s\n", __FILE__, __LINE__, msg); \
            std::abort();                                                                      \
        }                                                                                      \
    } while (0)

// ============================================================================
// Exact 256-bit unsigned integer with non-removable overflow/underflow checks
// ============================================================================
struct u256 {
    uint64_t w[4];

    constexpr u256() : w{0, 0, 0, 0} {}
    constexpr explicit u256(uint64_t v) : w{v, 0, 0, 0} {}
    constexpr explicit u256(__uint128_t v) : w{uint64_t(v), uint64_t(v >> 64), 0, 0} {}

    inline bool is_zero() const { return (w[0] | w[1] | w[2] | w[3]) == 0; }
    inline bool operator==(const u256& o) const {
        return w[0] == o.w[0] && w[1] == o.w[1] && w[2] == o.w[2] && w[3] == o.w[3];
    }
    inline bool operator!=(const u256& o) const { return !(*this == o); }
    inline bool operator<(const u256& o) const {
        for (int i = 3; i >= 0; --i)
            if (w[i] != o.w[i]) return w[i] < o.w[i];
        return false;
    }
    inline bool operator>=(const u256& o) const { return !(*this < o); }

    inline u256& operator+=(const u256& o) {
        __uint128_t c = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t s = __uint128_t(w[i]) + o.w[i] + c;
            w[i] = uint64_t(s);
            c = s >> 64;
        }
        HARD_CHECK(c == 0, "u256 addition overflow");
        return *this;
    }
    inline u256 operator+(const u256& o) const { u256 r = *this; r += o; return r; }

    inline u256& operator-=(const u256& o) {
        HARD_CHECK(*this >= o, "u256 subtraction underflow");
        uint64_t b = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t av = w[i], bv = __uint128_t(o.w[i]) + b;
            if (av >= bv) { w[i] = uint64_t(av - bv); b = 0; }
            else { w[i] = uint64_t(((__uint128_t(1) << 64) + av) - bv); b = 1; }
        }
        HARD_CHECK(b == 0, "u256 subtraction borrow");
        return *this;
    }
    inline u256 operator-(const u256& o) const { u256 r = *this; r -= o; return r; }

    inline u256 mul_u64(uint64_t m) const {
        if (m == 0 || is_zero()) return u256();
        if (m == 1) return *this;
        u256 r;
        __uint128_t c = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t p = __uint128_t(w[i]) * m + c;
            r.w[i] = uint64_t(p);
            c = p >> 64;
        }
        HARD_CHECK(c == 0, "u256::mul_u64 overflow");
        return r;
    }

    inline u256 mul_u128(__uint128_t m) const {
        if (m == 0 || is_zero()) return u256();
        uint64_t lo = uint64_t(m), hi = uint64_t(m >> 64);
        if (hi == 0) return mul_u64(lo);
        u256 r = mul_u64(lo);
        HARD_CHECK(w[3] == 0, "u256::mul_u128 overflow (w[3]!=0)");
        __uint128_t c = 0;
        for (int i = 0; i < 3; ++i) {
            __uint128_t p = __uint128_t(w[i]) * hi + r.w[i + 1] + c;
            r.w[i + 1] = uint64_t(p);
            c = p >> 64;
        }
        HARD_CHECK(c == 0, "u256::mul_u128 overflow");
        return r;
    }

    inline void add_mul_u64(const u256& a, uint64_t m) {
        if (m == 0 || a.is_zero()) return;
        __uint128_t p0 = __uint128_t(a.w[0]) * m + w[0];
        w[0] = uint64_t(p0);
        __uint128_t p1 = __uint128_t(a.w[1]) * m + w[1] + (p0 >> 64);
        w[1] = uint64_t(p1);
        __uint128_t p2 = __uint128_t(a.w[2]) * m + w[2] + (p1 >> 64);
        w[2] = uint64_t(p2);
        __uint128_t p3 = __uint128_t(a.w[3]) * m + w[3] + (p2 >> 64);
        w[3] = uint64_t(p3);
        HARD_CHECK((p3 >> 64) == 0, "u256::add_mul_u64 overflow");
    }

    inline void add_mul_u128_u128(__uint128_t a, __uint128_t b) {
        uint64_t a0 = uint64_t(a), a1 = uint64_t(a >> 64);
        uint64_t b0 = uint64_t(b), b1 = uint64_t(b >> 64);
        __uint128_t p00 = __uint128_t(a0) * b0;
        __uint128_t p01 = __uint128_t(a0) * b1;
        __uint128_t p10 = __uint128_t(a1) * b0;
        __uint128_t p11 = __uint128_t(a1) * b1;
        __uint128_t s0 = __uint128_t(w[0]) + uint64_t(p00);
        w[0] = uint64_t(s0);
        __uint128_t s1 = __uint128_t(w[1]) + (s0 >> 64) + (p00 >> 64) + uint64_t(p01) + uint64_t(p10);
        w[1] = uint64_t(s1);
        __uint128_t s2 = __uint128_t(w[2]) + (s1 >> 64) + (p01 >> 64) + (p10 >> 64) + uint64_t(p11);
        w[2] = uint64_t(s2);
        __uint128_t s3 = __uint128_t(w[3]) + (s2 >> 64) + (p11 >> 64);
        w[3] = uint64_t(s3);
        HARD_CHECK((s3 >> 64) == 0, "u256::add_mul_u128_u128 overflow");
    }

    inline void add_mul_u128(const u256& a, __uint128_t m) {
        if (m == 0 || a.is_zero()) return;
        uint64_t hi = uint64_t(m >> 64);
        if (hi == 0) { add_mul_u64(a, uint64_t(m)); return; }
        uint64_t lo = uint64_t(m);
        add_mul_u64(a, lo);
        HARD_CHECK(a.w[3] == 0, "u256::add_mul_u128 a.w[3]!=0");
        __uint128_t p1 = __uint128_t(a.w[0]) * hi + w[1];
        w[1] = uint64_t(p1);
        __uint128_t p2 = __uint128_t(a.w[1]) * hi + w[2] + (p1 >> 64);
        w[2] = uint64_t(p2);
        __uint128_t p3 = __uint128_t(a.w[2]) * hi + w[3] + (p2 >> 64);
        w[3] = uint64_t(p3);
        HARD_CHECK((p3 >> 64) == 0, "u256::add_mul_u128 hi overflow");
    }

    std::string to_string() const {
        if (is_zero()) return "0";
        u256 tmp = *this;
        constexpr uint64_t BASE = 1000000000000000000ULL;
        std::vector<uint64_t> ch;
        while (!tmp.is_zero()) {
            __uint128_t rem = 0;
            for (int i = 3; i >= 0; --i) {
                __uint128_t cur = (rem << 64) | tmp.w[i];
                tmp.w[i] = uint64_t(cur / BASE);
                rem = cur % BASE;
            }
            ch.push_back(uint64_t(rem));
        }
        std::ostringstream oss;
        oss << ch.back();
        for (int i = int(ch.size()) - 2; i >= 0; --i) {
            char buf[32];
            std::snprintf(buf, sizeof(buf), "%018llu", (unsigned long long)ch[i]);
            oss << buf;
        }
        return oss.str();
    }
};

static inline uint64_t safe_mul_u64(uint64_t a, uint64_t b) {
    uint64_t r;
    HARD_CHECK(!__builtin_mul_overflow(a, b, &r), "u64 mul overflow");
    return r;
}
static inline uint64_t safe_add_u64(uint64_t a, uint64_t b) {
    uint64_t r;
    HARD_CHECK(!__builtin_add_overflow(a, b, &r), "u64 add overflow");
    return r;
}
static inline __uint128_t safe_add_u128(__uint128_t a, __uint128_t b) {
    __uint128_t s = a + b;
    HARD_CHECK(s >= a, "u128 add overflow");
    return s;
}
static inline __uint128_t safe_mul_u128(__uint128_t a, __uint128_t b) {
    __uint128_t r;
    HARD_CHECK(!__builtin_mul_overflow(a, b, &r), "u128 mul overflow");
    return r;
}

// ============================================================================
// Combinatorial tables & board geometry
// ============================================================================
static uint64_t BINOM[65][65];
static uint64_t FAC[21];

static void init_comb() {
    std::memset(BINOM, 0, sizeof(BINOM));
    for (int n = 0; n <= 64; ++n) {
        BINOM[n][0] = 1;
        for (int k = 1; k <= n; ++k)
            BINOM[n][k] = safe_add_u64(BINOM[n - 1][k - 1], BINOM[n - 1][k]);
    }
    FAC[0] = 1;
    for (int i = 1; i <= 20; ++i) FAC[i] = safe_mul_u64(FAC[i - 1], uint64_t(i));
}

static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }
static inline int file_of(int sq) { return sq & 7; }
static inline int rank_of(int sq) { return (sq >> 3) + 1; }
static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline bool is_light(int sq) { return is_light_fr(file_of(sq), rank_of(sq)); }

static std::string sq_name(int sq) {
    std::string s(2, ' ');
    s[0] = char('a' + file_of(sq));
    s[1] = char('1' + (rank_of(sq) - 1));
    return s;
}
static int parse_sq(const std::string& s) {
    HARD_CHECK(s.size() == 2 && s[0] >= 'a' && s[0] <= 'h' && s[1] >= '1' && s[1] <= '8', "bad sq");
    return sq_of(s[0] - 'a', s[1] - '0');
}

struct CastSpec {
    std::string name;
    int fixr;
    std::vector<int> sqs;  // king first (if fixr>0), then rooks
};
static const std::vector<CastSpec> WCASTS = {
    {"-", 0, {}},
    {"K", 1, {sq_of(4, 1), sq_of(7, 1)}},
    {"Q", 1, {sq_of(4, 1), sq_of(0, 1)}},
    {"KQ", 2, {sq_of(4, 1), sq_of(7, 1), sq_of(0, 1)}},
};
static const std::vector<CastSpec> BCASTS = {
    {"-", 0, {}},
    {"k", 1, {sq_of(4, 8), sq_of(7, 8)}},
    {"q", 1, {sq_of(4, 8), sq_of(0, 8)}},
    {"kq", 2, {sq_of(4, 8), sq_of(7, 8), sq_of(0, 8)}},
};

struct EpBranch {
    int wf, bf;
    uint64_t extra_no_wpawn;  // bit (bf-1, 5) for Branch R in D1 mode; 0 in urpositions mode
};

static std::vector<EpBranch> get_ep_branches(bool d1_collapse) {
    std::vector<EpBranch> res;
    if (!d1_collapse) {
        // Tromp urpositions: 14 ordered adjacent pairs (wf, bf)
        for (int bf = 0; bf < 8; ++bf) {
            if (bf > 0) res.push_back({bf - 1, bf, 0ULL});
            if (bf < 7) res.push_back({bf + 1, bf, 0ULL});
        }
    } else {
        // Exact multiplicity-1 disjoint partition across bf in 0..7
        for (int bf = 0; bf < 8; ++bf) {
            if (bf == 0) {
                res.push_back({1, 0, 0ULL});
            } else if (bf == 7) {
                res.push_back({6, 7, 0ULL});
            } else {
                res.push_back({bf - 1, bf, 0ULL});                              // Branch L: (bf-1,5)='P'
                res.push_back({bf + 1, bf, 1ULL << sq_of(bf - 1, 5)});          // Branch R: (bf+1,5)='P' & (bf-1,5)!='P'
            }
        }
    }
    return res;
}

// ============================================================================
// 7-Role Untruncated Mode A Minimized Binary DFAs (caps = 1..5; minK <= 6!)
// ============================================================================
static constexpr uint8_t ROLE_MASKS[7] = {30, 25, 10, 20, 8, 16, 0};

static inline uint8_t classify_col_idx(const char* col, int len) {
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

static int naive_mode_a_mink(const uint8_t ridx[8]) {
    uint8_t role[8];
    for (int i = 0; i < 8; ++i) role[i] = ROLE_MASKS[ridx[i]];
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

struct MinBinDFA {
    int caps = 0;
    int n_states[9]{};
    std::vector<std::array<uint8_t, 7>> trans[8];
    std::vector<uint8_t> can_reach[2][9];  // [target_out: 0=pass, 1=fail][layer][state]
};

static MinBinDFA g_modea_dfa[6];  // indexed by caps in 1..5

static void build_modea_dfas() {
    struct RawA {
        uint8_t c0, c1, m2;
        int8_t pr;
        bool operator<(const RawA& o) const {
            return std::tie(c0, c1, m2, pr) < std::tie(o.c0, o.c1, o.m2, o.pr);
        }
    };
    constexpr uint8_t INF = 7;
    auto step = [&](const RawA& st, int r_idx) -> RawA {
        uint8_t r = ROLE_MASKS[r_idx];
        uint8_t nc0 = st.m2;
        if (st.c0 < INF) {
            if (r & 1) nc0 = std::min(nc0, st.c0);
            if (r & 6) nc0 = std::min(nc0, uint8_t(st.c0 + 1));
        }
        if (st.pr >= 0 && st.c1 < INF) {
            uint8_t pm = ROLE_MASKS[st.pr];
            bool k1b = ((pm & 4) && (r & 8)) || ((r & 4) && (pm & 8));
            bool k1w = ((pm & 2) && (r & 16)) || ((r & 2) && (pm & 16));
            if (k1b || k1w) nc0 = std::min(nc0, uint8_t(st.c1 + 1));
            nc0 = std::min(nc0, uint8_t(st.c1 + 2));
        }
        if (nc0 > INF) nc0 = INF;
        uint8_t nm2 = INF;
        if (st.m2 < INF) nm2 = std::min(nm2, uint8_t(st.m2 + 1));
        if (st.pr >= 0 && st.c1 < INF) nm2 = std::min(nm2, uint8_t(st.c1 + 2));
        if (nm2 > INF) nm2 = INF;
        return {nc0, st.c0, nm2, int8_t(r_idx)};
    };

    std::vector<std::vector<RawA>> layers(9);
    std::vector<std::map<RawA, int>> idx_of(9);
    std::vector<std::vector<std::array<int, 7>>> raw_trans(8);
    layers[0].push_back({0, INF, INF, -1});
    idx_of[0][layers[0][0]] = 0;

    for (int f = 0; f < 8; ++f) {
        raw_trans[f].resize(layers[f].size());
        for (size_t i = 0; i < layers[f].size(); ++i) {
            for (int r = 0; r < 7; ++r) {
                RawA nx = step(layers[f][i], r);
                auto it = idx_of[f + 1].find(nx);
                int nid;
                if (it == idx_of[f + 1].end()) {
                    nid = int(layers[f + 1].size());
                    idx_of[f + 1][nx] = nid;
                    layers[f + 1].push_back(nx);
                } else {
                    nid = it->second;
                }
                raw_trans[f][i][r] = nid;
            }
        }
    }
    // Verify universal minK <= 6 across ALL reachable final states!
    for (const auto& st : layers[8]) HARD_CHECK(st.c0 <= 6, "minK > 6 impossible!");

    for (int c = 1; c <= 5; ++c) {
        auto& dfa = g_modea_dfa[c];
        dfa.caps = c;
        dfa.n_states[8] = 2;
        std::vector<uint8_t> eq(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) eq[i] = (layers[8][i].c0 > c) ? 1 : 0;
        for (int f = 7; f >= 0; --f) {
            std::map<std::array<uint8_t, 7>, uint8_t> sm;
            std::vector<uint8_t> neq(layers[f].size());
            dfa.trans[f].clear();
            for (size_t i = 0; i < layers[f].size(); ++i) {
                std::array<uint8_t, 7> sig;
                for (int r = 0; r < 7; ++r) sig[r] = eq[raw_trans[f][i][r]];
                auto it = sm.find(sig);
                uint8_t sid;
                if (it == sm.end()) {
                    sid = uint8_t(sm.size());
                    sm[sig] = sid;
                    dfa.trans[f].push_back(sig);
                } else {
                    sid = it->second;
                }
                neq[i] = sid;
            }
            eq = std::move(neq);
            dfa.n_states[f] = int(dfa.trans[f].size());
        }
        HARD_CHECK(dfa.n_states[0] == 1 && eq[0] == 0, "DFA init state must be 0");
        for (int tgt = 0; tgt < 2; ++tgt) {
            dfa.can_reach[tgt][8].assign(2, 0);
            dfa.can_reach[tgt][8][tgt] = 1;
            for (int f = 7; f >= 0; --f) {
                dfa.can_reach[tgt][f].assign(dfa.n_states[f], 0);
                for (int s = 0; s < dfa.n_states[f]; ++s)
                    for (int r = 0; r < 7; ++r)
                        if (dfa.can_reach[tgt][f + 1][dfa.trans[f][s][r]]) {
                            dfa.can_reach[tgt][f][s] = 1;
                            break;
                        }
            }
        }
    }
}

// ============================================================================
// Single-file pawn transitions (urposition mode vs D1 multiplicity-1 mode)
// ============================================================================
struct EpOpt { uint8_t dop, w_mask, b_mask, s_mask; };
static std::vector<EpOpt> get_ep_wf_opts(bool is_head) {
    auto bit = [](int r) -> uint8_t { return uint8_t(1u << (r - 2)); };
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    v.push_back({1, 0, bit(6), 0});
    v.push_back({1, 0, bit(7), bit(6)});
    if (is_head) {
        v.push_back({1, bit(6), bit(7), 0});
        v.push_back({1, bit(3), bit(4), 0});
        v.push_back({1, bit(2), bit(3), 0});
        v.push_back({1, bit(2), bit(4), bit(3)});
    }
    return v;
}
static std::vector<EpOpt> get_ep_bf_opts(bool is_head) {
    auto bit = [](int r) -> uint8_t { return uint8_t(1u << (r - 2)); };
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    v.push_back({1, bit(4), 0, 0});
    v.push_back({1, bit(3), 0, bit(4)});
    v.push_back({1, bit(2), 0, uint8_t(bit(3) | bit(4))});
    if (is_head) {
        v.push_back({1, bit(3), bit(4), 0});
        v.push_back({1, bit(2), bit(3), 0});
        v.push_back({1, bit(2), bit(4), bit(3)});
    }
    return v;
}
static std::vector<EpOpt> get_normal_opts() {
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    for (int i = 2; i <= 6; ++i)
        for (int j = i + 1; j <= 7; ++j) {
            uint8_t sm = 0;
            for (int r = i + 1; r < j; ++r) sm |= uint8_t(1u << (r - 2));
            v.push_back({1, uint8_t(1u << (i - 2)), uint8_t(1u << (j - 2)), sm});
        }
    return v;
}

struct FileTrans {
    uint8_t dop, dw, db, dp1, dp2, dp3, dp4, role;
    uint32_t ways;
};

// ep_file_kind: 0=normal, 1=wf (fixed 'W' on rank 5, b=3), 2=bf (fixed 'B' on rank 5, b=3; b=4,5 empty)
struct FTKey {
    uint8_t f_fixed, f_nowp, ep_kind, flags;  // flags: bit0=d1, bit1=is_head, bit2=track_role
    std::array<uint8_t, 6> zr;
    bool operator<(const FTKey& o) const {
        return std::tie(f_fixed, f_nowp, ep_kind, flags, zr) <
               std::tie(o.f_fixed, o.f_nowp, o.ep_kind, o.flags, o.zr);
    }
};
static std::map<FTKey, std::vector<FileTrans>> g_ft_cache;

static const std::vector<FileTrans>& get_file_trans(uint8_t f_fixed, uint8_t f_nowp,
                                                    const uint8_t z_rank[6], int ep_kind,
                                                    bool d1_collapse, bool is_head, bool track_role) {
    FTKey key;
    key.f_fixed = f_fixed;
    key.f_nowp = f_nowp;
    key.ep_kind = uint8_t(ep_kind);
    key.flags = uint8_t((d1_collapse ? 1 : 0) | (is_head ? 2 : 0) | (track_role ? 4 : 0));
    for (int b = 0; b < 6; ++b) key.zr[b] = z_rank[b];
    auto it = g_ft_cache.find(key);
    if (it != g_ft_cache.end()) return it->second;

    std::vector<uint32_t> keys;
    keys.reserve(1024);

    if (d1_collapse) {
        // Exact distinct pawn assignment on ranks 2..7 ONCE!
        // Note: on ep_kind==1 (wf), rank 5 (b=3) holds fixed 'W'; on ep_kind==2 (bf), rank 5 (b=3) holds fixed 'B'
        // and ranks 6,7 (b=4,5) are fixed empty (in f_fixed). Fixed EP pawns ARE included in col[] for has_opp & role,
        // NOT counted in unfixed (dw, db, dp1..dp4)!
        char col[6];
        auto rec = [&](auto&& self, int b, int len, int dw, int db, int p1, int p2, int p3, int p4) -> void {
            if (b == 6) {
                bool seenW = false, hasOpp = false;
                for (int i = 0; i < len; ++i) {
                    if (col[i] == 'W') seenW = true;
                    else if (seenW) { hasOpp = true; break; }
                }
                int role = track_role ? int(classify_col_idx(col, len)) : 0;
                uint32_t k = ((((((uint32_t(dw) * 7 + db) * 2 + (hasOpp ? 1 : 0)) * 5 + p1) * 5 + p2) * 9 + p3) * 7 + p4) * 7 + role;
                keys.push_back(k);
                return;
            }
            if (ep_kind == 1 && b == 3) {
                col[len] = 'W';
                self(self, b + 1, len + 1, dw, db, p1, p2, p3, p4);
                return;
            }
            if (ep_kind == 2 && b == 3) {
                col[len] = 'B';
                self(self, b + 1, len + 1, dw, db, p1, p2, p3, p4);
                return;
            }
            if ((f_fixed >> b) & 1) {
                self(self, b + 1, len, dw, db, p1, p2, p3, p4);
                return;
            }
            self(self, b + 1, len, dw, db, p1, p2, p3, p4);
            int z = z_rank[b];
            int np1 = p1 + (z == 1), np2 = p2 + (z == 2), np3 = p3 + (z == 3), np4 = p4 + (z == 4);
            if (!((f_nowp >> b) & 1)) {
                col[len] = 'W';
                self(self, b + 1, len + 1, dw + 1, db, np1, np2, np3, np4);
            }
            col[len] = 'B';
            self(self, b + 1, len + 1, dw, db + 1, np1, np2, np3, np4);
        };
        rec(rec, 0, 0, 0, 0, 0, 0, 0, 0);
    } else {
        // Exact Tromp urposition pair enumeration (reproduces C16 and 033 digit-for-digit!)
        static const std::vector<EpOpt> norm_o = get_normal_opts();
        static const std::vector<EpOpt> wf_h = get_ep_wf_opts(true), wf_c = get_ep_wf_opts(false);
        static const std::vector<EpOpt> bf_h = get_ep_bf_opts(true), bf_c = get_ep_bf_opts(false);
        const auto& opts = (ep_kind == 1) ? (is_head ? wf_h : wf_c)
                         : (ep_kind == 2) ? (is_head ? bf_h : bf_c)
                                          : norm_o;
        for (const auto& opt : opts) {
            if (opt.w_mask & (f_fixed | f_nowp)) continue;
            if (opt.b_mask & f_fixed) continue;
            uint8_t free_r[6]; int nfree = 0;
            uint8_t uos = opt.w_mask | opt.b_mask | opt.s_mask | f_fixed;
            for (int b = 0; b < 6; ++b) if (!(uos & (1u << b))) free_r[nfree++] = uint8_t(b);
            int bdw = 0, bdb = 0, bp[6]{};
            for (int b = 0; b < 6; ++b) {
                if (opt.w_mask & (1u << b)) { bdw++; bp[z_rank[b]]++; }
                else if (opt.b_mask & (1u << b)) { bdb++; bp[z_rank[b]]++; }
            }
            auto rec = [&](auto&& self, int idx, int dw, int db, int p1, int p2, int p3, int p4) -> void {
                if (idx == nfree) {
                    uint32_t k = ((((((uint32_t(dw) * 7 + db) * 2 + opt.dop) * 5 + p1) * 5 + p2) * 9 + p3) * 7 + p4) * 7;
                    keys.push_back(k);
                    return;
                }
                int b = free_r[idx], z = z_rank[b];
                self(self, idx + 1, dw, db, p1, p2, p3, p4);
                int np1 = p1 + (z == 1), np2 = p2 + (z == 2), np3 = p3 + (z == 3), np4 = p4 + (z == 4);
                if (!((f_nowp >> b) & 1)) self(self, idx + 1, dw + 1, db, np1, np2, np3, np4);
                self(self, idx + 1, dw, db + 1, np1, np2, np3, np4);
            };
            rec(rec, 0, bdw, bdb, bp[1], bp[2], bp[3], bp[4]);
        }
    }

    std::sort(keys.begin(), keys.end());
    std::vector<FileTrans> out;
    for (size_t i = 0, n = keys.size(); i < n;) {
        uint32_t k0 = keys[i];
        size_t j = i + 1;
        while (j < n && keys[j] == k0) ++j;
        uint32_t k = k0;
        uint8_t role = uint8_t(k % 7); k /= 7;
        uint8_t dp4 = uint8_t(k % 7); k /= 7;
        uint8_t dp3 = uint8_t(k % 9); k /= 9;
        uint8_t dp2 = uint8_t(k % 5); k /= 5;
        uint8_t dp1 = uint8_t(k % 5); k /= 5;
        uint8_t dop = uint8_t(k % 2); k /= 2;
        uint8_t db = uint8_t(k % 7); k /= 7;
        uint8_t dw = uint8_t(k);
        out.push_back({dop, dw, db, dp1, dp2, dp3, dp4, role, uint32_t(j - i)});
        i = j;
    }
    return g_ft_cache.emplace(key, std::move(out)).first->second;
}

// ============================================================================
// Mode BC Fast Table (no s_k needed!)
// ============================================================================
struct TableBC {
    std::vector<u256> data;
    static inline size_t idx(int opp, int wp, int bp, int fl) {
        return (((size_t(opp) * 9 + wp) * 9 + bp) * 33) + fl;
    }
    TableBC() : data(9 * 9 * 9 * 33) {}
};

static void build_table_bc(int fixwr, int fixbr, int fixp, bool d1_collapse, TableBC& tab) {
    std::fill(tab.data.begin(), tab.data.end(), u256());
    int fixwk = (fixwr > 0) ? 1 : 0;
    int fixbk = (fixbr > 0) ? 1 : 0;
    int kW = 1 - fixwk, kB = 1 - fixbk;
    int np = 8 - fixp;
    int n_fixed = fixwk + fixwr + fixbk + fixbr + 4 * fixp;
    int C0 = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr;

    // White collapsed (aW, bWc, bWo, S_W) -> weight
    struct WNoZ { int aW, bWc, bWo, S_W; __uint128_t w; };
    struct BNoZ { int aB, bBc, bBo; std::array<__uint128_t, 65> beta; };
    std::array<std::vector<WNoZ>, 9> W;
    std::array<std::vector<BNoZ>, 9> B;
    {
        int ur = 2 - fixwr;
        std::array<std::map<std::tuple<int, int, int, int>, __uint128_t>, 9> agg;
        for (int q = 0; q <= 1 + np; ++q) {
            int pq = std::max(q - 1, 0);
            for (int r = 0; r <= ur + np; ++r) {
                int pr = pq + std::max(r - ur, 0); if (pr > np) break;
                for (int bc = 0; bc <= 1 + np; ++bc) {
                    int pbc = pr + std::max(bc - 1, 0); if (pbc > np) break;
                    for (int bo = 0; bo <= 1 + np; ++bo) {
                        int pbo = pbc + std::max(bo - 1, 0); if (pbo > np) break;
                        for (int n = 0; n <= 2 + np; ++n) {
                            int proms = pbo + std::max(n - 2, 0); if (proms > np) break;
                            int S_W = kW + q + r + n, wpcs = S_W + bc + bo, aW = proms + wpcs;
                            uint64_t mult = FAC[S_W] / (FAC[kW] * FAC[q] * FAC[r] * FAC[n]);
                            for (int wp = 0; wp <= np - proms; ++wp)
                                agg[wp][std::make_tuple(aW, bc, bo, S_W)] =
                                    safe_add_u128(agg[wp][std::make_tuple(aW, bc, bo, S_W)], mult);
                        }
                    }
                }
            }
        }
        for (int wp = 0; wp <= np; ++wp)
            for (const auto& kv : agg[wp]) {
                WNoZ x; std::tie(x.aW, x.bWc, x.bWo, x.S_W) = kv.first; x.w = kv.second;
                W[wp].push_back(x);
            }
    }
    {
        int ur = 2 - fixbr;
        std::array<std::map<std::tuple<int, int, int>, std::map<int, __uint128_t>>, 9> agg;
        for (int q = 0; q <= 1 + np; ++q) {
            int pq = std::max(q - 1, 0);
            for (int r = 0; r <= ur + np; ++r) {
                int pr = pq + std::max(r - ur, 0); if (pr > np) break;
                for (int bc = 0; bc <= 1 + np; ++bc) {
                    int pbc = pr + std::max(bc - 1, 0); if (pbc > np) break;
                    for (int bo = 0; bo <= 1 + np; ++bo) {
                        int pbo = pbc + std::max(bo - 1, 0); if (pbo > np) break;
                        for (int n = 0; n <= 2 + np; ++n) {
                            int proms = pbo + std::max(n - 2, 0); if (proms > np) break;
                            int OB = kB + q + r + n, bpcs = OB + bc + bo, aB = proms + bpcs;
                            uint64_t tr = FAC[OB] / (FAC[kB] * FAC[q] * FAC[r] * FAC[n]);
                            for (int bp = 0; bp <= np - proms; ++bp) {
                                auto& mp = agg[bp][std::make_tuple(aB, bc, bo)];
                                mp[OB] = safe_add_u128(mp[OB], tr);
                            }
                        }
                    }
                }
            }
        }
        for (int bp = 0; bp <= np; ++bp)
            for (const auto& kv : agg[bp]) {
                BNoZ x; std::tie(x.aB, x.bBc, x.bBo) = kv.first; x.beta.fill(0);
                for (int RB = 0; RB <= 64; ++RB) {
                    __uint128_t s = 0;
                    for (const auto& okv : kv.second)
                        if (okv.first <= RB) s = safe_add_u128(s, safe_mul_u128(okv.second, BINOM[RB][okv.first]));
                    x.beta[RB] = s;
                }
                B[bp].push_back(x);
            }
    }

    for (int wp = 0; wp <= np; ++wp) {
        for (int bp = 0; bp <= np; ++bp) {
            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0 - wp - 2 * bp;
            int Kb = np + C0 - 2 * wp - bp;
            std::vector<u256> coeff(9 * 19 * 19);
            auto cidx = [](int o, int bc, int bo) { return (o * 19 + bc) * 19 + bo; };

            for (const auto& w : W[wp]) {
                for (const auto& b : B[bp]) {
                    int a = w.aW + b.aB;
                    if (Kw - a < 0 || Kb - a < 0) continue;
                    int opp = std::max(0, fixp + wp - (Kw - a));
                    if (opp > wp + fixp || opp > bp + fixp) continue;
                    int Bc = w.bWc + b.bBc, Bo = w.bWo + b.bBo, Btot = Bc + Bo;
                    int RB = F - Btot - w.S_W;
                    if (RB < 0 || F - Btot < w.S_W) continue;
                    __uint128_t bv = b.beta[RB];
                    if (bv == 0) continue;
                    u256 term(w.w);
                    term = term.mul_u64(BINOM[Bc][w.bWc]);
                    term = term.mul_u64(BINOM[Bo][w.bWo]);
                    term = term.mul_u64(BINOM[F - Btot][w.S_W]);
                    term = term.mul_u128(bv);
                    coeff[cidx(opp, Bc, Bo)] += term;
                }
            }
            int max_o = std::min(8, std::min(wp + fixp, bp + fixp));
            for (int opp = 0; opp <= max_o; ++opp) {
                int fl_min = std::max(0, F - 32), fl_max = std::min(32, F);
                for (int fl = fl_min; fl <= fl_max; ++fl) {
                    int fd = F - fl;
                    u256 acc;
                    for (int Bc = 0; Bc <= std::min(18, fl); ++Bc) {
                        uint64_t cfl = BINOM[fl][Bc];
                        for (int Bo = 0; Bo <= std::min(18, fd); ++Bo) {
                            const u256& cv = coeff[cidx(opp, Bc, Bo)];
                            if (!cv.is_zero()) acc.add_mul_u64(cv, safe_mul_u64(cfl, BINOM[fd][Bo]));
                        }
                    }
                    tab.data[TableBC::idx(opp, wp, bp, fl)] = acc;
                }
            }
            if (d1_collapse) {
                for (int O = 1; O <= max_o; ++O)
                    for (int fl = 0; fl <= 32; ++fl)
                        tab.data[TableBC::idx(O, wp, bp, fl)] += tab.data[TableBC::idx(O - 1, wp, bp, fl)];
            }
        }
    }
}

// ============================================================================
// Exact 5-Zone & Combined-Ray Placement Table CompactV5 (supports any subcase + (ko, kd) + caps)
// ============================================================================
struct QrnKernelW {
    int kW = 1;
    std::vector<std::tuple<int, int, int, uint64_t>> qrn;
    std::array<bool, 65> built{};
    std::array<std::array<__uint128_t, 225>, 65> H;

    const std::array<__uint128_t, 225>& get_H(int F_B) {
        if (built[F_B]) return H[F_B];
        built[F_B] = true;
        auto& out = H[F_B];
        out.fill(0);
        int max_qW = 0;
        uint16_t qr_mask[11]{};
        uint16_t q_mask = 0;
        for (const auto& t : qrn) {
            int qW = std::get<0>(t), rW = std::get<1>(t);
            max_qW = std::max(max_qW, qW);
            qr_mask[qW] |= uint16_t(1u << rW);
            q_mask |= uint16_t(1u << qW);
        }
        static __uint128_t T1[11][11][9], T1b[11][9][11], T2[11][5][9], T3[5][9][12];
        for (int q = 0; q <= max_qW; ++q) {
            uint16_t rm = qr_mask[q];
            while (rm) { int r = __builtin_ctz(rm); rm &= rm - 1; for (int m = 0; m <= 8; ++m) T1[q][r][m] = 0; }
        }
        for (const auto& t : qrn) {
            int qW = std::get<0>(t), rW = std::get<1>(t), nW = std::get<2>(t);
            uint64_t mult = std::get<3>(t);
            int base_MN = F_B - (kW + qW + rW), m_max = std::min(8, base_MN - nW);
            for (int m = 0; m <= m_max; ++m)
                T1[qW][rW][m] = safe_add_u128(T1[qW][rW][m], safe_mul_u128(BINOM[base_MN - m][nW], mult));
        }
        for (int qW = 0; qW <= max_qW; ++qW) {
            if (!(q_mask & (1u << qW))) continue;
            int q_max_rW = 31 - __builtin_clz(qr_mask[qW]);
            for (int m3p = 0; m3p <= 8; ++m3p) {
                for (int ur = 0; ur <= q_max_rW; ++ur) T1b[qW][m3p][ur] = 0;
                uint16_t rm = qr_mask[qW];
                while (rm) {
                    int rW = __builtin_ctz(rm); rm &= rm - 1;
                    for (int r3 = 0; r3 <= std::min(m3p, rW); ++r3) {
                        __uint128_t v = T1[qW][rW][m3p - r3];
                        if (v) T1b[qW][m3p][rW - r3] = safe_add_u128(T1b[qW][m3p][rW - r3], safe_mul_u128(v, BINOM[m3p][r3]));
                    }
                }
            }
            int kq = kW + qW;
            for (int m1 = 0; m1 <= 4; ++m1)
                for (int m3p = 0; m3p <= 8; ++m3p) {
                    int pr = F_B - m1 - m3p - kq;
                    __uint128_t acc = 0;
                    if (pr >= 0) {
                        int ur_hi = std::min(q_max_rW, pr);
                        for (int ur = 0; ur <= ur_hi; ++ur)
                            if (T1b[qW][m3p][ur]) acc = safe_add_u128(acc, safe_mul_u128(T1b[qW][m3p][ur], BINOM[pr][ur]));
                    }
                    T2[qW][m1][m3p] = acc;
                }
        }
        int max_u = kW + max_qW;
        for (int m1 = 0; m1 <= 4; ++m1)
            for (int m3 = 0; m3 <= 8; ++m3) {
                for (int u = 0; u <= max_u; ++u) T3[m1][m3][u] = 0;
                uint16_t qm = q_mask;
                while (qm) {
                    int qW = __builtin_ctz(qm); qm &= qm - 1;
                    int kq = kW + qW;
                    uint64_t ckq = BINOM[kq][kW];
                    for (int t3 = 0; t3 <= std::min(m3, kq); ++t3) {
                        __uint128_t v = T2[qW][m1][m3 - t3];
                        if (v) T3[m1][m3][kq - t3] = safe_add_u128(T3[m1][m3][kq - t3], safe_mul_u128(v, safe_mul_u64(ckq, BINOM[m3][t3])));
                    }
                }
                for (int m2 = 0; m2 <= 4; ++m2) {
                    int U = F_B - m1 - m2 - m3;
                    __uint128_t acc = 0;
                    if (U >= 0) {
                        int u_hi = std::min(max_u, U);
                        for (int u = 0; u <= u_hi; ++u)
                            if (T3[m1][m3][u]) acc = safe_add_u128(acc, safe_mul_u128(T3[m1][m3][u], BINOM[U][u]));
                    }
                    out[(m1 * 5 + m2) * 9 + m3] = acc;
                }
            }
        return out;
    }
};

static std::vector<QrnKernelW> g_qrn_kernels;
static std::map<std::pair<int, std::vector<std::tuple<int, int, int, uint64_t>>>, int> g_qrn_id_map;

static int get_qrn_id(int kW, std::vector<std::tuple<int, int, int, uint64_t>> qrn) {
    std::sort(qrn.begin(), qrn.end());
    std::vector<std::tuple<int, int, int, uint64_t>> m;
    for (const auto& t : qrn) {
        if (!m.empty() && std::get<0>(m.back()) == std::get<0>(t) &&
            std::get<1>(m.back()) == std::get<1>(t) && std::get<2>(m.back()) == std::get<2>(t)) {
            std::get<3>(m.back()) = safe_add_u64(std::get<3>(m.back()), std::get<3>(t));
        } else {
            m.push_back(t);
        }
    }
    auto key = std::make_pair(kW, m);
    auto it = g_qrn_id_map.find(key);
    if (it != g_qrn_id_map.end()) return it->second;
    int id = int(g_qrn_kernels.size());
    g_qrn_id_map.emplace(std::move(key), id);
    g_qrn_kernels.emplace_back();
    g_qrn_kernels.back().kW = kW;
    g_qrn_kernels.back().qrn = std::move(m);
    return id;
}

struct CompactV5 {
    int d1 = 5, d2 = 5, d3 = 9, d4 = 33;
    size_t slice = 0;
    std::array<int, 729> slot_of;
    std::vector<u256> data;
    inline size_t z_idx(int z1, int z2, int z3, int z4) const {
        return (((size_t(z1) * d2 + z2) * d3 + z3) * d4) + z4;
    }
};

struct V5Scratch {
    std::vector<u256> H2, A1, A2;
    u256 H[5][5][9];
    V5Scratch() : H2(19 * 5 * 9 * 5 * 19), A1(5 * 9 * 19 * 5 * 19), A2(5 * 5 * 9 * 19 * 19) {}
};
static V5Scratch g_v5s;

struct BlackCol { int a_B, bBc, bBo; std::array<__uint128_t, 65> beta; };
struct WGrp { int a_W, bWc, bWo, S_W, qid; };

static std::map<std::tuple<int, int, int>, std::array<std::vector<BlackCol>, 9>> g_B_cache;
static const std::array<std::vector<BlackCol>, 9>& get_B_armies(int fixbr, int fixp, int bM_filter) {
    auto key = std::make_tuple(fixbr, fixp, bM_filter);
    auto it = g_B_cache.find(key);
    if (it != g_B_cache.end()) return it->second;
    auto& res = g_B_cache[key];
    int ur = 2 - fixbr, np = 8 - fixp;
    std::array<std::map<std::tuple<int, int, int>, std::map<int, __uint128_t>>, 9> agg;
    for (int q = 0; q <= 1 + np; ++q) {
        int pq = std::max(q - 1, 0);
        for (int r = 0; r <= ur + np; ++r) {
            int pr = pq + std::max(r - ur, 0); if (pr > np) break;
            for (int bc = 0; bc <= 1 + np; ++bc) {
                int pbc = pr + std::max(bc - 1, 0); if (pbc > np) break;
                for (int bo = 0; bo <= 1 + np; ++bo) {
                    int pbo = pbc + std::max(bo - 1, 0); if (pbo > np) break;
                    for (int n = 0; n <= 2 + np; ++n) {
                        int proms = pbo + std::max(n - 2, 0); if (proms > np) break;
                        int OB = q + r + n, bpcs_nok = OB + bc + bo, aB = proms + bpcs_nok;
                        uint64_t tr = FAC[OB] / (FAC[q] * FAC[r] * FAC[n]);
                        for (int bp = 0; bp <= np - proms; ++bp) {
                            int bM = 16 - (1 + fixbr + fixp + bp + bpcs_nok);
                            if (bM_filter >= 0 && bM != bM_filter) continue;
                            auto& mp = agg[bp][std::make_tuple(aB, bc, bo)];
                            mp[OB] = safe_add_u128(mp[OB], tr);
                        }
                    }
                }
            }
        }
    }
    for (int bp = 0; bp <= np; ++bp)
        for (const auto& kv : agg[bp]) {
            BlackCol b; std::tie(b.a_B, b.bBc, b.bBo) = kv.first; b.beta.fill(0);
            for (int RB = 0; RB <= 64; ++RB) {
                __uint128_t s = 0;
                for (const auto& okv : kv.second)
                    if (okv.first <= RB) s = safe_add_u128(s, safe_mul_u128(okv.second, BINOM[RB][okv.first]));
                b.beta[RB] = s;
            }
            res[bp].push_back(b);
        }
    return res;
}

static std::map<std::tuple<int, int, int, int, int>, std::array<std::vector<WGrp>, 9>> g_W_cache;
static const std::array<std::vector<WGrp>, 9>& get_W_armies(int fixwr, int fixp, int ko, int kd, int wM_filter) {
    auto key = std::make_tuple(fixwr, fixp, ko, kd, wM_filter);
    auto it = g_W_cache.find(key);
    if (it != g_W_cache.end()) return it->second;
    auto& res = g_W_cache[key];
    int ur = 2 - fixwr, fixwk = (fixwr > 0) ? 1 : 0, kW = 1 - fixwk, np = 8 - fixp;
    std::array<std::map<std::tuple<int, int, int, int>, std::vector<std::tuple<int, int, int, uint64_t>>>, 9> wg_map;
    for (int q = 0; q <= 1 + np; ++q) {
        int pq = std::max(q - 1, 0);
        for (int r = 0; r <= ur + np; ++r) {
            int pr = pq + std::max(r - ur, 0); if (pr > np) break;
            for (int bc = 0; bc <= 1 + np; ++bc) {
                int pbc = pr + std::max(bc - 1, 0); if (pbc > np) break;
                for (int bo = 0; bo <= 1 + np; ++bo) {
                    int pbo = pbc + std::max(bo - 1, 0); if (pbo > np) break;
                    for (int n = 0; n <= 2 + np; ++n) {
                        int proms = pbo + std::max(n - 2, 0); if (proms > np) break;
                        int wpcs_tot = kW + q + r + bc + bo + n, aW = proms + wpcs_tot;
                        for (int a = 0; a <= ko; ++a) {
                            int dr = ko - a; if (dr > r) continue;
                            for (int b = 0; b <= kd; ++b) {
                                int dq = a + b, dbc = kd - b;
                                if (dq > q || dbc > bc) continue;
                                uint64_t mult = safe_mul_u64(BINOM[ko][a], BINOM[kd][b]);
                                int qW = q - dq, rW = r - dr, bWc = bc - dbc, S_W = kW + qW + rW + n;
                                for (int wp = 0; wp <= np - proms; ++wp) {
                                    int wM = 16 - (fixwk + fixwr + fixp + wp + wpcs_tot);
                                    if (wM_filter >= 0 && wM != wM_filter) continue;
                                    wg_map[wp][std::make_tuple(aW, bWc, bo, S_W)].emplace_back(qW, rW, n, mult);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    for (int wp = 0; wp <= np; ++wp) {
        for (auto& kv : wg_map[wp]) {
            WGrp g; std::tie(g.a_W, g.bWc, g.bWo, g.S_W) = kv.first;
            g.qid = get_qrn_id(kW, std::move(kv.second));
            res[wp].push_back(g);
        }
        std::sort(res[wp].begin(), res[wp].end(),
                  [](const WGrp& a, const WGrp& b) { return a.qid < b.qid; });
    }
    return res;
}

static void clear_qrn_w_caches() {
    g_qrn_kernels.clear();
    g_qrn_id_map.clear();
    g_W_cache.clear();
}

static void build_compact_v5(int fixwr, int fixbr, int fixp, int ko, int kd, int n_fixed,
                             int caps_filter, bool d1_collapse, CompactV5& tab) {
    const int base_z1 = (fixbr > 0) ? 3 : 4;
    const int base_z2 = (fixbr > 0) ? 2 : 4;
    const int cap_z1 = std::max(0, std::min(base_z1, 4 - ko));
    const int cap_z2 = std::max(0, std::min(base_z2, 4 - kd));
    const int cap_z3 = (fixbr > 0) ? 4 : 8;
    const int fixwk = (fixwr > 0) ? 1 : 0;
    const int np = 8 - fixp;
    const int C0_nok = 31 - 2 * fixp - fixwk - fixwr - fixbr;

    tab.d1 = cap_z1 + 1;
    tab.d2 = cap_z2 + 1;
    tab.d3 = cap_z3 + 1;
    tab.d4 = 33;
    tab.slice = size_t(tab.d1) * tab.d2 * tab.d3 * tab.d4;
    tab.slot_of.fill(-1);
    tab.data.clear();

    const int min_opp_lb = (caps_filter >= 0) ? std::max(0, 8 - 2 * caps_filter) : 0;
    int nslots = 0;
    for (int opp = min_opp_lb; opp <= 8; ++opp)
        for (int wp = 0; wp <= np; ++wp) {
            if (opp > wp + fixp) continue;
            for (int bp = 0; bp <= np; ++bp) {
                if (opp > bp + fixp) continue;
                tab.slot_of[(opp * 9 + wp) * 9 + bp] = nslots++;
            }
        }
    tab.data.assign(size_t(nslots) * tab.slice, u256());
    if (nslots == 0) return;

    auto h2_idx = [](int bo, int m1, int m3, int z2, int k4) -> size_t {
        return (((size_t(bo) * 5 + m1) * 9 + m3) * 5 + z2) * 19 + k4;
    };
    auto a1_idx = [](int z1, int m3, int b1, int z2, int k4) -> size_t {
        return (((size_t(z1) * 9 + m3) * 19 + b1) * 5 + z2) * 19 + k4;
    };
    auto a2_idx = [](int z1, int z2, int z3, int k4, int k5) -> size_t {
        return (((size_t(z1) * 5 + z2) * 9 + z3) * 19 + k4) * 19 + k5;
    };
    auto& H2 = g_v5s.H2; auto& A1 = g_v5s.A1; auto& A2 = g_v5s.A2;

    std::array<std::vector<std::vector<std::pair<int, __uint128_t>>>, 9> M_grp_flat;
    std::array<std::vector<uint32_t>, 9> M_active_bkeys;
    for (int o = 0; o < 9; ++o) { M_grp_flat[o].resize(1900); M_active_bkeys[o].reserve(512); }

    std::vector<std::pair<int, int>> wb_pairs;
    if (caps_filter < 0) wb_pairs.push_back({-1, -1});
    else for (int wM = 0; wM <= caps_filter; ++wM) wb_pairs.push_back({wM, caps_filter - wM});
    const bool single_wb = (wb_pairs.size() == 1);

    for (int wp = 0; wp <= np; ++wp) {
        for (int bp = 0; bp <= np; ++bp) {
            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0_nok - wp - 2 * bp;
            int Kb = np + C0_nok - 2 * wp - bp;
            for (int o = 0; o < 9; ++o) M_active_bkeys[o].clear();

            for (auto wb : wb_pairs) {
                const auto& Wv = get_W_armies(fixwr, fixp, ko, kd, wb.first)[wp];
                const auto& Bv = get_B_armies(fixbr, fixp, wb.second)[bp];
                if (Wv.empty() || Bv.empty()) continue;
                for (const auto& g : Wv) {
                    const int g_qid = g.qid;
                    for (const auto& b : Bv) {
                        int a = g.a_W + b.a_B;
                        if (Kw - a < 0 || Kb - a < 0) continue;
                        int opp = std::max(0, fixp + wp - (Kw - a));
                        if (opp > wp + fixp || opp > bp + fixp) continue;
                        HARD_CHECK(opp >= min_opp_lb, "Lemma 3.4 minopp >= 8 - 2*caps check");
                        int Bopp = g.bWo + b.bBo, Btot = g.bWc + b.bBc + Bopp;
                        int RB = F - Btot - g.S_W;
                        if (RB < 0) continue;
                        __uint128_t bv = b.beta[RB];
                        if (bv == 0) continue;
                        __uint128_t val = safe_mul_u128(bv, BINOM[Bopp][g.bWo]);
                        uint32_t bkey = uint32_t((g.bWc * 10 + b.bBc) * 19 + Bopp);
                        auto& vec = M_grp_flat[opp][bkey];
                        if (vec.empty()) {
                            M_active_bkeys[opp].push_back(bkey);
                            vec.emplace_back(g_qid, val);
                        } else if (vec.back().first == g_qid) {
                            vec.back().second = safe_add_u128(vec.back().second, val);
                        } else if (single_wb) {
                            vec.emplace_back(g_qid, val);
                        } else {
                            bool merged = false;
                            for (auto& kvq : vec) {
                                if (kvq.first == g_qid) {
                                    kvq.second = safe_add_u128(kvq.second, val);
                                    merged = true;
                                    break;
                                }
                            }
                            if (!merged) vec.emplace_back(g_qid, val);
                        }
                    }
                }
            }

            for (int opp = min_opp_lb; opp <= 8; ++opp) {
                if (M_active_bkeys[opp].empty()) continue;
                int slot = tab.slot_of[(opp * 9 + wp) * 9 + bp];
                HARD_CHECK(slot >= 0, "invalid slot in build_compact_v5");
                int max_Bopp = 0, max_k4 = 0, max_Btot = 0;
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    int Bopp = int(bkey % 19), rem = int(bkey / 19);
                    int bBc = rem % 10, bWc = rem / 10;
                    max_Bopp = std::max(max_Bopp, Bopp);
                    max_k4 = std::max(max_k4, bWc + bBc);
                    max_Btot = std::max(max_Btot, bWc + bBc + Bopp);
                }
                for (int bo = 0; bo <= max_Bopp; ++bo) {
                    int k4_lim = std::min(max_k4, max_Btot - bo);
                    for (int m1 = 0; m1 <= cap_z1; ++m1)
                        for (int m3 = 0; m3 <= cap_z3; ++m3)
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4)
                                    H2[h2_idx(bo, m1, m3, z2, k4)] = u256();
                }
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    auto& gvec = M_grp_flat[opp][bkey];
                    int Bopp = int(bkey % 19), rem = int(bkey / 19);
                    int bBc = rem % 10, bWc = rem / 10, Btot = bWc + bBc + Bopp, F_B = F - Btot;
                    if (F_B < 0) { gvec.clear(); continue; }
                    for (int m1 = 0; m1 <= cap_z1; ++m1)
                        for (int m2 = 0; m2 <= cap_z2; ++m2)
                            for (int m3 = 0; m3 <= cap_z3; ++m3) g_v5s.H[m1][m2][m3] = u256();
                    for (const auto& qv : gvec) {
                        const auto& hker = g_qrn_kernels[qv.first].get_H(F_B);
                        const __uint128_t mval = qv.second;
                        for (int m1 = 0; m1 <= cap_z1; ++m1)
                            for (int m2 = 0; m2 <= cap_z2; ++m2) {
                                int bi = (m1 * 5 + m2) * 9;
                                for (int m3 = 0; m3 <= cap_z3; ++m3)
                                    if (hker[bi + m3]) g_v5s.H[m1][m2][m3].add_mul_u128_u128(mval, hker[bi + m3]);
                            }
                    }
                    gvec.clear();
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int d2 = 0; d2 <= std::min(z2, bBc); ++d2) {
                            int m2 = z2 - d2, k4 = bWc + bBc - d2;
                            uint64_t mult = safe_mul_u64(BINOM[z2][d2], BINOM[k4][bWc]);
                            for (int m1 = 0; m1 <= cap_z1; ++m1)
                                for (int m3 = 0; m3 <= cap_z3; ++m3)
                                    if (!g_v5s.H[m1][m2][m3].is_zero())
                                        H2[h2_idx(Bopp, m1, m3, z2, k4)].add_mul_u64(g_v5s.H[m1][m2][m3], mult);
                        }
                }
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int m3 = 0; m3 <= cap_z3; ++m3)
                        for (int B1 = 0; B1 <= max_Bopp; ++B1) {
                            int k4_lim = std::min(max_k4, max_Btot - B1);
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4) A1[a1_idx(z1, m3, B1, z2, k4)] = u256();
                        }
                for (int bo = 0; bo <= max_Bopp; ++bo) {
                    int k4_lim = std::min(max_k4, max_Btot - bo);
                    for (int m1 = 0; m1 <= cap_z1; ++m1) {
                        int d1_max = std::min(cap_z1 - m1, bo);
                        for (int m3 = 0; m3 <= cap_z3; ++m3)
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4) {
                                    const u256& v = H2[h2_idx(bo, m1, m3, z2, k4)];
                                    if (v.is_zero()) continue;
                                    for (int d1 = 0; d1 <= d1_max; ++d1)
                                        A1[a1_idx(m1 + d1, m3, bo - d1, z2, k4)].add_mul_u64(v, BINOM[m1 + d1][d1]);
                                }
                    }
                }
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int z3 = 0; z3 <= cap_z3; ++z3)
                            for (int k4 = 0; k4 <= max_k4; ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                for (int k5 = 0; k5 <= k5_lim; ++k5) A2[a2_idx(z1, z2, z3, k4, k5)] = u256();
                            }
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int m3 = 0; m3 <= cap_z3; ++m3)
                        for (int B1 = 0; B1 <= max_Bopp; ++B1) {
                            int d3_max = std::min(cap_z3 - m3, B1);
                            int k4_lim = std::min(max_k4, max_Btot - B1);
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4) {
                                    const u256& v = A1[a1_idx(z1, m3, B1, z2, k4)];
                                    if (v.is_zero()) continue;
                                    for (int d3 = 0; d3 <= d3_max; ++d3)
                                        A2[a2_idx(z1, z2, m3 + d3, k4, B1 - d3)].add_mul_u64(v, BINOM[m3 + d3][d3]);
                                }
                        }
                u256* dst = &tab.data[size_t(slot) * tab.slice];
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int z3 = 0; z3 <= cap_z3; ++z3) {
                            int z4_min = std::max(0, F - z2 - 32), z4_max = std::min(32 - z2, F - z1 - z2 - z3);
                            if (z4_min > z4_max) continue;
                            for (int k4 = 0; k4 <= std::min(max_k4, z4_max); ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                int nz_k5[19], n_nz = 0;
                                for (int k5 = 0; k5 <= k5_lim; ++k5)
                                    if (!A2[a2_idx(z1, z2, z3, k4, k5)].is_zero()) nz_k5[n_nz++] = k5;
                                if (!n_nz) continue;
                                for (int z4 = std::max(z4_min, k4); z4 <= z4_max; ++z4) {
                                    int z5 = F - z1 - z2 - z3 - z4;
                                    u256 inner;
                                    for (int ii = 0; ii < n_nz; ++ii) {
                                        int k5 = nz_k5[ii];
                                        if (k5 > z5) break;
                                        inner.add_mul_u64(A2[a2_idx(z1, z2, z3, k4, k5)], BINOM[z5][k5]);
                                    }
                                    if (!inner.is_zero()) dst[tab.z_idx(z1, z2, z3, z4)].add_mul_u64(inner, BINOM[z4][k4]);
                                }
                            }
                        }
            }
            if (d1_collapse) {
                int max_o = std::min(8, std::min(wp + fixp, bp + fixp));
                for (int O = min_opp_lb + 1; O <= max_o; ++O) {
                    int sp = tab.slot_of[((O - 1) * 9 + wp) * 9 + bp];
                    int sc = tab.slot_of[(O * 9 + wp) * 9 + bp];
                    if (sp < 0 || sc < 0) continue;
                    u256* dst = &tab.data[size_t(sc) * tab.slice];
                    const u256* src = &tab.data[size_t(sp) * tab.slice];
                    for (size_t i = 0; i < tab.slice; ++i) dst[i] += src[i];
                }
            }
        }
    }
}

// ============================================================================
// Geometry Setup & 8-File Pawn DP (local / local_modea)
// ============================================================================
struct GeomSetup {
    int sk = 0;
    uint64_t fixed_mask = 0;
    uint64_t no_wpawn_mask = 0;
    uint8_t zone_of_sq[64]{};
    int z0[6]{};
    int n_fixed = 0;
    bool valid = true;
};

static GeomSetup make_local_geom(const CastSpec& wc, const CastSpec& bc, int fixp,
                                 const EpBranch& ep, int sk) {
    GeomSetup g;
    g.sk = sk;
    int fk = file_of(sk), rk = rank_of(sk);
    bool ck = is_light(sk);

    uint64_t cast_mask = 0;
    for (int s : wc.sqs) cast_mask |= 1ULL << s;
    for (int s : bc.sqs) cast_mask |= 1ULL << s;

    uint64_t ep_mask = 0;
    if (fixp == 1) {
        ep_mask |= (1ULL << sq_of(ep.wf, 5)) | (1ULL << sq_of(ep.bf, 5)) |
                   (1ULL << sq_of(ep.bf, 6)) | (1ULL << sq_of(ep.bf, 7));
    }

    if (bc.fixr > 0) {
        if (sk != sq_of(4, 8)) { g.valid = false; return g; }
    } else if (((cast_mask | ep_mask) >> sk) & 1ULL) {
        g.valid = false; return g;
    }

    if (wc.fixr > 0 && std::abs(fk - 4) <= 1 && std::abs(rk - 1) <= 1) { g.valid = false; return g; }
    if ((wc.name == "K" || wc.name == "KQ") && std::abs(fk - 7) + std::abs(rk - 1) == 1) { g.valid = false; return g; }
    if ((wc.name == "Q" || wc.name == "KQ") && std::abs(fk - 0) + std::abs(rk - 1) == 1) { g.valid = false; return g; }
    if (fixp == 1 && rk == 6 && std::abs(fk - ep.wf) == 1) { g.valid = false; return g; }

    g.fixed_mask = cast_mask | ep_mask | (1ULL << sk);
    g.n_fixed = __builtin_popcountll(g.fixed_mask);
    g.no_wpawn_mask = (fixp == 1) ? ep.extra_no_wpawn : 0ULL;
    if (rk >= 3) {
        if (fk > 0) g.no_wpawn_mask |= 1ULL << sq_of(fk - 1, rk - 1);
        if (fk < 7) g.no_wpawn_mask |= 1ULL << sq_of(fk + 1, rk - 1);
    }

    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_mask >> s) & 1ULL) continue;
        int df = std::abs(file_of(s) - fk), dr = std::abs(rank_of(s) - rk);
        uint8_t z = (df + dr == 1) ? 1
                  : (df == 1 && dr == 1) ? 2
                  : ((df == 1 && dr == 2) || (df == 2 && dr == 1)) ? 3
                  : ((is_light(s) == ck) ? 4 : 5);
        g.zone_of_sq[s] = z;
        g.z0[z]++;
    }
    return g;
}

// Fast 8-file local pawn DP (no Mode A) -> dot directly with CompactV5
static u256 eval_local_geom(const GeomSetup& g, int fixp, const EpBranch& ep,
                            bool d1_collapse, bool is_head, const CompactV5& tab) {
    const int np = 8 - fixp;
    int max_z[5]{};
    uint8_t f_fixed[8]{}, f_nowp[8]{}, zr[8][6]{};
    int fscore[8]{};
    for (int f = 0; f < 8; ++f) {
        int h1 = 0, h2 = 0, h3 = 0;
        for (int b = 0; b < 6; ++b) {
            int sq = sq_of(f, b + 2);
            if ((g.fixed_mask >> sq) & 1ULL) f_fixed[f] |= uint8_t(1u << b);
            else {
                uint8_t z = g.zone_of_sq[sq];
                if (z >= 1 && z <= 4) max_z[z]++;
                if (z == 1) h1 = 1; else if (z == 2) h2 = 1; else if (z == 3) h3 = 1;
            }
            if ((g.no_wpawn_mask >> sq) & 1ULL) f_nowp[f] |= uint8_t(1u << b);
            zr[f][b] = g.zone_of_sq[sq];
        }
        fscore[f] = h2 * 1000 + h1 * 100 + h3 * 10 + f;
    }
    int order[8] = {0, 1, 2, 3, 4, 5, 6, 7};
    std::sort(order, order + 8, [&](int a, int b) { return fscore[a] < fscore[b]; });

    const int d_p1 = max_z[1] + 1, d_p2 = max_z[2] + 1, d_p3 = max_z[3] + 1;
    const int d_p4 = std::min(max_z[4], 2 * np) + 1;
    const int d_wp = np + 1, d_bp = np + 1;
    const uint32_t s_p4 = 1, s_p3 = s_p4 * d_p4, s_p2 = s_p3 * d_p3, s_p1 = s_p2 * d_p2;
    const uint32_t s_bp = s_p1 * d_p1, s_wp = s_bp * d_bp, s_opp = s_wp * d_wp;
    static std::vector<uint64_t> buf;
    if (buf.size() < 9 * s_opp) buf.assign(9 * s_opp, 0);

    struct St { uint32_t idx; uint8_t opp, wp, bp; uint64_t val; };
    static std::vector<St> cur;
    static std::vector<uint32_t> nact;
    static std::vector<uint8_t> nopp, nwp, nbp;
    cur.clear();
    cur.push_back({0u, 0, 0, 0, 1ULL});

    for (int step = 0; step < 8; ++step) {
        int f = order[step];
        int ek = (fixp == 1 && f == ep.wf) ? 1 : (fixp == 1 && f == ep.bf) ? 2 : 0;
        const auto& ft = get_file_trans(f_fixed[f], f_nowp[f], zr[f], ek, d1_collapse, is_head, false);
        struct FastT { uint8_t dw, db, dop; uint32_t d_idx, ways; };
        std::vector<FastT> tv;
        tv.reserve(ft.size());
        for (const auto& t : ft)
            tv.push_back({t.dw, t.db, t.dop,
                          t.dop * s_opp + t.dw * s_wp + t.db * s_bp + t.dp1 * s_p1 + t.dp2 * s_p2 + t.dp3 * s_p3 + t.dp4 * s_p4,
                          t.ways});
        nact.clear(); nopp.clear(); nwp.clear(); nbp.clear();
        for (const auto& st : cur) {
            int rw = np - st.wp, rb = np - st.bp;
            for (const auto& t : tv) {
                if (t.dw > rw) break;
                if (t.db > rb) continue;
                uint32_t nidx = st.idx + t.d_idx;
                uint64_t add = safe_mul_u64(st.val, t.ways);
                if (buf[nidx] == 0) {
                    nact.push_back(nidx);
                    nopp.push_back(uint8_t(st.opp + t.dop));
                    nwp.push_back(uint8_t(st.wp + t.dw));
                    nbp.push_back(uint8_t(st.bp + t.db));
                }
                buf[nidx] = safe_add_u64(buf[nidx], add);
            }
        }
        cur.clear();
        cur.reserve(nact.size());
        for (size_t i = 0; i < nact.size(); ++i) {
            uint32_t idx = nact[i];
            cur.push_back({idx, nopp[i], nwp[i], nbp[i], buf[idx]});
            buf[idx] = 0;
        }
    }

    u256 acc;
    for (const auto& st : cur) {
        int slot = tab.slot_of[(int(st.opp) * 9 + st.wp) * 9 + st.bp];
        if (slot < 0) continue;
        uint32_t rem = st.idx - (st.opp * s_opp + st.wp * s_wp + st.bp * s_bp);
        int p4 = int(rem % d_p4); rem /= d_p4;
        int p3 = int(rem % d_p3); rem /= d_p3;
        int p2 = int(rem % d_p2);
        int p1 = int(rem / d_p2);
        int z1 = g.z0[1] - p1, z2 = g.z0[2] - p2, z3 = g.z0[3] - p3, z4 = g.z0[4] - p4;
        acc.add_mul_u64(tab.data[size_t(slot) * tab.slice + tab.z_idx(z1, z2, z3, z4)], st.val);
    }
    return acc;
}

// ============================================================================
// Frozen-Zone CSR + inv_srcs Mode A DP One-Step Engine (for BOTH local_modea & exact_ntm_modea!)
// ============================================================================
struct MSt {
    uint8_t dfa, opp, wp, bp, p1, p2, p3, p4;
    uint64_t val;
};

static void modea_dp_one_step(int caps, int step, int target_out, int np, int fixp,
                              int cum_z1, int cum_z2, int cum_z3, int cum_z4,
                              const std::vector<FileTrans>& raw_ft,
                              const std::vector<MSt>& in_cur, std::vector<MSt>& out_cur) {
    const auto& dfa = g_modea_dfa[caps];
    const int min_opp = std::max(0, 8 - 2 * caps);
    const int rem_after = 7 - step;

    out_cur.clear();
    if (in_cur.empty()) return;

    bool fix1 = true, fix2 = true, fix3 = true;
    for (const auto& t : raw_ft) {
        if (t.dp1) fix1 = false;
        if (t.dp2) fix2 = false;
        if (t.dp3) fix3 = false;
    }

    const int d_p4 = std::min(2 * np, cum_z4) + 1;
    const int d_p3 = std::min(8, cum_z3) + 1;
    const int d_p2 = std::min(4, cum_z2) + 1;
    const int d_p1 = std::min(4, cum_z1) + 1;
    const int min_o = std::max(0, min_opp - rem_after);
    const int max_o = std::min(8, step + 1);
    const int d_o = max_o - min_o + 1;
    const int prev_dfa = dfa.n_states[step];
    const int d_dfa = (step == 7) ? 1 : dfa.n_states[step + 1];

    const int f1_dim = fix1 ? d_p1 : 1;
    const int f2_dim = fix2 ? d_p2 : 1;
    const int f3_dim = fix3 ? d_p3 : 1;
    const int n_fid = f1_dim * f2_dim * f3_dim;

    const int bd1 = fix1 ? 1 : d_p1;
    const int bd2 = fix2 ? 1 : d_p2;
    const int bd3 = fix3 ? 1 : d_p3;
    const int bd4 = d_p4;

    const uint32_t s_p4 = 1;
    const uint32_t s_p3 = s_p4 * bd4;
    const uint32_t s_p2 = s_p3 * bd3;
    const uint32_t s_p1 = s_p2 * bd2;
    const uint32_t s_bp = s_p1 * bd1;
    const uint32_t s_wp = s_bp * 9;
    const uint32_t s_o = s_wp * 9;
    const uint32_t s_buf = s_o * d_o;
    const uint32_t s_mid = s_o * 9;

    static std::vector<uint64_t> buf, mid_buf;
    static std::vector<uint32_t> nact, mact;
    static std::vector<MSt> merged;
    if (buf.size() < s_buf) buf.assign(s_buf, 0);
    if (mid_buf.size() < s_mid) mid_buf.assign(s_mid, 0);

    struct FastT { uint8_t dw, db; uint32_t d_full, d_no_o, ways; };
    std::array<std::vector<FastT>, 7> tv_all, tv_dop1;
    for (const auto& t : raw_ft) {
        uint32_t d_no_o = uint32_t(t.dw) * s_wp + uint32_t(t.db) * s_bp +
                          (fix1 ? 0u : uint32_t(t.dp1) * s_p1) +
                          (fix2 ? 0u : uint32_t(t.dp2) * s_p2) +
                          (fix3 ? 0u : uint32_t(t.dp3) * s_p3) +
                          uint32_t(t.dp4) * s_p4;
        uint32_t d_full = uint32_t(t.dop) * s_o + d_no_o;
        FastT ft{t.dw, t.db, d_full, d_no_o, t.ways};
        tv_all[t.role].push_back(ft);
        if (t.dop == 1) tv_dop1[t.role].push_back(ft);
    }

    // Counting-sort CSR by (fid, dfa)
    const int nb = n_fid * prev_dfa;
    static std::vector<uint32_t> csr_cnt, csr_off, csr_pos;
    static std::vector<MSt> sorted_cur;
    static std::vector<uint8_t> d_has;
    csr_cnt.assign(nb, 0);
    d_has.assign(prev_dfa, 0);
    for (const auto& st : in_cur) {
        if (st.opp + 1 < min_o) continue;
        int fid = ((fix1 ? st.p1 : 0) * f2_dim + (fix2 ? st.p2 : 0)) * f3_dim + (fix3 ? st.p3 : 0);
        csr_cnt[fid * prev_dfa + st.dfa]++;
        d_has[st.dfa] = 1;
    }
    csr_off.resize(nb + 1);
    csr_off[0] = 0;
    for (int i = 0; i < nb; ++i) csr_off[i + 1] = csr_off[i] + csr_cnt[i];
    if (csr_off[nb] == 0) return;
    csr_pos.assign(csr_off.begin(), csr_off.begin() + nb);
    sorted_cur.resize(csr_off[nb]);
    for (const auto& st : in_cur) {
        if (st.opp + 1 < min_o) continue;
        int fid = ((fix1 ? st.p1 : 0) * f2_dim + (fix2 ? st.p2 : 0)) * f3_dim + (fix3 ? st.p3 : 0);
        sorted_cur[csr_pos[fid * prev_dfa + st.dfa]++] = st;
    }

    // Inverse adjacency: inv_srcs[nd][r]
    std::vector<std::array<std::vector<int>, 7>> inv_srcs(d_dfa);
    const auto* can_r = (step < 7) ? &dfa.can_reach[target_out][step + 1] : nullptr;
    for (int d = 0; d < prev_dfa; ++d) {
        if (!d_has[d]) continue;
        const auto& drow = dfa.trans[step][d];
        for (int r = 0; r < 7; ++r) {
            if (tv_all[r].empty()) continue;
            int nd = drow[r];
            if (step < 7) {
                if ((*can_r)[nd]) inv_srcs[nd][r].push_back(d);
            } else {
                if (nd == target_out) inv_srcs[0][r].push_back(d);
            }
        }
    }

    uint64_t* const buf_ptr = buf.data();
    uint64_t* const mid_ptr = mid_buf.data();
    int act_srcs[64];

    for (int fid = 0; fid < n_fid; ++fid) {
        int b_base = fid * prev_dfa;
        if (csr_off[b_base + prev_dfa] == csr_off[b_base]) continue;
        int ft_id = fid;
        const int fp3 = fix3 ? (ft_id % f3_dim) : 0; ft_id /= f3_dim;
        const int fp2 = fix2 ? (ft_id % f2_dim) : 0; ft_id /= f2_dim;
        const int fp1 = fix1 ? ft_id : 0;

        for (int nd = 0; nd < d_dfa; ++nd) {
            nact.clear();
            for (int r = 0; r < 7; ++r) {
                const auto& srcs = inv_srcs[nd][r];
                if (srcs.empty()) continue;
                int n_act = 0;
                for (int d : srcs)
                    if (csr_off[b_base + d + 1] > csr_off[b_base + d]) act_srcs[n_act++] = d;
                if (n_act == 0) continue;

                const MSt* s_beg = nullptr;
                const MSt* s_end = nullptr;
                if (n_act == 1) {
                    int d0 = act_srcs[0];
                    s_beg = sorted_cur.data() + csr_off[b_base + d0];
                    s_end = sorted_cur.data() + csr_off[b_base + d0 + 1];
                } else {
                    mact.clear();
                    for (int ai = 0; ai < n_act; ++ai) {
                        int d = act_srcs[ai];
                        for (uint32_t p = csr_off[b_base + d], pe = csr_off[b_base + d + 1]; p < pe; ++p) {
                            const auto& st = sorted_cur[p];
                            uint32_t x = uint32_t(st.opp) * s_o +
                                         ((((uint32_t(st.wp) * 9 + st.bp) * bd1 + (fix1 ? 0u : uint32_t(st.p1))) * bd2 +
                                           (fix2 ? 0u : uint32_t(st.p2))) * bd3 + (fix3 ? 0u : uint32_t(st.p3))) * bd4 + st.p4;
                            if (mid_ptr[x] == 0) mact.push_back(x);
                            mid_ptr[x] += st.val;
                        }
                    }
                    merged.clear();
                    merged.reserve(mact.size());
                    for (uint32_t x : mact) {
                        uint64_t v = mid_ptr[x];
                        mid_ptr[x] = 0;
                        HARD_CHECK(v < (1ULL << 58), "modea mid_buf bound");
                        uint32_t u = x;
                        uint8_t p4 = uint8_t(u % bd4); u /= bd4;
                        uint8_t p3 = fix3 ? uint8_t(fp3) : uint8_t(u % bd3); if (!fix3) u /= bd3;
                        uint8_t p2 = fix2 ? uint8_t(fp2) : uint8_t(u % bd2); if (!fix2) u /= bd2;
                        uint8_t p1 = fix1 ? uint8_t(fp1) : uint8_t(u % bd1); if (!fix1) u /= bd1;
                        uint8_t bp = uint8_t(u % 9); u /= 9;
                        uint8_t wp = uint8_t(u % 9); u /= 9;
                        merged.push_back({0, uint8_t(u), wp, bp, p1, p2, p3, p4, v});
                    }
                    s_beg = merged.data();
                    s_end = merged.data() + merged.size();
                }

                const auto& tva = tv_all[r];
                const auto& tv1 = tv_dop1[r];
                const FastT* a_beg = tva.data();
                const FastT* a_end = a_beg + tva.size();
                const FastT* o_beg = tv1.data();
                const FastT* o_end = o_beg + tv1.size();

                for (const MSt* sp = s_beg; sp < s_end; ++sp) {
                    const auto& st = *sp;
                    const int rw = np - st.wp, rb = np - st.bp;
                    const uint64_t sval = st.val;
                    const uint32_t st_no_o =
                        ((((uint32_t(st.wp) * 9 + st.bp) * bd1 + (fix1 ? 0u : uint32_t(st.p1))) * bd2 +
                          (fix2 ? 0u : uint32_t(st.p2))) * bd3 + (fix3 ? 0u : uint32_t(st.p3))) * bd4 + st.p4;
                    if (st.opp >= min_o) {
                        const uint32_t base_idx = uint32_t(st.opp - min_o) * s_o + st_no_o;
                        for (const FastT* tp = a_beg; tp < a_end; ++tp) {
                            if (tp->dw > rw) break;
                            if (tp->db > rb) continue;
                            const uint32_t nidx = base_idx + tp->d_full;
                            if (buf_ptr[nidx] == 0) nact.push_back(nidx);
                            buf_ptr[nidx] += sval * tp->ways;
                        }
                    } else {
                        for (const FastT* tp = o_beg; tp < o_end; ++tp) {
                            if (tp->dw > rw) break;
                            if (tp->db > rb) continue;
                            const uint32_t nidx = st_no_o + tp->d_no_o;
                            if (buf_ptr[nidx] == 0) nact.push_back(nidx);
                            buf_ptr[nidx] += sval * tp->ways;
                        }
                    }
                }
            }

            if (nact.empty()) continue;
            out_cur.reserve(out_cur.size() + nact.size());
            const uint8_t nd8 = uint8_t(nd);
            for (uint32_t nidx : nact) {
                const uint64_t v = buf_ptr[nidx];
                buf_ptr[nidx] = 0;
                HARD_CHECK(v < (1ULL << 58), "modea buf bound");
                uint32_t u = nidx;
                uint8_t p4 = uint8_t(u % bd4); u /= bd4;
                uint8_t p3 = fix3 ? uint8_t(fp3) : uint8_t(u % bd3); if (!fix3) u /= bd3;
                uint8_t p2 = fix2 ? uint8_t(fp2) : uint8_t(u % bd2); if (!fix2) u /= bd2;
                uint8_t p1 = fix1 ? uint8_t(fp1) : uint8_t(u % bd1); if (!fix1) u /= bd1;
                uint8_t bp = uint8_t(u % 9); u /= 9;
                uint8_t wp = uint8_t(u % 9); u /= 9;
                uint8_t no = uint8_t(int(u) + min_o);
                if (step == 7 && (no > wp + fixp || no > bp + fixp)) continue;
                out_cur.push_back({nd8, no, wp, bp, p1, p2, p3, p4, v});
            }
        }
    }
}

static u256 eval_local_modea_geom(const GeomSetup& g, int fixp, const EpBranch& ep,
                                  int caps, int target_out, const CompactV5& tab,
                                  int rev_override = -1) {
    const int np = 8 - fixp;
    const bool rev = (rev_override >= 0) ? (rev_override != 0) : (file_of(g.sk) >= 4);
    int cz[8][5]{};
    uint8_t f_fixed[8]{}, f_nowp[8]{}, zr[8][6]{};
    for (int step = 0; step < 8; ++step) {
        int f = rev ? step : (7 - step);
        for (int z = 1; z <= 4; ++z) cz[step][z] = step ? cz[step - 1][z] : 0;
        for (int b = 0; b < 6; ++b) {
            int sq = sq_of(f, b + 2);
            if ((g.fixed_mask >> sq) & 1ULL) f_fixed[f] |= uint8_t(1u << b);
            else {
                uint8_t z = g.zone_of_sq[sq];
                if (z >= 1 && z <= 4) cz[step][z]++;
            }
            if ((g.no_wpawn_mask >> sq) & 1ULL) f_nowp[f] |= uint8_t(1u << b);
            zr[f][b] = g.zone_of_sq[sq];
        }
    }
    std::vector<MSt> cur, nxt;
    cur.push_back({0, 0, 0, 0, 0, 0, 0, 0, 1ULL});
    for (int step = 0; step < 8; ++step) {
        int f = rev ? step : (7 - step);
        int ek = (fixp == 1 && f == ep.wf) ? 1 : (fixp == 1 && f == ep.bf) ? 2 : 0;
        const auto& ft = get_file_trans(f_fixed[f], f_nowp[f], zr[f], ek, true, true, true);
        modea_dp_one_step(caps, step, target_out, np, fixp,
                          cz[step][1], cz[step][2], cz[step][3], cz[step][4], ft, cur, nxt);
        cur.swap(nxt);
        if (cur.empty()) return u256();
    }
    u256 acc;
    for (const auto& st : cur) {
        int slot = tab.slot_of[(int(st.opp) * 9 + st.wp) * 9 + st.bp];
        if (slot < 0) continue;
        int z1 = g.z0[1] - st.p1, z2 = g.z0[2] - st.p2, z3 = g.z0[3] - st.p3, z4 = g.z0[4] - st.p4;
        acc.add_mul_u64(tab.data[size_t(slot) * tab.slice + tab.z_idx(z1, z2, z3, z4)], st.val);
    }
    return acc;
}

// ============================================================================
// All-32 Subcases Runner for: bc, local, local_modea
// ============================================================================
struct SubcaseResult {
    std::array<u256, 32> sub;
    std::array<u256, 18> agg18;
    std::array<u256, 64> c000_sk;
    u256 wtm_total;
    u256 wtm_other31;
};

static int case18_idx(int fixwr, int fixbr, int fixp) {
    return (fixwr * 3 + fixbr) * 2 + fixp;
}

static SubcaseResult run_all32_bc(bool d1_collapse, bool is_head) {
    SubcaseResult res;
    std::map<std::tuple<int, int, int>, TableBC> bc_tabs;
    auto get_bc = [&](int fwr, int fbr, int fp) -> const TableBC& {
        auto k = std::make_tuple(fwr, fbr, fp);
        auto it = bc_tabs.find(k);
        if (it != bc_tabs.end()) return it->second;
        auto& tab = bc_tabs[k];
        build_table_bc(fwr, fbr, fp, d1_collapse, tab);
        return tab;
    };

    const auto ep_branches = get_ep_branches(d1_collapse);
    int sub_i = 0;
    for (const auto& wc : WCASTS) {
        for (const auto& bc : BCASTS) {
            for (int fixp = 0; fixp <= 1; ++fixp) {
                const auto& tab = get_bc(wc.fixr, bc.fixr, fixp);
                int np = 8 - fixp;
                uint64_t cast_mask = 0;
                for (int s : wc.sqs) cast_mask |= 1ULL << s;
                for (int s : bc.sqs) cast_mask |= 1ULL << s;

                u256 sub_tot;
                std::vector<EpBranch> brs;
                if (fixp == 0) brs.push_back({-1, -1, 0ULL});
                else brs = ep_branches;

                for (const auto& ep : brs) {
                    uint64_t fm = cast_mask;
                    if (fixp == 1) {
                        fm |= (1ULL << sq_of(ep.wf, 5)) | (1ULL << sq_of(ep.bf, 5)) |
                              (1ULL << sq_of(ep.bf, 6)) | (1ULL << sq_of(ep.bf, 7));
                    }
                    uint64_t nowp = (fixp == 1) ? ep.extra_no_wpawn : 0ULL;
                    int fl0 = 0;
                    uint8_t zr[8][6]{};
                    for (int s = 0; s < 64; ++s)
                        if (!((fm >> s) & 1ULL) && is_light(s)) fl0++;
                    for (int f = 0; f < 8; ++f)
                        for (int b = 0; b < 6; ++b)
                            zr[f][b] = is_light_fr(f, b + 2) ? 4 : 5;

                    // Fast 4-dim pawn DP: (opp, wp, bp, p_light)
                    const uint32_t s_bp = 17, s_wp = s_bp * 9, s_opp = s_wp * 9;
                    static std::vector<uint64_t> buf(9 * s_opp, 0);
                    struct St { uint32_t idx; uint8_t opp, wp, bp; uint64_t val; };
                    std::vector<St> cur, nxt;
                    std::vector<uint32_t> nact;
                    std::vector<uint8_t> nopp, nwp, nbp;
                    cur.push_back({0u, 0, 0, 0, 1ULL});

                    for (int f = 0; f < 8; ++f) {
                        uint8_t ff = 0, fnw = 0;
                        for (int b = 0; b < 6; ++b) {
                            int sq = sq_of(f, b + 2);
                            if ((fm >> sq) & 1ULL) ff |= uint8_t(1u << b);
                            if ((nowp >> sq) & 1ULL) fnw |= uint8_t(1u << b);
                        }
                        int ek = (fixp == 1 && f == ep.wf) ? 1 : (fixp == 1 && f == ep.bf) ? 2 : 0;
                        const auto& ft = get_file_trans(ff, fnw, zr[f], ek, d1_collapse, is_head, false);
                        nact.clear(); nopp.clear(); nwp.clear(); nbp.clear();
                        for (const auto& st : cur) {
                            int rw = np - st.wp, rb = np - st.bp;
                            for (const auto& t : ft) {
                                if (t.dw > rw) break;
                                if (t.db > rb) continue;
                                uint32_t nidx = st.idx + t.dop * s_opp + t.dw * s_wp + t.db * s_bp + t.dp4;
                                uint64_t add = safe_mul_u64(st.val, t.ways);
                                if (buf[nidx] == 0) {
                                    nact.push_back(nidx);
                                    nopp.push_back(uint8_t(st.opp + t.dop));
                                    nwp.push_back(uint8_t(st.wp + t.dw));
                                    nbp.push_back(uint8_t(st.bp + t.db));
                                }
                                buf[nidx] = safe_add_u64(buf[nidx], add);
                            }
                        }
                        cur.clear();
                        for (size_t i = 0; i < nact.size(); ++i) {
                            uint32_t idx = nact[i];
                            cur.push_back({idx, nopp[i], nwp[i], nbp[i], buf[idx]});
                            buf[idx] = 0;
                        }
                    }
                    for (const auto& st : cur) {
                        int pl = int(st.idx % 17);
                        int fl = fl0 - pl;
                        sub_tot.add_mul_u64(tab.data[TableBC::idx(st.opp, st.wp, st.bp, fl)], st.val);
                    }
                }
                res.sub[sub_i++] = sub_tot;
                res.agg18[case18_idx(wc.fixr, bc.fixr, fixp)] += sub_tot;
                res.wtm_total += sub_tot;
                if (!(wc.fixr == 0 && bc.fixr == 0 && fixp == 0)) res.wtm_other31 += sub_tot;
            }
        }
    }
    return res;
}

static SubcaseResult run_all32_local(bool d1_collapse, bool is_head, bool skip_case000 = false) {
    SubcaseResult res;
    std::map<std::tuple<int, int, int, int>, CompactV5> v5_tabs;
    auto get_v5 = [&](int fwr, int fbr, int fp, int nf) -> const CompactV5& {
        auto k = std::make_tuple(fwr, fbr, fp, nf);
        auto it = v5_tabs.find(k);
        if (it != v5_tabs.end()) return it->second;
        auto& tab = v5_tabs[k];
        build_compact_v5(fwr, fbr, fp, 0, 0, nf, -1, d1_collapse, tab);
        return tab;
    };

    const auto ep_branches = get_ep_branches(d1_collapse);
    int sub_i = 0;
    for (const auto& wc : WCASTS) {
        for (const auto& bc : BCASTS) {
            for (int fixp = 0; fixp <= 1; ++fixp) {
                bool is000 = (wc.fixr == 0 && bc.fixr == 0 && fixp == 0);
                if (skip_case000 && is000) { sub_i++; continue; }
                int fixwk = (wc.fixr > 0) ? 1 : 0;
                int nf = 1 + fixwk + wc.fixr + bc.fixr + 4 * fixp;
                const auto& tab = get_v5(wc.fixr, bc.fixr, fixp, nf);

                u256 sub_tot;
                std::vector<EpBranch> brs;
                if (fixp == 0) brs.push_back({-1, -1, 0ULL});
                else brs = ep_branches;

                for (const auto& ep : brs) {
                    int sk_lo = (bc.fixr > 0) ? sq_of(4, 8) : 0;
                    int sk_hi = (bc.fixr > 0) ? sq_of(4, 8) : 63;
                    for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                        GeomSetup g = make_local_geom(wc, bc, fixp, ep, sk);
                        if (!g.valid) continue;
                        HARD_CHECK(g.n_fixed == nf, "n_fixed mismatch in local");
                        u256 v = eval_local_geom(g, fixp, ep, d1_collapse, is_head, tab);
                        sub_tot += v;
                        if (is000) res.c000_sk[sk] = v;
                    }
                }
                if (is000) {
                    for (int r = 1; r <= 8; ++r)
                        for (int f = 0; f < 4; ++f)
                            HARD_CHECK(res.c000_sk[sq_of(f, r)] == res.c000_sk[sq_of(7 - f, r)],
                                       "local case000 L-R symmetry mismatch");
                }
                res.sub[sub_i++] = sub_tot;
                res.agg18[case18_idx(wc.fixr, bc.fixr, fixp)] += sub_tot;
                res.wtm_total += sub_tot;
                if (!is000) res.wtm_other31 += sub_tot;
            }
        }
    }
    return res;
}

static SubcaseResult run_all32_local_modea(const SubcaseResult& local_base, bool skip_case000,
                                           std::array<u256, 6>& out_fail_by_caps) {
    SubcaseResult res = local_base;
    for (int c = 0; c < 6; ++c) out_fail_by_caps[c] = u256();
    const auto ep_branches = get_ep_branches(true);

    for (int caps = 1; caps <= 5; ++caps) {
        std::map<std::tuple<int, int, int, int>, CompactV5> v5_tabs;
        auto get_v5 = [&](int fwr, int fbr, int fp, int nf) -> const CompactV5& {
            auto k = std::make_tuple(fwr, fbr, fp, nf);
            auto it = v5_tabs.find(k);
            if (it != v5_tabs.end()) return it->second;
            auto& tab = v5_tabs[k];
            build_compact_v5(fwr, fbr, fp, 0, 0, nf, caps, true, tab);
            return tab;
        };

        int sub_i = 0;
        for (const auto& wc : WCASTS) {
            for (const auto& bc : BCASTS) {
                for (int fixp = 0; fixp <= 1; ++fixp) {
                    bool is000 = (wc.fixr == 0 && bc.fixr == 0 && fixp == 0);
                    if (skip_case000 && is000) { sub_i++; continue; }
                    int fixwk = (wc.fixr > 0) ? 1 : 0;
                    int nf = 1 + fixwk + wc.fixr + bc.fixr + 4 * fixp;
                    const auto& tab = get_v5(wc.fixr, bc.fixr, fixp, nf);

                    u256 sub_fail;
                    std::vector<EpBranch> brs;
                    if (fixp == 0) brs.push_back({-1, -1, 0ULL});
                    else brs = ep_branches;

                    if (is000) {
                        // Use L-R symmetry on case 000 + direct h1==a1, e4==d4 check!
                        for (int r = 1; r <= 8; ++r) {
                            for (int f = 0; f < 4; ++f) {
                                int sk = sq_of(f, r), msk = sq_of(7 - f, r);
                                GeomSetup g = make_local_geom(wc, bc, 0, brs[0], sk);
                                u256 fv = eval_local_modea_geom(g, 0, brs[0], caps, 1, tab);
                                res.c000_sk[sk] -= fv;
                                res.c000_sk[msk] -= fv;
                                sub_fail += fv + fv;
                            }
                        }
                        // Direct right-half spot-checks (incl. h4 rev=false == rev=true check at caps=2!)
                        for (int test_sq : {sq_of(7, 1), sq_of(4, 4)}) {
                            int mir = sq_of(7 - file_of(test_sq), rank_of(test_sq));
                            GeomSetup g = make_local_geom(wc, bc, 0, brs[0], test_sq);
                            u256 fv = eval_local_modea_geom(g, 0, brs[0], caps, 1, tab);
                            GeomSetup gm = make_local_geom(wc, bc, 0, brs[0], mir);
                            u256 fvm = eval_local_modea_geom(gm, 0, brs[0], caps, 1, tab);
                            HARD_CHECK(fv == fvm, "local_modea direct mirror mismatch");
                        }
                        if (caps == 2) {
                            GeomSetup gh4 = make_local_geom(wc, bc, 0, brs[0], sq_of(7, 4));
                            u256 r0 = eval_local_modea_geom(gh4, 0, brs[0], caps, 1, tab, 0);
                            u256 r1 = eval_local_modea_geom(gh4, 0, brs[0], caps, 1, tab, 1);
                            HARD_CHECK(r0 == r1, "local_modea h4 rev=false != rev=true mismatch");
                        }
                    } else {
                        for (const auto& ep : brs) {
                            int sk_lo = (bc.fixr > 0) ? sq_of(4, 8) : 0;
                            int sk_hi = (bc.fixr > 0) ? sq_of(4, 8) : 63;
                            for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                                GeomSetup g = make_local_geom(wc, bc, fixp, ep, sk);
                                if (!g.valid) continue;
                                sub_fail += eval_local_modea_geom(g, fixp, ep, caps, 1, tab);
                            }
                        }
                    }
                    out_fail_by_caps[caps] += sub_fail;
                    res.sub[sub_i++] -= sub_fail;
                    res.agg18[case18_idx(wc.fixr, bc.fixr, fixp)] -= sub_fail;
                    res.wtm_total -= sub_fail;
                    if (!is000) res.wtm_other31 -= sub_fail;
                }
            }
        }
    }
    return res;
}

// ============================================================================
// Exact All-8-Ray K_far == 0 Engine on case 000 (Aggregate-First Global 2-Trie!)
// Supports BOTH:
//   - R_1 (exact_ntm, d1=true or urpos=false)
//   - R_2 (exact_ntm_modea, caps = 1..5 subtraction, d1=true)
// ============================================================================
struct DotReq {
    uint8_t ko, kd, nf, z1, z2, z3, z4;
    int8_t rep_id;    // -1 if not tracked separately, else 0..N_REP-1
    uint8_t add_glob; // 1 if contributes to glob_hists, 0 if verify-only sq
    bool operator<(const DotReq& o) const {
        return std::tie(ko, kd, nf, z1, z2, z3, z4, rep_id, add_glob) <
               std::tie(o.ko, o.kd, o.nf, o.z1, o.z2, o.z3, o.z4, o.rep_id, o.add_glob);
    }
};

struct HistBounds {
    int max_z1 = -1, max_z2 = -1, max_z3 = -1;
    int min_z4 = 33, max_z4 = -1;
    void add(int z1, int z2, int z3, int z4) {
        if (z1 > max_z1) max_z1 = z1;
        if (z2 > max_z2) max_z2 = z2;
        if (z3 > max_z3) max_z3 = z3;
        if (z4 < min_z4) min_z4 = z4;
        if (z4 > max_z4) max_z4 = z4;
    }
    bool empty() const { return max_z1 < 0; }
};

struct HistBuf {
    int ko = 0, kd = 0, nf = 0, d1 = 1, d2 = 1, d3 = 1, z4_lo = 0, z4_hi = 0, d4 = 1;
    size_t slice = 0;
    bool active = false;
    std::array<int, 729> slot_of;
    std::vector<__uint128_t> data;

    inline size_t z_idx(int z1, int z2, int z3, int z4) const {
        return (((size_t(z1) * d2 + z2) * d3 + z3) * d4) + (z4 - z4_lo);
    }
    void init(int ko_, int kd_, int nf_, const HistBounds& hb, int min_opp_lb) {
        ko = ko_; kd = kd_; nf = nf_;
        if (hb.empty()) {
            active = false;
            slot_of.fill(-1);
            data.clear();
            return;
        }
        active = true;
        d1 = std::min(5 - ko_, hb.max_z1 + 1);
        d2 = std::min(5 - kd_, hb.max_z2 + 1);
        d3 = std::min(9, hb.max_z3 + 1);
        z4_lo = std::max(0, hb.min_z4 - 16);
        z4_hi = std::min(32, hb.max_z4);
        d4 = (z4_hi >= z4_lo) ? (z4_hi - z4_lo + 1) : 1;
        slice = size_t(d1) * d2 * d3 * d4;
        slot_of.fill(-1);
        int ns = 0;
        for (int o = min_opp_lb; o <= 8; ++o)
            for (int w = o; w <= 8; ++w)
                for (int b = o; b <= 8; ++b) slot_of[(o * 9 + w) * 9 + b] = ns++;
        data.assign(size_t(ns) * slice, 0);
    }
    void backward_suffix_sum_opp(int min_opp_lb) {
        if (!active) return;
        for (int wp = 0; wp <= 8; ++wp)
            for (int bp = 0; bp <= 8; ++bp) {
                int max_o = std::min(8, std::min(wp, bp));
                for (int O = max_o - 1; O >= min_opp_lb; --O) {
                    int sc = slot_of[(O * 9 + wp) * 9 + bp];
                    int sn = slot_of[((O + 1) * 9 + wp) * 9 + bp];
                    if (sc < 0 || sn < 0) continue;
                    __uint128_t* dst = &data[size_t(sc) * slice];
                    const __uint128_t* src = &data[size_t(sn) * slice];
                    for (size_t i = 0; i < slice; ++i) dst[i] += src[i];
                }
            }
    }
};

// Direct-dot exact 5-zone combined-ray V5 contraction against glob + active rep histograms.
// Assumes HistBufs are ALREADY backward-suffix-summed over O when d1_collapse==true!
static void dot_compact_v5(int ko, int kd, int n_fixed, int caps_filter,
                           const HistBuf& gh, const std::vector<const HistBuf*>& reps,
                           u256& out_glob, std::vector<u256>& out_reps) {
    const int min_opp_lb = (caps_filter >= 0) ? std::max(0, 8 - 2 * caps_filter) : 0;
    const int np = 8, C0_nok = 31;

    int cap_z1 = gh.active ? (gh.d1 - 1) : -1;
    int cap_z2 = gh.active ? (gh.d2 - 1) : -1;
    int cap_z3 = gh.active ? (gh.d3 - 1) : -1;
    std::vector<int> act_reps;
    for (size_t ri = 0; ri < reps.size(); ++ri) {
        if (reps[ri] && reps[ri]->active) {
            act_reps.push_back(int(ri));
            cap_z1 = std::max(cap_z1, reps[ri]->d1 - 1);
            cap_z2 = std::max(cap_z2, reps[ri]->d2 - 1);
            cap_z3 = std::max(cap_z3, reps[ri]->d3 - 1);
        }
    }
    if (cap_z1 < 0) return;

    auto h2_idx = [](int bo, int m1, int m3, int z2, int k4) -> size_t {
        return (((size_t(bo) * 5 + m1) * 9 + m3) * 5 + z2) * 19 + k4;
    };
    auto a1_idx = [](int z1, int m3, int b1, int z2, int k4) -> size_t {
        return (((size_t(z1) * 9 + m3) * 19 + b1) * 5 + z2) * 19 + k4;
    };
    auto a2_idx = [](int z1, int z2, int z3, int k4, int k5) -> size_t {
        return (((size_t(z1) * 5 + z2) * 9 + z3) * 19 + k4) * 19 + k5;
    };
    auto& H2 = g_v5s.H2; auto& A1 = g_v5s.A1; auto& A2 = g_v5s.A2;

    std::array<std::vector<std::vector<std::pair<int, __uint128_t>>>, 9> M_grp_flat;
    std::array<std::vector<uint32_t>, 9> M_active_bkeys;
    for (int o = 0; o < 9; ++o) { M_grp_flat[o].resize(1900); M_active_bkeys[o].reserve(512); }

    std::vector<std::pair<int, int>> wb_pairs;
    if (caps_filter < 0) wb_pairs.push_back({-1, -1});
    else for (int wM = 0; wM <= caps_filter; ++wM) wb_pairs.push_back({wM, caps_filter - wM});
    const bool single_wb = (wb_pairs.size() == 1);

    auto slot_has_any = [&](int owb) -> bool {
        if (gh.active) {
            int s = gh.slot_of[owb];
            if (s >= 0) {
                const __uint128_t* p = &gh.data[size_t(s) * gh.slice];
                for (size_t i = 0; i < gh.slice; ++i) if (p[i]) return true;
            }
        }
        for (int ri : act_reps) {
            const HistBuf& rh = *reps[ri];
            int s = rh.slot_of[owb];
            if (s >= 0) {
                const __uint128_t* p = &rh.data[size_t(s) * rh.slice];
                for (size_t i = 0; i < rh.slice; ++i) if (p[i]) return true;
            }
        }
        return false;
    };

    for (int wp = 0; wp <= np; ++wp) {
        for (int bp = 0; bp <= np; ++bp) {
            int max_o = std::min(8, std::min(wp, bp));
            if (max_o < min_opp_lb) continue;
            bool opp_needed[9]{};
            bool any_opp = false;
            for (int o = min_opp_lb; o <= max_o; ++o) {
                if (slot_has_any((o * 9 + wp) * 9 + bp)) { opp_needed[o] = true; any_opp = true; }
            }
            if (!any_opp) continue;

            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0_nok - wp - 2 * bp;
            int Kb = np + C0_nok - 2 * wp - bp;
            for (int o = min_opp_lb; o <= max_o; ++o) M_active_bkeys[o].clear();

            for (auto wb : wb_pairs) {
                const auto& Wv = get_W_armies(0, 0, ko, kd, wb.first)[wp];
                const auto& Bv = get_B_armies(0, 0, wb.second)[bp];
                if (Wv.empty() || Bv.empty()) continue;
                for (const auto& g : Wv) {
                    const int g_qid = g.qid;
                    for (const auto& b : Bv) {
                        int a = g.a_W + b.a_B;
                        if (Kw - a < 0 || Kb - a < 0) continue;
                        int opp = std::max(0, wp - (Kw - a));
                        if (opp > max_o || !opp_needed[opp]) continue;
                        HARD_CHECK(opp >= min_opp_lb, "Lemma 3.4 minopp check");
                        int Bopp = g.bWo + b.bBo, Btot = g.bWc + b.bBc + Bopp;
                        int RB = F - Btot - g.S_W;
                        if (RB < 0) continue;
                        __uint128_t bv = b.beta[RB];
                        if (bv == 0) continue;
                        __uint128_t val = safe_mul_u128(bv, BINOM[Bopp][g.bWo]);
                        uint32_t bkey = uint32_t((g.bWc * 10 + b.bBc) * 19 + Bopp);
                        auto& vec = M_grp_flat[opp][bkey];
                        if (vec.empty()) {
                            M_active_bkeys[opp].push_back(bkey);
                            vec.emplace_back(g_qid, val);
                        } else if (vec.back().first == g_qid) {
                            vec.back().second = safe_add_u128(vec.back().second, val);
                        } else if (single_wb) {
                            vec.emplace_back(g_qid, val);
                        } else {
                            bool merged = false;
                            for (auto& kvq : vec) {
                                if (kvq.first == g_qid) {
                                    kvq.second = safe_add_u128(kvq.second, val);
                                    merged = true;
                                    break;
                                }
                            }
                            if (!merged) vec.emplace_back(g_qid, val);
                        }
                    }
                }
            }

            for (int opp = min_opp_lb; opp <= max_o; ++opp) {
                if (M_active_bkeys[opp].empty()) continue;
                int owb = (opp * 9 + wp) * 9 + bp;
                int max_Bopp = 0, max_k4 = 0, max_Btot = 0;
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    int Bopp = int(bkey % 19), rem = int(bkey / 19);
                    int bBc = rem % 10, bWc = rem / 10;
                    max_Bopp = std::max(max_Bopp, Bopp);
                    max_k4 = std::max(max_k4, bWc + bBc);
                    max_Btot = std::max(max_Btot, bWc + bBc + Bopp);
                }
                for (int bo = 0; bo <= max_Bopp; ++bo) {
                    int k4_lim = std::min(max_k4, max_Btot - bo);
                    for (int m1 = 0; m1 <= cap_z1; ++m1)
                        for (int m3 = 0; m3 <= cap_z3; ++m3)
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4)
                                    H2[h2_idx(bo, m1, m3, z2, k4)] = u256();
                }
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    auto& gvec = M_grp_flat[opp][bkey];
                    int Bopp = int(bkey % 19), rem = int(bkey / 19);
                    int bBc = rem % 10, bWc = rem / 10, Btot = bWc + bBc + Bopp, F_B = F - Btot;
                    if (F_B < 0) { gvec.clear(); continue; }
                    for (int m1 = 0; m1 <= cap_z1; ++m1)
                        for (int m2 = 0; m2 <= cap_z2; ++m2)
                            for (int m3 = 0; m3 <= cap_z3; ++m3) g_v5s.H[m1][m2][m3] = u256();
                    for (const auto& qv : gvec) {
                        const auto& hker = g_qrn_kernels[qv.first].get_H(F_B);
                        const __uint128_t mval = qv.second;
                        for (int m1 = 0; m1 <= cap_z1; ++m1)
                            for (int m2 = 0; m2 <= cap_z2; ++m2) {
                                int bi = (m1 * 5 + m2) * 9;
                                for (int m3 = 0; m3 <= cap_z3; ++m3)
                                    if (hker[bi + m3]) g_v5s.H[m1][m2][m3].add_mul_u128_u128(mval, hker[bi + m3]);
                            }
                    }
                    gvec.clear();
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int d2 = 0; d2 <= std::min(z2, bBc); ++d2) {
                            int m2 = z2 - d2, k4 = bWc + bBc - d2;
                            uint64_t mult = safe_mul_u64(BINOM[z2][d2], BINOM[k4][bWc]);
                            for (int m1 = 0; m1 <= cap_z1; ++m1)
                                for (int m3 = 0; m3 <= cap_z3; ++m3)
                                    if (!g_v5s.H[m1][m2][m3].is_zero())
                                        H2[h2_idx(Bopp, m1, m3, z2, k4)].add_mul_u64(g_v5s.H[m1][m2][m3], mult);
                        }
                }
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int m3 = 0; m3 <= cap_z3; ++m3)
                        for (int B1 = 0; B1 <= max_Bopp; ++B1) {
                            int k4_lim = std::min(max_k4, max_Btot - B1);
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4) A1[a1_idx(z1, m3, B1, z2, k4)] = u256();
                        }
                for (int bo = 0; bo <= max_Bopp; ++bo) {
                    int k4_lim = std::min(max_k4, max_Btot - bo);
                    for (int m1 = 0; m1 <= cap_z1; ++m1) {
                        int d1_max = std::min(cap_z1 - m1, bo);
                        for (int m3 = 0; m3 <= cap_z3; ++m3)
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4) {
                                    const u256& v = H2[h2_idx(bo, m1, m3, z2, k4)];
                                    if (v.is_zero()) continue;
                                    for (int d1 = 0; d1 <= d1_max; ++d1)
                                        A1[a1_idx(m1 + d1, m3, bo - d1, z2, k4)].add_mul_u64(v, BINOM[m1 + d1][d1]);
                                }
                    }
                }
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int z3 = 0; z3 <= cap_z3; ++z3)
                            for (int k4 = 0; k4 <= max_k4; ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                for (int k5 = 0; k5 <= k5_lim; ++k5) A2[a2_idx(z1, z2, z3, k4, k5)] = u256();
                            }
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int m3 = 0; m3 <= cap_z3; ++m3)
                        for (int B1 = 0; B1 <= max_Bopp; ++B1) {
                            int d3_max = std::min(cap_z3 - m3, B1);
                            int k4_lim = std::min(max_k4, max_Btot - B1);
                            for (int z2 = 0; z2 <= cap_z2; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4) {
                                    const u256& v = A1[a1_idx(z1, m3, B1, z2, k4)];
                                    if (v.is_zero()) continue;
                                    for (int d3 = 0; d3 <= d3_max; ++d3)
                                        A2[a2_idx(z1, z2, m3 + d3, k4, B1 - d3)].add_mul_u64(v, BINOM[m3 + d3][d3]);
                                }
                        }

                // Direct sparse dot over ONLY nonzero (z1, z2, z3, z4) cells!
                const __uint128_t* gh_slot = (gh.active && gh.slot_of[owb] >= 0) ? &gh.data[size_t(gh.slot_of[owb]) * gh.slice] : nullptr;
                const __uint128_t* rh_slot[16]{};
                for (int ri : act_reps) {
                    const HistBuf& rh = *reps[ri];
                    rh_slot[ri] = (rh.slot_of[owb] >= 0) ? &rh.data[size_t(rh.slot_of[owb]) * rh.slice] : nullptr;
                }

                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int z3 = 0; z3 <= cap_z3; ++z3) {
                            int z4_min = std::max(0, F - z2 - 32), z4_max = std::min(32 - z2, F - z1 - z2 - z3);
                            if (z4_min > z4_max) continue;

                            const __uint128_t* gh_row = (gh_slot && z1 < gh.d1 && z2 < gh.d2 && z3 < gh.d3)
                                ? &gh_slot[(((size_t(z1) * gh.d2 + z2) * gh.d3 + z3) * gh.d4)] : nullptr;
                            const __uint128_t* rh_row[16]{};
                            for (int ri : act_reps) {
                                const HistBuf& rh = *reps[ri];
                                if (rh_slot[ri] && z1 < rh.d1 && z2 < rh.d2 && z3 < rh.d3)
                                    rh_row[ri] = &rh_slot[ri][(((size_t(z1) * rh.d2 + z2) * rh.d3 + z3) * rh.d4)];
                            }

                            int nz_z4[33], n_z4 = 0;
                            for (int z4 = z4_min; z4 <= z4_max; ++z4) {
                                bool any = (gh_row && z4 >= gh.z4_lo && z4 <= gh.z4_hi && gh_row[z4 - gh.z4_lo] != 0);
                                if (!any) {
                                    for (int ri : act_reps) {
                                        const HistBuf& rh = *reps[ri];
                                        if (rh_row[ri] && z4 >= rh.z4_lo && z4 <= rh.z4_hi && rh_row[ri][z4 - rh.z4_lo] != 0) {
                                            any = true; break;
                                        }
                                    }
                                }
                                if (any) nz_z4[n_z4++] = z4;
                            }
                            if (n_z4 == 0) continue;

                            u256 dval[33];
                            int z4_hi_nz = nz_z4[n_z4 - 1];
                            for (int k4 = 0; k4 <= std::min(max_k4, z4_hi_nz); ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                int nz_k5[19], n_nz = 0;
                                for (int k5 = 0; k5 <= k5_lim; ++k5)
                                    if (!A2[a2_idx(z1, z2, z3, k4, k5)].is_zero()) nz_k5[n_nz++] = k5;
                                if (!n_nz) continue;
                                for (int iz = 0; iz < n_z4; ++iz) {
                                    int z4 = nz_z4[iz];
                                    if (z4 < k4) continue;
                                    int z5 = F - z1 - z2 - z3 - z4;
                                    u256 inner;
                                    for (int ii = 0; ii < n_nz; ++ii) {
                                        int k5 = nz_k5[ii];
                                        if (k5 > z5) break;
                                        inner.add_mul_u64(A2[a2_idx(z1, z2, z3, k4, k5)], BINOM[z5][k5]);
                                    }
                                    if (!inner.is_zero()) dval[iz].add_mul_u64(inner, BINOM[z4][k4]);
                                }
                            }
                            for (int iz = 0; iz < n_z4; ++iz) {
                                if (dval[iz].is_zero()) continue;
                                int z4 = nz_z4[iz];
                                if (gh_row && z4 >= gh.z4_lo && z4 <= gh.z4_hi) {
                                    __uint128_t hv = gh_row[z4 - gh.z4_lo];
                                    if (hv) out_glob.add_mul_u128(dval[iz], hv);
                                }
                                for (int ri : act_reps) {
                                    const HistBuf& rh = *reps[ri];
                                    if (rh_row[ri] && z4 >= rh.z4_lo && z4 <= rh.z4_hi) {
                                        __uint128_t hv = rh_row[ri][z4 - rh.z4_lo];
                                        if (hv) out_reps[ri].add_mul_u128(dval[iz], hv);
                                    }
                                }
                            }
                        }
            }
        }
    }
}

struct ExactRayResult {
    std::array<u256, 9> Sk;   // S_0..S_8 (WTM)
    u256 exact;               // sum (-1)^k S_k (WTM)
    u256 bonf2;               // S_0 - S_1 + S_2 (WTM)
    std::vector<int> rep_sqs;
    std::vector<std::array<u256, 9>> rep_Sk;
    std::vector<u256> rep_exact;
};

// Runs exact all-8-ray K_far==0 over `sqs` (each weighted `sq_mult` in `Sk`/`exact`),
// plus optional `verify_sqs` (evaluated directly in the SAME trie & V5 pass at weight 0 in `Sk`,
// tracked in `rep_sqs` right after `rep_sqs` for zero-extra-cost direct right-half mirror checks!).
static ExactRayResult run_case000_exact_rays(const std::vector<int>& sqs, uint64_t sq_mult,
                                             const std::vector<int>& rep_sqs_in, bool d1_collapse,
                                             int modea_caps /* -1 = R_1, 1..5 = Mode A fail */,
                                             const std::vector<int>& verify_sqs = {}) {
    auto t0 = std::chrono::steady_clock::now();
    const bool is_modea = (modea_caps >= 1);
    const int min_opp_lb = is_modea ? std::max(0, 8 - 2 * modea_caps) : 0;

    std::vector<int> rep_sqs = rep_sqs_in;
    for (int vsq : verify_sqs) rep_sqs.push_back(vsq);
    std::map<int, int> sq_to_rep;
    for (size_t i = 0; i < rep_sqs.size(); ++i) sq_to_rep[rep_sqs[i]] = int(i);

    // Global 2-Trie (ck=0 & ck=1) sweeping files f = 7, 6, ..., 0 (canonical order for BOTH R_1 & Mode A!)
    struct GEdge {
        const std::vector<FileTrans>* ft;
        uint8_t fz1, fz2, fz3, fz4;  // max pawns in zones 1..4 on this file
        int child;
    };
    struct GNode {
        std::vector<GEdge> edges;
        std::map<DotReq, uint64_t> reqs;  // populated at depth 8
    };
    std::vector<GNode> trie[2];
    trie[0].emplace_back();
    trie[1].emplace_back();

    std::map<std::tuple<int, int, int>, int> key_to_tid;
    std::vector<std::tuple<int, int, int>> tid_keys;
    size_t total_tuples = 0;

    static const int DF[8] = {1, -1, 0, 0, 1, 1, -1, -1};
    static const int DR[8] = {0, 0, 1, -1, 1, -1, 1, -1};

    std::vector<std::pair<int, uint8_t>> all_sqs;
    for (int sk : sqs) all_sqs.push_back({sk, 1});
    for (int sk : verify_sqs) all_sqs.push_back({sk, 0});

    for (auto [sk, add_glob] : all_sqs) {
        int fk = file_of(sk), rk = rank_of(sk);
        int ck_bit = is_light(sk) ? 1 : 0;
        int rep_id = sq_to_rep.count(sk) ? sq_to_rep[sk] : -1;

        uint64_t base_fixed = 1ULL << sk;
        uint64_t no_wpawn = 0;
        if (rk >= 3) {
            if (fk > 0) no_wpawn |= 1ULL << sq_of(fk - 1, rk - 1);
            if (fk < 7) no_wpawn |= 1ULL << sq_of(fk + 1, rk - 1);
        }
        uint8_t zone_of_sq[64]{};
        int base_z0[6]{};
        for (int s = 0; s < 64; ++s) {
            if (s == sk) continue;
            int df = std::abs(file_of(s) - fk), dr = std::abs(rank_of(s) - rk);
            uint8_t z = (df + dr == 1) ? 1
                      : (df == 1 && dr == 1) ? 2
                      : ((df == 1 && dr == 2) || (df == 2 && dr == 1)) ? 3
                      : ((is_light(s) == (ck_bit == 1)) ? 4 : 5);
            zone_of_sq[s] = z;
            base_z0[z]++;
        }

        // Precompute per-file no_wpawn and zone_of_sq[b]
        uint8_t fnw[8]{}, zr[8][6]{};
        for (int f = 0; f < 8; ++f) {
            for (int b = 0; b < 6; ++b) {
                int sq = sq_of(f, b + 2);
                if ((no_wpawn >> sq) & 1ULL) fnw[f] |= uint8_t(1u << b);
                zr[f][b] = zone_of_sq[sq];
            }
        }

        struct RChoice { uint64_t mask; uint8_t active; };
        std::array<std::vector<RChoice>, 8> rch;
        for (int r = 0; r < 8; ++r) {
            rch[r].push_back({0ULL, 0});
            uint64_t pm = 0;
            for (int d = 1; d <= 7; ++d) {
                int nf = fk + DF[r] * d, nr = rk + DR[r] * d;
                if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
                pm |= 1ULL << sq_of(nf, nr);
                if (d >= 2) rch[r].push_back({pm, 1});
            }
        }

        auto& tr = trie[ck_bit];
        auto dfs_ray = [&](auto&& self, int r, uint64_t mask, int ko, int kd) -> void {
            if (r == 8) {
                total_tuples++;
                uint64_t fm = base_fixed | mask;
                int nf = __builtin_popcountll(fm);
                int z0[6];
                std::memcpy(z0, base_z0, sizeof(z0));
                for (uint64_t tmp = mask; tmp; tmp &= tmp - 1) z0[zone_of_sq[__builtin_ctzll(tmp)]]--;

                int cur = 0;
                const bool rev_f = (fk >= 4);
                for (int step = 0; step < 8; ++step) {
                    int f = rev_f ? step : (7 - step);
                    uint8_t ff = 0;
                    uint8_t fz[5]{};
                    for (int b = 0; b < 6; ++b) {
                        int sq = sq_of(f, b + 2);
                        if ((fm >> sq) & 1ULL) ff |= uint8_t(1u << b);
                        else {
                            uint8_t z = zr[f][b];
                            if (z >= 1 && z <= 4) fz[z]++;
                        }
                    }
                    const auto* ft_ptr = &get_file_trans(ff, fnw[f], zr[f], 0, d1_collapse, true, is_modea);
                    int nxt = -1;
                    for (const auto& ed : tr[cur].edges) {
                        if (ed.ft == ft_ptr) { nxt = ed.child; break; }
                    }
                    if (nxt < 0) {
                        nxt = int(tr.size());
                        tr.emplace_back();
                        tr[cur].edges.push_back({ft_ptr, fz[1], fz[2], fz[3], fz[4], nxt});
                    }
                    cur = nxt;
                }
                DotReq dr{uint8_t(ko), uint8_t(kd), uint8_t(nf), uint8_t(z0[1]), uint8_t(z0[2]),
                          uint8_t(z0[3]), uint8_t(z0[4]), int8_t(rep_id), add_glob};
                tr[cur].reqs[dr] += 1ULL;
                auto tk = std::make_tuple(ko, kd, nf);
                if (!key_to_tid.count(tk)) {
                    key_to_tid[tk] = int(tid_keys.size());
                    tid_keys.push_back(tk);
                }
                return;
            }
            for (const auto& c : rch[r]) {
                self(self, r + 1, mask | c.mask, ko + (r < 4 ? c.active : 0), kd + (r >= 4 ? c.active : 0));
            }
        };
        dfs_ray(dfs_ray, 0, 0ULL, 0, 0);
    }

    // Sort tid_keys by (ko, kd, nf) so QrnKernelW caches can be cleared per (ko, kd) group!
    std::sort(tid_keys.begin(), tid_keys.end());
    key_to_tid.clear();
    for (size_t i = 0; i < tid_keys.size(); ++i) key_to_tid[tid_keys[i]] = int(i);

    // Compute exact tight (max_z1, max_z2, max_z3, min_z4, max_z4) bounds per tid & per (rep, tid)!
    const size_t n_tids = tid_keys.size();
    const size_t n_rep = rep_sqs.size();
    std::vector<HistBounds> glob_bounds(n_tids);
    std::vector<std::vector<HistBounds>> rep_bounds(n_rep, std::vector<HistBounds>(n_tids));
    for (int ck_bit = 0; ck_bit < 2; ++ck_bit) {
        for (const auto& nd : trie[ck_bit]) {
            for (const auto& rkv : nd.reqs) {
                const auto& r = rkv.first;
                int tid = key_to_tid[std::make_tuple(int(r.ko), int(r.kd), int(r.nf))];
                if (r.add_glob) glob_bounds[tid].add(r.z1, r.z2, r.z3, r.z4);
                if (r.rep_id >= 0) rep_bounds[r.rep_id][tid].add(r.z1, r.z2, r.z3, r.z4);
            }
        }
    }

    std::vector<HistBuf> glob_hists(n_tids);
    std::vector<std::vector<HistBuf>> rep_hists(n_rep);
    for (size_t tid = 0; tid < n_tids; ++tid) {
        int ko, kd, nf;
        std::tie(ko, kd, nf) = tid_keys[tid];
        glob_hists[tid].init(ko, kd, nf, glob_bounds[tid], min_opp_lb);
    }
    for (size_t ri = 0; ri < n_rep; ++ri) {
        rep_hists[ri].resize(n_tids);
        for (size_t tid = 0; tid < n_tids; ++tid) {
            if (!rep_bounds[ri][tid].empty()) {
                int ko, kd, nf;
                std::tie(ko, kd, nf) = tid_keys[tid];
                rep_hists[ri][tid].init(ko, kd, nf, rep_bounds[ri][tid], min_opp_lb);
            }
        }
    }

    // Phase A: Walk both Global Tries ONCE & scatter into histograms!
    double dp_sec = 0.0, sc_sec = 0.0;
    auto scatter_to_hist = [](HistBuf& h, const DotReq& req, uint64_t mult, const std::vector<MSt>& dp8) {
        const size_t bz = h.z_idx(req.z1, req.z2, req.z3, req.z4);
        const size_t sp1 = size_t(h.d2) * h.d3 * h.d4;
        const size_t sp2 = size_t(h.d3) * h.d4;
        const size_t sp3 = h.d4;
        for (const auto& st : dp8) {
            int s = h.slot_of[(int(st.opp) * 9 + st.wp) * 9 + st.bp];
            if (s < 0) continue;
            size_t off = size_t(s) * h.slice + (bz - st.p1 * sp1 - st.p2 * sp2 - st.p3 * sp3 - st.p4);
            h.data[off] += __uint128_t(st.val) * mult;
        }
    };

    if (!is_modea) {
        // Non-DFA Pawn DP with frozen-zone CSR!
        std::vector<MSt> stack_dp[9];
        static std::vector<uint64_t> buf;
        static std::vector<uint32_t> nact;
        static std::vector<uint32_t> csr_cnt, csr_off, csr_pos;
        static std::vector<MSt> sorted_cur;

        auto step_plain = [&](int step, int cz1, int cz2, int cz3, int cz4,
                              const std::vector<FileTrans>& raw_ft,
                              const std::vector<MSt>& in_cur, std::vector<MSt>& out_cur) {
            out_cur.clear();
            if (in_cur.empty()) return;
            bool fix1 = true, fix2 = true, fix3 = true;
            for (const auto& t : raw_ft) {
                if (t.dp1) fix1 = false;
                if (t.dp2) fix2 = false;
                if (t.dp3) fix3 = false;
            }
            const int d_p4 = std::min(16, cz4) + 1, d_p3 = std::min(8, cz3) + 1;
            const int d_p2 = std::min(4, cz2) + 1, d_p1 = std::min(4, cz1) + 1;
            const int d_o = std::min(8, step + 1) + 1;
            const int f1_dim = fix1 ? d_p1 : 1, f2_dim = fix2 ? d_p2 : 1, f3_dim = fix3 ? d_p3 : 1;
            const int n_fid = f1_dim * f2_dim * f3_dim;
            const int bd1 = fix1 ? 1 : d_p1, bd2 = fix2 ? 1 : d_p2, bd3 = fix3 ? 1 : d_p3, bd4 = d_p4;

            const uint32_t s_p4 = 1, s_p3 = s_p4 * bd4, s_p2 = s_p3 * bd3, s_p1 = s_p2 * bd2;
            const uint32_t s_bp = s_p1 * bd1, s_wp = s_bp * 9, s_o = s_wp * 9, s_buf = s_o * d_o;
            if (buf.size() < s_buf) buf.assign(s_buf, 0);

            struct FastT { uint8_t dw, db; uint32_t d_full, ways; };
            std::vector<FastT> tv;
            tv.reserve(raw_ft.size());
            for (const auto& t : raw_ft) {
                uint32_t d = uint32_t(t.dop) * s_o + uint32_t(t.dw) * s_wp + uint32_t(t.db) * s_bp +
                             (fix1 ? 0u : uint32_t(t.dp1) * s_p1) + (fix2 ? 0u : uint32_t(t.dp2) * s_p2) +
                             (fix3 ? 0u : uint32_t(t.dp3) * s_p3) + uint32_t(t.dp4) * s_p4;
                tv.push_back({t.dw, t.db, d, t.ways});
            }

            csr_cnt.assign(n_fid, 0);
            for (const auto& st : in_cur) {
                int fid = ((fix1 ? st.p1 : 0) * f2_dim + (fix2 ? st.p2 : 0)) * f3_dim + (fix3 ? st.p3 : 0);
                csr_cnt[fid]++;
            }
            csr_off.resize(n_fid + 1); csr_off[0] = 0;
            for (int i = 0; i < n_fid; ++i) csr_off[i + 1] = csr_off[i] + csr_cnt[i];
            csr_pos.assign(csr_off.begin(), csr_off.begin() + n_fid);
            sorted_cur.resize(csr_off[n_fid]);
            for (const auto& st : in_cur) {
                int fid = ((fix1 ? st.p1 : 0) * f2_dim + (fix2 ? st.p2 : 0)) * f3_dim + (fix3 ? st.p3 : 0);
                sorted_cur[csr_pos[fid]++] = st;
            }

            uint64_t* const bp_ptr = buf.data();
            const FastT* t_beg = tv.data();
            const FastT* t_end = t_beg + tv.size();

            for (int fid = 0; fid < n_fid; ++fid) {
                if (csr_off[fid + 1] == csr_off[fid]) continue;
                int ft_id = fid;
                const int fp3 = fix3 ? (ft_id % f3_dim) : 0; ft_id /= f3_dim;
                const int fp2 = fix2 ? (ft_id % f2_dim) : 0; ft_id /= f2_dim;
                const int fp1 = fix1 ? ft_id : 0;
                nact.clear();
                for (uint32_t p = csr_off[fid], pe = csr_off[fid + 1]; p < pe; ++p) {
                    const auto& st = sorted_cur[p];
                    const int rw = 8 - st.wp, rb = 8 - st.bp;
                    const uint64_t sval = st.val;
                    const uint32_t base_idx = uint32_t(st.opp) * s_o +
                                              ((((uint32_t(st.wp) * 9 + st.bp) * bd1 + (fix1 ? 0u : uint32_t(st.p1))) * bd2 +
                                                (fix2 ? 0u : uint32_t(st.p2))) * bd3 + (fix3 ? 0u : uint32_t(st.p3))) * bd4 + st.p4;
                    for (const FastT* tp = t_beg; tp < t_end; ++tp) {
                        if (tp->dw > rw) break;
                        if (tp->db > rb) continue;
                        const uint32_t nidx = base_idx + tp->d_full;
                        if (bp_ptr[nidx] == 0) nact.push_back(nidx);
                        bp_ptr[nidx] += sval * tp->ways;
                    }
                }
                out_cur.reserve(out_cur.size() + nact.size());
                for (uint32_t nidx : nact) {
                    const uint64_t v = bp_ptr[nidx];
                    bp_ptr[nidx] = 0;
                    HARD_CHECK(v < (1ULL << 59), "plain pawn DP bound");
                    uint32_t u = nidx;
                    uint8_t p4 = uint8_t(u % bd4); u /= bd4;
                    uint8_t p3 = fix3 ? uint8_t(fp3) : uint8_t(u % bd3); if (!fix3) u /= bd3;
                    uint8_t p2 = fix2 ? uint8_t(fp2) : uint8_t(u % bd2); if (!fix2) u /= bd2;
                    uint8_t p1 = fix1 ? uint8_t(fp1) : uint8_t(u % bd1); if (!fix1) u /= bd1;
                    uint8_t bp = uint8_t(u % 9); u /= 9;
                    uint8_t wp = uint8_t(u % 9); u /= 9;
                    uint8_t no = uint8_t(u);
                    if (step == 7 && (no > wp || no > bp)) continue;
                    out_cur.push_back({0, no, wp, bp, p1, p2, p3, p4, v});
                }
            }
        };

        for (int ck_bit = 0; ck_bit < 2; ++ck_bit) {
            if (trie[ck_bit][0].edges.empty()) continue;
            stack_dp[0].clear();
            stack_dp[0].push_back({0, 0, 0, 0, 0, 0, 0, 0, 1ULL});
            auto walk = [&](auto&& self, int node, int step, int cz1, int cz2, int cz3, int cz4) -> void {
                const auto& nd = trie[ck_bit][node];
                if (step == 8) {
                    auto ts0 = std::chrono::steady_clock::now();
                    for (const auto& rkv : nd.reqs) {
                        const auto& req = rkv.first;
                        uint64_t mult = rkv.second;
                        int tid = key_to_tid[std::make_tuple(int(req.ko), int(req.kd), int(req.nf))];
                        if (req.add_glob) scatter_to_hist(glob_hists[tid], req, mult, stack_dp[8]);
                        if (req.rep_id >= 0) scatter_to_hist(rep_hists[req.rep_id][tid], req, mult, stack_dp[8]);
                    }
                    sc_sec += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
                    return;
                }
                for (const auto& ed : nd.edges) {
                    auto tp0 = std::chrono::steady_clock::now();
                    int nz1 = cz1 + ed.fz1, nz2 = cz2 + ed.fz2, nz3 = cz3 + ed.fz3, nz4 = cz4 + ed.fz4;
                    step_plain(step, nz1, nz2, nz3, nz4, *ed.ft, stack_dp[step], stack_dp[step + 1]);
                    dp_sec += std::chrono::duration<double>(std::chrono::steady_clock::now() - tp0).count();
                    self(self, ed.child, step + 1, nz1, nz2, nz3, nz4);
                }
            };
            walk(walk, 0, 0, 0, 0, 0, 0);
        }
    } else {
        // Mode A DFA Pawn DP with frozen-zone CSR + inv_srcs!
        std::vector<MSt> stack_dp[9];
        for (int ck_bit = 0; ck_bit < 2; ++ck_bit) {
            if (trie[ck_bit][0].edges.empty()) continue;
            stack_dp[0].clear();
            stack_dp[0].push_back({0, 0, 0, 0, 0, 0, 0, 0, 1ULL});
            auto walk = [&](auto&& self, int node, int step, int cz1, int cz2, int cz3, int cz4) -> void {
                const auto& nd = trie[ck_bit][node];
                if (step == 8) {
                    if (stack_dp[8].empty()) return;
                    auto ts0 = std::chrono::steady_clock::now();
                    for (const auto& rkv : nd.reqs) {
                        const auto& req = rkv.first;
                        uint64_t mult = rkv.second;
                        int tid = key_to_tid[std::make_tuple(int(req.ko), int(req.kd), int(req.nf))];
                        if (req.add_glob) scatter_to_hist(glob_hists[tid], req, mult, stack_dp[8]);
                        if (req.rep_id >= 0) scatter_to_hist(rep_hists[req.rep_id][tid], req, mult, stack_dp[8]);
                    }
                    sc_sec += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
                    return;
                }
                for (const auto& ed : nd.edges) {
                    auto tp0 = std::chrono::steady_clock::now();
                    int nz1 = cz1 + ed.fz1, nz2 = cz2 + ed.fz2, nz3 = cz3 + ed.fz3, nz4 = cz4 + ed.fz4;
                    modea_dp_one_step(modea_caps, step, 1, 8, 0, nz1, nz2, nz3, nz4, *ed.ft,
                                      stack_dp[step], stack_dp[step + 1]);
                    dp_sec += std::chrono::duration<double>(std::chrono::steady_clock::now() - tp0).count();
                    if (!stack_dp[step + 1].empty())
                        self(self, ed.child, step + 1, nz1, nz2, nz3, nz4);
                }
            };
            walk(walk, 0, 0, 0, 0, 0, 0);
        }
    }

    // Phase B: Direct-dot each (ko, kd, nf) grouped by (ko, kd), clearing QrnKernelW between groups!
    auto tv0 = std::chrono::steady_clock::now();
    ExactRayResult res;
    res.rep_sqs = rep_sqs;
    res.rep_Sk.resize(n_rep);
    res.rep_exact.resize(n_rep);

    int prev_ko = -1, prev_kd = -1;
    std::vector<const HistBuf*> rep_ptrs(n_rep);
    std::vector<u256> rep_dots(n_rep);
    for (size_t tid = 0; tid < n_tids; ++tid) {
        int ko, kd, nf;
        std::tie(ko, kd, nf) = tid_keys[tid];
        if (ko != prev_ko || kd != prev_kd) {
            clear_qrn_w_caches();
            prev_ko = ko;
            prev_kd = kd;
        }
        auto& gh = glob_hists[tid];
        if (d1_collapse) gh.backward_suffix_sum_opp(min_opp_lb);
        for (size_t ri = 0; ri < n_rep; ++ri) {
            if (rep_hists[ri][tid].active) {
                if (d1_collapse) rep_hists[ri][tid].backward_suffix_sum_opp(min_opp_lb);
                rep_ptrs[ri] = &rep_hists[ri][tid];
            } else {
                rep_ptrs[ri] = nullptr;
            }
            rep_dots[ri] = u256();
        }
        u256 gdot;
        dot_compact_v5(ko, kd, nf, modea_caps, gh, rep_ptrs, gdot, rep_dots);
        res.Sk[ko + kd] += gdot.mul_u64(sq_mult);
        for (size_t ri = 0; ri < n_rep; ++ri) {
            if (rep_ptrs[ri]) res.rep_Sk[ri][ko + kd] += rep_dots[ri];
        }
        // Free histogram memory immediately after processing this tid!
        std::vector<__uint128_t>().swap(gh.data);
        for (size_t ri = 0; ri < n_rep; ++ri)
            if (rep_ptrs[ri]) std::vector<__uint128_t>().swap(rep_hists[ri][tid].data);
    }
    clear_qrn_w_caches();
    double v5_sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - tv0).count();

    auto finalize = [](const std::array<u256, 9>& Sk, u256& ex, u256& b2) {
        u256 pos, neg;
        for (int k = 0; k <= 8; ++k) {
            if ((k & 1) == 0) pos += Sk[k];
            else neg += Sk[k];
        }
        ex = pos - neg;
        b2 = (Sk[0] + Sk[2]) - Sk[1];
    };
    finalize(res.Sk, res.exact, res.bonf2);
    for (size_t ri = 0; ri < n_rep; ++ri) {
        u256 dummy_b2;
        finalize(res.rep_Sk[ri], res.rep_exact[ri], dummy_b2);
    }

    double tot_sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("# exact_rays_timing sqs=%zu mult=%llu d1=%d modea_caps=%d tuples=%zu tids=%zu trie=(%zu,%zu) tot=%.2fs (dp=%.2fs sc=%.2fs v5=%.2fs)\n",
                sqs.size(), (unsigned long long)sq_mult, d1_collapse ? 1 : 0, modea_caps,
                total_tuples, n_tids, trie[0].size(), trie[1].size(), tot_sec, dp_sec, sc_sec, v5_sec);
    std::fflush(stdout);
    return res;
}

// ============================================================================
// Printing & Unit Tests
// ============================================================================
static void print_subcase_result(const SubcaseResult& r, const char* tag) {
    int idx = 0;
    for (const auto& wc : WCASTS) {
        for (const auto& bc : BCASTS) {
            for (int fp = 0; fp <= 1; ++fp) {
                std::printf("SUBCASE %s %s %s %d %s\n", tag, wc.name.c_str(), bc.name.c_str(), fp,
                            r.sub[idx++].to_string().c_str());
            }
        }
    }
    for (int fwr = 0; fwr <= 2; ++fwr)
        for (int fbr = 0; fbr <= 2; ++fbr)
            for (int fp = 0; fp <= 1; ++fp)
                std::printf("CASE18 %s %d%d%d %s\n", tag, fwr, fbr, fp,
                            r.agg18[case18_idx(fwr, fbr, fp)].to_string().c_str());
    std::printf("WTM_TOTAL %s %s\n", tag, r.wtm_total.to_string().c_str());
    std::printf("WTM_OTHER31 %s %s\n", tag, r.wtm_other31.to_string().c_str());
    std::printf("GRAND_TOTAL %s %s\n", tag, (r.wtm_total + r.wtm_total).to_string().c_str());
    std::fflush(stdout);
}

static void run_unit_tests() {
    std::printf("=== RUNNING BUILT-IN UNIT TESTS ===\n");
    // 1. u256 arithmetic checks
    {
        u256 a(1000000000000000000ULL);
        a = a.mul_u64(1000000000000000000ULL);  // 10^36
        u256 b = a.mul_u64(1000000000ULL);      // 10^45
        HARD_CHECK(b.to_string() == "1000000000000000000000000000000000000000000000", "u256 10^45");
        u256 c;
        __uint128_t big128 = (__uint128_t(1) << 70) + 123456789ULL;
        c.add_mul_u128(b, big128);
        u256 d = b.mul_u128(big128);
        HARD_CHECK(c == d, "u256 add_mul_u128 vs mul_u128 with 3-limb a");
        u256 e = c - d;
        HARD_CHECK(e.is_zero(), "u256 sub zero");
        // Verify add_mul_u128_u128 against u256(x).mul_u128(y) on high-bit 128-bit values!
        __uint128_t x128 = (__uint128_t(0xFEDCBA9876543210ULL) << 64) | 0x0123456789ABCDEFULL;
        __uint128_t y128 = (__uint128_t(0x0000123456789ABCULL) << 64) | 0xFEDCBA9876543211ULL;
        u256 p1(12345ULL);
        p1.add_mul_u128_u128(x128, y128);
        u256 p2(12345ULL);
        p2 += u256(x128).mul_u128(y128);
        HARD_CHECK(p1 == p2, "add_mul_u128_u128 exact match");
        std::printf("TEST 1 (u256 arithmetic incl. 3-limb add_mul_u128 & add_mul_u128_u128): PASS\n");
    }

    // 2. Mode A DFAs vs naive O(8^2) DP + L-R reversal invariance on 10,000 random 8-file strings
    {
        std::mt19937 rng(20261209u);
        for (int t = 0; t < 10000; ++t) {
            uint8_t seq[8], rev[8];
            for (int f = 0; f < 8; ++f) {
                seq[f] = uint8_t(rng() % 7);
                rev[7 - f] = seq[f];
            }
            int mk = naive_mode_a_mink(seq);
            int mkr = naive_mode_a_mink(rev);
            HARD_CHECK(mk == mkr && mk >= 0 && mk <= 6, "Mode A naive reversal / bound");
            for (int c = 1; c <= 5; ++c) {
                int s1 = 0, s2 = 0;
                for (int f = 0; f < 8; ++f) {
                    s1 = g_modea_dfa[c].trans[f][s1][seq[f]];
                    s2 = g_modea_dfa[c].trans[f][s2][rev[f]];
                }
                int exp = (mk > c) ? 1 : 0;
                HARD_CHECK(s1 == exp && s2 == exp, "Mode A DFA mismatch vs naive");
            }
        }
        std::printf("TEST 2 (Mode A DFAs caps=1..5 vs naive + L-R reversal, 10000 trials): PASS\n");
    }

    // 3. Mode A PASS + FAIL == ALL conservation on a1 and d4 (local, caps=1..5)
    {
        for (int sk : {sq_of(0, 1), sq_of(3, 4)}) {
            EpBranch noep{-1, -1, 0ULL};
            GeomSetup g = make_local_geom(WCASTS[0], BCASTS[0], 0, noep, sk);
            for (int caps = 1; caps <= 5; ++caps) {
                CompactV5 tab;
                build_compact_v5(0, 0, 0, 0, 0, 1, caps, true, tab);
                u256 all_v = eval_local_geom(g, 0, noep, true, true, tab);
                u256 pass_v = eval_local_modea_geom(g, 0, noep, caps, 0, tab);
                u256 fail_v = eval_local_modea_geom(g, 0, noep, caps, 1, tab);
                HARD_CHECK(pass_v + fail_v == all_v, "Mode A PASS+FAIL != ALL conservation");
            }
        }
        std::printf("TEST 3 (Mode A PASS+FAIL==ALL conservation on a1 & d4, caps=1..5): PASS\n");
    }

    // 4. Exact (-, -, EP) D1 L-R symmetry: S(bf=0)==S(bf=7) and S(bf=1)==S(bf=6) (Branch L + R)!
    {
        CompactV5 tab;
        build_compact_v5(0, 0, 1, 0, 0, 5, -1, true, tab);
        auto eval_bf = [&](int bf) -> u256 {
            u256 s;
            std::vector<EpBranch> brs;
            if (bf == 0) brs.push_back({1, 0, 0ULL});
            else if (bf == 7) brs.push_back({6, 7, 0ULL});
            else {
                brs.push_back({bf - 1, bf, 0ULL});
                brs.push_back({bf + 1, bf, 1ULL << sq_of(bf - 1, 5)});
            }
            for (const auto& ep : brs) {
                for (int sk = 0; sk < 64; ++sk) {
                    GeomSetup g = make_local_geom(WCASTS[0], BCASTS[0], 1, ep, sk);
                    if (!g.valid) continue;
                    s += eval_local_geom(g, 1, ep, true, true, tab);
                }
            }
            return s;
        };
        u256 b0 = eval_bf(0), b7 = eval_bf(7);
        u256 b1 = eval_bf(1), b6 = eval_bf(6);
        HARD_CHECK(b0 == b7, "D1 EP L-R symmetry bf=0 vs bf=7");
        HARD_CHECK(b1 == b6, "D1 EP L-R symmetry bf=1 vs bf=6");
        std::printf("TEST 4 (D1 EP disjoint L+R L-R symmetry bf=0==7 & bf=1==6): PASS\n");
        std::printf("  bf=0/7: %s\n  bf=1/6: %s\n", b0.to_string().c_str(), b1.to_string().c_str());
    }

    // 5. Direct right-half mirror check on a1 vs h1 for exact 8-ray K_far==0 (urpos & D1 + Mode A)
    {
        auto ru = run_case000_exact_rays({sq_of(0, 1)}, 1, {}, false, -1, {sq_of(7, 1)});
        for (int k = 0; k <= 8; ++k) HARD_CHECK(ru.Sk[k] == ru.rep_Sk[0][k], "a1==h1 urpos Sk");
        // Verify against exact 033 published a1 numbers!
        HARD_CHECK(ru.Sk[0].to_string() == "28923324877690286394847351354957169813914020", "033 a1 U");
        HARD_CHECK(ru.Sk[1].to_string() == "10987919011612103868472744629475349654195601", "033 a1 S1");
        HARD_CHECK(ru.Sk[2].to_string() == "1308099174808886517999896576784307153433937",  "033 a1 S2");
        HARD_CHECK(ru.bonf2.to_string() == "19243505040887069044374503302266127313152356", "033 a1 B2");

        auto rd = run_case000_exact_rays({sq_of(0, 1)}, 1, {}, true, -1, {sq_of(7, 1)});
        for (int k = 0; k <= 8; ++k) HARD_CHECK(rd.Sk[k] == rd.rep_Sk[0][k], "a1==h1 D1 Sk");
        auto rm = run_case000_exact_rays({sq_of(0, 1)}, 1, {}, true, 4, {sq_of(7, 1)});
        for (int k = 0; k <= 8; ++k) HARD_CHECK(rm.Sk[k] == rm.rep_Sk[0][k], "a1==h1 ModeA4 Sk");
        std::printf("TEST 5 (033 a1 U/S1/S2/B2 exact match + direct a1==h1 exact 8-ray & ModeA4): PASS\n");
    }
    std::printf("=== ALL 5 BUILT-IN UNIT TESTS PASSED ===\n");
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    SetProcessAffinityMask(GetCurrentProcess(), 1);
    init_comb();
    build_modea_dfas();

    bool d1_collapse = true;
    bool is_head = true;
    std::string mode = "";
    std::string scope = "all";
    std::string single_sq = "";
    bool test_unit = false;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--d1") d1_collapse = true;
        else if (a == "--urpositions") d1_collapse = false;
        else if (a == "--tables" && i + 1 < argc) {
            std::string t = argv[++i];
            if (t == "head") is_head = true;
            else if (t == "cpr") is_head = false;
            else HARD_CHECK(false, "bad --tables");
        } else if (a == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (a == "--scope" && i + 1 < argc) scope = argv[++i];
        else if (a == "--single-sq" && i + 1 < argc) single_sq = argv[++i];
        else if (a == "--test-unit") test_unit = true;
        else {
            std::fprintf(stderr, "Unknown arg: %s\n", a.c_str());
            return 1;
        }
    }

    if (test_unit) {
        run_unit_tests();
        return 0;
    }

    auto t_start = std::chrono::steady_clock::now();
    std::printf("# hybrid_counter mode=%s d1=%d tables=%s scope=%s single_sq=%s\n",
                mode.c_str(), d1_collapse ? 1 : 0, is_head ? "head" : "cpr",
                scope.c_str(), single_sq.c_str());
    std::fflush(stdout);

    if (!single_sq.empty()) {
        int sk = parse_sq(single_sq);
        if (mode == "exact_ntm") {
            auto r = run_case000_exact_rays({sk}, 1, {}, d1_collapse, -1);
            for (int k = 0; k <= 8; ++k)
                std::printf("SQ_SK %s S_%d %s\n", single_sq.c_str(), k, r.Sk[k].to_string().c_str());
            std::printf("SQ_B2 %s %s\n", single_sq.c_str(), r.bonf2.to_string().c_str());
            std::printf("SQ_EXACT %s %s\n", single_sq.c_str(), r.exact.to_string().c_str());
        } else if (mode == "exact_ntm_modea") {
            HARD_CHECK(d1_collapse, "exact_ntm_modea requires --d1");
            auto r1 = run_case000_exact_rays({sk}, 1, {}, true, -1);
            u256 tot_fail;
            for (int c = 1; c <= 5; ++c) {
                auto rf = run_case000_exact_rays({sk}, 1, {}, true, c);
                std::printf("SQ_FAIL_CAPS %s c=%d U_fail=%s EXACT_fail=%s\n",
                            single_sq.c_str(), c, rf.Sk[0].to_string().c_str(), rf.exact.to_string().c_str());
                tot_fail += rf.exact;
            }
            u256 pass = r1.exact - tot_fail;
            std::printf("SQ_R1 %s %s\nSQ_FAIL_TOT %s %s\nSQ_R2 %s %s\n",
                        single_sq.c_str(), r1.exact.to_string().c_str(),
                        single_sq.c_str(), tot_fail.to_string().c_str(),
                        single_sq.c_str(), pass.to_string().c_str());
        } else {
            HARD_CHECK(false, "unsupported --single-sq mode");
        }
        std::printf("ELAPSED_SEC %.3f\n", std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count());
        return 0;
    }

    if (mode == "bc") {
        auto r = run_all32_bc(d1_collapse, is_head);
        print_subcase_result(r, d1_collapse ? "D1_BC" : (is_head ? "UR_BC_HEAD" : "UR_BC_CPR"));
    } else if (mode == "local") {
        auto r = run_all32_local(d1_collapse, is_head, false);
        print_subcase_result(r, d1_collapse ? "D1_LOCAL" : (is_head ? "UR_LOCAL_HEAD" : "UR_LOCAL_CPR"));
        for (int sk = 0; sk < 64; ++sk)
            std::printf("CASE000_SK %s %s\n", sq_name(sk).c_str(), r.c000_sk[sk].to_string().c_str());
    } else if (mode == "local_modea") {
        HARD_CHECK(d1_collapse, "local_modea requires --d1");
        auto loc = run_all32_local(true, true, false);
        std::array<u256, 6> fcaps;
        auto r = run_all32_local_modea(loc, false, fcaps);
        for (int c = 1; c <= 5; ++c)
            std::printf("LOCAL_MODEA_FAIL_WTM caps=%d %s\n", c, fcaps[c].to_string().c_str());
        print_subcase_result(r, "D1_LOCAL_MODEA");
        for (int sk = 0; sk < 64; ++sk)
            std::printf("CASE000_SK %s %s\n", sq_name(sk).c_str(), r.c000_sk[sk].to_string().c_str());
    } else if (mode == "exact_ntm") {
        std::vector<int> left32;
        for (int r = 1; r <= 8; ++r)
            for (int f = 0; f < 4; ++f) left32.push_back(sq_of(f, r));
        std::vector<int> reps = {sq_of(0, 1), sq_of(1, 2), sq_of(0, 4), sq_of(3, 4),
                                 sq_of(3, 7), sq_of(0, 8), sq_of(3, 8)};
        std::vector<int> verify = {sq_of(7, 1), sq_of(4, 4)};
        auto r000 = run_case000_exact_rays(left32, 2, reps, d1_collapse, -1, verify);

        // Direct non-mirrored right-half mirror verification (h1 == a1, e4 == d4)!
        const size_t ih1 = reps.size(), ie4 = reps.size() + 1;
        for (int k = 0; k <= 8; ++k) {
            HARD_CHECK(r000.rep_Sk[ih1][k] == r000.rep_Sk[0][k], "exact_ntm direct mirror h1 != a1");
            HARD_CHECK(r000.rep_Sk[ie4][k] == r000.rep_Sk[3][k], "exact_ntm direct mirror e4 != d4");
        }
        std::printf("MIRROR_CHECK h1==a1 PASS %s\n", r000.rep_exact[ih1].to_string().c_str());
        std::printf("MIRROR_CHECK e4==d4 PASS %s\n", r000.rep_exact[ie4].to_string().c_str());

        for (int k = 0; k <= 8; ++k)
            std::printf("CASE000_WTM_S %d %s\n", k, r000.Sk[k].to_string().c_str());
        std::printf("CASE000_WTM_B2 %s\n", r000.bonf2.to_string().c_str());
        std::printf("CASE000_WTM_EXACT %s\n", r000.exact.to_string().c_str());
        for (size_t ri = 0; ri < reps.size(); ++ri) {
            std::printf("REP_SK %s EXACT=%s U=%s S1=%s S2=%s S3=%s S4=%s\n",
                        sq_name(reps[ri]).c_str(), r000.rep_exact[ri].to_string().c_str(),
                        r000.rep_Sk[ri][0].to_string().c_str(), r000.rep_Sk[ri][1].to_string().c_str(),
                        r000.rep_Sk[ri][2].to_string().c_str(), r000.rep_Sk[ri][3].to_string().c_str(),
                        r000.rep_Sk[ri][4].to_string().c_str());
        }

        if (scope == "all") {
            auto loc31 = run_all32_local(d1_collapse, is_head, true);
            loc31.sub[0] = r000.exact;
            loc31.agg18[0] = r000.exact;
            loc31.wtm_total = r000.exact + loc31.wtm_other31;
            print_subcase_result(loc31, d1_collapse ? "D1_R1_EXACT_NTM" : "UR_EXACT_NTM");
        }
    } else if (mode == "exact_ntm_modea") {
        HARD_CHECK(d1_collapse, "exact_ntm_modea requires --d1");
        std::vector<int> left32;
        for (int r = 1; r <= 8; ++r)
            for (int f = 0; f < 4; ++f) left32.push_back(sq_of(f, r));
        std::vector<int> reps = {sq_of(0, 1), sq_of(1, 2), sq_of(0, 4), sq_of(3, 4),
                                 sq_of(3, 7), sq_of(0, 8), sq_of(3, 8)};
        std::vector<int> verify = {sq_of(7, 1), sq_of(4, 4)};
        const size_t ih1 = reps.size(), ie4 = reps.size() + 1;

        // 1. Exact R_1 on case 000 (with direct mirror check h1==a1, e4==d4 in same pass)
        auto r1_000 = run_case000_exact_rays(left32, 2, reps, true, -1, verify);
        for (int k = 0; k <= 8; ++k) {
            HARD_CHECK(r1_000.rep_Sk[ih1][k] == r1_000.rep_Sk[0][k], "r1 direct mirror h1 != a1");
            HARD_CHECK(r1_000.rep_Sk[ie4][k] == r1_000.rep_Sk[3][k], "r1 direct mirror e4 != d4");
        }
        std::printf("MIRROR_CHECK_R1 h1==a1 e4==d4 PASS\n");
        for (int k = 0; k <= 8; ++k)
            std::printf("CASE000_R1_WTM_S %d %s\n", k, r1_000.Sk[k].to_string().c_str());
        std::printf("CASE000_R1_WTM_B2 %s\n", r1_000.bonf2.to_string().c_str());
        for (size_t ri = 0; ri < reps.size(); ++ri) {
            std::printf("REP_SK_R1 %s EXACT=%s U=%s S1=%s S2=%s S3=%s S4=%s\n",
                        sq_name(reps[ri]).c_str(), r1_000.rep_exact[ri].to_string().c_str(),
                        r1_000.rep_Sk[ri][0].to_string().c_str(), r1_000.rep_Sk[ri][1].to_string().c_str(),
                        r1_000.rep_Sk[ri][2].to_string().c_str(), r1_000.rep_Sk[ri][3].to_string().c_str(),
                        r1_000.rep_Sk[ri][4].to_string().c_str());
        }

        // 2. Exact Mode A failures (caps = 1..5) on case 000 with exact 8-ray K_far == 0!
        std::array<u256, 9> fail_Sk_tot;
        u256 fail_exact_tot;
        std::vector<u256> rep_fail_tot(reps.size());
        for (int c = 1; c <= 5; ++c) {
            auto rf = run_case000_exact_rays(left32, 2, reps, true, c, verify);
            HARD_CHECK(rf.rep_exact[ih1] == rf.rep_exact[0], "modea direct mirror h1 != a1");
            HARD_CHECK(rf.rep_exact[ie4] == rf.rep_exact[3], "modea direct mirror e4 != d4");
            std::printf("CASE000_MODEA_FAIL caps=%d U_fail=%s S1_fail=%s S2_fail=%s EXACT_fail=%s MIRROR_PASS\n",
                        c, rf.Sk[0].to_string().c_str(), rf.Sk[1].to_string().c_str(),
                        rf.Sk[2].to_string().c_str(), rf.exact.to_string().c_str());
            for (int k = 0; k <= 8; ++k) fail_Sk_tot[k] += rf.Sk[k];
            fail_exact_tot += rf.exact;
            for (size_t ri = 0; ri < reps.size(); ++ri) rep_fail_tot[ri] += rf.rep_exact[ri];
        }

        u256 r2_000_wtm = r1_000.exact - fail_exact_tot;
        std::printf("CASE000_R1_WTM %s\n", r1_000.exact.to_string().c_str());
        std::printf("CASE000_MODEA_FAIL_WTM_TOT %s\n", fail_exact_tot.to_string().c_str());
        std::printf("CASE000_R2_WTM %s\n", r2_000_wtm.to_string().c_str());
        for (int k = 0; k <= 8; ++k)
            std::printf("CASE000_R2_WTM_S %d %s\n", k, (r1_000.Sk[k] - fail_Sk_tot[k]).to_string().c_str());
        for (size_t ri = 0; ri < reps.size(); ++ri) {
            u256 r2_sq = r1_000.rep_exact[ri] - rep_fail_tot[ri];
            std::printf("REP_SK_R2 %s R1=%s FAIL=%s R2=%s\n",
                        sq_name(reps[ri]).c_str(), r1_000.rep_exact[ri].to_string().c_str(),
                        rep_fail_tot[ri].to_string().c_str(), r2_sq.to_string().c_str());
        }

        // 3. Remaining 31 castling/EP subcases under R_0 (for R_1) and R_0A (for R_2) when scope=="all"
        if (scope == "all") {
            auto loc31 = run_all32_local(true, true, true);
            {
                SubcaseResult r1_full = loc31;
                r1_full.sub[0] = r1_000.exact;
                r1_full.agg18[0] = r1_000.exact;
                r1_full.wtm_total = r1_000.exact + loc31.wtm_other31;
                print_subcase_result(r1_full, "D1_R1_EXACT_NTM");
            }
            std::array<u256, 6> fcaps31;
            auto r0a_31 = run_all32_local_modea(loc31, true, fcaps31);
            for (int c = 1; c <= 5; ++c)
                std::printf("OTHER31_MODEA_FAIL_WTM caps=%d %s\n", c, fcaps31[c].to_string().c_str());

            r0a_31.sub[0] = r2_000_wtm;
            r0a_31.agg18[0] = r2_000_wtm;
            r0a_31.wtm_total = r2_000_wtm + r0a_31.wtm_other31;
            print_subcase_result(r0a_31, "D1_R2_EXACT_NTM_MODEA");
        }
    } else {
        HARD_CHECK(false, "unknown --mode");
    }

    std::printf("ELAPSED_SEC %.3f\n", std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count());
    return 0;
}
