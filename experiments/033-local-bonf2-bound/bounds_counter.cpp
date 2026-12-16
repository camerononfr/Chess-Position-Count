// Exact 256-bit unsigned integer counter for chess position upper bounds:
//   - Baseline bishop-colour refinement (C16/C19): --mode bc
//   - Adjacent kings milestone (§2.1):             --mode adjk
//   - Local 5-zone NTM checks (§2.2):              --mode local
//   - Bonferroni-2 distant-ray checks (§2.3):      --mode bonf2
//
// Hard rules:
//   - Calls SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS) on startup.
//   - Strictly single-threaded (1 thread).
//   - Exact 256-bit unsigned integers with runtime overflow/underflow aborts (never compiled out).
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
// Exact 256-bit unsigned integer with mandatory overflow/underflow checks
// ============================================================================
struct u256 {
    uint64_t w[4];  // little-endian: w[0] is least significant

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
        for (int i = 3; i >= 0; --i) {
            if (w[i] != o.w[i]) return w[i] < o.w[i];
        }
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

    inline u256 operator+(const u256& o) const {
        u256 r = *this;
        r += o;
        return r;
    }

    inline u256& operator-=(const u256& o) {
        HARD_CHECK(*this >= o, "u256 subtraction underflow");
        uint64_t borrow = 0;
        for (int i = 0; i < 4; ++i) {
            __uint128_t a = w[i];
            __uint128_t b = static_cast<__uint128_t>(o.w[i]) + borrow;
            if (a >= b) {
                w[i] = static_cast<uint64_t>(a - b);
                borrow = 0;
            } else {
                w[i] = static_cast<uint64_t>(((__uint128_t(1) << 64) + a) - b);
                borrow = 1;
            }
        }
        HARD_CHECK(borrow == 0, "u256 subtraction borrow");
        return *this;
    }

    inline u256 operator-(const u256& o) const {
        u256 r = *this;
        r -= o;
        return r;
    }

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
        if (m == 1) {
            *this += a;
            return;
        }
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
        // Add (*this * hi) << 64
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

    std::string to_string() const {
        if (is_zero()) return "0";
        u256 tmp = *this;
        constexpr uint64_t BASE = 1000000000000000000ULL;  // 10^18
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
    __uint128_t p = static_cast<__uint128_t>(a) * b;
    HARD_CHECK((p >> 64) == 0, "uint64_t multiplication overflow");
    return static_cast<uint64_t>(p);
}

static inline uint64_t safe_add_u64(uint64_t a, uint64_t b) {
    uint64_t s = a + b;
    HARD_CHECK(s >= a, "uint64_t addition overflow");
    return s;
}

static inline __uint128_t safe_add_u128(__uint128_t a, __uint128_t b) {
    __uint128_t s = a + b;
    HARD_CHECK(s >= a, "uint128_t addition overflow");
    return s;
}

static inline __uint128_t safe_mul_u128(__uint128_t a, __uint128_t b) {
    if (a == 0 || b == 0) return 0;
    HARD_CHECK(a <= (~__uint128_t(0)) / b, "uint128_t multiplication overflow");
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
        for (int k = 1; k <= n; ++k) {
            BINOM[n][k] = safe_add_u64(BINOM[n - 1][k - 1], BINOM[n - 1][k]);
        }
    }
    FAC[0] = 1;
    for (int i = 1; i <= 20; ++i) FAC[i] = safe_mul_u64(FAC[i - 1], static_cast<uint64_t>(i));
}

static inline uint64_t C_safe(int n, int k) {
    if (n < 0 || k < 0 || k > n || n > 64) return 0;
    return BINOM[n][k];
}

// File f in 0..7 (a..h), rank r in 1..8 -> sq = 8*(r-1) + f in 0..63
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

// Castling helpers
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

static const CastSpec& find_wcast(const std::string& name) {
    for (const auto& c : WCASTS)
        if (c.name == name) return c;
    HARD_CHECK(false, "unknown wcast");
    return WCASTS[0];
}
static const CastSpec& find_bcast(const std::string& name) {
    for (const auto& c : BCASTS)
        if (c.name == name) return c;
    HARD_CHECK(false, "unknown bcast");
    return BCASTS[0];
}

// ============================================================================
// 8-File Pawn DP
// State: (opp in 0..8, wp in 0..8, bp in 0..8, p1 in 0..4, p2 in 0..4, p3 in 0..8, p4 in 0..16)
// ============================================================================
constexpr int S_OPP = 9, S_WP = 9, S_BP = 9, S_P1 = 5, S_P2 = 5, S_P3 = 9, S_P4 = 17;
constexpr uint32_t MAX_PAWN_STATES = S_OPP * S_WP * S_BP * S_P1 * S_P2 * S_P3 * S_P4;

static inline uint32_t encode_ps(int opp, int wp, int bp, int p1, int p2, int p3, int p4) {
    return ((((((static_cast<uint32_t>(opp) * S_WP + wp) * S_BP + bp) * S_P1 + p1) * S_P2 + p2) *
             S_P3) +
            p3) *
               S_P4 +
           p4;
}

static inline void decode_ps(uint32_t idx, int& opp, int& wp, int& bp, int& p1, int& p2, int& p3,
                             int& p4) {
    p4 = idx % S_P4;
    idx /= S_P4;
    p3 = idx % S_P3;
    idx /= S_P3;
    p2 = idx % S_P2;
    idx /= S_P2;
    p1 = idx % S_P1;
    idx /= S_P1;
    bp = idx % S_BP;
    idx /= S_BP;
    wp = idx % S_WP;
    idx /= S_WP;
    opp = idx;
}

struct FileTrans {
    uint8_t dw, db;
    uint32_t delta_idx;
    uint32_t ways;
};

struct PawnState {
    uint32_t idx;
    uint8_t wp, bp;
    uint64_t val;
};

struct EpOpt {
    uint8_t dop;
    uint8_t w_mask;  // bit (r-2) for r in 2..7
    uint8_t b_mask;
    uint8_t s_mask;
};

static std::vector<EpOpt> get_ep_wf_opts(bool is_head) {
    auto bit = [](int r) -> uint8_t { return static_cast<uint8_t>(1u << (r - 2)); };
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    v.push_back({1, 0, bit(6), 0});        // (5,6)
    v.push_back({1, 0, bit(7), bit(6)});   // (5,7)
    if (is_head) {
        v.push_back({1, bit(6), bit(7), 0});       // (6,7)
        v.push_back({1, bit(3), bit(4), 0});       // (3,4)
        v.push_back({1, bit(2), bit(3), 0});       // (2,3)
        v.push_back({1, bit(2), bit(4), bit(3)});  // (2,4)
    }
    return v;
}

