// Experiment 036 (Task 5b): Exact 256-bit Unsigned Integer Counter for:
//   1. A2: Exact Bonferroni-2 distant-ray exclusion across ALL 32 (wc, bc, ep) subcases
//      (18 aggregated Tromp WTM cases), BOTH head (e7882b7) and cpr tables, with FAR_DP +
//      deferred TableV5 dot optimization.
//   2. Mode B (and Mode A milestone): Exact 7-role 8-file Pawn-Column Chain DFA exclusion
//      for wMiss + bMiss <= 4 (14 non-trivial (wM, bM) pairs; (0,0) has 0 failures) on case 000,
//      via exact subtraction B2(U') = B2(U) - (|U_fail| - S1(U_fail) + S2(U_fail)),
//      with right-to-left Myhill-Nerode minimized DFAs, precomputed R_PRE right-prefix DP,
//      opp >= max(0, 8 - 2*(wM+bM)) exact pruning, and deferred TableV5_wb dot.
//
// Hard rules:
//   - Calls SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS) on startup.
//   - Strictly single-threaded (1 thread).
//   - Exact 256-bit unsigned integers with non-removable HARD_CHECK overflow/underflow aborts.
//   - Zero floating-point arithmetic in any exact count.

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
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_map>
#include <vector>

#define HARD_CHECK(cond, msg)                                                                  \
    do {                                                                                       \
        if (!(cond)) {                                                                         \
            std::fprintf(stderr, "FATAL CHECK FAILED (%s:%d): %s\n", __FILE__, __LINE__, msg); \
            std::abort();                                                                      \
        }                                                                                      \
    } while (0)

// ============================================================================
// Exact 256-bit unsigned integer with mandatory overflow/underflow checks
// ============================================================================
struct u256 {
    uint64_t w[4];  // little-endian

    constexpr u256() : w{0, 0, 0, 0} {}
    constexpr explicit u256(uint64_t v) : w{v, 0, 0, 0} {}
    constexpr explicit u256(__uint128_t v)
        : w{static_cast<uint64_t>(v), static_cast<uint64_t>(v >> 64), 0, 0} {}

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
        __uint128_t carry = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t s = static_cast<__uint128_t>(w[i]) + o.w[i] + carry;
            w[i] = static_cast<uint64_t>(s);
            carry = s >> 64;
        }
        HARD_CHECK(carry == 0, "u256 addition overflow");
        return *this;
    }
    inline u256 operator+(const u256& o) const { u256 r = *this; r += o; return r; }

    inline u256& operator-=(const u256& o) {
        HARD_CHECK(*this >= o, "u256 subtraction underflow");
        uint64_t borrow = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t a = w[i];
            __uint128_t b = static_cast<__uint128_t>(o.w[i]) + borrow;
            if (a >= b) { w[i] = static_cast<uint64_t>(a - b); borrow = 0; }
            else { w[i] = static_cast<uint64_t>(((__uint128_t(1) << 64) + a) - b); borrow = 1; }
        }
        HARD_CHECK(borrow == 0, "u256 subtraction borrow");
        return *this;
    }
    inline u256 operator-(const u256& o) const { u256 r = *this; r -= o; return r; }

    inline u256 mul_u64(uint64_t m) const {
        if (m == 0 || is_zero()) return u256();
        if (m == 1) return *this;
        u256 r;
        __uint128_t carry = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t p = static_cast<__uint128_t>(w[i]) * m + carry;
            r.w[i] = static_cast<uint64_t>(p);
            carry = p >> 64;
        }
        HARD_CHECK(carry == 0, "u256::mul_u64 overflow");
        return r;
    }

    inline void add_mul_u64(const u256& a, uint64_t m) {
        if (m == 0 || a.is_zero()) return;
        if (m == 1) { *this += a; return; }
        __uint128_t carry = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t p = static_cast<__uint128_t>(a.w[i]) * m + w[i] + carry;
            w[i] = static_cast<uint64_t>(p);
            carry = p >> 64;
        }
        HARD_CHECK(carry == 0, "u256::add_mul_u64 overflow");
    }

    inline u256 mul_u128(__uint128_t m) const {
        if (m == 0 || is_zero()) return u256();
        uint64_t lo = static_cast<uint64_t>(m);
        uint64_t hi = static_cast<uint64_t>(m >> 64);
        if (hi == 0) return mul_u64(lo);
        u256 r = mul_u64(lo);
        HARD_CHECK(w[3] == 0, "u256::mul_u128 overflow (w[3]!=0 with hi!=0)");
        __uint128_t carry = 0;
        for (int i = 0; i < 3; ++i) {
            __uint128_t p = static_cast<__uint128_t>(w[i]) * hi + r.w[i + 1] + carry;
            r.w[i + 1] = static_cast<uint64_t>(p);
            carry = p >> 64;
        }
        HARD_CHECK(carry == 0, "u256::mul_u128 overflow");
        return r;
    }

    inline void add_mul_u128(const u256& a, __uint128_t m) {
        if (m == 0 || a.is_zero()) return;
        uint64_t hi = static_cast<uint64_t>(m >> 64);
        if (hi == 0) { add_mul_u64(a, static_cast<uint64_t>(m)); return; }
        if ((a.w[2] | a.w[3]) == 0) {
            uint64_t lo = static_cast<uint64_t>(m);
            __uint128_t p00 = static_cast<__uint128_t>(a.w[0]) * lo;
            __uint128_t p01 = static_cast<__uint128_t>(a.w[0]) * hi;
            __uint128_t p10 = static_cast<__uint128_t>(a.w[1]) * lo;
            __uint128_t p11 = static_cast<__uint128_t>(a.w[1]) * hi;
            __uint128_t s0 = static_cast<__uint128_t>(w[0]) + static_cast<uint64_t>(p00);
            w[0] = static_cast<uint64_t>(s0);
            __uint128_t s1 = static_cast<__uint128_t>(w[1]) + (p00 >> 64) +
                             static_cast<uint64_t>(p01) + static_cast<uint64_t>(p10) + (s0 >> 64);
            w[1] = static_cast<uint64_t>(s1);
            __uint128_t s2 = static_cast<__uint128_t>(w[2]) + (p01 >> 64) + (p10 >> 64) +
                             static_cast<uint64_t>(p11) + (s1 >> 64);
            w[2] = static_cast<uint64_t>(s2);
            __uint128_t s3 = static_cast<__uint128_t>(w[3]) + (p11 >> 64) + (s2 >> 64);
            w[3] = static_cast<uint64_t>(s3);
            HARD_CHECK((s3 >> 64) == 0, "u256::add_mul_u128 fast overflow");
            return;
        }
        *this += a.mul_u128(m);
    }

    std::string to_string() const {
        if (is_zero()) return "0";
        u256 tmp = *this;
        constexpr uint64_t BASE = 1000000000000000000ULL;
        std::vector<uint64_t> chunks;
        while (!tmp.is_zero()) {
            __uint128_t rem = 0;
            for (int i = 3; i >= 0; --i) {
                __uint128_t cur = (rem << 64) | tmp.w[i];
                tmp.w[i] = static_cast<uint64_t>(cur / BASE);
                rem = cur % BASE;
            }
            chunks.push_back(static_cast<uint64_t>(rem));
        }
        std::ostringstream oss;
        oss << chunks.back();
        for (int i = static_cast<int>(chunks.size()) - 2; i >= 0; --i) {
            char buf[32];
            std::snprintf(buf, sizeof(buf), "%018llu", static_cast<unsigned long long>(chunks[i]));
            oss << buf;
        }
        return oss.str();
    }
};

static inline uint64_t safe_mul_u64(uint64_t a, uint64_t b) {
    uint64_t r;
    HARD_CHECK(!__builtin_mul_overflow(a, b, &r), "uint64_t mul overflow");
    return r;
}
static inline uint64_t safe_add_u64(uint64_t a, uint64_t b) {
    uint64_t r;
    HARD_CHECK(!__builtin_add_overflow(a, b, &r), "uint64_t add overflow");
    return r;
}
static inline __uint128_t safe_add_u128(__uint128_t a, __uint128_t b) {
    __uint128_t s = a + b;
    HARD_CHECK(s >= a, "uint128_t add overflow");
    return s;
}
static inline __uint128_t safe_mul_u128(__uint128_t a, __uint128_t b) {
    if (a == 0 || b == 0) return 0;
    HARD_CHECK(a <= (~__uint128_t(0)) / b, "uint128_t mul overflow");
    return a * b;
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
    for (int i = 1; i <= 20; ++i) FAC[i] = safe_mul_u64(FAC[i - 1], static_cast<uint64_t>(i));
}

static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }
static inline int file_of(int sq) { return sq & 7; }
static inline int rank_of(int sq) { return (sq >> 3) + 1; }
static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline bool is_light(int sq) { return is_light_fr(file_of(sq), rank_of(sq)); }

static std::string sq_name(int sq) {
    std::string s(2, ' ');
    s[0] = static_cast<char>('a' + file_of(sq));
    s[1] = static_cast<char>('1' + (rank_of(sq) - 1));
    return s;
}
static int parse_sq(const std::string& s) {
    HARD_CHECK(s.size() == 2 && s[0] >= 'a' && s[0] <= 'h' && s[1] >= '1' && s[1] <= '8', "bad sq");
    return sq_of(s[0] - 'a', s[1] - '0');
}

struct CastSpec {
    std::string name;
    int fixr;
    std::vector<int> sqs;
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
static const CastSpec& find_wcast(const std::string& s) {
    for (const auto& c : WCASTS) if (c.name == s) return c;
    HARD_CHECK(false, "unknown wcast");
    return WCASTS[0];
}
static const CastSpec& find_bcast(const std::string& s) {
    for (const auto& c : BCASTS) if (c.name == s) return c;
    HARD_CHECK(false, "unknown bcast");
    return BCASTS[0];
}

// ============================================================================
// 7-Role Pawn-Column Classification & Programmatic Minimized DFAs (Mode A / B)
// ============================================================================
// Role bitmasks:
//   bit 0 (1):  "WB" (len=1, wu=0, bu=0)
//   bit 1 (2):  "", "W" (len=1 bu=1; len=2 k=1 wu=1 source)
//   bit 2 (4):  "", "B" (len=1 wu=1; len=2 k=1 bu=1 source)
//   bit 3 (8):  "", "W", "WB", "WW", "WWB", "WBW" (len=2 k=1 bu=1 target; NO "B"!)
//   bit 4 (16): "", "B", "WB", "BB", "WBB", "BWB" (len=2 k=1 wu=1 target; NO "W"!)
static constexpr uint8_t ROLE_MASKS[7] = {30, 25, 10, 20, 8, 16, 0};

// Returns role index in 0..6 matching ROLE_MASKS
static inline uint8_t classify_col_idx(const char* col, int len) {
    if (len == 0) return 0;  // "" -> 30
    if (len == 1) return (col[0] == 'W') ? 2 : 3;  // "W"->10, "B"->20
    if (len == 2) {
        if (col[0] == 'W' && col[1] == 'B') return 1;  // "WB" -> 25
        if (col[0] == 'W' && col[1] == 'W') return 4;  // "WW" -> 8
        if (col[0] == 'B' && col[1] == 'B') return 5;  // "BB" -> 16
        return 6;                                      // "BW" -> 0
    }
    if (len == 3) {
        if (col[0] == 'W' && col[1] == 'W' && col[2] == 'B') return 4;  // "WWB" -> 8
        if (col[0] == 'W' && col[1] == 'B' && col[2] == 'W') return 4;  // "WBW" -> 8
        if (col[0] == 'W' && col[1] == 'B' && col[2] == 'B') return 5;  // "WBB" -> 16
        if (col[0] == 'B' && col[1] == 'W' && col[2] == 'B') return 5;  // "BWB" -> 16
        return 6;
    }
    return 6;
}

static bool naive_mode_b_fail(const uint8_t ridx[8], int wM, int bM) {
    uint8_t role[8];
    for (int i = 0; i < 8; ++i) role[i] = ROLE_MASKS[ridx[i]];
    int dp[9][17];
    for (int i = 0; i <= 8; ++i) for (int w = 0; w <= 16; ++w) dp[i][w] = 99;
    dp[0][0] = 0;
    for (int L = 0; L < 8; ++L) {
        for (int wu = 0; wu <= wM; ++wu) {
            int bu = dp[L][wu];
            if (bu > bM) continue;
            if (role[L] & 1) dp[L + 1][wu] = std::min(dp[L + 1][wu], bu);
            if ((role[L] & 2) && bu + 1 <= bM) dp[L + 1][wu] = std::min(dp[L + 1][wu], bu + 1);
            if ((role[L] & 4) && wu + 1 <= wM) dp[L + 1][wu + 1] = std::min(dp[L + 1][wu + 1], bu);
            if (L + 1 < 8) {
                bool k1b = ((role[L] & 4) && (role[L + 1] & 8)) || ((role[L + 1] & 4) && (role[L] & 8));
                bool k1w = ((role[L] & 2) && (role[L + 1] & 16)) || ((role[L + 1] & 2) && (role[L] & 16));
                if (k1b && bu + 1 <= bM) dp[L + 2][wu] = std::min(dp[L + 2][wu], bu + 1);
                if (k1w && wu + 1 <= wM) dp[L + 2][wu + 1] = std::min(dp[L + 2][wu + 1], bu);
            }
            for (int R = L + 1; R < 8; ++R) {
                int len = R - L + 1;
                int minK = (len == 2) ? 2 : (len - 1);
                for (int dw = 0; dw <= minK && wu + dw <= wM; ++dw) {
                    int db = minK - dw;
                    if (bu + db <= bM) dp[R + 1][wu + dw] = std::min(dp[R + 1][wu + dw], bu + db);
                }
            }
        }
    }
    for (int wu = 0; wu <= wM; ++wu) if (dp[8][wu] <= bM) return false;
    return true;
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
    return std::min(5, dp[8]);
}

struct MinDFA {
    int wM = -1, bM = -1;  // for Mode B (-1, -1 for Mode A)
    int n_states[9]{};     // layer sizes f=0..8
    // trans[f][s][role_idx] -> next_state at layer f+1
    std::vector<std::array<uint16_t, 7>> trans[8];
    // For binary Mode B DFA: can_reach[out][f][s] = true iff state s at layer f can reach out in {0,1}
    std::vector<uint8_t> can_reach[2][9];
    // For binary Mode B DFA: out_fail[s] (0=pass, 1=fail); for Mode A: out_val[s] in 0..5
    std::vector<uint8_t> out_val;
};

struct RawBState {
    std::array<uint8_t, 5> c0, c1, m2;
    int8_t pr;
    bool operator<(const RawBState& o) const {
        return std::tie(c0, c1, m2, pr) < std::tie(o.c0, o.c1, o.m2, o.pr);
    }
};

static RawBState step_raw_b(const RawBState& st, uint8_t r) {
    constexpr uint8_t INF = 5;
    std::array<uint8_t, 5> nc0 = st.m2;
    for (int wu = 0; wu < 5; ++wu) {
        int bu = st.c0[wu];
        if (wu + bu > 4) continue;
        if ((r & 1) && bu < nc0[wu]) nc0[wu] = static_cast<uint8_t>(bu);
        if ((r & 2) && wu + bu + 1 <= 4 && bu + 1 < nc0[wu]) nc0[wu] = static_cast<uint8_t>(bu + 1);
        if ((r & 4) && wu + 1 + bu <= 4 && bu < nc0[wu + 1]) nc0[wu + 1] = static_cast<uint8_t>(bu);
    }
    if (st.pr >= 0) {
        uint8_t pr = static_cast<uint8_t>(st.pr);
        bool k1b = ((pr & 4) && (r & 8)) || ((r & 4) && (pr & 8));
        bool k1w = ((pr & 2) && (r & 16)) || ((r & 2) && (pr & 16));
        for (int wu = 0; wu < 5; ++wu) {
            int bu = st.c1[wu];
            if (wu + bu > 4) continue;
            if (k1b && wu + bu + 1 <= 4 && bu + 1 < nc0[wu]) nc0[wu] = static_cast<uint8_t>(bu + 1);
            if (k1w && wu + 1 + bu <= 4 && bu < nc0[wu + 1]) nc0[wu + 1] = static_cast<uint8_t>(bu);
            for (int dw = 0; dw <= 2; ++dw) {
                int db = 2 - dw;
                if (wu + dw <= 4 && (wu + dw) + (bu + db) <= 4 && bu + db < nc0[wu + dw])
                    nc0[wu + dw] = static_cast<uint8_t>(bu + db);
            }
        }
    }
    for (int wu = 0; wu < 5; ++wu) if (wu + nc0[wu] > 4) nc0[wu] = INF;

    std::array<uint8_t, 5> nm2 = {INF, INF, INF, INF, INF};
    for (int wu = 0; wu < 5; ++wu) {
        int bu = st.m2[wu];
        if (wu + bu + 1 <= 4) {
            if (bu + 1 < nm2[wu]) nm2[wu] = static_cast<uint8_t>(bu + 1);
            if (wu + 1 <= 4 && bu < nm2[wu + 1]) nm2[wu + 1] = static_cast<uint8_t>(bu);
        }
    }
    if (st.pr >= 0) {
        for (int wu = 0; wu < 5; ++wu) {
            int bu = st.c1[wu];
            if (wu + bu + 2 <= 4) {
                for (int dw = 0; dw <= 2; ++dw) {
                    int db = 2 - dw;
                    if (wu + dw <= 4 && bu + db < nm2[wu + dw])
                        nm2[wu + dw] = static_cast<uint8_t>(bu + db);
                }
            }
        }
    }
    for (int wu = 0; wu < 5; ++wu) if (wu + nm2[wu] > 4) nm2[wu] = INF;
    return {nc0, st.c0, nm2, static_cast<int8_t>(r)};
}

// 14 non-trivial (wM, bM) pairs with 1 <= wM + bM <= 4 ((0,0) has 0 failures because opp=8 forces 8 "WB")
static constexpr int NUM_WB_PAIRS = 14;
static constexpr int WB_PAIRS[NUM_WB_PAIRS][2] = {
    {0, 1}, {1, 0},
    {0, 2}, {1, 1}, {2, 0},
    {0, 3}, {1, 2}, {2, 1}, {3, 0},
    {0, 4}, {1, 3}, {2, 2}, {3, 1}, {4, 0},
};

static MinDFA g_dfa_wb[NUM_WB_PAIRS];
static MinDFA g_dfa_modea;

static void build_all_dfas() {
    // 1. Build raw Mode B reachable state graph once
    RawBState init{};
    init.c0 = {0, 5, 5, 5, 5};
    init.c1 = {5, 5, 5, 5, 5};
    init.m2 = {5, 5, 5, 5, 5};
    init.pr = -1;

    std::vector<std::vector<RawBState>> layers(9);
    std::vector<std::map<RawBState, int>> idx_of(9);
    layers[0].push_back(init);
    idx_of[0][init] = 0;
    std::vector<std::vector<std::array<int, 7>>> raw_trans(8);

    for (int f = 0; f < 8; ++f) {
        raw_trans[f].resize(layers[f].size());
        for (size_t i = 0; i < layers[f].size(); ++i) {
            for (int r = 0; r < 7; ++r) {
                RawBState nx = step_raw_b(layers[f][i], ROLE_MASKS[r]);
                auto it = idx_of[f + 1].find(nx);
                int nid;
                if (it == idx_of[f + 1].end()) {
                    nid = static_cast<int>(layers[f + 1].size());
                    idx_of[f + 1][nx] = nid;
                    layers[f + 1].push_back(nx);
                } else {
                    nid = it->second;
                }
                raw_trans[f][i][r] = nid;
            }
        }
    }

    auto minimize_from_out = [&](const std::vector<uint8_t>& out_by_raw8, int n_out, MinDFA& dfa) {
        dfa.out_val.resize(n_out);
        for (int i = 0; i < n_out; ++i) dfa.out_val[i] = static_cast<uint8_t>(i);
        dfa.n_states[8] = n_out;
        std::vector<uint16_t> eq(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) eq[i] = out_by_raw8[i];

        for (int f = 7; f >= 0; --f) {
            std::map<std::array<uint16_t, 7>, uint16_t> sig_map;
            std::vector<uint16_t> neq(layers[f].size());
            dfa.trans[f].clear();
            for (size_t i = 0; i < layers[f].size(); ++i) {
                std::array<uint16_t, 7> sig;
                for (int r = 0; r < 7; ++r) sig[r] = eq[raw_trans[f][i][r]];
                auto it = sig_map.find(sig);
                uint16_t sid;
                if (it == sig_map.end()) {
                    sid = static_cast<uint16_t>(sig_map.size());
                    sig_map[sig] = sid;
                    dfa.trans[f].push_back(sig);
                } else {
                    sid = it->second;
                }
                neq[i] = sid;
            }
            eq = std::move(neq);
            dfa.n_states[f] = static_cast<int>(dfa.trans[f].size());
        }
        HARD_CHECK(dfa.n_states[0] == 1 && eq[0] == 0, "DFA init state must be 0");
        if (n_out == 2) {
            for (int target = 0; target < 2; ++target) {
                dfa.can_reach[target][8].assign(2, 0);
                dfa.can_reach[target][8][target] = 1;
                for (int f = 7; f >= 0; --f) {
                    dfa.can_reach[target][f].assign(dfa.n_states[f], 0);
                    for (int s = 0; s < dfa.n_states[f]; ++s) {
                        for (int r = 0; r < 7; ++r) {
                            if (dfa.can_reach[target][f + 1][dfa.trans[f][s][r]]) {
                                dfa.can_reach[target][f][s] = 1;
                                break;
                            }
                        }
                    }
                }
            }
        }
    };

    // Minimize each of the 14 binary (wM, bM) DFAs (out 0=pass, 1=fail)
    for (int pi = 0; pi < NUM_WB_PAIRS; ++pi) {
        int wM = WB_PAIRS[pi][0], bM = WB_PAIRS[pi][1];
        g_dfa_wb[pi].wM = wM;
        g_dfa_wb[pi].bM = bM;
        std::vector<uint8_t> out8(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) {
            bool ok = false;
            for (int wu = 0; wu <= wM; ++wu) {
                if (layers[8][i].c0[wu] <= bM) { ok = true; break; }
            }
            out8[i] = ok ? 0 : 1;
        }
        minimize_from_out(out8, 2, g_dfa_wb[pi]);
    }

    // Minimize Mode A DFA (out in 0..5)
    {
        std::vector<uint8_t> out8(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) {
            int best = 5;
            for (int wu = 0; wu < 5; ++wu) {
                if (wu + layers[8][i].c0[wu] < best) best = wu + layers[8][i].c0[wu];
            }
            out8[i] = static_cast<uint8_t>(best);
        }
        minimize_from_out(out8, 6, g_dfa_modea);
    }

    // Self-check every minimized DFA against naive O(8^2) interval DP on 5,000 random role strings
    // AND verify L-R reversal invariance!
    std::mt19937 rng(20261207u);
    for (int t = 0; t < 5000; ++t) {
        uint8_t seq[8], rev[8];
        for (int f = 0; f < 8; ++f) {
            seq[f] = static_cast<uint8_t>(rng() % 7);
            rev[7 - f] = seq[f];
        }
        // Check Mode A forward & reversed
        int sa = 0, sar = 0;
        for (int f = 0; f < 8; ++f) {
            sa = g_dfa_modea.trans[f][sa][seq[f]];
            sar = g_dfa_modea.trans[f][sar][rev[f]];
        }
        int na = naive_mode_a_mink(seq);
        HARD_CHECK(sa == na && sar == na, "Mode A DFA mismatch vs naive / reversal");

        // Check all 14 Mode B DFAs forward & reversed
        for (int pi = 0; pi < NUM_WB_PAIRS; ++pi) {
            int sb = 0, sbr = 0;
            for (int f = 0; f < 8; ++f) {
                sb = g_dfa_wb[pi].trans[f][sb][seq[f]];
                sbr = g_dfa_wb[pi].trans[f][sbr][rev[f]];
            }
            int nb = naive_mode_b_fail(seq, WB_PAIRS[pi][0], WB_PAIRS[pi][1]) ? 1 : 0;
            HARD_CHECK(sb == nb && sbr == nb, "Mode B DFA mismatch vs naive / reversal");
        }
    }
}

// ============================================================================
// Pawn DP helpers (EP tables, single-file transition generation, FAR_DP, R_PRE)
// ============================================================================
struct EpOpt {
    uint8_t dop;
    uint8_t w_mask;
    uint8_t b_mask;
    uint8_t s_mask;
};

static std::vector<EpOpt> get_ep_wf_opts(bool is_head) {
    auto bit = [](int r) -> uint8_t { return static_cast<uint8_t>(1u << (r - 2)); };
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
    auto bit = [](int r) -> uint8_t { return static_cast<uint8_t>(1u << (r - 2)); };
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    v.push_back({1, bit(4), 0, 0});
    v.push_back({1, bit(3), 0, bit(4)});
    v.push_back({1, bit(2), 0, static_cast<uint8_t>(bit(3) | bit(4))});
    if (is_head) {
        v.push_back({1, bit(3), bit(4), 0});
        v.push_back({1, bit(2), bit(3), 0});
        v.push_back({1, bit(2), bit(4), bit(3)});
    }
    return v;
}
static std::vector<EpOpt> get_normal_file_opts() {
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    for (int i = 2; i <= 6; ++i) {
        for (int j = i + 1; j <= 7; ++j) {
            uint8_t sm = 0;
            for (int r = i + 1; r < j; ++r) sm |= static_cast<uint8_t>(1u << (r - 2));
            v.push_back({1, static_cast<uint8_t>(1u << (i - 2)),
                         static_cast<uint8_t>(1u << (j - 2)), sm});
        }
    }
    return v;
}

// Single-file pawn transition (optionally carrying role_idx in 0..6 for Mode A/B)
struct FileTrans {
    uint8_t dop, dw, db, dp1, dp2, dp3, dp4, role_idx;
    uint32_t ways;
};

static std::unordered_map<uint64_t, std::vector<FileTrans>> g_ft_cache;

static const std::vector<FileTrans>& get_file_trans_cached(
    int f, uint64_t fixed_mask, uint64_t no_wpawn_mask, const uint8_t zone_of_sq[64], int fixp,
    int wf, int bf, bool is_head, bool track_role) {
    static const std::vector<EpOpt> normal_opts = get_normal_file_opts();
    static const std::vector<EpOpt> wf_head = get_ep_wf_opts(true);
    static const std::vector<EpOpt> wf_cpr = get_ep_wf_opts(false);
    static const std::vector<EpOpt> bf_head = get_ep_bf_opts(true);
    static const std::vector<EpOpt> bf_cpr = get_ep_bf_opts(false);

    int f_type = 0;
    if (fixp == 1 && f == wf) f_type = is_head ? 1 : 2;
    else if (fixp == 1 && f == bf) f_type = is_head ? 3 : 4;

    uint8_t fix_r = 0, now_r = 0;
    uint8_t rz[6];
    uint32_t packed_rz = 0;
    for (int i = 0; i < 6; ++i) {
        int sq = sq_of(f, i + 2);
        if ((fixed_mask >> sq) & 1ULL) fix_r |= static_cast<uint8_t>(1u << i);
        if ((no_wpawn_mask >> sq) & 1ULL) now_r |= static_cast<uint8_t>(1u << i);
        rz[i] = zone_of_sq[sq];
        packed_rz |= (static_cast<uint32_t>(rz[i] & 7u) << (3 * i));
    }

    uint64_t key = (static_cast<uint64_t>(f_type) << 31) |
                   (static_cast<uint64_t>(track_role ? 1 : 0) << 30) |
                   (static_cast<uint64_t>(fix_r) << 24) |
                   (static_cast<uint64_t>(now_r) << 18) |
                   static_cast<uint64_t>(packed_rz);
    auto it = g_ft_cache.find(key);
    if (it != g_ft_cache.end()) return it->second;

    const auto& opts = (f_type == 1) ? wf_head
                     : (f_type == 2) ? wf_cpr
                     : (f_type == 3) ? bf_head
                     : (f_type == 4) ? bf_cpr
                                     : normal_opts;

    std::map<uint32_t, uint32_t> agg;
    auto pack = [](int dop, int dw, int db, int p1, int p2, int p3, int p4, int role) -> uint32_t {
        return static_cast<uint32_t>(((((((dop * 7 + dw) * 7 + db) * 5 + p1) * 5 + p2) * 7 + p3) * 7 + p4) * 7 + role);
    };

    for (const auto& op : opts) {
        if (op.w_mask & (fix_r | now_r)) continue;
        if (op.b_mask & fix_r) continue;
        uint8_t used = op.w_mask | op.b_mask | op.s_mask | fix_r;
        int free_i[6], nf = 0;
        for (int i = 0; i < 6; ++i) if (!((used >> i) & 1u)) free_i[nf++] = i;

        int bw = 0, bb = 0, bp1 = 0, bp2 = 0, bp3 = 0, bp4 = 0;
        for (int i = 0; i < 6; ++i) {
            bool is_w = (op.w_mask >> i) & 1u;
            bool is_b = (op.b_mask >> i) & 1u;
            if (is_w) bw++;
            if (is_b) bb++;
            if (is_w || is_b) {
                uint8_t z = rz[i];
                if (z == 1) bp1++; else if (z == 2) bp2++; else if (z == 3) bp3++; else if (z == 4) bp4++;
            }
        }

        auto rec = [&](auto&& self, int idx, int dw, int db, int p1, int p2, int p3, int p4,
                       uint8_t wm, uint8_t bm) -> void {
            if (idx == nf) {
                int ridx = 0;
                if (track_role) {
                    char col[6];
                    int clen = 0;
                    for (int i = 0; i < 6; ++i) {
                        if ((wm >> i) & 1u) col[clen++] = 'W';
                        else if ((bm >> i) & 1u) col[clen++] = 'B';
                    }
                    ridx = classify_col_idx(col, clen);
                }
                agg[pack(op.dop, dw, db, p1, p2, p3, p4, ridx)]++;
                return;
            }
            int i = free_i[idx];
            uint8_t z = rz[i];
            int np1 = p1 + (z == 1), np2 = p2 + (z == 2), np3 = p3 + (z == 3), np4 = p4 + (z == 4);
            self(self, idx + 1, dw, db, p1, p2, p3, p4, wm, bm);
            if (!((now_r >> i) & 1u))
                self(self, idx + 1, dw + 1, db, np1, np2, np3, np4, wm | static_cast<uint8_t>(1u << i), bm);
            self(self, idx + 1, dw, db + 1, np1, np2, np3, np4, wm, bm | static_cast<uint8_t>(1u << i));
        };
        rec(rec, 0, bw, bb, bp1, bp2, bp3, bp4, op.w_mask, op.b_mask);
    }

    auto& out = g_ft_cache[key];
    out.reserve(agg.size());
    for (const auto& kv : agg) {
        uint32_t k = kv.first;
        uint8_t role = static_cast<uint8_t>(k % 7); k /= 7;
        uint8_t dp4 = static_cast<uint8_t>(k % 7); k /= 7;
        uint8_t dp3 = static_cast<uint8_t>(k % 7); k /= 7;
        uint8_t dp2 = static_cast<uint8_t>(k % 5); k /= 5;
        uint8_t dp1 = static_cast<uint8_t>(k % 5); k /= 5;
        uint8_t db  = static_cast<uint8_t>(k % 7); k /= 7;
        uint8_t dw  = static_cast<uint8_t>(k % 7); k /= 7;
        uint8_t dop = static_cast<uint8_t>(k);
        out.push_back({dop, dw, db, dp1, dp2, dp3, dp4, role, kv.second});
    }
    std::sort(out.begin(), out.end(), [](const FileTrans& a, const FileTrans& b) {
        return std::tie(a.dw, a.db, a.dop, a.role_idx, a.dp1, a.dp2, a.dp3, a.dp4) <
               std::tie(b.dw, b.db, b.dop, b.role_idx, b.dp1, b.dp2, b.dp3, b.dp4);
    });
    return out;
}

// ============================================================================
// FAR_DP for A2 (untouched normal files, p1=p2=p3=0): FAR_DP[fixp][n0][n1]
// ============================================================================
struct FarState {
    uint8_t opp, wp, bp, p4;
    uint64_t ways;
};
static std::vector<FarState> g_far_dp[2][9][9];  // [fixp in 0..1][n0 in 0..8][n1 in 0..8]

static void init_far_dp() {
    // Build normal single-file transitions for par=0 (ranks 2,4,6 in zone 4) and par=1 (ranks 3,5,7 in zone 4)
    std::vector<FileTrans> ntrans[2];
    for (int par = 0; par < 2; ++par) {
        uint8_t zsq[64]{};
        for (int r = 2; r <= 7; ++r) zsq[sq_of(0, r)] = (((r & 1) == par) ? 4 : 5);
        ntrans[par] = get_file_trans_cached(0, 0ULL, 0ULL, zsq, 0, -1, -1, true, false);
    }

    for (int fixp = 0; fixp <= 1; ++fixp) {
        int np = 8 - fixp;
        g_far_dp[fixp][0][0] = {{0, 0, 0, 0, 1ULL}};
        auto convolve_one = [&](const std::vector<FarState>& cur, const std::vector<FileTrans>& tv,
                                std::vector<FarState>& out) {
            // Flat buffer: [opp 0..8][wp 0..8][bp 0..8][p4 0..16] = 12393 entries
            static uint64_t buf[9 * 9 * 9 * 17];
            std::vector<uint32_t> active;
            active.reserve(4096);
            for (const auto& st : cur) {
                int rw = np - st.wp, rb = np - st.bp;
                for (const auto& t : tv) {
                    if (t.dw > rw) break;
                    if (t.db > rb) continue;
                    int no = st.opp + t.dop;
                    int nw = st.wp + t.dw;
                    int nb = st.bp + t.db;
                    int n4 = st.p4 + t.dp4;
                    uint32_t idx = static_cast<uint32_t>(((no * 9 + nw) * 9 + nb) * 17 + n4);
                    uint64_t add = safe_mul_u64(st.ways, t.ways);
                    if (buf[idx] == 0) active.push_back(idx);
                    buf[idx] = safe_add_u64(buf[idx], add);
                }
            }
            out.clear();
            out.reserve(active.size());
            for (uint32_t idx : active) {
                uint64_t v = buf[idx];
                buf[idx] = 0;
                uint32_t t = idx;
                uint8_t p4 = static_cast<uint8_t>(t % 17); t /= 17;
                uint8_t bp = static_cast<uint8_t>(t % 9); t /= 9;
                uint8_t wp = static_cast<uint8_t>(t % 9); t /= 9;
                uint8_t opp = static_cast<uint8_t>(t);
                out.push_back({opp, wp, bp, p4, v});
            }
        };
        for (int n0 = 0; n0 <= 8; ++n0) {
            for (int n1 = 0; n1 <= 8 - n0; ++n1) {
                if (n0 == 0 && n1 == 0) continue;
                if (n0 > 0) convolve_one(g_far_dp[fixp][n0 - 1][n1], ntrans[0], g_far_dp[fixp][n0][n1]);
                else convolve_one(g_far_dp[fixp][0][n1 - 1], ntrans[1], g_far_dp[fixp][0][n1]);
            }
        }
    }
}

// ============================================================================
// Precomputed Right-Prefix DP for Mode B on case 000: R_PRE[wb][ck_bit][k_files]
// Sweeps files f = 7, 6, ..., 8-k (DFA steps 0..k-1), tracking (dfa, opp, wp, bp, p4)
// Pruned to can_reach[1] (states that can still reach FAIL) and opp + rem >= min_opp.
// ============================================================================
struct ModeBPreState {
    uint16_t dfa;
    uint8_t opp, wp, bp, p4;
    uint64_t ways;
};
static std::vector<ModeBPreState> g_rpre[NUM_WB_PAIRS][2][7];  // k in 0..6 untouched rightmost files
static bool g_rpre_ready[NUM_WB_PAIRS]{};
static std::vector<FileTrans> g_norm_role_trans[2][7];         // [par in 0..1][role in 0..6]
static bool g_norm_role_ready = false;

static void ensure_norm_role_trans() {
    if (g_norm_role_ready) return;
    for (int par = 0; par < 2; ++par) {
        uint8_t zsq[64]{};
        for (int r = 2; r <= 7; ++r) zsq[sq_of(0, r)] = (((r & 1) == par) ? 4 : 5);
        const auto& all = get_file_trans_cached(0, 0ULL, 0ULL, zsq, 0, -1, -1, true, true);
        for (int r = 0; r < 7; ++r) g_norm_role_trans[par][r].clear();
        for (const auto& t : all) g_norm_role_trans[par][t.role_idx].push_back(t);
    }
    g_norm_role_ready = true;
}

static void ensure_modeb_rpre(int pi) {
    if (g_rpre_ready[pi]) return;
    ensure_norm_role_trans();

    static std::vector<uint64_t> buf(48 * 9 * 9 * 9 * 17, 0);
    static uint64_t mid_buf[9 * 9 * 9 * 17];
    std::vector<uint32_t> active, mid_act;
    active.reserve(65536);
    mid_act.reserve(8192);

    const auto& dfa = g_dfa_wb[pi];
    int caps = WB_PAIRS[pi][0] + WB_PAIRS[pi][1];
    int min_opp = std::max(0, 8 - 2 * caps);

    // Build ck_bit = 0 (ck = false) using DFA-factored 2-step convolution
    g_rpre[pi][0][0] = {{0, 0, 0, 0, 0, 1ULL}};
    for (int k = 1; k <= 6; ++k) {
        int step = k - 1;
        int f = 7 - step;
        int par = (is_light_fr(f, 2) == false) ? 0 : 1;
        const auto& can_f = dfa.can_reach[1][k];
        int rem_after = 8 - k;
        int prev_dfa = dfa.n_states[step];
        int next_dfa = dfa.n_states[k];

        std::vector<std::vector<ModeBPreState>> by_dfa(prev_dfa);
        for (const auto& st : g_rpre[pi][0][k - 1]) by_dfa[st.dfa].push_back(st);

        active.clear();
        std::vector<std::vector<int>> grp_srcs(next_dfa);
        std::vector<ModeBPreState> merged;

        for (int r = 0; r < 7; ++r) {
            const auto& tv = g_norm_role_trans[par][r];
            if (tv.empty()) continue;
            for (auto& g : grp_srcs) g.clear();
            for (int d = 0; d < prev_dfa; ++d) {
                if (by_dfa[d].empty()) continue;
                int nd = dfa.trans[step][d][r];
                if (!can_f[nd]) continue;
                grp_srcs[nd].push_back(d);
            }
            for (int nd = 0; nd < next_dfa; ++nd) {
                if (grp_srcs[nd].empty()) continue;
                const std::vector<ModeBPreState>* src_ptr = nullptr;
                if (grp_srcs[nd].size() == 1) {
                    src_ptr = &by_dfa[grp_srcs[nd][0]];
                } else {
                    mid_act.clear();
                    for (int d : grp_srcs[nd]) {
                        for (const auto& st : by_dfa[d]) {
                            uint32_t x = static_cast<uint32_t>(((st.opp * 9 + st.wp) * 9 + st.bp) * 17 + st.p4);
                            if (mid_buf[x] == 0) mid_act.push_back(x);
                            mid_buf[x] = safe_add_u64(mid_buf[x], st.ways);
                        }
                    }
                    merged.clear();
                    merged.reserve(mid_act.size());
                    for (uint32_t x : mid_act) {
                        uint64_t v = mid_buf[x];
                        mid_buf[x] = 0;
                        uint32_t t = x;
                        uint8_t p4 = static_cast<uint8_t>(t % 17); t /= 17;
                        uint8_t bp = static_cast<uint8_t>(t % 9); t /= 9;
                        uint8_t wp = static_cast<uint8_t>(t % 9); t /= 9;
                        uint8_t opp = static_cast<uint8_t>(t);
                        merged.push_back({static_cast<uint16_t>(nd), opp, wp, bp, p4, v});
                    }
                    src_ptr = &merged;
                }
                uint32_t nd_off = static_cast<uint32_t>(nd) * (9 * 9 * 9 * 17);
                for (const auto& st : *src_ptr) {
                    int rw = 8 - st.wp, rb = 8 - st.bp;
                    for (const auto& t : tv) {
                        if (t.dw > rw) break;
                        if (t.db > rb) continue;
                        int no = st.opp + t.dop;
                        if (no + rem_after < min_opp) continue;
                        int nw = st.wp + t.dw;
                        int nb = st.bp + t.db;
                        int n4 = st.p4 + t.dp4;
                        uint32_t idx = nd_off + static_cast<uint32_t>(((no * 9 + nw) * 9 + nb) * 17 + n4);
                        uint64_t add = safe_mul_u64(st.ways, t.ways);
                        if (buf[idx] == 0) active.push_back(idx);
                        buf[idx] = safe_add_u64(buf[idx], add);
                    }
                }
            }
        }
        auto& dst = g_rpre[pi][0][k];
        dst.clear();
        dst.reserve(active.size());
        for (uint32_t idx : active) {
            uint64_t v = buf[idx];
            buf[idx] = 0;
            uint32_t x = idx;
            uint8_t p4 = static_cast<uint8_t>(x % 17); x /= 17;
            uint8_t bp = static_cast<uint8_t>(x % 9); x /= 9;
            uint8_t wp = static_cast<uint8_t>(x % 9); x /= 9;
            uint8_t opp = static_cast<uint8_t>(x % 9); x /= 9;
            uint16_t ds = static_cast<uint16_t>(x);
            dst.push_back({ds, opp, wp, bp, p4, v});
        }
    }

    // Derive ck_bit = 1 (ck = true) instantaneously via exact color flip p4' = wp + bp - p4!
    for (int k = 0; k <= 6; ++k) {
        const auto& src = g_rpre[pi][0][k];
        auto& dst = g_rpre[pi][1][k];
        dst.clear();
        dst.reserve(src.size());
        for (const auto& st : src)
            dst.push_back({st.dfa, st.opp, st.wp, st.bp, static_cast<uint8_t>(st.wp + st.bp - st.p4), st.ways});
    }
    g_rpre_ready[pi] = true;
}

// ============================================================================
// Fast Pawn DP for A2 (using FAR_DP) & Mode B (using R_PRE + minimized DFA)
// ============================================================================
static inline uint32_t encode_ps(int opp, int wp, int bp, int p1, int p2, int p3, int p4) {
    return static_cast<uint32_t>((((((opp * 9 + wp) * 9 + bp) * 5 + p1) * 5 + p2) * 9 + p3) * 17 + p4);
}
static inline void decode_ps(uint32_t code, int& opp, int& wp, int& bp, int& p1, int& p2, int& p3, int& p4) {
    p4 = code % 17; code /= 17;
    p3 = code % 9; code /= 9;
    p2 = code % 5; code /= 5;
    p1 = code % 5; code /= 5;
    bp = code % 9; code /= 9;
    wp = code % 9; code /= 9;
    opp = code;
}

struct A2StepTrans {
    uint8_t dop, dw, db;
    uint32_t delta_idx;
    uint32_t ways;
};
struct A2DPState {
    uint32_t idx;
    uint8_t opp, wp, bp;
    uint64_t val;
};

struct MBStepTrans {
    uint8_t dop, dw, db, dp1, dp2, dp3, dp4, role_idx;
    uint32_t delta_no_opp;
    uint32_t ways;
};
struct MBDPState {
    uint16_t dfa;
    uint8_t opp, wp, bp, p1, p2, p3, p4;
    uint64_t val;
};

static inline uint64_t pack_mb_meta(uint16_t dfa, int opp, int wp, int bp, int p1, int p2, int p3, int p4) {
    return (static_cast<uint64_t>(dfa) << 27) | (static_cast<uint64_t>(opp) << 23) |
           (static_cast<uint64_t>(wp) << 19) | (static_cast<uint64_t>(bp) << 15) |
           (static_cast<uint64_t>(p1) << 12) | (static_cast<uint64_t>(p2) << 9) |
           (static_cast<uint64_t>(p3) << 5) | static_cast<uint64_t>(p4);
}

struct FastDPScratch {
    std::vector<uint64_t> buf;
    std::vector<uint64_t> mid_buf;
    std::vector<A2DPState> a2_cur, a2_mid;
    std::vector<MBDPState> mb_cur, mb_merged;
    std::vector<uint32_t> next_active, mid_active;
    std::vector<uint64_t> next_meta, mid_meta;
    std::vector<uint32_t> next_code;
    std::vector<uint8_t> next_opp, next_wp, next_bp;
    FastDPScratch() : buf(8 * 1024 * 1024, 0), mid_buf(9 * 9 * 9 * 5 * 5 * 9 * 17, 0) {
        a2_cur.reserve(250000);
        a2_mid.reserve(250000);
        mb_cur.reserve(250000);
        mb_merged.reserve(100000);
        next_active.reserve(250000);
        mid_active.reserve(100000);
        next_meta.reserve(250000);
        mid_meta.reserve(100000);
        next_code.reserve(250000);
        next_opp.reserve(250000);
        next_wp.reserve(250000);
        next_bp.reserve(250000);
    }
};
static FastDPScratch g_dp;

// Fast A2 Pawn DP using precomputed FAR_DP for untouched normal files!
// Supports simultaneous head & cpr output for EP (convolving non-EP files ONCE!).
static void run_pawn_dp_a2_dual(uint64_t fixed_mask, uint64_t no_wpawn_mask,
                                const uint8_t zone_of_sq[64], bool ck, int fixp, int wf, int bf,
                                bool do_head, bool do_cpr,
                                std::vector<std::pair<uint32_t, uint64_t>>& out_head,
                                std::vector<std::pair<uint32_t, uint64_t>>& out_cpr) {
    const int np = 8 - fixp;
    int max_z1 = 0, max_z2 = 0, max_z3 = 0, max_z4 = 0;
    int n0 = 0, n1 = 0;
    std::vector<int> non_ep_touched;
    non_ep_touched.reserve(8);

    for (int f = 0; f < 8; ++f) {
        bool is_ep_file = (fixp == 1 && (f == wf || f == bf));
        bool is_untouched = !is_ep_file;
        for (int r = 2; r <= 7; ++r) {
            int sq = sq_of(f, r);
            if ((fixed_mask >> sq) & 1ULL) { is_untouched = false; continue; }
            if ((no_wpawn_mask >> sq) & 1ULL) is_untouched = false;
            uint8_t z = zone_of_sq[sq];
            if (z == 1) { max_z1++; is_untouched = false; }
            else if (z == 2) { max_z2++; is_untouched = false; }
            else if (z == 3) { max_z3++; is_untouched = false; }
            else if (z == 4) max_z4++;
        }
        if (is_untouched) {
            if (is_light_fr(f, 2) == ck) n0++;
            else n1++;
        } else if (!is_ep_file) {
            non_ep_touched.push_back(f);
        }
    }

    int d_p4 = std::min(16, max_z4) + 1;
    int d_p3 = std::min(8, max_z3) + 1;
    int d_p2 = std::min(4, max_z2) + 1;
    int d_p1 = std::min(4, max_z1) + 1;
    int d_bp = np + 1;
    int d_wp = np + 1;
    int d_opp = 9;
    uint32_t total_sz = static_cast<uint32_t>(d_opp * d_wp * d_bp * d_p1 * d_p2 * d_p3 * d_p4);
    if (g_dp.buf.size() < total_sz) g_dp.buf.assign(total_sz, 0);

    uint32_t s_p4 = 1;
    uint32_t s_p3 = s_p4 * d_p4;
    uint32_t s_p2 = s_p3 * d_p3;
    uint32_t s_p1 = s_p2 * d_p2;
    uint32_t s_bp = s_p1 * d_p1;
    uint32_t s_wp = s_bp * d_bp;
    uint32_t s_opp = s_wp * d_wp;

    auto& cur = g_dp.a2_cur;
    cur.clear();
    const auto& farv = g_far_dp[fixp][n0][n1];
    cur.reserve(farv.size());
    for (const auto& fs : farv) {
        uint32_t idx = fs.opp * s_opp + fs.wp * s_wp + fs.bp * s_bp + fs.p4 * s_p4;
        cur.push_back({idx, fs.opp, fs.wp, fs.bp, fs.ways});
    }

    auto& buf = g_dp.buf;
    auto& next_active = g_dp.next_active;
    auto& next_opp = g_dp.next_opp;
    auto& next_wp = g_dp.next_wp;
    auto& next_bp = g_dp.next_bp;

    auto convolve_file = [&](std::vector<A2DPState>& vec, const std::vector<FileTrans>& raw_ft) {
        std::vector<A2StepTrans> tv;
        tv.reserve(raw_ft.size());
        for (const auto& t : raw_ft) {
            uint32_t d = t.dop * s_opp + t.dw * s_wp + t.db * s_bp + t.dp1 * s_p1 + t.dp2 * s_p2 +
                         t.dp3 * s_p3 + t.dp4 * s_p4;
            tv.push_back({t.dop, t.dw, t.db, d, t.ways});
        }
        next_active.clear();
        next_opp.clear();
        next_wp.clear();
        next_bp.clear();
        for (const auto& st : vec) {
            int rw = np - st.wp, rb = np - st.bp;
            for (const auto& t : tv) {
                if (t.dw > rw) break;
                if (t.db > rb) continue;
                uint32_t nidx = st.idx + t.delta_idx;
                uint64_t add = safe_mul_u64(st.val, t.ways);
                if (buf[nidx] == 0) {
                    next_active.push_back(nidx);
                    next_opp.push_back(static_cast<uint8_t>(st.opp + t.dop));
                    next_wp.push_back(static_cast<uint8_t>(st.wp + t.dw));
                    next_bp.push_back(static_cast<uint8_t>(st.bp + t.db));
                }
                buf[nidx] = safe_add_u64(buf[nidx], add);
            }
        }
        vec.clear();
        vec.reserve(next_active.size());
        for (size_t k = 0; k < next_active.size(); ++k) {
            uint32_t idx = next_active[k];
            vec.push_back({idx, next_opp[k], next_wp[k], next_bp[k], buf[idx]});
            buf[idx] = 0;
        }
    };

    // Convolve all non-EP touched files ONCE (smallest transition list first)
    std::vector<const std::vector<FileTrans>*> fptrs;
    fptrs.reserve(non_ep_touched.size());
    for (int f : non_ep_touched)
        fptrs.push_back(&get_file_trans_cached(f, fixed_mask, no_wpawn_mask, zone_of_sq, fixp, wf, bf, true, false));
    std::sort(fptrs.begin(), fptrs.end(), [](const auto* a, const auto* b) { return a->size() < b->size(); });
    for (const auto* fp : fptrs) convolve_file(cur, *fp);

    auto emit = [&](const std::vector<A2DPState>& vec, std::vector<std::pair<uint32_t, uint64_t>>& out) {
        out.clear();
        out.reserve(vec.size());
        for (const auto& st : vec) {
            uint32_t idx = st.idx;
            int p4 = idx % d_p4; idx /= d_p4;
            int p3 = idx % d_p3; idx /= d_p3;
            int p2 = idx % d_p2; idx /= d_p2;
            int p1 = idx % d_p1; idx /= d_p1;
            int bp = idx % d_bp; idx /= d_bp;
            int wp = idx % d_wp; idx /= d_wp;
            int opp = idx;
            out.emplace_back(encode_ps(opp, wp, bp, p1, p2, p3, p4), st.val);
        }
    };

    if (fixp == 0) {
        if (do_head) emit(cur, out_head);
        if (do_cpr) {
            if (do_head) out_cpr = out_head;
            else emit(cur, out_cpr);
        }
        return;
    }

    // EP case: branch ONLY on the 2 EP files wf & bf for head vs cpr!
    if (do_head && do_cpr) g_dp.a2_mid = cur;
    if (do_head) {
        const auto& fw = get_file_trans_cached(wf, fixed_mask, no_wpawn_mask, zone_of_sq, 1, wf, bf, true, false);
        const auto& fb = get_file_trans_cached(bf, fixed_mask, no_wpawn_mask, zone_of_sq, 1, wf, bf, true, false);
        if (fw.size() <= fb.size()) { convolve_file(cur, fw); convolve_file(cur, fb); }
        else { convolve_file(cur, fb); convolve_file(cur, fw); }
        emit(cur, out_head);
    }
    if (do_cpr) {
        auto& cv = (do_head && do_cpr) ? g_dp.a2_mid : cur;
        const auto& fw = get_file_trans_cached(wf, fixed_mask, no_wpawn_mask, zone_of_sq, 1, wf, bf, false, false);
        const auto& fb = get_file_trans_cached(bf, fixed_mask, no_wpawn_mask, zone_of_sq, 1, wf, bf, false, false);
        if (fw.size() <= fb.size()) { convolve_file(cv, fw); convolve_file(cv, fb); }
        else { convolve_file(cv, fb); convolve_file(cv, fw); }
        emit(cv, out_cpr);
    }
}

// Division-free, owb-slice-grouped pawn DP output for ultra-fast TableV5 dotting (shared by A2 & Mode B)!
struct A2FastElem {
    uint16_t p_off;  // TableV5::z_idx(p1, p2, p3, p4)
    uint64_t val;
};
struct A2FastOut {
    std::vector<int> active_owb;
    std::vector<uint32_t> slice_beg, slice_end;
    std::vector<A2FastElem> elems;
};

// One DFA-factored 2-step convolution layer for Mode B (step in 0..7, f = 7 - step).
// Uses frozen-zone (p1, p2, p3) CSR slicing + split dop0/dop1 inner loops + meta-free buf/mid_buf
// with HARD_CHECK(v < 2^58) overflow guard on every flushed state (proven upper bound < 2^55).
// cum_z1..cum_z4 MUST include the current file f = 7 - step!
static void modeb_dp_one_step(int pi, int step, int target_out, int cum_z1, int cum_z2, int cum_z3,
                              int cum_z4, const std::vector<FileTrans>& raw_ft,
                              const std::vector<MBDPState>& in_cur,
                              std::vector<MBDPState>& out_cur,
                              std::vector<std::pair<uint32_t, uint64_t>>* out_states_legacy,
                              A2FastOut* out_fast = nullptr) {
    const auto& dfa = g_dfa_wb[pi];
    int caps = WB_PAIRS[pi][0] + WB_PAIRS[pi][1];
    int min_opp = std::max(0, 8 - 2 * caps);
    int rem_after = 7 - step;

    if (step < 7) out_cur.clear();
    else {
        if (out_states_legacy) out_states_legacy->clear();
        if (out_fast) {
            out_fast->active_owb.clear();
            out_fast->slice_beg.clear();
            out_fast->slice_end.clear();
            out_fast->elems.clear();
        }
    }
    if (in_cur.empty()) return;

    // Self-verifying frozen-zone detection directly from raw_ft
    bool fix1 = true, fix2 = true, fix3 = true;
    for (const auto& t : raw_ft) {
        if (t.dp1) fix1 = false;
        if (t.dp2) fix2 = false;
        if (t.dp3) fix3 = false;
    }

    int d_p4 = std::min(16, cum_z4) + 1;
    int d_p3 = std::min(8, cum_z3) + 1;
    int d_p2 = std::min(4, cum_z2) + 1;
    int d_p1 = std::min(4, cum_z1) + 1;
    int min_opp_now = std::max(0, min_opp - rem_after);
    int max_opp_now = std::min(8, step + 1);
    int d_opp = max_opp_now - min_opp_now + 1;
    int prev_dfa = dfa.n_states[step];
    int d_dfa = (step == 7) ? 1 : dfa.n_states[step + 1];

    int f1_dim = fix1 ? d_p1 : 1;
    int f2_dim = fix2 ? d_p2 : 1;
    int f3_dim = fix3 ? d_p3 : 1;
    int n_fid = f1_dim * f2_dim * f3_dim;

    int bd1 = fix1 ? 1 : d_p1;
    int bd2 = fix2 ? 1 : d_p2;
    int bd3 = fix3 ? 1 : d_p3;
    int bd4 = d_p4;

    uint32_t s_p4 = 1;
    uint32_t s_p3 = s_p4 * bd4;
    uint32_t s_p2 = s_p3 * bd3;
    uint32_t s_p1 = s_p2 * bd2;
    uint32_t s_bp = s_p1 * bd1;
    uint32_t s_wp = s_bp * 9;
    uint32_t s_opp = s_wp * 9;
    uint32_t s_buf = s_opp * d_opp;
    uint32_t s_mid = s_opp * 9;

    auto& buf = g_dp.buf;
    auto& mid_buf = g_dp.mid_buf;
    auto& next_active = g_dp.next_active;
    auto& mid_active = g_dp.mid_active;
    auto& mb_merged = g_dp.mb_merged;
    if (buf.size() < s_buf) buf.assign(s_buf, 0);
    if (mid_buf.size() < s_mid) mid_buf.assign(s_mid, 0);

    struct FastT {
        uint8_t dw, db;
        uint32_t delta_full;  // dop * s_opp + d_no_opp
        uint32_t delta_no_opp;
        uint32_t ways;
    };
    std::array<std::vector<FastT>, 7> tv_all, tv_dop1;
    for (const auto& t : raw_ft) {
        uint32_t d_no_opp = t.dw * s_wp + t.db * s_bp +
                            (fix1 ? 0u : static_cast<uint32_t>(t.dp1) * s_p1) +
                            (fix2 ? 0u : static_cast<uint32_t>(t.dp2) * s_p2) +
                            (fix3 ? 0u : static_cast<uint32_t>(t.dp3) * s_p3) +
                            t.dp4 * s_p4;
        uint32_t d_full = static_cast<uint32_t>(t.dop) * s_opp + d_no_opp;
        FastT ft{t.dw, t.db, d_full, d_no_opp, t.ways};
        tv_all[t.role_idx].push_back(ft);
        if (t.dop == 1) tv_dop1[t.role_idx].push_back(ft);
    }

    // Zero-allocation counting-sort CSR bucketing of in_cur by (fid, dfa)
    int nb = n_fid * prev_dfa;
    static std::vector<uint32_t> csr_cnt, csr_off, csr_pos;
    static std::vector<MBDPState> sorted_cur;
    static std::vector<uint8_t> d_has_any;
    csr_cnt.assign(nb, 0);
    d_has_any.assign(prev_dfa, 0);
    for (const auto& st : in_cur) {
        if (st.opp + 1 < min_opp_now) continue;  // cannot reach min_opp_now even with dop=1
        int fid = ((fix1 ? st.p1 : 0) * f2_dim + (fix2 ? st.p2 : 0)) * f3_dim + (fix3 ? st.p3 : 0);
        csr_cnt[fid * prev_dfa + st.dfa]++;
        d_has_any[st.dfa] = 1;
    }
    csr_off.resize(nb + 1);
    csr_off[0] = 0;
    for (int i = 0; i < nb; ++i) csr_off[i + 1] = csr_off[i] + csr_cnt[i];
    if (csr_off[nb] == 0) return;
    csr_pos.assign(csr_off.begin(), csr_off.begin() + nb);
    sorted_cur.resize(csr_off[nb]);
    for (const auto& st : in_cur) {
        if (st.opp + 1 < min_opp_now) continue;
        int fid = ((fix1 ? st.p1 : 0) * f2_dim + (fix2 ? st.p2 : 0)) * f3_dim + (fix3 ? st.p3 : 0);
        sorted_cur[csr_pos[fid * prev_dfa + st.dfa]++] = st;
    }

    // Pre-build inverse adjacency: inv_srcs[nd][r] = list of globally active d mapping to nd under role r
    static std::vector<std::array<std::vector<int>, 7>> inv_srcs;
    if (static_cast<int>(inv_srcs.size()) < d_dfa) inv_srcs.resize(d_dfa);
    for (int nd = 0; nd < d_dfa; ++nd)
        for (int r = 0; r < 7; ++r) inv_srcs[nd][r].clear();

    const auto* can_r_ptr = (step < 7) ? &dfa.can_reach[target_out][step + 1] : nullptr;
    for (int d = 0; d < prev_dfa; ++d) {
        if (!d_has_any[d]) continue;
        const auto& drow = dfa.trans[step][d];
        for (int r = 0; r < 7; ++r) {
            if (tv_all[r].empty()) continue;
            int nd = drow[r];
            if (step < 7) {
                if ((*can_r_ptr)[nd]) inv_srcs[nd][r].push_back(d);
            } else {
                if (nd == target_out) inv_srcs[0][r].push_back(d);
            }
        }
    }

    static std::array<std::vector<A2FastElem>, 729> mb_owb_buckets;
    static std::vector<int> mb_used_owb;
    if (step == 7 && out_fast) mb_used_owb.clear();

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
            next_active.clear();

            for (int r = 0; r < 7; ++r) {
                const auto& srcs = inv_srcs[nd][r];
                if (srcs.empty()) continue;
                int n_act = 0;
                for (int d : srcs) {
                    if (csr_off[b_base + d + 1] > csr_off[b_base + d]) act_srcs[n_act++] = d;
                }
                if (n_act == 0) continue;

                const MBDPState* s_beg = nullptr;
                const MBDPState* s_end = nullptr;
                if (n_act == 1) {
                    int d0 = act_srcs[0];
                    s_beg = sorted_cur.data() + csr_off[b_base + d0];
                    s_end = sorted_cur.data() + csr_off[b_base + d0 + 1];
                } else {
                    mid_active.clear();
                    for (int ai = 0; ai < n_act; ++ai) {
                        int d = act_srcs[ai];
                        uint32_t pb = csr_off[b_base + d], pe = csr_off[b_base + d + 1];
                        for (uint32_t p = pb; p < pe; ++p) {
                            const auto& st = sorted_cur[p];
                            uint32_t x = static_cast<uint32_t>(st.opp) * s_opp +
                                         ((((static_cast<uint32_t>(st.wp) * 9 + st.bp) * bd1 +
                                            (fix1 ? 0u : static_cast<uint32_t>(st.p1))) *
                                               bd2 +
                                           (fix2 ? 0u : static_cast<uint32_t>(st.p2))) *
                                              bd3 +
                                          (fix3 ? 0u : static_cast<uint32_t>(st.p3))) *
                                             bd4 +
                                         st.p4;
                            uint64_t prev = mid_ptr[x];
                            if (prev == 0) mid_active.push_back(x);
                            mid_ptr[x] = prev + st.val;
                        }
                    }
                    mb_merged.clear();
                    mb_merged.reserve(mid_active.size());
                    for (uint32_t x : mid_active) {
                        uint64_t v = mid_ptr[x];
                        mid_ptr[x] = 0;
                        HARD_CHECK(v < (1ULL << 58), "pawn DP mid_buf bound exceeded");
                        uint32_t u = x;
                        uint8_t p4 = static_cast<uint8_t>(u % bd4); u /= bd4;
                        uint8_t p3 = fix3 ? static_cast<uint8_t>(fp3) : static_cast<uint8_t>(u % bd3);
                        if (!fix3) u /= bd3;
                        uint8_t p2 = fix2 ? static_cast<uint8_t>(fp2) : static_cast<uint8_t>(u % bd2);
                        if (!fix2) u /= bd2;
                        uint8_t p1 = fix1 ? static_cast<uint8_t>(fp1) : static_cast<uint8_t>(u % bd1);
                        if (!fix1) u /= bd1;
                        uint8_t bp = static_cast<uint8_t>(u % 9); u /= 9;
                        uint8_t wp = static_cast<uint8_t>(u % 9); u /= 9;
                        uint8_t opp = static_cast<uint8_t>(u);
                        mb_merged.push_back({0, opp, wp, bp, p1, p2, p3, p4, v});
                    }
                    s_beg = mb_merged.data();
                    s_end = mb_merged.data() + mb_merged.size();
                }

                const auto& tva = tv_all[r];
                const auto& tv1 = tv_dop1[r];
                const FastT* const a_beg = tva.data();
                const FastT* const a_end = a_beg + tva.size();
                const FastT* const o_beg = tv1.data();
                const FastT* const o_end = o_beg + tv1.size();

                for (const MBDPState* sp = s_beg; sp < s_end; ++sp) {
                    const auto& st = *sp;
                    const int rw = 8 - st.wp, rb = 8 - st.bp;
                    const uint64_t sval = st.val;
                    const uint32_t st_no_opp =
                        ((((static_cast<uint32_t>(st.wp) * 9 + st.bp) * bd1 +
                           (fix1 ? 0u : static_cast<uint32_t>(st.p1))) *
                              bd2 +
                          (fix2 ? 0u : static_cast<uint32_t>(st.p2))) *
                             bd3 +
                         (fix3 ? 0u : static_cast<uint32_t>(st.p3))) *
                            bd4 +
                        st.p4;
                    if (st.opp >= min_opp_now) {
                        const uint32_t base_idx =
                            static_cast<uint32_t>(st.opp - min_opp_now) * s_opp + st_no_opp;
                        for (const FastT* tp = a_beg; tp < a_end; ++tp) {
                            if (tp->dw > rw) break;
                            if (tp->db > rb) continue;
                            const uint32_t nidx = base_idx + tp->delta_full;
                            const uint64_t prev = buf_ptr[nidx];
                            if (prev == 0) next_active.push_back(nidx);
                            buf_ptr[nidx] = prev + sval * tp->ways;
                        }
                    } else {
                        // st.opp == min_opp_now - 1 -> ONLY dop == 1 transitions survive!
                        for (const FastT* tp = o_beg; tp < o_end; ++tp) {
                            if (tp->dw > rw) break;
                            if (tp->db > rb) continue;
                            const uint32_t nidx = st_no_opp + tp->delta_no_opp;
                            const uint64_t prev = buf_ptr[nidx];
                            if (prev == 0) next_active.push_back(nidx);
                            buf_ptr[nidx] = prev + sval * tp->ways;
                        }
                    }
                }
            }

            if (next_active.empty()) continue;
            if (step < 7) {
                out_cur.reserve(out_cur.size() + next_active.size());
                const uint16_t nd16 = static_cast<uint16_t>(nd);
                for (uint32_t nidx : next_active) {
                    const uint64_t v = buf_ptr[nidx];
                    buf_ptr[nidx] = 0;
                    HARD_CHECK(v < (1ULL << 58), "pawn DP buf bound exceeded");
                    uint32_t u = nidx;
                    uint8_t p4 = static_cast<uint8_t>(u % bd4); u /= bd4;
                    uint8_t p3 = fix3 ? static_cast<uint8_t>(fp3) : static_cast<uint8_t>(u % bd3);
                    if (!fix3) u /= bd3;
                    uint8_t p2 = fix2 ? static_cast<uint8_t>(fp2) : static_cast<uint8_t>(u % bd2);
                    if (!fix2) u /= bd2;
                    uint8_t p1 = fix1 ? static_cast<uint8_t>(fp1) : static_cast<uint8_t>(u % bd1);
                    if (!fix1) u /= bd1;
                    uint8_t bp = static_cast<uint8_t>(u % 9); u /= 9;
                    uint8_t wp = static_cast<uint8_t>(u % 9); u /= 9;
                    uint8_t no = static_cast<uint8_t>(static_cast<int>(u) + min_opp_now);
                    out_cur.push_back({nd16, no, wp, bp, p1, p2, p3, p4, v});
                }
            } else {
                if (out_fast) {
                    for (uint32_t nidx : next_active) {
                        const uint64_t v = buf_ptr[nidx];
                        buf_ptr[nidx] = 0;
                        HARD_CHECK(v < (1ULL << 58), "pawn DP final bound exceeded");
                        uint32_t u = nidx;
                        int np4 = static_cast<int>(u % bd4); u /= bd4;
                        int np3 = fix3 ? fp3 : static_cast<int>(u % bd3);
                        if (!fix3) u /= bd3;
                        int np2 = fix2 ? fp2 : static_cast<int>(u % bd2);
                        if (!fix2) u /= bd2;
                        int np1 = fix1 ? fp1 : static_cast<int>(u % bd1);
                        if (!fix1) u /= bd1;
                        int nb2 = static_cast<int>(u % 9); u /= 9;
                        int nw = static_cast<int>(u % 9); u /= 9;
                        int no = static_cast<int>(u) + min_opp_now;
                        int owb = (no * 9 + nw) * 9 + nb2;
                        auto& bk = mb_owb_buckets[owb];
                        if (bk.empty()) mb_used_owb.push_back(owb);
                        uint16_t p_off = static_cast<uint16_t>((((np1 * 5 + np2) * 9 + np3) * 33) + np4);
                        bk.push_back({p_off, v});
                    }
                } else if (out_states_legacy) {
                    out_states_legacy->reserve(out_states_legacy->size() + next_active.size());
                    for (uint32_t nidx : next_active) {
                        const uint64_t v = buf_ptr[nidx];
                        buf_ptr[nidx] = 0;
                        HARD_CHECK(v < (1ULL << 58), "pawn DP legacy bound exceeded");
                        uint32_t u = nidx;
                        int np4 = static_cast<int>(u % bd4); u /= bd4;
                        int np3 = fix3 ? fp3 : static_cast<int>(u % bd3);
                        if (!fix3) u /= bd3;
                        int np2 = fix2 ? fp2 : static_cast<int>(u % bd2);
                        if (!fix2) u /= bd2;
                        int np1 = fix1 ? fp1 : static_cast<int>(u % bd1);
                        if (!fix1) u /= bd1;
                        int nb2 = static_cast<int>(u % 9); u /= 9;
                        int nw = static_cast<int>(u % 9); u /= 9;
                        int no = static_cast<int>(u) + min_opp_now;
                        out_states_legacy->emplace_back(encode_ps(no, nw, nb2, np1, np2, np3, np4), v);
                    }
                }
            }
        }
    }

    if (step == 7 && out_fast) {
        for (int owb : mb_used_owb) {
            auto& bk = mb_owb_buckets[owb];
            uint32_t beg = static_cast<uint32_t>(out_fast->elems.size());
            out_fast->elems.insert(out_fast->elems.end(), bk.begin(), bk.end());
            uint32_t end = static_cast<uint32_t>(out_fast->elems.size());
            out_fast->active_owb.push_back(owb);
            out_fast->slice_beg.push_back(beg);
            out_fast->slice_end.push_back(end);
            bk.clear();
        }
    }
}