static std::vector<EpOpt> get_ep_bf_opts(bool is_head) {
    auto bit = [](int r) -> uint8_t { return static_cast<uint8_t>(1u << (r - 2)); };
    std::vector<EpOpt> v;
    v.push_back({0, 0, 0, 0});
    v.push_back({1, bit(4), 0, 0});                                      // (4,5)
    v.push_back({1, bit(3), 0, bit(4)});                                 // (3,5)
    v.push_back({1, bit(2), 0, static_cast<uint8_t>(bit(3) | bit(4))});  // (2,5)
    if (is_head) {
        v.push_back({1, bit(3), bit(4), 0});       // (3,4)
        v.push_back({1, bit(2), bit(3), 0});       // (2,3)
        v.push_back({1, bit(2), bit(4), bit(3)});  // (2,4)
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

struct PawnDPScratch {
    std::vector<uint64_t> buf;
    std::vector<PawnState> cur;
    std::vector<uint32_t> next_active;
    std::vector<uint8_t> next_wp;
    std::vector<uint8_t> next_bp;
    std::vector<uint32_t> key_tmp;

    PawnDPScratch() : buf(MAX_PAWN_STATES, 0) {
        cur.reserve(100000);
        next_active.reserve(100000);
        next_wp.reserve(100000);
        next_bp.reserve(100000);
        key_tmp.reserve(2048);
    }
};

static PawnDPScratch g_dp_scratch;

// Compact decoded pawn state for fast evaluation across multiple TableV5 tables
struct DecodedPawnState {
    uint16_t slot_idx;  // (opp * 9 + wp) * 9 + bp
    uint16_t z_idx;     // (((z1*5 + z2)*9 + z3)*33 + z4)
    uint64_t ways;
};

// Populates out_states with all nonzero (encoded_ps, ways) using tight dynamic strides
// so the dirty-indexed accumulation buffer fits inside L2/L3 cache!
static void run_pawn_dp(uint64_t fixed_mask, uint64_t no_wpawn_mask, const uint8_t zone_of_sq[64],
                        int fixp, int wf, int bf, bool is_head,
                        std::vector<std::pair<uint32_t, uint64_t>>& out_states) {
    const int np = 8 - fixp;
    static const std::vector<EpOpt> normal_opts = get_normal_file_opts();
    static const std::vector<EpOpt> wf_opts_head = get_ep_wf_opts(true);
    static const std::vector<EpOpt> wf_opts_cpr = get_ep_wf_opts(false);
    static const std::vector<EpOpt> bf_opts_head = get_ep_bf_opts(true);
    static const std::vector<EpOpt> bf_opts_cpr = get_ep_bf_opts(false);

    // Count max possible pawns per zone on ranks 2..7 to build tight dynamic strides
    int max_z1 = 0, max_z2 = 0, max_z3 = 0, max_z4 = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 2; r <= 7; ++r) {
            int sq = sq_of(f, r);
            if ((fixed_mask >> sq) & 1ULL) continue;
            uint8_t z = zone_of_sq[sq];
            if (z == 1) max_z1++;
            else if (z == 2) max_z2++;
            else if (z == 3) max_z3++;
            else if (z == 4) max_z4++;
        }
    }
    const int d_p1 = max_z1 + 1;
    const int d_p2 = max_z2 + 1;
    const int d_p3 = max_z3 + 1;
    const int d_p4 = std::min(max_z4, 2 * np) + 1;
    const int d_wp = np + 1;
    const int d_bp = np + 1;
    const int d_opp = 9;
    const uint32_t total_slots =
        static_cast<uint32_t>(d_opp) * d_wp * d_bp * d_p1 * d_p2 * d_p3 * d_p4;
    HARD_CHECK(total_slots <= MAX_PAWN_STATES, "dynamic pawn slots overflow");

    auto dyn_enc = [&](int opp, int wp, int bp, int p1, int p2, int p3, int p4) -> uint32_t {
        return ((((((static_cast<uint32_t>(opp) * d_wp + wp) * d_bp + bp) * d_p1 + p1) * d_p2 +
                  p2) *
                     d_p3 +
                 p3) *
                d_p4) +
               p4;
    };

    std::array<std::vector<FileTrans>, 8> ftrans;
    std::array<int, 8> fscore;

    auto& key_tmp = g_dp_scratch.key_tmp;

    for (int f = 0; f < 8; ++f) {
        const std::vector<EpOpt>* opts = &normal_opts;
        if (fixp == 1 && f == wf)
            opts = is_head ? &wf_opts_head : &wf_opts_cpr;
        else if (fixp == 1 && f == bf)
            opts = is_head ? &bf_opts_head : &bf_opts_cpr;

        uint8_t f_fixed = 0;
        uint8_t f_nowp = 0;
        uint8_t z_rank[6];
        int has_z1 = 0, has_z2 = 0, has_z3 = 0;
        for (int b = 0; b < 6; ++b) {
            int sq = sq_of(f, b + 2);
            if ((fixed_mask >> sq) & 1ULL) f_fixed |= static_cast<uint8_t>(1u << b);
            if ((no_wpawn_mask >> sq) & 1ULL) f_nowp |= static_cast<uint8_t>(1u << b);
            z_rank[b] = zone_of_sq[sq];
            if (z_rank[b] == 1) has_z1 = 1;
            if (z_rank[b] == 2) has_z2 = 1;
            if (z_rank[b] == 3) has_z3 = 1;
        }

        key_tmp.clear();
        for (const auto& opt : *opts) {
            if (opt.w_mask & (f_fixed | f_nowp)) continue;
            if (opt.b_mask & f_fixed) continue;

            uint8_t free_ranks[6];
            int nfree = 0;
            uint8_t used_or_sand = opt.w_mask | opt.b_mask | opt.s_mask | f_fixed;
            for (int b = 0; b < 6; ++b) {
                if (!(used_or_sand & (1u << b))) free_ranks[nfree++] = static_cast<uint8_t>(b);
            }

            int base_dw = 0, base_db = 0, base_p[6] = {0, 0, 0, 0, 0, 0};
            for (int b = 0; b < 6; ++b) {
                if (opt.w_mask & (1u << b)) {
                    base_dw++;
                    base_p[z_rank[b]]++;
                } else if (opt.b_mask & (1u << b)) {
                    base_db++;
                    base_p[z_rank[b]]++;
                }
            }

            auto rec = [&](auto&& self, int idx, int dw, int db, int p1, int p2, int p3,
                           int p4) -> void {
                if (idx == nfree) {
                    uint32_t key = (((((static_cast<uint32_t>(dw) * 7 + db) * 2 + opt.dop) * 5 +
                                      p1) *
                                         5 +
                                     p2) *
                                        9 +
                                    p3) *
                                       7 +
                                   p4;
                    key_tmp.push_back(key);
                    return;
                }
                int b = free_ranks[idx];
                int z = z_rank[b];
                self(self, idx + 1, dw, db, p1, p2, p3, p4);
                int np1 = p1 + (z == 1), np2 = p2 + (z == 2), np3 = p3 + (z == 3),
                    np4 = p4 + (z == 4);
                if (!(f_nowp & (1u << b))) {
                    self(self, idx + 1, dw + 1, db, np1, np2, np3, np4);
                }
                self(self, idx + 1, dw, db + 1, np1, np2, np3, np4);
            };
            rec(rec, 0, base_dw, base_db, base_p[1], base_p[2], base_p[3], base_p[4]);
        }

        std::sort(key_tmp.begin(), key_tmp.end());
        auto& tv = ftrans[f];
        tv.clear();
        size_t i = 0, n = key_tmp.size();
        while (i < n) {
            uint32_t k0 = key_tmp[i];
            size_t j = i + 1;
            while (j < n && key_tmp[j] == k0) ++j;
            uint32_t key = k0;
            int dp4 = key % 7;
            key /= 7;
            int dp3 = key % 9;
            key /= 9;
            int dp2 = key % 5;
            key /= 5;
            int dp1 = key % 5;
            key /= 5;
            int dop = key % 2;
            key /= 2;
            int db = key % 7;
            key /= 7;
            int dw = key;
            FileTrans ft;
            ft.dw = static_cast<uint8_t>(dw);
            ft.db = static_cast<uint8_t>(db);
            ft.delta_idx = dyn_enc(dop, dw, db, dp1, dp2, dp3, dp4);
            ft.ways = static_cast<uint32_t>(j - i);
            tv.push_back(ft);
            i = j;
        }
        fscore[f] = (has_z2 * 100000) + (has_z1 * 10000) + (has_z3 * 1000) +
                    static_cast<int>(tv.size());
    }

    int order[8] = {0, 1, 2, 3, 4, 5, 6, 7};
    std::sort(order, order + 8, [&](int a, int b) { return fscore[a] < fscore[b]; });

    auto& buf = g_dp_scratch.buf;
    auto& cur = g_dp_scratch.cur;
    auto& next_active = g_dp_scratch.next_active;
    auto& next_wp = g_dp_scratch.next_wp;
    auto& next_bp = g_dp_scratch.next_bp;

    cur.clear();
    cur.push_back({0u, 0, 0, 1ULL});

    for (int step = 0; step < 8; ++step) {
        const auto& tv = ftrans[order[step]];
        next_active.clear();
        next_wp.clear();
        next_bp.clear();
        for (const auto& st : cur) {
            const uint32_t base_idx = st.idx;
            const int wp = st.wp;
            const int bp = st.bp;
            const uint64_t val = st.val;
            const int rem_w = np - wp;
            const int rem_b = np - bp;
            for (const auto& t : tv) {
                if (t.dw > rem_w) break;
                if (t.db > rem_b) continue;
                uint32_t nidx = base_idx + t.delta_idx;
                uint64_t add = safe_mul_u64(val, static_cast<uint64_t>(t.ways));
                if (buf[nidx] == 0) {
                    next_active.push_back(nidx);
                    next_wp.push_back(static_cast<uint8_t>(wp + t.dw));
                    next_bp.push_back(static_cast<uint8_t>(bp + t.db));
                }
                buf[nidx] = safe_add_u64(buf[nidx], add);
            }
        }
        cur.clear();
        cur.reserve(next_active.size());
        for (size_t k = 0; k < next_active.size(); ++k) {
            uint32_t idx = next_active[k];
            cur.push_back({idx, next_wp[k], next_bp[k], buf[idx]});
            buf[idx] = 0;
        }
    }

    // Re-encode dynamic index to canonical encode_ps for callers
    out_states.clear();
    out_states.reserve(cur.size());
    for (const auto& st : cur) {
        uint32_t idx = st.idx;
        int p4 = idx % d_p4; idx /= d_p4;
        int p3 = idx % d_p3; idx /= d_p3;
        int p2 = idx % d_p2; idx /= d_p2;
        int p1 = idx % d_p1; idx /= d_p1;
        int bp = idx % d_bp; idx /= d_bp;
        int wp = idx % d_wp; idx /= d_wp;
        int opp = idx;
        out_states.emplace_back(encode_ps(opp, wp, bp, p1, p2, p3, p4), st.val);
    }
}

// ============================================================================
// Army tables & Exact 5-Zone Precomputed Contraction Table V
// ============================================================================
struct WhiteArmy {
    int a_W;
    int bWc, bWo;
    int qW, rW, nW;
    int S_W;  // kW + qW + rW + nW
};

struct BlackCollapsed {
    int a_B;
    int bBc, bBo;
    std::array<__uint128_t, 65> beta;  // beta[R_B] = sum_{O_B} W_B * comb(R_B, O_B)
};

// Also collapsed White table for bc / adjk modes (where Q, R, N are unrestricted)
struct WhiteCollapsedNoZone {
    int a_W;
    int bWc, bWo;
    int S_W;         // kW + qW + rW + nW
    __uint128_t w;   // sum of S_W!/(kW!qW!rW!nW!) (for bc) or (S_W-kW)!/(qW!rW!nW!) (for adjk)
};

static void build_white_armies(int fixwr, int fixp, int dq, int dr, int db_c,
                               std::array<std::vector<WhiteArmy>, 9>& by_wp) {
    for (auto& v : by_wp) v.clear();
    int ur = 2 - fixwr;
    int kW = (fixwr == 0) ? 1 : 0;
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
                            by_wp[wp].push_back(wa);
                        }
                    }
                }
            }
        }
    }
}

static void build_white_collapsed_nozone(int fixwr, int fixp, bool div_kW_out,
                                         std::array<std::vector<WhiteCollapsedNoZone>, 9>& by_wp) {
    for (auto& v : by_wp) v.clear();
    int ur = 2 - fixwr;
    int kW = (fixwr == 0) ? 1 : 0;
    int np = 8 - fixp;
    // Key: (wp, aW, bWc, bWo, S_W) -> weight
    std::array<std::map<std::tuple<int, int, int, int>, __uint128_t>, 9> agg;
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
                        int S_W = kW + q + r + n;
                        int wpcs_tot = S_W + bc + bo;
                        int aW = proms + wpcs_tot;
                        int num_n = div_kW_out ? (S_W - kW) : S_W;
                        HARD_CHECK(num_n <= 20, "FAC bound");
                        uint64_t denom = FAC[q] * FAC[r] * FAC[n];
                        HARD_CHECK(FAC[num_n] % denom == 0, "multinomial exact");
                        uint64_t mult = FAC[num_n] / denom;
                        for (int wp = 0; wp <= np - proms; ++wp) {
                            auto key = std::make_tuple(aW, bc, bo, S_W);
                            agg[wp][key] = safe_add_u128(agg[wp][key], mult);
                        }
                    }
                }
            }
        }
    }
    for (int wp = 0; wp <= np; ++wp) {
        for (const auto& kv : agg[wp]) {
            WhiteCollapsedNoZone wc;
            std::tie(wc.a_W, wc.bWc, wc.bWo, wc.S_W) = kv.first;
            wc.w = kv.second;
            by_wp[wp].push_back(wc);
        }
    }
}

static void build_black_armies(int fixbr, int fixp,
                               std::array<std::vector<BlackCollapsed>, 9>& by_bp) {
    for (auto& v : by_bp) v.clear();
    int ur = 2 - fixbr;
    int np = 8 - fixp;
    // Key: (bp, aB, bBc, bBo, OB) -> sum of trinomials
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
                        HARD_CHECK(OB <= 20, "OB FAC bound");
                        uint64_t denom = FAC[q] * FAC[r] * FAC[n];
                        HARD_CHECK(FAC[OB] % denom == 0, "trinomial exact");
                        uint64_t trinom = FAC[OB] / denom;
                        for (int bp = 0; bp <= np - proms; ++bp) {
                            auto key = std::make_tuple(aB, bc, bo);
                            auto& mp = agg[bp][key];
                            mp[OB] = safe_add_u128(mp[OB], trinom);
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
                    if (OB <= RB) {
                        s = safe_add_u128(s, safe_mul_u128(okv.second, BINOM[RB][OB]));
                    }
                }
                bc.beta[RB] = s;
            }
            by_bp[bp].push_back(bc);
        }
    }
}

// ============================================================================
// Mode BC & ADJK Precomputed Tables
// ============================================================================
struct TableBC {
    // V[opp][wp][bp][FL] (FL in 0..32)
    std::vector<u256> data;
    static inline size_t idx(int opp, int wp, int bp, int fl) {
        return (((static_cast<size_t>(opp) * 9 + wp) * 9 + bp) * 33) + fl;
    }
    TableBC() : data(9 * 9 * 9 * 33) {}
};