static void run_pawn_dp_modeb(int pi, uint64_t fixed_mask, uint64_t no_wpawn_mask,
                              const uint8_t zone_of_sq[64], bool ck, int target_out,
                              std::vector<std::pair<uint32_t, uint64_t>>& out_states) {
    int fz1[8]{}, fz2[8]{}, fz3[8]{}, fz4[8]{};
    int f_hi = -1;
    for (int f = 0; f < 8; ++f) {
        bool touched = false;
        for (int r = 2; r <= 7; ++r) {
            int sq = sq_of(f, r);
            if ((fixed_mask >> sq) & 1ULL) { touched = true; continue; }
            if ((no_wpawn_mask >> sq) & 1ULL) touched = true;
            uint8_t z = zone_of_sq[sq];
            if (z == 1) { fz1[f]++; touched = true; }
            else if (z == 2) { fz2[f]++; touched = true; }
            else if (z == 3) { fz3[f]++; touched = true; }
            else if (z == 4) fz4[f]++;
        }
        if (touched) f_hi = f;
    }

    int k_skip = (target_out == 1) ? std::min(6, 7 - f_hi) : 0;
    auto& cur = g_dp.mb_cur;
    cur.clear();
    if (k_skip > 0) {
        ensure_modeb_rpre(pi);
        const auto& rpre = g_rpre[pi][ck ? 1 : 0][k_skip];
        cur.reserve(rpre.size());
        for (const auto& ps : rpre)
            cur.push_back({ps.dfa, ps.opp, ps.wp, ps.bp, 0, 0, 0, ps.p4, ps.ways});
    } else {
        cur.push_back({0, 0, 0, 0, 0, 0, 0, 0, 1ULL});
    }

    int cum_z1 = 0, cum_z2 = 0, cum_z3 = 0, cum_z4 = 0;
    for (int step = 0; step < k_skip; ++step) {
        int f = 7 - step;
        cum_z1 += fz1[f]; cum_z2 += fz2[f]; cum_z3 += fz3[f]; cum_z4 += fz4[f];
    }

    std::vector<MBDPState> next_cur;
    for (int step = k_skip; step < 8; ++step) {
        int f = 7 - step;
        cum_z1 += fz1[f]; cum_z2 += fz2[f]; cum_z3 += fz3[f]; cum_z4 += fz4[f];
        const auto& raw_ft =
            get_file_trans_cached(f, fixed_mask, no_wpawn_mask, zone_of_sq, 0, -1, -1, true, true);
        modeb_dp_one_step(pi, step, target_out, cum_z1, cum_z2, cum_z3, cum_z4, raw_ft, cur,
                          next_cur, &out_states, nullptr);
        if (step < 7) cur.swap(next_cur);
    }
}