// Builds V_bc[opp][wp][bp][FL] for fixed (fixwr, fixbr, fixp, n_fixed)
static void build_table_bc(int fixwr, int fixbr, int fixp, int n_fixed, TableBC& tab) {
    std::fill(tab.data.begin(), tab.data.end(), u256());
    int fixwk = (fixwr > 0) ? 1 : 0;
    int np = 8 - fixp;
    int C0_nok = 31 - 2 * fixp - fixwk - fixwr - fixbr;

    std::array<std::vector<WhiteCollapsedNoZone>, 9> W;
    std::array<std::vector<BlackCollapsed>, 9> B;
    build_white_collapsed_nozone(fixwr, fixp, false, W);
    build_black_armies(fixbr, fixp, B);

    // For each (wp, bp), accumulate coeff[opp][Bc][Bo] = sum W_w * comb(Bc, bWc) * comb(Bo, bWo) *
    // comb(F - Bc - Bo, S_W) * beta[F - Bc - Bo - S_W]
    for (int wp = 0; wp <= np; ++wp) {
        for (int bp = 0; bp <= np; ++bp) {
            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0_nok - wp - 2 * bp;
            int Kb = np + C0_nok - 2 * wp - bp;
            // coeff[opp][Bc][Bo] (Bc, Bo in 0..18)
            std::vector<u256> coeff(9 * 19 * 19);
            auto cidx = [](int o, int bc, int bo) { return (o * 19 + bc) * 19 + bo; };

            for (const auto& w : W[wp]) {
                for (const auto& b : B[bp]) {
                    int a = w.a_W + b.a_B;
                    if (Kw - a < 0 || Kb - a < 0) continue;
                    int opp = std::max(0, fixp + wp - (Kw - a));
                    int Bc = w.bWc + b.bBc;
                    int Bo = w.bWo + b.bBo;
                    int Btot = Bc + Bo;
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

            for (int opp = 0; opp <= 8; ++opp) {
                int fl_min = std::max(0, F - 32);
                int fl_max = std::min(32, F);
                for (int fl = fl_min; fl <= fl_max; ++fl) {
                    int fd = F - fl;
                    u256 acc;
                    for (int Bc = 0; Bc <= std::min(18, fl); ++Bc) {
                        uint64_t cfl = BINOM[fl][Bc];
                        for (int Bo = 0; Bo <= std::min(18, fd); ++Bo) {
                            const u256& cv = coeff[cidx(opp, Bc, Bo)];
                            if (!cv.is_zero()) {
                                acc.add_mul_u64(cv, safe_mul_u64(cfl, BINOM[fd][Bo]));
                            }
                        }
                    }
                    tab.data[TableBC::idx(opp, wp, bp, fl)] = acc;
                }
            }
        }
    }
}

// Mode ADJK (when k_W == 1; when k_W == 0, ADJK == BC on valid s_k)
// Using exact identity:
//   sum_{dc,do} C(z2,dc)C(z4,Bc-dc)C(z1,do)C(z5,Bo-do) * (F - Btot - (z1-do) - (z2-dc))
//   = (F - Btot) C(Fc,Bc) C(Fo,Bo) - z2 C(Fc-1,Bc) C(Fo,Bo) - z1 C(Fc,Bc) C(Fo-1,Bo)
// So V_adjk(opp, wp, bp, z1, z2, Fc) = T0[Fc] - z2 * T2[Fc] - z1 * T1[Fc]!
struct TableADJK {
    std::vector<u256> T0, T1, T2;  // indexed by [opp][wp][bp][Fc in 0..32]
    static inline size_t idx(int opp, int wp, int bp, int fc) {
        return (((static_cast<size_t>(opp) * 9 + wp) * 9 + bp) * 33) + fc;
    }
    TableADJK() : T0(9 * 9 * 9 * 33), T1(9 * 9 * 9 * 33), T2(9 * 9 * 9 * 33) {}
};

static void build_table_adjk(int fixwr, int fixbr, int fixp, int n_fixed, TableADJK& tab) {
    HARD_CHECK(fixwr == 0, "TableADJK only for k_W == 1");
    std::fill(tab.T0.begin(), tab.T0.end(), u256());
    std::fill(tab.T1.begin(), tab.T1.end(), u256());
    std::fill(tab.T2.begin(), tab.T2.end(), u256());
    int np = 8 - fixp;
    int C0_nok = 31 - 2 * fixp - fixbr;

    std::array<std::vector<WhiteCollapsedNoZone>, 9> W;
    std::array<std::vector<BlackCollapsed>, 9> B;
    build_white_collapsed_nozone(0, fixp, true, W);  // div_kW_out = true -> (S_W-1)!/(q!r!n!)
    build_black_armies(fixbr, fixp, B);

    for (int wp = 0; wp <= np; ++wp) {
        for (int bp = 0; bp <= np; ++bp) {
            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0_nok - wp - 2 * bp;
            int Kb = np + C0_nok - 2 * wp - bp;
            std::vector<u256> coeff(9 * 19 * 19);
            auto cidx = [](int o, int bc, int bo) { return (o * 19 + bc) * 19 + bo; };

            for (const auto& w : W[wp]) {
                for (const auto& b : B[bp]) {
                    int a = w.a_W + b.a_B;
                    if (Kw - a < 0 || Kb - a < 0) continue;
                    int opp = std::max(0, fixp + wp - (Kw - a));
                    int Bc = w.bWc + b.bBc;
                    int Bo = w.bWo + b.bBo;
                    int Btot = Bc + Bo;
                    int RB = F - Btot - w.S_W;
                    if (RB < 0 || F - Btot < w.S_W) continue;
                    __uint128_t bv = b.beta[RB];
                    if (bv == 0) continue;
                    // factor: w.w * C(Bc, bWc) * C(Bo, bWo) * C(F - Btot - 1, S_W - 1) * bv
                    u256 term(w.w);
                    term = term.mul_u64(BINOM[Bc][w.bWc]);
                    term = term.mul_u64(BINOM[Bo][w.bWo]);
                    term = term.mul_u64(BINOM[F - Btot - 1][w.S_W - 1]);
                    term = term.mul_u128(bv);
                    coeff[cidx(opp, Bc, Bo)] += term;
                }
            }

            for (int opp = 0; opp <= 8; ++opp) {
                int fc_min = std::max(0, F - 32);
                int fc_max = std::min(32, F);
                for (int fc = fc_min; fc <= fc_max; ++fc) {
                    int fo = F - fc;
                    u256 s0, s1, s2;
                    for (int Bc = 0; Bc <= std::min(18, fc); ++Bc) {
                        uint64_t cfc = BINOM[fc][Bc];
                        uint64_t cfc1 = C_safe(fc - 1, Bc);
                        for (int Bo = 0; Bo <= std::min(18, fo); ++Bo) {
                            const u256& cv = coeff[cidx(opp, Bc, Bo)];
                            if (cv.is_zero()) continue;
                            uint64_t cfo = BINOM[fo][Bo];
                            uint64_t cfo1 = C_safe(fo - 1, Bo);
                            int rem = F - Bc - Bo;
                            if (rem > 0) {
                                uint64_t m0 = safe_mul_u64(safe_mul_u64(cfc, cfo),
                                                           static_cast<uint64_t>(rem));
                                s0.add_mul_u64(cv, m0);
                            }
                            if (cfo1 > 0) {
                                s1.add_mul_u64(cv, safe_mul_u64(cfc, cfo1));
                            }
                            if (cfc1 > 0) {
                                s2.add_mul_u64(cv, safe_mul_u64(cfc1, cfo));
                            }
                        }
                    }
                    size_t ti = TableADJK::idx(opp, wp, bp, fc);
                    tab.T0[ti] = s0;
                    tab.T1[ti] = s1;
                    tab.T2[ti] = s2;
                }
            }
        }
    }
}

// ============================================================================
// Mode LOCAL / BONF2 Exact 5-Zone Precomputed Table V
// V[opp][wp][bp][z1 in 0..4][z2 in 0..4][z3 in 0..8][z4 in 0..32]
// ============================================================================
struct TableV5 {
    // Only allocate slots for valid (opp, wp, bp) where opp <= 8, wp <= np, bp <= np.
    // Flat index for a fixed (opp, wp, bp): ((((z1 * 5) + z2) * 9 + z3) * 33 + z4), size 7425.
    static constexpr size_t SLICE = 5 * 5 * 9 * 33;  // 7425
    int np = 8;
    int fixwr = 0, fixbr = 0, fixp = 0, dq = 0, dr = 0, db_c = 0, n_fixed = 1;
    std::array<int, 9 * 9 * 9> slot_of;  // -1 if empty
    std::vector<u256> data;

    inline const u256* slice_ptr(int opp, int wp, int bp) const {
        int s = slot_of[(opp * 9 + wp) * 9 + bp];
        return (s < 0) ? nullptr : &data[static_cast<size_t>(s) * SLICE];
    }

    static inline size_t z_idx(int z1, int z2, int z3, int z4) {
        return (((static_cast<size_t>(z1) * 5 + z2) * 9 + z3) * 33) + z4;
    }
};

// Scratch buffers for building one (opp, wp, bp) slice of TableV5
struct V5BuildScratch {
    // H2[Bopp][m1][m3][z2][k4] : 19 * 5 * 9 * 5 * 19 = 81,225 u256 (~2.6 MB)
    std::vector<u256> H2;
    // A1[z1][m3][B1][z2][k4] : 5 * 9 * 19 * 5 * 19 = 81,225 u256
    std::vector<u256> A1;
    // A2[z1][z2][z3][k4][k5] : 5 * 5 * 9 * 19 * 19 = 81,225 u256
    std::vector<u256> A2;
    // Per-key inner buffers:
    u256 T1[11][11][9];
    u256 T1b[11][9][11];  // [qW][m3p][u_r]
    u256 T2[11][5][9];
    u256 T3[5][9][12];
    u256 H[5][5][9];

    V5BuildScratch() : H2(19 * 5 * 9 * 5 * 19), A1(5 * 9 * 19 * 5 * 19), A2(5 * 5 * 9 * 19 * 19) {}
};

static V5BuildScratch g_v5_scratch;

static void build_table_v5(int fixwr, int fixbr, int fixp, int dq, int dr, int db_c, int n_fixed,
                           TableV5& tab) {
    tab.fixwr = fixwr;
    tab.fixbr = fixbr;
    tab.fixp = fixp;
    tab.dq = dq;
    tab.dr = dr;
    tab.db_c = db_c;
    tab.n_fixed = n_fixed;
    tab.np = 8 - fixp;
    tab.slot_of.fill(-1);
    tab.data.clear();

    int fixwk = (fixwr > 0) ? 1 : 0;
    int kW = 1 - fixwk;
    int np = tab.np;
    int C0_nok = 31 - 2 * fixp - fixwk - fixwr - fixbr;

    std::array<std::vector<WhiteArmy>, 9> W;
    std::array<std::vector<BlackCollapsed>, 9> B;
    build_white_armies(fixwr, fixp, dq, dr, db_c, W);
    build_black_armies(fixbr, fixp, B);

    // Pre-allocate slots for all valid (opp, wp, bp) where opp <= wp + fixp && opp <= bp + fixp
    int nslots = 0;
    for (int opp = 0; opp <= 8; ++opp) {
        for (int wp = 0; wp <= np; ++wp) {
            if (opp > wp + fixp) continue;
            for (int bp = 0; bp <= np; ++bp) {
                if (opp > bp + fixp) continue;
                tab.slot_of[(opp * 9 + wp) * 9 + bp] = nslots++;
            }
        }
    }
    tab.data.assign(static_cast<size_t>(nslots) * TableV5::SLICE, u256());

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
        int a_W, bWc, bWo, S_W;
        std::vector<std::tuple<int, int, int>> qrn;
    };

    // Reusable flat M_grp buffers (1900 possible bkeys = (bWc*10 + bBc)*19 + Bopp)
    std::array<std::vector<std::vector<std::pair<int, u256>>>, 9> M_grp_flat;
    std::array<std::vector<uint32_t>, 9> M_active_bkeys;
    for (int o = 0; o < 9; ++o) {
        M_grp_flat[o].resize(1900);
        M_active_bkeys[o].reserve(512);
    }

    for (int wp = 0; wp <= np; ++wp) {
        std::map<std::tuple<int, int, int, int>, std::vector<std::tuple<int, int, int>>> wg_map;
        for (const auto& wa : W[wp]) {
            wg_map[std::make_tuple(wa.a_W, wa.bWc, wa.bWo, wa.S_W)].emplace_back(wa.qW, wa.rW,
                                                                                 wa.nW);
        }
        std::vector<WGroup> wgroups;
        wgroups.reserve(wg_map.size());
        for (auto& kv : wg_map) {
            WGroup g;
            std::tie(g.a_W, g.bWc, g.bWo, g.S_W) = kv.first;
            g.qrn = std::move(kv.second);
            wgroups.push_back(std::move(g));
        }

        for (int bp = 0; bp <= np; ++bp) {
            int F = 64 - n_fixed - wp - bp;
            int Kw = np + C0_nok - wp - 2 * bp;
            int Kb = np + C0_nok - 2 * wp - bp;

            for (int o = 0; o < 9; ++o) M_active_bkeys[o].clear();

            for (int gi = 0; gi < static_cast<int>(wgroups.size()); ++gi) {
                const auto& g = wgroups[gi];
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
                    if (!vec.empty() && vec.back().first == gi) {
                        vec.back().second += val;
                    } else {
                        vec.emplace_back(gi, val);
                    }
                }
            }

            for (int opp = 0; opp <= 8; ++opp) {
                if (M_active_bkeys[opp].empty()) continue;
                int slot = tab.slot_of[(opp * 9 + wp) * 9 + bp];
                HARD_CHECK(slot >= 0, "invalid slot");

                int max_Bopp = 0;
                int max_k4 = 0;
                int max_Btot = 0;
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    int Bopp = static_cast<int>(bkey % 19);
                    int rem = static_cast<int>(bkey / 19);
                    int bBc = rem % 10;
                    int bWc = rem / 10;
                    if (Bopp > max_Bopp) max_Bopp = Bopp;
                    if (bWc + bBc > max_k4) max_k4 = bWc + bBc;
                    if (bWc + bBc + Bopp > max_Btot) max_Btot = bWc + bBc + Bopp;
                }
                HARD_CHECK(max_Bopp <= 18 && max_k4 <= 18, "bishop bound");

                for (int bo = 0; bo <= max_Bopp; ++bo) {
                    int k4_lim = std::min(max_k4, max_Btot - bo);
                    for (int m1 = 0; m1 <= 4; ++m1)
                        for (int m3 = 0; m3 <= 8; ++m3)
                            for (int z2 = 0; z2 <= 4; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4)
                                    H2[h2_idx(bo, m1, m3, z2, k4)] = u256();
                }

                // Stage 2 + Stage 3 (M -> H -> H2)
                for (uint32_t bkey : M_active_bkeys[opp]) {
                    auto& gvec = M_grp_flat[opp][bkey];
                    int Bopp = static_cast<int>(bkey % 19);
                    int rem = static_cast<int>(bkey / 19);
                    int bBc = rem % 10;
                    int bWc = rem / 10;
                    int Btot = bWc + bBc + Bopp;
                    int F_B = F - Btot;
                    if (F_B < 0) {
                        gvec.clear();
                        continue;
                    }

                    int max_qW = 0, max_rW = 0;
                    uint16_t qr_mask[11]{};
                    uint16_t q_mask = 0;
                    for (const auto& gv : gvec) {
                        for (const auto& qrn : wgroups[gv.first].qrn) {
                            int qW = std::get<0>(qrn);
                            int rW = std::get<1>(qrn);
                            if (qW > max_qW) max_qW = qW;
                            if (rW > max_rW) max_rW = rW;
                            qr_mask[qW] |= static_cast<uint16_t>(1u << rW);
                            q_mask |= static_cast<uint16_t>(1u << qW);
                        }
                    }
                    HARD_CHECK(max_qW <= 10 && max_rW <= 10, "qW/rW bound");

                    // Substage 2a: T1[qW][rW][m3pp] (only active (qW, rW) pairs!)
                    for (int q = 0; q <= max_qW; ++q) {
                        uint16_t rm = qr_mask[q];
                        while (rm) {
                            int r = __builtin_ctz(rm);
                            rm &= rm - 1;
                            for (int m3pp = 0; m3pp <= 8; ++m3pp)
                                g_v5_scratch.T1[q][r][m3pp] = u256();
                        }
                    }

                    for (const auto& gv : gvec) {
                        const u256& mval = gv.second;
                        for (const auto& qrn : wgroups[gv.first].qrn) {
                            int qW = std::get<0>(qrn);
                            int rW = std::get<1>(qrn);
                            int nW = std::get<2>(qrn);
                            int base_MN = F_B - (kW + qW + rW);
                            int m3pp_max = std::min(8, base_MN - nW);
                            for (int m3pp = 0; m3pp <= m3pp_max; ++m3pp) {
                                g_v5_scratch.T1[qW][rW][m3pp].add_mul_u64(
                                    mval, BINOM[base_MN - m3pp][nW]);
                            }
                        }
                    }
                    gvec.clear();

                    // Substage 2b: T1 -> T1b -> T2 (only active qW and rW!)
                    for (int qW = 0; qW <= max_qW; ++qW) {
                        if (!(q_mask & (1u << qW))) continue;
                        int q_max_rW = 31 - __builtin_clz(qr_mask[qW]);
                        for (int m3p = 0; m3p <= 8; ++m3p) {
                            for (int u_r = 0; u_r <= q_max_rW; ++u_r)
                                g_v5_scratch.T1b[qW][m3p][u_r] = u256();
                            uint16_t rm = qr_mask[qW];
                            while (rm) {
                                int rW = __builtin_ctz(rm);
                                rm &= rm - 1;
                                int r3_max = std::min(m3p, rW);
                                for (int r3 = 0; r3 <= r3_max; ++r3) {
                                    const u256& t1v = g_v5_scratch.T1[qW][rW][m3p - r3];
                                    if (!t1v.is_zero()) {
                                        g_v5_scratch.T1b[qW][m3p][rW - r3].add_mul_u64(
                                            t1v, BINOM[m3p][r3]);
                                    }
                                }
                            }
                        }
                        int kq = kW + qW;
                        for (int m1 = 0; m1 <= 4; ++m1) {
                            for (int m3p = 0; m3p <= 8; ++m3p) {
                                int pool_r = F_B - m1 - m3p - kq;
                                u256 acc;
                                if (pool_r >= 0) {
                                    int ur_hi = std::min(q_max_rW, pool_r);
                                    for (int u_r = 0; u_r <= ur_hi; ++u_r) {
                                        const u256& bv = g_v5_scratch.T1b[qW][m3p][u_r];
                                        if (!bv.is_zero()) acc.add_mul_u64(bv, BINOM[pool_r][u_r]);
                                    }
                                }
                                g_v5_scratch.T2[qW][m1][m3p] = acc;
                            }
                        }
                    }

                    // Substage 2c: T3[m1][m3][u] -> H[m1][m2][m3]
                    int max_u = kW + max_qW;
                    HARD_CHECK(max_u <= 11, "max_u bound");
                    for (int m1 = 0; m1 <= 4; ++m1) {
                        for (int m3 = 0; m3 <= 8; ++m3) {
                            for (int u = 0; u <= max_u; ++u) g_v5_scratch.T3[m1][m3][u] = u256();
                            uint16_t qm = q_mask;
                            while (qm) {
                                int qW = __builtin_ctz(qm);
                                qm &= qm - 1;
                                int kq = kW + qW;
                                uint64_t ckq = BINOM[kq][kW];
                                int t3_max = std::min(m3, kq);
                                for (int t3 = 0; t3 <= t3_max; ++t3) {
                                    const u256& t2v = g_v5_scratch.T2[qW][m1][m3 - t3];
                                    if (!t2v.is_zero()) {
                                        uint64_t mult = safe_mul_u64(ckq, BINOM[m3][t3]);
                                        g_v5_scratch.T3[m1][m3][kq - t3].add_mul_u64(t2v, mult);
                                    }
                                }
                            }
                            for (int m2 = 0; m2 <= 4; ++m2) {
                                int U = F_B - m1 - m2 - m3;
                                u256 acc;
                                if (U >= 0) {
                                    int u_hi = std::min(max_u, U);
                                    for (int u = 0; u <= u_hi; ++u) {
                                        const u256& t3v = g_v5_scratch.T3[m1][m3][u];
                                        if (!t3v.is_zero()) acc.add_mul_u64(t3v, BINOM[U][u]);
                                    }
                                }
                                g_v5_scratch.H[m1][m2][m3] = acc;
                            }
                        }
                    }

                    // Stage 3: Fold H[m1][m2][m3] directly into H2[Bopp][m1][m3][z2][k4]
                    for (int z2 = 0; z2 <= 4; ++z2) {
                        int d2_max = std::min(z2, bBc);
                        for (int d2 = 0; d2 <= d2_max; ++d2) {
                            int m2 = z2 - d2;
                            int k4 = bWc + bBc - d2;
                            uint64_t mult = safe_mul_u64(BINOM[z2][d2], BINOM[k4][bWc]);
                            for (int m1 = 0; m1 <= 4; ++m1) {
                                for (int m3 = 0; m3 <= 8; ++m3) {
                                    const u256& hv = g_v5_scratch.H[m1][m2][m3];
                                    if (!hv.is_zero()) {
                                        H2[h2_idx(Bopp, m1, m3, z2, k4)].add_mul_u64(hv, mult);
                                    }
                                }
                            }
                        }
                    }
                }  // end bkey loop

                // Zero used portion of A1
                for (int z1 = 0; z1 <= 4; ++z1)
                    for (int m3 = 0; m3 <= 8; ++m3)
                        for (int B1 = 0; B1 <= max_Bopp; ++B1) {
                            int k4_lim = std::min(max_k4, max_Btot - B1);
                            for (int z2 = 0; z2 <= 4; ++z2)
                                for (int k4 = 0; k4 <= k4_lim; ++k4)
                                    A1[a1_idx(z1, m3, B1, z2, k4)] = u256();
                        }

                // Stage 4a (scatter nonzeros): H2 -> A1[z1][m3][B1][z2][k4]
                for (int bo = 0; bo <= max_Bopp; ++bo) {
                    int k4_lim = std::min(max_k4, max_Btot - bo);
                    for (int m1 = 0; m1 <= 4; ++m1) {
                        int d1_max = std::min(4 - m1, bo);
                        for (int m3 = 0; m3 <= 8; ++m3) {
                            for (int z2 = 0; z2 <= 4; ++z2) {
                                for (int k4 = 0; k4 <= k4_lim; ++k4) {
                                    const u256& v = H2[h2_idx(bo, m1, m3, z2, k4)];
                                    if (v.is_zero()) continue;
                                    for (int d1 = 0; d1 <= d1_max; ++d1) {
                                        A1[a1_idx(m1 + d1, m3, bo - d1, z2, k4)].add_mul_u64(
                                            v, BINOM[m1 + d1][d1]);
                                    }
                                }
                            }
                        }
                    }
                }

                // Zero used portion of A2
                for (int z1 = 0; z1 <= 4; ++z1)
                    for (int z2 = 0; z2 <= 4; ++z2)
                        for (int z3 = 0; z3 <= 8; ++z3)
                            for (int k4 = 0; k4 <= max_k4; ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                for (int k5 = 0; k5 <= k5_lim; ++k5)
                                    A2[a2_idx(z1, z2, z3, k4, k5)] = u256();
                            }

                // Stage 4b (scatter nonzeros): A1 -> A2[z1][z2][z3][k4][k5]
                for (int z1 = 0; z1 <= 4; ++z1) {
                    for (int m3 = 0; m3 <= 8; ++m3) {
                        for (int B1 = 0; B1 <= max_Bopp; ++B1) {
                            int d3_max = std::min(8 - m3, B1);
                            int k4_lim = std::min(max_k4, max_Btot - B1);
                            for (int z2 = 0; z2 <= 4; ++z2) {
                                for (int k4 = 0; k4 <= k4_lim; ++k4) {
                                    const u256& v = A1[a1_idx(z1, m3, B1, z2, k4)];
                                    if (v.is_zero()) continue;
                                    for (int d3 = 0; d3 <= d3_max; ++d3) {
                                        A2[a2_idx(z1, z2, m3 + d3, k4, B1 - d3)].add_mul_u64(
                                            v, BINOM[m3 + d3][d3]);
                                    }
                                }
                            }
                        }
                    }
                }

                // Stage 5: A2 -> V[z1][z2][z3][z4] (skipping zero k4/k5!)
                u256* dst = &tab.data[static_cast<size_t>(slot) * TableV5::SLICE];
                for (int z1 = 0; z1 <= 4; ++z1) {
                    for (int z2 = 0; z2 <= 4; ++z2) {
                        for (int z3 = 0; z3 <= 8; ++z3) {
                            int z4_min = std::max(0, F - z2 - 32);
                            int z4_max = std::min(32 - z2, F - z1 - z2 - z3);
                            if (z4_min > z4_max) continue;
                            // Collect nonzero (k4, k5) entries for this (z1, z2, z3)
                            int k4_hi_all = std::min(max_k4, z4_max);
                            for (int k4 = 0; k4 <= k4_hi_all; ++k4) {
                                int k5_lim = std::min(max_Bopp, max_Btot - k4);
                                int nz_k5[19];
                                int n_nz = 0;
                                for (int k5 = 0; k5 <= k5_lim; ++k5) {
                                    if (!A2[a2_idx(z1, z2, z3, k4, k5)].is_zero()) {
                                        nz_k5[n_nz++] = k5;
                                    }
                                }
                                if (n_nz == 0) continue;
                                int z4_lo = std::max(z4_min, k4);
                                for (int z4 = z4_lo; z4 <= z4_max; ++z4) {
                                    int z5 = F - z1 - z2 - z3 - z4;
                                    u256 inner_k5;
                                    for (int ii = 0; ii < n_nz; ++ii) {
                                        int k5 = nz_k5[ii];
                                        if (k5 > z5) break;
                                        inner_k5.add_mul_u64(A2[a2_idx(z1, z2, z3, k4, k5)],
                                                             BINOM[z5][k5]);
                                    }
                                    if (!inner_k5.is_zero()) {
                                        dst[TableV5::z_idx(z1, z2, z3, z4)].add_mul_u64(
                                            inner_k5, BINOM[z4][k4]);
                                    }
                                }
                            }
                        }
                    }
                }
            }  // end opp loop
        }      // end bp loop
    }          // end wp loop
}