// ============================================================================
// Army tables & Exact 5-Zone TableV5 (with optional exact (wM, bM) filter!)
// ============================================================================
struct WhiteArmy {
    int a_W, bWc, bWo, qW, rW, nW, S_W;
};
struct BlackCollapsed {
    int a_B, bBc, bBo;
    std::array<__uint128_t, 65> beta;
};

static void build_white_armies(int fixwr, int fixp, int dq, int dr, int db_c, int wM_filter,
                               std::array<std::vector<WhiteArmy>, 9>& by_wp) {
    for (auto& v : by_wp) v.clear();
    int ur = 2 - fixwr;
    int fixwk = (fixwr > 0) ? 1 : 0;
    int kW = 1 - fixwk;
    int np = 8 - fixp;
    for (int q = dq; q <= 1 + np; ++q) {
        int pq = std::max(q - 1, 0);
        for (int r = dr; r <= ur + np; ++r) {
            int pr = pq + std::max(r - ur, 0);
            if (pr > np) break;
            for (int bc = db_c; bc <= 1 + np; ++bc) {
                int pbc = pr + std::max(bc - 1, 0);
                if (pbc > np) break;
                for (int bo = 0; bo <= 1 + np; ++bo) {
                    int pbo = pbc + std::max(bo - 1, 0);
                    if (pbo > np) break;
                    for (int n = 0; n <= 2 + np; ++n) {
                        int proms = pbo + std::max(n - 2, 0);
                        if (proms > np) break;
                        int wpcs_tot = kW + q + r + bc + bo + n;
                        int aW = proms + wpcs_tot;
                        WhiteArmy wa;
                        wa.a_W = aW;
                        wa.bWc = bc - db_c;
                        wa.bWo = bo;
                        wa.qW = q - dq;
                        wa.rW = r - dr;
                        wa.nW = n;
                        wa.S_W = kW + wa.qW + wa.rW + wa.nW;
                        for (int wp = 0; wp <= np - proms; ++wp) {
                            if (wM_filter >= 0) {
                                int wTot = fixwk + fixwr + fixp + wp + wpcs_tot;
                                int wMiss = 16 - wTot;
                                if (wMiss != wM_filter) continue;
                            }
                            by_wp[wp].push_back(wa);
                        }
                    }
                }
            }
        }
    }
}

static void build_black_armies(int fixbr, int fixp, int bM_filter,
                               std::array<std::vector<BlackCollapsed>, 9>& by_bp) {
    for (auto& v : by_bp) v.clear();
    int ur = 2 - fixbr;
    int np = 8 - fixp;
    std::array<std::map<std::tuple<int, int, int>, std::map<int, __uint128_t>>, 9> agg;
    for (int q = 0; q <= 1 + np; ++q) {
        int pq = std::max(q - 1, 0);
        for (int r = 0; r <= ur + np; ++r) {
            int pr = pq + std::max(r - ur, 0);
            if (pr > np) break;
            for (int bc = 0; bc <= 1 + np; ++bc) {
                int pbc = pr + std::max(bc - 1, 0);
                if (pbc > np) break;
                for (int bo = 0; bo <= 1 + np; ++bo) {
                    int pbo = pbc + std::max(bo - 1, 0);
                    if (pbo > np) break;
                    for (int n = 0; n <= 2 + np; ++n) {
                        int proms = pbo + std::max(n - 2, 0);
                        if (proms > np) break;
                        int OB = q + r + n;
                        int bpcs_nok = OB + bc + bo;
                        int aB = proms + bpcs_nok;
                        uint64_t trinom = FAC[OB] / (FAC[q] * FAC[r] * FAC[n]);
                        for (int bp = 0; bp <= np - proms; ++bp) {
                            if (bM_filter >= 0) {
                                int bTot = 1 + fixbr + fixp + bp + bpcs_nok;
                                int bMiss = 16 - bTot;
                                if (bMiss != bM_filter) continue;
                            }
                            auto& mp = agg[bp][std::make_tuple(aB, bc, bo)];
                            mp[OB] = safe_add_u128(mp[OB], static_cast<__uint128_t>(trinom));
                        }
                    }
                }
            }
        }
    }
    for (int bp = 0; bp <= np; ++bp) {
        for (const auto& kv : agg[bp]) {
            BlackCollapsed bc;
            std::tie(bc.a_B, bc.bBc, bc.bBo) = kv.first;
            bc.beta.fill(0);
            for (int RB = 0; RB <= 64; ++RB) {
                __uint128_t s = 0;
                for (const auto& okv : kv.second) {
                    int OB = okv.first;
                    if (OB <= RB) s = safe_add_u128(s, safe_mul_u128(okv.second, BINOM[RB][OB]));
                }
                bc.beta[RB] = s;
            }
            by_bp[bp].push_back(bc);
        }
    }
}

struct TableV5 {
    static constexpr size_t SLICE = 5 * 5 * 9 * 33;  // 7425
    int np = 8;
    std::array<int, 9 * 9 * 9> slot_of;
    std::vector<u256> data;

    inline const u256* slice_ptr(int opp, int wp, int bp) const {
        int s = slot_of[(opp * 9 + wp) * 9 + bp];
        return (s < 0) ? nullptr : &data[static_cast<size_t>(s) * SLICE];
    }
    static inline size_t z_idx(int z1, int z2, int z3, int z4) {
        return (((static_cast<size_t>(z1) * 5 + z2) * 9 + z3) * 33) + z4;
    }
};

struct V5BuildScratch {
    std::vector<u256> H2, A1, A2;
    u256 H[5][5][9];
    V5BuildScratch() : H2(19 * 5 * 9 * 5 * 19), A1(5 * 9 * 19 * 5 * 19), A2(5 * 5 * 9 * 19 * 19) {}
};
static V5BuildScratch g_v5_scratch;

// Precomputed exact placement kernel H_qrn[qid][F_B][m1*45 + m2*9 + m3] in __uint128_t!
// Shared across ALL n_fixed, ALL (opp, wp, bp) slices, and ALL bkeys -> ~15x faster P1_H2!
struct QrnKernel {
    int kW = 0;
    std::vector<std::tuple<int, int, int>> qrn;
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
            qr_mask[qW] |= static_cast<uint16_t>(1u << rW);
            q_mask |= static_cast<uint16_t>(1u << qW);
        }
        static __uint128_t T1[11][11][9];
        static __uint128_t T1b[11][9][11];
        static __uint128_t T2[11][5][9];
        static __uint128_t T3[5][9][12];

        for (int q = 0; q <= max_qW; ++q) {
            uint16_t rm = qr_mask[q];
            while (rm) {
                int r = __builtin_ctz(rm); rm &= rm - 1;
                for (int m3pp = 0; m3pp <= 8; ++m3pp) T1[q][r][m3pp] = 0;
            }
        }
        for (const auto& t : qrn) {
            int qW = std::get<0>(t), rW = std::get<1>(t), nW = std::get<2>(t);
            int base_MN = F_B - (kW + qW + rW);
            int m3pp_max = std::min(8, base_MN - nW);
            for (int m3pp = 0; m3pp <= m3pp_max; ++m3pp)
                T1[qW][rW][m3pp] = safe_add_u128(T1[qW][rW][m3pp], BINOM[base_MN - m3pp][nW]);
        }
        for (int qW = 0; qW <= max_qW; ++qW) {
            if (!(q_mask & (1u << qW))) continue;
            int q_max_rW = 31 - __builtin_clz(qr_mask[qW]);
            for (int m3p = 0; m3p <= 8; ++m3p) {
                for (int u_r = 0; u_r <= q_max_rW; ++u_r) T1b[qW][m3p][u_r] = 0;
                uint16_t rm = qr_mask[qW];
                while (rm) {
                    int rW = __builtin_ctz(rm); rm &= rm - 1;
                    int r3_max = std::min(m3p, rW);
                    for (int r3 = 0; r3 <= r3_max; ++r3) {
                        __uint128_t t1v = T1[qW][rW][m3p - r3];
                        if (t1v) T1b[qW][m3p][rW - r3] = safe_add_u128(T1b[qW][m3p][rW - r3], safe_mul_u128(t1v, BINOM[m3p][r3]));
                    }
                }
            }
            int kq = kW + qW;
            for (int m1 = 0; m1 <= 4; ++m1) {
                for (int m3p = 0; m3p <= 8; ++m3p) {
                    int pool_r = F_B - m1 - m3p - kq;
                    __uint128_t acc = 0;
                    if (pool_r >= 0) {
                        int ur_hi = std::min(q_max_rW, pool_r);
                        for (int u_r = 0; u_r <= ur_hi; ++u_r) {
                            __uint128_t bv = T1b[qW][m3p][u_r];
                            if (bv) acc = safe_add_u128(acc, safe_mul_u128(bv, BINOM[pool_r][u_r]));
                        }
                    }
                    T2[qW][m1][m3p] = acc;
                }
            }
        }
        int max_u = kW + max_qW;
        for (int m1 = 0; m1 <= 4; ++m1) {
            for (int m3 = 0; m3 <= 8; ++m3) {
                for (int u = 0; u <= max_u; ++u) T3[m1][m3][u] = 0;
                uint16_t qm = q_mask;
                while (qm) {
                    int qW = __builtin_ctz(qm); qm &= qm - 1;
                    int kq = kW + qW;
                    uint64_t ckq = BINOM[kq][kW];
                    int t3_max = std::min(m3, kq);
                    for (int t3 = 0; t3 <= t3_max; ++t3) {
                        __uint128_t t2v = T2[qW][m1][m3 - t3];
                        if (t2v) T3[m1][m3][kq - t3] = safe_add_u128(T3[m1][m3][kq - t3], safe_mul_u128(t2v, safe_mul_u64(ckq, BINOM[m3][t3])));
                    }
                }
                for (int m2 = 0; m2 <= 4; ++m2) {
                    int U = F_B - m1 - m2 - m3;
                    __uint128_t acc = 0;
                    if (U >= 0) {
                        int u_hi = std::min(max_u, U);
                        for (int u = 0; u <= u_hi; ++u) {
                            __uint128_t t3v = T3[m1][m3][u];
                            if (t3v) acc = safe_add_u128(acc, safe_mul_u128(t3v, BINOM[U][u]));
                        }
                    }
                    out[(m1 * 5 + m2) * 9 + m3] = acc;
                }
            }
        }
        return out;
    }
};

static std::vector<QrnKernel> g_qrn_kernels;
static std::map<std::pair<int, std::vector<std::tuple<int, int, int>>>, int> g_qrn_id_map;

static int get_qrn_id(int kW, std::vector<std::tuple<int, int, int>> qrn) {
    std::sort(qrn.begin(), qrn.end());
    auto key = std::make_pair(kW, qrn);
    auto it = g_qrn_id_map.find(key);
    if (it != g_qrn_id_map.end()) return it->second;
    int id = static_cast<int>(g_qrn_kernels.size());
    g_qrn_id_map.emplace(std::move(key), id);
    g_qrn_kernels.emplace_back();
    g_qrn_kernels.back().kW = kW;
    g_qrn_kernels.back().qrn = std::move(qrn);
    return id;
}

static double g_v5_prof[6]{};  // 0=armies, 1=M_grp, 2=P1_H2, 3=P2_A1, 4=P3_A2, 5=P4_dst

static void build_table_v5(int fixwr, int fixbr, int fixp, int dq, int dr, int db_c, int n_fixed,
                           int wM_filter, int bM_filter, TableV5& tab, bool do_prof = false) {
    auto pnow = []() { return std::chrono::steady_clock::now(); };
    auto pdiff = [](auto a, auto b) { return std::chrono::duration<double>(b - a).count(); };
    auto tp0 = pnow();
    tab.np = 8 - fixp;
    tab.slot_of.fill(-1);
    tab.data.clear();

    // When fixbr > 0, Black's king is fixed on e8, so z1 <= 3, z2 <= 2, z3 <= 4!
    const int cap_z1 = (fixbr > 0) ? 3 : 4;
    const int cap_z2 = (fixbr > 0) ? 2 : 4;
    const int cap_z3 = (fixbr > 0) ? 4 : 8;

    int fixwk = (fixwr > 0) ? 1 : 0;
    int kW = 1 - fixwk;
    int np = tab.np;
    int C0_nok = 31 - 2 * fixp - fixwk - fixwr - fixbr;

    std::array<std::vector<WhiteArmy>, 9> W;
    std::array<std::vector<BlackCollapsed>, 9> B;
    build_white_armies(fixwr, fixp, dq, dr, db_c, wM_filter, W);
    build_black_armies(fixbr, fixp, bM_filter, B);
    if (do_prof) g_v5_prof[0] += pdiff(tp0, pnow());

    // First collect all active (opp, wp, bp) slices dynamically to save memory when wM/bM filtered!
    int min_opp_lb = (fixwr == 0 && fixbr == 0 && fixp == 0 && wM_filter >= 0 && bM_filter >= 0)
                         ? std::max(0, 8 - 2 * (wM_filter + bM_filter))
                         : 0;
    int nslots = 0;
    for (int opp = min_opp_lb; opp <= 8; ++opp) {
        for (int wp = 0; wp <= np; ++wp) {
            if (opp > wp + fixp || W[wp].empty()) continue;
            for (int bp = 0; bp <= np; ++bp) {
                if (opp > bp + fixp || B[bp].empty()) continue;
                tab.slot_of[(opp * 9 + wp) * 9 + bp] = nslots++;
            }
        }
    }
    tab.data.assign(static_cast<size_t>(nslots) * TableV5::SLICE, u256());
    if (nslots == 0) return;

    auto h2_idx = [](int bo, int m1, int m3, int z2, int k4) -> size_t {
        return (((static_cast<size_t>(bo) * 5 + m1) * 9 + m3) * 5 + z2) * 19 + k4;
    };
    auto a1_idx = [](int z1, int m3, int b1, int z2, int k4) -> size_t {
        return (((static_cast<size_t>(z1) * 9 + m3) * 19 + b1) * 5 + z2) * 19 + k4;
    };
    auto a2_idx = [](int z1, int z2, int z3, int k4, int k5) -> size_t {
        return (((static_cast<size_t>(z1) * 5 + z2) * 9 + z3) * 19 + k4) * 19 + k5;
    };

    auto& H2 = g_v5_scratch.H2;
    auto& A1 = g_v5_scratch.A1;
    auto& A2 = g_v5_scratch.A2;

    struct WGroup {
        int a_W, bWc, bWo, S_W, qid;
    };
    std::array<std::vector<std::vector<std::pair<int, u256>>>, 9> M_grp_flat;
    std::array<std::vector<uint32_t>, 9> M_active_bkeys;
    for (int o = 0; o < 9; ++o) { M_grp_flat[o].resize(1900); M_active_bkeys[o].reserve(512); }

    for (int wp = 0; wp <= np; ++wp) {
        if (W[wp].empty()) continue;
        std::map<std::tuple<int, int, int, int>, std::vector<std::tuple<int, int, int>>> wg_map;
        for (const auto& wa : W[wp])
            wg_map[std::make_tuple(wa.a_W, wa.bWc, wa.bWo, wa.S_W)].emplace_back(wa.qW, wa.rW, wa.nW);
        std::vector<WGroup> wgroups;
        wgroups.reserve(wg_map.size());
        for (auto& kv : wg_map) {
            WGroup g;
            std::tie(g.a_W, g.bWc, g.bWo, g.S_W) = kv.first;
            g.qid = get_qrn_id(kW, std::move(kv.second));
            wgroups.push_back(g);
        }

        for (int bp = 0; bp <= np; ++bp) {
            if (B[bp].empty()) continue;
            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0_nok - wp - 2 * bp;
            int Kb = np + C0_nok - 2 * wp - bp;
            for (int o = 0; o < 9; ++o) M_active_bkeys[o].clear();

            auto tm0 = pnow();
            for (int gi = 0; gi < static_cast<int>(wgroups.size()); ++gi) {
                const auto& g = wgroups[gi];
                int qid = g.qid;
                for (const auto& b : B[bp]) {
                    int a = g.a_W + b.a_B;
                    if (Kw - a < 0 || Kb - a < 0) continue;
                    int opp = std::max(0, fixp + wp - (Kw - a));
                    if (opp > wp + fixp || opp > bp + fixp) continue;
                    int Bopp = g.bWo + b.bBo;
                    int Btot = g.bWc + b.bBc + Bopp;
                    int RB = F - Btot - g.S_W;
                    if (RB < 0) continue;
                    __uint128_t bv = b.beta[RB];
                    if (bv == 0) continue;
                    u256 val(bv);
                    val = val.mul_u64(BINOM[Bopp][g.bWo]);
                    uint32_t bkey = static_cast<uint32_t>((g.bWc * 10 + b.bBc) * 19 + Bopp);
                    auto& vec = M_grp_flat[opp][bkey];
                    if (vec.empty()) M_active_bkeys[opp].push_back(bkey);
                    bool merged = false;
                    for (auto& kvq : vec) {
                        if (kvq.first == qid) { kvq.second += val; merged = true; break; }
                    }
                    if (!merged) vec.emplace_back(qid, val);
                }
            }
            if (do_prof) g_v5_prof[1] += pdiff(tm0, pnow());

            for (int opp = 0; opp <= 8; ++opp) {
                if (M_active_bkeys[opp].empty()) continue;
                int slot = tab.slot_of[(opp * 9 + wp) * 9 + bp];
                HARD_CHECK(slot >= 0, "invalid slot in build_table_v5");
                auto t1a = pnow();

                int max_Bopp = 0, max_k4 = 0, max_Btot = 0;
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    int Bopp = static_cast<int>(bkey % 19);
                    int rem = static_cast<int>(bkey / 19);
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
                    int Bopp = static_cast<int>(bkey % 19);
                    int rem = static_cast<int>(bkey / 19);
                    int bBc = rem % 10, bWc = rem / 10;
                    int Btot = bWc + bBc + Bopp;
                    int F_B = F - Btot;
                    if (F_B < 0) { gvec.clear(); continue; }

                    for (int m1 = 0; m1 <= cap_z1; ++m1)
                        for (int m2 = 0; m2 <= cap_z2; ++m2)
                            for (int m3 = 0; m3 <= cap_z3; ++m3)
                                g_v5_scratch.H[m1][m2][m3] = u256();

                    for (const auto& qv : gvec) {
                        const auto& hker = g_qrn_kernels[qv.first].get_H(F_B);
                        const u256& mval = qv.second;
                        for (int m1 = 0; m1 <= cap_z1; ++m1)
                            for (int m2 = 0; m2 <= cap_z2; ++m2) {
                                int base_idx = (m1 * 5 + m2) * 9;
                                for (int m3 = 0; m3 <= cap_z3; ++m3) {
                                    __uint128_t hv = hker[base_idx + m3];
                                    if (hv) g_v5_scratch.H[m1][m2][m3].add_mul_u128(mval, hv);
                                }
                            }
                    }
                    gvec.clear();

                    for (int z2 = 0; z2 <= cap_z2; ++z2) {
                        int d2_max = std::min(z2, bBc);
                        for (int d2 = 0; d2 <= d2_max; ++d2) {
                            int m2 = z2 - d2;
                            int k4 = bWc + bBc - d2;
                            uint64_t mult = safe_mul_u64(BINOM[z2][d2], BINOM[k4][bWc]);
                            for (int m1 = 0; m1 <= cap_z1; ++m1)
                                for (int m3 = 0; m3 <= cap_z3; ++m3) {
                                    const u256& hv = g_v5_scratch.H[m1][m2][m3];
                                    if (!hv.is_zero()) H2[h2_idx(Bopp, m1, m3, z2, k4)].add_mul_u64(hv, mult);
                                }
                        }
                    }
                }

                auto t2a = pnow();
                if (do_prof) g_v5_prof[2] += pdiff(t1a, t2a);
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
                auto t3a = pnow();
                if (do_prof) g_v5_prof[3] += pdiff(t2a, t3a);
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
                auto t4a = pnow();
                if (do_prof) g_v5_prof[4] += pdiff(t3a, t4a);

                u256* dst = &tab.data[static_cast<size_t>(slot) * TableV5::SLICE];
                for (int z1 = 0; z1 <= cap_z1; ++z1)
                    for (int z2 = 0; z2 <= cap_z2; ++z2)
                        for (int z3 = 0; z3 <= cap_z3; ++z3) {
                            int z4_min = std::max(0, F - z2 - 32);
                            int z4_max = std::min(32 - z2, F - z1 - z2 - z3);
                            if (z4_min > z4_max) continue;
                            int k4_hi_all = std::min(max_k4, z4_max);
                            for (int k4 = 0; k4 <= k4_hi_all; ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                int nz_k5[19], n_nz = 0;
                                for (int k5 = 0; k5 <= k5_lim; ++k5)
                                    if (!A2[a2_idx(z1, z2, z3, k4, k5)].is_zero()) nz_k5[n_nz++] = k5;
                                if (n_nz == 0) continue;
                                int z4_lo = std::max(z4_min, k4);
                                for (int z4 = z4_lo; z4 <= z4_max; ++z4) {
                                    int z5 = F - z1 - z2 - z3 - z4;
                                    u256 inner_k5;
                                    for (int ii = 0; ii < n_nz; ++ii) {
                                        int k5 = nz_k5[ii];
                                        if (k5 > z5) break;
                                        inner_k5.add_mul_u64(A2[a2_idx(z1, z2, z3, k4, k5)], BINOM[z5][k5]);
                                    }
                                    if (!inner_k5.is_zero())
                                        dst[TableV5::z_idx(z1, z2, z3, z4)].add_mul_u64(inner_k5, BINOM[z4][k4]);
                                }
                            }
                        }
                if (do_prof) g_v5_prof[5] += pdiff(t4a, pnow());
            }
        }
    }
}

// ============================================================================
// Geometry & Ray Enumeration (exact port of V-P-verified 033 logic)
// ============================================================================
struct GeomSetup {
    uint64_t fixed_mask = 0;
    uint64_t no_wpawn_mask = 0;
    uint8_t zone_of_sq[64]{};
    int z0[6]{};
    int n_fixed = 0;
    bool ck = false;
    bool valid = true;
};

static GeomSetup make_geom(const CastSpec& wc, const CastSpec& bc, int fixp, int wf, int bf,
                           int sk, uint64_t extra_fixed_mask = 0) {
    GeomSetup g;
    int fk = file_of(sk), rk = rank_of(sk);
    g.ck = is_light(sk);

    uint64_t cast_mask = 0;
    for (int s : wc.sqs) cast_mask |= (1ULL << s);
    for (int s : bc.sqs) cast_mask |= (1ULL << s);

    uint64_t ep_mask = 0;
    if (fixp == 1) {
        ep_mask |= (1ULL << sq_of(wf, 5)) | (1ULL << sq_of(bf, 5)) |
                   (1ULL << sq_of(bf, 6)) | (1ULL << sq_of(bf, 7));
    }

    if (bc.fixr > 0) {
        if (sk != sq_of(4, 8)) { g.valid = false; return g; }
    } else if (((cast_mask | ep_mask) >> sk) & 1ULL) {
        g.valid = false; return g;
    }

    if (wc.fixr > 0 && std::abs(fk - 4) <= 1 && std::abs(rk - 1) <= 1) { g.valid = false; return g; }
    if ((wc.name == "K" || wc.name == "KQ") && std::abs(fk - 7) + std::abs(rk - 1) == 1) { g.valid = false; return g; }
    if ((wc.name == "Q" || wc.name == "KQ") && std::abs(fk - 0) + std::abs(rk - 1) == 1) { g.valid = false; return g; }
    if (fixp == 1 && rk == 6 && std::abs(fk - wf) == 1) { g.valid = false; return g; }

    g.fixed_mask = cast_mask | ep_mask | (1ULL << sk) | extra_fixed_mask;
    g.n_fixed = __builtin_popcountll(g.fixed_mask);

    if (rk >= 3) {
        if (fk > 0) g.no_wpawn_mask |= (1ULL << sq_of(fk - 1, rk - 1));
        if (fk < 7) g.no_wpawn_mask |= (1ULL << sq_of(fk + 1, rk - 1));
    }

    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_mask >> s) & 1ULL) { g.zone_of_sq[s] = 0; continue; }
        int df = std::abs(file_of(s) - fk), dr = std::abs(rank_of(s) - rk);
        uint8_t z;
        if (df + dr == 1) z = 1;
        else if (df == 1 && dr == 1) z = 2;
        else if ((df == 1 && dr == 2) || (df == 2 && dr == 1)) z = 3;
        else z = (is_light(s) == g.ck) ? 4 : 5;
        g.zone_of_sq[s] = z;
        g.z0[z]++;
    }
    return g;
}

struct RayEvent {
    int ray_id, dist;
    uint64_t mask;
    int checker_type;  // 0=Q, 1=R, 2=Bc, 3=fixed_castling_R (0 decrement!)
};

static std::vector<RayEvent> enumerate_ray_events(const CastSpec& wc, const CastSpec& bc, int fixp,
                                                  int wf, int bf, int sk) {
    static const int DF[8] = {1, -1, 0, 0, 1, 1, -1, -1};
    static const int DR[8] = {0, 0, 1, -1, 1, -1, 1, -1};
    uint64_t fixed_piece_mask = 0, fixed_wrook_mask = 0, fixed_empty_mask = 0;
    if (wc.fixr > 0) fixed_piece_mask |= (1ULL << sq_of(4, 1));
    if (wc.name == "K" || wc.name == "KQ") { fixed_piece_mask |= (1ULL << sq_of(7, 1)); fixed_wrook_mask |= (1ULL << sq_of(7, 1)); }
    if (wc.name == "Q" || wc.name == "KQ") { fixed_piece_mask |= (1ULL << sq_of(0, 1)); fixed_wrook_mask |= (1ULL << sq_of(0, 1)); }
    for (int s : bc.sqs) fixed_piece_mask |= (1ULL << s);
    if (fixp == 1) {
        fixed_piece_mask |= (1ULL << sq_of(wf, 5)) | (1ULL << sq_of(bf, 5));
        fixed_empty_mask |= (1ULL << sq_of(bf, 6)) | (1ULL << sq_of(bf, 7));
    }
    int fk = file_of(sk), rk = rank_of(sk);
    std::vector<RayEvent> events;
    for (int r = 0; r < 8; ++r) {
        bool is_orth = (r < 4);
        uint64_t path_mask = 0;
        for (int d = 1; d <= 7; ++d) {
            int nf = fk + DF[r] * d, nr = rk + DR[r] * d;
            if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
            int sq = sq_of(nf, nr);
            uint64_t bit = 1ULL << sq;
            path_mask |= bit;
            if (fixed_piece_mask & bit) {
                if (d >= 2 && is_orth && (fixed_wrook_mask & bit))
                    events.push_back({r, d, path_mask, 3});
                break;
            }
            if (fixed_empty_mask & bit) continue;
            if (d >= 2) {
                events.push_back({r, d, path_mask, 0});
                events.push_back({r, d, path_mask, is_orth ? 1 : 2});
            }
        }
    }
    return events;
}

// ============================================================================
// MODULE 1: Exact A2 (All 32 Subcases / 18 Cases Bonf-2, head & cpr)
// ============================================================================
struct GeomTask {
    int wf, bf, sk;
    uint64_t ray_mask;
    uint64_t mult_mult;  // e.g. 2 for L-R mirrored square/EP pair, 1 otherwise
    uint8_t s_kind;      // 0=U, 1=S1, 2=S2
    uint8_t type_mult[10]{};
};

static constexpr int TYPE10_DQ[10]  = {0, 1, 0, 0, 2, 0, 0, 1, 1, 0};
static constexpr int TYPE10_DR[10]  = {0, 0, 1, 0, 0, 2, 0, 1, 0, 1};
static constexpr int TYPE10_DBC[10] = {0, 0, 0, 1, 0, 0, 2, 0, 1, 1};

static inline int type10_id(int dq, int dr, int dbc) {
    if (dq == 0 && dr == 0 && dbc == 0) return 0;
    if (dq == 1 && dr == 0 && dbc == 0) return 1;
    if (dq == 0 && dr == 1 && dbc == 0) return 2;
    if (dq == 0 && dr == 0 && dbc == 1) return 3;
    if (dq == 2 && dr == 0 && dbc == 0) return 4;
    if (dq == 0 && dr == 2 && dbc == 0) return 5;
    if (dq == 0 && dr == 0 && dbc == 2) return 6;
    if (dq == 1 && dr == 1 && dbc == 0) return 7;
    if (dq == 1 && dr == 0 && dbc == 1) return 8;
    if (dq == 0 && dr == 1 && dbc == 1) return 9;
    HARD_CHECK(false, "bad (dq,dr,dbc)");
    return 0;
}