// ============================================================================
// Geometry helpers for a single (case, s_k, extra_ray_mask)
// ============================================================================
struct GeomSetup {
    uint64_t fixed_mask = 0;
    uint64_t no_wpawn_mask = 0;
    uint8_t zone_of_sq[64]{};
    int z0[6]{};  // z0[1..5]
    int n_fixed = 0;
    bool valid = true;
};

static GeomSetup make_geom(const CastSpec& wc, const CastSpec& bc, int fixp, int wf, int bf,
                           int sk, const std::string& mode, uint64_t extra_fixed_mask = 0) {
    GeomSetup g;
    int fk = file_of(sk), rk = rank_of(sk);

    // Fixed castling squares
    uint64_t cast_mask = 0;
    for (int s : wc.sqs) cast_mask |= (1ULL << s);
    for (int s : bc.sqs) cast_mask |= (1ULL << s);

    // Fixed EP squares
    uint64_t ep_mask = 0;
    if (fixp == 1) {
        ep_mask |= (1ULL << sq_of(wf, 5));
        ep_mask |= (1ULL << sq_of(bf, 5));
        ep_mask |= (1ULL << sq_of(bf, 6));
        ep_mask |= (1ULL << sq_of(bf, 7));
    }

    // Check s_k validity
    if (bc.fixr > 0) {
        if (sk != sq_of(4, 8)) {
            g.valid = false;
            return g;
        }
    } else {
        if (((cast_mask | ep_mask) >> sk) & 1ULL) {
            g.valid = false;
            return g;
        }
    }

    // Fixed White piece local attacks on s_k
    if (mode == "adjk" || mode == "local" || mode == "bonf2") {
        // Fixed White King on e1 = (4, 1)
        if (wc.fixr > 0) {
            if (std::abs(fk - 4) <= 1 && std::abs(rk - 1) <= 1) {
                g.valid = false;
                return g;
            }
        }
    }
    if (mode == "local" || mode == "bonf2") {
        // Fixed White Rook on h1 = (7, 1)
        if (wc.name == "K" || wc.name == "KQ") {
            if (std::abs(fk - 7) + std::abs(rk - 1) == 1) {
                g.valid = false;
                return g;
            }
        }
        // Fixed White Rook on a1 = (0, 1)
        if (wc.name == "Q" || wc.name == "KQ") {
            if (std::abs(fk - 0) + std::abs(rk - 1) == 1) {
                g.valid = false;
                return g;
            }
        }
        // Fixed White EP pawn on (wf, 5) attacks (wf-1, 6) and (wf+1, 6)
        if (fixp == 1) {
            if (rk == 6 && std::abs(fk - wf) == 1) {
                g.valid = false;
                return g;
            }
        }
    }

    g.fixed_mask = cast_mask | ep_mask | (1ULL << sk) | extra_fixed_mask;
    g.n_fixed = __builtin_popcountll(g.fixed_mask);

    // No-White-pawn mask for local / bonf2
    if (mode == "local" || mode == "bonf2") {
        if (rk >= 3) {
            if (fk > 0) g.no_wpawn_mask |= (1ULL << sq_of(fk - 1, rk - 1));
            if (fk < 7) g.no_wpawn_mask |= (1ULL << sq_of(fk + 1, rk - 1));
        }
    }

    bool ck = is_light(sk);
    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_mask >> s) & 1ULL) {
            g.zone_of_sq[s] = 0;
            continue;
        }
        int df = std::abs(file_of(s) - fk);
        int dr = std::abs(rank_of(s) - rk);
        uint8_t z = 0;
        if (mode == "bc" || (mode == "adjk" && wc.fixr > 0)) {
            z = (is_light(s) == ck) ? 4 : 5;
        } else if (mode == "adjk") {
            if (df + dr == 1)
                z = 1;
            else if (df == 1 && dr == 1)
                z = 2;
            else
                z = (is_light(s) == ck) ? 4 : 5;
        } else {
            // local or bonf2
            if (df + dr == 1)
                z = 1;
            else if (df == 1 && dr == 1)
                z = 2;
            else if ((df == 1 && dr == 2) || (df == 2 && dr == 1))
                z = 3;
            else
                z = (is_light(s) == ck) ? 4 : 5;
        }
        g.zone_of_sq[s] = z;
        g.z0[z]++;
    }
    return g;
}