static void collect_subcase_tasks(const CastSpec& wc, const CastSpec& bc, int fixp, bool use_lr_sym,
                                  int only_wf, int only_bf, int only_sk,
                                  std::map<int, std::vector<GeomTask>>& by_nfixed) {
    std::vector<std::pair<int, int>> ep_pairs;
    bool ep_lr_sym = (wc.name == "-" && bc.name == "-" && fixp == 1 && use_lr_sym && only_sk < 0 && only_wf < 0);
    bool c000_lr_sym = (wc.name == "-" && bc.name == "-" && fixp == 0 && use_lr_sym && only_sk < 0);

    if (fixp == 0) {
        ep_pairs.emplace_back(-1, -1);
    } else if (only_wf >= 0) {
        ep_pairs.emplace_back(only_wf, only_bf);
    } else {
        for (int bf = 0; bf < 8; ++bf) {
            if (ep_lr_sym && bf >= 4) continue;  // mirror (bf, wf) <-> (7-bf, 7-wf), weight 2!
            if (bf > 0) ep_pairs.emplace_back(bf - 1, bf);
            if (bf < 7) ep_pairs.emplace_back(bf + 1, bf);
        }
    }

    for (const auto& ep : ep_pairs) {
        int wf = ep.first, bf = ep.second;
        int sk_lo = (only_sk >= 0) ? only_sk : ((bc.fixr > 0) ? sq_of(4, 8) : 0);
        int sk_hi = (only_sk >= 0) ? only_sk : ((bc.fixr > 0) ? sq_of(4, 8) : 63);

        for (int sk = sk_lo; sk <= sk_hi; ++sk) {
            if (c000_lr_sym && file_of(sk) >= 4) continue;
            uint64_t sym_w = (c000_lr_sym || ep_lr_sym) ? 2ULL : 1ULL;

            GeomSetup g0 = make_geom(wc, bc, fixp, wf, bf, sk);
            if (!g0.valid) continue;

            // U task
            {
                GeomTask gt;
                gt.wf = wf; gt.bf = bf; gt.sk = sk; gt.ray_mask = 0;
                gt.mult_mult = sym_w; gt.s_kind = 0;
                gt.type_mult[0] = 1;
                by_nfixed[g0.n_fixed].push_back(gt);
            }

            auto events = enumerate_ray_events(wc, bc, fixp, wf, bf, sk);
            struct G1 { int ray_id, dist; uint64_t mask; std::vector<int> types; };
            std::vector<G1> g1;
            for (const auto& ev : events) {
                if (!g1.empty() && g1.back().ray_id == ev.ray_id && g1.back().dist == ev.dist)
                    g1.back().types.push_back(ev.checker_type);
                else
                    g1.push_back({ev.ray_id, ev.dist, ev.mask, {ev.checker_type}});
            }

            // S1 tasks
            for (const auto& grp : g1) {
                GeomSetup g = make_geom(wc, bc, fixp, wf, bf, sk, grp.mask);
                GeomTask gt;
                gt.wf = wf; gt.bf = bf; gt.sk = sk; gt.ray_mask = grp.mask;
                gt.mult_mult = sym_w; gt.s_kind = 1;
                for (int t : grp.types) {
                    int tid = type10_id(t == 0, t == 1, t == 2);
                    gt.type_mult[tid]++;
                }
                by_nfixed[g.n_fixed].push_back(gt);
            }

            // S2 tasks
            for (size_t i = 0; i < g1.size(); ++i) {
                for (size_t j = i + 1; j < g1.size(); ++j) {
                    if (g1[i].ray_id == g1[j].ray_id) continue;
                    HARD_CHECK((g1[i].mask & g1[j].mask) == 0, "distinct rays disjoint");
                    uint64_t pmask = g1[i].mask | g1[j].mask;
                    GeomSetup g = make_geom(wc, bc, fixp, wf, bf, sk, pmask);
                    GeomTask gt;
                    gt.wf = wf; gt.bf = bf; gt.sk = sk; gt.ray_mask = pmask;
                    gt.mult_mult = sym_w; gt.s_kind = 2;
                    for (int t1 : g1[i].types) {
                        for (int t2 : g1[j].types) {
                            int tid = type10_id((t1 == 0) + (t2 == 0), (t1 == 1) + (t2 == 1),
                                                (t1 == 2) + (t2 == 2));
                            gt.type_mult[tid]++;
                        }
                    }
                    by_nfixed[g.n_fixed].push_back(gt);
                }
            }
        }
    }
}

static constexpr uint64_t RANKS_2_TO_7 = 0x00FFFFFFFFFFFF00ULL;

static inline u256 dot_states_v5(const std::vector<std::pair<uint32_t, uint64_t>>& stv,
                                 const TableV5& tab, const int z0[6]) {
    u256 res;
    for (const auto& st : stv) {
        int opp, wp, bp, p1, p2, p3, p4;
        decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
        const u256* sl = tab.slice_ptr(opp, wp, bp);
        if (!sl) continue;
        const u256& v = sl[TableV5::z_idx(z0[1] - p1, z0[2] - p2, z0[3] - p3, z0[4] - p4)];
        if (!v.is_zero()) res.add_mul_u64(v, st.second);
    }
    return res;
}

static inline u256 dot_fast_v5(const A2FastOut& st, const TableV5& tab,
                               int z1, int z2, int z3, int z4) {
    u256 res;
    const int z_base = TableV5::z_idx(z1, z2, z3, z4);
    const size_t nsl = st.active_owb.size();
    for (size_t i = 0; i < nsl; ++i) {
        int slot = tab.slot_of[st.active_owb[i]];
        if (slot < 0) continue;
        const u256* sl = &tab.data[static_cast<size_t>(slot) * TableV5::SLICE];
        uint32_t beg = st.slice_beg[i], end = st.slice_end[i];
        for (uint32_t j = beg; j < end; ++j) {
            const auto& e = st.elems[j];
            const u256& v = sl[z_base - static_cast<int>(e.p_off)];
            if (!v.is_zero()) res.add_mul_u64(v, e.val);
        }
    }
    return res;
}

static void eval_subcase_a2(const CastSpec& wc, const CastSpec& bc, int fixp, bool do_head,
                            bool do_cpr, bool use_lr_sym,
                            std::map<std::tuple<int, int, int, int, int, int, int>, TableV5>& v5c,
                            u256& U_h, u256& S1_h, u256& S2_h, u256& U_c, u256& S1_c, u256& S2_c,
                            int only_wf = -1, int only_bf = -1, int only_sk = -1) {
    U_h = S1_h = S2_h = U_c = S1_c = S2_c = u256();
    bool same_hc = (fixp == 0);
    auto get_v5 = [&](int dq, int dr, int dbc, int nf) -> const TableV5& {
        auto key = std::make_tuple(wc.fixr, bc.fixr, fixp, dq, dr, dbc, nf);
        auto it = v5c.find(key);
        if (it == v5c.end()) {
            auto& t = v5c[key];
            build_table_v5(wc.fixr, bc.fixr, fixp, dq, dr, dbc, nf, -1, -1, t);
            return t;
        }
        return it->second;
    };

    std::map<int, std::vector<GeomTask>> by_nf;
    collect_subcase_tasks(wc, bc, fixp, use_lr_sym, only_wf, only_bf, only_sk, by_nf);

    // Canonical Pawn-DP Trie + Exact (s_kind, tid, nf, z0[1..4]) Aggregation:
    // Collapses all (wf, bf, sk, ray_mask) tasks that share identical canonical non-EP/EP
    // file transitions across the entire subcase, and shares non-EP prefix convolutions in a Trie!
    struct AggDotKey {
        uint8_t s_kind, tid, nf, z1, z2, z3, z4;
        bool operator<(const AggDotKey& o) const {
            return std::tie(s_kind, tid, nf, z1, z2, z3, z4) <
                   std::tie(o.s_kind, o.tid, o.nf, o.z1, o.z2, o.z3, o.z4);
        }
    };
    using FTPtr = const std::vector<FileTrans>*;
    struct EpLeafKey {
        FTPtr wf_h = nullptr, bf_h = nullptr, wf_c = nullptr, bf_c = nullptr;
        bool operator<(const EpLeafKey& o) const {
            return std::tie(wf_h, bf_h, wf_c, bf_c) < std::tie(o.wf_h, o.bf_h, o.wf_c, o.bf_c);
        }
    };
    struct NonEpTrieNode {
        std::vector<std::pair<FTPtr, int>> edges;
        std::map<EpLeafKey, std::map<AggDotKey, uint64_t>> ep_leaves;
    };

    // One Trie per (n0, n1) root (<= 45 roots), seeded from g_far_dp[fixp][n0][n1]!
    std::map<std::pair<int, int>, std::vector<NonEpTrieNode>> root_tries;
    std::vector<FTPtr> non_ep_ptrs;
    non_ep_ptrs.reserve(8);

    for (const auto& kv : by_nf) {
        for (const auto& gt : kv.second) {
            GeomSetup g = make_geom(wc, bc, fixp, gt.wf, gt.bf, gt.sk, gt.ray_mask);
            int n0 = 0, n1 = 0;
            non_ep_ptrs.clear();
            for (int f = 0; f < 8; ++f) {
                bool is_ep_file = (fixp == 1 && (f == gt.wf || f == gt.bf));
                if (is_ep_file) continue;
                bool is_untouched = true;
                for (int r = 2; r <= 7; ++r) {
                    int sq = sq_of(f, r);
                    if ((g.fixed_mask >> sq) & 1ULL) { is_untouched = false; break; }
                    if ((g.no_wpawn_mask >> sq) & 1ULL) { is_untouched = false; break; }
                    uint8_t z = g.zone_of_sq[sq];
                    if (z == 1 || z == 2 || z == 3) { is_untouched = false; break; }
                }
                if (is_untouched) {
                    if (is_light_fr(f, 2) == g.ck) n0++;
                    else n1++;
                } else {
                    non_ep_ptrs.push_back(&get_file_trans_cached(
                        f, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, fixp, gt.wf, gt.bf, true, false));
                }
            }
            // Canonical smallest-first ordering maximizes prefix sharing & minimizes intermediate DP size!
            std::sort(non_ep_ptrs.begin(), non_ep_ptrs.end(), [](FTPtr a, FTPtr b) {
                if (a->size() != b->size()) return a->size() < b->size();
                return a < b;
            });

            EpLeafKey ek;
            if (fixp == 1) {
                ek.wf_h = &get_file_trans_cached(gt.wf, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, 1, gt.wf, gt.bf, true, false);
                ek.bf_h = &get_file_trans_cached(gt.bf, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, 1, gt.wf, gt.bf, true, false);
                ek.wf_c = &get_file_trans_cached(gt.wf, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, 1, gt.wf, gt.bf, false, false);
                ek.bf_c = &get_file_trans_cached(gt.bf, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, 1, gt.wf, gt.bf, false, false);
            }

            auto& trie = root_tries[std::make_pair(n0, n1)];
            if (trie.empty()) trie.emplace_back();
            int cur_node = 0;
            for (FTPtr fp : non_ep_ptrs) {
                int nxt = -1;
                for (const auto& ed : trie[cur_node].edges) {
                    if (ed.first == fp) { nxt = ed.second; break; }
                }
                if (nxt < 0) {
                    nxt = static_cast<int>(trie.size());
                    trie.emplace_back();
                    trie[cur_node].edges.emplace_back(fp, nxt);
                }
                cur_node = nxt;
            }
            auto& agg = trie[cur_node].ep_leaves[ek];
            for (int tid = 0; tid < 10; ++tid) {
                if (!gt.type_mult[tid]) continue;
                uint64_t mult = safe_mul_u64(gt.mult_mult, gt.type_mult[tid]);
                AggDotKey dk{gt.s_kind, static_cast<uint8_t>(tid), static_cast<uint8_t>(g.n_fixed),
                             static_cast<uint8_t>(g.z0[1]), static_cast<uint8_t>(g.z0[2]),
                             static_cast<uint8_t>(g.z0[3]), static_cast<uint8_t>(g.z0[4])};
                uint64_t& dst_m = agg[dk];
                dst_m = safe_add_u64(dst_m, mult);
            }
        }
    }

    bool run_h = same_hc ? (do_head || do_cpr) : do_head;
    bool run_c = same_hc ? false : do_cpr;

    // Fixed tight strides for the entire subcase (enables direct Trie DFS without re-indexing!)
    const int np = 8 - fixp;
    constexpr uint32_t d_p4 = 17, d_p3 = 9, d_p2 = 5, d_p1 = 5;
    const uint32_t d_bp = static_cast<uint32_t>(np + 1);
    const uint32_t d_wp = static_cast<uint32_t>(np + 1);
    constexpr uint32_t d_opp = 9;
    const uint32_t s_p4 = 1;
    const uint32_t s_p3 = s_p4 * d_p4;
    const uint32_t s_p2 = s_p3 * d_p3;
    const uint32_t s_p1 = s_p2 * d_p2;
    const uint32_t s_bp = s_p1 * d_p1;
    const uint32_t s_wp = s_bp * d_bp;
    const uint32_t s_opp = s_wp * d_wp;
    const uint32_t total_sz = d_opp * s_opp;
    if (g_dp.buf.size() < total_sz) g_dp.buf.assign(total_sz, 0);

    auto& buf = g_dp.buf;
    auto& next_active = g_dp.next_active;
    auto& next_opp = g_dp.next_opp;
    auto& next_wp = g_dp.next_wp;
    auto& next_bp = g_dp.next_bp;

    auto convolve_into = [&](const std::vector<A2DPState>& src, const std::vector<FileTrans>& raw_ft,
                             std::vector<A2DPState>& dst) {
        std::vector<A2StepTrans> tv;
        tv.reserve(raw_ft.size());
        for (const auto& t : raw_ft) {
            uint32_t d = t.dop * s_opp + t.dw * s_wp + t.db * s_bp + t.dp1 * s_p1 + t.dp2 * s_p2 +
                         t.dp3 * s_p3 + t.dp4 * s_p4;
            tv.push_back({t.dop, t.dw, t.db, d, t.ways});
        }
        next_active.clear();
        next_opp.clear();
        next_wp.clear();
        next_bp.clear();
        for (const auto& st : src) {
            int rw = np - st.wp, rb = np - st.bp;
            for (const auto& t : tv) {
                if (t.dw > rw) break;
                if (t.db > rb) continue;
                uint32_t nidx = st.idx + t.delta_idx;
                uint64_t add = safe_mul_u64(st.val, t.ways);
                if (buf[nidx] == 0) {
                    next_active.push_back(nidx);
                    next_opp.push_back(static_cast<uint8_t>(st.opp + t.dop));
                    next_wp.push_back(static_cast<uint8_t>(st.wp + t.dw));
                    next_bp.push_back(static_cast<uint8_t>(st.bp + t.db));
                }
                buf[nidx] = safe_add_u64(buf[nidx], add);
            }
        }
        dst.clear();
        dst.reserve(next_active.size());
        for (size_t k = 0; k < next_active.size(); ++k) {
            uint32_t idx = next_active[k];
            dst.push_back({idx, next_opp[k], next_wp[k], next_bp[k], buf[idx]});
            buf[idx] = 0;
        }
    };

    static std::array<std::vector<A2FastElem>, 729> owb_buckets;
    std::vector<int> used_owb;
    used_owb.reserve(512);
    auto emit_fast = [&](const std::vector<A2DPState>& vec, A2FastOut& out) {
        used_owb.clear();
        for (const auto& st : vec) {
            int owb = (static_cast<int>(st.opp) * 9 + st.wp) * 9 + st.bp;
            auto& bk = owb_buckets[owb];
            if (bk.empty()) used_owb.push_back(owb);
            uint32_t rem = st.idx - (st.opp * s_opp + st.wp * s_wp + st.bp * s_bp);
            int p4 = static_cast<int>(rem % d_p4); rem /= d_p4;
            int p3 = static_cast<int>(rem % d_p3); rem /= d_p3;
            int p2 = static_cast<int>(rem % d_p2);
            int p1 = static_cast<int>(rem / d_p2);
            uint16_t p_off = static_cast<uint16_t>(TableV5::z_idx(p1, p2, p3, p4));
            bk.push_back({p_off, st.val});
        }
        out.active_owb.clear();
        out.slice_beg.clear();
        out.slice_end.clear();
        out.elems.clear();
        out.elems.reserve(vec.size());
        for (int owb : used_owb) {
            auto& bk = owb_buckets[owb];
            uint32_t beg = static_cast<uint32_t>(out.elems.size());
            out.elems.insert(out.elems.end(), bk.begin(), bk.end());
            uint32_t end = static_cast<uint32_t>(out.elems.size());
            out.active_owb.push_back(owb);
            out.slice_beg.push_back(beg);
            out.slice_end.push_back(end);
            bk.clear();
        }
    };

    std::vector<A2DPState> stack_dp[9];
    std::vector<A2DPState> ep_tmp1, ep_tmp2;
    A2FastOut fast_out;

    auto dot_agg_map = [&](const A2FastOut& fout, const std::map<AggDotKey, uint64_t>& agg,
                           u256& dstU, u256& dstS1, u256& dstS2) {
        for (const auto& akv : agg) {
            const auto& dk = akv.first;
            uint64_t mult = akv.second;
            const auto& tab = get_v5(TYPE10_DQ[dk.tid], TYPE10_DR[dk.tid], TYPE10_DBC[dk.tid], dk.nf);
            u256 v = dot_fast_v5(fout, tab, dk.z1, dk.z2, dk.z3, dk.z4);
            if (dk.s_kind == 0) dstU.add_mul_u64(v, mult);
            else if (dk.s_kind == 1) dstS1.add_mul_u64(v, mult);
            else dstS2.add_mul_u64(v, mult);
        }
    };

    for (const auto& rkv : root_tries) {
        int n0 = rkv.first.first, n1 = rkv.first.second;
        const auto& trie = rkv.second;
        stack_dp[0].clear();
        const auto& farv = g_far_dp[fixp][n0][n1];
        stack_dp[0].reserve(farv.size());
        for (const auto& fs : farv) {
            uint32_t idx = fs.opp * s_opp + fs.wp * s_wp + fs.bp * s_bp + fs.p4 * s_p4;
            stack_dp[0].push_back({idx, fs.opp, fs.wp, fs.bp, fs.ways});
        }

        auto dfs = [&](auto&& self, int node, int depth) -> void {
            const auto& nd = trie[node];
            if (!nd.ep_leaves.empty()) {
                if (fixp == 0) {
                    emit_fast(stack_dp[depth], fast_out);
                    for (const auto& ekv : nd.ep_leaves) {
                        if (run_h) dot_agg_map(fast_out, ekv.second, U_h, S1_h, S2_h);
                    }
                } else {
                    for (const auto& ekv : nd.ep_leaves) {
                        const auto& ek = ekv.first;
                        if (run_h) {
                            if (ek.wf_h->size() <= ek.bf_h->size()) {
                                convolve_into(stack_dp[depth], *ek.wf_h, ep_tmp1);
                                convolve_into(ep_tmp1, *ek.bf_h, ep_tmp2);
                            } else {
                                convolve_into(stack_dp[depth], *ek.bf_h, ep_tmp1);
                                convolve_into(ep_tmp1, *ek.wf_h, ep_tmp2);
                            }
                            emit_fast(ep_tmp2, fast_out);
                            dot_agg_map(fast_out, ekv.second, U_h, S1_h, S2_h);
                        }
                        if (run_c) {
                            if (ek.wf_c->size() <= ek.bf_c->size()) {
                                convolve_into(stack_dp[depth], *ek.wf_c, ep_tmp1);
                                convolve_into(ep_tmp1, *ek.bf_c, ep_tmp2);
                            } else {
                                convolve_into(stack_dp[depth], *ek.bf_c, ep_tmp1);
                                convolve_into(ep_tmp1, *ek.wf_c, ep_tmp2);
                            }
                            emit_fast(ep_tmp2, fast_out);
                            dot_agg_map(fast_out, ekv.second, U_c, S1_c, S2_c);
                        }
                    }
                }
            }
            for (const auto& ed : nd.edges) {
                convolve_into(stack_dp[depth], *ed.first, stack_dp[depth + 1]);
                self(self, ed.second, depth + 1);
            }
        };
        dfs(dfs, 0, 0);
    }

    if (same_hc) {
        if (do_cpr) { U_c = U_h; S1_c = S1_h; S2_c = S2_h; }
        if (!do_head) { U_h = S1_h = S2_h = u256(); }
    }
}

// ============================================================================
// MODULE 2: Exact Mode B (14 (wM, bM) pairs with 1 <= wM+bM <= 4) on case 000!
// Uses Global 2-Trie (ck=0 & ck=1) Prefix DFS across ALL squares + R_PRE jumps +
// frozen-zone CSR cache-resident DP + leaf-aggregated division-free dot_fast_v5!
// ============================================================================
struct MBDotKey {
    uint8_t tid, nf, z1, z2, z3, z4;
    bool operator<(const MBDotKey& o) const {
        return std::tie(tid, nf, z1, z2, z3, z4) < std::tie(o.tid, o.nf, o.z1, o.z2, o.z3, o.z4);
    }
};
struct MBTarget {
    int16_t sq_slot;   // 0..63 for main squares; -(mi+1) for mirror_chk_sqs[mi]
    uint64_t mult;
};
struct MBLeafDot {
    MBDotKey key;
    std::vector<MBTarget> targets;
};
struct MBTrieEdge {
    const std::vector<FileTrans>* ft;
    uint8_t fz1, fz2, fz3, fz4;
    int child;
};
struct MBTrieNode {
    std::vector<MBTrieEdge> edges;
    std::vector<MBLeafDot> dots;  // populated only at depth 8 (deduplicated across squares & rays!)
};