// ============================================================================
// Evaluate a single GeomSetup using TableBC, TableADJK, or TableV5
// ============================================================================
static u256 eval_bc_geom(const GeomSetup& g, int fixp, int wf, int bf, bool is_head,
                         const TableBC& tab) {
    std::vector<std::pair<uint32_t, uint64_t>> states;
    run_pawn_dp(g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, fixp, wf, bf, is_head, states);
    u256 total;
    for (const auto& st : states) {
        int opp, wp, bp, p1, p2, p3, p4;
        decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
        HARD_CHECK(p1 == 0 && p2 == 0 && p3 == 0, "bc mode expects p1=p2=p3=0");
        int fc = g.z0[4] - p4;
        HARD_CHECK(fc >= 0 && fc <= 32, "fc bound");
        const u256& v = tab.data[TableBC::idx(opp, wp, bp, fc)];
        if (!v.is_zero()) total.add_mul_u64(v, st.second);
    }
    return total;
}

static u256 eval_adjk_geom(const GeomSetup& g, int fixp, int wf, int bf, bool is_head,
                           const TableADJK& tab) {
    std::vector<std::pair<uint32_t, uint64_t>> states;
    run_pawn_dp(g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, fixp, wf, bf, is_head, states);
    u256 total;
    for (const auto& st : states) {
        int opp, wp, bp, p1, p2, p3, p4;
        decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
        HARD_CHECK(p3 == 0, "adjk mode expects p3=0");
        int z1 = g.z0[1] - p1;
        int z2 = g.z0[2] - p2;
        int z4 = g.z0[4] - p4;
        int fc = z2 + z4;
        HARD_CHECK(z1 >= 0 && z2 >= 0 && fc >= 0 && fc <= 32, "adjk bounds");
        size_t ti = TableADJK::idx(opp, wp, bp, fc);
        u256 v = tab.T0[ti];
        u256 sub;
        if (z1 > 0) sub.add_mul_u64(tab.T1[ti], static_cast<uint64_t>(z1));
        if (z2 > 0) sub.add_mul_u64(tab.T2[ti], static_cast<uint64_t>(z2));
        v -= sub;
        if (!v.is_zero()) total.add_mul_u64(v, st.second);
    }
    return total;
}

static u256 eval_v5_geom(const GeomSetup& g, int fixp, int wf, int bf, bool is_head,
                         const TableV5& tab) {
    std::vector<std::pair<uint32_t, uint64_t>> states;
    run_pawn_dp(g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, fixp, wf, bf, is_head, states);
    u256 total;
    for (const auto& st : states) {
        int opp, wp, bp, p1, p2, p3, p4;
        decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
        const u256* sl = tab.slice_ptr(opp, wp, bp);
        if (!sl) continue;
        int z1 = g.z0[1] - p1;
        int z2 = g.z0[2] - p2;
        int z3 = g.z0[3] - p3;
        int z4 = g.z0[4] - p4;
        HARD_CHECK(z1 >= 0 && z1 <= 4 && z2 >= 0 && z2 <= 4 && z3 >= 0 && z3 <= 8 && z4 >= 0 &&
                       z4 <= 32,
                   "v5 zone bounds");
        const u256& v = sl[TableV5::z_idx(z1, z2, z3, z4)];
        if (!v.is_zero()) total.add_mul_u64(v, st.second);
    }
    return total;
}

// ============================================================================
// Task 1: Run all 32 (wc, bc, fixp) subcases for mode in {bc, adjk, local}
// Supports tables in {"head", "cpr", "both"} (sharing TableV5 & noEP across both)
// ============================================================================
static void write_task1_report(FILE* fp, const std::string& mode, const std::string& tname,
                               const std::vector<std::string>& sk_lines,
                               const std::vector<std::string>& sub_lines,
                               const u256 agg18[3][3][2], const u256& wtm_total, double sec) {
    std::fprintf(fp, "# mode=%s tables=%s\n", mode.c_str(), tname.c_str());
    for (const auto& l : sk_lines) std::fprintf(fp, "%s\n", l.c_str());
    for (const auto& l : sub_lines) std::fprintf(fp, "%s\n", l.c_str());
    std::fprintf(fp, "# 18 aggregated WTM cases (fixwr, fixbr, fixp):\n");
    for (int fwr = 0; fwr <= 2; ++fwr) {
        for (int fbr = 0; fbr <= 2; ++fbr) {
            for (int fx = 0; fx <= 1; ++fx) {
                std::fprintf(fp, "CASE18 %d%d%d %s\n", fwr, fbr, fx,
                             agg18[fwr][fbr][fx].to_string().c_str());
            }
        }
    }
    u256 grand = wtm_total.mul_u64(2);
    std::fprintf(fp, "WTM_TOTAL %s\n", wtm_total.to_string().c_str());
    std::fprintf(fp, "GRAND_TOTAL %s\n", grand.to_string().c_str());
    std::fprintf(fp, "ELAPSED_SEC %.3f\n", sec);
    std::fflush(fp);
}

static void run_task1(const std::string& mode, const std::string& tables, bool print_sk,
                      const std::string& out_head_path, const std::string& out_cpr_path) {
    auto t0 = std::chrono::steady_clock::now();
    bool do_head = (tables == "head" || tables == "both");
    bool do_cpr = (tables == "cpr" || tables == "both");

    std::map<std::tuple<int, int, int, int>, TableBC> bc_cache;
    std::map<std::tuple<int, int, int, int>, TableADJK> adjk_cache;
    std::map<std::tuple<int, int, int, int>, TableV5> v5_cache;

    auto get_bc = [&](int fwr, int fbr, int fx, int nf) -> const TableBC& {
        auto key = std::make_tuple(fwr, fbr, fx, nf);
        auto it = bc_cache.find(key);
        if (it == bc_cache.end()) {
            auto& t = bc_cache[key];
            build_table_bc(fwr, fbr, fx, nf, t);
            return t;
        }
        return it->second;
    };
    auto get_adjk = [&](int fwr, int fbr, int fx, int nf) -> const TableADJK& {
        auto key = std::make_tuple(fwr, fbr, fx, nf);
        auto it = adjk_cache.find(key);
        if (it == adjk_cache.end()) {
            auto& t = adjk_cache[key];
            build_table_adjk(fwr, fbr, fx, nf, t);
            return t;
        }
        return it->second;
    };
    auto get_v5 = [&](int fwr, int fbr, int fx, int nf) -> const TableV5& {
        auto key = std::make_tuple(fwr, fbr, fx, nf);
        auto it = v5_cache.find(key);
        if (it == v5_cache.end()) {
            auto& t = v5_cache[key];
            build_table_v5(fwr, fbr, fx, 0, 0, 0, nf, t);
            return t;
        }
        return it->second;
    };

    u256 agg18_h[3][3][2], agg18_c[3][3][2];
    u256 wtm_h, wtm_c;
    std::vector<std::string> sk_lines_h, sk_lines_c;
    std::vector<std::string> sub_lines_h, sub_lines_c;

    std::vector<std::pair<int, int>> ep_pairs;
    for (int bf = 0; bf < 8; ++bf) {
        if (bf > 0) ep_pairs.emplace_back(bf - 1, bf);
        if (bf < 7) ep_pairs.emplace_back(bf + 1, bf);
    }

    for (const auto& wc : WCASTS) {
        for (const auto& bc : BCASTS) {
            for (int fixp = 0; fixp <= 1; ++fixp) {
                int fixwk = (wc.fixr > 0) ? 1 : 0;
                int n_fixed = 1 + fixwk + wc.fixr + bc.fixr + 4 * fixp;

                if (fixp == 0) {
                    // noEP is identical for head and cpr!
                    u256 subcase_sum;
                    std::array<u256, 64> per_sk;
                    int sk_lo = (bc.fixr > 0) ? sq_of(4, 8) : 0;
                    int sk_hi = (bc.fixr > 0) ? sq_of(4, 8) : 63;
                    for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                        GeomSetup g = make_geom(wc, bc, 0, -1, -1, sk, mode);
                        if (!g.valid) continue;
                        HARD_CHECK(g.n_fixed == n_fixed, "n_fixed mismatch noEP");
                        u256 val;
                        if (mode == "bc" || (mode == "adjk" && wc.fixr > 0)) {
                            val = eval_bc_geom(g, 0, -1, -1, true,
                                               get_bc(wc.fixr, bc.fixr, 0, n_fixed));
                        } else if (mode == "adjk") {
                            val = eval_adjk_geom(g, 0, -1, -1, true,
                                                 get_adjk(wc.fixr, bc.fixr, 0, n_fixed));
                        } else {
                            val = eval_v5_geom(g, 0, -1, -1, true,
                                               get_v5(wc.fixr, bc.fixr, 0, n_fixed));
                        }
                        per_sk[sk] = val;
                        subcase_sum += val;
                    }
                    if (wc.name == "-" && bc.name == "-") {
                        for (int r = 1; r <= 8; ++r) {
                            for (int f = 0; f < 4; ++f) {
                                int s1 = sq_of(f, r), s2 = sq_of(7 - f, r);
                                HARD_CHECK(per_sk[s1] == per_sk[s2], "case 000 L-R symmetry fail");
                            }
                        }
                        if (print_sk) {
                            std::string hdr = "# Per-s_k breakdown for case 000 (- - noEP, WTM):";
                            if (do_head) sk_lines_h.push_back(hdr);
                            if (do_cpr) sk_lines_c.push_back(hdr);
                            for (int sk = 0; sk < 64; ++sk) {
                                std::string ln = "SK case000 " + sq_name(sk) + " " +
                                                 per_sk[sk].to_string();
                                if (do_head) sk_lines_h.push_back(ln);
                                if (do_cpr) sk_lines_c.push_back(ln);
                            }
                        }
                    } else if (print_sk && bc.fixr > 0) {
                        std::string ln = "SK " + wc.name + "_" + bc.name + "_noEP e8 " +
                                         per_sk[sq_of(4, 8)].to_string();
                        if (do_head) sk_lines_h.push_back(ln);
                        if (do_cpr) sk_lines_c.push_back(ln);
                    }
                    char buf[256];
                    std::snprintf(buf, sizeof(buf), "SUBCASE %-2s %-2s noEP %s", wc.name.c_str(),
                                  bc.name.c_str(), subcase_sum.to_string().c_str());
                    if (do_head) {
                        agg18_h[wc.fixr][bc.fixr][0] += subcase_sum;
                        wtm_h += subcase_sum;
                        sub_lines_h.push_back(buf);
                    }
                    if (do_cpr) {
                        agg18_c[wc.fixr][bc.fixr][0] += subcase_sum;
                        wtm_c += subcase_sum;
                        sub_lines_c.push_back(buf);
                    }
                    std::fprintf(stderr, "[progress] %s\n", buf);
                } else {
                    auto run_ep_one = [&](bool is_head) -> u256 {
                        u256 s;
                        for (const auto& ep : ep_pairs) {
                            int wf = ep.first, bf = ep.second;
                            int sk_lo = (bc.fixr > 0) ? sq_of(4, 8) : 0;
                            int sk_hi = (bc.fixr > 0) ? sq_of(4, 8) : 63;
                            for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                                GeomSetup g = make_geom(wc, bc, 1, wf, bf, sk, mode);
                                if (!g.valid) continue;
                                HARD_CHECK(g.n_fixed == n_fixed, "n_fixed mismatch EP");
                                u256 val;
                                if (mode == "bc" || (mode == "adjk" && wc.fixr > 0)) {
                                    val = eval_bc_geom(g, 1, wf, bf, is_head,
                                                       get_bc(wc.fixr, bc.fixr, 1, n_fixed));
                                } else if (mode == "adjk") {
                                    val = eval_adjk_geom(g, 1, wf, bf, is_head,
                                                         get_adjk(wc.fixr, bc.fixr, 1, n_fixed));
                                } else {
                                    val = eval_v5_geom(g, 1, wf, bf, is_head,
                                                       get_v5(wc.fixr, bc.fixr, 1, n_fixed));
                                }
                                s += val;
                            }
                        }
                        return s;
                    };
                    if (do_head) {
                        u256 sh = run_ep_one(true);
                        agg18_h[wc.fixr][bc.fixr][1] += sh;
                        wtm_h += sh;
                        char buf[256];
                        std::snprintf(buf, sizeof(buf), "SUBCASE %-2s %-2s EP   %s",
                                      wc.name.c_str(), bc.name.c_str(), sh.to_string().c_str());
                        sub_lines_h.push_back(buf);
                        std::fprintf(stderr, "[progress head] %s\n", buf);
                    }
                    if (do_cpr) {
                        u256 sc = run_ep_one(false);
                        agg18_c[wc.fixr][bc.fixr][1] += sc;
                        wtm_c += sc;
                        char buf[256];
                        std::snprintf(buf, sizeof(buf), "SUBCASE %-2s %-2s EP   %s",
                                      wc.name.c_str(), bc.name.c_str(), sc.to_string().c_str());
                        sub_lines_c.push_back(buf);
                        std::fprintf(stderr, "[progress cpr ] %s\n", buf);
                    }
                }
            }
        }
    }

    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();

    if (do_head) {
        FILE* fp = out_head_path.empty() ? stdout : std::fopen(out_head_path.c_str(), "w");
        HARD_CHECK(fp != nullptr, "cannot open out_head_path");
        write_task1_report(fp, mode, "head", sk_lines_h, sub_lines_h, agg18_h, wtm_h, sec);
        if (!out_head_path.empty()) std::fclose(fp);
    }
    if (do_cpr) {
        FILE* fp = out_cpr_path.empty() ? stdout : std::fopen(out_cpr_path.c_str(), "w");
        HARD_CHECK(fp != nullptr, "cannot open out_cpr_path");
        write_task1_report(fp, mode, "cpr", sk_lines_c, sub_lines_c, agg18_c, wtm_c, sec);
        if (!out_cpr_path.empty()) std::fclose(fp);
    }
}

// ============================================================================
// Task 2: Bonferroni-2 Distant-Ray Exclusion (§2.3)
// ============================================================================
struct RayEvent {
    int ray_id;            // 0..7
    int dist;              // d >= 2
    uint64_t mask;         // all squares at distance 1..d along ray (excluding already-fixed empty)
    int checker_type;      // 0=Q, 1=R, 2=Bc, 3=fixed_castling_R (no decrement!)
};

// Enumerates all valid disjoint distant-check events on all 8 rays from sk for a given (wc, bc,
// fixp, wf, bf). Every event specifies its exact ray_id, distance d >= 2, square mask (distances
// 1..d), and checker type.
static std::vector<RayEvent> enumerate_ray_events(const CastSpec& wc, const CastSpec& bc, int fixp,
                                                  int wf, int bf, int sk) {
    static const int DF[8] = {1, -1, 0, 0, 1, 1, -1, -1};
    static const int DR[8] = {0, 0, 1, -1, 1, -1, 1, -1};

    uint64_t fixed_piece_mask = 0;
    uint64_t fixed_wrook_mask = 0;
    uint64_t fixed_empty_mask = 0;

    if (wc.fixr > 0) fixed_piece_mask |= (1ULL << sq_of(4, 1));
    if (wc.name == "K" || wc.name == "KQ") {
        fixed_piece_mask |= (1ULL << sq_of(7, 1));
        fixed_wrook_mask |= (1ULL << sq_of(7, 1));
    }
    if (wc.name == "Q" || wc.name == "KQ") {
        fixed_piece_mask |= (1ULL << sq_of(0, 1));
        fixed_wrook_mask |= (1ULL << sq_of(0, 1));
    }
    for (int s : bc.sqs) fixed_piece_mask |= (1ULL << s);
    if (fixp == 1) {
        fixed_piece_mask |= (1ULL << sq_of(wf, 5));
        fixed_piece_mask |= (1ULL << sq_of(bf, 5));
        fixed_empty_mask |= (1ULL << sq_of(bf, 6));
        fixed_empty_mask |= (1ULL << sq_of(bf, 7));
    }

    int fk = file_of(sk), rk = rank_of(sk);
    std::vector<RayEvent> events;

    for (int r = 0; r < 8; ++r) {
        bool is_orth = (r < 4);
        uint64_t path_mask = 0;
        for (int d = 1; d <= 7; ++d) {
            int nf = fk + DF[r] * d;
            int nr = rk + DR[r] * d;
            if (nf < 0 || nf > 7 || nr < 1 || nr > 8) break;
            int sq = sq_of(nf, nr);
            uint64_t bit = 1ULL << sq;
            path_mask |= bit;

            if (fixed_piece_mask & bit) {
                // Ray hits a fixed piece!
                if (d >= 2 && is_orth && (fixed_wrook_mask & bit)) {
                    // Fixed White castling rook gives distant orthogonal check (0 decrement)
                    events.push_back({r, d, path_mask, 3});
                }
                // Nothing past this fixed piece can be the first blocker on ray r
                break;
            }
            if (fixed_empty_mask & bit) {
                // Already fixed empty: transparent to ray, cannot host a checker
                continue;
            }
            if (d >= 2) {
                events.push_back({r, d, path_mask, 0});                 // White Queen
                events.push_back({r, d, path_mask, is_orth ? 1 : 2});   // White Rook or B_c
            }
        }
    }
    return events;
}