static void run_modeb_case000(int only_sk, int only_pi, int pi_lo_arg, int pi_hi_arg, bool gplus_only) {
    auto t0 = std::chrono::steady_clock::now();
    const auto& wc = WCASTS[0];
    const auto& bc = BCASTS[0];

    int pi_lo = (only_pi >= 0) ? only_pi : (pi_lo_arg >= 0 ? pi_lo_arg : 0);
    int pi_hi = (only_pi >= 0) ? only_pi : (pi_hi_arg >= 0 ? pi_hi_arg : (NUM_WB_PAIRS - 1));
    std::printf("# mode=modeb scope=case000 gplus_only=%d only_sk=%d pi_range=%d..%d\n",
                gplus_only ? 1 : 0, only_sk, pi_lo, pi_hi);
    std::fflush(stdout);

    std::array<u256, 64> sk_Uf, sk_S1f, sk_S2f;
    u256 tot_Uf, tot_S1f, tot_S2f;

    std::vector<int> sqs;
    if (only_sk >= 0) {
        sqs.push_back(only_sk);
    } else {
        for (int r = 1; r <= 8; ++r)
            for (int f = 0; f < 4; ++f) sqs.push_back(sq_of(f, r));
    }
    std::vector<int> mirror_chk_sqs;
    if (only_sk < 0) {
        mirror_chk_sqs.push_back(sq_of(7, 1));  // h1 (mirrors a1, ck=1 vs ck=0)
        mirror_chk_sqs.push_back(sq_of(4, 4));  // e4 (mirrors d4, ck=1 vs ck=0)
    }

    // Pre-build untouched normal file transition pointers for ck in {0, 1}
    const std::vector<FileTrans>* untouched_ptr[2][8]{};
    for (int ck_bit = 0; ck_bit < 2; ++ck_bit) {
        bool ck = (ck_bit == 1);
        uint8_t zsq[64]{};
        for (int f = 0; f < 8; ++f) {
            for (int r = 2; r <= 7; ++r)
                zsq[sq_of(f, r)] = (is_light_fr(f, r) == ck) ? 4 : 5;
            untouched_ptr[ck_bit][f] =
                &get_file_trans_cached(f, 0ULL, 0ULL, zsq, 0, -1, -1, true, true);
        }
    }

    // Build TWO Global 8-file Prefix Tries (ck=0 & ck=1) sharing prefixes across ALL squares!
    std::vector<MBTrieNode> global_trie[2];
    std::vector<std::map<MBDotKey, std::map<int16_t, uint64_t>>> leaf_acc[2];
    for (int c = 0; c < 2; ++c) {
        global_trie[c].emplace_back();
        leaf_acc[c].emplace_back();
    }

    auto insert_sq_into_global_trie = [&](int sk, int16_t sq_slot) {
        int ck_bit = is_light(sk) ? 1 : 0;
        auto& trie = global_trie[ck_bit];
        auto& lacc = leaf_acc[ck_bit];

        std::map<int, std::vector<GeomTask>> by_nf;
        collect_subcase_tasks(wc, bc, 0, false, -1, -1, sk, by_nf);

        std::map<uint64_t, std::vector<std::pair<GeomTask, GeomSetup>>> by_r27;
        for (const auto& kv : by_nf) {
            for (const auto& gt : kv.second) {
                if (gplus_only && gt.s_kind == 2) continue;
                GeomSetup g = make_geom(wc, bc, 0, -1, -1, sk, gt.ray_mask);
                by_r27[gt.ray_mask & RANKS_2_TO_7].emplace_back(gt, g);
            }
        }

        for (auto& kv : by_r27) {
            uint64_t r27 = kv.first;
            GeomSetup g = make_geom(wc, bc, 0, -1, -1, sk, r27);
            int cur_node = 0;
            for (int step = 0; step < 8; ++step) {
                int f = 7 - step;
                const auto* ft = &get_file_trans_cached(f, g.fixed_mask, g.no_wpawn_mask,
                                                        g.zone_of_sq, 0, -1, -1, true, true);
                uint8_t fz1 = 0, fz2 = 0, fz3 = 0, fz4 = 0;
                for (int r = 2; r <= 7; ++r) {
                    int sq = sq_of(f, r);
                    if ((g.fixed_mask >> sq) & 1ULL) continue;
                    uint8_t z = g.zone_of_sq[sq];
                    if (z == 1) fz1++;
                    else if (z == 2) fz2++;
                    else if (z == 3) fz3++;
                    else if (z == 4) fz4++;
                }
                int nxt = -1;
                for (const auto& e : trie[cur_node].edges) {
                    if (e.ft == ft && e.fz1 == fz1 && e.fz2 == fz2 && e.fz3 == fz3 && e.fz4 == fz4) {
                        nxt = e.child;
                        break;
                    }
                }
                if (nxt < 0) {
                    nxt = static_cast<int>(trie.size());
                    trie.emplace_back();
                    lacc.emplace_back();
                    trie[cur_node].edges.push_back({ft, fz1, fz2, fz3, fz4, nxt});
                }
                cur_node = nxt;
            }
            auto& nd_acc = lacc[cur_node];
            for (const auto& pr : kv.second) {
                const auto& gt = pr.first;
                const auto& gf = pr.second;
                for (int tid = 0; tid < 10; ++tid) {
                    if (!gt.type_mult[tid]) continue;
                    MBDotKey dk{static_cast<uint8_t>(tid), static_cast<uint8_t>(gf.n_fixed),
                                static_cast<uint8_t>(gf.z0[1]), static_cast<uint8_t>(gf.z0[2]),
                                static_cast<uint8_t>(gf.z0[3]), static_cast<uint8_t>(gf.z0[4])};
                    uint64_t& mref = nd_acc[dk][sq_slot];
                    mref = safe_add_u64(mref, gt.type_mult[tid]);
                }
            }
        }
    };

    for (int sk : sqs) insert_sq_into_global_trie(sk, static_cast<int16_t>(sk));
    for (size_t mi = 0; mi < mirror_chk_sqs.size(); ++mi)
        insert_sq_into_global_trie(mirror_chk_sqs[mi], static_cast<int16_t>(-(static_cast<int>(mi) + 1)));

    // Compact leaf_acc into flat vectors inside global_trie
    for (int c = 0; c < 2; ++c) {
        for (size_t ni = 0; ni < global_trie[c].size(); ++ni) {
            for (const auto& kv : leaf_acc[c][ni]) {
                MBLeafDot ld;
                ld.key = kv.first;
                for (const auto& tkv : kv.second) ld.targets.push_back({tkv.first, tkv.second});
                global_trie[c][ni].dots.push_back(std::move(ld));
            }
        }
        leaf_acc[c].clear();
    }

    std::vector<u256> mir_Uf(mirror_chk_sqs.size()), mir_S1f(mirror_chk_sqs.size()), mir_S2f(mirror_chk_sqs.size());
    std::vector<MBDPState> cur_stack[8];
    A2FastOut fast_out;

    for (int pi = pi_lo; pi <= pi_hi; ++pi) {
        auto tp0 = std::chrono::steady_clock::now();
        int wM = WB_PAIRS[pi][0], bM = WB_PAIRS[pi][1];
        ensure_modeb_rpre(pi);
        double t_rpre = std::chrono::duration<double>(std::chrono::steady_clock::now() - tp0).count();
        double t_v5 = 0.0, t_dot = 0.0;
        int n_v5_builds = 0, n_dp_steps = 0;

        std::map<std::tuple<int, int, int, int>, TableV5> v5_wb;
        auto get_v5 = [&](int dq, int dr, int dbc, int nf) -> const TableV5& {
            auto key = std::make_tuple(dq, dr, dbc, nf);
            auto it = v5_wb.find(key);
            if (it == v5_wb.end()) {
                auto tv0 = std::chrono::steady_clock::now();
                auto& t = v5_wb[key];
                build_table_v5(0, 0, 0, dq, dr, dbc, nf, wM, bM, t);
                t_v5 += std::chrono::duration<double>(std::chrono::steady_clock::now() - tv0).count();
                n_v5_builds++;
                return t;
            }
            return it->second;
        };

        std::array<u256, 64> pi_sk_u, pi_sk_s1, pi_sk_s2;
        std::vector<u256> pi_mir_u(mirror_chk_sqs.size()), pi_mir_s1(mirror_chk_sqs.size()), pi_mir_s2(mirror_chk_sqs.size());

        for (int ck_bit = 0; ck_bit < 2; ++ck_bit) {
            const auto& trie = global_trie[ck_bit];
            if (trie[0].edges.empty()) continue;

            auto dfs = [&](auto&& self, int node, int step, bool is_untouched, int cz1, int cz2,
                           int cz3, int cz4) -> void {
                int f = 7 - step;
                bool loaded_rpre = false;
                for (const auto& e : trie[node].edges) {
                    int nz1 = cz1 + e.fz1, nz2 = cz2 + e.fz2, nz3 = cz3 + e.fz3, nz4 = cz4 + e.fz4;
                    if (step < 7) {
                        if (is_untouched && e.ft == untouched_ptr[ck_bit][f] && step + 1 <= 6) {
                            self(self, e.child, step + 1, true, nz1, nz2, nz3, nz4);
                            continue;
                        }
                        if (is_untouched && !loaded_rpre) {
                            const auto& rpre = g_rpre[pi][ck_bit][step];
                            cur_stack[step].clear();
                            cur_stack[step].reserve(rpre.size());
                            for (const auto& ps : rpre)
                                cur_stack[step].push_back(
                                    {ps.dfa, ps.opp, ps.wp, ps.bp, 0, 0, 0, ps.p4, ps.ways});
                            loaded_rpre = true;
                        }
                        n_dp_steps++;
                        modeb_dp_one_step(pi, step, 1, nz1, nz2, nz3, nz4, *e.ft, cur_stack[step],
                                          cur_stack[step + 1], nullptr, nullptr);
                        self(self, e.child, step + 1, false, nz1, nz2, nz3, nz4);
                    } else {
                        HARD_CHECK(!is_untouched, "step 7 must not be untouched");
                        n_dp_steps++;
                        modeb_dp_one_step(pi, 7, 1, nz1, nz2, nz3, nz4, *e.ft, cur_stack[7],
                                          cur_stack[7], nullptr, &fast_out);
                        for (const auto& ld : trie[e.child].dots) {
                            const auto& dk = ld.key;
                            const auto& tab =
                                get_v5(TYPE10_DQ[dk.tid], TYPE10_DR[dk.tid], TYPE10_DBC[dk.tid], dk.nf);
                            auto td0 = std::chrono::steady_clock::now();
                            u256 v = dot_fast_v5(fast_out, tab, dk.z1, dk.z2, dk.z3, dk.z4);
                            t_dot += std::chrono::duration<double>(std::chrono::steady_clock::now() - td0).count();
                            for (const auto& tgt : ld.targets) {
                                if (tgt.sq_slot >= 0) {
                                    int sk = tgt.sq_slot;
                                    if (dk.tid == 0) pi_sk_u[sk].add_mul_u64(v, tgt.mult);
                                    else if (dk.tid <= 3) pi_sk_s1[sk].add_mul_u64(v, tgt.mult);
                                    else pi_sk_s2[sk].add_mul_u64(v, tgt.mult);
                                } else {
                                    int mi = -(tgt.sq_slot + 1);
                                    if (dk.tid == 0) pi_mir_u[mi].add_mul_u64(v, tgt.mult);
                                    else if (dk.tid <= 3) pi_mir_s1[mi].add_mul_u64(v, tgt.mult);
                                    else pi_mir_s2[mi].add_mul_u64(v, tgt.mult);
                                }
                            }
                        }
                    }
                }
            };
            dfs(dfs, 0, 0, true, 0, 0, 0, 0);
        }

        u256 pi_Uf, pi_S1f, pi_S2f;
        for (int sk : sqs) {
            const auto& sq_u = pi_sk_u[sk];
            const auto& sq_s1 = pi_sk_s1[sk];
            const auto& sq_s2 = pi_sk_s2[sk];
            HARD_CHECK(sq_u + sq_s2 >= sq_s1 || gplus_only, "Mode B fail bonf2 negative!");
            sk_Uf[sk] += sq_u;
            sk_S1f[sk] += sq_s1;
            sk_S2f[sk] += sq_s2;

            uint64_t mult = (only_sk >= 0) ? 1ULL : 2ULL;
            pi_Uf.add_mul_u64(sq_u, mult);
            pi_S1f.add_mul_u64(sq_s1, mult);
            pi_S2f.add_mul_u64(sq_s2, mult);

            if (only_sk < 0) {
                int msk = sq_of(7 - file_of(sk), rank_of(sk));
                sk_Uf[msk] += sq_u;
                sk_S1f[msk] += sq_s1;
                sk_S2f[msk] += sq_s2;
            }
            if (only_sk < 0 && (sk == sq_of(0, 1) || sk == sq_of(3, 4))) {
                u256 b2f = gplus_only ? u256() : ((sq_u + sq_s2) - sq_s1);
                std::printf("MODEB_SK_WB %s (%d,%d) U_fail=%s S1_fail=%s S2_fail=%s B2_fail=%s\n",
                            sq_name(sk).c_str(), wM, bM, sq_u.to_string().c_str(),
                            sq_s1.to_string().c_str(), sq_s2.to_string().c_str(),
                            b2f.to_string().c_str());
            }
        }

        for (size_t mi = 0; mi < mirror_chk_sqs.size(); ++mi) {
            int msk = mirror_chk_sqs[mi];
            int lsk = sq_of(7 - file_of(msk), rank_of(msk));
            HARD_CHECK(pi_mir_u[mi] == pi_sk_u[lsk] && pi_mir_s1[mi] == pi_sk_s1[lsk] &&
                           pi_mir_s2[mi] == pi_sk_s2[lsk],
                       "Mode B direct right-half mirror mismatch!");
            mir_Uf[mi] += pi_mir_u[mi];
            mir_S1f[mi] += pi_mir_s1[mi];
            mir_S2f[mi] += pi_mir_s2[mi];
        }

        u256 pi_B2f = gplus_only ? u256() : ((pi_Uf + pi_S2f) - pi_S1f);
        tot_Uf += pi_Uf;
        tot_S1f += pi_S1f;
        tot_S2f += pi_S2f;
        double psec = std::chrono::duration<double>(std::chrono::steady_clock::now() - tp0).count();
        std::printf("MODEB_WB (%d,%d) U_fail=%s S1_fail=%s S2_fail=%s B2_fail=%s  (%.2fs | rpre=%.2fs v5=%.2fs[%d] dot=%.2fs dp=%.2fs[%d])\n",
                    wM, bM, pi_Uf.to_string().c_str(), pi_S1f.to_string().c_str(),
                    pi_S2f.to_string().c_str(), pi_B2f.to_string().c_str(), psec,
                    t_rpre, t_v5, n_v5_builds, t_dot, psec - t_rpre - t_v5 - t_dot, n_dp_steps);
        std::fflush(stdout);
    }

    if (only_sk >= 0) {
        u256 b2f = gplus_only ? u256() : ((sk_Uf[only_sk] + sk_S2f[only_sk]) - sk_S1f[only_sk]);
        std::printf("MODEB_SINGLE_SK %s U_fail=%s S1_fail=%s S2_fail=%s B2_fail=%s\n",
                    sq_name(only_sk).c_str(), sk_Uf[only_sk].to_string().c_str(),
                    sk_S1f[only_sk].to_string().c_str(), sk_S2f[only_sk].to_string().c_str(),
                    b2f.to_string().c_str());
    } else {
        for (int r = 1; r <= 8; ++r) {
            for (int f = 0; f < 8; ++f) {
                int sk = sq_of(f, r);
                u256 b2f = gplus_only ? u256() : ((sk_Uf[sk] + sk_S2f[sk]) - sk_S1f[sk]);
                std::printf("MODEB_SK %s U_fail=%s S1_fail=%s S2_fail=%s B2_fail=%s\n",
                            sq_name(sk).c_str(), sk_Uf[sk].to_string().c_str(),
                            sk_S1f[sk].to_string().c_str(), sk_S2f[sk].to_string().c_str(),
                            b2f.to_string().c_str());
            }
        }
        for (size_t mi = 0; mi < mirror_chk_sqs.size(); ++mi) {
            int msk = mirror_chk_sqs[mi];
            u256 mb2 = gplus_only ? u256() : ((mir_Uf[mi] + mir_S2f[mi]) - mir_S1f[mi]);
            std::printf("MODEB_MIRROR_CHECK %s U_fail=%s S1_fail=%s S2_fail=%s B2_fail=%s\n",
                        sq_name(msk).c_str(), mir_Uf[mi].to_string().c_str(),
                        mir_S1f[mi].to_string().c_str(), mir_S2f[mi].to_string().c_str(),
                        mb2.to_string().c_str());
        }
    }

    u256 tot_B2f = gplus_only ? u256() : ((tot_Uf + tot_S2f) - tot_S1f);
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("WTM_U_FAIL  %s\n", tot_Uf.to_string().c_str());
    std::printf("WTM_S1_FAIL %s\n", tot_S1f.to_string().c_str());
    std::printf("WTM_S2_FAIL %s\n", tot_S2f.to_string().c_str());
    std::printf("WTM_B2_FAIL %s\n", tot_B2f.to_string().c_str());
    std::printf("GRAND_U_FAIL  %s\n", tot_Uf.mul_u64(2).to_string().c_str());
    std::printf("GRAND_S1_FAIL %s\n", tot_S1f.mul_u64(2).to_string().c_str());
    std::printf("GRAND_S2_FAIL %s\n", tot_S2f.mul_u64(2).to_string().c_str());
    std::printf("GRAND_B2_FAIL %s\n", tot_B2f.mul_u64(2).to_string().c_str());
    std::printf("ELAPSED_SEC %.3f\n", sec);
}