static void run_bonf2_case(const CastSpec& wc, const CastSpec& bc, int fixp, bool is_head,
                           bool print_sk, bool use_lr_sym,
                           std::map<std::tuple<int, int, int, int, int, int, int>, TableV5>& v5c,
                           u256& out_U, u256& out_S1, u256& out_S2) {
    auto get_v5 = [&](int fwr, int fbr, int fx, int dq, int dr, int dbc, int nf) -> const TableV5& {
        auto key = std::make_tuple(fwr, fbr, fx, dq, dr, dbc, nf);
        auto it = v5c.find(key);
        if (it == v5c.end()) {
            auto& t = v5c[key];
            build_table_v5(fwr, fbr, fx, dq, dr, dbc, nf, t);
            return t;
        }
        return it->second;
    };

    std::vector<std::pair<int, int>> ep_pairs;
    if (fixp == 0) {
        ep_pairs.emplace_back(-1, -1);
    } else {
        for (int bf = 0; bf < 8; ++bf) {
            if (bf > 0) ep_pairs.emplace_back(bf - 1, bf);
            if (bf < 7) ep_pairs.emplace_back(bf + 1, bf);
        }
    }

    out_U = u256();
    out_S1 = u256();
    out_S2 = u256();

    bool is_case000 = (wc.name == "-" && bc.name == "-" && fixp == 0);
    std::array<u256, 64> sk_U, sk_S1, sk_S2;

    for (const auto& ep : ep_pairs) {
        int wf = ep.first, bf = ep.second;
        int sk_lo = (bc.fixr > 0) ? sq_of(4, 8) : 0;
        int sk_hi = (bc.fixr > 0) ? sq_of(4, 8) : 63;

        for (int sk = sk_lo; sk <= sk_hi; ++sk) {
            if (is_case000 && use_lr_sym && file_of(sk) >= 4) {
                int msk = sq_of(7 - file_of(sk), rank_of(sk));
                sk_U[sk] = sk_U[msk];
                sk_S1[sk] = sk_S1[msk];
                sk_S2[sk] = sk_S2[msk];
                out_U += sk_U[sk];
                out_S1 += sk_S1[sk];
                out_S2 += sk_S2[sk];
                if (print_sk) {
                    u256 b2 = (sk_U[sk] + sk_S2[sk]) - sk_S1[sk];
                    std::printf("BONF2_SK %s U=%s S1=%s S2=%s B2=%s\n", sq_name(sk).c_str(),
                                sk_U[sk].to_string().c_str(), sk_S1[sk].to_string().c_str(),
                                sk_S2[sk].to_string().c_str(), b2.to_string().c_str());
                    std::fflush(stdout);
                }
                continue;
            }
            GeomSetup g0 = make_geom(wc, bc, fixp, wf, bf, sk, "bonf2");
            if (!g0.valid) continue;

            // 1. U(sk)
            u256 u_val = eval_v5_geom(g0, fixp, wf, bf, is_head,
                                      get_v5(wc.fixr, bc.fixr, fixp, 0, 0, 0, g0.n_fixed));

            // 2. Enumerate ray events grouped by geometric mask so each pawn DP runs ONCE!
            auto events = enumerate_ray_events(wc, bc, fixp, wf, bf, sk);

            // Group S1 events by (ray_id, dist, mask)
            struct GeomGroup1 {
                int ray_id, dist;
                uint64_t mask;
                std::vector<int> types;
            };
            std::vector<GeomGroup1> g1;
            for (const auto& ev : events) {
                if (!g1.empty() && g1.back().ray_id == ev.ray_id && g1.back().dist == ev.dist) {
                    g1.back().types.push_back(ev.checker_type);
                } else {
                    g1.push_back({ev.ray_id, ev.dist, ev.mask, {ev.checker_type}});
                }
            }

            // Compute S1(sk)
            u256 s1_val;
            std::vector<std::pair<uint32_t, uint64_t>> states;
            std::vector<DecodedPawnState> dstates;
            auto decode_all = [&](const GeomSetup& g) {
                dstates.clear();
                dstates.reserve(states.size());
                for (const auto& st : states) {
                    int opp, wp, bp, p1, p2, p3, p4;
                    decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
                    uint16_t slot = static_cast<uint16_t>((opp * 9 + wp) * 9 + bp);
                    uint16_t zidx = static_cast<uint16_t>(
                        TableV5::z_idx(g.z0[1] - p1, g.z0[2] - p2, g.z0[3] - p3, g.z0[4] - p4));
                    dstates.push_back({slot, zidx, st.second});
                }
            };
            auto dot_v5 = [&](const TableV5& tab) -> u256 {
                u256 acc;
                for (const auto& ds : dstates) {
                    int s = tab.slot_of[ds.slot_idx];
                    if (s < 0) continue;
                    const u256& v = tab.data[static_cast<size_t>(s) * TableV5::SLICE + ds.z_idx];
                    if (!v.is_zero()) acc.add_mul_u64(v, ds.ways);
                }
                return acc;
            };

            for (const auto& grp : g1) {
                GeomSetup g = make_geom(wc, bc, fixp, wf, bf, sk, "bonf2", grp.mask);
                HARD_CHECK(g.valid, "S1 geom valid");
                run_pawn_dp(g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, fixp, wf, bf, is_head,
                            states);
                decode_all(g);
                for (int t : grp.types) {
                    int dq = (t == 0), dr = (t == 1), dbc = (t == 2);
                    const auto& tab = get_v5(wc.fixr, bc.fixr, fixp, dq, dr, dbc, g.n_fixed);
                    s1_val += dot_v5(tab);
                }
            }

            // Compute S2(sk): all pairs (i < j) of GeomGroup1 with ray_id_i < ray_id_j
            u256 s2_val;
            for (size_t i = 0; i < g1.size(); ++i) {
                for (size_t j = i + 1; j < g1.size(); ++j) {
                    if (g1[i].ray_id == g1[j].ray_id) continue;
                    HARD_CHECK((g1[i].mask & g1[j].mask) == 0, "distinct rays must be disjoint");
                    uint64_t pair_mask = g1[i].mask | g1[j].mask;
                    GeomSetup g = make_geom(wc, bc, fixp, wf, bf, sk, "bonf2", pair_mask);
                    HARD_CHECK(g.valid, "S2 geom valid");
                    run_pawn_dp(g.fixed_mask, g.no_wpawn_mask, g.zone_of_sq, fixp, wf, bf, is_head,
                                states);
                    decode_all(g);

                    // Aggregate identical (dq, dr, dbc) combinations with multiplicity!
                    int mult_t[3][3][3]{};
                    for (int t1 : g1[i].types) {
                        for (int t2 : g1[j].types) {
                            int dq = (t1 == 0) + (t2 == 0);
                            int dr = (t1 == 1) + (t2 == 1);
                            int dbc = (t1 == 2) + (t2 == 2);
                            mult_t[dq][dr][dbc]++;
                        }
                    }
                    for (int dq = 0; dq <= 2; ++dq) {
                        for (int dr = 0; dr <= 2 - dq; ++dr) {
                            for (int dbc = 0; dbc <= 2 - dq - dr; ++dbc) {
                                int m = mult_t[dq][dr][dbc];
                                if (m == 0) continue;
                                const auto& tab =
                                    get_v5(wc.fixr, bc.fixr, fixp, dq, dr, dbc, g.n_fixed);
                                s2_val.add_mul_u64(dot_v5(tab), static_cast<uint64_t>(m));
                            }
                        }
                    }
                }
            }

            // Sanity: U + S2 >= S1 (since U - S1 + S2 >= |U \ union E_r| >= 0)
            HARD_CHECK(u_val + s2_val >= s1_val, "Bonferroni-2 negative bound!");
            out_U += u_val;
            out_S1 += s1_val;
            out_S2 += s2_val;
            if (is_case000) {
                sk_U[sk] = u_val;
                sk_S1[sk] = s1_val;
                sk_S2[sk] = s2_val;
                if (print_sk) {
                    u256 b2 = (u_val + s2_val) - s1_val;
                    std::printf("BONF2_SK %s U=%s S1=%s S2=%s B2=%s\n", sq_name(sk).c_str(),
                                u_val.to_string().c_str(), s1_val.to_string().c_str(),
                                s2_val.to_string().c_str(), b2.to_string().c_str());
                    std::fflush(stdout);
                }
            }
        }
    }

    if (is_case000) {
        for (int r = 1; r <= 8; ++r) {
            for (int f = 0; f < 4; ++f) {
                int s1 = sq_of(f, r), s2 = sq_of(7 - f, r);
                HARD_CHECK(sk_U[s1] == sk_U[s2], "bonf2 U L-R symmetry fail");
                HARD_CHECK(sk_S1[s1] == sk_S1[s2], "bonf2 S1 L-R symmetry fail");
                HARD_CHECK(sk_S2[s1] == sk_S2[s2], "bonf2 S2 L-R symmetry fail");
            }
        }
    }
}

// ============================================================================
// Unit-test & Dump Modes (for Python cross-checks)
// ============================================================================
static void run_test_u256() {
    u256 a(1ULL);
    for (int i = 0; i < 200; ++i) a = a + a;  // 2^200
    std::printf("2^200 = %s\n", a.to_string().c_str());
    u256 b(1000000000000000000ULL);
    u256 c = b.mul_u64(1000000000000000000ULL);  // 10^36
    u256 d = c.mul_u64(1000000000000000000ULL);  // 10^54
    std::printf("10^54 = %s\n", d.to_string().c_str());
    u256 e = a - d;
    HARD_CHECK(e + d == a, "u256 sub/add roundtrip");
    std::printf("U256_OK\n");
}

static void run_dump_v(int fixwr, int fixbr, int fixp, int dq, int dr, int dbc, int n_fixed) {
    TableV5 tab;
    build_table_v5(fixwr, fixbr, fixp, dq, dr, dbc, n_fixed, tab);
    // Print deterministic sample of (opp, wp, bp, z1, z2, z3, z4, val)
    const int samples[][7] = {
        {0, 0, 0, 2, 1, 2, 29, },
        {0, 2, 3, 4, 4, 8, 22, },
        {1, 3, 2, 3, 2, 5, 25, },
        {2, 4, 4, 4, 3, 6, 20, },
        {3, 5, 5, 2, 2, 4, 21, },
        {0, 1, 1, 0, 0, 0, 30, },
        {4, 6, 5, 3, 3, 7, 19, },
        {1, 2, 1, 1, 2, 3, 26, },
    };
    int np = 8 - fixp;
    for (const auto& s : samples) {
        int opp = s[0], wp = s[1], bp = s[2], z1 = s[3], z2 = s[4], z3 = s[5], z4 = s[6];
        if (wp > np || bp > np || opp > wp + fixp || opp > bp + fixp) continue;
        int F = 64 - n_fixed - wp - bp;
        int z5 = F - z1 - z2 - z3 - z4;
        if (z5 < 0 || z5 > 32 - z1 - z3 || z4 > 32 - z2) continue;
        const u256* sl = tab.slice_ptr(opp, wp, bp);
        u256 v = sl ? sl[TableV5::z_idx(z1, z2, z3, z4)] : u256();
        std::printf("V5 %d %d %d %d %d %d %d | %d %d %d %d %d %d %d | %s\n", fixwr, fixbr, fixp,
                    dq, dr, dbc, n_fixed, opp, wp, bp, z1, z2, z3, z4, v.to_string().c_str());
    }
}

static void run_single_sq(const std::string& wc_s, const std::string& bc_s, int fixp, int wf,
                          int bf, const std::string& sq_s, const std::string& mode, bool is_head) {
    const auto& wc = find_wcast(wc_s);
    const auto& bc = find_bcast(bc_s);
    int sk = parse_sq(sq_s);
    GeomSetup g = make_geom(wc, bc, fixp, wf, bf, sk, mode);
    if (!g.valid) {
        std::printf("SINGLE_SQ INVALID\n");
        return;
    }
    if (mode == "local") {
        TableV5 tab;
        build_table_v5(wc.fixr, bc.fixr, fixp, 0, 0, 0, g.n_fixed, tab);
        u256 v = eval_v5_geom(g, fixp, wf, bf, is_head, tab);
        std::printf("SINGLE_SQ local %s %s %d %d %d %s %s %s\n", wc_s.c_str(), bc_s.c_str(), fixp,
                    wf, bf, sq_s.c_str(), is_head ? "head" : "cpr", v.to_string().c_str());
    } else if (mode == "bonf2") {
        std::map<std::tuple<int, int, int, int, int, int, int>, TableV5> v5c;
        auto get_v5 = [&](int fwr, int fbr, int fx, int dq, int dr, int dbc,
                          int nf) -> const TableV5& {
            auto key = std::make_tuple(fwr, fbr, fx, dq, dr, dbc, nf);
            auto it = v5c.find(key);
            if (it == v5c.end()) {
                auto& t = v5c[key];
                build_table_v5(fwr, fbr, fx, dq, dr, dbc, nf, t);
                return t;
            }
            return it->second;
        };
        u256 u_val = eval_v5_geom(g, fixp, wf, bf, is_head,
                                  get_v5(wc.fixr, bc.fixr, fixp, 0, 0, 0, g.n_fixed));
        auto events = enumerate_ray_events(wc, bc, fixp, wf, bf, sk);
        struct GeomGroup1 {
            int ray_id, dist;
            uint64_t mask;
            std::vector<int> types;
        };
        std::vector<GeomGroup1> g1;
        for (const auto& ev : events) {
            if (!g1.empty() && g1.back().ray_id == ev.ray_id && g1.back().dist == ev.dist) {
                g1.back().types.push_back(ev.checker_type);
            } else {
                g1.push_back({ev.ray_id, ev.dist, ev.mask, {ev.checker_type}});
            }
        }
        u256 s1_val, s2_val;
        std::vector<std::pair<uint32_t, uint64_t>> states;
        for (const auto& grp : g1) {
            GeomSetup gs = make_geom(wc, bc, fixp, wf, bf, sk, "bonf2", grp.mask);
            run_pawn_dp(gs.fixed_mask, gs.no_wpawn_mask, gs.zone_of_sq, fixp, wf, bf, is_head,
                        states);
            for (int t : grp.types) {
                int dq = (t == 0), dr = (t == 1), dbc = (t == 2);
                const auto& tab = get_v5(wc.fixr, bc.fixr, fixp, dq, dr, dbc, gs.n_fixed);
                for (const auto& st : states) {
                    int opp, wp, bp, p1, p2, p3, p4;
                    decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
                    const u256* sl = tab.slice_ptr(opp, wp, bp);
                    if (!sl) continue;
                    const u256& v = sl[TableV5::z_idx(gs.z0[1] - p1, gs.z0[2] - p2, gs.z0[3] - p3,
                                                      gs.z0[4] - p4)];
                    if (!v.is_zero()) s1_val.add_mul_u64(v, st.second);
                }
            }
        }
        for (size_t i = 0; i < g1.size(); ++i) {
            for (size_t j = i + 1; j < g1.size(); ++j) {
                if (g1[i].ray_id == g1[j].ray_id) continue;
                GeomSetup gs =
                    make_geom(wc, bc, fixp, wf, bf, sk, "bonf2", g1[i].mask | g1[j].mask);
                run_pawn_dp(gs.fixed_mask, gs.no_wpawn_mask, gs.zone_of_sq, fixp, wf, bf, is_head,
                            states);
                for (int t1 : g1[i].types) {
                    for (int t2 : g1[j].types) {
                        int dq = (t1 == 0) + (t2 == 0);
                        int dr = (t1 == 1) + (t2 == 1);
                        int dbc = (t1 == 2) + (t2 == 2);
                        const auto& tab = get_v5(wc.fixr, bc.fixr, fixp, dq, dr, dbc, gs.n_fixed);
                        for (const auto& st : states) {
                            int opp, wp, bp, p1, p2, p3, p4;
                            decode_ps(st.first, opp, wp, bp, p1, p2, p3, p4);
                            const u256* sl = tab.slice_ptr(opp, wp, bp);
                            if (!sl) continue;
                            const u256& v = sl[TableV5::z_idx(gs.z0[1] - p1, gs.z0[2] - p2,
                                                              gs.z0[3] - p3, gs.z0[4] - p4)];
                            if (!v.is_zero()) s2_val.add_mul_u64(v, st.second);
                        }
                    }
                }
            }
        }
        u256 b2 = (u_val + s2_val) - s1_val;
        std::printf("SINGLE_SQ bonf2 %s %s %d %d %d %s %s U=%s S1=%s S2=%s B2=%s\n", wc_s.c_str(),
                    bc_s.c_str(), fixp, wf, bf, sq_s.c_str(), is_head ? "head" : "cpr",
                    u_val.to_string().c_str(), s1_val.to_string().c_str(),
                    s2_val.to_string().c_str(), b2.to_string().c_str());
    }
}

static void run_task2(bool is_head, const std::string& scope, bool use_lr_sym) {
    auto t0 = std::chrono::steady_clock::now();
    std::printf("# mode=bonf2 tables=%s scope=%s lr_sym=%d\n", is_head ? "head" : "cpr",
                scope.c_str(), use_lr_sym ? 1 : 0);

    std::map<std::tuple<int, int, int, int, int, int, int>, TableV5> v5c;
    u256 agg18_U[3][3][2], agg18_S1[3][3][2], agg18_S2[3][3][2];
    u256 tot_U, tot_S1, tot_S2;

    for (const auto& wc : WCASTS) {
        for (const auto& bc : BCASTS) {
            for (int fixp = 0; fixp <= 1; ++fixp) {
                bool is_c000 = (wc.name == "-" && bc.name == "-" && fixp == 0);
                if (scope == "case000" && !is_c000) continue;
                if (scope == "noep" && fixp == 1) continue;

                // Keep v5c cache across subcases sharing (fixwr, fixbr, fixp) (e.g. K/Q, k/q)!
                // Clear only if cache grows > 120 tables (~1.8 GB)
                if (v5c.size() > 120) v5c.clear();

                u256 U, S1, S2;
                run_bonf2_case(wc, bc, fixp, is_head, is_c000, use_lr_sym, v5c, U, S1, S2);
                u256 B2 = (U + S2) - S1;
                agg18_U[wc.fixr][bc.fixr][fixp] += U;
                agg18_S1[wc.fixr][bc.fixr][fixp] += S1;
                agg18_S2[wc.fixr][bc.fixr][fixp] += S2;
                tot_U += U;
                tot_S1 += S1;
                tot_S2 += S2;

                std::printf("BONF2_SUBCASE %-2s %-2s %s U=%s S1=%s S2=%s B2=%s\n", wc.name.c_str(),
                            bc.name.c_str(), fixp ? "EP  " : "noEP", U.to_string().c_str(),
                            S1.to_string().c_str(), S2.to_string().c_str(), B2.to_string().c_str());
                std::fflush(stdout);
            }
        }
    }

    if (scope != "case000") {
        std::printf("# 18 aggregated WTM cases:\n");
        for (int fwr = 0; fwr <= 2; ++fwr) {
            for (int fbr = 0; fbr <= 2; ++fbr) {
                for (int fx = 0; fx <= 1; ++fx) {
                    if (scope == "noep" && fx == 1) continue;
                    u256 b2 = (agg18_U[fwr][fbr][fx] + agg18_S2[fwr][fbr][fx]) -
                              agg18_S1[fwr][fbr][fx];
                    std::printf("BONF2_CASE18 %d%d%d U=%s S1=%s S2=%s B2=%s\n", fwr, fbr, fx,
                                agg18_U[fwr][fbr][fx].to_string().c_str(),
                                agg18_S1[fwr][fbr][fx].to_string().c_str(),
                                agg18_S2[fwr][fbr][fx].to_string().c_str(),
                                b2.to_string().c_str());
                }
            }
        }
    }

    u256 tot_B2 = (tot_U + tot_S2) - tot_S1;
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    std::printf("WTM_U  %s\n", tot_U.to_string().c_str());
    std::printf("WTM_S1 %s\n", tot_S1.to_string().c_str());
    std::printf("WTM_S2 %s\n", tot_S2.to_string().c_str());
    std::printf("WTM_B2 %s\n", tot_B2.to_string().c_str());
    std::printf("GRAND_U  %s\n", tot_U.mul_u64(2).to_string().c_str());
    std::printf("GRAND_S1 %s\n", tot_S1.mul_u64(2).to_string().c_str());
    std::printf("GRAND_S2 %s\n", tot_S2.mul_u64(2).to_string().c_str());
    std::printf("GRAND_B2 %s\n", tot_B2.mul_u64(2).to_string().c_str());
    std::printf("ELAPSED_SEC %.3f\n", sec);
}

int main(int argc, char** argv) {
    // MANDATORY: Low priority on startup to protect the big run
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    init_comb();

    std::string mode = "bc";
    std::string tables = "head";
    std::string scope = "case000";
    std::string out_head_path, out_cpr_path;
    bool print_sk = true;
    bool use_lr_sym = false;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--mode" && i + 1 < argc) {
            mode = argv[++i];
        } else if (arg == "--tables" && i + 1 < argc) {
            tables = argv[++i];
        } else if (arg == "--scope" && i + 1 < argc) {
            scope = argv[++i];
        } else if (arg == "--out-head" && i + 1 < argc) {
            out_head_path = argv[++i];
        } else if (arg == "--out-cpr" && i + 1 < argc) {
            out_cpr_path = argv[++i];
        } else if (arg == "--no-sk") {
            print_sk = false;
        } else if (arg == "--lr-sym") {
            use_lr_sym = true;
        } else if (arg == "--test-u256") {
            run_test_u256();
            return 0;
        } else if (arg == "--dump-v" && i + 7 < argc) {
            int fwr = std::atoi(argv[++i]);
            int fbr = std::atoi(argv[++i]);
            int fx = std::atoi(argv[++i]);
            int dq = std::atoi(argv[++i]);
            int dr = std::atoi(argv[++i]);
            int dbc = std::atoi(argv[++i]);
            int nf = std::atoi(argv[++i]);
            run_dump_v(fwr, fbr, fx, dq, dr, dbc, nf);
            return 0;
        } else if (arg == "--single-sq" && i + 8 < argc) {
            std::string wc_s = argv[++i];
            std::string bc_s = argv[++i];
            int fx = std::atoi(argv[++i]);
            int wf = std::atoi(argv[++i]);
            int bf = std::atoi(argv[++i]);
            std::string sq_s = argv[++i];
            std::string m2 = argv[++i];
            std::string tab_s = argv[++i];
            run_single_sq(wc_s, bc_s, fx, wf, bf, sq_s, m2, tab_s == "head");
            return 0;
        } else {
            std::fprintf(stderr, "Unknown arg: %s\n", arg.c_str());
            return 1;
        }
    }

    HARD_CHECK(tables == "head" || tables == "cpr" || tables == "both",
               "tables must be head, cpr, or both");

    if (mode == "bc" || mode == "adjk" || mode == "local") {
        run_task1(mode, tables, print_sk, out_head_path, out_cpr_path);
    } else if (mode == "bonf2") {
        HARD_CHECK(tables == "head" || tables == "cpr", "bonf2 tables must be head or cpr");
        run_task2(tables == "head", scope, use_lr_sym);
    } else {
        std::fprintf(stderr, "Unknown mode: %s\n", mode.c_str());
        return 1;
    }
    return 0;
}