// ============================================================================
// Fast (< 2 s) Self-Verification Unit Suite (--test-unit):
//   1. TableV5_wb 2D partition identities: sum_{wM} (wM,-1)==(-1,-1), sum_{bM} (2,bM)==(2,-1), sum_{wM} (wM,2)==(-1,2)
//   2. A2 FAR_DP + DeferredDot exact 44-digit match against 033's exact a1 U/S1/S2/B2
//   3. Mode B internal conservation: PASS + FAIL == ALL for (1,3) & (2,2) on a1 & d4 (U only)
//   4. Mode B exact L-R mirror invariance: a1 == h1 (U_fail, S1_fail, S2_fail for (1,2) & (2,2))
//   5. EP L-R mirror check on (-,-,EP): (wf=0,bf=1,a1) == (wf=7,bf=6,h1) for head & cpr
//   6. Castling fixed-rook ray check on (K,k,noEP) e8: U exact 39-digit match + Bonf-2 valid
// ============================================================================
static void run_unit_tests(int only_test = 0) {
    auto t0 = std::chrono::steady_clock::now();
    auto ms = [&](auto ts) { return std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count(); };
    std::printf("=== bounds5b_counter UNIT TESTS (only_test=%d) ===\n", only_test);
    std::fflush(stdout);

    // Test 1: White/BlackArmy + TableV5_wb partition identities (nf=4, dq=1)
    if (only_test == 0 || only_test == 1) {
        auto ts = std::chrono::steady_clock::now();
        std::array<std::vector<WhiteArmy>, 9> W_all;
        build_white_armies(0, 0, 1, 0, 0, -1, W_all);
        size_t w_part_cnt = 0, w_all_cnt = 0;
        for (int wp = 0; wp <= 8; ++wp) w_all_cnt += W_all[wp].size();
        for (int wM = 0; wM <= 15; ++wM) {
            std::array<std::vector<WhiteArmy>, 9> Wp;
            build_white_armies(0, 0, 1, 0, 0, wM, Wp);
            for (int wp = 0; wp <= 8; ++wp) w_part_cnt += Wp[wp].size();
        }
        HARD_CHECK(w_part_cnt == w_all_cnt, "WhiteArmy wM partition count mismatch!");

        std::array<std::vector<BlackCollapsed>, 9> B_all;
        build_black_armies(0, 0, -1, B_all);
        std::array<std::map<std::tuple<int, int, int>, std::array<__uint128_t, 65>>, 9> sum_b, ref_b;
        for (int bp = 0; bp <= 8; ++bp)
            for (const auto& x : B_all[bp]) ref_b[bp][std::make_tuple(x.a_B, x.bBc, x.bBo)] = x.beta;
        for (int bM = 0; bM <= 15; ++bM) {
            std::array<std::vector<BlackCollapsed>, 9> Bp;
            build_black_armies(0, 0, bM, Bp);
            for (int bp = 0; bp <= 8; ++bp)
                for (const auto& x : Bp[bp]) {
                    auto& dst = sum_b[bp][std::make_tuple(x.a_B, x.bBc, x.bBo)];
                    for (int r = 0; r <= 64; ++r) dst[r] = safe_add_u128(dst[r], x.beta[r]);
                }
        }
        for (int bp = 0; bp <= 8; ++bp) HARD_CHECK(sum_b[bp] == ref_b[bp], "BlackArmy bM partition beta mismatch!");

        // Verify TableV5_wb exact 2D partition on (wM_fix=0 / bM_fix=0, nf=4, dq=1)
        auto check_part_wM = [](int bM_fix) {
            TableV5 full;
            build_table_v5(0, 0, 0, 1, 0, 0, 4, -1, bM_fix, full);
            std::vector<u256> sum_data(full.data.size());
            for (int wM = 0; wM <= 15; ++wM) {
                TableV5 part;
                build_table_v5(0, 0, 0, 1, 0, 0, 4, wM, bM_fix, part);
                for (int owb = 0; owb < 729; ++owb) {
                    int ps = part.slot_of[owb];
                    if (ps < 0) continue;
                    int fs = full.slot_of[owb];
                    HARD_CHECK(fs >= 0, "part slot missing in full (wM)");
                    for (size_t z = 0; z < TableV5::SLICE; ++z)
                        sum_data[static_cast<size_t>(fs) * TableV5::SLICE + z] +=
                            part.data[static_cast<size_t>(ps) * TableV5::SLICE + z];
                }
            }
            HARD_CHECK(sum_data == full.data, "TableV5_wb wM partition sum mismatch!");
        };
        auto check_part_bM = [](int wM_fix) {
            TableV5 full;
            build_table_v5(0, 0, 0, 1, 0, 0, 4, wM_fix, -1, full);
            std::vector<u256> sum_data(full.data.size());
            for (int bM = 0; bM <= 15; ++bM) {
                TableV5 part;
                build_table_v5(0, 0, 0, 1, 0, 0, 4, wM_fix, bM, part);
                for (int owb = 0; owb < 729; ++owb) {
                    int ps = part.slot_of[owb];
                    if (ps < 0) continue;
                    int fs = full.slot_of[owb];
                    HARD_CHECK(fs >= 0, "part slot missing in full (bM)");
                    for (size_t z = 0; z < TableV5::SLICE; ++z)
                        sum_data[static_cast<size_t>(fs) * TableV5::SLICE + z] +=
                            part.data[static_cast<size_t>(ps) * TableV5::SLICE + z];
                }
            }
            HARD_CHECK(sum_data == full.data, "TableV5_wb bM partition sum mismatch!");
        };
        check_part_wM(0);
        check_part_bM(0);
        std::printf("  [PASS] Test 1: White/BlackArmy + TableV5_wb 2D partition exact (nf=4, dq=1) [%.3fs]\n", ms(ts));
        std::fflush(stdout);
    }

    // Test 2: A2 FAR_DP + DeferredDot matches 033's exact a1 U, S1, S2, B2 digit-for-digit!
    if (only_test == 0 || only_test == 2) {
        auto ts = std::chrono::steady_clock::now();
        std::map<std::tuple<int, int, int, int, int, int, int>, TableV5> v5c;
        u256 Uh, S1h, S2h, Uc, S1c, S2c;
        eval_subcase_a2(WCASTS[0], BCASTS[0], 0, true, false, false, v5c, Uh, S1h, S2h, Uc, S1c, S2c,
                        -1, -1, sq_of(0, 1));
        u256 B2h = (Uh + S2h) - S1h;
        HARD_CHECK(Uh.to_string()  == "28923324877690286394847351354957169813914020", "a1 U mismatch");
        HARD_CHECK(S1h.to_string() == "10987919011612103868472744629475349654195601", "a1 S1 mismatch");
        HARD_CHECK(S2h.to_string() == "1308099174808886517999896576784307153433937",  "a1 S2 mismatch");
        HARD_CHECK(B2h.to_string() == "19243505040887069044374503302266127313152356", "a1 B2 mismatch");
        std::printf("  [PASS] Test 2: A2 FAR_DP + DeferredDot exact 44-digit match on 033 a1 U/S1/S2/B2 [%.3fs]\n", ms(ts));
        std::fflush(stdout);
    }

    // Test 3: Mode B conservation PASS + FAIL == ALL on a1 and d4 for (1,3) & (2,2) (U only)
    if (only_test == 0 || only_test == 3) {
        auto ts = std::chrono::steady_clock::now();
        for (int sq : {sq_of(0, 1), sq_of(3, 4)}) {
            GeomSetup g = make_geom(WCASTS[0], BCASTS[0], 0, -1, -1, sq);
            for (int pi : {10, 11}) {  // (1,3) and (2,2)
                int wM = WB_PAIRS[pi][0], bM = WB_PAIRS[pi][1];
                TableV5 tab;
                build_table_v5(0, 0, 0, 0, 0, 0, 1, wM, bM, tab);
                std::vector<std::pair<uint32_t, uint64_t>> st_pass, st_fail, st_all, st_dummy;
                run_pawn_dp_modeb(pi, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, g.ck, 0, st_pass);
                run_pawn_dp_modeb(pi, g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, g.ck, 1, st_fail);
                run_pawn_dp_a2_dual(g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, g.ck, 0, -1, -1,
                                    true, false, st_all, st_dummy);
                auto dot = [&](const std::vector<std::pair<uint32_t, uint64_t>>& stv) {
                    u256 res;
                    for (const auto& st : stv) {
                        int opp, wp, bp, p1, p2, p3, p4;
                        decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
                        const u256* sl = tab.slice_ptr(opp, wp, bp);
                        if (!sl) continue;
                        const u256& v = sl[TableV5::z_idx(g.z0[1] - p1, g.z0[2] - p2, g.z0[3] - p3, g.z0[4] - p4)];
                        if (!v.is_zero()) res.add_mul_u64(v, st.second);
                    }
                    return res;
                };
                u256 vp = dot(st_pass), vf = dot(st_fail), va = dot(st_all);
                HARD_CHECK(vp + vf == va, "Mode B PASS + FAIL != ALL!");
                HARD_CHECK(!vf.is_zero() && !vp.is_zero(), "Mode B expect both pass and fail nonzero");
            }
        }
        std::printf("  [PASS] Test 3: Mode B conservation PASS + FAIL == ALL exact on a1 & d4 ((1,3) & (2,2)) [%.3fs]\n", ms(ts));
        std::fflush(stdout);
    }

    // Test 4: Mode B exact L-R mirror invariance: a1 == h1 (U_fail) for (1,2) & (2,2)
    // Note: a1 is dark (ck=0) and h1 is light (ck=1), so this ALSO verifies the R_PRE ck=0->ck=1 mirror!
    if (only_test == 0 || only_test == 4) {
        auto ts = std::chrono::steady_clock::now();
        GeomSetup ga = make_geom(WCASTS[0], BCASTS[0], 0, -1, -1, sq_of(0, 1));
        GeomSetup gh = make_geom(WCASTS[0], BCASTS[0], 0, -1, -1, sq_of(7, 1));
        for (int pi : {6, 11}) {  // (1,2) and (2,2)
            TableV5 tab;
            build_table_v5(0, 0, 0, 0, 0, 0, 1, WB_PAIRS[pi][0], WB_PAIRS[pi][1], tab);
            std::vector<std::pair<uint32_t, uint64_t>> sa, sh;
            run_pawn_dp_modeb(pi, ga.fixed_mask, ga.no_wpawn_mask, ga.zone_of_sq, ga.ck, 1, sa);
            run_pawn_dp_modeb(pi, gh.fixed_mask, gh.no_wpawn_mask, gh.zone_of_sq, gh.ck, 1, sh);
            auto dot = [&](const GeomSetup& g, const std::vector<std::pair<uint32_t, uint64_t>>& stv) {
                u256 res;
                for (const auto& st : stv) {
                    int opp, wp, bp, p1, p2, p3, p4;
                    decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
                    const u256* sl = tab.slice_ptr(opp, wp, bp);
                    if (!sl) continue;
                    const u256& v = sl[TableV5::z_idx(g.z0[1] - p1, g.z0[2] - p2, g.z0[3] - p3, g.z0[4] - p4)];
                    if (!v.is_zero()) res.add_mul_u64(v, st.second);
                }
                return res;
            };
            HARD_CHECK(dot(ga, sa) == dot(gh, sh), "Mode B L-R mirror a1 != h1!");
        }
        std::printf("  [PASS] Test 4: Mode B exact L-R mirror invariance a1 == h1 (incl. ck=0<->1) [%.3fs]\n", ms(ts));
        std::fflush(stdout);
    }

    // Test 5: EP L-R mirror check on - - EP: (wf=0, bf=1, a1) == (wf=7, bf=6, h1) for head & cpr
    if (only_test == 0 || only_test == 5) {
        auto ts = std::chrono::steady_clock::now();
        std::map<std::tuple<int, int, int, int, int, int, int>, TableV5> v5c;
        u256 U1h, S11h, S21h, U1c, S11c, S21c;
        u256 U2h, S12h, S22h, U2c, S12c, S22c;
        eval_subcase_a2(WCASTS[0], BCASTS[0], 1, true, true, false, v5c, U1h, S11h, S21h, U1c, S11c, S21c,
                        0, 1, sq_of(0, 1));
        eval_subcase_a2(WCASTS[0], BCASTS[0], 1, true, true, false, v5c, U2h, S12h, S22h, U2c, S12c, S22c,
                        7, 6, sq_of(7, 1));
        HARD_CHECK(U1h == U2h && S11h == S12h && S21h == S22h, "EP L-R mirror head mismatch");
        HARD_CHECK(U1c == U2c && S11c == S12c && S21c == S22c, "EP L-R mirror cpr mismatch");
        HARD_CHECK(U1h + S21h >= S11h && U1c + S21c >= S11c, "EP bonf2 negative");
        std::printf("  [PASS] Test 5: EP L-R mirror (wf=0,bf=1,a1)==(wf=7,bf=6,h1) exact head & cpr [%.3fs]\n", ms(ts));
        std::fflush(stdout);
    }

    // Test 6: Castling fixed-rook ray check on (K, k, noEP) e8: U matches 033 exactly!
    if (only_test == 0 || only_test == 6) {
        auto ts = std::chrono::steady_clock::now();
        std::map<std::tuple<int, int, int, int, int, int, int>, TableV5> v5c;
        u256 Uh, S1h, S2h, Uc, S1c, S2c;
        eval_subcase_a2(find_wcast("K"), find_bcast("k"), 0, true, false, false, v5c,
                        Uh, S1h, S2h, Uc, S1c, S2c, -1, -1, sq_of(4, 8));
        HARD_CHECK(Uh.to_string() == "872867173775238531522984968414931078091", "(K,k,noEP) e8 U mismatch");
        HARD_CHECK(Uh + S2h >= S1h && !S1h.is_zero() && !S2h.is_zero(), "(K,k,noEP) bonf2 sanity");
        std::printf("  [PASS] Test 6: Castling (K,k,noEP) e8 U exact 39-digit match + Bonf-2 valid [%.3fs]\n", ms(ts));
        std::fflush(stdout);
    }

    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    if (only_test == 0) std::printf("ALL 6/6 UNIT TESTS PASSED in %.3fs!\n", sec);
    else std::printf("UNIT TEST %d PASSED in %.3fs!\n", only_test, sec);
}

static void run_a2(const std::string& scope, const std::string& tables, bool use_lr_sym,
                   const std::string& only_wc, const std::string& only_bc, int only_fixp,
                   int only_wf, int only_bf, int only_sk) {
    auto t0 = std::chrono::steady_clock::now();
    bool do_head = (tables == "head" || tables == "both");
    bool do_cpr = (tables == "cpr" || tables == "both");

    std::printf("# mode=a2 scope=%s tables=%s lr_sym=%d\n", scope.c_str(), tables.c_str(), use_lr_sym ? 1 : 0);
    std::fflush(stdout);

    std::map<std::tuple<int, int, int, int, int, int, int>, TableV5> v5c;
    u256 agg18_Uh[3][3][2], agg18_S1h[3][3][2], agg18_S2h[3][3][2];
    u256 agg18_Uc[3][3][2], agg18_S1c[3][3][2], agg18_S2c[3][3][2];
    u256 tot_Uh, tot_S1h, tot_S2h, tot_Uc, tot_S1c, tot_S2c;

    // Group subcases by (fixp, fwr, fbr) so K/Q and k/q share TableV5 cache 4-way!
    for (int fixp = 0; fixp <= 1; ++fixp) {
        if (only_fixp >= 0 && fixp != only_fixp) continue;
        for (int fwr = 0; fwr <= 2; ++fwr) {
            for (int fbr = 0; fbr <= 2; ++fbr) {
                v5c.clear();
                for (const auto& wc : WCASTS) {
                    if (wc.fixr != fwr) continue;
                    if (!only_wc.empty() && wc.name != only_wc) continue;
                    for (const auto& bc : BCASTS) {
                        if (bc.fixr != fbr) continue;
                        if (!only_bc.empty() && bc.name != only_bc) continue;
                        bool is_c000 = (wc.name == "-" && bc.name == "-" && fixp == 0);
                        if (only_wc.empty() && only_bc.empty() && only_fixp < 0) {
                            if (scope == "case000" && !is_c000) continue;
                            if (scope == "castling15" && (is_c000 || fixp == 1)) continue;
                            if (scope == "ep16" && fixp == 0) continue;
                            if (scope == "other17" && is_c000) continue;
                            if (scope == "noep" && fixp == 1) continue;
                        }

                        auto ts0 = std::chrono::steady_clock::now();
                        u256 Uh, S1h, S2h, Uc, S1c, S2c;
                        eval_subcase_a2(wc, bc, fixp, do_head, do_cpr, use_lr_sym, v5c,
                                        Uh, S1h, S2h, Uc, S1c, S2c, only_wf, only_bf, only_sk);
                        double ssec = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();

                        if (do_head) {
                            u256 B2h = (Uh + S2h) - S1h;
                            agg18_Uh[wc.fixr][bc.fixr][fixp] += Uh;
                            agg18_S1h[wc.fixr][bc.fixr][fixp] += S1h;
                            agg18_S2h[wc.fixr][bc.fixr][fixp] += S2h;
                            tot_Uh += Uh; tot_S1h += S1h; tot_S2h += S2h;
                            std::printf("A2_SUB_HEAD %-2s %-2s %s U=%s S1=%s S2=%s B2=%s  (%.2fs)\n",
                                        wc.name.c_str(), bc.name.c_str(), fixp ? "EP  " : "noEP",
                                        Uh.to_string().c_str(), S1h.to_string().c_str(),
                                        S2h.to_string().c_str(), B2h.to_string().c_str(), ssec);
                        }
                        if (do_cpr) {
                            u256 B2c = (Uc + S2c) - S1c;
                            agg18_Uc[wc.fixr][bc.fixr][fixp] += Uc;
                            agg18_S1c[wc.fixr][bc.fixr][fixp] += S1c;
                            agg18_S2c[wc.fixr][bc.fixr][fixp] += S2c;
                            tot_Uc += Uc; tot_S1c += S1c; tot_S2c += S2c;
                            std::printf("A2_SUB_CPR  %-2s %-2s %s U=%s S1=%s S2=%s B2=%s\n",
                                        wc.name.c_str(), bc.name.c_str(), fixp ? "EP  " : "noEP",
                                        Uc.to_string().c_str(), S1c.to_string().c_str(),
                                        S2c.to_string().c_str(), B2c.to_string().c_str());
                        }
                        std::fflush(stdout);
                    }
                }
            }
        }
    }

    auto print_agg = [&](const char* tag, u256 aU[3][3][2], u256 aS1[3][3][2], u256 aS2[3][3][2],
                         const u256& tU, const u256& tS1, const u256& tS2) {
        for (int fwr = 0; fwr <= 2; ++fwr)
            for (int fbr = 0; fbr <= 2; ++fbr)
                for (int fx = 0; fx <= 1; ++fx) {
                    if (aU[fwr][fbr][fx].is_zero()) continue;
                    u256 b2 = (aU[fwr][fbr][fx] + aS2[fwr][fbr][fx]) - aS1[fwr][fbr][fx];
                    std::printf("A2_CASE18_%s %d%d%d U=%s S1=%s S2=%s B2=%s\n", tag, fwr, fbr, fx,
                                aU[fwr][fbr][fx].to_string().c_str(),
                                aS1[fwr][fbr][fx].to_string().c_str(),
                                aS2[fwr][fbr][fx].to_string().c_str(), b2.to_string().c_str());
                }
        u256 tB2 = (tU + tS2) - tS1;
        std::printf("A2_WTM_%s   U=%s S1=%s S2=%s B2=%s\n", tag, tU.to_string().c_str(),
                    tS1.to_string().c_str(), tS2.to_string().c_str(), tB2.to_string().c_str());
        std::printf("A2_GRAND_%s U=%s S1=%s S2=%s B2=%s\n", tag, tU.mul_u64(2).to_string().c_str(),
                    tS1.mul_u64(2).to_string().c_str(), tS2.mul_u64(2).to_string().c_str(),
                    tB2.mul_u64(2).to_string().c_str());
    };
    if (do_head) print_agg("HEAD", agg18_Uh, agg18_S1h, agg18_S2h, tot_Uh, tot_S1h, tot_S2h);
    if (do_cpr) print_agg("CPR", agg18_Uc, agg18_S1c, agg18_S2c, tot_Uc, tot_S1c, tot_S2c);
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("ELAPSED_SEC %.3f\n", sec);
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    init_comb();

    std::string mode = "unit";
    std::string scope = "other17";
    std::string tables = "both";
    std::string only_wc, only_bc;
    bool use_lr_sym = true;
    bool gplus_only = false;
    int only_sk = -1, only_pi = -1, pi_lo_arg = -1, pi_hi_arg = -1;
    int only_fixp = -1, only_wf = -1, only_bf = -1, only_test = 0;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--test-unit") mode = "unit";
        else if (a == "--only-test" && i + 1 < argc) only_test = std::atoi(argv[++i]);
        else if (a == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (a == "--scope" && i + 1 < argc) scope = argv[++i];
        else if (a == "--tables" && i + 1 < argc) tables = argv[++i];
        else if (a == "--no-lr-sym") use_lr_sym = false;
        else if (a == "--gplus-only") gplus_only = true;
        else if (a == "--only-sk" && i + 1 < argc) only_sk = parse_sq(argv[++i]);
        else if (a == "--only-pi" && i + 1 < argc) only_pi = std::atoi(argv[++i]);
        else if (a == "--pi-lo" && i + 1 < argc) pi_lo_arg = std::atoi(argv[++i]);
        else if (a == "--pi-hi" && i + 1 < argc) pi_hi_arg = std::atoi(argv[++i]);
        else if (a == "--only-wc" && i + 1 < argc) only_wc = argv[++i];
        else if (a == "--only-bc" && i + 1 < argc) only_bc = argv[++i];
        else if (a == "--only-fixp" && i + 1 < argc) only_fixp = std::atoi(argv[++i]);
        else if (a == "--only-wf" && i + 1 < argc) only_wf = std::atoi(argv[++i]);
        else if (a == "--only-bf" && i + 1 < argc) only_bf = std::atoi(argv[++i]);
        else { std::fprintf(stderr, "Unknown arg: %s\n", a.c_str()); return 1; }
    }

    if (mode == "unit" || mode == "modeb") build_all_dfas();
    if (mode == "unit" || mode == "a2") init_far_dp();

    if (mode == "unit") run_unit_tests(only_test);
    else if (mode == "bench-v5") {
        for (int pass = 0; pass < 3; ++pass) {
            std::memset(g_v5_prof, 0, sizeof(g_v5_prof));
            TableV5 t;
            auto ta = std::chrono::steady_clock::now();
            if (pass == 0) build_table_v5(0, 0, 0, 0, 0, 0, 1, 2, 2, t, true);
            else if (pass == 1) build_table_v5(0, 0, 0, 0, 0, 0, 1, -1, -1, t, true);
            else build_table_v5(0, 0, 0, 0, 0, 0, 2, -1, -1, t, true);
            double tot = std::chrono::duration<double>(std::chrono::steady_clock::now() - ta).count();
            const char* lbl = (pass == 0) ? "(2,2) " : (pass == 1 ? "full1 " : "full2 ");
            std::printf("BENCH_V5 %s: tot=%.3fs | arm=%.3f M=%.3f P1_H2=%.3f P2_A1=%.3f P3_A2=%.3f P4_dst=%.3f (qrn=%zu)\n",
                        lbl, tot, g_v5_prof[0], g_v5_prof[1],
                        g_v5_prof[2], g_v5_prof[3], g_v5_prof[4], g_v5_prof[5], g_qrn_kernels.size());
        }
    }
    else if (mode == "a2") run_a2(scope, tables, use_lr_sym, only_wc, only_bc, only_fixp, only_wf, only_bf, only_sk);
    else if (mode == "modeb") run_modeb_case000(only_sk, only_pi, pi_lo_arg, pi_hi_arg, gplus_only);
    else { std::fprintf(stderr, "Unknown mode: %s\n", mode.c_str()); return 1; }
    return 0;
}
